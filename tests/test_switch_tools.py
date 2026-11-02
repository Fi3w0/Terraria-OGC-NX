"""Host regressions for local toolchain relocation and verified archive handling."""
import hashlib
import importlib.util
import io
import tarfile
import tempfile
import unittest
from unittest import mock
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build = load("build_switch_probe")
bootstrap = load("bootstrap_switch")
with mock.patch.dict("sys.modules", {"bootstrap_switch": bootstrap}):
    managed = load("bootstrap_managed")
layout = load("aot_layout")
with mock.patch.dict("sys.modules", {"build_switch_probe": build, "aot_layout": layout}):
    managed_build = load("build_managed_probe")


class RelocationTests(unittest.TestCase):
    def test_native_resolver_includes_only_defined_function_symbols(self):
        symbols = "SDL_Init T 0 20\nSDL_Missing U\nSDL_Data B 0 8\nSDL_Init T 0 20\nSDL_Weak W 0 8\n"
        self.assertEqual(managed_build.exported_functions(symbols), ["SDL_Init", "SDL_Weak"])

    def test_mixed_sdl_config_flags_do_not_double_prefix_relocated_paths(self):
        devkit = Path("/checkout/.tools/devkitpro-root/opt/devkitpro")
        flags = [f"-I{devkit}/portlibs/switch/include/SDL2", "-isystem",
                 "/opt/devkitpro/libnx/include", "-L/opt/devkitpro/libnx/lib", "-lSDL2"]
        self.assertEqual([build.relocate_flag(flag, devkit) for flag in flags],
                         [flags[0], "-isystem", f"{devkit}/libnx/include",
                          f"-L{devkit}/libnx/lib", "-lSDL2"])

    def test_similarly_named_directory_is_not_relocated(self):
        self.assertEqual(build.relocate_flag("-I/opt/devkitpro-other/include", Path("/local")),
                         "-I/opt/devkitpro-other/include")


class ArchiveTests(unittest.TestCase):
    def archive(self, directory, entries):
        path = directory / "layer.tar"
        with tarfile.open(path, "w") as output:
            for name, data, target in entries:
                member = tarfile.TarInfo(name)
                if target:
                    member.type = tarfile.SYMTYPE
                    member.linkname = target
                    output.addfile(member)
                else:
                    member.size = len(data)
                    output.addfile(member, io.BytesIO(data))
        return path

    def test_only_required_sdk_components_are_extracted(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            archive = self.archive(directory, [
                ("opt/devkitpro/libnx/include/switch.h", b"header", None),
                ("etc/passwd", b"outside", None),
                ("opt/devkitpro/pacman/local/.wh.old-package", b"", None),
                ("opt/devkitpro/devkitARM/unneeded", b"unused", None),
            ])
            destination = directory / "root"
            destination.mkdir()
            self.assertEqual(bootstrap.extract_toolchain(archive, destination), 1)
            self.assertEqual((destination / "opt/devkitpro/libnx/include/switch.h").read_bytes(), b"header")
            self.assertFalse((destination / "etc").exists())
            self.assertFalse((destination / "opt/devkitpro/pacman").exists())

    def test_parent_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            archive = self.archive(directory, [("opt/devkitpro/libnx/../../../../outside", b"bad", None)])
            with self.assertRaises(ValueError):
                bootstrap.extract_toolchain(archive, directory / "root")
            self.assertFalse((directory / "outside").exists())

    def test_symlink_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            archive = self.archive(directory, [("opt/devkitpro/libnx/escape", b"", "../../../../outside")])
            with self.assertRaises(tarfile.FilterError):
                bootstrap.extract_toolchain(archive, directory / "root")

    def test_bad_download_digest_never_becomes_a_cached_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            source = directory / "source"
            source.write_bytes(b"corrupt")
            destination = directory / "cache"
            expected = "sha256:" + hashlib.sha256(b"correct").hexdigest()
            with self.assertRaises(ValueError):
                bootstrap.verified_download(source.as_uri(), expected, destination)
            self.assertFalse(destination.exists())

    def test_sha512_verified_download_uses_published_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            source.write_bytes(b"sdk payload")
            destination = Path(tmp) / "cache"
            expected = "sha512:" + hashlib.sha512(source.read_bytes()).hexdigest()
            bootstrap.verified_download(source.as_uri(), expected, destination)
            self.assertEqual(destination.read_bytes(), b"sdk payload")

    def test_sdk_zip_rejects_parent_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "sdk.zip"
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr("../outside", b"bad")
            with self.assertRaises(ValueError):
                managed.extract_sdk_zip(archive, Path(tmp) / "root")
            self.assertFalse((Path(tmp) / "outside").exists())

    def test_sdk_zip_restores_cross_compiler_executable_bit(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "sdk.zip"
            with zipfile.ZipFile(archive, "w") as output:
                info = zipfile.ZipInfo("bin/compiler")
                info.external_attr = 0o100755 << 16
                output.writestr(info, b"compiler fixture")
            managed.extract_sdk_zip(archive, Path(tmp) / "root")
            self.assertEqual((Path(tmp) / "root/bin/compiler").stat().st_mode & 0o777, 0o755)


if __name__ == "__main__":
    unittest.main()
