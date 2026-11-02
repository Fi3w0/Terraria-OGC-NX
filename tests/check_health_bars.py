#!/usr/bin/env python3
"""Opt-in host GLES rendering check; needs CMake, SDL2 headers and a display.

Exercises the real NPC.DrawInfo, using its actual white-texture initialization
without loading game assets. This is not Switch hardware verification.
"""
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def run(command, env=None):
    subprocess.run(list(map(str, command)), cwd=ROOT, env=env, check=True)


def main():
    native = ROOT / "build/host-fna3d"
    run(["cmake", "-S", ROOT / "external/FNA3D", "-B", native,
         "-DBUILD_SDL3=OFF", "-DCMAKE_BUILD_TYPE=Release"])
    run(["cmake", "--build", native, "-j", "4"])
    output = ROOT / "build/health-bar-check"
    output.mkdir(parents=True, exist_ok=True)
    source = (ROOT / "TerrariaOGC/Terraria/Main.cs").read_text(encoding="latin-1")
    start = source.index("\n", source.index("WorldView.LoadContent(Content);")) + 1
    end = source.index("\t\t\tUI.LoadContent(Content);", start)
    (output / "WhiteTexture.cs").write_text(
        "using Microsoft.Xna.Framework; using Microsoft.Xna.Framework.Graphics; "
        "using static Terraria.Main;\npartial class HealthBarCheck { "
        "private void CreateWhiteTexture() {\n" + source[start:end] + "\n} }\n")
    (output / "HealthBarCheck.csproj").write_text(f"""<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net9.0</TargetFramework>
    <DefineConstants>SWITCH</DefineConstants></PropertyGroup>
  <ItemGroup><Compile Include="{ROOT}/tests/HealthBarCheck.cs" />
    <ProjectReference Include="{ROOT}/platform/switch/game/Terraria.Switch.csproj" />
  </ItemGroup>
</Project>
""")
    env = os.environ.copy()
    env.update(FNA_PLATFORM_BACKEND="SDL2", FNA3D_FORCE_DRIVER="opengl",
               FNA3D_OPENGL_FORCE_ES3="1", DOTNET_CLI_TELEMETRY_OPTOUT="1")
    env["LD_LIBRARY_PATH"] = str(native) + ":" + env.get("LD_LIBRARY_PATH", "")
    run([ROOT / ".tools/dotnet/dotnet", "run", "--project", output / "HealthBarCheck.csproj",
         "-c", "Release"], env)


if __name__ == "__main__":
    main()
