<div align="center">

<img src="docs/media/port-logo.png" width="836" alt="Terraria OGC NX — by fi3w0">

### Old-generation console Terraria, running natively on Switch homebrew.

[![Status](https://img.shields.io/badge/status-experimental-8571bd?style=flat-square)](docs/STATUS.md)
[![Target](https://img.shields.io/badge/console-1.00_patched-7965aa?style=flat-square)](#the-port)
[![Platform](https://img.shields.io/badge/platform-Horizon_ARM64-65518c?style=flat-square)](#running)
[![License](https://img.shields.io/badge/license-upstream_terms_%2B_MIT-9a83c8?style=flat-square)](LICENSING.md)

[**Status**](#status) · [**Build**](#build) · [**Your game files**](#your-game-files) · [**Running**](#running) · [**Contribute**](CONTRIBUTING.md) · [**Credits**](NOTICE.md)

</div>

**Terraria OGC NX** is fi3w0's native Nintendo Switch homebrew port of
[PPrism's TerrariaOGC](https://github.com/PPrism/TerrariaOGC): the actual early
Xbox 360 / PlayStation 3 edition, including Ocram-era content. The Switch build
currently targets **console 1.00 with title-update patches**.

**This is a fun project made by LLMs. I do not plan to maintain it or provide
ongoing support.** Forks and experiments are welcome, with no promise of fixes,
reviews or future releases.

Bring the files from **your own Xbox 360 copy of Terraria**. No game Content,
music, fonts, retail executable, console keys or saves are supplied. Please
[support the official Terraria releases](https://terraria.org/store).

> [!WARNING]
> **Experimental homebrew. Back up your SD card and saves before testing.**
> Crashes, lost progress, corrupted files and boot problems are possible. This
> software is provided without warranty; the authors do not promise that your
> console or data cannot be damaged. Read [the risk notice](DISCLAIMER.md).

## The port

| | |
| --- | --- |
| **The original console game** | TerrariaOGC's console 1.00 patched code and content layout, including Ocram. Later 1.03/1.09 content is outside this target. |
| **Native Horizon execution** | ARM64 NRO, mono-nx full AOT, SDL2, FNA/FNA3D and FAudio over Mesa/EGL. |
| **Switch Lite first** | Tested through HomeNX in application mode. Controller prompts and broader controller/lifecycle coverage still need work. |
| **Your files stay yours** | Dedicated port directory on SD, separate from Nintendo's retail Terraria saves. Local content and builds are ignored by Git. |

The Windows projects and upstream dependency revisions remain the reference.
Most Switch integration lives under `platform/switch/`, with small `SWITCH`
conditional hooks in the game. This project is independent of Nintendo,
Re-Logic, 505 Games, Engine Software and the TerrariaOGC author.

## Status

**Early hardware testing, not a finished release.** On 2 November 2026 the user
confirmed title-screen execution, playing their own world, the added port logo
and text credit, corrected NPC health bars, and character/world persistence
after closing and reopening the game. These are user-reported smoke tests on
one Switch Lite, not a general compatibility or data-safety guarantee.

Still open:

- Audio lag needs diagnosis.
- Multiplayer is unsupported; Lidgren hits unavailable network-interface APIs.
- World-generation/loading cancellation still includes unsupported `Thread.Abort` paths.
- Save interruption/recovery, extended progression, physical button prompts and
  sustained performance need further testing. **No stable-60-FPS claim.**

See [the dated evidence and artifact hashes](docs/STATUS.md) and the
[pending edge-case matrix](docs/research/edge-cases.csv). No downloadable
release is promised by this README; build locally with the pinned tools.

## Build

The supported build host is **Linux x86_64** with Python 3.12+, Git, GNU make,
CMake and a C/C++ compiler. Content preparation also needs `ffmpeg` and
`ffprobe`. Optional host GPU/storage checks need SDL2 development files and
`pkg-config`; the GPU check also needs a working display.

From a checkout of this repository:

```sh
make bootstrap-switch
make game-deps
make bootstrap-managed
make check
make check-managed
make check-game
make switch-game
```

SDKs are checksum-pinned and extracted into ignored `.tools/`; downloads are
cached in `.cache/`. The scripts do not install system packages or modify a
console. See [the development guide](docs/switch-development.md) for pins,
requirements and failure diagnostics. The workflow has been used on the local
development machine; a separate clean-machine test is still pending.

Outputs: `build/switch-game/terraria-ogc.nro`, its `receipt.json`, and build
logs. Default builds contain no game assets or launcher artwork and retain
the upstream **trial-enabled default**. The license requires those defaults
for distributions. Do not distribute your personal NRO containing a retail
Terraria icon or any extracted game content.

<details>
<summary><b>Checks and project layout</b></summary>

```sh
make check-health-bars    # host GLES rendering of the real NPC health-bar path
make check-storage-space # real native/managed bridge, controlled SD-space results
```

| Path | Purpose |
| --- | --- |
| `TerrariaOGC/` | Upstream game and compatibility sources |
| `platform/switch/` | Switch projects, native hooks and toolchain locks |
| `scripts/` | Bootstrap, build and local asset inspection/preparation |
| `tests/`, `tools/` | Host regressions and XNB inspection |
| `docs/STATUS.md` | What was actually built and tested |
| `docs/research/` | Source audit and unresolved validation cases |

</details>

## Your game files

Use an extracted **initial-release Xbox 360 LIVE/PIRS package** from your own
copy. This parser supports a specific STFS layout; other layouts fail clearly.
PC, modern Switch and unverified PS3 files are not substitutes. Console 1.01
sprite sheets do not match this build's 1.00 coordinates.

The [official TCCS 1.0 prerequisites](https://github.com/PPrism/TCCS/releases/tag/1.0)
are also needed for replacement fonts/UI. Download and unpack them locally;
never commit or redistribute them with this source.

```sh
mkdir -p .cache/asset-inspection

# Inspect your extracted package and stage only its Content tree.
python3 scripts/inspect_stfs.py /path/to/your/terraria.stfs \
  --extract-content .cache/asset-inspection/raw \
  --report .cache/asset-inspection/verified.json

# Unpack the official Prerequisites.zip into a new local directory.
python3 -m zipfile -e /path/to/Prerequisites.zip .cache/asset-inspection/prerequisites

# Produces a NEW directory; leaves both inputs unchanged.
python3 scripts/prepare_content.py \
  .cache/asset-inspection/raw/Content \
  .cache/asset-inspection/prerequisites/Content \
  .cache/asset-inspection/prepared-v1
```

`make check-managed` must have built the inspector first. Preparation converts
XMA2/xWMA audio, overlays the prerequisites and writes file hashes. Parser,
conversion and audio-comparison limits are documented in the
[content preparation section](docs/switch-development.md#preparing-content).
It is not a general Xbox/PS3 converter or a license to share commercial files.

## Running

Use an already configured Atmosphère homebrew environment, **application
mode/title takeover**, and your own prepared content. Album applet mode is
not supported for the game. No firmware, forwarder or console modification
instructions are included in the build process.

Copy the built NRO, its matching receipt, and your locally prepared Content:

```text
sdmc:/switch/terraria-port/
├── terraria-ogc.nro
├── terraria-ogc.receipt.json    ← copy build/switch-game/receipt.json here
└── game/
    └── Content/               ← prepared-v1/Content, not the raw dump
```

Launch `terraria-ogc.nro` through HomeNX or hbmenu in application mode. The game
creates local settings and uses:

| Data | SD path |
| --- | --- |
| Settings | `switch/terraria-port/game/Settings.ini` |
| Saves | `switch/terraria-port/game/saves/console-1.00-patched/` |
| Character/world files | `Characters/Player1/` and `Worlds/Player1/` beneath that save root |
| Log | `switch/terraria-port/game.log` |

Use **Save & Quit**, wait for the title menu, then verify that the character and
world reload. Keep independent backups. A successful save does not establish
recovery from power loss or interrupted writes. After Hekate USB mass-storage
transfers, verify copies, flush writes, unmount **all** Switch SD partitions
and safely eject the USB device before leaving UMS.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md). Useful reports
include the NRO hash/receipt, launch mode, exact versions, reproduction steps
and a sanitized log. Never attach game assets, keys, saves or private dumps.
Changes should preserve the old console edition and keep host/device evidence
distinct. A [bug-report form](.github/ISSUE_TEMPLATE/bug_report.yml) is ready for
a future GitHub repository; nothing here creates one automatically.

## Licensing and credits

- **Original Switch-port contributions by fi3w0:** [MIT](LICENSES/MIT-Switch.txt),
  requiring preservation of the copyright and permission notice.
- **TerrariaOGC and changes to its game code:** the inherited
  [TerrariaOGC Usage & Source License](LICENSE.md), including noncommercial,
  attribution, asset-free and trial-default distribution conditions.
- **Supplied port logo:** [CC BY 4.0](docs/media/LICENSE.md), for rights held by
  fi3w0; no rights to third-party characters, artwork or trademarks are implied.
- **Dependencies:** their own licenses; see [NOTICE.md](NOTICE.md).

The complete game is **not MIT-licensed or unrestricted open-source software**.
Read [LICENSING.md](LICENSING.md) for scope and credit requirements and
[DISCLAIMER.md](DISCLAIMER.md) for risk terms. The original game and
TerrariaOGC are not fi3w0's work.

<div align="center">
<sub>Switch port by <a href="https://github.com/Fi3w0">fi3w0</a> · TerrariaOGC by <a href="https://github.com/PPrism/TerrariaOGC">PPrism</a><br>
Terraria by Re-Logic · Console edition by 505 Games and Engine Software</sub>
</div>
