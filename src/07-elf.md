# ELF Anatomy with ImHex

> Week 2 · ~90 min · Prerequisites: [Pattern Language II](06-hexpat-2.md)

## What you will learn

- Name every field in the 64-byte ELF64 header and locate it in the file.
- Explain the difference between program headers and section headers and when each is authoritative.
- Read symbols, relocations, and dynamic dependencies with `readelf`.
- Write an `elf-header.hexpat` pattern and cross-check its values against `readelf -h`.

## Why it matters

Every Linux executable you will analyze in this course is an ELF file. The header tells you the architecture, entry point, and where the segment and section tables live; those tables tell you where code and data sit in the file and in memory. Without that map, a disassembler address is just a number. Comparing `readelf` with a pattern teaches a habit for the rest of the course: never trust a single tool. When both agree on `e_machine`, `e_shoff`, and `e_shnum`, your parser and your understanding match the bytes.

## Background

An ELF64 file starts with a 16-byte identification block, `e_ident`, followed by fixed-width fields. The identification bytes are:

| Offset | Size | Meaning |
|---|---|---|
| `0x00` | 4 | magic `7f 45 4c 46` (`\x7fELF`) |
| `0x04` | 1 | class: 1 = 32-bit, 2 = 64-bit |
| `0x05` | 1 | data encoding: 1 = little-endian, 2 = big-endian |
| `0x06` | 1 | ELF version, currently 1 |
| `0x07` | 1 | OS/ABI, 0 = System V |
| `0x08` | 1 | ABI version |
| `0x09` | 7 | reserved padding |

The rest of the 64-byte header is:

| Field | Type | Meaning |
|---|---|---|
| `e_type` | `u16` | 2 = executable, 3 = shared object, 1 = relocatable |
| `e_machine` | `u16` | 62 = x86-64 |
| `e_version` | `u32` | ELF version, 1 |
| `e_entry` | `u64` | virtual address of the entry point |
| `e_phoff` | `u64` | file offset of the program header table |
| `e_shoff` | `u64` | file offset of the section header table |
| `e_flags` | `u32` | architecture-specific flags |
| `e_ehsize` | `u16` | size of this header, 64 |
| `e_phentsize` | `u16` | size of one program header entry |
| `e_phnum` | `u16` | number of program headers |
| `e_shentsize` | `u16` | size of one section header entry |
| `e_shnum` | `u16` | number of section headers |
| `e_shstrndx` | `u16` | index of the section-name string table |

**Program headers** describe the image the loader maps: segments such as `LOAD`, `INTERP`, and `DYNAMIC`, each with a file offset, virtual address, sizes, and permissions. **Section headers** describe the linker's view: `.text`, `.rodata`, `.data`, `.symtab`, `.rela.plt`, and so on. They are not one-to-one: one `LOAD` segment can cover several sections, and a program still runs with its section headers removed because the loader uses program headers. Analyze runtime behavior through segments; analyze layout and symbols through sections.

Section header entries are 64 bytes in ELF64: `sh_name` (offset into the name string table), `sh_type`, `sh_flags`, `sh_addr` (virtual address), `sh_offset` (file offset), `sh_size`, `sh_link`, `sh_info`, `sh_addralign`, and `sh_entsize`. The trap for ImHex work is the difference between `sh_addr` and `sh_offset`. ImHex addresses file bytes, so navigate to `sh_offset`; Ghidra shows virtual addresses such as `sh_addr`.

Symbols live in `.symtab` (all symbols, present only if not stripped) and `.dynsym` (symbols needed for dynamic linking). Each records a name offset, binding and type, section index, value, and size. Relocations in `.rela.dyn` and `.rela.plt` tell the loader which memory locations to patch and with what. `.dynamic` lists the interpreter's needs: string table, symbol table, hash table, and `NEEDED` libraries.

## Walkthrough

Start with the real header of the lab binary:

```bash
readelf -h labs/build/hello_O0
```

```text
ELF Header:
  Magic:   7f 45 4c 46 02 01 01 00 00 00 00 00 00 00 00 00
  Class:                             ELF64
  Data:                              2's complement, little endian
  Version:                           1 (current)
  OS/ABI:                            UNIX - System V
  ABI Version:                       0
  Type:                              EXEC (Executable file)
  Machine:                           Advanced Micro Devices X86-64
  Version:                           0x1
  Entry point address:               0x401040
  Start of program headers:          64 (bytes into file)
  Start of section headers:          14912 (bytes into file)
  Flags:                             0x0
  Size of this header:               64 (bytes)
  Size of program headers:           56 (bytes)
  Number of program headers:         15
  Size of section headers:           64 (bytes)
  Number of section headers:         37
  Section header string table index: 36
```

The bytes confirm the fields: `02` at offset 4 is ELF64, `01` at offset 5 is little-endian, `3e 00` at `0x12` is machine 62, `e_entry` is `0x401040`, `e_shoff` is 14912, `e_phnum` is 15, and `e_shnum` is 37.

The reference pattern mirrors the header exactly:

```text
#pragma endian little

struct ElfHeader {
    char magic[4];
    u8 elf_class;
    u8 data_encoding;
    u8 version;
    u8 osabi;
    u8 abi_version;
    u8 reserved[7];
    u16 e_type;
    u16 e_machine;
    u32 e_version;
    u64 e_entry;
    u64 e_phoff;
    u64 e_shoff;
    u32 e_flags;
    u16 e_ehsize;
    u16 e_phentsize;
    u16 e_phnum;
    u16 e_shentsize;
    u16 e_shnum;
    u16 e_shstrndx;
};

ElfHeader data @ 0x00;
```

The name `data` matters for the CLI because it becomes the JSON root. One subtlety: ImHex URL-encodes strings in JSON. The magic renders as `"%7FELF"` rather than `"\u007fELF"`, and section names with NUL bytes can look strange. For assertions, prefer numeric fields such as `e_machine == 62`, `e_shnum == 37`, or `e_ehsize == 64`.

Now look at the tables. The section header table starts at 14912 and has 37 entries of 64 bytes, so it ends at 14912 + 2368 = 17280, exactly the file size. Index 36 is the section-name string table:

```bash
readelf -S labs/build/hello_O0 | grep -E 'There are|\.(text|rodata|data|bss|rela|dynsym|dynstr)'
```

```text
There are 37 section headers, starting at offset 0x3a40:
  [ 4] .dynsym           DYNSYM           00000000004003e8  000003e8
  [ 5] .dynstr           STRTAB           0000000000400478  00000478
  [ 8] .rela.dyn         RELA             0000000000400538  00000538
  [ 9] .rela.plt         RELA             0000000000400598  00000598
  [12] .text             PROGBITS         0000000000401040  00001040
  [14] .rodata           PROGBITS         0000000000402000  00002000
  [25] .data             PROGBITS         0000000000404008  00003008
  [26] .bss              NOBITS           0000000000404018  00003018
```

`.text` is at virtual address `0x401040` but file offset `0x1040`; the `LOAD` segment maps file offset `0x1000` to virtual address `0x401000`. `.data` similarly maps `0x3008` to `0x404008`. `.bss` is `NOBITS`: it occupies memory but has no file bytes to bookmark.

Program headers show the loader's view:

```bash
readelf -l labs/build/hello_O0 | head -20
```

```text
Elf file type is EXEC (Executable file)
Entry point 0x401040
There are 15 program headers, starting at offset 64

Program Headers:
  Type           Offset             VirtAddr           PhysAddr
                 FileSiz            MemSiz              Flags  Align
  PHDR           0x0000000000000040 0x0000000000400040 0x0000000000400040
                 0x0000000000000348 0x0000000000000348  R      0x8
  INTERP         0x00000000000003ac 0x00000000004003ac 0x00000000004003ac
                 0x000000000000001c 0x000000000000001c  R      0x1
      [Requesting program interpreter: /lib64/ld-linux-x86-64.so.2]
  LOAD           0x0000000000000000 0x0000000000400000 0x0000000000400000
                 0x00000000000005b0 0x00000000000005b0  R      0x1000
  LOAD           0x0000000000001000 0x0000000000401000 0x0000000000401000
                 0x0000000000000159 0x0000000000000159  R E    0x1000
  LOAD           0x0000000000002000 0x0000000000402000 0x0000000000402000
                 0x0000000000000208 0x0000000000000208  R      0x1000
  LOAD           0x0000000000002de8 0x0000000000403de8 0x0000000000403de8
```

Four `LOAD` segments are typical for a small non-PIE executable: headers, executable code, read-only data, and writable data. `R E` contains `.text`; `R` contains `.rodata`; `RW` contains `.data`, `.bss`, and the dynamic tables.

Symbols and relocations explain dynamic linking. `puts` is an undefined dynamic symbol resolved through the procedure linkage table:

```bash
readelf -s labs/build/hello_O0 | grep -E 'main$|puts@'
```

```text
     3: 0000000000000000     0 FUNC    GLOBAL DEFAULT  UND puts@GLIBC_2.2.5 (3)
    21: 0000000000000000     0 FUNC    GLOBAL DEFAULT  UND puts@GLIBC_2.2.5
    32: 0000000000401136    21 FUNC    GLOBAL DEFAULT   12 main
```

The corresponding jump-slot relocation is in `.rela.plt`:

```bash
readelf -r labs/build/hello_O0 | grep -A3 '\.rela\.plt'
```

```text
Relocation section '.rela.plt' at offset 0x598 contains 1 entry:
  Offset          Info           Type           Sym. Value    Sym. Name + Addend
000000404000  000300000007 R_X86_64_JUMP_SLO 0000000000000000 puts@GLIBC_2.2.5 + 0
```

At load time the linker writes the resolved address of `puts` into `0x404000`; `readelf -d` shows the `NEEDED` entry naming `libc.so.6`.

## Lab

Work from the repository root. The goal is to run the reference header pattern, match it against `readelf`, and bookmark three sections in ImHex.

1. Save `readelf -h labs/build/hello_O0` and note `e_shoff`, `e_shnum`, `e_shentsize`, and `e_entry`; compare them in step 3.
2. Open `labs/build/hello_O0` in ImHex, open the Pattern Editor, paste `solutions/patterns/elf-header.hexpat` into a new pattern, and compile it. The full text is the walkthrough listing.
3. Run the same pattern headlessly and print the fields that matter:

```bash
rm -f /tmp/elf.json
imhex --pl format -p solutions/patterns/elf-header.hexpat -i labs/build/hello_O0 -f json -o /tmp/elf.json
jq '.data | {e_type, e_machine, e_entry, e_phoff, e_phnum, e_shoff, e_shnum, e_shentsize, e_shstrndx}' /tmp/elf.json
```

Expected:

```text
{
  "e_type": 2,
  "e_machine": 62,
  "e_entry": 4198464,
  "e_phoff": 64,
  "e_phnum": 15,
  "e_shoff": 14912,
  "e_shnum": 37,
  "e_shentsize": 64,
  "e_shstrndx": 36
}
```

`4198464` is `0x401040`, the entry point. `e_shoff + e_shnum * e_shentsize` is 17280, the file size.

4. In the hex view, jump to file offset `0x1040` (`.text`), select a few bytes, and add a bookmark named `text`. The bookmark label and location vary by release; use the selection context menu or the bookmarks panel.
5. Repeat at `0x2000` for `.rodata` and `0x3008` for `.data`; `.bss` has no file bytes.
6. Confirm each bookmark against `readelf -S`; the `Offset` column, not `Address`, is what ImHex uses.

## Checkpoint

1. What do `e_shoff`, `e_shnum`, and `e_shentsize` let you compute, and what is that value here?
2. Why can a program run after its section headers are removed?
3. `.text` has virtual address `0x401040` and file offset `0x1040`. Which do you use in ImHex, and why?
4. Where do `puts` and `main` appear: `.dynsym`, `.symtab`, or both?
5. What does the `R_X86_64_JUMP_SLOT` relocation for `puts` accomplish?

<details><summary>Answer</summary>

1. The table's start offset, entry count, and entry size; it spans 14912 to 17280.
2. The loader uses program headers (`PT_LOAD`, `PT_DYNAMIC`, `PT_INTERP`) to map and link the image; section headers are not needed at runtime.
3. The file offset `0x1040`; ImHex addresses file bytes, while `0x401040` is the mapped virtual address.
4. `puts` is undefined in `.dynsym` because it resolves from `libc.so.6`; `main` is in `.symtab`. Stripping removes `.symtab`, not `.dynsym`.
5. It reserves a slot at `0x404000` that the linker fills with the resolved address; the PLT stub jumps through it.

</details>

## Troubleshooting

**The JSON magic is `%7FELF`, not `\u007fELF`.** ImHex percent-encodes strings in JSON. Do not assert on the escaped literal; assert on numeric fields such as `e_machine` or `e_shnum`.

**Pattern values disagree with `readelf`.** Confirm you are parsing the same file and the same header version. A 32-bit ELF has a different header layout even though the magic matches; check `elf_class` (2 means 64-bit) before trusting field offsets.

**`e_shnum` is 0 in a large binary.** ELF supports extended numbering: when the count exceeds 65535, the real count is stored in the first section header's `sh_size`. For the course binaries this does not occur, but do not assume a zero count means no sections.

## Further reading

- [ELF specification (gABI)](https://refspecs.linuxfoundation.org/elf/elf.pdf)
- [Pattern Language documentation](https://docs.werwolv.net/pattern-language)
- [ImHex repository](https://github.com/Werwolv/ImHex)
- [ImHex-Patterns collection](https://github.com/Werwolv/ImHex-Patterns)
