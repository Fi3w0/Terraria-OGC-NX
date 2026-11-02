# TerrariaOGC on Switch Lite: source and feasibility audit

Research date: 25 October 2026. Target: the PS3/Xbox 360 Ocram edition running on Horizon OS under Atmosphère, using the Lite's integrated controls. This is a research deliverable, not a working port or an FPS measurement. No game assets were obtained or bundled, and no console settings were changed.

## Assessment

A native homebrew port has a credible technical route, but substantial integration remains unproven. The appropriate next commitment is a small framework experiment, followed by a playable prototype if it succeeds. It is premature to promise a finished game, final old-gen content, or locked 60 FPS.

The closest supporting evidence is [terrabuilder-nx](https://github.com/JohnUzoka/terrabuilder-nx), a desktop-Terraria Switch pipeline with actual FNA3D/FAudio native integration code. Its build recipes provide a much stronger starting point than creating all the framework support afresh. It targets modern PC Terraria, so its game patches and assets do not implement the requested console edition. Its clean-machine toolchain path is incomplete, and its hardware claims have not been independently reproduced here.

[Nx!Stream](https://github.com/exelix11/nx-stream) supplies a second precedent with interpreter and standalone Mono AOT build paths. Its OpenTK renderer and audio system differ from TerrariaOGC's dependencies.

Source audit inventory: **192 C# files, 184,915 lines, 18 files containing `unsafe`**, including support stubs and all conditional version branches. These counts come from `audit_sources.py`, not a claim that every line received a manual correctness review. High-risk startup, rendering, input, persistence, assets, and runtime paths were inspected directly. `edge-cases.csv` records the validation scenarios; none is marked as having passed on hardware.

## Exact sources examined

| Source | Revision | Local directory / relevance |
| --- | --- | --- |
| [PPrism/TerrariaOGC](https://github.com/PPrism/TerrariaOGC) | `d83bbf0b7cbf58dc228f8856697bb0eb5de7dc27` | `/home/fiw/TerrariaOGC-switch`; primary game source |
| FNA, pinned by game | `b35512475ed7980169574d2c40927381c1764d5a` | Game's `external/FNA` |
| FNA3D, pinned by game | `7e32abaa973072c753d0251fdd220e7fdae3bce9` | Game's `external/FNA3D` |
| FAudio, pinned by game | `1fcf26b5b1461d38576319c0577d4bc81f571961` | Game's `external/FAudio` |
| SDL, pinned by game | `511783b2ba044b50d05dcf245cd821eb11ca101e` | Its header identifies SDL 3.5.0 development code |
| [mono-nx](https://github.com/exelix11/mono-nx) | `285b277de16711344126cd90c2a21cfbd0d5d714` | `mono-nx`; runtime, AOT, native imports, allocator, lifecycle |
| [Nx!Stream](https://github.com/exelix11/nx-stream) | `70aa2bf713fc465638767c80cbacc5b8c1d94e2b` | `nx-stream`; real game integration and CI precedent |
| [devkitPro SDL Switch 3.4 branch](https://github.com/devkitPro/SDL/tree/switch-sdl-3.4) | `c329016c0e338ab4397ad930f83330c9fe058348` | `devkitpro-SDL3`; public libnx backend, not Nintendo's proprietary SDK |
| [Alternative SDL3 backend](https://github.com/neomody77/sdl3-switch) | `182e511214d7600e4bdab8606d7caf0ef744afd6` | `sdl3-switch`; inspected fallback, not selected |
| [TCCS](https://github.com/PPrism/TCCS) | `2f206d4de0479d4191d9ffcd441d329d7e953097` | `TCCS`; asset conversion source |
| [Modern .NET fork](https://github.com/sjoerdev/TerrariaOGC) | `c5090515028232f31e2ee0e52f9bc2fe76311f1d` | `modern-dotnet-fork`; possible reusable project restructuring |
| [TerrariaXDK](https://github.com/dptug/TerrariaXDK) | `c212d3c630fa2517e1e3c601cc328de88409ce0b` | `TerrariaXDK`; reference decompilation, not a Switch-ready base |
| [terrabuilder-nx](https://github.com/JohnUzoka/terrabuilder-nx) | `c8828b10d6b232f49c38d474228000deb3d7b19a` | `terrabuilder-nx`; closest native FNA/Terraria integration precedent |

Directories in the last column without an absolute prefix are inside this research directory. Repository metadata, release names, and issue descriptions are saved in `github-metadata.json`. First-level game submodules were fetched at their pinned revisions. Nested FNA managed bindings and FNA3D's MojoShader submodule have not been initialized here; a complete build needs those too.

## Edition and feature scope

**Ocram is implemented.** `TerrariaOGC/Terraria/NPC.cs:2228` defines its properties; `NPC.cs:14267` implements `OcramAI()`. This is actual console game logic. The sprite atlas, loot/item definitions, servants, achievements, and localization also reference the boss. Code presence still needs end-to-end gameplay verification with matching content.

The initial development target should be **console version 1.01** (`VERSION_101`), selected consistently for code, assets, saves, and reference captures. The upstream documentation describes the 1.03/1.09 console content as unfinished. Having those configuration names and conditional constants in the solution does not establish that they are playable.

**Do not confuse the port's release number with the console version.** TerrariaOGC release tag `1.03` is a project release; it does not mean the console 1.03 content is finished. The API lists no binary assets on that release. The project and console version strings both appear in `Main.cs`, making this confusion particularly easy. [Release page](https://github.com/PPrism/TerrariaOGC/releases/tag/1.03), [upstream README](https://github.com/PPrism/TerrariaOGC#readme).

Preserve the edition's gameplay while porting. Fixes to Ocram's documented sprite/hitbox mismatch, optional gameplay tweaks, or other inherited bugs should be separate decisions with reference captures. Otherwise it becomes difficult to distinguish console behavior from a port regression. This first target does not imply tModLoader, modern PC content, Nintendo retail Switch save compatibility, or official Xbox/PSN service compatibility.

## Build and runtime work

The primary project currently targets Windows, x64, .NET Framework 4.0 and Windows Forms. Its post-build target invokes Visual C++ projects and copies Windows DLLs. Those targets cannot produce an ARM64 Horizon executable.

A new platform project should target the framework supported by the chosen mono-nx SDK (currently .NET 9), compile the gameplay and support APIs, and build a native libnx wrapper. Keep the existing Windows configuration available for comparison. `USE_ORIGINAL_CODE` selects Xbox XDK APIs and is not the Switch route.

`Directory.Build.targets` injects GamerServices/Net sources only when the project is named `FNA.NetFramework`. Simply changing the game to reference `FNA.Core` loses these extra APIs. The new project must deliberately preserve their integration, either in an explicit support assembly or an intentional FNA build. It also needs an audited, reproducible Lidgren source dependency instead of relying indefinitely on the bundled desktop DLL.

The [modernization PR](https://github.com/PPrism/TerrariaOGC/pull/10) was **closed without merging**, according to the GitHub API. Its fork separates support stubs, which is useful, but the actual project still targets `net10.0-windows`, x64, and Forms. It is a reference, not an existing portable solution; .NET 10 output should not be assumed compatible with the .NET 9 Switch runtime.

TerrariaXDK likewise retains XNA/XDK assembly references and a Windows framework hint path. It does not remove the need for a renderer, audio implementation, or Switch runtime.

Mono AOT can compile C# IL into ARM64 native objects, then statically link those objects and the runtime into an NRO. Metadata assemblies may still be packaged in RomFS. This is native game execution with a managed runtime, without emulating a PS3 or Xbox 360. Stock `dotnet publish` for Linux ARM64 does not create a Horizon executable. [.NET AOT integration example](https://github.com/exelix11/mono-nx/blob/master/native/aot/build_aot.sh).

Use the interpreter for early managed debugging, then test AOT early rather than leaving it until release. Interpreter success does not prove the absence of AOT/trimming issues. Match SDK libraries, cross compiler, libnx and compiler ABI. The runtime and Nx!Stream build recipes pin `devkitpro/devkita64:20260219`; the distributed SDK is Linux x64, which supports keeping this project on the current Linux workstation. The host currently has no `dotnet`/Mono/devkitA64 on PATH or `/opt/devkitpro` installation; Docker is installed but its daemon socket is unavailable. No compilation was attempted during this audit.

## Two plausible graphics routes

| Route | Existing support | Required work | Assessment |
| --- | --- | --- | --- |
| SDL2 + FNA + FNA3D + FAudio | Pinned FNA chooses SDL2 with `FNA_PLATFORM_BACKEND=SDL2`; pinned FNA3D and FAudio expose `BUILD_SDL3=OFF`; mono-nx already includes SDL2 imports | Replace the game's two direct SDL3 dependencies; build native static libraries; register FNA3D/FAudio imports and required callbacks | Recommended first experiment because it reduces runtime integration changes |
| devkitPro SDL3 + same FNA stack | Public `switch-sdl-3.4` backend includes video/audio/input/filesystem code | Build SDL3 from source, audit API compatibility, add SDL3 native imports, then integrate FNA3D/FAudio | Credible fallback; closer to the game's current direct APIs, with more binding work |

The SDL2 recommendation is reinforced by terrabuilder-nx's inspected [native build script](https://github.com/JohnUzoka/terrabuilder-nx/blob/main/scripts/build_native_deps.sh): it builds FNA3D/FAudio statically with `BUILD_SDL3=OFF` and uses OpenGL/Mesa. Evaluate its dependency recipes and import generators before implementing replacements from scratch; compare native API versions with TerrariaOGC's pinned FNA before changing pins.

The SDL3 mismatch is not necessarily a dead end. It is also not solved by renaming SDL DLLs: FNA, FNA3D, FAudio, and their bindings must use a consistent SDL ABI. The game's pinned SDL header says 3.5.0, whereas the examined devkitPro branch says 3.4.0. Inventory actual imports and check API availability before selecting final revisions. The [packaging issue](https://github.com/devkitPro/pacman-packages/issues/432) records public Switch SDL3 branches but missing packaged SDL3 at the time of the report; check the package index when implementing, rather than assuming its current contents.

The alternative SDL3 backend claims hardware-tested video/audio/input, but its inspected implementation hardcodes GLES2 context attributes. That is not enough for FNA3D's ES3 path without changes. The devkitPro backend uses SDL's EGL infrastructure and defaults to ES2; its ability to honor an explicit ES3 request must be tested. Neither source inspection proves successful FNA rendering. [devkitPro context code](https://github.com/devkitPro/SDL/blob/switch-sdl-3.4/src/video/switch/SDL_switchopengles.c).

Start with OpenGL through Mesa/EGL and FNA3D, requesting a compatible context and shader profile explicitly. A custom deko3d renderer would be a separate, larger effort. Do not assume official FNA Nintendo support implies a public libnx build recipe; commercial SDK support and homebrew support have different dependencies.

Graphics acceptance needs more than one visible sprite: alpha blending and premultiplication, render-target orientation, shader translation, sampler state, clipping, font rendering, texture uploads and readback must agree with a reference build. `MiniMap.cs:317` and `Main.cs:1208` use Bgr565; the sprite/tile sheets need exact dimensions and source rectangles. Check support for the content's actual compression formats instead of assuming all XNB textures are ordinary RGBA.

`Main.LoadingThread()` loads textures and other assets on a background thread while startup is rendering. Confirm FNA3D's thread/context handoff on libnx. The small alternative SDL3 backend uses a single stored context, making cross-thread assumptions especially important. Asset loading errors should be surfaced rather than presenting an unexplained black screen.

## Interop, AOT and compatibility hazards

| Finding | Evidence / implication | Treatment |
| --- | --- | --- |
| Native import registration | mono-nx `native/shared/dl_shim.c` only resolves registered libraries/symbols | Add all reachable FNA3D, FAudio, selected SDL, and optional codec imports; keep library aliases consistent |
| Full AOT linking | mono-nx AOT mode and static `direct-pinvoke` path | Unused imports may still affect linking; remove/exclude unused video codec paths or supply their libraries; inspect link map |
| Font construction through reflection | `UI.cs:1182` and `UI.cs:1327` call a nonpublic SpriteFont constructor | Preserve its metadata/constructor or expose an explicit factory in the controlled framework build |
| XNB type readers through reflection | FNA `ContentTypeReaderManager.cs` resolves types from strings and invokes constructors | Root all required content readers and closed generic instantiations; test a trimmed AOT build with real assets |
| Legacy delegate asynchronous calls | `SignedInGamer.cs:167/173`, `NetworkSession.cs:898` | Trace reachability and replace reachable delegate BeginInvoke/EndInvoke with supported task/thread code; [modern .NET documents these calls as unsupported](https://learn.microsoft.com/en-us/dotnet/core/porting/net-framework-tech-unavailable) |
| Windows UI and registry | `Guide.cs` uses Forms/Drawing; `WorldView.cs:6` has a Forms import; `Main.cs:741` probes the registry | Replace text input/dialogs with in-game or libnx UI; remove unused desktop imports; make collector-edition detection platform-specific |
| Achievement encryption | `AchievementSystem.cs:168/224` uses Rijndael and CryptoStream | Treat support as unverified because runtime crypto support is incomplete; test a known round-trip or implement versioned local storage/migration without silently losing progress |
| JSON/BSON reflection | Same achievement file uses Newtonsoft JSON/BSON | Preserve required types or use a deliberate local format; distinguish file corruption from missing runtime APIs |
| ARM64 unsafe code | 18 source files contain unsafe code, with pointer walks into multidimensional tile arrays | Verify struct size, element stride, alignment, pin lifetimes and bounds on the target; a working x64 PC port is evidence but not an ARM64 proof |
| Threading and memory visibility | Background content/world-generation/save threads and shared state | Audit lifetime and handoff synchronization; do not copy Xbox processor affinity assumptions to Switch |
| Culture and text encoding | Settings parses numeric strings with Convert; Main.cs is not valid UTF-8 | Use explicit invariant configuration parsing and preserve intended text when converting source encoding |

Callbacks from native audio/graphics code also need an AOT-compatible reverse P/Invoke strategy, correct calling convention and lifetime roots. Native booleans, enum widths, buffer lengths, structure alignment and pointer-sized values must be verified against headers. Treat unresolved native symbols as integration errors rather than stubbing them indiscriminately.

## Closest existing port: what terrabuilder-nx changes

The source contains native symbol resolvers for FNA3D and FAudio, runtime patch files, input latching, audio ownership wrappers, profiling, managed crypto helpers and AOT assembly identity validation. These are concrete implementations to study. Its [FNA porting guide](https://github.com/JohnUzoka/terrabuilder-nx/blob/main/docs/porting-fna-games.md) explicitly separates native integration from game-specific changes.

Important limits and additional edge cases from inspecting it:

- **Its SDL3 shim is deliberately narrow.** `native/shared/dl_shim_SDL3.c` bridges startup diagnostics and skips an optional message box while FNA uses SDL2. It is not a full SDL3 implementation. Never assume that resolving a same-named SDL2 symbol gives the correct SDL3 ABI. Replace TerrariaOGC's direct calls intentionally. [Shim source](https://github.com/JohnUzoka/terrabuilder-nx/blob/main/native/shared/dl_shim_SDL3.c).
- **A clean clone is not yet a complete build kit.** README and build source have diverged: the README says from-source commands fail, while `terrabuilder_pkg/cli.py` now dispatches to a substantial source builder. That builder and `toolchain.lock.json` still require facade assemblies from an existing verified toolchain; bundle import explicitly fails. Reconstructing or avoiding those artifacts remains work. The modern-PC Terraria input validator and cache layout must not become dependencies of the console port. [Builder source](https://github.com/JohnUzoka/terrabuilder-nx/blob/main/scripts/toolchain/build_from_source.py).
- **AOT identity is exact.** Rebuilding a managed DLL after its AOT object was produced can invalidate the pair. Copying apparently matching version numbers is insufficient; verify MVID, hash, dependencies and module registration as one build output.
- **Runtime fixes go beyond adding imports.** The repository records allocator/GC, AOT resolution and switch-table fixes, with some already present upstream. Compare commits before applying patches to avoid duplicate or incompatible fixes. These deserve focused regression tests in the eventual integration. [Runtime pins](https://github.com/JohnUzoka/terrabuilder-nx/blob/main/toolchain.lock.json).
- **Audio-device ownership matters.** Its shared-audio implementation addresses a second device being opened by an XACT path. TerrariaOGC's normal music path differs, so establish which audio engines are actually initialized and give the physical device a single owner. [Audio wrappers](https://github.com/JohnUzoka/terrabuilder-nx/blob/main/native/shared/nx_audio.c).
- **Input is sampled deliberately.** Its native input latch and text-input wrappers address SDL/FNA polling and keyboard behavior. Copying frame hooks for modern Terraria would not automatically fit the console loop. Validate tap/hold latency and keyboard focus with this game's update ordering. [Input implementation](https://github.com/JohnUzoka/terrabuilder-nx/blob/main/native/shared/nx_input.c).
- **Toolchain upgrades can change performance.** Its Mesa container comments report materially slower results from another compiler/libnx combination. Treat that as an author observation to reproduce, not a universal rule. Record Mesa build configuration and compiler separately from the game runtime compiler when comparing results. [Mesa recipe](https://github.com/JohnUzoka/terrabuilder-nx/blob/main/scripts/mesa/Containerfile).

Third-party notices and license texts are present, but a root project license for original builder additions was not found in the inspected tree. Establish the applicable terms for any code actually copied; recipes can also guide an independent implementation. No builder code was copied into TerrariaOGC during this audit. A managed crypto helper is a useful design reference, not a verified drop-in replacement for the console achievement format.

## Assets are an independent prerequisite

A console game dump is not automatically a ready-to-use Content folder. The inspected [TCCS documentation](https://github.com/PPrism/TCCS#readme) specifically describes Xbox 360/XBLA conversion. It handles version-specific decompression, texture packaging and audio conversion, sometimes invoking Microsoft XDK utilities. It does not establish a complete PS3 conversion workflow. Earlier statements that either console's assets would work equally easily were too broad.

Use a known version-matched Xbox 360 asset set as the first reference. A PS3 route should be documented separately after its extraction formats and transformations are verified. `PSMode` changes fonts and button art; it is not evidence that arbitrary PS3 files can be loaded unchanged. Current PC/retail Switch Terraria assets are not an interchangeable substitute for these older console sheets, fonts, and content layout.

TCCS's `Program.cs` calls Windows executables and contains input-file deletion steps. It needs a separate host-side conversion workflow using copies, explicit prerequisites, per-step exit-code checks and an output manifest. Do not run conversion over the sole original asset copy. An open replacement for proprietary-tool steps is an investigation item, not something this audit proved.

Before game startup, validate required files, source edition/version, atlas sizes, font sheets, sound formats and extra UI/achievement assets. [Issue #12](https://github.com/PPrism/TerrariaOGC/issues/12) reports missing UI and achievement resources after extraction; that is an unresolved user report, not an independently reproduced root cause. The TCCS release prerequisites and resulting output must be checked before assuming a retail extraction supplies every required file.

No game assets are available locally for this project, so decoding, color correctness, completeness, audio loops, and loading time remain untested. Early graphics/input experiments can use synthetic textures and generated sound without waiting for those assets.

The [repository's custom license](https://github.com/PPrism/TerrariaOGC/blob/main/LICENSE.md) requires attribution, noncommercial use, asset-free distributions and trial mode enabled by default. Preserve those conditions in the port. The upstream license does not make the commercial game assets redistributable. This report records the project's stated terms; it is not a determination of underlying third-party rights.

## Audio risks

`SoundManager.cs` enumerates `Content/ExtMusic`, creates SoundEffects/instances during loading, and keeps them in a dictionary. Measure both managed and native allocations; do not assume streaming or that compressed file size equals memory usage. Verify looping, pause/resume, volume fades, pitch, overlapping effects and output after sleep or headphone changes.

There is a concrete indexing hazard: `GetMatchingFiles` omits missing tracks, then the constructor associates the shortened results with the original list by index. A missing middle track can assign later tracks to the wrong cues. Path construction also interpolates a FileInfo after prefixing the music directory; verify the resulting paths on the target before classifying that as a reproduced failure. Matching ignores case for music names, whereas other content lookups may have different behavior.

`Main.cs:1200` catches loading failures and sets music/sound volume to zero. A silent game can therefore be a swallowed load error, not necessarily an audio-driver failure. Bring-up builds need explicit logging of the original error.

## Controls and Switch Lite behavior

Existing XNA gamepad logic is an advantage: `UI.UpdateGamePad()` already reads both sticks, buttons and previous-frame state. It needs a reliable backend and appropriate glyphs, not a keyboard-to-controller emulation layer.

Choose one explicit mapping policy. Recommended starting policy preserves physical Xbox control positions: Xbox A action maps to Switch B (south); Xbox B to Switch A (east); Xbox X to Switch Y (west); Xbox Y to Switch X (north). Translate the displayed prompt as well. A Nintendo-style menu confirm policy can be offered separately, but must not silently swap gameplay actions or double-swap an SDL mapping.

The devkitPro SDL3 backend itself swaps A/B and X/Y in its gamepad mapping, so inspect the reported XNA states on hardware before adding another translation. Plus maps to Start/pause, Minus to Back/map, ZR to right trigger/use, ZL to left trigger/grapple, L/R to item cycling; stick clicks and D-pad must also work. The Lite's digital triggers must produce the expected full pressed/unpressed values. Deadzones, aiming sensitivity, simultaneous move/aim/use, held-button repeat and reconnect states require tests.

Do not use HOME or Capture for game actions. Treat the integrated handheld controller as a valid player-one device even when an external controller is also paired. Changing focus or closing the software keyboard must reset previous input state to prevent phantom confirm/use presses.

The Lite has integrated controls, no TV output, and no built-in HD rumble; vibration requests should safely do nothing when unavailable. External supported controllers can provide rumble. [Nintendo hardware description](https://www.nintendo.com/en-gb/Hardware/Nintendo-Switch-Family/Nintendo-Switch-Lite/Nintendo-Switch-Lite-1595961.html), [feature compatibility](https://www.nintendo.com/au/support/articles/nintendo-switch-software-play-mode-accessory-and-features-compatibility-faq/).

Text entry needs cancellation, length limits, accented/Unicode input, safe filenames and game-renderable glyphs. The existing fonts may not represent every string accepted by the Switch keyboard. Touch support is optional; standard gamepad control must cover the entire flow, including errors and recovery.

## Launch, lifecycle, storage and HOME icon

Require **application mode/title takeover** for game testing. The [mono-nx rel-3 notes](https://github.com/exelix11/mono-nx/releases/tag/rel-3) explicitly report OpenGL failing in applet mode after the heap split. Opening Album is therefore not a reliable launch method for this port. Detect applet mode and give a useful error before loading the game.

The current mono-nx configuration defaults to forcing process termination on exit. Its author documents uncleaned thread-stack mappings that can crash later launches in the same hbmenu process. Keep the established workaround until a replacement has passed repeat-launch testing. This is a lifecycle limitation, not a reason to disable thread cleanup arbitrarily. [Runtime lifecycle analysis](https://github.com/exelix11/mono-nx/blob/master/notes/writeup-part2.md).

Handle HOME, focus loss, sleep, resume, keyboard applets and exit requests in the native wrapper and managed loop. Reset the timing accumulator on resume so suspension does not cause a huge update catch-up. Stop or pause audio appropriately, clear held input, and confirm that GPU resources remain valid. Saving on forced shutdown cannot be guaranteed. [libnx lifecycle APIs](https://github.com/switchbrew/libnx/blob/master/nx/include/switch/services/applet.h) document an exit-lock timeout; do not assume an unlimited save window.

Paths should be deliberate: a writable application directory such as `sdmc:/switch/TerrariaOGC/`, versioned saves beneath it, and RomFS only for read-only packaged resources. The examined SDL3 backend returns `romfs:/` for base path and the working directory for preference path. FNA has its own storage-root logic, while settings, crash logs, music and achievements also use relative paths. A hbmenu launch, nxlink launch and HOME forwarder can expose different working directories. Test all supported launch paths against the same explicit data roots. [SDL filesystem implementation](https://github.com/devkitPro/SDL/blob/switch-sdl-3.4/src/filesystem/switch/SDL_sysfilesystem.c).

World saving at `WorldGen.cs:2587` and character saving at `Player.cs:9459` open the live file with `FileMode.Create`, which can truncate it before a failed write. Existing world backups are conditional; their presence does not make every save crash-safe. The Switch port should use a validated temporary save plus explicit commit/recovery policy, preserve the previous good copy, serialize concurrent saves and test SD-full/interruption behavior. Rename/flush behavior on the actual filesystem must be verified rather than called atomic without evidence.

Extracted console saves need matching format/version, CRC validation and container handling. Modern Nintendo retail Terraria saves should not be touched. Local profile naming must be separated from raw filenames; achievements currently incorporate the Gamertag in their filename.

A HOME-screen forwarder remains a **later packaging task**. It must launch in the correct process/memory context, pass paths/arguments correctly, have its own identity and handle moved/missing NRO files. A HOME icon neither ports the game nor improves FPS. No forwarder or installable package was built or validated here.

## Performance: what can be estimated

60 FPS means a frame budget of roughly **16.67 ms**, including CPU work and presentation constraints. At present there are no TerrariaOGC measurements on Switch Lite. Nx!Stream's author reports 60 FPS for that game; this is evidence of runtime utility, not a Terraria benchmark. [Author's report](https://github.com/exelix11/mono-nx/blob/master/notes/writeup-part2.md).

The closer terrabuilder-nx reference reports approximately **48–53 FPS** in a modern desktop Terraria starting area at stock handheld clocks with Color lighting, and around **60 FPS** after selecting White lighting in the same scene. Its report does not cover busy scenes or establish console-edition performance. This strengthens the case for benchmarking colored-light propagation and prevents treating a simple starting-area result as a locked-60 claim. Do not assume console Terraria exposes the same lighting options. [Project's hardware test notes](https://github.com/JohnUzoka/terrabuilder-nx/blob/main/docs/testing.md).

`Main.cs:764` uses a fixed timestep and enables vertical synchronization. A present counter can show 60 while simulation falls behind, skips rendering or pauses for garbage collection. Measure update rate, presented frames, frame-time percentiles, long stalls, input latency and loading separately.

The source allocates `Tile[5040,1440]` statically even if a smaller world is selected. Based on the declared primitive fields, an expected 14-byte Tile yields **96.90 MiB** of tile payload. This assumes the expected runtime layout and excludes array/object overhead; verify `sizeof(Tile)` on target.

Each active WorldView allocates seven RGBA render targets with offscreen padding. Using a fullscreen viewport gives the following payload estimates, excluding driver alignment, staging, backbuffers, atlases and other resources:

| Internal resolution | Seven targets per view |
| --- | ---: |
| 960 × 540 | 17.39 MiB |
| 1280 × 720 | 29.29 MiB |
| 1920 × 1080 | 62.30 MiB |

The runtime's `native/shared/heap.c` divides its heap between managed allocations and newlib/native allocations. Free memory in one partition does not necessarily satisfy the other. Track both pools, textures, preloaded music, native audio buffers, world/save staging buffers, thread stacks and fragmentation.

Recommended initial target: single-player, stock clocks, 720p handheld output; measure both 720p rendering and 540p rendering scaled to that output. These are candidates, not promises. Avoid defaulting to 1080p or multiple local views during bring-up. Lower resolution helps rendering and possibly lighting workload; it cannot automatically fix world simulation, GC or SD stalls.

Benchmark daylight traversal, underground lighting, water/lava movement, Ocram with servants/projectiles, simultaneous effects, invasions, hardmode conversion, map creation, saving during play and repeated world changes. Include a sustained session to expose memory growth, thermal behavior and battery operation. Record exact firmware, Atmosphère, runtime/compiler revisions, settings and clocks. No overclock is assumed in the feasibility assessment.

## Implementation gates and stopping conditions

1. **Reproducible baseline:** complete dependency pins and modern managed projects; evaluate terrabuilder-nx's native recipes/import approach and remove its private-cache/facade dependency where needed; preserve console version 1.01; compare a desktop reference when assets are available.
2. **Synthetic runtime experiment:** standalone AOT NRO, FNA SpriteBatch/font or synthetic texture, selected SDL backend, sound sample, Lite input and logged pool sizes. Validate clean launch, HOME/sleep/resume and repeated launch. This gate needs no commercial assets.
3. **AOT content experiment:** valid converted XNB samples, reflected font/content reader preservation, sprite sheet dimensions, Bgr565 and sound format verification. Failure here is not solved by loading the entire game sooner.
4. **Minimal game:** title menu, create character/world, enter world, move/aim/mine/build, save/load. Add explicit missing-content/error UI and logs before broad testing.
5. **Edition and stability:** Ocram and early-console progression, localization, long play, storage recovery. Test achievable scenarios in `edge-cases.csv` and distinguish inherited bugs from port regressions.
6. **Performance decision:** collect on-device timings. Optimize measured hotspots; state any resolution or feature compromises. Only then decide whether a 60 FPS claim is justified.
7. **HOME integration:** validate a forwarder against the known-working application-mode NRO and repeat lifecycle/storage tests.

If both SDL routes cannot create an FNA3D context reliably with the selected runtime, reassess the platform layer before modifying gameplay. If native/managed memory pools cannot accommodate the game in application mode, investigate loading/allocator policy before adding features. If asset conversion cannot produce a verified complete set, rendering/gameplay accuracy remains blocked even with a successful synthetic experiment.

## Open questions and limits

The user's approximate version string `1.23.1` does not identify both Horizon and Atmosphère versions. Exact versions are needed before testing; there is no need to change firmware for this research. This matters because mono-nx's author documents a prior firmware-related thread-local-storage break and its runtime fix.

A version-matched asset set, reference captures and access to the actual Lite remain missing. The primary source was not compiled, no NRO was produced, no timing or power figures were measured, and no listed case passed a hardware test. Static inspection cannot establish every edge case or prove absence of defects; the matrix is a broad risk inventory to turn into evidence during implementation.

Research can continue without assets on the runtime/graphics experiment. Complete content verification, gameplay comparisons and any claim of stable 60 FPS require assets and hardware testing.

## Reproduce this audit

Run `python3 audit_sources.py > source-audit.json` from this directory after checking out the recorded game and first-level submodule revisions. The script reads source, reports selected line anchors and recomputes the stated payload estimates. It does not test runtime behavior. Inspect `source-audit.json`, `github-metadata.json` and `edge-cases.csv` alongside this report.
