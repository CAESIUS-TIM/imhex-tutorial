# Appendix D: Glossary

> Reference · ~12 min · Prerequisites: [Preface](../00-preface.md)

## What you will learn

- Resolve the vocabulary used across the chapters without leaving the book.
- Distinguish easily confused pairs: file offset versus virtual address, section versus segment, static versus dynamic analysis.
- Recognise the format names, tool names and checksum terms that recur in labs and reports.
- Use the glossary as a checklist when writing an evidence log or a capstone report.

## Why it matters

Reverse engineering is full of overloaded words. "Address" can mean a file offset, a virtual address or a PE RVA; "section" and "segment" are not interchangeable; "checksum" covers several unrelated algorithms. Reports that mix them are hard to review and easy to disprove. These are the definitions this course uses.

## Background

Terms are grouped alphabetically. A term in `code font` is a literal name, field, tool or path; an *italic* term is a concept. Format-specific meanings say which format applies. Examples refer to this repository's synthetic samples and lab binaries.

## Walkthrough

Follow one word through a task. `crc_ok` appears in the CDB pattern, the pattern JSON and the sample check. **CRC32** explains the algorithm, **trailer** explains where the stored value lives, **pattern language** explains how `computed_crc` is produced, and **export** explains why the boolean reaches JSON. Those four entries are enough to understand `solutions/patterns/cdb.hexpat` without re-reading Chapter 8.

## A–C

- **absolute address** — Address in a process's virtual address space, not a file offset.
- **ABI** — Contract for calls, register usage, stack alignment and object layout; Linux x86-64 uses System V.
- **addressof** — Pattern Language operator returning a field's offset, used to size a CRC range.
- **ASLR** — Random placement of stack, libraries and sometimes the executable at each run.
- **AT&T syntax** — Source-first assembly syntax with `%` register prefixes, the default for `objdump`.
- **base address** — Where an image or provider starts: 0 for a raw file, `ImageBase` for PE, loader-chosen for PIE.
- **big-endian** — Byte order with the most significant byte first, as in PNG lengths and network protocols.
- **bitfield** — Named bit ranges packed into an integer, declared with `bitfield`.
- **breakpoint** — A trap or patch that stops a process for inspection.
- **callee-saved register** — A register a function must restore: `rbx`, `rbp`, `r12`–`r15` on System V x86-64.
- **caller-saved register** — A register a call may clobber: `rax`, `rcx`, `rdx`, `rsi`, `rdi`, `r8`–`r11`.
- **CDB** — The course's synthetic `CDB1` container with versioned entries and a CRC32 trailer.
- **checksum** — A value derived from bytes to detect change. CRC32 is one; the PE `CheckSum` field is another.
- **CRC32** — 32-bit cyclic redundancy check; the course uses the reflected IEEE/zlib form (poly `0x04C11DB7`).
- **cross-reference (xref)** — A recorded use of an address, string or symbol, used to connect data to code.

## D–F

- **decompiler** — A tool that reconstructs C-like source from machine code; Ghidra's decompiler is the example.
- **disassembler** — A tool that turns bytes into mnemonics; `objdump` and ImHex both provide one.
- **dynamic analysis** — Observing a program while it runs, with GDB, Frida, `strace` or `/proc`.
- **ELF** — The Linux executable, shared-object and object-file format.
- **endianness** — Byte order of multi-byte values: little-endian (least significant first) or big-endian.
- **entropy** — A measure of byte randomness; high entropy suggests compression or encryption.
- **entry point** — Where the loader transfers control: `e_entry` in ELF, `AddressOfEntryPoint` in PE.
- **enum** — A named integer type with symbolic constants, such as the CDB entry type.
- **export** — A symbol or field made visible outside its container; `[[export]]` puts a computed value into ImHex's data view and JSON.
- **file offset** — A byte position counted from the start of the file on disk.
- **FNV-1a** — A fast non-cryptographic hash used by `crackme2`; 32-bit starts at `2166136261` and multiplies by `16777619`.
- **Frida** — A dynamic instrumentation toolkit for hooking functions in a running process.

## G–L

- **GDB** — The GNU debugger, used for breakpoints, stepping, registers, memory and scripting.
- **Ghidra** — The NSA's reverse-engineering suite, used for static analysis and decompilation.
- **GOT** — The ELF global offset table of resolved addresses used by position-independent code.
- **heap** — Memory for dynamic allocation, growing upward from the end of `.bss`.
- **hook** — A redirect that intercepts a call to log or change behaviour; Frida's `Interceptor.attach` is one form.
- **IAT** — The PE import address table that the loader fills with imported function addresses.
- **ImHex** — The hex editor and pattern-based file-format workbench used as the course spine.
- **import** — A function or symbol a binary expects the loader or another module to provide.
- **IOC** — Indicator of compromise: a path, address, string or hash suggesting malicious behaviour.
- **little-endian** — Byte order with the least significant byte first; the layout of every course sample.
- **loader** — The operating-system component that maps an executable, resolves imports and jumps to the entry point.

## M–P

- **magic number** — A fixed signature at the start of a format: `7f 45 4c 46`, `MZ`, `CDB1`, `REV1`.
- **MessagePack** — A compact binary serialization using type tags and length prefixes.
- **mmap / mprotect** — System calls that map memory and change page permissions.
- **non-PIE** — An executable linked at a fixed address, usually `0x400000`, giving stable Ghidra/GDB addresses.
- **NOP** — A no-operation instruction (`0x90`); a common patch that removes an instruction without moving code.
- **offset** — A distance from a base; always state the base (file, section, image or structure).
- **pattern language** — ImHex's declarative language for describing binary structures in `.hexpat` files.
- **pcap** — A packet-capture format with a global header and per-packet records.
- **PE** — The Windows executable and DLL format; PE32+ is the 64-bit variant.
- **PIE** — A position-independent ELF executable that can load at a random base.
- **placement** — Reading a Pattern Language declaration at an absolute address with `@`.
- **prologue** — Instructions that save the caller's frame and allocate locals; the epilogue reverses them.
- **protobuf** — Protocol Buffers, a schema-driven serialization using field numbers and wire types.
- **provider** — The byte source ImHex reads: a file, a process memory region or a disk.

## R–S

- **relocation** — A loader or linker fix-up that adjusts an address for the chosen base.
- **RLE** — Run-length encoding: repeated values stored as a count and a value; used by `mystery.bin`.
- **RVA** — PE relative virtual address, an offset from `ImageBase`; `VA = ImageBase + RVA`.
- **section** — A named region in an object file, such as `.text`, described by a section header.
- **segment** — A loader-visible mapping described by an ELF program header or a PE section; permissions apply here.
- **stack frame** — The return address, saved registers and locals belonging to one active call.
- **static analysis** — Examining a file without running it, with ImHex, `readelf`, Ghidra or YARA.
- **strace** — A tool that logs a process's system calls and signals.
- **symbol** — A named address such as `main` or `check_license`; stripping removes names, not code.
- **SysV ABI** — The System V AMD64 convention: argument registers, callee-saved set, stack alignment, red zone.

## T–Z

- **thunk** — A small stub that jumps to a resolved function, such as a PE import thunk or ELF PLT entry.
- **trailer** — Data after the main records, such as the CDB CRC32 or a PNG IEND chunk.
- **two's complement** — Signed-integer encoding where the top bit has negative weight; `-1` is all ones.
- **union** — An overlay in which several fields share the same starting offset and storage.
- **UPX** — An executable packer; packing compresses sections and adds a decompressing stub.
- **VA** — Virtual address in the process's address space, after the loader applies the image base.
- **watchpoint** — A GDB breakpoint that triggers when a memory location is read or written.
- **x86-64** — The 64-bit x86 extension with sixteen general-purpose registers and a flat address space.
- **xref** — See cross-reference.
- **YARA** — A pattern-matching language and scanner for classifying files by strings, bytes and conditions.

## Checkpoint

1. What is the difference between a file offset and a virtual address?

<details><summary>Answer</summary>

A file offset counts bytes from the start of the file. A virtual address is a location in a process's address space after mapping; it depends on the image base and ASLR.

</details>

2. When is a section also a segment?

<details><summary>Answer</summary>

When a loader-visible segment maps that section with the same permissions and contents. `.text` is usually part of an executable `PT_LOAD` segment, but the two headers are separate structures.

</details>

3. Which is a checksum: CRC32, FNV-1a or the PE `CheckSum` field?

<details><summary>Answer</summary>

CRC32 and the PE `CheckSum` field are checksums; FNV-1a is a non-cryptographic hash. None of them authenticates data.

</details>

4. Why must a function preserve `rbx` but may clobber `rcx`?

<details><summary>Answer</summary>

`rbx` is callee-saved, so the caller expects it unchanged. `rcx` is caller-saved, so the caller must not rely on it across a call.

</details>

## Troubleshooting

**You cannot reproduce an address.** Record the symbol, section and offset instead. ASLR, PIE and compiler versions move absolute addresses; symbols and file offsets survive.

**A source says "section" but the loader says "segment."** Check the header: ELF section headers describe linkable units, program headers describe loadable mappings. PE uses sections for both views.

**A checksum check fails after a patch.** Identify the algorithm first. CDB uses reflected CRC32 before the trailer; PE uses an additive image checksum; FNV-1a is a hash, not a checksum.

## Further reading

- [ELF specification (PDF)](https://refspecs.linuxfoundation.org/elf/elf.pdf) — section, segment and relocation definitions.
- [System V ABI on OSDev](https://wiki.osdev.org/System_V_ABI) — calling-convention vocabulary.
- [ImHex documentation](https://docs.werwolv.net/) — provider, pattern and data-view terminology.
