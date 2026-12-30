#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify FEX deadlock + cross-page SMC + SIMD fast-path (baked in FEX pin) and overlay 0125."""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FEX_PATCHES = ROOT / "build" / "fex-patches"
P_OVERLAY = FEX_PATCHES / "0125-ios-perf-untrap-coalesce-readfile-and-l1miss.patch"
APPLY_SH = FEX_PATCHES / "apply.sh"
README = FEX_PATCHES / "README.md"

for p in (P_OVERLAY, APPLY_SH, README):
    assert p.is_file(), f"missing {p}"
    rel = p.relative_to(ROOT).as_posix()
    raw = p.read_bytes()
    assert b"\r" not in raw, f"CR byte found in {rel}"

# Verify build scripts and CI inputs wire build/fex-patches.
for script_rel in ("build/fex-arm64ec/build.sh", "build/fex-wow64/build.sh"):
    assert "build/fex-patches/apply.sh" in (ROOT / script_rel).read_text(encoding="utf-8"), script_rel
rc_text = (ROOT / "tools" / "build" / "runtime-components.json").read_text(encoding="utf-8")
assert '"build/fex-patches/**"' in rc_text

fex = ROOT / "FEX"
assert (fex / ".madeira-patches").is_file(), "expected FEX/.madeira-patches in pinned submodule"
assert not subprocess.check_output(["git", "-C", str(fex), "status", "--short"], text=True).strip()

# Verify upstream FEX pin already carries CodeBufferList list/splice, IsFexInternalRange, cross-page SMC, and SIMD fast path.
ctx_h = (fex / "FEXCore/Source/Interface/Context/Context.h").read_text(encoding="utf-8")
assert "fextl::list<std::weak_ptr<CPU::CodeBuffer>> CodeBufferList;" in ctx_h
core_cpp = (fex / "FEXCore/Source/Interface/Core/Core.cpp").read_text(encoding="utf-8")
assert "CodeBufferList.splice(CodeBufferList.end(), Node);" in core_cpp
assert "Expired.splice(Expired.end(), CodeBufferList, dead);" in core_cpp
inv_cpp = (fex / "Source/Windows/Common/InvalidationTracker.cpp").read_text(encoding="utf-8")
assert "IsFexInternalRange(" in inv_cpp
assert "MADEIRA_MAX_STORE_SPAN" in inv_cpp
assert "UntrapHostPage" in inv_cpp
mod_cpp = (fex / "Source/Windows/ARM64EC/Module.cpp").read_text(encoding="utf-8")
assert "IosSmcStoreFastPath(" in mod_cpp

# Apply overlay via apply.sh (idempotent double-apply + --check + clean revert).
try:
    subprocess.run(["bash", str(APPLY_SH)], check=True)
    subprocess.run(["bash", str(APPLY_SH)], check=True)
    subprocess.run(["bash", str(APPLY_SH), "--check"], check=True)
    inv_patched = (fex / "Source/Windows/Common/InvalidationTracker.cpp").read_text(encoding="utf-8")
    assert "SubPages" in inv_patched and "IntersectsRWX(" in inv_patched
finally:
    subprocess.run(["bash", str(APPLY_SH), "--revert"], check=True)

assert not subprocess.check_output(["git", "-C", str(fex), "status", "--short"], text=True).strip()
print("PASS: FEX pinned freeze fixes + overlay 0125 verified and cleanly reverted.")
