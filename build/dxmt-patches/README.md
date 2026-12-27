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
| `0058-dxmt-shader-fixes.patch` | Nine faults in the Direct3D 10/11 shader translator: repaired. On by default, `env.MADEIRA_DXMT_SHADER_FIXES = 0` turns it off. Checked by `tests/host/check-dxmt-shader-fixes.py`. |
| `0109-vis-merge.patch` | From Will Faust (willfaust/Madeira, app-store-target, engine/patches/dxmt/0003): a visibility query no longer counts the draws of a later render pass that DXMT joined to its own. On by default, `env.MADEIRA_DXMT_VIS_MERGE = 0` turns it off. Checked by `tests/host/check-dxmt-vis-merge.py`. |
| `0045-dxmt-getdata-rest.patch` | With `env.MADEIRA_D3D11_GETDATA_PARK = 2` (off by default, on for named games through the catalog test row), a thread that asks the same Direct3D 11 event or occlusion query again and again sleeps on the CPU fence of that work, at most 0.5 ms a time, instead of keeping a core busy until the GPU is done. 1 stays the yielding park of `0021` (from upstream PR 680). Needs `0021`. |
| `0059-dxmt-d3d9-varyings.patch` | Direct3D 9: objects are not drawn when the pixel shader reads a value the vertex shader does not write: repaired. On by default, `env.MADEIRA_D3D9_VARYINGS = 0` turns it off. Checked by `tests/host/check-dxmt-d3d9-varyings.py`. |
| `0001-d3d9-index-range-per-draw.patch` | A 32-bit Direct3D 9 indexed draw copies only the index bytes it reads, instead of the whole index buffer before every draw after a lock (Call of Duty: Black Ops drew at 2 to 20 FPS). `env.MADEIRA_D3D9_INDEX_RANGE = 0` goes back to the whole copy. Checked by `tests/host/check-d3d9-index-range.py` |
| `0002-ios-shared-textures-and-keyed-mutex.patch` | Enables in-process iOS Metal shared textures and shared events (`winemetal_unix.c`), `IDXGIKeyedMutex` synchronization (`d3d11_texture_device.cpp`), and cross-queue GPU fence synchronization on shared texture writes (`d3d11_context_*`) so multi-device Media Foundation video cutscenes render instead of failing unshared (`ml866`). Checked by `tests/host/check-ios-shared-textures.py` |
| `0003-d3d11-getdata-bounded-wait-and-bg-spin.patch` | Caches the monotonic `MTLSharedEvent` signaled high-water mark (`CachedSignaledEventSeqId`), short-circuits already-signaled event queries, and adds lock-free progressive cooperative back-pressure in D3D11 `GetData` (`DXMT_D3D11_GETDATA_BACKOFF=0` disables) to eliminate active tight polling and background `[metal-bg]` 100% CPU spin. Checked by `tests/host/check-perf-optimizations.py` |
| `0004-perf-census-dynkeep-state-cache-and-encode.patch` | Enables 10s wall-clock `mem_census_report` throttle on 64-bit (`DXMT_CENSUS_THROTTLE=0` disables), defaults `DXMT_DYN_KEEP` to `512` (bounded by 4 MB per buffer), narrows D3D11 `Map(WRITE_DISCARD)` dirtying to matching VB/CB slots, skips redundant `IASetInputLayout`/`IASetIndexBuffer`/`SetVertexBuffers`/`OMSetBlendState`/`OMSetDepthStencilState` state invalidations and binds, deduplicates `dummy_cbuffer_` residency per encoder, removes redundant `MakeAutoreleasePool` in `SwitchToRenderEncoder`, guards release-mode HUD `std::format` lines under `DXMT_DEBUG`, and gates `cmdbuf.logs()` on `device_error` or `MTL_SHADER_VALIDATION`. Checked by `tests/host/check-perf-optimizations.py` |

A patch must apply on the current `dxmt` pin. When the pin moves, rebase the
patches onto it (or drop a patch the new pin already covers).

0012 pass-time-trace-samplebuf (camhawk): the pass-time counter sample buffer asked for 131072 B (limit 32768), so the trace never started on A.A.U.; now 1024 slots.

0026 ps-pair-types (camhawk): airconv declares a pixel shader input with the paired vertex shader's type (env.MADEIRA_PS_PAIR_TYPES = 1; off = log lines only). Used by Pacific Drive's list v2; the D3D12 side is madeira-d3d12/src/unix/madeira_ir_unix.mm.

0043 dxmt-rt-over-depth (off by default, env.MADEIRA_D3D11_RT_OVER_DEPTH = 1; after Siliconium and FineWine dxmt 0013, LGPL-2.1-or-later; source: fix dxmt-rt-over-depth/README.md)

0044 dxmt-compile-join (on; off env.MADEIRA_D3D11_COMPILE_JOIN = 0; after protium dxmt 0009, LGPL-2.1-or-later; source: fix dxmt-compile-join/README.md)

0049 d3d9-copy-order (Direct3D 9 read-backs, stretches and resolves wait for the draws before them; a part resolve is not folded into the whole attachment; source: fix d3d9-copy-order/README.md)

0050 d3d9-autogen-mips (a Direct3D 9 texture with automatic mip levels gets the whole chain; source: fix d3d9-autogen-mips/README.md)

0051 d3d9-native-refs (the native Direct3D 9 route counts references as its NFS World profile does, for every program; source: fix d3d9-native-refs/README.md)

0052 dxmt-upload-retry (a texture upload that finds the command memory full is tried again instead of dropped; source: fix dxmt-upload-retry/README.md)

0053 dxmt-bc-dynamic (dynamic BC textures are decoded on a GPU without BC, and block copies that would read past the buffer are skipped; source: fix dxmt-bc-dynamic/README.md)

0054 dxmt-deferred-map (the storage of a linear texture mapped in a deferred context is not reused while the texture still uses it; source: fix dxmt-deferred-map/README.md)

0055 dxgi-vram-32 (a 32-bit program sees at most 3 GB of video memory instead of the lower 32 bits; source: fix dxgi-vram-32/README.md)

0080 dxmt-psize-topology (point size only for points; env.MADEIRA_D3D9_PSIZE_TOPOLOGY; from BCD by thebcd69, GPL-3.0; source: fix dxmt-psize-topology/README.md)

0081 dxmt-unhandled-op (an unknown shader instruction does not end the game; env.MADEIRA_DXMT_UNHANDLED_OP; from BCD by thebcd69, GPL-3.0; source: fix dxmt-unhandled-op/README.md)

0082 dxmt-tex-limit (texture sizes Metal cannot make are refused; env.MADEIRA_DXMT_TEX_LIMIT; from BCD by thebcd69, GPL-3.0; source: fix dxmt-tex-limit/README.md)

0083 dxmt-swapchain-rotation (screen rotation calls answer as on a PC; env.MADEIRA_DXGI_SET_ROTATION; from BCD by thebcd69, GPL-3.0; source: fix dxmt-swapchain-rotation/README.md)

0084 dxmt-local-share-nomach (a shared texture works inside the app when iOS gives no port; env.MADEIRA_D3D11_LOCAL_SHARE_NOMACH; from BCD by thebcd69, GPL-3.0; source: fix dxmt-local-share-nomach/README.md)

0085 dxmt-blend-state-null (no crash on a blend state question without a description; no off line; from BCD by thebcd69, GPL-3.0; source: fix dxmt-blend-state-null/README.md)

0086 dxmt-tiny-fullscreen (a tiny window is not taken for the screen size; env.MADEIRA_TINY_FULLSCREEN; from BCD by thebcd69, GPL-3.0; source: fix dxmt-tiny-fullscreen/README.md)

0087 dxmt-d3d9-any-extent (direct3D 9 fullscreen accepts any sensible size; env.MADEIRA_D3D9_ANY_EXTENT; from BCD by thebcd69, GPL-3.0; source: fix dxmt-d3d9-any-extent/README.md)

0088 dxmt-query-watchdog (a lost GPU answer does not stop the game; env.DXMT_QUERY_TS_WATCHDOG; from BCD by thebcd69, GPL-3.0; source: fix dxmt-query-watchdog/README.md)

0089 dxmt-d9-batch-guards (direct3D 9 draw batches stay inside their buffers; env.MADEIRA_D3D9_FORCE_MT; from BCD by thebcd69, GPL-3.0; source: fix dxmt-d9-batch-guards/README.md)

0090 dxmt-modes-any-bpp (screen sizes are listed whatever colour depth is asked; env.DXMT_MODE_LIST_ANY_BPP; from BCD by thebcd69, GPL-3.0; source: fix dxmt-modes-any-bpp/README.md)

0091 dxmt-rottr-backbuffer (rise of the Tomb Raider: a broken window height is repaired; env.MADEIRA_ROTTR_BACKBUFFER; from BCD by thebcd69, GPL-3.0; source: fix dxmt-rottr-backbuffer/README.md)

0092 dxmt-headroom-zero (no memory left counts as no memory left; no off line; from BCD by thebcd69, GPL-3.0; source: fix dxmt-headroom-zero/README.md)

0093 dxmt-heap-untracked (direct3D 12 memory blocks without Metal tracking; heap-untracked; from BCD by thebcd69, GPL-3.0; source: fix dxmt-heap-untracked/README.md)

0094 dxmt-residency-lock (one thread at a time changes the GPU memory list; env.MADEIRA_RESIDENCY_LOCK; from BCD by thebcd69, GPL-3.0; source: fix dxmt-residency-lock/README.md)

0095 dxmt-swap-retry-bgra8 (LEGO City Undercover gets a normal window buffer; env.MADEIRA_SWAP_RETRY_BGRA8; from BCD by thebcd69, GPL-3.0; source: fix dxmt-swap-retry-bgra8/README.md)

0096 dxmt-d9-indexed-vertex-range (Resident Evil 4 (2005): far less data copied per draw; env.DXMT_D9_VB_RANGE_INDEXED; from BCD by thebcd69, GPL-3.0; source: fix dxmt-d9-indexed-vertex-range/README.md)

0097 pause-game (the in-game menu's Pause holds the game at its next picture; env.MADEIRA_PAUSE_GAME; the idea is from BCD by thebcd69; source: fix pause-game/README.md)

0098 int-target (a shader with float outputs draws into an integer render target with the bits as they are, as the Direct3D 12 path does; env.MADEIRA_DXMT_INT_TARGET; source: fix int-target/README.md)

0099 dec3n-for-all (Direct3D 9 vertices in the DEC3N and UDEC3 formats no longer end the game, for every game; env.DXMT_D3D9_DEC3N_FETCH = 0 gives the old stop; source: fix dec3n-for-all/README.md)

0100 getdata-rest-auto (a thread that asks a Direct3D 11 query in a closed loop rests between polls once 16,000 unanswered polls a frame were measured over 64 frames, in every game; env.MADEIRA_D3D11_GETDATA_PARK = 0 turns it off; needs 0045; source: fix getdata-rest-auto/README.md)
0107 dyn-reserve (the bigger reserve of finished buffer copies from 0104 is its own switch, off; env.MADEIRA_DXMT_DYN_RESERVE = 1; what 0104 leaves on keeps and hands out the same copies as before it; needs 0104; checked by tests/host/check-dxmt-dyn-fast.py; source: fix dxmt-dyn-fast/README.md)
0101 off-fix-signs (log only; `[off-fix]` line names env.DXMT_MTL_TEX_FAIL before Metal stops on a texture above its size limit; source: fix off-fix-signs/README.md)
0105 dx11-capture ("Capture the next frame" also in Direct3D 9, 10 and 11 games; winemetal's unix side only, no DLL; env.MADEIRA_DX11_CAPTURE = 0 turns it off; needs capture-dx12-note; checked by tests/host/check-dx11-capture.py; source: fix dx11-capture/README.md)
0106 bcn-neon-decode (a GPU that cannot sample BC textures, iPhones before the A17 Pro, has them decoded on the CPU by the thread that uploads them: ARM64 and ARM64EC builds, the Direct3D 12 runtime included, decode a block at a time in NEON, to the same bytes; env.MADEIRA_BC_NEON = 0 keeps the scalar decoder; from domainus's Madeira fork, 28abf46; checked by tests/host/check-bcn-neon.py; source: fix bcn-neon-decode/README.md)
