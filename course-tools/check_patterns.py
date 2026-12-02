#!/usr/bin/env python3
"""Run every Pattern Language solution through ImHex's headless CLI."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ROOT / "tests" / "patterns" / "checks.json"


def resolve(obj, path: str):
    current = obj
    for part in path.split("."):
        if isinstance(current, list):
            current = current[int(part)]
        else:
            current = current[part]
    return current


def check_assertion(obj, assertion: dict) -> tuple[bool, str]:
    path = assertion["path"]
    try:
        value = resolve(obj, path)
    except (KeyError, IndexError, ValueError, TypeError) as exc:
        return False, f"cannot resolve {path!r}: {exc}"
    if "equals" in assertion and value != assertion["equals"]:
        return False, f"{path}={value!r}, expected {assertion['equals']!r}"
    if "gte" in assertion and not (isinstance(value, (int, float)) and value >= assertion["gte"]):
        return False, f"{path}={value!r}, expected >= {assertion['gte']!r}"
    if "lte" in assertion and not (isinstance(value, (int, float)) and value <= assertion["lte"]):
        return False, f"{path}={value!r}, expected <= {assertion['lte']!r}"
    if "length" in assertion:
        try:
            actual_len = len(value)
        except TypeError:
            return False, f"{path} has no length"
        if actual_len != assertion["length"]:
            return False, f"{path} length={actual_len}, expected {assertion['length']}"
    if "contains" in assertion:
        if isinstance(value, str):
            if assertion["contains"] not in value:
                return False, f"{path}={value!r}, expected to contain {assertion['contains']!r}"
        elif isinstance(value, list):
            if assertion["contains"] not in value:
                return False, f"{path}={value!r}, expected to contain {assertion['contains']!r}"
        else:
            return False, f"{path} is not a string or array"
    return True, "ok"


def main() -> int:
    imhex = os.environ.get("IMHEX_BIN", "imhex")
    executable = shutil.which(imhex) if os.sep not in imhex else (imhex if Path(imhex).is_file() else None)
    if not executable:
        print(f"FAIL: ImHex executable not found: {imhex!r} (set IMHEX_BIN)")
        return 1
    manifest = json.loads(CHECKS.read_text())
    ok = True
    for test in manifest["tests"]:
        pattern = ROOT / test["pattern"]
        input_file = ROOT / test["input"]
        if not pattern.is_file():
            print(f"FAIL {test['name']}: missing pattern {pattern.relative_to(ROOT)}")
            ok = False
            continue
        if not input_file.is_file():
            print(f"FAIL {test['name']}: missing input {input_file.relative_to(ROOT)}")
            ok = False
            continue
        with tempfile.TemporaryDirectory(prefix="imhex-pat-") as tmp:
            out = Path(tmp) / "out.json"
            cmd = [executable, "--pl", "format", "-p", str(pattern), "-i", str(input_file),
                   "-f", "json", "-o", str(out)]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if proc.returncode != 0 or not out.is_file():
                print(f"FAIL {test['name']}: ImHex exit {proc.returncode}")
                if proc.stdout.strip():
                    print(proc.stdout.strip())
                if proc.stderr.strip():
                    print(proc.stderr.strip())
                ok = False
                continue
            try:
                document = json.loads(out.read_text())
            except json.JSONDecodeError as exc:
                print(f"FAIL {test['name']}: invalid JSON: {exc}")
                ok = False
                continue
            failures = []
            for assertion in test["assertions"]:
                passed, reason = check_assertion(document, assertion)
                if not passed:
                    failures.append(reason)
            if failures:
                print(f"FAIL {test['name']}: " + "; ".join(failures))
                ok = False
            else:
                print(f"PASS {test['name']}")
    if ok:
        print(f"all {len(manifest['tests'])} pattern checks passed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
