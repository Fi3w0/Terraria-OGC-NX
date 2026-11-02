"""Exercise XACT music extraction and SoundEffect XNB packing using synthetic data only."""
import importlib.util
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("prepare_content", ROOT / "scripts/prepare_content.py")
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)

# xWMA mini-format: tag 3, stereo, 44.1 kHz, average index 1 (24000), alignment index 2 (1280).
MINI = 3 | (2 << 2) | (44100 << 5) | (((1 << 5) | 2) << 23)
WAVE = b"wma-packets!"


def wave_bank(packets=(4096, 8192)):
    bank_data = bytearray(96)
    struct.pack_into(">II", bank_data, 0, 0, 1)
    struct.pack_into(">I", bank_data, 72, 24)
    metadata = struct.pack(">6I", 1000 << 4, MINI, 0, len(WAVE), 0, 0)
    seek = struct.pack(">II", 0, len(packets)) + struct.pack(">" + "I" * len(packets), *packets)
    segments = [bytes(bank_data), metadata, seek, b"", WAVE]
    header = bytearray(b"DNBW" + struct.pack(">II", 46, 44) + bytes(40))
    offset = len(header)
    for index, segment in enumerate(segments):
        struct.pack_into(">II", header, 12 + index * 8, offset, len(segment))
        offset += len(segment)
    return bytes(header) + b"".join(segments)


def sound_bank(name=b"Music_1", wave_bank_index=0):
    data = bytearray(160)
    data[:4] = b"KBDS"
    struct.pack_into(">HH", data, 19, 1, 0)
    data[27] = 1
    struct.pack_into(">I", data, 34, 80)
    struct.pack_into(">I", data, 66, 90)
    struct.pack_into(">BI", data, 80, 4, 100)
    struct.pack_into(">HB", data, 109, 0, wave_bank_index)
    struct.pack_into(">I", data, 90, 120)
    data[120:120 + len(name) + 1] = name + b"\0"
    return bytes(data)


def adpcm_wave(channels=1, rate=21963, data=b"\x01" * 128):
    fmt = struct.pack("<HHIIHHHH", 2, channels, rate, 11000, 128, 4, 2, 244)
    body = b"WAVE" + prepare.chunk(b"fmt ", fmt) + prepare.chunk(b"data", data)
    return b"RIFF" + struct.pack("<I", len(body)) + body


class MusicExtractionTests(unittest.TestCase):
    def test_simple_cue_becomes_little_endian_xwma(self):
        [entry] = prepare.music_entries(wave_bank(), sound_bank())
        self.assertEqual((entry["name"], entry["channels"], entry["sample_rate"]), ("Music_1", 2, 44100))
        self.assertEqual(entry["declared_samples"], 1000)
        parts = prepare.wave_parts(entry["container"].replace(b"XWMA", b"WAVE", 1))
        self.assertEqual(struct.unpack("<HHIIHH", parts[b"fmt "][:16]), (0x161, 2, 44100, 24000, 1280, 16))
        self.assertEqual(struct.unpack("<II", parts[b"dpds"]), (4096, 8192))
        self.assertEqual(parts[b"data"], WAVE)

    def test_unsupported_or_unsafe_banks_fail(self):
        for cues in (sound_bank(wave_bank_index=1), sound_bank(name=b"../Music_1")):
            with self.assertRaises(ValueError):
                prepare.music_entries(wave_bank(), cues)
        with self.assertRaises(ValueError):
            prepare.music_entries(wave_bank(packets=(8192, 4096)), sound_bank())


class SoundXnbTests(unittest.TestCase):
    ORIGINAL = {"channels": 1, "sampleRate": 21963, "loopStart": 384, "loopLength": 16256, "durationMs": 743}

    def test_packed_xnb_matches_fna_sound_effect_reader_order(self):
        xnb = prepare.sound_xnb(adpcm_wave(), self.ORIGINAL)
        self.assertEqual(xnb[:6], b"XNBw\x05\x00")
        self.assertEqual(struct.unpack_from("<I", xnb, 6)[0], len(xnb))
        reader = b"Microsoft.Xna.Framework.Content.SoundEffectReader"
        offset = 10 + 1 + 1 + len(reader) + 4 + 2
        self.assertEqual(xnb[12:12 + len(reader)], reader)
        self.assertEqual(struct.unpack_from("<I", xnb, offset)[0], 16)
        self.assertEqual(struct.unpack_from("<HHIIHH", xnb, offset + 4), (2, 1, 21963, 11000, 128, 4))
        self.assertEqual(struct.unpack_from("<I", xnb, offset + 20)[0], 128)
        self.assertEqual(struct.unpack_from("<iii", xnb, offset + 24 + 128), (384, 16256, 743))
        self.assertEqual(len(xnb), offset + 24 + 128 + 12)

    def test_format_drift_is_rejected(self):
        for wave in (adpcm_wave(channels=2), adpcm_wave(rate=22050)):
            with self.assertRaises(ValueError):
                prepare.sound_xnb(wave, self.ORIGINAL)


if __name__ == "__main__":
    unittest.main()
