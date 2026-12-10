#!/usr/bin/env python3
"""Guard unreserved sub-ranges of the 0x140000000 executable window when ml1034 fails (Run 2 BAD POOL)."""
from pathlib import Path

root = Path(__file__).resolve().parents[2]
swift = (root / 'app/Madeira/StikJITHelper.swift').read_text()

# 1. Source wiring checks
assert 'static func clipExeWindow(' in swift
guard_idx = swift.index('if !skipWindow && !windowHeld {')
release_idx = swift.index('vm_deallocate(mach_task_self_, earlyPoolBase, vm_size_t(earlyPoolSize))')
assert guard_idx < release_idx, 'free gaps inside the executable window must be plugged BEFORE releasing earlyPoolBase'
guard_block = swift[guard_idx:release_idx]
assert 'freeRuns(exeWinBase, exeWinBase + exeWinSize, minSize: 0x4000)' in guard_block
assert 'plugs.append((a, vm_size_t(gap.size)))' in guard_block

census = swift[swift.index('var holes: [(base: vm_address_t, size: vm_address_t)] = []'):
               swift.index('let largest = holes.map { $0.size }.max() ?? 0')]
assert 'if !skipWindow {\n                holes = clipExeWindow(holes, window: (exeWinBase, exeWinSize), minSize: 64 << 20)\n            }' in census

plug_free_idx = swift.index('for (a, sz) in plugs { vm_deallocate(mach_task_self_, a, sz) }')
rx_loop_idx = swift.index('for attempt in 0..<3 {')
assert rx_loop_idx < plug_free_idx, 'plugs must remain held until after debugger RX allocation'


def clip_exe_window(holes, win_base, win_size, min_size):
    win_lo, win_hi = win_base, win_base + win_size
    out = []
    for base, size in holes:
        lo, hi = base, base + size
        if hi <= win_lo or lo >= win_hi:
            if size >= min_size:
                out.append((base, size))
        else:
            if lo < win_lo and win_lo - lo >= min_size:
                out.append((lo, win_lo - lo))
            if hi > win_hi and hi - win_hi >= min_size:
                out.append((win_hi, hi - win_hi))
    return out


def pool_run_size(available, wanted):
    granule = 16 << 20
    request = ((wanted + granule - 1) // granule) * granule
    return min((available // granule) * granule, request)


# 2. Pure clipExeWindow unit tests
MB = 1 << 20
WIN_BASE = 0x140000000
WIN_SIZE = 128 * MB

assert clip_exe_window([(0x140000000, 128 * MB)], WIN_BASE, WIN_SIZE, 64 * MB) == []
assert clip_exe_window([(0x147800000, 565 * MB)], WIN_BASE, WIN_SIZE, 64 * MB) == [(0x148000000, 557 * MB)]
assert clip_exe_window([(0x138000000, 320 * MB)], WIN_BASE, WIN_SIZE, 64 * MB) == [
    (0x138000000, 128 * MB),
    (0x148000000, 64 * MB),
]
assert clip_exe_window([(0x13F000000, 16 * MB + 128 * MB)], WIN_BASE, WIN_SIZE, 64 * MB) == []

# 3. Exact Run 2 geometry regression model (iPhone 17 Pro Max, iOS 27.2.1):
# Occupied: [0x143d00000, 0x147800000) OS malloc tag=1, stack guard at 0x16ad08000..0x16b6c8000,
# shared region at 0x180000000. Early placeholder held [0x148000000, 0x16a000000).
# After releasing placeholder:
#   - Without window-gap plug: [0x147800000, 0x148000000) (8 MB) coalesces with [0x148000000, 0x16ad08000)
#     -> 0x147800000+565MB -> shrinks 896MB to 560MB -> first-fit lands on 0x147800000 (hits window -> BAD POOL).
#   - With window-gap plug ([0x147800000, 0x148000000) guarded): hole starts at 0x148000000 (557 MB)
#     -> shrinks 896MB to 544MB -> first-fit lands cleanly on 0x148000000 with zero window overlap.
unplugged_holes = [(0x12a38c000, 156 * MB), (0x135c00000, 225 * MB), (0x147800000, 565 * MB), (0x16b6c8000, 329 * MB)]
old_largest = max(sz for _, sz in unplugged_holes)
old_fit = pool_run_size(old_largest, 896 * MB)
assert old_fit == 560 * MB
first_fit_old = next((b for b, s in unplugged_holes if s >= old_fit), None)
assert first_fit_old == 0x147800000 and first_fit_old < WIN_BASE + WIN_SIZE

plugged_holes = clip_exe_window(unplugged_holes, WIN_BASE, WIN_SIZE, 64 * MB)
new_largest = max(sz for _, sz in plugged_holes)
new_fit = pool_run_size(new_largest, 896 * MB)
assert new_fit == 544 * MB
first_fit_new = next((b for b, s in plugged_holes if s >= new_fit), None)
assert first_fit_new == 0x148000000
assert not (first_fit_new < WIN_BASE + WIN_SIZE and first_fit_new + new_fit > WIN_BASE)

print('PASS: window gap plugging and clipExeWindow prevent Run 2 BAD POOL coalescing into 0x140000000')
