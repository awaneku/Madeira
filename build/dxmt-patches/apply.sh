#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 ft7t8drgwf-wq
# Madeira Converter Exception: see LICENSE-EXCEPTION.md
#
# Applies this repository's DXMT changes (build/dxmt-patches/*.patch, in
# order) to the dxmt checkout before build/dxmt-ios/build.sh, build/wine-i386/build.sh and build/windows-runtime/build.sh build DXMT.
# The dxmt submodule and its repository are not changed: the patches only
# touch the working tree, and a patch already applied is skipped, so every
# build script can call this. `apply.sh --revert` takes them out again.
# See build/dxmt-patches/README.md.
set -eu
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
S="$R/dxmt"
# The pinned DXMT commit already holds every patch in this folder (its .madeira-patches file says so).
if [ "${1:-}" != --revert ] && [ -f "$S/.madeira-patches" ]; then echo "dxmt-patches: in the pinned commit"; exit 0; fi
shopt -s nullglob
patches=("$R"/build/dxmt-patches/*.patch)
# Nothing to do without patches (and bash 3.2 under set -u rejects "${patches[@]}" when empty).
[ ${#patches[@]} -gt 0 ] || exit 0
if [ "${1:-}" = --revert ]; then
    for ((i = ${#patches[@]} - 1; i >= 0; i--)); do
        p="${patches[$i]}"
        if git -C "$S" apply --reverse --check "$p" 2>/dev/null; then
            git -C "$S" apply --reverse "$p"
            echo "dxmt-patches: reverted $(basename "$p")"
        fi
    done
    exit 0
fi
touched=()
while IFS= read -r f; do
    [ -n "$f" ] && touched+=("$f")
done < <(git apply --numstat "${patches[@]}" | awk -F'\t' 'NF >= 3 { print $3 }' | sort -u)
if [ ${#touched[@]} -gt 0 ]; then
    if [ -z "$(git -C "$S" status --porcelain -- "${touched[@]}")" ]; then
        for p in "${patches[@]}"; do
            git -C "$S" apply "$p"
            echo "dxmt-patches: applied $(basename "$p")"
        done
        exit 0
    fi
    tmp="$(mktemp -d)"
    trap 'rm -rf "$tmp"' EXIT
    git -C "$tmp" init -q
    for f in "${touched[@]}"; do
        if git -C "$S" cat-file -e "HEAD:$f" 2>/dev/null; then
            mkdir -p "$tmp/$(dirname "$f")"
            git -C "$S" show "HEAD:$f" > "$tmp/$f"
        fi
    done
    stack_ok=1
    for p in "${patches[@]}"; do
        if ! git -C "$tmp" apply "$p" 2>/dev/null; then
            stack_ok=0
            break
        fi
    done
    if [ "$stack_ok" = 1 ]; then
        for f in "${touched[@]}"; do
            if [ -e "$tmp/$f" ] && [ -e "$S/$f" ]; then
                cmp -s "$tmp/$f" "$S/$f" || { stack_ok=0; break; }
            elif [ -e "$tmp/$f" ] || [ -e "$S/$f" ]; then
                stack_ok=0
                break
            fi
        done
    fi
    if [ "$stack_ok" = 1 ]; then
        echo "dxmt-patches: all ${#patches[@]} patches already applied"
        exit 0
    fi
fi
for p in "${patches[@]}"; do
    if git -C "$S" apply --reverse --check "$p" 2>/dev/null; then
        echo "dxmt-patches: $(basename "$p") already applied"
    elif git -C "$S" apply --check "$p" 2>/dev/null; then
        git -C "$S" apply "$p"
        echo "dxmt-patches: applied $(basename "$p")"
    else
        echo "dxmt-patches: $(basename "$p") does not apply on dxmt $(git -C "$S" rev-parse --short HEAD)" >&2
        exit 1
    fi
done
