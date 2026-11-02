# Switch development

This branch targets the actual Ocram-era console edition through TerrariaOGC.
The initial game target is console 1.01. At this stage the executable is a
**native platform diagnostic**, not Terraria. It does not run C#, FNA, game
logic, audio, or commercial content. Compilation is verified locally;
device operation is not yet verified.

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

## Assets and next development stage

**Real gameplay requires version-matched console assets.** No assets are
needed for this diagnostic or a generated-texture FNA experiment. The expected
first gameplay input is a verified, converted Xbox 360 console 1.01 Content
folder extracted from an owned copy. The original PC or Nintendo retail Switch
Content folder is not a substitute. PS3 conversion remains a separate research
task. Do not download or bundle commercial assets, and never run conversion
over the only source copy.

For the actual game dependencies, retain the upstream pins:

```sh
make game-deps
```

This initializes nested submodules; it does not advance them to latest. Before
integrating FNA, verify the pinned managed bindings, FNA3D/FAudio versions and
native imports. Keep the upstream Windows build as the reference. The next
milestone is an asset-free **C#/FNA** sample using a compatible mono-nx SDK and
its full-AOT path, then asset preflight and a minimal console-1.01 game build.

Consult `docs/STATUS.md` for observed evidence and the source audit for the
larger implementation risks. Continue to honor upstream `LICENSE.md`, including
asset-free, trial-default game distributions and attribution.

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
