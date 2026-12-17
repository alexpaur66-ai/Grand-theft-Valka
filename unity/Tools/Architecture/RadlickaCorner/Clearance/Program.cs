using System;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;
using static System.MathF;

class Radlicka
{
    const string R = "unity/Assets/PragueDrive/Resources/";
    static readonly DistrictGround ground = new(File.ReadAllBytes(R + "Smichov/Ground.bytes"));
    static readonly FreeDriveMap map = new(File.ReadAllText(R + "Smichov/Route.csv"));
    static readonly string steps = File.ReadAllText(R + "Smichov/WalkSteps.csv");
    static readonly string track = File.ReadAllText(R + "Transit/Track.csv");
    static readonly StreetLife crowd = new(File.ReadAllText(R + "Crowd/Promenades.csv"), ground, track);
    static readonly StreetVehicles live = new(new StreetTram(track), ground, File.ReadAllText(R + "Traffic/Lanes.csv"));
    static readonly DriveObstacle saloon = ground.Obstacles.Single(b => b.X == -192.801f && b.Z == -73.386f);
    static readonly Vector2 nose = new(saloon.S, saloon.C), right = new(saloon.C, -saloon.S), at = new(saloon.X, saloon.Z);
    static readonly float heading = Atan2(nose.X, nose.Y) * (180f / PI);
    static void Require(bool test, string what) { if (!test) throw new Exception(what); }
    static DriveModel Setup(bool cross = false)
    {
        var car = new DriveModel();
        var origin = map.Starts[0];
        car.SetEnvironment(ground.Sample);
        car.SetObstacles(ground.Obstacles);
        car.SetMovingObstacles(live.Boxes);
        car.Reset(origin.X, origin.Z, origin.Yaw);
        if (cross) Require(car.TrySwitchVehicle(), "switch");
        live.MakeRoom(car);
        crowd.Reset(car);
        return car;
    }
    // The live walking solver starts 4 m before the bay and follows one straight input.
    static void Walk(int dir, int hz, bool sprint, float side, float wait)
    {
        var car = Setup();
        for (int i = 0; i < wait * 30; i++) crowd.Step(car, 1f / 30);
        var walk = new WalkModel(ground, live.Boxes, crowd.Boxes, steps);
        var start = at + side * right - 4 * dir * nose;
        walk.Arrive(car, start, heading + (dir < 0 ? 180 : 0));
        float dt = 1f / hz, forward = 0, minGap = 100, clearance = 100, drift = 0;
        int j = 0;
        while (forward < 8 && j++ < hz * 9)
        {
            live.Step(car, dt, walk.Body);
            walk.Step(dt, 1, 0, sprint, 0, 0);
            crowd.Step(car, dt, walk.Body);
            var p = new Vector2(walk.X, walk.Z);
            float width = walk.Body.HalfWidth;
            forward = dir * Vector2.Dot(p - start, nose);
            drift = Max(drift, Abs(Vector2.Dot(p - start, right)));
            minGap = Min(minGap, Vector2.Dot(p - at, right) - saloon.HalfWidth - width * (Abs(saloon.C) + Abs(saloon.S)));
            Require(walk.Surface == DriveSurfaceKind.Sidewalk, $"off sidewalk {walk.X},{walk.Z}");
            foreach (var actor in crowd.Boxes) if (actor.HalfWidth > 0)
                    clearance = Min(clearance, Max(Abs(actor.X - walk.X) - actor.HalfWidth, Abs(actor.Z - walk.Z) - actor.HalfLength) - width);
        }
        Console.WriteLine($"walk {dir} {hz} Hz sprint={sprint} delay={wait} shift={side}: {forward:F3} m, max side drift {drift:F5}, parked side pad {minGap:F4}, crowd margin {clearance:F4}");
        Require(forward >= 8 && drift < .02f && minGap > .05f && clearance >= -.001f, "walking");
    }
    // Start 8 m back, with the active body on the carriageway at full rain grip reduction.
    static void Drive(int dir, int hz, bool cross)
    {
        var car = Setup(cross);
        var start = at - 4 * right - 8 * dir * nose;
        car.Reset(start.X, start.Y, heading + (dir < 0 ? 180 : 0)); live.MakeRoom(car);
        car.Wetness = 1;
        float dt = 1f / hz, travelled = 0, minGap = 100;
        for (int j = 0; j < hz * 9 && travelled < 16; j++)
        {
            live.Step(car, dt);
            car.Step(dt, 1, 0, 0, false);
            crowd.Step(car, dt);
            var p = new Vector2(car.X, car.Z);
            float delta = (car.Yaw - heading) * PI / 180;
            minGap = Min(minGap, -Vector2.Dot(p - at, right) - saloon.HalfWidth - Abs(Cos(delta)) * DriveModel.HalfWidth - Abs(Sin(delta)) * DriveModel.HalfLength);
            travelled = dir * Vector2.Dot(p - start, nose);
            Require(car.SurfaceWeight(DriveSurfaceKind.Asphalt) == 1, "drive off asphalt");
            Require(!car.TouchedObstacle && !car.RestoredSafePose && car.Impact == 0, "drive contact");
        }
        Console.WriteLine($"drive {dir} {hz} Hz crossover={cross}: {travelled:F3} m asphalt {car.SurfaceWeight(DriveSurfaceKind.Asphalt):F2}, minimum lateral pad {minGap:F3}");
        Require(travelled >= 16 && minGap > 1f, "drive");
    }
    static void Main()
    {
        foreach (int dir in new[] { -1, 1 }) foreach (int hz in new[] { 30, 60, 144 })
            {
                Walk(dir, hz, false, 1.45f, 0);
                Walk(dir, hz, true, 1.45f, 2);
                Drive(dir, hz, false); Drive(dir, hz, true);
            }
        Console.WriteLine("PASS");
    }
}
