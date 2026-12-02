# Ghidra Basics

> Week 3 · ~90 min · Prerequisites: [Pattern Language III and the CDB Lab](08-cdb-lab.md)

## What you will learn

- Install Ghidra 11.x with a supported JDK and create a non-shared project.
- Import an ELF, run auto-analysis, and navigate the CodeBrowser.
- Find a function in the Symbol Tree, search strings, and follow cross-references.
- Read decompiler output well enough to locate the key comparison in `crackme1`.

## Why it matters

A compiler turns source into machine code that no longer carries names, comments, or obvious structure. Ghidra rebuilds an approximation of that structure: functions, call sites, strings, data types, and C-like decompilation. That is the difference between staring at a hexdump of `.text` and reading a `main` that compares your input with a literal key. Every later static-analysis chapter depends on the navigation habits you build here, and those habits transfer to other disassemblers.

## Background

### What Ghidra is

Ghidra is the NSA’s software reverse-engineering framework, written mostly in Java with a Swing interface. Ghidra 11.2 and later expect JDK 21; 11.0 and 11.1 used JDK 17, so match the release notes. A too-old runtime fails at startup. It loads a binary through a loader, builds a program database, then runs analyzers that disassemble code, discover functions, resolve references, collect strings, and apply types. Ghidra is not installed on the machine used to prepare this course, so the steps below are instructions, not a transcript. The `file`, `strings`, and `objdump` observations were run against the repository binaries.

### Projects and the program database

A non-shared project is a directory containing a `.gpr` file and a `.rep` repository. Importing copies the original into the project and stores its analysis database there; the file on disk is not modified. That matters later: patch the on-disk sample, not the Ghidra copy. On import, the ELF loader proposes a language such as `x86:LE:64:default`; auto-analysis then finds functions and references. Skip analysis and the Listing still shows bytes, but the decompiler has little to work with.

### Addresses are not the lesson

A non-PIE executable such as `crackme1` is linked at a fixed base, typically `0x400000`, and Ghidra shows addresses in that range. A PIE executable may be rebased in the project. A rebuild with another compiler can move every function. Record anchors instead: the symbol `main`, the string `REV_IS_FUN_2026`, the import `strcmp`, the messages, and the pattern `test eax,eax` followed by a conditional jump. Anchors survive recompilation; bare addresses do not.

### What the compiler did

`labs/src/crackme1.c` is deliberately small:

```text
const char *key = "REV_IS_FUN_2026";
if (strcmp(argv[1], key) == 0) {
    puts("ACCESS GRANTED");
} else {
    puts("DENIED");
}
```

At `-O0`, the key lives in a stack slot, `strcmp` returns zero on equality, and a conditional jump chooses between the two `puts` calls. Higher optimisation may inline the key or expand `strcmp`, but the same anchors remain: the key bytes, the comparison, and the branch to the success message.

## Walkthrough

### Install and launch

Check Java first; current 11.x releases expect JDK 21, while 11.0 and 11.1 used JDK 17.

```bash
java -version
```

```text
openjdk version "21.0.7" 2025-04-15
OpenJDK 64-Bit Server VM (build 21.0.7+6, mixed mode)
```

Download an 11.x archive from the official site or GitHub releases, unpack it, and run the launcher. The archive name includes a date, so use a glob.

```bash
mkdir -p "$HOME/opt"
unzip ghidra_11.*_PUBLIC_*.zip -d "$HOME/opt"
"$HOME"/opt/ghidra_11.*_PUBLIC/ghidraRun
```

Confirm the version is 11.x. Accept the default user settings on first launch.

### Inspect the target before importing

From the repository root, build the labs if needed and check the strings.

```bash
make labs
file labs/build/crackme1
strings -a -t x labs/build/crackme1 | grep -E 'DENIED|REV_IS_FUN_2026|ACCESS GRANTED'
```

Expected:

```text
labs/build/crackme1: ELF 64-bit LSB executable, x86-64, ... not stripped
    2004 DENIED
    200b REV_IS_FUN_2026
    201b ACCESS GRANTED
```

Those are file offsets. `.rodata` starts at file offset `0x2000` and virtual address `0x402000`, so the key at `0x200b` appears at `0x40200b`. Ghidra shows virtual addresses.

Disassemble `main` to see the check before Ghidra does any work:

```bash
objdump -d --no-show-raw-insn labs/build/crackme1 | sed -n '/<main>:/,/^$/p'
```

Excerpt from this build:

```text
0000000000401146 <main>:
  401155: cmpl   $0x2,-0x14(%rbp)
  401159: je     40116c <main+0x26>
  40116c: movq   $0x40200b,-0x8(%rbp)
  401189: call   401040 <strcmp@plt>
  40118e: test   %eax,%eax
  401190: jne    4011a3 <main+0x5d>
  401192: mov    $0x40201b,%edi
  401197: call   401030 <puts@plt>
```

The key address is loaded, passed to `strcmp`, and the result is tested in `eax`. The `jne` skips the `ACCESS GRANTED` path when the strings differ. Your compiler may use `lea` or reorder blocks.

### Create a project and import

1. **File > New Project…**, choose **Non-Shared Project**, and create `imhex-course` under a directory outside the repository.
2. **File > Import File…**, select `labs/build/crackme1`, and confirm. The summary should show ELF and language `x86:LE:64:default`.
3. Double-click the program and choose **Yes** when asked to analyze. If you missed the prompt, use **Analysis > Auto Analyze…** with defaults.

Wait for analysis to finish; opening the CodeBrowser early gives a misleadingly empty Symbol Tree.

### Navigate to main

Enable the Program Trees and Symbol Tree from the **Window** menu if they are hidden, then type `main` into the Symbol Tree filter. Selecting it jumps the Listing and Decompiler to the function. If you see `FUN_00401146` instead, the binary was stripped or the symbol table was not read; `crackme1` is not stripped, so re-import from `labs/build/`.

### Find the key string

Use **Search > For Strings…**, accept the default minimum length, and filter for `REV_IS_FUN`. Double-click the result to jump to `.rodata`. Right-click the address and use **References > Show References to Address**. You should see a reference from `main`; double-click it to return to the instruction that loads the key. The xref is the important habit: the string tells you it exists, the reference tells you which code uses it.

### Read the decompiler

Click inside `main` and open the Decompiler if needed. Ghidra’s output should resemble the following; names, types, and `argv[1]` may render differently.

```text
undefined8 main(int param_1,long param_2)
{
  int iVar1;
  if (param_1 != 2) { puts("DENIED"); return 1; }
  iVar1 = strcmp(*(char **)(param_2 + 8),"REV_IS_FUN_2026");
  if (iVar1 == 0) { puts("ACCESS GRANTED"); return 0; }
  puts("DENIED");
  return 1;
}
```

Check it against the Listing: the argument-count gate, the key string, the `strcmp` call, and the branch to `ACCESS GRANTED`. Do not trust the decompiler without that check.

## Lab

Work from the repository root.

1. Build and confirm the target.

   ```bash
   make labs
   file labs/build/crackme1
   ```

   Expected: ELF 64-bit x86-64, not stripped.

2. Collect command-line anchors.

   ```bash
   strings -a -t x labs/build/crackme1 | grep -E 'DENIED|REV_IS_FUN_2026|ACCESS GRANTED'
   objdump -d --no-show-raw-insn labs/build/crackme1 | sed -n '/<main>:/,/^$/p'
   ```

   Expected: the three strings, a `strcmp@plt` call, `test %eax,%eax`, and `jne`.

3. Create a non-shared Ghidra project named `imhex-course`.

4. Import `labs/build/crackme1`, accept the ELF defaults, and run auto-analysis.

5. Open the CodeBrowser and locate `main` through the Symbol Tree.

6. Find `REV_IS_FUN_2026` with **Search > For Strings…**. Record its address and section. On this build it is `.rodata` at `0x40200b` if the image was not rebased.

7. Follow the reference from the string back to `main` and confirm it is loaded as the second `strcmp` argument.

8. In the Decompiler, identify the argument-count check, the `strcmp` call, the comparison with zero, and the branch to `ACCESS GRANTED`. Record the branch as “`jne` after `test eax,eax` in `main`”, not as a fixed address.

9. Record five anchors: `main`, the key string and section, `strcmp`, both messages, and the conditional branch. Add one sentence on what the branch does when `strcmp` returns non-zero.

Expected decompiler shape (approximate):

```text
if (param_1 != 2) { puts("DENIED"); return 1; }
iVar1 = strcmp(argv[1], "REV_IS_FUN_2026");
if (iVar1 == 0) { puts("ACCESS GRANTED"); return 0; }
puts("DENIED");
return 1;
```

## Checkpoint

1. The key is at file offset `0x200b`, but Ghidra reports `0x40200b`. Why?

<details><summary>Answer</summary>
`.rodata` has file offset `0x2000` and virtual address `0x402000`. The delta is `0x400000`, so `0x200b` maps to `0x40200b`. `strings` prints file offsets; Ghidra prints virtual addresses.
</details>

2. What does `strcmp` return on equality, and which flag does `test eax,eax` set?

<details><summary>Answer</summary>
It returns `0` on equality. `test eax,eax` sets the zero flag when `eax` is zero, so the following `jne` is not taken and control falls through to the success path.
</details>

3. Why is “`main` is at `0x401146`” a weak result?

<details><summary>Answer</summary>
The address depends on compiler, linker flags, optimisation, and PIE. A rebuild can move `main` without changing behaviour. The symbol, key string, `strcmp` call, and branch pattern are stable anchors.
</details>

4. How would you start if the binary were stripped and `main` had no symbol?

<details><summary>Answer</summary>
Start at `_start` and follow the first argument passed to `__libc_start_main`; on x86-64 that is in `RDI` and is `main`. Alternatively, find the message strings and follow their cross-references.
</details>

## Troubleshooting

**Ghidra exits with `UnsupportedClassVersionError`.** The launcher is using an older JDK. Check `java -version`, install the version your release requires (JDK 21 for 11.2+, 17 for 11.0/11.1), set `JAVA_HOME`, and relaunch. Do not bypass the check in the launch script.

**The import is a raw binary and the Symbol Tree is empty.** The loader guessed wrong, often because the file was truncated or renamed. Re-import the original `labs/build/crackme1`, choose the ELF loader explicitly if offered, and confirm `x86:LE:64:default`.

**`main` is missing after analysis.** Analysis may still be running, or you opened a stripped copy. Wait, run **Analysis > Auto Analyze…** again, and check `nm -C labs/build/crackme1 | grep ' main$'`. If the symbol is truly absent, start from the entry point.

## Further reading

- [Ghidra project site](https://ghidra-sre.org/) — downloads, release notes, documentation.
- [NationalSecurityAgency/ghidra on GitHub](https://github.com/NationalSecurityAgency/ghidra) — source and installation guide.
- [Ghidra releases](https://github.com/NationalSecurityAgency/ghidra/releases) — use an 11.x archive.
