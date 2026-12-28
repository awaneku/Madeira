#!/usr/bin/env bash
# Compile DXMT's .metal airconv shaders to .air and embed them as C headers.
# The DXMT meson flow does this via its metalir/hexdump generators; the iOS
# static-library flow consumes the headers directly, so this step reproduces
# that generation with the same compiler, flags, and xxd embedding.
set -euo pipefail
ROOT="${ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
SRC="$ROOT/dxmt/src/airconv/shaders"
OUT="$ROOT/build/dxmt-ios/shader-headers"
SHADERS=(air_msad air_samplepos air_tessellation)

# Metal toolchain 32023 (Xcode 27) gave __metal_atomic_fetch_add_explicit a fifth
# memory-flags argument, whereas Xcode 26 defines __METAL_MEMORY_FLAGS_NONE__ while
# still expecting 4 arguments. Probe the active Metal compiler directly.
PROBE="$(mktemp "${TMPDIR:-/tmp}/madeira-metal-probe-XXXXXX").metal"
cat > "$PROBE" <<'METAL'
#include <metal_stdlib>
using namespace metal;
int p(threadgroup int *a) {
  return __metal_atomic_fetch_add_explicit(a, 1, int(memory_order_relaxed), __METAL_MEMORY_SCOPE_THREADGROUP__, __METAL_MEMORY_FLAGS_NONE__);
}
METAL
METAL_ATOMIC_5ARG=0
if xcrun -sdk macosx metal -std=metal3.1 --target=air64-apple-macos14.0 -c "$PROBE" -o "$PROBE.air" >/dev/null 2>&1; then
  METAL_ATOMIC_5ARG=1
fi
rm -f "$PROBE" "$PROBE.air"

python3 - "$SRC/air_tessellation.metal" "$METAL_ATOMIC_5ARG" <<'PY'
import re
import sys
from pathlib import Path
p = Path(sys.argv[1])
need_5arg = sys.argv[2] == "1"
s = p.read_text()
if "return atomic_fetch_add_explicit(reinterpret_cast<threadgroup atomic_int *>(out_count), 1, memory_order_relaxed);" in s:
    sys.exit(0)
call4 = "  return __metal_atomic_fetch_add_explicit(out_count, 1, int(memory_order_relaxed), __METAL_MEMORY_SCOPE_THREADGROUP__);\n"
call5 = "  return __metal_atomic_fetch_add_explicit(out_count, 1, int(memory_order_relaxed), __METAL_MEMORY_SCOPE_THREADGROUP__, __METAL_MEMORY_FLAGS_NONE__);\n"
want = call5 if need_5arg else call4
pat = re.compile(
    r"(?:#ifdef __METAL_MEMORY_FLAGS_NONE__\n.*?\n#else\n.*?\n#endif\n"
    r"|  return __metal_atomic_fetch_add_explicit\(out_count, 1, int\(memory_order_relaxed\), __METAL_MEMORY_SCOPE_THREADGROUP__(?:, __METAL_MEMORY_FLAGS_NONE__)?\);\n)",
    re.S,
)
if not pat.search(s):
    raise SystemExit(f"expected atomic call not found in {p}")
p.write_text(pat.sub(want, s, count=1))
PY

for name in "${SHADERS[@]}"; do
  [[ -f "$SRC/$name.metal" ]] || { echo "ERROR: missing shader source $SRC/$name.metal (is the dxmt submodule checked out?)" >&2; exit 1; }
  echo "shader $name: compiling"
  mkdir -p "$OUT"
  xcrun -sdk macosx metal -o "$OUT/$name.air" -c "$SRC/$name.metal" \
    -std=metal3.1 --target=air64-apple-macos14.0
  xxd -n "$name" -i "$OUT/$name.air" "$OUT/$name.h"
done
