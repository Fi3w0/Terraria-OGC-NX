# Handoff status

Updated: 2 November 2026. Branch: `switch/bootstrap`.

## Completed milestone

Repository initialized from TerrariaOGC with upstream history preserved and a
local Switch development branch. Root `AGENTS.md` contains the project scope,
research-first working rules, automation/permissions/verification boundaries,
configured-user-only commit policy, and handoff requirements. `AGENT.md` and
`agent.md` are symlinks to that single ruleset.

The source audit and 99 pending edge cases are available under `docs/research/`.
The audit's absolute paths and environment observations describe 25 October,
not current build dependencies. The portable source-inventory script is now
`scripts/audit_sources.py` and defaults to this repository.

A native asset-free **SDL2 platform probe** is implemented and cross-compiled.
It checks raw and SDL-mapped input, accelerated renderer initialization,
generated colors and stick/button/trigger indicators, application-mode gating,
SD logging, error reporting, and event-loop exit paths. The actual hardware
behavior of all those paths remains unverified.

## Verification evidence

- `make bootstrap-switch`: passed. Official manifest/layer hashes checked;
  local SDK extracted without root or a Docker daemon. Repeat invocation
  uses its matching receipt.
- `make check`: six host regressions pass. Cases cover already-relocated SDL
  flags, similarly named SDK directories, archive component filtering,
  traversal, symlink escape, and checksum failure. Whitespace check passes.
- `make switch-probe`: compiles with `-Wall -Wextra -Werror`, links and packages;
  output ARM64 ELF and NRO0 headers verified.
- `make game-deps`: passed; all nested submodules fetched at upstream pins.
- `python3 scripts/audit_sources.py`: passed; same 192 C# files and 184,915
  lines as the original audit; Ocram AI anchor found.
- Artifact: `build/switch-probe/terraria-platform-probe.nro`.
  Its generated `receipt.json` records binary size/SHA-256, exact source hashes
  and whether the tree
  was clean at build time; use the latest receipt for subsequent builds.
- Compiler: devkitA64 GCC 15.2.0; SDL2 2.28.5. SDK image date: 20260219;
  immutable manifest in `platform/switch/toolchain.lock.json`.
- No emulator or Switch execution. No audio/FNA/C#/Mono/AOT/gameplay testing.
  No FPS measurements. All imported game edge cases remain pending.

The initial bootstrap stopped on a container package-manager whiteout; the
extractor now excludes that unneeded component. The first compile exposed
mixed relocated/hardcoded SDL configuration paths; a focused regression now
guards against double-prefixing the SDK path. Neither problem was hidden or
worked around by changing host `/opt` paths.

## User-supplied asset archive inspection

A user-supplied `TRRIA-XBLA.rar` was inspected locally on 2 November. `7z t`
passes. It contains a LIVE/STFS package whose header identifies Terraria and
title ID `5841128F`. Read-only listing found 291 files, including 234 under
Content. Sampled sprite/tile/font XNB headers have lengths matching their
listed sizes. The layout appears to be the initial release; console 1.01
compatibility has not been established.

This is useful source material, not ready-to-load TerrariaOGC content.
`Content/UI/XBController.xnb`, the converted achievement directory and external
music directory are absent from the listing; the converter's supplemental
prerequisites and version-specific transformations still need verification.
Do not ask for another download before that investigation. The original
archive was not modified and no contained executable was run. Full STFS
signature/hash-tree integrity and game loading were not tested. Private
inspection data is in ignored `.cache/asset-inspection/`; no game files were
added to Git.

## Remaining work and constraints

1. Build a generated-texture C#/FNA sample with pinned mono-nx and native
   FNA3D/FAudio integration. The current C probe does not prove that route.
2. Inspect and integrate the already-initialized pinned game dependencies.
   Keep Switch project changes separate from the Windows build and avoid
   changing gameplay merely to satisfy a compiler.
3. Establish full AOT and reflection/content-reader preservation early. Compare
   terrabuilder-nx recipes, version/ABI constraints, runtime fixes and reuse
   terms; do not depend on its private engineering cache or copy it blindly.
4. Verify version and conversion requirements for the supplied Xbox 360
   archive before requesting additional inputs. A complete, converted
   console-1.01 Content folder is not yet available. PS3 conversion is not
   verified.
5. Have the user test device milestones with exact Horizon/Atmosphère versions,
   NRO hash and logs. The approximate earlier version string is insufficient.
6. Preserve trial-default and asset-free game packaging per upstream license.
   HOME forwarder and any installable package follow a working game NRO.

No full Terraria port, final-console-version support, or stable 60 FPS is
claimed. Local edits, project-local downloads/builds/checks and commits are
authorized. Pushing/publishing, system changes or installing/modifying console
software require separate authorization. No such actions have occurred.
