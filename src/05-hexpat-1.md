# Pattern Language I

> Week 2 · ~90 min · Prerequisites: [ImHex as a Workspace](04-imhex-tour.md)

## What you will learn

- Declare binary structures with the Pattern Language's integer, character, and boolean types.
- Control byte order with `#pragma endian` instead of mentally swapping bytes.
- Model flags, choices, and overlapping interpretations with bitfields, enums, and unions.
- Place a pattern at a file offset and export computed values for the data view and JSON output.

## Why it matters

A hex editor shows you bytes; a pattern tells ImHex what those bytes *mean*. Once you can describe a header as a struct, every field gets a name, a type, an offset, and a readable value, and the editor becomes a live parser instead of a wall of hex. The same description can be run headlessly with `imhex --pl format`, which turns your understanding into an automated check. This chapter builds that skill on the smallest real structure in the course, the 20-byte header of the synthetic CDB container. Everything later — ELF, PNG, PE, network frames — is the same idea with more fields.

## Background

The Pattern Language is a small declarative language interpreted by ImHex. A pattern file is not a program that edits the file; it is a description that ImHex evaluates against a provider (a file, a memory region, a process) to build a tree of named values. Evaluation is read-only. When a length or offset is wrong, the pattern fails with a runtime error rather than corrupting anything.

The scalar types you need first are `u8`, `u16`, `u32`, `u64` for unsigned integers, `s8` through `s64` for signed ones, `float` and `double` for IEEE-754 values, `char` for a single byte treated as a character, and `bool`. There is also `padding[n]` for skipping bytes you do not want to display. The language uses C-like declarations: a type, a name, a semicolon.

```text
u32 entry_count;
char magic[4];
u8 reserved[7];
```

Declarations do not insert alignment padding. If a format has three bytes and then a `u32`, you must write the three bytes explicitly; ImHex will not silently align the next field to a four-byte boundary. This is a feature: file formats are byte-exact, and so is the parser.

Byte order is set with a pragma that applies from that point onward in the file:

```text
#pragma endian little
```

Use `big` for network-order data. The default is the host's native order, which makes patterns non-portable; always write the pragma explicitly. A struct groups declarations and gives them one name:

```text
struct CdbHeader {
    char magic[4];
    u16 version;
    u16 flags;
    u64 timestamp;
    u32 entry_count;
};
```

Arrays use `type name[count]`. The count can be a constant, another parsed field, or an expression. A struct declaration only defines a type; to make ImHex read bytes you must *place* it with `@`:

```text
CdbHeader header @ 0x00;
```

The placed variable becomes the root of the pattern tree. Its name is what appears in the data view and in JSON produced by the CLI, so choose a stable name such as `header` or `data`.

Three more constructs make the language expressive. A **bitfield** splits an integer into named bit ranges:

```text
bitfield CdbFlags {
    sorted   : 1;
    reserved : 15;
};
```

An **enum** maps numbers to names and is declared with its underlying type:

```text
enum EntryType : u8 {
    U32    = 1,
    String = 2,
    Blob   = 3
};
```

A **union** overlays several interpretations on the same bytes, which is useful when a four-byte field might be an integer or a float:

```text
union Number {
    u32 as_u32;
    float as_f32;
};
```

Finally, attributes in double brackets change how a value is treated. `[[hidden]]` keeps a value out of the data view while still allowing expressions to use it — handy for a raw byte slice used only for a checksum. `[[export]]` forces a computed value into the exported tree even though it does not consume bytes. Both appear in the reference CDB parser you will meet again in [Chapter 8](08-cdb-lab.md).

## Walkthrough

Take the first 20 bytes of `src/assets/samples/cdb-v1.cdb`:

```text
00000000  43 44 42 31  01 00  01 00  80 85 74 67  |CDB1......tg|
00000010  00 00 00 00  03 00 00 00                 |........|
```

Reading it as a table:

| Offset | Size | Field | Bytes | Value |
|---|---|---|---|---|
| `0x00` | 4 | `magic` | `43 44 42 31` | `"CDB1"` |
| `0x04` | 2 | `version` | `01 00` | 1 |
| `0x06` | 2 | `flags` | `01 00` | 1 |
| `0x08` | 8 | `timestamp` | `80 85 74 67 00 00 00 00` | 1735689600 |
| `0x10` | 4 | `entry_count` | `03 00 00 00` | 3 |

The timestamp is the interesting one. Little-endian means the least significant byte comes first, so `80 85 74 67` is `0x67748580`, and the upper four bytes are zero. In decimal that is 1735689600, the Unix time for 2025-01-01 00:00:00 UTC. If you forget the endian pragma on a big-endian machine, you will see a very different number.

Describe the header with a struct:

```text
#pragma endian little

struct CdbHeader {
    char magic[4];
    u16 version;
    u16 flags;
    u64 timestamp;
    u32 entry_count;
};

CdbHeader header @ 0x00;
```

After compiling, the data view shows five rows. Selecting `header.timestamp` jumps the hex view to offset `0x08` and highlights eight bytes. That link between a named field and its bytes is the main reason to use patterns at all.

The `flags` field is a 16-bit integer, but the format defines only bit 0: "entries are sorted". You can express that with a bitfield placed over the same offset:

```text
bitfield CdbFlags {
    sorted   : 1;
    reserved : 15;
};

CdbFlags flags @ 0x06;
```

Both `header.flags` and `flags` read the same two bytes. The first is convenient when you want the raw value; the second documents the bit layout. For a computed boolean, an ordinary expression is clearer:

```text
bool sorted = (header.flags & 0x0001) != 0 [[export]];
```

This is also a good place to see `[[hidden]]` and `[[export]]` together. Suppose you want to keep the four magic bytes available as raw bytes for a later comparison but do not want a second row in the view:

```text
u8 magic_bytes[4] @ 0x00 [[hidden]];
bool is_cdb = magic_bytes[0] == 'C' && magic_bytes[1] == 'D' [[export]];
```

The hidden array is still evaluated and can be indexed; only its display is suppressed. The exported boolean appears in the tree even though it consumes no bytes.

Enums and unions round out the toolkit. An `EntryType` enum will make entry types readable instead of numeric. A union over the first player value at offset `0x1d` (`64 00 00 00`) shows both the integer 100 and the float interpretation of the same four bytes. Neither construct changes the file; they only change how you see it.

## Lab

Work from the repository root. The goal is a header-only pattern that you compile in the editor and then reproduce through the CLI.

1. Start ImHex and open `src/assets/samples/cdb-v1.cdb` with **File → Open File**. The exact menu label can vary slightly by release.
2. Open the **Pattern Editor** (it is a tab in the default layout). Create a new pattern and paste the `CdbHeader` definition plus the `CdbHeader header @ 0x00;` placement line shown above.
3. Add the `sorted` export line and compile the pattern with the editor's run control. If compilation fails, read the line and column in the error panel; the language is case-sensitive.
4. Select `header` in the pattern data view and confirm the values match the table from the walkthrough. Click `header.timestamp` and check that the hex view highlights offsets `0x08`–`0x0f`.
5. Now repeat the same parse headlessly. Write the pattern to `/tmp` so you do not add files to the repository:

```bash
cat > /tmp/cdb-header.hexpat <<'EOF'
#pragma endian little

struct CdbHeader {
    char magic[4];
    u16 version;
    u16 flags;
    u64 timestamp;
    u32 entry_count;
};

CdbHeader header @ 0x00;

bool sorted = (header.flags & 0x0001) != 0 [[export]];
EOF
rm -f /tmp/cdb-header.json
imhex --pl format -p /tmp/cdb-header.hexpat -i src/assets/samples/cdb-v1.cdb -f json -o /tmp/cdb-header.json
cat /tmp/cdb-header.json
```

Expected output, formatted here for readability:

```text
{
    "header": {
        "magic": "CDB1",
        "version": 1,
        "flags": 1,
        "timestamp": 1735689600,
        "entry_count": 3
    },
    "sorted": true
}
```

6. Change `version` in the pattern to `u8` and recompile. The fields after it shift by one byte, `timestamp` becomes nonsense, and `entry_count` no longer equals 3. This is the fastest way to feel why exact widths matter; undo the change afterwards.

The lab uses only the header. The `entry_count` claims three entries and 20 bytes later the entries begin, but a header parser deliberately stops at `0x14`. Reading the rest requires lengths and branches, which is the next chapter.

## Checkpoint

1. Why must `#pragma endian little` appear before the struct that reads multi-byte integers?
2. What timestamp would you expect from bytes `00 00 00 00 80 85 74 67` if the pragma said `big`?
3. `flags` is `0x0002`. Is `sorted` true or false, and why?
4. What is the difference between `[[hidden]]` and `[[export]]`?
5. Why does the header struct not need any padding fields?

<details><summary>Answer</summary>

1. The pragma changes how subsequent declarations interpret multi-byte integers. Putting it after the struct leaves the earlier fields at the default (host) endianness.
2. The bytes are the same 64-bit value with the opposite byte order; `0x0000000080857467`, or 2156229735. It is no longer the intended 2025 timestamp.
3. Only bit 0 is defined as `sorted`. `0x0002` sets bit 1, so `sorted` is false; the `reserved` field would show 1.
4. `[[hidden]]` suppresses display but keeps the value usable in expressions. `[[export]]` adds a computed value to the exported tree even though it occupies no bytes.
5. The CDB format packs fields with no alignment padding, and the Pattern Language never inserts implicit padding. Every byte is declared explicitly.

</details>

## Troubleshooting

**Values are byte-swapped and the magic looks fine.** You omitted `#pragma endian little` or placed it after the struct. The magic is a byte array, so it always looks correct; multi-byte integers are the tell.

**The pattern compiles but the data view is empty.** A struct definition alone does not read anything. Add a placement such as `CdbHeader header @ 0x00;`.

**`Unknown type` or `Expected ';'` on a line that looks correct.** The language is case-sensitive and requires semicolons after declarations. Check `u32` versus `U32`, and check that every struct member and every placement ends with `;`.

## Further reading

- [Pattern Language documentation](https://docs.werwolv.net/pattern-language)
- [ImHex repository](https://github.com/WerWolv/ImHex)
- [ImHex-Patterns collection](https://github.com/WerWolv/ImHex-Patterns)
