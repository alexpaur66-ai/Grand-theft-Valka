using System;
using System.Collections.Generic;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// Offline map lines for the GT. Only the highlighted drive, two tested detours
    /// and five spurs are connected. Crossings and proximity never create junctions.
    /// Coordinates are game metres, east X and north Z. Static scenery only.
    /// This is a map overlay for free play, with no traffic rules or vehicle control.
    /// </summary>
    public sealed class Wayfinding
    {
        readonly DistrictGround ground;
        readonly SightLine walls;
        readonly Road[] roads;
        const float Plaza = 87.144f, Avenue = 455, Ostrovskeho = 565.637f,
                    Konvarce = 2427.234f, Spur = 2474.636f, Hill = 2644.123f;

        // Both ends of the curved link are forks. In the opposite direction
        // the driver is merging onto the through road, with no choice to make.
        static readonly Vector2 OstrovskehoFork = new(126.13f, -304.43f);
        static readonly Vector2 NadrazniFork = new(148.41f, -319.75f);

        internal static bool EntersTerminalLink(Vector2 at, Vector2 next) =>
            at == OstrovskehoFork && next.X > at.X || at == NadrazniFork && next.X < at.X;

        // A road is an ordered polyline. Branches have one or two explicit exits
        // onto the gold line, expressed in the latter's station coordinates.
        sealed class Road
        {
            public readonly List<(Vector2 point, float s)> Line = new();
            readonly float first, last;
            public int Choices => last > first ? 2 : 1;

            public Road(FreeDriveMap map)
            {
                // Keep each junction and bend, omit collinear samples on long straights.
                Line.Add((At(map, 0), 0));
                foreach (float end in new[] { Plaza, Avenue, Ostrovskeho, Konvarce, Spur, Hill, map.Length })
                {
                    int start = Line.Count - 1;
                    for (float s = Line[start].s + 2; ; s += 2)
                    {
                        // Include the junction itself in the collinearity test so
                        // a short, redundant edge never masks the turn ahead.
                        if (s >= end - 1) s = end;
                        Vector2 point = At(map, s);
                        if (Line.Count > start + 1)
                        {
                            var a = Line[^2];
                            var b = Line[^1];
                            Vector2 predicted = a.point + (point - a.point) * ((b.s - a.s) / (s - a.s));
                            if (Vector2.DistanceSquared(b.point, predicted) < 1e-6f)
                                Line.RemoveAt(Line.Count - 1);
                        }
                        Line.Add((point, s));
                        if (s == end) break;
                    }
                }
            }

            public Road(float first, float last, params Vector2[] points)
            {
                this.first = first;
                this.last = last;
                float s = 0;
                for (int i = 0; i < points.Length; i++)
                {
                    if (i > 0) s += Vector2.Distance(points[i - 1], points[i]);
                    Line.Add((points[i], s));
                }
            }

            public (float local, float gold, Vector2 point) Exit(int i, float s)
            {
                if (first == 0) return (s, s, default); // already on gold
                return i == 0 ? (0, first, Line[0].point) : (Line[^1].s, last, Line[^1].point);
            }

            public void Between(float from, float to, List<(float X, float Z)> output)
            {
                if (from == to) return;
                bool forward = from < to;
                for (int i = 0; i < Line.Count; i++)
                {
                    var (p, s) = Line[forward ? i : Line.Count - 1 - i];
                    if (s > Min(from, to) && s < Max(from, to)) output.Add((p.X, p.Y));
                }
            }
        }

        static Vector2 At(FreeDriveMap map, float s)
        {
            var p = map.At(s);
            return new Vector2(p.X, p.Z);
        }

        public Wayfinding(FreeDriveMap map, DistrictGround ground)
        {
            this.ground = ground;
            walls = new SightLine(ground.Obstacles);

            // Adapted from Checks/SideStreets and Tools/Smichov/data/{roads,terminal}.json
            // (© OpenStreetMap contributors, ODbL 1.0). Game access in both directions.
            roads = new[]
            {
                new Road(map),
                // Stroupežnického and Karla Engliše. Merge beyond Radlická's raised strip.
                new Road(Plaza, Avenue, At(map, Plaza), new(-86, -12), new(-73, -85), new(-52, -203),
                    new(-146, -222.6f), new(-169, -227), new(-169, -237), new(-169, -243), At(map, Avenue)),
                // Kroupova and K Závěrce. Stay west of the parked cars near the crest.
                // Pass south of the parked pair just beyond the Pod Děvínem junction.
                new Road(Hill, map.Length, At(map, Hill), new(-239.4f, -1865.2f),
                    new(-261, -1849), new(-299, -1825),
                    new(-340, -1799), new(-356, -1787), new(-359, -1784), new(-353, -1781),
                    new(-280, -1752), new(-211, -1725), new(-188, -1721), new(-149, -1722),
                    new(-133, -1719), new(-120, -1713), new(-109, -1701), new(-103, -1685),
                    new(-103, -1673), new(-105, -1660), new(-132, -1611), new(-143, -1598),
                    new(-158, -1581), new(-163, -1574), At(map, map.Length)),
                // Around Na Knížecí via Ostrovského, Nádražní and Za Ženskými domovy.
                // Stay north of the private fork. No second exit onto Radlická.
                new Road(Ostrovskeho, 0, At(map, Ostrovskeho), new(-145.59f, -355.75f),
                    new(-54.76f, -337.07f), new(-28.64f, -332.78f), new(-5.27f, -330.37f),
                    new(3.04f, -329.14f), OstrovskehoFork, new(129.59f, -305.2f),
                    new(135.73f, -308.26f), NadrazniFork, new(179.52f, -385.05f),
                    new(145.72f, -393.86f), new(126.14f, -397.88f), new(42.6f, -416.27f),
                    new(36.65f, -416.84f), new(33, -416.46f), new(21.94f, -413.41f),
                    // Continue west on Za Ženskými domovy and turn into the service drive
                    // (way 30625498). Stop at the raised gate, before the parking aisle.
                    new(-12.13f, -420.29f), new(-26.72f, -424.31f), new(-41.32f, -426.8f),
                    new(-57.71f, -430.31f), new(-59.35f, -418.78f)),
                // West arm of Ostrovského includes the street search pin.
                new Road(Ostrovskeho, 0, At(map, Ostrovskeho), new(-189.37f, -362.84f)),
                // Na Konvářce continues south beyond Pod Děvínem. Stop short of the recovery zone.
                new Road(Konvarce, 0, At(map, Konvarce), new(-18.85f, -1996.56f),
                    new(-10.21f, -2018.4f), new(.55f, -2037.55f), new(26.29f, -2080.08f),
                    new(40.12f, -2112.07f), new(45.69f, -2133.14f), new(46, -2136)),
                // Pod Závěrkou ends here. No inferred links to neighbouring streets.
                new Road(Spur, 0, At(map, Spur), new(-104.14f, -1906.72f), new(-123.54f, -1883.73f),
                    new(-142.36f, -1869.56f), new(-147.16f, -1863.62f), new(-150.24f, -1857.49f),
                    new(-149.66f, -1847.34f), new(-146.2f, -1837.95f), new(-141.59f, -1832.2f),
                    new(-136.41f, -1828.95f), new(-126.99f, -1826.46f), new(-82.05f, -1821.1f),
                    new(-48.05f, -1813.43f), new(25, -1791.25f)),
                // Pass north of the parked pair on U Starého židovského hřbitova.
                new Road(map.Length, 0, At(map, map.Length), new(-176.54f, -1568.95f),
                    new(-185.95f, -1573), new(-204, -1569.97f), new(-299.28f, -1548.71f))
            };
        }

        bool Nearest(float x, float z, float limit, out (Road road, Vector2 point, float s) hit)
        {
            hit = default;
            if (!(FreeDriveMap.EdgeDistance(x, z) >= 10 && limit >= 0 && limit < float.PositiveInfinity))
                return false;
            Vector2 pin = new(x, z);
            float best = Min(limit, 30);
            best *= best;
            foreach (var road in roads)
            for (int i = 1; i < road.Line.Count; i++)
            {
                var a = road.Line[i - 1];
                var b = road.Line[i];
                var delta = b.point - a.point;
                float t = Max(0, Min(1, Vector2.Dot(pin - a.point, delta) / delta.LengthSquared()));
                Vector2 point = a.point + t * delta;
                float d = Vector2.DistanceSquared(pin, point);
                if (d > best || (d == best && hit.road != null)) continue;
                hit = (road, point, a.s + t * (b.s - a.s));
                best = d;
            }
            return hit.road != null;
        }

        /// <summary>Explicit map selection, capped at 30 m. Show the marker at the returned point only.</summary>
        public bool TrySnap(float x, float z, float maxMetres, out float snappedX, out float snappedZ)
        {
            bool found = Nearest(x, z, maxMetres, out var hit);
            snappedX = hit.point.X;
            snappedZ = hit.point.Y;
            return found;
        }

        bool OnRoad(float x, float z, out (Road road, Vector2 point, float s) hit)
        {
            // A parallel service lane comes within 2.9 m of Radlická.
            if (!Nearest(x, z, 2.5f, out hit) || walls.Fraction(x, z, hit.point.X, hit.point.Y) < 1)
                return false;
            Vector2 p = new(x, z);
            int count = 1 + (int)(Vector2.Distance(p, hit.point) / .2f);
            for (int i = 0; i <= count; i++)
            {
                var q = Vector2.Lerp(p, hit.point, (float)i / count);
                var k = ground.Sample(q.X, q.Y).Kind;
                if (k != DriveSurfaceKind.Asphalt && k != DriveSurfaceKind.Cobble) return false;
            }
            return true;
        }

        /// <summary>
        /// Replace output with the snapped road trace. Both pins must be within 2.5 m
        /// on continuous clear paving. Coincident projections give one point and zero
        /// metres. On failure the output is empty. Reuse a list with capacity 384.
        /// </summary>
        public bool TryRoute(float fromX, float fromZ, float toX, float toZ,
                             List<(float X, float Z)> output, out float metres)
        {
            output.Clear();
            metres = 0;
            if (!OnRoad(fromX, fromZ, out var a) || !OnRoad(toX, toZ, out var b)) return false;
            output.Add((a.point.X, a.point.Y));
            if (a.road == b.road) a.road.Between(a.s, b.s, output);
            else
            {
                // Stay on the highlighted line for through trips. For a trip onto or
                // off a detour there are at most four pairs of junctions to compare.
                float best = float.PositiveInfinity;
                (float local, float gold, Vector2 point) left = default, right = default;
                for (int i = 0; i < a.road.Choices; i++)
                for (int j = 0; j < b.road.Choices; j++)
                {
                    var p = a.road.Exit(i, a.s);
                    var q = b.road.Exit(j, b.s);
                    float distance = Abs(a.s - p.local) + Abs(p.gold - q.gold) + Abs(q.local - b.s);
                    if (distance >= best) continue;
                    best = distance;
                    left = p;
                    right = q;
                }
                if (a.road != roads[0])
                {
                    a.road.Between(a.s, left.local, output);
                    output.Add((left.point.X, left.point.Y));
                }
                roads[0].Between(left.gold, right.gold, output);
                if (b.road != roads[0])
                {
                    output.Add((right.point.X, right.point.Y));
                    b.road.Between(right.local, b.s, output);
                }
            }
            output.Add((b.point.X, b.point.Y));
            for (int i = 1; i < output.Count; i++)
            {
                float dx = output[i].X - output[i - 1].X, dz = output[i].Z - output[i - 1].Z;
                float distance = Sqrt(dx * dx + dz * dz);
                if (distance < .001f)
                {
                    output.RemoveAt(i);
                    i--;
                }
                else metres += distance;
            }
            return true;
        }
    }
}
