#!/usr/bin/env python3
"""Verify/list a small read-only STFS package and optionally stage Content files.

Supports LIVE/PIRS, single hash-table backing blocks, and up to 28,900 data
blocks. Other layouts fail explicitly. Format references: Free60 STFS docs and
xenia-project/xenia src/xenia/vfs/devices/stfs_{xbox.h,container_device.cc}.
SHA-1 checks establish internal consistency, not the package's RSA authenticity.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path, PurePosixPath

BLOCK = 4096
END = 0xFFFFFF


class StfsPackage:
    def __init__(self, data):
        self.data = data
        if len(data) < 0xA000 or data[:4] not in (b"LIVE", b"PIRS"):
            raise ValueError("Expected a LIVE/PIRS STFS package")
        if data[0x379] != 0x24 or data[0x37B] != 1:
            raise ValueError("Unsupported STFS volume layout (single read-only hash tables required)")
        header_size = int.from_bytes(data[0x340:0x344], "big")
        if not 0x971A <= header_size <= 0x100000:
            raise ValueError("Invalid STFS header size")
        self.base = (header_size + BLOCK - 1) & ~(BLOCK - 1)
        self.count = int.from_bytes(data[0x395:0x399], "big")
        if not 0 < self.count <= 28900:
            raise ValueError("Unsupported STFS data-block count")
        self.block(self.count - 1)

    def offset(self, index):
        if not 0 <= index < self.count:
            raise ValueError(f"STFS block out of bounds: {index}")
        backing = index + index // 170 + 1 + (index >= 170)
        return self.base + backing * BLOCK

    def block(self, index):
        offset = self.offset(index)
        if offset + BLOCK > len(self.data):
            raise ValueError(f"Truncated STFS block: {index}")
        return self.data[offset:offset + BLOCK]

    def hash_entry(self, index):
        table = self.offset(index // 170 * 170) - BLOCK
        start = table + (index % 170) * 24
        return self.data[start:start + 24]

    def verify(self):
        groups = math.ceil(self.count / 170)
        top_offset = self.base if groups == 1 else self.base + 171 * BLOCK
        top = self.data[top_offset:top_offset + BLOCK]
        if hashlib.sha1(top).digest() != self.data[0x381:0x395]:
            raise ValueError("STFS top hash table mismatch")
        for group in range(groups):
            if groups > 1:
                offset = self.offset(group * 170) - BLOCK
                expected = top[group * 24:group * 24 + 20]
                if hashlib.sha1(self.data[offset:offset + BLOCK]).digest() != expected:
                    raise ValueError(f"STFS level-0 hash table mismatch: {group}")
        for index in range(self.count):
            if hashlib.sha1(self.block(index)).digest() != self.hash_entry(index)[:20]:
                raise ValueError(f"STFS data-block hash mismatch: {index}")

    def chain(self, start, count):
        seen = set()
        index = start
        for _ in range(count):
            if index == END or index in seen:
                raise ValueError("STFS block chain ended early or contains a cycle")
            seen.add(index)
            yield self.block(index)
            index = int.from_bytes(self.hash_entry(index)[21:24], "big")

    def entries(self):
        count = int.from_bytes(self.data[0x37C:0x37E], "little")
        first = int.from_bytes(self.data[0x37E:0x381], "little")
        if not 0 < count <= self.count:
            raise ValueError("Invalid STFS file-table block count")
        table = b"".join(self.chain(first, count))
        entries = []
        for index in range(len(table) // 64):
            raw = table[index * 64:(index + 1) * 64]
            length = raw[40] & 0x3F
            if length == 0:
                break
            if length > 40:
                raise ValueError("Invalid STFS filename length")
            name = raw[:length].decode("ascii")
            if name in (".", "..") or any(c in name for c in ("/", "\\", "\0", ":")):
                raise ValueError("Unsafe STFS filename")
            entries.append(dict(id=index, name=name, parent=int.from_bytes(raw[50:52], "big"),
                                directory=bool(raw[40] & 0x80), start=int.from_bytes(raw[47:50], "little"),
                                size=int.from_bytes(raw[52:56], "big")))

        def path_for(index, visiting):
            if index >= len(entries) or index in visiting:
                raise ValueError("Invalid/cyclic STFS parent directory")
            entry = entries[index]
            parent = entry["parent"]
            if parent == 0xFFFF:
                return entry["name"]
            if parent >= len(entries) or not entries[parent]["directory"]:
                raise ValueError("STFS parent is not a directory")
            return path_for(parent, visiting | {index}) + "/" + entry["name"]

        seen = set()
        for entry in entries:
            entry["path"] = path_for(entry["id"], set())
            key = entry["path"].casefold()
            if key in seen:
                raise ValueError("STFS contains colliding paths")
            seen.add(key)
        return entries

    def read_file(self, entry):
        if entry["directory"] or entry["size"] > self.count * BLOCK:
            raise ValueError("Invalid STFS file entry")
        return b"".join(self.chain(entry["start"], math.ceil(entry["size"] / BLOCK)))[:entry["size"]]


def stage_content(package, entries, destination):
    root = destination.resolve()
    count = 0
    for entry in entries:
        if entry["directory"] or not entry["path"].startswith("Content/"):
            continue
        target = root / PurePosixPath(entry["path"])
        if not target.resolve().is_relative_to(root):
            raise ValueError("Output path escapes the staging directory")
        payload = package.read_file(entry)
        if target.exists():
            if target.read_bytes() != payload:
                raise ValueError(f"Refusing to overwrite different existing content: {target}")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as output:
                output.write(payload)
        count += 1
    return count


def title_icon(data):
    """Return the package's title thumbnail PNG from the STFS metadata header."""
    size = int.from_bytes(data[0x1716:0x171A], "big")
    if not 8 < size <= 0x4000 or len(data) < 0x571A + size:
        raise ValueError("Package has no bounded title thumbnail")
    icon = data[0x571A:0x571A + size]
    if icon[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Title thumbnail is not a PNG")
    return icon


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--extract-content", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--extract-icon", type=Path, help="Write the title thumbnail PNG (local builds only)")
    args = parser.parse_args()
    if args.package.stat().st_size > 256 * 1024**2:
        raise ValueError("Package exceeds the 256 MiB inspection limit")
    package = StfsPackage(args.package.read_bytes())
    package.verify()
    entries = package.entries()
    # Read every file chain too, including files that are not staged or executed.
    files = [{"path": e["path"], "size": e["size"],
              "sha256": hashlib.sha256(package.read_file(e)).hexdigest()}
             for e in entries if not e["directory"]]
    paths = {e["path"].casefold() for e in entries}
    required = ["Content/UI/XBController.xnb", "Content/Achievements", "Content/ExtMusic"]
    report = {"package_sha256": hashlib.sha256(package.data).hexdigest(),
              "title_id": package.data[0x360:0x364].hex().upper(),
              "packed_version": int.from_bytes(package.data[0x358:0x35C], "big"),
              "data_blocks_verified": package.count, "file_chains_verified": len(files),
              "rsa_signature_verified": False, "ready_for_game": False,
              "missing_prepared_paths": [p for p in required if p.casefold() not in paths],
              "files": files}
    if args.extract_content:
        report["staged_content_files"] = stage_content(package, entries, args.extract_content)
    if args.extract_icon:
        with args.extract_icon.open("xb") as output:
            output.write(title_icon(package.data))
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(f"Verified {package.count} data blocks and {len(files)} file chains; title {report['title_id']}.")
    print("Not ready for game loading: " + ", ".join(report["missing_prepared_paths"]))
    if args.extract_content:
        print(f"Staged {report['staged_content_files']} unconverted Content files under {args.extract_content}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RecursionError) as error:
        print(f"inspect-stfs: {error}", file=sys.stderr)
        sys.exit(1)
