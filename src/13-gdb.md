# GDB Fundamentals

> Week 4 · ~90 min · Prerequisites: [CPU, Memory and x86-64](03-asm.md), [Crackme 1, Statically](11-crackme-static.md)

## What you will learn

- Start a program under GDB with arguments and stop it at `main`.
- Set breakpoints, step through code, and read registers, memory, and the call stack.
- Use `bt`, `x/`, `disassemble`, and watchpoints to follow a value through a function.
- Trace `crackme2` from `argv[1]` to the FNV-1a comparison and explain the observed hash.

## Why it matters

Static analysis tells you what a binary *can* do; a debugger tells you what it *is doing* with real inputs. Register and stack inspection is how you recover arguments that Ghidra's decompiler renders vaguely, and it is the foundation for the anti-debugging, patching, and hooking work in the next three chapters. GDB is also the fallback when a GUI debugger or Frida is unavailable.

Addresses in this chapter come from a non-PIE build made with `-O0 -g -fno-pie -no-pie`. Your compiler, libc, and distribution can shift them. Prefer symbol names and instruction offsets; treat literal addresses as examples.

## Background

### Symbols, frame pointers, and calls

The lab binaries are built without position-independent executables, so `main` is loaded at a stable virtual address and GDB can show `<main+8>` instead of a random offset. `hello_O0` and `cdb_tool` keep debug symbols; the crackmes are not stripped but also lack full line tables. That is enough for function names and arguments, which is what this chapter needs.

On x86-64 Linux, the System V ABI passes the first six integer arguments in `rdi`, `rsi`, `rdx`, `rcx`, `r8`, and `r9`. The return value comes back in `rax`. A function normally begins with `push %rbp; mov %rsp,%rbp` and reserves locals below `rbp`; arguments arrive in registers but are often spilled to negative offsets from `rbp`. The stack grows downward, so `rsp` is the lowest address of the current frame.

`crackme2` computes FNV-1a 32-bit over `argv[1]`. The function starts with the offset basis `2166136261` (`0x811c9dc5`), XORs each byte, and multiplies by the prime `16777619` (`0x01000193`). `main` compares the result with `0x907fe953`, the hash of `imhex-rocks`. A wrong input prints `DENIED`; the right input prints `LICENSE OK`.

### The GDB command set you need

Start GDB with the program as an argument, or use `--args` when the program itself needs arguments:

```bash
gdb -q --args ./labs/build/crackme2 imhex-rocks
```

`set args imhex-rocks` changes arguments without restarting; `show args` prints them. `break main` sets a breakpoint by symbol, `break *0x4011b8` by address, and `break *main+64` by symbol plus offset. `run` starts the process, `continue` resumes it, `next` and `step` move over or into source lines, and `nexti` and `stepi` do the same one machine instruction at a time. `finish` runs until the current function returns.

`info registers` prints all general-purpose registers; `info registers rip rsp rbp rdi rsi` prints only those. `x/` examines memory: `x/8xb $rdi` prints eight hex bytes, `x/s $rdi` prints a NUL-terminated string, and `x/wx $rbp-4` prints one 32-bit word. `bt` prints the call stack, and `disassemble /m main` mixes source and assembly when line information exists; `disassemble main` always works with symbols.

A watchpoint stops when a memory location changes: `watch *(unsigned int*)($rbp-4)` watches the four-byte local that holds the FNV hash. `set pagination off` and `set confirm off` make batch sessions readable and non-interactive.

Only debug software you own or are explicitly authorized to test. The course samples are benign and source-provided; use an isolated VM for unknown binaries.

## Walkthrough

We will run the same small session twice: once to see `main`, once to enter `fnv1a32`. Run these from the repository root.

First stop at `main`, pass the correct key, and inspect the entry state and disassembly:

```bash
gdb -q -batch \
  -ex 'set pagination off' -ex 'set debuginfod enabled off' \
  -ex 'set args imhex-rocks' \
  -ex 'break main' -ex 'run' \
  -ex 'info registers rip rsp rbp rdi rsi' \
  -ex 'disassemble main' \
  ./labs/build/crackme2
```

Representative output on this machine:

```text
Breakpoint 1, 0x0000000000401180 in main ()
rip            0x401180            0x401180 <main+8>
rsp            0x7fffffffd620      0x7fffffffd620
rbp            0x7fffffffd640      0x7fffffffd640
rdi            0x2                 2
rsi            0x7fffffffd768      140737488344936
Dump of assembler code for function main:
   0x0000000000401178 <+0>:	push   %rbp
   0x0000000000401179 <+1>:	mov    %rsp,%rbp
   0x000000000040117c <+4>:	sub    $0x20,%rsp
=> 0x0000000000401180 <+8>:	mov    %edi,-0x14(%rbp)
   0x0000000000401183 <+11>:	mov    %rsi,-0x20(%rbp)
   0x0000000000401187 <+15>:	cmpl   $0x2,-0x14(%rbp)
   0x000000000040118b <+19>:	je     0x40119e <main+38>
   0x000000000040119e <+38>:	movl   $0x907fe953,-0x4(%rbp)
   0x00000000004011a5 <+45>:	mov    -0x20(%rbp),%rax
   0x00000000004011b3 <+59>:	call   0x401136 <fnv1a32>
   0x00000000004011b8 <+64>:	cmp    %eax,-0x4(%rbp)
   0x00000000004011bb <+67>:	jne    0x4011ce <main+86>
```

The breakpoint stopped after the prologue, at `main+8`. `rdi` is `argc` (`2`), and `rsi` points at the `argv` array. The disassembly shows the expected constant being written to `-0x4(%rbp)` and `fnv1a32` being called with `argv[1]` in `rdi`. The comparison at `main+64` is the decision point: `%eax` holds the computed hash, and `-0x4(%rbp)` holds `0x907fe953`.

Now set a second breakpoint on `fnv1a32`, inspect its argument, and let it return:

```bash
gdb -q -batch \
  -ex 'set pagination off' -ex 'set debuginfod enabled off' \
  -ex 'break main' -ex 'run imhex-rocks' \
  -ex 'break fnv1a32' -ex 'continue' \
  -ex 'info registers rdi rsp rbp' \
  -ex 'x/s $rdi' -ex 'x/8xb $rdi' \
  -ex 'bt' -ex 'disassemble fnv1a32' \
  -ex 'finish' -ex 'print/x $eax' -ex 'continue' \
  ./labs/build/crackme2
```

Representative output:

```text
Breakpoint 2, 0x000000000040113a in fnv1a32 ()
rdi            0x7fffffffddb5      140737488346549
rsp            0x7fffffffd610      0x7fffffffd610
rbp            0x7fffffffd610      0x7fffffffd610
0x7fffffffddb5:	"imhex-rocks"
0x7fffffffddb5:	0x69	0x6d	0x68	0x65	0x78	0x2d	0x72	0x6f
#0  0x000000000040113a in fnv1a32 ()
#1  0x00000000004011b8 in main ()
0x00000000004011b8 in main ()
$1 = 0x907fe953
LICENSE OK
```

The first eight bytes spell `imhex-ro`; `x/s` shows the whole string. `bt` confirms `main` called `fnv1a32`, and `finish` reports the return in `$eax` as `0x907fe953`, exactly the constant from the comparison. The final `continue` reaches `LICENSE OK`. If you run with `wrong`, the same breakpoints stop normally but `$eax` is a different value and the final output is `DENIED`.

A watchpoint shows the hash changing byte by byte. This session breaks just after `fnv1a32` initializes its local, then watches that local:

```bash
gdb -q -batch \
  -ex 'set pagination off' -ex 'set debuginfod enabled off' \
  -ex 'break fnv1a32' -ex 'run imhex-rocks' \
  -ex 'break *fnv1a32+8' -ex 'continue' \
  -ex 'watch *(unsigned int*)($rbp-4)' \
  -ex 'continue' -ex 'continue' -ex 'continue' -ex 'continue' \
  -ex 'info registers eax' -ex 'x/wx $rbp-4' \
  ./labs/build/crackme2
```

Representative output:

```text
Breakpoint 2, 0x000000000040113e in fnv1a32 ()
Watchpoint 3: *(unsigned int*)($rbp-4)
Old value = 0
New value = 2166136261
0x0000000000401145 in fnv1a32 ()
Old value = 2166136261
New value = 2166136236
0x000000000040115c in fnv1a32 ()
Old value = 2166136236
New value = 3960223172
0x0000000000401168 in fnv1a32 ()
```

The first change is the offset basis; the later changes are the XOR and multiply for the first bytes. The exact sequence depends on the input. Watching a single local is often faster than stepping through a loop dozens of times.

## Lab

Work from the repository root. The lab uses `labs/build/crackme2`, built by `make labs`.

1. Confirm the two normal outcomes before debugging:

   ```bash
   ./labs/build/crackme2 imhex-rocks
   ./labs/build/crackme2 wrong
   ```

   Expected output:

   ```text
   LICENSE OK
   DENIED
   ```

2. Start GDB, select the input with `set args`, stop at `main`, and print `argc`/`argv` and the disassembly. Use the first walkthrough command. Record the addresses of the `fnv1a32` call and the `cmp`.
3. From `main`, use `stepi` to reach the call, or set a breakpoint on `fnv1a32`; dump the argument pointer with `x/s $rdi` and eight bytes with `x/8xb $rdi`. `rdi` points at it.
4. Print `bt`, `disassemble fnv1a32`, then `finish`. Record `print/x $eax`. Compare it with `0x907fe953` and with the value stored at `$rbp-4` in `main`.
5. Run again with `wrong` and repeat step 4. Explain why the comparison fails even though the same instructions execute.
6. Set the watchpoint from the walkthrough on the hash local. Step through at least three changes and write down the old and new values. Then remove the watchpoint with `delete` and continue to completion.
7. (Optional) Run `gdb -q -batch -ex 'break main' -ex 'run wrong' -ex 'break *main+64' -ex 'continue' -ex 'print/x $eax' -ex 'x/wx $rbp-4' ./labs/build/crackme2` and confirm the two values differ.

Deliverable: a short trace containing the four addresses (`main` breakpoint, `fnv1a32` breakpoint, call site, comparison), the final hash, and one sentence explaining the branch.

## Checkpoint

1. What is the difference between `x/8xb $rdi` and `x/s $rdi`?
2. Why does `finish` show the hash in `$eax`, while `main` compares against a stack slot?
3. What would change if `crackme2` were built as a PIE executable?
4. What does `bt` prove about the relationship between `main` and `fnv1a32`?
5. Why is a watchpoint on `$rbp-4` more useful than stepping through every loop iteration?

<details><summary>Answer</summary>

1. `x/8xb` prints exactly eight bytes in hexadecimal from the address; `x/s` interprets memory at the address as a NUL-terminated C string and prints characters.
2. The System V ABI returns integer results in `rax`/`eax`. `main` receives the hash in `eax`, but the compiler also stores the expected constant in a local stack slot at `rbp-4`, so the compare instruction can use `mem, reg` form.
3. The code and data addresses would be randomized at load time, so literal addresses from this chapter would not match. GDB can still resolve `main` and `fnv1a32` by symbol; use symbol-relative breakpoints such as `break *main+64` instead of absolute addresses.
4. It shows the active call chain: `fnv1a32` was entered from the return address in `main`, so `main` is its caller. The frame numbers and return address confirm the nesting.
5. The hash changes many times inside the loop. A watchpoint stops only on writes to that local, letting you observe each meaningful update without manually stepping through every instruction in the loop and its branches.

</details>

## Troubleshooting

- **`No symbol table is loaded` or `Function "fnv1a32" not defined`.** The binary was stripped or rebuilt incorrectly. Run `make labs` from the repository root and confirm `file labs/build/crackme2` says `not stripped`. Use `nm labs/build/crackme2 | grep fnv1a32` to check the symbol.
- **GDB pauses at a debuginfod prompt, or tries to download symbols.** Add `-ex 'set debuginfod enabled off'` before `run`, or put `set debuginfod enabled off` in `~/.gdbinit`. The lab needs no external debuginfo.
- **Breakpoints seem to land at the wrong place, or `ptrace: Operation not permitted` appears.** For wrong addresses, check whether the binary is PIE (`file` shows `pie executable`) and use symbol-relative breakpoints. For `ptrace` failures in a container or restricted shell, run the process as your own user and check `/proc/sys/kernel/yama/ptrace_scope`; do not disable security controls on a shared machine.

## Further reading

- [GDB documentation](https://sourceware.org/gdb/documentation/) — the official manual, including breakpoints, examines, and watchpoints.
- [System V ABI on OSDev](https://wiki.osdev.org/System_V_ABI) — register roles and calling convention details used above.
- [Intel Software Developer Manuals](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html) — instruction semantics for the disassembly you are reading.
