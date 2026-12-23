#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify performance, responsiveness, and stacked-patch idempotency on fix/ci-media-jit-pool."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def check_lf_only(path: Path) -> str:
    raw = path.read_bytes()
    assert b"\r" not in raw, f"CR byte found in {path}"
    return raw.decode("utf-8")


# 1. All patch appliers must be idempotent when invoked repeatedly on a stacked patch set
#    (fixes CI run 51223180474 where fex-wow64 re-ran apply.sh after fex-arm64ec).
for label, rel, submod in (
    ("fex-patches", "build/fex-patches/apply.sh", "FEX"),
    ("dxmt-patches", "build/dxmt-patches/apply.sh", "dxmt"),
    ("wine-pe-patches", "build/wine-pe/patches/apply.sh", "wine"),
):
    script = ROOT / rel
    check_lf_only(script)
    assert "all ${#patches[@]} patches already applied" in script.read_text(encoding="utf-8"), label
    sub_dir = ROOT / submod
    assert not subprocess.check_output(["git", "-C", str(sub_dir), "status", "--short"], text=True).strip()
    try:
        subprocess.run(["bash", str(script)], check=True)
        out2 = subprocess.check_output(["bash", str(script)], text=True)
        assert "already applied" in out2, (label, out2)
    finally:
        subprocess.run(["bash", str(script), "--revert"], check=True)
    assert not subprocess.check_output(["git", "-C", str(sub_dir), "status", "--short"], text=True).strip()

subprocess.run(["bash", "-n", str(ROOT / "build/dock-patches/apply.sh")], check=True)

# 2. DXMT patches 0001..0004 (LF-only, key markers present).
dxmt_patches = [
    ROOT / "build/dxmt-patches/0001-d3d9-index-range-per-draw.patch",
    ROOT / "build/dxmt-patches/0002-ios-shared-textures-and-keyed-mutex.patch",
    ROOT / "build/dxmt-patches/0003-d3d11-getdata-bounded-wait-and-bg-spin.patch",
    ROOT / "build/dxmt-patches/0004-perf-census-dynkeep-state-cache-and-encode.patch",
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

p4_dxmt = dxmt_patches[3].read_text(encoding="utf-8")
for needle in (
    "DXMT_CENSUS_THROTTLE",
    "v.empty() ? 512",
    "dummy_cbuffer_residency_",
    "CheckResourceResidency(dummy_cbuffer_residency_",
    "cmdbuf_logs_enabled",
    "MTL_SHADER_VALIDATION",
    "#ifdef DXMT_DEBUG",
    "factor_changed",
):
    assert needle in p4_dxmt, f"dxmt patch 0004 missing {needle!r}"

# 3. FEX patches 0001..0005 (LF-only, key markers present).
fex_patches = [
    ROOT / "build/fex-patches/0001-windows-ios-smc-traps-per-16k-host-page.patch",
    ROOT / "build/fex-patches/0002-ios-fix-codebufferlist-deadlock-and-internal-inval.patch",
    ROOT / "build/fex-patches/0003-windows-ios-smc-cross-page-and-simd-fastpath.patch",
    ROOT / "build/fex-patches/0004-windows-ios-coalesce-smc-untrap-syscalls.patch",
    ROOT / "build/fex-patches/0005-perf-readfile-fastpath-l1miss-and-compile-batch.patch",
]
for p in fex_patches:
    assert p.is_file(), f"missing {p}"
    check_lf_only(p)

p4_fex = fex_patches[3].read_text(encoding="utf-8")
for needle in ("SubPages", "Prots[SubPages]", "RunEnd"):
    assert needle in p4_fex, f"fex patch 0004 missing {needle!r}"

p5_fex = fex_patches[4].read_text(encoding="utf-8")
for needle in (
    "IntersectsRWX",
    "RWXIntervals.Empty()",
    "IosL1Misses.fetch_add(256",
    "SeenHostPages[8]",
):
    assert needle in p5_fex, f"fex patch 0005 missing {needle!r}"

# 4. Apple Silicon CPU tuning flags in FEX and native runtime build scripts.
assert "-DTUNE_CPU=apple-a12" in (ROOT / "build/fex-arm64ec/build.sh").read_text(encoding="utf-8")
assert "-DTUNE_CPU=apple-a12" in (ROOT / "build/fex-wow64/build.sh").read_text(encoding="utf-8")
assert "-mcpu=apple-a12" in (ROOT / "build/ntdll-unix/build.sh").read_text(encoding="utf-8")
assert "-mcpu=apple-a12" in (ROOT / "build/wineserver/build.sh").read_text(encoding="utf-8")

# 5. Media NEON & contiguous copy fast paths.
wg_av = (ROOT / "build/ntdll-unix/wg_parser_av_ios.c").read_text(encoding="utf-8")
for needle in ("#include <arm_neon.h>", "vld2q_u8", "vst4q_u8", "memcpy( dst + l->offset[0], src->y, (size_t)l->stride[0] * ch )"):
    assert needle in wg_av, f"wg_parser_av_ios.c missing {needle!r}"

wg_unix = (ROOT / "build/ntdll-unix/winegstreamer_unixlib_ios.c").read_text(encoding="utf-8")
for needle in ("vld2q_u8", "vst2q_u8", "vst4q_u8", "vtrn1_u8", "vst4_u8"):
    assert needle in wg_unix, f"winegstreamer_unixlib_ios.c missing {needle!r}"

# 6. ntdll-unix / wineserver / audio hot-path optimizations.
sig = (ROOT / "build/ntdll-unix/signal_arm64_ios.c").read_text(encoding="utf-8")
assert "if (madeira_diag_enabled && fault_addr)" in sig
assert "if (madeira_diag_enabled)\n                        {\n                            enum { FC_SLOTS = 24 };" in sig

virt = (ROOT / "build/ntdll-unix/virtual_ios.c").read_text(encoding="utf-8")
assert "ios_anon_va_min" in virt and "ios_anon_va_max" in virt
assert "ios_jit_anon_alias_may_intersect" in virt
assert "__atomic_load_n( &madeira_diag_enabled, __ATOMIC_RELAXED )" in virt

srv = (ROOT / "build/ntdll-unix/server_ios.c").read_text(encoding="utf-8")
assert "ios_jit_anon_alias_may_intersect( dst, size )" in srv

req = (ROOT / "build/wineserver/request_ios.c").read_text(encoding="utf-8")
assert 'getenv( "MADEIRA_REQ_CENSUS" )' in req

aud = (ROOT / "build/ntdll-unix/audio_null_ios.c").read_text(encoding="utf-8")
assert 'getenv("MADEIRA_AUDIO_DIAG")' in aud
assert "s->sample_rate == dev_rate && need > 0" in aud

# 7. madeira-d3d12 warm cache & mmap pack scan.
ir = (ROOT / "madeira-d3d12/src/unix/madeira_ir_unix.mm").read_text(encoding="utf-8")
assert ir.index("int hit = mad_sc_load(key, a, out_ranges);") < ir.index("if (SM50Initialize(bc, bclen, &shader, &refl, &err) != 0)")

pack = (ROOT / "madeira-d3d12/src/unix/madeira_sc_pack.c").read_text(encoding="utf-8")
assert "#include <sys/mman.h>" in pack and "MADV_SEQUENTIAL" in pack and "munmap(" in pack

# 8. App hot-path optimizations.
mbg = (ROOT / "app/Madeira/Winios/MetalBackgroundGate.m").read_text(encoding="utf-8")
assert "_Atomic int mbg_inactive;" in mbg
assert "atomic_load_explicit(&mbg_inactive, memory_order_acquire)" in mbg
assert "atomic_store_explicit(&mbg_inactive, inactive, memory_order_release)" in mbg
assert "if (![NSThread isMainThread]) mbg_wait();" in mbg
assert "while (mbg_inactive) pthread_cond_wait(&mbg_cond, &mbg_lock);" in mbg

winios = (ROOT / "app/Madeira/Winios/Winios.m").read_text(encoding="utf-8")
assert 'getenv("MADEIRA_INPUT_LOG")' in winios
assert 'getenv("MADEIRA_SURF_LOG")' in winios
assert "[[NSData alloc] initWithBytesNoCopy:snap length:snap_len freeWhenDone:YES]" in winios

pad = (ROOT / "app/Madeira/GamepadInput.swift").read_text(encoding="utf-8")
assert "private func publishXInput(" in pad
assert "let buttons: [(GCControllerButtonInput?, UInt16)]" not in pad

hw = (ROOT / "app/Madeira/HardwareInput.swift").read_text(encoding="utf-8")
assert "private var rawButtonInputs:" in hw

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

print("PASS: stack-safe apply.sh, DXMT 0001..0004, FEX 0001..0005, apple-a12 tuning, ntdll/wineserver/audio, madeira-d3d12, and app optimizations verified.")
