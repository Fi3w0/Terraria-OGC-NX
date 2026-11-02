#!/usr/bin/env python3
"""Install the pinned .NET host SDK and Mono Switch SDK inside .tools only."""
import json
import platform
import shutil
import stat
import sys
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

from bootstrap_switch import verified_download

ROOT = Path(__file__).resolve().parents[1]


def extract_sdk_zip(archive, destination):
    with zipfile.ZipFile(archive) as sdk:
        for member in sdk.infolist():
            path = PurePosixPath(member.filename)
            mode = member.external_attr >> 16
            if path.is_absolute() or ".." in path.parts or "\\" in member.filename or stat.S_ISLNK(mode):
                raise ValueError(f"Unsafe SDK zip member: {member.filename}")
            target = destination / path
            if not target.resolve().is_relative_to(destination.resolve()):
                raise ValueError(f"SDK zip member escapes destination: {member.filename}")
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with sdk.open(member) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output)
            target.chmod(0o755 if mode & 0o111 else 0o644)


def main():
    if sys.version_info < (3, 12) or platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("Python 3.12+ on Linux x86_64 is required")
    lock = json.loads((ROOT / "platform/switch/managed-toolchain.lock.json").read_text())
    for key, folder, suffix in [("dotnet", "dotnet", ".tar.gz"), ("mono_nx_sdk", "mono-nx-sdk", ".zip")]:
        pin = lock[key]
        destination = ROOT / ".tools" / folder
        receipt = destination / "receipt.json"
        if receipt.exists():
            if json.loads(receipt.read_text()) != pin:
                raise RuntimeError(f"Existing {folder} has a different pin; keep it separate")
            print(f"Pinned {folder} already extracted", flush=True)
            continue
        archive = ROOT / ".cache/downloads" / (folder + suffix)
        print(f"Downloading/verifying {folder}", flush=True)
        verified_download(pin["url"], pin["digest"], archive)
        destination.mkdir(parents=True, exist_ok=True)
        if suffix == ".zip":
            extract_sdk_zip(archive, destination)
        else:
            with tarfile.open(archive, "r|*") as stream:
                stream.extractall(destination, filter="data")
        receipt.write_text(json.dumps(pin, indent=2) + "\n")
        print(f"Ready: {destination}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, tarfile.TarError, zipfile.BadZipFile) as error:
        print(f"bootstrap-managed: {error}", file=sys.stderr)
        sys.exit(1)
