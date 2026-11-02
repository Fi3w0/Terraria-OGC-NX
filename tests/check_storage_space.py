#!/usr/bin/env python3
"""Check the actual managed/native SD-space bridge with controlled statvfs results.

Requires the host C compiler and SDL2 development files. No real saves/devices
are touched. The pinned mono-nx managed DriveInfo is loaded to reproduce zero
space; the real Switch bridge must return bytes, true zero space, or an error.
"""
import os
from pathlib import Path
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def run(command, **kwargs):
    return subprocess.run(list(map(str, command)), cwd=ROOT, check=True, **kwargs)


def main():
    output = ROOT / "build/storage-space-check"
    output.mkdir(parents=True, exist_ok=True)
    fixture = output / "statvfs.c"
    fixture.write_text('''#include <sys/statvfs.h>
#include <stdint.h>
#include <stdlib.h>
#include <errno.h>
#include <string.h>
int storage_test_statvfs(const char *path, struct statvfs *stats) {
    if (strcmp(path, "sdmc:/") != 0) { errno = ENOENT; return -1; }
    const char *mode = getenv("STORAGE_TEST_MODE");
    if (mode && strcmp(mode, "error") == 0) { errno = EIO; return -1; }
    memset(stats, 0, sizeof(*stats)); stats->f_frsize = 512;
    stats->f_bavail = mode && strcmp(mode, "full") == 0 ? 0 : 12ULL * 1024 * 1024 * 1024 / 512;
    return 0;
}
/* Unused keyboard export referenced by the real import resolver. */
int terraria_show_keyboard(const char *a, const char *b, const char *c, int d,
                          char *e, unsigned int f, unsigned int *g) { return -1; }
''')
    flags = shlex.split(subprocess.check_output(["pkg-config", "--cflags", "--libs", "sdl2"], text=True))
    run(["cc", "-shared", "-fPIC", "-Dstatvfs=storage_test_statvfs",
         ROOT / "platform/switch/game/native/paths.c", fixture, *flags,
         "-o", output / "libTerrariaSwitch.so"])
    (output / "StorageSpaceCheck.csproj").write_text(f'''<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net9.0</TargetFramework></PropertyGroup>
  <ItemGroup><Compile Include="{ROOT}/tests/StorageSpaceCheck.cs" />
    <ProjectReference Include="{ROOT}/platform/switch/game/Terraria.Switch.csproj" />
  </ItemGroup>
</Project>
''')
    dotnet = ROOT / ".tools/dotnet/dotnet"
    run([dotnet, "build", output / "StorageSpaceCheck.csproj", "-c", "Release", "--nologo"])
    pinned = ROOT / ".tools/mono-nx-sdk/dotnet_runtime/artifacts/bin/runtime/net9.0-libnx-Debug-arm64/System.IO.FileSystem.DriveInfo.dll"
    for mode in ("available", "full", "error"):
        env = os.environ.copy()
        env["LD_LIBRARY_PATH"] = str(output) + ":" + env.get("LD_LIBRARY_PATH", "")
        env["STORAGE_TEST_MODE"] = mode
        run([dotnet, output / "bin/Release/net9.0/StorageSpaceCheck.dll", pinned], env=env)


if __name__ == "__main__":
    main()
