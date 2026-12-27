#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export ROOT
export HOMEBREW_NO_INSTALL_CLEANUP=1
case "${1:-}" in
  dock) deps=() ;;
  windows) deps=(cmake ninja meson pkg-config bison flex) ;;
  moltenvk) deps=(cmake ninja) ;;
  zink) deps=(bison flex pkg-config) ;;
  kosmickrisp) deps=(cmake ninja pkg-config llvm@21 spirv-tools) ;;
  mesa-d3d12) deps=(ninja bison) ;;
  vulkan-pe) deps=(meson ninja glslang) ;;
  *) echo "Unknown runtime component: ${1:-}" >&2; exit 2 ;;
esac
if [ "$(uname -m)" != x86_64 ]; then
  if [ ${#deps[@]} -gt 0 ]; then
    brew install "${deps[@]}"
  fi
else
  # On Intel macOS runners, preinstalled tools (cmake, ninja, pkg-config, flex,
  # llvm@20) are used directly; only install missing bottled packages, install
  # pure-Python meson in a venv (avoiding unbottled python@3.15), and fetch
  # universal glslangValidator directly instead of building unbottled LLVM/SPIR-V
  # formulas from source.
  need_brew=()
  need_meson=0
  need_glslang=0
  for dep in ${deps[@]+"${deps[@]}"}; do
    case "$dep" in
      meson) command -v meson >/dev/null || need_meson=1 ;;
      bison) [ -x "$(brew --prefix bison 2>/dev/null)/bin/bison" ] || need_brew+=(bison) ;;
      glslang) command -v glslangValidator >/dev/null || need_glslang=1 ;;
      cmake|ninja|pkg-config|flex|llvm@21|spirv-tools) ;;
      *) need_brew+=("$dep") ;;
    esac
  done
  if [ ${#need_brew[@]} -gt 0 ]; then
    brew install "${need_brew[@]}"
  fi
  if [ "$need_meson" = 1 ]; then
    MESON_VENV="$ROOT/toolchains/host-tools/meson-venv"
    if [ ! -x "$MESON_VENV/bin/meson" ]; then
      python3 -m venv "$MESON_VENV"
      "$MESON_VENV/bin/pip" install -q meson==1.9.1
    fi
    export PATH="$MESON_VENV/bin:$PATH"
  fi
  if [ "$need_glslang" = 1 ]; then
    GLSLANG_DIR="$ROOT/toolchains/host-tools/glslang-16.7.0"
    GLSLANG_URL="https://github.com/KhronosGroup/glslang/releases/download/16.7.0/glslang-16.7.0-macos-universal-release.zip"
    GLSLANG_SHA256="3836a71b3061ae97774564322bf02076d09aa1442cfad8ca304e50c31380ecfd"
    GLSLANG_BIN="$(find "$GLSLANG_DIR" \( -type f -o -type l \) -name glslangValidator 2>/dev/null | head -n1 || true)"
    if [ -z "$GLSLANG_BIN" ]; then
      mkdir -p "$ROOT/toolchains/host-tools" "$GLSLANG_DIR"
      GLSLANG_ZIP="$ROOT/toolchains/host-tools/glslang-16.7.0-macos-universal-release.zip"
      curl -fL --retry 3 "$GLSLANG_URL" -o "$GLSLANG_ZIP.part"
      mv "$GLSLANG_ZIP.part" "$GLSLANG_ZIP"
      [ "$(shasum -a 256 "$GLSLANG_ZIP" | cut -d' ' -f1)" = "$GLSLANG_SHA256" ] || {
        echo "glslang archive checksum mismatch" >&2; exit 1
      }
      unzip -oq "$GLSLANG_ZIP" -d "$GLSLANG_DIR"
      GLSLANG_BIN="$(find "$GLSLANG_DIR" \( -type f -o -type l \) -name glslangValidator | head -n1)"
      [ -n "$GLSLANG_BIN" ] || { echo "glslangValidator missing from archive" >&2; exit 1; }
    fi
    GLSLANG_DIR_BIN="$(dirname "$GLSLANG_BIN")"
    [ -f "$GLSLANG_DIR_BIN/glslang" ] && chmod +x "$GLSLANG_DIR_BIN/glslang"
    chmod +x "$GLSLANG_BIN"
    export PATH="$GLSLANG_DIR_BIN:$PATH"
  fi
fi
if brew --prefix bison >/dev/null 2>&1; then
    export PATH="$(brew --prefix bison)/bin:$PATH"
fi
case "${1:-}" in
  dock|windows|mesa-d3d12|vulkan-pe) "$ROOT/tools/build/setup-llvm-mingw.sh" ;;
esac
case "${1:-}" in
  windows)
    echo "runtime windows: initializing source dependencies"
    . "$ROOT/tools/build/rpmalloc-mirror.sh"
    git -C "$ROOT" submodule update --init --recursive wine dxmt FEX
    echo "runtime windows: checking Metal toolchain"
    xcodebuild -downloadComponent MetalToolchain
    echo "runtime windows: preparing shader headers"
    "$ROOT/tools/build/build-shader-headers.sh"
    ;;
  dock) git -C "$ROOT" submodule update --init madeira-dock ;;
esac
case "${1:-}" in
  dock) bash "$ROOT/build/madeira-dock/build.sh" --check ;;
  windows) bash "$ROOT/build/windows-runtime/build.sh" ;;
  moltenvk|zink|kosmickrisp) bash "$ROOT/tools/build/prepare-graphics.sh" "$1" ;;
  mesa-d3d12) bash "$ROOT/build/mesa-d3d12/build.sh" ;;
  vulkan-pe)
    bash "$ROOT/build/dxvk/build.sh"
    bash "$ROOT/build/vkd3d-proton/build.sh"
    ;;
  *) echo "Unknown runtime component: ${1:-}" >&2; exit 2 ;;
esac
