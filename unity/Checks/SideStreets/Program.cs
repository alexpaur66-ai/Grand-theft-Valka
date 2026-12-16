using System;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;
using static System.Numerics.Vector2;

// Detours through the baked district with all its static obstacles, including
// parked vehicles. Waypoints are steering targets in XZ metres, adapted from
// Tools/Smichov/data/roads.json (© OpenStreetMap contributors, ODbL 1.0).
static class SideStreets
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static readonly FreeDriveMap map = new(File.ReadAllText(Data("Route.csv")));
    static readonly StreetNames streets = new(File.ReadAllText(Data("Streets.txt")));
    static readonly DriveModel car = new();
    static Vector2 Position => new(car.X, car.Z);
    static Vector2 Route(float s) => new(map.At(s).X, map.At(s).Z);

    static int Main(string[] args)
    {
        if (args.Length > 1 || (args.Length == 1 && args[0] != "--wet"))
        {
            Console.Error.WriteLine("Usage: SideStreets [--wet]");
            return 2;
        }
        bool shower = args.Length == 1;
        car.Wetness = shower ? 1 : 0;
        var ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
        car.SetEnvironment(ground.Sample);
        car.SetObstacles(ground.Obstacles);

        // Steer south of the parked pair by Radlická and west of the pair on K Závěrce.
        BothWays("Stroupežnického", "Karla Engliše",
            Route(40), Route(84), new(-86, -12), new(-73, -85), new(-52, -203),
            new(-146, -222.6f), new(-169, -227), Route(435), Route(470));
        BothWays("Kroupova", "K Závěrce",
            Route(2600), Route(2644), new(-261, -1849), new(-299, -1825), new(-340, -1799),
            new(-356, -1787), new(-359, -1784), new(-353, -1781), new(-280, -1752),
            new(-211, -1725), new(-188, -1721), new(-149, -1722), new(-133, -1719),
            new(-120, -1713), new(-109, -1701), new(-103, -1685), new(-103, -1673),
            new(-105, -1660), new(-132, -1611), new(-143, -1598), new(-158, -1581),
            Route(map.Length), Route(3174), Route(3150));

        CheckCorridor("Ostrovského / Nádražní / Za Ženskými domovy", shower, ground,
            new(-54.76f, -337.07f), new(-28.64f, -332.78f), new(-5.27f, -330.37f),
            new(3.04f, -329.14f), new(126.13f, -304.43f), new(129.59f, -305.2f),
            new(135.73f, -308.26f), new(148.41f, -319.75f), new(179.52f, -385.05f),
            new(145.72f, -393.86f), new(126.14f, -397.88f), new(42.6f, -416.27f),
            new(36.65f, -416.84f), new(33, -416.46f), new(21.94f, -413.41f), new(-12.13f, -420.29f));
        CheckCorridor("Na Konvářce", shower, ground,
            Route(2427), new(-18.85f, -1996.56f), new(-10.21f, -2018.4f),
            new(.55f, -2037.55f), new(26.29f, -2080.08f), new(40.12f, -2112.07f),
            new(45.69f, -2133.14f), new(46, -2136));

        PavementConnections(ground);
        SouthCourt.Run(ground, shower);
        RoadArrivalWalks(ground);
        OncomingEstate(ground);

        foreach (int hz in new[] { 12, 15, 30, 60, 120, 240 }) Curb(hz);
        if (car.Wetness > 0) Console.WriteLine("PASS  Full shower, both detours at 60 Hz and curb return at six frame rates");
        return 0;
    }

    static void BothWays(string first, string second, params Vector2[] path)
    {
        Detour(first, second, path, false);
        Detour(first, second, path, true);
        Array.Reverse(path);
        Detour(second, first, path, false);
        Detour(second, first, path, true);
    }

    static void Detour(string first, string second, Vector2[] path, bool slow)
    {
        bool entered = false, passed = false;
        float gap = 0;
        float rise = Follow($"{first} → {second}", path, slow, frame =>
        {
            if (frame % 30 != 0) return;
            string street = streets.Find(car.X, car.Z, car.Yaw, null).Name;
            entered |= street == first;
            passed |= entered && street == second;
            gap = Max(gap, map.Closest(car.X, car.Z).Gap);
        });
        if (!passed || gap < 100 || map.Closest(car.X, car.Z).Gap > 1 ||
            car.SurfaceWeight(DriveSurfaceKind.Asphalt) + car.SurfaceWeight(DriveSurfaceKind.Cobble) != 1)
            throw new Exception($"Failed detour via {first} and {second}, ended at {Position}");
        Console.WriteLine($"PASS  {first} → {second}, {(slow ? "Shift + W" : "analogue")}, up to {gap:F1} m off route, max frame step {rise * 1000:F1} mm");
    }

    static void CheckCorridor(string name, bool shower, DistrictGround ground, params Vector2[] path)
    {
        foreach (string direction in new[] { "out", "back" })
        {
            car.Wetness = ShowerField.Ramp(0, shower, 1f / 60);
            float peakGrade = 0, peakBank = 0;
            float rise = Follow(name, path, true, _ =>
            {
                var centre = ground.Sample(car.X, car.Z).Kind;
                float paving = car.SurfaceWeight(DriveSurfaceKind.Asphalt) + car.SurfaceWeight(DriveSurfaceKind.Cobble);
                if ((centre != DriveSurfaceKind.Asphalt && centre != DriveSurfaceKind.Cobble) ||
                    paving != 1 || FreeDriveMap.NeedsRecovery(car.X, car.Z, false))
                    throw new Exception($"{name} {direction} at {Position}: centre {centre}, paved wheel fraction {paving}");

                float fl = car.WheelHeight(0), fr = car.WheelHeight(1);
                float rl = car.WheelHeight(2), rr = car.WheelHeight(3);
                peakGrade = Max(peakGrade, Abs((fl - rl) + (fr - rr)) / (4 * DriveModel.Axle));
                peakBank = Max(peakBank, Abs((fr - fl) + (rr - rl)) / (4 * DriveModel.Track));
                if (peakGrade >= .18f || peakBank >= .13f)
                    throw new Exception($"{name} {direction} at {Position}: grade {peakGrade:P1}, bank {peakBank:P1}");
                // Advance the F3 rain fade for the next driving frame.
                car.Wetness = ShowerField.Ramp(car.Wetness, shower, 1f / 60);
            });
            if (car.Wetness != (shower ? 1 : 0))
                throw new Exception($"{name} {direction} ended at unexpected wetness {car.Wetness}");
            Console.WriteLine($"PASS  {name} {direction}, {(shower ? "shower" : "dry")}, peak grade {peakGrade:P1}, bank {peakBank:P1}, max frame step {rise * 1000:F1} mm");
            Array.Reverse(path);
        }
    }

    static void OncomingEstate(DistrictGround ground)
    {
        // From Tools/Smichov/data/terminal.json, drive east on the
        // two-way section of Za Ženskými domovy and turn north on
        // Nádražní, about 1.55 m right of each mapped centreline.
        Vector2[] path =
        {
            new(129, -398.7f), new(146.11f, -395.36f), new(175.08f, -387.81f),
            new(180.5f, -385.7f), new(178.33f, -378.96f),
            new(149.81f, -319.08f)
        };
        // Vary the departure time to meet the estate on either side of the bend.
        const int stationLane = 6;
        foreach (int delay in new[] { 6, 7, 8, 15, 16, 17 })
        {
            var vehicles = new StreetVehicles(new StreetTram(File.ReadAllText(Data("Track.csv"))),
                                              ground, File.ReadAllText(Data("Lanes.csv")));
            car.SetMovingObstacles(vehicles.Boxes);
            float closest = float.MaxValue;
            Follow($"Terminal oncoming, {delay} s", path, true, _ =>
            {
                var estate = vehicles.Traffic.Boxes[stationLane];
                float distance = Distance(Position, new(estate.X, estate.Z));
                // Even parallel cars need both half-widths plus room to pass.
                if (distance < DriveModel.HalfWidth + estate.HalfWidth + .2f)
                    throw new Exception($"Oncoming squeeze after {delay} s, centres {distance:F2} m apart at {Position}");
                closest = Min(closest, distance);
                if (car.SurfaceWeight(DriveSurfaceKind.Asphalt) != 1)
                    throw new Exception($"Oncoming pass left the road at {Position}");
            }, vehicles, delay);
            if (closest > 5) throw new Exception($"Missed the oncoming estate after {delay} s");
            Console.WriteLine($"PASS  Oncoming estate, {delay} s delay, centres {closest:F2} m apart");
        }
        car.SetMovingObstacles(null);
    }

    static void PavementConnections(DistrictGround ground)
    {
        // Check physical joins at 10 cm intervals. Use a metre-wide strip
        // on the public walks and narrower probes for the private paths.
        void Check(Vector2 pavement, Vector2 path, int halfWidthDm = 5)
        {
            var along = Normalize(path - pavement);
            var across = new Vector2(-along.Y, along.X);
            int steps = (int)Ceiling(10 * Distance(path, pavement));
            for (int i = 0; i <= steps; i++)
            for (int j = -halfWidthDm; j <= halfWidthDm; j++)
            {
                var p = Lerp(pavement, path, i / (float)steps) + j * .1f * across;
                var surface = ground.Sample(p.X, p.Y).Kind;
                if (surface != DriveSurfaceKind.Sidewalk)
                    throw new Exception($"Footway to {path} meets {surface} at {p}");
            }
        }
        Check(new(-101.55f, -351.04f), new(-100.94f, -354.78f));
        Check(new(-81.41f, -346.97f), new(-80.72f, -350.84f));
        Check(new(-61.51f, -342.94f), new(-60.80f, -347.00f));
        Console.WriteLine("PASS  All three north court paths meet Ostrovského on continuous paving");
        Check(new(-6.91f, -2011.79f), new(-6.28f, -2011.54f), 3);
        Check(new(-2.87f, -2020.57f), new(-2.00f, -2020.19f), 3);
        Check(new(-18.21f, -2007.05f), new(-20.75f, -2008.10f), 10);
        Console.WriteLine("PASS  Na Konvářce pavement reaches the villa paths and garage apron");
    }

    static void RoadArrivalWalks(DistrictGround ground)
    {
        // Leave the GT on the service lane, then walk along the middle island
        // beneath the shelter, following the mapped sidewalk toward its NE end.
        car.Reset(15.31f, -393.22f, 80);
        var walk = new WalkModel(ground);
        if (!walk.TryExit(car)) throw new Exception("Blocked door at Na Knížecí");

        void WalkTo(Vector2 target, bool stayOnPavement)
        {
            for (int frame = 0; frame < 60 * 30; frame++)
            {
                var delta = target - new Vector2(walk.X, walk.Z);
                if (delta.Length() < .15f) return;
                float yaw = Atan2(delta.X, delta.Y) * 180 / PI;
                walk.Step(1f / 60, 1, 0, false, yaw - walk.Yaw, 0);
                if (walk.Surface == DriveSurfaceKind.Grass || walk.Surface == DriveSurfaceKind.Gravel ||
                    (stayOnPavement && walk.Surface != DriveSurfaceKind.Sidewalk))
                    throw new Exception($"Walk toward {target} at ({walk.X:F2}, {walk.Z:F2}): {walk.Surface}");
            }
            throw new Exception($"Walk blocked at ({walk.X:F2}, {walk.Z:F2}) heading to {target}");
        }

        WalkTo(new(14.29f, -390.05f), false);
        WalkTo(new(21.86f, -388.5f), true);
        WalkTo(new(32.62f, -380.84f), true);
        WalkTo(new(57, -361.72f), true);
        Console.WriteLine($"PASS  Na Knížecí, door to middle island, {walk.Distance:F1} m on foot");

        void LeaveGT(float x, float z, float heading, bool crossBehind)
        {
            car.Reset(x, z, heading);
            walk = new WalkModel(ground);
            if (!walk.TryExit(car)) throw new Exception($"Blocked GT door at {Position}");
            if (!crossBehind) return;
            var side = new Vector2(walk.X, walk.Z) - Position;
            var rear = Position + new Vector2(-side.Y, side.X) * 2;
            WalkTo(rear + side, false);
            WalkTo(rear - side, false);
        }

        foreach (float heading in new[] { -102f, 78f })
        {
            // Terminal approach on Za Ženskými domovy. Follow terminal.json.
            LeaveGT(22.984543f, -413.69806f, heading, crossBehind: heading < 0);
            WalkTo(new(25.127f, -405.929f), false);
            WalkTo(new(27.24f, -405.35f), true);
            WalkTo(new(36.46f, -399.03f), true);
            WalkTo(new(46.25f, -391.76f), true);
            WalkTo(new(48.363f, -392.332f), true);
            Console.WriteLine($"PASS  Na Knížecí pin to metro entrance and bus stop, {walk.Distance:F1} m on foot");

            // Domovy/sources.json, footway 377460101 to the mapped main entrance.
            LeaveGT(-82.955695f, -342.868696f, heading, crossBehind: heading > 0);
            WalkTo(new(-81.44f, -347.2f), false);
            WalkTo(new(-80.91f, -349.77f), true);
            WalkTo(new(-80.28f, -353.31f), true);
            WalkTo(new(-76.67f, -373.34f), true);
            if (Distance(new(walk.X, walk.Z), new(-76.58f, -373.87f)) > .7f)
                throw new Exception("Missed main entrance of Ženské domovy");
            Console.WriteLine($"PASS  Ostrovského to Ženské domovy, {walk.Distance:F1} m on foot");
        }

        // At the southern bend, take the pavement on the driver's side and return.
        foreach (float side in new[] { 1f, -1f })
        {
            LeaveGT(26.29f, -2080.08f, side > 0 ? 154 : -26, crossBehind: false);
            var door = new Vector2(walk.X, walk.Z);
            var curb = Position + side * new Vector2(3.55f, 1.8f);
            WalkTo(curb, false);
            WalkTo(Position + new Vector2(5, -11.57f) + side * new Vector2(3.70f, 1.60f), true);
            WalkTo(curb, true);
            WalkTo(door, false);
            float distance = walk.Distance;
            if (!walk.TryEnter()) throw new Exception("Cannot return to GT at Na Konvářce south");
            Console.WriteLine($"PASS  Na Konvářce south, {distance:F1} m on foot and back in the GT");
        }
    }

    static float Follow(string name, Vector2[] path, bool slow, Action<int> observe,
                        StreetVehicles vehicles = null, int delay = 0)
    {
        var direction = path[1] - path[0];
        car.Reset(path[0].X, path[0].Y, Atan2(direction.X, direction.Y) * 180 / PI);
        if (vehicles != null)
        {
            vehicles.MakeRoom(car);
            for (int tick = 0; tick < delay * 60; tick++) vehicles.Step(car, 1f / 60);
        }
        int i = 1;
        float rise = 0;
        for (int frame = 0; frame < 300 * 60 && i < path.Length; frame++)
        {
            // Pure pursuit from the rear axle, aiming 4.7 m ahead.
            const float look = 4.7f;
            float yaw = car.Yaw * PI / 180;
            var forward = new Vector2(Sin(yaw), Cos(yaw));
            var rear = Position - DriveModel.Axle * forward;
            var along = Normalize(path[i] - path[i - 1]);
            float remaining = Dot(path[i] - rear, along);
            if (remaining < 0) { i++; continue; }
            if (remaining < look && i + 1 < path.Length) along = Normalize(path[i + 1] - path[i]);
            var target = path[i] + (look - remaining) * along - rear;
            float curvature = 2 * Dot(target, new(forward.Y, -forward.X)) / target.LengthSquared();
            float turn = 1.3f * Atan(2 * DriveModel.Axle * curvature) / .61f;
            float effort = 2.5f * (3 - car.Speed) + .48f;
            float height = car.BodyHeight;
            vehicles?.Step(car, 1f / 60);
            if (slow) car.Step(1f / 60, 1, 0, turn, false, true);
            else car.Step(1f / 60, effort / 5.7f, -effort / 9.6f, turn, false);
            rise = Max(rise, Abs(car.BodyHeight - height));
            // A 14 cm curb used to lift the body by 8 cm in a single 60 Hz frame.
            if (car.Impact > 0 || (frame > 90 && car.Speed < .2f) || !(rise < .045f))
                throw new Exception($"{name} at {Position}, impact {car.Impact}, speed {car.Speed}, step {rise}");
            observe(frame);
        }
        if (i != path.Length || Distance(Position, path[^1]) > 2)
            throw new Exception($"{name} ended at {Position}, expected {path[^1]}");
        return rise;
    }

    static void Curb(int hz)
    {
        // Heading east on Pod Závěrkou, climb with the right side and back out uphill.
        car.Reset(-24, -1806, 89);
        float rise = 0;
        // At higher frame rates the step must shrink with the frame interval.
        float maxRise = Min(.065f, 2.8f / hz);
        void Step(float gas, float brake, bool hold)
        {
            float height = car.BodyHeight;
            car.Step(1f / hz, gas, brake, 0, hold);
            rise = Max(rise, car.BodyHeight - height);
            if (car.Impact > 0 || car.SurfaceWeight(DriveSurfaceKind.Grass) > 0 || !(rise < maxRise))
                throw new Exception($"Pod Závěrkou at {hz} Hz, {Position}, impact {car.Impact}, rise {rise}");
        }
        for (int i = 0; i < 5 * hz && car.SurfaceWeight(DriveSurfaceKind.Sidewalk) < .5f; i++)
            Step(.3f, 0, false);
        for (int i = 0; i < hz / 2; i++) Step(0, 1, false);
        for (int i = 0; i < 2 * hz; i++) Step(0, 0, true);
        if (car.Speed != 0 || car.SurfaceWeight(DriveSurfaceKind.Sidewalk) != .5f)
            throw new Exception($"Could not stop astride the curb at {hz} Hz");
        for (int i = 0; i < 10 * hz && car.X > -20; i++) Step(0, .45f, false);
        for (int i = 0; i < 2 * hz; i++) Step(0, 0, true);
        if (car.X > -20 || car.Speed != 0 || car.SurfaceWeight(DriveSurfaceKind.Asphalt) != 1)
            throw new Exception($"Could not reverse onto the street at {hz} Hz");
        Console.WriteLine($"PASS  Pod Závěrkou curb and return at {hz} Hz, max frame rise {rise * 1000:F1} mm");
    }
}
