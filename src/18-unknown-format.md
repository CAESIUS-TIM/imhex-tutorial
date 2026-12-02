# Unknown Format Methodology

> Week 5 · ~90 min · Prerequisites: [Pattern Language III and the CDB Lab](08-cdb-lab.md)

## What you will learn

- Triage an unknown file with `file`, `wc`, `xxd`, entropy, and strings.
- Keep a hypothesis log that records evidence for and against each guess.
- Validate a suspected layout with arithmetic instead of one convincing hexdump.
- Express a decoded structure as a Pattern Language file and check it headlessly.

## Why it matters

Most files you meet in reverse engineering do not come with a specification. It is easy
to invent a plausible header, see numbers that look reasonable, and stop looking. The
expensive mistakes appear later, when a field is actually big-endian, a length covers the
payload but not the trailer, or an array has variable-size entries. A disciplined method
— triage, hypothesize, predict, test — catches those errors while the sample is small.
The same method scales from a 38-byte toy format to a multi-gigabyte container, because
every step produces a checkable claim rather than a story.

## Background

### Triage before structure

Start with cheap, independent measurements. `file` identifies known containers from
their magic bytes; for a custom format it often answers only `data`, which is normal.
`wc -c` bounds every offset and length. `xxd -g1` shows byte boundaries and ASCII in one
view. `strings -a` reveals text that may be field names, paths, or error messages.
Entropy summarizes predictability: values near 0 mean repetition, values near 8 mean
data close to uniform, common for compressed or encrypted regions. Entropy is a hint,
not proof.

Treat the first four bytes as a candidate magic and test whether they repeat across
samples of the same family. A magic that `file` does not know is exactly what you are
trying to identify.

### Keep a hypothesis log

One row per candidate field prevents you from falling in love with your first guess.

| Offset | Size | Candidate | Endianness | Evidence for | Evidence against | Test |
|---|---|---|---|---|---|---|
| 0x04 | 2 | width | little | 0x0040 = 64, fits pixel count | big-endian gives 16384 | decode pixels |
| 0x0A | 2 | palette count | little | 4 × 3 bytes fits before runs | — | check run indices |

Record rejected hypotheses too. "Bytes 0x04–0x05 cannot be a big-endian width because
the file is only 38 bytes" is useful evidence for the little-endian reading.

### Validate with arithmetic

A hypothesis becomes credible when independent quantities agree. For an image
container, decoded pixels should equal `width * height`, and the sum of run lengths
should equal that number. Palette indices must be below the palette count. The end of
the last run plus its terminator should equal the file size. A wrong layout usually
breaks at least one identity.

### Diff versions before guessing

When two versions exist, compare them. Bytes that stay identical are likely magic,
fixed headers, or shared string tables; regions that shift or change size are likely
variable-length fields. The two CDB samples show this: version and entry layout differ,
and the trailer moves accordingly. Diffing tells you where to look, but field types still
need validation.

### Endianness is a hypothesis

Little-endian is a reasonable first guess for a format found on Linux, but it is still a
guess. Read the same two bytes both ways and ask which value is physically possible. In
this sample, `40 00` is 64 as little-endian and 16384 as big-endian. A 16384-pixel-wide
image at height 32 needs 524288 pixels, while the four runs cover 2048, so the
little-endian reading wins before any pattern is written.

## Walkthrough

All commands run from the repository root.

```bash
file src/assets/samples/mystery.bin
wc -c src/assets/samples/mystery.bin
xxd -g1 src/assets/samples/mystery.bin
```

```text
src/assets/samples/mystery.bin: data
38 src/assets/samples/mystery.bin
00000000: 4d 59 53 54 40 00 20 00 08 01 04 00 00 00 00 ff  MYST@. .........
00000010: 00 00 00 ff 00 00 00 ff 00 02 00 00 02 01 00 02  ................
00000020: 02 00 02 03 00 00                                ......
```

Global entropy is a quick sanity check, not a field decoder.

```bash
python3 - <<'PY'
import collections, math
data = open("src/assets/samples/mystery.bin", "rb").read()
counts = collections.Counter(data)
entropy = -sum((n / len(data)) * math.log2(n / len(data)) for n in counts.values())
print(f"{len(data)} bytes, entropy {entropy:.3f} bits/byte")
PY
```

```text
38 bytes, entropy 2.641 bits/byte
```

Low entropy is consistent with a small palette and repeated run lengths. It argues
against a compressed or encrypted payload, but does not prove RLE.

The bytes support a concrete layout. `MYST` is the magic. At `0x04`, `40 00` reads as
64 little-endian; at `0x06`, `20 00` reads as 32. Byte `0x08` is `08`, a plausible
bits-per-pixel value, and `0x09` is `01`, flags. At `0x0A`, `04 00` gives a palette
count of four. Four RGB triples occupy `0x0C`–`0x17`: black `00 00 00`, red
`ff 00 00`, green `00 ff 00`, blue `00 00 ff`. That is 12 bytes, so the run stream
starts at `0x18`.

| Offset | Bytes | Reading |
|---|---|---|
| 0x00 | `4d 59 53 54` | magic `MYST` |
| 0x04 | `40 00` | width 64 (little-endian) |
| 0x06 | `20 00` | height 32 (little-endian) |
| 0x08 | `08` | bits per pixel 8 |
| 0x09 | `01` | flags (RLE in this sample) |
| 0x0A | `04 00` | palette count 4 |
| 0x0C–0x17 | 12 bytes | four RGB palette entries |
| 0x18–0x23 | 12 bytes | four runs, each `u16` length + `u8` index |
| 0x24–0x25 | `00 00` | zero-length terminator |

The run stream is self-consistent. Each entry is three bytes. The first is
`00 02 00` — length 512, index 0 — then `00 02 01`, `00 02 02`, `00 02 03`. Summing
gives `512 × 4 = 2048`, and `64 × 32 = 2048`. All indices are below the palette count,
and the next two zero bytes form a natural terminator.

The reference pattern makes those relationships explicit:

```text
#pragma endian little
import std.mem;

struct PaletteEntry {
    u8 r;
    u8 g;
    u8 b;
};

struct Run {
    u16 length;
    u8 palette_index;
};

struct Data {
    char magic[4];
    u16 width;
    u16 height;
    u8 bpp;
    u8 flags;
    u16 palette_count;
    PaletteEntry palette[palette_count];
    Run runs[while(std::mem::read_unsigned($, 2) != 0)];
    u8 terminator[2];
};

Data data @ 0x00;
```

`runs` reads a little-endian `u16` at the current offset `$`; a zero length stops the
array, after which the explicit terminator consumes the zero. Without that field the
pattern would stop at the right place but leave two bytes unexplained; with it, the
parsed size equals the file size.

## Lab

**Working directory:** repository root. Keep scratch output under `labs/build/`.

1. Run the triage commands. Write down the file size, first eight bytes, and any
   strings. Compute entropy and compare it with `tiny.png` (`4.288` bits/byte here).
   State what entropy rules in or out; do not conclude "compressed" from it alone.
2. Open `src/assets/samples/mystery.bin` in ImHex. Read `40 00` as both little- and
   big-endian with the byte-order control. Labels differ slightly by 1.38.x release.
   Bookmark `0x18`, where the run stream begins.
3. Write `labs/build/mystery-hypotheses.md` with at least magic, width, height, palette
   count, palette entry size, run entry size, and terminator. For each, record the
   evidence that changed your mind.
4. Create `solutions/patterns/mystery.hexpat` in your own copy, or compare your attempt
   with the committed reference above. The root object must be named `data` for the CLI
   JSON to match.
5. Run the pattern headlessly. ImHex refuses to overwrite an existing output file.

```bash
rm -f /tmp/mystery.json
imhex --pl format -p solutions/patterns/mystery.hexpat \
  -i src/assets/samples/mystery.bin -f json -o /tmp/mystery.json
python3 -m json.tool /tmp/mystery.json | head -40
```

```text
"magic": "MYST",
"width": 64,
"height": 32,
"bpp": 8,
"flags": 1,
"palette_count": 4,
"palette": [ { "r": 0, "g": 0, "b": 0 }, ... ],
"runs": [ { "length": 512, "palette_index": 0 }, ... ],
"terminator": [ 0, 0 ]
```

6. Validate the pixel count independently. This parser recomputes offsets from the
   bytes instead of importing the pattern.

```bash
python3 - <<'PY'
import struct
data = open("src/assets/samples/mystery.bin", "rb").read()
assert data[:4] == b"MYST"
width, height = struct.unpack_from("<HH", data, 4)
palette_count, = struct.unpack_from("<H", data, 10)
off = 12 + 3 * palette_count
runs = []
while True:
    length, = struct.unpack_from("<H", data, off)
    if length == 0:
        break
    runs.append((length, data[off + 2]))
    off += 3
pixels = sum(length for length, _ in runs)
print(f"width={width} height={height} palette={palette_count}")
print(f"runs={len(runs)} pixels={pixels} expected={width * height}")
assert pixels == width * height
assert all(index < palette_count for _, index in runs)
PY
```

```text
width=64 height=32 palette=4
runs=4 pixels=2048 expected=2048
```

## Checkpoint

1. What width would a big-endian reading of `0x04–0x05` produce, and why is it
   implausible?
2. Why does the first run start at `0x18`?
3. What arithmetic identities validate the four runs?
4. What does `flags = 1` suggest, and how would you test it?
5. Why is a zero-length run a good terminator here?

<details><summary>Answer</summary>
Big-endian gives 16384. One row at 8 bpp would need at least 16384 bytes, but the file
is 38 bytes and the runs cover only 2048 pixels.
</details>

<details><summary>Answer</summary>
The palette count is four and each RGB entry is three bytes, so the palette occupies
`4 × 3 = 12` bytes after the count field. The count ends at `0x0C`; the palette ends at
`0x18`.
</details>

<details><summary>Answer</summary>
Four runs of 512 sum to 2048, equal to `64 × 32`. Indices 0–3 are below the palette
count 4. Four three-byte runs plus the two-byte terminator end at byte 38.
</details>

<details><summary>Answer</summary>
It suggests RLE: a length and palette index per entry compactly describe 2048 pixels in
12 bytes. Test by decoding and checking the pixel total and index bounds; a raw-index
interpretation cannot fit in 38 bytes.
</details>

<details><summary>Answer</summary>
It avoids a separate count field and lets the parser stop naturally. If no zero appears
before end of file, the reader reports an out-of-bounds condition instead of inventing
runs.
</details>

## Troubleshooting

**`file` reports only `data`.** Expected for a custom magic. Confirm the first four bytes
are `4d 59 53 54` and continue with `xxd`.

**ImHex reports an out-of-bounds read while parsing `runs`.** The terminator is missing,
the file is truncated, or the run array started at the wrong offset. Check that the file
is 38 bytes, the palette count is 4, and bytes `0x24–0x25` are zero.

**The parsed width is 16384 or the palette is nonsense.** The pattern is reading
big-endian, or fields are misaligned. Put `#pragma endian little` at the top, confirm
field order, and compare offsets with the table above.

## Further reading

- [Reverse engineering a file format](https://werwolv.net/posts/file_format_reverse_engineering/)
- [ImHex Pattern Language documentation](https://docs.werwolv.net/pattern-language)
- [ImHex-Patterns repository](https://github.com/Werwolv/ImHex-Patterns)
