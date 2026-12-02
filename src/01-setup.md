# Setup and Toolchain

> Week 0 · ~60 min · Prerequisites: [Preface](00-preface.md)

## What you will learn

- Install or verify every tool the course uses, at the version the chapters expect.
- Read `course-tools/doctor.sh` output and tell a core failure from a chapter-specific block.
- Generate the samples, build the lab binaries, and run the automated checks.
- Serve the book locally and know which labs need optional tools.

## Why it matters

Most confusing early failures are setup failures: an old ImHex without the Pattern
Language CLI, an mdBook that rejects the configuration, or a lab binary that was never
built. Checking versions once saves hours of debugging output that is actually correct.
The course separates the core toolchain from tools only a few chapters need, so a missing
Ghidra or UPX blocks one lab instead of the whole book.

## Background

### What the course needs

The core path — weeks 1, 2, 5 and most of week 6 — needs ImHex, gcc, binutils, GDB,
Python, Rust, mdBook and YARA. Ghidra is required for week 3 and capstone track B; Frida
for chapter 16; UPX for chapter 23. The execution environment for this course is Linux
x86-64. Other platforms can run ImHex and Ghidra, but the labs assume ELF binaries,
`/proc`, `ptrace` and the System V calling convention.

```text
Tool          Version floor   Used for
------------  --------------  --------------------------------------------
ImHex         1.38.0          hex editing, Pattern Language, CLI checks
Ghidra        11.x            static decompilation, weeks 3 and capstone B
GDB           15+             dynamic analysis, weeks 3–4
Python        3.11+           generators, checkers, protocol work
Rust          stable          the optional playground snippets
mdBook        0.4.x or 0.5.x  building and testing this book
gcc           13+             compiling the lab C programs
binutils      2.40+           readelf, objdump, strings
YARA          4.x             detection rules, chapter 24
UPX           current         packing lab, chapter 23 (optional)
Frida         current         hooking lab, chapter 16 (optional)
```

Newer patch releases are usually fine. Older ImHex builds may lack `--pl format`, older
GDB may miss a command used in a walkthrough, and older mdBook may parse `book.toml`
differently. If a UI label differs, use the installed label; wording changes between
releases.

### Installing the core tools

**ImHex 1.38.x.** Download the Linux release from the
[ImHex releases page](https://github.com/WerWolv/ImHex/releases). The AppImage is the
least invasive option:

```bash
# Adjust the filename to the release you downloaded.
chmod +x imhex-1.38.1-x86_64.AppImage
mkdir -p "$HOME/.local/bin"
mv imhex-1.38.1-x86_64.AppImage "$HOME/.local/bin/imhex"
imhex --pl --help
```

The last command must print the Pattern Language CLI usage with a `format` subcommand.
Some builds print nothing for `imhex --version`; use **Help → About** for the exact
version. Check `command -v imhex` before installing another copy.

**Ghidra 11.x.** Download the public release from [ghidra-sre.org](https://ghidra-sre.org/),
unpack it, and run the launcher:

```bash
unzip ghidra_11.*_PUBLIC.zip -d "$HOME/tools"
"$HOME"/tools/ghidra_11.*/ghidraRun
```

Put `ghidraRun` on `PATH` (for example with a symlink in `~/.local/bin`) so `doctor.sh`
can find it. Ghidra needs a recent JDK; see the release notes for the exact version.

**GDB and binutils.** Install `gdb` and `binutils` (`sudo apt install gdb binutils` or
`sudo pacman -S gdb binutils`). Verify:

```bash
gdb --version | head -1
objdump --version | head -1
readelf --version | head -1
```

**Python 3.11+.** Check `python3 --version`. The generators and checkers use only the
standard library, so the core path needs no virtual environment.

**Rust.** Install a stable toolchain with `rustup` or your package manager.
`rustc --version` and `cargo --version` must both work; the snippets use only `std`.

**mdBook 0.4.x or 0.5.x.** Install with Cargo or your package manager:

```bash
cargo install mdbook --version 0.4.52 --locked
mdbook --version
```

A distribution-provided 0.5.x also works. Keep its directory ahead of any older system
copy on `PATH`.

**gcc 13+.** `make labs` needs a C compiler and linker (`build-essential` or
`base-devel`). Verify `gcc --version`.

**YARA 4.x.** Install the `yara` package and verify `yara --version`. Chapter 24 also
uses ImHex's YARA view when available.

### Installing the chapter-specific tools

Each optional tool unlocks a specific chapter.

**UPX.** Install `upx` (sometimes `upx-ucl`). Chapter 23 packs `hello_stripped`; without
UPX, `make labs` prints a skip line and continues.

**Frida.** Install the CLI and Python bindings into your user environment:

```bash
python3 -m pip install --user frida-tools
frida --version
```

Chapter 16 uses Frida to hook `frida_target`; the binary is built whether or not Frida is
installed.

**tcpdump and mingw (optional).** `check_samples.py` parses the pcap without tcpdump.
The PE fixture is committed, so chapter 12 works without `x86_64-w64-mingw32-gcc`; install
either tool only for an independent view or a rebuild.

### What `doctor.sh` reports

`doctor.sh` prints `OK`, `MISSING` or `BLOCKED`. `MISSING` is a core tool and makes the
script exit non-zero; fix those first. `BLOCKED` is a chapter-specific tool; the script
still exits zero. A trimmed example from the authoring machine:

```text
Core toolchain
imhex                        OK (/usr/bin/imhex)
gcc                          OK (/usr/bin/gcc)
gdb                          OK (/usr/bin/gdb)
python3                      OK (/usr/bin/python3)
mdbook                       OK (/usr/bin/mdbook)
rustc                        OK (/usr/bin/rustc)
yara                         OK (/usr/bin/yara)
ImHex Pattern CLI            OK
ImHex version                1.38.1-6 (require 1.38.x)

Chapter-specific tools
Ghidra                       BLOCKED — Ghidra 11.x is needed for weeks 3 and capstone track B
Frida                        BLOCKED — install frida-tools and the Python bindings for chapter 16
upx                          BLOCKED — UPX is needed for chapter 23; install upx
Core toolchain OK. 3 chapter-specific tool(s) blocked.
```

Your paths and versions will differ. What matters is that every core line says `OK`, the
ImHex Pattern Language CLI is detected, and any `BLOCKED` line names a chapter you have
not reached yet.

## Walkthrough

The repository has five entry points. Run them in this order the first time:

```bash
bash course-tools/doctor.sh   # check versions and PATH
make samples                  # regenerate the committed samples deterministically
make labs                     # compile labs/build/*
make check                    # samples + labs + patterns + book
mdbook serve --open           # read the book in a browser
```

`make samples` writes every sample and expected JSON. It uses no clock or unseeded
randomness, so a second run leaves `git status --porcelain` clean. `make labs` compiles
with `-fno-pie -no-pie` for stable code addresses. `make check` regenerates samples, runs
the lab binaries, executes every Pattern Language solution, compiles the Rust snippets,
builds the HTML and checks every relative link.

The pattern step is the only one that needs ImHex on `PATH`. If ImHex lives elsewhere,
pass its path explicitly:

```bash
IMHEX_BIN=/opt/imhex/AppRun make check-patterns
```

## Lab

Run this lab from the repository root. It verifies the toolchain and proves a few
behaviours before chapter 2.

1. Check the toolchain.

   ```bash
   bash course-tools/doctor.sh
   ```

   Expect `OK` lines, an `ImHex Pattern CLI OK` line, then chapter-specific entries. Fix
   every `MISSING` core line. `BLOCKED` entries are acceptable until their chapters.

2. Generate the samples.

   ```bash
   make samples
   ```

   Expected output is one line per generated file:

   ```text
   src/assets/capstone/capture-raw.bin	...
   src/assets/capstone/capture.pcap	...
   src/assets/capstone/format.bin	...
   src/assets/samples/cdb-v1.cdb	69 bytes
   ...
   tests/samples/expected/cdb-v1.json	...
   ```

   Sizes vary. Confirm the working tree did not change:

   ```bash
   git status --porcelain
   ```

   Expected output: nothing. If files appear, the generator is not matching the
   committed samples; do not edit the samples by hand.

3. Build the lab binaries.

   ```bash
   make labs
   ```

   Expected output ends with one path and size per binary, for example:

   ```text
   labs/build/cdb_tool	21960 bytes
   labs/build/crackme1	16096 bytes
   labs/build/hello_O0	17280 bytes
   ...
   ```

   Sizes vary with compiler and flags. If UPX is absent you will also see:

   ```text
   skip UPX: 'upx' is not installed; chapter 23's packing lab is blocked until it is
   ```

4. Prove one binary behaves as documented.

   ```bash
   ./labs/build/crackme1 REV_IS_FUN_2026
   ./labs/build/crackme1 wrong
   ```

   Expected output:

   ```text
   ACCESS GRANTED
   DENIED
   ```

5. Run the sample and lab checks.

   ```bash
   make check-samples
   make check-labs
   ```

   Expected output begins with `PASS` for each sample and ends with `all lab checks
   passed`. Both checks are independent of ImHex and Ghidra.

6. Run the complete check.

   ```bash
   make check
   ```

   This runs the sample and lab checks, then the Pattern Language checks through
   `IMHEX_BIN` (default `imhex`), then `mdbook test`, `mdbook build` and the link checker.
   Missing optional tools do not fail it; a missing ImHex does.

7. Serve the book.

   ```bash
   mdbook serve --open
   ```

   It prints a local URL, usually `http://localhost:3000`, and opens it. Press `Ctrl+C`
   to stop; edits to `src/*.md` rebuild automatically.

## Checkpoint

1. Which tool is required for the Pattern Language checks but not for `make check-labs`?

   <details><summary>Answer</summary>
   ImHex: the checks call `imhex --pl format ...`; the lab checks only run the C
   binaries.
   </details>

2. What is the difference between `MISSING` and `BLOCKED` in `doctor.sh`?

   <details><summary>Answer</summary>
   `MISSING` is a core tool the whole course needs and makes the script exit non-zero.
   `BLOCKED` is a chapter-specific tool; the core course still runs, and only that
   chapter's lab is unavailable.
   </details>

3. Why does `make samples` have to be deterministic?

   <details><summary>Answer</summary>
   The expected JSON is committed and compared byte-for-byte. A second run must leave
   `git status --porcelain` empty; otherwise the samples and the reference parsers would
   drift apart.
   </details>

4. What does `IMHEX_BIN` do, and when would you set it?

   <details><summary>Answer</summary>
   It tells `check_patterns.py` which ImHex to run, for example an extracted AppImage's
   `AppRun` when ImHex is not on `PATH`.
   </details>

5. A learner has no Ghidra. Which parts of the course still work?

   <details><summary>Answer</summary>
   Everything except the Ghidra labs in week 3 and capstone track B. `doctor.sh` reports
   Ghidra as `BLOCKED`, and the book, samples and other labs continue to work.
   </details>

## Troubleshooting

### `imhex: command not found`, or `--pl` is not recognised

The shell cannot see the executable, or the installed build predates the Pattern
Language CLI. Check `command -v imhex` and `imhex --pl --help`. If you moved an AppImage
to `~/.local/bin`, confirm that directory is on `PATH`. If the AppImage refuses to start
because FUSE is unavailable, extract it once with `./imhex-*.AppImage --appimage-extract`
and use `squashfs-root/AppRun` as `IMHEX_BIN`.

### `mdbook` fails on the configuration or a command is unknown

Run `mdbook --version`. The repository supports 0.4.x and 0.5.x; a much older copy may
not understand the playground table. Install a known version with
`cargo install mdbook --version 0.4.52 --locked` and make sure `~/.cargo/bin` comes
before `/usr/bin` in `PATH`. Re-run `mdbook test` before `mdbook build` to separate a
Rust snippet failure from a configuration failure.

### A chapter-specific tool is missing

`UPX`, `Frida`, `Ghidra` and `tcpdump` are not needed to read the book or finish the
core labs. Install the one you need with the command in the background section, then
re-run `doctor.sh`. Do not replace a missing tool with a mock or skip the lab silently:
the chapter tells you what the tool proves, and the checkers report a blocked lab
honestly.

## Further reading

- [ImHex](https://github.com/WerWolv/ImHex) — releases, build instructions and issue
  tracker.
- [Ghidra](https://ghidra-sre.org/) — downloads and installation notes for the static
  analysis weeks.
- [GDB documentation](https://sourceware.org/gdb/documentation/) — the reference behind
  the week 4 debugging labs.
- [Frida documentation](https://frida.re/docs/) — installation and API reference for
  chapter 16.
