using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>Street names, views and recovery positions. The GT never steers by this line.</summary>
    public sealed class FreeDriveMap
    {
        public readonly struct Place
        {
            public readonly float Station, X, Z, Yaw, Gap;
            public readonly string Name;
            public Place(float station, float x, float z, float yaw, string name, float gap = 0)
            {
                Station = station; X = x; Z = z; Yaw = yaw; Name = name; Gap = gap;
            }
        }

        // World extent of the generated atlas in metres. The car can go well
        // beyond the highlighted streets. Recover before running out of terrain.
        public const float West = -432, East = 336, North = 192, South = -2160;
        internal const float DrivingRecoveryInset = 10;
        public static float EdgeDistance(float x, float z) => Min(Min(x - West, East - x), Min(z - South, North - z));

        // WalkModel stops on foot before the boundary. Recover only if the
        // player is past it or the position is invalid.
        internal static bool NeedsRecovery(float x, float z, bool onFoot) =>
            !(EdgeDistance(x, z) >= (onFoot ? 0 : DrivingRecoveryInset));

        readonly Place[] points;
        public float Length => points[points.Length - 1].Station;
        public IReadOnlyList<Place> Starts { get; }

        static float Number(string raw)
        {
            if (!float.TryParse(raw, NumberStyles.Float, CultureInfo.InvariantCulture, out float value) ||
                !(Abs(value) < 10000)) throw new InvalidDataException("Invalid route distance or coordinate.");
            return value;
        }

        public FreeDriveMap(string table)
        {
            using var reader = new StringReader(table);
            if (reader.ReadLine()?.TrimStart('\ufeff') != "s,x,y,z,street")
                throw new InvalidDataException("Unexpected street table header.");
            string line;
            var rows = new List<Place>();
            while ((line = reader.ReadLine()) != null)
            {
                if (line.Length == 0) continue;
                string[] cells = line.Split(',');
                if (cells.Length != 5 || string.IsNullOrWhiteSpace(cells[4]))
                    throw new InvalidDataException("Missing street or coordinate.");
                float s = Number(cells[0]), x = Number(cells[1]), z = Number(cells[3]);
                Number(cells[2]);
                if (EdgeDistance(x, z) < DrivingRecoveryInset)
                    throw new InvalidDataException("Street outside the playable district.");
                if (rows.Count == 0)
                {
                    if (s != 0) throw new InvalidDataException("Expected zero at Anděl.");
                }
                else
                {
                    var prev = rows[rows.Count - 1];
                    float dx = x - prev.X, dz = z - prev.Z, length = Sqrt(dx * dx + dz * dz);
                    if (length < .01f || s <= prev.Station || Abs(length - s + prev.Station) > .05f)
                        throw new InvalidDataException("Broken connection in street table.");
                }
                rows.Add(new Place(s, x, z, 0, cells[4]));
            }
            if (rows.Count < 2 || rows[rows.Count - 1].Station < 3180)
                throw new InvalidDataException("The street ends before K Závěrce.");
            points = rows.ToArray();
            Starts = Array.AsReadOnly(new[]
            {
                At(40), RightLane(361), RightLane(1434), At(2148), At(2506), At(Length - 17, true)
            });
        }

        // Place the parked car in the right lane on the two wide avenues.
        // Narrow residential streets and the pedestrian plaza have no divider.
        Place RightLane(float station)
        {
            Place p = At(station);
            float yaw = p.Yaw * (PI / 180);
            return new Place(p.Station, p.X + 1.62f * Cos(yaw), p.Z - 1.62f * Sin(yaw), p.Yaw, p.Name);
        }

        // The metadata of each point belongs to its outgoing segment.
        Place Interpolate(float station)
        {
            float s = Min(Length, Max(0, station));
            int a = 0, b = points.Length - 1;
            while (b > a + 1)
            {
                int mid = (a + b) / 2;
                if (points[mid].Station <= s) a = mid;
                else b = mid;
            }
            var p = points[a];
            var q = points[b];
            float t = (s - p.Station) / (q.Station - p.Station);
            return new Place(s, p.X + t * (q.X - p.X), p.Z + t * (q.Z - p.Z), 0, p.Name);
        }

        public Place At(float station, bool reverse = false)
        {
            Place p = Interpolate(station), a = Interpolate(p.Station - 3.5f), b = Interpolate(p.Station + 3.5f);
            float yaw = Atan2(b.X - a.X, b.Z - a.Z) * (180 / PI);
            return new Place(p.Station, p.X, p.Z, reverse ? yaw + 180 : yaw, p.Name);
        }

        public Place Closest(float x, float z)
        {
            float best = float.MaxValue, station = 0;
            for (int i = 0; i + 1 < points.Length; i++)
            {
                var a = points[i];
                var b = points[i + 1];
                float dx = b.X - a.X, dz = b.Z - a.Z;
                float t = ((x - a.X) * dx + (z - a.Z) * dz) / (dx * dx + dz * dz);
                t = Min(1, Max(0, t));
                float rx = x - (a.X + dx * t), rz = z - (a.Z + dz * t);
                float dist = rx * rx + rz * rz;
                if (dist >= best) continue;
                best = dist;
                station = a.Station + (b.Station - a.Station) * t;
            }
            var p = At(station);
            return new Place(p.Station, p.X, p.Z, p.Yaw, p.Name, Sqrt(best));
        }

        public Place Recover(float x, float z, float yaw)
        {
            if (!float.IsFinite(x) || !float.IsFinite(z)) return Starts[0];
            Place p = Closest(x, z);
            bool downhill = Cos((yaw - p.Yaw) * (PI / 180)) < 0;
            if (p.Station < 6) downhill = false;
            if (p.Station > Length - 6) downhill = true;
            return At(Min(Length - 4, Max(4, p.Station)), downhill);
        }
    }
}
