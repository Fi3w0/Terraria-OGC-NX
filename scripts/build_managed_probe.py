#!/usr/bin/env python3
"""Build a standalone full-AOT FNA sample from the project's pinned sources/SDKs.

All generated files stay in build/. This does not execute or deploy the NRO.
The upstream FNA assembly is kept rooted during trimming for this bring-up
sample; generic content-reader completeness still needs separate testing.
"""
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

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build/managed-probe"


def exported_functions(text):
    return sorted(set(re.findall(r"^([A-Za-z_][A-Za-z0-9_]*) [TW] ", text, re.MULTILINE)))


def main():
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
    OUT.mkdir(parents=True, exist_ok=True)
    logs = OUT / "logs"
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

    project = ROOT / "platform/switch/managed-probe"
    managed = project / "bin/Release/net9.0"
    run([dotnet, "build", project / "ManagedProbe.csproj", "-c", "Release", "--nologo"], "managed-build")
    run([dotnet, managed / "TerrariaFnaProbe.dll", "--verify-managed"], "managed-host-check")
    for library in ("FNA3D", "FAudio"):
        directory = ROOT / "build/fna-native" / library
        run(["cmake", "-S", ROOT / "external" / library, "-B", directory,
             f"-DCMAKE_TOOLCHAIN_FILE={devkit}/cmake/Switch.cmake", "-DBUILD_SHARED_LIBS=OFF",
             "-DBUILD_SDL3=OFF", "-DCMAKE_BUILD_TYPE=Release",
             f"-DSDL2_INCLUDE_DIRS={devkit}/portlibs/switch/include/SDL2",
             f"-DSDL2_LIBRARIES={devkit}/portlibs/switch/lib/libSDL2.a"], library + "-configure")
        run(["cmake", "--build", directory, "--parallel", "4"], library + "-build")
    # A fresh trim directory prevents stale modules from a previous dependency set.
    trimmed = OUT / "trimmed"
    if trimmed.exists():
        shutil.rmtree(trimmed)
    linker = mono / "artifacts/bin/Mono.Linker/Debug/net9.0/illink.dll"
    descriptors = mono / "src/mono/System.Private.CoreLib/src/ILLink"
    run([dotnet, linker, "-d", mono / "artifacts/bin/mono/libnx.arm64.Debug",
         "-d", mono / "artifacts/bin/runtime/net9.0-libnx-Debug-arm64", "-d", managed,
         "-x", descriptors / "ILLink.Descriptors.xml", "-x", descriptors / "ILLink.LinkAttributes.xml",
         "--feature", "System.Resources.UseSystemResourceKeys", "true", "--trim-mode", "link",
         "-a", managed / "TerrariaFnaProbe.dll", "-a", managed / "FNA.dll", "all", "-out", trimmed], "trim")
    cross = mono / "artifacts/bin/mono/linux.x64.Debug/cross/linux-x64/libnx-arm64/mono-aot-cross"
    for module in sorted(trimmed.glob("*.dll")):
        run([cross, "--path=" + str(trimmed), "--aot=full,static,direct-icalls,tool-prefix=aarch64-none-elf-", module], "aot-" + module.stem)

    generated = OUT / "generated"
    generated.mkdir(exist_ok=True)
    nm = devkit / "devkitA64/bin/aarch64-none-elf-nm"
    objects = sorted(trimmed.glob("*.dll.o"))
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
    sources = [project / "native/main.c", project / "native/fna_imports.c",
               *[shared / name for name in ["core.c", "io_util.c", "io_shims.c", "heap.c", "dl_shim.c",
                                            "dl_shim_libnx.c", "dl_shim_dotnet.c", "third_party/ini/ini.c"]],
               *sorted(generated.glob("*_symbols.c"))]
    native_objects = []
    for index, c_file in enumerate(sources):
        obj = OUT / f"native-{index}.o"
        run([devkit / "devkitA64/bin/aarch64-none-elf-gcc", *flags, "-c", c_file, "-o", obj], "native-" + str(index))
        native_objects.append(obj)
    static_libs = [*sorted((mono / "artifacts/bin/native/net9.0-libnx-Debug-arm64").glob("*.a")),
                   *[mono / "artifacts/obj/mono/libnx.arm64.Debug/out/lib" / name for name in
                     ["libmonosgen-2.0.a", "libmono-component-debugger-stub-static.a", "libmono-component-diagnostics_tracing-stub-static.a",
                      "libmono-component-hot_reload-stub-static.a", "libmono-component-marshal-ilgen-static.a"]],
                   mono / "artifacts/obj/mono/libnx.arm64.Debug/_deps/fetchzlibng-build/libz.a",
                   *sorted((sdk / "icu/libnx/lib").glob("*.a")), archives["FNA3D"], archives["FAudio"],
                   ROOT / "build/fna-native/FNA3D/libmojoshader.a"]
    sdl_flags = [relocate_flag(f, devkit) for f in shlex.split(subprocess.check_output([devkit / "portlibs/switch/bin/sdl2-config", "--libs"], text=True))]
    elf = OUT / "terraria-fna-probe.elf"
    run([devkit / "devkitA64/bin/aarch64-none-elf-g++", *arch, f"-specs={devkit}/libnx/switch.specs",
         *native_objects, *objects, "-Wl,--wrap=dlshim_loadLibrary", "-Wl,--wrap=dlshim_getSymbol",
         "-Wl,--gc-sections", f"-Wl,-Map,{OUT}/terraria-fna-probe.map", "-Wl,--start-group",
         *static_libs, *sdl_flags, "-lm", "-lstdc++", "-Wl,--end-group", "-o", elf], "link")
    romfs = OUT / "romfs"
    if romfs.exists():
        shutil.rmtree(romfs)
    romfs.mkdir()
    for dll in trimmed.glob("*.dll"):
        shutil.copy2(dll, romfs / dll.name)
    shutil.copy2(sdk / "icu/libnx/share/icu/77.1/icudt77l.dat", romfs / "icudt77l.dat")
    shutil.copy2(project / "probe.ini", romfs / "probe.ini")
    nacp = OUT / "terraria-fna-probe.nacp"
    nro = OUT / "terraria-fna-probe.nro"
    run([devkit / "tools/bin/nacptool", "--create", "Terraria FNA probe", "TerrariaOGC contributors", "0.1.0", nacp], "nacp")
    run([devkit / "tools/bin/elf2nro", elf, nro, f"--nacp={nacp}", f"--romfsdir={romfs}"], "package")
    elf_header = elf.read_bytes()[:64]
    if elf_header[:5] != b"\x7fELF\x02" or struct.unpack_from("<H", elf_header, 18)[0] != 183:
        raise RuntimeError("Linked output is not an ARM64 ELF")
    if nro.read_bytes()[16:20] != b"NRO0":
        raise RuntimeError("Output has no NRO0 header")
    receipt = {"artifact": nro.name, "sha256": hashlib.sha256(nro.read_bytes()).hexdigest(),
               "bytes": nro.stat().st_size, "aot_modules": len(objects), "hardware_tested": False,
               "terraria_game": False, "host_managed_checks": True,
               "git_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
               "git_dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)),
               "managed_sdk": lock, "native_sdk": native_pin,
               "source_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in [Path(__file__), project / "Program.cs", project / "ManagedProbe.csproj",
                                           project / "probe.ini", project / "native/main.c", project / "native/fna_imports.c",
                                           ROOT / "platform/switch/framework/FNA.Switch.csproj"]},
               "submodule_revisions": subprocess.check_output(["git", "submodule", "status", "--recursive"], cwd=ROOT, text=True).splitlines(),
               "verification": {"arm64_elf": True, "nro_header": True, "trim_warnings_review_pending": True},
               "aot_dll_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(trimmed.glob("*.dll"))},
               "aot_object_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in objects}}
    (OUT / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"Built {nro.relative_to(ROOT)}; SHA-256 {receipt['sha256']}; hardware testing pending.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"build-managed-probe: {error}", file=sys.stderr)
        sys.exit(1)
