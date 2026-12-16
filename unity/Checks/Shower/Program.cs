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
            for (int i = Drops; i < Quads; ++i)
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
        }
        Check(level == 0 && before == GC.GetAllocatedBytesForCurrentThread(), "Allocated while crossing cells");
        return hard;
    }

    static void Main()
    {
        Weather();
        var district = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
        int hits = Crossings(district);
        Console.WriteLine($"PASS  {Drops} world-space drops, {hits} paved sites at six starts, no step allocations");
    }
}
