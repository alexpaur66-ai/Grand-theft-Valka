using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

namespace PragueDrive
{
    // Splits wide pack batches into plan-view grid cells at load so Unity's
    // per-renderer frustum culling can skip the parts behind the camera.
    // Triangles go to the cell of their centroid; vertices shared between
    // cells are copied. Triangle order inside a cell is kept. Source:
    // Tools/StreetLab/Visibility (cluster.py is the reference model).
    internal static class MeshCells
    {
        public const float Cell = 256f, Limit = 160f;

        static readonly HashSet<string> Packs = new HashSet<string> { "Architecture/Distance" };

        public static void Each(string key, MeshPack.Geometry whole, MeshPack.Consumer consume)
        {
            var info = whole.Info;
            if (!Packs.Contains(key) || info.part == "shadow" || !Wide(whole.Positions))
            {
                consume(whole);
                return;
            }
            var tris = whole.Indices;
            int count = tris.Length / 3;
            var cellOf = new long[count];
            var order = new int[count];
            for (int t = 0; t < count; t++)
            {
                float x = 0, z = 0;
                for (int k = 0; k < 3; k++)
                {
                    int v = tris[3 * t + k];
                    x += whole.Positions[3 * v];
                    z += whole.Positions[3 * v + 2];
                }
                long cx = (long)MathF.Floor(x / 3 / Cell), cz = (long)MathF.Floor(z / 3 / Cell);
                cellOf[t] = (cx << 32) ^ (cz & 0xffffffffL);
                order[t] = t;
            }
            // Stable by cell, so each cell keeps the source triangle order.
            Array.Sort(order, (a, b) => cellOf[a] != cellOf[b] ? cellOf[a].CompareTo(cellOf[b]) : a.CompareTo(b));

            int n = info.nv;
            var remap = new int[n];
            var used = new List<int>();
            int start = 0;
            while (start < count)
            {
                int end = start;
                while (end < count && cellOf[order[end]] == cellOf[order[start]]) end++;
                Array.Fill(remap, -1);
                used.Clear();
                var local = new int[3 * (end - start)];
                for (int i = start; i < end; i++)
                    for (int k = 0; k < 3; k++)
                    {
                        int v = tris[3 * order[i] + k];
                        if (remap[v] < 0)
                        {
                            remap[v] = used.Count;
                            used.Add(v);
                        }
                        local[3 * (i - start) + k] = remap[v];
                    }
                var part = new MeshPack.Entry
                {
                    name = info.name, part = info.part, texture = info.texture, mode = info.mode,
                    smoothness = info.smoothness, metallic = info.metallic, doubleSided = info.doubleSided,
                    hasUV = info.hasUV, hasColor = info.hasColor, nv = used.Count, ni = local.Length
                };
                consume(new MeshPack.Geometry(part, Gather(whole, used, local)));
                start = end;
            }
        }

        static bool Wide(ReadOnlySpan<float> p)
        {
            float x0 = float.MaxValue, x1 = float.MinValue, z0 = float.MaxValue, z1 = float.MinValue;
            for (int i = 0; i < p.Length; i += 3)
            {
                x0 = MathF.Min(x0, p[i]); x1 = MathF.Max(x1, p[i]);
                z0 = MathF.Min(z0, p[i + 2]); z1 = MathF.Max(z1, p[i + 2]);
            }
            return MathF.Max(x1 - x0, z1 - z0) > Limit;
        }

        // Same planar layout as a PD01 batch: positions, normals, UVs, colours, indices.
        static byte[] Gather(MeshPack.Geometry g, List<int> used, int[] local)
        {
            var info = g.Info;
            int m = used.Count;
            int uv = info.hasUV ? 8 * m : 0, colour = info.hasColor ? 4 * m : 0;
            var bytes = new byte[24 * m + uv + colour + 4 * local.Length];
            var floats = MemoryMarshal.Cast<byte, float>(bytes.AsSpan(0, 24 * m + uv));
            for (int i = 0; i < m; i++)
            {
                int v = used[i];
                for (int k = 0; k < 3; k++)
                {
                    floats[3 * i + k] = g.Positions[3 * v + k];
                    floats[3 * m + 3 * i + k] = g.Normals[3 * v + k];
                }
                if (info.hasUV)
                {
                    floats[6 * m + 2 * i] = g.UVs[2 * v];
                    floats[6 * m + 2 * i + 1] = g.UVs[2 * v + 1];
                }
                if (info.hasColor) g.Colors.Slice(4 * v, 4).CopyTo(bytes.AsSpan(24 * m + uv + 4 * i, 4));
            }
            MemoryMarshal.AsBytes(local.AsSpan()).CopyTo(bytes.AsSpan(24 * m + uv + colour));
            return bytes;
        }
    }
}
