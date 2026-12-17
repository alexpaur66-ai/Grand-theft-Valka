using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;
using static System.Numerics.Vector2;

// Drive the one-way Franty Kocourka → Pod Kesnerkou → Ke Koulce passage in both
// original cars. Waypoints: Tools/Smichov/data/roads.json and link-path.csv
// (© OpenStreetMap contributors, ODbL 1.0). Same pure-pursuit driver and limits as
// unity/Checks/SideStreets. Usage: Replay <Ground.bytes> [--expect-gap]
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

    static int Main(string[] args)
    {
        if (args.Length < 1 || args.Length > 2 || (args.Length == 2 && args[1] != "--expect-gap"))
        {
            Console.Error.WriteLine("Usage: Replay <Ground.bytes> [--expect-gap]");
            return 2;
        }
        var ground = new DistrictGround(File.ReadAllBytes(args[0]));
        var path = new List<Vector2>(Approach);
        var link = File.ReadAllLines(Path.Combine(AppContext.BaseDirectory, "link-path.csv"));
        for (int i = 2; i < link.Length; i += 2)   // every 4 m; the first row repeats the stub end
        {
            var c = link[i].Split(',');
            path.Add(new(float.Parse(c[1], CultureInfo.InvariantCulture), float.Parse(c[2], CultureInfo.InvariantCulture)));
        }
        path.AddRange(Exit);
        var points = path.ToArray();
        bool expectGap = args.Length == 2;
        int failures = 0;
        foreach (bool crossover in new[] { false, true })
        foreach (int hz in new[] { 30, 60, 144 })
        foreach (bool wet in new[] { false, true })
        {
            if (hz != 60 && wet) continue;
            string name = $"{(crossover ? "crossover" : "GT")} {hz} Hz {(wet ? "wet" : "dry")}";
            try
            {
                var r = Drive(ground, points, crossover, hz, wet);
                if (expectGap) { Console.WriteLine($"FAIL  {name}: expected the shipped ground to stop the passage"); failures++; }
                else Console.WriteLine($"PASS  {name}: {r}");
            }
            catch (Exception e) when (e is InvalidOperationException)
            {
                if (expectGap) Console.WriteLine($"PASS  {name} stops on shipped ground: {e.Message}");
                else { Console.WriteLine($"FAIL  {name}: {e.Message}"); failures++; }
            }
        }
        return failures == 0 ? 0 : 1;
    }

    static string Drive(DistrictGround ground, Vector2[] path, bool crossover, int hz, bool wet)
    {
        var car = new DriveModel();
        car.SetEnvironment(ground.Sample);
        car.SetObstacles(ground.Obstacles);
        car.Wetness = wet ? 1 : 0;
        var start = path[1] - path[0];
        car.Reset(path[0].X, path[0].Y, Atan2(start.X, start.Y) * 180 / PI);
        if (crossover && !car.TrySwitchVehicle()) throw new Exception("Could not switch to the crossover at rest");
        if (car.IsCrossover != crossover) throw new Exception("Vehicle switch failed");
        Vector2 Position() => new(car.X, car.Z);
        float dt = 1f / hz, rise = 0, peakGrade = 0, peakBank = 0, travelled = 0, top = 0;
        int i = 1;
        var last = Position();
        for (int frame = 0; frame < 400 * hz && i < path.Length; frame++)
        {
            const float look = 4.7f;
            float yaw = car.Yaw * PI / 180;
            var forward = new Vector2(Sin(yaw), Cos(yaw));
            var rear = Position() - car.HalfWheelbase * forward;
            var along = Normalize(path[i] - path[i - 1]);
            float remaining = Dot(path[i] - rear, along);
            if (remaining < 0) { i++; frame--; continue; }
            if (remaining < look && i + 1 < path.Length) along = Normalize(path[i + 1] - path[i]);
            var target = path[i] + (look - remaining) * along - rear;
            float curvature = 2 * Dot(target, new(forward.Y, -forward.X)) / target.LengthSquared();
            float turn = 1.3f * Atan(2 * car.HalfWheelbase * curvature) / .61f;
            float height = car.BodyHeight;
            car.Step(dt, 1, 0, turn, false, true);          // manoeuvre pedal: low speed
            rise = Max(rise, Abs(car.BodyHeight - height));
            travelled += Distance(Position(), last); last = Position();
            top = Max(top, Abs(car.Speed));
            var centre = ground.Sample(car.X, car.Z).Kind;
            float paving = car.SurfaceWeight(DriveSurfaceKind.Asphalt) + car.SurfaceWeight(DriveSurfaceKind.Cobble);
            if ((centre != DriveSurfaceKind.Asphalt && centre != DriveSurfaceKind.Cobble) || paving != 1)
                throw new InvalidOperationException($"left paving at ({car.X:F2}, {car.Z:F2}), centre {centre}, paved wheels {paving:P0}");
            float fl = car.WheelHeight(0), fr = car.WheelHeight(1), rl = car.WheelHeight(2), rr = car.WheelHeight(3);
            peakGrade = Max(peakGrade, Abs((fl - rl) + (fr - rr)) / (4 * car.HalfWheelbase));
            peakBank = Max(peakBank, Abs((fr - fl) + (rr - rl)) / (4 * car.HalfTrack));
            float maxRise = Min(.045f, 2.7f / hz);
            if (car.Impact > 0 || (frame > hz * 3 / 2 && car.Speed < .2f) || !(rise < maxRise) ||
                peakGrade >= .18f || peakBank >= .13f)
                throw new InvalidOperationException($"at ({car.X:F2}, {car.Z:F2}): impact {car.Impact}, speed {car.Speed:F2}, " +
                                                    $"step {rise * 1000:F1} mm, grade {peakGrade:P1}, bank {peakBank:P1}");
        }
        if (i != path.Length || Distance(Position(), path[^1]) > 2)
            throw new InvalidOperationException($"ended at ({car.X:F2}, {car.Z:F2}), waypoint {i} of {path.Length}");
        return $"{travelled:F0} m, top {top * 3.6f:F1} km/h, peak grade {peakGrade:P1}, bank {peakBank:P1}, " +
               $"max frame step {rise * 1000:F1} mm";
    }
}
