using System;
using System.Diagnostics;
using System.Linq;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// Artwork and mesh checks that need no renderer.
internal static class GritChecks
{
    internal static void Run(StreetGrit grit, DistrictGround ground, Action<bool, string> check)
    {
        var watch = Stopwatch.StartNew();
        var groundArt = GritAtlas.PaintGround();
        var wallArt = GritAtlas.PaintWall();
        long paintMs = watch.ElapsedMilliseconds;
        check(groundArt.Length == GritAtlas.GroundSize * GritAtlas.GroundSize * 4, "Ground atlas has the wrong size");
        check(wallArt.Length == GritAtlas.WallWidth * GritAtlas.WallHeight * 4, "Wall atlas has the wrong size");

        // Every variant's rectangle must hold artwork: some opaque texels, and the cell must not be wholly opaque for soft kinds.
        foreach (GritKind kind in Enum.GetValues(typeof(GritKind)))
        {
            if (kind == GritKind.Bin || (kind >= GritKind.Can && kind <= GritKind.CardboardBox)) continue;
            bool wall = GritAtlas.OnWallAtlas(kind);
            var data = wall ? wallArt : groundArt;
            int w = wall ? GritAtlas.WallWidth : GritAtlas.GroundSize, h = wall ? GritAtlas.WallHeight : GritAtlas.GroundSize;
            for (int v = 0; v < StreetGrit.Variants(kind); v++)
            {
                GritAtlas.Rect(kind, v, out float u0, out float v0, out float u1, out float v1);
                int x0 = (int)(u0 * w), x1 = (int)(u1 * w), y0 = (int)(v0 * h), y1 = (int)(v1 * h);
                check(x0 >= 0 && x1 <= w && y0 >= 0 && y1 <= h, $"{kind} {v}: rectangle outside the atlas");
                long total = 0, solid = 0, sum = 0;
                for (int y = y0; y < y1; y++)
                    for (int x = x0; x < x1; x++)
                    {
                        int a = data[(y * w + x) * 4 + 3];
                        total++; sum += a; if (a > 200) solid++;
                    }
                check(sum > total * 6, $"{kind} {v}: artwork is empty ({sum / (float)total / 255:P1} coverage)");
                check(!(StreetGrit.IsDecal(kind) && kind != GritKind.Flyer && kind != GritKind.Gum && solid == total), $"{kind} {v}: soft decal is a solid square");
            }
        }
        // No two cells overlap.
        var seen = new System.Collections.Generic.HashSet<(int, int, bool)>();
        foreach (GritKind kind in Enum.GetValues(typeof(GritKind)))
        {
            if (!(kind <= GritKind.Flyer && kind != GritKind.Can || kind >= GritKind.Tag)) continue;
            if (kind > GritKind.Flyer && kind < GritKind.Tag) continue;
            for (int v = 0; v < StreetGrit.Variants(kind); v++)
            {
                GritAtlas.Rect(kind, v, out float u0, out float v0, out _, out _);
                check(seen.Add(((int)(u0 * 4096), (int)(v0 * 4096), GritAtlas.OnWallAtlas(kind))), $"{kind} {v}: atlas cell used twice");
            }
        }

        watch.Restart();
        var chunks = GritGeometry.Build(grit, ground);
        long meshMs = watch.ElapsedMilliseconds;
        var again = GritGeometry.Build(grit, ground);
        check(chunks.Length == again.Length && chunks.Zip(again, (p, q) => p.Positions.SequenceEqual(q.Positions)).All(b => b), "Geometry is not deterministic");
        int vertices = 0, triangles = 0, perSub0 = 0, perSub1 = 0, perSub2 = 0, perSub3 = 0;
        foreach (var m in chunks)
        {
            int n = m.Positions.Count;
            check(n > 0 && n == m.Normals.Count && n == m.UV.Count && n == m.Colors.Count, "Vertex streams disagree");
            vertices += n; triangles += m.Triangles;
            perSub0 += m.Indices[0].Count / 3; perSub1 += m.Indices[1].Count / 3; perSub2 += m.Indices[2].Count / 3; perSub3 += m.Indices[3].Count / 3;
            foreach (var list in m.Indices)
            {
                check(list.Count % 3 == 0 && list.All(i => i >= 0 && i < n), "Bad indices");
            }
            for (int i = 0; i < n; i++)
            {
                var p = m.Positions[i];
                check(!float.IsNaN(p.X + p.Y + p.Z) && Abs(m.Normals[i].Length() - 1) < 1e-3f, "Bad vertex");
                check(m.UV[i].X >= 0 && m.UV[i].X <= 1 && m.UV[i].Y >= 0 && m.UV[i].Y <= 1, "UV outside the atlas");
            }
            // Pieces belong to the cell their centre is in; none is more than a few metres wide.
            check(m.Max.X - m.Min.X < GritGeometry.ChunkSize + 6 && m.Max.Z - m.Min.Z < GritGeometry.ChunkSize + 6, "Chunk is larger than its cell");
            check(m.Min.X > m.CellX * GritGeometry.ChunkSize - 4 && m.Max.X < (m.CellX + 1) * GritGeometry.ChunkSize + 4 &&
                  m.Min.Z > m.CellZ * GritGeometry.ChunkSize - 4 && m.Max.Z < (m.CellZ + 1) * GritGeometry.ChunkSize + 4, "Chunk escapes its cell");
            check(n < 65000 * 2, "Chunk is too large");
            // Decals face up and follow the ground within a centimetre or two.
            var idx = m.Indices[GritGeometry.Decals];
            for (int t = 0; t < idx.Count; t += 3)
            {
                var a = m.Positions[idx[t]]; var b = m.Positions[idx[t + 1]]; var c = m.Positions[idx[t + 2]];
                check(Vector3.Cross(b - a, c - a).Y > 0, "Decal triangle faces down");
            }
            foreach (int i in idx.Distinct())
            {
                var p = m.Positions[i];
                float lift = p.Y - ground.Sample(p.X, p.Z).Height;
                check(lift > .004f && lift < .012f, $"Decal lift {lift * 1000:F1} mm");
            }
        }
        // Solid pieces cast shadows, so they must be present for litter and bins.
        check(perSub1 > 500 && perSub0 > 500 && perSub2 > 20 && perSub3 > 5, "Missing a submesh");
        Console.WriteLine($"Artwork {paintMs} ms (1024x1024 + 2048x1024). Geometry {meshMs} ms: {chunks.Length} cells, {vertices} vertices, {triangles} triangles " +
                          $"(decals {perSub0}, solids {perSub1}, wall hard {perSub2}, wall soft {perSub3}).");
    }
}
