#!/usr/bin/env python3
"""Reproduce the static source inventory. This does not compile or run the game."""
import argparse
import ctypes
import json
import re
import subprocess
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
args = parser.parse_args()
root = args.source.resolve()
files = sorted((root / "TerrariaOGC").rglob("*.cs"))
patterns = {
    "windows_ui": r"using (?:static )?System\.(?:Windows\.Forms|Drawing)",
    "registry": r"Registry\.CurrentUser",
    "direct_sdl3": r"^using SDL3;",
    "legacy_delegate_async": r"\.(?:BeginInvoke|EndInvoke)\(",
    "achievement_crypto": r"\b(?:CryptoStream|RijndaelManaged)\b",
    "font_reflection": r"SpriteFontN\.GetConstructor\(",
    "save_truncation": r"OpenFile\([^\n]*FileMode\.Create",
    "ocram_ai": r"void OcramAI\(",
    "fixed_timestep": r"IsFixedTimeStep =",
    "world_allocation": r"Tile\[,] TileSet =",
}
anchors = {key: [] for key in patterns}
lines_total = 0
unsafe_files = 0
non_utf8_files = []
for file in files:
    try:
        content = file.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        non_utf8_files.append(str(file.relative_to(root)))
        content = file.read_text(encoding="cp1252")
    lines = content.splitlines()
    lines_total += len(lines)
    unsafe_files += bool(re.search(r"\bunsafe\b", content))
    for key, pattern in patterns.items():
        for number, line in enumerate(lines, 1):
            if re.search(pattern, line):
                anchors[key].append({"file": str(file.relative_to(root)), "line": number, "text": line.strip()})

def revision(folder):
    return subprocess.check_output(["git", "-C", str(folder), "rev-parse", "HEAD"], text=True).strip()

class TileEstimate(ctypes.Structure):
    _fields_ = [(name, typ) for name, typ in [
        ("active", ctypes.c_uint8), ("type", ctypes.c_uint8),
        ("flags", ctypes.c_uint8), ("liquid", ctypes.c_uint8),
        ("lava", ctypes.c_uint8), ("wall", ctypes.c_uint8),
        ("wall_x", ctypes.c_uint16), ("wall_y", ctypes.c_uint8),
        ("frame_number", ctypes.c_uint8), ("frame_x", ctypes.c_int16),
        ("frame_y", ctypes.c_int16),
    ]]

result = {
    "source": str(root), "revision": revision(root),
    "scope": "Static inspection only; includes all conditional C# branches and Dependencies sources.",
    "cs_files": len(files), "cs_lines": lines_total, "files_containing_unsafe": unsafe_files,
    "non_utf8_files_decoded_as_cp1252_for_inventory": non_utf8_files,
    "anchors": anchors,
    "estimates_not_runtime_measurements": {
        "tile_bytes_assuming_sequential_native_equivalent_layout": ctypes.sizeof(TileEstimate),
        "large_world_tile_mib_excluding_array_overhead": 5040 * 1440 * ctypes.sizeof(TileEstimate) / 1024**2,
        "seven_rgba8_targets_per_fullscreen_view_mib_excluding_driver_overhead": {
            str(h): 7 * (h * 16 // 9 + 64) * (h + 96) * 4 / 1024**2 for h in (540, 720, 1080)
        },
    },
    "external_revisions": {name: revision(root / "external" / name) for name in ["FNA", "FNA3D", "FAudio", "SDL"]},
}
print(json.dumps(result, indent=2))
