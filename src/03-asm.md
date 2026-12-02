# CPU, Memory and x86-64

> Week 1 · ~90 min · Prerequisites: [Bits, Bytes and Integers](02-data.md)

## What you will learn

- Name the x86-64 general-purpose registers and their roles in the System V ABI.
- Read a stack frame, including the return address, saved `rbp` and local slots.
- Interpret flags, conditional jumps, addressing modes and a PLT call in disassembly.
- Use a short GDB session to inspect registers and stack without stepping through code.

## Why it matters

Disassembly is the raw material of static analysis; a debugger is the raw material of
dynamic analysis. Both become readable once you know where arguments live, how a call
changes the stack, and which flag a branch tests. The same knowledge explains why a buffer
overflow overwrites a saved return address. You need not write assembly, but you must
recognize the patterns quickly.

## Background

### Registers

x86-64 has sixteen general-purpose 64-bit registers, plus `rip` and `rflags`. The low 32
bits of each register have separate names (`eax`, `ebx`, ...); writing a 32-bit register
zero-extends into the full 64-bit register.

```text
register  common role                         notes
--------  ----------------------------------  --------------------------------
rax       return value, accumulator           syscall number in rax
rbx       callee-saved general purpose        preserved across calls
rcx       fourth integer argument             syscall clobbers it
rdx       third integer argument              second syscall argument
rsi       second integer argument             source in string ops
rdi       first integer argument              destination in string ops
rbp       frame pointer (optional)            callee-saved
rsp       stack pointer                       always points at the stack top
r8–r9     fifth and sixth integer arguments
r10–r15   general purpose; r12–r15 callee-saved
rip       next instruction                    not directly writable
rflags    ZF, SF, CF, OF, PF and others
```

The System V AMD64 ABI is the Linux x86-64 calling convention. Integer or pointer
arguments go in `rdi`, `rsi`, `rdx`, `rcx`, `r8`, `r9`, then the stack; the return value
comes back in `rax`. The caller may clobber `rax`, `rcx`, `rdx`, `rsi`, `rdi`, `r8`–`r11`;
a callee preserves `rbx`, `rbp`, `r12`–`r15`. Floating-point arguments use
`xmm0`–`xmm7`, which later formats use but this lab does not.

### The stack

The stack grows toward lower addresses. `push` subtracts eight and stores; `pop` loads and
adds eight. `call` pushes the return address; `ret` pops it into `rip`.

```text
higher addresses
+----------------------------+
| caller's frame             |
+----------------------------+
| return address             |  <- rsp at callee entry
+----------------------------+
| saved rbp                  |  <- after push rbp; rbp := rsp
+----------------------------+
| locals and temporaries     |
| ...                        |
+----------------------------+
lower addresses                 <- rsp during the function body
```

A typical unoptimized prologue is `push rbp; mov rbp, rsp`; the epilogue is `pop rbp;
ret`. The frame pointer is optional, but `-O0` keeps it, which makes the layout easy to
read. The ABI requires `rsp` to be 16-byte aligned before a `call`, so compilers sometimes
subtract an extra eight bytes. Do not assume a local variable sits at a fixed offset;
read the instructions that reference it.

### Flags and control flow

Arithmetic and comparison instructions set flags. `cmp a, b` computes `a - b`; `test a, b` computes a bitwise AND. The flags are:

```text
ZF  zero flag          set when the result is zero (cmp equal, test zero)
SF  sign flag          set when the result's top bit is set
CF  carry flag         unsigned borrow/carry
OF  overflow flag      signed overflow
PF  parity flag        low byte has even parity
```

Conditional jumps read those flags: `je`/`jz` jump on ZF, `jne`/`jnz` on not ZF, `jg`/`jl`
for signed greater/less, `ja`/`jb` for unsigned above/below. A crackme's decision is
usually a `cmp` followed by a conditional jump, which is why patching one jump byte can
invert a check.

### Addressing modes

Most operands are one of a few shapes. Learning to read the brackets is most of the work.

```text
operand                 meaning
----------------------  --------------------------------------------------
0x402004                immediate value
eax                     register contents
[rbp-4]                 memory at rbp minus 4
[rbx+rcx*4]             base + index * scale
[rip+0x2fca]            memory relative to the next instruction
```

`lea` ("load effective address") computes an address without accessing memory. RIP-
relative addressing is common in position-independent code; the course binaries use
`-no-pie` for stable addresses, but libraries remain position-independent.

### Calls, the PLT and syscalls

A call to a library function such as `puts` usually goes through the Procedure Linkage
Table (PLT). The first call jumps through a GOT entry and triggers the dynamic linker;
later calls jump to the resolved function. In `objdump` you see `call 401030 <puts@plt>`,
and the stub jumps through `[rip+0x2fca]`. The reading is: this calls `puts`, and `rdi`
holds its first argument.

A raw system call uses `syscall`: the number goes in `rax`, arguments in `rdi`, `rsi`,
`rdx`, `r10`, `r8`, `r9`, and the result returns in `rax`. Common numbers are 0 (`read`),
1 (`write`), 60 (`exit`) and 231 (`exit_group`). `syscall` clobbers `rcx` and `r11`.

### The process memory map

A Linux process maps code (`.text`), read-only data (`.rodata`), data (`.data`, `.bss`),
the heap, the stack, shared libraries and a `vdso`. Address space layout randomization
(ASLR) shifts the stack, heap and libraries on each run. The course uses
`-fno-pie -no-pie`, so code addresses stay stable, but stack addresses differ. That is why
this chapter notes that yours will vary.

## Walkthrough

`labs/build/hello_O0` is compiled from `labs/src/hello.c` with `-O0 -g -fno-pie -no-pie`.
The source is deliberately small:

```text
#include <stdio.h>

int main(void) {
    puts("hello, imhex");
    return 0;
}
```

`file` identifies it as an ELF 64-bit executable, dynamically linked, with debug info and
not stripped. The `main` function disassembles to:

```text
0000000000401136 <main>:
  401136:  55                    push   rbp
  401137:  48 89 e5              mov    rbp,rsp
  40113a:  bf 04 20 40 00        mov    edi,0x402004
  40113f:  e8 ec fe ff ff        call   401030 <puts@plt>
  401144:  b8 00 00 00 00        mov    eax,0x0
  401149:  5d                    pop    rbp
  40114a:  c3                    ret
```

Read it as a sequence: `push rbp`/`mov rbp, rsp` establish the frame, so `rbp` equals
`rsp`. `mov edi, 0x402004` loads the string address into the first-argument register and
zero-extends it into `rdi`. `call 401030 <puts@plt>` calls `puts` and pushes the return
address `0x401144`. `mov eax, 0` sets the return value; `pop rbp`/`ret` restore the caller.

To connect `0x402004` to file contents, ask `strings` for the string's file offset:

```bash
strings -t x labs/build/hello_O0 | grep 'hello, imhex'
```

Expected output:

```text
   2004 hello, imhex
```

The file offset is `0x2004`; the virtual address is `0x402004`, a difference of the
non-PIE load base `0x400000`. `readelf -l` shows the mapping. This translation explains
why a string found in a hex editor often does not match the disassembly address.

## Lab

Run from the repository root. The lab builds the binary, reads its disassembly, and
takes one guided look at the stack. Full GDB usage is [chapter 13](13-gdb.md).

1. Build the lab binaries.

   ```bash
   make labs
   ```

   It prints one path per binary and requires gcc and binutils; missing UPX only adds a
   skip line.

2. Disassemble only `main`.

   ```bash
   objdump -d -M intel labs/build/hello_O0 | sed -n '/<main>:/,/^$/p'
   ```

   Expected output (addresses are stable for this non-PIE build):

   ```text
   0000000000401136 <main>:
     401136:	55                   	push   rbp
     401137:	48 89 e5             	mov    rbp,rsp
     40113a:	bf 04 20 40 00       	mov    edi,0x402004
     40113f:	e8 ec fe ff ff       	call   401030 <puts@plt>
     401144:	b8 00 00 00 00       	mov    eax,0x0
     401149:	5d                   	pop    rbp
     40114a:	c3                   	ret
   ```

   Identify the argument setup and the call. Then inspect the PLT stub:

   ```bash
   objdump -d -M intel labs/build/hello_O0 | sed -n '/<puts@plt>:/,/^$/p'
   ```

   The first instruction jumps indirectly through the GOT; the rest is lazy binding. You
   only need to recognize that the call reaches libc's `puts`.

3. Find the string and its address.

   ```bash
   strings -t x labs/build/hello_O0 | grep 'hello, imhex'
   readelf -l labs/build/hello_O0 | grep -A1 LOAD
   ```

   The `strings` offset is the file offset; the `LOAD` segment mapping explains the
   `0x400000` difference to the `0x402004` immediate.

4. Start GDB and stop at `main`.

   ```bash
   gdb -q ./labs/build/hello_O0
   ```

   At the `(gdb)` prompt, enter:

   ```text
   set disassembly-flavor intel
   break main
   run
   info registers rip rsp rbp
   x/8gx $rsp
   bt
   ```

   A representative session (stack addresses and paths vary):

   ```text
   (gdb) break main
   Breakpoint 1 at 0x40113a: file .../labs/src/hello.c, line 4.
   (gdb) run
   Breakpoint 1, main () at .../labs/src/hello.c:4
   4	    puts("hello, imhex");
   (gdb) info registers rip rsp rbp
   rip            0x40113a            0x40113a <main+4>
   rsp            0x7fffffffd650      0x7fffffffd650
   rbp            0x7fffffffd650      0x7fffffffd650
   (gdb) x/8gx $rsp
   0x7fffffffd650:	0x00007fffffffd778	0x00007ffff7c27d0e
   0x7fffffffd660:	0x0000000000000025	0x0000000000401136
   0x7fffffffd670:	0x00000001f7fe1cf0	0x00007fffffffd778
   0x7fffffffd680:	0x0000000000400040	0x000000000000000f
   (gdb) bt
   #0  main () at .../labs/src/hello.c:4
   ```

   The breakpoint lands at `main+4`, after the prologue, so `rbp` equals `rsp`. The first
   eight bytes at `rsp` are saved `rbp`; the next eight are the return address into libc
   startup. `bt` shows `main`. If GDB offers to download debug information, answer `n`.
   Quit with `quit`.

5. Run the program normally once to confirm the output.

   ```bash
   ./labs/build/hello_O0
   ```

   Expected output:

   ```text
   hello, imhex
   ```

## Checkpoint

1. Which register holds the first integer argument on Linux x86-64, and which holds the
   return value?

   <details><summary>Answer</summary>
   The first argument is in `rdi` (its 32-bit form `edi` for a 32-bit value); the return
   value is in `rax`.
   </details>

2. What does `call` push onto the stack, and what does `ret` do with it?

   <details><summary>Answer</summary>
   `call` pushes the address of the instruction after the call; `ret` pops that address
   into `rip` and continues there.
   </details>

3. In `mov edi, 0x402004`, why does the disassembly say `edi` rather than `rdi`?

   <details><summary>Answer</summary>
   The immediate fits in 32 bits. Writing `edi` zero-extends into 64 bits, so `rdi`
   becomes `0x0000000000402004`.
   </details>

4. After `cmp eax, ebx`, which flag tells you the values were equal, and which jump uses
   it?

   <details><summary>Answer</summary>
   `ZF` is set when the subtraction result is zero. `je` (or `jz`) jumps when `ZF` is set.
   </details>

5. Why can the stack address in the GDB session differ on your machine while `main`'s
   code address stays the same?

   <details><summary>Answer</summary>
   ASLR randomizes the stack and libraries per run. The executable is non-PIE, so its
   code address is fixed.
   </details>

## Troubleshooting

### GDB says there is no symbol table

You are debugging `hello_stripped` (built with `-s`) or another binary. Use
`labs/build/hello_O0`; `file` should say `with debug_info, not stripped`.

### The `strings` offset does not match the address in `objdump`

`strings -t x` prints a file offset; `objdump` prints a virtual address. The non-PIE load
base is `0x400000`, so `0x2004` maps to `0x402004`. Check `LOAD` with `readelf -l`.

### `Cannot access memory at address ...` in GDB

The process may not be running, the register name may be wrong, or the address may be
invalid. Re-run, stop at `main`, and use `x/8gx $rsp`; a hard-coded stack address from
this chapter will not work on your machine.

## Further reading

- [GDB documentation](https://sourceware.org/gdb/documentation/) — commands and stack
  inspection.
- [System V ABI on OSDev](https://wiki.osdev.org/System_V_ABI) — the Linux x86-64 calling
  convention.
- [Intel Software Developer Manuals](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html)
  — instruction encodings, flags and addressing modes.
