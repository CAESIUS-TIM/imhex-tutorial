# Reverse Engineering with ImHex

This book teaches reverse engineering from the bytes up. It assumes you can program in
at least one language, but assumes no prior reverse-engineering experience.

The through-line is **ImHex**: you will read real bytes, parse them with Pattern
Language, patch them, and verify the result. Around that spine, Ghidra answers *what the
code means*, GDB answers *what happens at runtime*, Frida answers *what can I change
without editing the file*, and YARA answers *how do I recognize this again*.

## How to use this book

Read a chapter, then do its lab. The labs are not optional illustrations; they are where
the learning happens. Every sample is generated from source in this repository, so you
can inspect the generator, rebuild the file, and see exactly why it has the bytes it has.

The course is designed for 6–8 hours per week for eight weeks. At 4 hours per week it
stretches to about twelve weeks. The capstone in weeks 7–8 is deliberately open-ended;
the earlier labs give you the vocabulary and habits it requires.

## Safety and ethics

Only analyze software you own or are authorized to test. The sample labeled
`malware_like` is benign, its source is included, and it contacts only `127.0.0.1`.
Never run unknown samples on your workstation; use an isolated VM with no shared
folders, no clipboard, and no production credentials. Reverse engineering is a
legitimate skill used for interoperability, security research, incident response and
education; use it lawfully.

## Conventions

- Commands are run from the repository root unless a lab says otherwise.
- Paths are relative to the repository root.
- `text` fences show expected output; `bash` fences are copy-paste runnable.
- Rust fences with a Run button are complete, std-only programs. The button executes
  them on `play.rust-lang.org`, so it needs network access; `mdbook test` compiles them
  locally without a browser.
- Tool versions: ImHex 1.38.x, Ghidra 11.x, GDB 15+, Python 3.11+, Rust stable, mdBook
  0.4.x or 0.5.x, gcc 13+.

Start with [Preface](00-preface.md), then [Setup and Toolchain](01-setup.md).
