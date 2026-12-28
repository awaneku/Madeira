#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify iOS shared textures/keyed mutex (DXMT pin + overlay 0114), Wine PE patches, NEON path, and pool-split auto-default."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
dxmt = ROOT / "dxmt"
assert (dxmt / ".madeira-patches").is_file(), "expected dxmt/.madeira-patches in pinned submodule"
assert not subprocess.check_output(["git", "-C", str(dxmt), "status", "--short"], text=True).strip()

# Pinned DXMT has in-process sharing + KeyedMutex::createLocal.
tex_dev = (dxmt / "src/d3d11/d3d11_texture_device.cpp").read_text(encoding="utf-8")
assert "ShareLocally()" in tex_dev and "KeyedMutex::createLocal" in tex_dev

# Overlay 0114 applies cleanly via apply.sh, is idempotent, and reverts cleanly.
dxmt_apply = ROOT / "build/dxmt-patches/apply.sh"
p114 = ROOT / "build/dxmt-patches/0114-ios-local-keyed-mutex-and-encode-fastpaths.patch"
assert p114.is_file() and b"\r" not in p114.read_bytes()
try:
    subprocess.run(["bash", str(dxmt_apply)], check=True)
    subprocess.run(["bash", str(dxmt_apply)], check=True)
    assert "CachedSignaledEventSeqId" in (dxmt / "src/dxmt/dxmt_command_queue.hpp").read_text(encoding="utf-8")
finally:
    subprocess.run(["bash", str(dxmt_apply), "--revert"], check=True)
assert not subprocess.check_output(["git", "-C", str(dxmt), "status", "--short"], text=True).strip()

# Wine PE patches apply cleanly and are wired into all Wine PE build scripts.
wine_patches = ROOT / "build/wine-pe/patches"
wp1 = wine_patches / "0001-mfreadwrite-preserve-dxgi-samples.patch"
wp2 = wine_patches / "0002-winegstreamer-vproc-flush-and-write-lock.patch"
wp_apply = wine_patches / "apply.sh"
assert wp1.is_file() and wp2.is_file() and wp_apply.is_file()
wp1_text = wp1.read_text(encoding="utf-8")
assert "sample_has_dx_surface" in wp1_text and "IID_IMFDXGIBuffer" in wp1_text
assert "&MR_BUFFER_SERVICE" not in wp1_text
assert "MF_SOURCE_READER_D3D11_BIND_FLAGS" in wp1_text
wp2_text = wp2.read_text(encoding="utf-8")
assert "MFT_MESSAGE_COMMAND_FLUSH" in wp2_text and "dlls/msvproc/video_processor.c" in wp2_text
assert "MF2DBuffer_LockFlags_Write" in wp2_text and "MF2DBuffer_LockFlags_Read" in wp2_text

for script_rel in (
    "build/windows-runtime/build.sh",
    "build/wine-pe/build-modules.sh",
    "build/wine-i386/build.sh",
):
    assert "build/wine-pe/patches/apply.sh" in (ROOT / script_rel).read_text(encoding="utf-8"), script_rel

wine = ROOT / "wine"
assert not subprocess.check_output(["git", "-C", str(wine), "status", "--short"], text=True).strip()
try:
    subprocess.run(["bash", str(wp_apply)], check=True)
    subprocess.run(["bash", str(wp_apply)], check=True)
finally:
    subprocess.run(["bash", str(wp_apply), "--revert"], check=True)
assert not subprocess.check_output(["git", "-C", str(wine), "status", "--short"], text=True).strip()

# ARM64 NEON NV12->RGBA fast path in winegstreamer_unixlib_ios.c.
wg_unix = (ROOT / "build/ntdll-unix/winegstreamer_unixlib_ios.c").read_text(encoding="utf-8")
assert "#include <arm_neon.h>" in wg_unix and "vtrn1_u8" in wg_unix and "vst4_u8" in wg_unix

# JIT pool split auto-on default + usableMB helper + small-pool notice gate.
stik = (ROOT / "app/Madeira/StikJITHelper.swift").read_text(encoding="utf-8")
assert "MADEIRA_POOL_SPLIT_AUTO" in stik and "splitAuto" in stik
assert '["1", "on", "true", "yes"].contains(splitValue)' in stik

meter = (ROOT / "app/Madeira/JITPoolMeter.swift").read_text(encoding="utf-8")
assert "static func usableMB(_ s: State) -> Int?" in meter

lib = (ROOT / "app/Madeira/Library.swift").read_text(encoding="utf-8")
assert "JITPoolMeter.usableMB(poolState), usablePoolMB < 640" in lib
assert 'MadeiraConfig.flag("MADEIRA_JIT_SMALL_NOTICE", fallback: false)' in lib

cat_script = (ROOT / "build/tools/gen-config-catalog.py").read_text(encoding="utf-8")
assert '"pool-split":' in cat_script and '"default": "1"' in cat_script[cat_script.index('"pool-split":'):][:220]

print("PASS: DXMT pin + 0114, Wine PE 0001+0002, NEON path, and JIT pool-split auto-default verified.")
