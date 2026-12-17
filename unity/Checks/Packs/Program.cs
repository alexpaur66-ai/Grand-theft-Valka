using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Numerics;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using PragueDrive;

// Runs exactly the player's binary decoder. System.Text.Json substitutes for
// Unity's JsonUtility so the geometry tests need no editor or graphics device.
static class Program
{
    static readonly JsonSerializerOptions Fields = new JsonSerializerOptions { IncludeFields = true };
    static MeshPack.Manifest Parse(string json) => JsonSerializer.Deserialize<MeshPack.Manifest>(json, Fields);
    static string DirectoryJson(params MeshPack.Entry[] entries) =>
        JsonSerializer.Serialize(new MeshPack.Manifest { batches = entries }, Fields);

    static void Check(bool condition, string message)
    {
        if (!condition) throw new Exception(message);
    }

    static MeshPack.Entry Triangle() => new MeshPack.Entry
    {
        name = "Anděl", part = "station", mode = "solid", texture = "", nv = 3, ni = 3
    };

    static byte[] Pack(string json, byte[] body, string magic = "PD01", int? length = null)
    {
        using var output = new MemoryStream();
        using (var gzip = new GZipStream(output, CompressionLevel.Fastest, true))
        using (var writer = new BinaryWriter(gzip))
        {
            var jsonBytes = Encoding.UTF8.GetBytes(json);
            writer.Write(Encoding.ASCII.GetBytes(magic));
            writer.Write(length ?? jsonBytes.Length);
            writer.Write(jsonBytes);
            writer.Write(body);
        }
        return output.ToArray();
    }

    static void Layout()
    {
        var textured = Triangle();
        textured.hasUV = textured.hasColor = true;
        textured.texture = "Wall";
        var plain = Triangle();
        plain.nv = 65537;
        var body = new byte[120 + plain.nv * 24 + 12];
        BitConverter.GetBytes(-8.75f).CopyTo(body, 4);
        BitConverter.GetBytes(1.0f).CopyTo(body, 36 + 8);
        BitConverter.GetBytes(2.5f).CopyTo(body, 72 + 20);
        new byte[] { 255, 17, 200, 80 }.CopyTo(body, 96 + 4);
        body[112] = 2;
        body[116] = 1;
        BitConverter.GetBytes(65536).CopyTo(body, body.Length - 4);
        int seen = 0;
        MeshPack.Read(Pack(DirectoryJson(textured, plain), body), Parse, batch =>
        {
            Check(batch.Info.name == "Anděl" && batch.Info.part == "station", "Unicode name or part lost");
            if (++seen == 1)
            {
                Check(batch.Positions[1] == -8.75f && batch.Normals[2] == 1f, "Position/normal alignment");
                Check(batch.UVs[5] == 2.5f && batch.Colors[5] == 17 && batch.Colors[7] == 80, "UV/RGBA alignment");
                Check(batch.Indices.SequenceEqual(new[] { 0, 2, 1 }), "Triangle winding");
            }
            else
            {
                Check(batch.UVs.IsEmpty && batch.Colors.IsEmpty, "Missing attributes leaked from previous mesh");
                Check(batch.Positions.Length == plain.nv * 3 && batch.Indices[2] == 65536, "32-bit mesh truncated");
            }
        });
        Check(seen == 2, "Lost batch");
        Console.WriteLine("PASS  PD01 mixed layouts, sRGB, UTF-8, winding and 32-bit indices");
    }

    static void InvalidData()
    {
        int count = 0;
        void Reject(string reason, byte[] bytes)
        {
            try { MeshPack.Read(bytes, Parse, _ => { }); }
            catch (InvalidDataException) { count++; return; }
            throw new Exception("Accepted invalid pack: " + reason);
        }

        string json = DirectoryJson(Triangle());
        var body = new byte[84];
        var valid = Pack(json, body);
        Reject("null", null);
        Reject("not gzip", body);
        Reject("version", Pack(json, body, "PD02"));
        Reject("header size", Pack(json, body, length: int.MaxValue));
        Reject("broken JSON", Pack("{", body));
        Reject("no batches", Pack("{}", body));
        Reject("empty directory", Pack(DirectoryJson(), body));
        Reject("null entry", Pack(DirectoryJson(new MeshPack.Entry[] { null }), body));
        Reject("missing byte", Pack(json, new byte[83]));
        Reject("trailing byte", Pack(json, new byte[85]));
        Reject("truncated trailer", valid[..^1]);
        valid[^8] ^= 16;
        Reject("CRC", valid);

        foreach (Action<MeshPack.Entry> edit in new Action<MeshPack.Entry>[]
        {
            b => b.nv = int.MaxValue, b => b.ni = -3, b => b.ni = 4,
            b => b.name = " ", b => b.part = "walls/floor", b => b.mode = "unknown",
            b => b.metallic = 1.01f, b => b.smoothness = -.1f, b => b.texture = "NoUV",
            b => { b.texture = "../Wall"; b.hasUV = true; }
        })
        {
            var entry = Triangle();
            edit(entry);
            Reject(DirectoryJson(entry), Pack(DirectoryJson(entry), entry.hasUV ? new byte[108] : body));
        }
        foreach (int i in new[] { -1, 3, int.MaxValue })
        {
            BitConverter.GetBytes(i).CopyTo(body, 72);
            Reject("index " + i, Pack(json, body));
        }
        foreach (int offset in new[] { 4, 36, 76 })
        {
            var entry = Triangle();
            entry.hasUV = true;
            var data = new byte[108];
            BitConverter.GetBytes(offset == 36 ? float.NaN : float.PositiveInfinity).CopyTo(data, offset);
            Reject("non-finite vertex data", Pack(DirectoryJson(entry), data));
        }
        Console.WriteLine($"PASS  rejected {count} malformed PD01 inputs");
    }

    // Unity sees clockwise faces from outside. Mirroring Z but retaining
    // Three.js indices previously made the GT and its windows inside out.
    static void CheckWinding(string file, MeshPack.Geometry batch)
    {
        var p = MemoryMarshal.Cast<float, Vector3>(batch.Positions);
        var n = MemoryMarshal.Cast<float, Vector3>(batch.Normals);
        var triangles = batch.Indices;
        for (int i = 0; i < triangles.Length; i += 3)
        {
            int a = triangles[i], b = triangles[i + 1], c = triangles[i + 2];
            var cross = Vector3.Cross(p[b] - p[a], p[c] - p[a]);
            if (!(Vector3.Dot(cross, n[a] + n[b] + n[c]) > 0))
                throw new Exception($"{file} {batch.Info.part}/{batch.Info.name} reversed or degenerate face {i / 3}");
        }
    }

    static void Assets()
    {
        var root = new DirectoryInfo(AppContext.BaseDirectory);
        while (root != null && !Directory.Exists(Path.Combine(root.FullName, "Assets", "PragueDrive")))
            root = root.Parent;
        if (root == null) throw new DirectoryNotFoundException("Cannot locate the Unity project.");
        string art = Path.Combine(root.FullName, "Assets", "PragueDrive", "Resources");
        var files = Directory.EnumerateFiles(art, "*", SearchOption.AllDirectories)
            .Select(f => Path.GetRelativePath(art, f).Replace('\\', '/')).ToHashSet(StringComparer.Ordinal);
        var missing = new SortedSet<string>(StringComparer.Ordinal);
        foreach (string key in MeshCatalog.Required)
            if (!files.Contains(key + ".bytes")) missing.Add(key + ".bytes");
        foreach (string file in files.Where(f => f.EndsWith(".bytes") && f != "Smichov/Ground.bytes").OrderBy(f => f))
        {
            int batches = 0, vertices = 0, triangles = 0;
            var parts = new HashSet<string>();
            int drivers = 0;
            bool headlamps = false, saloon = false;
            MeshPack.Read(File.ReadAllBytes(Path.Combine(art, file)), Parse, batch =>
            {
                CheckWinding(file, batch);
                var item = batch.Info;
                if (item.texture.Length != 0 && !files.Contains(item.texture + ".png") &&
                    !files.Contains(item.texture + ".jpg"))
                    missing.Add(item.texture + " (.png or .jpg)");
                if (item.part == "shadow")
                    Check(item.texture == "Car/Contact" && item.mode == "glass", "Invalid contact patch");
                if (file == "Car/Vltava.bytes")
                {
                    if (item.name == "Driver")
                    {
                        Check(item.part == "body" && item.mode == "solid" && item.hasColor,
                            "GT driver must be a separate opaque renderer on the suspended body");
                        drivers++;
                    }
                    headlamps |= item.part == "body" && item.name == "Headlamps";
                }
                if (file == "Transit/Tram.bytes" && item.name == "Saloon floor and ceiling")
                {
                    Check(!saloon && item.part == "coach" && item.mode == "solid" && item.hasUV &&
                        item.metallic == 0 && item.smoothness <= .35f, "Tram floor and ceiling need a single matte finish");
                    var floor = new HashSet<Vector2>();
                    bool roof = false;
                    for (int i = 0; i < item.nv; i++)
                    {
                        float y = batch.Positions[i * 3 + 1], up = batch.Normals[i * 3 + 1];
                        if (y < 1f && up > .9f) floor.Add(new Vector2(batch.UVs[i * 2], batch.UVs[i * 2 + 1]));
                        if (y > 2.6f && up < -.9f) roof = true;
                    }
                    Check(roof && floor.Count >= 4, "The saloon needs a ceiling and a textured walking surface");
                    saloon = true;
                }
                parts.Add(item.part);
                batches++;
                vertices += item.nv;
                triangles += item.ni / 3;
            });
            if (file == "Car/Vltava.bytes")
            {
                Check(parts.IsSupersetOf(new[] { "body", "brakes", "reverse", "signalL", "signalR",
                    "shadow", "wheelFL", "wheelFR",
                    "wheelRL", "wheelRR", "caliperFL", "caliperFR", "caliperRL", "caliperRR" }), "GT rig incomplete");
                Check(headlamps && drivers == 1, "GT body needs headlamps and one removable driver");
            }
            if (file == "Transit/Tram.bytes") Check(saloon, "Tram floor and ceiling inherited the enamel shell");
            Console.WriteLine($"PASS  decoded and checked winding in {file}  {batches} batches, {vertices} vertices, {triangles} triangles");
        }
        Check(missing.Count == 0, "Missing resources or case mismatch: " + string.Join(", ", missing));
        Console.WriteLine("PASS  required mesh packs and texture references");
    }

    static int Main()
    {
        try { Layout(); InvalidData(); Assets(); return 0; }
        catch (Exception error) { Console.Error.WriteLine("FAIL  " + error); return 1; }
    }
}
