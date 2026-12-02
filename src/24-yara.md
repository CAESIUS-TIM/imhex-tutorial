# YARA from ImHex Findings

> Week 6 · ~90 min · Prerequisites: [Unknown Format Methodology](18-unknown-format.md)

## What you will learn

- Write YARA rules with text strings, hex patterns, wildcards and offset conditions.
- Turn an ImHex bookmark or string hit into a durable anchor, then scan recursively and read offsets with `-s`.
- Test rules against known-good files and explain why a magic-only rule is not a validator.
- Implement a small magic-plus-string matcher in Rust to see what a rule engine does internally.

## Why it matters

A reverse-engineering session ends with knowledge that should survive the session: a magic value, a distinctive string, a header layout, a sequence of imports. YARA turns that knowledge into a reusable detection that can run over a directory, a lab corpus or a memory image. The hard part is not the syntax; it is choosing anchors that are specific enough to avoid false positives on innocent binaries, while staying tolerant of the small variations that a new build introduces. ImHex is where you find and verify those anchors; YARA is where you encode and test them.

> **Safety.** Only write and run rules against samples you own or are authorized to analyse. Test a new rule over a benign corpus before deploying it; a rule that matches ordinary files produces false alerts, and a match is evidence to investigate, not a verdict.

## Background

A YARA rule has three optional sections and one required condition:

```text
rule name
{
    meta:
        description = "free text"
    strings:
        $a = "literal"
        $b = { 4D 5A ?? ?? }
    condition:
        $a at 0 and $b
}
```

Text strings support modifiers. `ascii` is the default for plain text; `wide` matches UTF-16LE with a NUL after each character; `nocase` ignores case; `fullword` requires non-alphanumeric bytes on both sides. Hex strings are sequences of bytes with `??` for any byte, `[n-m]` for a variable gap, and `( 90 | EB )` for alternatives. The condition language is boolean: `all of them`, `any of ($a, $b)`, `2 of ($a*)`, `#a > 3`, `$a at 0`, `filesize < 4096`, or functions such as `uint16(0) == 0x5A4D`.

`at 0` is stricter than "contains". A rule that requires `$magic at 0` will not match a file where the same four bytes appear inside an embedded blob or after a capture header. That is often what you want for a container format: `CDB1` at the start identifies the file, while `CDB1` at offset 900 might be a copied fragment. The opposite is also useful: a string rule with no offset constraint is better for finding a distinctive domain or path anywhere in a file.

A rule is not a parser. `cdb_container` only checks the magic; it will match a truncated file and a file with a bad CRC, because neither fact is expressed in the condition. If you need structural validation, put it in a parser or a Python check, not in a rule that pretends magic is enough. False-positive testing is therefore part of rule authoring: run the rule over a corpus of ordinary binaries and confirm that the hits you get are the ones you can explain.

## Walkthrough

The course ships three rules. Read them before running anything:

```bash
cat solutions/yara/cdb_container.yar solutions/yara/rev1_protocol.yar solutions/yara/pe_kernel32.yar
```

`cdb_container` uses `$magic = "CDB1"` and requires it at offset zero. `rev1_protocol` requires `REV1` at offset zero and a file larger than eight bytes. `pe_kernel32_exitprocess` combines four strings: the DOS magic `4D 5A` at offset zero, the PE signature `50 45 00 00` anywhere, the DLL name `KERNEL32.dll` (ASCII, case-insensitive) and the imported function name `ExitProcess` (ASCII). Its condition is:

```text
$mz at 0 and $pe and all of ($dll, $func)
```

That conjunction is deliberately narrow. A file that merely contains the text `KERNEL32.dll` does not match; it must also start with `MZ`, contain a PE signature and name `ExitProcess`. This is the pattern to copy: combine independent facts so that one accidental string is not enough.

A useful limitation to see in practice: `cdb_container` matches `cdb-truncated.cdb`, because the first 40 bytes still start with `CDB1`. The rule answers "does this look like the start of a CDB file?", not "is this a valid CDB file?". Keep that distinction in reports.

## Lab

Work from the repository root.

1. Confirm YARA is installed and scan the sample tree with the container rule:

   ```bash
   yara --version
   yara -r solutions/yara/cdb_container.yar src/assets
   ```

   ```text
   cdb_container src/assets/samples/cdb-v2.cdb
   cdb_container src/assets/samples/cdb-truncated.cdb
   cdb_container src/assets/samples/cdb-badcrc.cdb
   cdb_container src/assets/capstone/format.bin
   cdb_container src/assets/samples/cdb-v1.cdb
   ```

   The order can vary with directory traversal. Five files match: all four CDB samples, including the truncated one, plus the capstone container, which is also a CDB file. `tiny.png`, `mystery.bin`, `serialization.bin` and the pcap do not.

2. Scan for the REV1 framing magic and the PE import pair:

   ```bash
   yara -r solutions/yara/rev1_protocol.yar src/assets
   yara -r solutions/yara/pe_kernel32.yar src/assets/labs/pe_hello.exe
   ```

   ```text
   rev1_protocol src/assets/capstone/capture-raw.bin
   rev1_protocol src/assets/samples/session-payloads.bin
   pe_kernel32_exitprocess src/assets/labs/pe_hello.exe
   ```

   `session.pcap` does not match the REV1 rule because its first bytes are the pcap global header, not `REV1`; the frames are encapsulated. This is a feature of `at 0`, and a reminder that a rule must be written against the layer you actually have.

3. Print the matched strings and offsets:

   ```bash
   yara -s solutions/yara/cdb_container.yar src/assets/samples/cdb-v1.cdb
   yara -s solutions/yara/pe_kernel32.yar src/assets/labs/pe_hello.exe
   ```

   ```text
   cdb_container src/assets/samples/cdb-v1.cdb
   0x0:$magic: CDB1
   pe_kernel32_exitprocess src/assets/labs/pe_hello.exe
   0x0:$mz: 4D 5A
   0x78:$pe: 50 45 00 00
   0x666:$dll: KERNEL32.dll
   0x65a:$func: ExitProcess
   ```

   The `0x78` offset is the `e_lfanew` value: the PE header is not at a fixed offset after `MZ`, it is pointed to by the DOS header. Offsets vary between files; the relationship is what matters.

4. Prove the rules do not fire on an unrelated benign binary:

   ```bash
   yara -r solutions/yara/*.yar labs/build/hello_O0
   echo "exit=$?"
   ```

   ```text
   exit=0
   ```

   There is no output because no rule matched. A zero exit status alone is not proof of a hit or a miss; check stdout as well. Run the same command against `labs/build/malware_like` to see that none of the three course rules match it, then continue.

5. Write a fourth rule without adding it to the repository. The rule targets the benign `malware_like` sample and is intentionally explicit about the fake infrastructure:

   ```bash
   tee /tmp/malware_like.yar >/dev/null <<'YAR'
   rule malware_like_stage_strings
   {
       meta:
           description = "Benign course sample: stage messages plus fake C2"
           author = "ImHex Course"
       strings:
           $s1 = "stage 1: initializing" ascii
           $s2 = "labs/build/malware_like.tmp" ascii
           $s3 = "c2.example.invalid" ascii
       condition:
           all of them
   }
   YAR
   yara -r /tmp/malware_like.yar labs/build
   yara -s /tmp/malware_like.yar labs/build/malware_like
   ```

   ```text
   malware_like_stage_strings labs/build/malware_like
   malware_like_stage_strings labs/build/malware_like
   0x201b:$s1: stage 1: initializing
   0x2033:$s2: labs/build/malware_like.tmp
   0x2087:$s2: labs/build/malware_like.tmp
   0x2008:$s3: c2.example.invalid
   ```

   `$s2` appears twice because the stage-two message repeats the path. The numeric offsets depend on the build; the strings and their co-occurrence are the stable part. A rule that wants one occurrence can use `#s2 == 1`, but that would be brittle; here the three independent facts are the point.

6. Implement the same idea in Rust. This is a teaching matcher, not YARA: it supports a magic prefix and a conjunction of literal needles, which is enough to see how a condition combines matches.

   ```rust
   #[derive(Clone, Copy)]
   struct Rule {
       name: &'static str,
       magic: &'static [u8],
       needles: &'static [&'static [u8]],
   }

   fn contains(hay: &[u8], needle: &[u8]) -> bool {
       needle.is_empty() || hay.windows(needle.len()).any(|w| w == needle)
   }

   fn matches(rule: &Rule, data: &[u8]) -> bool {
       data.starts_with(rule.magic) && rule.needles.iter().all(|n| contains(data, n))
   }

   fn main() {
       const RULES: [Rule; 3] = [
           Rule { name: "cdb_container", magic: b"CDB1", needles: &[b"player", b"campaign"] },
           Rule { name: "ser1_record", magic: b"SER1", needles: &[b"imhex", b"\xde\xad\xbe\xef"] },
           Rule { name: "rev1_protocol", magic: b"REV1", needles: &[b"imhex"] },
       ];
       let artifacts: [(&str, &[u8]); 4] = [
           ("cdb-v1", b"CDB1\x01\x00\x01\x00player\x01d\x00\x00\x00mode\x02campaignseed\x03\xde\xad\xbe\xef"),
           ("serialization", b"SER1\x10\x00\x00\x00\x12\x00\x00\x00imhex\xde\xad\xbe\xef"),
           ("session-payloads", b"REV1\x01\x00\x04\x00imhex"),
           ("noise", b"NOTACONTAINER player campaign"),
       ];
       for (label, data) in artifacts {
           let hits: Vec<&str> = RULES.iter().filter(|r| matches(r, data)).map(|r| r.name).collect();
           println!("{label}: {hits:?}");
       }
   }
   ```

   ```text
   cdb-v1: ["cdb_container"]
   serialization: ["ser1_record"]
   session-payloads: ["rev1_protocol"]
   noise: []
   ```

   The `noise` artifact contains the words `player` and `campaign` but not the magic, so the prefix check rejects it before any needle search. That is the same reason `at 0` is a cheap and strong condition in YARA.

## Checkpoint

1. Why does `cdb_container` match `cdb-truncated.cdb`?
   <details><summary>Answer</summary>
   The rule only asserts that `CDB1` is at offset zero. Truncation and CRC validity are not part of the condition, so the rule answers a narrower question than "valid CDB file".
   </details>

2. What does the hex string `{ 4D 5A ?? ?? }` match?
   <details><summary>Answer</summary>
   Four consecutive bytes: `4D`, `5A`, then any two bytes. It is useful for a DOS header's first four bytes when the bytes after `MZ` are not fixed.
   </details>

3. Why does `rev1_protocol` not match `session.pcap`?
   <details><summary>Answer</summary>
   The pcap file starts with a pcap global header; the REV1 frames are inside the captured TCP payload. The rule requires `REV1` at offset zero, so it applies to the extracted payload file, not to the capture container.
   </details>

4. How would you make `pe_kernel32_exitprocess` more specific without making it fragile?
   <details><summary>Answer</summary>
   Add another independent structural fact, such as `uint16(0) == 0x5A4D` combined with the existing strings, or require the PE signature at the offset named by `uint32(0x3c)`. Avoid adding a fixed address or an exact byte sequence that changes with every build.
   </details>

5. What does `all of them` mean, and how is it different from `any of them`?
   <details><summary>Answer</summary>
   `all of them` requires every string in the rule to match; `any of them` requires at least one. The former is narrower and usually better for a high-confidence rule; the latter is broader and more prone to false positives.
   </details>

## Troubleshooting

- **`error: input in flex scanner failed` when scanning a directory.** The first argument after the options is a rules file, not a directory. Passing `solutions/yara` makes YARA try to parse the directory as rule text. Use `solutions/yara/cdb_container.yar` (or a specific `.yar` path) as the rule, and put the directory second.
- **A rule compiles but never matches a file you can see the string in.** Check the encoding and offset constraints. The string may be UTF-16 (`wide`), the case may differ (`nocase`), or `at 0` may be wrong. Run `yara -s` on a known-positive file to see whether the string engine finds it at all.
- **The rule matches far too many files.** A short literal or a bare magic is not specific. Add a second independent string, require an offset, or constrain `filesize`; then rerun the rule over `labs/build/hello_O0` and the rest of the sample tree to measure the change.

## Further reading

- [YARA documentation](https://yara.readthedocs.io/) — rule syntax, hex jumps, modules and the command-line scanner.
- [ImHex documentation](https://docs.werwolv.net/) — bookmarks, search and the YARA integration available in the UI.
- [ImHex-Patterns](https://github.com/WerWolv/ImHex-Patterns) — community patterns that show how structural anchors are chosen in practice.
