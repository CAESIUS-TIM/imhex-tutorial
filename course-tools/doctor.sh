#!/usr/bin/env bash
# Report tool readiness. Core tools must exist; chapter-specific tools may be
# missing, in which case the corresponding lab is explicitly blocked.
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
missing=0
blocked=0

say() { printf '%-28s %s\n' "$1" "$2"; }

need() {
    local name=$1 hint=$2
    if command -v "$name" >/dev/null 2>&1; then
        say "$name" "OK ($(command -v "$name"))"
    else
        say "$name" "MISSING — $hint"
        missing=$((missing + 1))
    fi
}

optional() {
    local name=$1 hint=$2
    if command -v "$name" >/dev/null 2>&1; then
        say "$name" "OK ($(command -v "$name"))"
    else
        say "$name" "BLOCKED — $hint"
        blocked=$((blocked + 1))
    fi
}

echo "Core toolchain"
need imhex "install ImHex 1.38.x from https://github.com/WerWolv/ImHex/releases"
need gcc "install gcc/binutils"
need gdb "install gdb"
need readelf "install binutils"
need objdump "install binutils"
need python3 "install Python 3.11+"
need mdbook "cargo install mdbook --version 0.4.52 (0.5.x also works)"
need rustc "install Rust stable"
need cargo "install Rust stable"
need yara "install yara"

if command -v imhex >/dev/null 2>&1; then
    if imhex --pl --help >/dev/null 2>&1; then
        say "ImHex Pattern CLI" "OK"
    else
        say "ImHex Pattern CLI" "MISSING — ImHex must support --pl"
        missing=$((missing + 1))
    fi
    version=${IMHEX_VERSION:-}
    if [ -z "$version" ] && command -v pacman >/dev/null 2>&1; then
        version=$(pacman -Q imhex 2>/dev/null | awk '{print $2}')
    fi
    if [ -z "$version" ] && command -v dpkg-query >/dev/null 2>&1; then
        version=$(dpkg-query -W -f='${Version}' imhex 2>/dev/null || true)
    fi
    if [ -n "$version" ]; then
        say "ImHex version" "$version (require 1.38.x)"
    else
        say "ImHex version" "UNKNOWN — set IMHEX_VERSION if needed"
    fi
fi

echo
echo "Chapter-specific tools"
if command -v ghidraRun >/dev/null 2>&1 || { [ -n "${GHIDRA_HOME:-}" ] && [ -x "${GHIDRA_HOME}/support/analyzeHeadless" ]; }; then
    say "Ghidra" "OK (${GHIDRA_HOME:-PATH})"
else
    say "Ghidra" "BLOCKED — Ghidra 11.x is needed for weeks 3 and capstone track B"
    blocked=$((blocked + 1))
fi
if command -v frida >/dev/null 2>&1 || python3 -c 'import frida' >/dev/null 2>&1; then
    say "Frida" "OK"
else
    say "Frida" "BLOCKED — install frida-tools and the Python bindings for chapter 16"
    blocked=$((blocked + 1))
fi
optional upx "UPX is needed for chapter 23; install upx"
optional tcpdump "tcpdump is optional; check_samples.py parses the pcap without it"
optional x86_64-w64-mingw32-gcc "mingw is optional; the committed PE fixture is used by default"

echo
if [ "$missing" -eq 0 ]; then
    echo "Core toolchain OK. $blocked chapter-specific tool(s) blocked."
    exit 0
fi
echo "Missing $missing core tool(s). Fix the MISSING lines before running make check."
exit 1
