#!/usr/bin/env python3
"""Stage user-provided console content and convert verified XMA2/xWMA audio.

Never changes inputs or downloads assets. Supports the inspected XACT v46/44
noncompact wave bank and simple single-wave cues only. Unsupported layouts fail.
Format references: pinned FAudio/src/FACT_internal.c and FNA SoundEffectReader.
"""
import argparse
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WMA_ALIGN = (929, 1487, 1280, 2230, 8917, 8192, 4459, 5945, 2304, 1536, 1485, 1008, 2731, 4096, 6827, 5462, 1280)
WMA_AVERAGE = (12000, 24000, 4000, 6000, 8000, 20000, 2500)


def bounded(data, start, length):
    if start < 0 or length < 0 or start + length > len(data):
        raise ValueError("Audio bank range exceeds input")
    return data[start:start + length]


def u32(data, offset, endian=">"):
    return struct.unpack(endian + "I", bounded(data, offset, 4))[0]


def chunk(name, data):
    return name + struct.pack("<I", len(data)) + data + (b"\0" if len(data) & 1 else b"")


def music_entries(bank, cues):
    if bank[:4] != b"DNBW" or (u32(bank, 4), u32(bank, 8)) != (46, 44):
        raise ValueError("Expected the inspected big-endian XACT 46/44 wave bank")
    segments = [(u32(bank, 12 + i * 8), u32(bank, 16 + i * 8)) for i in range(5)]
    for start, length in segments:
        bounded(bank, start, length)
    data = bounded(bank, *segments[0])
    flags, count = u32(data, 0), u32(data, 4)
    if flags & 0x20000 or not 0 < count <= 256 or u32(data, 72) != 24:
        raise ValueError("Compact/oversized wave banks or unknown metadata are unsupported")
    metadata = bounded(bank, *segments[1])
    if len(metadata) != count * 24:
        raise ValueError("Wave metadata count/size mismatch")
    seek = bounded(bank, *segments[2])
    bounded(seek, 0, count * 4)
    wave_data = bounded(bank, *segments[4])
    if cues[:4] != b'KBDS':
        raise ValueError("Expected big-endian XACT sound bank")
    simple, complex_count = struct.unpack(">HH", bounded(cues, 19, 4))
    if simple != count or complex_count != 0 or bounded(cues, 27, 1) != b"\x01":
        raise ValueError("Only a complete set of simple, single-bank cues is supported")
    cue_offset, name_offset = u32(cues, 34), u32(cues, 66)
    result = []
    used_names, used_indices = set(), set()
    for cue_index in range(count):
        cue = bounded(cues, cue_offset + cue_index * 5, 5)
        sound_offset = u32(cue, 1)
        sound = bounded(cues, sound_offset, 12)
        if cue[0] != 4 or sound[0] & 1:
            raise ValueError("Complex cue/sound playback is unsupported")
        wave_index, wave_bank = struct.unpack(">HB", sound[9:12])
        if wave_bank != 0 or wave_index >= count or wave_index in used_indices:
            raise ValueError("Cue references a missing/repeated wave or another bank")
        name_pointer = u32(cues, name_offset + cue_index * 6)
        name_bytes = bounded(cues, name_pointer, min(128, len(cues) - name_pointer))
        end = name_bytes.find(b"\0")
        if end < 1:
            raise ValueError("Unterminated/empty cue name")
        name = name_bytes[:end].decode("ascii")
        if not re.fullmatch(r"[A-Za-z0-9_]+", name) or name.casefold() in used_names:
            raise ValueError("Unsafe or repeated cue name")
        used_names.add(name.casefold()); used_indices.add(wave_index)
        duration, mini, offset, length, loop_start, loop_length = struct.unpack(">6I", bounded(metadata, wave_index * 24, 24))
        tag, channels, rate, block = mini & 3, (mini >> 2) & 7, (mini >> 5) & 0x3ffff, (mini >> 23) & 255
        if tag != 3 or channels not in (1, 2) or not 8000 <= rate <= 96000:
            raise ValueError("Music conversion currently requires mono/stereo xWMA")
        if (block & 31) >= len(WMA_ALIGN) or (block >> 5) >= len(WMA_AVERAGE):
            raise ValueError("Invalid xWMA bitrate/alignment index")
        fmt = struct.pack("<HHIIHHH", 0x162 if mini >> 31 else 0x161, channels, rate,
                          WMA_AVERAGE[block >> 5], WMA_ALIGN[block & 31], 16, 0)
        seek_offset = u32(seek, wave_index * 4)
        table = count * 4 + seek_offset
        packet_count = u32(seek, table)
        if not 0 < packet_count <= length + 1:
            raise ValueError("Invalid xWMA packet count")
        raw_dpds = bounded(seek, table + 4, packet_count * 4)
        values = struct.unpack(">" + "I" * packet_count, raw_dpds)
        if any(a > b for a, b in zip(values, values[1:])):
            raise ValueError("Non-monotonic decoded packet sizes")
        dpds = struct.pack("<" + "I" * packet_count, *values)
        body = b"XWMA" + chunk(b"fmt ", fmt) + chunk(b"dpds", dpds) + chunk(b"data", bounded(wave_data, offset, length))
        result.append({"name": name, "wave_index": wave_index, "channels": channels, "sample_rate": rate,
                       "declared_samples": duration >> 4, "loop_start": loop_start, "loop_length": loop_length,
                       "container": b"RIFF" + struct.pack("<I", len(body)) + body})
    return result


def wave_parts(data):
    if data[:4] != b"RIFF" or bounded(data, 8, 4) != b"WAVE" or u32(data, 4, "<") != len(data) - 8:
        raise ValueError("Invalid converted RIFF/WAVE")
    parts = {}
    offset = 12
    while offset < len(data):
        tag = bounded(data, offset, 4)
        size = u32(data, offset + 4, "<")
        if tag in parts:
            raise ValueError("Repeated WAVE chunk")
        parts[tag] = bounded(data, offset + 8, size)
        offset += 8 + size + (size & 1)
    if offset != len(data) or b"fmt " not in parts or b"data" not in parts:
        raise ValueError("Incomplete WAVE chunks")
    return parts


def sound_xnb(wave, original):
    parts = wave_parts(wave)
    fmt = bounded(parts[b"fmt "], 0, 16)
    tag, channels, rate, _, align, bits = struct.unpack("<HHIIHH", fmt)
    if tag != 2 or channels != original["channels"] or rate != original["sampleRate"] or align != 128 or bits != 4:
        raise ValueError("Converted sound does not retain expected format/channel/rate")
    reader = b"Microsoft.Xna.Framework.Content.SoundEffectReader"
    # A single bare reader, version zero, zero shared resources, root reader one.
    payload = b"\x01" + bytes([len(reader)]) + reader + struct.pack("<I", 0) + b"\x00\x01"
    payload += struct.pack("<I", len(fmt)) + fmt + struct.pack("<I", len(parts[b"data"])) + parts[b"data"]
    payload += struct.pack("<iii", original["loopStart"], original["loopLength"], original["durationMs"])
    return b"XNBw\x05\x00" + struct.pack("<I", len(payload) + 10) + payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, help="Extracted source Content directory")
    parser.add_argument("prerequisites", type=Path, help="Extracted prerequisite Content directory")
    parser.add_argument("output", type=Path, help="New ignored workspace directory")
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / ".cache/asset-inspection") or output.exists():
        raise ValueError("Output must be a new directory under .cache/asset-inspection")
    if not args.raw.is_dir() or not args.prerequisites.is_dir():
        raise ValueError("Both input Content directories are required")
    for command in ("ffmpeg", "ffprobe"):
        if not shutil.which(command):
            raise ValueError(f"{command} must already be installed; no automatic system installation")
    dotnet = ROOT / ".tools/dotnet/dotnet"
    inspector = ROOT / "tools/asset-inspect/bin/Release/net9.0/XnbInspect.dll"
    if not inspector.exists():
        raise ValueError("Build XnbInspect first with make check-managed")
    output.mkdir(parents=True)
    content = output / "Content"
    content.mkdir()
    for source in sorted(args.raw.rglob("*")):
        relative = source.relative_to(args.raw)
        if source.is_symlink():
            raise ValueError("Symlink in raw asset input")
        if not source.is_file() or relative.parts[0] in ("Fonts", "Sounds"):
            continue
        target = content / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    for source in sorted(args.prerequisites.rglob("*")):
        if source.is_symlink():
            raise ValueError("Symlink in prerequisite input")
        if source.is_file():
            target = content / source.relative_to(args.prerequisites)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    # Only generated outputs may be replaced by the prerequisite overlay above.
    xma = output / "xma-source"
    sound_files = sorted((args.raw / "Sounds").glob("*.xnb"))
    result = subprocess.run([dotnet, inspector, "--export-sound", xma, *sound_files],
                            capture_output=True, text=True, check=True)
    sounds = [json.loads(line) for line in result.stdout.splitlines()]
    music = music_entries((args.raw / "Wave Bank.xwb").read_bytes(), (args.raw / "Sound Bank.xsb").read_bytes())
    logs = output / "logs"; logs.mkdir()
    decoded = output / "decoded"; decoded.mkdir()
    def convert(source, target, channels, rate, name):
        with (logs / (name + ".log")).open("w") as log:
            subprocess.run(["ffmpeg", "-hide_banner", "-v", "warning", "-xerror", "-nostdin", "-n",
                            "-i", source, "-af", "asetpts=N/SR/TB", "-ac", str(channels), "-ar", str(rate),
                            "-c:a", "adpcm_ms", "-block_size", "128", target], stdout=log, stderr=subprocess.STDOUT, check=True)
            subprocess.run(["ffmpeg", "-hide_banner", "-v", "warning", "-xerror", "-nostdin", "-i", target,
                            "-f", "null", "-"], stdout=log, stderr=subprocess.STDOUT, check=True)
    sound_output = content / "Sounds"; sound_output.mkdir()
    for row in sounds:
        name = Path(row["file"]).stem
        info = row["sound"]
        target = decoded / (name + ".wav")
        convert(xma / (name + ".wav"), target, info["channels"], info["sampleRate"], "sfx-" + name)
        (sound_output / (name + ".xnb")).write_bytes(sound_xnb(target.read_bytes(), info))
    music_output = content / "ExtMusic"; music_output.mkdir()
    for entry in music:
        source = xma / (entry["name"] + ".xwma")
        source.write_bytes(entry.pop("container"))
        convert(source, music_output / (entry["name"] + ".wav"), entry["channels"], entry["sample_rate"], entry["name"])
    report = {"game_target": "console-1.00-patched", "asset_revision_verified": False, "game_load_tested": False,
              "audio_playback_tested": False, "audio_host_decode_checked": True,
              "sound_count": len(sounds), "music": music,
              "source_audio_metadata": sounds,
              "ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0],
              "files": {str(p.relative_to(content)): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in sorted(content.rglob("*")) if p.is_file()}}
    (output / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Prepared {len(report['files'])} files: {len(sounds)} ADPCM sound XNBs, {len(music)} ADPCM music WAVs.")
    print("Game loading, source-revision matching and audio/visual comparisons remain unverified.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, struct.error, subprocess.CalledProcessError) as error:
        print(f"prepare-content: {error}", file=sys.stderr)
        sys.exit(1)
