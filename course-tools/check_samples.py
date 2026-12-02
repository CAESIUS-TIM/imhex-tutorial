#!/usr/bin/env python3
"""Independent reference parsers for every generated sample.

This script deliberately does not invoke ImHex.  It checks the bytes with Python
and compares the result with the JSON emitted by gen_samples.py.
"""
from __future__ import annotations

import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "src" / "assets" / "samples"
CAPSTONE = ROOT / "src" / "assets" / "capstone"
EXPECTED = ROOT / "tests" / "samples" / "expected"


def crc32(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def read_cdb(data: bytes) -> dict:
    if len(data) < 20 or data[:4] != b"CDB1":
        raise ValueError("not a CDB1 file")
    version, flags, timestamp, count = struct.unpack_from("<HHQI", data, 4)
    out = {
        "magic": "CDB1",
        "version": version,
        "flags": flags,
        "timestamp": timestamp,
        "entry_count": count,
        "entries": [],
    }
    pos = 20
    try:
        for _ in range(count):
            name_len = struct.unpack_from("<H", data, pos)[0]
            pos += 2
            name = data[pos:pos + name_len].decode()
            pos += name_len
            tags = None
            if version == 2:
                tags = struct.unpack_from("<H", data, pos)[0]
                pos += 2
            kind = data[pos]
            pos += 1
            entry = {"name": name, "type": kind}
            if tags is not None:
                entry["tags"] = tags
            if kind == 1:
                entry["value"] = struct.unpack_from("<I", data, pos)[0]
                pos += 4
            elif kind == 2:
                value_len = struct.unpack_from("<H", data, pos)[0]
                pos += 2
                entry["value"] = data[pos:pos + value_len].decode()
                pos += value_len
            elif kind == 3:
                value_len = struct.unpack_from("<I", data, pos)[0]
                pos += 4
                entry["value"] = data[pos:pos + value_len].hex().upper()
                pos += value_len
            else:
                raise ValueError(f"unknown entry type {kind}")
            if pos > len(data):
                raise EOFError
            out["entries"].append(entry)
    except (struct.error, EOFError, UnicodeDecodeError):
        return {
            "magic": "CDB1",
            "version": version,
            "truncated": True,
            "bytes": len(data),
        }
    if pos + 4 > len(data):
        return {
            "magic": "CDB1",
            "version": version,
            "truncated": True,
            "bytes": len(data),
        }
    stored = struct.unpack_from("<I", data, pos)[0]
    out["crc"] = stored
    out["crc_ok"] = stored == crc32(data[:pos])
    return out


def read_mystery(data: bytes) -> dict:
    if len(data) < 12 or data[:4] != b"MYST":
        raise ValueError("not a MYST file")
    width, height, bpp, flags, palette_count = struct.unpack_from("<HHBBH", data, 4)
    pos = 12
    palette = [list(data[pos + i * 3:pos + i * 3 + 3]) for i in range(palette_count)]
    pos += palette_count * 3
    runs = []
    while pos + 2 <= len(data):
        length = struct.unpack_from("<H", data, pos)[0]
        pos += 2
        if length == 0:
            break
        if pos >= len(data):
            raise ValueError("truncated RLE run")
        index = data[pos]
        pos += 1
        runs.append({"length": length, "index": index})
    return {
        "magic": "MYST",
        "width": width,
        "height": height,
        "bpp": bpp,
        "flags": flags,
        "palette_count": palette_count,
        "palette": palette,
        "runs": runs,
        "pixel_count": sum(run["length"] for run in runs),
    }


def read_png(data: bytes) -> dict:
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("bad PNG signature")
    pos = 8
    chunks = []
    width = height = depth = color = None
    while pos + 12 <= len(data):
        length = struct.unpack_from(">I", data, pos)[0]
        kind = data[pos + 4:pos + 8]
        payload = data[pos + 8:pos + 8 + length]
        stored = struct.unpack_from(">I", data, pos + 8 + length)[0]
        ok = stored == crc32(kind + payload)
        chunks.append({"type": kind.decode("ascii"), "length": length, "crc_ok": ok})
        if kind == b"IHDR":
            width, height, depth, color = struct.unpack_from(">IIBB", payload)
        pos += 12 + length
        if kind == b"IEND":
            break
    return {
        "signature": data[:8].hex().upper(),
        "width": width,
        "height": height,
        "bit_depth": depth,
        "color_type": color,
        "chunks": chunks,
    }


def parse_frame(data: bytes, offset: int, packet: int | None = None) -> tuple[dict, int]:
    if data[offset:offset + 4] != b"REV1":
        raise ValueError("bad frame magic")
    kind, flags, length = struct.unpack_from("<BBH", data, offset + 4)
    payload = data[offset + 8:offset + 8 + length]
    if len(payload) != length:
        raise ValueError("truncated frame payload")
    stored = struct.unpack_from("<I", data, offset + 8 + length)[0]
    computed = crc32(data[offset + 4:offset + 8 + length])
    out = {
        "type": kind,
        "flags": flags,
        "length": length,
        "payload_hex": payload.hex().upper(),
        "crc": computed,
        "crc_stored": stored,
        "crc_ok": stored == computed,
    }
    if packet is not None:
        out["packet"] = packet
    return out, offset + 12 + length


def tcp_payload(packet: bytes) -> bytes:
    if len(packet) < 14:
        raise ValueError("short Ethernet frame")
    ethertype = struct.unpack_from(">H", packet, 12)[0]
    if ethertype != 0x0800:
        raise ValueError("not IPv4")
    ip = packet[14:]
    ihl = (ip[0] & 0x0F) * 4
    if ip[9] != 6:
        raise ValueError("not TCP")
    total = struct.unpack_from(">H", ip, 2)[0]
    tcp = ip[ihl:total]
    offset = (tcp[12] >> 4) * 4
    return tcp[offset:]


def read_session_pcap(data: bytes) -> dict:
    if len(data) < 24:
        raise ValueError("short pcap")
    magic, major, minor, _, _, _, linktype = struct.unpack_from("<IHHIIII", data)
    if magic != 0xA1B2C3D4 or major != 2 or minor != 4 or linktype != 1:
        raise ValueError("unsupported pcap header")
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
    return {"frames": frames, "payload_bytes": sum(f["length"] + 12 for f in frames), "pcap_packets": len(frames)}


def read_session_raw(data: bytes) -> dict:
    pos = 0
    frames = []
    while pos < len(data):
        frame, pos = parse_frame(data, pos, len(frames))
        frames.append(frame)
    return {"frames": frames, "payload_bytes": len(data), "pcap_packets": len(frames)}


def read_serialization(data: bytes) -> dict:
    if data[:4] != b"SER1":
        raise ValueError("bad SER1 magic")
    plen, mlen = struct.unpack_from("<II", data, 4)
    pb = data[12:12 + plen]
    mp = data[12 + plen:12 + plen + mlen]
    fields = []
    pos = 0
    while pos < len(pb):
        key = pb[pos]
        pos += 1
        number, wire = key >> 3, key & 7
        if wire == 0:
            value = 0
            shift = 0
            while True:
                byte = pb[pos]
                pos += 1
                value |= (byte & 0x7F) << shift
                if not byte & 0x80:
                    break
                shift += 7
            fields.append({"number": number, "wire_type": 0, "value": value})
        elif wire == 2:
            length = pb[pos]
            pos += 1
            raw = pb[pos:pos + length]
            pos += length
            try:
                fields.append({"number": number, "wire_type": 2, "value": raw.decode()})
            except UnicodeDecodeError:
                fields.append({"number": number, "wire_type": 2, "value_hex": raw.hex().upper()})
        else:
            raise ValueError(f"unsupported protobuf wire type {wire}")

    if mp[0] & 0xF0 != 0x80:
        raise ValueError("expected a MessagePack map")
    count = mp[0] & 0x0F
    pos = 1
    values = {}
    while len(values) < count:
        klen = mp[pos] & 0x1F
        pos += 1
        key = mp[pos:pos + klen].decode()
        pos += klen
        tag = mp[pos]
        pos += 1
        if tag <= 0x7F:
            values[key] = tag
        elif 0xA0 <= tag <= 0xBF:
            slen = tag & 0x1F
            values[key] = mp[pos:pos + slen].decode()
            pos += slen
        elif tag in (0xC2, 0xC3):
            values[key] = tag == 0xC3
        else:
            raise ValueError(f"unsupported MessagePack tag {tag:#x}")
    return {
        "magic": "SER1",
        "protobuf_len": plen,
        "msgpack_len": mlen,
        "protobuf_hex": pb.hex().upper(),
        "msgpack_hex": mp.hex().upper(),
        "protobuf_fields": fields,
        "msgpack": values,
    }


def rva_to_offset(sections: list[dict], rva: int) -> int:
    for section in sections:
        start = section["virtual_address"]
        if start <= rva < start + max(section["virtual_size"], section["raw_size"]):
            return section["raw_pointer"] + (rva - start)
    raise ValueError(f"RVA {rva:#x} is not mapped")


def cstring(data: bytes, offset: int) -> str:
    end = data.index(b"\x00", offset)
    return data[offset:end].decode("ascii")


def read_pe(data: bytes) -> dict:
    if data[:2] != b"MZ":
        raise ValueError("missing MZ")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\x00\x00":
        raise ValueError("missing PE signature")
    machine, nsec, _, _, _, opt_size, characteristics = struct.unpack_from("<HHIIIHH", data, pe + 4)
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    entry = struct.unpack_from("<I", data, opt + 16)[0]
    image_base = struct.unpack_from("<Q", data, opt + 24)[0]
    section_alignment = struct.unpack_from("<I", data, opt + 32)[0]
    file_alignment = struct.unpack_from("<I", data, opt + 36)[0]
    size_image = struct.unpack_from("<I", data, opt + 56)[0]
    size_headers = struct.unpack_from("<I", data, opt + 60)[0]
    subsystem = struct.unpack_from("<H", data, opt + 68)[0]
    num_dirs = struct.unpack_from("<I", data, opt + 108)[0]
    section_table = opt + opt_size
    sections = []
    for i in range(nsec):
        base = section_table + i * 40
        name = data[base:base + 8].rstrip(b"\x00").decode("ascii")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, base + 8)
        chars = struct.unpack_from("<I", data, base + 36)[0]
        sections.append({
            "name": name,
            "virtual_size": vsize,
            "virtual_address": vaddr,
            "raw_size": rawsize,
            "raw_pointer": rawptr,
            "characteristics": chars,
        })
    imports = []
    if num_dirs >= 2:
        import_rva, import_size = struct.unpack_from("<II", data, opt + 112 + 8)
        if import_rva and import_size:
            pos = rva_to_offset(sections, import_rva)
            while True:
                original, _, _, name_rva, first = struct.unpack_from("<IIIII", data, pos)
                if not any((original, name_rva, first)):
                    break
                pos += 20
                dll = cstring(data, rva_to_offset(sections, name_rva))
                lookup = original or first
                fpos = rva_to_offset(sections, lookup)
                funcs = []
                while True:
                    thunk = struct.unpack_from("<Q", data, fpos)[0]
                    fpos += 8
                    if not thunk:
                        break
                    if thunk & (1 << 63):
                        funcs.append(f"ordinal:{thunk & 0xFFFF}")
                    else:
                        hpos = rva_to_offset(sections, thunk & 0xFFFFFFFF)
                        funcs.append(cstring(data, hpos + 2))
                imports.append({"dll": dll, "functions": funcs})
    return {
        "machine": machine,
        "section_count": nsec,
        "characteristics": characteristics,
        "magic": magic,
        "entry_rva": entry,
        "image_base": image_base,
        "section_alignment": section_alignment,
        "file_alignment": file_alignment,
        "size_of_image": size_image,
        "size_of_headers": size_headers,
        "subsystem": subsystem,
        "sections": sections,
        "imports": imports,
        "contains_hello_pe": b"hello, pe" in data,
    }


def check(name: str, actual: dict, expected_file: str) -> bool:
    expected = json.loads((EXPECTED / expected_file).read_text())
    if actual == expected:
        print(f"PASS {name}")
        return True
    print(f"FAIL {name}: mismatch with {expected_file}")
    keys = sorted(set(actual) | set(expected))
    for key in keys:
        if actual.get(key) != expected.get(key):
            print(f"  {key}: actual={actual.get(key)!r} expected={expected.get(key)!r}")
    return False


def main() -> int:
    tests = [
        ("cdb-v1", (SAMPLES / "cdb-v1.cdb").read_bytes(), read_cdb, "cdb-v1.json"),
        ("cdb-v2", (SAMPLES / "cdb-v2.cdb").read_bytes(), read_cdb, "cdb-v2.json"),
        ("cdb-badcrc", (SAMPLES / "cdb-badcrc.cdb").read_bytes(), read_cdb, "cdb-badcrc.json"),
        ("cdb-truncated", (SAMPLES / "cdb-truncated.cdb").read_bytes(), read_cdb, "cdb-truncated.json"),
        ("mystery", (SAMPLES / "mystery.bin").read_bytes(), read_mystery, "mystery.json"),
        ("tiny.png", (SAMPLES / "tiny.png").read_bytes(), read_png, "tiny-png.json"),
        ("session-payloads", (SAMPLES / "session-payloads.bin").read_bytes(), read_session_raw, "session.json"),
        ("session-pcap", (SAMPLES / "session.pcap").read_bytes(), read_session_pcap, "session.json"),
        ("serialization", (SAMPLES / "serialization.bin").read_bytes(), read_serialization, "serialization.json"),
        ("pe_hello", (ROOT / "src" / "assets" / "labs" / "pe_hello.exe").read_bytes(), read_pe, "pe-hello.json"),
        ("capstone-format", (CAPSTONE / "format.bin").read_bytes(), read_cdb, "capstone-format.json"),
    ]
    ok = True
    for name, data, parser, expected in tests:
        try:
            actual = parser(data)
        except Exception as exc:
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
            ok = False
            continue
        ok = check(name, actual, expected) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
