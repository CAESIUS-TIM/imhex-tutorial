# Appendix C: Pattern Language Cheat Sheet

> Reference · ~20 min · Prerequisites: [Chapter 5](../05-hexpat-1.md), [Chapter 6](../06-hexpat-2.md)

## What you will learn

- Declare scalar, string, array, struct, enum, union and bitfield types with the syntax ImHex accepts.
- Control endianness, placement and visibility so a pattern describes bytes rather than guessing.
- Call `std::mem` and `std::hash` helpers, including the CRC32 invocation used by the CDB parser.
- Run a pattern headlessly and diagnose the errors the CLI actually reports.

## Why it matters

Pattern Language is how ImHex turns an opaque file into named fields. The same `.hexpat` file drives the pattern data view, the JSON export and the automated checks, so a mistake in placement or endianness shows up everywhere at once. The CDB, PNG, PE, frame and capstone parsers all reuse the constructs below. Keep this page beside Chapters 5, 6, 8, 18–20 and 26.

## Background

A pattern is a program over a provider (a file, a process memory region or a raw disk). Declarations consume bytes from the current cursor; placement (`@`) moves the cursor to an absolute address. ImHex evaluates top-level declarations in order, then exposes the resulting variables to the pattern data view and the JSON exporter.

Endianness defaults to native. Course samples are little-endian, so most solutions begin with `#pragma endian little`. A single field can override the pragma with `le` or `be`: `be u32 length;`.

## Walkthrough

Start with the first twenty bytes of the CDB container:

```text
#pragma endian little

struct Header {
    char magic[4];
    u16 version;
    u16 flags;
    u64 timestamp;
    u32 entry_count;
};

Header header @ 0x00;
```

`char magic[4]` is a four-character string, not four numbers. `u16`, `u64` and `u32` are unsigned integers of those widths. The final line places the struct at offset zero; without it the declaration would consume no bytes at the top level and nothing would appear in the data view.

The checked-in parser extends this header with typed entries and a CRC. Run it headlessly from the repository root:

```bash
rm -f /tmp/cdb.json
imhex --pl format -p solutions/patterns/cdb.hexpat -i src/assets/samples/cdb-v1.cdb -f json -o /tmp/cdb.json
```

The output file must not already exist. A successful run exits 0 and writes a JSON object whose root is the top-level variable:

```text
{
  "data": {
    "magic": "CDB1",
    "version": 1,
    "flags": 1,
    "timestamp": 1735689600,
    "entry_count": 3,
    ...
  },
  "computed_crc": 680395736,
  "crc_ok": true
}
```

## Cheat sheet

### Scalar types

| Type | Width | Notes |
|---|---|---|
| `u8`, `u16`, `u24`, `u32`, `u48`, `u64`, `u96`, `u128` | 1–16 bytes | Unsigned, little-endian by default |
| `s8` … `s128` | 1–16 bytes | Signed, two's complement |
| `float`, `double` | 4, 8 bytes | IEEE 754 |
| `bool` | 1 byte | Zero is false |
| `char` | 1 byte | Part of a UTF-8 string when used in an array |
| `str` | dynamic | String helper type; `char[N]` is the usual file field |
| `padding[N]` | N bytes | Skips bytes and hides them from the data view |
| `auto` | inferred | Template parameters and helper functions |

### Structs, arrays and strings

```text
struct Entry {
    u16 name_len;
    char name[name_len];
    u32 value;
};

Entry entries[3];

struct Data {
    char magic[4];
    u32 count;
    Entry entries[count];
};
```

| Form | Meaning |
|---|---|
| `u8 data[16]` | Fixed-size array of 16 bytes |
| `u8 data[count]` | Length taken from a previously read field |
| `u8 data[while($ < end)]` | Repeat while the condition holds; `$` is the current address |
| `char name[len]` | UTF-8 string of `len` bytes, rendered as text |
| `u8 blob[len]` | Byte array, rendered as numbers |
| `struct Name { ... }` | Named record; fields may share a line with commas |
| `Name value @ expr` | Place at absolute offset `expr` |
| `addressof(value)` | Offset of a field, usable in lengths and CRC ranges |
| `sizeof(Type)` | Size in bytes |

Inside a struct, fields are laid out consecutively unless the format inserts explicit padding. Use `padding[N]` or read the padding as a named field when you want to see it.

### Endianness

```text
#pragma endian little

u32 little_value;
be u32 big_value;
le u16 explicit_little;
```

`#pragma endian` applies from that point in the file. Mixed-endian formats (PNG, pcap, bplist) switch per field with `be`/`le` or restructure the parser around the region.

### Enums

```text
enum EntryType : u8 {
    U32 = 1,
    String = 2,
    Blob = 3
};

struct Entry {
    EntryType type;
    if (type == EntryType::U32)
        u32 value;
    else if (type == EntryType::String) {
        u16 length;
        char text[length];
    }
};
```

An enum needs an underlying integer type. Values may be expressions. The pattern data view and JSON show the enum name; the CLI may percent-encode the `::` separator, so assert on numeric values or use a separate numeric field when scripting.

### Unions

```text
union Number {
    u32 as_u32;
    float as_float;
    u8 bytes[4];
};

Number number @ 0x10;
```

Every member starts at the same offset. The union's size is its largest member. This is the tool for tagged or overlapping fields, and for interpreting the same four bytes as an integer and a float during triage.

### Bitfields

```text
bitfield Flags {
    sorted      : 1;
    compressed  : 1;
    encrypted   : 1;
    padding     : 5;
};

struct Header {
    u16 version;
    Flags flags;
};
```

A `bitfield` declares named bit ranges and `padding` fills the remainder. The total must match the integer width the caller expects (8 bits here); the field is stored in the containing struct. Bit order follows the provider's endianness, so verify the first byte in the hex view before trusting a decode.

### Placement and visibility

| Syntax | Effect |
|---|---|
| `Data data @ 0x00;` | Read at absolute offset 0 |
| `char body[addressof(data.crc)] @ 0x00;` | Byte range from 0 to the CRC field |
| `[[hidden]]` | Keep a helper out of the data view and JSON |
| `[[export]]` | Include a computed top-level value in the data view and JSON |
| `[[name("label")]]` | Rename the displayed field |
| `[[comment("...")]]` | Attach a note to the field |
| `[[color("RRGGBB")]]` | Colour the field in the pattern data view |

Computed variables at top level are not exported by default in 1.38.x. Add `[[export]]` to `crc_ok` and `computed_crc`; hide the raw byte slice with `[[hidden]]`. The same shape, using a `char` range, is:

```text
import std.hash;

Data data @ 0x00;
char body[addressof(data.crc)] @ 0x00 [[hidden]];
u32 computed_crc = std::hash::crc32(body, 0xFFFFFFFF, 0x04C11DB7, 0xFFFFFFFF, true, true) [[export]];
bool crc_ok = computed_crc == data.crc [[export]];
```

### `std::mem` and `std::hash`

| Call | Purpose |
|---|---|
| `import std.mem;` | Load the memory helpers |
| `std::mem::read_unsigned(addr, size, std::mem::Endian::Little)` | Read 1–16 bytes as an integer |
| `std::mem::read_string(addr, size)` | Read a UTF-8 string at an address |
| `std::mem::size()` | Provider size in bytes |
| `std::mem::base_address()` | Provider base address (0 for a file) |
| `std::mem::eof()` | True when the cursor reached the end |
| `import std.hash;` | Load the hash helpers |
| `std::hash::crc32(range, init, poly, xorout, reflect_in, reflect_out)` | CRC32 over a pattern |

The CRC32 call that matches zlib/IEEE is:

```text
std::hash::crc32(bytes, 0xFFFFFFFF, 0x04C11DB7, 0xFFFFFFFF, true, true)
```

Use a `char` array for the byte range when a CRC disagrees with `zlib.crc32`. Some ImHex/library combinations have treated a `u8` range differently from a character range (ImHex-Patterns issue #312); in ImHex 1.38.1 both forms agree on a simple four-byte test, so prefer `char` for compatibility. The CRC must cover exactly the bytes before the trailer, not the trailer itself.

### Functions, templates and conditionals

```text
fn slot_size(u8 type) {
    if (type == 1) return 4;
    if (type == 2) return 2;
    return 4;
};

struct Header<T> {
    T magic;
    u32 count;
};

Header<u32> header @ 0;
```

Functions are declared with `fn` and return with `return`. Templates take type parameters in angle brackets. `if`/`else if`/`else` and `while` are available inside structs and bitfields; use them for versioned entries instead of writing two unrelated parsers.

### CLI invocation

```bash
imhex --pl format -p solutions/patterns/cdb.hexpat -i src/assets/samples/cdb-v1.cdb -f json -o /tmp/cdb.json
```

| Flag | Meaning |
|---|---|
| `--pl format` | Parse with a pattern and emit structured data |
| `-p PATH` | Pattern file |
| `-i PATH` | Input file |
| `-f json` | Output format |
| `-o PATH` | Output file; it must not exist beforehand |

The process exits non-zero on a compile error, an out-of-bounds read or an unwritable output path. The JSON root is the top-level variable name, not always `data`; check the pattern's last placement.

## Checkpoint

1. Why does `char magic[4]` render as `"CDB1"` while `u8 magic[4]` renders as four numbers?

<details><summary>Answer</summary>

`char` is the character type, so an array of it is treated as a UTF-8 string. `u8` is an unsigned byte and arrays of it are shown as numbers.

</details>

2. What is the difference between `@` and `$`?

<details><summary>Answer</summary>

`@` places a declaration at an absolute address. `$` is the current cursor address, used in `while` conditions and relative expressions.

</details>

3. How do you compute a CRC without showing the raw byte array?

<details><summary>Answer</summary>

Declare the byte range with `[[hidden]]`, compute `computed_crc` with `std::hash::crc32`, export it with `[[export]]`, and export a boolean `crc_ok` that compares it with the stored value.

</details>

4. Which bytes does the CDB trailer CRC cover?

<details><summary>Answer</summary>

All bytes from offset 0 up to, but not including, the four-byte CRC field: `char body[addressof(data.crc)] @ 0x00`.

</details>

## Troubleshooting

**The pattern compiles but fields are nonsense.** Check the endianness pragma and the placement offset first. A missing `@ 0` on the root struct can leave the cursor at the end of the previous declaration; a wrong `#pragma endian` turns `1` into `16777216`.

**`--output: Path already exists`.** The CLI refuses to overwrite. Remove the old file (`rm -f /tmp/cdb.json`) or choose a new path; a wrapper script should create a unique temporary name.

**`Array expanded past end of the data` on a truncated sample.** A length field promised more bytes than the file contains. Guard the read with `if (offset + length <= std::mem::size())`, or stop at `std::mem::eof()`; `cdb-truncated.cdb` is the deliberate test case. The wording of the error varies by version.

## Further reading

- [Pattern Language documentation](https://docs.werwolv.net/pattern-language) — the full type, attribute and library reference.
- [ImHex-Patterns](https://github.com/WerWolv/ImHex-Patterns) — real parsers to read when a construct is unclear.
- [ImHex repository](https://github.com/WerWolv/ImHex) — release notes and the standard library sources under `includes/std/`.
