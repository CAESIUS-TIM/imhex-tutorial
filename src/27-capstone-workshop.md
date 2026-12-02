# Capstone Workshop: Execute Without Drift

> Week 8 · ~90 min · Prerequisites: [Capstone brief](26-capstone-brief.md)

## What you will learn

- Turn an open-ended track into a scope card with a question, method, and proof.
- Run the capstone on a milestone schedule with explicit go/no-go gates.
- Build a test plan that covers malformed input before the final hour.
- Review your own submission against the same checklist a grader will use.

## Why it matters

Most capstone failures are not tool failures. They are scope failures: three days disappear into a Ghidra feature nobody needs, a pattern is rewritten four times, and the report is assembled from memory at midnight. A short written scope and a milestone table prevent that. No new theory: this is attention allocation. You will leave with an executable plan, a test matrix for obvious failures, and a checklist that turns "I think it works" into evidence.

## Background

### Scope card

Write the scope before opening a tool. One sentence, four fields:

```text
Fixture:   src/assets/capstone/format.bin
Question:  What are the four entries and is the trailer valid?
Method:    byte-level parse in Python, then a Pattern Language parser
Proof:     JSON with four entries plus crc_ok=false, reproducible command
Out:       no repair of the fixture, no GUI screenshots as sole evidence
```

The "Out" line matters as much as the question. It names the work you are deliberately not doing. If a new idea appears after the freeze, write it under "parking lot" in the evidence log and continue. You can revisit it after the rubric is satisfied, not before.

### Timeboxing

Use a 25/50/25 split across the total budget: a quarter for reconnaissance and scoping, half for building the artifact, a quarter for hardening, evidence, and the report. The split is deliberately front-loaded on understanding and back-loaded on proof. A parser that works but has no evidence earns fewer points than a simpler parser with a clean log.

For a 10-hour budget that means roughly 2.5 hours of reading bytes and forming hypotheses, 5 hours of implementation, and 2.5 hours of tests and writing. Put the blocks in a calendar if you can. When a block ends, switch activities even if the current one is unfinished; the log entry "parser fails at entry 3, next step inspect offset 0x2D" is a valid deliverable.

### Milestones and gates

| Milestone | Target | Timebox | Gate |
|---|---|---|---|
| M0 Scope card and fixture inventory | Week 7, first session | 2 h | One-sentence question; hashes recorded |
| M1 Skeleton artifact runs | Week 7, day 3 | 2 h | Reads header and first entry without crashing |
| M2 Happy path complete | Week 7, end | 3 h | All expected entries/key/frames produced |
| M3 Hardening | Week 8, day 1 | 2 h | Malformed length, bad CRC, short header handled |
| M4 Evidence and report | Week 8, day 3 | 2 h | Every claim has a command or offset |
| M5 Self-check and submit | Week 8, day 4 | 1 h | Checker output saved; rubric scored |

A gate is binary. If M1 has not passed by its target, cut optional features and simplify the artifact until it does. If M3 slips past week 8 day 1, freeze features and cover only the cases the checker exercises.

### Test plan

| Artifact | Test | Expected |
|---|---|---|
| `format.hexpat` | ImHex CLI on `format.bin` | JSON root `data`; four entries; top-level `crc_ok` false |
| `format.hexpat` | Re-run with an output path that already exists | Clean failure or removal of the old file, not silent corruption |
| `key.txt` | Run `crackme_capstone` with the key | `ACCESS GRANTED`, exit 0 |
| `key.txt` | Run with a wrong key | `DENIED`, non-zero exit |
| `protocol_parser.py` | Parse `capture.pcap` | 6 frames, 5 valid, 1 malformed |
| `protocol_parser.py` | Parse `capture-raw.bin` | Same frame results, no pcap assumptions |
| All | `check_capstone.py --submission solutions/capstone` | Three PASS lines plus final success |

Write the commands next to the tests. A test you cannot paste is not a test. Prefer one command per row over a paragraph describing what you clicked.

### Evidence log

Use a flat Markdown file, newest entries at the top or bottom, but be consistent. Each entry has the command, the observation, and the inference. Keep raw output short: the lines that changed your mind, not the entire terminal scrollback.

```text
## 2026-01-14 10:12 — track A, entry walk
Command: xxd -g1 -l 64 src/assets/capstone/format.bin
Observed: magic CDB1; version 02 00; count 04 00 00 00 at 0x10.
Inference: version 2 entries include tags; loop must read four entries.
Next: locate trailer offset after entry 4.
```

The log is also where rejected hypotheses live. "Assumed version 1 because the first two bytes after magic looked like padding; disproved by `02 00` and tag bytes" is valuable: it shows you tested an interpretation rather than guessing.

## Walkthrough

Suppose you choose Track C with 10 hours. Your first 25-minute block is not coding; it is reconnaissance. You run `file`, inspect the pcap header with `xxd`, and write down the magic, link type, and the first record length. You then isolate one TCP payload and mark the REV1 fields on paper. Only after you can point to the length field and the CRC boundary do you start the parser.

The first implementation handles one frame. You run it on the raw stream because Ethernet and TCP are separate concerns. Once the raw parser reports HELLO version 1 and name `capd`, you add pcap record iteration and TCP payload extraction. The log records the moment the first valid frame appears, the exact command, and the frame index. When the sixth frame crashes the parser, that is expected: you add a bounds check that compares `offset + 8 + length + 4` with the buffer size before reading, and the crash becomes a reported malformed frame.

The final hour is for the checker, evidence log, rubric score, and fixing discrepancies.

## Lab

Work from the repository root. This is a planning and review lab; the implementation work happens between sessions.

1. Write your scope card in `solutions/capstone/evidence.md`. Keep it under ten lines.
2. Copy the milestone table into the same file and replace the generic targets with real dates and available hours. Mark any milestone you have already passed.
3. Build your test plan from the table above. Add one negative test per artifact; do not rely only on the checker.
4. Run a 25-minute reconnaissance spike for your track. Record at least three observations and one rejected hypothesis.
5. Run the first implementation spike for 50 minutes. Stop at the end of the block and write the next concrete step, even if the artifact is incomplete.
6. Complete the self-review checklist below before opening the checker. Fix documentation and paths first; they are cheap.
7. Run the checker, save the output, and score each rubric row with a number and one sentence of justification.

Self-review checklist:

- [ ] Scope card names one fixture, one question, and one proof artifact.
- [ ] Every command in the evidence log runs from the repository root.
- [ ] No absolute home-directory paths appear in artifacts or notes.
- [ ] `format.hexpat` exports `crc_ok` at the top level, not only inside `data`.
- [ ] `key.txt` contains one line and no explanatory text.
- [ ] `protocol_parser.py` uses only the Python standard library and prints JSON to stdout.
- [ ] Malformed and truncated inputs are reported, not crashed on.
- [ ] The report is at most two pages and states confidence and limitations.
- [ ] Checker output is saved in the submission directory or evidence log.
- [ ] No real malware, personal data, or third-party copyrighted sample is included.

### Common failure modes

| Symptom | Usual cause | Correction |
|---|---|---|
| Parser keeps growing | No scope card; every new byte suggests a feature | Freeze fields to the rubric; park extras |
| Ghidra consumes the day | Unfamiliar UI plus unnecessary analyzers | Use strings/xrefs and the decompiler on `main` only; timebox |
| Passes happy path, fails checker | Checker exercises malformed input or exact paths | Read the checker's assertions before finalizing |
| Report reads like a diary | Writing at the end from memory | Write one finding per work block; assemble later |
| Artifact works only in the GUI | No CLI reproduction | Run the same pattern/parser headlessly and save output |

## Checkpoint

1. You are three hours into Track A and the pattern fails on the third entry. Should you rewrite the parser from scratch?
   <details><summary>Answer</summary>No. Isolate the smallest failing byte range with `xxd`, compare your offset arithmetic with the manual walk, and timebox the fix. A rewrite discards working evidence and usually reproduces the same bug.</details>
2. How do you prove that your protocol parser handles the malformed frame rather than merely avoiding it?
   <details><summary>Answer</summary>Show a run where the parser exits 0, reports `malformed: true` with the declared length, and continues or stops cleanly. Save the command and output; a traceback is a failure, and silently skipping the frame is also a failure.</details>
3. You are behind at the end of week 7. What do you cut first?
   <details><summary>Answer</summary>Cut optional breadth: extra fields, pretty output, additional tracks. Do not cut negative tests, evidence, or the report, because those carry rubric points and make the existing work credible.</details>
4. Why freeze scope at the end of the second day?
   <details><summary>Answer</summary>Open-ended analysis expands to fill all available time. A freeze keeps the artifact aligned with the rubric and leaves a quarter of the budget for verification and writing, which are graded.</details>

## Troubleshooting

- **Ghidra analysis stalls or the UI is unusable.** Disable analyzers you do not need, import with default options, and navigate directly to `main` through the entry point and `__libc_start_main`. If Ghidra is unavailable on your machine, use `objdump -d`, `strings`, and GDB for Track B, and state the limitation in the report.
- **The pattern becomes slow or ImHex reports a huge allocation.** A length or count field is being trusted. Bound arrays by the remaining file size, parse a prefix first, and test on a truncated copy; never allocate from an untrusted `u32`.
- **The checker passes but the report feels weak.** The checker tests only three artifacts. Walk the rubric row by row and attach a command or offset to each claim; add the malformed-input test and the CRC reasoning that the checker does not grade.

## Further reading

- [ImHex documentation](https://docs.werwolv.net/)
- [GDB documentation](https://sourceware.org/gdb/documentation/)
- [Ghidra](https://ghidra-sre.org/)
