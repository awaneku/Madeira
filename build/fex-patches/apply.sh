#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 ft7t8drgwf-wq
# Madeira Converter Exception: see LICENSE-EXCEPTION.md
#
# Applies Madeira's own FEX changes (build/fex-patches/*.patch, in order) to the
# FEX checkout before build/fex-arm64ec/build.sh and build/fex-wow64/build.sh
# build it. The FEX submodule and its repository are not changed: the patches
# only touch the working tree, and a patch already applied is skipped, so both
# build scripts can call this. `apply.sh --revert` takes them out again.
# `apply.sh --check` changes nothing: it lists, for every patch, whether it is
# applied, and exits 1 when any is not (build/fex-patches/check-fex-patches-applied.sh uses it).
# These patches are Madeira's, not FEX-Emu's: see build/fex-patches/README.md.
#
# Loud by design (R-F5): "already applied" is only ever printed for a patch whose
# reverse really applies (git apply --reverse --check), and a patch that neither
# reverse-checks nor applies stops the script with exit 1 and git's own reason.
# After a normal run every patch is checked once more, from the top down.
set -eu
set -o pipefail
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
S="$R/FEX"
shopt -s nullglob
patches=("$R"/build/fex-patches/*.patch)
# Nothing to do without patches (and bash 3.2 under set -u rejects "${patches[@]}" when empty).
[ ${#patches[@]} -gt 0 ] || exit 0
mode=apply
case "${1:-}" in
    "") ;;
    --revert) mode=revert ;;
    --check) mode=check ;;
    *) echo "usage: apply.sh [--revert | --check]" >&2; exit 2 ;;
esac
# The pinned FEX commit already holds every patch in this folder (its .madeira-patches file says so),
# except changes to rpmalloc: that is a submodule of FEX, so they are applied here.
if [ "$mode" = apply ] && [ -f "$F/.madeira-patches" ]; then
    for p in "${patches[@]}"; do
        grep -q '^+++ b/External/rpmalloc/' "$p" || continue
        part=(-p3 --include='rpmalloc/*' "$p")
        if git -C "$F/External/rpmalloc" apply --reverse --check "${part[@]}" 2>/dev/null; then
            echo "fex-patches: rpmalloc part of $(basename "$p") already applied"
        else
            git -C "$F/External/rpmalloc" apply "${part[@]}"
            echo "fex-patches: applied the rpmalloc part of $(basename "$p")"
        fi
    done
    echo "fex-patches: in the pinned commit"
    exit 0
fi
fexhash() { git -C "$F" rev-parse --short HEAD 2>/dev/null || echo unknown; }
fail() { echo "fex-patches: $1 (FEX $(fexhash))" >&2; exit 1; }
if [ "$mode" = revert ]; then
    for ((i = ${#patches[@]} - 1; i >= 0; i--)); do
        p="${patches[$i]}"
        if git -C "$S" apply --reverse --check "$p" 2>/dev/null; then
            git -C "$S" apply --reverse "$p"
            echo "fex-patches: reverted $(basename "$p")"
        else
            echo "fex-patches: $(basename "$p") is not applied, nothing to revert"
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
            echo "fex-patches: applied $(basename "$p")"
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
        echo "fex-patches: all ${#patches[@]} patches already applied"
        exit 0
    fi
fi
for p in "${patches[@]}"; do
    if git -C "$S" apply --reverse --check "$p" 2>/dev/null; then
        echo "fex-patches: $(basename "$p") already applied"
    elif git -C "$S" apply --check "$p" 2>/dev/null; then
        git -C "$S" apply "$p"
        echo "fex-patches: applied $(basename "$p")"
    else
        echo "fex-patches: $(basename "$p") does not apply on FEX $(git -C "$S" rev-parse --short HEAD)" >&2
        exit 1
    fi
done
