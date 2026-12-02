# Preface

> Week 0 · ~20 min · Prerequisites: none

## What you will learn

- What reverse engineering is, and what this course does and does not teach.
- How the eight weeks are organized and what each week expects from you.
- How the lab-first method, checkpoints and troubleshooting sections work.
- Which tool versions the course targets, and the safety rules that apply throughout.

## Why it matters

Reverse engineering is how you answer questions that source code cannot: what a file
format really contains, what a stripped program checks, what a protocol sends over the
wire, or why a binary behaves differently from its documentation. Programmers often meet
these questions during incident response, interoperability work, malware triage, legacy
maintenance and security review. The skill is not magic and it is not only for security
specialists; it is structured observation, careful record keeping and repeated
hypothesis testing. This course teaches that structure with small, legal samples so you
can practise the loop before you meet a binary that matters.

## Background

### What reverse engineering is

Reverse engineering (RE) is the process of recovering the design and behaviour of a
system from its artifacts rather than from its source. In this course the artifacts are
files and Linux x86-64 programs. You will read bytes in a hex editor, describe their
structure, disassemble and decompile code, watch a process at run time, and turn the
result into a parser, a patch, a detection rule or a short report.

RE is not the same as exploitation. You will not write shellcode or attack a live
service. You will learn to explain what a binary does, prove the claim with evidence, and
change behaviour only in samples you own.

### Who this course is for

The course assumes you can program in at least one language and are comfortable with a
terminal. It does not assume prior assembly, operating-systems or security experience.
If you have used a debugger before, some weeks will move faster; if you have never seen a
hex dump, week 1 starts slowly on purpose. The examples are Linux x86-64 ELF, with one
PE comparison in week 3. Windows kernel, macOS, mobile and real malware are out of scope.

You need roughly 6–8 hours per week for eight weeks. At 4 hours per week the same
material stretches to about twelve weeks; the chapters do not change, only the pace. Do
not skip the labs to save time. The reading explains the vocabulary, but the labs are
where the vocabulary becomes an observation you can trust.

### What the course promises

By the end you will be able to:

- read an unknown file as bytes and recover its field layout;
- write and test an ImHex Pattern Language parser for that layout;
- reverse a small ELF program statically in Ghidra and dynamically in GDB;
- extract a protocol from a packet capture and decode schema-less serialization;
- patch a binary safely, repair a checksum, and verify the result;
- write evidence-backed YARA rules and a concise analysis report.

Those outcomes are demonstrated in the labs and in the three-track capstone, not just
described. Every chapter ends with a checkpoint you can answer without looking, and the
repository contains automated checks that prove the samples, lab binaries, patterns and
Rust snippets still work.

### The schedule

```text
Week  Theme                                   Chapters
----  --------------------------------------  --------------------------------
1     Foundations                             02-data, 03-asm, 04-imhex-tour
2     Pattern Language and ELF                05-hexpat-1, 06-hexpat-2, 07-elf,
                                              08-cdb-lab
3     Static analysis with Ghidra             09-ghidra, 10-ghidra-structures,
                                              11-crackme-static, 12-pe
4     Dynamic analysis with GDB and Frida     13-gdb, 14-gdb-scripting,
                                              15-observability, 16-frida
5     Formats and protocols                   17-dynamic-report,
                                              18-unknown-format, 19-real-formats,
                                              20-protocol
6     Patching, anti-analysis and detection   21-serialization, 22-patching,
                                              23-packing, 24-yara, 25-malware-like
7–8   Capstone                                26-capstone-brief,
                                              27-capstone-workshop,
                                              28-capstone-review
```

Week 1 builds the byte-level and machine-level vocabulary. Week 2 turns that vocabulary
into Pattern Language and applies it to ELF and the course's synthetic CDB container.
Weeks 3 and 4 split static and dynamic code analysis. Weeks 5 and 6 apply the same
habits to formats, protocols, patching and detection. The last two weeks are a guided
capstone with three tracks: an unknown format, a stripped crackme, or a protocol capture.

### Lab-first, evidence-first

Each chapter follows the same shape: a short list of outcomes, an explanation of why the
topic matters, the background you need, a worked example, then a lab with commands you
can paste from the repository root. Expected output appears in a separate `text` block.
When output depends on the compiler, libc version or address-space layout, the chapter
says so instead of pretending the numbers are universal.

Record what you observe. A finding without a command and its output is a guess. The
course uses small synthetic samples precisely so that you can compare your result with a
known answer while you build the habit of writing down evidence.

### Checkpoints and troubleshooting

Checkpoints are short retrieval exercises, not exams. Try to answer before opening the
`<details>` block; the act of recalling is what makes the material stick. Troubleshooting
sections list the three failures learners most often hit in that chapter, with the fix.
If your error is not listed, read the message literally and check paths and versions
before changing the sample.

### Safety and ethics

Only analyze software you own, software you have written, or software you have explicit
permission to test. The samples in this repository are synthetic and benign, and the
`malware_like` program is source-provided and harmless. If you later analyze an unknown
sample, use an isolated virtual machine with no access to your real credentials or
network. Do not run unknown code on your workstation, and do not use the techniques here
to bypass licensing or access controls on software you do not own.

### Version pins

The course targets ImHex 1.38.x, Ghidra 11.x, GDB 15+, Python 3.11+, stable Rust,
mdBook 0.4.x or 0.5.x, gcc 13+ and binutils 2.40+. Newer patch releases usually work;
older major versions may use different UI labels or CLI flags. Chapter 1 verifies your
installation with `course-tools/doctor.sh`. Screenshots are deliberately avoided: menu
labels and panel names can change between ImHex releases, so the text names the concept
and tells you where to look.

## Walkthrough

A typical week has three passes. First, read the chapter without running anything and
write down the terms you cannot define. Second, run the walkthrough commands exactly as
shown and compare your output with the expected block. Third, do the lab from a clean
terminal: change one variable at a time, and keep a small log of the command, the
observed result and the conclusion.

For example, in week 1 you will meet this header:

```text
00000000: 43 44 42 31 01 00 01 00 80 85 74 67 00 00 00 00  CDB1......tg....
```

The walkthrough teaches you to read `43 44 42 31` as the ASCII string `CDB1`, `01 00` as
the little-endian 16-bit value 1, and the eight timestamp bytes as a 64-bit integer. The
lab asks you to repeat the decoding yourself, first by hand and then in ImHex. That
pattern — predict, observe, explain the difference — repeats in every later chapter.

## Lab

This orientation lab takes about ten minutes and verifies that you are in the right
directory with the committed samples.

1. Confirm the repository root. Every command in the course is run from here.

   ```bash
   pwd
   ls src/assets/samples
   ```

   Expected output (the exact order may vary):

   ```text
   /home/you/imhex-tutorial
   cdb-badcrc.cdb
   cdb-truncated.cdb
   cdb-v1.cdb
   cdb-v2.cdb
   mystery.bin
   serialization.bin
   session-payloads.bin
   session.pcap
   tiny.png
   ```

2. Look at the first sixteen bytes of the smallest container.

   ```bash
   xxd -g1 -l 16 src/assets/samples/cdb-v1.cdb
   ```

   Expected output:

   ```text
   00000000: 43 44 42 31 01 00 01 00 80 85 74 67 00 00 00 00  CDB1......tg....
   ```

3. Without opening any other file, answer: what is the magic, and what is the version?
   Keep your answer; chapter 2 explains why the version bytes are ordered `01 00` rather
   than `00 01`.

4. Install the tools next. Follow [Setup and Toolchain](01-setup.md) before chapter 2.

## Checkpoint

1. In one sentence, what is reverse engineering?

   <details><summary>Answer</summary>
   Recovering the structure and behaviour of a system from its artifacts — bytes,
   binaries, protocols — instead of from its source code.
   </details>

2. What is the difference between static and dynamic analysis?

   <details><summary>Answer</summary>
   Static analysis examines files without running them (hex views, disassembly,
   decompilation). Dynamic analysis observes a running process (GDB, Frida, strace,
   /proc).
   </details>

3. Why does the course use synthetic samples?

   <details><summary>Answer</summary>
   They are legal to share, small enough to decode by hand, and have known expected
   output, so you can check your method without risking real malware or copyrighted
   material.
   </details>

4. How many hours per week does the schedule assume, and what happens at a slower pace?

   <details><summary>Answer</summary>
   Six to eight hours per week. At four hours per week the same eight weeks of material
   stretches to about twelve weeks; no chapters are skipped.
   </details>

5. What must you do before analyzing a binary you did not write?

   <details><summary>Answer</summary>
   Confirm you own it or have explicit authorization, and for unknown samples use an
   isolated VM with no access to real credentials or your normal network.
   </details>

## Troubleshooting

### `xxd: command not found`

`xxd` ships with Vim on most distributions. Install `vim-common` on Debian/Ubuntu or
`vim` on Arch, or use `od -Ax -tx1z -N 16 src/assets/samples/cdb-v1.cdb` as a fallback.

### The sample directory is empty or a file is missing

The samples are generated and committed, but a partial clone or an accidental `make
clean` can remove build outputs. Run `make samples` from the repository root. It rewrites
every sample deterministically; no network is required.

### Commands fail with `No such file or directory`

Almost always the shell is not in the repository root, or the path was typed relative to
`src/`. Run `pwd` and check that it ends in `imhex-tutorial`, then repeat the command
exactly as written. Every lab states its working directory once, and all paths in this
course are relative to the repository root.

## Further reading

- [ImHex documentation](https://docs.werwolv.net/) — the manual for the editor used
  throughout the course.
- [WerWolv: file format reverse engineering](https://werwolv.net/posts/file_format_reverse_engineering/)
  — the workflow behind the Pattern Language, from ImHex's author.
- [Ghidra](https://ghidra-sre.org/) — the static analysis suite used in weeks 3 and 7–8.
