using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.CompilerServices;
using PragueDrive;
using PragueDrive.LookBack;
using static System.Math;

// Offline replay check for StreetMotionTape against the real lane traffic and
// both tram services. Usage: dotnet run -c Release [-- renderHz tapeHz seconds]
static class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));
    static int failures;

    static void Check(bool ok, string what)
    {
        Console.WriteLine((ok ? "ok   " : "FAIL ") + what);
        if (!ok) failures++;
    }

    static StreetVehicles Fleet() => new StreetVehicles(new StreetTram(File.ReadAllText(Data("Track.csv"))), Ground,
        File.ReadAllText(Data("Lanes.csv")),
        new StreetTram(File.ReadAllText(Data("ReturnTrack.csv")), returnService: true));

    // Live truth for one drawn frame.
    struct Truth
    {
        public double Time;
        public StreetCarPose[] Cars;
        public StreetTramPose[] Trams;
    }

    static Truth Snapshot(double time, StreetVehicles v)
    {
        var t = new StreetMotionTape(v.Traffic.Count, 2, 1, 10);
        StreetMotionCapture.Record(t, 0, v);
        var cars = new StreetCarPose[v.Traffic.Count];
        var trams = new StreetTramPose[2];
        t.TrySample(0, cars, trams);
        return new Truth { Time = time, Cars = cars, Trams = trams };
    }

    static long Hash(StreetVehicles v)
    {
        long h = 17;
        foreach (var b in v.Boxes) h = h * 31 + BitConverter.SingleToInt32Bits(b.X) * 7 + BitConverter.SingleToInt32Bits(b.Z);
        h = h * 31 + BitConverter.DoubleToInt64Bits(v.Tram.Station) + BitConverter.DoubleToInt64Bits(v.ReturnTram.Station);
        return h;
    }

    static int Main(string[] args)
    {
        Check(Unsafe.SizeOf<StreetCarPose>() == StreetMotionTape.CarBytes, $"car entry {Unsafe.SizeOf<StreetCarPose>()} B");
        Check(Unsafe.SizeOf<StreetTramPose>() == StreetMotionTape.TramBytes, $"tram entry {Unsafe.SizeOf<StreetTramPose>()} B");
        var rows = new List<string> { "render_hz,tape_hz,frames_compared,worst_car_m,worst_yaw_deg,worst_tram_m,visibility_mismatches,offstage_events,respawns,bytes,capacity" };
        int[] renders = args.Length > 0 ? new[] { int.Parse(args[0]) } : new[] { 30, 60, 144 };
        int[] tapes = args.Length > 1 ? new[] { int.Parse(args[1]) } : new[] { 30, 60 };
        double seconds = args.Length > 2 ? double.Parse(args[2]) : 600;
        foreach (int render in renders)
        foreach (int tapeHz in tapes)
            rows.Add(Accuracy(render, tapeHz, seconds));
        Behaviour();
        File.WriteAllLines(Path.Combine(Directory.GetCurrentDirectory(), "results.csv"), rows);
        foreach (var r in rows) Console.WriteLine(r);
        Console.WriteLine(failures == 0 ? "All street motion checks passed" : $"{failures} failures");
        return failures == 0 ? 0 : 1;
    }

    // Record a long drive at the given render rate; compare the tape against every
    // drawn frame still inside the 10 s window once per simulated 10 s.
    static string Accuracy(int render, int tapeHz, double seconds)
    {
        var v = Fleet();
        var gt = new DriveModel();
        var start = Map.Starts[0];
        gt.Reset(start.X, start.Z, start.Yaw);
        var tape = StreetMotionCapture.Tape(v, 12, tapeHz);
        var history = new Queue<Truth>();
        var cars = new StreetCarPose[v.Traffic.Count];
        var trams = new StreetTramPose[2];
        double dt = 1.0 / render, time = 0, worstCar = 0, worstYaw = 0, worstTram = 0;
        int mismatches = 0, frames = 0;
        var wasVisible = new bool[v.Traffic.Count];
        int offstage = 0, respawns = 0;
        float lastTramStation = float.NaN, returnMin = float.MaxValue, returnMax = float.MinValue;
        for (int f = 0; f < seconds * render; f++)
        {
            // Move the parked GT around the district every 120 s so lanes cycle offstage.
            if (f > 0 && f % (120 * render) == 0)
            {
                var p = Map.Starts[(f / (120 * render)) % Map.Starts.Count];
                gt.Reset(p.X, p.Z, p.Yaw);
                v.MakeRoom(gt);
            }
            v.Step(gt, (float)dt);
            time += dt;
            StreetMotionCapture.Record(tape, time, v);
            var now = Snapshot(time, v);
            for (int i = 0; i < wasVisible.Length; i++)
            {
                if (wasVisible[i] && !now.Cars[i].Visible) offstage++;
                if (!wasVisible[i] && now.Cars[i].Visible && f > 0) respawns++;
                wasVisible[i] = now.Cars[i].Visible;
            }
            if (!float.IsNaN(lastTramStation) && Abs(now.Trams[0].Station - lastTramStation) > 5) respawns++;
            lastTramStation = now.Trams[0].Station;
            returnMin = MathF.Min(returnMin, now.Trams[1].Station);
            returnMax = MathF.Max(returnMax, now.Trams[1].Station);
            history.Enqueue(now);
            while (history.Peek().Time < time - 10) history.Dequeue();
            if (f % (10 * render) != 10 * render - 1) continue;
            foreach (var truth in history)
            {
                if (!tape.TrySample(truth.Time, cars, trams)) { mismatches++; continue; }
                frames++;
                for (int i = 0; i < cars.Length; i++)
                {
                    var a = truth.Cars[i]; var b = cars[i];
                    if (a.Visible != b.Visible) { mismatches++; continue; }
                    if (!a.Visible) continue;
                    worstCar = Max(worstCar, Sqrt((a.X - b.X) * (a.X - b.X) + (a.Z - b.Z) * (a.Z - b.Z)));
                    worstYaw = Max(worstYaw, Abs(IEEERemainder(a.Yaw - b.Yaw, 360)));
                }
                for (int i = 0; i < 2; i++)
                    worstTram = Max(worstTram, Abs(truth.Trams[i].Station - trams[i].Station));
            }
        }
        Console.WriteLine($"info {render}/{tapeHz} Hz return tram station range {returnMin:0.0}–{returnMax:0.0}");
        Check(mismatches == 0, $"{render} Hz drawn, {tapeHz} Hz tape: visibility agrees on every drawn frame ({frames} frames)");
        // The lane model moves in 120 Hz ticks, so a 144 Hz frame can repeat the
        // previous position; the tape blends through that step (at most one tick).
        Check(worstCar < .12, $"{render}/{tapeHz} Hz worst car position error {worstCar:0.0000} m");
        Check(worstTram < .12, $"{render}/{tapeHz} Hz worst tram station error {worstTram:0.0000} m");
        return $"{render},{tapeHz},{frames},{worstCar:0.000000},{worstYaw:0.0000},{worstTram:0.000000},{mismatches},{offstage},{respawns},{tape.Bytes},{tape.Capacity}";
    }

    static void Behaviour()
    {
        const int Hz = 60;
        var v = Fleet();
        var twin = Fleet();
        var gt = new DriveModel();
        var start = Map.Starts[0];
        gt.Reset(start.X, start.Z, start.Yaw);
        var tape = StreetMotionCapture.Tape(v);
        var cars = new StreetCarPose[v.Traffic.Count];
        var trams = new StreetTramPose[2];
        var again = new StreetCarPose[v.Traffic.Count];
        var againTrams = new StreetTramPose[2];
        double time = 0;
        void Frame(bool record = true)
        {
            v.Step(gt, 1f / Hz);
            twin.Step(gt, 1f / Hz);
            time += 1.0 / Hz;
            if (record) StreetMotionCapture.Record(tape, time, v);
        }

        // 1. Wait for the Anděl tram to leave a stop, then 4 s more.
        float lastDoors = 0; double left = -1; bool dwelt = false;
        for (int f = 0; f < 900 * Hz && (left < 0 || time < left + 4); f++)
        {
            Frame();
            if (v.Tram.Doors > 0) dwelt = true;
            if (dwelt && lastDoors > 0 && v.Tram.Doors == 0 && left < 0) left = time;
            lastDoors = v.Tram.Doors;
        }
        Check(left > 0, $"Anděl tram left a stop at {left:0.00} s");
        Console.WriteLine($"info return tram station {v.ReturnTram.Station:0.0}, out of service {v.ReturnTram.OutOfService}");

        // 2. Play backwards at -1x from the newest frame to the oldest across that stop.
        double from = tape.Newest, to = tape.Oldest;
        float prevStation = float.NaN, maxDoorsBack = 0, worstBackStep = 0;
        bool monotonic = true;
        for (double t = from; t >= to; t -= 1.0 / 240)
        {
            tape.TrySample(t, cars, trams);
            if (!float.IsNaN(prevStation))
            {
                if (trams[0].Station > prevStation + 1e-4f) monotonic = false;
                worstBackStep = MathF.Max(worstBackStep, prevStation - trams[0].Station);
            }
            prevStation = trams[0].Station;
            maxDoorsBack = MathF.Max(maxDoorsBack, trams[0].Doors);
        }
        Check(monotonic, "backwards across the stop: tram station never moves forwards");
        Check(maxDoorsBack > .99f, $"backwards across the stop: doors reopen to {maxDoorsBack:0.000}");
        Check(worstBackStep < .1f, $"backwards across the stop: largest step per 1/240 s {worstBackStep:0.0000} m");

        // 3. Pause and seek: repeated and out-of-order samples give the same frame.
        bool same = true;
        var rng = new Random(365);
        for (int k = 0; k < 2000; k++)
        {
            double t = to + rng.NextDouble() * (from - to);
            tape.TrySample(t, cars, trams);
            tape.TrySample(to + rng.NextDouble() * (from - to), again, againTrams);
            tape.TrySample(t, again, againTrams);
            for (int i = 0; i < cars.Length; i++) same &= cars[i].Equals(again[i]);
            for (int i = 0; i < 2; i++) same &= trams[i].Equals(againTrams[i]);
        }
        Check(same, "pause and random seek: 2,000 seeks repeat bit-identically");

        // 4. The replay never advances the fleet: compare with a twin never replayed.
        Check(Hash(v) == Hash(twin), "after replay, fleet identical to an unreplayed twin");
        for (int f = 0; f < 60 * Hz; f++) Frame();
        Check(Hash(v) == Hash(twin), "60 s later, still identical to the twin");

        // 5. Offstage and respawn are never blended. Sweep the tape finely and
        // compare each step with what the car could drive.
        double worstJump = 0;
        var prev = new StreetCarPose[cars.Length];
        bool first = true;
        // Force a reset: park the GT on a visible car and make room.
        int victim = -1;
        for (int i = 0; i < v.Traffic.Count; i++) if (v.Traffic.Boxes[i].HalfWidth > 0) { victim = i; break; }
        double resetAt = 0;
        if (victim >= 0)
        {
            var b = v.Traffic.Boxes[victim];
            gt.Reset(b.X, b.Z, v.Traffic.Yaw(victim));
            v.MakeRoom(gt); twin.MakeRoom(gt);
            resetAt = time;
            for (int f = 0; f < 6 * Hz; f++) Frame();
        }
        for (double t = tape.Oldest; t <= tape.Newest; t += 1.0 / 240)
        {
            tape.TrySample(t, cars, trams);
            if (!first)
                for (int i = 0; i < cars.Length; i++)
                {
                    if (!cars[i].Visible || !prev[i].Visible) continue;
                    double d = Sqrt((cars[i].X - prev[i].X) * (cars[i].X - prev[i].X) + (cars[i].Z - prev[i].Z) * (cars[i].Z - prev[i].Z));
                    if (cars[i].Epoch != prev[i].Epoch) continue;
                    worstJump = Max(worstJump, d);
                }
            Array.Copy(cars, prev, cars.Length);
            first = false;
        }
        Check(victim >= 0, $"reset: car {victim} parked offstage by MakeRoom at {resetAt:0.00} s");
        tape.TrySample(resetAt - .5, cars, trams);
        bool before = cars[Max(victim, 0)].Visible;
        tape.TrySample(resetAt + .05, cars, trams);
        bool after = cars[Max(victim, 0)].Visible;
        Check(before && !after, "reset: visible half a second before, hidden right after, no ghost between");
        Check(worstJump < 40.0 / 240 + .01, $"within an epoch the largest step per 1/240 s is {worstJump:0.0000} m");

        // 6. Scene transition: getting out clears the tape; nothing before it can play.
        double cleared = time;
        tape.Clear();
        for (int f = 0; f < 30 * Hz; f++) Frame(record: false); // on foot or riding: no recording
        for (int f = 0; f < 3 * Hz; f++) Frame();
        Check(!tape.TrySample(cleared - 1, cars, trams), "scene change: frames before it are gone");
        Check(tape.Oldest > cleared + 29.9, $"scene change: tape restarts at {tape.Oldest - cleared:0.00} s after the clear");

        // 7. Working memory and warm allocations.
        for (int f = 0; f < 15 * Hz; f++) Frame();
        long bytes = GC.GetAllocatedBytesForCurrentThread();
        for (int f = 0; f < 6000; f++)
        {
            time += 1.0 / Hz;
            StreetMotionCapture.Record(tape, time, v);
            tape.TrySample(time - (f % 600) / 60.0, cars, trams);
        }
        bytes = GC.GetAllocatedBytesForCurrentThread() - bytes;
        Check(bytes == 0, $"6,000 warm record+sample frames allocate {bytes} B");
        Check(tape.Bytes < 320_000, $"working memory {tape.Bytes} B for {tape.CarCount} cars and {tape.TramCount} trams, {tape.Capacity} frames");
    }
}
