# Packing and Obfuscation

> Week 6 · ~90 min · Prerequisites: [Binary Patching](22-patching.md)

## What you will learn

- Measure byte entropy and explain why compressed or encrypted content approaches eight bits per byte.
- Recognise section, import and entry-point anomalies associated with packed executables.
- Compare a debug build with a stripped build and separate stripping from packing.
- Run the UPX pack/unpack workflow when the tool is installed, and state clearly when the lab is blocked.

## Why it matters

Packing is one of the cheapest ways to make a binary harder to read: compress or encrypt the original code, prepend a small unpacking stub, and let the stub rebuild the program in memory. Strings and imports that were obvious in the original disappear from the file, and a naive `strings` or section review finds almost nothing. Analysts need a reliable set of signals — entropy, section names, import counts, entry-point placement and raw-versus-virtual sizes — before deciding whether a file is packed, merely stripped, or compressed for legitimate reasons. UPX is the common, reversible case and a good place to learn the workflow.

> **Safety.** Only pack, unpack and analyse software you own or are authorized to test. Keep the original binary, work on copies, and use an isolated VM for unknown samples. The binaries in this lab are course-built and benign.

## Background

Entropy measures how evenly bytes are distributed. For a file of `n` bytes with byte value `v` occurring `c(v)` times:

```text
H = - sum over v of ( c(v) / n ) * log2( c(v) / n )
```

The result is in bits per byte, from 0 (one value repeated) to 8 (all 256 values equally likely). Machine code is not random: it reuses opcodes, zeros and common immediates, so a `.text` section typically sits around 5–6.5 bits per byte. Compressed data looks close to random, so a packed section often measures 7.8 or higher. Whole-file entropy is a blunt instrument: an unstripped ELF can measure below 2 bits per byte because large zero-filled alignment gaps and debug structures dilute the average. Always state *what* you measured — whole file or a named section.

Packing is not the same as stripping. `-s` removes the symbol and debug tables; it does not change the code or hide the literal strings in `.rodata`. A stripped binary still contains `hello, imhex` and still has ordinary `.text`, `.rodata` and `.data` sections. Packing changes the stored representation: a stub decompresses the original at runtime, so the file's sections and imports describe the stub, not the payload.

Common packing indicators:

```text
indicator              ordinary ELF                  UPX-packed
section names          .text .rodata .data           UPX0 UPX1 (or similar)
entropy                code ~5-6.5                   ~7.8-8.0
imports                libc, runtime symbols         very few; loader-style
entry point            inside .text                  stub in a late section
raw vs virtual size    roughly proportional         UPX0 raw tiny, virtual large
symbols                present unless stripped       absent or stub-only
strings                format strings and paths      few; payload compressed
```

UPX is a packer, not a protector. `upx -9 file` compresses and adds a stub; `upx -d file` reverses it. Modified UPX headers, corrupted archives and custom forks can defeat `-d`, but the original UPX workflow is deterministic and is the right first experiment.

## Walkthrough

The authoring environment does **not** have UPX installed, so no pack or unpack command was run for this chapter. The install command and the workflow are given below; run them on a machine that has UPX. The comparison half was executed on the course binaries.

First compare the two builds that `make labs` produces:

```bash
file labs/build/hello_O0 labs/build/hello_stripped
```

```text
labs/build/hello_O0:       ELF 64-bit LSB executable, x86-64, ... with debug_info, not stripped
labs/build/hello_stripped: ELF 64-bit LSB executable, x86-64, ... stripped
```

The `-s` build has no `.symtab`, `.strtab` or `.debug_*` sections. `nm labs/build/hello_O0 | grep -w main` finds `main`; the same command on `hello_stripped` finds no matching symbol. Yet both binaries still print the same message and both contain the literal `hello, imhex` in `.rodata`. The optimisation and `-g` flags also differ; `-s` is what removes the symbol tables, not the behaviour or strings.

When UPX is available, the expected workflow is:

```text
cp labs/build/hello_stripped /tmp/hello_upx
upx -9 /tmp/hello_upx
file /tmp/hello_upx                 -> "UPX compressed"
readelf -S /tmp/hello_upx           -> UPX0/UPX1-style sections
strings /tmp/hello_upx              -> the original message is no longer plainly visible
upx -d /tmp/hello_upx
file /tmp/hello_upx                 -> ELF executable again
```

Exact section names, sizes and output wording vary with UPX and compiler versions. Do not copy an expected transcript; compare the *properties* before and after. In particular, confirm that `upx -d` restores a runnable binary and that its `.text` bytes match the backup, not merely that the command exits zero.

## Lab

Work from the repository root.

1. Build the labs and check whether UPX exists:

   ```bash
   make labs
   command -v upx || echo "upx not installed: packing half of this lab is blocked"
   ```

   If the second line prints a path, UPX is available. If it prints the message, record that the packing half is blocked and continue with the comparison steps below. Do not fabricate packer output.

2. On a machine with UPX, install it if needed and run the pack/unpack experiment on a copy:

   ```bash
   # Debian/Ubuntu: sudo apt install upx-ucl
   # Arch:          sudo pacman -S upx
   cp labs/build/hello_stripped /tmp/hello_upx
   upx -9 /tmp/hello_upx
   file /tmp/hello_upx
   readelf -S /tmp/hello_upx | grep -E 'UPX|\.text|\.rodata'
   strings -a /tmp/hello_upx | grep -c 'hello, imhex' || true
   /tmp/hello_upx
   upx -d /tmp/hello_upx
   /tmp/hello_upx
   ```

   Expect `file` to report a UPX-compressed executable, the section list to show UPX-specific sections, and the string count to be zero or greatly reduced. Both runs of `/tmp/hello_upx` should print `hello, imhex`: the packed file works because its stub unpacks it at startup. If `upx -d` fails, stop and record the error; do not treat the packed file as unpacked.

3. Compare the two course builds without UPX:

   ```bash
   file labs/build/hello_O0 labs/build/hello_stripped
   size labs/build/hello_O0 labs/build/hello_stripped
   ```

   ```text
      text    data     bss     dec     hex filename
      1366     560       8    1934     78e labs/build/hello_O0
      1369     560       8    1937     791 labs/build/hello_stripped
   ```

   The code sizes are nearly identical. Stripping removed metadata, not code. Your numbers will differ with compiler version.

4. Inspect sections and strings:

   ```bash
   readelf -S -W labs/build/hello_O0 | grep -E '\.(text|rodata|symtab|strtab|debug_info) '
   readelf -S -W labs/build/hello_stripped | grep -E '\.(text|rodata|symtab|strtab|debug_info) '
   strings -a labs/build/hello_O0 | grep -E 'hello'
   strings -a labs/build/hello_stripped | grep -E 'hello'
   ```

   ```text
   # hello_O0 includes .debug_info, .symtab and .strtab; hello_stripped does not.
   hello, imhex
   /home/.../labs/src/hello.c
   hello.c
   # hello_stripped prints only:
   hello, imhex
   ```

   The source path leaks from debug information in the `-O0 -g` build. That is a metadata leak, not a packing signal.

5. Compute whole-file entropy:

   ```bash
   python3 - <<'PY'
   import collections, math
   for p in ["labs/build/hello_O0", "labs/build/hello_stripped"]:
       b = open(p, "rb").read()
       n = len(b)
       counts = collections.Counter(b)
       h = -sum((c / n) * math.log2(c / n) for c in counts.values())
       print(f"{p}: {len(b)} bytes, {h:.3f} bits/byte")
   PY
   ```

   ```text
   labs/build/hello_O0: 17280 bytes, 1.822 bits/byte
   labs/build/hello_stripped: 14496 bytes, 1.257 bits/byte
   ```

   Both values are low because the files contain large zero-filled regions. This is exactly why whole-file entropy alone is weak evidence.

6. Show what compression does to the same bytes, using gzip as an honest stand-in for a packer's payload compression:

   ```bash
   gzip -9 -c labs/build/hello_stripped > /tmp/hello.gz
   python3 - <<'PY'
   import collections, math
   b = open("/tmp/hello.gz", "rb").read()
   counts = collections.Counter(b)
   h = -sum((c / len(b)) * math.log2(c / len(b)) for c in counts.values())
   print(f"{len(b)} bytes, {h:.3f} bits/byte")
   PY
   strings -a /tmp/hello.gz | grep -c 'hello, imhex' || true
   ```

   ```text
   1769 bytes, 7.852 bits/byte
   0
   ```

   This is the mechanism UPX uses: the compressed stream approaches eight bits per byte and the original literal is no longer visible. It is not a UPX run and should not be reported as one.

7. Open both binaries in ImHex. Use the information view (View menu; the label varies by version) to compare file size and entropy, then open the section headers and note the missing symbol/debug sections in the stripped file. Set a bookmark on the `hello, imhex` string in `.rodata` in both files and confirm the offsets are close.

## Checkpoint

1. Why can a normal unstripped ELF have lower whole-file entropy than a packed one, even though neither is encrypted?
   <details><summary>Answer</summary>
   Large zero-filled alignment gaps, section padding and debug tables dominate the byte histogram of an ordinary ELF and pull the average toward zero. A packer compresses the payload into a dense stream, so most byte values appear with similar frequency.
   </details>

2. Does `strip` hide the string `hello, imhex`? Why or why not?
   <details><summary>Answer</summary>
   No. The string lives in `.rodata`, which is part of the loaded image and is needed at runtime. Stripping removes symbol and debug tables, not program data.
   </details>

3. Name three properties you would compare before and after `upx -9`.
   <details><summary>Answer</summary>
   Section names and sizes (UPX-specific sections versus `.text`/`.rodata`), entropy of the code or file, import count and names, entry-point location, and whether the original strings are visible. Any three are valid.
   </details>

4. Why is `upx -d` not guaranteed to work on every UPX-like file?
   <details><summary>Answer</summary>
   UPX records enough information in its headers to reverse its own compression. Modified headers, a different packer, a corrupted archive or a custom fork can break that contract, so `-d` may reject the file or produce something that does not run.
   </details>

5. If a file has high entropy but its strings are still readable, what might be going on?
   <details><summary>Answer</summary>
   The high-entropy region may be an embedded compressed resource or encrypted blob while the rest of the file is ordinary code. Entropy is local evidence; measure per section and look at strings, imports and entry point together.
   </details>

## Troubleshooting

- **`upx: command not found`.** UPX is optional in this course. The packing half of the lab is blocked; install it with your package manager and rerun, or complete the comparison half and record the blocked step explicitly. Never present a simulated packer transcript as real.
- **`upx -d` says the file is not packed by UPX.** The file may be packed by a different tool, its UPX markers may have been altered, or the pack operation never completed. Check `file` and the section names before retrying; do not overwrite the only backup.
- **Entropy is high but `upx -d` succeeds and behaviour is unchanged.** Compression alone does not imply malice, and UPX is used legitimately to shrink binaries. Report the observation as "UPX-compressed" and verify the unpacked code; do not label the sample malicious from entropy alone.

## Further reading

- [UPX](https://upx.github.io/) — supported formats, compression levels and the `-d` decompression mode.
- [ImHex documentation](https://docs.werwolv.net/) — provider information, entropy display and section navigation.
- [ELF specification](https://refspecs.linuxfoundation.org/elf/elf.pdf) — section headers, program headers and the raw-versus-virtual size distinction.
