using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// Street name at a position and heading, from Resources/Names/Streets.txt.
    /// Project coordinates: metres, +X east, +Z north. Yaw in degrees, 0 = north, 90 = east.
    /// Street names © OpenStreetMap contributors, ODbL 1.0.
    /// </summary>
    public sealed class StreetNames
    {
        public readonly struct Match
        {
            /// <summary>Street name with diacritics, or null when unknown or unnamed.</summary>
            public readonly string Name;
            /// <summary>Distance to the chosen centreline in metres, or +infinity if nothing is in reach.</summary>
            public readonly float Distance;
            /// <summary>True for a named pedestrian street or square.</summary>
            public readonly bool Pedestrian;
            public bool Known => Name != null;
            public Match(string name, float distance, bool pedestrian)
            {
                Name = name; Distance = distance; Pedestrian = pedestrian;
            }
            public override string ToString() => Known ? $"{Name} ({Distance:0.0} m)" : "unknown";
        }

        public const string Format = "streetnames,1";
        /// <summary>Beyond this distance from any drivable centreline the name is unknown.</summary>
        public const float DefaultReach = 14f;
        /// <summary>Score penalty in metres for a centreline perpendicular to the heading.</summary>
        public const float TurnWeight = 6f;
        /// <summary>Score penalty in metres for a pedestrian street, so roads win when nearby.</summary>
        public const float PedestrianPenalty = 4f;
        /// <summary>Score penalty in metres for an unnamed road, such as a ramp or service road at a junction.</summary>
        public const float UnnamedPenalty = 1.5f;
        /// <summary>Score bonus in metres for the street currently shown, which damps flicker.</summary>
        public const float KeepBonus = 2f;
        const float Cell = 16f;

        readonly string[] names;          // index 0 is the unnamed road
        readonly int[] segName;
        readonly bool[] segWalk;
        readonly float[] ax, az, dx, dz, ux, uz, len2;
        readonly int[] cellStart, cellItems;
        readonly float minX, minZ;
        readonly int cols, rows;

        public float Reach { get; }
        public string Credit { get; }
        public IReadOnlyList<string> Names { get; }
        public int SegmentCount => segName.Length;

        public StreetNames(string table, float reach = DefaultReach)
        {
            if (table == null) throw new ArgumentNullException(nameof(table));
            if (!(reach > 0 && reach < 1000)) throw new ArgumentOutOfRangeException(nameof(reach));
            Reach = reach;
            var nameList = new List<string> { null };
            var segs = new List<(int name, bool walk, float ax, float az, float bx, float bz)>();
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
                        case "unit": unit = Number(rest); break;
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
                            int name = Integer(cells[0]), kind = Integer(cells[1]);
                            if (name < 0 || name >= nameList.Count || kind < 0 || kind > 1)
                                throw new InvalidDataException("Unknown street name or kind.");
                            if (kind == 1 && name == 0)
                                throw new InvalidDataException("Pedestrian streets must be named.");
                            long x = Integer(cells[2]), z = Integer(cells[3]);
                            for (int i = 4; i < cells.Length; i += 2)
                            {
                                long nx = x + Integer(cells[i]), nz = z + Integer(cells[i + 1]);
                                if (nx == x && nz == z) throw new InvalidDataException("Repeated street point.");
                                segs.Add((name, kind == 1, x * unit, z * unit, nx * unit, nz * unit));
                                x = nx; z = nz;
                            }
                            break;
                        default: throw new InvalidDataException($"Unknown street name row '{key}'.");
                    }
                }
            }
            if (credit == null || !credit.Contains("OpenStreetMap") || !credit.Contains("ODbL"))
                throw new InvalidDataException("Missing OpenStreetMap ODbL credit.");
            if (segs.Count == 0) throw new InvalidDataException("No street lines.");
            Credit = credit;
            names = nameList.ToArray();
            Names = Array.AsReadOnly(names);

            int n = segs.Count;
            segName = new int[n]; segWalk = new bool[n];
            ax = new float[n]; az = new float[n]; dx = new float[n]; dz = new float[n];
            ux = new float[n]; uz = new float[n]; len2 = new float[n];
            float x0 = float.MaxValue, z0 = float.MaxValue, x1 = float.MinValue, z1 = float.MinValue;
            for (int i = 0; i < n; i++)
            {
                var s = segs[i];
                segName[i] = s.name; segWalk[i] = s.walk;
                ax[i] = s.ax; az[i] = s.az; dx[i] = s.bx - s.ax; dz[i] = s.bz - s.az;
                len2[i] = dx[i] * dx[i] + dz[i] * dz[i];
                float l = Sqrt(len2[i]);
                ux[i] = dx[i] / l; uz[i] = dz[i] / l;
                x0 = Min(x0, Min(s.ax, s.bx)); x1 = Max(x1, Max(s.ax, s.bx));
                z0 = Min(z0, Min(s.az, s.bz)); z1 = Max(z1, Max(s.az, s.bz));
            }
            minX = x0 - reach; minZ = z0 - reach;
            cols = (int)Floor((x1 + reach - minX) / Cell) + 1;
            rows = (int)Floor((z1 + reach - minZ) / Cell) + 1;

            // Compressed cell lists. Each segment appears in every cell its reach can touch,
            // in ascending segment order, so the grid and brute force break ties identically.
            var counts = new int[cols * rows + 1];
            for (int pass = 0; pass < 2; pass++)
            {
                int[] fill = pass == 1 ? (int[])counts.Clone() : null;
                cellItems = pass == 1 ? new int[counts[cols * rows]] : null;
                for (int i = 0; i < n; i++)
                {
                    float sx0 = Min(ax[i], ax[i] + dx[i]) - reach, sx1 = Max(ax[i], ax[i] + dx[i]) + reach;
                    float sz0 = Min(az[i], az[i] + dz[i]) - reach, sz1 = Max(az[i], az[i] + dz[i]) + reach;
                    int c0 = (int)Floor((sx0 - minX) / Cell), c1 = (int)Floor((sx1 - minX) / Cell);
                    int r0 = (int)Floor((sz0 - minZ) / Cell), r1 = (int)Floor((sz1 - minZ) / Cell);
                    for (int r = r0; r <= r1; r++)
                        for (int c = c0; c <= c1; c++)
                        {
                            int cell = r * cols + c;
                            if (pass == 0) counts[cell + 1]++;
                            else cellItems[fill[cell]++] = i;
                        }
                }
                if (pass == 0)
                    for (int k = 0; k < cols * rows; k++) counts[k + 1] += counts[k];
            }
            cellStart = counts;
        }

        static float Number(string raw)
        {
            if (!float.TryParse(raw, NumberStyles.Float, CultureInfo.InvariantCulture, out float v) || !(Abs(v) < 1e4f))
                throw new InvalidDataException("Invalid street name number.");
            return v;
        }

        static int Integer(string raw)
        {
            if (!int.TryParse(raw, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out int v) || Math.Abs((long)v) > 1_000_000)
                throw new InvalidDataException("Invalid street coordinate.");
            return v;
        }

        /// <summary>
        /// Street at (x, z) for a car facing yaw degrees. Pass NaN yaw to ignore heading.
        /// Pass the street currently displayed as <paramref name="current"/> to keep it through small wobbles.
        /// Returns an unknown match off the street network or on an unnamed road. Does not allocate.
        /// </summary>
        public Match Find(float x, float z, float yaw, string current = null)
        {
            if (!IsFinite(x) || !IsFinite(z)) return Unknown;
            int c = (int)Floor((x - minX) / Cell), r = (int)Floor((z - minZ) / Cell);
            if (c < 0 || r < 0 || c >= cols || r >= rows) return Unknown;
            int cell = r * cols + c;
            return Best(x, z, yaw, current, cellItems, cellStart[cell], cellStart[cell + 1]);
        }

        /// <summary>Reference result over every segment. Same answer as Find, for checks.</summary>
        public Match FindExhaustive(float x, float z, float yaw, string current = null)
        {
            if (!IsFinite(x) || !IsFinite(z)) return Unknown;
            return Best(x, z, yaw, current, null, 0, segName.Length);
        }

        static readonly Match Unknown = new Match(null, float.PositiveInfinity, false);

        Match Best(float x, float z, float yaw, string current, int[] items, int from, int to)
        {
            bool heading = IsFinite(yaw);
            float hx = 0, hz = 0;
            if (heading)
            {
                float rad = yaw * (PI / 180);
                hx = Sin(rad); hz = Cos(rad);
            }
            int keep = -1;
            if (current != null)
                for (int k = 1; k < names.Length; k++)
                    if (string.Equals(names[k], current, StringComparison.Ordinal)) { keep = k; break; }

            float bestScore = float.PositiveInfinity, bestDistance = float.PositiveInfinity;
            int bestName = -1;
            bool bestWalk = false;
            float reach2 = Reach * Reach;
            for (int k = from; k < to; k++)
            {
                int i = items == null ? k : items[k];
                float px = x - ax[i], pz = z - az[i];
                float t = (px * dx[i] + pz * dz[i]) / len2[i];
                t = t < 0 ? 0 : t > 1 ? 1 : t;
                float ex = px - t * dx[i], ez = pz - t * dz[i];
                float d2 = ex * ex + ez * ez;
                if (d2 > reach2) continue;
                float d = Sqrt(d2);
                float score = d;
                if (heading) score += TurnWeight * Abs(hx * uz[i] - hz * ux[i]);
                if (segWalk[i]) score += PedestrianPenalty;
                if (segName[i] == 0) score += UnnamedPenalty;
                if (segName[i] == keep) score -= KeepBonus;
                if (score < bestScore)
                {
                    bestScore = score; bestDistance = d; bestName = segName[i]; bestWalk = segWalk[i];
                }
            }
            if (bestName <= 0) return Unknown;  // nothing in reach, or the closest road is unnamed
            return new Match(names[bestName], bestDistance, bestWalk);
        }

        static bool IsFinite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
    }
}
