# Appendix E: Further Reading

> Reference · ~10 min · Prerequisites: [Preface](../00-preface.md)

## What you will learn

- Find the primary documentation for every tool and format the course uses.
- Choose the right reference for a question instead of searching for a tutorial.
- Recognise which sources are version-sensitive and how to check them against the installed tool.
- Build a small offline reading set for the weeks where a tool is unavailable.

## Why it matters

Reverse-engineering explanations age quickly, and second-hand tutorials often describe a different version, a different compiler or a different file format. The links below are project documentation and specifications, not walkthroughs. They are stable enough to cite in an evidence log and specific enough to settle a field-layout argument. When a lab behaves differently from the book, one of these pages is the authority to check.

## Background

The list is deliberately short: fifteen entry points, each chosen because it answers a class of questions rather than one exercise. ImHex and its pattern library cover the file-format work; Ghidra, GDB, Frida, YARA and UPX each have one canonical site; the format specifications cover ELF, PNG, TCP and the two serialization schemes. Read the introduction page first, then use search inside the site. For an offline machine, clone the ImHex and ImHex-Patterns repositories and keep local copies of the ELF and PNG specifications; the chapters name the specific pages you need.

## Walkthrough

Suppose the CDB pattern reports `crc_ok: false` on `cdb-badcrc.cdb`, which is expected, but also on `cdb-v1.cdb`. Start with the Pattern Language documentation for the `std::hash::crc32` signature, then compare the byte range with the CDB layout in [Chapter 8](../08-cdb-lab.md). If the values disagree, check the ImHex release notes for the version you run; the standard library lives in the repository under `includes/std/`. This is faster than searching for a CRC tutorial and avoids copying an algorithm with the wrong reflection flags.

## Annotated links

### ImHex and Pattern Language

- [ImHex documentation](https://docs.werwolv.net/) — the entry point for providers, views, the data inspector and the CLI.
- [Pattern Language reference](https://docs.werwolv.net/pattern-language) — types, attributes, functions and standard-library calls; the first place to check syntax.
- [ImHex repository](https://github.com/WerWolv/ImHex) — releases, issue tracker and the `includes/std/` sources that define `std::mem` and `std::hash`.
- [ImHex-Patterns](https://github.com/WerWolv/ImHex-Patterns) — a large collection of real `.hexpat` files; useful when the documentation's minimal example is not enough.
- [WerWolv: file format reverse engineering](https://werwolv.net/posts/file_format_reverse_engineering/) — the author's methodology piece on approaching an unknown format with patterns.

### Code analysis and instrumentation

- [Ghidra](https://ghidra-sre.org/) — downloads, installation notes and the getting-started guide for the static-analysis weeks.
- [GDB documentation](https://sourceware.org/gdb/documentation/) — the manual for breakpoints, registers, memory, watchpoints and command files.
- [Frida documentation](https://frida.re/docs/) — `Interceptor`, module lookup, spawning versus attaching, and the JavaScript API.
- [YARA documentation](https://yara.readthedocs.io/) — rule syntax, string modifiers, conditions and the command-line scanner.
- [UPX](https://upx.github.io/) — pack/unpack usage and the list of supported executable formats.

### Formats and protocols

- [ELF specification (PDF)](https://refspecs.linuxfoundation.org/elf/elf.pdf) — the formal ELF header, section, symbol and relocation definitions.
- [PNG specification (W3C)](https://www.w3.org/TR/png-3/) — chunk framing, IHDR/IDAT/IEND semantics and CRC rules.
- [RFC 793: TCP](https://datatracker.ietf.org/doc/html/rfc793) — the TCP header layout and connection states behind the pcap lab.
- [Protocol Buffers encoding](https://protobuf.dev/programming-guides/encoding/) — varints, field numbers, wire types and length-delimited fields.
- [MessagePack](https://msgpack.org/) — the type tags and map/array encoding used in `serialization.bin`.

## Checkpoint

1. Which page do you check first for the exact signature of `std::hash::crc32`?

<details><summary>Answer</summary>

The Pattern Language reference at `docs.werwolv.net/pattern-language`, then the `std/hash.pat` source in the ImHex repository if the page is incomplete.

</details>

2. Where are PNG chunk CRCs defined?

<details><summary>Answer</summary>

The W3C PNG specification; it defines the chunk layout, the CRC coverage and the required IHDR/IDAT/IEND ordering.

</details>

3. Which reference explains TCP sequence numbers in `session.pcap`?

<details><summary>Answer</summary>

RFC 793, the TCP specification. The pcap global header is a separate capture-file format, not part of TCP.

</details>

4. Why prefer these links over a video tutorial?

<details><summary>Answer</summary>

They are primary sources tied to a version or specification, so they can be checked and cited. Tutorials may target another release, omit edge cases, or copy outdated UI labels.

</details>

## Troubleshooting

**A documentation link returns 404.** Project sites reorganise. Start at the domain root or the repository's `docs/` directory, and prefer the version tag that matches your installed release; do not substitute an unofficial mirror.

**The docs describe a feature your ImHex lacks.** You are probably reading documentation for a newer release. Check `imhex --version`, then the release notes and the matching tag on GitHub. The course targets 1.38.x; a newer nightly may rename a view or add syntax.

**The specification is too dense to start with.** Read the chapter's background section first, then use the specification to confirm offsets and constraints. Specifications are for verification, not for first exposure.

## Further reading

- [ImHex documentation](https://docs.werwolv.net/) — keep this open during every pattern lab.
- [Ghidra](https://ghidra-sre.org/) — installation and the decompiler manual for weeks 3 and 7.
- [ELF specification (PDF)](https://refspecs.linuxfoundation.org/elf/elf.pdf) — the reference behind Appendix B.
