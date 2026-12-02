#!/usr/bin/env python3
"""Reference parser for the capstone protocol capture.

Accepts a pcap file or a raw REV1 frame stream and prints a JSON summary.
"""
from __future__ import annotations

import json
import struct
import sys
import zlib
from pathlib import Path


def crc32(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def parse_frame(data: bytes, offset: int, index: int) -> tuple[dict, int]:
    if data[offset:offset + 4] != b"REV1":
        return {"index": index, "malformed": True, "reason": "bad magic"}, len(data)
    if offset + 8 > len(data):
        return {"index": index, "malformed": True, "reason": "short header"}, len(data)
    kind, flags, length = struct.unpack_from("<BBH", data, offset + 4)
    end = offset + 8 + length
    if end + 4 > len(data):
        return {"index": index, "malformed": True, "reason": "payload exceeds buffer",
                "declared_length": length}, len(data)
    payload = data[offset + 8:end]
    stored = struct.unpack_from("<I", data, end)[0]
    computed = crc32(data[offset + 4:end])
    return {
        "index": index,
        "malformed": False,
        "type": kind,
        "flags": flags,
        "length": length,
        "payload_hex": payload.hex().upper(),
        "crc_ok": stored == computed,
        "crc_stored": stored,
        "crc_computed": computed,
    }, end + 4


def tcp_payload(packet: bytes) -> bytes:
    if len(packet) < 14 or struct.unpack_from(">H", packet, 12)[0] != 0x0800:
        raise ValueError("not an IPv4 Ethernet frame")
    ip = packet[14:]
    ihl = (ip[0] & 0x0F) * 4
    if ip[9] != 6:
        raise ValueError("not TCP")
    total = struct.unpack_from(">H", ip, 2)[0]
    tcp = ip[ihl:total]
    offset = (tcp[12] >> 4) * 4
    return tcp[offset:]


def parse_pcap(data: bytes) -> list[dict]:
    magic = struct.unpack_from("<I", data)[0]
    if magic != 0xA1B2C3D4:
        raise ValueError("not a little-endian pcap")
    pos = 24
    frames = []
    while pos + 16 <= len(data):
        _, _, incl, _ = struct.unpack_from("<IIII", data, pos)
        pos += 16
        packet = data[pos:pos + incl]
        pos += incl
        payload = tcp_payload(packet)
        frame, _ = parse_frame(payload, 0, len(frames))
        frames.append(frame)
    return frames


def parse_raw(data: bytes) -> list[dict]:
    pos = 0
    frames = []
    while pos < len(data):
        frame, pos = parse_frame(data, pos, len(frames))
        frames.append(frame)
    return frames


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <capture.pcap|capture-raw.bin>", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    data = path.read_bytes()
    frames = parse_pcap(data) if data[:4] == b"\xd4\xc3\xb2\xa1" else parse_raw(data)
    summary = {
        "source": path.name,
        "frame_count": len(frames),
        "valid": sum(not f["malformed"] for f in frames),
        "malformed": sum(f["malformed"] for f in frames),
        "bad_crc": sum((not f["malformed"]) and (not f["crc_ok"]) for f in frames),
        "frames": frames,
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
