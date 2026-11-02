# Switch development

This branch targets the actual Ocram-era console edition through TerrariaOGC.
The current game target is console 1.00 patched (`VERSION_INITIAL;IS_PATCHED`),
matching the supplied assets. Two asset-free diagnostics now build:
a native SDL2 probe and a full-AOT C#/FNA probe. Neither contains Terraria game
logic or commercial content. Compilation and selected host checks pass;
the user has reported a successful FNA smoke test on the Lite through HomeNX.
See `docs/STATUS.md` for the tested artifact and evidence limits.

## Build the diagnostic on Linux x86_64

Requirements: Python 3.12+, GNU make, Git, and an Internet connection for the
first bootstrap. No root access or running Docker daemon is needed.

```sh
make bootstrap-switch
make check
make switch-probe
```

The bootstrap downloads about 672 MiB from the official
`devkitpro/devkita64:20260219` image, pinned to its Linux/amd64 manifest digest
in `platform/switch/toolchain.lock.json`. Cached manifests and compressed layers
are SHA-256 verified. Only selected SDK components are extracted using Python's
safe archive filter. Package-manager metadata, OS files, and other platform
compilers are not needed or installed. The SDK is local under `.tools/`, with
downloads under `.cache/`; neither is committed. Initial extraction failures
can be retried from the verified archive cache. Unsupported whiteouts within
selected SDK components fail clearly instead of pretending to apply a layer.

This local extraction is a project build convenience, not a replacement for
devkitPro's supported package-manager installation. The project does not
modify `/opt`, system services, global configuration, or your shell profile.
For an existing installation, set `DEVKITPRO` when building; its pin is then
recorded as unverified/external rather than attributed to the pinned image.

Outputs:

- `build/switch-probe/terraria-platform-probe.nro`: the diagnostic.
- `build/switch-probe/receipt.json`: source hashes, Git state, compiler/SDL
  versions, toolchain provenance, binary hash, and explicit verification limits.
- ELF, linker map, and object files in the same ignored directory.

The build uses warnings as errors, verifies that the ELF is ARM64 and the NRO
has an NRO0 header, and fails on compiler/linker/packager errors. These are
format/build checks, not evidence that graphics, input or lifecycle work on a
real Switch. A successful bootstrap also does not integrate mono-nx.

## Optional hardware check

The build never installs or sends anything to a console automatically.
If testing manually, copy the NRO to a directory such as
`sdmc:/switch/terraria-port/` and launch hbmenu in **application mode**, normally
by holding R while launching an installed game. Do not update firmware for this
test. The exact Horizon and Atmosphère versions must be recorded with results.

The console page displays raw held buttons and both sticks. Physical A starts
the graphics view if application mode and writable log storage are available.
Physical Plus exits. In applet mode graphics is disabled explicitly.

In the graphics view:

- Top: red, green, blue patches. Bottom: a moving white marker.
- Two grey squares: left/right sticks, with white position markers.
- Button row: SDL's controller enum order; held buttons turn white. This is
  deliberately a diagnostic index row, not final Nintendo glyphs or gameplay
  mapping. Compare physical raw button masks with SDL masks in the log.
- Two green bars: SDL left/right trigger values.
- A red bar at y=100 indicates that no mapped SDL controller is attached.
- Physical Minus returns to the text page; physical Plus exits.

Logs append to **`sdmc:/switch/terraria-port/probe.log`**. This dedicated path is
the only persistent file the diagnostic creates. It records launch mode,
encoded firmware version, memory-query results, renderer/controller names,
button/trigger changes, lifecycle events received through SDL, errors and exit.
It does not read or write Terraria saves. A log write failure is displayed;
the diagnostic does not treat an unlogged test as verified success.

Record the NRO hash and actual observations: correct colors, smooth marker,
both sticks, each face button, shoulders, triggers, D-pad, stick clicks,
Minus/Plus, HOME and sleep/resume. Check another launch after exit. Save the log
outside Git. Do not mark an edge-case row passed merely because the screen is
visible. A C/SDL2 test does not exercise FNA's chosen graphics profile, Mono's
allocator/threads, AOT reflection, audio, or game performance.

## Build the C#/FNA diagnostic

On Linux x86_64, also provide CMake, a host C/C++ compiler and unzip support
through Python's standard library. Keep both SDKs local:

```sh
make bootstrap-switch
make game-deps
make bootstrap-managed
make check
make check-managed
make managed-probe
```

The managed lock file pins .NET SDK 9.0.102 and mono-nx rel-3, including published
SDK checksums and the matching mono-nx source commit. The bootstrap verifies
those checksums before extraction. The mono-nx source is a Git submodule;
`make bootstrap-managed` initializes only that checkout, not its unrelated
runtime/test dependency trees. No global .NET or `/mono` installation is used.

The builder compiles the pinned FNA sources and the generated-texture sample,
then static SDL2/FNA3D/FAudio. It trims the runtime with FNA explicitly rooted,
full-AOT compiles all 35 resulting assemblies for Horizon ARM64, registers their
actual module symbols, links mono-nx, and packages matching metadata, ICU data
and configuration in RomFS. Native import tables come from exported functions
in the target archives; missing functions are not fabricated. The original
Windows projects are unchanged.

Outputs:

- `build/managed-probe/terraria-fna-probe.nro`: approximately 124 MiB.
- `build/managed-probe/receipt.json`: artifact hash, SDK pins, source revisions,
  source/DLL/AOT-object hashes, Git state and verification limits.
- `build/managed-probe/logs/`: separate build, trim, AOT and link logs.

Host checks exercise FNA vector math and the embedded SpriteEffect resource.
They do not initialize graphics/audio. Upstream compiler/analyzer warnings and
ILLink reflection warnings remain visible in build logs; trim completeness
and generic content-reader paths still need review and execution tests.
Compilation of every AOT module does not establish those runtime properties.
AOT output is not claimed to be byte-identical between builds: use the receipt
for the particular NRO tested.

For a manual hardware check, launch this NRO through hbmenu in application
mode. It should show RGB patches, a moving white marker, and two stick
indicators. The XNA A action plays a generated 440 Hz tone; SDL's physical
mapping must be checked (normally the lower Switch B button). Plus exits.
Check both sticks, audio, HOME/sleep/resume and another launch after exit.
Logging uses `sdmc:/switch/terraria-port/managed-probe.log`; retain that log,
the receipt, exact firmware versions and observations outside Git. Early
RomFS/SD/configuration errors have a console error page. The pinned runtime's
process-exit workaround is retained in `probe.ini`. No application has been
installed or run on a console by this build.

## Build the console-1.00 patched game

With both SDKs and pinned dependencies already bootstrapped:

```sh
make check-game
make switch-game
```

This uses `platform/switch/game/Terraria.Switch.csproj`, separate from Windows,
with `VERSION_INITIAL;IS_PATCHED;SWITCH`. The build restores the checksum-locked upstream
Newtonsoft.Json version, compiles the actual gameplay and existing support
sources, preserves the game/FNA assemblies through trimming, full-AOT compiles,
validates/places Mono's relative method tables near their code, and packages
an asset-free ARM64 NRO. Build logs retain compiler/analyzer/ILLink warnings.

Outputs are `build/switch-game/terraria-ogc.nro`, `receipt.json`, native objects,
RomFS metadata and logs. The user has reached the title screen and played a
world on the Lite and confirmed save persistence across a full game restart;
see STATUS for dated artifacts
and evidence. A generated NRO is not evidence of generic AOT completeness or
save/world correctness.
The host `--verify-managed` check avoids graphics and game initialization; it
checks the selected console version, trial default and Guide async contract.
The cross-toolchain test reproduces the method-table range failure before
applying the fix and verifies that mixed data is rejected.

Default builds use no icon and stay asset-free. For a personal build, the
title thumbnail of the user's own Xbox package can become the launcher icon:

```sh
python3 scripts/inspect_stfs.py .cache/asset-inspection/terraria-xbla.stfs --extract-icon .cache/icon/terraria-title.png
python3 scripts/build_managed_probe.py --game --icon .cache/icon/terraria-title.png
```

The 64×64 PNG is scaled to a 256×256 JPEG with nearest-neighbour filtering. The
receipt then sets `assets_bundled: true` and records the icon hashes, because
that NRO contains commercial artwork. Do not distribute it.

An optional `--splash-logo PATH` adds a local PNG after Engine Software's splash.
The PNG must fit 960×540; it is centered at its original pixel size with
nearest-neighbor sampling, a 120-frame hold and 16-frame fades. Its bytes go to
`romfs:/port-logo.png`; the receipt records dimensions and SHA-256 and marks
the build as containing artwork. This option requires `--game`. No supplied
artwork is added to Git. Without the option the original splash sequence is
used. The Switch title screen separately displays `Switch port - Made by fi3w0`.

The solid-rectangle texture uses RGBA on Switch: GLES rejects the pinned
FNA3D driver's RGB8 upload from packed Bgr565 data, which made health fills
black. `make check-health-bars` is an optional host GPU regression using the
real `NPC.DrawInfo`, its rectangle helpers and its white-texture initialization.
It needs host CMake, SDL2 development files and a working graphics display;
it builds the pinned FNA3D into `build/host-fna3d` and forces GLES 3. Output
and the rendered full/half/low-health bars remain in `build/health-bar-check`.
It uses no game assets and does not establish Switch hardware correctness.

The pinned mono-nx managed `DriveInfo.AvailableFreeSpace` returns a constant
zero. Switch save-space checks therefore call `terraria_get_sd_free_space`
through the port's native import resolver, using libnx `statvfs("sdmc:/")`.
Native errors remain errors and a full card still returns zero. The earlier
System.Native space-info wrapper is removed because that managed getter never
called it. `make check-storage-space` loads the pinned managed assembly to
reproduce the zero, then tests the real managed/native bridge with controlled
available/full/error `statvfs` results. It needs a host C compiler and SDL2
development files; it touches no console or user saves.

For a future authorized transfer, the NRO belongs under `switch/terraria-port/`.
Prepared Content belongs under `sdmc:/switch/terraria-port/game/Content/`.
The native host establishes that game working directory before Mono starts;
SDL2 base/preference path wrappers keep assets/settings there and FNA saves
under `game/saves/console-1.00-patched/`. Mono metadata stays read-only in RomFS.
Logs use `sdmc:/switch/terraria-port/game.log`. Do not copy the raw Content set
and assume conversion is complete. No game NRO or assets were transferred in
this milestone. Always flush, unmount all Switch partitions and eject after
any authorized Hekate UMS transfer.

The Switch dialog adapter removes Forms, retains visibility until End,
renders messages using the game's font/panel primitives and calls the libnx
software keyboard for text entry. These paths require device testing after
content is ready; the successful FNA probe does not exercise them. Software
keyboard APIs were checked in the pinned SDK headers and the
[libnx implementation](https://github.com/switchbrew/libnx/blob/master/nx/source/applets/swkbd.c).
Inherited Thread.Abort and delegate BeginInvoke paths remain unsupported
runtime risks. Do not declare world-generation cancellation or multiplayer
ready merely because their code compiles.

## Asset inspection and next stage

**Real gameplay requires version-matched console assets.** Neither probe needs
them. The expected first gameplay input is a verified, converted Xbox 360
console 1.01 Content folder. PC or Nintendo retail Switch Content is not a
substitute; PS3 conversion remains unverified. Never convert over the only
source copy. Keep commercial content and private inspection reports out of Git.

The supplied RAR passed archive checks. Its LIVE/STFS package was inspected
without running any contained executable. The local inspector verifies all
supported hash tables, data blocks and file chains before optionally staging
only `Content/`. It supports single-backing-table LIVE/PIRS packages up to
28,900 data blocks and rejects other layouts. SHA-1 consistency does not verify
the publisher's RSA signature or prove a specific game revision.

For an already extracted STFS package (the RAR itself is not the input):

```sh
python3 scripts/inspect_stfs.py .cache/asset-inspection/terraria-xbla.stfs --extract-content .cache/asset-inspection/raw --report .cache/asset-inspection/verified.json
.tools/dotnet/dotnet build tools/asset-inspect/XnbInspect.csproj -c Release
.tools/dotnet/dotnet tools/asset-inspect/bin/Release/net9.0/XnbInspect.dll .cache/asset-inspection/raw/Content/Fonts/big.xnb
```

The supplied package passed 8,466 data-block hashes and 291 file-chain checks;
234 unconverted Content files were staged locally. All 230 XNB files passed
bounded decompression and reader/texture-metadata checks using the pinned FNA
LZX decoder: 115 texture, 103 sound and 12 sprite-font roots. This does not test
GPU upload, playback or complete content-object loading.

The font roots are SpriteFont objects, whereas TerrariaOGC's replacement-font
loader expects prepared texture inputs. The package also lacks prepared
`Content/UI/XBController.xnb`, `Content/Achievements` and `Content/ExtMusic`.
The converter's supplemental inputs and version-specific transformations
remain unresolved; the source package's console-1.01 compatibility is not
established. Do not request another download before checking those requirements.

### Preparing Content

`scripts/prepare_content.py` builds a new ignored Content directory from the
staged raw package and the official TCCS 1.0 `Prerequisites.zip` contents. It
never modifies its inputs, refuses an existing output directory and requires
host `ffmpeg`/`ffprobe` plus a built `XnbInspect` (`make check-managed`):

```sh
python3 scripts/prepare_content.py .cache/asset-inspection/raw/Content .cache/asset-inspection/prerequisites/Content .cache/asset-inspection/prepared-v1
```

It copies raw Content except `Fonts/` and `Sounds/`, overlays the prerequisite
DDS/TGA fonts, UI and achievements, and converts audio to MS-ADPCM with
128-byte blocks (the TCCS default):

- 103 XMA2 SoundEffect XNBs are exported, decoded by ffmpeg and repacked as
  uncompressed little-endian `XNBw` SoundEffect XNBs, keeping the original
  loop/duration fields.
- The 19 simple cues in the big-endian XACT 46/44 wave bank become xWMA
  containers and then `Content/ExtMusic/<cue>.wav`, the names
  `SoundManager` matches against `MusicCueNames`.

Each converted file is decoded again as a check. `manifest.json` records
per-file SHA-256s, ffmpeg's version and explicit `false` flags for game loading,
playback and revision matching. Unsupported bank layouts, complex cues and
format drift fail. `tests/test_prepare_content.py` covers these paths with
synthetic data.

For initial-release content TCCS instead applies `Patches/Sounds.pat`, an
xdelta3 VCDIFF whose source is a zip that `ZipFile.CreateFromDirectory`
builds from the Sounds folder on the converting machine. Nothing establishes
that the patch author's source zip can be reproduced byte for byte, so the
patch is unused. The decoded console audio may therefore differ from
TCCS's output. That difference has not been compared by ear or sample.

The FNA sample now has a successful user hardware smoke test. The next milestone
is title-screen execution of the game build with the prepared Content.
Consult `docs/STATUS.md` for current evidence and the source audit for remaining
risks. Honor upstream `LICENSE.md`, including asset-free, trial-default game
distributions and attribution.

## Reference provenance

The diagnostic was written against the actual headers/libraries in the pinned
SDK. The Switchbrew application, SDL2 and SD examples were inspected at
`switchbrew/switch-examples@669786898205b7beb25ff1731e72982e6d0397d3` for lifecycle,
input and build patterns. No terrabuilder-nx implementation was imported.
The SDK retains its third-party notices in its `licenses/` directory; keep
applicable notices with any redistribution of linked binary components.

Codex automatically discovers `AGENTS.md`; `AGENT.md` and `agent.md` point to the
same rules to accommodate the requested names. The official guidance is
[Custom instructions with AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md).
