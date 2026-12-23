#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify performance & responsiveness optimizations on fix/ci-media-jit-pool."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def check_lf_only(path: Path) -> str:
    raw = path.read_bytes()
    assert b"\r" not in raw, f"CR byte found in {path}"
    return raw.decode("utf-8")


# 1. DXMT patch 0003: monotonic event cache + D3D11 GetData progressive backoff.
dxmt_patches = [
    ROOT / "build/dxmt-patches/0001-d3d9-index-range-per-draw.patch",
    ROOT / "build/dxmt-patches/0002-ios-shared-textures-and-keyed-mutex.patch",
    ROOT / "build/dxmt-patches/0003-d3d11-getdata-bounded-wait-and-bg-spin.patch",
]
for p in dxmt_patches:
    assert p.is_file(), f"missing {p}"
    check_lf_only(p)

p3_dxmt = dxmt_patches[2].read_text(encoding="utf-8")
for needle in (
    "cached_signaled_event_seq_",
    "CachedSignaledEventSeqId",
    "TargetEventSeqId",
    "DXMT_D3D11_GETDATA_BACKOFF",
    "GetDataBackoffState",
    "dxmt::this_thread::yield()",
):
    assert needle in p3_dxmt, f"dxmt patch 0003 missing {needle!r}"

dxmt_dir = ROOT / "dxmt"
assert not subprocess.check_output(["git", "-C", str(dxmt_dir), "status", "--short"], text=True).strip()
applied_dxmt = []
try:
    for p in dxmt_patches:
        subprocess.run(["git", "-C", str(dxmt_dir), "apply", "--check", str(p)], check=True)
        subprocess.run(["git", "-C", str(dxmt_dir), "apply", str(p)], check=True)
        applied_dxmt.append(p)
    imm_cpp = (dxmt_dir / "src/d3d11/d3d11_context_imm.cpp").read_text(encoding="utf-8")
    assert "CachedSignaledEventSeqId(ev->TargetEventSeqId())" in imm_cpp
    assert "DXMT_D3D11_GETDATA_BACKOFF" in imm_cpp
finally:
    for p in reversed(applied_dxmt):
        subprocess.run(["git", "-C", str(dxmt_dir), "apply", "--reverse", str(p)], check=True)
assert not subprocess.check_output(["git", "-C", str(dxmt_dir), "status", "--short"], text=True).strip()

# 2. FEX patch 0004: coalesced UntrapHostPage lock & syscall.
fex_patches = [
    ROOT / "build/fex-patches/0001-windows-ios-smc-traps-per-16k-host-page.patch",
    ROOT / "build/fex-patches/0002-ios-fix-codebufferlist-deadlock-and-internal-inval.patch",
    ROOT / "build/fex-patches/0003-windows-ios-smc-cross-page-and-simd-fastpath.patch",
    ROOT / "build/fex-patches/0004-windows-ios-coalesce-smc-untrap-syscalls.patch",
]
for p in fex_patches:
    assert p.is_file(), f"missing {p}"
    check_lf_only(p)

p4_fex = fex_patches[3].read_text(encoding="utf-8")
for needle in ("SubPages", "Prots[SubPages]", "RunEnd"):
    assert needle in p4_fex, f"fex patch 0004 missing {needle!r}"

fex_dir = ROOT / "FEX"
assert not subprocess.check_output(["git", "-C", str(fex_dir), "status", "--short"], text=True).strip()
applied_fex = []
try:
    for p in fex_patches:
        subprocess.run(["git", "-C", str(fex_dir), "apply", "--check", str(p)], check=True)
        subprocess.run(["git", "-C", str(fex_dir), "apply", str(p)], check=True)
        applied_fex.append(p)
    inv_cpp = (fex_dir / "Source/Windows/Common/InvalidationTracker.cpp").read_text(encoding="utf-8")
    assert "ULONG Prots[SubPages]" in inv_cpp and "SIZE_T TmpSize = (RunEnd - j) * FEXCore::Utils::FEX_PAGE_SIZE;" in inv_cpp
finally:
    for p in reversed(applied_fex):
        subprocess.run(["git", "-C", str(fex_dir), "apply", "--reverse", str(p)], check=True)
assert not subprocess.check_output(["git", "-C", str(fex_dir), "status", "--short"], text=True).strip()

# 3. Media NEON & contiguous copy fast paths.
wg_av = (ROOT / "build/ntdll-unix/wg_parser_av_ios.c").read_text(encoding="utf-8")
for needle in ("#include <arm_neon.h>", "vld2q_u8", "vst4q_u8", "memcpy( dst + l->offset[0], src->y, (size_t)l->stride[0] * ch )"):
    assert needle in wg_av, f"wg_parser_av_ios.c missing {needle!r}"

wg_unix = (ROOT / "build/ntdll-unix/winegstreamer_unixlib_ios.c").read_text(encoding="utf-8")
for needle in ("vld2q_u8", "vst2q_u8", "vst4q_u8", "vtrn1_u8", "vst4_u8"):
    assert needle in wg_unix, f"winegstreamer_unixlib_ios.c missing {needle!r}"

# 4. App hot-path optimizations.
mbg = (ROOT / "app/Madeira/Winios/MetalBackgroundGate.m").read_text(encoding="utf-8")
assert "_Atomic int mbg_inactive;" in mbg
assert "atomic_load_explicit(&mbg_inactive, memory_order_acquire)" in mbg
assert "atomic_store_explicit(&mbg_inactive, inactive, memory_order_release)" in mbg
assert "if (![NSThread isMainThread]) mbg_wait();" in mbg
assert "while (mbg_inactive) pthread_cond_wait(&mbg_cond, &mbg_lock);" in mbg

log_tail = (ROOT / "app/Madeira/LogTail.swift").read_text(encoding="utf-8")
assert "private var readBuf = [UInt8](repeating: 0, count: 64 * 1024)" in log_tail
assert "var cursor = lineBuffer.startIndex" in log_tail
assert "String(bytes: slice, encoding: .utf8)" in log_tail

log_store = (ROOT / "app/Madeira/LogStore.swift").read_text(encoding="utf-8")
assert "private let fileLock = NSLock()" in log_store
assert "private var stderrMatchesFile = false" in log_store
assert "entries = updated" in log_store

lib = (ROOT / "app/Madeira/Library.swift").read_text(encoding="utf-8")
assert "var orangeSpikes = Path(), redSpikes = Path()" in lib
assert 'model.overlayFields.contains("RAM")' in lib
assert "now.reserveCapacity(Int(count))" in lib
assert 'UIDevice.current.isBatteryMonitoringEnabled = model.overlayFields.contains("Battery")' in lib

print("PASS: DXMT 0003, FEX 0004, media NEON/copy, and app hot-path optimizations verified.")
