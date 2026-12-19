using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;

namespace PragueDrive
{
    /// <summary>
    /// Street names to print on the minimap, from the same table as <see cref="StreetNames"/>
    /// (Resources/Names/Streets.txt). It reads the table itself so StreetNames stays as it is.
    /// For each street it picks the point on its centreline nearest a ring around the player, so the label sits on
    /// the street but clear of the player's arrow. Names and geometry © OpenStreetMap contributors, ODbL 1.0.
    /// No Unity types, so a console check compiles this file.
    /// </summary>
    public sealed class MinimapLabels
    {
        public struct Label
        {
            public string Name;
            public float X, Z;        // world position of the label point
            public float MapX, MapY;  // the same point on the map, metres from the player
            public float Distance;    // metres from the player
        }

        public const string Format = StreetNames.Format;
        /// <summary>Label points are looked for along the street every this many metres.</summary>
        public const float Step = 5f;
        /// <summary>The ring the label point aims for, as a share of the half extent.</summary>
        public const float RingShare = .55f;

        readonly string[] names;
        readonly int[] segName;
        readonly float[] ax, az, bx, bz;

        public string Credit { get; }
        public int SegmentCount => segName.Length;
        public int NameCount => names.Length - 1;

        public MinimapLabels(string table)
        {
            if (table == null) throw new ArgumentNullException(nameof(table));
            var nameList = new List<string> { null };
            var segs = new List<(int name, float ax, float az, float bx, float bz)>();
            float unit = 0;
            string credit = null;
            using (var reader = new StringReader(table))
            {
                if (reader.ReadLine()?.TrimStart('﻿') != Format)
                    throw new InvalidDataException("Unexpected street name table header.");
                string line;
                while ((line = reader.ReadLine()) != null)
                {
                    if (line.Length == 0) continue;
                    int comma = line.IndexOf(',');
                    if (comma < 0) throw new InvalidDataException("Malformed street name row.");
                    string key = line.Substring(0, comma), rest = line.Substring(comma + 1);
                    switch (key)
                    {
                        case "credit": credit = rest; break;
                        case "source": case "origin": break;
                        case "unit": unit = float.Parse(rest, CultureInfo.InvariantCulture); break;
                        case "name":
                            if (rest.Trim().Length == 0 || segs.Count != 0)
                                throw new InvalidDataException("Street names must precede lines and be non-empty.");
                            nameList.Add(rest);
                            break;
                        case "line":
                            if (!(unit > 0)) throw new InvalidDataException("Missing unit before lines.");
                            string[] cells = rest.Split(',');
                            if (cells.Length < 6 || cells.Length % 2 != 0)
                                throw new InvalidDataException("Street line needs a name, kind and at least two points.");
                            int name = int.Parse(cells[0], CultureInfo.InvariantCulture);
                            if (name < 0 || name >= nameList.Count)
                                throw new InvalidDataException("Unknown street name.");
                            long x = long.Parse(cells[2], CultureInfo.InvariantCulture);
                            long z = long.Parse(cells[3], CultureInfo.InvariantCulture);
                            for (int i = 4; i < cells.Length; i += 2)
                            {
                                long nx = x + long.Parse(cells[i], CultureInfo.InvariantCulture);
                                long nz = z + long.Parse(cells[i + 1], CultureInfo.InvariantCulture);
                                if (name != 0) segs.Add((name, x * unit, z * unit, nx * unit, nz * unit));
                                x = nx; z = nz;
                            }
                            break;
                        default: throw new InvalidDataException($"Unknown street name row '{key}'.");
                    }
                }
            }
            if (credit == null || !credit.Contains("OpenStreetMap") || !credit.Contains("ODbL"))
                throw new InvalidDataException("Missing OpenStreetMap ODbL credit.");
            if (segs.Count == 0) throw new InvalidDataException("No named street lines.");
            Credit = credit;
            names = nameList.ToArray();
            int n = segs.Count;
            segName = new int[n]; ax = new float[n]; az = new float[n]; bx = new float[n]; bz = new float[n];
            for (int i = 0; i < n; i++)
            {
                segName[i] = segs[i].name;
                ax[i] = segs[i].ax; az[i] = segs[i].az; bx[i] = segs[i].bx; bz[i] = segs[i].bz;
            }
            best = new float[names.Length];
            bestX = new float[names.Length];
            bestZ = new float[names.Length];
            seen = new bool[names.Length];
        }

        // Scratch, one slot per name. The view calls Collect from one thread.
        readonly float[] best, bestX, bestZ;
        readonly bool[] seen;

        /// <summary>
        /// Fills <paramref name="result"/> (cleared first) with up to <paramref name="max"/> streets that have a
        /// label point inside the square of half extent <paramref name="half"/> around the centre, nearest first.
        /// </summary>
        public int Collect(float centreX, float centreZ, float viewYaw, float half, int max, List<Label> result)
        {
            if (result == null) throw new ArgumentNullException(nameof(result));
            result.Clear();
            if (!(half > 0) || max <= 0) return 0;
            float ring = half * RingShare, inner = half * .92f;
            Array.Clear(seen, 0, seen.Length);
            // A segment further than this from the centre cannot reach the square.
            float reach = half * 1.42f + Step;
            for (int s = 0; s < segName.Length; s++)
            {
                float dx = bx[s] - ax[s], dz = bz[s] - az[s];
                float len2 = dx * dx + dz * dz;
                float t0 = len2 > 0 ? Clamp01(((centreX - ax[s]) * dx + (centreZ - az[s]) * dz) / len2) : 0;
                float nx = ax[s] + dx * t0 - centreX, nz = az[s] + dz * t0 - centreZ;
                if (nx * nx + nz * nz > reach * reach) continue;
                float len = MathF.Sqrt(len2);
                int steps = Math.Max(1, (int)MathF.Ceiling(len / Step));
                int id = segName[s];
                for (int k = 0; k <= steps; k++)
                {
                    float t = (float)k / steps;
                    float wx = ax[s] + dx * t, wz = az[s] + dz * t;
                    MinimapMath.WorldToMap(wx, wz, centreX, centreZ, viewYaw, out float mx, out float my);
                    if (MathF.Abs(mx) > inner || MathF.Abs(my) > inner) continue;
                    float score = MathF.Abs(MathF.Sqrt(mx * mx + my * my) - ring);
                    if (!seen[id] || score < best[id]) { seen[id] = true; best[id] = score; bestX[id] = wx; bestZ[id] = wz; }
                }
            }
            for (int id = 1; id < names.Length; id++)
            {
                if (!seen[id]) continue;
                MinimapMath.WorldToMap(bestX[id], bestZ[id], centreX, centreZ, viewYaw, out float mx, out float my);
                result.Add(new Label
                {
                    Name = names[id], X = bestX[id], Z = bestZ[id], MapX = mx, MapY = my,
                    Distance = MathF.Sqrt(mx * mx + my * my)
                });
            }
            result.Sort((a, b) => a.Distance.CompareTo(b.Distance));
            if (result.Count > max) result.RemoveRange(max, result.Count - max);
            return result.Count;
        }

        static float Clamp01(float v) => v < 0 ? 0 : v > 1 ? 1 : v;
    }
}
