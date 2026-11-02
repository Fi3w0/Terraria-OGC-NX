#!/usr/bin/env python3
"""Compile/package the asset-free native probe and record exactly what was built."""
import hashlib
import json
import os
import shlex
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def relocate_flag(flag, devkit):
    for prefix in ("-I", "-L", ""):
        if not flag.startswith(prefix):
            continue
        path = flag[len(prefix):]
        if path == "/opt/devkitpro" or path.startswith("/opt/devkitpro/"):
            return prefix + str(devkit) + path[len("/opt/devkitpro"):]
    return flag


def run(command, env):
    print("+ " + shlex.join(map(str, command)), flush=True)
    subprocess.run(list(map(str, command)), env=env, check=True, cwd=ROOT)


def main():
    devkit = Path(os.environ.get("DEVKITPRO", ROOT / ".tools/devkitpro-root/opt/devkitpro")).resolve()
    required = ["devkitA64/bin/aarch64-none-elf-gcc", "devkitA64/bin/aarch64-none-elf-g++",
                "tools/bin/elf2nro", "tools/bin/nacptool", "portlibs/switch/bin/sdl2-config"]
    missing = [str(devkit / name) for name in required if not (devkit / name).is_file()]
    if missing:
        raise RuntimeError("Missing toolchain components:\n" + "\n".join(missing) + "\nRun: make bootstrap-switch")
    env = os.environ.copy()
    env.update(DEVKITPRO=str(devkit), DEVKITA64=str(devkit / "devkitA64"))
    env["PATH"] = str(devkit / "tools/bin") + ":" + str(devkit / "devkitA64/bin") + ":" + env["PATH"]
    env["SOURCE_DATE_EPOCH"] = subprocess.check_output(["git", "log", "-1", "--format=%ct"], cwd=ROOT, text=True).strip()
    config = devkit / "portlibs/switch/bin/sdl2-config"

    def sdl_flags(option):
        flags = shlex.split(subprocess.check_output([str(config), option], env=env, text=True))
        # The pinned portlibs contain /opt/devkitpro in their dependency flags.
        return [relocate_flag(flag, devkit) for flag in flags]

    output = ROOT / "build/switch-probe"
    output.mkdir(parents=True, exist_ok=True)
    source = ROOT / "platform/switch/probe/source/main.c"
    obj, elf, nacp, nro = [output / ("terraria-platform-probe" + suffix) for suffix in (".o", ".elf", ".nacp", ".nro")]
    arch = ["-march=armv8-a+crc+crypto", "-mtune=cortex-a57", "-mtp=soft", "-fPIE"]
    run([devkit / required[0], "-std=c11", "-O2", "-g", "-Wall", "-Wextra", "-Werror",
         "-ffunction-sections", f"-ffile-prefix-map={ROOT}=.", *arch, *sdl_flags("--cflags"),
         "-c", source, "-o", obj], env)
    run([devkit / required[1], *arch, f"-specs={devkit}/libnx/switch.specs", obj,
         "-Wl,--gc-sections", f"-Wl,-Map,{output}/terraria-platform-probe.map",
         *sdl_flags("--libs"), "-o", elf], env)
    run([devkit / "tools/bin/nacptool", "--create", "Terraria platform probe", "TerrariaOGC contributors", "0.1.0", nacp], env)
    run([devkit / "tools/bin/elf2nro", elf, nro, f"--nacp={nacp}"], env)
    elf_data, nro_data = elf.read_bytes(), nro.read_bytes()
    if elf_data[:5] != b"\x7fELF\x02" or struct.unpack_from("<H", elf_data, 18)[0] != 183:
        raise RuntimeError("Output is not an ARM64 ELF")
    if nro_data[16:20] != b"NRO0":
        raise RuntimeError("Packaged output has no NRO0 header")
    sources = [source, Path(__file__), ROOT / "platform/switch/toolchain.lock.json"]
    local_receipt = ROOT / ".tools/devkitpro-root/receipt.json"
    provenance = json.loads(local_receipt.read_text()) if devkit == local_receipt.parent / "opt/devkitpro" and local_receipt.exists() else {"external_devkitpro": str(devkit), "pin_verified": False}
    receipt = {
        "artifact": nro.name, "sha256": hashlib.sha256(nro_data).hexdigest(), "bytes": len(nro_data),
        "git_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "git_dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)),
        "source_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sources},
        "toolchain": provenance,
        "compiler": subprocess.check_output([devkit / required[0], "--version"], text=True).splitlines()[0],
        "sdl": subprocess.check_output([config, "--version"], text=True).strip(),
        "verification": {"arm64_elf": True, "nro_header": True, "hardware_tested": False,
                         "terraria_game": False, "managed_runtime_tested": False},
    }
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"Built {nro.relative_to(ROOT)}\nSHA-256 {receipt['sha256']}\nHardware testing is pending.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"build-switch-probe: {error}", file=sys.stderr)
        sys.exit(1)
