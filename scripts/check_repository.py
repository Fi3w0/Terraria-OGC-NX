#!/usr/bin/env python3
"""Audit the tracked tree before sharing; --history separately checks reachable history.

Read-only, local, and intentionally not a legal clearance or exhaustive secret
scanner. Submodules keep their own histories/notices and are not traversed.
"""
import argparse
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {"docs/media/port-logo.png", "TerrariaOGC/Dependencies/Lidgren.Network.dll"}
SUFFIXES = set("png jpg jpeg gif bmp ico dds tga webp svg mp4 webm flac m4a xnb wav ogg mp3 "
               "xwb xsb xgs xma xwma fnt ttf otf xpr bnk bank rar zip 7z tar gz xz iso xex xbe "
               "stfs live con pirs god zar pak arc bin nro nacp elf nsp xci nca "
               "plr wld dat keys key pem pfx p12 tik cert dll exe so dylib a lib".split())
DIRECTORIES = {".cache", ".tools", "build", "dist", "content", "assets", "gameassets",
               "roms", "dumps", "extracted", "converted", "saves", "savedgames", "nativelibs"}
PUBLIC_DOCS = ["README.md", "LICENSING.md", "DISCLAIMER.md", "NOTICE.md", "CONTRIBUTING.md",
               "docs/media/LICENSE.md", "docs/repository-preparation.md"]
SECRET = re.compile(rb"(?:gh[pousr]_[A-Za-z0-9]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)")


def prohibited(name):
    if name in ALLOWED:
        return False
    path = PurePosixPath(name)
    return (any(part.casefold() in DIRECTORIES for part in path.parts[:-1]) or
            path.suffix.lower().lstrip(".") in SUFFIXES or
            path.name.casefold() == "settings.ini" or path.name == ".env" or path.name.startswith(".env."))


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", action="store_true", help="Also fail on excluded material in reachable Git history")
    args = parser.parse_args()
    entries = git("ls-files", "--stage", "-z").split(b"\0")
    tracked = set()
    errors = []
    for entry in entries:
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        mode, object_id, _ = metadata.split()
        name = raw_path.decode()
        tracked.add(name)
        if mode == b"160000":
            continue
        if prohibited(name):
            errors.append("Excluded material is tracked: " + name)
        if mode != b"120000" and name not in ALLOWED:
            # Inspect staged bytes, without printing any matched credential.
            if SECRET.search(git("cat-file", "blob", object_id.decode())):
                errors.append("Possible credential in staged file: " + name)
    upstream = git("show", "d83bbf0b7cbf58dc228f8856697bb0eb5de7dc27:LICENSE.md")
    if (ROOT / "LICENSE.md").read_bytes() != upstream:
        errors.append("Inherited LICENSE.md differs from the pinned upstream license")
    for name in PUBLIC_DOCS:
        path = ROOT / name
        if name not in tracked:
            errors.append("Public document is not tracked: " + name)
            continue
        for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", path.read_text()):
            link = urlsplit(target)
            if link.scheme or link.netloc or not link.path:
                continue
            destination = (path.parent / unquote(link.path)).resolve()
            if not destination.is_file():
                errors.append(f"Broken local link in {name}: {target}")
            elif destination.is_relative_to(ROOT) and destination.relative_to(ROOT).as_posix() not in tracked:
                errors.append(f"Link to untracked file in {name}: {target}")
    if args.history:
        historical = set()
        for row in git("rev-list", "--objects", "--all").decode().splitlines():
            _, separator, name = row.partition(" ")
            if separator and prohibited(name):
                historical.add(name)
        errors.extend("Excluded path remains in reachable history: " + name for name in sorted(historical))
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Tracked-tree audit passed ({len(tracked)} paths); only the approved logo and inherited code DLL are binary exceptions.")
    if not args.history:
        print("History was not cleared: run --history separately before a future publication.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
