#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
JOBS="${JOBS:-$(sysctl -n hw.ncpu 2>/dev/null || echo 8)}"
export ROOT JOBS

log() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
die() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }

[[ "$(uname -s)" == "Darwin" ]] || die "Madeira must be built on macOS with Xcode."
command -v xcodebuild >/dev/null || die "Xcode is required. Install it from the App Store first."
command -v xcrun >/dev/null || die "Xcode command-line tools are required."
command -v brew >/dev/null || die "Homebrew is required: https://brew.sh"
command -v python3 >/dev/null || die "python3 is required (ships with Xcode command-line tools)."

log "Installing build dependencies"
if [[ "$(uname -m)" != "x86_64" ]]; then
  brew install cmake ninja meson pkg-config autoconf automake libtool bison flex sevenzip llvm protobuf
  export PATH="$(brew --prefix bison)/bin:$(brew --prefix llvm)/bin:$PATH"
else
  need_brew=()
  command -v autoconf >/dev/null || need_brew+=(autoconf)
  brew list libtool >/dev/null 2>&1 || need_brew+=(libtool)
  [ -x "$(brew --prefix bison 2>/dev/null)/bin/bison" ] || need_brew+=(bison)
  command -v protoc >/dev/null || need_brew+=(protobuf)
  if [ ${#need_brew[@]} -gt 0 ]; then
    brew install "${need_brew[@]}"
  fi
  if ! command -v meson >/dev/null; then
    MESON_VENV="$ROOT/toolchains/host-tools/meson-venv"
    if [ ! -x "$MESON_VENV/bin/meson" ]; then
      python3 -m venv "$MESON_VENV"
      "$MESON_VENV/bin/pip" install -q meson==1.9.1
    fi
    export PATH="$MESON_VENV/bin:$PATH"
  fi
  export PATH="$(brew --prefix bison)/bin:$(brew --prefix llvm@20)/bin:$PATH"
  if ! command -v 7zz >/dev/null; then
    SEVENZ_DIR="$ROOT/toolchains/host-tools/7zip-26.06"
    SEVENZ_URL="https://github.com/ip7z/7zip/releases/download/26.06/7z2606-mac-x64.tar.xz"
    SEVENZ_SHA256="3af68b124052da7fc2a246c96b0bea6a68bfee389baa788f4cead1a133445586"
    SEVENZ_BIN="$(find "$SEVENZ_DIR" -type f -name 7zz 2>/dev/null | head -n1 || true)"
    if [ -z "$SEVENZ_BIN" ]; then
      mkdir -p "$ROOT/toolchains/host-tools" "$SEVENZ_DIR"
      SEVENZ_TAR="$ROOT/toolchains/host-tools/7z2606-mac-x64.tar.xz"
      curl -fL --retry 3 "$SEVENZ_URL" -o "$SEVENZ_TAR.part"
      mv "$SEVENZ_TAR.part" "$SEVENZ_TAR"
      [ "$(shasum -a 256 "$SEVENZ_TAR" | cut -d' ' -f1)" = "$SEVENZ_SHA256" ] || {
        echo "7zip archive checksum mismatch" >&2; exit 1
      }
      tar -xJf "$SEVENZ_TAR" -C "$SEVENZ_DIR"
      SEVENZ_BIN="$(find "$SEVENZ_DIR" -type f -name 7zz | head -n1)"
      [ -n "$SEVENZ_BIN" ] || { echo "7zz missing from archive" >&2; exit 1; }
    fi
    chmod +x "$SEVENZ_BIN"
    export PATH="$(dirname "$SEVENZ_BIN"):$PATH"
  fi
fi

log "Checking out submodules"
# shellcheck source=build/rpmalloc-mirror.sh
. "$ROOT/tools/build/rpmalloc-mirror.sh"
git -C "$ROOT" submodule update --init --recursive

log "Validating bundled Wine prefix"
bash "$ROOT/tools/check-prefix-template.sh" "$ROOT/app/Madeira/prefix-template.tar.gz"

"$ROOT/tools/build/setup-llvm-mingw.sh"
bash "$ROOT/build/xgameruntime/build.sh"
bash "$ROOT/build/webwindow/build.sh"
# Madeira Dock: without dockhost.exe in the bundle the app hides Dock and the Steam library.
log "Building Madeira Dock"
"$ROOT/build/madeira-dock/build.sh"
"$ROOT/tools/build/build-wine.sh"
"$ROOT/tools/build/build-fex-ios.sh"
"$ROOT/build/rppairing-ios/build.sh"
bash "$ROOT/build/xodus-ios/build.sh"
"$ROOT/tools/build/build-freetype-ios.sh"

log "Building GnuTLS stack for iOS"
"$ROOT/build/gnutls-ios/build.sh"
"$ROOT/tools/build/sync-gnutls-libs.sh"

log "Building FFmpeg for iOS"
"$ROOT/build/ffmpeg/build.sh"

log "Bootstrapping wineserver"
"$ROOT/build/wineserver/build.sh"

log "Building Wine unix libraries"
"$ROOT/build/ntdll-unix/build.sh"
"$ROOT/build/win32u-unix/build.sh"

"$ROOT/tools/build/build-llvm-ios.sh"
# Xcode 26 installs the Metal compiler separately; returns at once when present.
xcodebuild -downloadComponent MetalToolchain >/dev/null 2>&1 || true
"$ROOT/tools/build/build-shader-headers.sh"
"$ROOT/tools/build/build-dxmt-ios.sh"
"$ROOT/tools/build/prepare-vcruntime.sh"
"$ROOT/build/stage-licenses.sh"
"$ROOT/tools/fetch-soundfont.sh"
"$ROOT/tools/stage-icu-data.sh"

log "Building and verifying the bundled runtime components"
# Local builds rebuild from source. CI may reuse only fully verified inputs.
python3 "$ROOT/tools/build/runtime-components.py" build all
if [[ "${GITHUB_ACTIONS:-}" != true ]]; then
  "$ROOT/build/wine-i386/build.sh"
fi
"$ROOT/tools/build/package-ipa.sh"

printf '\n\033[1;32mDone: %s/dist/Madeira.ipa\033[0m\n' "$ROOT"
