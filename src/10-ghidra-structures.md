# Recovering Structures and Contracts

> Week 3 · ~90 min · Prerequisites: [Ghidra Basics](09-ghidra.md)

## What you will learn

- Create structure data types in Ghidra and apply them to a heap buffer.
- Give functions accurate signatures using the System V AMD64 convention.
- Use call graphs and stack-frame views to separate parser logic from boilerplate.
- Document a parser’s observable contract from source and disassembly.

## Why it matters

A decompiler without types is barely better than annotated disassembly. Once a buffer is typed as a pointer to a structure, expressions such as `*(uint *)(param_1 + 0x10)` become `header->entry_count`, and the parser becomes readable. Recovering the contract is equally important: what a function promises about its command line, file layout, errors, output, and checksum coverage. That contract is what lets you write a compatible parser or test someone else’s. This chapter uses the CDB reader because its source is available to verify your conclusions, but the workflow applies to unknown binaries.

## Background

### Symbols, DWARF, and renaming

`labs/build/cdb_tool` is built with debug information and is not stripped, so its symbol table still contains `read_u16`, `read_u32`, and `crc32_ieee`; Ghidra’s DWARF analyzer may also import types and variable names. That makes this lab easier than a stripped release. Do not assume it will happen again. Verify names against behaviour, rename `FUN_...` functions when symbols are gone, and create types from the byte layout rather than trusting a recovered header.

### Structures and packing

CDB is packed: every field starts immediately after the previous one. A normal x86-64 compiler would insert padding before the 64-bit timestamp and the 32-bit count; CDB does not. Set the Ghidra structure’s packing/alignment to 1 (the editor may label it “Packed”), then check the field offsets. If `timestamp` appears at `0x10` instead of `0x08`, packing is wrong and everything after it is shifted.

```text
struct CDBHeader {          // 20 bytes, packed, little-endian
    char magic[4];          // 0x00  "CDB1"
    u16  version;           // 0x04
    u16  flags;             // 0x06
    u64  timestamp;         // 0x08
    u32  entry_count;       // 0x10
};                          // end   0x14
```

Entries are variable-length. Version 1 is:

```text
u16 name_len;
char name[name_len];
u8  type;                   // 1 = u32, 2 = string, 3 = blob
type 1: u32 value;
type 2: u16 len; char value[len];
type 3: u32 len; u8 value[len];
```

Version 2 inserts `u16 tags` after the name and before the type. Everything is little-endian, strings are UTF-8 without a NUL terminator, and the trailer is a `u32` CRC32 over all preceding bytes.

Ghidra cannot express a general variable-length field. Use a header structure plus an entry prefix, create a one-off entry structure with the actual `name_len` for the entry you are studying, or use a trailing flexible array if your version supports it. Never model `name` as `char[128]`: it overlaps the type and value and never matches the file.

### The System V AMD64 calling convention

Integer and pointer arguments go in `RDI`, `RSI`, `RDX`, `RCX`, `R8`, and `R9`; the return value is in `RAX`. Callee-saved registers include `RBX`, `RBP`, and `R12`–`R15`; the stack is 16-byte aligned at a call. For this binary:

- `read_u32(const unsigned char *p)` takes `p` in `RDI`, returns in `EAX`.
- `read_u16(const unsigned char *p)` does the same with a 16-bit result.
- `crc32_ieee(const unsigned char *data, size_t len)` takes `data` in `RDI`, `len` in `RSI`, returns in `EAX`.
- `main(int argc, char **argv)` takes `argc` in `EDI`, `argv` in `RSI`.

If a recovered signature has the wrong argument count, the decompiler shows reads from uninitialised registers or drops an argument the body clearly uses.

### The parser contract

- Invocation: `cdb_tool read <file.cdb>`.
- Exit status: 0 success, 1 I/O or parse failure, 2 usage error.
- Header: `CDB1 version=<n> flags=<n> entries=<n> timestamp=<n>`.
- Entries: `name u32 value`, `name str text`, or `name blob HEX`; v2 appends ` tags=<n>`.
- Trailer: `crc=0x<8 hex> ok` or `crc=0x<8 hex> BAD`.
- Bounds: files under 24 bytes, names of 128 bytes or more, unknown types, truncation, and a missing trailer are errors.
- Checksum: little-endian stored CRC over bytes `[0, trailer_offset)`.

Changing an entry value without recomputing the trailer yields `BAD` even though every field still decodes.

## Walkthrough

### Read the evidence

```bash
nm -S -C labs/build/cdb_tool | grep -E ' (read_u16|read_u32|crc32_ieee|main)$'
```

Expected on this build (addresses and sizes vary):

```text
00000000004012aa 0000000000000073 t crc32_ieee
000000000040131d 0000000000000884 T main
0000000000401283 0000000000000027 t read_u16
0000000000401236 000000000000004d t read_u32
```

Lowercase `t` means local symbols; they are still in the symbol table. `read_u32` is a little-endian load, byte 0 low and byte 3 shifted by 24. `read_u16` does the same with two bytes. `crc32_ieee` implements the reflected polynomial `0xEDB88320`, starts at `0xFFFFFFFF`, and complements the result. `main` is large because it contains the parser and every bounds check. Its frame reserves `0x100` bytes, with a stack canary at `rbp-0x8` from `%fs:0x28`, a 128-byte name buffer, and pointer and length locals. Exact offsets vary, but the shape is stable.

### Import and orient

Import `labs/build/cdb_tool` into the project, run auto-analysis, and open it. Find `read_u32` in the Symbol Tree. If it is named, click it; if it is `FUN_...`, rename it and set its signature. Ghidra’s output should resemble:

```text
uint read_u32(byte *param_1)
{
  return (uint)param_1[3] << 0x18 | (uint)param_1[2] << 0x10 |
         (uint)param_1[1] << 8 | (uint)param_1[0];
}
```

If you see four loads but the return type is `undefined4`, edit the signature to return `uint32_t`. Set `read_u16` similarly, and set `crc32_ieee(byte *data, uint len)`. Either `uint` or `size_t` is acceptable for the length as long as both arguments are used.

### Rebuild the header type

In the Data Type Manager, create a structure named `CDBHeader` with the five fields, packing 1, and the offsets shown above. In `main`, find the variable holding the `malloc` result, retype it as `CDBHeader *`, and confirm the decompiler shows `pCdbHeader->entry_count` instead of `*(uint *)(buf + 0x10)`. If it stays `void *`, retype the variable or add a cast; this is an annotation, not a patch.

### Model one entry

In `cdb-v1.cdb`, the first entry begins at `0x14`. Read the `u16` name length, the name, and the type: `player`, type 1, value `100`. Create a packed `CDBEntryV1` with the actual 6-byte name and apply it at `0x14`. Repeat for the second entry at its own offset; its name length and type differ. For `cdb-v2.cdb`, create a variant with `tags` after the name, which shifts the type and value by two bytes.

### Call graph and stack

Open the function call graph from `main`’s context menu (Ghidra 11 labels it **Function Call Graph**; the submenu varies). This build has five static call sites to `read_u16`, four to `read_u32`, and one to `crc32_ieee`. These are call sites, not executions; loops run them more often. Open `main`’s stack frame and identify the canary, the name buffer, and the locals for size, position, count, and the file pointer.

## Lab

Work from the repository root.

1. Build and inspect the symbols.

   ```bash
   make labs
   file labs/build/cdb_tool
   nm -S -C labs/build/cdb_tool | grep -E ' (read_u16|read_u32|crc32_ieee|main)$'
   ```

   Expected: `ELF 64-bit ... with debug_info, not stripped` and the four symbol lines.

2. Observe the parser on both versions.

   ```bash
   ./labs/build/cdb_tool read src/assets/samples/cdb-v1.cdb
   ./labs/build/cdb_tool read src/assets/samples/cdb-v2.cdb
   ```

   Expected for v1:

   ```text
   CDB1 version=1 flags=1 entries=3 timestamp=1735689600
   player u32 100
   mode str campaign
   seed blob DEADBEEF
   crc=0x288E03D8 ok
   ```

   Expected for v2:

   ```text
   CDB1 version=2 flags=1 entries=4 timestamp=1767225600
   player u32 250 tags=1
   mode str arena tags=2
   seed blob 0102030405 tags=0
   checksum u32 3735928559 tags=4
   crc=0xB0A46B7A ok
   ```

3. Import `cdb_tool` into Ghidra and run auto-analysis.

4. Find `read_u32`, `read_u16`, `crc32_ieee`, and `main`. Rename only those shown as `FUN_...`; verify the names already imported instead of blindly renaming.

5. Set the signatures listed above and confirm the decompiler uses both `crc32_ieee` arguments.

6. Create packed `CDBHeader` with fields at `0x00`, `0x04`, `0x06`, `0x08`, and `0x10`, and apply it to the `malloc` buffer. Confirm `entry_count` at `+0x10`.

7. At `0x14`, create a packed `CDBEntryV1` for `player` (name length 6, type 1, value 100). Repeat for the second entry. For v2, create `CDBEntryV2` with the `tags` field and apply it to its first entry.

8. Open `main`’s call graph and count call sites. Open the stack frame and identify the canary, name buffer, and two scalar locals.

9. Record the contract: invocation, exit codes, output grammar, version difference, bounds checks, and CRC coverage. Add why editing a value without fixing the trailer prints `BAD`.

## Checkpoint

1. What is the size of `CDBHeader`, and where does `entry_count` start?

<details><summary>Answer</summary>
The header is 20 bytes (`0x14`). `entry_count` starts at `0x10`, after the timestamp at `0x08`.
</details>

2. Why must the Ghidra structure be packed, and what symptom shows it is not?

<details><summary>Answer</summary>
CDB has no padding, but Ghidra’s default alignment may pad before the 64-bit timestamp and the count. If `timestamp` lands at `0x10` or `entry_count` is not at `0x10`, packing is wrong and later fields are shifted.
</details>

3. Which registers hold `crc32_ieee(data, len)`, and where is the result returned?

<details><summary>Answer</summary>
`data` is in `RDI`, `len` in `RSI`, and the 32-bit result is returned in `EAX`.
</details>

4. How does a v2 entry differ, and why is one structure not enough?

<details><summary>Answer</summary>
Version 2 adds `u16 tags` after the name and before the type, shifting the type and value by two bytes. A fixed structure cannot describe both versions without a version branch.
</details>

5. What range does the CRC cover, and in what byte order is it stored?

<details><summary>Answer</summary>
It covers bytes from 0 up to the trailer offset, and the stored `u32` is little-endian. Any covered byte changed without recomputing the CRC makes the parser print `BAD`.
</details>

## Troubleshooting

**The decompiler still shows raw offsets after you create the structure.** The variable was not retyped, or it is a pointer to the wrong thing. Retype the `malloc` result as `CDBHeader *`, and refresh the decompiler. Do not edit the Listing bytes.

**Structure fields are shifted by four or eight bytes.** Packing is not 1, or the field order/types are wrong. Compare the editor offsets with the layout above, fix alignment, and re-apply the type; do not add dummy fields.

**A rename does not stick.** You may have renamed a variable or label rather than the function, or re-imported and discarded user symbols. Rename in the Symbol Tree and set the signature there; avoid re-running analysis with options that drop user definitions.

## Further reading

- [System V ABI on the OSDev wiki](https://wiki.osdev.org/System_V_ABI) — calling convention and stack rules.
- [Ghidra project site](https://ghidra-sre.org/) — CodeBrowser and data type documentation.
- [NationalSecurityAgency/ghidra on GitHub](https://github.com/NationalSecurityAgency/ghidra) — source and releases.
