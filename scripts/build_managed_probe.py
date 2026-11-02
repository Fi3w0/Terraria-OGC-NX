#!/usr/bin/env python3
"""Build the full-AOT FNA diagnostic or console-1.00 (patched) game from pinned SDKs.

All generated files stay in build/. This does not execute or deploy the NRO.
The upstream FNA assembly is kept rooted during trimming for this bring-up
sample; generic content-reader completeness still needs separate testing.
"""
import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys
from pathlib import Path

from build_switch_probe import relocate_flag
from aot_layout import place_method_table

ROOT = Path(__file__).resolve().parents[1]


def exported_functions(text):
    return sorted(set(re.findall(r"^([A-Za-z_][A-Za-z0-9_]*) [TW] ", text, re.MULTILINE)))


def main(game=False, icon=None, splash_logo=None):
    splash_receipt = None
    if splash_logo is not None:
        if not game:
            raise ValueError("--splash-logo requires --game")
        splash_logo = splash_logo.resolve()
        data = splash_logo.read_bytes()
        if len(data) < 33 or len(data) > 4 * 1024 * 1024 or data[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
            raise ValueError("Splash logo must be a PNG of at most 4 MiB")
        width, height = struct.unpack_from(">II", data, 16)
        if not 1 <= width <= 960 or not 1 <= height <= 540:
            raise ValueError("Splash logo must fit the 960x540 game layout without scaling")
        splash_receipt = {"sha256": hashlib.sha256(data).hexdigest(), "width": width,
                          "height": height, "distribution": "personal build: user-supplied splash artwork"}
    output = ROOT / ("build/switch-game" if game else "build/managed-probe")
    project = ROOT / "platform/switch" / ("game" if game else "managed-probe")
    native_host = ROOT / "platform/switch/managed-probe/native"
    project_file = project / ("Terraria.Switch.csproj" if game else "ManagedProbe.csproj")
    assembly = "TerrariaOGC.Switch.dll" if game else "TerrariaFnaProbe.dll"
    artifact = "terraria-ogc" if game else "terraria-fna-probe"
    config = "game.ini" if game else "probe.ini"
    devkit = ROOT / ".tools/devkitpro-root/opt/devkitpro"
    sdk = ROOT / ".tools/mono-nx-sdk"
    mono = sdk / "dotnet_runtime"
    source = ROOT / "external/mono-nx"
    shared = source / "native/shared"
    dotnet = ROOT / ".tools/dotnet/dotnet"
    lock = json.loads((ROOT / "platform/switch/managed-toolchain.lock.json").read_text())
    native_pin = json.loads((ROOT / "platform/switch/toolchain.lock.json").read_text())
    native_receipt = ROOT / ".tools/devkitpro-root/receipt.json"
    if not native_receipt.exists() or json.loads(native_receipt.read_text()) != native_pin:
        raise RuntimeError("Native SDK missing or pin mismatch; run make bootstrap-switch")
    pin = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    if pin != lock["mono_nx_sdk"]["source_commit"]:
        raise RuntimeError("mono-nx checkout does not match the SDK pin")
    for folder, expected in [("dotnet", lock["dotnet"]), ("mono-nx-sdk", lock["mono_nx_sdk"])]:
        receipt = ROOT / ".tools" / folder / "receipt.json"
        if not receipt.exists() or json.loads(receipt.read_text()) != expected:
            raise RuntimeError("Managed SDK missing or pin mismatch; run make bootstrap-managed")
    env = os.environ.copy()
    env.update(DEVKITPRO=str(devkit), DEVKITA64=str(devkit / "devkitA64"),
               DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_SKIP_FIRST_TIME_EXPERIENCE="1")
    env["PATH"] = str(devkit / "devkitA64/bin") + ":" + str(devkit / "tools/bin") + ":" + env["PATH"]
    version = subprocess.check_output([dotnet, "--version"], env=env, cwd=ROOT, text=True).strip()
    if version != lock["dotnet"]["version"]:
        raise RuntimeError(f"Host .NET SDK version mismatch: {version}")
    output.mkdir(parents=True, exist_ok=True)
    logs = output / "logs"
    logs.mkdir(exist_ok=True)

    def run(command, log_name):
        print(f"{log_name}: {shlex.join(map(str, command[:3]))}", flush=True)
        with (logs / (log_name + ".log")).open("w") as log:
            log.write("+ " + shlex.join(map(str, command)) + "\n")
            log.flush()
            result = subprocess.run(list(map(str, command)), cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        if result.returncode:
            tail = (logs / (log_name + ".log")).read_text(errors="replace").splitlines()[-20:]
            raise RuntimeError(f"{log_name} failed:\n" + "\n".join(tail))

    managed = project / "bin/Release/net9.0"
    if game:
        run([dotnet, "restore", project_file, "--locked-mode"], "managed-restore")
    run([dotnet, "build", project_file, "-c", "Release", "--nologo", *(["--no-restore"] if game else [])], "managed-build")
    run([dotnet, managed / assembly, "--verify-managed"], "managed-host-check")
    for library in ("FNA3D", "FAudio"):
        directory = ROOT / "build/fna-native" / library
        run(["cmake", "-S", ROOT / "external" / library, "-B", directory,
             f"-DCMAKE_TOOLCHAIN_FILE={devkit}/cmake/Switch.cmake", "-DBUILD_SHARED_LIBS=OFF",
             "-DBUILD_SDL3=OFF", "-DCMAKE_BUILD_TYPE=Release",
             f"-DSDL2_INCLUDE_DIRS={devkit}/portlibs/switch/include/SDL2",
             f"-DSDL2_LIBRARIES={devkit}/portlibs/switch/lib/libSDL2.a"], library + "-configure")
        run(["cmake", "--build", directory, "--parallel", "4"], library + "-build")
    # A fresh trim directory prevents stale modules from a previous dependency set.
    trimmed = output / "trimmed"
    if trimmed.exists():
        shutil.rmtree(trimmed)
    linker = mono / "artifacts/bin/Mono.Linker/Debug/net9.0/illink.dll"
    descriptors = mono / "src/mono/System.Private.CoreLib/src/ILLink"
    run([dotnet, linker, "-d", mono / "artifacts/bin/mono/libnx.arm64.Debug",
         "-d", mono / "artifacts/bin/runtime/net9.0-libnx-Debug-arm64", "-d", managed,
         "-x", descriptors / "ILLink.Descriptors.xml", "-x", descriptors / "ILLink.LinkAttributes.xml",
         "--feature", "System.Resources.UseSystemResourceKeys", "true", "--trim-mode", "link",
         "-a", managed / assembly, *(["all"] if game else []), "-a", managed / "FNA.dll", "all", "-out", trimmed], "trim")
    cross = mono / "artifacts/bin/mono/linux.x64.Debug/cross/linux-x64/libnx-arm64/mono-aot-cross"
    # The Debug mono-aot-cross leaves each module's assembler source in its temp
    # directory (formerly ~12 GiB of /tmp across builds); keep it in build/ instead.
    aot_temp = output / "aot-temp"
    for module in sorted(trimmed.glob("*.dll")):
        if aot_temp.exists():
            shutil.rmtree(aot_temp)
        aot_temp.mkdir()
        # Full AOT reserves fixed trampoline pools per image. The game exhausted the
        # default 4096 specific trampolines in CoreLib on device ("Ran out of
        # trampolines of type 0"); RGCTX/IMT pools are raised with it.
        run([cross, "--path=" + str(trimmed), "--aot=full,static,direct-icalls,tool-prefix=aarch64-none-elf-,"
             f"temp-path={aot_temp},ntrampolines=16384,nrgctx-trampolines=16384,nimt-trampolines=2048", module],
            "aot-" + module.stem)
    shutil.rmtree(aot_temp, ignore_errors=True)

    generated = output / "generated"
    generated.mkdir(exist_ok=True)
    nm = devkit / "devkitA64/bin/aarch64-none-elf-nm"
    objects = sorted(trimmed.glob("*.dll.o"))
    if game:
        for obj in objects:
            place_method_table(obj, devkit)
    registrations = []
    for obj in objects:
        symbols = subprocess.check_output([nm, "--defined-only", "--format=posix", obj], text=True)
        matches = re.findall(r"^(mono_aot_module_[A-Za-z0-9_]+_info) [BD] ", symbols, re.MULTILINE)
        if len(matches) != 1:
            raise RuntimeError(f"Expected one AOT module registration in {obj.name}")
        registrations.append(f"REGISTER_MODULE({matches[0]});\n")
    (generated / "modules.h").write_text("".join(registrations))
    archives = {"SDL2": devkit / "portlibs/switch/lib/libSDL2.a",
                "FNA3D": ROOT / "build/fna-native/FNA3D/libFNA3D.a",
                "FAudio": ROOT / "build/fna-native/FAudio/libFAudio.a"}
    for library, archive in archives.items():
        symbols = exported_functions(subprocess.check_output([nm, "-g", "--defined-only", "--format=posix", archive], text=True))
        if not symbols:
            raise RuntimeError(f"No exported functions found in {archive}")
        lines = ["/* Generated from the target archive; missing symbols stay unresolved. */\n#include <string.h>\n",
                 f"void *getsym_{library}(const char *name) {{\n  if (!name) return 0;\n"]
        for symbol in symbols:
            lines.append(f'  if (strcmp(name, "{symbol}") == 0) {{ extern void {symbol}(void); return (void *){symbol}; }}\n')
        lines.append("  return 0;\n}\n")
        (generated / (library + "_symbols.c")).write_text("".join(lines))

    includes = [shared, generated, mono / "artifacts/bin/mono/libnx.arm64.Debug/include/mono-2.0",
                sdk / "icu/libnx/include", devkit / "libnx/include", devkit / "portlibs/switch/include"]
    arch = ["-march=armv8-a+crc+crypto", "-mtune=cortex-a57", "-mtp=soft", "-fPIE"]
    flags = [*arch, "-std=gnu11", "-O2", "-ffunction-sections", "-D__SWITCH__", "-D_GNU_SOURCE",
             "-DU_DISABLE_RENAMING=1", "-DDLSHIM_SDL2=1", *["-I" + str(p) for p in includes]]
    sources = [native_host / "main.c", native_host / "fna_imports.c",
               *[shared / name for name in ["core.c", "io_util.c", "io_shims.c", "heap.c", "dl_shim.c",
                                            "dl_shim_libnx.c", "dl_shim_dotnet.c", "third_party/ini/ini.c"]],
               *sorted(generated.glob("*_symbols.c"))]
    if game:
        flags.append("-DTERRARIA_GAME=1")
        sources.extend(sorted((project / "native").glob("*.c")))
    native_objects = []
    for index, c_file in enumerate(sources):
        obj = output / f"native-{index}.o"
        own_warnings = ["-Wall", "-Wextra", "-Werror"] if game and c_file.is_relative_to(project) else []
        run([devkit / "devkitA64/bin/aarch64-none-elf-gcc", *flags, *own_warnings, "-c", c_file, "-o", obj], "native-" + str(index))
        native_objects.append(obj)
    static_libs = [*sorted((mono / "artifacts/bin/native/net9.0-libnx-Debug-arm64").glob("*.a")),
                   *[mono / "artifacts/obj/mono/libnx.arm64.Debug/out/lib" / name for name in
                     ["libmonosgen-2.0.a", "libmono-component-debugger-stub-static.a", "libmono-component-diagnostics_tracing-stub-static.a",
                      "libmono-component-hot_reload-stub-static.a", "libmono-component-marshal-ilgen-static.a"]],
                   mono / "artifacts/obj/mono/libnx.arm64.Debug/_deps/fetchzlibng-build/libz.a",
                   *sorted((sdk / "icu/libnx/lib").glob("*.a")), archives["FNA3D"], archives["FAudio"],
                   ROOT / "build/fna-native/FNA3D/libmojoshader.a"]
    sdl_flags = [relocate_flag(f, devkit) for f in shlex.split(subprocess.check_output([devkit / "portlibs/switch/bin/sdl2-config", "--libs"], text=True))]
    elf = output / (artifact + ".elf")
    run([devkit / "devkitA64/bin/aarch64-none-elf-g++", *arch, f"-specs={devkit}/libnx/switch.specs",
         *(["-Wl,--wrap=SDL_GetBasePath", "-Wl,--wrap=SDL_GetPrefPath"] if game else []),
         *native_objects, *objects, "-Wl,--wrap=dlshim_loadLibrary", "-Wl,--wrap=dlshim_getSymbol",
         "-Wl,--gc-sections", f"-Wl,-Map,{output}/{artifact}.map", "-Wl,--start-group",
         *static_libs, *sdl_flags, "-lm", "-lstdc++", "-Wl,--end-group", "-o", elf], "link")
    romfs = output / "romfs"
    if romfs.exists():
        shutil.rmtree(romfs)
    romfs.mkdir()
    for dll in trimmed.glob("*.dll"):
        shutil.copy2(dll, romfs / dll.name)
    shutil.copy2(sdk / "icu/libnx/share/icu/77.1/icudt77l.dat", romfs / "icudt77l.dat")
    shutil.copy2(project / config, romfs / config)
    if splash_logo is not None:
        (romfs / "port-logo.png").write_bytes(data)
    nacp = output / (artifact + ".nacp")
    nro = output / (artifact + ".nro")
    run([devkit / "tools/bin/nacptool", "--create", "TerrariaOGC" if game else "Terraria FNA probe", "Re-Logic / 505 / Engine Software / PPrism" if game else "TerrariaOGC contributors", "0.1.0", nacp], "nacp")
    icon_args, icon_receipt = [], None
    if icon is not None:
        icon = icon.resolve()
        # Optional local icon (e.g. the user's package thumbnail). It is commercial
        # artwork, so the resulting NRO is a personal build and is marked as such.
        size = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                        "stream=width,height", "-of", "csv=p=0", icon], text=True).strip()
        width, height = (int(v) for v in size.split(","))
        if width != height or 256 % width:
            raise ValueError("Icon must be square with a size dividing 256 for exact pixel scaling")
        jpeg = output / "icon.jpg"
        run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", icon, "-vf", "scale=256:256:flags=neighbor",
             "-q:v", "2", jpeg], "icon")
        icon_args = [f"--icon={jpeg}"]
        icon_receipt = {"source_sha256": hashlib.sha256(icon.read_bytes()).hexdigest(),
                        "jpeg_sha256": hashlib.sha256(jpeg.read_bytes()).hexdigest(),
                        "distribution": "personal build only: icon is user-supplied commercial artwork"}
    run([devkit / "tools/bin/elf2nro", elf, nro, f"--nacp={nacp}", f"--romfsdir={romfs}", *icon_args], "package")
    elf_header = elf.read_bytes()[:64]
    if elf_header[:5] != b"\x7fELF\x02" or struct.unpack_from("<H", elf_header, 18)[0] != 183:
        raise RuntimeError("Linked output is not an ARM64 ELF")
    if nro.read_bytes()[16:20] != b"NRO0":
        raise RuntimeError("Output has no NRO0 header")
    receipt = {"artifact": nro.name, "sha256": hashlib.sha256(nro.read_bytes()).hexdigest(),
               "bytes": nro.stat().st_size, "aot_modules": len(objects), "hardware_tested": False,
               "terraria_game": game, "assets_bundled": icon is not None or splash_logo is not None,
               "icon": icon_receipt, "splash_logo": splash_receipt, "gameplay_tested": False, "host_managed_checks": True,
               "git_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
               "git_dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)),
               "managed_sdk": lock, "native_sdk": native_pin,
               "source_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in [Path(__file__), ROOT / "scripts/aot_layout.py", project_file, project / config,
                                           native_host / "main.c", native_host / "fna_imports.c",
                                           ROOT / "platform/switch/framework/FNA.Switch.csproj",
                                           *sorted(project.glob("*.cs")),
                                           *([project / "packages.lock.json"] if game else []),
                                           *sorted((project / "native").glob("*.c")),
                                           *([p for p in sorted((ROOT / "TerrariaOGC").rglob("*.cs"))
                                              if "obj" not in p.parts and "bin" not in p.parts] if game else [])]},
               "submodule_revisions": subprocess.check_output(["git", "submodule", "status", "--recursive"], cwd=ROOT, text=True).splitlines(),
               "verification": {"arm64_elf": True, "nro_header": True, "trim_warnings_review_pending": True},
               "aot_dll_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(trimmed.glob("*.dll"))},
               "aot_object_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in objects}}
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"Built {nro.relative_to(ROOT)}; SHA-256 {receipt['sha256']}; hardware testing pending.")


if __name__ == "__main__":
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--game", action="store_true", help="Build console-1.00 (patched) game instead of the diagnostic")
        parser.add_argument("--icon", type=Path, help="Local square PNG/JPEG icon; marks the NRO as a personal build")
        parser.add_argument("--splash-logo", type=Path, help="Local PNG shown after Engine Software; personal build only")
        args = parser.parse_args()
        main(args.game, args.icon, args.splash_logo)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"build-managed-probe: {error}", file=sys.stderr)
        sys.exit(1)
