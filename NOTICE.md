# Credits and third-party notices

**Nintendo Switch port:** fi3w0 (Fi3w0). Original port contributions:
[MIT](LICENSES/MIT-Switch.txt), with scope in [LICENSING.md](LICENSING.md).

**TerrariaOGC:** PPrism. Upstream:
<https://github.com/PPrism/TerrariaOGC>, baseline
`d83bbf0b7cbf58dc228f8856697bb0eb5de7dc27`.
Its [Usage & Source License](LICENSE.md) remains in force.

**Original Terraria:** Re-Logic. **Old-generation console edition:** 505 Games
and Engine Software. Their game, assets and trademarks are not this port
author's work. Obtain your own game files; they are not supplied here.

| Component | License / notice location |
| --- | --- |
| FNA and inherited MonoGame material | Microsoft Public License; `external/FNA/licenses/LICENSE` and inherited file notices |
| FNA3D | zlib-style; `external/FNA3D/LICENSE` |
| MojoShader | `external/FNA3D/MojoShader/LICENSE.txt` |
| FAudio | zlib-style; `external/FAudio/LICENSE` and binding notices |
| SDL | zlib; `external/SDL/LICENSE.txt`; the Switch SDL2 binary comes from the pinned devkitPro SDK |
| mono-nx | MIT; `external/mono-nx/LICENSE` |
| .NET runtime/SDK | Preserve the matching SDK/runtime license and third-party notices; host SDK copies are under `.tools/dotnet/` |
| ICU and other SDK libraries | Their own terms; preserve notices for the exact linked components |
| Lidgren.Network | MIT according to upstream TerrariaOGC; the inherited `Dependencies/Lidgren.Network.dll` is a code dependency, not game content |
| Newtonsoft.Json | MIT; version locked in the Switch project's NuGet lock file |
| Port logo | [CC BY 4.0 notice](docs/media/LICENSE.md), for rights held by fi3w0 |

Submodule revisions, toolchain locks and artifact receipts identify what was
used. Keep source headers and dependency license files. Before a binary
distribution, collect the notices for its exact linked libraries; merely
including this table is not a substitute for their license texts.

Reference projects are documented in [the source audit](docs/research/2026-10-25-source-audit.md).
Their existence does not establish this port's performance or compatibility.
