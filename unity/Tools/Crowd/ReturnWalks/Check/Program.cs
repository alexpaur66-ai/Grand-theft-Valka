// ReturnWalks check (tasks 467–469). Runs the production StreetLife on the
// production crowd with and without the appended ReturnWalks rows.
//   dotnet run -c Release --project unity/Tools/Crowd/ReturnWalks/Check -- [trajectory.csv]
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Security.Cryptography;
using PragueDrive;

internal static class Program
{
    static readonly string Root = AppContext.BaseDirectory;
    static int failures, passes;
    const float Dt = 1f/30;
    const int Base = 221;

    static void Check(bool ok, string what)
    {
        if (ok) passes++; else failures++;
        Console.WriteLine((ok ? "PASS " : "FAIL ") + what);
    }

    static string Inv(float v) => v.ToString("R", CultureInfo.InvariantCulture);

    static StreetLife Street(string csv) =>
        new StreetLife(csv, new DistrictGround(File.ReadAllBytes(Root+"Ground.bytes")), File.ReadAllText(Root+"Track.csv"));

    static (float s, Vector2 p, float heading)[] Path()
    {
        return File.ReadAllLines(Root+"drive-path.csv").Skip(1).Select(l =>
        {
            var f = l.Split(',').Select(v => float.Parse(v, CultureInfo.InvariantCulture)).ToArray();
            return (f[0], new Vector2(f[1], f[2]), f[3]);
        }).ToArray();
    }

    // One scenario: a car pose per frame and an optional walker per frame.
    delegate (StreetLife.Vehicle car, DriveObstacle walker) Scene(int frame);

    // Hash of every production resident's position and facing per frame,
    // plus a trajectory of the appended rows.
    static (byte[] hash, List<string> rows) Run(StreetLife street, Scene scene, int frames, string name, int every)
    {
        using var sha = SHA256.Create();
        var rows = new List<string>();
        street.Reset(new DriveModel());
        var buf = new byte[12];
        for (int f = 0; f < frames; f++)
        {
            var (car, walker) = scene(f);
            street.Step(car, Dt, walker);
            for (int i = 0; i < Base; i++)
            {
                var r = street.Residents[i];
                BitConverter.TryWriteBytes(buf.AsSpan(0), r.Position.X);
                BitConverter.TryWriteBytes(buf.AsSpan(4), r.Position.Y);
                BitConverter.TryWriteBytes(buf.AsSpan(8), r.Facing);
                sha.TransformBlock(buf, 0, 12, null, 0);
            }
            if (f % every == 0)
                for (int i = Base; i < street.RouteCount; i++)
                {
                    var r = street.Residents[i];
                    rows.Add($"{name},{Inv(f*Dt)},{i},{Inv(r.Position.X)},{Inv(r.Position.Y)},{Inv(r.Facing)},{(r.Visible?1:0)},{(r.Yielding?1:0)}");
                }
        }
        sha.TransformFinalBlock(Array.Empty<byte>(), 0, 0);
        return (sha.Hash, rows);
    }

    static int Main(string[] args)
    {
        string production = File.ReadAllText(Root+"Promenades.csv");
        string[] added = File.ReadAllLines(Root+"ReturnWalks.csv").Skip(1).Where(l => l.Length > 0).ToArray();
        string combined = production.TrimEnd('\n') + "\n" + string.Join("\n", added) + "\n";
        var path = Path();
        var mid = path[path.Length/2];

        var a = Street(production);
        var b = Street(combined);
        Check(a.RouteCount == Base, $"production table has {a.RouteCount} rows");
        Check(b.RouteCount == Base + added.Length, $"combined table has {b.RouteCount} rows ({added.Length} appended at {Base}–{b.RouteCount-1})");
        bool order = true;
        for (int i = 0; i < Base; i++)
        {
            var p = a.Residents[i]; var q = b.Residents[i];
            order &= p.Style == q.Style && p.Role == q.Role && p.Start == q.Start && p.Phase == q.Phase;
        }
        Check(order, "first 221 residents keep style, role, start and phase at the same index");

        var andel = new StreetLife.Vehicle(-20, 2, -90, 0);
        var scenes = new (string name, Scene scene, int frames)[]
        {
            ("andel-parked", f => (andel, default), 7200),
            ("parked", f => (new StreetLife.Vehicle(mid.p.X, mid.p.Y, mid.heading, 0), default), 7200),
            ("drive", f =>
            {
                // 8 m/s along the return, there and back.
                float s = (f*Dt*8) % (2*path[^1].s);
                if (s > path[^1].s) s = 2*path[^1].s - s;
                var k = path[Math.Min(path.Length-1, (int)(s/2))];
                return (new StreetLife.Vehicle(k.p.X, k.p.Y, k.heading, 8), default);
            }, 7200),
            ("foot", f =>
            {
                // Player on foot (0.28 m square) walking the band of resident 221's
                // span and back at 1.4 m/s, car parked at the route midpoint.
                var r = b.Residents[Base];
                float span = Vector2.Distance(r.Start, r.End);
                float s = (f*Dt*1.4f) % (2*span);
                if (s > span) s = 2*span - s;
                var at = r.End + (r.Start - r.End) * (s/span);
                return (new StreetLife.Vehicle(mid.p.X, mid.p.Y, mid.heading, 0), new DriveObstacle(at.X, at.Y, .28f, .28f, 0));
            }, 3600),
        };
        var trajectory = new List<string> { "run,t,index,x,z,facing,visible,yielding" };
        foreach (var (name, scene, frames) in scenes)
        {
            var (ha, _) = Run(a, scene, frames, name, 15);
            var (hb, rows) = Run(b, scene, frames, name, 15);
            Check(ha.SequenceEqual(hb), $"{name}: 221 production trajectories byte-identical over {frames} frames at 30 Hz ({Convert.ToHexString(ha)[..16]})");
            var (hc, rows2) = Run(b, scene, frames, name, 15);
            Check(hc.SequenceEqual(hb) && rows2.SequenceEqual(rows), $"{name}: rerun is deterministic");
            trajectory.AddRange(rows);
            if (name == "parked")
            {
                int visible = rows.Count(r => r.EndsWith(",1,0") || r.EndsWith(",1,1"));
                Check(visible > 0, $"parked: {visible} of {rows.Count} sampled new-resident states visible");
            }
            if (name == "foot")
                Check(rows.Any(r => r.EndsWith(",1")), $"foot: resident 221 gives way to the walker in {rows.Count(r => r.EndsWith(",1"))} samples");
        }

        // Every walker moves: with the car parked on the route beside it (residents
        // beyond 135 m of the observer do not step), both span ends are reached in 240 s.
        {
            int walkers = 0, full = 0;
            for (int i = Base; i < b.RouteCount; i++)
            {
                var person = b.Residents[i];
                if (person.Role != 0) continue;
                walkers++;
                var near = path.OrderBy(k => Vector2.DistanceSquared(k.p, person.Start)).First();
                var car = new StreetLife.Vehicle(near.p.X, near.p.Y, near.heading, 0);
                b.Reset(new DriveModel());
                var axis = Vector2.Normalize(person.End - person.Start);
                float len = Vector2.Distance(person.Start, person.End), lo = 1e9f, hi = -1e9f;
                for (int f = 0; f < 7200; f++)
                {
                    b.Step(car, Dt);
                    float d = Vector2.Dot(person.Position - person.Start, axis);
                    lo = Math.Min(lo, d); hi = Math.Max(hi, d);
                }
                if (lo < .25f && hi > len - .25f) full++;
                else Console.WriteLine($"INFO resident {i} covered {lo:F2}..{hi:F2} of {len:F2} m");
            }
            Check(full == walkers, $"all {walkers} new walkers cover their whole span within 240 s ({full})");
        }

        // Today's baked ground under the appended rows. The return lies outside
        // the district (#324: 0 % in the 150 m corridor), so Ground.bytes has
        // no pavement there until the 452–454 rebake.
        {
            var ground = new DistrictGround(File.ReadAllBytes(Root+"Ground.bytes"));
            int inside = 0, sidewalk = 0;
            for (int i = Base; i < b.RouteCount; i++)
            {
                var r = b.Residents[i];
                foreach (var p in new[] { r.Start, r.End })
                {
                    if (ground.Contains(p.X, p.Y)) inside++;
                    if (ground.TrySample(p.X, p.Y, out var s) && s.Kind == DriveSurfaceKind.Sidewalk) sidewalk++;
                }
            }
            Console.WriteLine($"INFO baked Ground cells under the {2*(b.RouteCount-Base)} appended span ends: {inside} inside the grid, {sidewalk} on baked Sidewalk");
        }

        // Umbrellas: which appended rows carry one in rain (production rule).
        {
            var carriers = Enumerable.Range(Base, b.RouteCount-Base).Where(i => Umbrellas.Eligible(b.Residents[i])).ToArray();
            Console.WriteLine("INFO umbrella carriers among appended rows: " + string.Join(" ", carriers));
            Check(carriers.All(i => b.Residents[i].Role <= 1), "only walkers and waiting people carry umbrellas");
        }

        // Allocation and cost.
        {
            var car = new StreetLife.Vehicle(mid.p.X, mid.p.Y, mid.heading, 0);
            b.Reset(new DriveModel());
            for (int f = 0; f < 300; f++) b.Step(car, Dt);
            long before = GC.GetAllocatedBytesForCurrentThread();
            for (int f = 0; f < 3000; f++) b.Step(car, Dt);
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            Check(bytes == 0, $"0 B allocated over 3,000 warm steps ({bytes} B)");
            double Time(StreetLife s)
            {
                s.Reset(new DriveModel());
                var sw = System.Diagnostics.Stopwatch.StartNew();
                for (int f = 0; f < 6000; f++) s.Step(car, Dt);
                return sw.Elapsed.TotalMilliseconds * 1000 / 6000;
            }
            Time(a); Time(b);
            Console.WriteLine($"INFO step at the route midpoint: production {Time(a):F2} µs, combined {Time(b):F2} µs (noisy shared container)");
        }

        if (args.Length > 0) File.WriteAllText(args[0], string.Join("\n", trajectory) + "\n");
        Console.WriteLine($"{passes} passed, {failures} failed");
        return failures == 0 ? 0 : 1;
    }
}
