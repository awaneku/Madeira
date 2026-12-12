#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify FEX deadlock + cross-page SMC + SIMD fast-path patches (0001..0003)."""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FEX_PATCHES = ROOT / "build" / "fex-patches"
P1 = FEX_PATCHES / "0001-windows-ios-smc-traps-per-16k-host-page.patch"
P2 = FEX_PATCHES / "0002-ios-fix-codebufferlist-deadlock-and-internal-inval.patch"
P3 = FEX_PATCHES / "0003-windows-ios-smc-cross-page-and-simd-fastpath.patch"
APPLY_SH = FEX_PATCHES / "apply.sh"
README = FEX_PATCHES / "README.md"

for p in (P1, P2, P3, APPLY_SH, README):
    assert p.is_file(), f"missing {p}"

# Verify LF endings in git index (or on disk when untracked).
for p in (P1, P2, P3, APPLY_SH):
    rel = p.relative_to(ROOT).as_posix()
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel], capture_output=True)
    if tracked.returncode == 0:
        raw = subprocess.check_output(["git", "-C", str(ROOT), "show", f":{rel}"])
    else:
        raw = p.read_bytes()
    assert b"\r" not in raw, f"CR byte found in {rel}"

# Verify build scripts and CI inputs wire build/fex-patches.
for script_rel in ("build/fex-arm64ec/build.sh", "build/fex-wow64/build.sh"):
    assert "build/fex-patches/apply.sh" in (ROOT / script_rel).read_text(encoding="utf-8"), script_rel
rc_text = (ROOT / "tools" / "build" / "runtime-components.json").read_text(encoding="utf-8")
assert '"build/fex-patches/**"' in rc_text

# Verify SIMD store bitmask logic against real logged opcodes, loads, and atomics.
p3_text = P3.read_text(encoding="utf-8")
m_uimm = re.search(r'\(Instr & (0x[0-9A-Fa-f\']+)u?\) == (0x[0-9A-Fa-f\']+)u?', p3_text)
assert m_uimm, "missing SIMD masks in patch 0003"
masks = re.findall(r'\(Instr & (0x[0-9A-Fa-f\']+)u?\) == (0x[0-9A-Fa-f\']+)u?', p3_text)
assert len(masks) >= 3, f"expected >= 3 SIMD masks, found {masks}"
parsed_masks = [(int(a.replace("'", ""), 16), int(b.replace("'", ""), 16)) for a, b in masks]

def matches_simd_store(insn: int) -> bool:
    return any((insn & mask) == val for mask, val in parsed_masks)

for insn in (0x3d800001, 0x3d800402, 0x3c9d00c1, 0x3c9800c1, 0xac814570, 0xad000400):
    assert matches_simd_store(insn), f"expected SIMD store fast-path match for 0x{insn:08x}"
for insn in (0x3dc00001, 0x3cdd00c1, 0xad400400, 0xac400400, 0x889ffc20, 0x089ffc26, 0xd9000020, 0xc8e0fc41, 0x48e0fc82):
    assert not matches_simd_store(insn), f"false positive SIMD store match for 0x{insn:08x}"

# Apply 0001 -> 0002 -> 0003 cleanly, inspect patched FEX sources, then revert cleanly.
fex = ROOT / "FEX"
status_before = subprocess.check_output(["git", "-C", str(fex), "status", "--short"], text=True)
assert not status_before.strip(), f"FEX submodule dirty before check: {status_before}"

applied = []
try:
    for patch in (P1, P2, P3):
        subprocess.run(["git", "-C", str(fex), "apply", "--check", str(patch)], check=True)
        subprocess.run(["git", "-C", str(fex), "apply", str(patch)], check=True)
        applied.append(patch)

    ctx_h = (fex / "FEXCore/Source/Interface/Context/Context.h").read_text(encoding="utf-8")
    assert "#include <FEXCore/fextl/list.h>" in ctx_h
    assert "fextl::list<std::weak_ptr<CPU::CodeBuffer>> CodeBufferList;" in ctx_h
    assert "fextl::vector<std::weak_ptr<CPU::CodeBuffer>> CodeBufferList;" not in ctx_h

    core_cpp = (fex / "FEXCore/Source/Interface/Core/Core.cpp").read_text(encoding="utf-8")
    assert "CodeBufferList.splice(CodeBufferList.end(), Node);" in core_cpp
    assert "Expired.splice(Expired.end(), CodeBufferList, dead);" in core_cpp

    cpubackend = (fex / "FEXCore/Source/Interface/Core/CPUBackend.cpp").read_text(encoding="utf-8")
    assert "OldLatest = std::move(Latest);" in cpubackend

    mod_cpp = (fex / "Source/Windows/ARM64EC/Module.cpp").read_text(encoding="utf-8")
    assert "ios_fex_jit_pool_rx = static_cast<uintptr_t>(rx);" in mod_cpp
    assert "ios_fex_jit_pool_end = static_cast<uintptr_t>(rx + pool_size);" in mod_cpp
    assert 'getenv("WINE_IOS_JIT_SIZE")' in mod_cpp
    assert "0x3D00'0000u" in mod_cpp and "0x3C00'0000u" in mod_cpp and "0x2C00'0000u" in mod_cpp

    inv_cpp = (fex / "Source/Windows/Common/InvalidationTracker.cpp").read_text(encoding="utf-8")
    assert "IsFexInternalRange(" in inv_cpp
    assert "ContainedIn(ios_fex_band_base, ios_fex_band_end)" in inv_cpp
    assert "ContainedIn(ios_fex_jit_pool_rx, ios_fex_jit_pool_end)" in inv_cpp
    assert "MADEIRA_MAX_STORE_SPAN" in inv_cpp
    assert "Next4K" in inv_cpp and "UntrapHostPage" in inv_cpp
finally:
    for patch in reversed(applied):
        rev = subprocess.run(["git", "-C", str(fex), "apply", "--reverse", str(patch)], capture_output=True)
        if rev.returncode != 0:
            subprocess.run(["git", "-C", str(fex), "checkout", "--", "."], check=True)
            break

status_after = subprocess.check_output(["git", "-C", str(fex), "status", "--short"], text=True)
assert not status_after.strip(), f"FEX submodule dirty after check: {status_after}"

print("PASS: FEX freeze patches (0001..0003) verified and cleanly reverted.")
