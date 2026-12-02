# Local repository preparation

Prepared locally as **Terraria OGC NX**, following the presentation structure of
[Fi3w0/TideWM](https://github.com/Fi3w0/TideWM). Published on 2 December 2026
as the public fork [Fi3w0/Terraria-OGC-NX](https://github.com/Fi3w0/Terraria-OGC-NX)
of PPrism/TerrariaOGC, source only, with no GitHub Release or binary.
The README explicitly identifies it as a fun LLM-made experiment with no
ongoing maintenance or support commitment, as requested by the user.

The existing upstream history and pinned submodules are retained. Local work
uses `switch/repository-preparation`. The original remote was renamed to
`upstream`; its push URL is disabled. `origin` is the public fork; its `main`
is the former `switch/repository-preparation` branch. Port commits use the
GitHub noreply identity and agent instruction files stay local and ignored.
The upstream artwork history is published through the fork network, where
PPrism's repository already hosts it.

## What is prepared

- README with the supplied, unmodified 4× logo, build/content/setup instructions,
  current evidence, limitations and links to the development docs.
- MIT terms for original port contributions, a scoped CC BY 4.0 logo notice,
  unchanged inherited license, credits and console/data risk terms.
- Contribution guidance and GitHub issue/PR templates. No publishing workflow.
- Ignore rules for game Content, media, archives, console material, saves, local
  settings, SDKs and generated builds. The exact README logo is an exception.
- `make check-repository` for the **current staged/tracked tree**, local public
  documentation links, unchanged inherited license and selected credential
  patterns. This is not exhaustive secret detection or legal clearance.

The inherited `TerrariaOGC.ico` contains a retail-style Terraria tree icon.
It is removed from the current index and remains ignored on the developer's
disk. Windows uses it if locally present, or the default application icon if
absent. Game behavior and the Switch asset-free default are unchanged.
The inherited Lidgren DLL remains a code dependency; it is not a game asset.

## History is a separate publication concern

`.gitignore` does not erase files already committed. Run:

```sh
make check-repository
python3 scripts/check_repository.py --history
```

The history check flags old upstream `TerrariaOGC.ico` and `TerrariaOGC.png` even
though it is no longer in the current tree. **Do not represent the complete
preserved history as asset-free or ready for an unreviewed push.** No destructive
history rewrite was performed. Before publishing the history, resolve that
legacy artwork's redistribution rights or authorize a separate sanitized
publication history while retaining the original local upstream checkout.
Submodule histories and exact binary dependency notices also need their own
review; the checker does not traverse them.

## Future source or binary release

1. Review licensing scope and all intended tracked files. Do not replace the
   upstream license with MIT or claim unrestricted rights to the game.
2. Resolve the history finding before pushing preserved history. Review all
   branches/tags that would be pushed, not just the current commit.
3. Test a clean clone with the pinned SDK workflow. Existing cached-build
   success is not a clean-machine test.
4. For a binary, use the default asset-free, trial-enabled build; never upload
   the personal NRO containing the Xbox tree icon or extracted game files.
   Carry the matching receipt and exact linked-library notices.
5. Read the current STATUS and risk notice. Save/load is a user-reported smoke
   test; interruption recovery, multiplayer, audio and performance are not
   broadly validated.

Nothing here guarantees absence of legal claims, console damage or data loss.
The license/disclaimer terms apply only to the extent permitted by law.
