# Real Formats: PNG and ELF

> Week 5 · ~90 min · Prerequisites: [Unknown Format Methodology](18-unknown-format.md), [ELF Anatomy with ImHex](07-elf.md)

## What you will learn

- Parse PNG's signature and chunk framing without a graphics library.
- Verify PNG CRC32 values over the correct byte range.
- Recognize endianness from field values and explain why PNG is big-endian.
- Compare PNG's chunk model with ELF's header-and-offset model.

## Why it matters

Real formats are where methodology meets constraints. PNG is simple at the framing
layer — length, type, data, checksum — yet it punishes a parser that assumes
little-endian or checksums the wrong bytes. ELF uses a different strategy: a fixed header
points to tables whose sizes and counts live in that header. Learning to move between
these designs makes unknown formats easier to classify.

## Background

### PNG is a chunk container

A PNG file begins with an eight-byte signature:

```text
89 50 4e 47 0d 0a 1a 0a
```

`50 4e 47` is ASCII `PNG`; the leading `89` and the newline sequence make the file
recognizable and detect text-mode conversion. After the signature, the file is a
sequence of chunks:

| Field | Size | Byte order | Meaning |
|---|---|---|---|
| `length` | 4 | big-endian | number of bytes in `data` only |
| `type` | 4 | ASCII | chunk type, such as `IHDR` |
| `data` | `length` | — | chunk payload |
| `crc` | 4 | big-endian | CRC32 over `type` + `data` |

The length excludes the type and CRC, so a chunk occupies `12 + length` bytes. The CRC
covers the four type bytes followed by the payload. It is the IEEE/zlib CRC32 used by
`zlib.crc32`: reflected polynomial `0xEDB88320`, initial value `0xFFFFFFFF`, final XOR
`0xFFFFFFFF`.

Critical chunks use uppercase (`IHDR`, `IDAT`, `IEND`). `IHDR` carries geometry in
network byte order; `IDAT` carries a zlib-compressed scanline; `IEND` has length zero
and ends the file.

### PNG is big-endian

The CDB container and the ELF files in this course are little-endian. PNG is not. Read
the first IHDR length bytes `00 00 00 0d` as big-endian and you get 13, the correct
payload size. Read them little-endian and you get `0x0d000000`, about 218 million bytes,
impossible in a 69-byte file. This is the sanity check from `mystery.bin` applied in the
opposite direction: choose endianness because the numbers make sense, not because the
platform is x86.

### ELF uses offsets and counts

ELF starts with `7f 45 4c 46`, then identification bytes. For the course binaries,
`e_ident[4]` (class) is `2` for 64-bit and `e_ident[5]` (data encoding) is `1` for
little-endian. The rest of the header is little-endian: `e_type` is 2 (`ET_EXEC`),
`e_machine` is 62 (`EM_X86_64`), and fields such as `e_shoff`, `e_shentsize`, and
`e_shnum` locate the section header table. There is no per-section CRC; integrity comes
from higher layers or external hashes.

| Property | PNG | ELF |
|---|---|---|
| Magic | `89 50 4e 47 0d 0a 1a 0a` | `7f 45 4c 46` |
| Byte order | big-endian | little-endian here (`e_ident[5] = 1`) |
| Structure | length-prefixed chunks | header plus offset/count tables |
| Integrity | CRC32 per chunk | no per-table CRC |
| End marker | `IEND` chunk | section header table / file end |

A PNG parser walks forward chunk by chunk; an ELF parser jumps via header offsets.

## Walkthrough

All commands run from the repository root.

```bash
file src/assets/samples/tiny.png
wc -c src/assets/samples/tiny.png
xxd -g1 src/assets/samples/tiny.png
```

```text
src/assets/samples/tiny.png: PNG image data, 1 x 1, 8-bit/color RGB, non-interlaced
69 src/assets/samples/tiny.png
00000000: 89 50 4e 47 0d 0a 1a 0a 00 00 00 0d 49 48 44 52  .PNG........IHDR
00000010: 00 00 00 01 00 00 00 01 08 02 00 00 00 90 77 53  ..............wS
00000020: de 00 00 00 0c 49 44 41 54 78 da 63 f8 cf c0 00  .....IDATx.c....
00000030: 00 03 01 01 00 f7 03 41 43 00 00 00 00 49 45 4e  .......AC....IEN
00000040: 44 ae 42 60 82                                D.B`.
```

The first chunk starts at `0x08`. Its length `00 00 00 0d` is 13, its type is `IHDR`,
and its payload occupies `0x10`–`0x1C`. The stored CRC at `0x1D`–`0x20` is
`0x907753de` big-endian. The next chunk starts at `0x21`, exactly `12 + 13 = 25` bytes
after `0x08`.

| Chunk | Start | Length | Payload | Stored CRC |
|---|---|---|---|---|
| `IHDR` | 0x08 | 13 | width 1, height 1, depth 8, color type 2 | `0x907753de` |
| `IDAT` | 0x21 | 12 | zlib stream `78 da ...` | `0xf7034143` |
| `IEND` | 0x39 | 0 | empty | `0xae426082` |

Verify the CRCs and inflate the image data with Python. The script reads lengths as
big-endian, computes CRC over type plus payload, and shows the IDAT scanline.

```bash
python3 - <<'PY'
import struct, zlib
data = open("src/assets/samples/tiny.png", "rb").read()
assert data[:8] == b"\x89PNG\r\n\x1a\n"
off = 8
while off < len(data):
    length, = struct.unpack_from(">I", data, off)
    ctype = data[off + 4:off + 8]
    payload = data[off + 8:off + 8 + length]
    stored, = struct.unpack_from(">I", data, off + 8 + length)
    computed = zlib.crc32(ctype + payload) & 0xffffffff
    print(f"{ctype.decode()} len={length} stored=0x{stored:08x} "
          f"computed=0x{computed:08x} ok={stored == computed}")
    if ctype == b"IDAT":
        print("IDAT inflate:", zlib.decompress(payload).hex())
    off += 12 + length
PY
```

```text
IHDR len=13 stored=0x907753de computed=0x907753de ok=True
IDAT len=12 stored=0xf7034143 computed=0xf7034143 ok=True
IDAT inflate: 00ff0000
IEND len=0 stored=0xae426082 computed=0xae426082 ok=True
```

The inflated bytes `00 ff 00 00` are a no-filter byte followed by one red RGB pixel,
matching `file`'s 1 × 1 RGB report.

`readelf` independently reports the same ELF header your pattern reads.

```bash
readelf -h labs/build/hello_O0
xxd -g1 -l 20 labs/build/hello_O0
```

```text
Magic:   7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00
Class:                             ELF64
Data:                              2's complement, little endian
Type:                              EXEC (Executable file)
Machine:                           Advanced Micro Devices X86-64
Entry point address:               0x401040
Start of section headers:          14912 (bytes into file)

00000000: 7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00  .ELF............
00000010: 02 00 3e 00                                      ..>.
```

At `0x10`, `02 00` is `e_type` = 2 little-endian; at `0x12`, `3e 00` is
`e_machine` = 62. Read either as big-endian and you get 512 and 15872, neither matching
an x86-64 executable. This is the endianness test pointing the other way from PNG.

## Lab

**Working directory:** repository root. Keep scratch files under `labs/build/`.

1. Run `file`, `wc -c`, and `xxd -g1` on `src/assets/samples/tiny.png`. Record the
   offsets of `IHDR`, `IDAT`, and `IEND`. Confirm each chunk starts at the previous start
   plus `12 + length`.
2. Open the file in ImHex. Bookmark the three chunk starts and the signature. Labels vary
   by 1.38.x release; use the go-to-offset control and data inspector, not a screenshot
   from another version.
3. Create `solutions/patterns/png.hexpat` in your own copy, or study the committed
   reference. `chunks` excludes `IEND`, which is parsed separately as `iend`.

```text
#pragma endian big
import std.mem;
import std.hash;

struct Chunk {
    u32 length;
    char type[4];
    u8 payload[length];
    u32 crc;

    u8 crc_input[4 + length] @ addressof(this.type) [[hidden]];
    u32 computed_crc = std::hash::crc32(crc_input, 0xFFFFFFFF, 0x04C11DB7, 0xFFFFFFFF, true, true) [[export]];
    bool crc_ok = computed_crc == crc [[export]];
};

struct Data {
    u8 signature[8];
    Chunk chunks[while(std::mem::read_string($ + 4, 4) != "IEND")];
    Chunk iend;
};

Data data @ 0x00;
```

The `char` array for `crc_input` is intentional: ImHex's CRC helper has a known quirk
with `u8` arrays. `#pragma endian big` applies to lengths and CRCs; payload bytes are
just bytes. The `while` condition looks four bytes ahead for the type, so it stops before
consuming `IEND`.

4. Run the pattern headlessly and inspect the exported booleans. The output file must not
   already exist.

```bash
rm -f /tmp/png.json
imhex --pl format -p solutions/patterns/png.hexpat \
  -i src/assets/samples/tiny.png -f json -o /tmp/png.json
python3 - <<'PY'
import json
data = json.load(open("/tmp/png.json"))["data"]
print("chunks:", [c["type"] for c in data["chunks"]])
print("chunk CRCs:", [c["crc_ok"] for c in data["chunks"]])
print("IEND:", data["iend"]["type"], data["iend"]["crc_ok"])
PY
```

```text
chunks: ['IHDR', 'IDAT']
chunk CRCs: [True, True]
IEND: IEND True
```

5. Verify the CRCs independently with the walkthrough script. If ImHex and Python
   disagree, check the byte range and byte order before trusting either.
6. Compare with ELF. Run `readelf -h labs/build/hello_O0` and parse the header with
   `solutions/patterns/elf-header.hexpat`. Confirm `data.elf_class = 2`,
   `data.data_encoding = 1`, `data.e_type = 2`, and `data.e_machine = 62`. Explain in
   one sentence why ELF's `e_ident[5] = 1` and PNG's big-endian length need different
   parser code.

## Checkpoint

1. Does the PNG `length` field count the type bytes, the payload, or both?
2. Over exactly which bytes is a PNG chunk CRC computed?
3. How can you tell from the bytes alone that PNG is big-endian?
4. What does IDAT inflate to, and what does each part mean?
5. Name two structural differences between PNG chunks and ELF's section header table.

<details><summary>Answer</summary>
Only the payload. Type and CRC are outside the length, so the next chunk starts
`12 + length` bytes after the current one.
</details>

<details><summary>Answer</summary>
Over the four type bytes followed by the payload. The length field and stored CRC are
not part of the checksum input.
</details>

<details><summary>Answer</summary>
The first IHDR length is `00 00 00 0d`. Big-endian gives 13, which fits the file.
Little-endian gives `0x0d000000`, larger than the whole 69-byte file, so it is
impossible.
</details>

<details><summary>Answer</summary>
`00 ff 00 00`: filter byte 0 (none) followed by RGB `ff 00 00`, one red pixel. It
matches the 1 × 1 RGB geometry in IHDR.
</details>

<details><summary>Answer</summary>
PNG walks length-prefixed chunks with a CRC per chunk; ELF reads a fixed header with
offsets and counts, then jumps to tables, with no per-section CRC. PNG's order is
semantic (`IHDR` first, `IEND` last); ELF tables are addressed by file offsets.
</details>

## Troubleshooting

**ImHex stops with an out-of-bounds read near the end.** The `while` condition did not
find `IEND`, usually because the type is read at the wrong offset or `iend` is missing
from the pattern. Check bytes `0x3d–0x40` are `49 45 4e 44`, and read the type at
`$ + 4`, not `$`.

**Every chunk reports `crc_ok = false`.** The CRC input range or byte order is wrong.
The checksum covers `type + payload`, not `length + type + payload`; compare the stored
CRC as a big-endian `u32`. Use the Python verifier to separate a pattern bug from a
corrupt sample, and keep `char` rather than `u8` for ImHex's CRC input array.

**`readelf` says the file is not an ELF, or the ELF pattern reads absurd fields.** Check
the path and rebuild the labs with `make labs`; confirm `file labs/build/hello_O0`
reports `ELF 64-bit`. Do not compare addresses from a different compiler build.

## Further reading

- [PNG specification (W3C)](https://www.w3.org/TR/png-3/)
- [ELF specification](https://refspecs.linuxfoundation.org/elf/elf.pdf)
- [ImHex Pattern Language documentation](https://docs.werwolv.net/pattern-language)
