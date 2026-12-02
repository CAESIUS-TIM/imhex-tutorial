#!/usr/bin/env python3
"""Generate every synthetic fixture used by the course, deterministically.

No clock, no randomness, no third-party modules.  Running this script twice must
produce byte-identical files and identical JSON.
"""
from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "src" / "assets" / "samples"
CAPSTONE = ROOT / "src" / "assets" / "capstone"
EXPECTED = ROOT / "tests" / "samples" / "expected"


def write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def crc32(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def encode_entry_v1(entry: dict) -> bytes:
    name = entry["name"].encode()
    out = struct.pack("<H", len(name)) + name + struct.pack("<B", entry["type"])
    if entry["type"] == 1:
        out += struct.pack("<I", entry["value"])
    elif entry["type"] == 2:
        value = entry["value"].encode()
        out += struct.pack("<H", len(value)) + value
    elif entry["type"] == 3:
        value = bytes.fromhex(entry["value"])
        out += struct.pack("<I", len(value)) + value
    else:
        raise ValueError(f"bad type {entry['type']}")
    return out


def encode_entry_v2(entry: dict) -> bytes:
    name = entry["name"].encode()
    out = struct.pack("<H", len(name)) + name + struct.pack("<HB", entry["tags"], entry["type"])
    if entry["type"] == 1:
        out += struct.pack("<I", entry["value"])
    elif entry["type"] == 2:
        value = entry["value"].encode()
        out += struct.pack("<H", len(value)) + value
    elif entry["type"] == 3:
        value = bytes.fromhex(entry["value"])
        out += struct.pack("<I", len(value)) + value
    else:
        raise ValueError(f"bad type {entry['type']}")
    return out


def build_cdb(version: int, flags: int, timestamp: int, entries: list[dict],
              crc_override: int | None = None) -> tuple[bytes, dict]:
    body = b"CDB1" + struct.pack("<HHQI", version, flags, timestamp, len(entries))
    for entry in entries:
        body += encode_entry_v1(entry) if version == 1 else encode_entry_v2(entry)
    crc = crc32(body) if crc_override is None else crc_override
    data = body + struct.pack("<I", crc)
    decoded = {
        "magic": "CDB1",
        "version": version,
        "flags": flags,
        "timestamp": timestamp,
        "entry_count": len(entries),
        "entries": entries,
        "crc": crc,
        "crc_ok": crc == crc32(body),
    }
    return data, decoded


def make_cdb() -> None:
    v1_entries = [
        {"name": "player", "type": 1, "value": 100},
        {"name": "mode", "type": 2, "value": "campaign"},
        {"name": "seed", "type": 3, "value": "DEADBEEF"},
    ]
    v1_body, v1 = build_cdb(1, 1, 1735689600, v1_entries)
    write(SAMPLES / "cdb-v1.cdb", v1_body)
    write_json(EXPECTED / "cdb-v1.json", v1)

    # Truncated in the middle of the first entry.
    write(SAMPLES / "cdb-truncated.cdb", v1_body[:40])
    write_json(EXPECTED / "cdb-truncated.json", {
        "magic": "CDB1",
        "version": 1,
        "truncated": True,
        "bytes": 40,
    })

    # Same shape as v1, but the player value was edited and the trailer not repaired.
    bad_entries = [
        {"name": "player", "type": 1, "value": 101},
        {"name": "mode", "type": 2, "value": "campaign"},
        {"name": "seed", "type": 3, "value": "DEADBEEF"},
    ]
    good_body, _ = build_cdb(1, 1, 1735689600, v1_entries)
    bad_body, bad = build_cdb(1, 1, 1735689600, bad_entries,
                              crc_override=crc32(good_body))
    write(SAMPLES / "cdb-badcrc.cdb", bad_body)
    write_json(EXPECTED / "cdb-badcrc.json", bad)

    v2_entries = [
        {"name": "player", "tags": 1, "type": 1, "value": 250},
        {"name": "mode", "tags": 2, "type": 2, "value": "arena"},
        {"name": "seed", "tags": 0, "type": 3, "value": "0102030405"},
        {"name": "checksum", "tags": 4, "type": 1, "value": 0xDEADBEEF},
    ]
    v2_body, v2 = build_cdb(2, 1, 1767225600, v2_entries)
    write(SAMPLES / "cdb-v2.cdb", v2_body)
    write_json(EXPECTED / "cdb-v2.json", v2)


def make_mystery() -> None:
    palette = [(0, 0, 0), (255, 0, 0), (0, 255, 0), (0, 0, 255)]
    data = b"MYST" + struct.pack("<HHBBH", 64, 32, 8, 1, len(palette))
    data += b"".join(bytes(rgb) for rgb in palette)
    runs = [(512, 0), (512, 1), (512, 2), (512, 3)]
    for length, index in runs:
        data += struct.pack("<HB", length, index)
    data += b"\x00\x00"
    write(SAMPLES / "mystery.bin", data)
    write_json(EXPECTED / "mystery.json", {
        "magic": "MYST",
        "width": 64,
        "height": 32,
        "bpp": 8,
        "flags": 1,
        "palette_count": len(palette),
        "palette": [list(rgb) for rgb in palette],
        "runs": [{"length": n, "index": i} for n, i in runs],
        "pixel_count": sum(n for n, _ in runs),
    })


def png_chunk(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", crc32(kind + payload))


def make_png() -> None:
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\xff\x00\x00", 9)
    data = b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr) + png_chunk(b"IDAT", idat) + png_chunk(b"IEND", b"")
    write(SAMPLES / "tiny.png", data)
    write_json(EXPECTED / "tiny-png.json", {
        "signature": "89504E470D0A1A0A",
        "width": 1,
        "height": 1,
        "bit_depth": 8,
        "color_type": 2,
        "chunks": [
            {"type": "IHDR", "length": len(ihdr), "crc_ok": True},
            {"type": "IDAT", "length": len(idat), "crc_ok": True},
            {"type": "IEND", "length": 0, "crc_ok": True},
        ],
    })


def frame_bytes(kind: int, flags: int, payload: bytes, corrupt_crc: bool = False) -> tuple[bytes, dict]:
    header = b"REV1" + struct.pack("<BBH", kind, flags, len(payload)) + payload
    crc = crc32(header[4:])
    stored = crc ^ 0xFF if corrupt_crc else crc
    data = header + struct.pack("<I", stored)
    return data, {
        "type": kind,
        "flags": flags,
        "length": len(payload),
        "payload_hex": payload.hex().upper(),
        "crc": crc,
        "crc_stored": stored,
        "crc_ok": stored == crc,
    }


def checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\x00"
    total = 0
    for i in range(0, len(data), 2):
        total += (data[i] << 8) | data[i + 1]
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def make_session() -> None:
    frames = [
        frame_bytes(1, 0, struct.pack("<HB", 1, 5) + b"imhex"),
        frame_bytes(2, 0, struct.pack("<I", 1) + b"first-packet"),
        frame_bytes(2, 0, struct.pack("<I", 2) + b"second"),
        frame_bytes(2, 0, struct.pack("<I", 3) + b"bad-crc", corrupt_crc=True),
        frame_bytes(3, 0, struct.pack("<H", 0)),
    ]
    raw = b"".join(f[0] for f in frames)
    write(SAMPLES / "session-payloads.bin", raw)

    pcap = struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
    for i, (data, meta) in enumerate(frames):
        eth = bytes.fromhex("0200000000020200000000010800")
        src, dst = bytes([10, 0, 0, 1]), bytes([10, 0, 0, 2])
        tcp_len = 20 + len(data)
        ip_total = 20 + tcp_len
        ip = struct.pack(">BBHHHBBH4s4s", 0x45, 0, ip_total, 1 + i, 0x4000, 64, 6, 0, src, dst)
        ip = ip[:10] + struct.pack(">H", checksum(ip)) + ip[12:]
        tcp = struct.pack(">HHIIBBHHH", 31337, 31338, 1000 + i * 100, 0, 0x50, 0x18, 0x2000, 0, 0)
        pseudo = src + dst + struct.pack(">BBH", 0, 6, tcp_len)
        tcp_crc = checksum(pseudo + tcp + data)
        tcp = tcp[:16] + struct.pack(">H", tcp_crc) + tcp[18:]
        packet = eth + ip + tcp + data
        pcap += struct.pack("<IIII", 1735689600 + i, i * 1000, len(packet), len(packet)) + packet
        meta["packet"] = i
    write(SAMPLES / "session.pcap", pcap)
    write_json(EXPECTED / "session.json", {
        "frames": [f[1] for f in frames],
        "payload_bytes": len(raw),
        "pcap_packets": len(frames),
    })


def make_serialization() -> None:
    protobuf = bytes.fromhex("0896011205696d6865781a04deadbeef")
    msgpack = bytes.fromhex("83a2696407a46e616d65a3726576a26f6bc3")
    data = b"SER1" + struct.pack("<II", len(protobuf), len(msgpack)) + protobuf + msgpack
    write(SAMPLES / "serialization.bin", data)
    write_json(EXPECTED / "serialization.json", {
        "magic": "SER1",
        "protobuf_len": len(protobuf),
        "msgpack_len": len(msgpack),
        "protobuf_hex": protobuf.hex().upper(),
        "msgpack_hex": msgpack.hex().upper(),
        "protobuf_fields": [
            {"number": 1, "wire_type": 0, "value": 150},
            {"number": 2, "wire_type": 2, "value": "imhex"},
            {"number": 3, "wire_type": 2, "value_hex": "DEADBEEF"},
        ],
        "msgpack": {"id": 7, "name": "rev", "ok": True},
    })


def make_capstone() -> None:
    entries = [
        {"name": "alpha", "tags": 1, "type": 1, "value": 7},
        {"name": "label", "tags": 2, "type": 2, "value": "capstone"},
        {"name": "payload", "tags": 0, "type": 3,
         "value": bytes((i * 37 + 11) & 0xFF for i in range(64)).hex().upper()},
        {"name": "ratio", "tags": 4, "type": 1, "value": 0x12345678},
    ]
    body, decoded = build_cdb(2, 0, 1767225600, entries)
    # Deliberately wrong trailer: the learner must find it and repair it.
    data = body[:-4] + struct.pack("<I", decoded["crc"] ^ 0xFFFFFFFF)
    write(CAPSTONE / "format.bin", data)
    write_json(EXPECTED / "capstone-format.json", {
        **decoded, "crc": decoded["crc"] ^ 0xFFFFFFFF, "crc_ok": False
    })

    frames = [
        frame_bytes(1, 0, struct.pack("<HB", 1, 4) + b"capd"),
        frame_bytes(2, 0, struct.pack("<I", 10) + b"alpha"),
        frame_bytes(2, 0, struct.pack("<I", 11) + b"beta"),
        frame_bytes(2, 0, struct.pack("<I", 12) + b"gamma"),
        frame_bytes(3, 0, struct.pack("<H", 0)),
    ]
    # A sixth frame whose length field claims far more data than is present.
    malformed = b"REV1" + struct.pack("<BBH", 2, 0, 0x7FFF) + b"\x00\x00\x00\x01" + struct.pack("<I", 0)
    raw = b"".join(f[0] for f in frames) + malformed
    write(CAPSTONE / "capture-raw.bin", raw)
    pcap = struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
    for i, chunk in enumerate([f[0] for f in frames] + [malformed]):
        eth = bytes.fromhex("0200000000020200000000010800")
        src, dst = bytes([10, 0, 0, 1]), bytes([10, 0, 0, 2])
        tcp_len = 20 + len(chunk)
        ip = struct.pack(">BBHHHBBH4s4s", 0x45, 0, 20 + tcp_len, 100 + i, 0x4000, 64, 6, 0, src, dst)
        ip = ip[:10] + struct.pack(">H", checksum(ip)) + ip[12:]
        tcp = struct.pack(">HHIIBBHHH", 31337, 31338, 5000 + i * 50, 0, 0x50, 0x18, 0x2000, 0, 0)
        pseudo = src + dst + struct.pack(">BBH", 0, 6, tcp_len)
        tcp = tcp[:16] + struct.pack(">H", checksum(pseudo + tcp + chunk)) + tcp[18:]
        packet = eth + ip + tcp + chunk
        pcap += struct.pack("<IIII", 1735689600 + i, 0, len(packet), len(packet)) + packet
    write(CAPSTONE / "capture.pcap", pcap)


def main() -> None:
    for d in (SAMPLES, CAPSTONE, EXPECTED):
        d.mkdir(parents=True, exist_ok=True)
    make_cdb()
    make_mystery()
    make_png()
    make_session()
    make_serialization()
    make_capstone()

    files = sorted(list(SAMPLES.glob("*")) + list(CAPSTONE.glob("*")) + list(EXPECTED.glob("*.json")))
    for path in files:
        print(f"{path.relative_to(ROOT)}\t{path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
