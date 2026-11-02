#!/usr/bin/env python3
"""Extract a pinned official devkitPro image's toolchain locally; no Docker daemon/root.

Only opt/devkitpro members are extracted. Every manifest and compressed layer is
SHA-256 verified before use. This does not install anything on a Switch or host OS.
"""
import hashlib
import json
import platform
import sys
import tarfile
import urllib.parse
import urllib.request
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "platform/switch/toolchain.lock.json"
PREFIX = PurePosixPath("opt/devkitpro")
COMPONENTS = {"devkitA64", "libnx", "tools", "portlibs", "licenses", "cmake"}


def digest_file(path, algorithm="sha256"):
    with path.open("rb") as stream:
        return algorithm + ":" + hashlib.file_digest(stream, algorithm).hexdigest()


def verified_download(url, expected, destination, headers=None):
    algorithm = expected.split(":", 1)[0]
    if algorithm not in ("sha256", "sha512"):
        raise ValueError(f"Unsupported download digest: {algorithm}")
    if destination.exists() and digest_file(destination, algorithm) == expected:
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(".partial")
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=60) as source, partial.open("wb") as target:
        while block := source.read(1024 * 1024):
            target.write(block)
    actual = digest_file(partial, algorithm)
    if actual != expected:
        partial.unlink()
        raise ValueError(f"Digest mismatch: expected {expected}, received {actual}")
    partial.replace(destination)


def extract_toolchain(archive, destination):
    count = 0
    with tarfile.open(archive, "r|*") as stream:
        for member in stream:
            path = PurePosixPath(member.name)
            if not path.is_relative_to(PREFIX):
                continue
            relative = path.relative_to(PREFIX)
            if not relative.parts or relative.parts[0] not in COMPONENTS:
                continue
            if ".." in path.parts or any(part.startswith(".wh.") for part in path.parts):
                raise ValueError(f"Unsupported layer member: {member.name}")
            # data_filter rejects absolute/traversing links and special files too.
            stream.extract(member, destination, filter="data")
            count += 1
    return count


def main():
    if sys.version_info < (3, 12):
        raise RuntimeError("Python 3.12+ is required for safe archive extraction")
    if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
        raise RuntimeError("This pinned toolchain supports Linux x86_64 only")
    lock = json.loads(LOCK.read_text())
    destination = ROOT / ".tools/devkitpro-root"
    receipt = destination / "receipt.json"
    if receipt.exists():
        if json.loads(receipt.read_text())["manifest_digest"] != lock["manifest_digest"]:
            raise RuntimeError("Existing toolchain has another pin; keep it separate before bootstrapping")
        print(f"Pinned toolchain already extracted: {destination / PREFIX}")
        return
    repository = lock["image"]
    scope = urllib.parse.urlencode({"service": "registry.docker.io", "scope": f"repository:{repository}:pull"})
    with urllib.request.urlopen("https://auth.docker.io/token?" + scope, timeout=30) as response:
        token = json.load(response)["token"]
    headers = {"Authorization": "Bearer " + token,
               "Accept": "application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json"}
    base = "https://registry-1.docker.io/v2/" + repository
    cache = ROOT / ".cache/oci"
    manifest_path = cache / (lock["manifest_digest"].split(":")[1] + ".json")
    verified_download(base + "/manifests/" + lock["manifest_digest"], lock["manifest_digest"], manifest_path, headers)
    manifest = json.loads(manifest_path.read_text())
    destination.mkdir(parents=True, exist_ok=True)
    for index, layer in enumerate(manifest["layers"], 1):
        digest = layer["digest"]
        archive = cache / (digest.split(":")[1] + ".tar.gz")
        print(f"Layer {index}/{len(manifest['layers'])}: {layer['size'] / 1024**2:.1f} MiB", flush=True)
        verified_download(base + "/blobs/" + digest, digest, archive, headers)
        print(f"  extracted {extract_toolchain(archive, destination)} toolchain members", flush=True)
    toolchain = destination / PREFIX
    required = ["devkitA64/bin/aarch64-none-elf-gcc", "libnx/switch_rules", "tools/bin/elf2nro"]
    for relative in required:
        if not (toolchain / relative).is_file():
            raise RuntimeError(f"Pinned image is missing {relative}")
    receipt.write_text(json.dumps(lock, indent=2) + "\n")
    print(f"Toolchain ready: {toolchain}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, tarfile.TarError) as error:
        print(f"bootstrap-switch: {error}", file=sys.stderr)
        sys.exit(1)
