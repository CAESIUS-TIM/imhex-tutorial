# Network Protocol Reversing

> Week 5 · ~90 min · Prerequisites: [Real Formats: PNG and ELF](19-real-formats.md)

## What you will learn

- Read the pcap global header and per-packet record headers.
- Strip Ethernet, IPv4, and TCP headers to recover application payloads.
- Decode the REV1 frame format, including CRC32 coverage and state.
- Parse a capture with Python, ImHex, and a complete std-only Rust program.

## Why it matters

Network captures are evidence: they record what actually crossed the wire, including
checksum failures a sender's logs may omit. To use that evidence you must find the
application message inside link, IP, and transport headers. This chapter uses a small
synthetic protocol, but the workflow applies to proprietary protocols: locate the
payload, infer boundaries, verify checksums, and model the conversation. The CRC error
here is deliberate; detecting it without repairing it is part of the analysis.

## Background

### The pcap container

A classic pcap file starts with a 24-byte global header. All integers here are
little-endian; the bytes `d4 c3 b2 a1` are the little-endian magic `0xa1b2c3d4`.

| Offset | Size | Field | Value |
|---|---|---|---|
| 0x00 | 4 | magic | `d4 c3 b2 a1` (little-endian pcap) |
| 0x04 | 2 | version major | 2 |
| 0x06 | 2 | version minor | 4 |
| 0x08 | 4 | thiszone | 0 |
| 0x0c | 4 | sigfigs | 0 |
| 0x10 | 4 | snaplen | 65535 |
| 0x14 | 4 | link type | 1 (Ethernet) |

Each packet then has a 16-byte record header: timestamp seconds, microseconds, captured
length (`incl_len`), and original length. Advance by `16 + incl_len`; the captured
length can be smaller if the capture was snaplen-limited.

### Layers to the payload

For link type 1 the first 14 bytes are destination MAC, source MAC, and EtherType
(`0x0800` for IPv4). The IPv4 first byte `0x45` means version 4 and a 5-word header (20
bytes); protocol byte 9 is 6 for TCP. The TCP data offset is the high nibble of byte 12
times four; a value of 5 means a 20-byte header, so the payload follows immediately.

```text
pcap record
└── Ethernet (14 bytes)
    └── IPv4 (IHL × 4 bytes)
        └── TCP (data offset × 4 bytes)
            └── REV1 frame(s)
```

The TCP ports are 31337 (`0x7a69`) and 31338 (`0x7a6a`), with all five packets from
`10.0.0.1:31337` to `10.0.0.2:31338`. Ports identify the conversation but do not define
the framing; the payload does.

### The REV1 frame

All fields are little-endian.

| Offset | Size | Field |
|---|---|---|
| 0x00 | 4 | magic `REV1` |
| 0x04 | 1 | type: 1 = HELLO, 2 = DATA, 3 = BYE |
| 0x05 | 1 | flags (zero here) |
| 0x06 | 2 | payload length |
| 0x08 | length | payload |
| 0x08 + length | 4 | stored CRC32 |

A frame occupies `12 + length` bytes. The CRC covers `type`, `flags`, `length`, and
`payload` — not the magic — and is stored little-endian. `zlib.crc32` returns the same
numeric value. HELLO carries a `u16` version, a `u8` name length, and a name; DATA
carries a `u32` sequence number and opaque bytes; BYE carries a `u16` code.

### The conversation

```text
HELLO(version=1, name="imhex")
  DATA(seq=1, "first-packet")
  DATA(seq=2, "second")
  DATA(seq=3, "bad-crc")
  BYE(code=0)
```

A state machine accepts HELLO first, requires increasing DATA sequence numbers, and
ends at BYE. DATA before HELLO, a sequence gap, or a frame after BYE is a protocol
error. A bad CRC is separate: framing stays readable, so report the bad frame and
continue. The fourth frame's length is intact, so it is not malformed at the framing
layer.

## Walkthrough

All commands run from the repository root. `tcpdump` and Wireshark are not installed on
the course machine; Python and ImHex are sufficient.

```bash
file src/assets/samples/session.pcap
xxd -g1 -l 96 src/assets/samples/session.pcap
```

```text
src/assets/samples/session.pcap: pcap capture file, microsecond ts (little-endian) - version 2.4 (Ethernet, capture length 65535)
00000000: d4 c3 b2 a1 02 00 04 00 00 00 00 00 00 00 00 00  ................
00000010: ff ff 00 00 01 00 00 00 80 85 74 67 00 00 00 00  ..........tg....
00000020: 4a 00 00 00 4a 00 00 00 02 00 00 00 00 02 02 00  J...J...........
00000030: 00 00 00 01 08 00 45 00 00 3c 00 01 40 00 40 06  ......E..<..@.@.
00000040: 26 b9 0a 00 00 01 0a 00 00 02 7a 69 7a 6a 00 00  &.........zizj..
00000050: 03 e8 00 00 00 00 50 18 20 00 6a 6a 00 00 52 45  ......P. .jj..RE
00000060: 56 31 01 00 08 00 01 00 05 69 6d 68 65 78 4f 9d  V1.......imhexO.
00000070: 3e 32 81 85 74 67 e8 03 00 00 52 00 00 00 52 00  >2..tg....R...R.
```

The first record header begins at `0x18`: timestamp 1735689600, both lengths
`0x4a` = 74. At `0x28` the EtherType is `08 00`; at `0x36` IPv4 begins `45 00 00 3c`
(IHL 5, total 60). TCP at `0x4a` has ports 31337/31338. The data-offset byte `50` gives 5 words,
so `REV1` appears at `0x4a + 20 = 0x5e`. The arithmetic `14 + 20 + 20 + 20 = 74`
matches `incl_len`.

The decoded frames are:

| Packet | Type | Payload length | Stored CRC | CRC ok |
|---|---|---|---|---|
| 0 | 1 (HELLO) | 8 | `0x323e9d4f` | true |
| 1 | 2 (DATA) | 16 | `0x99472989` | true |
| 2 | 2 (DATA) | 10 | `0xd9ca35fc` | true |
| 3 | 2 (DATA) | 11 | `0x63361299` | **false** |
| 4 | 3 (BYE) | 2 | `0x9d5f1b86` | true |

For packet 3 the computed CRC is `0x63361266`, the stored field `0x63361299`. Do not
"fix" the capture; the mismatch is the finding.

`src/assets/samples/session-payloads.bin` contains the same five frames without
Ethernet/IP/TCP headers. It is 107 bytes: `(12+8) + (12+16) + (12+10) + (12+11) +
(12+2)`. Comparing its table with the pcap table proves payload extraction was
correct.

### Playground: a complete REV1 parser in Rust

The program embeds the 107 payload bytes as a hex string, computes CRC32 over
`type..payload`, and prints type, length, stored CRC, and status. It uses only `std`.

```rust
fn crc32(data: &[u8]) -> u32 {
    let mut crc = 0xFFFF_FFFFu32;
    for &byte in data {
        crc ^= byte as u32;
        for _ in 0..8 {
            crc = if crc & 1 != 0 { (crc >> 1) ^ 0xEDB8_8320 } else { crc >> 1 };
        }
    }
    !crc
}

fn main() {
    // The 107 bytes of src/assets/samples/session-payloads.bin.
    let hex = "\
        5245563101000800010005696d6865784f9d3e32\
        52455631020010000100000066697273742d7061636b657489294799\
        5245563102000a00020000007365636f6e64fc35cad9\
        5245563102000b00030000006261642d63726399123663\
        52455631030002000000861b5f9d";
    let bytes: Vec<u8> = (0..hex.len() / 2)
        .map(|i| u8::from_str_radix(&hex[i * 2..i * 2 + 2], 16).unwrap())
        .collect();

    let mut off = 0;
    while off + 12 <= bytes.len() && &bytes[off..off + 4] == b"REV1" {
        let ftype = bytes[off + 4];
        let len = u16::from_le_bytes([bytes[off + 6], bytes[off + 7]]) as usize;
        let body = &bytes[off + 4..off + 8 + len];
        let stored = u32::from_le_bytes([
            bytes[off + 8 + len], bytes[off + 9 + len],
            bytes[off + 10 + len], bytes[off + 11 + len],
        ]);
        println!("type={} len={} crc=0x{:08x} ok={}", ftype, len, stored,
                 crc32(body) == stored);
        off += 12 + len;
    }
}
```

```text
type=1 len=8 crc=0x323e9d4f ok=true
type=2 len=16 crc=0x99472989 ok=true
type=2 len=10 crc=0xd9ca35fc ok=true
type=2 len=11 crc=0x63361299 ok=false
type=3 len=2 crc=0x9d5f1b86 ok=true
```

The Run button needs network access. To compile locally, run `mdbook test` from the
repository root.

## Lab

**Working directory:** repository root. Keep scratch output under `labs/build/`.

1. Inspect the pcap header and first record. Confirm `14 + 20 + 20 + 20` equals the
   first packet's captured length, and locate the first `REV1`.
2. Parse all five packets with Python. This decoder checks each frame's CRC.

```bash
python3 - <<'PY'
import struct, zlib

def frames(buf):
    off = 0
    while off + 12 <= len(buf) and buf[off:off+4] == b"REV1":
        ftype, _flags, length = struct.unpack_from("<BBH", buf, off + 4)
        body = buf[off+4:off+8+length]
        stored, = struct.unpack_from("<I", buf, off + 8 + length)
        yield ftype, length, stored, zlib.crc32(body) & 0xffffffff
        off += 12 + length

pcap = open("src/assets/samples/session.pcap", "rb").read()
off, packet = 24, 0
while off < len(pcap):
    _ts, _us, incl, _orig = struct.unpack_from("<IIII", pcap, off)
    off += 16
    pkt = pcap[off:off+incl]
    off += incl
    ip = pkt[14:]
    tcp = ip[(ip[0] & 0x0f) * 4:]
    sport, dport = struct.unpack_from(">HH", tcp, 0)
    doff = (tcp[12] >> 4) * 4
    for ftype, length, stored, calc in frames(tcp[doff:]):
        print(f"packet={packet} {sport}->{dport} type={ftype} len={length:2d} "
              f"crc=0x{stored:08x} ok={stored == calc}")
    packet += 1
PY
```

```text
packet=0 31337->31338 type=1 len= 8 crc=0x323e9d4f ok=True
packet=1 31337->31338 type=2 len=16 crc=0x99472989 ok=True
packet=2 31337->31338 type=2 len=10 crc=0xd9ca35fc ok=True
packet=3 31337->31338 type=2 len=11 crc=0x63361299 ok=False
packet=4 31337->31338 type=3 len= 2 crc=0x9d5f1b86 ok=True
```

3. Study `solutions/patterns/frame.hexpat`. It uses the same CRC coverage as Python.

```text
#pragma endian little
import std.mem;
import std.hash;

struct Frame {
    char magic[4];
    u8 type;
    u8 flags;
    u16 length;
    u8 payload[length];
    u32 crc;

    u8 crc_input[4 + length] @ addressof(this.type) [[hidden]];
    u32 computed_crc = std::hash::crc32(crc_input, 0xFFFFFFFF, 0x04C11DB7, 0xFFFFFFFF, true, true) [[export]];
    bool crc_ok = computed_crc == crc [[export]];
};

struct Data {
    Frame frames[while(std::mem::read_string($, 4) == "REV1")];
};

Data data @ 0x00;
```

`addressof(this.type)` starts the checksum input at the type; length `4 + length`
covers type, flags, length, and payload. The array stops when the next four bytes are not
`REV1`.

4. Run the pattern against the payload file. ImHex will not overwrite an existing output.

```bash
rm -f /tmp/frame.json
imhex --pl format -p solutions/patterns/frame.hexpat \
  -i src/assets/samples/session-payloads.bin -f json -o /tmp/frame.json
python3 - <<'PY'
import json
frames = json.load(open("/tmp/frame.json"))["data"]["frames"]
print("frames:", len(frames))
for i, frame in enumerate(frames):
    print(i, "type", frame["type"], "len", frame["length"],
          "crc_ok", frame["crc_ok"])
PY
```

```text
frames: 5
0 type 1 len 8 crc_ok True
1 type 2 len 16 crc_ok True
2 type 2 len 10 crc_ok True
3 type 2 len 11 crc_ok False
4 type 3 len 2 crc_ok True
```

5. Compare the pcap payloads with `session-payloads.bin`. The concatenated TCP payloads
   should equal the 107-byte file. If not, revisit the TCP data offset or IPv4 IHL.
## Checkpoint

1. Why does the first pcap record begin at offset 24?
2. Why use the TCP data offset instead of a fixed 20 bytes?
3. What does the REV1 CRC cover, and why is the magic excluded?
4. How many bytes does a frame with payload length 11 occupy?
5. What does the fourth frame tell you if its length were also corrupted?

<details><summary>Answer</summary>
The 24-byte global header comes first; packet records follow it.
</details>

<details><summary>Answer</summary>
TCP options can extend the header. The data offset gives its size in 32-bit words;
payload starts at header start + `offset × 4`.
</details>

<details><summary>Answer</summary>
It covers `type`, `flags`, `length`, and payload, from offset 4 through the payload.
The magic is excluded, so a corrupted magic is caught by frame synchronization.
</details>

<details><summary>Answer</summary>
`12 + 11 = 23` bytes; the stored CRC is at frame offset `8 + 11 = 19`.
</details>

<details><summary>Answer</summary>
The fourth frame is a checksum failure, not a framing failure, because its length is
intact. With a corrupt length, the parser could not find the next frame and would need
resynchronization or report a malformed capture.
</details>

## Troubleshooting

**The parser finds zero frames in the pcap.** Check the headers: 24 bytes global, 16
per record. Do not use 20 for the record header or interpret pcap integers as big-endian.
Verify magic `d4 c3 b2 a1` and link type 1.

**ImHex stops after the first frame or reads out of bounds.** Frame length is
little-endian, and the pattern advances by `12 + length`. Feed `session-payloads.bin`,
not the pcap, which has a different magic and yields zero frames.

**A CRC that should pass reports false.** CRC input starts at the type, not the magic,
and ends after the payload. The stored CRC is little-endian in REV1, unlike PNG's
big-endian chunk CRC. Use `zlib.crc32` as an independent check.

## Further reading

- [RFC 791: Internet Protocol](https://datatracker.ietf.org/doc/html/rfc791)
- [RFC 793: Transmission Control Protocol](https://datatracker.ietf.org/doc/html/rfc793)
- [ImHex Pattern Language documentation](https://docs.werwolv.net/pattern-language)
