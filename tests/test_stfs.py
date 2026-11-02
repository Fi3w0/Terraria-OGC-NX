"""Exercise STFS integrity, chain and path handling using synthetic data only."""
import hashlib
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("inspect_stfs", ROOT / "scripts/inspect_stfs.py")
stfs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stfs)


def fixture(name=b"sample.xnb", parent=0):
    data = bytearray(0xE000)
    data[:4] = b"LIVE"
    data[0x340:0x344] = (0xAD0E).to_bytes(4, "big")
    data[0x379:0x381] = b"\x24\x00\x01\x01\x00\x00\x00\x00"
    data[0x395:0x399] = (2).to_bytes(4, "big")
    table = 0xC000
    data[table:table + 7] = b"Content"
    data[table + 40] = 0x80 | 7
    data[table + 50:table + 52] = b"\xff\xff"
    entry = table + 64
    data[entry:entry + len(name)] = name
    data[entry + 40] = len(name)
    data[entry + 47:entry + 50] = (1).to_bytes(3, "little")
    data[entry + 50:entry + 52] = parent.to_bytes(2, "big")
    data[entry + 52:entry + 56] = (7).to_bytes(4, "big")
    data[0xD000:0xD007] = b"payload"
    for index in range(2):
        start = 0xB000 + index * 24
        block = data[0xC000 + index * 4096:0xD000 + index * 4096]
        data[start:start + 24] = hashlib.sha1(block).digest() + b"\x80\xff\xff\xff"
    data[0x381:0x395] = hashlib.sha1(data[0xB000:0xC000]).digest()
    return data


class StfsTests(unittest.TestCase):
    def test_verified_file_can_be_staged_without_executables_or_overwrite(self):
        package = stfs.StfsPackage(fixture())
        package.verify()
        entries = package.entries()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(stfs.stage_content(package, entries, root), 1)
            self.assertEqual((root / "Content/sample.xnb").read_bytes(), b"payload")
            self.assertEqual(stfs.stage_content(package, entries, root), 1)
            (root / "Content/sample.xnb").write_bytes(b"user content")
            with self.assertRaisesRegex(ValueError, "overwrite"):
                stfs.stage_content(package, entries, root)
            self.assertEqual((root / "Content/sample.xnb").read_bytes(), b"user content")

    def test_data_corruption_is_detected(self):
        data = fixture()
        data[0xD002] ^= 1
        with self.assertRaisesRegex(ValueError, "data-block hash mismatch"):
            stfs.StfsPackage(data).verify()

    def test_hash_table_corruption_is_detected(self):
        data = fixture()
        data[0xB001] ^= 1
        with self.assertRaisesRegex(ValueError, "top hash table mismatch"):
            stfs.StfsPackage(data).verify()

    def test_parent_traversal_filename_is_rejected(self):
        package = stfs.StfsPackage(fixture(b"../escape"))
        package.verify()
        with self.assertRaisesRegex(ValueError, "Unsafe STFS filename"):
            package.entries()

    def test_invalid_parent_index_is_rejected(self):
        package = stfs.StfsPackage(fixture(parent=9))
        with self.assertRaisesRegex(ValueError, "parent"):
            package.entries()

    def test_title_icon_is_bounded_png(self):
        data = fixture()
        png = b"\x89PNG\r\n\x1a\n" + b"icon"
        data[0x1716:0x171A] = len(png).to_bytes(4, "big")
        data[0x571A:0x571A + len(png)] = png
        self.assertEqual(stfs.title_icon(bytes(data)), png)
        data[0x571A] = 0
        with self.assertRaisesRegex(ValueError, "not a PNG"):
            stfs.title_icon(bytes(data))
        data[0x1716:0x171A] = (0x4001).to_bytes(4, "big")
        with self.assertRaisesRegex(ValueError, "bounded"):
            stfs.title_icon(bytes(data))

    def test_truncated_package_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Truncated"):
            stfs.StfsPackage(fixture()[:-1])

    def test_unsupported_resilient_layout_is_not_guessed(self):
        data = fixture()
        data[0x37B] = 0
        with self.assertRaisesRegex(ValueError, "Unsupported STFS volume"):
            stfs.StfsPackage(data)


if __name__ == "__main__":
    unittest.main()
