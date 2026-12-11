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
    "WaitCPUFence",
    "WaitUntilGPUIdle",
    "static_cast<D3DKMT_HANDLE>",
    "isShared()",
]:
    assert needle in p2_text, f"patch 0002 missing {needle!r}"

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
