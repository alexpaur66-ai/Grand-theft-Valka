using System;
using System.IO;
using System.Numerics;
using System.Runtime.InteropServices;
using PragueDrive;
using static PragueDrive.ShowerField;

static class Program
{
    static void Check(bool ok, string message) { if (!ok) throw new Exception(message); }
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);

    static void Weather()
    {
        foreach (int rate in new[] { 24, 30, 60, 90, 144, 240 })
        {
            float strength = 0;
            for (int i = 1; i <= rate; ++i)
            {
                strength = Ramp(strength, true, 1f / rate);
                Check(Math.Abs(strength - (float)i / rate) < .00001f, "Frame-dependent onset");
                Check(Ramp(strength, false, 0) == strength, "Changed while paused");
            }
            for (int i = 1; i <= rate; ++i) strength = Ramp(strength, false, 1f / rate);
            Check(Ramp(strength, false, .001f) == 0, "Failed to stop");
        }
        Check(Ramp(.25f, false, .1f) == .15f && Ramp(.9f, true, .2f) == 1, "Toggle mid-shower");
        foreach (float invalid in new[] { float.NaN, float.NegativeInfinity, float.PositiveInfinity, -1 })
            Check(Clock(invalid) == 0 && Ramp(.7f, false, invalid) == .7f, "Invalid time");
        Check(Level(float.NaN) == 0 && Level(-1) == 0 && Level(2) == 1, "Unbounded strength");
    }

    // Evaluate the shader's nearest representative of a periodic seed.
    static Vector3 Position(Vertex v, Vector3 eye, float seconds)
    {
        var speed = new Vector3(v.Motion.X, v.Motion.Y, v.Motion.Z);
        var p = v.Origin + speed * Clock(seconds);
        float span = v.Motion.W < 0 ? Span / 2 : Span;
        float Wrap(float x) => span * MathF.Floor(x / span + .5f);
        return p - new Vector3(Wrap(p.X - eye.X), Wrap(p.Y - eye.Y), Wrap(p.Z - eye.Z));
    }

    static void Streaks(Vertex[] vertices)
    {
        Check(Marshal.SizeOf<Vertex>() == 36 && vertices.Length <= ushort.MaxValue, "Mesh layout");
        var eye = new Vector3(-137, 68, -1937);
        int near = 0;
        for (int i = 0; i < Drops; ++i)
        {
            var v = vertices[i * 4];
            var speed = new Vector3(v.Motion.X, v.Motion.Y, v.Motion.Z);
            Check(speed.Y >= -10 && speed.Y <= -7 && speed.Length() < 11, "Drop speed");
            if (v.Motion.W < 0) ++near;
            Vector3 p = Position(v, eye, Period - .03125f);
            // Let the viewer move across the seam during the clock wrap.
            Vector3 q = Position(v, eye + Vector3.UnitX, Period + .03125f);
            float radius = v.Motion.W < 0 ? Span / 4 : Span / 2;
            Check(Vector3.Distance(p, eye) < radius * 1.74f, "Non-finite or escaped seed");
            if (Vector3.Distance(p, eye) >= radius - 2) continue;
            Check(Vector3.Distance(q - p, speed / 16) < .0003f, "Jump at drive clock wrap");
            Check(Position(v, eye + Vector3.UnitX, Period - .03125f) == p, "Rain followed the lens");
        }
        Check(near == NearDrops, "Near coverage");
    }

    static void Spray()
    {
        int calls = 0;
        var field = new ShowerField((x, z) =>
        {
            ++calls;
            return new DriveSurface(z, x > 0 ? DriveSurfaceKind.Asphalt : DriveSurfaceKind.Grass);
        });
        Check(field.SprayLevel(1, 0, 0, 0, 6) == 0 && field.SprayLevel(1, 0, 0, -7, 6) == 0, "Rest or reverse");
        Check(field.SprayLevel(1, 0, 0, 15, 0) == 0 && calls == 0, "Spray in cabin");
        Check(field.SprayLevel(-1, 5, 5, 15, 6) == 0, "Spray on grass");
        Check(field.SprayLevel(1, 5.1f, 5, 15, 6) == 0, "Tyre above the road");
        float weak = field.SprayLevel(1, 5, 5, 6, 6);
        float fast = field.SprayLevel(1, 5, 5, 15, 6);
        Check(0 < weak && weak < fast && fast <= 1, "Speed response");
        Check(field.SprayLevel(1, 0, 0, 20, 2.5f) == .5f, "Abrupt camera cut");
        Check(field.SprayLevel(1, .0175f, 0, 20, 6) == .5f, "Lost contact fade");
        int left = 0, mist = 0;
        for (int i = Drops + Impacts; i < Quads; ++i)
        {
            var v = field.Vertices[i * 4];
            Check(v.Motion.Y == 0 && Math.Abs(v.Motion.Z) >= 5 && v.Motion.Z * Period % 1 == 0,
                  "Spray cycle too long or discontinuous");
            Check(v.Motion.X >= 0 && v.Motion.X < 1 && Math.Abs(v.Motion.W) <= 1 &&
                  v.Motion.W != 0 && v.Origin.LengthSquared() < 3, "Invalid fan geometry");
            if (v.Motion.W < 0) ++left;
            if (v.Motion.Z < 0) ++mist;
        }
        Check(left * 2 == SprayCount && mist > 0 && mist < SprayCount, "Unbalanced spray");
    }

    static int Crossings(DistrictGround district)
    {
        int samples = 0;
        var a = new ShowerField((x, z) => { ++samples; return district.Sample(x, z); });
        var b = new ShowerField(district.Sample);
        Check(a.Centre(-.01f, -1) && samples == Impacts, "Initial samples");
        Check(!a.Centre(-.1f, -2) && samples == Impacts, "Rebuilt within cell");
        Check(a.Centre(.01f, -2) && samples == Impacts + Impacts / 8, "Changed more than one column");
        var map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));
        int hard = 0;
        foreach (var place in map.Starts)
        {
            a.Centre(place.X + 5, place.Z - 6);
            a.Centre(place.X, place.Z);
            b.Centre(place.X, place.Z);
            Check(MemoryMarshal.AsBytes(a.Vertices.AsSpan()).SequenceEqual(
                  MemoryMarshal.AsBytes(b.Vertices.AsSpan())), "Different geometry after travel");
            for (int i = Drops; i < Drops + Impacts; ++i)
            {
                var v = a.Vertices[4 * i];
                var s = district.Sample(v.Origin.X, v.Origin.Z);
                Check(v.Origin.Y == s.Height && float.IsFinite(v.Origin.Y), "Spray off grade");
                Check((v.Motion.W > 0) == (s.Kind <= DriveSurfaceKind.Sidewalk), "Wrong pavement");
                Check(v.Motion.Y > 0 && v.Motion.Y * Period % 1 == 0, "Impact clock discontinuity");
                if (v.Motion.W > 0) ++hard;
            }
        }
        Check(hard > Impacts, "No pavement coverage");
        Streaks(a.Vertices);

        long before = GC.GetAllocatedBytesForCurrentThread();
        float level = 0;
        for (int i = 0; i < 10000; ++i)
        {
            a.Centre(-45 + MathF.Sin(i * .01f) * 12, -1 - i * .18f);
            level = Ramp(level, i % 200 < 100, 1f / 60);
            a.SprayLevel(-140, 7, -410, 12, 6);
        }
        Check(level == 0 && before == GC.GetAllocatedBytesForCurrentThread(), "Allocated while crossing cells");
        return hard;
    }

    static void Shelter(DistrictGround district)
    {
        // An eave halfway between the two pane centres. Check both at one
        // pose and again above the saloon glass after the roof extends.
        var canopy = new[] { (new DriveObstacle(0, 0, 2, 2, 0), 1.1f) };
        var pose = new RidePose { Body = VehicleBody.Saloon };
        Check(GlassRain(1, canopy, pose) == 1, "The saloon read the lower GT pane");
        pose.Body = VehicleBody.Gt;
        Check(GlassRain(1, canopy, pose) == 0, "The GT pane moved");
        pose.Body = VehicleBody.Saloon;
        canopy[0].Item2 = 1.16f;
        Check(GlassRain(1, canopy, pose) == 0, "The saloon read the higher crossover pane");
        pose.Body = VehicleBody.Crossover;
        Check(GlassRain(1, canopy, pose) == 1, "The crossover pane moved");
        var sight = new SightLine(district.Obstacles, overhangs: File.ReadAllText(Data("Overhangs.csv")));
        int checkedRoofs = 0, mostVisible = 0, garages = 0;
        foreach (var (roof, height) in sight.Overhangs)
        {
            var single = new[] { (roof, height) };
            float x = roof.X, z = roof.Z;
            float ux = roof.C, uz = -roof.S, vx = roof.S, vz = roof.C;
            Check(CoverAt(single, x, height - 1, z) > .35f && CoverAt(single, x, height + .1f, z) == 0,
                "Roof centre or above-roof listener");
            float edge = roof.HalfWidth - .15f;
            Check(Math.Abs(CoverAt(single, x + edge * ux, height - 1, z + edge * uz) - .2f) < .001f,
                "Rotated overhang fade");
            float open = roof.HalfLength + .2f;
            Check(CoverAt(single, x + open * vx, height - 1, z + open * vz) == 0, "Roof extends beyond its eave");
            int local = 0;
            foreach (var (b, _) in sight.Overhangs)
                if (NearEye(in b, x, z)) ++local;
            mostVisible = Math.Max(local, mostVisible);
            ++checkedRoofs;

            // Point on the interior floor of the Pod Děvínem bay.
            if (Math.Abs(x + 150.907f) > .2f || Math.Abs(z + 1789.492f) > .2f) continue;
            ++garages;
            var car = new DriveModel();
            car.SetEnvironment(district.Sample);
            float yaw = MathF.Atan2(roof.S, roof.C) * 180 / MathF.PI;
            car.Reset(x, z, yaw);
            Check(WheelCover(sight.Overhangs, car) > .99f, "Sheltered car has an exposed wheel");
            Check(GlassRain(1, sight.Overhangs, car) == 0, "Parked windscreen exposed through roof");
            float sheltered = RoadWetness(1, WheelCover(sight.Overhangs, car));
            Check(Math.Abs(sheltered - .35f) < .01f, "Sheltered floor should still be damp");
            car.Reset(x + roof.HalfLength * vx, z + roof.HalfLength * vz, yaw);
            Check(Math.Abs(WheelCover(sight.Overhangs, car) - .5f) < .02f, "Front/rear tyres straddling the eave");
            Check(GlassRain(.8f, sight.Overhangs, car) == .8f, "Forward pane under cover before the car");
            car.Reset(x + roof.HalfLength * vx, z + roof.HalfLength * vz, yaw + 180);
            Check(GlassRain(.8f, sight.Overhangs, car) < .15f, "Front pane should enter ahead of the tyres");
            car.Reset(x + (open + 2) * vx, z + (open + 2) * vz, yaw);
            Check(RoadWetness(.8f, WheelCover(sight.Overhangs, car)) == .8f, "Open approach lost road wetness");
            Check(GlassRain(.8f, sight.Overhangs, car) == .8f && GlassRain(0, sight.Overhangs, car) == 0,
                "Open glass changed the global rain state");
            Console.WriteLine($"PASS  Hill garage wheel cover at {x:F3}, {z:F3}; rain grip input outdoor 1.00, inside {sheltered:F2}");
        }
        Check(garages == 1 && checkedRoofs > 0 && mostVisible <= MaxVisibleRoofs, "Roof shader inventory or capacity");
        Console.WriteLine($"PASS  {checkedRoofs} mapped roofs, {mostVisible} in the largest nearby sample; listener height, yaw and edge fades");
    }

    static void Main()
    {
        Weather();
        Spray();
        var district = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
        int hits = Crossings(district);
        Shelter(district);
        Console.WriteLine($"PASS  {Drops} drops, {hits} paved sites at six starts, {SprayCount} tyre spray seeds, no step allocations");
    }
}
