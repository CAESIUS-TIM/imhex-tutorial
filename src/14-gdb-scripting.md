# GDB Automation and Memory Patching

> Week 4 · ~90 min · Prerequisites: [GDB Fundamentals](13-gdb.md)

## What you will learn

- Put GDB commands in a script and run them non-interactively with `-x` and `-batch`.
- Attach command lists to breakpoints so a stop can patch state and continue without a prompt.
- Use GDB's Python API to read arguments, return values, and memory from a script.
- Bypass a `ptrace(PTRACE_TRACEME)` anti-debug check by forcing the PLT call to return zero.

## Why it matters

Manual debugging does not scale: repeated checks need repeatable scripts, and a short `.gdb` file documents exactly what was neutralized. Register and memory writes change a branch outcome, the core skill behind the patching chapters later. Anti-debugging is a common obstacle, and the PLT-return trick generalizes to many libc checks.

Only debug software you own or are explicitly authorized to test. The samples here are benign and source-provided. For unknown binaries, use an isolated VM and do not run them on a machine with valuable data.

## Background

### Command files

GDB reads commands from a file with `-x <file>`. In batch mode (`-batch`), it exits after the file finishes, which makes the script usable in a shell pipeline or a test. A script normally starts with:

```text
set pagination off
set confirm off
set debuginfod enabled off
```

`set pagination off` prevents pager prompts, `set confirm off` removes yes/no questions, and `set debuginfod enabled off` avoids network symbol lookups. Use `-ex` for one-off commands and `--args` when the inferior needs arguments. A breakpoint can own a `commands` block: `silent` suppresses the stop message and `continue` resumes automatically. The bypass script below uses exactly this pattern to log or modify state without stopping.

### Changing registers and memory

`set $eax = 0` changes a register in the current frame. `set *(unsigned int*)($rbp-4) = 0x907fe953` writes through a pointer expression. `return (long)0` forces the current function to return immediately with the given value, discarding its remaining body. They affect only the running process unless you also patch the file.

`return` is especially useful at a PLT stub. A call to `ptrace` targets `ptrace@plt`, a trampoline that reaches libc; breaking there stops before the real wrapper and the syscall. GDB can pop the frame and set `rax` to zero, so the caller sees success. `crackme3_antidebug` checks `ptrace(PTRACE_TRACEME, 0, NULL, NULL) == -1`, so a forced zero makes it believe no debugger is attached. Under a debugger the kernel would otherwise return `-1` with `EPERM` because the process is already traced.

### Python inside GDB

GDB embeds Python. A `python ... end` block can create breakpoints, evaluate expressions, and call GDB commands using `gdb.Breakpoint`, `gdb.execute`, `gdb.parse_and_eval`, and `finish`. Cast pointers before reading strings: `gdb.parse_and_eval("(char*)$rdi").string()` avoids the "inappropriate type" error a raw integer produces.

## Walkthrough

The repository already contains the bypass script. Read it:

```bash
sed -n '1,40p' solutions/gdb/bypass_antidebug.gdb
```

```text
set pagination off
set confirm off
set debuginfod enabled off

break ptrace@plt
commands
    silent
    return (long)0
    continue
end

run let-me-in
```

The `commands` block runs on every hit. At `ptrace@plt`, `return (long)0` unwinds the trampoline and resumes the caller with `rax = 0`; the trailing `continue` lets the program proceed to the key comparison. Run it:

```bash
gdb -q -batch -x solutions/gdb/bypass_antidebug.gdb \
  --args ./labs/build/crackme3_antidebug let-me-in
```

Observed output:

```text
Breakpoint 1 at 0x401050
[Thread debugging using libthread_db enabled]
Using host libthread_db library "/usr/lib/libthread_db.so.1".
ACCESS GRANTED
[Inferior 1 (process 162909) exited normally]
```

Without the script, the same program under GDB prints `debugger detected` and exits with code 1, because `PTRACE_TRACEME` fails when the process is already being traced.

A Python command file can summarize the hash instead of dumping the whole session. Save this as `/tmp/hash.gdb` (the `.gdb` suffix matters; a `.py` file is treated as a Python script by some GDB versions):

```text
set pagination off
set debuginfod enabled off
python
import gdb
gdb.Breakpoint("fnv1a32")
gdb.execute("run imhex-rocks")
s = gdb.parse_and_eval("(char*)$rdi")
print("candidate = %s" % s.string())
gdb.execute("finish", to_string=False)
h = int(gdb.parse_and_eval("$eax")) & 0xffffffff
print("hash = 0x%08x" % h)
print("match = %s" % (h == 0x907fe953))
end
quit
```

Run it with `gdb -q -batch -x /tmp/hash.gdb ./labs/build/crackme2`. Representative output:

```text
Breakpoint 1 at 0x40113a
Breakpoint 1, 0x000000000040113a in fnv1a32 ()
candidate = imhex-rocks
0x00000000004011b8 in main ()
hash = 0x907fe953
match = True
```

Now change a register at the decision point. With the wrong key, the computed hash is not the expected constant; overwrite `eax` just before the compare, and the same binary prints `LICENSE OK`:

```bash
gdb -q -batch \
  -ex 'set pagination off' -ex 'set debuginfod enabled off' \
  -ex 'break *main+64' -ex 'run wrong' \
  -ex 'print/x $eax' -ex 'x/wx $rbp-4' \
  -ex 'set $eax = 0x907fe953' -ex 'continue' \
  ./labs/build/crackme2
```

Observed output:

```text
Breakpoint 1, 0x00000000004011b8 in main ()
$1 = 0xe7252e76
0x7fffffffd63c:	0x907fe953
LICENSE OK
```

The change affects only this process; [Binary Patching](22-patching.md) covers changing the file.

### A branch-patch emulator in Rust

A disk patch often flips a conditional jump into an unconditional one. `0x74` is `JZ rel8`; changing it to `0xEB` makes `JMP rel8` with the same displacement. The program models a tiny instruction subset and shows the flip deciding a toy check when the zero flag is clear. It demonstrates the decision, not the file-format work of locating the byte.

```rust
fn run(code: &[u8], zf: bool) -> Option<u32> {
    let mut pc = 0usize;
    let mut eax = 0u32;
    while pc < code.len() {
        match code[pc] {
            0x74 => { // jz rel8
                let rel = code[pc + 1] as usize;
                pc += if zf { 2 + rel } else { 2 };
            }
            0xEB => { // jmp rel8
                let rel = code[pc + 1] as usize;
                pc += 2 + rel;
            }
            0xB8 => { // mov eax, imm32
                eax = u32::from_le_bytes([code[pc + 1], code[pc + 2], code[pc + 3], code[pc + 4]]);
                pc += 5;
            }
            0x31 if code[pc + 1] == 0xC0 => { // xor eax, eax
                eax = 0;
                pc += 2;
            }
            0xC3 => return Some(eax), // ret
            _ => return None,
        }
    }
    None
}

fn main() {
    let original = [0x74u8, 0x06, 0xB8, 0x01, 0x00, 0x00, 0x00, 0xC3, 0x31, 0xC0, 0xC3];
    let mut patched = original;
    let branch = original.iter().position(|&b| b == 0x74).unwrap();
    patched[branch] = 0xEB;

    for (label, code) in [("original", &original[..]), ("patched", &patched[..])] {
        println!("{label:8} bytes = {code:02X?}");
        match run(code, false) {
            Some(0) => println!("{label:8} result = ACCESS GRANTED (eax=0)"),
            Some(n) => println!("{label:8} result = DENIED (eax={n})"),
            None => println!("{label:8} result = invalid opcode"),
        }
    }
}
```

Observed output:

```text
original bytes = [74, 06, B8, 01, 00, 00, 00, C3, 31, C0, C3]
original result = DENIED (eax=1)
patched  bytes = [EB, 06, B8, 01, 00, 00, 00, C3, 31, C0, C3]
patched  result = ACCESS GRANTED (eax=0)
```

With `zf = false`, the original `JZ` falls through to `mov eax,1; ret` and denies; the patched `JMP` skips that block and reaches `xor eax,eax; ret`. With `zf = true` both versions branch, so the clear-flag case is the one the patch changes.

## Lab

Work from the repository root.

1. Establish the baseline: `./labs/build/crackme3_antidebug let-me-in` prints `ACCESS GRANTED`. The anti-debug check fails only when a tracer is attached.
2. Reproduce the failure under GDB without the bypass:

   ```bash
   gdb -q -batch -ex 'set pagination off' -ex 'set debuginfod enabled off' \
     -ex 'run let-me-in' --args ./labs/build/crackme3_antidebug let-me-in
   ```

   Expected output ends with:

   ```text
   debugger detected
   [Inferior 1 (process ...) exited with code 01]
   ```

3. Run the supplied bypass script exactly as shown in the walkthrough. Confirm `ACCESS GRANTED` and exit status 0.
4. Use `info breakpoints` and `info functions ptrace` inside a session. Explain why the breakpoint is on `ptrace@plt` rather than libc.
5. Copy the script to `/tmp`, make it print `rax` after forcing the return, and verify the value is zero. Do not edit `solutions/`.
6. Run the Python script from the walkthrough and change `imhex-rocks` to `wrong`. Record the candidate, hash, and match value.
7. Use the register-overwrite command on `crackme2` with `wrong`. Confirm `LICENSE OK`, then run without GDB to show the file is unchanged.
8. Run the Rust emulator, then flip the input array to use `0xEB` at the branch and explain the output change.

Deliverable: the command that produced `ACCESS GRANTED`, the `wrong` hash report, and a paragraph on the PLT-return trick.

## Checkpoint

1. What do `-x` and `-batch` do, and why use both?
2. Why does breaking at `ptrace@plt` work when breaking at `ptrace` might not?
3. What is the difference between `set $eax = 0` and patching a byte in the file?
4. Why does `return (long)0` skip the rest of the function?
5. In the Rust model, why does clearing the zero flag make the original branch fall through?

<details><summary>Answer</summary>

1. `-x` reads commands from a file; `-batch` runs them without prompts and exits when done, making a reproducible session for logs and CI.
2. `ptrace@plt` is the target in the program's own code, before the dynamic linker resolves libc. It is stable and local; a libc symbol breakpoint may be unresolved at startup or affected by symbol versioning.
3. `set $eax = 0` changes the live process only; the next run starts from the original binary. A file patch persists but requires locating the instruction and often repairing checksums.
4. `return` sets the return value, unwinds the current frame, and resumes at the caller; the rest of the function is never executed.
5. `JZ` jumps only when ZF is set. With ZF clear, execution falls through to the denial block (`mov eax,1; ret`). The patched `JMP` ignores ZF and always jumps to success.

</details>

## Troubleshooting

- **`No symbol "ptrace@plt" in current context`.** The PLT name may differ, or the binary may be statically linked. Run `info functions ptrace` and `objdump -d ./labs/build/crackme3_antidebug | grep -A4 '<ptrace@plt>'`. If the symbol is missing, use the address from `objdump` or `break ptrace` with `set breakpoint pending on`.
- **`return` asks for confirmation, or the script stops at a prompt.** Add `set confirm off` at the top of the command file. In batch mode a prompt can make the script appear to hang; `set pagination off` prevents the related pager prompt.
- **The Python command file fails with a syntax error on line 1.** GDB may have loaded a `.py` file as Python instead of as GDB commands. Rename it to `.gdb`, or start the Python block explicitly with `python` and end it with `end`.

## Further reading

- [GDB documentation](https://sourceware.org/gdb/documentation/) — command files, breakpoint command lists, and the Python API.
- [GDB Python API](https://sourceware.org/gdb/documentation/) — the same manual's Python section; search for `gdb.Breakpoint` and `parse_and_eval`.
- [System V ABI on OSDev](https://wiki.osdev.org/System_V_ABI) — why `rax` carries the return value that the bypass overwrites.
