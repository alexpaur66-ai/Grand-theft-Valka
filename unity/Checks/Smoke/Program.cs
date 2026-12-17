using System;
using System.Collections.Generic;
using System.IO;
using PragueDrive;

static class Program
{
    static void Main()
    {
        const string flag = "--prague-smoke", extra = "--prague-views", folder = @"C:\Test Images";
        const string cross = "--prague-crossover";
        Expect(PragueSmokeChecks.ReadOptions(new[] { "game", flag, folder }, 1, out bool views, out bool testCar)
            && !views && !testCar, "standard captures only");
        Expect(PragueSmokeChecks.ReadOptions(new[] { "game", "-nolog", flag, folder, extra }, 2, out views, out testCar)
            && views && !testCar, "extra captures requested");
        Expect(PragueSmokeChecks.ReadOptions(new[] { flag, folder, cross }, 0, out views, out testCar)
            && !views && testCar, "crossover only");
        Expect(PragueSmokeChecks.ReadOptions(new[] { flag, folder, extra, cross }, 0, out views, out testCar)
            && views && testCar, "views and crossover");
        foreach (var args in new[] { new[] { cross }, new[] { flag, cross }, new[] { flag, folder, cross, cross },
                  new[] { flag, folder, cross, extra }, new[] { extra }, new[] { flag }, new[] { flag, extra },
                  new[] { flag, folder, flag, folder }, new[] { flag, folder, extra, extra },
                  new[] { extra, flag, folder }, new[] { flag, folder, "other", extra } })
            Expect(!PragueSmokeChecks.ReadOptions(args, Array.IndexOf(args, flag), out views, out testCar) && !views && !testCar,
                "incomplete or ambiguous output options");
        Console.WriteLine("PASS  screenshot opt-in and argument order");

        var blank = new byte[48 * 27 * 3];
        Expect(!PragueSmokeChecks.MeasureFrame(blank).HasSceneDetail, "black frame");
        Array.Fill(blank, (byte)255);
        Expect(!PragueSmokeChecks.MeasureFrame(blank).HasSceneDetail, "overexposed blank frame");

        var district = new byte[blank.Length];
        for (int i = 0; i < district.Length; i += 3)
        {
            int n = i / 3;
            district[i] = (byte)(10 + n % 221);
            district[i + 1] = (byte)(15 + n % 211);
            district[i + 2] = (byte)(50 + n % 167);
        }
        var intact = PragueSmokeChecks.MeasureFrame(district);
        Expect(intact.HasSceneDetail && !intact.HasErrorPink, "varied scene");
        for (int i = 0; i < 18 * 3; i += 3)
        {
            district[i] = 255;
            district[i + 1] = 0;
            district[i + 2] = 255;
        }
        var withPink = PragueSmokeChecks.MeasureFrame(district);
        Expect(withPink.HasSceneDetail && withPink.HasErrorPink, "Unity error material");
        Console.WriteLine("PASS  blank and error-pink frame detection");

        Expect(PragueSmokeChecks.MeasureDrive(-40, 3, -90, -48, 3, 6, 2.25f).Passed,
            "westward drive");
        Expect(!PragueSmokeChecks.MeasureDrive(-40, 3, -90, -40, 3, 0, 2.25f).Passed,
            "stationary car");
        Expect(!PragueSmokeChecks.MeasureDrive(-40, 3, -90, -32, 3, -6, 2.25f).Passed,
            "reverse travel");
        Expect(!PragueSmokeChecks.MeasureDrive(-40, 3, -90, -48, 6, 6, 2.25f).Passed,
            "sideways drift");
        Expect(!PragueSmokeChecks.MeasureDrive(-40, 3, -90, -80, 3, 6, 2.25f).Passed,
            "position jump");
        Expect(!PragueSmokeChecks.MeasureDrive(-40, 3, -90, -48, 3, 6, 1f).Passed,
            "abbreviated drive");
        Console.WriteLine("PASS  signed drive progress and elapsed simulation time");

        var timing = PragueSmokeChecks.MeasureTiming(new List<float> { 60, 14, 18, 16 });
        Expect(timing.frames == 4 && timing.medianMilliseconds == 17 &&
            timing.p95Milliseconds == 60 && timing.worstMilliseconds == 60 &&
            timing.framesOver50Milliseconds == 1, "frame-timing summary");
        Expect(PragueSmokeChecks.MeasureTiming(new List<float>()).frames == 0, "early failure timings");
        Console.WriteLine("PASS  frame-timing summary");

        CheckAndelDrive(10);
        CheckAndelDrive(15);
        CheckAndelDrive(60);
        CheckAndelDrive(120);
        CheckAndelDrive(240);
    }

    static void CheckAndelDrive(int hz)
    {
        string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
        var map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));
        var ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
        string track = File.ReadAllText(Data("Track.csv"));
        var tram = new StreetTram(track);
        var vehicles = new StreetVehicles(tram, ground, File.ReadAllText(Data("Lanes.csv")));
        var car = new DriveModel();
        var start = map.Starts[0];
        car.SetEnvironment(ground.Sample);
        car.SetObstacles(ground.Obstacles);
        car.SetMovingObstacles(vehicles.Boxes);
        car.Reset(start.X, start.Z, start.Yaw);
        vehicles.MakeRoom(car);

        int frames = (int)Math.Ceiling(2.25 * hz);
        float dt = 1f / hz;
        for (int i = 0; i < frames; ++i)
        {
            vehicles.Step(car, dt);
            car.Step(dt, 1, 0, 0, false);
        }
        var evidence = PragueSmokeChecks.MeasureDrive(start.X, start.Z, start.Yaw,
            car.X, car.Z, car.Speed, frames * dt);
        Expect(evidence.Passed, "actual Anděl start at " + hz + " Hz");

        // X recovers near the end of the smoke drive. Check both the door
        // clearance there and whether a short step still allows re-entry.
        var recovery = map.Recover(car.X, car.Z, car.Yaw);
        car.Reset(recovery.X, recovery.Z, recovery.Yaw);
        vehicles.MakeRoom(car);
        var crowd = new StreetLife(File.ReadAllText(Data("Promenades.csv")), ground, track);
        crowd.Reset(car);
        var walk = new WalkModel(ground, vehicles.Boxes, crowd.Boxes);
        Expect(walk.TryExit(car) && walk.CanEnter, "exit after recovery");
        float x = walk.X, z = walk.Z;
        for (float time = 0; time < .05f; time += dt)
        {
            vehicles.Step(car, dt, walk.Body);
            walk.Step(dt, 1, 0, false, 0, 0);
            crowd.Step(car, dt, walk.Body);
        }
        Expect(walk.X != x || walk.Z != z, "step beside the GT");
        Expect(walk.TryEnter() && !walk.Active && car.BodySpeed == 0, "return to parked GT");
        Console.WriteLine($"PASS  Anděl at {hz} Hz, {evidence.forwardMetres:F2} m forward, recover, walk and return");
    }

    static void Expect(bool condition, string test)
    {
        if (!condition) throw new InvalidOperationException(test);
    }
}
