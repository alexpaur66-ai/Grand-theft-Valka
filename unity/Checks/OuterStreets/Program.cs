using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text.Json;
using PragueDrive;

// dotnet run -c Release --project unity/Checks/OuterStreets
static class Program
{
    // surfaces.OUTER: the playable rectangle covered by the Ground tiles.
    const float West = -432, South = -2160, East = 336, North = 192;
    const double Reach = 780, Slack = 15;      // camera far plane from the route, plus tree crowns
    const int TriangleBudget = 260_000, BatchVertices = 65_535;
    static readonly HashSet<string> Textures = new HashSet<string>
        { "Smichov/Asphalt", "Smichov/Mosaic", "Smichov/Footway", "Smichov/LeafBark", "Smichov/LeafCanopy" };
    static int failures;

    static void Check(bool ok, string what)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + what);
        if (!ok) failures++;
    }

    static int Main()
    {
        string here = AppContext.BaseDirectory;
        var route = File.ReadLines(Path.Combine(here, "Route.csv")).Skip(1)
            .Select(line => line.Split(','))
            .Select(f => (x: double.Parse(f[1], CultureInfo.InvariantCulture), z: double.Parse(f[3], CultureInfo.InvariantCulture)))
            .ToArray();
        var options = new JsonSerializerOptions { IncludeFields = true };
        int batches = 0, triangles = 0, inside = 0, far = 0, oversize = 0;
        var textures = new HashSet<string>();
        var modes = new HashSet<string>();
        float minX = float.MaxValue, maxX = float.MinValue, minZ = float.MaxValue, maxZ = float.MinValue;
        MeshPack.Read(File.ReadAllBytes(Path.Combine(here, "Outer.bytes")),
            json => JsonSerializer.Deserialize<MeshPack.Manifest>(json, options),
            geometry =>
            {
                batches++;
                triangles += geometry.Indices.Length / 3;
                textures.Add(geometry.Info.texture);
                modes.Add(geometry.Info.mode + (geometry.Info.doubleSided ? " two-sided" : ""));
                if (geometry.Info.nv > BatchVertices) oversize++;
                var p = geometry.Positions;
                for (int i = 0; i < p.Length; i += 3)
                {
                    float x = p[i], z = p[i + 2];
                    minX = Math.Min(minX, x); maxX = Math.Max(maxX, x);
                    minZ = Math.Min(minZ, z); maxZ = Math.Max(maxZ, z);
                    if (x > West + .005f && x < East - .005f && z > South + .005f && z < North - .005f) inside++;
                    if (i % 30 == 0 && Distance(route, x, z) > Reach + Slack) far++;
                }
            });
        Console.WriteLine($"Outer.bytes: {batches} batches, {triangles:N0} triangles, X {minX:F0} to {maxX:F0}, Z {minZ:F0} to {maxZ:F0}");
        Check(inside == 0, $"no vertex inside the playable rectangle, so no overlap with the Ground tiles ({inside} found)");
        Check(far == 0, $"every sampled vertex within {Reach} m (+{Slack} m) of the route ({far} found)");
        Check(triangles <= TriangleBudget, $"triangles {triangles:N0} within the budget of {TriangleBudget:N0}");
        Check(oversize == 0, "every batch fits 16-bit indices");
        Check(textures.SetEquals(Textures), "textures are the shared street and leaf maps: " + string.Join(", ", textures.OrderBy(t => t)));
        Check(modes.SetEquals(new[] { "solid", "cutout two-sided" }), "modes: " + string.Join(", ", modes.OrderBy(m => m)));

        // The loader: compiled from the real PragueGame.Outer.cs against UnityStub.cs.
        var start = typeof(PragueGame).GetMethod("StartOuterStreets", BindingFlags.NonPublic | BindingFlags.Static);
        var loaderType = typeof(PragueGame).GetNestedType("OuterStreetsLoader", BindingFlags.NonPublic);
        var update = loaderType.GetMethod("Update", BindingFlags.NonPublic | BindingFlags.Instance);
        object Loader() => typeof(UnityEngine.Object).GetMethod("FindFirstObjectByType").MakeGenericMethod(loaderType).Invoke(null, null);

        var game = new UnityEngine.GameObject("Prague Drive").AddComponent<PragueGame>();
        game.art = new MeshLibrary();
        start.Invoke(null, null);
        var loader = Loader();
        Check(loader != null, "loader starts itself after the scene loads");
        for (int step = 0; step <= PragueGame.OuterStreets.AfterStep; step++)
        {
            game.Progress = step;
            if (Loader() != null) update.Invoke(loader, null);
            bool expected = step >= PragueGame.OuterStreets.AfterStep;
            if ((game.art.Loaded.Count == 1) != expected)
                Check(false, $"pack loads only after the far band (step {step})");
        }
        Check(game.art.Loaded.SequenceEqual(new[] { "Architecture/Outer" }), "pack loads once, after loading step 5 (Distance and FarBand)");
        Check(Loader() == null, "loader removes itself after loading");

        PragueGame.Scripted = true;
        start.Invoke(null, null);
        Check(Loader() == null, "skipped in Smoke and batch runs");
        PragueGame.Scripted = false;

        PragueGame.OuterStreets.Enabled = false;
        start.Invoke(null, null);
        Check(Loader() == null, "off-switch PragueGame.OuterStreets.Enabled = false keeps it out");
        PragueGame.OuterStreets.Enabled = true;

        game.art = new MeshLibrary { Fail = true };
        game.Progress = 0;
        start.Invoke(null, null);
        loader = Loader();
        game.Progress = PragueGame.OuterStreets.AfterStep;
        update.Invoke(loader, null);
        Check(Loader() == null && UnityEngine.Debug.Warnings.Count == 1, "a missing pack logs one warning and the game carries on");

        Console.WriteLine(failures == 0 ? "OuterStreets check passed" : $"OuterStreets check FAILED ({failures})");
        return failures == 0 ? 0 : 1;
    }

    static double Distance((double x, double z)[] line, double x, double z)
    {
        double best = double.MaxValue;
        for (int i = 1; i < line.Length; i++)
        {
            var (ax, az) = line[i - 1];
            var (bx, bz) = line[i];
            double dx = bx - ax, dz = bz - az, len = dx * dx + dz * dz;
            double t = len > 0 ? Math.Clamp(((x - ax) * dx + (z - az) * dz) / len, 0, 1) : 0;
            double ex = ax + t * dx - x, ez = az + t * dz - z;
            best = Math.Min(best, ex * ex + ez * ez);
        }
        return Math.Sqrt(best);
    }
}
