# Madeira's Wine PE patches

Changes to Wine PE DLLs (under the `wine` submodule) applied to the `wine`
working tree by `apply.sh` before `build/windows-runtime/build.sh`,
`build/wine-pe/build-modules.sh`, and `build/wine-i386/build.sh` build Wine PE
modules. The `wine` submodule pin is unchanged, already-applied patches are
skipped, and `apply.sh --revert` removes them.

| Patch | What it fixes |
|---|---|
| `0001-mfreadwrite-preserve-dxgi-samples.patch` | Preserves D3D11 (`IMFDXGIBuffer`) / D3D9 (`MR_BUFFER_SERVICE`) samples already allocated by a transform/video processor instead of copying them into `stream->allocator`'s unshared textures (fixes null `IDXGIResource::GetSharedHandle` / black video in Unity `VideoPlayer`), and forwards `MF_SOURCE_READER_D3D11_BIND_FLAGS` to `stream->allocator` attributes |
| `0002-winegstreamer-vproc-flush-and-write-lock.patch` | Handles `MFT_MESSAGE_COMMAND_FLUSH` / `MFT_MESSAGE_COMMAND_DRAIN` in `video_processor_ProcessMessage` and uses write-only/read-only `Lock2DSize` flags in `wg_transform_read_mf` / `wg_transform_push_mf` to avoid per-frame GPU->CPU readbacks |
