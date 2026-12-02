#!/usr/bin/env bash
# Build the committed PE fixture. Prefers clang + lld-link + llvm-dlltool.
# A mingw toolchain is not required for this course.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT="$ROOT/src/assets/labs/pe_hello.exe"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

if command -v clang >/dev/null && command -v lld-link >/dev/null && command -v llvm-dlltool >/dev/null; then
    llvm-dlltool -m i386:x86-64 -d "$ROOT/labs/src/pe_hello.def" -l "$TMP/kernel32.lib"
    clang -target x86_64-pc-windows-msvc -c "$ROOT/labs/src/pe_hello.c" -o "$TMP/pe_hello.obj"
    lld-link /entry:mainCRTStartup /subsystem:console /nodefaultlib /timestamp:0 \
        /out:"$TMP/pe_hello.exe" "$TMP/pe_hello.obj" "$TMP/kernel32.lib"
    mkdir -p "$(dirname "$OUT")"
    cp "$TMP/pe_hello.exe" "$OUT"
    echo "built $OUT"
elif command -v x86_64-w64-mingw32-gcc >/dev/null; then
    x86_64-w64-mingw32-gcc -O2 -s -o "$OUT" "$ROOT/labs/src/pe_hello.c"
    echo "built $OUT (mingw)"
else
    echo "No PE toolchain (clang/lld-link/llvm-dlltool or mingw); keeping committed $OUT"
fi
