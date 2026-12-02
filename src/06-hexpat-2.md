# Pattern Language II

> Week 2 · ~90 min · Prerequisites: [Pattern Language I](05-hexpat-1.md)

## What you will learn

- Compute offsets with `addressof` and `$`, and place patterns at addresses held in variables.
- Parse variable-length data with dynamic arrays and `while` loops.
- Branch on earlier fields so one pattern handles multiple format versions.
- Factor repeated logic into functions and templates, using `std::mem`, `std::assert`, and `std::format`.

## Why it matters

Real formats are rarely a fixed sequence of fields. Strings carry their own length, records repeat until a count is exhausted, and a version number changes the layout of everything after it. A pattern that cannot express those rules can only describe toy headers. The CDB container deliberately has two entry layouts: version 1 and version 2 differ by a single inserted field, so every later field shifts. Handling both in one pattern is a small, self-contained exercise in the exact reasoning you will use for ELF sections, PNG chunks, and protocol frames. The same machinery — offsets, branches, loops, and computed values — is what makes a parser reusable instead of a one-off.

## Background

The Pattern Language evaluates declarations in order, and each declaration advances an implicit cursor. Two pieces of state are available while you write expressions: `$` is the current cursor offset, and `addressof(value)` returns the offset where a previously parsed value starts. `addressof` is how you delimit a region without hardcoding its length:

```text
u8 body[addressof(data.crc)] @ 0x00;
```

That declaration reads from offset zero up to (but not including) the trailer. It relies on `data.crc` having already been parsed when the expression is evaluated.

Values can also be placed at an offset computed earlier. This is the Pattern Language's version of an offset field, and it is safer than a raw pointer because it names the base explicitly:

```text
u32 entries_offset = 0x14 [[export]];
CdbEntry first @ entries_offset;
```

True pointer types exist too: `u32 *p : u32;` declares a pointer stored as a `u32`. Reading `p` follows the pointer, while `addressof(p)` gives the location of the pointer itself. Many file formats store offsets relative to a section or to the start of the file, and ImHex exposes `[[pointer_base]]` with `std::ptr` helpers for those cases. For this chapter, prefer an explicit offset variable in a pattern: it is easier to debug and does not depend on pointer-base defaults.

Dynamic arrays use an expression for the count: `char name[name_len];` reads exactly `name_len` bytes. When a format is terminated rather than counted, use a `while` condition inside the brackets. The standard library itself defines null-terminated strings this way:

```text
import std.mem;

struct CString {
    char chars[while(std::mem::read_unsigned($, 1) != 0x00)];
    u8 terminator;
};
```

`std::mem::read_unsigned(address, size)` reads a value without advancing the cursor. `$` moves as the array expands, so the condition checks each candidate byte. A wrong condition either stops early or runs to the end of the file and triggers an out-of-bounds error, so prefer counted arrays when the format gives you a count.

Conditionals inside a struct consume bytes only for the branch that is taken:

```text
if (version == 1) {
    EntryV1 entries[entry_count];
} else if (version == 2) {
    EntryV2 entries[entry_count];
}
```

The comparison is evaluated while parsing, using the value already read into `version`; it is not a runtime branch inside the target program. This distinction matters: the pattern describes two possible layouts of the same bytes, and picks one from the data itself.

Repeated logic can be factored out. A function is declared with `fn` and returns a value:

```text
fn has_tag(u16 tags, u16 bit) {
    return (tags & bit) != 0;
};
```

Templates parameterize a struct or function by type:

```text
struct Counted<T> {
    u16 count;
    T items[count];
};

Counted<u16> table @ 0x10;
```

Imports bring in the standard library. `std::mem` provides `read_unsigned`, `read_string`, `size`, and `find_string`; `std::assert` actually lives in `std::sys`, so an assertion needs `import std.sys;`; `std::format` lives in `std::io`. Assertions turn a structural assumption into a hard failure with your message instead of a confusing downstream parse. Formatting is useful for exported summary strings, for example `str summary = std::format("v{} n{}", data.version, data.entry_count);`.

## Walkthrough

The CDB v1 entry layout is:

```text
u16 name_len
char name[name_len]
u8 type                 1 = u32, 2 = string, 3 = blob
type 1: u32 value
type 2: u16 len; char value[len]
type 3: u32 len; u8 value[len]
```

Version 2 inserts `u16 tags` between the name and the type. Everything after that point shifts by two bytes, which is why a v1 parser run on a v2 file produces plausible-looking garbage: it reads the low byte of `tags` as the type and then interprets the value with the wrong width.

Start with an enum so the type field is readable, then define both entry structs. The branch on type is identical in both; only the `tags` field differs:

```text
#pragma endian little
import std.sys;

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
```

Note that the v1 struct has no `tags` member at all. Trying to unify them with an optional field would be wrong: in v1 the two bytes after the name are the type and the first value byte, not a tag.

The container then selects one array based on the version:

```text
struct CdbData {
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
};

CdbData data @ 0x00;
```

Add a guard before the container is used, so a malformed file fails with a useful message:

```text
std::assert(data.entry_count > 0, "container has no entries");
```

`addressof(data.entries)` now gives the offset of the first entry (20, or `0x14`) and `addressof(data.entries[1])` gives the second entry's start. Those addresses are computed from the actual parsed lengths, so they follow the data rather than a hardcoded table.

For a quick sanity check on names, you can assert on the first entry:

```text
std::assert(data.entries[0].name_len > 0, "first entry has an empty name");
```

Do not assert that the name equals `"player"` in a general parser; the same format is used by other files. Save exact-value checks for tests of a specific sample.

## Lab

The goal is a pattern that parses the entries of both `cdb-v1.cdb` and `cdb-v2.cdb`, with no CRC handling yet. Work from the repository root.

1. Combine the two walkthrough listings (entry structs, then `CdbData` and its placement) in `/tmp/cdb-entries.hexpat`. Keep the `std::assert` line.
2. Run it against version 1:

```bash
rm -f /tmp/cdb-v1.json
imhex --pl format -p /tmp/cdb-entries.hexpat -i src/assets/samples/cdb-v1.cdb -f json -o /tmp/cdb-v1.json
```

3. Inspect the entries with `jq`, which keeps the output readable:

```bash
jq -c '.data.entries[] | {name, type, value}' /tmp/cdb-v1.json
```

Expected:

```text
{"name":"player","type":"EntryType%3A%3AU32","value":100}
{"name":"mode","type":"EntryType%3A%3AString","value":"campaign"}
{"name":"seed","type":"EntryType%3A%3ABlob","value":[222,173,190,239]}
```

The enum values appear percent-encoded in the JSON (`EntryType%3A%3AU32` is `EntryType::U32`). The data view in the GUI shows the readable name.

4. Run the identical pattern against version 2, which has four entries because of `checksum`:

```bash
rm -f /tmp/cdb-v2.json
imhex --pl format -p /tmp/cdb-entries.hexpat -i src/assets/samples/cdb-v2.cdb -f json -o /tmp/cdb-v2.json
jq -c '.data.entries[] | {name, tags, type, value}' /tmp/cdb-v2.json
```

Expected:

```text
{"name":"player","tags":1,"type":"EntryType%3A%3AU32","value":250}
{"name":"mode","tags":2,"type":"EntryType%3A%3AString","value":"arena"}
{"name":"seed","tags":0,"type":"EntryType%3A%3ABlob","value":[1,2,3,4,5]}
{"name":"checksum","tags":4,"type":"EntryType%3A%3AU32","value":3735928559}
```

5. Deliberately break it: change the v2 branch to `EntryV1 entries[entry_count]` and rerun. The first name survives, but its type and value are misread and later entries are nonsense. Restore the correct branch.
6. Add `import std.io;` at the top, then an exported summary string after the placement:

```text
str summary = std::format("CDB v{} with {} entries", data.version, data.entry_count) [[export]];
```

Recompile and confirm the JSON contains `summary` alongside `data`. Spaces are percent-encoded in JSON, so expect `CDB%20v1%20with%203%20entries`.

The pattern stops after the last entry; the four-byte CRC trailer is still unparsed. That is intentional — the next chapter computes it.

## Checkpoint

1. Why can one struct not parse both CDB versions without a conditional?
2. What does `addressof(data.entries[1])` return, and what determines it?
3. When should you use a `while` array instead of a counted array?
4. Where is `std::assert` defined, and what import does it need?
5. What happens to the pattern when an assertion condition is false?

<details><summary>Answer</summary>

1. Version 2 inserts `u16 tags` after the name, shifting the type and value fields by two bytes. A parser without a version branch reads the wrong offsets.
2. It returns the file offset where the second entry starts, computed from the header and the actual encoded lengths of earlier entries; for v1 it is 33 (`0x21`).
3. When the format marks the end with a terminator rather than giving a count, such as a NUL-terminated string. A counted array is safer when a count is available.
4. It is in the `std::sys` module, so the pattern needs `import std.sys;`. `std::mem` is a different module.
5. Evaluation fails with a pattern error containing your message; no JSON output file is produced and the data view shows the error instead of a tree.

</details>

## Troubleshooting

**`Cannot call unknown function 'std::assert'`.** Add `import std.sys;` at the top. The function is not part of `std::mem`, even though both are commonly used together.

**Version 2 parses with garbage names after the first entry.** You used `EntryV1` for a v2 file, or forgot the `u16 tags;` member. The first entry often survives because the tag is small; the misalignment appears in the next name length.

**`Array expanded past end of the data`.** A length field was interpreted at the wrong offset, or the file is truncated. Check the branch taken and the values of `name_len`/`value_len`; do not silence the error by shrinking the array.

## Further reading

- [Pattern Language documentation](https://docs.werwolv.net/pattern-language)
- [ImHex-Patterns collection](https://github.com/Werwolv/ImHex-Patterns)
- [ImHex repository](https://github.com/Werwolv/ImHex)
