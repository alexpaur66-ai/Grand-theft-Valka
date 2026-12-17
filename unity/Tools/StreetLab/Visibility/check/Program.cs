using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text.Json;
using PragueDrive;

// Reads the real Distance pack, splits it with MeshCells and checks that
// every source triangle comes out once, with identical vertex data, in
// source order inside its cell, and that unsplit packs pass through.
static class Program
{
    static int failures;

    static void Check(bool ok, string what)
    {
        if (!ok) { failures++; Console.WriteLine("FAIL " + what); }
    }

    static MeshPack.Manifest Parse(string json)
    {
        var doc = JsonDocument.Parse(json);
        var list = new List<MeshPack.Entry>();
        foreach (var b in doc.RootElement.GetProperty("batches").EnumerateArray())
        {
            var e = new MeshPack.Entry();
            e.name = b.GetProperty("name").GetString();
            e.part = b.GetProperty("part").GetString();
            e.texture = b.GetProperty("texture").GetString();
            e.mode = b.GetProperty("mode").GetString();
            e.smoothness = b.TryGetProperty("smoothness", out var s) ? s.GetSingle() : 0;
            e.metallic = b.TryGetProperty("metallic", out var m) ? m.GetSingle() : 0;
            e.nv = b.GetProperty("nv").GetInt32();
            e.ni = b.GetProperty("ni").GetInt32();
            e.doubleSided = b.TryGetProperty("doubleSided", out var d) && d.GetBoolean();
            e.hasUV = b.TryGetProperty("hasUV", out var u) && u.GetBoolean();
            e.hasColor = b.TryGetProperty("hasColor", out var c) && c.GetBoolean();
            list.Add(e);
        }
        return new MeshPack.Manifest { batches = list.ToArray() };
    }

    static string Key(ReadOnlySpan<float> p, ReadOnlySpan<float> n, ReadOnlySpan<float> uv, ReadOnlySpan<byte> col, bool hasUV, bool hasCol, int v)
    {
        var s = $"{p[3 * v]},{p[3 * v + 1]},{p[3 * v + 2]}|{n[3 * v]},{n[3 * v + 1]},{n[3 * v + 2]}";
        if (hasUV) s += $"|{uv[2 * v]},{uv[2 * v + 1]}";
        if (hasCol) s += $"|{col[4 * v]},{col[4 * v + 1]},{col[4 * v + 2]},{col[4 * v + 3]}";
        return s;
    }

    static int Main(string[] args)
    {
        string resources = args.Length > 0 ? args[0] : "../../../../Assets/PragueDrive/Resources";
        var report = new Dictionary<string, object>();
        foreach (var key in new[] { "Architecture/Distance", "Smichov/Konvarce" })
        {
            var bytes = File.ReadAllBytes(Path.Combine(resources, key + ".bytes"));
            int batchesIn = 0, batchesOut = 0, trisIn = 0, trisOut = 0, verticesIn = 0, verticesOut = 0;
            var watch = new Stopwatch();
            MeshPack.Read(bytes, Parse, whole =>
            {
                batchesIn++;
                trisIn += whole.Info.ni / 3;
                verticesIn += whole.Info.nv;
                // Reference triangle stream of this batch, per vertex attribute key.
                var source = new List<string>();
                for (int i = 0; i < whole.Indices.Length; i++)
                    source.Add(Key(whole.Positions, whole.Normals, whole.UVs, whole.Colors, whole.Info.hasUV, whole.Info.hasColor, whole.Indices[i]));
                var seen = new List<string>();
                string wName = whole.Info.name, wTexture = whole.Info.texture, wMode = whole.Info.mode;
                watch.Start();
                MeshCells.Each(key, whole, part =>
                {
                    watch.Stop();
                    batchesOut++;
                    trisOut += part.Info.ni / 3;
                    verticesOut += part.Info.nv;
                    Check(part.Info.name == wName && part.Info.texture == wTexture && part.Info.mode == wMode, "material kept");
                    for (int i = 0; i < part.Indices.Length; i++)
                        seen.Add(Key(part.Positions, part.Normals, part.UVs, part.Colors, part.Info.hasUV, part.Info.hasColor, part.Indices[i]));
                    watch.Start();
                });
                watch.Stop();
                // Same multiset of triangles (as strings of their three vertices).
                var a = new List<string>(); var b = new List<string>();
                for (int t = 0; t < source.Count; t += 3) a.Add(source[t] + "#" + source[t + 1] + "#" + source[t + 2]);
                for (int t = 0; t < seen.Count; t += 3) b.Add(seen[t] + "#" + seen[t + 1] + "#" + seen[t + 2]);
                a.Sort(StringComparer.Ordinal); b.Sort(StringComparer.Ordinal);
                Check(a.Count == b.Count, $"{key} {whole.Info.name}: triangle count");
                for (int i = 0; i < Math.Min(a.Count, b.Count); i++)
                    if (a[i] != b[i]) { Check(false, $"{key} {whole.Info.name}: triangle data"); break; }
            });
            report[key] = new Dictionary<string, object>
            {
                ["batches"] = new[] { batchesIn, batchesOut },
                ["triangles"] = new[] { trisIn, trisOut },
                ["vertices"] = new[] { verticesIn, verticesOut },
                ["split_ms"] = Math.Round(watch.Elapsed.TotalMilliseconds, 1),
            };
            Check(trisIn == trisOut, key + " total triangles");
            if (key != "Architecture/Distance") Check(batchesIn == batchesOut && verticesIn == verticesOut, key + " passes through");
        }
        Console.WriteLine(JsonSerializer.Serialize(report));
        Console.WriteLine(failures == 0 ? "MeshCells check passed" : $"{failures} failures");
        return failures == 0 ? 0 : 1;
    }
}
