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
        car.Wetness = args.Length == 1 ? 1 : 0;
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
        var direction = path[1] - path[0];
        car.Reset(path[0].X, path[0].Y, Atan2(direction.X, direction.Y) * 180 / PI);
        int i = 1;
        bool entered = false, passed = false;
        float rise = 0, gap = 0;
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
            if (slow) car.Step(1f / 60, 1, 0, turn, false, true);
            else car.Step(1f / 60, effort / 5.7f, -effort / 9.6f, turn, false);
            rise = Max(rise, Abs(car.BodyHeight - height));
            // A 14 cm curb used to lift the body by 8 cm in a single 60 Hz frame.
            if (car.Impact > 0 || (frame > 90 && car.Speed < .2f) || !(rise < .045f))
                throw new Exception($"{first} → {second} at {Position}, impact {car.Impact}, speed {car.Speed}, step {rise}");
            if (frame % 30 != 0) continue;
            string street = streets.Find(car.X, car.Z, car.Yaw, null).Name;
            entered |= street == first;
            passed |= entered && street == second;
            gap = Max(gap, map.Closest(car.X, car.Z).Gap);
        }
        if (!passed || gap < 100 || i != path.Length || Distance(Position, path[^1]) > 2 ||
            map.Closest(car.X, car.Z).Gap > 1 || car.SurfaceWeight(DriveSurfaceKind.Asphalt)
            + car.SurfaceWeight(DriveSurfaceKind.Cobble) != 1)
            throw new Exception($"Failed detour via {first} and {second}, ended at {Position}");
        Console.WriteLine($"PASS  {first} → {second}, {(slow ? "Shift + W" : "analogue")}, up to {gap:F1} m off route, max frame step {rise * 1000:F1} mm");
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
