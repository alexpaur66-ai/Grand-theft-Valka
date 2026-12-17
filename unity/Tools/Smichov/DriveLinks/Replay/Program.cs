using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;
using static System.Numerics.Vector2;

// Drive the one-way Franty Kocourka → Pod Kesnerkou → Ke Koulce passage in all
// three profiles. Waypoints: Tools/Smichov/data/roads.json and link-path.csv
// (© OpenStreetMap contributors, ODbL 1.0). Same pure-pursuit driver and limits as
// unity/Checks/SideStreets, plus free-drive pedals and 100 ms keyboard input.
// Usage: Replay [Ground.bytes [--expect-gap]]
static class Replay
{
    static readonly Vector2[] Approach =
    {
        new(38.39f, -1582.05f), new(42.61f, -1569.79f), new(43.38f, -1559.64f), new(42.04f, -1546.04f),
        new(39.35f, -1528.8f), new(37.04f, -1508.69f), new(47.22f, -1459.85f), new(47.8f, -1451.99f),
        new(47.8f, -1440.5f), new(47.22f, -1434.18f), new(45.88f, -1426.71f), new(42.8f, -1415.79f),
        new(39.35f, -1406.22f), new(29.36f, -1389.75f), new(13.03f, -1371.17f), new(-7.13f, -1358.33f),
    };
    static readonly Vector2[] Exit =
    {
        new(45.49f, -1245.71f), new(50.87f, -1243.8f), new(55.09f, -1241.31f), new(61.24f, -1235.18f),
        new(64.5f, -1229.24f), new(65.46f, -1225.6f), new(68.15f, -1207.98f), new(67.96f, -1199.56f),
        new(65.66f, -1193.43f), new(33f, -1136.26f), new(0.36f, -1079.09f), new(44.24f, -1052.18f),
        new(88.12f, -1025.27f),   // right turn onto the eastbound Radlická carriageway
    };

    enum Mode { Manoeuvre, Analogue, Keyboard }

    static int Main(string[] args)
    {
        bool before = args.Length == 2 && args[1] == "--expect-gap";
        if (args.Length > 1 && !before)
        {
            Console.Error.WriteLine("Usage: Replay [Ground.bytes [--expect-gap]]");
            return 2;
        }
        string root = AppContext.BaseDirectory;
        var ground = new DistrictGround(File.ReadAllBytes(args.Length == 0 ? Path.Combine(root, "Ground.bytes") : args[0]));
        var path = new List<Vector2>(Approach);
        var link = File.ReadAllLines(Path.Combine(root, "link-path.csv"));
        for (int i = 2; i < link.Length; i += 2)   // every 4 m
        {
            var c = link[i].Split(',');
            path.Add(new(float.Parse(c[1], CultureInfo.InvariantCulture), float.Parse(c[2], CultureInfo.InvariantCulture)));
        }
        path.AddRange(Exit);
        var points = path.ToArray();
        int failures = 0;
        // Keep the old end-cap control on the two bodies available at that revision.
        foreach (var body in before ? new[] { VehicleBody.Gt, VehicleBody.Crossover } : Enum.GetValues<VehicleBody>())
        foreach (int hz in new[] { 30, 60, 144 })
        foreach (bool wet in new[] { false, true })
        foreach (Mode mode in Enum.GetValues<Mode>())
        {
            if (before && mode != Mode.Manoeuvre) continue;
            string name = $"{(body == VehicleBody.Gt ? "GT" : body.ToString().ToLowerInvariant())} {mode} {hz} Hz {(wet ? "wet" : "dry")}";
            try
            {
                var r = Drive(ground, points, body, hz, wet, mode);
                if (before) { Console.WriteLine($"FAIL  {name}: expected the old end cap to stop the passage"); failures++; }
                else Console.WriteLine($"PASS  {name}: {r}");
            }
            catch (EndCap e) when (before)
            {
                Console.WriteLine($"PASS  {name}: encountered the old Franty Kocourka end cap {e.Message}");
            }
            catch (InvalidOperationException e)
            {
                Console.WriteLine($"FAIL  {name}: {e.Message}");
                failures++;
            }
        }
        if (!before)
        {
            string steps = File.ReadAllText(Path.Combine(root, "WalkSteps.csv"));
            foreach (int hz in new[] { 30, 60, 144 })
            {
                foreach (bool reverse in new[] { false, true })
                    Walk(ground, steps, hz, reverse);
                ApproachFurniture(ground, steps, hz);
            }
        }
        return failures == 0 ? 0 : 1;
    }

    // Centre of the continuous footway, on the right in driving order.
    // This is the .69 m offset from the finished asphalt edge, simplified
    // at .24 m. The opposite side pinches at two existing foundations.
    static readonly Vector2[] Footway =
    {
        new(-8.43f, -1354.11f), new(-16.13f, -1352.02f), new(-31.36f, -1346.97f),
        new(-80.92f, -1333.17f), new(-88.69f, -1331.64f), new(-98.43f, -1330.81f),
        new(-118.84f, -1332.97f), new(-141.40f, -1339.14f), new(-144.54f, -1339.19f),
        new(-147.01f, -1338.27f), new(-149.77f, -1335.50f), new(-148.75f, -1333.79f),
        new(-148.28f, -1331.80f), new(-145.10f, -1330.40f), new(-123.22f, -1318.62f),
        new(-63.80f, -1285.09f), new(-24.47f, -1263.72f), new(-17.93f, -1261.20f),
        new(-16.31f, -1260.92f),
    };

    static void Walk(DistrictGround ground, string steps, int hz, bool reverse)
    {
        var walker = new WalkModel(ground, walkSteps: steps);
        var parked = new DriveModel();
        parked.Reset(Approach[0].X, Approach[0].Y, 0);
        int step = reverse ? -1 : 1, next = reverse ? Footway.Length - 1 : 0;
        walker.Arrive(parked, Footway[next], 0);
        next += step;
        for (int frame = 0; frame < 200 * hz; frame++)
        {
            var delta = Footway[next] - new Vector2(walker.X, walker.Z);
            if (delta.Length() < .12f)
            {
                next += step;
                if (next < 0 || next >= Footway.Length) break;
                continue;
            }
            float yaw = Atan2(delta.X, delta.Y) * 180 / PI;
            walker.Step(1f / hz, 1, 0, false, yaw - walker.Yaw, 0);
            if (walker.Surface != DriveSurfaceKind.Sidewalk || !ground.Contains(walker.X, walker.Z))
                throw new InvalidOperationException($"left footway at ({walker.X:F2}, {walker.Z:F2})");
        }
        if ((next >= 0 && next < Footway.Length) || !(walker.Distance > 299 && walker.Distance < 302))
            throw new InvalidOperationException($"missed footway waypoint {next} at {walker.Distance:F2} m");
        Console.WriteLine($"PASS  {hz} Hz {(reverse ? "uphill" : "downhill")} walk {walker.Distance:F2} m on sidewalk");
    }

    static void ApproachFurniture(DistrictGround ground, string steps, int hz)
    {
        var walker = new WalkModel(ground, walkSteps: steps);
        var parked = new DriveModel();
        parked.Reset(Approach[0].X, Approach[0].Y, 0);
        int lamps = 0, bins = 0;
        foreach (var post in ground.Obstacles)
        {
            if (post.X < -165 || post.X > -10 || post.Z < -1370 || post.Z > -1250) continue;
            if (post.HalfWidth == .182f && post.HalfLength == .182f) lamps++;
            else if (post.HalfWidth == .252f && post.HalfLength == .252f) bins++;
            else continue;
            // Local +Z points toward the street. Begin on the actual
            // footway, walk straight into the model, then walk back.
            Vector2 towardRoad = new(post.S, post.C);
            var start = new Vector2(post.X, post.Z) + towardRoad * 1.18f;
            walker.Arrive(parked, start, Atan2(post.S, post.C) * 180 / PI);
            if (walker.Surface != DriveSurfaceKind.Sidewalk)
                throw new InvalidOperationException($"missing footway by {start}");
            for (int i = 0; i < hz; i++)
            {
                walker.Step(1f / hz, -1, 0, false, 0, 0);
                if (DriveObstacle.Overlap(walker.Body, post, -.001f))
                    throw new InvalidOperationException($"entered fixture by {start}");
            }
            if (!DriveObstacle.Overlap(walker.Body, post, .025f))
                throw new InvalidOperationException($"missed fixture by {start}");
            for (int i = 0; i < hz && walker.Surface != DriveSurfaceKind.Sidewalk; i++)
                walker.Step(1f / hz, 1, 0, false, 0, 0);
            if (walker.Surface != DriveSurfaceKind.Sidewalk)
                throw new InvalidOperationException($"trapped by fixture at {start}");
        }
        if (lamps != 9 || bins != 1)
            throw new InvalidOperationException($"unexpected link furniture: {lamps} lamps, {bins} bins");
        Console.WriteLine($"PASS  {hz} Hz walk up to all {lamps} lamp posts and stop bin, then back to sidewalk");
    }

    sealed class EndCap : InvalidOperationException
    {
        public EndCap(string message) : base(message) { }
    }

    // Include both mirrors in a conservative 2.04 m-wide envelope. Use
    // the same oriented rectangle test as actual vehicle contacts.
    static float CheckGap(DriveModel car, DriveObstacle[] nearby, float gap)
    {
        var body = new DriveObstacle(car.X, car.Z, 1.02f, car.ContactHalfLength, car.Yaw);
        foreach (var wall in nearby)
        {
            if (!DriveObstacle.Overlap(body, wall, gap)) continue;
            if (DriveObstacle.Overlap(body, wall, .10f))
                throw new InvalidOperationException($"within 10 cm of box at ({wall.X:F2}, {wall.Z:F2})");
            float lo = .10f;
            for (int n = 0; n < 12; n++)
            {
                float mid = .5f * (lo + gap);
                if (DriveObstacle.Overlap(body, wall, mid)) gap = mid;
                else lo = mid;
            }
        }
        return gap;
    }

    static string Drive(DistrictGround ground, Vector2[] path, VehicleBody body, int hz, bool wet, Mode mode)
    {
        var car = new DriveModel();
        car.SetEnvironment(ground.Sample);
        car.SetObstacles(ground.Obstacles);
        car.Wetness = wet ? 1 : 0;
        var start = path[1] - path[0];
        car.Reset(path[0].X, path[0].Y, Atan2(start.X, start.Y) * 180 / PI);
        if (body != VehicleBody.Gt && !car.TrySwitchVehicle(body)) throw new Exception($"Cannot select {body} at rest");
        if (car.Body != body) throw new Exception("Vehicle switch failed");
        Vector2 Position() => new(car.X, car.Z);
        float dt = 1f / hz, rise = 0, peakGrade = 0, peakBank = 0, travelled = 0;
        int i = 1;
        var last = Position();
        // The full ground table stays active in the driving model. Broad-phase
        // the additional mirror test over the mapped connector and its joins.
        var nearby = Array.FindAll(ground.Obstacles, wall =>
        {
            float reach = wall.HalfLength + wall.HalfWidth;
            return wall.X + reach > -175 && wall.X - reach < 10 &&
                   wall.Z + reach > -1380 && wall.Z - reach < -1230;
        });
        float gap = 3f, remainder = 0, linkTop = 0, traversed = 0;
        XboxDriveInput keys = default;
        int nextPulse = 0;
        for (int frame = 0; frame < 400 * hz && i < path.Length; frame++)
        {
            bool slow = mode == Mode.Manoeuvre;
            bool onLink = i >= Approach.Length && i < path.Length - Exit.Length;
            float look = slow ? 4.7f : 3.5f + .42f * car.Speed;
            float yaw = car.Yaw * PI / 180;
            var forward = new Vector2(Sin(yaw), Cos(yaw));
            var rear = Position() - car.HalfWheelbase * forward;
            var along = Normalize(path[i] - path[i - 1]);
            float remaining = Dot(path[i] - rear, along);
            if (remaining < 0) { i++; frame--; continue; }
            if (remaining < look && i + 1 < path.Length) along = Normalize(path[i + 1] - path[i]);
            var target = path[i] + (look - remaining) * along - rear;
            float curvature = 2 * Dot(target, new(forward.Y, -forward.X)) / target.LengthSquared();
            float maxLock = slow && !car.IsSaloon ? .61f : car.SteeringLock(car.Speed);
            float turn = Math.Clamp(1.3f * Atan(2 * car.HalfWheelbase * curvature) / maxLock, -1f, 1f);
            // With 24° of inside lock, wind on the steering earlier at the
            // mapped hairpin. Hold D until the exit is about 15° ahead.
            float bend = Distance(Position(), new(-154.94f, -1331.26f));
            if (car.IsSaloon && bend < 9.5f && car.Yaw < 48) turn = 1;
            // Approach slowly. Use the straight stretches at typical residential
            // speed, and brake before the bend and the downhill junction.
            bool straight = onLink && Distance(rear, new(-154.94f, -1331.26f)) > 28 &&
                            Distance(rear, new(-16.97f, -1257.39f)) > 15;
            float error = (straight ? 7.15f : 3.85f) - car.Speed;
            float effort = 2.3f * error + .48f;
            float gas = slow ? 1 : Math.Clamp(effort, 0, 1);
            float brake = slow ? 0 : Math.Clamp(-effort, 0, 1);
            if (mode == Mode.Keyboard)
            {
                if (frame >= nextPulse)
                {
                    remainder += turn;
                    float key = Math.Clamp(Round(remainder), -1, 1);
                    remainder -= key;
                    keys = default(XboxDriveInput).WithKeyboard(error > .10f, error < -.55f, key < 0, key > 0, false);
                    nextPulse = frame + (hz + 9) / 10;
                }
                (gas, brake, turn) = (keys.Throttle, keys.Brake, keys.Steer);
            }
            float height = car.BodyHeight;
            car.Step(dt, gas, brake, turn, false, slow);
            if (onLink)
            {
                linkTop = Max(linkTop, car.Kph);
                traversed += Distance(Position(), last);
                gap = CheckGap(car, nearby, gap);
            }
            rise = Max(rise, Abs(car.BodyHeight - height));
            travelled += Distance(Position(), last); last = Position();
            var centre = ground.Sample(car.X, car.Z).Kind;
            float paving = car.SurfaceWeight(DriveSurfaceKind.Asphalt) + car.SurfaceWeight(DriveSurfaceKind.Cobble);
            if (car.TouchedObstacle || car.RestoredSafePose || car.Impact > 0 || !ground.Contains(car.X, car.Z))
                throw new InvalidOperationException($"collision or recovery at ({car.X:F2}, {car.Z:F2})");
            bool oldCap = Distance(Position(), new(-9.56f, -1357.52f)) < 4;
            if ((centre != DriveSurfaceKind.Asphalt && centre != DriveSurfaceKind.Cobble) || paving != 1)
            {
                string where = $"at ({car.X:F2}, {car.Z:F2}), centre {centre}, paved wheels {paving:P0}";
                if (oldCap) throw new EndCap(where);
                throw new InvalidOperationException("left paving " + where);
            }
            float fl = car.WheelHeight(0), fr = car.WheelHeight(1), rl = car.WheelHeight(2), rr = car.WheelHeight(3);
            peakGrade = Max(peakGrade, Abs((fl - rl) + (fr - rr)) / (4 * car.HalfWheelbase));
            peakBank = Max(peakBank, Abs((fr - fl) + (rr - rl)) / (4 * car.HalfTrack));
            float maxRise = Min(.045f, 2.7f / hz);
            if (oldCap && rise >= maxRise) throw new EndCap($"at ({car.X:F2}, {car.Z:F2}), step {rise*1000:F1} mm");
            if ((frame > hz * 3 / 2 && car.Speed < .2f) || !(rise < maxRise) ||
                peakGrade >= .18f || peakBank >= .13f)
                throw new InvalidOperationException($"at ({car.X:F2}, {car.Z:F2}): impact {car.Impact}, speed {car.Speed:F2}, " +
                                                    $"step {rise * 1000:F1} mm, grade {peakGrade:P1}, bank {peakBank:P1}");
        }
        if (i != path.Length || Distance(Position(), path[^1]) > 2)
            throw new InvalidOperationException($"ended at ({car.X:F2}, {car.Z:F2}), waypoint {i} of {path.Length}");
        if (!(traversed > 300 && traversed < 325) || (mode != Mode.Manoeuvre && linkTop < 23))
            throw new InvalidOperationException($"incomplete connector test: {traversed:F1} m, {linkTop:F1} km/h");
        return $"{travelled:F0} m, link {traversed:F1} m, link peak {linkTop:F1} km/h, clearance {gap:F3} m, " +
               $"peak grade {peakGrade:P1}, bank {peakBank:P1}, " +
               $"max frame step {rise * 1000:F1} mm";
    }
}
