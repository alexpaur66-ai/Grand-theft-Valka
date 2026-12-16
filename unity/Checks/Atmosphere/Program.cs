using System;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Runtime.CompilerServices;
using System.Text.Json;
using PragueDrive;

static class Program
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static void Check(bool ok, string message) { if (!ok) throw new Exception(message); }

    // Exercise the same call site before sampling. In a cold process the runtime
    // can promote the loop while Main is running. Keep the measured pass separate
    // from deserialization and the LINQ reference calculation.
    [MethodImpl(MethodImplOptions.NoInlining | MethodImplOptions.AggressiveOptimization)]
    static long SelectionBytes(LampField field, Vector3[] eyes)
    {
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 20000; i++) field.Select(eyes[i % eyes.Length]);
        return GC.GetAllocatedBytesForCurrentThread() - before;
    }

    static void Main()
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        var field = new LampField();
        foreach (var lamp in field.Select(Vector3.Zero)) Check(lamp.W == 0, "Light before fixtures loaded");
        var settings = new JsonSerializerOptions { IncludeFields = true };
        MeshPack.Read(File.ReadAllBytes(Data("Fixtures.bytes")),
            s => JsonSerializer.Deserialize<MeshPack.Manifest>(s, settings), field.Collect);
        Check(field.Lights.Count == 115, "Verify lamp geometry and unlit fixture colours");
        Check(File.ReadAllText(Data("PragueSurface.shader")).Contains($"_PragueLamps[{LampField.Slots}]"),
            "Light slot count differs from the shader");
        var eyes = File.ReadLines(Data("Route.csv")).Skip(1).Select(line =>
        {
            var f = line.Split(',');
            return new Vector3(float.Parse(f[1]), float.Parse(f[2]) + 2, float.Parse(f[3]));
        }).ToArray();
        Check(eyes.Length >= 180, "Expected full hill route");
        int lit = 0;
        foreach (Vector3 camera in eyes)
        {
            var found = field.Select(camera);
            var sorted = field.Lights.OrderBy(x => Vector3.DistanceSquared(camera, x)).ToArray();
            float radius2 = Math.Min(52 * 52, Vector3.DistanceSquared(camera, sorted[LampField.Slots]));
            for (int i = 0; i < found.Length; i++)
            {
                float t = Math.Clamp((radius2 - Vector3.DistanceSquared(camera, sorted[i])) / 650, 0, 1);
                var l = found[i];
                Check(Math.Abs(l.W - t*t*(3-2*t)) < .00001f, "Incorrect street-light falloff");
                if (t <= 0) continue;
                Check(new Vector3(l.X, l.Y, l.Z) == sorted[i], "Nearest light mismatch");
                lit++;
            }
        }
        Check(lit > eyes.Length, "No useful lamp coverage");
        foreach (var lamp in field.Select(new Vector3(4000, 90, 3000))) Check(lamp.W == 0, "Stale active light");
        SelectionBytes(field, eyes);
        long bytes = SelectionBytes(field, eyes);
        Check(bytes == 0, $"Allocated {bytes} bytes during 20,000 lamp selections");
        Console.WriteLine($"PASS  {field.Lights.Count} lamp centres, {eyes.Length} viewpoints, {lit} local lights, no allocations");
    }
}
