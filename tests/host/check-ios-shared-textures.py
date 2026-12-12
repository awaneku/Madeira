#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify iOS shared textures/events, keyed mutex + GPU fence sync, and JIT pool split default."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "build" / "dxmt-patches"
P1 = PATCHES / "0001-d3d9-index-range-per-draw.patch"
P2 = PATCHES / "0002-ios-shared-textures-and-keyed-mutex.patch"

assert P1.is_file(), f"missing {P1}"
assert P2.is_file(), f"missing {P2}"

p2_text = P2.read_text(encoding="utf-8")
for needle in [
    "objc_initWeak",
    "objc_loadWeakRetained",
    "objc_destroyWeak",
    "wmt_ios_shared_register",
    "wmt_ios_shared_lookup",
    "MTLDXGIKeyedMutex",
    "GetOrCreateKeyedMutexState",
    "NoteSharedWrite",
    "FlushIfPendingSharedWrite",
    "pending_shared_flush",
    "WaitCPUFence",
    "WaitUntilGPUIdle",
    "static_cast<D3DKMT_HANDLE>",
    "isShared()",
    "[dxmt-shared]",
]:
    assert needle in p2_text, f"patch 0002 missing {needle!r}"

assert "ref(new DeviceTexture<tag>(&finalDesc, std::move(texture), 0, globalHandle, pDevice))" not in p2_text, (
    "ImportSharedTextureInternal must not double-AddRef via ref(new DeviceTexture) inside Com<T>"
)
assert "s_imp{" not in p2_text and "s_imp." not in p2_text, "s_imp collides with mingw <inaddr.h> macro"
assert "WaitUntilGPUIdle" in p2_text
assert "Without a port DXMT keeps the texture unshared (ml866)" in p2_text, (
    "patch 0002 should remove the iOS info->mach_port = 0 shared-texture disablement"
)

# Verify clean sequential application (0001 then 0002) and full cleanup of dxmt submodule.
dxmt = ROOT / "dxmt"
status_before = subprocess.check_output(["git", "-C", str(dxmt), "status", "--short"], text=True)
assert not status_before.strip(), f"dxmt submodule dirty before check: {status_before}"
try:
    subprocess.run(["git", "-C", str(dxmt), "apply", str(P1)], check=True)
    subprocess.run(["git", "-C", str(dxmt), "apply", str(P2)], check=True)
finally:
    subprocess.run(["git", "-C", str(dxmt), "checkout", "--", "."], check=True)

status_after = subprocess.check_output(["git", "-C", str(dxmt), "status", "--short"], text=True)
assert not status_after.strip(), f"dxmt submodule dirty after check: {status_after}"

# Verify Wine PE patches apply cleanly and are wired into all Wine PE build scripts.
wine_patches = ROOT / "build" / "wine-pe" / "patches"
wp1 = wine_patches / "0001-mfreadwrite-preserve-dxgi-samples.patch"
wp2 = wine_patches / "0002-winegstreamer-vproc-flush-and-write-lock.patch"
wp_apply = wine_patches / "apply.sh"
assert wp1.is_file() and wp2.is_file() and wp_apply.is_file(), "missing wine-pe patches"
wp1_text = wp1.read_text(encoding="utf-8")
assert "sample_has_dx_surface" in wp1_text and "IID_IMFDXGIBuffer" in wp1_text
assert "&MR_BUFFER_SERVICE" not in wp1_text
assert "MF_SOURCE_READER_D3D11_BIND_FLAGS" in wp1_text
wp2_text = wp2.read_text(encoding="utf-8")
assert "MFT_MESSAGE_COMMAND_FLUSH" in wp2_text and "wg_transform_flush" in wp2_text
assert "MF2DBuffer_LockFlags_Write" in wp2_text and "MF2DBuffer_LockFlags_Read" in wp2_text

for script_rel in [
    "build/windows-runtime/build.sh",
    "build/wine-pe/build-modules.sh",
    "build/wine-i386/build.sh",
]:
    assert "build/wine-pe/patches/apply.sh" in (ROOT / script_rel).read_text(encoding="utf-8"), script_rel

wine = ROOT / "wine"
wine_before = subprocess.check_output(["git", "-C", str(wine), "status", "--short"], text=True)
assert not wine_before.strip(), f"wine submodule dirty before check: {wine_before}"
try:
    subprocess.run(["git", "-C", str(wine), "apply", str(wp1)], check=True)
    subprocess.run(["git", "-C", str(wine), "apply", str(wp2)], check=True)
finally:
    subprocess.run(["git", "-C", str(wine), "checkout", "--", "."], check=True)
wine_after = subprocess.check_output(["git", "-C", str(wine), "status", "--short"], text=True)
assert not wine_after.strip(), f"wine submodule dirty after check: {wine_after}"

# Verify ARM64 NEON NV12->RGBA fast path in winegstreamer_unixlib_ios.c.
wg_unix = (ROOT / "build" / "ntdll-unix" / "winegstreamer_unixlib_ios.c").read_text(encoding="utf-8")
assert "#include <arm_neon.h>" in wg_unix and "vtrn1_u8" in wg_unix and "vst4_u8" in wg_unix

# Verify JIT pool default & small-pool banner gating.
stik = (ROOT / "app" / "Madeira" / "StikJITHelper.swift").read_text(encoding="utf-8")
assert 'MadeiraConfig.gameValue("pool-split") ?? MadeiraConfig.get("pool-split") ?? "1"' in stik
assert '["1", "on", "true", "yes"].contains(splitValue)' in stik

meter = (ROOT / "app" / "Madeira" / "JITPoolMeter.swift").read_text(encoding="utf-8")
assert "static func usableMB(_ s: State) -> Int?" in meter

lib = (ROOT / "app" / "Madeira" / "Library.swift").read_text(encoding="utf-8")
assert "JITPoolMeter.usableMB(poolState), usablePoolMB < 640" in lib

cat_script = (ROOT / "build" / "tools" / "gen-config-catalog.py").read_text(encoding="utf-8")
assert '"pool-split":' in cat_script and '"default": "1"' in cat_script[cat_script.index('"pool-split":'):][:220]

print("PASS: DXMT 0001+0002 patches apply cleanly, iOS shared texture/sync/keyed-mutex present, and JIT pool-split defaults to 1 with <640MB warning gate")
