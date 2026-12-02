# Appendix F: The Rust Playground

> Reference · ~10 min · Prerequisites: [Setup](../01-setup.md)

## What you will learn

- Predict when a code block shows a Run button and where that code executes.
- Use `mdbook test` and a local `rustc` invocation when the network is unavailable.
- Recognise which course languages cannot run in the browser at all.
- Apply the hidden-line, standard-library and security rules the course snippets follow.

## Why it matters

The Rust snippets are a small automation track, not the main lab language. They exist so you can experiment with byte decoding, CRC32 and branch patching without leaving the book. Knowing that the Run button posts to a remote service prevents two common mistakes: assuming a `.hexpat` or Python block is executable, and pasting private code into a public compiler. The local fallback keeps the snippets usable on an offline machine.

## Background

mdBook renders fenced code blocks and adds a Run button to blocks marked `rust` when the HTML playground is enabled. This book enables it in `book.toml` with `[output.html.playground]`, `editable = true` and `copyable = true`. Clicking Run sends the current editor contents to the public Rust playground at `play.rust-lang.org`, compiles them there, and displays stdout, stderr and the exit status below the block. The page needs network access to that host; the rest of the book does not.

`mdbook test` takes a different path. It extracts Rust blocks, compiles them with the locally installed Rust toolchain, and runs them as tests. It does not contact the playground. Because every course snippet uses only `std`, no crate download is needed, so `mdbook test` works offline once Rust is installed.

## Walkthrough

Build and test the book from the repository root:

```bash
mdbook test
mdbook build
```

`mdbook test` prints one line per tested block, ending in `ok`; a compile error names the chapter and line. `mdbook build` writes `book/index.html` and does not execute any snippet. The Run button only appears in the built HTML, not in the Markdown preview.

If the browser cannot reach the playground, copy the snippet into a local file and compile it:

```bash
rustc --edition 2021 /tmp/snippet.rs -o /tmp/snippet
/tmp/snippet
```

Each tested snippet is a complete program: it has a `fn main`, uses `std` only, reads no files or stdin, and produces deterministic output. The same source should compile unchanged with a stable Rust toolchain.

## What runs where

| Block type | Run button | Executes where | Course use |
|---|---|---|---|
| `rust` | Yes | Remote `play.rust-lang.org` | Seven teaching snippets, one per week 1–7 |
| `text` | No | Not executed | Expected output, pseudo-code, `.hexpat` excerpts, diagrams |
| `bash` | No | Your shell, when you copy it | Build and inspection commands |
| `c` / `python` / `javascript` | No | Not supported by mdBook's playground | Lab sources and Frida scripts, run manually |
| `.hexpat` | No | ImHex CLI or GUI | Pattern Language solutions |

Only `rust` gets the button. A C program, a Python decoder, a Frida hook, a GDB command file and a `.hexpat` parser are all run with their own tools; the book never claims they execute in the browser.

## Rules for course snippets

### Complete programs, standard library only

Each snippet is a full program with `fn main`, not a fragment. It uses `std` and nothing else: no `serde`, no `crc32fast`, no helper crates. This keeps `mdbook test` working on a machine with no network and makes the code readable without a dependency list. Edition 2021 is the safe baseline; avoid features that require a nightly compiler.

### Deterministic and self-contained

Snippets do not read files, environment variables or stdin, and do not open sockets. Hex data is embedded as byte-string or array literals. Loops are bounded and output is fixed, so a Run produces the same result every time and cannot hang waiting for input. If a snippet needs a large sample, it embeds only the bytes the lesson needs.

### Hidden lines

A line beginning with `# ` in a Rust block is compiled but not displayed; `##` at the start of a line renders a literal `#`. Use hidden lines only for imports or helper functions that would distract from the lesson, and never hide the logic being taught. The visible code should still make sense as an excerpt, because a reader may reproduce only the shown lines. `mdbook test` sees the hidden lines whether or not they are rendered.

### Length

Snippets stay under about 80 lines. The point is to demonstrate one idea — endian decoding, a CRC call, a branch patch — not to build a library. If a snippet grows past that, move the reusable part into prose or a `text` pseudo-code block.

## Security note

Run sends your edited code to a third-party service. Do not paste credentials, proprietary source, customer data or anything you are not allowed to disclose. The course snippets are original, synthetic and safe to send. The remote compiler runs in a sandbox, but that does not make it a confidential channel; treat every Run as a public post. For private work, use the local `rustc` fallback or `mdbook test`.

## Checkpoint

1. Why does Run fail on a plane but `mdbook test` still pass?

<details><summary>Answer</summary>

Run posts the code to `play.rust-lang.org` and needs network access. `mdbook test` compiles and runs the block with the local Rust toolchain, and the snippets use only `std`, so no download is required.

</details>

2. What happens to a line that starts with `# ` inside a Rust block?

<details><summary>Answer</summary>

It is compiled but hidden from the rendered page. Two leading hashes render one literal `#`. Hiding a line does not remove it from `mdbook test`.

</details>

3. Can a `.hexpat` block show a Run button?

<details><summary>Answer</summary>

No. Only `rust` fences get the playground button. Run `.hexpat` files with ImHex, either in the GUI or through `imhex --pl format`.

</details>

4. Where should you not paste a proprietary snippet?

<details><summary>Answer</summary>

Into the Run editor, because it sends the code to the remote playground. Compile it locally with `rustc` or `mdbook test` instead.

</details>

## Troubleshooting

**No Run button appears.** The fence is probably labelled `text`, `bash` or something other than `rust`, or the playground section is missing from `book.toml`. Check both before rebuilding.

**`mdbook test` fails with an unresolved crate.** A snippet imported a non-standard crate. Rewrite it with `std` types and functions; the course deliberately avoids a dependency graph.

**Run times out or shows no output.** The snippet is waiting for input or looping without a bound. Remove stdin reads, bound every loop, and print a result; the remote runner expects a terminating program.

## Further reading

- [ImHex documentation](https://docs.werwolv.net/) — the pattern and CLI material the Rust snippets support.
- [ImHex repository](https://github.com/WerWolv/ImHex) — release notes for the tool version used in the labs.
- [Appendix E](e-reading.md) — the full annotated link list for the course.
