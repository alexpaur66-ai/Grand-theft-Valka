using System;
using System.IO;
using System.Linq;
using static System.MathF;

namespace PragueDrive
{
    // Speed spots and jump spots: every spot sits on a straight, gentle,
    // paved stretch; passes are measured and the best is kept; the jump
    // length is the scored ballistic estimate. Runs without Unity.
    static class P
    {
        static int fails;

        static void Check(bool ok, string what)
        {
            Console.WriteLine($"{(ok ? "PASS" : "FAIL")}  {what}");
            if (!ok) fails++;
        }

        static string Read(string name) => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, name));

        static void Main()
        {
            var map = new FreeDriveMap(Read("Route.csv"));
            var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
            var all = StreetMarkBoard.All;
            int speeds = all.Count(m => m.Kind == MarkKind.Speed), jumps = all.Count(m => m.Kind == MarkKind.Jump);
            Check(speeds >= 6 && speeds <= 8, $"{speeds} speed spots (6 to 8)");
            Check(jumps >= 3 && jumps <= 4, $"{jumps} jump spots (3 to 4)");
            Check(all.Select(m => m.Name).Distinct().Count() == all.Length, "every spot has its own name");

            var sorted = all.Select(m => m.Station).OrderBy(s => s).ToArray();
            for (int i = 1; i < sorted.Length; i++)
                Check(sorted[i] - sorted[i - 1] >= StreetMarkBoard.MinSeparation,
                      $"spots at {sorted[i - 1]:F0} and {sorted[i]:F0} are {sorted[i] - sorted[i - 1]:F0} m apart");

            // Safe stretch: straight, gentle, paved, inside the district, one street name.
            foreach (var m in all)
            {
                float span = StreetMarkBoard.SafeHalfSpan, headMax = 0, gradeMax = 0;
                var start = map.At(m.Station - span);
                bool paved = true, inside = true, oneStreet = true;
                for (float s = m.Station - span; s < m.Station + span; s += 5)
                {
                    var a = map.At(s);
                    var b = map.At(s + 5);
                    float dh = Abs(((b.Yaw - start.Yaw) + 540f) % 360f - 180f);
                    headMax = Max(headMax, dh);
                    float ya = ground.Sample(a.X, a.Z).Height, yb = ground.Sample(b.X, b.Z).Height;
                    gradeMax = Max(gradeMax, Abs(yb - ya) / 5f);
                    foreach (float side in new[] { -StreetMarkBoard.HalfWidth, 0, StreetMarkBoard.HalfWidth })
                    {
                        // Only the centre line must be asphalt or cobble; the edges must be inside the ground tiles.
                        float yawRad = a.Yaw * PI / 180f;
                        float px = a.X + side * Cos(yawRad), pz = a.Z - side * Sin(yawRad);
                        inside &= ground.Contains(px, pz) && FreeDriveMap.EdgeDistance(px, pz) > 20f;
                    }
                    var k = ground.Sample(a.X, a.Z).Kind;
                    paved &= k == DriveSurfaceKind.Asphalt || k == DriveSurfaceKind.Cobble;
                    oneStreet &= a.Name == start.Name;
                }
                Console.WriteLine($"INFO  {m.Name}: heading change {headMax:F1} deg, steepest {gradeMax * 100:F1} %, street {start.Name}");
                Check(headMax < 6f, $"{m.Name}: straight (under 6 degrees)");
                Check(gradeMax < .03f, $"{m.Name}: grade under 3 %");
                Check(paved, $"{m.Name}: asphalt or cobble along the centre line");
                Check(inside, $"{m.Name}: whole width inside the baked ground and 20 m from the edge");
                Check(oneStreet, $"{m.Name}: no street change within {span:F0} m");
            }

            // Passes in the car model's own units: signed m/s along the route.
            var tracker = new StreetMarkTracker(map);
            int sp = Array.FindIndex(all, m => m.Kind == MarkKind.Speed);
            var spMark = all[sp];
            Check(Drive(tracker, map, spMark.Station - 40, spMark.Station + 40, 20, 0, out var r1) && r1 is { } a1 &&
                  a1.Mark.Name == spMark.Name && Abs(a1.Value - 72f) < .01f && a1.NewBest && a1.Previous == 0,
                  "a 72 km/h pass scores 72 km/h as the first mark");
            Check(tracker.Best(sp) > 71.9f, "the best is stored for the session");
            Check(Drive(tracker, map, spMark.Station - 40, spMark.Station + 40, 10, 0, out var r2) && r2 is { } a2 &&
                  !a2.NewBest && Abs(a2.Value - 36f) < .01f && Abs(a2.Previous - 72f) < .01f,
                  "a slower pass does not replace the best");
            Check(Drive(tracker, map, spMark.Station - 40, spMark.Station + 40, 25, 0, out var r3) && r3 is { } a3 &&
                  a3.NewBest && Abs(tracker.Best(sp) - 90f) < .01f, "a faster pass replaces the best");
            Check(!Drive(tracker, map, spMark.Station + 40, spMark.Station - 40, 20, 0, out _) == false,
                  "driving the other way through a speed spot also scores");
            Check(!Drive(tracker, map, spMark.Station - 40, spMark.Station + 40, 2, 0, out _), "a crawl (7 km/h) scores nothing");
            Check(!Drive(tracker, map, spMark.Station - 40, spMark.Station + 40, -15, 0, out _), "reversing through scores nothing");
            Check(!Drive(tracker, map, spMark.Station - 40, spMark.Station + 40, 20, 30, out _), "driving 30 m beside the route scores nothing");
            Check(!Drive(tracker, map, spMark.Station - 40, spMark.Station - 5, 20, 0, out _), "turning round before the trap's far end scores nothing");

            int jp = Array.FindIndex(all, m => m.Kind == MarkKind.Jump);
            var jMark = all[jp];
            Check(Drive(tracker, map, jMark.Station - 40, jMark.Station + 40, 20, 0, out var j1) && j1 is { } b1 &&
                  b1.Mark.Name == jMark.Name && Abs(b1.Value - StreetMarkBoard.JumpLength(20)) < .001f && b1.NewBest,
                  "a 72 km/h run over a kicker scores the ballistic length");
            float j20 = StreetMarkBoard.JumpLength(20), j10 = StreetMarkBoard.JumpLength(10);
            Console.WriteLine($"INFO  jump length at 36 / 72 / 100 km/h: {j10:F1} / {j20:F1} / {StreetMarkBoard.JumpLength(100f / 3.6f):F1} m (design angle {StreetMarkBoard.KickerDegrees} deg)");
            Check(j20 > j10 && j10 > 0, "a faster run jumps farther");
            Check(Abs(StreetMarkBoard.JumpLength(80) - StreetMarkBoard.JumpLength(StreetMarkBoard.MaxJumpSpeed)) < .001f,
                  "the counted speed is capped at 100 km/h");
            Check(!Drive(tracker, map, jMark.Station - 40, jMark.Station + 40, 5, 0, out _), "under 30 km/h over a kicker scores nothing");
            Check(!Drive(tracker, map, jMark.Station - 40, jMark.Station + 40, -20, 0, out _), "reversing over a kicker scores nothing");
            Check(!Drive(tracker, map, jMark.Station - 40, jMark.Station - 5, 20, 0, out _), "stopping before the lip scores nothing");
            Check(Drive(tracker, map, jMark.Station - 40, jMark.Station + 40, 25, 0, out var j3) && j3 is { } b3 &&
                  b3.NewBest && tracker.Best(jp) > j20, "a better jump replaces the best jump");

            // Reset and getting out of the car drop a pass in progress.
            var t2 = new StreetMarkTracker(map);
            var mid = map.At(spMark.Station);
            t2.Step(map.At(spMark.Station - 10).X, map.At(spMark.Station - 10).Z, 20, true);
            t2.Interrupt();
            var after = t2.Step(map.At(spMark.Station + 25).X, map.At(spMark.Station + 25).Z, 20, true);
            Check(after == null, "an interrupted pass scores nothing");
            t2.Step(map.At(spMark.Station - 10).X, map.At(spMark.Station - 10).Z, 20, true);
            Check(t2.Step(map.At(spMark.Station + 25).X, map.At(spMark.Station + 25).Z, 20, false) == null, "on foot scores nothing");

            Console.WriteLine(fails == 0 ? "ALL PASS" : $"{fails} FAILED");
            Environment.Exit(fails == 0 ? 0 : 1);
        }

        // Drives from one station to another at a signed speed (m/s), offset
        // sideways from the centre line, at 60 steps a second; true when a
        // result came out. The last result is returned.
        static bool Drive(StreetMarkTracker tracker, FreeDriveMap map, float from, float to, float speed, float offset, out MarkResult? result)
        {
            result = null;
            float dir = to > from ? 1f : -1f;
            // Speed is signed along the direction of travel, so driving backward is a negative value.
            for (float s = from; dir * (to - s) > 0; s += dir * Abs(speed == 0 ? 1 : speed) / 60f)
            {
                var p = map.At(s);
                float yaw = p.Yaw * PI / 180f;
                float x = p.X + offset * Cos(yaw), z = p.Z - offset * Sin(yaw);
                var r = tracker.Step(x, z, speed, true);
                if (r.HasValue) result = r;
            }
            // Roll out past the end of the pass so a trap can close.
            var end = map.At(to + dir * 20);
            var e = tracker.Step(end.X, end.Z, speed, true);
            if (e.HasValue) result = e;
            tracker.Interrupt();
            return result.HasValue;
        }
    }
}
