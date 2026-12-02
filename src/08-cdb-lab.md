# Pattern Language III and the CDB Lab

> Week 2 · ~90 min · Prerequisites: [ELF Anatomy with ImHex](07-elf.md)

## What you will learn

- Import the standard and type libraries and use functions such as `std::hash::crc32`.
- Compute a checksum over an exact byte range with `addressof` and compare it to a trailer.
- Drive ImHex headlessly with `--pl format` and consume the JSON it writes.
- Recognize and diagnose truncation, bad checksums, and CLI output-file errors.

## Why it matters

Checksums are everywhere: container trailers, PNG chunks, network frames, firmware images. Recognizing one and reproducing its computation is often the difference between "the file looks plausible" and "the file is internally consistent". The CDB container ends with a CRC32 over everything before the trailer, and the pattern that validates it is small enough to read in one sitting but uses every idea from the previous two chapters. It is also the pivot of the course: from here on, patterns are not just something you look at in the GUI, but something a script can run and assert on. That headless mode is what `check_patterns.py` uses later, and it is how you will regression-test your own parsers.

## Background

Libraries ship under ImHex's `includes` directory: `import std.mem;` for memory helpers, `std.io` for `std::format`, `std.sys` for `std::assert`, and `std.hash` for checksums. `#include "name.hexpat"` pulls in a local file. The CLI uses the same installation, so a pattern that works in the GUI works headlessly.

The `type` library changes how values are displayed without changing their bytes:

```text
import type.base;

type::Hex<u32> value @ 0x10;
type::Dec<u32> same_value @ 0x10;
```

Use display types for human-facing views, not parser logic or JSON assertions.

`std::hash::crc32` takes six arguments:

```text
std::hash::crc32(pattern, init, poly, xorout, reflect_in, reflect_out)
```

The call used for zlib/IEEE CRC32 is:

```text
std::hash::crc32(body, 0xFFFFFFFF, 0x04C11DB7, 0xFFFFFFFF, true, true)
```

`body` must be a byte range that has already been parsed. Initial and final values are all ones, the polynomial is the standard reflected CRC-32 polynomial, and both reflection flags are true; these match Python's `zlib.crc32`. A long-standing quirk affects byte arrays passed to hash functions: the committed pattern uses `u8`, which matches `zlib.crc32` on 1.38.1. If another build disagrees on the same bytes, declare the slice as `char`; the element type influences the builtin (ImHex-Patterns #312).

The CLI form used in this course is:

```bash
imhex --pl format -p PATTERN -i INPUT -f json -o OUTPUT
```

`-p` selects the pattern, `-i` the input, `-f json` the format, and `-o` the destination, which must not already exist. The JSON root is the top-level placed variable (`data` here); `[[export]]` values are its siblings. On error ImHex exits non-zero and writes nothing.

## Walkthrough

Complete reference pattern `solutions/patterns/cdb.hexpat`:

```text
#pragma endian little
import std.hash;

enum EntryType : u8 {
    U32 = 1,
    String = 2,
    Blob = 3
};

struct EntryV1 {
    u16 name_len;
    char name[name_len];
    EntryType type;
    if (type == EntryType::U32) {
        u32 value;
    } else if (type == EntryType::String) {
        u16 value_len;
        char value[value_len];
    } else if (type == EntryType::Blob) {
        u32 value_len;
        u8 value[value_len];
    }
};

struct EntryV2 {
    u16 name_len;
    char name[name_len];
    u16 tags;
    EntryType type;
    if (type == EntryType::U32) {
        u32 value;
    } else if (type == EntryType::String) {
        u16 value_len;
        char value[value_len];
    } else if (type == EntryType::Blob) {
        u32 value_len;
        u8 value[value_len];
    }
};

struct Data {
    char magic[4];
    u16 version;
    u16 flags;
    u64 timestamp;
    u32 entry_count;
    if (version == 1) {
        EntryV1 entries[entry_count];
    } else if (version == 2) {
        EntryV2 entries[entry_count];
    }
    u32 crc;
};

Data data @ 0x00;
u8 body[addressof(data.crc)] @ 0x00 [[hidden]];
u32 computed_crc = std::hash::crc32(body, 0xFFFFFFFF, 0x04C11DB7, 0xFFFFFFFF, true, true) [[export]];
bool crc_ok = computed_crc == data.crc [[export]];
```

Read the last four lines in sequence. `Data data @ 0x00` parses the header, entries, and trailer. Only then is `addressof(data.crc)` known, so `body` is exactly the bytes before the trailer. `[[hidden]]` keeps that array out of the tree; `computed_crc` is exported because it consumes no bytes; `crc_ok` is the test boolean.

Run it against version 1:

```bash
rm -f /tmp/cdb-v1.json
imhex --pl format -p solutions/patterns/cdb.hexpat -i src/assets/samples/cdb-v1.cdb -f json -o /tmp/cdb-v1.json
jq -c '{version:.data.version, names:[.data.entries[].name], crc:.data.crc, computed:.computed_crc, crc_ok}' /tmp/cdb-v1.json
```

Expected:

```text
{"version":1,"names":["player","mode","seed"],"crc":680395736,"computed":680395736,"crc_ok":true}
```

`680395736` is `0x288E03D8`; the trailer and the computed CRC agree, so the container is intact. Version 2 exercises the four-entry branch and the `tags` field:

```bash
rm -f /tmp/cdb-v2.json
imhex --pl format -p solutions/patterns/cdb.hexpat -i src/assets/samples/cdb-v2.cdb -f json -o /tmp/cdb-v2.json
jq -c '{version:.data.version, names:[.data.entries[].name], crc_ok}' /tmp/cdb-v2.json
```

```text
{"version":2,"names":["player","mode","seed","checksum"],"crc_ok":true}
```

Now the negative case. `cdb-badcrc.cdb` is version 1 with the player value changed from 100 to 101; its trailer was not recomputed:

```bash
rm -f /tmp/cdb-badcrc.json
imhex --pl format -p solutions/patterns/cdb.hexpat -i src/assets/samples/cdb-badcrc.cdb -f json -o /tmp/cdb-badcrc.json
jq -c '{crc:.data.crc, computed:.computed_crc, crc_ok}' /tmp/cdb-badcrc.json
```

```text
{"crc":558161692,"computed":3187595085,"crc_ok":false}
```

One changed byte suffices. Parsing still succeeds because the structure is valid; only the integrity check fails. A bad checksum is evidence about content, not a reason to stop parsing.

Finally, `cdb-truncated.cdb` contains the first 40 bytes of version 1; the header promises three entries, but the file ends inside the second:

```bash
rm -f /tmp/cdb-truncated.json
imhex --pl format -p solutions/patterns/cdb.hexpat -i src/assets/samples/cdb-truncated.cdb -f json -o /tmp/cdb-truncated.json
```

```text
Pattern Error: 18:29 -> runtime error: Array expanded past end of the data.
  -->   in solutions/patterns/cdb.hexpat:18:29
18 |         char value[value_len];
```

It exits 1 and creates no JSON file. This is the correct behavior: the pattern refused to invent bytes that are not there. ImHex does not crash, and the rest of your session is unaffected.

## Lab

Work from the repository root. The goal is to run the complete CDB pattern against all four fixtures and explain each result.

1. Open `src/assets/samples/cdb-v1.cdb` in ImHex and load `solutions/patterns/cdb.hexpat` in the Pattern Editor. Compile it and confirm the data view shows `data`, `computed_crc`, and `crc_ok`. Select `data.entries[1].value` and check that the hex view highlights `campaign`.
2. Run the version 1 command from the walkthrough. Confirm `crc_ok` is true and that the three names are `player`, `mode`, and `seed`.
3. Run the version 2 command. Confirm there are four entries, that `tags` is present in the data view, and that `crc_ok` is true.
4. Run the bad-CRC command. Confirm the stored and computed values differ and `crc_ok` is false.
5. Run the truncated command. Confirm the exact error line, exit status 1, and the absence of `/tmp/cdb-truncated.json`:

```bash
test ! -e /tmp/cdb-truncated.json && echo "no output file"
```

```text
no output file
```

6. Cross-check one CRC independently with Python's standard library:

```bash
python3 -c "import zlib; b=open('src/assets/samples/cdb-v1.cdb','rb').read(); print(hex(zlib.crc32(b[:-4])))"
```

```text
0x288e03d8
```

All three agree; apply that standard to every checksum you reverse.

### Rust playground

The same parse in Rust, with the 69-byte v1 container embedded as a literal. It uses only `std`, reads no files, and implements CRC32 directly so the checksum logic is visible:

```rust
const DATA: &[u8] = b"CDB1\x01\x00\x01\x00\x80\x85tg\x00\x00\x00\x00\x03\x00\x00\x00\x06\x00player\x01d\x00\x00\x00\x04\x00mode\x02\x08\x00campaign\x04\x00seed\x03\x04\x00\x00\x00\xde\xad\xbe\xef\xd8\x03\x8e\x28";

fn u16_at(b: &[u8], o: usize) -> u16 {
    u16::from_le_bytes([b[o], b[o + 1]])
}

fn u32_at(b: &[u8], o: usize) -> u32 {
    u32::from_le_bytes([b[o], b[o + 1], b[o + 2], b[o + 3]])
}

fn crc32(bytes: &[u8]) -> u32 {
    let mut crc = 0xFFFF_FFFFu32;
    for &byte in bytes {
        crc ^= byte as u32;
        for _ in 0..8 {
            crc = if crc & 1 != 0 { (crc >> 1) ^ 0xEDB8_8320 } else { crc >> 1 };
        }
    }
    !crc
}

fn main() {
    println!(
        "magic {} version {} entries {}",
        std::str::from_utf8(&DATA[0..4]).unwrap(),
        u16_at(DATA, 4),
        u32_at(DATA, 16)
    );

    let mut off = 20;
    for _ in 0..u32_at(DATA, 16) {
        let name_len = u16_at(DATA, off) as usize;
        let name = std::str::from_utf8(&DATA[off + 2..off + 2 + name_len]).unwrap();
        off += 2 + name_len;
        match DATA[off] {
            1 => {
                println!("{} u32 {}", name, u32_at(DATA, off + 1));
                off += 5;
            }
            2 => {
                let len = u16_at(DATA, off + 1) as usize;
                println!("{} str {}", name, std::str::from_utf8(&DATA[off + 3..off + 3 + len]).unwrap());
                off += 3 + len;
            }
            3 => {
                let len = u32_at(DATA, off + 1) as usize;
                println!("{} blob {:02x?}", name, &DATA[off + 5..off + 5 + len]);
                off += 5 + len;
            }
            other => panic!("unknown entry type {}", other),
        }
    }

    let stored = u32_at(DATA, off);
    let computed = crc32(&DATA[..off]);
    println!("crc 0x{:08x} ok {}", stored, stored == computed);
}
```

Expected:

```text
magic CDB1 version 1 entries 3
player u32 100
mode str campaign
seed blob [de, ad, be, ef]
crc 0x288e03d8 ok true
```

The Rust code mirrors the pattern's cursor: `off` advances as the Pattern Language cursor does. The CRC routine uses polynomial `0xEDB8_8320` (the reversed form of `0x04C11DB7`) and complements at the end, landing on the same value as `std::hash::crc32`.

## Checkpoint

1. Why does `body` stop at `addressof(data.crc)` rather than at the end of the file?
2. What do the six `std::hash::crc32` arguments mean?
3. Why is `body` marked `[[hidden]]` while `computed_crc` is marked `[[export]]`?
4. For `cdb-badcrc.cdb`, what does `crc_ok == false` prove, and what does it not prove?
5. What happens when the `-o` destination already exists?

<details><summary>Answer</summary>

1. The trailer is not part of the checksummed region. Hashing it would include the value being checked and could never match.
2. Input bytes, initial value `0xFFFFFFFF`, polynomial `0x04C11DB7`, final XOR `0xFFFFFFFF`, reflect input, reflect output. Together they select zlib/IEEE CRC32.
3. `body` is an implementation detail that would clutter the view, so it is hidden. `computed_crc` occupies no input bytes and must be explicitly exported to appear in JSON.
4. It proves the trailer does not match the current content, so content or trailer changed. It does not identify the byte or prove malice.
5. ImHex refuses to write and reports an error; delete the file first (`rm -f`) and rerun.

</details>

## Troubleshooting

**`Array expanded past end of the data` on `cdb-truncated.cdb`.** This is expected. The header promises three entries but the file ends early. Use the header-only pattern from [Chapter 5](05-hexpat-1.md) if you only need the header, and never weaken the entry parser to hide truncation.

**The computed CRC differs from `zlib.crc32` on a valid file.** Check the body length and offset first. If they are correct, try declaring the slice as `char` rather than `u8`; the array element type has historically affected the hash builtin. Confirm with the independent Python command before changing the pattern.

**`-o /tmp/cdb.json` fails or no JSON appears.** The destination must not already exist. Remove it with `rm -f` before each run, and remember that a pattern error exits non-zero and writes nothing.

## Further reading

- [Pattern Language documentation](https://docs.werwolv.net/pattern-language)
- [ImHex-Patterns collection](https://github.com/Werwolv/ImHex-Patterns)
- [ImHex repository](https://github.com/Werwolv/ImHex)
- [File format reverse engineering with ImHex](https://werwolv.net/posts/file_format_reverse_engineering/)

The next chapter moves from data to code: [Ghidra Basics](09-ghidra.md) takes the `cdb_tool` parser you can now describe and asks what its compiled functions actually do.
