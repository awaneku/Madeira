#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Applies Madeira's Wine PE patches (build/wine-pe/patches/*.patch, in order)
# to the wine working tree before Wine PE modules are built.
# The wine submodule commit is unchanged; patches already applied are skipped.
# `apply.sh --revert` takes them out again. See build/wine-pe/patches/README.md.
set -eu
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
S="$R/wine"
shopt -s nullglob
patches=("$R"/build/wine-pe/patches/*.patch)
[ ${#patches[@]} -gt 0 ] || exit 0
if [ "${1:-}" = --revert ]; then
    for ((i = ${#patches[@]} - 1; i >= 0; i--)); do
        p="${patches[$i]}"
        if git -C "$S" apply --reverse --check "$p" 2>/dev/null; then
            git -C "$S" apply --reverse "$p"
            echo "wine-pe-patches: reverted $(basename "$p")"
        fi
    done
    exit 0
fi
for p in "${patches[@]}"; do
    if git -C "$S" apply --reverse --check "$p" 2>/dev/null; then
        echo "wine-pe-patches: $(basename "$p") already applied"
    elif git -C "$S" apply --check "$p" 2>/dev/null; then
        git -C "$S" apply "$p"
        echo "wine-pe-patches: applied $(basename "$p")"
    else
        echo "wine-pe-patches: $(basename "$p") does not apply on wine $(git -C "$S" rev-parse --short HEAD)" >&2
        exit 1
    fi
done
