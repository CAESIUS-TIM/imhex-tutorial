#!/usr/bin/env python3
"""Exercise the built lab binaries and assert their documented behavior."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "labs" / "build"
SAMPLES = ROOT / "src" / "assets" / "samples"


def run(name: str, args: list[str], expected: list[str], env: dict | None = None) -> bool:
    exe = BUILD / name
    if not exe.exists():
        print(f"FAIL {name}: missing {exe.relative_to(ROOT)}; run 'make labs'")
        return False
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    try:
        proc = subprocess.run([str(exe), *args], capture_output=True, text=True,
                              timeout=10, env=full_env)
    except Exception as exc:
        print(f"FAIL {name}: could not run: {exc}")
        return False
    output = proc.stdout + proc.stderr
    missing = [text for text in expected if text not in output]
    if missing:
        print(f"FAIL {name} {' '.join(args)}: missing {missing!r}")
        print(f"  exit={proc.returncode} output={output!r}")
        return False
    print(f"PASS {name} {' '.join(args)}")
    return True


def main() -> int:
    ok = True
    ok = run("hello_O0", [], ["hello, imhex"]) and ok
    ok = run("hello_stripped", [], ["hello, imhex"]) and ok
    ok = run("crackme1", ["REV_IS_FUN_2026"], ["ACCESS GRANTED"]) and ok
    ok = run("crackme1", ["wrong"], ["DENIED"]) and ok
    ok = run("crackme2", ["imhex-rocks"], ["LICENSE OK"]) and ok
    ok = run("crackme2", ["wrong"], ["DENIED"]) and ok
    ok = run("crackme3_antidebug", ["let-me-in"], ["ACCESS GRANTED"]) and ok
    ok = run("crackme3_antidebug", ["wrong"], ["DENIED"]) and ok
    ok = run("frida_target", [], ["LICENSE OK"], {"LICENSE": "frida-rocks"}) and ok
    ok = run("frida_target", [], ["DENIED"], {"LICENSE": "wrong"}) and ok
    ok = run("crackme_capstone", ["capstone-rocks-2026"], ["ACCESS GRANTED"]) and ok
    ok = run("crackme_capstone", ["wrong"], ["DENIED"]) and ok

    cdb1 = run("cdb_tool", ["read", str(SAMPLES / "cdb-v1.cdb")],
               ["CDB1 version=1", "player u32 100", "mode str campaign",
                "seed blob DEADBEEF", "crc=", " ok"]) and ok
    ok = cdb1
    ok = run("cdb_tool", ["read", str(SAMPLES / "cdb-v2.cdb")],
             ["CDB1 version=2", "player u32 250 tags=1", "mode str arena tags=2",
              "seed blob 0102030405 tags=0", "checksum u32 3735928559 tags=4",
              "crc=", " ok"]) and ok

    if ok:
        print("all lab checks passed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
