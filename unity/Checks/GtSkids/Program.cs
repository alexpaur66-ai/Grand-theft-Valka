using System;
using System.IO;
using System.Numerics;
using System.Runtime.InteropServices;
using PragueDrive;
using static System.MathF;

static class Program
{
    const float Dt = 1f / 60f;

    static void Require(bool ok, string message)
    {
        if (!ok) throw new InvalidOperationException(message);
    }

    static DriveSurface Asphalt(float x, float z) => new DriveSurface(0);
    static DriveSurface Slope(float x, float z) => new DriveSurface(.12f * x + .18f * z);

    static DriveModel Car(Func<float, float, DriveSurface> ground, float x = 0, float z = 0, float yaw = 0)
    {
        var car = new DriveModel();
        car.SetEnvironment(ground);
        car.Reset(x, z, yaw);
        return car;
    }

    static void Step(DriveModel car, GtSkids skids, float gas = 0f, float brake = 0f,
        float steer = 0f, bool handbrake = false, float dt = Dt, float frameSeconds = Dt)
    {
        car.Step(dt, gas, brake, steer, handbrake);
        skids.Step(car, dt, frameSeconds, gas, brake, handbrake);
    }

    static void Accelerate(DriveModel car, GtSkids skids, int frames = 240)
    {
        for (int i = 0; i < frames; i++) Step(car, skids, gas: 1);
    }

    static GtSkids.Vertex Vertex(GtSkids skids, int strip, int point) =>
        skids.Vertices[((skids.First + strip) % GtSkids.Limit) * GtSkids.VerticesPerStrip + point];

    static void Geometry(GtSkids skids, Func<float, float, DriveSurface> ground)
    {
        Require(skids.Count > 0, "Expected marks");
        skids.Bounds(out var min, out var max);
        for (int i = 0; i < skids.Count; i++)
        {
            bool hasArea = false;
            for (int j = 0; j < GtSkids.VerticesPerStrip; j++)
            {
                var vertex = Vertex(skids, i, j);
                var p = vertex.Position;
                var road = ground(p.X, p.Z);
                Require(road.Kind == DriveSurfaceKind.Asphalt || road.Kind == DriveSurfaceKind.Cobble, "Mark ran off paving");
                Require(Abs(p.Y - road.Height - GtSkids.GroundLift) < .00002f, "Mark did not meet the rendered ground");
                Require(Vector3.Min(p, min) == min && Vector3.Max(p, max) == max, "Invalid render bounds");
                Require(vertex.Tread.X == (j & 1) && vertex.Tread.Z > 0f && vertex.Tread.Z <= 1f, "Invalid tread data");
                if (j < 2 || (j & 1) != 0) continue;

                var a = Vertex(skids, i, j - 2).Position;
                var b = Vertex(skids, i, j - 1).Position;
                var c = p;
                var d = Vertex(skids, i, j + 1).Position;
                Vector3 n1 = Vector3.Cross(c - a, b - a);
                Vector3 n2 = Vector3.Cross(c - b, d - b);
                Require(n1.Y >= 0f && n2.Y >= 0f, "Downward winding on the drive");
                hasArea |= n1.Y > 0f && n2.Y > 0f;
            }
            Require(hasArea, "An entire strip has zero area");
        }
    }

    static void PedalsAndWheels()
    {
        var car = Car(Slope, yaw: -18);
        var skids = new GtSkids(Slope);
        for (int i = 0; i < 60; i++) Step(car, skids, brake: .5f, handbrake: true);
        Require(skids.Count == 0, "Stationary tyres left marks");
        Accelerate(car, skids, 270);
        Require(car.Speed > 12f && skids.Count == 0, "Normal acceleration left marks");
        for (int i = 0; i < 12; i++) Step(car, skids, brake: .55f);
        Require(skids.Count == 0, "Moderate braking left marks");
        Step(car, skids, handbrake: true);
        Step(car, skids, handbrake: true);
        Require(skids.Count == 2, "Both rear tyres should mark");
        float angle = car.Yaw * PI / 180f;
        var rear = new Vector2(car.X - DriveModel.Axle * Sin(angle), car.Z - DriveModel.Axle * Cos(angle));
        Vector2 right = new Vector2(Cos(angle), -Sin(angle));
        for (int i = 0; i < 2; i++)
        {
            var end = (Vertex(skids, i, GtSkids.VerticesPerStrip - 2).Position
                + Vertex(skids, i, GtSkids.VerticesPerStrip - 1).Position) * .5f;
            var expected = rear + right * (i == 0 ? -DriveModel.Track : DriveModel.Track);
            Require(Vector2.Distance(expected, new Vector2(end.X, end.Z)) < .00002f, "Wrong GT rear wheel patch");
        }
        Geometry(skids, Slope);

        car = Car(Asphalt);
        skids = new GtSkids(Asphalt);
        Accelerate(car, skids);
        for (int i = 0; i < 24; i++) Step(car, skids, brake: 1f);
        Require(skids.Count > 12, "Hard service braking left no sustained marks");
        Require(Vertex(skids, 0, 0).Tread.Z < .55f, "Service braking should leave a fainter mark");
    }

    static void UnloadedAndSplitContact()
    {
        DriveSurface Split(float x, float z) => new DriveSurface(x > 0 ? .14f : 0f,
            x > 0 ? DriveSurfaceKind.Sidewalk : DriveSurfaceKind.Asphalt);
        var car = Car(Split);
        var skids = new GtSkids(Split);
        Accelerate(car, skids);
        for (int i = 0; i < 20; i++) Step(car, skids, handbrake: true);
        Require(skids.Count >= 15 && skids.Count <= 20, "Only the tyre on the asphalt should mark");
        Geometry(skids, Split);
        for (int i = 0; i < skids.Count; i++) Require(Vertex(skids, i, 0).Position.X < 0f, "Sidewalk tyre was rendered");

        // Only the left tyre drops by 14 cm. Its suspension takes time to
        // extend and must leave a gap while the right tyre keeps marking.
        float edge = float.MaxValue;
        DriveSurface Drop(float x, float z) => new DriveSurface(x < 0 && z < edge ? .14f : 0f);
        car = Car(Drop);
        skids = new GtSkids(Drop);
        Accelerate(car, skids);
        for (int i = 0; i < 7; i++) Step(car, skids, handbrake: true);
        edge = car.Z - DriveModel.Axle + .03f;
        Step(car, skids, handbrake: true);
        Require(car.WheelHeight(2) - DriveModel.TyreRadius > .1f, "The fixture did not unload the left tyre");
        Require(skids.WriteCount == 1 && Vertex(skids, skids.Count - 1, 0).Position.X > 0f,
            "The unloaded tyre still wrote a mark");
        for (int i = 0; i < 15; i++) Step(car, skids, handbrake: true);
        Require(skids.WriteCount == 2, "The left tyre did not resume after contact returned");
    }

    static void PauseRecoveryAndExpiry()
    {
        var car = Car(Asphalt);
        var skids = new GtSkids(Asphalt);
        Accelerate(car, skids);
        for (int i = 0; i < 10; i++) Step(car, skids, handbrake: true);
        int count = skids.Count;
        float time = skids.Clock;
        skids.Break();
        for (int i = 0; i < 300; i++) skids.Step(car, 0f, Dt, 0, 0, true);
        Require(skids.Count == count && skids.Clock == time, "Pause changed marks or age");
        Step(car, skids, handbrake: true);
        Require(skids.Count == count, "First frame after pause should re-anchor");
        Step(car, skids, handbrake: true);
        Require(skids.Count == count + 2, "Marks should resume after pause");

        Step(car, skids, handbrake: true, dt: .10f, frameSeconds: .8f);
        Require(skids.WriteCount == 0, "A real hitch produced a long mark");
        Step(car, skids, handbrake: true);
        Require(skids.WriteCount == 0, "Hitch did not restart the anchors");
        Step(car, skids, handbrake: true);
        Require(skids.WriteCount == 2, "Marks should resume after a hitch");
        for (int i = 0; i < 840; i++) Step(car, skids, brake: .4f);
        Require(skids.Count == 0, "Marks outlived the drive-time lifetime");

        car.Reset(-900, 100, 36);
        skids.Reset();
        Accelerate(car, skids);
        Step(car, skids, handbrake: true);
        Require(skids.Count == 0, "Reset joined the previous anchors");
        Step(car, skids, handbrake: true);
        Require(skids.Count == 2 && Vertex(skids, 0, 0).Position.X < -850f, "Reset moved marks to the wrong area");
    }

    static void TurningAndReverse()
    {
        var car = Car(Asphalt, yaw: 75);
        var skids = new GtSkids(Asphalt);
        Accelerate(car, skids);
        for (int i = 0; i < 36; i++) Step(car, skids, steer: 1f, handbrake: true);
        Require(Abs(car.Yaw - 75) > 15f && skids.Count > 50, "Fixture did not lay a marked turn");
        Geometry(skids, Asphalt);
        for (int i = 2; i < skids.Count; i++)
        {
            Require(Vertex(skids, i, 0).Position == Vertex(skids, i - 2, GtSkids.VerticesPerStrip - 2).Position,
                "Corner strip did not share the preceding edge");
        }

        car.Reset(yaw: -123);
        skids.Reset();
        for (int i = 0; i < 240; i++) Step(car, skids, brake: 1f);
        Require(car.Reversing && car.Speed < -4.5f && skids.Count == 0, "Reverse power was treated as a brake");
        for (int i = 0; i < 12; i++) Step(car, skids, handbrake: true);
        Require(skids.Count >= 10, "Reverse handbrake left no marks");
        Geometry(skids, Asphalt);
    }

    static void District()
    {
        var district = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var map = new FreeDriveMap(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Route.csv")));
        foreach (float station in new[] { 40f, 2150f })
        {
            var p = map.At(station);
            var car = Car(district.Sample, p.X, p.Z, p.Yaw);
            car.SetObstacles(district.Obstacles);
            var skids = new GtSkids(district.Sample);
            for (int i = 0; i < 112; i++) Step(car, skids, gas: 1f);
            for (int i = 0; i < 22; i++) Step(car, skids, handbrake: true, steer: .6f);
            Require(skids.Count >= 16, $"Expected a marked slide on {p.Name}, got {skids.Count}");
            Geometry(skids, district.Sample);
            float slope = 0;
            for (int i = 0; i < skids.Count; i++)
            {
                var a = Vertex(skids, i, 0).Position;
                var b = Vertex(skids, i, GtSkids.VerticesPerStrip - 2).Position;
                slope = Max(slope, Abs(b.Y - a.Y) / Vector2.Distance(new Vector2(a.X, a.Z), new Vector2(b.X, b.Z)));
            }
            if (station > 2000) Require(slope > .06f, "Hill fixture did not cover a meaningful grade");
            Console.WriteLine($"  {p.Name}: {skids.Count} strips, max grade {slope:P1}");
        }
    }

    static void RingAndAllocation()
    {
        var car = Car(Asphalt);
        var skids = new GtSkids(Asphalt);
        void Frame(int i)
        {
            // GT logic has no burnout input. Feed hard brake intent while the
            // real car is held at cruising speed to stress the display buffer.
            car.Step(Dt, 1f, 0f, 0f, false);
            skids.Step(car, Dt, Dt, 1f, 0f, true);
            if (skids.Count > 0) skids.Bounds(out _, out _);
        }

        for (int i = 0; i < 3000; i++) Frame(i);
        Require(skids.Count == GtSkids.Limit && skids.First != 0, "Render storage did not wrap at capacity");
        Geometry(skids, Asphalt);
        Require(Marshal.SizeOf<GtSkids.Vertex>() == 28, "Unexpected stride in the Unity mesh upload");
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 3000; i < 19000; i++) Frame(i);
        long allocated = GC.GetAllocatedBytesForCurrentThread() - before;
        Require(allocated == 0, $"Steady state allocated {allocated} managed bytes");
        float birth = Vertex(skids, skids.Count - 1, 0).Tread.Y;
        Require(skids.Clock < GtSkids.ClockPeriod && birth == skids.Clock, "Shader birth clock failed across a wrap");
    }

    static int Main()
    {
        Action[] checks = { PedalsAndWheels, UnloadedAndSplitContact, PauseRecoveryAndExpiry, TurningAndReverse, District, RingAndAllocation };
        int failed = 0;
        foreach (var check in checks)
        {
            try { check(); Console.WriteLine("PASS  " + check.Method.Name); }
            catch (Exception error) { failed++; Console.Error.WriteLine("FAIL  " + check.Method.Name + "  " + error); }
        }
        return failed == 0 ? 0 : 1;
    }
}
