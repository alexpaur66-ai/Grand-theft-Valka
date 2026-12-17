using System;
using System.Collections.Generic;
using System.IO;
using System.Numerics;
using System.Text.Json;
using PragueDrive;
using static System.MathF;
using W = PragueDrive.ZebraWalkers;

internal static class Program
{
    static int passed, failed;
    static readonly List<string> Lines = new List<string>();
    static JsonElement site;
    static Vector2 centre, forward;

    static void Check(bool ok, string what)
    {
        string line = (ok ? "PASS " : "FAIL ") + what;
        Lines.Add(line); Console.WriteLine(line);
        if (ok) ++passed; else ++failed;
    }

    static W Make()
    {
        var sides = site.GetProperty("sides");
        return new W(centre, forward,
            -sides[0].GetProperty("kerb_across").GetSingle(), sides[1].GetProperty("kerb_across").GetSingle(),
            site.GetProperty("zebra_length_m").GetSingle(), site.GetProperty("footway_shoulder_m").GetSingle(),
            site.GetProperty("approach_m").GetSingle());
    }

    // Kinematic car on the one-way leg, travelling +forward along the centreline.
    sealed class Driver
    {
        internal float T, V, HalfLength = DriveModel.HalfLength, Cruise = 13.9f, BrakeAt = float.NaN;
        internal bool Yields = true; internal float Accel = 2f;
        internal float StoppedAt = float.NaN; internal bool Active = true;
        internal W.Car Car => new W.Car(centre + forward * T, forward, V, DriveModel.HalfWidth, HalfLength);
        bool braking;
        internal void Step(W w, float dt, float time)
        {
            if (!Active) return;
            const float line = -1.8f - 1f;                  // stop 1 m before the stripes
            float front = T + HalfLength, room = line - front;
            bool occupied = Yields && front <= line + .01f && w.Occupied(true, out _);
            if (occupied && (braking || float.IsNaN(BrakeAt) || room <= BrakeAt)) braking = true;
            if (!occupied) braking = false;
            float a = Accel;
            if (braking)
            {
                if (room <= .02f || V < .05f && room < 3) { V = 0; a = 0; }
                else a = -Min(9f, V * V / (2 * room));
            }
            V = Max(0, Min(Cruise, V + a * dt));
            if (V < .3f && float.IsNaN(StoppedAt) && braking) StoppedAt = time;
            T += V * dt;
        }
    }

    static bool Conflict(W w, in W.Car car, float margin)
    {
        Vector2 f = car.Forward, r = new Vector2(f.Y, -f.X);
        for (int i = 0; i < w.Count; ++i)
        {
            Vector2 d = w[i].Position - car.Position;
            if (Abs(Vector2.Dot(d, r)) < car.HalfWidth + W.Body + margin &&
                Abs(Vector2.Dot(d, f)) < car.HalfLength + W.Body + margin) return true;
        }
        return false;
    }

    struct Stats { public int Crossings, Aborts, Conflicts, OffPhaseOnRoad; public float MaxStep, MinSeparation, FirstStart; }

    static Stats Run(W w, List<Driver> cars, float seconds, float rate, Func<float, bool> rain = null)
    {
        var s = new Stats { MinSeparation = float.MaxValue, FirstStart = float.NaN };
        float dt = 1f / rate; var prev = new Vector2[w.Count]; var buffer = new W.Car[cars.Count + 1];
        for (int i = 0; i < w.Count; ++i) prev[i] = w[i].Position;
        int frames = (int)Round(seconds * rate);
        for (int f = 0; f < frames; ++f)
        {
            float time = f * dt;
            if (rain != null) w.Rain = rain(time);
            int n = 0;
            foreach (var d in cars) if (d.Active) buffer[n++] = d.Car;
            w.Step(dt, buffer.AsSpan(0, n));
            foreach (var d in cars) d.Step(w, dt, time);
            for (int i = 0; i < w.Count; ++i)
            {
                float step = Vector2.Distance(prev[i], w[i].Position);
                // One frame may hold several 120 Hz ticks.
                s.MaxStep = Max(s.MaxStep, step / Max(1, Ceiling(dt / W.Tick)));
                prev[i] = w[i].Position;
                if (w.OnCarriageway(w[i].Position) && w[i].Phase != W.Phase.Cross && w[i].Phase != W.Phase.Abort) ++s.OffPhaseOnRoad;
                if (w[i].Phase == W.Phase.Cross && float.IsNaN(s.FirstStart)) s.FirstStart = time;
                for (int j = i + 1; j < w.Count; ++j)
                s.MinSeparation = Min(s.MinSeparation, Max(Abs(w[i].Position.X - w[j].Position.X), Abs(w[i].Position.Y - w[j].Position.Y)) - 2 * W.Body);
            }
            foreach (var d in cars) if (d.Active && Conflict(w, d.Car, .2f)) ++s.Conflicts;
        }
        s.Crossings = w.Crossings;
        for (int i = 0; i < w.Count; ++i) s.Aborts += w[i].Aborts;
        return s;
    }

    static List<Driver> Stream(float headway, int count, bool yields, float start = -150)
    {
        var list = new List<Driver>();
        for (int i = 0; i < count; ++i) list.Add(new Driver { T = start - i * headway * 13.9f, V = 13.9f, Yields = yields });
        return list;
    }

    static string Fmt(Stats s) => $"crossings {s.Crossings}, aborts {s.Aborts}, conflicts {s.Conflicts}, " +
        $"walker on road outside crossing {s.OffPhaseOnRoad}, max move per tick {s.MaxStep*1000:F2} mm, min walker gap {s.MinSeparation:F3} m";

    static int Main()
    {
        site = JsonDocument.Parse(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "site.json"))).RootElement;
        centre = new Vector2(site.GetProperty("centre")[0].GetSingle(), site.GetProperty("centre")[1].GetSingle());
        forward = new Vector2(site.GetProperty("forward")[0].GetSingle(), site.GetProperty("forward")[1].GetSingle());
        float maxTick = W.DryPace * W.Tick + 1e-4f;

        // 1. Free stream that never yields: dense 4 s headway leaves no gap.
        {
            var w = Make(); var s = Run(w, Stream(4, 40, false), 150, 60);
            Check(s.Conflicts == 0 && s.Crossings == 0 && s.OffPhaseOnRoad == 0,
                  "non-yielding 50 km/h stream, 4 s headway: nobody steps out (" + Fmt(s) + ")");
        }
        // 2. Same stream at 14 s headway: walkers use the gaps.
        {
            var w = Make(); var s = Run(w, Stream(14, 12, false), 150, 60);
            Check(s.Conflicts == 0 && s.Crossings > 0 && s.OffPhaseOnRoad == 0,
                  "non-yielding stream, 14 s headway: crossings in the gaps only (" + Fmt(s) + ")");
        }
        // 3. Yielding drivers (player stops at the line), GT and saloon.
        foreach (var (name, hl) in new[] { ("GT", DriveModel.HalfLength), ("saloon", 2.15f) })
        {
            var w = Make(); var cars = Stream(6, 15, true);
            foreach (var c in cars) c.HalfLength = hl;
            var s = Run(w, cars, 150, 60);
            int stopped = 0; foreach (var c in cars) if (!float.IsNaN(c.StoppedAt)) ++stopped;
            Check(s.Conflicts == 0 && s.Crossings > 0 && stopped > 0 && cars[cars.Count - 1].T > 0,
                  $"yielding {name} stream, 6 s headway: cars stop, walkers cross, traffic continues ({Fmt(s)}, {stopped} cars stopped)");
        }
        // 4. Late braking: walker waits at the kerb until the car has stopped.
        {
            var w = Make();
            var warm = Run(w, new List<Driver>(), 0, 60);
            // Let a walker reach the kerb first.
            float t0 = 0; while (true) { bool waiting = false; for (int i = 0; i < w.Count; ++i) waiting |= w[i].Phase == W.Phase.Wait; if (waiting) break; w.Step(1f/60, default); t0 += 1f/60; if (t0 > 30) break; }
            var car = new Driver { T = -40, V = 10, Cruise = 10, BrakeAt = 10.5f };
            var s = Run(w, new List<Driver> { car }, 20, 60);
            Check(s.Conflicts == 0 && !float.IsNaN(car.StoppedAt) && s.FirstStart >= car.StoppedAt,
                  $"late braking from 36 km/h, 10.5 m before the line: car stops at {car.StoppedAt:F2} s, first step-out at {s.FirstStart:F2} s ({Fmt(s)})");
        }
        // 5. Aborted start: a fast car appears close while a walker has just stepped off.
        {
            var w = Make(); int who = -1; float t0 = 0;
            while (t0 < 60) { w.Step(1f/120, default); t0 += 1f/120;
                for (int i = 0; i < w.Count; ++i) if (w[i].Phase == W.Phase.Cross && Abs(w.Across(w[i].Position)) < Abs(w.Across(centre)) + 2.6f) who = i;
                if (who >= 0) break; }
            float into = who >= 0 ? 2.897f - Abs(w.Across(w[who].Position)) : float.NaN;
            var ghost = w[who].Position;
            var car = new Driver { T = -1.8f - DriveModel.HalfLength - 9f, V = 12, Cruise = 12, Yields = false };
            var s = Run(w, new List<Driver> { car }, 10, 120);
            Check(who >= 0 && s.Aborts >= 1 && s.Conflicts == 0,
                  $"aborted start: walker {into:F2} m past the kerb, non-yielding car 9 m from the stripes at 43 km/h -> walker returns ({Fmt(s)})");
            // Negative control: the same car against a walker who keeps going.
            bool hit = false; var c2 = new Driver { T = car.T - 0, V = 12, Cruise = 12, Yields = false };
            c2.T = -1.8f - DriveModel.HalfLength - 9f;
            for (int f = 0; f < 600; ++f) { Vector2 dir = -Vector2.Normalize(new Vector2(forward.Y, -forward.X)) * Sign(w.Across(ghost));
                ghost += dir * W.DryPace / 120; c2.T += 12f / 120;
                Vector2 d = ghost - c2.Car.Position; Vector2 r = new Vector2(forward.Y, -forward.X);
                if (Abs(Vector2.Dot(d, r)) < DriveModel.HalfWidth + W.Body && Abs(Vector2.Dot(d, forward)) < DriveModel.HalfLength + W.Body) hit = true; }
            Check(hit, "negative control: a walker who ignores that car is struck in the same scenario");
        }
        // 6. Car stopped on the stripes: nobody steps out beside it.
        {
            var w = Make(); var car = new Driver { T = 0, V = 0, Cruise = 0, Yields = false };
            var s = Run(w, new List<Driver> { car }, 60, 60);
            Check(s.Crossings == 0 && s.Conflicts == 0, "car parked on the stripes for 60 s: no crossing starts (" + Fmt(s) + ")");
        }
        // 7. Rates: the same yielding stream at 30, 60 and 144 Hz.
        {
            var res = new List<Stats>();
            foreach (float rate in new[] { 30f, 60f, 144f }) { var w = Make(); res.Add(Run(w, Stream(6, 15, true), 150, rate)); }
            bool ok = true; foreach (var s in res) ok &= s.Conflicts == 0 && s.OffPhaseOnRoad == 0;
            Check(ok, $"30/60/144 Hz: crossings {res[0].Crossings}/{res[1].Crossings}/{res[2].Crossings}, conflicts 0, max move per 120 Hz tick {Max(res[0].MaxStep, Max(res[1].MaxStep, res[2].MaxStep))*1000:F2} mm");
            float worst = Max(res[0].MaxStep, Max(res[1].MaxStep, res[2].MaxStep));
            Check(worst <= maxTick, $"no pop-in: largest move per tick {worst*1000:F2} mm <= walking pace {maxTick*1000:F2} mm");
        }
        // 8. Pause, NaN and stalled frames.
        {
            var w = Make(); w.Step(7.3f, default); for (int i = 0; i < 400; ++i) w.Step(1f/60, default);
            var a = new W.Walker[w.Count]; w.Capture(a, out double ca, out int na);
            w.Step(0, default); w.Step(float.NaN, default); w.Step(-1, default);
            var b = new W.Walker[w.Count]; w.Capture(b, out double cb, out int nb);
            Check(Same(a, b) && ca == cb, "pause: zero, negative and NaN frames leave every walker bit-identical");
            var x = Make(); var y = Make();
            for (int i = 0; i < 40; ++i) { x.Step(.25f, default); for (int k = 0; k < 30; ++k) y.Step(1f/120, default); }
            var xa = new W.Walker[x.Count]; var ya = new W.Walker[y.Count]; x.Capture(xa, out _, out _); y.Capture(ya, out _, out _);
            float d = 0; for (int i = 0; i < xa.Length; ++i) d = Max(d, Vector2.Distance(xa[i].Position, ya[i].Position));
            Check(d < 1e-4f, $"stalled 0.25 s frames match 30 x 1/120 s ticks (max difference {d*1000:F3} mm)");
            var z = Make(); var z0 = new W.Walker[z.Count]; z.Capture(z0, out _, out _); z.Step(5, default);
            var z1 = new W.Walker[z.Count]; z.Capture(z1, out _, out _);
            float jump = 0; for (int i = 0; i < z0.Length; ++i) jump = Max(jump, Vector2.Distance(z0[i].Position, z1[i].Position));
            Check(jump <= .25f * W.DryPace + 1e-3f, $"a 5 s hitch is clamped to 0.25 s: largest move {jump:F3} m");
        }
        // 9. F9: capture, run, restore, run again.
        {
            var w = Make(); var cars = Stream(6, 15, true); Run(w, cars, 30, 60);
            var snap = new W.Walker[w.Count]; w.Capture(snap, out double clock, out int n0);
            var carState = new List<(float, float)>(); foreach (var c in cars) carState.Add((c.T, c.V));
            Run(w, cars, 10, 60); var first = new W.Walker[w.Count]; w.Capture(first, out _, out int n1);
            w.Restore(snap, clock, n0); for (int i = 0; i < cars.Count; ++i) { cars[i].T = carState[i].Item1; cars[i].V = carState[i].Item2; }
            Run(w, cars, 10, 60); var second = new W.Walker[w.Count]; w.Capture(second, out _, out int n2);
            Check(Same(first, second) && n1 == n2, "F9: restoring a snapshot and replaying 10 s gives bit-identical walkers");
        }
        // 10. Rain: umbrellas wait clear of the kerb, slower pace, no jump on change.
        {
            var w = Make(); var s = Run(w, Stream(6, 15, true), 150, 60, t => t > 40 && t < 100);
            // Hold the kerb with a parked car on the stripes so walkers wait in the rain.
            var r = Make(); r.Rain = true; float minKerb = float.MaxValue;
            var blocker = new[] { new W.Car(centre, forward, 0, DriveModel.HalfWidth, DriveModel.HalfLength) };
            for (int f = 0; f < 60 * 60; ++f) { r.Step(1f/60, blocker);
                for (int i = 0; i < r.Count; ++i) if (r[i].Phase == W.Phase.Wait && r[i].Timer > 1)
                    minKerb = Min(minKerb, Abs(r.Across(r[i].Position)) - 2.897f - W.Umbrella); }
            Check(s.Conflicts == 0 && s.MaxStep <= maxTick && s.OffPhaseOnRoad == 0 && minKerb >= .149f,
                  $"rain from 40 s to 100 s: {Fmt(s)}; waiting umbrella edge {minKerb:F3} m behind the kerb");
            var dry = Make(); var wet = Make(); wet.Rain = true;
            Check(wet.CrossTime(0, -1) > dry.CrossTime(0, -1),
                  $"rain crossing budget {wet.CrossTime(0, -1):F2} s vs dry {dry.CrossTime(0, -1):F2} s (slower pace, longer margin)");
        }
        // 11. Travel.
        {
            var w = Make(); w.Step(20, default); for (int i = 0; i < 1200; ++i) w.Step(1f/60, default);
            var a = new W.Walker[w.Count]; w.Capture(a, out _, out _);
            bool near = w.Relocate(centre + new Vector2(30, 0)); var b = new W.Walker[w.Count]; w.Capture(b, out _, out _);
            bool far = w.Relocate(centre + new Vector2(300, 0));
            Check(!near && Same(a, b) && far, "travel: re-seed only when the player lands 80 m or more away; nearby arrival keeps every walker");
        }
        // 12. Allocation.
        {
            var w = Make(); var cars = new W.Car[] { new W.Car(centre - forward * 30, forward, 8, DriveModel.HalfWidth, DriveModel.HalfLength) };
            var snap = new W.Walker[w.Count];
            for (int i = 0; i < 1000; ++i) w.Step(1f/60, cars);
            long before = GC.GetAllocatedBytesForCurrentThread();
            for (int i = 0; i < 100000; ++i) { w.Step(1f/60, cars); w.Occupied(true, out _); w.Capture(snap, out _, out _); }
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            Check(bytes == 0, $"allocation: {bytes} B over 100,000 frames with Step, Occupied and Capture");
        }
        Lines.Add($"{passed} passed, {failed} failed");
        Console.WriteLine($"{passed} passed, {failed} failed");
        return failed == 0 ? 0 : 1;
    }

    static bool Same(W.Walker[] a, W.Walker[] b)
    {
        for (int i = 0; i < a.Length; ++i)
            if (a[i].Position != b[i].Position || a[i].Phase != b[i].Phase || a[i].Side != b[i].Side ||
                a[i].Timer != b[i].Timer || a[i].Cycle != b[i].Cycle || a[i].Aborts != b[i].Aborts) return false;
        return true;
    }
}
