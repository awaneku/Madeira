# Madeira's FEX patches

Changes to FEX that Madeira needs and that live in this repository, not in
the FEX submodule's repository. `apply.sh` applies them, in file-name order,
to the FEX working tree before `build/fex-arm64ec/build.sh` and
`build/fex-wow64/build.sh` build `xtajit64.dll` and `xtajit.dll`; it skips a
patch that is already applied, and `apply.sh --revert` takes them out. The
FEX submodule pin does not change.

These patches are for Madeira only and are not to be sent to FEX-Emu.

| Patch | What it fixes |
|---|---|
| `0001-windows-ios-smc-traps-per-16k-host-page.patch` | Self-modifying-code write traps per 16 KB iOS host page, both modules (The Escapists 2, Project Zomboid) |
| `0002-ios-fix-codebufferlist-deadlock-and-internal-inval.patch` | Break `CodeInvalidationMutex` <-> `CodeBufferListLock` AB-BA deadlock (`fextl::list` + splice outside lock, `OldLatest` drop outside `LatestMutex`, skip Wine memory notifications on FEX arena and JIT pool) |
| `0003-windows-ios-smc-cross-page-and-simd-fastpath.patch` | Untrap straddled next 16 KB host page on cross-page SMC stores and fast-path plain SIMD stores (`STR`/`STUR`/`STNP`/`STP`) without backpatch spinlock / SIGBUS spam |
| `0004-windows-ios-coalesce-smc-untrap-syscalls.patch` | Query all 4 KB sub-pages of a 16 KB host page under one `IntervalsLock` shared lock and coalesce contiguous identical-protection runs into a single `NtProtectVirtualMemory` syscall in `UntrapHostPage` |
| `0005-perf-readfile-fastpath-l1miss-and-compile-batch.patch` | Add shared-lock `IntersectsRWX()` fast-reject before `ThreadCreationMutex`/`CodeInvalidationMutex` on `NtReadFile` (both ARM64EC and WOW64), sample `IosL1Misses` every 256 L1 misses to eliminate cross-core cache-line bouncing, and deduplicate `MarkGuestExecutableRange` calls per 16 KB host page inside `CompileBlock` |

A patch must apply on the current FEX pin. When the pin moves, rebase the
patches onto it (or drop a patch the new pin already covers).
