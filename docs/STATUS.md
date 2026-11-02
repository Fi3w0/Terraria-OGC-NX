# Handoff status

Updated: 2 November 2026. Branch: `switch/bootstrap`.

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
Terraria game has not been ported or built for Switch; upstream Windows game
projects remain unchanged.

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

## Next concrete steps

1. Collect exact Horizon/Atmosphere/HomeNX versions and the managed log on the
   next authorized SD session to supplement the successful user smoke test.
   Do not repeatedly request the same visual/audio test without a new reason.
2. Review ILLink warnings and test reflection/generic readers before treating
   the sample as a proven runtime. Runtime problems should be diagnosed against
   the pinned APIs and logs, not addressed with fabricated imports/stubs.
3. Integrate the actual game's platform surface while preserving Windows
   behavior: entry point, Windows Forms/platform services, input prompts,
   writable save paths, background workers and content loading. Inspect source
   and relevant audit rows before each adaptation.
4. Resolve converter supplemental assets and console-1.01 revision matching;
   validate prepared assets without modifying the source archive. PS3 input
   and later console revisions remain separate unverified work.
5. Preserve upstream trial-default and asset-free packaging. HOME forwarders
   follow a working game NRO. No stable-60-FPS claim without Lite measurements.

Local edits, repository-local downloads/builds/checks and configured-user-only
commits are authorized. The user authorized this SD transfer through Hekate UMS;
only the probe and its receipt were added. No pushing, publishing or host-system
changes occurred. Further device modifications require applicable authorization.
