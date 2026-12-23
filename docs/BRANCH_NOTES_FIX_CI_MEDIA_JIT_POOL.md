# Branch Notes: `fix/ci-media-jit-pool`

Technical reference for all changes on branch `fix/ci-media-jit-pool` relative to `main`. Written for both human contributors and AI agents inspecting, debugging, or extending this branch.

---

## 1. Quick Summary

| Metric | Value |
|---|---|
| Branch | `fix/ci-media-jit-pool` |
| Commits ahead of `main` | 13 (`9cc4d441` .. `65910272`) |
| Diff stat vs `main` | 42 files changed, `+4181 / -309` |
| Submodules modified directly? | **No.** All `FEX`, `wine`, and `dxmt` changes live as LF-only patches under `build/*-patches/` and are applied at build time. |
| Verified on device | iPhone 17 Pro Max (`iPhone18,2`), iOS 27.2.1, *Cult of the Lamb* (Unity `2022.3.62f2`, Steam AppID `1313140`) |

### Commit Timeline (`main..HEAD`)

1. `9cc4d441` — Fix `xcode-27` CI key mismatch, 64-bit MF MP4 playback, and JIT pool window guard
2. `c794e89d` — Switch CI workflow runners from `xcode-27` to `macos-26`
3. `04d69636` — Switch CI workflow runners to `macos-15` with Xcode 26.3
4. `3e0e88b8` — Switch CI workflow to `macos-26-intel` with `x86_64` host tool fallbacks
5. `b58fa88d` — CI: keep single `brew` call in `i386` fallback step (`check-build-inputs`)
6. `ee300386` — Fix `macos-26-intel` CI failures (Metal 4-arg probe, pip meson, Bash 3.2 arrays, `llvm@20` check)
7. `66348c74` — Fix `macos-26-intel` `i386`/`windows`/`vulkan-pe` builds (native clang, glslang symlink, Wine aarch64 programs)
8. `d3efebab` — `dxmt,app`: enable iOS shared textures/keyed-mutex sync and default `pool-split` on
9. `6c6db549` — Fix Media Foundation DXGI video freeze and black-screen playback
10. `4d112557` — `wine-pe`: define local `MR_BUFFER_SERVICE` GUID in `mfreadwrite` patch
11. `801be060` — `dxmt-patches`: rename `s_imp` to avoid mingw `<inaddr.h>` macro collision
12. `b70f3ad7` — Fix FEX `CodeBufferList` AB-BA deadlock, cross-page SMC livelock, and SIMD fast-path
13. `65910272` — Render `JIT memory` cell in in-game performance overlay

---

## 2. Subsystems & How Everything Works

### 2.1 Media Foundation MP4 Cutscenes & DXGI Shared Textures

**Problem:** Unity Media Foundation titles (e.g., *Cult of the Lamb* playing 4K `Devolver_Animated_Logo` and 1080p `Intro.mp4` from `resources.resource`) failed to play cutscenes, initially with `0x8007000e` / `0xc00d36bb` (`MF_E_UNSUPPORTED_BYTESTREAM_TYPE`), and later showed black screens or froze after video playback.

**How it works now:**
- **`build/ntdll-unix/winegstreamer_unixlib_ios.c`**, **`wg_parser_av_ios.c`**, **`wg_parser_apple_ios.c`**:
  - Supports 64-bit `wg_parser` MP4/MOV demuxing with VideoToolbox (H.264/HEVC) and AudioToolbox (AAC).
  - Includes an ARM64 NEON NV12→RGBA fast path (`#include <arm_neon.h>`, `vtrn1_u8`, `vst4_u8`) for software fallback / color conversion.
- **`build/wine-pe/patches/`** (applied via `build/wine-pe/patches/apply.sh` from `build/windows-runtime/build.sh`, `build/wine-pe/build-modules.sh`, and `build/wine-i386/build.sh`):
  - `0001-mfreadwrite-preserve-dxgi-samples.patch`: preserves DXGI buffer samples (`IMFDXGIBuffer`) across `mfreadwrite` when `MF_READER_WRITER_D3D_MANAGER` and `MF_SOURCE_READER_D3D11_BIND_FLAGS` are set. Defines a local `static const GUID mr_buffer_service` to avoid `undefined symbol: MR_BUFFER_SERVICE`.
  - `0002-winegstreamer-vproc-flush-and-write-lock.patch`: handles `MFT_MESSAGE_COMMAND_FLUSH` via `wg_transform_flush` and respects `MF2DBuffer_LockFlags_Read` / `MF2DBuffer_LockFlags_Write`.
- **`build/dxmt-patches/0002-ios-shared-textures-and-keyed-mutex.patch`**:
  - Enables iOS shared textures (removing the old `info->mach_port = 0` disablement), backed by weak-referenced registry helpers (`wmt_ios_shared_register` / `wmt_ios_shared_lookup` using `objc_initWeak` / `objc_loadWeakRetained` / `objc_destroyWeak`).
  - Implements `MTLDXGIKeyedMutex` + `GetOrCreateKeyedMutexState`, `NoteSharedWrite`, `FlushIfPendingSharedWrite` (outside the mutex), `WaitCPUFence`, and `WaitUntilGPUIdle`.
  - Removes the double-`AddRef` leak in `ImportSharedTextureInternal`.
  - Adds `[dxmt-shared]` diagnostics (`created` → `GetSharedHandle` → `imported` → `released`).
  - Uses `s_import_logs` instead of `s_imp` to avoid mingw `<inaddr.h>` macro collisions.

**Result:** On-device testing confirmed Devolver 4K splash, `Intro.mp4`, and subsequent 1080p cutscenes all play with full video and audio at 60 FPS and zero `[dxmt-shared]` errors or timeouts.

---

### 2.2 FEX Deadlock, Cross-Page SMC Livelock, and SIMD Fast-Path

All FEX changes are stored in **`build/fex-patches/`** and applied in order by `build/fex-patches/apply.sh` (invoked by `build/fex-arm64ec/build.sh` and `build/fex-wow64/build.sh`).

1. **`0002-ios-fix-codebufferlist-deadlock-and-internal-inval.patch`**
   - **Root cause:** On-device logs (`22-36-33` frozen 77 s, `22-49-58` frozen 87 s) showed `[fexlock] STUCK write-wait/read-wait`:
     - Thread A held `CodeInvalidationMutex` exclusively (`LockCodeInvalidationUnlessHeld`), called `InvalidateIntervalInternalLocked` → `InvalidateCodeBuffersCodeRange`, and blocked on `CodeBufferListLock`.
     - Thread B held `CodeBufferListLock` in `OnCodeBufferAllocated`, grew `CodeBufferList` (`fextl::vector`), entered `rpmalloc` → Wine `NotifyMemoryAlloc`/`NotifyMemoryFree` → `InvalidationTracker`, and blocked on `CodeInvalidationMutex`.
   - **Fix:**
     - `FEXCore/Source/Interface/Context/Context.h`: changed `CodeBufferList` from `fextl::vector` to `fextl::list`.
     - `FEXCore/Source/Interface/Core/Core.cpp`: pre-allocates the single-node `fextl::list` outside `CodeBufferListLock` and inserts via `splice` in `OnCodeBufferAllocated`; in `InvalidateCodeBuffersCodeRange`, splices expired nodes into a local `Expired` list destroyed **after** unlocking `CodeBufferListLock`.
     - `FEXCore/Source/Interface/Core/CPUBackend.cpp`: in `CodeBufferManager::AllocateNew` (`FEX_IOS_HOST`), moves the replaced `Latest` `CodeBuffer` into `OldLatest` and drops it **outside** `LatestMutex` so `~CodeBuffer()` (`VirtualFree`) never executes under lock.
     - `Source/Windows/ARM64EC/Module.cpp`: populates `ios_fex_jit_pool_rx` and `ios_fex_jit_pool_end` from `WINE_IOS_JIT_SIZE` (radix 16, matching `WOW64/Module.cpp`).
     - `Source/Windows/Common/InvalidationTracker.cpp`: adds `IsFexInternalRange(Address, Size)` and skips Wine memory notifications for FEX's own host arena (`[ios_fex_band_base, ios_fex_band_end)`) and dual-mapped JIT RX pool (`[ios_fex_jit_pool_rx, ios_fex_jit_pool_end)`), which never hold guest x86-64 code.

2. **`0003-windows-ios-smc-cross-page-and-simd-fastpath.patch`**
   - **Root cause (livelock):** In session `22-44-31` (`gap_max=25754.9ms`), Unity's main thread executed `STNP Q16, Q17, [X11, #32]` (`0xac814570`, 32-byte store) at `0x70462ebff0..0x70462ec00f`, straddling from a writable 4 KB page into an SMC write-trapped 16 KB host page (`0x70462ec000`). Hardware reported `FaultAddress = 0x70462ebff0`, so `HandleRWXAccessViolation` only untrapped `0x70462e8000` and retried ~813,500 times.
   - **Fix (cross-page):** `InvalidationTracker::HandleRWXAccessViolation` (`FEX_IOS_HOST`) checks `Next4K` whenever `FaultAddress` is within `MADEIRA_MAX_STORE_SPAN` (64 bytes) of a 4 KB boundary, and invalidates/untraps up to two distinct `MADEIRA_TRAP_PAGE_SIZE` (16 KB) host pages via `UntrapHostPage`.
   - **Fix (SIMD fast-path):** `IosSmcStoreFastPath` (`Source/Windows/ARM64EC/Module.cpp`) now declines plain SIMD stores immediately without entering `HandleUnalignedAccess`, taking the block backpatch spinlock, or logging `"Unhandled JIT SIGBUS"`:
     - `(Instr & 0x3F40'0000u) == 0x3D00'0000u` — SIMD unsigned-offset `STR`
     - `(Instr & 0x3F40'0C00u) == 0x3C00'0000u` — SIMD unscaled `STUR`
     - `(Instr & 0x3E40'0000u) == 0x2C00'0000u` — SIMD pair `STNP` / `STP`

---

### 2.3 JIT Pool Placement & Defaults

- **`app/Madeira/StikJITHelper.swift`** & **`build/tools/gen-config-catalog.py`**:
  - `pool-split` now defaults to `"1"` (on).
  - Executable window `[0x140000000, 0x148000000)` guard prevents bad placements from colliding with the window.
- **`app/Madeira/Library.swift`**:
  - Small-pool warning banner is gated on `poolState.shrunk` and `JITPoolMeter.usableMB(poolState) < 640`.

---

### 2.4 In-Game Performance Overlay: `JIT memory` Metric

**Root cause:** `"JIT memory"` was listed in `OverlayStyle.fields` (`Library.swift`) and formatted in `LibraryMetrics.parts` (VoiceOver accessibility label only), **but omitted from `LibraryMetrics.cells`**, which renders the visible overlay pill across all three layouts (`grid`, `row`, `column`).

**Fix (`65910272`):**
- **`app/Madeira/JITPoolMeter.swift`**:
  - Added `JITPoolMeter.usageMB(_ s: State) -> (used: Int, total: Int)?`, subtracting split-pool holes and clamping to `Int.max`.
  - Reused `usageMB(_:)` in both `text(_:)` and `usableMB(_:)`.
- **`app/Madeira/Library.swift`**:
  - Added `@State private var jitPool = JITPoolMeter.State()` in `LibraryMetrics`.
  - Refreshed `jitPool = JITPoolMeter.current` on `.onAppear`, `.onChange(of: model.overlayFields)`, and `.onReceive(ticks)`.
  - Added `Cell(id: "jit", label: "JIT", value: jitValue, width: 78, tint: jitTint)` to `LibraryMetrics.cells` (displays `used/total` MB, or `FULL total` on exhaustion, tinted green/yellow/red when `Colours` is enabled).
  - Updated `LibraryMetrics.parts` to read `jitPool` so VoiceOver matches the visible cell.

---

### 2.5 GitHub Actions CI (`macos-26-intel`)

- Switched workflow runners in `.github/workflows/build.yml` to `macos-26-intel` to avoid macOS arm64 hosted runner queue timeouts.
- Added `x86_64` host tool fallbacks and compatibility fixes across `tools/build/`, `build/wine-i386/build.sh`, `build/wine-pe/build-modules.sh`, `build/windows-runtime/build.sh`, and `build/mesa-d3d12/build.sh` (native clang, glslang symlink, Metal 4-arg probe, pip meson, Bash 3.2 empty arrays, `llvm@20` check, single `brew` call).

---

## 3. Patch & Build Scope Reference

| Path | Role | CI Component Invalidated |
|---|---|---|
| `build/fex-patches/` | `0001..0003` + `apply.sh` (applied to `FEX`) | `windows` (`xtajit64.dll`, `xtajit.dll`) |
| `build/dxmt-patches/` | `0001..0002` (applied to `dxmt`) | `windows`, `i386`, `dxmt`, `ipa` |
| `build/wine-pe/patches/` | `0001..0002` + `apply.sh` (applied to `wine`) | `windows`, `i386` |
| `build/ntdll-unix/` | iOS Unix libs (FFmpeg/VideoToolbox/AudioToolbox, `virtual_ios.c`) | app link / `ipa` |
| `app/Madeira/` | SwiftUI frontend (`Library.swift`, `JITPoolMeter.swift`, `StikJITHelper.swift`, etc.) | app build / `ipa` |

---

## 4. Verification Matrix

| Check | Result | Notes |
|---|---|---|
| `python tests/host/check-fex-freeze-patches.py` | **PASS** | LF endings, SIMD masks (6 positive / 9 negative), sequential `0001..0003` apply & clean revert |
| `python tests/host/check-overlay-frame-times.py` | **PASS** | Verifies `JIT memory` cell and `jitPool` refresh hooks in `LibraryMetrics` |
| `python tests/host/check-ios-shared-textures.py` | **PASS** | Verifies DXMT `0001+0002`, Wine PE `0001+0002`, NEON path, `pool-split` default |
| `python tests/host/check-donor-pool.py` | **PASS** | Verifies donor pool and overlay stats |
| `python tests/host/check-ci-component-keys.py` | **PASS** | 4,119 dependency invalidation checks |
| `tests/host/check-jit-pool-meter.py` (Python checks) | **PASS** | Embedded `swiftc` compile block is verified by the CI Xcode build |
| `python tests/host/check-runtime-components.py` | **12/14 PASS** | 2 bash-script tests depend on a POSIX shell environment |

---

## 5. Known Issues & Limitations

1. **iOS ASLR/VM JIT pool sizing:** Even when requesting `896 MB`, iOS VM layout constraints around `[0x119000000, 0x7000000000)` and `VM tag 30` mappings can shrink the contiguous pool to `560–624 MB`. `pool-split = 1` recovers usable space across holes.
2. **Background `GetData` spin:** Mitigated by `build/dxmt-patches/0003-d3d11-getdata-bounded-wait-and-bg-spin.patch` (monotonic `MTLSharedEvent` high-water cache + progressive cooperative backoff in D3D11 `GetData`, disabled via `DXMT_D3D11_GETDATA_BACKOFF=0`).
3. **`JITPoolMeter` tail reservation accounting:** `JITPoolMeter` parses `used=0x...` from `[jit-pool] image`, `anon RWX`, and `tail EC_CODE` (`head_used=0x...`) lines. It does not currently add `tail_resv` (FEX's top-down code buffer reservations) to the displayed `used` figure.

---

## 6. Performance & Responsiveness Pass

All submodule optimizations remain strictly in `build/*-patches/` (LF-only, no direct submodule commits).

| Area | File(s) | Change & Rationale |
|---|---|---|
| DXMT D3D11 `GetData` | `build/dxmt-patches/0003-d3d11-getdata-bounded-wait-and-bg-spin.patch`, `build/dxmt-patches/README.md` | Caches monotonic `MTLSharedEvent` high-water mark (`CachedSignaledEventSeqId`), short-circuits already-signaled event queries (`TargetEventSeqId` / `QueryState::Signaled`), and adds lock-free progressive cooperative backoff (`yield` on tight polls 5–16, 1–4 ms sleep on sustained stalls, `DXMT_D3D11_GETDATA_BACKOFF=0` disables) to cut active tight polling and background `[metal-bg]` CPU spin. |
| FEX SMC untrap | `build/fex-patches/0004-windows-ios-coalesce-smc-untrap-syscalls.patch`, `build/fex-patches/README.md` | In `UntrapHostPage`, queries all 4 KB sub-pages of a 16 KB host page under a single `IntervalsLock` shared lock (vs. 4) and coalesces contiguous identical-protection runs into a single `NtProtectVirtualMemory` syscall (vs. up to 4). |
| Media video decode | `build/ntdll-unix/wg_parser_av_ios.c`, `build/ntdll-unix/winegstreamer_unixlib_ios.c` | Adds contiguous full-plane `memcpy` fast paths (when `!flip` and strides match width), ARM64 NEON chroma interleave/deinterleave (`vst2q_u8`/`vld2q_u8`), 16-pixel half-multiply ARM64 NEON YUV420→RGB (`vst4q_u8`, also covering `I420`/`YV12` in `vproc_convert_frame`), and 2-pixel scalar chroma reuse in `mav_convert_picture`. |
| Metal commit hot path | `app/Madeira/Winios/MetalBackgroundGate.m` | Uses `_Atomic int mbg_inactive` with an acquire-load lock-free fast path in `mbg_wait` so active gameplay commits skip `pthread_mutex_lock`/`unlock`. |
| Log tail & store | `app/Madeira/LogTail.swift`, `app/Madeira/LogStore.swift` | Reuses persistent 64 KB `readBuf` and replaces per-line `Data` copy + `removeSubrange` shifting with a single-pass cursor scan in `LogTail`; batches `flushPending()` into a single `@Published entries` assignment and guards `DateFormatter` + cached `stderrIsFile` under `fileLock` in `LogStore`. |
| Overlay & graph | `app/Madeira/Library.swift` | Batches orange/red spike segments into at most two `Path` strokes in `FrameTimeGraph`, gates `task_info(TASK_VM_INFO)` on `RAM` and `isBatteryMonitoringEnabled` / `batteryLevel` on `Battery` in `LibraryMetrics`, and reserves capacity in `CPUMeter.sample()`. |
| Host test | `tests/host/check-perf-optimizations.py` | Verifies LF endings, sequential apply+revert for DXMT `0001..0003` and FEX `0001..0004`, media NEON/copy fast paths, and app hot-path optimizations. |

### Verification Results (Linux host)
- `python3 tests/host/check-perf-optimizations.py`: **PASS**
- `python3 tests/host/check-fex-freeze-patches.py`: **PASS**
- `python3 tests/host/check-ios-shared-textures.py`: **PASS**
- `python3 tests/host/check-overlay-frame-times.py`: **PASS**
- `python3 tests/host/check-donor-pool.py`: **PASS**
- `python3 tests/host/check-ci-component-keys.py`: **PASS** (4,119 checks)
- `python3 tests/host/check-build-inputs.py`: **PASS**
- `python3 tests/host/check-runtime-components.py`: **PASS** (14/14)
- `python3 tests/host/check-background-run.py`: **PASS** (Swift compile skipped on Linux)
- `python3 tests/host/check-wg-parser.py`: **PASS** (ASan/UBSan clean, pixel-checked across `nv12`/`i420`/`yv12`/`yuy2`/`bgrx`/`bgra`/`rgba` and bottom-up)
- `python3 tests/host/check-jit-pool-meter.py`: Python assertions **PASS** (`swiftc` unavailable on Linux)
- NEON 13-bit coefficient check (Python): max error <= 1 LSB (`0` for BT.601 full), no `int16`/`int32` overflow.

---

## 7. CI Failure Fix (`51223180474`) & Deep Performance Pass

### 7.1 Failed Build Root Cause & Fix
- **Failed run:** `51223180474` (`runtime (windows)`, `headSha: fd85100f`).
- **Exact error:** `fex-patches: 0003-windows-ios-smc-cross-page-and-simd-fastpath.patch does not apply on FEX 1dc6ed493`.
- **Root cause:** `build/fex-arm64ec/build.sh` applied `0001..0004` cleanly and built `xtajit64.dll`. Then `build/fex-wow64/build.sh` called `build/fex-patches/apply.sh` a second time on the already-patched `FEX` working tree. Because `0004` modifies lines inside `UntrapHostPage` added by `0003`, `git apply --reverse --check 0003` failed before `0004` was unwound.
- **Fix:** Updated all four patch appliers (`build/fex-patches/apply.sh`, `build/dxmt-patches/apply.sh`, `build/wine-pe/patches/apply.sh`, `build/dock-patches/apply.sh`) to verify full stacked patches in a temporary repo against `HEAD` + working tree when touched files are already modified, reporting `all N patches already applied` without altering mtimes. Verified double-apply + reverse revert across `FEX`, `dxmt`, and `wine`.

### 7.2 Deep Performance Pass (Submodules via Patches + Runtime + App)
All four submodules (`FEX`, `dxmt`, `wine`, `madeira-dock`) point to upstream `willfaust/*` repos, so submodule optimizations stay in LF-only `build/*-patches/` with clean submodule working trees.

| Area | File(s) | Optimization |
|---|---|---|
| **DXMT (`0004`)** | `build/dxmt-patches/0004-perf-census-dynkeep-state-cache-and-encode.patch` | 10s wall-clock `mem_census_report` throttle on 64-bit (`DXMT_CENSUS_THROTTLE=0` disables); default `DXMT_DYN_KEEP=512` (bounded by 4 MB/buffer); slot-targeted D3D11 `Map(WRITE_DISCARD)` dirtying for VBs/CBs across immediate & deferred contexts; redundant state-setter short-circuits (`IASetInputLayout`, `IASetIndexBuffer`, `SetVertexBuffers`, `OMSetBlendState`, `OMSetDepthStencilState`); `dummy_cbuffer_` residency dedup per encoder; drop redundant `MakeAutoreleasePool` in `SwitchToRenderEncoder`; guard release HUD `std::format` under `DXMT_DEBUG`; gate `cmdbuf.logs()` on `device_error` or `MTL_SHADER_VALIDATION`. |
| **FEX (`0005`)** | `build/fex-patches/0005-perf-readfile-fastpath-l1miss-and-compile-batch.patch` | Shared-lock `IntersectsRWX()` fast-reject before `ThreadCreationMutex`/`CodeInvalidationMutex` on `NtReadFile` (ARM64EC & WOW64); sample `IosL1Misses` every 256 L1 misses instead of every miss; deduplicate `MarkGuestExecutableRange` per 16 KB host page in `CompileBlock`. |
| **Apple Silicon CPU tuning** | `build/fex-arm64ec/build.sh`, `build/fex-wow64/build.sh`, `build/ntdll-unix/build.sh`, `build/wineserver/build.sh` | `-DTUNE_CPU=apple-a12` for both ARM64EC and WOW64 FEX (upgrades WOW64 from ARMv8.0-A to ARMv8.3-A + LSE atomics + Apple scheduling) and `-mcpu=apple-a12` for `ntdll-unix` & `wineserver`. |
| **Wine iOS runtime & audio** | `build/ntdll-unix/signal_arm64_ios.c`, `virtual_ios.c`, `server_ios.c`, `audio_null_ios.c`, `build/wineserver/request_ios.c` | Gate entry `mach_vm_region()` & `ml678`/`ml690` fault classifier behind `madeira_diag_enabled`; gate `ios_jit_anon_alias_note_write()` behind `madeira_diag_enabled`; add atomic VA bounding-box fast-reject (`ios_anon_va_min`/`max`, `ios_jit_anon_alias_may_intersect`) skipping per-page `ios_read_reply_guest` scans; gate `ios_req_census()` behind `MADEIRA_REQ_CENSUS=1`; gate `ml1065`/`ml1067` audio scan behind `MADEIRA_AUDIO_DIAG=1`; add contiguous 1–2 chunk `ios_mix_stream()` fast path with float32 stereo specialization (no per-frame 64-bit `%`). |
| **`madeira-d3d12`** | `madeira-d3d12/src/unix/madeira_ir_unix.mm`, `madeira_sc_pack.c` | Check persistent DXBC shader cache (`mad_sc_load`) **before** `SM50Initialize`/`SM50GetRangeInfo` so warm hits skip DXBC parsing; `mmap` + `MADV_SEQUENTIAL` scan in `mad_pack_scan` (with `pread` fallback) replacing 11k–29k startup `pread` syscalls. |
| **App (`Winios` & input)** | `app/Madeira/Winios/Winios.m`, `GamepadInput.swift`, `HardwareInput.swift` | Gate per-event mouse `fprintf/fflush` (`MADEIRA_INPUT_LOG=1`) and per-present FNV signature logging (`MADEIRA_SURF_LOG=1`); use `[[NSData alloc] initWithBytesNoCopy:...]` + `@autoreleasepool` for `dumpSurf` on Wine pthreads; eliminate per-4ms 15-element tuple array in `GamepadInput.sample()` and skip unchanged `winios_gamepad_set_state` calls; cache `rawButtonInputs` per mouse in `HardwareInput`. |
| **Tests** | `tests/host/check-perf-optimizations.py`, `tests/host/check-rwx-kernel-writes.py` | Expanded `check-perf-optimizations.py` to test stacked double-apply/revert, DXMT `0004`, FEX `0005`, `-mcpu=apple-a12`, runtime/audio, `madeira-d3d12`, and app changes; updated `check-rwx-kernel-writes.py` harness with `ios_anon_va_min`/`max` + `ios_jit_anon_alias_may_intersect`. |

### 7.3 Verification Results (Linux Host)
- **PASS:** `check-perf-optimizations.py`, `check-fex-freeze-patches.py`, `check-ios-shared-textures.py`, `check-overlay-frame-times.py`, `check-donor-pool.py`, `check-ci-component-keys.py`, `check-build-inputs.py`, `check-runtime-components.py` (14/14), `check-srv-direct.py`, `check-rwx-kernel-writes.py` (ASan/UBSan), `check-fault-stuck-per-thread.py`, `check-dxbc-register-spaces.py`, `check-shader-pack.py`, `check-background-run.py`.
- **Skipped/unavailable on Linux:** `check-clipboard-paste.py`, `check-control-presets.py`, `check-hardware-input.py`, `check-pointer-capture.py`, `check-pointer-geometry.py`, `check-jit-pool-meter.py` (require `swiftc`, verified by macOS CI).

---

## 8. Guidelines for AI Agents Working on This Branch

- **Never commit directly inside submodules** (`FEX/`, `wine/`, `dxmt/`). Add or update `.patch` files under `build/*-patches/` with LF (`\n`) line endings and ensure `git -C <submodule> status --short` is empty after tests.
- **Do not regress Media Foundation playback** by stubbing `mfplat.dll`, skipping cutscenes, or patching game assemblies.
- **Keep `JITPoolMeter.usableMB(_:)`** intact (`tests/host/check-ios-shared-textures.py` checks its exact signature).
- **Check `tools/build/runtime-components.json`** whenever adding new patch directories or build inputs so CI cache invalidation stays accurate.
