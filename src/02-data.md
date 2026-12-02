# Bits, Bytes and Integers

> Week 1 · ~90 min · Prerequisites: [Setup and Toolchain](01-setup.md)

## What you will learn

- Read bytes as hexadecimal, decimal and ASCII, and do small address calculations.
- Decode little-endian and big-endian integers, including signed two's-complement values.
- Explain the layout of an IEEE-754 `float` and why structure padding appears in memory.
- Decode the CDB1 header by hand and with a small Rust program, then verify it in ImHex.

## Why it matters

Reverse engineering starts with bytes that do not explain themselves. A four-byte
sequence can be an integer, a length, a colour, or part of an address. Knowing how width,
signedness, byte order and alignment change its meaning turns a hex dump into a structure.
Formats choose their own conventions: a serialized format is usually packed and
little-endian, while an in-memory C struct may contain compiler padding. Confusing the two
produces parsers that fail on the next machine.

## Background

### Bits, bytes and hexadecimal

A bit is a single 0 or 1. Eight bits form a byte, which holds 256 values (0–255). A
nibble is four bits, exactly one hex digit, so one byte is always two hex digits, `00`
through `ff`. The prefix `0x` means hexadecimal: `0x2a` is 42, `0xff` is 255.

```text
binary      hex   decimal   ASCII (when printable)
0000 0000   00      0
0000 1010   0a     10       newline
0010 1010   2a     42       '*'
0100 0001   41     65       'A'
0111 1111   7f    127
1000 0000   80    128
1111 1111   ff    255
```

Addresses in a hex editor use hex too. Remember that `0x10` is 16, not 10. If a header
is 20 bytes, the first entry starts at `0x14`; after a two-byte length, six-byte name,
one-byte type and four-byte value, the next entry starts at `0x14 + 2 + 6 + 1 + 4 = 0x21`.

### Endianness

A multi-byte integer has to choose which end is stored first. Little-endian stores the
least significant byte at the lowest address; big-endian stores the most significant byte
first. The bytes `64 00 00 00` are the 32-bit value 100 in little-endian, but
`0x64000000` (1,677,721,600) in big-endian. The CDB1 container, like x86-64 itself, is
little-endian, so the course writes every integer in that order.

```text
value 0x12345678
address:      +0   +1   +2   +3
little-endian 78   56   34   12
big-endian    12   34   56   78
```

Endianness applies to the format and to the CPU, and they are not always the same. A
big-endian file on a little-endian CPU needs a byte swap; a network protocol usually
defines big-endian ("network byte order") regardless of the hosts. Follow the format's
declaration, never the machine's native order by accident.

### Signed and unsigned integers

An unsigned 32-bit integer holds 0 through 4,294,967,295. A signed 32-bit integer uses
two's complement: the top bit is the sign, negative values are the bitwise complement plus
one, and the range is −2,147,483,648 through 2,147,483,647. The same bytes therefore have
two readings.

```text
bytes        unsigned u32   signed i32
ff ff ff ff  4294967295     -1
fe ff ff ff  4294967294     -2
00 00 00 80  2147483648     -2147483648
ff ff ff 7f  2147483647      2147483647
```

ImHex's data inspector switches between signed and unsigned readings, often the fastest
way to decide which one a field uses. Lengths and counts are usually unsigned; deltas and
coordinates may be signed.

### IEEE-754 floating point

A 32-bit `float` is sign (1 bit), exponent (8 bits, bias 127) and fraction (23 bits). The
value is `(-1)^sign × 1.fraction × 2^(exponent-127)` for normal numbers. `0x3f800000` is
`1.0`; `0x40490fdb` is approximately π. The bytes on disk are little-endian like any
other 32-bit word, so `1.0f` appears as `00 00 80 3f`.

A field that looks like a small integer in hex may be a float: `0x40000000` is `2.0f`,
not two billion. Special values include `0x7f800000` (positive infinity), `0xff800000`
(negative infinity) and `0x7fc00000` (quiet NaN). Later formats often carry floats, and
misreading one corrupts every offset that follows.

### Alignment and padding

In memory, compilers align fields to their natural boundaries: a 4-byte integer usually
starts at an address divisible by four. To achieve that, the compiler inserts padding
between fields and at the end of a structure.

```text
struct example {
    u8  tag;      // offset 0
    u32 value;    // offset 4, bytes 1..3 are padding
    u8  flag;     // offset 8
};                // sizeof = 12, bytes 9..11 are tail padding
```

Serialized formats usually avoid this. CDB1 is explicitly packed: each field follows the
previous one, because the writer emits fields individually rather than dumping a C struct.
Never assume the layout of the C struct that produced a file; read the bytes and verify
the offsets.

## Walkthrough

`src/assets/samples/cdb-v1.cdb` is 69 bytes. Its header is 20 bytes, followed by three
entries and a four-byte CRC trailer. The first 20 bytes are:

```text
offset  size  bytes                       type   value          meaning
0x00    4     43 44 42 31                 char   "CDB1"         magic
0x04    2     01 00                       u16    1              version
0x06    2     01 00                       u16    1              flags (bit 0 = sorted)
0x08    8     80 85 74 67 00 00 00 00     u64    1735689600     Unix timestamp
0x10    4     03 00 00 00                 u32    3              entry count
```

The timestamp is `0x0000000067748580`; converting it gives 2025-01-01 00:00:00 UTC. You
can verify that without trusting the table:

```bash
date -u -d @1735689600
```

The first entry begins at `0x14`:

```text
0x14  06 00                 name_len = 6
0x16  70 6c 61 79 65 72     name = "player"
0x1c  01                    type = 1 (u32)
0x1d  64 00 00 00           value = 100
```

Type 1 means a four-byte unsigned integer, type 2 a length-prefixed string, and type 3 a
length-prefixed blob. The next entry therefore starts at `0x21`. Reading it the same way
gives `mode`/string/`campaign`; the third gives `seed`/blob/`de ad be ef`. The final four
bytes at `0x41` are the CRC32 trailer, which chapter 8 computes.

A small Rust program repeats the header decode. The array is the first 16 bytes of the
file; `entry_count` is kept separately because it starts at offset `0x10`.

```rust
fn main() {
    // First 16 bytes of src/assets/samples/cdb-v1.cdb: magic, version, flags, timestamp.
    const HEADER: [u8; 16] = [
        0x43, 0x44, 0x42, 0x31, // "CDB1"
        0x01, 0x00,             // version = 1
        0x01, 0x00,             // flags = 1
        0x80, 0x85, 0x74, 0x67, 0x00, 0x00, 0x00, 0x00, // timestamp
    ];
    // entry_count starts at offset 0x10, immediately after HEADER.
    const ENTRY_COUNT: [u8; 4] = [0x03, 0x00, 0x00, 0x00];

    let magic = std::str::from_utf8(&HEADER[0..4]).unwrap();
    let version = u16::from_le_bytes([HEADER[4], HEADER[5]]);
    let flags = u16::from_le_bytes([HEADER[6], HEADER[7]]);
    let timestamp = u64::from_le_bytes([
        HEADER[8], HEADER[9], HEADER[10], HEADER[11],
        HEADER[12], HEADER[13], HEADER[14], HEADER[15],
    ]);
    let entry_count = u32::from_le_bytes(ENTRY_COUNT);

    println!(
        "magic={magic} version={version} flags={flags} timestamp={timestamp} entries={entry_count}"
    );
}
```

Expected output:

```text
magic=CDB1 version=1 flags=1 timestamp=1735689600 entries=3
```

The Run button executes this in a remote Rust playground and needs network access.
`mdbook test` compiles and runs it locally, so the book's automated check does not depend
on the browser.

## Lab

Run these steps from the repository root. You will decode the header by hand, then confirm
each field in ImHex.

1. Dump the first 64 bytes.

   ```bash
   xxd -g1 -l 64 src/assets/samples/cdb-v1.cdb
   ```

   Expected output:

   ```text
   00000000: 43 44 42 31 01 00 01 00 80 85 74 67 00 00 00 00  CDB1......tg....
   00000010: 03 00 00 00 06 00 70 6c 61 79 65 72 01 64 00 00  ......player.d..
   00000020: 00 04 00 6d 6f 64 65 02 08 00 63 61 6d 70 61 69  ...mode...campai
   00000030: 67 6e 04 00 73 65 65 64 03 04 00 00 00 de ad be  gn..seed........
   ```

2. Fill in the header yourself. For each row in the walkthrough table, write the offset,
   width, raw bytes and value. Do not skip the timestamp; it is the first 64-bit field.

3. Check the timestamp in UTC.

   ```bash
   date -u -d @1735689600
   ```

   Expected output:

   ```text
   Wed Jan  1 00:00:00 UTC 2025
   ```

4. Open the file in ImHex.

   ```bash
   imhex src/assets/samples/cdb-v1.cdb
   ```

   Select `0x00`–`0x13`. In the data inspector, set little-endian if needed and confirm
   `u16` at `0x04` is 1, `u16` at `0x06` is 1, `u64` at `0x08` is 1735689600 and `u32` at
   `0x10` is 3. Panel names differ slightly between ImHex releases.

5. At offset `0x1d`, inspect four bytes as a little-endian `u32`: it must be 100. Read the
   same bytes as big-endian and you get 1,677,721,600. Byte order is a format choice.

6. At `0x1c` the byte is `01`, the entry type. At `0x14` read the two-byte length 6 and
   the name `player`. You have decoded a complete entry without a parser.

## Checkpoint

1. What is `0x80` as an unsigned byte and as a signed byte?

   <details><summary>Answer</summary>
   Unsigned: 128. Signed two's complement: −128, because the top bit is set.
   </details>

2. The bytes `64 00 00 00` are read as a little-endian `u32`. What value is that, and what
   would the same bytes mean big-endian?

   <details><summary>Answer</summary>
   Little-endian: 100. Big-endian: `0x64000000`, which is 1,677,721,600.
   </details>

3. Why is the CDB1 header 20 bytes rather than the size of a padded C struct?

   <details><summary>Answer</summary>
   CDB1 is packed: each field follows the previous one, with no compiler alignment
   padding. A C struct with the same fields could be larger.
   </details>

4. What does the eight-byte sequence at `0x08` represent, and why can it not be read as a
   `u32`?

   <details><summary>Answer</summary>
   A Unix timestamp, 1735689600 (2025-01-01 UTC). Reading only four bytes truncates the
   high bytes and gives a different time.
   </details>

5. `0x3f800000` is a 32-bit word. What is it as a float, and what is it as an unsigned
   integer?

   <details><summary>Answer</summary>
   As an IEEE-754 float it is 1.0. As an unsigned integer it is 1,065,353,216.
   </details>

## Troubleshooting

### `xxd` is not installed

Use `od -Ax -tx1z -N 64 src/assets/samples/cdb-v1.cdb`, or install the package that
provides `xxd` (`vim-common` on Debian/Ubuntu, `vim` on Arch). The byte values are the
same; only the formatting differs.

### The data inspector shows a different number than the table

Check the selected width, the signedness and the endianness. Selecting four bytes but
reading them as a `u16`, or leaving the inspector in big-endian mode, changes the result.
Re-select exactly the offsets shown in the walkthrough and compare the raw bytes first.

### The timestamp is wrong or negative

The usual cause is reading four bytes instead of eight, or interpreting the value as a
signed 32-bit integer. Select `0x08`–`0x0f` as a `u64`, and remember that `date -d @...`
uses local time while `date -u -d @...` prints UTC.

## Further reading

- [ImHex documentation](https://docs.werwolv.net/) — the data inspector, hex view and
  Pattern Language reference.
- [WerWolv: file format reverse engineering](https://werwolv.net/posts/file_format_reverse_engineering/)
  — a practical account of turning bytes into a format description.
- [Intel Software Developer Manuals](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html)
  — the authoritative reference for integer and floating-point representations.
