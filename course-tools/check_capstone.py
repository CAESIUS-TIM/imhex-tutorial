#!/usr/bin/env python3
"""Validate the three capstone reference tracks.

Usage: python3 course-tools/check_capstone.py [--submission DIR]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def fail(message: str) -> None:
    print(f"FAIL {message}")


def parse_cdb(path: Path) -> dict:
    data = path.read_bytes()
    if data[:4] != b"CDB1":
        raise ValueError("bad magic")
    version, flags, timestamp, count = struct.unpack_from("<HHQI", data, 4)
    pos = 20
    entries = []
    for _ in range(count):
        nlen = struct.unpack_from("<H", data, pos)[0]
        pos += 2
        name = data[pos:pos + nlen].decode()
        pos += nlen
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
            n = struct.unpack_from("<H", data, pos)[0]
            pos += 2
            entry["value"] = data[pos:pos + n].decode()
            pos += n
        elif kind == 3:
            n = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            entry["value"] = data[pos:pos + n]
            pos += n
        entries.append(entry)
    stored = struct.unpack_from("<I", data, pos)[0]
    return {"version": version, "entries": entries, "stored_crc": stored,
            "crc_ok": stored == (zlib.crc32(data[:pos]) & 0xFFFFFFFF)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--submission", default="solutions/capstone")
    args = ap.parse_args()
    submission = (ROOT / args.submission).resolve()
    ok = True

    # Track A: format parsing and CRC repair reasoning.
    fmt = ROOT / "src" / "assets" / "capstone" / "format.bin"
    try:
        parsed = parse_cdb(fmt)
        checks = [
            parsed["version"] == 2,
            parsed["crc_ok"] is False,
            len(parsed["entries"]) == 4,
            parsed["entries"][0]["name"] == "alpha" and parsed["entries"][0]["value"] == 7,
            parsed["entries"][2]["name"] == "payload" and len(parsed["entries"][2]["value"]) == 64,
            parsed["entries"][3]["value"] == 0x12345678,
        ]
        if all(checks):
            print("PASS capstone format.bin (Python reference)")
        else:
            fail(f"capstone format.bin assertions: {checks}")
            ok = False
    except Exception as exc:
        fail(f"capstone format.bin: {exc}")
        ok = False

    pattern = submission / "format.hexpat"
    imhex = os.environ.get("IMHEX_BIN", "imhex")
    executable = shutil.which(imhex) if os.sep not in imhex else (imhex if Path(imhex).is_file() else None)
    if not executable:
        fail(f"ImHex not found: {imhex!r}; set IMHEX_BIN")
        ok = False
    elif not pattern.is_file():
        fail(f"missing {pattern}")
        ok = False
    else:
        with tempfile.TemporaryDirectory(prefix="capstone-pl-") as tmp:
            out = Path(tmp) / "out.json"
            proc = subprocess.run([executable, "--pl", "format", "-p", str(pattern),
                                   "-i", str(fmt), "-f", "json", "-o", str(out)],
                                  capture_output=True, text=True, timeout=60)
            if proc.returncode != 0 or not out.is_file():
                fail(f"format.hexpat: ImHex exit {proc.returncode}: {proc.stderr.strip()}")
                ok = False
            else:
                doc = json.loads(out.read_text())
                data = doc.get("data", {})
                if (data.get("entries", [{}])[0].get("name") == "alpha"
                        and doc.get("crc_ok") is False):
                    print("PASS capstone format.hexpat")
                else:
                    fail("format.hexpat did not expose alpha and crc_ok=false")
                    ok = False

    # Track B: accepted key.
    key_file = submission / "key.txt"
    binary = ROOT / "labs" / "build" / "crackme_capstone"
    if not key_file.is_file() or not binary.is_file():
        fail("missing key.txt or labs/build/crackme_capstone")
        ok = False
    else:
        key = key_file.read_text().strip()
        proc = subprocess.run([str(binary), key], capture_output=True, text=True, timeout=10)
        if proc.returncode == 0 and "ACCESS GRANTED" in proc.stdout:
            print("PASS capstone crackme key")
        else:
            fail(f"crackme_capstone rejected {key!r}: {proc.stdout!r}")
            ok = False

    # Track C: protocol parser.
    parser = submission / "protocol_parser.py"
    capture = ROOT / "src" / "assets" / "capstone" / "capture.pcap"
    if not parser.is_file():
        fail(f"missing {parser}")
        ok = False
    else:
        proc = subprocess.run([sys.executable, str(parser), str(capture)],
                              capture_output=True, text=True, timeout=20)
        if proc.returncode != 0:
            fail(f"protocol_parser.py exit {proc.returncode}: {proc.stderr.strip()}")
            ok = False
        else:
            doc = json.loads(proc.stdout)
            checks = [
                doc.get("frame_count") == 6,
                doc.get("valid") == 5,
                doc.get("malformed") == 1,
                doc.get("frames", [{}])[-1].get("malformed") is True,
            ]
            if all(checks):
                print("PASS capstone protocol capture")
            else:
                fail(f"protocol summary assertions: {checks}")
                ok = False

    if ok:
        print("all 3 capstone tracks passed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
