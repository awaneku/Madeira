<p align="center">
  <img src="docs/assets/banner.png" alt="Madeira: Bringing PC gaming to your iPhone." width="100%">
</p>

<p align="center">
  <a href="https://github.com/willfaust/Madeira/releases/latest"><img src="https://img.shields.io/github/v/release/willfaust/Madeira?label=Download&style=for-the-badge&color=brightgreen" alt="Download the latest release"></a>
  &nbsp;
  <a href="docs/guides/README.md"><img src="https://img.shields.io/badge/Guides-step%20by%20step-0A84FF?style=for-the-badge" alt="Step by step guides"></a>
  &nbsp;
  <a href="https://discord.gg/4t5mNjwCn7"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fdiscord.com%2Fapi%2Finvites%2F4t5mNjwCn7%3Fwith_counts%3Dtrue&query=%24.approximate_member_count&suffix=%20members&label=Discord&logo=discord&logoColor=white&color=5865F2&style=for-the-badge" alt="Join the Madeira Discord"></a>
</p>

**Madeira runs Windows PC games on your iPhone or iPad.** No jailbreak, free and open source.

<p align="center">
  <img src="docs/assets/screenshots/madeira.avif" alt="Madeira in motion: the library, a game's page and the store, then twenty games being played, from Counter-Strike 2 and Call of Duty: Black Ops III to Viewfinder. Each clip names the player who recorded it." width="100%">
</p>

## Guides

Tap a guide. The clips show where to tap.

<table>
<tr>
<td align="center" valign="top" width="50%"><a href="docs/guides/01-install-madeira.md"><b>Install Madeira</b><br><br><img src="docs/guides/clips/01-6.webp" alt="Install Madeira" width="150"></a></td>
<td align="center" valign="top" width="50%"><a href="docs/guides/02-steam-sign-in.md"><b>Sign in to Steam</b><br><br><img src="docs/guides/clips/02-1.webp" alt="Sign in to Steam" width="150"></a></td>
</tr>
<tr>
<td align="center" valign="top" width="50%"><a href="docs/guides/11-add-a-game.md"><b>Add a game</b><br><br><img src="docs/guides/clips/11-3.webp" alt="Add a game" width="150"></a></td>
<td align="center" valign="top" width="50%"><a href="docs/guides/03-steam-starts-and-launch-options.md"><b>Fix a game that closes</b><br><br><img src="docs/guides/clips/03-1.webp" alt="Fix a game that closes" width="150"></a></td>
</tr>
</table>

**More:** [Turn on JIT](docs/guides/09-jit-and-vpn.md) · [Turn on Memory+](docs/guides/17-memory-plus.md) · [Update Madeira](docs/guides/14-updating-madeira.md) · [Controllers and touch](docs/guides/12-controllers-and-touch-controls.md) · [External drives](docs/guides/13-storage-and-external-drives.md) · [Get Help](docs/guides/07-get-help-and-share-logs.md) · **[All 17 guides](docs/guides/README.md)**

## Install

You need an iPhone or iPad on **iOS 26 or later** and an Apple ID. A free one works.

**SideStore or AltStore:** open **Sources**, tap **+**, paste this address and install Madeira from there. New versions then show up by themselves.

```
https://raw.githubusercontent.com/camhoc/Madeira/main/apps.json
```

**Sideloadly or Plume:** download the IPA from the [latest release](https://github.com/willfaust/Madeira/releases/latest) and install it.

Then open Madeira and follow the setup. It turns on JIT and signs you in to Steam.

A free Apple ID signs the app for 7 days. Refresh it with the app that installed it; your games and saves stay.

## What it does

<p align="center">
  <img src="docs/assets/screenshots/library.png" alt="Library: your installed games" width="23%">
  <img src="docs/assets/screenshots/game-page.png" alt="Game page: play, get help, and settings for one game" width="23%">
  <img src="docs/assets/screenshots/store.png" alt="Store: games you own, ready to install" width="23%">
  <img src="docs/assets/screenshots/settings.png" alt="Settings: JIT, memory and graphics" width="23%">
</p>

- **Your stores:** Steam, Epic Games, GOG, itch.io, EA app, Amazon Games and Xbox.
- **Your saves:** Steam Cloud, with a backup of anything a sync replaces.
- **Your controls:** Bluetooth controllers, touch controls, keyboard, mouse and trackpad.
- **Your settings:** graphics, memory and fixes for each game.

| Topic | Document |
|---|---|
| Building from a clean checkout | [`docs/BUILDING.md`](docs/BUILDING.md) |
| StikDebug and built-in JIT setup | [`docs/JIT.md`](docs/JIT.md) |
| The game library | [`docs/LIBRARY.md`](docs/LIBRARY.md) |
| Steam sign-in, library and downloads | [`docs/STEAM_SIGNIN.md`](docs/STEAM_SIGNIN.md), [`docs/STEAM_LIBRARY.md`](docs/STEAM_LIBRARY.md) |
| Steam Cloud saves | [`docs/STEAM_CLOUD.md`](docs/STEAM_CLOUD.md) |
| Madeira Dock (the Steam client) | [`docs/MADEIRA_DOCK.md`](docs/MADEIRA_DOCK.md) |
| 32-bit games (WoW64) | [`docs/WOW64.md`](docs/WOW64.md) |
| Controllers and touch controls | [`docs/CONTROLLERS.md`](docs/CONTROLLERS.md) |
| Keyboard, mouse and trackpad | [`docs/KEYBOARD_MOUSE.md`](docs/KEYBOARD_MOUSE.md) |
| Audio and video | [`docs/MEDIA.md`](docs/MEDIA.md) |
| Branch notes (`fix/ci-media-jit-pool`) | [`docs/BRANCH_NOTES_FIX_CI_MEDIA_JIT_POOL.md`](docs/BRANCH_NOTES_FIX_CI_MEDIA_JIT_POOL.md) |
| Licensing in detail | [`docs/LICENSING.md`](docs/LICENSING.md) |

## What changed on `fix/ci-media-jit-pool`

This branch focuses on Media Foundation video playback, FEX runtime stability, JIT pool reliability, the in-game performance overlay, and GitHub Actions CI compatibility on `macos-26-intel`:

- **Media Foundation MP4 & DXGI playback:** Enabled 64-bit MP4 playback (`winegstreamer` / VideoToolbox / AudioToolbox), preserved DXGI samples in `mfreadwrite`, fixed `video_processor` flush/write locks, added an ARM64 NEON NV12→RGB fast path, and enabled iOS DXMT shared textures with keyed-mutex + GPU fence synchronization.
- **FEX freeze & livelock fixes:** Broke the `CodeInvalidationMutex` ↔ `CodeBufferListLock` AB-BA deadlock, skipped internal FEX arena/JIT pool memory notifications, untrapped straddled next 16 KB host pages on cross-page SMC stores, and added a SIMD store fast path (`STR`/`STUR`/`STNP`/`STP`) to avoid backpatch spinlock contention.
- **JIT pool & performance overlay:** Defaulted `pool-split` to `1` with a `<640 MB` warning gate, guarded the `0x140000000` executable window during placement, and added the missing visible `JIT` cell (`used/total` MB) to `LibraryMetrics` in the in-game overlay.
- **CI runner support:** Updated `.github/workflows/build.yml` and build scripts to run on `macos-26-intel` with `x86_64` host tool fallbacks.

For full technical details, patch layout, verification results, and known issues, see [`docs/BRANCH_NOTES_FIX_CI_MEDIA_JIT_POOL.md`](docs/BRANCH_NOTES_FIX_CI_MEDIA_JIT_POOL.md).

## Licensing

[How it works](docs/HOW_IT_WORKS.md) · [Build from source](docs/BUILDING.md) · [All documentation](docs/README.md) · [Contributing](CONTRIBUTING.md)

## Credits

Created by **Will Faust** and led by **camhawk**, with **Nick**, **BOR1NG**, **Jfishin**, **Jesse**, **Dan Perks**, **bahacan16**, **spitefulowl**, **meshoklv**, **TheHadesc** and many more. Built on [Wine](https://www.winehq.org/), [FEX-Emu](https://github.com/FEX-Emu/FEX) and [DXMT](https://github.com/3Shain/DXMT). See the [full credits](CREDITS.md).

Licensed under [GPL-3.0-or-later](LICENSE) with the [Madeira Converter Exception](LICENSE-EXCEPTION.md). [Licensing details](docs/README.md#licensing)
