# Frida Hooking

> Week 4 · ~90 min · Prerequisites: [Observability: strace, ltrace, /proc and LD_PRELOAD](15-observability.md)

## What you will learn

- Explain how Frida injects a JavaScript runtime and instruments a running process.
- Resolve an exported function and hook it with `Interceptor.attach`.
- Read arguments in `onEnter` and change a return value in `onLeave`.
- Choose between spawning and attaching, and fall back to GDB when Frida is unavailable.

## Why it matters

`LD_PRELOAD` can only replace functions the dynamic linker resolves. Frida can instrument any exported function, read live memory, and change a return value without rebuilding the target or restarting your analysis. That makes it the fastest way to answer "what argument reaches this check?" and "what happens if this check always succeeds?". The same primitives — resolve an address, attach callbacks, inspect arguments, replace a return — underlie production instrumentation and mobile analysis. Knowing the GDB fallback also means a missing Frida install never blocks the investigation.

## Background

### What Frida does

Frida injects a JavaScript runtime into a target process and exposes native APIs to that script. `Interceptor.attach(address, callbacks)` places a trampoline at the target function. Before the original body runs, `onEnter(args)` receives the argument registers as an array of `NativePointer` values. After the body returns, `onLeave(retval)` receives the return value; `retval.replace(value)` substitutes a different value. The target keeps running, and no file on disk changes.

`Module.getExportByName(null, "check_license")` searches all loaded modules for an exported symbol. Passing `null` means "any module"; passing a module name such as `"libc.so.6"` restricts the search. Some newer Frida releases deprecate or remove the global one-argument form; if your version rejects it, use `Module.getGlobalExportByName("check_license")` or the two-argument module form. The hook logic is unchanged. This course's `solutions/frida/hook.js` uses the API named in the assignment; adjust only if your installed Frida requires it.

`frida -f ./labs/build/frida_target` spawns the program under Frida's control; `-l solutions/frida/hook.js` loads the script; `--no-pause` resumes immediately after loading instead of waiting for you to type `%resume`. Attaching to an existing process uses `-n <name>` or `-p <pid>`. Spawning is more reliable for short-lived programs because there is no race between process start and hook installation. Attaching is useful when the process is already running and you cannot restart it.

### Resolving the target

`frida_target` exports `check_license` as a global function:

```text
int check_license(const char *candidate) {
    return candidate != NULL && strcmp(candidate, "frida-rocks") == 0;
}
```

`main` reads the `LICENSE` environment variable, calls `check_license`, and prints `LICENSE OK` or `DENIED`. The symbol is visible because the build does not strip it. If it were stripped, you would find the address another way: search for the string `frida-rocks`, find its cross-references in Ghidra, or use `frida-trace` to log `strcmp` calls and their arguments.

The hook script is short:

```text
const check = Module.getExportByName(null, "check_license");
console.log("[+] check_license at " + check);

Interceptor.attach(check, {
    onEnter(args) {
        const candidate = args[0].isNull() ? "<null>" : args[0].readUtf8String();
        console.log("[+] candidate = " + candidate);
    },
    onLeave(retval) {
        console.log("[+] original return = " + retval.toInt32());
        retval.replace(1);
    }
});
```

`args[0]` is the first argument (`rdi` on x86-64). `readUtf8String()` follows the pointer and decodes a NUL-terminated UTF-8 string; guard against `NULL` before dereferencing. `retval.toInt32()` reads the original return in `eax`. `retval.replace(1)` forces the caller to see `true`, which is enough to make `main` print `LICENSE OK`.

### Installing Frida

Frida is not installed on the machine used to write this chapter, so the Frida run below is documented as an expected session, not observed output. Install the client tools with:

```bash
python3 -m pip install --user frida-tools
```

Then verify `frida --version`. On distributions that package Frida, the package manager may be preferable. The Python client and the injected agent must be compatible; installing `frida-tools` brings a matching `frida` Python package.


Only instrument software you own or are explicitly authorized to test. `frida_target` is a benign course binary with source in `labs/src/frida_target.c`. For unknown samples, use an isolated VM; do not attach Frida to processes handling real credentials or production traffic.

## Walkthrough

First confirm the target's behavior without instrumentation:

```bash
LICENSE=wrong ./labs/build/frida_target
LICENSE=frida-rocks ./labs/build/frida_target
```

```text
DENIED
LICENSE OK
```

Inspect the exported symbol. Either command is enough:

```bash
nm -D labs/build/frida_target | grep check_license
readelf -sW labs/build/frida_target | grep check_license
```

Observed output on this machine:

```text
0000000000401156 T check_license
    11: 0000000000401156    54 FUNC    GLOBAL DEFAULT   12 check_license
```

Because Frida is unavailable here, use GDB to perform the same investigation. Stop at `check_license` with `LICENSE=wrong`, read the argument, finish the function, and print the return:

```bash
LICENSE=wrong gdb -q -batch \
  -ex 'set pagination off' -ex 'set debuginfod enabled off' \
  -ex 'break check_license' -ex 'run' \
  -ex 'x/s $rdi' -ex 'finish' -ex 'print $eax' \
  --args ./labs/build/frida_target
```

Observed output:

```text
Breakpoint 1 at 0x40115e
Breakpoint 1, 0x000000000040115e in check_license ()
0x7fffffffe907:	"wrong"
0x00000000004011ae in main ()
$1 = 0
```

The candidate is `wrong`, and the original return is `0`. Force the return to `1` and continue; the caller prints success even though the string is wrong:

```bash
LICENSE=wrong gdb -q -batch \
  -ex 'set pagination off' -ex 'set debuginfod enabled off' \
  -ex 'break check_license' -ex 'run' \
  -ex 'x/s $rdi' -ex 'return (int)1' -ex 'continue' \
  --args ./labs/build/frida_target
```

Observed output:

```text
Breakpoint 1 at 0x40115e
Breakpoint 1, 0x000000000040115e in check_license ()
0x7fffffffe907:	"wrong"
LICENSE OK
[Inferior 1 (process 164585) exited normally]
```

This is the exact decision the Frida `onLeave` hook changes, just through GDB. `return (int)1` sets `eax` and unwinds; `retval.replace(1)` sets the return value after the real function runs. The observable result is the same.

If Frida were installed, the full command would be:

```bash
LICENSE=wrong frida -f ./labs/build/frida_target \
  -l solutions/frida/hook.js --no-pause
```

Expected session on a compatible Frida installation (illustrative; not run here):

```text
[Local::frida_target]-> [+] check_license at 0x401156
[Local::frida_target]-> [+] candidate = wrong
[Local::frida_target]-> [+] original return = 0
[Local::frida_target]-> LICENSE OK
```

The exact prompt, address formatting, and startup banner vary by Frida version. The important sequence is: the hook resolves `check_license`, prints the candidate `wrong`, prints the original return `0`, replaces it with `1`, and the program prints `LICENSE OK`. Try `LICENSE=frida-rocks` and the candidate changes, while the return is already `1`.

## Lab

Work from the repository root.

1. Install the Frida client tools with `python3 -m pip install --user frida-tools` and check `frida --version`. If installation is impossible, record that and continue with the fallback steps; do not claim a Frida run.
2. Establish the baseline: `LICENSE=wrong ./labs/build/frida_target` prints `DENIED`; `LICENSE=frida-rocks ./labs/build/frida_target` prints `LICENSE OK`.
3. Run `nm -D` and `readelf -sW` on the target. Record the symbol name, address, size, and binding. Explain why an exported symbol is easier to hook than a static one.
4. Read `solutions/frida/hook.js`. Identify the API that resolves the function, the callback that reads the argument, and the callback that changes the return.
5. Read `labs/src/frida_target.c`. Explain where `LICENSE` enters the process and why `getenv` is not the function being hooked.
6. If Frida is available, run the command with `LICENSE=wrong`, capture the candidate and original return, and verify the forced result. Then run with `LICENSE=frida-rocks` and compare.
7. If Frida is unavailable, run both GDB fallback commands from the walkthrough. Record the candidate and the return, then show that forcing `1` changes the program's output.
8. Change the script in a copy under `/tmp` to print `retval.toInt32()` but not replace it. Predict the output for `LICENSE=wrong` before running. Do not edit the repository copy.

Deliverable: the symbol address, the candidate string, the original return value, and one sentence explaining the difference between forcing a return in GDB and replacing it in Frida.

## Checkpoint

1. What does `Module.getExportByName(null, "check_license")` return, and what does the `null` mean?
2. Why is `args[0].isNull()` checked before `readUtf8String()`?
3. What is the difference between `onEnter` and `onLeave`?
4. Why might spawning (`-f`) be more reliable than attaching for this target?
5. What does `retval.replace(1)` change, and what does it not change?

<details><summary>Answer</summary>

1. It returns the address of the exported `check_license` symbol. `null` means the search is not restricted to one module; all loaded modules are considered.
2. `readUtf8String()` dereferences the pointer; a null pointer would fault or produce an invalid read. The guard prints `<null>` instead.
3. `onEnter` runs before the original function body and receives the argument array. `onLeave` runs after the body and receives the return value, which it can inspect or replace.
4. Spawning starts the process under Frida's control, so the hook is installed without racing the program's startup. Attaching requires the process to still be alive and reachable, and a short program may finish first.
5. It changes the value the caller receives in `eax` for this invocation. It does not modify the function's code, the string comparison, or the binary on disk; a new run without the hook returns the original value.

</details>

## Troubleshooting

- **`frida: command not found` after installation.** The user-level script directory is not on `PATH`. Run `python3 -m frida_tools` or add the directory printed by `python3 -m site --user-base` plus `/bin` to `PATH`.
- **`Unable to find export 'check_license'`.** The binary may be stripped, the symbol may be local rather than exported, or the script may use an API your Frida version removed. Check with `nm -D` and `readelf -sW`; try `Module.getGlobalExportByName("check_license")`, or locate the function by tracing `strcmp` with `frida-trace`.
- **Spawning or attaching fails with a permission error.** Attaching to another process may be restricted by `ptrace_scope` or container policies. Prefer `-f` to spawn your own process, run as the same user, and avoid trying to attach to system services.

## Further reading

- [Frida documentation](https://frida.re/docs/) — the JavaScript API, `Interceptor`, and the `frida` CLI.
- [GDB documentation](https://sourceware.org/gdb/documentation/) — the fallback used here for breakpoints, arguments, and forced returns.
- [System V ABI on OSDev](https://wiki.osdev.org/System_V_ABI) — why the first argument is in `rdi` and the return is in `rax`.
