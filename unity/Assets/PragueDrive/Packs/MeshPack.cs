using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Runtime.InteropServices;
using System.Text;

namespace PragueDrive
{
    public static class MeshCatalog
    {
        public static readonly IReadOnlyList<string> Required = Array.AsReadOnly(new[]
        {
            "Car/Vltava", "Car/Crossover", "Car/Saloon", "Car/SaloonCabin", "Car/Drivers", "Cabin/Cockpit", "Cabin/Glove", "Architecture/Street", "Architecture/Andel", "Architecture/Distance", "Architecture/FarBand", "Smichov/Street",
            "Smichov/Houses", "Smichov/Foliage", "Smichov/Fixtures", "Fleet/Parked", "Traffic/Motors",
            "Transit/Tram", "Transit/PlatformBoard", "Crowd/Residents", "Smichov/Details", "Smichov/Gardens", "Smichov/Bank",
            "Smichov/Tactile", "Smichov/Terminal", "Smichov/Domovy", "Smichov/DomovyEdge", "Smichov/DomovyLife", "Smichov/RadlickaEdge",
            "Smichov/Konvarce", "Smichov/GardenWindow", "Smichov/SouthCourt", "Smichov/SouthGardens",
            "Flats/Hill", "Flats/City", "Flats/CityLamp", "Flats/PrintShop", "Flats/Cafe", "Flats/GardenListening"
        });
    }

    // PD01 is written by Tools/shared/pack.mjs and Tools/Smichov/geometry.py.
    // The compressed member holds one JSON directory followed by planar
    // vertex streams. Only the largest batch needs a temporary byte buffer.
    internal static class MeshPack
    {
        const int MaxHeader = 2 * 1024 * 1024;
        const int MaxBatch = 96 * 1024 * 1024;
        const int MaxTotal = 512 * 1024 * 1024;

        [Serializable]
        public sealed class Manifest
        {
            public Entry[] batches = null;
        }

        [Serializable]
        public sealed class Entry
        {
            public string name = null, part = null, texture = null, mode = null;
            public float smoothness = 0f, metallic = 0f;
            public int nv = 0, ni = 0;
            public bool doubleSided = false, hasUV = false, hasColor = false;

            public int ByteSize()
            {
                if (string.IsNullOrWhiteSpace(name) || string.IsNullOrWhiteSpace(part) || part.Contains("/") ||
                    texture == null || texture.StartsWith("/") || texture.Contains("..") || texture.Contains("\\") ||
                    (texture.Length != 0 && !hasUV))
                    throw new InvalidDataException("PD01 invalid batch name, part or texture path.");
                if (mode != "solid" && mode != "cutout" && mode != "glass" && mode != "unlit")
                    throw new InvalidDataException($"PD01 unsupported mode in {name}.");
                if (!(smoothness >= 0 && smoothness <= 1 && metallic >= 0 && metallic <= 1))
                    throw new InvalidDataException($"PD01 invalid material in {name}.");

                long size = (long)nv * (24 + (hasUV ? 8 : 0) + (hasColor ? 4 : 0)) + 4L * ni;
                if (nv < 3 || ni < 3 || ni % 3 != 0 || size > MaxBatch)
                    throw new InvalidDataException($"PD01 invalid vertex or triangle count in {name}.");
                return (int)size;
            }
        }

        // A view expires when the consumer returns. Ref structs prevent a
        // later batch from silently replacing a retained view of this data.
        public readonly ref struct Geometry
        {
            public readonly Entry Info;
            public readonly ReadOnlySpan<float> Positions, Normals, UVs;
            public readonly ReadOnlySpan<byte> Colors;
            public readonly ReadOnlySpan<int> Indices;

            internal Geometry(Entry info, ReadOnlySpan<byte> source)
            {
                Info = info;
                int n = info.nv;
                int attributes = n * (info.hasUV ? 32 : 24);
                int colorBytes = info.hasColor ? 4 * n : 0;
                var floats = MemoryMarshal.Cast<byte, float>(source.Slice(0, attributes));
                Positions = floats.Slice(0, 3 * n);
                Normals = floats.Slice(3 * n, 3 * n);
                UVs = floats.Slice(6 * n);
                Colors = source.Slice(attributes, colorBytes);
                Indices = MemoryMarshal.Cast<byte, int>(source.Slice(attributes + colorBytes));
                foreach (float f in floats)
                    if (float.IsNaN(f) || float.IsInfinity(f))
                        throw new InvalidDataException($"PD01 non-finite vertex in {info.name}.");
                foreach (int i in Indices)
                    if ((uint)i >= (uint)n)
                        throw new InvalidDataException($"PD01 invalid index in {info.name}.");
            }
        }

        public delegate void Consumer(Geometry geometry);

        // The station also has long decorative light strips. Register the
        // compact bay lenses and street lamps, keeping the other strips out.
        internal static bool IsFixtureBatch(string key, Entry item) =>
            key == "Smichov/Fixtures" ||
            (key == "Smichov/Domovy" && item.mode == "unlit" && item.name == "Domovy · side entry lamp") ||
            (key == "Smichov/Konvarce" && item.mode == "unlit" && item.name == "Konvářce awning lamps") ||
            (key == "Smichov/Terminal" && item.mode == "unlit" &&
             (item.name.StartsWith("Terminal edge Furniture ", StringComparison.Ordinal) ||
              item.name.StartsWith("South hill Furniture ", StringComparison.Ordinal)));

        static void Fill(Stream stream, byte[] destination, int size)
        {
            int offset = 0;
            while (offset < size)
            {
                int read = stream.Read(destination, offset, size - offset);
                if (read == 0) throw new InvalidDataException("PD01 incomplete mesh pack.");
                offset += read;
            }
        }

        public static void Read(byte[] compressed, Func<string, Manifest> parse, Consumer consume)
        {
            if (!BitConverter.IsLittleEndian) throw new PlatformNotSupportedException("PD01 needs little-endian data.");
            if (compressed == null || compressed.Length < 18 || compressed[0] != 31 || compressed[1] != 139 ||
                compressed[2] != 8)
                throw new InvalidDataException("Expected a gzip-compressed PD01 mesh pack.");

            using var file = new MemoryStream(compressed, false);
            using var stream = new GZipStream(file, CompressionMode.Decompress);
            var prefix = new byte[8];
            Fill(stream, prefix, prefix.Length);
            if (prefix[0] != 'P' || prefix[1] != 'D' || prefix[2] != '0' || prefix[3] != '1')
                throw new InvalidDataException("Unsupported mesh pack version.");
            int size = BitConverter.ToInt32(prefix, 4);
            if (size <= 0 || size > MaxHeader) throw new InvalidDataException("PD01 invalid header length.");
            var json = new byte[size];
            Fill(stream, json, size);
            Manifest manifest;
            try
            {
                manifest = parse(new UTF8Encoding(false, true).GetString(json));
            }
            catch (Exception error)
            {
                throw new InvalidDataException("PD01 invalid UTF-8 or JSON header.", error);
            }
            var entries = manifest?.batches;
            if (entries == null || entries.Length == 0 || entries.Length > 8192)
                throw new InvalidDataException("PD01 invalid batch directory.");

            int largest = 0;
            long total = prefix.Length + size;
            foreach (var entry in entries)
            {
                if (entry == null) throw new InvalidDataException("PD01 null batch.");
                int bytes = entry.ByteSize();
                largest = Math.Max(largest, bytes);
                total += bytes;
            }
            // The gzip ISIZE field also catches a missing trailer on decoders
            // that accept premature EOF. All supported packs are below 4 GiB.
            if (total > MaxTotal || total != BitConverter.ToUInt32(compressed, compressed.Length - 4))
                throw new InvalidDataException("PD01 size does not match the batch directory.");

            var buffer = new byte[largest];
            foreach (var entry in entries)
            {
                int bytes = entry.ByteSize();
                Fill(stream, buffer, bytes);
                consume(new Geometry(entry, new ReadOnlySpan<byte>(buffer, 0, bytes)));
            }
            if (stream.ReadByte() != -1) throw new InvalidDataException("PD01 trailing mesh data.");
        }
    }
}
