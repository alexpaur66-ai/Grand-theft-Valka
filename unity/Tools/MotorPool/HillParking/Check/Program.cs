using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

// Compare identical input streams with and without the selected hill contacts.
// Both districts are private copies of the same installed PG01. No file is changed.
static class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly FreeDriveMap Map = new(File.ReadAllText(Data("Route.csv")));
    static readonly string Track = File.ReadAllText(Data("Track.csv"));
    static readonly string Lanes = File.ReadAllText(Data("Lanes.csv"));
    static readonly string Paths = File.ReadAllText(Data("Promenades.csv"));
    static readonly string Steps = File.ReadAllText(Data("WalkSteps.csv"));
    const float Dt = 1f / 60;

    static void Require(bool ok, string failure)
    {
        if (!ok) throw new InvalidDataException(failure);
    }

    static List<Vector4> Pass(DistrictGround ground, DriveObstacle bay, int direction,
                              bool onFoot, bool crossover, bool hard, ref float minimum)
    {
        var nose = new Vector2(bay.S, bay.C);
        var right = new Vector2(bay.C, -bay.S);
        var centre = new Vector2(bay.X, bay.Z);
        var line = Map.Closest(bay.X, bay.Z);
        float yaw = Atan2(nose.X, nose.Y) * (180 / PI) + (direction < 0 ? 180 : 0);
        // Use the local tangent through the reference point. The wet pass
        // starts 30 cm closer to the parked car. Hold full throttle throughout.
        var drive = new Vector2(line.X, line.Z) - (hard ? .30f : 0) * right - 6 * direction * nose;
        var feet = centre - 1.45f * right - 4 * direction * nose;
        var live = new StreetVehicles(new StreetTram(Track), ground, Lanes);
        var crowd = new StreetLife(Paths, ground, Track);
        var car = new DriveModel();
        car.SetEnvironment(ground.Sample);
        car.SetObstacles(ground.Obstacles);
        car.Reset(drive.X, drive.Y, yaw);
        if (crossover) Require(car.TrySwitchVehicle(), "Vehicle switch obstructed");
        car.Wetness = hard ? 1 : 0;
        car.SetMovingObstacles(live.Boxes);
        live.MakeRoom(car);
        crowd.Reset(car);
        var walk = new WalkModel(ground, live.Boxes, crowd.Boxes, Steps);
        if (onFoot) walk.Arrive(car, feet, yaw);
        var poses = new List<Vector4>();
        for (int frame = 0; frame < 8 * 60; ++frame)
        {
            live.Step(car, Dt, walk.Body);
            DriveObstacle actor;
            if (onFoot)
            {
                walk.Step(Dt, 1, 0, hard, 0, 0);
                actor = walk.Body;
                poses.Add(new Vector4(walk.X, walk.GroundY, walk.Z, walk.Yaw));
                Require(walk.Surface == DriveSurfaceKind.Sidewalk, "Left the pavement");
            }
            else
            {
                car.Step(Dt, 1, 0, 0, false);
                actor = new DriveObstacle(car.X, car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, car.Yaw);
                poses.Add(new Vector4(car.X, car.BodyHeight, car.Z, car.Yaw));
                Require(!car.TouchedObstacle && !car.RestoredSafePose && car.Impact == 0, "Drive contact");
                Require(car.SurfaceWeight(DriveSurfaceKind.Asphalt) == 1, "Tyre left asphalt");
            }
            crowd.Step(car, Dt, walk.Body);
            foreach (var other in crowd.Boxes)
                Require(!DriveObstacle.Overlap(actor, other, 0), "Resident overlap");
            var p = new Vector2(actor.X, actor.Z);
            float spread = actor.HalfWidth * Abs(actor.C * bay.C + actor.S * bay.S)
                         + actor.HalfLength * Abs(actor.S * bay.C - actor.C * bay.S);
            float gap = (onFoot ? -1 : 1) * Vector2.Dot(p - centre, right) - bay.HalfWidth - spread;
            minimum = Min(minimum, gap);
            Require(gap > .05f, $"Insufficient gap {gap:F4} at {line.Station:F2} m");
            float progress = direction * Vector2.Dot(p - (onFoot ? feet : drive), nose);
            if (progress >= (onFoot ? 8 : 12)) return poses;
        }
        throw new InvalidDataException($"Blocked at {line.Station:F2} m");
    }

    static void Main()
    {
        var data = File.ReadAllBytes(Data("Ground.bytes"));
        var before = new DistrictGround(data);
        var after = new DistrictGround(data);
        using var report = JsonDocument.Parse(File.ReadAllText(Data("report.json")));
        var boxes = new List<DriveObstacle>();
        foreach (var row in report.RootElement.GetProperty("fleet_rows_pg01").EnumerateArray())
        {
            var b = row.EnumerateArray().Select(x => x.GetSingle()).ToArray();
            var wanted = new DriveObstacle(b[0], b[1], b[2], b[3], b[4]);
            int index = Enumerable.Range(0, before.Obstacles.Length).Single(i => before.Obstacles[i].Equals(wanted));
            before.Obstacles[index] = default; // Empty slot, like an inactive traffic box.
            boxes.Add(wanted);
        }
        Require(boxes.Count > 0, "No hill bays");
        int frames = 0, runs = 0;
        foreach (var box in boxes)
        {
            float driving = float.PositiveInfinity, walking = float.PositiveInfinity;
            foreach (int direction in new[] { -1, 1 })
            foreach (bool hard in new[] { false, true })
            foreach (var mode in new[] { (true, false), (false, false), (false, true) })
            {
                var (foot, cross) = mode;
                ref float gap = ref (foot ? ref walking : ref driving);
                var clear = Pass(before, box, direction, foot, cross, hard, ref gap);
                var full = Pass(after, box, direction, foot, cross, hard, ref gap);
                Require(full.SequenceEqual(clear), $"Changed {(foot ? "walk" : "drive")} at {box.X}, {box.Z}");
                frames += full.Count;
                ++runs;
            }
            Console.WriteLine($"{Map.Closest(box.X, box.Z).Station:F2} m, minimum side gap driving {driving:F3} m, walking {walking:F3} m");
        }
        Console.WriteLine($"PASS  {runs} paired passes, {frames} identical frames, both directions, GT and crossover, walk and sprint");
    }
}
