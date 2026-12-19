using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// Placement checks for the street grit layer against the real baked ground.
internal static class Program
{
    static void Check(bool ok, string message)
    {
        if (!ok) throw new InvalidDataException(message);
    }

    static bool PaveOk(DistrictGround g, float x, float z, out float h)
    {
        h = 0;
        if (!g.Contains(x, z)) return false;
        var s = g.Sample(x, z);
        h = s.Height;
        return s.Kind == DriveSurfaceKind.Sidewalk || s.Kind == DriveSurfaceKind.Cobble || s.Kind == DriveSurfaceKind.Gravel;
    }

    static bool Same(GritPiece[] a, GritPiece[] b)
    {
        if (a.Length != b.Length) return false;
        for (int i = 0; i < a.Length; i++)
            if (a[i].Kind != b[i].Kind || a[i].Variant != b[i].Variant || a[i].Position != b[i].Position ||
                a[i].Yaw != b[i].Yaw || a[i].Size != b[i].Size || a[i].Normal != b[i].Normal || a[i].Base != b[i].Base) return false;
        return true;
    }

    static int Main()
    {
        var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var watch = Stopwatch.StartNew();
        var a = new StreetGrit(ground);
        long placeMs = watch.ElapsedMilliseconds;
        var b = new StreetGrit(ground);
        Check(Same(a.Ground, b.Ground) && Same(a.Bins, b.Bins) && Same(a.Walls, b.Walls), "Placement is not deterministic");

        // Intensity profile.
        Check(StreetGrit.Intensity(-30, -8) == 1 && StreetGrit.Intensity(-30 + 110, -8) == 1, "Intensity is not 1 inside 110 m");
        Check(StreetGrit.Intensity(-30 + 240, -8) == 0 && StreetGrit.Intensity(-30, -8 - 300) == 0, "Intensity is not 0 beyond 240 m");
        float last = 1;
        for (float d = 110; d <= 240; d += 5)
        {
            float v = StreetGrit.Intensity(-30 + d, -8);
            Check(v <= last + 1e-6f && v >= 0, "Intensity does not fade monotonically");
            last = v;
        }

        Check(a.GroundCount <= StreetGrit.MaxGround && a.BinCount <= StreetGrit.MaxBins && a.WallCount <= StreetGrit.MaxWall, "Over budget");
        Check(a.GroundCount > 300 && a.BinCount >= 8 && a.WallCount >= 20, $"Too sparse: {a.GroundCount} ground, {a.BinCount} bins, {a.WallCount} wall");

        var obstacles = ground.Obstacles;
        bool Blocked(float cx, float cz, float hw, float hl, float yaw)
        {
            var box = new DriveObstacle(cx, cz, hw, hl, yaw * (180f / PI));
            foreach (var o in obstacles)
                if (Abs(o.X - cx) < 300 && Abs(o.Z - cz) < 300 && DriveObstacle.Overlap(box, o, 0f)) return true;
            return false;
        }

        float maxR = 0;
        int mattress = 0, heaped = 0, decals = 0, soft = 0;
        foreach (var p in a.Ground.Concat(a.Bins))
        {
            Check((int)p.Kind < 16 && p.Variant < StreetGrit.Variants(p.Kind), "Bad ground kind or variant");
            maxR = Max(maxR, Sqrt((p.Position.X + 30) * (p.Position.X + 30) + (p.Position.Z + 8) * (p.Position.Z + 8)));
            Check(StreetGrit.Intensity(p.Position.X, p.Position.Z) > 0, "Piece placed where Intensity is 0");
            bool bag = p.Kind == GritKind.Bag && p.Position.Y > p.Base + .2f;   // heaped on a bin lid
            if (bag) { heaped++; continue; }
            float w = p.Size.X, l = p.Size.Y;
            if (p.Kind == GritKind.Bin) w = l = p.Size.X * 2;
            float sn = Sin(p.Yaw), cs = Cos(p.Yaw);
            for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++)
            {
                float u = (i - 1) * .5f * w, v = (j - 1) * .5f * l;
                float x = p.Position.X + u * cs + v * sn, z = p.Position.Z - u * sn + v * cs;
                Check(PaveOk(ground, x, z, out _), $"{p.Kind} at ({p.Position.X:F1},{p.Position.Z:F1}) has a corner off the pavement");
                var k = ground.Sample(x, z).Kind;
                Check(k != DriveSurfaceKind.Asphalt, "Piece on asphalt");
            }
            PaveOk(ground, p.Position.X, p.Position.Z, out float h);
            Check(Abs(h - p.Position.Y) < 1e-3f && Abs(h - p.Base) < 1e-3f, "Position is not at ground height");
            Check(!Blocked(p.Position.X, p.Position.Z, w * .5f, l * .5f, p.Yaw), $"{p.Kind} at ({p.Position.X:F1},{p.Position.Z:F1}) overlaps an obstacle box");
            if (p.Kind == GritKind.Mattress) mattress++;
            if (StreetGrit.IsDecal(p.Kind)) decals++;
        }
        Check(maxR <= StreetGrit.FadeRadius, "Piece beyond the fade radius");

        foreach (var p in a.Walls)
        {
            Check(StreetGrit.IsWall(p.Kind) && p.Variant < StreetGrit.Variants(p.Kind), "Bad wall kind or variant");
            if (StreetGrit.IsSoftWall(p.Kind)) soft++;
            Check(Abs(p.Normal.Length() - 1) < 1e-4f && p.Normal.Y == 0, "Wall normal is not horizontal and unit");
            Check(StreetGrit.Intensity(p.Position.X, p.Position.Z) > 0, "Wall piece placed where Intensity is 0");
            float bottom = p.Position.Y - p.Size.Y * .5f - p.Base, top = bottom + p.Size.Y;
            Check(bottom >= .2f - 1e-3f && top <= 3f, $"{p.Kind} spans {bottom:F2}..{top:F2} m");
            Check(Abs(p.Size.X - p.Size.Y * StreetGrit.Aspect(p.Kind, p.Variant)) < 1e-3f, "Wall piece aspect does not match its artwork");
            float fx = p.Position.X + p.Normal.X * .6f, fz = p.Position.Z + p.Normal.Z * .6f;
            Check(PaveOk(ground, fx, fz, out _) && ground.Sample(fx, fz).Kind != DriveSurfaceKind.Asphalt, "Wall piece front is not on pavement");
            // The quad must sit 2-3.5 cm off a wall face: the wall box is just behind it.
            bool onFace = false;
            foreach (var o in obstacles)
            {
                if (!(o.HalfWidth < .3f && o.HalfLength > 1.5f)) continue;
                float dx = p.Position.X - o.X, dz = p.Position.Z - o.Z;
                float u = dx * o.C - dz * o.S, v = dx * o.S + dz * o.C;
                if (Abs(Abs(u) - o.HalfWidth - .02f) < .015f && Abs(v) + p.Size.X * .5f <= o.HalfLength + 1e-3f &&
                    Abs(Sign(u) * o.C - p.Normal.X) < 1e-3f && Abs(-Sign(u) * o.S - p.Normal.Z) < 1e-3f) { onFace = true; break; }
            }
            Check(onFace, $"{p.Kind} at ({p.Position.X:F1},{p.Position.Z:F1}) is not on a wall face");
        }

        Check(a.Ground.Count(p => p.Kind == GritKind.Mattress) == mattress, "count");
        var kinds = a.Ground.Concat(a.Bins).Concat(a.Walls).GroupBy(p => p.Kind).OrderBy(g => g.Key).Select(g => $"{g.Key} {g.Count()}");
        Console.WriteLine($"Placement {placeMs} ms. {string.Join(", ", kinds)}");
        Console.WriteLine($"Furthest piece {maxR:F0} m from Andel.");

        // Artwork and geometry (GritAtlas, GritGeometry).
        GritChecks.Run(a, ground, Check);

        Console.WriteLine($"PASS grit: {a.GroundCount} ground pieces ({decals} decals, {heaped} heaped bags), {a.BinCount} bins, {a.WallCount} wall pieces ({soft} soft).");
        return 0;
    }
}
