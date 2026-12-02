#!/usr/bin/env python3
"""Check relative links and require every book chapter in SUMMARY.md exactly once."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
LINK = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def strip_target(target: str) -> str:
    target = target.strip()
    if target.startswith("<") and target.endswith(">"):
        target = target[1:-1]
    return target.split("#", 1)[0]


def prose_links(path: Path) -> list[tuple[int, str]]:
    links = []
    in_fence = False
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for match in LINK.finditer(line):
            links.append((lineno, match.group(1)))
    return links


def main() -> int:
    ok = True
    broken = 0
    for path in sorted(SRC.rglob("*.md")):
        if path.name == "SUMMARY.md":
            continue
        for lineno, target in prose_links(path):
            if not target or target.startswith(("#", "http://", "https://", "mailto:", "javascript:")):
                continue
            clean = strip_target(target)
            if not clean:
                continue
            resolved = (path.parent / clean).resolve()
            if not resolved.exists():
                print(f"broken: {path.relative_to(ROOT)}:{lineno} -> {target}")
                broken += 1
                ok = False

    summary = SRC / "SUMMARY.md"
    if not summary.is_file():
        print("missing: src/SUMMARY.md")
        return 1
    listed = []
    for _, target in prose_links(summary):
        clean = strip_target(target)
        if clean and not clean.startswith(("http://", "https://", "mailto:", "#")):
            listed.append(clean)
    duplicates = sorted({p for p in listed if listed.count(p) > 1})
    for dup in duplicates:
        print(f"duplicate in SUMMARY: {dup}")
        ok = False
    actual = sorted(str(p.relative_to(SRC)) for p in SRC.rglob("*.md") if p.name != "SUMMARY.md")
    missing = sorted(set(actual) - set(listed))
    extra = sorted(set(listed) - set(actual))
    for item in missing:
        print(f"missing from SUMMARY: {item}")
        ok = False
    for item in extra:
        print(f"SUMMARY points at missing file: {item}")
        ok = False

    if ok:
        print(f"links OK; {len(actual)} chapters/appendices listed exactly once")
    else:
        print(f"{broken} broken link(s)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
