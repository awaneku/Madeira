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
F="$R/FEX"
shopt -s nullglob
all_patches=("$R"/build/fex-patches/*.patch)
# Nothing to do without patches (and bash 3.2 under set -u rejects "${patches[@]}" when empty).
[ ${#all_patches[@]} -gt 0 ] || exit 0
mode=apply
case "${1:-}" in
    "") ;;
    --revert) mode=revert ;;
    --check) mode=check ;;
    *) echo "usage: apply.sh [--revert | --check]" >&2; exit 2 ;;
esac
fexhash() { git -C "$F" rev-parse --short HEAD 2>/dev/null || echo unknown; }
fail() { echo "fex-patches: $1 (FEX $(fexhash))" >&2; exit 1; }

# The pinned FEX commit already holds 0001..0121 (its .madeira-patches file says so),
# except changes to rpmalloc (a submodule of FEX). Overlay patches sorted strictly
# after 0121 are applied/checked/reverted on top of the pinned commit; 0001..0121 are
# never reverted when .madeira-patches is present.
if [ -f "$F/.madeira-patches" ]; then
    patches=()
    for p in "${all_patches[@]}"; do
        base="$(basename "$p")"
        if [[ "$base" > "0121-zzzz" ]]; then
            patches+=("$p")
        fi
    done
    if [ "$mode" = apply ]; then
        for p in "${all_patches[@]}"; do
            grep -q '^+++ b/External/rpmalloc/' "$p" || continue
            [ -d "$F/External/rpmalloc" ] || continue
            part=(-p3 --include='rpmalloc/*' "$p")
            if git -C "$F/External/rpmalloc" apply --reverse --check "${part[@]}" 2>/dev/null; then
                echo "fex-patches: rpmalloc part of $(basename "$p") already applied"
            elif git -C "$F/External/rpmalloc" apply --check "${part[@]}" 2>/dev/null; then
                git -C "$F/External/rpmalloc" apply "${part[@]}"
                echo "fex-patches: applied the rpmalloc part of $(basename "$p")"
            else
                echo "fex-patches: rpmalloc part of $(basename "$p") does not apply" >&2
                exit 1
            fi
        done
    elif [ "$mode" = revert ]; then
        for ((i = ${#all_patches[@]} - 1; i >= 0; i--)); do
            p="${all_patches[$i]}"
            grep -q '^+++ b/External/rpmalloc/' "$p" || continue
            [ -d "$F/External/rpmalloc" ] || continue
            part=(-p3 --include='rpmalloc/*' "$p")
            if git -C "$F/External/rpmalloc" apply --reverse --check "${part[@]}" 2>/dev/null; then
                git -C "$F/External/rpmalloc" apply --reverse "${part[@]}"
                echo "fex-patches: reverted the rpmalloc part of $(basename "$p")"
            fi
        done
    fi
    if [ ${#patches[@]} -eq 0 ]; then
        if [ "$mode" = apply ]; then echo "fex-patches: in the pinned commit"; fi
        exit 0
    fi
else
    patches=("${all_patches[@]}")
fi

if [ "$mode" = revert ]; then
    for ((i = ${#patches[@]} - 1; i >= 0; i--)); do
        p="${patches[$i]}"
        if git -C "$F" apply --reverse --check "$p" 2>/dev/null; then
            git -C "$F" apply --reverse "$p"
            echo "fex-patches: reverted $(basename "$p")"
        fi
    done
    exit 0
fi

# Patches stack on the same files (0003 changes lines 0002 added, 0004 changes lines 0001
# added, ...), so test from the top down in a scratch copy of the touched files.
scratch=""
trap '[ -z "$scratch" ] || rm -rf "$scratch"' EXIT
make_scratch() {
    [ -z "$scratch" ] || rm -rf "$scratch"
    scratch="$(mktemp -d)"
    git -C "$scratch" init -q
    local p f
    for p in "${patches[@]}"; do
        git -C "$scratch" apply --numstat "$p" | cut -f3- || fail "$(basename "$p") is not a readable patch"
    done | sort -u > "$scratch/.files"
    while IFS= read -r f; do
        if [ -f "$F/$f" ]; then mkdir -p "$scratch/$(dirname "$f")"; cp "$F/$f" "$scratch/$f"; fi
    done < "$scratch/.files"
}
make_scratch
applied=()
already=0
for ((i = ${#patches[@]} - 1; i >= 0; i--)); do
    applied[$i]=0
    if git -C "$scratch" apply --reverse --check "${patches[$i]}" 2>/dev/null; then
        git -C "$scratch" apply --reverse "${patches[$i]}"
        applied[$i]=1
        already=$((already + 1))
    fi
done
if [ "$mode" = check ]; then
    bad=0
    for ((i = 0; i < ${#patches[@]}; i++)); do
        p="${patches[$i]}"
        if [ "${applied[$i]}" = 1 ]; then echo "fex-patches: $(basename "$p") already applied"
        else echo "fex-patches: $(basename "$p") NOT APPLIED"; bad=$((bad + 1)); fi
    done
    [ $bad = 0 ] || { echo "fex-patches: $bad of ${#patches[@]} patches are not applied (FEX $(fexhash))" >&2; exit 1; }
    exit 0
fi
if [ "$already" -eq "${#patches[@]}" ]; then
    echo "fex-patches: all ${#patches[@]} patches already applied"
    exit 0
fi
for ((i = 0; i < ${#patches[@]}; i++)); do
    p="${patches[$i]}"
    if [ "${applied[$i]}" = 1 ]; then
        echo "fex-patches: $(basename "$p") already applied"
    elif why=$(git -C "$F" apply --check "$p" 2>&1); then
        git -C "$F" apply "$p"
        echo "fex-patches: applied $(basename "$p")"
    else
        echo "$why" | head -5 | sed 's/^/    /' >&2
        fail "$(basename "$p") is not applied and does not apply"
    fi
done
# Verify the result: every patch must reverse-apply, from the top down, on a fresh copy of the tree as it is now.
make_scratch
for ((i = ${#patches[@]} - 1; i >= 0; i--)); do
    git -C "$scratch" apply --reverse --check "${patches[$i]}" 2>/dev/null || fail "after applying, $(basename "${patches[$i]}") does not reverse-apply: the tree is not the sum of the patches"
    git -C "$scratch" apply --reverse "${patches[$i]}"
done
echo "fex-patches: all ${#patches[@]} patches verified"
