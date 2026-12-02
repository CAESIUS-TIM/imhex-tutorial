# Reverse Engineering with ImHex

An eight-week, lab-first course for programmers who have never reversed a binary.
ImHex is the spine for binary and file-format work; Ghidra, GDB, Frida, YARA and UPX
cover static code, dynamic analysis, patching and detection.

## What you will be able to do

- Read a binary as bytes, integers, structures and a memory image.
- Write Pattern Language (`.hexpat`) parsers and validate them headlessly.
- Reverse an ELF binary in Ghidra and a running process in GDB.
- Extract a wire format from a packet capture and decode schema-less serialization.
- Patch a file safely, repair checksums, and verify the result.
- Write evidence-backed YARA rules and a short reverse-engineering report.

## Course structure

| Week | Theme | Chapters |
|---|---|---|
| 1 | Foundations | 02–04 |
| 2 | Pattern Language and ELF | 05–08 |
| 3 | Static analysis with Ghidra | 09–12 |
| 4 | Dynamic analysis with GDB and Frida | 13–16 |
| 5 | Formats and protocols | 17–20 |
| 6 | Patching, anti-analysis and detection | 21–25 |
| 7–8 | Capstone | 26–28 |

The full table of contents is in [`src/SUMMARY.md`](src/SUMMARY.md). Every chapter has a
lab, a checkpoint and troubleshooting notes. The three-track capstone is in
[`src/26-capstone-brief.md`](src/26-capstone-brief.md).

## Quick start

```bash
# 1. Check the toolchain
bash course-tools/doctor.sh

# 2. Generate the synthetic samples
make samples

# 3. Build the lab binaries
make labs

# 4. Run the automated checks
make check

# 5. Read and serve the book
mdbook serve --open
```

If a tool is missing, `doctor.sh` prints the install hint. UPX, Frida and Ghidra are
needed only for their chapters; the rest of the course still builds.

## Repository layout

```
src/                 mdBook source: 27 chapters, 6 appendices, samples
labs/src/            Small C programs built by make labs
course-tools/        Generators, checkers, doctor and link checker
solutions/           Pattern Language, Ghidra notes, GDB, Frida and YARA answers
tests/               Expected JSON and Pattern Language assertions
```

All samples are synthetic and legally safe. No real malware, game assets or ROMs are
used. Analyze only software you own or are authorized to test.

## Verification

`make check` proves the samples regenerate deterministically, the lab binaries behave as
documented, the Pattern Language solutions produce the asserted JSON, the Rust snippets
compile, and every relative link resolves. The pattern checks require ImHex 1.38.x:

```bash
IMHEX_BIN=imhex make check-patterns
```

## License

Prose is licensed under CC BY 4.0; source code and scripts are licensed under MIT.
See [`LICENSE`](LICENSE).
