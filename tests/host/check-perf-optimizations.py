#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify performance, responsiveness, and stacked-patch idempotency on reconciled main."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def check_lf_only(path: Path) -> str:
    raw = path.read_bytes()
    assert b"\r" not in raw, f"CR byte found in {path}"
    return raw.decode("utf-8")


# 1. All patch appliers must be idempotent when invoked repeatedly and cleanly revert overlay patches.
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

# 2. DXMT overlays 0115 & 0116 (LF-only, key markers present).
p115_dxmt = check_lf_only(ROOT / "build/dxmt-patches/0115-ios-local-keyed-mutex-and-encode-fastpaths.patch")
for needle in (
    "KeyedMutex::createLocal",
    "cached_signaled_event_seq_",
    "CachedSignaledEventSeqId",
    "dummy_cbuffer_residency_",
    "CheckResourceResidency(dummy_cbuffer_residency_",
    "cmdbuf_logs_enabled",
    "MTL_SHADER_VALIDATION",
    "#ifdef DXMT_DEBUG",
):
    assert needle in p115_dxmt, f"dxmt patch 0115 missing {needle!r}"

p116_dxmt = check_lf_only(ROOT / "build/dxmt-patches/0116-ios-task-scheduler-qos-and-cap.patch")
for needle in ("DXMT_TASK_THREADS", "DXMT_TASKS_TIME_CRITICAL", "THREAD_PRIORITY_BELOW_NORMAL"):
    assert needle in p116_dxmt, f"dxmt patch 0116 missing {needle!r}"

# 3. FEX overlays 0125 & 0126 (LF-only, key markers present).
p125_fex = check_lf_only(ROOT / "build/fex-patches/0125-ios-perf-untrap-coalesce-readfile-and-l1miss.patch")
for needle in (
    "SubPages",
    "Prots[SubPages]",
    "RunEnd",
    "IntersectsRWX",
    "RWXIntervals.Empty()",
    "IosL1Misses.fetch_add(256",
    "SeenHostPages[8]",
):
    assert needle in p125_fex, f"fex patch 0125 missing {needle!r}"

p126_fex = check_lf_only(ROOT / "build/fex-patches/0126-ios-sweep-gate-qos.patch")
for needle in ("NtQueryInformationThread", "NtSetInformationThread", "Boosted"):
    assert needle in p126_fex, f"fex patch 0126 missing {needle!r}"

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

wg_avc = (ROOT / "build/ntdll-unix/wg_transform_avc_ios.c").read_text(encoding="utf-8")
for needle in ("#include <arm_neon.h>", "memchr( data + end, 0, size - end )", "vld2q_u8", "vzip1q_u8", "vzip2q_u8"):
    assert needle in wg_avc, f"wg_transform_avc_ios.c missing {needle!r}"

# 6. ntdll-unix / wineserver / audio hot-path optimizations.
sig = (ROOT / "build/ntdll-unix/signal_arm64_ios.c").read_text(encoding="utf-8")
assert "if (madeira_diag_enabled && fault_addr)" in sig
assert "if (madeira_diag_enabled)\n                        {\n                            enum { FC_SLOTS = 24 };" in sig
assert "ios_stale_va_sem" in sig and "semaphore_wait( ios_stale_va_sem )" in sig

virt = (ROOT / "build/ntdll-unix/virtual_ios.c").read_text(encoding="utf-8")
assert "ios_anon_va_min" in virt and "ios_anon_va_max" in virt
assert "ios_jit_anon_alias_may_intersect" in virt
assert "__atomic_load_n( &madeira_diag_enabled, __ATOMIC_RELAXED )" in virt
assert 'getenv( "MADEIRA_HEAP_CHECK" )' in virt
assert "ios_swap_file_mappings_active" in virt

srv = (ROOT / "build/ntdll-unix/server_ios.c").read_text(encoding="utf-8")
assert "ios_jit_anon_alias_may_intersect( dst, size )" in srv
assert "ios_swap_file_mappings_active" in srv

fd_ios = (ROOT / "build/wineserver/fd_ios.c").read_text(encoding="utf-8")
assert 'ios_doorbell ? 50 : 10' in fd_ios
assert 'ios_srv_switch( "MADEIRA_IO_CENSUS"' in fd_ios

req = (ROOT / "build/wineserver/request_ios.c").read_text(encoding="utf-8")
assert 'getenv( "MADEIRA_REQ_CENSUS" )' in req

aud = (ROOT / "build/ntdll-unix/audio_null_ios.c").read_text(encoding="utf-8")
assert 'getenv("MADEIRA_AUDIO_DIAG")' in aud
assert "s->sample_rate == dev_rate && need > 0" in aud
assert "nan_guard" in aud and "s->sample_bits == 32" in aud
assert "static _Atomic int qpc_on = -1;" in aud

# 7. madeira-d3d12 warm cache, mmap pack scan, TTAS spinlocks, subjob freelist/batching, shader scratch pool, and unfair lock.
d3d = (ROOT / "madeira-d3d12/src/pe/madeira_d3d12.c").read_text(encoding="utf-8")
assert "mad_subjob_alloc(" in d3d and "mad_subjob_free(" in d3d
assert "g_sc_scratch[MAD_SC_SCRATCH_SLOTS]" in d3d and "++batch < 16" in d3d
assert "g_cbmeta_lock || InterlockedCompareExchange(&g_cbmeta_lock, 1, 0)" in d3d
assert "g_perf_lock || InterlockedCompareExchange(&g_perf_lock, 1, 0)" in d3d
ir = (ROOT / "madeira-d3d12/src/unix/madeira_ir_unix.mm").read_text(encoding="utf-8")
assert ir.index("int hit = mad_sc_load(key, a, out_ranges);") < ir.index("if (SM50Initialize(bc, bclen, &shader, &refl, &err) != 0)")
assert "mad_air_cb_bind(" in ir and "mad_air_arg_bind(" in ir and '"ps-pair-types"' in ir
assert "os_unfair_lock g_dxc_slot_lock = OS_UNFAIR_LOCK_INIT;" in ir

llvm_sh = (ROOT / "tools/build/build-llvm-ios.sh").read_text(encoding="utf-8")
assert "LLVM_LIBS=(" in llvm_sh and "LLVM_PARALLEL_COMPILE_JOBS" in llvm_sh and 'rm -rf "$HOST"' in llvm_sh

pack = (ROOT / "madeira-d3d12/src/unix/madeira_sc_pack.c").read_text(encoding="utf-8")
assert "#include <sys/mman.h>" in pack and "MADV_SEQUENTIAL" in pack and "munmap(" in pack

# 8. App hot-path optimizations.
mbg = (ROOT / "app/Madeira/Winios/MetalBackgroundGate.m").read_text(encoding="utf-8")
assert "_Atomic int mbg_inactive;" in mbg
assert "atomic_load_explicit(&mbg_inactive, memory_order_acquire)" in mbg
assert "atomic_store_explicit(&mbg_inactive, inactive, memory_order_release)" in mbg
assert "while (mbg_inactive) pthread_cond_wait(&mbg_cond, &mbg_lock);" in mbg
assert "pthread_mutex_lock(&mbg_lock);" not in mbg[mbg.index("static int mbg_inactive_now"):mbg.index("static int mbg_caller_is_renderbox")]
assert "if (pthread_main_np() == 0) mbg_wait();" in mbg

winios = (ROOT / "app/Madeira/Winios/Winios.m").read_text(encoding="utf-8")
assert 'getenv("MADEIRA_INPUT_LOG")' in winios
assert 'getenv("MADEIRA_SURF_LOG")' in winios
assert "[[NSData alloc] initWithBytesNoCopy:snap length:snap_len freeWhenDone:YES]" in winios

pad = (ROOT / "app/Madeira/GamepadInput.swift").read_text(encoding="utf-8")
assert "private func publishXInput(" in pad
assert "let buttons: [(GCControllerButtonInput?, UInt16)]" not in pad
assert "let labelButtons = state.buttons" in pad

hw = (ROOT / "app/Madeira/HardwareInput.swift").read_text(encoding="utf-8")
assert "private var rawButtonInputs:" in hw

log_tail = (ROOT / "app/Madeira/LogTail.swift").read_text(encoding="utf-8")
assert "private var readBuf = [UInt8](repeating: 0, count: 64 * 1024)" in log_tail
assert "memchr(base, 0x0A, raw.count)" in log_tail
assert "String(bytes: slice, encoding: .utf8)" in log_tail
assert "leeway: .milliseconds(50)" in log_tail
assert "if displayPaused && pausedTicks < 3 { return }" in log_tail

sess = (ROOT / "app/Madeira/SessionSummary.swift").read_text(encoding="utf-8")
assert "static var overlayGPUMeterWanted = false" in sess and "static func syncGPUMeter()" in sess

log_store = (ROOT / "app/Madeira/LogStore.swift").read_text(encoding="utf-8")
assert "private let fileLock = NSLock()" in log_store
assert "private var stderrMatchesFile = false" in log_store
assert "entries = updated" in log_store
assert "LogRuns.initialHeader()" in log_store
assert "malloc_zone_pressure_relief(nil, 0)" in log_store

covers = (ROOT / "app/Madeira/LibraryCoverCache.swift").read_text(encoding="utf-8")
assert "UIApplication.didReceiveMemoryWarningNotification" in covers

fps_ov = (ROOT / "app/Madeira/FPSOverlay.swift").read_text(encoding="utf-8")
assert "guard visible else {" in fps_ov and "appInBackground" in fps_ov
assert "ProcessInfo.thermalStateDidChangeNotification" in fps_ov

lib = (ROOT / "app/Madeira/Library.swift").read_text(encoding="utf-8")
assert "var orangeSpikes = Path(), redSpikes = Path()" in lib
assert 'model.overlayFields.contains("RAM")' in lib
assert "now.reserveCapacity(Int(count))" in lib
assert 'UIDevice.current.isBatteryMonitoringEnabled = model.overlayFields.contains("Battery")' in lib

print("PASS: stack-safe apply.sh, DXMT 0115+0116, FEX 0125+0126, apple-a12 tuning, ntdll/wineserver/audio, AVC NEON, madeira-d3d12, and app optimizations verified.")
