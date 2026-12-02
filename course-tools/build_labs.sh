#!/usr/bin/env bash
# Build every C lab target. No network, no package installation.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
SRC="$ROOT/labs/src"
OUT="$ROOT/labs/build"
CC=${CC:-gcc}
mkdir -p "$OUT"

common=(-fno-pie -no-pie -Wall -Wextra)

"$CC" "${common[@]}" -O0 -g -o "$OUT/hello_O0" "$SRC/hello.c"
"$CC" "${common[@]}" -O2 -s -o "$OUT/hello_stripped" "$SRC/hello.c"
"$CC" "${common[@]}" -O0 -g -o "$OUT/cdb_tool" "$SRC/cdb_tool.c"
"$CC" "${common[@]}" -O0 -o "$OUT/crackme1" "$SRC/crackme1.c"
"$CC" "${common[@]}" -O0 -o "$OUT/crackme2" "$SRC/crackme2.c"
"$CC" "${common[@]}" -O0 -o "$OUT/crackme3_antidebug" "$SRC/crackme3_antidebug.c"
"$CC" "${common[@]}" -O0 -rdynamic -o "$OUT/frida_target" "$SRC/frida_target.c"
"$CC" "${common[@]}" -O0 -o "$OUT/malware_like" "$SRC/malware_like.c"
"$CC" "${common[@]}" -O2 -s -o "$OUT/crackme_capstone" "$SRC/crackme_capstone.c"

if command -v upx >/dev/null 2>&1; then
    cp "$OUT/hello_stripped" "$OUT/hello_upx"
    upx -9 -q "$OUT/hello_upx" >/dev/null
    echo "built $OUT/hello_upx (UPX)"
else
    echo "skip UPX: 'upx' is not installed; chapter 23's packing lab is blocked until it is"
fi

if [ ! -f "$ROOT/src/assets/labs/pe_hello.exe" ]; then
    bash "$ROOT/course-tools/build_pe.sh"
fi

file "$OUT/hello_O0" | grep -q 'ELF 64-bit' || { echo "hello_O0 is not ELF 64-bit" >&2; exit 1; }
for f in "$OUT"/*; do printf '%s\t%s bytes\n' "${f#$ROOT/}" "$(stat -c%s "$f")"; done
