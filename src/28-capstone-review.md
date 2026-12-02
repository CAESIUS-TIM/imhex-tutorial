# Capstone Review and Next Steps

> Review · ~90 min · Prerequisites: [Capstone brief](26-capstone-brief.md), [Capstone workshop](27-capstone-workshop.md)

## What you will learn

- Run the capstone checker and interpret each PASS line.
- Walk through reference solutions for the format, crackme, and protocol tracks.
- Score a submission against the rubric and identify which gaps cost points.
- Choose a credible next specialization after this course.

## Why it matters

A capstone is only finished when someone else can verify it. The checker gives you a fast, objective signal for the three code artifacts, but it deliberately does not grade your reasoning, your evidence, or your ability to explain a limitation. This chapter closes that loop: you will reproduce the reference results, compare them with your own, and assign a score you can defend. It also maps the skills you practiced onto four common next directions, so the course ends with a route rather than a certificate. Do the self-check before reading the walkthroughs if you want an honest measurement.

## Background

### What the checker proves

`course-tools/check_capstone.py` does four things. It parses `src/assets/capstone/format.bin` with a small Python reference and asserts version 2, four entries, the `alpha` value 7, a 64-byte `payload`, the `ratio` value `0x12345678`, and `crc_ok` false. It runs your `format.hexpat` through ImHex and checks that the JSON exposes `data.entries[0].name == "alpha"` and top-level `crc_ok == false`. It executes `labs/build/crackme_capstone` with the contents of `key.txt` and requires `ACCESS GRANTED` plus exit 0. Finally, it runs `protocol_parser.py` against `capture.pcap` and requires `frame_count 6`, `valid 5`, `malformed 1`, and the last frame malformed.

It does not verify the 64 payload bytes, the timestamp, tags, the CRC repair arithmetic, your evidence log, or your report. Those are rubric items. Passing the checker is necessary, not sufficient.

### Expected submission

```text
solutions/capstone/
├── format.hexpat
├── key.txt
├── protocol_parser.py
├── evidence.md
└── report.md
```

The first three are machine-checked. The last two are read by a human. Keep the directory name exact; every command in this chapter assumes it.

## Walkthrough

### Track A: the container

The header decodes as follows. All integers are little-endian.

| Offset | Field | Value |
|---|---|---|
| `0x00` | magic | `CDB1` |
| `0x04` | version | 2 |
| `0x06` | flags | 0 |
| `0x08` | timestamp | 1767225600 |
| `0x10` | entry_count | 4 |

The entries then walk as version-2 records: name length, name, tags, type, value.

| Index | Name | Tags | Type | Value |
|---|---|---|---|---|
| 0 | `alpha` | 1 | u32 | 7 |
| 1 | `label` | 2 | string | `capstone` |
| 2 | `payload` | 0 | blob | 64 bytes, starting `0B 30 55 7A` |
| 3 | `ratio` | 4 | u32 | `0x12345678` |

The trailer sits at offset `0x94`. Its stored value is `0xCDC59AD4`; CRC32 over bytes `[0x00, 0x94)` is `0x323A652B`. The mismatch is the finding, not a parser bug. To repair a copy, write the four bytes of `0x323A652B` in little-endian order (`2B 65 3A 32`) at offset `0x94`. The reference `format.hexpat` parses the structure and exports both `computed_crc` and top-level `crc_ok`; it intentionally leaves the file unchanged. If your pattern reports a different computed value, check the endianness pragma, the entry loop count, and whether you included the trailer itself in the CRC range.

### Track B: the stripped binary

`crackme_capstone` has no useful symbols. `file` identifies a 64-bit ELF; `strings -a` reveals the two outcome messages, which are anchors rather than answers. In Ghidra, follow the entry point to `main`, then locate the loop that multiplies and XORs each input byte. The constants identify FNV-1a 32-bit: offset basis `0x811C9DC5` and prime `0x01000193`. The computed hash is compared with a constant; the equality branch is the one that reaches `ACCESS GRANTED`.

The accepted input is `capstone-rocks-2026`. Put exactly that line in `key.txt` and verify:

```bash
./labs/build/crackme_capstone "$(cat solutions/capstone/key.txt)"
```

Expected:

```text
ACCESS GRANTED
```

A wrong input prints `DENIED` and exits non-zero. If you recovered the key by brute force, say so; the rubric rewards a method you can explain, and the FNV structure makes a targeted inversion or dictionary far more credible than a million guesses.

### Track C: the protocol capture

`capture.pcap` is a little-endian pcap (magic `d4 c3 b2 a1`) with Ethernet link type and six TCP segments. After parsing the pcap records and stripping Ethernet, IP, and TCP, the REV1 frames are:

| Index | Type | Payload (hex) | Meaning |
|---|---|---|---|
| 0 | 1 HELLO | `01 00 04 63 61 70 64` | version 1, name `capd` |
| 1 | 2 DATA | `0A 00 00 00 61 6C 70 68 61` | sequence 10, `alpha` |
| 2 | 2 DATA | `0B 00 00 00 62 65 74 61` | sequence 11, `beta` |
| 3 | 2 DATA | `0C 00 00 00 67 61 6D 6D 61` | sequence 12, `gamma` |
| 4 | 3 BYE | `00 00` | code 0 |
| 5 | — | none | declares `0x7FFF` bytes; malformed |

All five complete frames have matching CRCs, so `bad_crc` is 0. Frame 5 is malformed because its declared length exceeds the remaining buffer; a correct parser reports it without attempting to read a CRC. The reference `protocol_parser.py` accepts either the pcap or the raw stream, prints JSON to stdout, and exits 0. The raw fixture `src/assets/capstone/capture-raw.bin` is useful for isolating frame logic from transport parsing.

## Lab

Run these from the repository root. They are the same checks a reviewer will run.

1. Validate all three artifacts:

```bash
python3 course-tools/check_capstone.py --submission solutions/capstone
```

Expected output:

```text
PASS capstone format.bin (Python reference)
PASS capstone format.hexpat
PASS capstone crackme key
PASS capstone protocol capture
all 3 capstone tracks passed
```

2. Repeat with an explicit ImHex binary. This is the form to use when ImHex is an AppImage or is not on `PATH`:

```bash
IMHEX_BIN=imhex python3 course-tools/check_capstone.py --submission solutions/capstone
```

3. Check the individual signal:

```bash
./labs/build/crackme_capstone "$(cat solutions/capstone/key.txt)"
python3 solutions/capstone/protocol_parser.py src/assets/capstone/capture.pcap | jq '{frame_count, valid, malformed}'
```

Expected:

```text
ACCESS GRANTED
{
  "frame_count": 6,
  "valid": 5,
  "malformed": 1
}
```

4. Confirm the rest of the course is still healthy, if you have not already:

```bash
make check-samples
python3 course-tools/check_labs.py
IMHEX_BIN=imhex python3 course-tools/check_patterns.py
mdbook test
```

### Scoring your submission

Score each row honestly. A row with no reproducible evidence cannot receive full credit even if the answer is correct.

| Criterion | Max | Full credit looks like | Your score |
|---|---|---|---|
| A: structure and all four entries | 25 | Pattern or parser exposes names, tags, types, and values | |
| A: CRC diagnosis and repair | 10 | Recomputes CRC, states mismatch, explains repair on a copy | |
| B: accepted key | 25 | `key.txt` accepted; method recorded | |
| C: framing and five valid frames | 20 | Parser reports six frames with correct types and payloads | |
| C: malformed frame handling | 10 | Reports `0x7FFF` overrun, exits cleanly | |
| Evidence and report | 10 | Commands, offsets, confidence, limitations | |
| **Total** | **100** | | |

Bands: 90–100 is portfolio-ready; 75–89 is solid with specific gaps; 60–74 passes but needs stronger evidence; below 60 means redo the weak track before presenting it. A submission that passes the checker but scores below 75 usually has correct artifacts and a report that does not prove why they are correct.

## Checkpoint

1. The stored trailer is `0xCDC59AD4` and the computed value is `0x323A652B`. Why is `crc_ok` false, and what exactly would you change to repair a copy?
   <details><summary>Answer</summary>The comparison fails because the trailer does not equal CRC32 over bytes `[0, 0x94)`. On a copy, overwrite the four trailer bytes at `0x94` with `2B 65 3A 32`, then re-run the check; the source fixture stays untouched.</details>
2. Which two FNV-1a 32-bit constants identify the hash in Track B?
   <details><summary>Answer</summary>Offset basis `0x811C9DC5` and prime `0x01000193`. The loop XORs each byte into the hash, then multiplies by the prime modulo 2³².</details>
3. Why does the capture report `bad_crc: 0` even though one frame is invalid?
   <details><summary>Answer</summary>Frame 5 never reaches CRC verification: its declared length `0x7FFF` runs past the available payload, so it is classified as malformed at the framing stage. The five complete frames all have valid CRCs.</details>
4. Name two things the automated checker does not validate.
   <details><summary>Answer</summary>Any two of: the 64 payload bytes, timestamp, tags, CRC repair arithmetic, evidence log quality, report accuracy, or the correctness of frames other than the summary counts.</details>
5. Your score is 72. What should you improve first?
   <details><summary>Answer</summary>Strengthen evidence and negative tests for the weakest rubric row; do not add new features. Correct artifacts with a weak report lose more points than a simpler artifact with reproducible proof.</details>

### Where to go next

- **Malware analysis.** Build on weeks 5–6: safe triage, YARA authoring, behavior logs under isolation, and reports. Practice only on samples you are authorized to handle, in a disposable VM with no network.
- **Embedded and firmware.** Apply entropy and format skills to firmware images, then learn UART/JTAG and ARM/MIPS disassembly. Ghidra's processor modules and ImHex's pattern language both transfer directly.
- **Mobile.** APK/IPA structure, DEX/Smali, and Frida hooking on a test device you own. The protocol and hooking chapters are the closest preparation.
- **Kernel and drivers.** Linux modules, eBPF, or Windows drivers under QEMU. Expect to add C debugging, memory management, and ABI knowledge; the GDB and calling-convention material is the foundation.

Whichever path you choose, keep the evidence habit: a command, an observation, an inference, and a limitation. Contribute parsers or patterns back to the ImHex community when you can, and keep a personal lab notebook with hashes and dates.

## Troubleshooting

- **`FAIL ImHex not found: 'imhex'; set IMHEX_BIN`.** Install ImHex or point the variable at an executable path, for example `IMHEX_BIN=$PWD/squashfs-root/AppRun`. A bare name without a slash is resolved through `PATH`; a path containing a slash must point to a real file.
- **`FAIL missing key.txt or labs/build/crackme_capstone`.** Build the labs with `make labs`, then confirm the binary exists. If compilation fails, fix the compiler error rather than substituting a different binary; the checker expects the course sample.
- **`FAIL protocol summary assertions`.** Confirm you passed `capture.pcap` and not the raw file to a parser that only understands pcap, or vice versa. Check the pcap magic and TCP data offset; a fixed 54-byte skip breaks when IP options are present.

## Further reading

- [ImHex Pattern Language documentation](https://docs.werwolv.net/pattern-language)
- [ImHex-Patterns community repository](https://github.com/WerWolv/ImHex-Patterns)
- [Ghidra](https://ghidra-sre.org/)
- [YARA documentation](https://yara.readthedocs.io/)
