# Handoff status

Updated: 2 November 2026. Local branch: `switch/repository-preparation`.

## Current state: port branding, health bars and save investigation

The current target is **console 1.00 patched**, not the historical 1.01
integration build described below. The user confirmed that character/world
data persist after leaving the world and fully closing and reopening the
game with the direct-SD-query build (`cded1f56…942e0e`). This is a user-reported
save/load smoke test, not interruption-recovery or long-term save verification.
The earlier failure and diagnosis are retained below. Temporary `[DEBUG-save]`
instrumentation is now removed from the local source; the tested device NRO
has not been replaced during repository preparation.

An authorized read-only UMS capture of the `60d65b2` build (NRO
`25be07c6619c2db9c1704107404d5cb7b8d915740ce782275d7ba06e890af76c`)
is in ignored `.cache/device-logs/run6-sv9gmoli/`. `TrialActive=False` was
already set by the user. All four container folders and their `Player1`
directories exist, but contain **no save files**. The latest log ends with a
clean managed return. It confirms the remaining Lidgren worker failure is
`System.Net.NetworkInformation` in `NetUtility.GetNetworkInterface`, before
peer construction; the existing completion guard prevents a fatal exception.
Multiplayer remains unsupported. The missing saves are not explained by a
crash during exit. The next capture, ignored `.cache/device-logs/run7-iret3x3z/`,
contains `[DEBUG-save]` results: save=True, tutorial=False, storage=True, and
free=0 for character (752 bytes), settings (333 bytes) and world (~3.9 MB)
writes. None were written.

Root cause: the **managed** mono-nx DriveInfo getter returns a literal zero,
confirmed by its actual AOT disassembly and by loading the pinned DLL into
an isolated host AssemblyLoadContext. It does not call the System.Native
function wrapped by `60d65b2`. This matches the
[upstream fallback DriveInfo implementation](https://github.com/dotnet/runtime/blob/v9.0.0/src/libraries/System.IO.FileSystem.DriveInfo/src/System/IO/DriveInfo.Default.cs).
Switch `UI.TestStorageSpace` now calls a native `statvfs("sdmc:/")` bridge
instead; Windows retains FNA's existing query. The ineffective native wrapper
and its linker flag are removed. `make check-storage-space` loads that pinned
DLL and exercises the real bridge with controlled available/full/error
filesystem results: 12 GiB, zero, and IOException respectively. Logs:
`.cache/save-space-red.log` and `.cache/storage-space-check.log`.
The user subsequently confirmed persistence across a full game restart.
The temporary `[DEBUG-save]` lines have been removed from the local source.

The user supplied 836×408 (4×) and 627×306 (3×) PNG variants of their port
logo. The 4× variant is used at native size, centered on black, in a separate
splash **after** Engine Software. The original splashes are unchanged.
`--splash-logo PATH` packages the optional artwork as `romfs:/port-logo.png`;
default builds have no artwork. The title screen separately displays
`Switch port - Made by fi3w0`. The user later authorized the 4× PNG for the
README; it is now the sole tracked image at `docs/media/port-logo.png`.

The reported gray/empty NPC health bars reproduced on the host using the
actual `NPC.DrawInfo`, the game's rectangle helpers and the actual white-texel
initialization. Desktop GL passed, while GLES 3.2 failed with all fill samples
equal to the darkened background. The pinned OpenGL backend allocates Bgr565
as RGB8 and uploads packed 565 data, an incompatible GLES combination. The
Switch-only initialization now uses a single RGBA white texel; the same GLES
check then passes full/half/low-health colors and the empty segment. Windows
keeps its original initialization. Run `python3 tests/check_health_bars.py`
(`make check-health-bars`); requirements and evidence limits are in the
development guide. Red/green logs are ignored
`.cache/health-bar-check-{red,green}.log`, with a rendered PNG under
`build/health-bar-check/`. This is host GPU evidence, not a Lite result.

Verification: `make check` (22 tests), `make check-game` and the GLES regression
pass. The full-AOT NRO with the local icon and 4× splash built successfully:

```sh
python3 scripts/build_managed_probe.py --game --icon .cache/icon/terraria-title.png --splash-logo /path/to/logo-4x.png
```

`build/switch-game/terraria-ogc.nro`: 205,177,588 bytes, SHA-256
`b35621350871b14df0e807bf5e949b7940f20b185cc63671f0c412ab61eb42e9`.
Its receipt records splash SHA-256
`04a70dbad2fc136624a819095df824c6b89a3b59363d4a24c5ff22f1c66205e9`;
the exact PNG occurs once inside the packaged NRO. The NRO contains personal
artwork and is not an asset-free distribution. With explicit user approval,
only the NRO and receipt were replaced on SD, both hash-verified after
remounting, all SD partitions unmounted and USB storage safely ejected.
Content, settings and save folders were unchanged. The user then explicitly
confirmed the new logo and `Made by fi3w0` text load correctly, and the HP bar
is fixed on the Lite. That confirms these visual paths on this artifact;
the insufficient-space error persisted and led to the diagnosis above.

The direct-SD-query build passes `make check`, `make check-game` and
`make check-storage-space`, and completes all full-AOT/native/package steps.
Its NRO is 205,181,684 bytes, SHA-256
`cded1f56d20d2e313551022f013f90c53e40762a7a6579f3e6bcb134fb942e0e`.
All receipt source hashes match the working source. The ELF contains the
managed-to-native trampoline and the real `terraria_get_sd_free_space` symbol,
with no obsolete System.Native space wrapper. The later user report confirms
save persistence across closing and reopening the game.
That artifact and its receipt were copied under the user's approved transfer,
both verified after remounting, and the SD was unmounted and safely ejected.
Commit `5587068` matches all deployed receipt source hashes.

Next: extend save/reload and interruption-recovery testing. Unsupported
`Thread.Abort` cancellation paths and audio lag remain open. Historical
integration notes below retain their original scope.

## Local repository presentation and licensing

The user requested local GitHub-style preparation, explicitly without
publishing. The README follows Fi3w0/TideWM's centered-logo/quick-link style,
with current Switch instructions and evidence limits. Added scoped MIT terms
for original port contributions, a CC BY 4.0 notice for original rights in the
supplied logo, credits, risk terms, contribution instructions and issue/PR
templates. Upstream `LICENSE.md` remains byte-identical to the pinned baseline;
the complete game is not relabeled MIT or unrestricted open source.

Game files, saves, keys, archives and build outputs are ignored. The inherited
retail-style Windows icon is untracked but retained locally; Windows uses a
default icon when it is absent. Upstream history still contains the icon and
was deliberately not rewritten. `make check-repository` audits the current
index; `--history` separately flags that legacy material. See
`docs/repository-preparation.md` before any future publication. The upstream
remote is fetchable with its push URL disabled, and no new origin, GitHub
repository, push, release or console update was created.

Verification on this branch (host only): `make check`, `make check-storage-space`
and `make check-repository` pass; `scripts/check_repository.py --history` fails
as expected on the legacy upstream icon/PNG. A default asset-free build of the
same source (`make switch-game`, log `.cache/build-asset-free-repo.log`) produced
`build/switch-game/terraria-ogc.nro`, 205,133,672 bytes, SHA-256
`c8058fb3617458cab8b06f2866c5bdddfa4a02854d40d9fb370bb9c1154073ac`, with no icon,
splash logo or assets; all 206 receipt source hashes match the commit. It has
not been run on hardware. The device still holds the tested `cded1f56…` build.

## Completed milestones

Upstream TerrariaOGC history and dependency pins are preserved. The source audit
and 99 pending edge cases are under `docs/research/`; historical absolute paths
are not build dependencies. Root `AGENTS.md` contains the working rules;
`AGENT.md` and `agent.md` link to it. Initial gameplay targets console 1.01
(`VERSION_101`), including Ocram, rather than modern PC Terraria.

Two asset-free Switch diagnostics now cross-compile:

- Native SDL2 platform/input probe: `make switch-probe` produces
  `build/switch-probe/terraria-platform-probe.nro`.
- C#/FNA generated-texture/audio probe: `make managed-probe` builds static
  FNA3D/FAudio, trims with FNA rooted, full-AOT compiles 35 modules and packages
  `build/managed-probe/terraria-fna-probe.nro` (129,750,480 bytes in this build).
  It uses mono-nx rel-3, not an emulator or Linux ARM64 executable.

Each artifact's adjacent `receipt.json` records its current SHA-256, source
revision/hashes, SDK provenance, Git state and explicit verification limits.
Use the receipt matching the tested NRO; AOT output is not claimed to be
byte-identical between builds. Logs and artifacts remain ignored. The actual
Terraria console-1.01 source now also compiles and packages as an asset-free
Switch game NRO (`make switch-game`). Its title screen and gameplay have not
been executed. Upstream Windows projects remain unchanged; platform hooks are
conditional on `SWITCH`.

## Verification evidence

- `make bootstrap-switch` and `make bootstrap-managed`: passed, verified pins,
  local SDK extraction without root, Docker daemon or host configuration edits.
- Native SDK: devkitA64 GCC 15.2.0, SDL2 2.28.5, official image 20260219;
  immutable manifest in `platform/switch/toolchain.lock.json`.
- Managed SDK: .NET 9.0.102, mono-nx rel-3 source
  `fec057748af9121d5cf363e772e817908d57c191`; download hashes in
  `platform/switch/managed-toolchain.lock.json`.
- `make game-deps`: pinned upstream dependencies and nested bindings initialized.
  The mono-nx test-runner submodule is deliberately unnecessary/uninitialized.
- `make check`: 17 host regressions pass, covering download checksums, path
  relocation, safe extraction, STFS hashes/paths/staging and import exports.
- `make check-managed`: managed compilation, FNA math/shader-resource checks and
  six synthetic XNB boundary/malformed-input checks pass.
- Both NRO builds: compiler, linker and packager succeed; ARM64 ELF and NRO0
  headers checked. All 35 managed modules complete full-AOT compilation.
- Upstream compiler/analyzer and ILLink reflection warnings are retained in
  build logs. Reflection/content-reader trimming and generic AOT completeness
  remain open runtime risks; successful compilation is not proof of them.
- User-reported Switch Lite execution of the FNA probe now passes the visual,
  input and generated-tone smoke test. See the hardware record below for the
  evidence limits. The user also reports Status Monitor showing 60 FPS for the
  probe. No game execution or gameplay FPS measurements; all imported gameplay
  edge cases remain pending.

The native probe's earlier bootstrap whiteout and relocated SDL-path failures
were fixed with focused regressions, without modifying host `/opt` paths.

## Game integration milestone

`platform/switch/game/Terraria.Switch.csproj` compiles the actual game and its
existing GamerServices/network compatibility sources for .NET 9 with
`VERSION_101;SWITCH`. Newtonsoft.Json retains upstream version 13.0.3, now with
a checksum-bearing NuGet lock file. No replacement game logic was introduced.

`make switch-game` produces `build/switch-game/terraria-ogc.nro`, full-AOT
compiled as 50 modules with the same pinned framework/runtime as the successful
probe (approximately 195 MiB NRO in this integration build). The
receipt records source/dependency/DLL/object hashes and clearly marks game
execution as untested. No commercial assets are embedded or copied to the SD.

The Switch entry point uses the native host's dedicated SD working directory
`sdmc:/switch/terraria-port/game/`. Content/settings/crash diagnostics stay
separate from retail saves; SDL2 preference paths put FNA storage beneath
`saves/console-1.01/`. The native host keeps managed metadata in RomFS and logs
to `sdmc:/switch/terraria-port/game.log`. Missing basic prepared-content files
fail before game construction. These presence checks are not a complete asset
compatibility validator. Native paths/keyboard/dialogs still need device tests.

Desktop Forms dialogs are excluded from the Switch build. Messages use the
existing game font/panel renderer with D-pad selection, physical B confirmation
and A cancellation. Text entry calls the pinned libnx software keyboard through
an explicit native import. Guide visibility persists until End; callbacks/state,
overlap rejection and synchronous failure cleanup are host-checked. Signing
out cancels a pending message rather than spinning in the inherited removal
loop. Switch audio/content loading failures are logged and propagated rather
than silently muted. Trial mode defaults to enabled.

The first full game link failed with `R_AARCH64_CALL26` overflow. Investigation
found Mono's BL-encoded method-address tables in `.data.rel.ro`, more than
128 MiB from their methods under the standard Switch layout. The fix validates
that each section contains exactly the compiler's symbol-bounded table, then
places it beside that input module's text. It does not remove methods, relax
relocation errors or move unknown mixed data. A synthetic cross-toolchain test
reproduces the original failure, links after the fix, checks adjacency and
rejects unexpected trailing data. The full game then links successfully.
See `scripts/aot_layout.py` and `tests/check_aot_layout.py`.

Verification: `make check-game` passes managed compilation, console-version/
trial-default/Guide-async host checks and the real ARM64 layout regression.
The five modified upstream source files preserve their non-Switch branches
modulo whitespace in a preprocessor comparison. Compiler/analyzer warnings
remain visible, including inherited unsupported `Thread.Abort` calls and
legacy delegate BeginInvoke paths. Those need platform adaptation before
world-generation cancellation or multiplayer can be called supported.

Prepared assets remain the next blocker for title-screen execution. In
particular, this build retains TerrariaOGC's replacement-font loader; raw
SpriteFont XNB files are not silently substituted or declared compatible.

## Hardware smoke test: user report

On 2 November 2026 the user launched the FNA probe on their Atmosphere Switch
Lite through HomeNX. The exact firmware, Atmosphere and HomeNX versions have
not been supplied. The deployed artifact came from commit `892ff24`, SHA-256
`f81419191c48320df4a986d3a93f57544bce786ab94b1caeb35db0d32ef70967`.
The NRO and its receipt were read back and hash-verified on the SD card.
All SD partitions were then confirmed unmounted, `udisksctl power-off`
succeeded and the host no longer enumerated the Hekate USB drive. No firmware,
launcher, existing homebrew or save files were changed.

The user explicitly confirmed that the RGB patches/moving marker/stick
indicators appeared and that physical B plays the generated tone. After being
asked to check both sticks, Plus exit/relaunch and HOME/sleep/resume, the user
replied that everything looked fine. Treat those additional items as a
collective user-reported smoke-test result, not separately logged measurements.
The lower B position matches the probe's XNA A action; final Switch glyphs and
gameplay mapping remain future work.

The user subsequently reported that Status Monitor shows 60 FPS for this probe.
This is an overlay reading reported by the user, without a recorded duration,
frame-time trace, clock settings or thermal conditions. It does not establish
sustained 60 FPS or predict Terraria gameplay performance.

For the same probe the user reports CPU approximately 20–40%, GPU 11% and RAM
13% in Status Monitor. The overlay version, CPU aggregation, memory denominator
and process/system scope are unknown. Preserve these as reported percentages;
do not infer absolute memory usage or remaining gameplay capacity from them.

The managed log has not been collected. No frame-time profiling, long-session,
content-reader or game testing occurred. The generated build receipt's
`hardware_tested:false` describes build-time verification and is intentionally unchanged; this dated
report records the subsequent user test. Do not mark gameplay edge cases
passed from this framework-only report.

## Game transfer (2 November 2026)

With the user's authorization, a Hekate UMS session copied the game NRO from
`27d534b` (SHA-256
`f8ea15d8a6e578586e2a0512580da40190b311a89588f1457897e66d191aab0a`)
to `sdmc:/switch/terraria-port/terraria-ogc.nro`, plus `terraria-ogc.receipt.json`.
`prepared-v1/Content` went to `sdmc:/switch/terraria-port/game/Content/`.
Nothing existing was overwritten. After unmounting and remounting, all 323
Content files and both artifacts matched their source SHA-256s when re-read.
All SD partitions were unmounted, `udisksctl power-off` succeeded and the
Hekate drive was no longer enumerated. Title-screen launch is pending.

The FNA probe's `managed-probe.log` was copied to ignored
`.cache/device-logs/`. It records three launches. Each reports about 1.55 GB
for the libnx heap and 1.54 GB for the Mono heap, the
OpenGL FNA3D driver, `OpenGL ES 3.2 Mesa 20.1.0-rc3` (nouveau, NV120) and
SDL2 Switch controller mappings. Only the first launch logged a clean
`returned 0`. The other two end mid-line, consistent with unflushed output
when the application is closed externally. Game-log truncation therefore
cannot by itself locate a failure.

## First game launch (2 November 2026, user report + log)

The `27d534b` game NRO showed the splash logos and then stayed on a black
screen; the user reported 0% GPU in Status Monitor. The collected log
(ignored `.cache/device-logs/game-2026-11-02-run1.log`) confirms application
mode (~1.5 GB libnx + ~1.5 GB Mono heap), Mesa GLES 3.2 and the SD working
directory. Findings:

1. All 19 `ExtMusic` WAVs failed to open with a doubled path. Upstream
   formats a `FileInfo` from `GetFiles()`, which is the name on .NET Framework
   but the full path on .NET Core. Fixed for `SWITCH` with `.Name`. No host seam
   reaches this without native FAudio, so the device log is its check.
2. The log ends at exactly 35,840 bytes, mid-trace. mono-nx's
   `file_io_redirect` writes through a fully buffered `FILE` flushed only on
   clean exit. The game's native host now writes stdout/stderr unbuffered to
   the same `game.log`, and `file_io_redirect` is removed from `game.ini`.
3. Unconfirmed hypothesis for the hang: after the splash, `Update` blocks in
   `ContentThread.Join()`. Pinned FNA3D OpenGL queues a loader thread's GPU
   calls (`ForceToMainThread`) until the main thread presents, so a load that
   outlives the ~10 s splash deadlocks. For `SWITCH`, `Update` now returns
   while the loader is alive and `Draw` presents black frames. A tagged
   `[DEBUG-7c1d]` line logs load duration; remove it once confirmed.

The old FNA probe NRO, receipt and log were removed from the SD at the user's
request (log copied first). Game builds can now take a local `--icon`
(the user's package title thumbnail); such NROs are marked
`assets_bundled: true` and are not distributable.

## Second launch and 1.00 retarget (2 November 2026)

The `7aa5ce6` build (SHA-256 `91025a96…8dcd`) reached the title screen. Its
log (ignored `.cache/device-logs/run2/game.log`) recorded content loading
finishing 23,278 ms after start, after the ~10 s splash. That confirms the
post-splash `Join()` deadlock hypothesis, and the tagged log line is removed.

User-reported problems and outcomes:

- **Wrong sprites ("cursed" title, black streaked sky).** The supplied package
  is console 1.00. Cropping the decoded `_sheetSprites` atlas with each source
  table showed coherent sprites (hearts, sword, mana) with the
  `VERSION_INITIAL` rectangles and blank or garbled crops with `VERSION_101`.
  The earlier bounds-only check could not detect this. At the user's choice the
  Switch build now uses upstream's "Patched Release" (`VERSION_INITIAL;IS_PATCHED`,
  version string `Xbox360 v0.7.8`). Ocram is not version-gated. Saves move to
  `saves/console-1.00-patched/`. Prepared Content is unchanged; its manifest's
  `game_target` label from the earlier run is stale.
- **Crash to Hekate on Tutorial.** Log: `PlatformNotSupportedException` from
  `Thread.Abort` in `UI.SetMenu(ERROR)`, reached from `Netplay.CreateSession`.
  That session failure had been swallowed. The likely trigger is
  `NetworkSession.BeginCreate`'s delegate `BeginInvoke`, which .NET Core does
  not support. On Switch, it and `SignedInGamer.BeginGetAchievements` now use
  `Task`, and `CreateSession` logs its exception. `make check-game` calls
  `BeginGetAchievements`/`EndGetAchievements`; it failed with
  `PlatformNotSupportedException` before the fix and passes after. The
  `NetworkSession` site is left to the device, because it starts a Lidgren peer.
  **Still open:** the three `WorldGenThread.Abort()` sites in `UI.cs` still
  throw on .NET 9. Any error, sign-out or cancel during world generation or
  loading will therefore still fault to Atmosphère.
- **Trial mode.** Effective trial state is only `Settings.ini` `[Game]
  TrialActive`. `GamerServicesComponent` is added after `base.Initialize()`, and
  FNA subscribes to `ComponentAdded` only after `Initialize` returns. The
  component is therefore never initialized, so the sign-in handler copying
  `Guide.IsTrialMode` never runs. Per upstream's license and README, the
  trial-enabled default is unchanged; the user may change that setting on their
  own copy.
- **Exit to HOME after START (run 3, `TrialActive=False` set by the user).**
  Log (`.cache/device-logs/run3/game.log`): FNA `StorageContainer` called
  `Directory.CreateDirectory` under the SDL pref path `saves/...`. .NET made
  that `sdmc:/...`, which fails the runtime's leading-separator assertion
  (`Process terminated`). The pref-path hook now returns
  `/switch/terraria-port/game/saves/console-1.00-patched/`. libnx `fsdev_fixpath`
  (upstream source) resolves prefix-less `/` paths on the cwd device, which
  is sdmc after the host's `chdir`. The device run is pending; no host seam
  reaches the native hook.
- **Crash after START with the rooted save path (run 4).** The save directories
  were created, confirming that fix. The log then ended with `Ran out of
  trampolines of type 0 in 'romfs:/System.Private.CoreLib.dll' (limit 4096)`.
  Full-AOT now passes `ntrampolines=16384,nrgctx-trampolines=16384,
  nimt-trampolines=2048` (option names from the pinned `mono-aot-cross`
  strings). CoreLib's object shows 458,752-byte specific/RGCTX and
  114,688-byte IMT tables; the NRO grew about 0.8 MB. Further pool types
  would report their own type number. The mono-nx rel-3 runtime/cross
  compiler is a Debug build (`linux.x64.Debug`), so CoreLib `Debug.Assert`s
  are live and terminate the process.
- **Run 5: "not enough memory" after character creation, then fatal on
  entering the world.** No save files were written. mono-nx links .NET's WASI
  `pal_mount`, whose `SystemNative_GetSpaceInfoForMountPoint` (disassembled)
  always returns -1, so `DriveInfo` free space fails and the game refuses to
  save. The game host now `--wrap`s it with libnx `statvfs` (upstream
  `fsdev_statvfs` reports fsFsGetFree/TotalSpace in bytes); the ELF contains
  only the wrapper. The fatal was a `NullReferenceException` in
  `MonoGamerPeer.MGServer_RunWorkerCompleted` on a thread-pool thread. The
  `Task`-based `BeginCreate` now really starts the Lidgren peer worker, it
  evidently failed (likely in `NetServer` creation/start), and completion then
  dereferenced the null `peer`. On Switch that handler logs `e.Error` and
  returns when `peer` is null. Networking/multiplayer remain unsupported
  pending that logged cause. Both need device verification.
- **Build host**: Debug `mono-aot-cross` left each module's assembler source
  in `/tmp` (718 files, 12 GiB on a 16 GiB tmpfs), until builds failed with
  `Disk quota exceeded`. The AOT step now uses `temp-path=build/switch-game/aot-temp`,
  cleared per module. The existing `/tmp/mono_aot_*` files are left for
  the user to remove.
- **Audio "lags kinda".** Not yet diagnosed; needs a description and a log
  from the corrected build.

## User-supplied asset inspection

Original file: `/home/fiw/Downloads/TRRIA-XBLA.rar`, untouched, SHA-256
`69f806df85d8aea02a1e1b8176b720f65f5f4eb6818ee84e23c80e7a40446bf8`.
`7z t` passes. Its LIVE/STFS package identifies Terraria/title ID `5841128F`;
package SHA-256 is
`6d6f12017cc1133e4652a60df0f3cae5769f2941240a027079c60715ca30b0c7`.
The header's packed version value 3 does not establish marketing version 1.01.
The layout appears initial-release; version matching remains unverified.

`scripts/inspect_stfs.py` verifies all 8,466 data-block hashes, their hash-table
hierarchy and 291 file chains. Publisher RSA signature authenticity is not
checked. Only 234 unconverted Content files were staged under ignored
`.cache/asset-inspection/raw/Content`; no game executable was run or staged.
See `docs/switch-development.md` for reproducible commands and parser limits.

`tools/asset-inspect` uses the pinned FNA LZX decoder. All 230 supplied XNBs
passed bounded decompression and reader/texture metadata inspection: 115
Texture2DReader, 103 SoundEffectReader and 12 SpriteFontReader roots. Results
are in ignored `.cache/asset-inspection/xnb-all.jsonl`. This does not establish
GPU format support, sound playback or complete object loading.

The sprite atlas is 4096×4096 RGBA; the tile atlas is 3900×3384 DXT5. Raw font
roots are SpriteFont objects rather than the texture roots required by the
replacement-font loader. Prepared `Content/UI/XBController.xnb`,
`Content/Achievements` and `Content/ExtMusic` are absent. Converter supplemental
inputs and version-specific transformations still need verification. No
converted game-ready Content folder is available. Do not ask for another
archive before resolving those requirements. No commercial assets are in Git.

A source-only bounds comparison selected the VERSION_101 atlas branches:
all 1,561 sprite rectangles and 226 tile rectangles fit the supplied atlas
dimensions. This rules out that dimensional mismatch only; it does not verify
pixel arrangement or establish asset revision. TCCS's conversion source confirms
that its supplemental Prerequisites folder replaces Fonts and adds UI, Images
and Achievements independently of extracting the supplied STFS package. No such
folder was found alongside the supplied archive in Downloads. The user confirms they have neither
that Prerequisites folder nor an already converted console-1.01 Content set.
GitHub's release API confirms the official TCCS 1.0 release supplies
`Prerequisites.zip` (11,792,720 bytes), alongside two converter executables.
The user was given the exact release link and asked to save only that ZIP in
Downloads for inspection. The user placed that ZIP in Downloads; it passed `ZipFile.testzip` with 93
entries and SHA-256
`b1b9eb17b74d738666d23ab6650b1e219be501db9fcc0f580847ae6f4fa3d4d9`.
It was staged only under ignored `.cache/asset-inspection/prerequisites/`.
It contains DDS/TGA font/UI/achievement supplements, two rating XNBs and the
initial-version sound delta patch; no executables. The pinned FNA ContentManager
supports these raw texture extensions directly. Prepared staging must exclude
the original Fonts XNBs, which otherwise shadow those replacement textures.
Music still needs extraction/decoding; the supplied big-endian bank has 19
entries and includes WMA mini-formats. No publisher SHA-256 is supplied by that
old release's API.

## Prepared Content (host-side only)

`scripts/prepare_content.py` (see `docs/switch-development.md`) produced
ignored `.cache/asset-inspection/prepared-v1/` from the staged raw Content and
prerequisites: 323 files, 241 MiB of Content. Its `manifest.json` SHA-256 is
`30e512a40e7082dfcacb67512165cfac12aa68562ad990d8ea3fbeded97940a2`. A
second run into a new directory gave identical per-file hashes (ffmpeg 8.1.3,
host-installed and not pinned by this repository).

- 103 XMA2 sound XNBs → MS-ADPCM `XNBw` SoundEffect XNBs. Channels and rates
  are preserved; decoded lengths fall within 10% of the declared durations.
- 19 xWMA wave-bank entries → `Content/ExtMusic/*.wav` MS-ADPCM, names matching
  the 19 VERSION_101 `MusicCueNames`. Decoded lengths are within 488 samples
  (~11 ms) of the bank's declared sample counts.
- The prepared tree satisfies the Switch entry point's presence checks:
  the nine required textures, no shadowing font XNBs, and `ExtMusic/Music_1.wav`.

TCCS's initial-release `Sounds.pat` xdelta is unused; see the development
guide for why. Verification: `make check` (21 host tests, including four
synthetic prepare-content tests) and `make check-managed` (nine XNB checks)
pass. Nothing here was loaded by FNA, played, rendered or run on the Switch.
Console-1.01 revision matching remains unverified.

Conversion references: [TCCS source at the inspected revision](https://github.com/PPrism/TCCS/blob/2f206d4de0479d4191d9ffcd441d329d7e953097/Program.cs)
and [official 1.0 release](https://github.com/PPrism/TCCS/releases/tag/1.0).

## Next concrete steps

1. Collect exact Horizon/Atmosphere/HomeNX versions and the managed log on the
   next authorized SD session to supplement the successful user smoke test.
   Do not repeatedly request the same visual/audio test without a new reason.
2. Review ILLink warnings and test reflection/generic readers before treating
   the sample as a proven runtime. Runtime problems should be diagnosed against
   the pinned APIs and logs, not addressed with fabricated imports/stubs.
3. Validate the new game startup/native keyboard/message/SD-path integration
   on hardware once assets are prepared. Adapt inherited Thread.Abort/delegate
   paths before world-generation cancellation or multiplayer testing. Switch
   glyphs, save recovery and background-worker behavior remain unverified.
4. The game and prepared Content are on the SD (see Game transfer). Launch
   in application mode through HomeNX, collect `sdmc:/switch/terraria-port/game.log`
   and diagnose content-reader/AOT failures from it. Console-1.01 revision
   matching, PS3 input and later console revisions remain separate unverified work.
5. Preserve upstream trial-default and asset-free packaging. HOME forwarders
   follow a working game NRO. No stable-60-FPS claim without Lite measurements.

Local edits, repository-local downloads/builds/checks and configured-user-only
commits are authorized. The user authorized this SD transfer through Hekate UMS;
only the probe and its receipt were added. No pushing, publishing or host-system
changes occurred. Further device modifications require applicable authorization.
