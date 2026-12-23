# Madeira's DXMT patches

Changes to DXMT (the `dxmt` submodule) that live in this repository until
they are in DXMT's own repository. `apply.sh` applies them, in file-name
order, to the `dxmt` working tree before `build/dxmt-ios/build.sh` (the
native Direct3D 9 frontend in `libdxmt_combined.a`),
`build/wine-i386/build.sh` (the 32-bit DLLs) and
`build/windows-runtime/build.sh` (the 64-bit DLLs) build DXMT; it skips a
patch that is already applied, and `apply.sh --revert` takes them out. The
`dxmt` submodule pin does not change.

| Patch | What it fixes |
|---|---|
| `0001-d3d9-index-range-per-draw.patch` | A 32-bit Direct3D 9 indexed draw copies only the index bytes it reads, instead of the whole index buffer before every draw after a lock (Call of Duty: Black Ops drew at 2 to 20 FPS). `env.MADEIRA_D3D9_INDEX_RANGE = 0` goes back to the whole copy. Checked by `tests/host/check-d3d9-index-range.py` |
| `0002-ios-shared-textures-and-keyed-mutex.patch` | Enables in-process iOS Metal shared textures and shared events (`winemetal_unix.c`), `IDXGIKeyedMutex` synchronization (`d3d11_texture_device.cpp`), and cross-queue GPU fence synchronization on shared texture writes (`d3d11_context_*`) so multi-device Media Foundation video cutscenes render instead of failing unshared (`ml866`). Checked by `tests/host/check-ios-shared-textures.py` |
| `0003-d3d11-getdata-bounded-wait-and-bg-spin.patch` | Caches the monotonic `MTLSharedEvent` signaled high-water mark (`CachedSignaledEventSeqId`), short-circuits already-signaled event queries, and adds lock-free progressive cooperative back-pressure in D3D11 `GetData` (`DXMT_D3D11_GETDATA_BACKOFF=0` disables) to eliminate active tight polling and background `[metal-bg]` 100% CPU spin. Checked by `tests/host/check-perf-optimizations.py` |
| `0004-perf-census-dynkeep-state-cache-and-encode.patch` | Enables 10s wall-clock `mem_census_report` throttle on 64-bit (`DXMT_CENSUS_THROTTLE=0` disables), defaults `DXMT_DYN_KEEP` to `512` (bounded by 4 MB per buffer), narrows D3D11 `Map(WRITE_DISCARD)` dirtying to matching VB/CB slots, skips redundant `IASetInputLayout`/`IASetIndexBuffer`/`SetVertexBuffers`/`OMSetBlendState`/`OMSetDepthStencilState` state invalidations and binds, deduplicates `dummy_cbuffer_` residency per encoder, removes redundant `MakeAutoreleasePool` in `SwitchToRenderEncoder`, guards release-mode HUD `std::format` lines under `DXMT_DEBUG`, and gates `cmdbuf.logs()` on `device_error` or `MTL_SHADER_VALIDATION`. Checked by `tests/host/check-perf-optimizations.py` |

A patch must apply on the current `dxmt` pin. When the pin moves, rebase the
patches onto it (or drop a patch the new pin already covers).
