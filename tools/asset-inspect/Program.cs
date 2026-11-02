using System.Text;
using System.Text.Json;
using System.Buffers.Binary;
using Microsoft.Xna.Framework.Content;

internal static class Program
{
    private const int MaxBytes = 128 * 1024 * 1024;

    internal static byte[] Payload(byte[] bytes)
    {
        if (bytes.Length < 10 || bytes.Length > MaxBytes || bytes[0] != 'X' || bytes[1] != 'N' || bytes[2] != 'B')
            throw new InvalidDataException("Invalid XNB header/size");
        if (bytes[4] != 4 && bytes[4] != 5)
            throw new InvalidDataException("Unsupported XNB version");
        if ((bytes[5] & ~0x81) != 0 || BinaryPrimitives.ReadInt32LittleEndian(bytes.AsSpan(6)) != bytes.Length)
            throw new InvalidDataException("Unsupported XNB flags or mismatched file length");
        if ((bytes[5] & 0x80) == 0)
            return bytes[10..];
        if (bytes.Length < 14)
            throw new InvalidDataException("Missing XNB decompressed length");
        int expected = BinaryPrimitives.ReadInt32LittleEndian(bytes.AsSpan(10));
        if (expected < 1 || expected > MaxBytes)
            throw new InvalidDataException("XNB decompressed length exceeds inspection bounds");
        using var input = new MemoryStream(bytes[14..], false);
        using var output = new MemoryStream(expected);
        var decoder = new LzxDecoder(16);
        while (output.Position < expected)
        {
            int hi = input.ReadByte(), lo = input.ReadByte();
            if (hi < 0 || lo < 0)
                throw new InvalidDataException("Truncated XNB frame header");
            int frame = 0x8000;
            int block = (hi << 8) | lo;
            if (hi == 0xFF)
            {
                int frameLo = input.ReadByte(), blockHi = input.ReadByte(), blockLo = input.ReadByte();
                if (frameLo < 0 || blockHi < 0 || blockLo < 0)
                    throw new InvalidDataException("Truncated XNB extended frame");
                frame = (lo << 8) | frameLo;
                block = (blockHi << 8) | blockLo;
            }
            if (block < 1 || frame < 1 || frame > expected - output.Position || block > input.Length - input.Position)
                throw new InvalidDataException("XNB frame exceeds declared input/output lengths");
            long next = input.Position + block, before = output.Position;
            if (decoder.Decompress(input, block, output, frame) != 0 || output.Position - before != frame)
                throw new InvalidDataException("FNA LZX decoder rejected frame");
            input.Position = next;
        }
        return output.ToArray();
    }

    internal static object Inspect(byte[] bytes, string name, string waveFile = null)
    {
        byte[] payload = Payload(bytes);
        using var stream = new MemoryStream(payload, false);
        using var reader = new BinaryReader(stream, Encoding.UTF8);
        int count = reader.Read7BitEncodedInt();
        if (count < 1 || count > 256)
            throw new InvalidDataException("Invalid XNB reader count");
        var readers = new string[count];
        for (int i = 0; i < count; ++i)
        {
            int length = reader.Read7BitEncodedInt();
            if (length < 1 || length > 4096 || length > stream.Length - stream.Position)
                throw new InvalidDataException("Invalid XNB reader name length");
            readers[i] = Encoding.UTF8.GetString(reader.ReadBytes(length));
            reader.ReadInt32(); // Type-reader version, separate from the XNB version.
        }
        int shared = reader.Read7BitEncodedInt();
        if (shared < 0 || shared > 65536)
            throw new InvalidDataException("Invalid XNB shared-resource count");
        int root = reader.Read7BitEncodedInt();
        if (root < 1 || root > count)
            throw new InvalidDataException("Invalid XNB root-reader index");
        object texture = null;
        object sound = null;
        if (readers[root - 1].Split(',')[0] == "Microsoft.Xna.Framework.Content.Texture2DReader")
        {
            int format = reader.ReadInt32(), width = reader.ReadInt32(), height = reader.ReadInt32(), levels = reader.ReadInt32();
            if (width < 1 || width > 16384 || height < 1 || height > 16384 || levels < 1 || levels > 15)
                throw new InvalidDataException("Invalid XNB texture dimensions/levels");
            var sizes = new int[levels];
            for (int level = 0; level < levels; ++level)
            {
                int size = reader.ReadInt32();
                if (size < 1 || size > stream.Length - stream.Position)
                    throw new InvalidDataException("XNB texture mip exceeds payload");
                sizes[level] = size;
                stream.Position += size;
            }
            texture = new { format, width, height, levels, mipBytes = sizes };
        }
        if (readers[root - 1].Split(',')[0] == "Microsoft.Xna.Framework.Content.SoundEffectReader")
        {
            int formatLength = reader.ReadInt32();
            if (formatLength < 16 || formatLength > 256 || formatLength > stream.Length - stream.Position)
                throw new InvalidDataException("Invalid sound format length");
            byte[] format = reader.ReadBytes(formatLength);
            bool big = bytes[3] == 'x';
            ushort U16(int offset) => big ? BinaryPrimitives.ReadUInt16BigEndian(format.AsSpan(offset))
                                         : BinaryPrimitives.ReadUInt16LittleEndian(format.AsSpan(offset));
            uint U32(int offset) => big ? BinaryPrimitives.ReadUInt32BigEndian(format.AsSpan(offset))
                                       : BinaryPrimitives.ReadUInt32LittleEndian(format.AsSpan(offset));
            int dataLength = reader.ReadInt32();
            if (dataLength < 1 || dataLength > stream.Length - stream.Position - 12)
                throw new InvalidDataException("Sound data exceeds payload");
            long dataOffset = stream.Position;
            stream.Position += dataLength;
            int loopStart = reader.ReadInt32(), loopLength = reader.ReadInt32(), durationMs = reader.ReadInt32();
            if (waveFile != null)
                WriteWave(waveFile, format, big, payload.AsSpan((int)dataOffset, dataLength));
            sound = new { formatTag = U16(0), channels = U16(2), sampleRate = U32(4),
                          averageBytesPerSecond = U32(8), blockAlign = U16(12), bitsPerSample = U16(14),
                          formatLength, dataLength, loopStart, loopLength, durationMs, playbackTested = false };
        }
        if (waveFile != null && sound == null)
            throw new InvalidDataException("Only SoundEffect XNBs can be exported as WAVE");
        return new { file = name, platform = (char)bytes[3], version = bytes[4], flags = bytes[5],
                     payloadBytes = payload.Length, rootReader = readers[root - 1], sharedResources = shared,
                     texture, sound, gpuUploadTested = false };
    }

    private static void WriteWave(string path, byte[] original, bool big, ReadOnlySpan<byte> data)
    {
        byte[] format = (byte[])original.Clone();
        ushort tag = big ? BinaryPrimitives.ReadUInt16BigEndian(format) : BinaryPrimitives.ReadUInt16LittleEndian(format);
        if (tag != 0x166 || format.Length != 52)
            throw new InvalidDataException("Sound export currently requires the verified 52-byte XMA2 format");
        if (big)
        {
            int offset = 0;
            foreach (int width in new[] { 2, 2, 4, 4, 2, 2, 2, 2, 4, 4, 4, 4, 4, 4, 4, 1, 1, 2 })
            {
                Array.Reverse(format, offset, width);
                offset += width;
            }
            if (offset != format.Length)
                throw new InvalidDataException("XMA2 format layout mismatch");
        }
        if (BinaryPrimitives.ReadUInt16LittleEndian(format.AsSpan(16)) != 34)
            throw new InvalidDataException("XMA2 extra header length mismatch");
        using var stream = new FileStream(path, FileMode.CreateNew, FileAccess.Write);
        using var writer = new BinaryWriter(stream, Encoding.ASCII);
        writer.Write("RIFF"u8);
        writer.Write(4 + 8 + format.Length + 8 + data.Length + (data.Length & 1));
        writer.Write("WAVE"u8);
        writer.Write("fmt "u8); writer.Write(format.Length); writer.Write(format);
        writer.Write("data"u8); writer.Write(data.Length); writer.Write(data);
        if ((data.Length & 1) != 0) writer.Write((byte)0);
    }

    private static void SelfTest()
    {
        using var payload = new MemoryStream();
        int rootOffset;
        using (var writer = new BinaryWriter(payload, Encoding.UTF8, true))
        {
            writer.Write7BitEncodedInt(1);
            writer.Write("Microsoft.Xna.Framework.Content.Texture2DReader, Microsoft.Xna.Framework.Graphics");
            writer.Write(0);
            writer.Write7BitEncodedInt(0);
            rootOffset = (int)payload.Position;
            writer.Write7BitEncodedInt(1);
            writer.Write(0); writer.Write(1); writer.Write(1); writer.Write(1);
            writer.Write(4); writer.Write(new byte[] { 255, 0, 0, 255 });
        }
        byte[] bytes = new byte[10 + payload.Length];
        "XNBx"u8.CopyTo(bytes);
        bytes[4] = 5;
        BinaryPrimitives.WriteInt32LittleEndian(bytes.AsSpan(6), bytes.Length);
        payload.ToArray().CopyTo(bytes, 10);
        string report = JsonSerializer.Serialize(Inspect(bytes, "synthetic.xnb"));
        if (!report.Contains("\"width\":1") || !report.Contains("\"height\":1"))
            throw new InvalidOperationException("Texture metadata test failed");
        void Reject(byte[] invalid, string label)
        {
            try { Inspect(invalid, label); }
            catch (Exception error) when (error is InvalidDataException || error is EndOfStreamException || error is FormatException)
            { return; }
            throw new InvalidOperationException("Invalid XNB was accepted: " + label);
        }
        var badLength = (byte[])bytes.Clone();
        badLength[6] ^= 1;
        Reject(badLength, "bad-length");
        var badRoot = (byte[])bytes.Clone();
        badRoot[10 + rootOffset] = 0;
        Reject(badRoot, "bad-reader-index");
        var badMagic = (byte[])bytes.Clone();
        badMagic[0] = 0;
        Reject(badMagic, "bad-magic");
        var compressed = new byte[18];
        "XNBx"u8.CopyTo(compressed);
        compressed[4] = 5; compressed[5] = 0x80;
        BinaryPrimitives.WriteInt32LittleEndian(compressed.AsSpan(6), compressed.Length);
        BinaryPrimitives.WriteInt32LittleEndian(compressed.AsSpan(10), 100);
        compressed[14] = 0x7F; compressed[15] = 0xFF;
        Reject(compressed, "truncated-frame");
        BinaryPrimitives.WriteInt32LittleEndian(compressed.AsSpan(10), MaxBytes + 1);
        Reject(compressed, "excessive-output");
        using var soundPayload = new MemoryStream();
        int soundFormatOffset;
        using (var writer = new BinaryWriter(soundPayload, Encoding.UTF8, true))
        {
            writer.Write7BitEncodedInt(1);
            writer.Write("Microsoft.Xna.Framework.Content.SoundEffectReader"); // No assembly qualifier, as in supplied XNBs.
            writer.Write(0); writer.Write7BitEncodedInt(0); writer.Write7BitEncodedInt(1);
            writer.Write(52);
            soundFormatOffset = (int)soundPayload.Position;
            var format = new byte[52];
            BinaryPrimitives.WriteUInt16BigEndian(format, 0x166);
            BinaryPrimitives.WriteUInt16BigEndian(format.AsSpan(2), 1);
            BinaryPrimitives.WriteUInt32BigEndian(format.AsSpan(4), 22050);
            BinaryPrimitives.WriteUInt16BigEndian(format.AsSpan(12), 2);
            BinaryPrimitives.WriteUInt16BigEndian(format.AsSpan(14), 16);
            BinaryPrimitives.WriteUInt16BigEndian(format.AsSpan(16), 34);
            writer.Write(format); writer.Write(4); writer.Write(new byte[] { 1, 2, 3, 4 });
            writer.Write(0); writer.Write(0); writer.Write(1);
        }
        var soundBytes = new byte[10 + soundPayload.Length];
        "XNBx"u8.CopyTo(soundBytes); soundBytes[4] = 5;
        BinaryPrimitives.WriteInt32LittleEndian(soundBytes.AsSpan(6), soundBytes.Length);
        soundPayload.ToArray().CopyTo(soundBytes, 10);
        string soundReport = JsonSerializer.Serialize(Inspect(soundBytes, "synthetic-sound.xnb"));
        if (!soundReport.Contains("\"formatTag\":358") || !soundReport.Contains("\"sampleRate\":22050"))
            throw new InvalidOperationException("Unqualified big-endian sound reader metadata failed");
        var badSound = (byte[])soundBytes.Clone();
        BinaryPrimitives.WriteInt32LittleEndian(badSound.AsSpan(10 + soundFormatOffset - 4), 1024);
        Reject(badSound, "sound-format-exceeds-payload");
        string temporary = Path.Combine(Path.GetTempPath(), Guid.NewGuid() + ".wav");
        try
        {
            Inspect(soundBytes, "synthetic-sound.xnb", temporary);
            byte[] wave = File.ReadAllBytes(temporary);
            if (!wave.AsSpan(0, 4).SequenceEqual("RIFF"u8) ||
                BinaryPrimitives.ReadUInt16LittleEndian(wave.AsSpan(20)) != 0x166 ||
                BinaryPrimitives.ReadUInt32LittleEndian(wave.AsSpan(24)) != 22050 ||
                !wave.AsSpan(wave.Length - 4).SequenceEqual(new byte[] { 1, 2, 3, 4 }))
                throw new InvalidOperationException("XMA2 export header/endianness/payload failed");
        }
        finally { if (File.Exists(temporary)) File.Delete(temporary); }
        Console.WriteLine("Nine synthetic XNB checks passed, including unqualified sound readers and XMA2 export.");
    }

    public static int Main(string[] args)
    {
        try
        {
            if (args.Length == 1 && args[0] == "--self-test")
            {
                SelfTest();
                return 0;
            }
            if (args.Length == 0)
                throw new ArgumentException("Pass XNB file paths or --self-test");
            string export = null;
            if (args[0] == "--export-sound")
            {
                if (args.Length < 3)
                    throw new ArgumentException("Use --export-sound OUTPUT_DIRECTORY XNB...");
                export = Path.GetFullPath(args[1]);
                Directory.CreateDirectory(export);
                args = args[2..];
            }
            foreach (string path in args)
            {
                if (new FileInfo(path).Length > MaxBytes)
                    throw new InvalidDataException("XNB file exceeds inspection limit");
                Console.WriteLine(JsonSerializer.Serialize(Inspect(File.ReadAllBytes(path), path, export == null ? null : Path.Combine(export, Path.GetFileNameWithoutExtension(path) + ".wav"))));
            }
            return 0;
        }
        catch (Exception error) when (error is IOException || error is InvalidDataException ||
                                     error is ArgumentException || error is OverflowException || error is FormatException)
        {
            Console.Error.WriteLine("xnb-inspect: " + error.Message);
            return 1;
        }
    }
}
