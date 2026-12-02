# Evidence-Driven Analysis

> Week 5 · ~90 min · Prerequisites: [GDB Automation and Memory Patching](14-gdb-scripting.md)

## What you will learn

- Separate raw observations from the conclusions you draw from them.
- Keep an evidence log with commands, hashes, tool versions, and captured output.
- Correlate static disassembly with dynamic runs that differ in one variable.
- Write a short, reproducible report another analyst can verify.

## Why it matters

Reverse engineering produces many small observations: a string, a branch, an exit code.
"The anti-debug check is bypassed" is an interpretation, not evidence, and it may be
wrong. A report makes the interpretation checkable by recording what was run, what came
back, and which artifact was used. This matters when a colleague repeats the work or
when you return weeks later and cannot remember which binary you patched. Reproducibility
also proves you analyzed a copy and never modified the original.

## Background

### Observation versus inference

An **observation** is something a command printed: `debugger detected`, exit status 1,
a `ptrace` call at a named PLT entry. An **inference** is the meaning you assign. Keep
both, but label them differently: if the inference is wrong, the observation remains
useful.

### The evidence log

One row per claim, filled in while you work rather than from memory.

| Field | What to record |
|---|---|
| ID | A short label such as `E1`, so the report can cite it |
| Claim | One sentence the evidence supports |
| Command | Exact command line, including arguments and environment variables |
| Working directory | Usually the repository root, so relative paths resolve |
| Artifact | Path plus SHA-256 of the file actually executed |
| Toolchain | Debugger, compiler, and ImHex versions when relevant |
| Observed | Verbatim output, or a log file named by the row |
| Confidence | `confirmed`, `probable`, or `open` |

`confirmed` means reproduced twice or independently verified. `probable` means one clean
observation with no contradiction. `open` means an untested hypothesis. Do not upgrade
`probable` to `confirmed` because a result is convenient. Store raw output in files named
by the row when it is longer than a line; the table then points to evidence instead of
paraphrasing it.

### Reproducible commands

Run from the repository root and copy commands literally. Record the binary hash because
`make labs` can rebuild it and change addresses. Record tool versions because GDB output
and ImHex labels change. Avoid presenting an address such as `0x401050` as permanent: it
belongs to one build. Prefer stable anchors — symbol names, imported functions, strings,
and behavior. Include shell state that affects the result, such as `DEBUGINFOD_URLS=` or
a change of directory. If a command consumes another file, record that file's hash too.

### Differential experiments

Change one variable at a time and compare outcomes: right key, wrong key, under a
debugger, under a debugger with the check patched. The differences identify the branch
responsible for each output; static disassembly explains why. If you change two things
at once, you cannot tell which produced the result.

> Safety: only analyze software you own or are authorized to test. Run unknown samples
> in an isolated VM with no network access. `crackme3_antidebug` is benign and its source
> is included in `labs/src/`.

## Walkthrough

All commands run from the repository root. Record what the artifact is; your hash will
differ if you rebuilt the labs.

```bash
file labs/build/crackme3_antidebug
sha256sum labs/build/crackme3_antidebug
strings -a labs/build/crackme3_antidebug | grep -E 'debugger|GRANT|DENIED|let-me-in'
```

```text
labs/build/crackme3_antidebug: ELF 64-bit LSB executable, x86-64, ...
89d083c77bc3d430d1fff3e6aff72cc2e785d32a9edb5f1a13dd3ec7f747b9ff  labs/build/crackme3_antidebug
debugger detected
DENIED
let-me-in
ACCESS GRANTED
```

Run the two no-debugger conditions.

```bash
./labs/build/crackme3_antidebug let-me-in; echo "exit=$?"
./labs/build/crackme3_antidebug wrong; echo "exit=$?"
```

```text
ACCESS GRANTED
exit=0
DENIED
exit=1
```

The third condition starts the program under GDB. `DEBUGINFOD_URLS=` avoids a prompt on
machines with debuginfod configured.

```bash
DEBUGINFOD_URLS= gdb -q -batch \
  -ex 'run let-me-in' \
  --args ./labs/build/crackme3_antidebug
```

```text
debugger detected
[Inferior 1 (process 12345) exited with code 01]
```

The fourth condition loads the repository's bypass script. It breaks on `ptrace@plt`
and returns zero instead of letting the real call run.

```bash
DEBUGINFOD_URLS= gdb -q -batch -x solutions/gdb/bypass_antidebug.gdb \
  --args ./labs/build/crackme3_antidebug let-me-in
```

```text
Breakpoint 1 at 0x401050
ACCESS GRANTED
[Inferior 1 (process 12345) exited normally]
```

The address is specific to the reference build. The script's final `run let-me-in`
supplies the key, so this demonstrates removal of the debugger check, not discovery of
the key.

Static evidence explains the branch.

```bash
objdump -d --no-show-raw-insn labs/build/crackme3_antidebug |
  sed -n '/<main>:/,/^$/p'
```

```text
40117e: call   401050 <ptrace@plt>
401183: cmp    $0xffffffffffffffff,%rax
401187: jne    40119a <main+0x44>
401189: mov    $0x402004,%edi
40118e: call   401030 <puts@plt>
401193: mov    $0x1,%eax
401198: jmp    4011ed <main+0x97>
```

`nm -D labs/build/crackme3_antidebug | grep ptrace` shows the import as
`ptrace@GLIBC_2.2.5`. The comparison against `-1` and the following `puts` call match
the observed `debugger detected` output. The bypass makes
the call return zero, so `jne` is taken and execution reaches the key comparison.

| ID | Variable | Observed | Inference |
|---|---|---|---|
| E1 | correct key, no debugger | `ACCESS GRANTED`, exit 0 | key check accepts `let-me-in` |
| E2 | wrong key, no debugger | `DENIED`, exit 1 | key check rejects other input |
| E3 | correct key, under GDB | `debugger detected`, exit 1 | detection happens before the key check |
| E4 | correct key, bypass script | `ACCESS GRANTED`, exit 0 | forcing `ptrace` to return 0 removes detection |

E4 leaves the binary hash unchanged because GDB changes the return value at runtime. An
on-disk patch is a new artifact with a new hash and its own evidence row.

## Lab

**Working directory:** repository root. Your deliverable is a one-page report saved as
`labs/build/crackme3-report.md`; it is a lab artifact, not a repository source file.

1. Collect metadata: `file`, `sha256sum`, and `gdb --version`. Put the commands and
   observed values in the report header.
2. Reproduce E1–E4. Capture stdout and exit status verbatim; include the GDB version and
   any environment variable. Note that process IDs and breakpoint addresses vary.
3. Run the `objdump` command and quote only the instructions supporting the `ptrace`
   branch claim. State that addresses are build-specific.
4. Fill in the skeleton below. Every factual sentence in the summary must cite an
   evidence row.
5. Review as a stranger: pick one row, run its command, and compare. If it fails, fix the
   command or mark the row `open`.

```text
# Analysis report: crackme3_antidebug

Analyst: <name>
Date: <date>
Artifact: labs/build/crackme3_antidebug
SHA-256: <sha256sum output>
Toolchain: gdb <version>, <compiler/version if known>

## Summary

<Three or four sentences stating the anti-debug mechanism, the key behavior, and the
runtime bypass. Cite evidence IDs.>

## Evidence

| ID | Claim | Command | Observed | Confidence |
|----|-------|---------|----------|------------|
| E1 | ... | `./labs/build/crackme3_antidebug let-me-in` | `ACCESS GRANTED`, exit 0 | confirmed |
| E2 | ... | `./labs/build/crackme3_antidebug wrong` | `DENIED`, exit 1 | confirmed |
| E3 | ... | `DEBUGINFOD_URLS= gdb ...` | `debugger detected`, exit 1 | confirmed |
| E4 | ... | `... -x solutions/gdb/bypass_antidebug.gdb ...` | `ACCESS GRANTED`, exit 0 | confirmed |

## Static correlation

<Quote the ptrace call, the comparison with -1, and the branch. Explain how they match
E3 and E4. State that addresses are build-specific.>

## Limitations

<What was not tested: on-disk patching, other debuggers, other builds. Note that the
bypass script supplies the key and does not prove key discovery.>

## Reproduction

<Exact commands, working directory, hashes, and versions; mention DEBUGINFOD_URLS.>
```

## Checkpoint

1. Why record the SHA-256 when the path is already in the report?
2. Why does `debugger detected` appear even with the correct key?
3. What does E4 prove, and what does it *not* prove?
4. Which GDB output is stable enough to quote, and which is build-specific?

<details><summary>Answer</summary>
The path can point to a different build tomorrow. The hash identifies the bytes that
produced the observations, so a reader can tell whether a failed reproduction used the
same artifact.
</details>

<details><summary>Answer</summary>
`ptrace(PTRACE_TRACEME)` runs before the argument count and key comparison. A debugger
makes it fail, so the program exits before examining `argv[1]`.
</details>

<details><summary>Answer</summary>
E4 proves that forcing the `ptrace` return value to zero removes the anti-debug branch,
after which the key check succeeds. It does not prove independent key discovery, because
the script runs the program with `let-me-in`.
</details>

<details><summary>Answer</summary>
Stable: the imported symbol `ptrace@GLIBC_2.2.5`, check order, strings, branch structure,
and behavior. Build-specific: absolute addresses such as `0x401050`, offsets within
`main`, and the process ID.
</details>

## Troubleshooting

**GDB prints a debuginfod prompt and waits.** Put `DEBUGINFOD_URLS=` in front of `gdb`,
or set `set debuginfod enabled off` in `~/.gdbinit`. This is a documentation-download
feature, not part of the sample.

**GDB cannot resolve `ptrace@plt`.** Use `break ptrace` instead, and confirm you are in
the repository root with the binary you built. Addresses change when the binary is
rebuilt; use the address GDB prints.

**GDB reports `ptrace: Operation not permitted`.** Some containers restrict `ptrace`.
Run as your normal user, check `/proc/sys/kernel/yama/ptrace_scope`, and use a terminal
where debugging is permitted. Do not weaken a shared machine's system policy.

## Further reading

- [GDB documentation](https://sourceware.org/gdb/documentation/)
- [Ghidra](https://ghidra-sre.org/)
- [ImHex documentation](https://docs.werwolv.net/)
