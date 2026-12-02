# Capstone Brief

> Week 7 · ~90 min · Prerequisites: [Unknown format methodology](18-unknown-format.md), [Crackme 1, statically](11-crackme-static.md), [Network protocol reversing](20-protocol.md)

## What you will learn

- Choose one of three capstone tracks and state its question in a single sentence.
- Map each fixture to the tools and chapters that can answer it.
- Produce reproducible artifacts instead of one-off terminal observations.
- Score your own submission against a written rubric before someone else does.

## Why it matters

Previous chapters gave you a fixture, a technique and a known answer. Real work starts with an artifact and an open question, and the answer is useful only if another person can reproduce it. The capstone forces you to decide what to inspect first, which hypotheses to discard, and when the evidence is sufficient. Every claim in your report must point to a command, offset, or capture a reviewer can repeat.

## Background

### The contract

This is an integration exercise across weeks 1–6. Pick **one** track with 8–12 hours; pick all three only if you are ahead. The checker validates three code artifacts; the evidence log and report are graded against the rubric below. Keep the submission in `solutions/capstone/`; the checker and review chapter assume that path.

| Track | Fixture | Question | Primary tools |
|---|---|---|---|
| A | `src/assets/capstone/format.bin` | What is this container, and is its trailer trustworthy? | ImHex, Pattern Language, Python |
| B | `labs/build/crackme_capstone` | What input is accepted, and how is it checked? | `file`, `strings`, Ghidra, GDB |
| C | `src/assets/capstone/capture.pcap` | What protocol is carried, and which frame is invalid? | ImHex, Python `struct`, pcap framing |

### Track A: the unknown container

`format.bin` is a 152-byte CDB v2 file: magic `CDB1`, version 2, flags 0, timestamp `1767225600`, four entries. Correct fields: `alpha` tags 1 u32 7; `label` tags 2 string `capstone`; `payload` tags 0 blob 64 bytes; `ratio` tags 4 u32 `0x12345678`. The trailer at `0x94` stores `0xCDC59AD4`, but CRC32 over the preceding 148 bytes is `0x323A652B`, so it is stale or wrong. `format.hexpat` must parse the entries and export top-level `crc_ok` false. Do not repair the fixture in place; demonstrate on a copy.

### Track B: the stripped crackme

`crackme_capstone` is optimized and symbol-stripped. It hashes `argv[1]` with FNV-1a 32 and compares the result with a constant. The accepted input is `capstone-rocks-2026`, which prints `ACCESS GRANTED` and exits 0; any other input prints `DENIED`. Static Ghidra work should identify the FNV constants and comparison branch; GDB can confirm the hash there. Put the accepted string in `key.txt`, one line, with no commentary.

### Track C: the protocol capture

`capture.pcap` is a classic little-endian pcap over Ethernet with six TCP segments from port 31337 to 31338. Each TCP payload starts with a REV1 frame: `magic[4]`, `u8 type`, `u8 flags`, `u16 length`, payload, then `u32 crc32` over `type..payload`. The frames are HELLO (`capd`), DATA seq 10 `alpha`, DATA 11 `beta`, DATA 12 `gamma`, BYE 0; the sixth declares length `0x7FFF` with no bytes behind it. Five are valid with good CRCs; the sixth is malformed, not a CRC failure. `protocol_parser.py` prints JSON with `frame_count: 6`, `valid: 5`, `malformed: 1`, final frame malformed. The raw companion `capture-raw.bin` has the same frames without transport headers.

> **Safety:** analyze only software and captures you own or are explicitly authorized to test. All capstone fixtures are synthetic and benign. If you later substitute a real sample, work in an isolated VM with networking disabled and never execute unknown code on your host.

### Deliverables and rubric

| Deliverable | Track | Required content |
|---|---|---|
| `solutions/capstone/format.hexpat` | A | Header, all four entries, trailer, exported `crc_ok` |
| `solutions/capstone/key.txt` | B | Accepted input, one line |
| `solutions/capstone/protocol_parser.py` | C | Stdlib-only parser, JSON summary on stdout |
| `solutions/capstone/evidence.md` | Any | Commands, offsets, observations, rejected hypotheses |
| `solutions/capstone/report.md` | Any | Two-page findings, method, confidence, limitations |

| Criterion | Points |
|---|---|
| A: structure and all four entries parsed correctly | 25 |
| A: CRC mismatch diagnosed and repair explained | 10 |
| B: accepted key recovered | 25 |
| C: framing parsed and five valid frames reported | 20 |
| C: malformed sixth frame handled without crashing | 10 |
| Evidence log and report: reproducible, specific, honest about gaps | 10 |
| **Total** | **100** |

## Walkthrough

Start Track A by looking at bytes, not by writing a pattern. From the repository root:

```bash
xxd -g1 -l 64 src/assets/capstone/format.bin
```

The first 64 bytes should look like this:

```text
00000000: 43 44 42 31 02 00 00 00 00 b9 55 69 00 00 00 00  CDB1......Ui....
00000010: 04 00 00 00 05 00 61 6c 70 68 61 01 00 01 07 00  ......alpha.....
00000020: 00 00 05 00 6c 61 62 65 6c 02 00 02 08 00 63 61  ....label.....ca
00000030: 70 73 74 6f 6e 65 07 00 70 61 79 6c 6f 61 64 00  pstone..payload.
```

Read in order: `43 44 42 31` is `CDB1`; `02 00` is version 2; `00 00` is flags; the next eight bytes are `1767225600`; `04 00 00 00` is the entry count. At `0x14`, `05 00` is the name length, then `alpha`. Version 2 inserts tags (`01 00`), then type `01` (u32) and `07 00 00 00`. Continue for the remaining entries.

The playground applies the same reasoning to a miniature in-memory container: two entries, a stale trailer, then CRC32 recomputation and repair. The reflected polynomial `0xEDB88320` matches `zlib.crc32` and the Pattern Language call. The bytes are not the fixture; the repair loop is the point.

```rust
fn crc32(data: &[u8]) -> u32 {
    let mut crc = 0xFFFF_FFFFu32;
    for &byte in data {
        crc ^= byte as u32;
        for _ in 0..8 {
            let mask = (crc & 1).wrapping_neg();
            crc = (crc >> 1) ^ (0xEDB8_8320 & mask);
        }
    }
    !crc
}

fn push_u16(buf: &mut Vec<u8>, value: u16) {
    buf.extend_from_slice(&value.to_le_bytes());
}

fn push_u32(buf: &mut Vec<u8>, value: u32) {
    buf.extend_from_slice(&value.to_le_bytes());
}

fn main() {
    let mut container = Vec::new();
    container.extend_from_slice(b"CDB1");
    push_u16(&mut container, 2);           // version
    push_u16(&mut container, 1);           // flags: sorted
    container.extend_from_slice(&1767225600u64.to_le_bytes());
    push_u32(&mut container, 2);           // entry_count
    push_u16(&mut container, 5);
    container.extend_from_slice(b"alpha");
    push_u16(&mut container, 1);           // tags
    container.push(1);                     // type u32
    push_u32(&mut container, 7);
    push_u16(&mut container, 5);
    container.extend_from_slice(b"label");
    push_u16(&mut container, 2);           // tags
    container.push(2);                     // type string
    push_u16(&mut container, 8);
    container.extend_from_slice(b"capstone");
    push_u32(&mut container, 0xDEAD_BEEF); // stale trailer

    let body_len = container.len() - 4;
    let tail = &container[body_len..];
    let stored = u32::from_le_bytes([tail[0], tail[1], tail[2], tail[3]]);
    let computed = crc32(&container[..body_len]);
    container[body_len..].copy_from_slice(&computed.to_le_bytes());

    let tail = &container[body_len..];
    let repaired = u32::from_le_bytes([tail[0], tail[1], tail[2], tail[3]]);
    println!("container: {} bytes, {} data bytes", container.len(), body_len);
    println!("stored crc:      0x{:08X}", stored);
    println!("computed crc:    0x{:08X}", computed);
    println!("repaired trailer: 0x{:08X}", repaired);
    println!("verify: {}", crc32(&container[..body_len]) == repaired);
}
```

Expected output:

```text
container: 58 bytes, 54 data bytes
stored crc:      0xDEADBEEF
computed crc:    0x67E3056A
repaired trailer: 0x67E3056A
verify: true
```

## Lab

Work from the root. Track A is the example; other tracks follow the same logging discipline.

1. Create `solutions/capstone/evidence.md` with the track, date, and question.
2. Record the fixture's size and hash before touching it.
3. For Track A, write `format.hexpat` incrementally: header first, then one entry, then the array, then the trailer comparison. Test it with `imhex --pl format -p solutions/capstone/format.hexpat -i src/assets/capstone/format.bin -f json -o /tmp/format.json`. The output path must not already exist.
4. For Track B, run `file labs/build/crackme_capstone`, collect `strings -a`, then import the binary into Ghidra and locate `main`. Confirm the candidate key dynamically under GDB. Write only the accepted string to `key.txt`.
5. For Track C, implement pcap record parsing and TCP payload extraction with `struct`, then feed each payload to a frame parser that validates length before reading the CRC. Test against both `capture.pcap` and `capture-raw.bin`.
6. Log every command, the output that matters, and the next question; screenshots are not reproducible evidence.

| When | Milestone | Exit criterion |
|---|---|---|
| Week 7, first 2 h | Scope and reconnaissance | One-sentence question; fixture inventory; three hypotheses |
| Week 7, next 4 h | Core artifact | Parser/key/frame output works on the happy path |
| Week 7, final 2 h | First milestone review | Checker reaches the artifact; known gaps listed |
| Week 8, first 3 h | Hardening | Malformed input, bad CRC, and edge offsets handled |
| Week 8, next 2 h | Evidence and report | Every claim has a command or offset |
| Week 8, final 1 h | Self-check | Rubric scored; checker output saved |

With all three artifacts, the checker prints:

```text
PASS capstone format.bin (Python reference)
PASS capstone format.hexpat
PASS capstone crackme key
PASS capstone protocol capture
all 3 capstone tracks passed
```

## Checkpoint

1. At offset `0x10` in `format.bin`, the bytes are `04 00 00 00`. What does that value mean, and how does it affect your parser?
   <details><summary>Answer</summary>The entry count is 4. In version 2, each entry starts with a name length, name, tags, and type; the parser must loop exactly four times before the trailer.</details>
2. The stored trailer is `0xCDC59AD4`. Is that alone proof the file is corrupted?
   <details><summary>Answer</summary>No. You must recompute CRC32 over bytes `[0, trailer_offset)` and compare. The computed value here is `0x323A652B`, so the stored value is stale or wrong.</details>
3. Why is the sixth capture frame classified as malformed rather than as a bad-CRC frame?
   <details><summary>Answer</summary>Its declared length `0x7FFF` runs past the available bytes, so the parser cannot even locate the stored CRC. CRC comparison only makes sense after a complete frame is framed.</details>
4. What is the minimum evidence needed to defend the Track B key?
   <details><summary>Answer</summary>A reproducible observation of the comparison and the accepted input, such as a GDB breakpoint at the hash comparison plus the command that prints `ACCESS GRANTED`. The literal key alone is not a method.</details>

## Troubleshooting

- **ImHex writes no JSON or complains that the output exists.** Remove the old output first; the CLI refuses to overwrite. Confirm `-f json` and an exported top-level variable such as `data`.
- **The pattern fails with an out-of-bounds read on a length field.** Never trust a length before checking it against the remaining file size. Clamp it, assert it, or report the field as malformed instead of indexing past the end.
- **The pcap parser returns zero frames or nonsense payloads.** `d4 c3 b2 a1` is little-endian pcap; `a1 b2 c3 d4` is big-endian. Verify the Ethernet link type, skip IP using its IHL, and use the TCP data offset, not a fixed 54-byte header.

## Further reading

- [ImHex Pattern Language documentation](https://docs.werwolv.net/pattern-language)
- [File format reverse engineering with ImHex](https://werwolv.net/posts/file_format_reverse_engineering/)
- [Ghidra](https://ghidra-sre.org/)
