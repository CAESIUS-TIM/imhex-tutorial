# Appendix B: ELF and PE Field Map

> Reference · ~20 min · Prerequisites: [Chapter 7](../07-elf.md), [Chapter 12](../12-pe.md)

## What you will learn

- Walk the ELF64 and PE32+ headers field by field, including the offsets ImHex patterns use.
- Translate between file offsets, virtual addresses (VAs) and PE relative virtual addresses (RVAs).
- Read section permissions and imports in both formats without guessing from names alone.
- Recognise the facts baked into the course fixture `src/assets/labs/pe_hello.exe` and the ELF lab binary.

## Why it matters

A file-format parser is only as good as its field map. The ELF and PE headers are the two binaries you will meet for the rest of the course: `hello_O0` and the crackmes are ELF, while `pe_hello.exe` is the comparison case. Ghidra, ImHex, `readelf` and `objdump` all expose the same fields under different names. Knowing the offsets lets you verify a pattern against a hexdump instead of trusting a tool's summary.

## Background

### Two containers, one job

ELF is the Linux executable and object format. Its 64-byte file header points to a program header table (segments used by the loader) and a section header table (named sections used by linkers, debuggers and tools). Sections such as `.text`, `.rodata`, `.data` and `.bss` are views of the same bytes as the loadable segments.

PE is the Windows format. A DOS header with an `MZ` signature stores the offset of the real header at `e_lfanew` (`0x3C`). At that offset sits the `PE\0\0` signature, a 20-byte COFF header, an optional header (240 bytes for PE32+) and a table of 40-byte section headers. Data directories inside the optional header locate imports, exports, exceptions and the import address table.

### Addresses are not file offsets

An ELF section or segment carries a virtual address (`sh_addr`/`p_vaddr`). In a non-PIE executable that is the address you see at runtime; in a PIE or shared object the loader adds a slide. PE stores RVAs, which are offsets from the image base; the loader computes `VA = ImageBase + RVA`. To read bytes on disk you must convert the address through the section table.

## Walkthrough

Build the ELF and compare the two headers:

```bash
make labs
readelf -h labs/build/hello_O0
objdump -x src/assets/labs/pe_hello.exe | sed -n '1,40p'
```

The ELF output starts with `Magic: 7f 45 4c 46`, reports `Class: ELF64`, `Type: EXEC`, and an entry point near `0x401040` on this toolchain. The PE output reports `PE32+`, `ImageBase 0x140000000`, entry point RVA `0x1000`, and three sections. Addresses shift with compiler and linker versions; the field names and relationships do not.

The fixture is deliberately small: 2560 bytes, a PE header at `0x78`, three sections, and one import. Its PE pattern lives in `solutions/patterns/pe.hexpat`; the table below records what it should find.

## Reference tables

### ELF64 file header (64 bytes)

```text
0x00  e_ident[16]   7f 45 4c 46 | class | data | version | osabi | abiversion | pad[7]
0x10  e_type        u16         0x18 e_entry   u64
0x12  e_machine     u16         0x20 e_phoff   u64
0x14  e_version     u32         0x28 e_shoff   u64
0x30  e_flags       u32         0x34 e_ehsize  u16
0x36  e_phentsize   u16         0x38 e_phnum   u16
0x3a  e_shentsize   u16         0x3c e_shnum   u16
0x3e  e_shstrndx    u16
```

| Offset | Field | Meaning |
|---|---|---|
| `0x00` | `e_ident` | Magic, class (1=32-bit, 2=64-bit), data (1=little), version, OS ABI |
| `0x10` | `e_type` | 1 relocatable, 2 executable, 3 shared/PIE, 4 core |
| `0x12` | `e_machine` | 62 (`0x3e`) is x86-64 |
| `0x18` | `e_entry` | Virtual address of the first instruction |
| `0x20` | `e_phoff` | File offset of the program header table |
| `0x28` | `e_shoff` | File offset of the section header table |
| `0x34`–`0x3e` | sizes/counts/index | Entry sizes, counts, and the section-name string table index |

A program header is 56 bytes: `p_type` at `0x00`, `p_flags` at `0x04`, `p_offset` at `0x08`, `p_vaddr` at `0x10`, `p_paddr` at `0x18`, `p_filesz` at `0x20`, `p_memsz` at `0x28`, `p_align` at `0x30`. A section header is 64 bytes: `sh_name` at `0x00`, `sh_type` at `0x04`, `sh_flags` at `0x08`, `sh_addr` at `0x10`, `sh_offset` at `0x18`, `sh_size` at `0x20`, `sh_link` at `0x28`, `sh_info` at `0x2c`, `sh_addralign` at `0x30`, `sh_entsize` at `0x38`.

### PE32+ layout

```text
0x00   DOS header (64 bytes); e_lfanew at 0x3C
e_lfanew  "PE\0\0" (4 bytes)
+0x04  COFF header (20 bytes)
+0x18  Optional header (240 bytes for PE32+)
+0x18 + SizeOfOptionalHeader  Section headers (40 bytes each)
```

| Location | Field | Course fixture value |
|---|---|---|
| file offset `0x3c` | `e_lfanew` | `0x78` |
| `e_lfanew + 0x00` | PE signature | `50 45 00 00` (`PE\0\0`) |
| `e_lfanew + 0x04` | `Machine` | `0x8664` (x86-64) |
| `e_lfanew + 0x06` | `NumberOfSections` | 3 |
| `e_lfanew + 0x14` | `SizeOfOptionalHeader` | 240 (`0xf0`) |
| optional `+0x00` | `Magic` | `0x20b` (PE32+) |
| optional `+0x10` | `AddressOfEntryPoint` (RVA) | `0x1000` |
| optional `+0x18` | `ImageBase` (u64) | `0x140000000` |
| optional `+0x20` / `+0x24` | `SectionAlignment` / `FileAlignment` | `0x1000` / `0x200` |
| optional `+0x6c` | `NumberOfRvaAndSizes` | 16 |
| optional `+0x70` | data directories begin | import directory at RVA `0x200c`, size `0x28` |

A section header is 40 bytes: `Name[8]` at `0x00`, `VirtualSize` at `0x08`, `VirtualAddress` at `0x0c`, `SizeOfRawData` at `0x10`, `PointerToRawData` at `0x14`, then relocation/line-number fields and `Characteristics` at `0x24`. The fixture's sections:

| Section | Virtual address (RVA) | Raw pointer | Raw size | Role |
|---|---|---|---|---|
| `.text` | `0x1000` | `0x400` | `0x200` | code |
| `.rdata` | `0x2000` | `0x600` | `0x200` | import table and `"hello, pe"` |
| `.pdata` | `0x3000` | `0x800` | `0x200` | exception unwind data |

### Permissions

| Format | Flag | Value | Meaning |
|---|---|---|---|
| ELF section | `SHF_WRITE` | `0x1` | Writable at runtime |
| ELF section | `SHF_ALLOC` | `0x2` | Occupies memory in the process image |
| ELF section | `SHF_EXECINSTR` | `0x4` | Contains executable instructions |
| ELF segment | `PF_X` / `PF_W` / `PF_R` | `1` / `2` / `4` | Execute, write, read |
| PE section | `IMAGE_SCN_CNT_CODE` | `0x00000020` | Contains code |
| PE section | `IMAGE_SCN_MEM_EXECUTE` | `0x20000000` | Executable |
| PE section | `IMAGE_SCN_MEM_READ` | `0x40000000` | Readable |
| PE section | `IMAGE_SCN_MEM_WRITE` | `0x80000000` | Writable |

Names are hints, not permissions. A section called `.text` is executable only if its flags say so; a packer may put code in a writable section and change permissions at runtime.

### Address translation

For PE, find the section containing the RVA. If `VirtualAddress <= RVA < VirtualAddress + max(VirtualSize, SizeOfRawData)`, then:

```text
VA          = ImageBase + RVA
file_offset = PointerToRawData + (RVA - VirtualAddress)
```

For addresses below `SizeOfHeaders`, the file offset equals the RVA. ELF is easier for non-PIE files: `sh_offset` maps a section's `sh_addr` directly; for PIE and shared objects, subtract the load base before adding the file offset. ImHex shows both the provider offset and the interpreted address, so check which one a pattern is using.

### ELF versus PE, concept by concept

| Concept | ELF | PE |
|---|---|---|
| Magic | `7f 45 4c 46` at `0x00` | `MZ` at `0x00`, `PE\0\0` at `e_lfanew` |
| Bitness marker | `e_ident[4]`: 1 or 2 | Optional header magic: `0x10b` or `0x20b` |
| Machine | `e_machine` (`62` = x86-64) | `Machine` (`0x8664` = x86-64) |
| Entry point | `e_entry` (VA) | `AddressOfEntryPoint` (RVA) |
| Image base | Implied by `p_vaddr`; PIE relocates | `ImageBase` |
| Section table | `e_shoff`, 64-byte entries | after optional header, 40-byte entries |
| Loader view | Program headers (segments) | Sections plus data directories |
| Imports | `.dynsym`, `.dynstr`, `.rela.plt`, GOT/PLT | Import directory, ILT and IAT |
| Exports | `.dynsym` with `STB_GLOBAL` | Export directory |
| Relocations | `.rela.dyn`, `.rela.plt` | `.reloc` / base relocation directory |
| Symbols | `.symtab`, `.dynsym` | COFF symbol table (often stripped) |
| String table | `.shstrtab`, `.strtab`, `.dynstr` | No dedicated section; names are RVAs |
| TLS | `PT_TLS` segment, `.tdata`/`.tbss` | TLS data directory |

### Course fixture facts

| Fact | `src/assets/labs/pe_hello.exe` |
|---|---|
| Size | 2560 bytes (`0xa00`) |
| Format | PE32+, console, x86-64 |
| Entry point | RVA `0x1000` → VA `0x140001000` |
| Sections | `.text`, `.rdata`, `.pdata` |
| Import | `KERNEL32.dll!ExitProcess` |
| Embedded string | `hello, pe` in `.rdata` |
| Import directory | RVA `0x200c`, size `0x28` |
| IAT | RVA `0x2048`, size `0x10` |

The ELF side of the comparison is `labs/build/hello_O0`: `ET_EXEC`, x86-64, entry around `0x401040`, with `.text` executable and `.rodata` read-only. Use `readelf -SW` and `readelf -lW` for the authoritative values on your machine.

## Checkpoint

1. Where does PE store `e_lfanew`, and what is its value in the fixture?

<details><summary>Answer</summary>

At file offset `0x3c`; the fixture stores `0x78`, so the `PE\0\0` signature begins at `0x78`.

</details>

2. What virtual address does the fixture's entry point map to?

<details><summary>Answer</summary>

`ImageBase + AddressOfEntryPoint = 0x140000000 + 0x1000 = 0x140001000`.

</details>

3. The `.rdata` section has RVA `0x2000` and raw pointer `0x600`. What file offset holds RVA `0x200c`?

<details><summary>Answer</summary>

`0x600 + (0x200c - 0x2000) = 0x60c`. This is the import directory.

</details>

4. Which flags mark executable code in each format?

<details><summary>Answer</summary>

ELF: `SHF_EXECINSTR` (`0x4`) on a section, or `PF_X` (`1`) on a segment. PE: `IMAGE_SCN_MEM_EXECUTE` (`0x20000000`), usually with `IMAGE_SCN_CNT_CODE`.

</details>

## Troubleshooting

**The PE pattern reads a nonsense `e_lfanew`.** The DOS header must start with `MZ` at offset 0. If it does not, you are not at the start of a PE file, or the file is a raw memory dump without the DOS stub.

**An RVA maps to the wrong bytes.** Do not treat the RVA as a file offset. Find the containing section and apply `PointerToRawData + (RVA - VirtualAddress)`; headers map one-to-one only below `SizeOfHeaders`.

**`readelf` rejects the PE fixture.** `readelf` is an ELF tool. Use `objdump -x`, ImHex, or a PE-aware parser for `pe_hello.exe`; `objdump` handles both formats but prints different fields.

## Further reading

- [ELF specification (PDF)](https://refspecs.linuxfoundation.org/elf/elf.pdf) — the formal header, section and relocation definitions.
- [Ghidra](https://ghidra-sre.org/) — imports both formats and exposes the header fields in its Program Trees view.
- [ImHex documentation](https://docs.werwolv.net/) — the data inspector and pattern language used to parse these headers.
