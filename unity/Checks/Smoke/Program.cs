using System;
using System.Collections.Generic;
using System.IO;
using PragueDrive;

static class Program
{
    static void Main()
    {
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

        CheckAndelDrive(15);
        CheckAndelDrive(60);
        CheckAndelDrive(120);
    }

    static void CheckAndelDrive(int hz)
    {
        string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
        var map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));
        var ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
        var tram = new StreetTram(File.ReadAllText(Data("Track.csv")));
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
        Console.WriteLine($"PASS  Anděl at {hz} Hz, {evidence.forwardMetres:F2} m forward");
    }

    static void Expect(bool condition, string test)
    {
        if (!condition) throw new InvalidOperationException(test);
    }
}
