using System;
using System.Collections.Generic;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// Stress cases for X / R recovery. They run the production FreeDriveMap,
// DistrictGround, DriveModel, WalkModel, StreetTram and StreetTraffic with the
// same call order as PragueGame.ResetTo (walk.Reset, car.Reset, vehicles.MakeRoom).
// Every case is deterministic: fixed placements and one seeded generator.
// Side road waypoints come from Tools/Smichov/data/roads.json (© OpenStreetMap
// contributors, ODbL 1.0), as in Checks/SideStreets.
static class RecoveryStress
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static readonly DistrictGround Ground = new(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly FreeDriveMap Map = new(File.ReadAllText(Data("Route.csv")));
    static readonly string Lanes = File.ReadAllText(Data("Lanes.csv"));
    static readonly string Rail = File.ReadAllText(Data("Track.csv"));
    static readonly List<string> Failures = new();
    static uint seed = 20261216;

    static void Fail(string name, string why) { Failures.Add(name + ": " + why); Console.WriteLine($"FAIL  {name}: {why}"); }
    static int groupStart;
    static void Pass(string text)
    {
        if (Failures.Count == groupStart) Console.WriteLine("PASS  " + text);
    }
    static float Next() { seed = seed * 1664525u + 1013904223u; return (seed >> 8) / (float)(1 << 24); }

    // The game objects, wired as in PragueGame.
    sealed class World
    {
        public readonly DriveModel Car = new();
        public readonly StreetVehicles Vehicles;
        public readonly WalkModel Walk;
        public readonly DriveObstacle[] Boxes;
        public DriveObstacle[] Traffic => Vehicles.Traffic.Boxes;
        public FreeDriveMap.Place Street;
        public World()
        {
            Car.SetEnvironment(Ground.Sample);
            Car.SetObstacles(Ground.Obstacles);
            Vehicles = new StreetVehicles(new StreetTram(Rail), Ground, Lanes);
            Boxes = Vehicles.Boxes;
            Car.SetMovingObstacles(Boxes);
            Walk = new WalkModel(Ground, Boxes);
        }
        public void ResetTo(FreeDriveMap.Place p)
        {
            Walk.Reset();
            Car.Reset(p.X, p.Z, p.Yaw);
            Vehicles.MakeRoom(Car);
            Street = Map.Closest(Car.X, Car.Z);
        }
        public FreeDriveMap.Place Recover()
        {
            var p = Map.Recover(Car.X, Car.Z, Car.Yaw);
            ResetTo(p);
            return p;
        }
        public void Tick(float dt, float gas, float brake, float turn, bool hold = false)
        {
            // Match the production order. The GT reacts to this frame's traffic.
            Vehicles.Step(Car, dt, Walk.Body);
            Car.Step(dt, gas, brake, turn, hold);
        }
    }

    static DriveObstacle Body(float x, float z, float yaw) =>
        new(x, z, DriveModel.HalfWidth, DriveModel.HalfLength, yaw);

    // Independent projection onto both pairs of box axes, with a clearance.
    static bool Hit(in DriveObstacle a, in DriveObstacle b, float gap = 0)
    {
        if (a.HalfWidth <= 0 || b.HalfWidth <= 0) return false;
        float x = a.X - b.X, z = a.Z - b.Z;
        if (Abs(x) > 8 + b.HalfWidth + b.HalfLength || Abs(z) > 8 + b.HalfWidth + b.HalfLength) return false;
        float c = Abs(a.S * b.S + a.C * b.C), s = Abs(a.S * b.C - a.C * b.S);
        return Abs(x * a.C - z * a.S) < a.HalfWidth + b.HalfWidth * c + b.HalfLength * s + gap
            && Abs(x * a.S + z * a.C) < a.HalfLength + b.HalfLength * c + b.HalfWidth * s + gap
            && Abs(x * b.C - z * b.S) < b.HalfWidth + a.HalfWidth * c + a.HalfLength * s + gap
            && Abs(x * b.S + z * b.C) < b.HalfLength + a.HalfLength * c + a.HalfWidth * s + gap;
    }

    // Solid scenery: walls, kerbs, fences and every parked car in the baked district.
    static int StaticHits(in DriveObstacle car, out DriveObstacle first)
    {
        int n = 0;
        first = default;
        foreach (var b in Ground.Obstacles)
            if (Hit(in car, in b)) { if (n++ == 0) first = b; }
        return n;
    }

    static void Check(bool ok, string message) { if (!ok) throw new Exception(message); }

    static bool Finite(DriveModel c) => float.IsFinite(c.X) && float.IsFinite(c.Z) && float.IsFinite(c.Yaw) && float.IsFinite(c.Speed);

    static void Main()
    {
        foreach (Action group in new Action[] { RouteSweep, Surrounded, StartToStart, FromOnFoot, SideRoads })
        {
            groupStart = Failures.Count;
            group();
        }
        Console.WriteLine();
        if (Failures.Count > 0)
        {
            Console.WriteLine($"{Failures.Count} case(s) failed.");
            Environment.Exit(1);
        }
        Console.WriteLine("All recovery stress cases passed.");
    }

    // 1. Every recovery destination along the route must be free of scenery.
    static void RouteSweep()
    {
        int checkedPlaces = 0, blockedPlaces = 0;
        float firstBlocked = -1;
        string where = "";
        for (float s = 4; s <= Map.Length - 4; s += 1)
            foreach (bool back in new[] { false, true })
            {
                var p = Map.At(s, back);
                checkedPlaces++;
                if (StaticHits(Body(p.X, p.Z, p.Yaw), out _) == 0) continue;
                if (blockedPlaces++ == 0) { firstBlocked = s; where = p.Name; }
            }
        // The six fixed starts are what Travel uses.
        for (int i = 0; i < Map.Starts.Count; i++)
        {
            var p = Map.Starts[i];
            if (StaticHits(Body(p.X, p.Z, p.Yaw), out var o) > 0)
                Fail("start " + i, $"overlaps scenery at {o.X:F1},{o.Z:F1}");
        }
        if (blockedPlaces > 0)
            Fail("route sweep", $"{blockedPlaces} of {checkedPlaces} route placements overlap scenery; first at station {firstBlocked:F0} on {where}");
        else Pass($"route sweep: {checkedPlaces} placements (both directions, every metre) and 6 starts clear of scenery");
    }

    // 2. A ring of six traffic cars around the recovery spot. MakeRoom must leave
    // none of them inside the GT and must keep the shared obstacle array.
    static void Surrounded()
    {
        foreach (float gap in new[] { .05f, .3f, .39f, .6f })
        for (int start = 0; start < Map.Starts.Count; start++)
        {
            var w = new World();
            var p = Map.Starts[start];
            float yaw = p.Yaw * PI / 180, fx = Sin(yaw), fz = Cos(yaw), rx = Cos(yaw), rz = -Sin(yaw);
            // Front, rear and two cars on each side, nose to tail.
            var offsets = new (float f, float r)[]
            {
                (2.12f + gap + 2.15f, 0), (-(2.12f + gap + 2.15f), 0),
                (2.2f, 1.815f + gap), (-2.2f, 1.815f + gap), (2.2f, -(1.815f + gap)), (-2.2f, -(1.815f + gap))
            };
            string name = $"surround gap {gap:F2} m, start {start}";
            w.Car.Reset(p.X, p.Z, p.Yaw);
            Check(w.Traffic.Length == 11, "Expected eleven passing cars");
            // Cycle the six places in the ring through all eleven traffic lanes.
            int Lane(int i) => (start + i) % w.Traffic.Length;
            for (int i = 0; i < offsets.Length; i++)
                w.Traffic[Lane(i)] = new DriveObstacle(p.X + fx * offsets[i].f + rx * offsets[i].r,
                    p.Z + fz * offsets[i].f + rz * offsets[i].r, .90f, 2.15f, p.Yaw);
            var before = w.Boxes;
            w.ResetTo(p);
            int left = 0;
            var gt = Body(w.Car.X, w.Car.Z, w.Car.Yaw);
            for (int i = 0; i < offsets.Length; i++)
                if (w.Traffic[Lane(i)].HalfWidth > 0) left++;
            for (int i = 0; i < w.Traffic.Length; i++)
                if (Hit(in gt, in w.Traffic[i])) Fail(name, $"car {i} still inside the GT after recovery");
            if (!ReferenceEquals(before, w.Boxes) || !ReferenceEquals(w.Boxes, w.Vehicles.Boxes))
                Fail(name, "obstacle array replaced");
            // Parked traffic must stay parked, not reappear in the GT.
            bool near = gap < .4f;
            if (near && left != 0) Fail(name, $"{left} cars left within .4 m");
            if (!near && left != offsets.Length) Fail(name, $"only {left} of {offsets.Length} cars kept at {gap:F2} m clearance");
            // Drive away for 30 s with both throttle and reverse. The GT must never overlap traffic.
            for (int pass = 0; pass < 2; pass++)
            {
                w.ResetTo(p);
                for (int i = 0; i < 6 * 60 * 5; i++)
                {
                    w.Tick(1f / 60, pass == 0 ? .6f : 0, pass == 0 ? 0 : .4f, 0);
                    gt = Body(w.Car.X, w.Car.Z, w.Car.Yaw);
                    for (int k = 0; k < w.Traffic.Length; k++)
                        if (Hit(in gt, in w.Traffic[k], -.02f)) { Fail(name, $"GT overlaps car {k} at frame {i}"); i = int.MaxValue - 1; break; }
                    if (i == int.MaxValue - 1) break;
                    if (!Finite(w.Car)) { Fail(name, "non-finite state"); break; }
                }
            }
        }
        Pass("surround: six-car ring at four clearances and six starts, array kept, no overlap while driving off");
    }

    // 3. Rapid Travel / Recover sequences with a seeded generator and uneven frames.
    static void StartToStart()
    {
        var w = new World();
        var arrays = w.Boxes;
        int steps = 0, travels = 0, clearedTotal = 0, forced = 0;
        float worstSpeedAfter = 0, farthest = 0;
        var dts = new[] { 1f / 240, 1f / 120, 1f / 60, 1f / 30, 1f / 15, 1f / 12 };
        for (int n = 0; n < 400; n++)
        {
            int dest = (int)(Next() * 6) % 6;
            // Arrive at speed with full lock sometimes, so Reset has state to clear.
            int drive = (int)(Next() * 90);
            for (int i = 0; i < drive; i++)
            {
                w.Tick(dts[(int)(Next() * dts.Length) % dts.Length], 1, 0, Next() * 2 - 1);
                steps++;
            }
            int before = 0;
            foreach (var b in w.Traffic) if (b.HalfWidth > 0) before++;
            // One in four has no frame between two presses.
            int presses = Next() < .25f ? 3 : 1;
            for (int k = 0; k < presses; k++)
            {
                var from = Map.Closest(w.Car.X, w.Car.Z);
                if (Next() < .5f) w.Recover();
                else w.ResetTo(Map.Starts[k == presses - 1 ? dest : (int)(Next() * 6) % 6]);
                travels++;
                farthest = Max(farthest, from.Gap);
            }
            // On one press in three a traffic car is already standing on the arrival spot.
            if (n % 3 == 0)
            {
                var spot = Map.Closest(w.Car.X, w.Car.Z);
                int lane = forced % w.Traffic.Length;
                w.Traffic[lane] = new DriveObstacle(w.Car.X + .5f, w.Car.Z, .90f, 2.15f, w.Car.Yaw);
                w.ResetTo(Map.At(spot.Station, false));
                forced++;
                if (w.Traffic[lane].HalfWidth != 0) { Fail("rapid starts", $"press {travels}: blocking car not cleared"); return; }
            }
            int after = 0;
            foreach (var b in w.Traffic) if (b.HalfWidth > 0) after++;
            clearedTotal += Math.Max(0, before - after);
            var gt = Body(w.Car.X, w.Car.Z, w.Car.Yaw);
            worstSpeedAfter = Max(worstSpeedAfter, Abs(w.Car.Speed));
            if (!Finite(w.Car)) { Fail("rapid starts", $"non-finite state after press {travels}"); return; }
            if (!ReferenceEquals(arrays, w.Boxes) || !ReferenceEquals(w.Boxes, w.Vehicles.Boxes))
            { Fail("rapid starts", "obstacle array replaced"); return; }
            if (w.Car.Speed != 0 || w.Car.Impact != 0)
            { Fail("rapid starts", $"press {travels}: speed {w.Car.Speed}, impact {w.Car.Impact} after reset"); return; }
            foreach (var b in w.Boxes)
                if (Hit(in gt, in b)) { Fail("rapid starts", $"press {travels}: traffic inside GT after reset"); return; }
            if (StaticHits(gt, out var o) > 0)
            { Fail("rapid starts", $"press {travels}: GT inside scenery at {o.X:F1},{o.Z:F1} (car {w.Car.X:F1},{w.Car.Z:F1})"); return; }
        }
        Pass($"rapid starts: {travels} resets ({forced} with a car on the arrival spot) and {steps} frames at 12 to 240 Hz, array kept, speed {worstSpeedAfter:F1} m/s after reset");
    }

    // 4. Leave the GT on foot, then recover. The walker must be cancelled and
    // traffic that was waiting for them must go on.
    static void FromOnFoot()
    {
        int exits = 0, refused = 0;
        for (int start = 0; start < Map.Starts.Count; start++)
        {
            var w = new World();
            var p = Map.Starts[start];
            w.ResetTo(p);
            for (int i = 0; i < 120; i++) w.Tick(1f / 60, 0, 0, 0, true);
            if (!w.Walk.TryExit(w.Car)) { refused++; Console.WriteLine($"NOTE  start {start}: exit refused, speed {w.Car.Speed:F3}"); continue; }
            exits++;
            for (int i = 0; i < 240; i++)
            {
                w.Vehicles.Step(w.Car, 1f / 60, w.Walk.Body);
                w.Walk.Step(1f / 60, 1, 0, true, i < 60 ? 1.5f : 0, 0);
            }
            if (!w.Walk.Active) { Fail($"on foot {start}", "walker lost before recovery"); continue; }
            var gt = Body(w.Car.X, w.Car.Z, w.Car.Yaw);
            var rec = w.Recover();
            if (w.Walk.Active || w.Walk.Body.HalfWidth != 0) Fail($"on foot {start}", "walker survived recovery");
            if (w.Walk.CanEnter) Fail($"on foot {start}", "could re-enter a car that was moved");
            gt = Body(w.Car.X, w.Car.Z, w.Car.Yaw);
            foreach (var b in w.Boxes)
                if (Hit(in gt, in b)) Fail($"on foot {start}", "traffic inside GT after recovery");
            if (w.Car.Speed != 0) Fail($"on foot {start}", "car moving after recovery");
            // Repeat: exit again right away from the recovered place.
            for (int i = 0; i < 60; i++) w.Tick(1f / 60, 0, 0, 0, true);
            if (!w.Walk.TryExit(w.Car)) { refused++; continue; }
            exits++;
            w.Recover();
            if (w.Walk.Active) Fail($"on foot {start}", "second walker survived recovery");
        }
        int startExits = exits;
        if (startExits < Map.Starts.Count) Fail("on foot", "too few departures from the six starts");
        // The same from the side roads, where kerbs and parked cars close in.
        foreach (var path in SidePaths)
        for (int leg = 0; leg + 1 < path.Length; leg++)
        {
            Vector2 dir = path[leg + 1] - path[leg], at = Vector2.Lerp(path[leg], path[leg + 1], .5f);
            var w = new World();
            w.Car.Reset(at.X, at.Y, Atan2(dir.X, dir.Y) * 180 / PI);
            for (int i = 0; i < 60; i++) w.Tick(1f / 60, 0, 0, 0, true);
            if (!w.Walk.TryExit(w.Car)) { refused++; continue; }
            exits++;
            for (int i = 0; i < 180; i++)
            {
                w.Vehicles.Step(w.Car, 1f / 60, w.Walk.Body);
                w.Walk.Step(1f / 60, 1, 0, false, 0, 0);
            }
            w.Recover();
            if (w.Walk.Active || w.Walk.Body.HalfWidth != 0) Fail($"on foot side road {at.X:F0},{at.Y:F0}", "walker survived recovery");
            if (!Finite(w.Car) || StaticHits(Body(w.Car.X, w.Car.Z, w.Car.Yaw), out _) > 0) Fail($"on foot side road {at.X:F0},{at.Y:F0}", "bad recovery place");
        }
        if (exits == startExits) Fail("on foot", "no side-road departure was exercised");
        // A pedestrian stands in front of a moving car. After recovery nothing may keep it waiting.
        {
            var w = new World();
            w.ResetTo(Map.Starts[1]);
            // Run until a car is under way, then stand 9 m in front of it.
            int index = -1;
            for (int i = 0; i < 60 * 60 && index < 0; i++)
            {
                w.Tick(1f / 60, 0, 1, 0);
                for (int k = 0; k < w.Traffic.Length; k++)
                    if (w.Traffic[k].HalfWidth > 0 && w.Vehicles.Traffic.Speed(k) > 3 &&
                        Vector2.Distance(new(w.Traffic[k].X, w.Traffic[k].Z), new(w.Car.X, w.Car.Z)) > 30) { index = k; break; }
            }
            if (index < 0) Fail("pedestrian wait", "no moving car found for the waiting case");
            else
            {
                var car = w.Traffic[index];
                var walker = new DriveObstacle(car.X + car.S * 9, car.Z + car.C * 9, .3f, .3f, 0);
                // The car approaches a walking pedestrian for three seconds.
                for (int i = 0; i < 180; i++)
                {
                    float t = i / 60f;
                    var moving = new DriveObstacle(walker.X + .6f * t, walker.Z, .3f, .3f, 0);
                    w.Vehicles.Step(w.Car, 1f / 60, moving);
                }
                float slowed = w.Vehicles.Traffic.Speed(index);
                if (w.Traffic[index].HalfWidth <= 0 || slowed > .1f)
                    Fail("pedestrian wait", $"expected a stopped, visible car but got {slowed:F1} m/s");
                w.Recover();
                float resumedAt = -1;
                for (int i = 0; i < 20 * 60; i++)
                {
                    w.Vehicles.Step(w.Car, 1f / 60, default);
                    if (w.Traffic[index].HalfWidth > 0 && w.Vehicles.Traffic.Speed(index) > 2) { resumedAt = i / 60f; break; }
                    if (w.Traffic[index].HalfWidth == 0) break;
                }
                if (resumedAt == -1) Fail("pedestrian wait", $"car did not resume visibly within 20 s (speed {slowed:F1} m/s when recovered)");
                else Pass($"pedestrian wait cleared by recovery: speed {slowed:F1} m/s then, moving again after {resumedAt:F1} s");
            }
        }
        Pass($"from on foot: {exits} exits then recovery, {refused} exits refused by the model, walker always cancelled");
    }

    static readonly Vector2[][] SidePaths =
    {
        // Stroupežnického to Karla Engliše, then the Kroupova detour to K Závěrce.
        new Vector2[] { new(-6, -7), new(-86, -12), new(-73, -85), new(-52, -203), new(-146, -222.6f), new(-169, -227) },
        new Vector2[] { new(-261, -1849), new(-299, -1825), new(-340, -1799), new(-356, -1787), new(-353, -1781),
                        new(-280, -1752), new(-211, -1725), new(-149, -1722), new(-120, -1713), new(-103, -1685),
                        new(-105, -1660), new(-132, -1611), new(-158, -1581) },
    };

    // 5. Repeat recoveries along the side roads.
    static void SideRoads()
    {
        int tried = 0;
        float farthest = 0, worstBack = 0;
        foreach (var path in SidePaths)
        for (int leg = 0; leg + 1 < path.Length; leg++)
        for (float t = 0; t < 1; t += .1f)
        {
            Vector2 at = Vector2.Lerp(path[leg], path[leg + 1], t), dir = path[leg + 1] - path[leg];
            foreach (bool reverse in new[] { false, true })
            {
                float heading = Atan2(dir.X, dir.Y) * 180 / PI + (reverse ? 180 : 0);
                string name = $"side road {at.X:F0},{at.Y:F0} {(reverse ? "reversed" : "forward")}";
                var w = new World();
                w.Car.Reset(at.X, at.Y, heading);
                if (!Finite(w.Car)) { Fail(name, "invalid side-road setup"); continue; }
                var first = w.Recover();
                tried++;
                farthest = Max(farthest, Map.Closest(at.X, at.Y).Gap);
                if (first.Station < 4 - .01f || first.Station > Map.Length - 4 + .01f) Fail(name, $"station {first.Station} outside the route");
                var gt = Body(w.Car.X, w.Car.Z, w.Car.Yaw);
                if (StaticHits(gt, out var o) > 0) Fail(name, $"recovered inside scenery at {o.X:F1},{o.Z:F1} on {first.Name} station {first.Station:F0}");
                // Pressing again from the recovered place changes nothing.
                var again = w.Recover();
                if (Abs(again.Station - first.Station) > .05f || Abs(again.X - first.X) > .05f || Abs(again.Z - first.Z) > .05f)
                    Fail(name, $"second recovery moved the car by {Vector2.Distance(new(first.X, first.Z), new(again.X, again.Z)):F1} m");
                // Drive on for three seconds, recover again, and measure how far back it puts the GT.
                for (int i = 0; i < 180; i++) w.Tick(1f / 60, .6f, 0, 0);
                float driven = Map.Closest(w.Car.X, w.Car.Z).Station;
                var third = w.Recover();
                worstBack = Max(worstBack, Abs(third.Station - driven));
                float expected = Max(4, Min(Map.Length - 4, driven));
                if (Abs(third.Station - expected) > .01f) Fail(name, "third recovery changed station beyond the end margin");
                if (third.Gap != 0 || !Finite(w.Car)) Fail(name, "third recovery not on the route line");
                // Five more presses in a row from different wheel positions.
                for (int k = 0; k < 5; k++)
                {
                    w.Car.Reset(at.X + Next() * 6 - 3, at.Y + Next() * 6 - 3, heading + Next() * 360);
                    var p = w.Recover();
                    if (Map.Closest(w.Car.X, w.Car.Z).Gap > .01f) Fail(name, "press " + k + " off the route line");
                    if (w.Car.Speed != 0 || w.Car.Impact != 0) Fail(name, "press " + k + " left state behind");
                    if (p.Station < 4 - .01f) Fail(name, "press " + k + " before the start");
                }
            }
        }
        Pass($"side roads: {tried} starting positions, each recovered three times plus five jittered presses; up to {farthest:F0} m off route, {worstBack:F1} m worst move after three seconds of driving");
    }
}
