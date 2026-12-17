using System;
using System.Collections.Generic;
using System.IO;
using System.Numerics;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

// Exercise the actual installed PG01 and the same movement and sight tests as free drive.
static class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly WalkModel Walk = new(Ground, walkSteps: File.ReadAllText(Data("WalkSteps.csv")));
    static readonly DriveModel Car = new();
    // The nine gate contacts are the last obstacle rows; earlier rows move with the terrain.
    static readonly DriveObstacle[] Walls = Ground.Obstacles[^9..];
    static Vector2 Centre(DriveObstacle b) => new(b.X, b.Z);
    static readonly Vector2 Gate = .5f * (Centre(Walls[5]) + Centre(Walls[6]));
    static readonly Vector2 Uphill = new(Walls[0].S, Walls[0].C);
    static readonly Vector2 Street = new(Walls[0].C, -Walls[0].S);

    static void Require(bool ok, string why)
    {
        if (!ok) throw new InvalidDataException(why);
    }

    static void CheckCamera()
    {
        using var source = JsonDocument.Parse(File.ReadAllText(Data("cluster.json")));
        var tops = source.RootElement.GetProperty("camera_tops_m");
        string ceilings = File.ReadAllText(Data("Overhangs.csv"));
        var live = new SightLine(Ground.Obstacles, null, ceilings, File.ReadAllText(Data("CameraTops.csv")));
        var plain = new SightLine(Ground.Obstacles, null, ceilings);
        for (int i = 0; i < Walls.Length; ++i)
        {
            var wall = Walls[i];
            var arm = .66f * new Vector2(wall.C, -wall.S);
            var a = Centre(wall) + arm;
            var b = Centre(wall) - arm;
            float top = tops[i].GetSingle();
            float Ray(SightLine sight, float y) => sight.CameraFraction(a.X, y, a.Y, b.X, y+.04f, b.Y);
            Require(Ray(live, top-.1f) < .5f && Ray(plain, top+.24f) < .5f &&
                    Ray(live, top+.24f) == 1, $"Mismatched low camera cap {i}");
        }
    }

    static Vector2 Feet => new(Walk.X, Walk.Z);

    static void Stride(int hz, Vector2 end, bool paved = false, int stopAt = -1)
    {
        Vector2 direction = Vector2.Normalize(end - Feet);
        float yaw = Atan2(direction.X, direction.Y) * 180 / PI;
        int frames = (int)(hz * (1 + Vector2.Distance(Feet, end) / 1.5f));
        for (int n = 0; n < frames; ++n)
        {
            bool forward = Vector2.Dot(end - Feet, direction) > .074f;
            if (!forward && Walk.Speed == 0) break;
            float y = Walk.GroundY;
            Walk.Step(1f / hz, forward ? 1 : 0, 0, false, yaw - Walk.Yaw, 0);
            Require(Abs(Walk.GroundY - y) < .03f, $"Step at {Feet}");
            Require(!paved || Walk.Surface == DriveSurfaceKind.Sidewalk, $"Off path at {Feet}");
            foreach (var box in Walls)
                Require(!DriveObstacle.Overlap(Walk.Body, box, -.0002f), $"Wall crossed at {Feet}");
        }
        if (stopAt >= 0)
            Require(DriveObstacle.Overlap(Walk.Body, Walls[stopAt], .003f), $"Missed wall {stopAt}");
        else
            Require(Vector2.Distance(Feet, end) < .055f, $"Walk stuck at {Feet} heading to {end}");
    }

    static void WalkBothWays(int hz)
    {
        var path = Gate + 1.45f * Street;
        var start = path - 7.7f * Uphill;
        Walk.Arrive(Car, start, 0);
        Stride(hz, path, true);
        // Enter, touch the open leaf, come back out and continue to the public path.
        var inside = Gate + .12f * Uphill - 1.78f * Street;
        Stride(hz, inside);
        Stride(hz, Gate - .89f * Street);
        Stride(hz, Gate - .89f * Street - Uphill, stopAt: 8);
        Stride(hz, inside);
        Stride(hz, path);
        var corner = path + 9.37f * Uphill;
        var footway = new Vector2(-39.6386f, -1924.306f);
        Stride(hz, corner, true);
        Stride(hz, footway, true);
        Stride(hz, corner, true);
        Stride(hz, path, true);
        var mid = Centre(Walls[1]);
        Stride(hz, mid + Street, true);
        Stride(hz, mid - Street, stopAt: 1);
        Stride(hz, mid + 1.45f * Street);
        Stride(hz, start, true);
        Console.WriteLine($"{hz} Hz: {Walk.Distance:F2} m on foot, gate, wall and path clear");
    }

    // These thin test rectangles follow the edges of the passable plots.
    // They are only for measuring clearance and never enter the simulation.
    static List<DriveObstacle> PlantBorders(JsonElement plots)
    {
        var edges = new List<DriveObstacle>();
        foreach (var plot in plots.EnumerateArray())
        {
            var corners = plot.GetProperty("corners_xz");
            Vector2 At(int i) => new(corners[i][0].GetSingle(), corners[i][1].GetSingle());
            Vector2 a = At(corners.GetArrayLength()-1);
            for (int i = 0; i < corners.GetArrayLength(); i++)
            {
                Vector2 b = At(i), mid = (a+b)*.5f, axis = b-a;
                edges.Add(new DriveObstacle(mid.X, mid.Y, .001f, axis.Length()*.5f,
                                            Atan2(axis.X, axis.Y)*180/PI));
                a = b;
            }
        }
        return edges;
    }

    // Driveable asphalt on the street side of this gate. All four wheels
    // must be supported and clear of the parked hatchback before using F.
    static void FromCar(int hz, bool crossover, bool trace)
    {
        Walk.Reset();
        var park = Gate + 4 * Street - 2.75f * Uphill;
        Car.SetEnvironment(Ground.Sample);
        Car.SetObstacles(Ground.Obstacles);
        Car.Reset(park.X, park.Y, Atan2(Uphill.X, Uphill.Y) * 180 / PI);
        if (Car.IsCrossover != crossover) Require(Car.TrySwitchVehicle(), "Switch at rest");
        var body = new DriveObstacle(Car.X, Car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, Car.Yaw);
        foreach (var other in Ground.Obstacles)
            Require(!DriveObstacle.Overlap(body, other, .1f), "Start obstructed");
        for (int i = 0; i < 4; ++i)
        {
            Vector2 hub = park + (i < 2 ? 1 : -1) * Car.HalfWheelbase * Uphill
                               + (i % 2 == 0 ? -1 : 1) * Car.HalfTrack * Street;
            Require(Ground.Sample(hub.X, hub.Y).Kind == DriveSurfaceKind.Asphalt, "Parking off road");
        }
        Require(Walk.TryExit(Car) && Walk.Surface == DriveSurfaceKind.Sidewalk, "Pavement exit blocked");
        var route = new List<Vector2> { Feet, Gate + 1.43f * Street };
        using var source = JsonDocument.Parse(File.ReadAllText(Data("cluster.json")));
        var borders = PlantBorders(source.RootElement.GetProperty("soft"));
        foreach (var p in source.RootElement.GetProperty("garden_path_xz").EnumerateArray())
            route.Add(new Vector2(p[0].GetSingle(), p[1].GetSingle()));
        // Follow the actual curve under analogue input. Aim a little ahead
        // of each turn and look down toward the last bed on arrival.
        int frame = 0;
        void Tick(Vector2 input, Vector2 look, float pitch)
        {
            float desired = Atan2(look.X, look.Y) * 180 / PI;
            float turn = IEEERemainder(desired - Walk.Yaw, 360);
            float delta = Math.Clamp(turn * 8, -120, 120) / hz;
            float yaw = (Walk.Yaw + delta) * PI / 180;
            var forward = new Vector2(Sin(yaw), Cos(yaw));
            var right = new Vector2(forward.Y, -forward.X);
            float y = Walk.GroundY;
            Walk.Step(1f/hz, Vector2.Dot(input, forward), Vector2.Dot(input, right), false,
                      delta, (pitch - Walk.Pitch) * 6 / hz);
            Require(Abs(y - Walk.GroundY) < .03f, $"Vertical jump at {Feet}");
            Require(Walk.Surface == DriveSurfaceKind.Sidewalk || Walk.Surface == DriveSurfaceKind.Grass,
                    $"Off the garden approach at {Feet}");
            foreach (var box in Walls)
                Require(!DriveObstacle.Overlap(Walk.Body, box, .0001f), $"Clipped a pier at {Feet}");
            foreach (var edge in borders)
                Require(!DriveObstacle.Overlap(Walk.Body, edge, .10f), $"Cut through a border at {Feet}");
            if (trace) Console.WriteLine($"{frame},{Car.X},{Car.Z},{Car.Yaw},{Walk.X},{Walk.EyeY},{Walk.Z},{Walk.Yaw},{Walk.Pitch}");
            frame++;
        }

        for (int trip = 0; trip < 2; ++trip)
        {
            for (int i = 1; i < route.Count; ++i)
            {
                int budget = 4*hz;
                while (Vector2.Distance(route[i], Feet) > .073f)
                {
                    Require(--budget > 0, $"Walk blocked near point {i} at {Feet}");
                    Vector2 aim = route[Math.Min(i+2, route.Count-1)] - Feet;
                    Tick(Vector2.Normalize(route[i] - Feet), aim, i >= route.Count-4 ? 29 : 17);
                }
            }
            var look = route[^1] - route[^2];
            for (int i = 0; i < hz; ++i) Tick(Vector2.Zero, look, 32);
            Require(Vector2.Distance(route[^1], Feet) < .06f, "Missed garden or return point");
            route.Reverse();
        }
        float total = Walk.Distance;
        Require(Walk.TryEnter(), "Return to car blocked");
        if (!trace) Console.WriteLine($"{hz} Hz {(crossover ? "Crossover" : "GT")}: garden visit {total:F2} m");
    }

    static void Main(string[] args)
    {
        if (args.Length == 1 && args[0] == "--trace")
        {
            FromCar(30, false, true);
            return;
        }
        foreach (int hz in new[] { 30, 60, 144 })
        {
            FromCar(hz, false, false);
            FromCar(hz, true, false);
        }
        Walk.Reset();
        CheckCamera();
        foreach (int hz in new[] { 30, 60, 144 }) WalkBothWays(hz);
        Console.WriteLine("PASS nine capped obstacles, including the hinged leaf");
    }
}
