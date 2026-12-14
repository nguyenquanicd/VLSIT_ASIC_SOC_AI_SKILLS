#!/bin/sh
# Function: Select and run a declared Python or Rust backend on Linux or macOS.
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# Usage: sh vlsit_run.sh [--backend auto|python|rust] [--python SCRIPT.py] [--rust TOOL] -- ARGS
# Exit: backend exit code; 2 invalid launcher arguments; 3 requested backend unavailable.

backend=auto
python_script=
rust_tool=
while [ "$#" -gt 0 ] && [ "$1" != -- ]; do
    if [ "$1" = --help ]; then
        printf '%s\n' 'Usage: sh vlsit_run.sh [--backend auto|python|rust] [--python SCRIPT.py] [--rust TOOL] -- ARGS'
        exit 0
    fi
    if [ "$#" -lt 2 ] || [ "$2" = -- ]; then
        printf 'error: missing value for %s\n' "$1" >&2
        exit 2
    fi
    case "$1" in
        --backend) backend=$2 ;;
        --python) python_script=$2 ;;
        --rust) rust_tool=$2 ;;
        *) printf 'error: unknown launcher option %s\n' "$1" >&2; exit 2 ;;
    esac
    shift 2
done

valid_tool() {
    case "$1" in
        vlsit_) return 1 ;;
        vlsit_*) case "$1" in *[!abcdefghijklmnopqrstuvwxyz0123456789_]*) return 1 ;; esac ;;
        *) return 1 ;;
    esac
}

valid_python() {
    case "$1" in
        *.py) valid_tool "${1%.py}" ;;
        *) return 1 ;;
    esac
}

usage_error() {
    printf '%s\n' 'error: expected declared backend names followed by --; see --help' >&2
    exit 2
}

case "$backend" in auto|python|rust) ;; *) usage_error ;; esac
[ "$#" -gt 0 ] && [ -n "$python_script$rust_tool" ] || usage_error
[ -z "$python_script" ] || valid_python "$python_script" || usage_error
[ -z "$rust_tool" ] || valid_tool "$rust_tool" || usage_error
shift

case "$0" in */*) base=${0%/*} ;; *) base=. ;; esac
base=$(CDPATH= cd -- "$base" && pwd) || exit 3
if [ "$backend" != rust ] && [ -n "$python_script" ] && [ -f "$base/$python_script" ]; then
    if python=$(sh "$base/vlsit_find_python.sh" 2>/dev/null); then
        printf 'backend: python (%s)\n' "$python" >&2
        exec "$python" "$base/$python_script" "$@"
    fi
fi

if [ "$backend" != python ] && [ -n "$rust_tool" ]; then
    platform=
    arch=
    case "$(uname -s)" in Linux) platform=linux ;; Darwin) platform=macos ;; esac
    case "$(uname -m)" in x86_64|amd64) arch=x86_64 ;; aarch64|arm64) arch=aarch64 ;; esac
    if [ -n "$platform" ] && [ -n "$arch" ]; then
        binary=${VLSIT_BIN_DIR:-$base/bin}/$platform-$arch/$rust_tool
        if [ -f "$binary" ] && [ -x "$binary" ]; then
            printf 'backend: rust (%s)\n' "$binary" >&2
            exec "$binary" "$@"
        fi
        printf 'Rust backend expected at %s\n' "$binary" >&2
    fi
fi
printf "error: requested backend '%s' is unavailable; use Python 3.8+ or provide the declared native binary for this platform\n" "$backend" >&2
exit 3
