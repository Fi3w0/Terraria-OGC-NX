# Contributing

This is a fun project made by LLMs, with no ongoing maintenance or support
commitment from fi3w0. Forks are welcome. Issue reports and pull requests may
receive no response or review; the guidance below is for anyone continuing it.

This port targets the actual old-generation console game, currently console
1.00 patched on Switch Lite. Read [AGENTS.md](AGENTS.md),
[STATUS](docs/STATUS.md) and the [development guide](docs/switch-development.md)
before changing it. Keep Windows behavior and pinned dependencies intact.

## Reporting bugs

Include the NRO SHA-256 or matching receipt, exact Horizon/Atmosphère/launcher
versions, application/applet mode, reproduction steps and expected/observed
behavior. For performance reports, include clocks, settings and frame-time
evidence; an FPS overlay alone does not prove stable gameplay performance.

Share only a sanitized relevant log excerpt. Do not attach Content, commercial
archives, retail executables, keys, user saves, private dumps or access tokens.
Save corruption reports should describe the failure without uploading saves.

## Changes and checks

Make the smallest coherent fix, preserve the game edition, and keep platform
hooks under `SWITCH`. Reproduce bugs before patching. Add a meaningful
regression at the actual failure boundary. Run the applicable checks:

```sh
make check
make check-managed
make check-game
make check-health-bars     # host SDL2/OpenGL ES environment required
make check-storage-space  # host C compiler and SDL2 development files required
make check-repository     # tracked-file and documentation hygiene
```

Distinguish host tests, compilation and real-device evidence. Record milestones
in STATUS. Do not claim device tests you did not run. Preserve upstream
authorship; follow the repository's configured-user-only Git rules.

Original new contributions are offered under [MIT](LICENSES/MIT-Switch.txt).
Inherited code and modifications of it retain their existing obligations; see
[LICENSING.md](LICENSING.md). Submit only material you have the right to share.

## Before a future publication

Read [the local publication notes](docs/repository-preparation.md). Review the
tracked tree and history separately. Do not bundle a tested personal NRO with
retail artwork, game Content or your own settings/saves. Nothing in these
instructions authorizes a push, release upload or console modification.
