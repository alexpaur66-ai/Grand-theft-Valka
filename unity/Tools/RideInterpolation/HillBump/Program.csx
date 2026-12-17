using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;
using PragueDrive.HillBump;
using static System.MathF;

// HillBump: the crossover's 5.74 m/s² peak at route metre 2307.4 on Na Konvářce.
// Drives generated copies of the production ride model (rigid stop baseline and
// production) with the StreetFeel / RideInterpolation driver, and judges each run
// on the all-tick reference at the display instants (one tick behind the wall
// clock), resampled to the 60 Hz comparison clock, exactly as RideInterpolation.
static class HillBumpCheck
{
    static int failures;
    static void Check(bool ok, string what) { if (!ok) { failures++; Console.WriteLine("FAIL  " + what); } }
    static string Data(string f) => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, f));
    const float BumpS = 2307.4f;

    struct TickRec { public float Heave, Pitch, Roll; public bool Stop; public int StopWheel; }

    sealed class Result
    {
        public float Peak, PeakS, Window, WindowS; public int Jolts, Impacts, StopTicks, StopEvents; public bool Arrived;
        public float Seconds, FinalX, FinalZ; public int StopWheel = -1; public int Steps;
        public FeelTrace Trace = new();
    }

    static void SameGT(string tag, Result a, Result b) =>
        Check(a.Peak == b.Peak && a.Window == b.Window && a.Jolts == b.Jolts &&
              a.StopTicks == b.StopTicks && a.Impacts == b.Impacts && a.Steps == b.Steps &&
              a.FinalX == b.FinalX && a.FinalZ == b.FinalZ, $"{tag} changed GT controls or ride");

    static Vector2 Offset(RouteDriver r, float s, float lateral)
    {
        var a = r.At(s); var f = Vector2.Normalize(r.At(s + 1) - r.At(s - 1));
        return a + lateral * new Vector2(f.Y, -f.X); // positive is to the right of travel
    }

    // RouteDriver.Steer with the aim point moved sideways (no parked-bay bias).
    static float SteerOffset(RouteDriver r, Vector2 centre, Vector2 forward, float speed, float lateral)
    {
        if (lateral == 0) return r.Steer(centre, forward, speed);
        var right = new Vector2(forward.Y, -forward.X);
        var rear = centre - DriveModel.Axle * forward;
        float rearS = r.Locate(rear).s;
        var target = Offset(r, rearS + 3.5f + .47f * speed, lateral) - rear;
        float curvature = 2f * Vector2.Dot(target, right) / Max(.01f, target.LengthSquared());
        float lockAngle = .637f / (1 + .0049f * speed * speed);
        return Math.Clamp(1.3f * Atan(2f * DriveModel.Axle * curvature) / lockAngle, -1, 1);
    }

    static float StopMargin(IRideProbe c, int i) =>
        c.BodyHeight - (c.ContactAt(i) + Sin(c.Pitch * PI / 180) * (i < 2 ? c.HalfWheelbase : -c.HalfWheelbase)
            - Sin(c.Roll * PI / 180) * ((i & 1) == 0 ? -c.HalfTrack : c.HalfTrack) - (c.IsCrossover ? .032f : .058f));

    // fromS/toS limit the drive to a stretch of the route (spawned at fromS).
    static Result Drive(Func<IRideProbe> make, DistrictGround d, RouteDriver route, double hz, bool crossover,
                        float fromS = 1f, float toS = float.MaxValue, float lateral = 0, bool wet = false, DriveModel twin = null)
    {
        var res = new Result();
        var car = make();
        car.Wetness = wet ? 1 : 0;
        car.SetEnvironment(d.Sample); car.SetObstacles(d.Obstacles);
        var fw = Vector2.Normalize(route.At(fromS + 2f) - route.At(Max(0f, fromS - 2f)));
        var st = Offset(route, fromS, lateral);
        float yaw0 = Atan2(fw.X, fw.Y) * 180f / PI;
        car.Reset(st.X, st.Y, yaw0);
        if (twin != null) { twin.Wetness = car.Wetness; twin.SetEnvironment(d.Sample); twin.SetObstacles(d.Obstacles); twin.Reset(st.X, st.Y, yaw0); }
        if (crossover) { Check(car.SwitchBody(), "switch"); if (twin != null) twin.TrySwitchVehicle(); }
        var ticks = new List<TickRec>(1 << 18);
        bool wasStop = false;
        car.AfterTick = () =>
        {
            var r = new TickRec { Heave = car.BodyHeight, Pitch = car.Pitch, Roll = car.Roll, StopWheel = -1 };
            for (int i = 0; i < 4; ++i) if (StopMargin(car, i) <= 1e-5f) { r.Stop = true; r.StopWheel = i; }
            ticks.Add(r);
        };
        ticks.Add(new TickRec { Heave = car.BodyHeight, Pitch = car.Pitch, Roll = car.Roll });
        double wall = 0; float cap = 48.6f / 3.6f, impact = 0;
        float dt = (float)(1 / hz);
        float end = Min(toS, route.Length);
        int lastTick = 0;
        for (int n = 0; n < 2000000; ++n)
        {
            var centre = new Vector2(car.X, car.Z);
            var (s, _, _, _) = route.Locate(centre);
            if (car.Impact > impact + .01f) res.Impacts++;
            impact = car.Impact;
            float remaining = route.Length - s;
            if (toS < route.Length && s >= toS) { res.Arrived = true; break; }
            if (remaining < 2.5f && car.Kph < .1f) { res.Arrived = true; break; }
            if (wall > 900) break;
            float speed = car.Speed;
            float steer = SteerOffset(route, centre, RouteDriver.Forward(car.Yaw), speed, lateral);
            float desired = route.Target(s, cap);
            float force = 2.5f * (desired - speed) + .32f + .054f * speed + .0011f * speed * speed;
            float traction = 5.79f * (1f - .66f * speed * speed / (24.5f * 24.5f));
            float gas = Math.Clamp(force / traction, 0, 1), brake = Math.Clamp(-force / 9.6f, 0, 1);
            car.Step(dt, gas, brake, steer, remaining < 1.8f);
            if (twin != null)
            {
                twin.Step(dt, gas, brake, steer, remaining < 1.8f);
                if (twin.X != car.X || twin.Z != car.Z || twin.BodyHeight != car.BodyHeight || twin.Pitch != car.Pitch || twin.Roll != car.Roll || twin.Speed != car.Speed)
                    res.Steps++; // divergence count from production
            }
            wall += dt;
            for (int k = lastTick + 1; k < ticks.Count; ++k)
            {
                if (ticks[k].Stop && !wasStop) res.StopEvents++;
                if (ticks[k].Stop) { res.StopTicks++; if (Abs(s - (route.Reverse ? route.Length - BumpS : BumpS)) < 6) res.StopWheel = ticks[k].StopWheel; }
                wasStop = ticks[k].Stop;
            }
            lastTick = ticks.Count - 1;
            float at = route.Locate(new Vector2(car.X, car.Z)).s;
            float u = (float)Math.Clamp(car.PendingTicks, 0, 1);
            var a = ticks[Math.Max(0, ticks.Count - 2)]; var b = ticks[^1];
            if (wall >= 1.0) // skip the settle after a mid-route spawn
                res.Trace.Add(new FeelTrace.Frame { T = (float)wall, S = at, Heave = a.Heave + (b.Heave - a.Heave) * u,
                    Pitch = a.Pitch + (b.Pitch - a.Pitch) * u, Roll = a.Roll + (b.Roll - a.Roll) * u });
        }
        res.Seconds = (float)wall; res.FinalX = car.X; res.FinalZ = car.Z;
        var rs = res.Trace.Resample(60);
        if (rs.Count > 0)
        {
            var p = rs.OrderByDescending(q => Abs(q.Vertical)).First();
            res.Peak = Abs(p.Vertical); res.PeakS = p.F.S;
            float bs = route.Reverse ? route.Length - BumpS : BumpS;
            var w = rs.Where(q => Abs(q.F.S - bs) < 15).ToList();
            if (w.Count > 0) { var pw = w.OrderByDescending(q => Abs(q.Vertical)).First(); res.Window = Abs(pw.Vertical); res.WindowS = pw.F.S; }
            res.Jolts = Jolts.Find(rs, "").Count;
        }
        return res;
    }

    static int Main(string[] args)
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        var d = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var outbound = new RouteDriver(Data("Route.csv"), d, false);
        var inbound = new RouteDriver(Data("Route.csv"), d, true);
        Func<IRideProbe> shipped = () => new ShippedModel(), fixedM = () => new FixedModel();
        var lines = new List<string>();
        void Say(string s) { Console.WriteLine(s); lines.Add(s); }

        // 1. The generated copy is the production model: drive it beside DriveModel.
        var twinRun = Drive(fixedM, d, outbound, 200, true, twin: new DriveModel());
        Check(twinRun.Steps == 0, $"FixedModel diverged from DriveModel on {twinRun.Steps} frames");
        // 2. Reproduce the reported peak: whole outbound gold line, crossover, 200 Hz.
        Say("Whole gold line, 48.6 km/h cap, all-tick reference at display instants on the 60 Hz clock");
        Say("  run                    | rigid peak (m/s², s)  jolts impacts stop-events | fixed peak (m/s², s)  jolts impacts stop-events | bump window ±15 m rigid → fixed");
        foreach (var (route, dir) in new[] { (outbound, "out"), (inbound, "in") })
        foreach (bool cross in new[] { true, false })
        foreach (double hz in new double[] { 30, 59.94, 60, 90, 120, 144, 165, 200, 240 })
        {
            var a = Drive(shipped, d, route, hz, cross);
            var b = Drive(fixedM, d, route, hz, cross);
            string tag = $"{(cross ? "Crossover" : "GT"),-9} {dir,-3} {hz,5:0.##} Hz";
            Say($"  {tag,-22} | {a.Peak,6:F3} @{a.PeakS,7:F1} {a.Jolts,4} {a.Impacts,4} {a.StopEvents,5}           | {b.Peak,6:F3} @{b.PeakS,7:F1} {b.Jolts,4} {b.Impacts,4} {b.StopEvents,5}         | {a.Window:F3} → {b.Window:F3}");
            Check(a.Arrived && b.Arrived, $"{tag} did not arrive");
            Check(b.Impacts <= a.Impacts, $"{tag} fix adds impacts ({a.Impacts} → {b.Impacts})");
            Check(b.Jolts <= a.Jolts, $"{tag} fix adds jolts ({a.Jolts} → {b.Jolts})");
            Check(b.Window <= Max(a.Window, 3f), $"{tag} fix worsens the bump window");
            // The other inbound slope change at 796–805 m can still trigger
            // the 3 m/s² detector on either car. Keep the per-route comparisons
            // above and require all central passes at this bend below 3 m/s².
            Check(b.StopTicks == 0, $"{tag} hard stop on the gold line");
            Check(b.Window < 3f, $"{tag} unresolved jolt at the Na Konvářce bend");
            if (!cross) SameGT(tag, a, b);
            if (cross && dir == "out" && hz == 200)
            {
                Check(Abs(a.Peak - 5.740f) < .0005f && Abs(a.PeakS - BumpS) < .05f, $"did not reproduce 5.740 m/s² at {BumpS} (got {a.Peak:F3} at {a.PeakS:F2})");
                Check(b.Window < 3f, $"fixed crossover still peaks {b.Window:F3} m/s² at the bump");
            }
            Check(Abs(a.FinalX - b.FinalX) < .05f && Abs(a.FinalZ - b.FinalZ) < .05f, $"{tag} fix changes where the car stops");
        }

        // 3. Hill stretch only: road offsets and wet, both cars and directions.
        Say("");
        Say("Na Konvářce stretch, route metres 2200–2420 (inbound mirrored), aim offset across the lane; peak within ±15 m of the bump");
        Say("  run                              | rigid peak    rigid-stop ticks (wheel) | fixed peak  rigid-stop ticks");
        foreach (var (route, dir) in new[] { (outbound, "out"), (inbound, "in") })
        foreach (bool cross in new[] { true, false })
        foreach (float lateral in new[] { -.3f, -.15f, 0f, .15f, .3f })
        foreach (var (hz, wet) in new[] { (60.0, false), (90.0, false), (144.0, false), (200.0, false), (60.0, true), (165.0, true) })
        {
            float from = route.Reverse ? route.Length - 2420 : 2200, to = route.Reverse ? route.Length - 2200 : 2420;
            var a = Drive(shipped, d, route, hz, cross, from, to, lateral, wet);
            var b = Drive(fixedM, d, route, hz, cross, from, to, lateral, wet);
            string tag = $"{(cross ? "Crossover" : "GT"),-9} {dir,-3} {lateral,5:+0.00;-0.00;0.00} m {hz,3:0} Hz{(wet ? " wet" : "")}";
            Say($"  {tag,-32} | {a.Window,6:F3} {a.StopTicks,6} ({(a.StopWheel < 0 ? "-" : "FL FR RL RR".Split(' ')[a.StopWheel])})             | {b.Window,6:F3} {b.StopTicks,6}");
            Check(a.Arrived && b.Arrived, $"{tag} did not arrive");
            Check(b.Impacts <= a.Impacts, $"{tag} fix adds impacts");
            Check(b.StopTicks == 0, $"{tag} hard stop on the hill");
            if (!cross) SameGT(tag, a, b);
            Check(b.Window <= Max(a.Window * 1.05f, 3f), $"{tag} fix worsens the bump ({a.Window:F3} → {b.Window:F3})");
        }

        Say("");
        Say(failures == 0 ? "PASS  all HillBump checks" : $"{failures} HillBump checks failed");
        if (args.Contains("--write")) File.WriteAllLines(Path.Combine(args[Array.IndexOf(args, "--write") + 1]), lines);
        return failures == 0 ? 0 : 1;
    }
}
