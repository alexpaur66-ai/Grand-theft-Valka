using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// Tasks 302–304. PaceLine against the production HillRun, with the real GT on
// the real course (same driver as Checks/HillRun) and a kinematic walker for
// the edge cases. Exit status 1 on any failure.
static class Program
{
    static int failures;
    static string routeCsv;
    static HillRunCourse course;
    static DistrictGround district;

    static void Check(bool ok, string what)
    {
        Console.WriteLine($"{(ok ? "PASS" : "FAIL")}  {what}");
        if (!ok) failures++;
    }

    static int Main()
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        routeCsv = File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Route.csv"));
        course = new HillRunCourse(routeCsv);
        district = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var probe = new PaceLine(course);
        Console.WriteLine($"Course {course.Gates[0].Name} → {course.Gates[^1].Name}, {course.Finish - course.Start:F1} m, {course.Gates.Length - 1} lines after the start, {probe.Bins} trace bins of {PaceLine.BinMetres} m, key {probe.CourseKey}");
        Check(course.Gates.Length - 1 == 8, "eight timed lines after the start, as in HillRun");

        RealRuns();
        Walker.Suite();
        Console.WriteLine(failures == 0 ? "PASS  PaceLine" : $"FAIL  PaceLine ({failures} failures)");
        return failures == 0 ? 0 : 1;
    }

    // ---- Two contrasting real GT runs, both orders, three frame rates ----

    sealed class Trial
    {
        public readonly DriveChallenges Challenges = new DriveChallenges(routeCsv);
        public readonly PaceLine Pace;
        public HillRun Hill => Challenges.Hill;
        public Trial(bool withPace = true)
        {
            Challenges.Select(DriveChallenges.HillName);
            Pace = withPace ? Challenges.Pace : null;
        }
    }

    sealed class Drive
    {
        public string Label;
        public HillRunState State;
        public float Elapsed, Score;
        public bool NewBest;
        public readonly List<float> SplitDelta = new();     // HillRun's own split delta.
        public readonly List<float> FlashDelta = new();     // PaceLine's one-line flash.
        public readonly List<float> LiveBefore = new();     // PaceLine's live delta on the frame before each line.
        public float MinLive = float.MaxValue, MaxLive = float.MinValue;
        public int ActiveFrames, Frames;
        public float MeanGap;                                // Mean |you − best| progress while active.
    }

    static void RealRuns()
    {
        // Order 1: careful first, then the eager Route-law drive.
        var a = new Trial();
        var careful = GtDrive(a, 60, eager: false);
        float[] carefulTrace = Snapshot(a.Pace);
        Check(careful.State == HillRunState.Finished && a.Pace.Mode == PaceMode.Trace,
            $"careful GT 60 Hz finishes ({careful.Elapsed:F2} s, score {careful.Score:F1}) and becomes the pace (trace mode)");
        Check(careful.ActiveFrames == 0, "first ever run: nothing to compare, no pace shown");
        Check(Abs(a.Pace.ReferenceTime(a.Hill, course.Finish) - a.Hill.BestTime) == 0, "trace ends on HillRun's exact best time");
        var eager = GtDrive(a, 60, eager: true);
        Report(eager);
        Check(eager.State == HillRunState.Finished && eager.Elapsed < careful.Elapsed && eager.Score < careful.Score && !eager.NewBest,
            $"eager GT is quicker ({eager.Elapsed:F2} s) but scores lower ({eager.Score:F1}): score-first keeps the careful run");
        Check(Same(Snapshot(a.Pace), carefulTrace) && a.Pace.Mode == PaceMode.Trace, "the careful trace is unchanged after the quicker, lower-scoring run");
        Check(eager.MinLive < -1f && eager.LiveBefore.Count == 8 && eager.LiveBefore[^1] < 0,
            $"eager run reads early against the careful pace (live delta down to {eager.MinLive:F2} s)");
        CompareSplits(eager);

        // Order 2: eager first, then careful. Careful arrives later but scores higher, so it replaces the pace.
        var b = new Trial();
        GtDrive(b, 60, eager: true);
        float eagerTime = b.Hill.BestTime;
        var careful2 = GtDrive(b, 60, eager: false);
        Report(careful2);
        Check(careful2.NewBest && b.Pace.Mode == PaceMode.Trace && b.Hill.BestTime == careful2.Elapsed && careful2.Elapsed > eagerTime,
            "careful run after the eager one is late but higher-scoring, and becomes the new pace");
        Check(careful2.MaxLive > 1f && careful2.LiveBefore[^1] > 0, $"careful run reads late against the eager pace (live delta up to {careful2.MaxLive:F2} s)");
        Check(Same(Snapshot(b.Pace), carefulTrace), "same careful drive gives a bit-identical trace in either order");
        CompareSplits(careful2);

        // Frame rate: the careful trace at 30 and 144 Hz agrees with 60 Hz.
        foreach (int hz in new[] { 30, 144 })
        {
            var t = new Trial();
            GtDrive(t, hz, eager: false);
            float[] trace = Snapshot(t.Pace);
            float worst = 0;
            for (int i = 0; i < trace.Length; ++i) worst = Max(worst, Abs(trace[i] - carefulTrace[i]));
            Check(worst < .3f, $"careful trace at {hz} Hz within {worst:F3} s of 60 Hz at every bin");
        }

        // Saved score stays valid: the same drive without PaceLine stores the same HillRun string.
        var plain = new Trial(withPace: false);
        GtDrive(plain, 60, eager: false);
        Check(plain.Hill.ExportBest() == a.Hill.ExportBest(), "HillRun's stored best is byte-identical with and without PaceLine");

        // Round trip through the separate key.
        string hillBest = a.Hill.ExportBest(), pace = a.Pace.Export();
        var restored = new Trial();
        bool hillOk = restored.Hill.ImportBest(hillBest);
        Check(hillOk && restored.Pace.Import(pace, restored.Hill) && Same(Snapshot(restored.Pace), carefulTrace),
            $"export/import restores the exact trace ({pace.Length} characters, cap {PaceLine.MaxStoredChars})");
        // Even before the first Observe the restored pace is consistent; after one it stays.
        restored.Pace.Observe(restored.Hill, 1 / 60f);
        Check(restored.Pace.Mode == PaceMode.Trace, "restored pace survives the first frame");
        Corrupt(hillBest, pace);

        // Pin change mid-run, then back: reference kept, nothing recorded from the abandoned run.
        var drive = GtDrive(a, 60, eager: true, stopAfter: 40f);
        Check(a.Hill.State == HillRunState.Running && a.Pace.Active, $"eager run live 40 s in, live delta {a.Pace.LiveDelta:F2} s");
        a.Challenges.Select(null);
        Check(!a.Pace.Active && float.IsNaN(a.Pace.LiveDelta) && a.Pace.FlashRemaining == 0, "moving the pin away ends the comparison and clears the flash");
        a.Challenges.Select(DriveChallenges.HillName);
        Check(a.Pace.Mode == PaceMode.Trace && Same(Snapshot(a.Pace), carefulTrace), "reselecting the hill run keeps the careful pace");
        _ = drive;
        _ = GtDrive(a, 60, eager: false, stopAfter: 8f);
        Check(a.Pace.Active, "live comparison before vehicle change");
        a.Challenges.SetVehicle(false);
        Check(!a.Pace.Active && a.Pace.FlashRemaining == 0 && Same(Snapshot(a.Pace), carefulTrace),
              "switching vehicle hides the gap immediately and preserves the reference");
    }

    static void Report(Drive d)
    {
        var parts = new List<string>();
        for (int i = 0; i < d.SplitDelta.Count; ++i) parts.Add($"{d.SplitDelta[i]:+0.00;-0.00}");
        Console.WriteLine($"      {d.Label}: split deltas {string.Join(" ", parts)} s; live {d.MinLive:+0.00;-0.00}…{d.MaxLive:+0.00;-0.00} s; " +
                          $"shown {d.ActiveFrames}/{d.Frames} frames; mean |you−best| progress {d.MeanGap:F3}");
    }

    static void CompareSplits(Drive d)
    {
        bool flashes = d.FlashDelta.Count == d.SplitDelta.Count;
        float worst = 0;
        for (int i = 0; flashes && i < d.SplitDelta.Count; ++i)
        {
            flashes &= d.FlashDelta[i] == d.SplitDelta[i];
            worst = Max(worst, Abs(d.LiveBefore[i] - d.SplitDelta[i]));
        }
        Check(flashes && d.SplitDelta.Count == 8, $"{d.Label}: the early/late flash at each of the 8 lines is HillRun's own split delta");
        Check(worst < .25f, $"{d.Label}: live delta on the frame before each line is within {worst:F3} s of that line's split delta");
    }

    static float[] Snapshot(PaceLine pace)
    {
        // Rebuild from the public export so the checks use what would be stored.
        string s = pace.Export();
        if (s.Length == 0) return Array.Empty<float>();
        var v = s.Split(';')[7].Split(',');
        return Array.ConvertAll(v, x => float.Parse(x, CultureInfo.InvariantCulture));
    }

    static bool Same(float[] a, float[] b)
    {
        if (a.Length != b.Length) return false;
        for (int i = 0; i < a.Length; ++i) if (BitConverter.SingleToInt32Bits(a[i]) != BitConverter.SingleToInt32Bits(b[i])) return false;
        return true;
    }

    static void Corrupt(string hillBest, string pace)
    {
        var parts = pace.Split(';');
        var values = parts[7].Split(',');
        string With(int field, string value) { var p = (string[])parts.Clone(); p[field] = value; return string.Join(";", p); }
        string Values(Func<string[], string[]> edit) => With(7, string.Join(",", edit((string[])values.Clone())));
        var cases = new (string name, string text)[]
        {
            ("empty", ""),
            ("truncated", pace.Substring(0, pace.Length / 2)),
            ("other tag", With(0, "Pace")),
            ("version 2", With(1, "2")),
            ("other course key", With(2, "00000000")),
            ("other bin size", With(3, "5")),
            ("score not the stored best", With(4, "999")),
            ("time not the stored best", With(5, "1")),
            ("bin count off by one", With(6, (values.Length + 1).ToString())),
            ("one bin missing", Values(v => v[..^1])),
            ("NaN", Values(v => { v[50] = "NaN"; return v; })),
            ("infinity", Values(v => { v[50] = "Infinity"; return v; })),
            ("time runs backwards", Values(v => { v[60] = "0.5"; return v; })),
            ("start not zero", Values(v => { v[0] = "0.1"; return v; })),
            ("decimal comma", Values(v => { v[40] = v[40].Replace('.', ','); return v; })),
            ("splits disagree", Values(v => { for (int i = 100; i < 200; ++i) v[i] = v[99]; return v; })),
            ("too long", pace + new string(' ', PaceLine.MaxStoredChars)),
            ("negative count", With(6, "-1")),
        };
        foreach (var (name, text) in cases)
        {
            var t = new Trial();
            t.Hill.ImportBest(hillBest);
            t.Pace.Observe(t.Hill, 1 / 60f);
            bool ok = t.Pace.Import(text, t.Hill);
            t.Pace.Observe(t.Hill, 1 / 60f);
            if (ok || t.Pace.Mode != PaceMode.Gates || t.Hill.ExportBest() != hillBest)
                Check(false, $"corrupt pace ({name}) must fail closed and leave the HillRun best alone");
        }
        Check(true, $"{cases.Length} corrupt or mismatched pace strings fail closed; HillRun's best and gate-only pace remain");
        var none = new Trial();
        Check(!none.Pace.Import(pace, none.Hill) && none.Pace.Mode == PaceMode.None, "a pace without a HillRun best is refused");
    }

    // Same driver as Checks/HillRun (pure pursuit, parked-car offsets, corner law, 2.5 m/s² cap); eager keeps Route's uncapped law.
    static Drive GtDrive(Trial trial, int hz, bool eager, float stopAfter = float.PositiveInfinity)
    {
        var driver = new GtDriver();
        float dt = 1f / hz;
        var car = new DriveModel();
        car.SetEnvironment(district.Sample);
        car.SetObstacles(district.Obstacles);
        float s0 = course.Start - 40f;
        var f0 = Vector2.Normalize(driver.At(s0 + 2) - driver.At(s0 - 2));
        var p0 = driver.At(s0);
        car.Reset(p0.X, p0.Y, Atan2(f0.X, f0.Y) * 180f / PI);
        var tram = new StreetTram(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Track.csv")));
        var vehicles = new StreetVehicles(tram, district, File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Lanes.csv")));
        car.SetMovingObstacles(vehicles.Boxes);
        vehicles.MakeRoom(car);
        for (int i = 0; i < hz * 4; ++i) vehicles.Step(car, .25f);
        for (int i = 0; i < hz; ++i) { vehicles.Step(car, dt); car.Step(dt, 0, 0, 0, true); }
        var run = trial.Hill;
        var refusal = trial.Challenges.Arm(car, onFoot: false);
        if (refusal != HillRunRefusal.None) throw new Exception($"Arm refused from rest: {refusal}");
        var d = new Drive { Label = $"{(eager ? "eager" : "careful")} {hz} Hz" };
        float stopAt = course.Finish + 25f, gapSum = 0, lastLive = float.NaN;
        int lastSplits = 0;
        for (int n = 0; n < 600 * hz; ++n)
        {
            float s = course.Locate(car.X, car.Z).station;
            if (run.State == HillRunState.Finished && car.Kph < .1f) break;
            if (run.State == HillRunState.Void) break;
            if (run.State == HillRunState.Running && run.Elapsed >= stopAfter) break;
            var forward = new Vector2(Sin(car.Yaw * PI / 180), Cos(car.Yaw * PI / 180));
            float speed = car.Speed;
            float steer = driver.Steer(new Vector2(car.X, car.Z), forward, speed);
            float desired = driver.Target(s, stopAt);
            float resist = .32f + .054f * speed + .0011f * speed * speed;
            float force = 2.5f * (desired - speed) + resist;
            if (!eager) force = Min(force, 2.5f + resist);
            float traction = 5.79f * (1f - .66f * speed * speed / (24.5f * 24.5f));
            float gas = Math.Clamp(force / traction, 0, 1), brake = Math.Clamp(-force / 9.6f, 0, 1);
            vehicles.Step(car, dt);
            car.Step(dt, gas, brake, steer, stopAt - s < 1.8f);
            if (trial.Pace == null)
            {
                // Independent control. Bypass DriveChallenges.Step, which now owns the pace.
                var sample = HillRunSample.Of(car, dt, inCar: true);
                sample.Teleported = car.RestoredSafePose;
                run.Update(sample);
                continue;
            }
            trial.Challenges.Step(car, dt, onFoot: false);
            if (lastSplits == 0 && trial.Pace.FlashRemaining > 0)
            {
                float time = run.Elapsed, remaining = trial.Pace.FlashRemaining;
                trial.Challenges.Step(car, .25f, onFoot: false, paused: true);
                Check(run.Elapsed == time && trial.Pace.FlashRemaining == remaining,
                      "pausing freezes both elapsed time and the last line display");
            }
            if (run.Splits.Count > lastSplits)
            {
                d.SplitDelta.Add(run.Splits[^1].DeltaTime);
                d.FlashDelta.Add(trial.Pace.FlashDelta);
                d.LiveBefore.Add(lastLive);
                lastSplits = run.Splits.Count;
            }
            if (run.State == HillRunState.Running)
            {
                d.Frames++;
                if (trial.Pace.Active)
                {
                    d.ActiveFrames++;
                    d.MinLive = Min(d.MinLive, trial.Pace.LiveDelta);
                    d.MaxLive = Max(d.MaxLive, trial.Pace.LiveDelta);
                    gapSum += Abs(trial.Pace.YouProgress - trial.Pace.BestProgress);
                }
                lastLive = trial.Pace.LiveDelta;
            }
        }
        d.State = run.State;
        d.Elapsed = run.Elapsed;
        d.Score = run.Score;
        d.NewBest = run.NewBest;
        d.MeanGap = d.ActiveFrames > 0 ? gapSum / d.ActiveFrames : 0;
        return d;
    }

    sealed class GtDriver
    {
        readonly List<(float s, Vector2 p)> path = new();
        readonly List<(float s, float speed)> corners = new();
        readonly List<(float s, Vector2 bias)> bays = new();

        public GtDriver()
        {
            var lines = routeCsv.Replace("\r", "").Split('\n', StringSplitOptions.RemoveEmptyEntries);
            for (int i = 1; i < lines.Length; ++i)
            {
                var v = lines[i].Split(',');
                path.Add((float.Parse(v[0]), new Vector2(float.Parse(v[1]), float.Parse(v[3]))));
            }
            for (int i = 1; i < path.Count - 1; ++i)
            {
                var a = Vector2.Normalize(path[i].p - path[i - 1].p);
                var b = Vector2.Normalize(path[i + 1].p - path[i].p);
                float angle = Acos(Math.Clamp(Vector2.Dot(a, b), -1f, 1f));
                if (angle > .07f) corners.Add((path[i].s, Max(2.6f, Sqrt(13f / angle))));
            }
            foreach (var box in district.Obstacles)
            {
                var centre = new Vector2(box.X, box.Z);
                var (s, distance) = course.Locate(centre.X, centre.Y);
                if (distance > box.HalfWidth + box.HalfLength + DriveModel.HalfWidth + .5f) continue;
                var along = Vector2.Normalize(At(s + 1) - At(s - 1));
                var right = new Vector2(along.Y, -along.X);
                var axis = new Vector2(box.S, box.C);
                float width = box.HalfWidth * Abs(Vector2.Dot(axis, along)) + box.HalfLength * Abs(Vector2.Dot(axis, right));
                float room = distance - width - DriveModel.HalfWidth;
                if (room >= .5f) continue;
                float side = Sign(Vector2.Dot(centre - At(s), right));
                bays.Add((s, -side * right * Min(.5f, .82f - room)));
            }
        }

        public Vector2 At(float s) { var (x, z) = course.At(s); return new Vector2(x, z); }

        Vector2 Aim(float s)
        {
            var aim = At(s);
            foreach (var bay in bays)
            {
                float t = Math.Clamp((22 - Abs(s - bay.s)) / 15, 0, 1);
                aim += bay.bias * (t * t * (3 - 2 * t));
            }
            return aim;
        }

        public float Target(float s, float stopAt)
        {
            float speed = Min(13.5f, Sqrt(5f * Max(0f, stopAt - s)));
            foreach (var corner in corners)
            {
                if (corner.s < s - 4f) continue;
                if (corner.s > s + 55f) break;
                float room = Max(0, corner.s - s - 6f);
                speed = Min(speed, Sqrt(corner.speed * corner.speed + 5.2f * room));
            }
            return speed;
        }

        public float Steer(Vector2 centre, Vector2 forward, float speed)
        {
            var right = new Vector2(forward.Y, -forward.X);
            var rear = centre - DriveModel.Axle * forward;
            float rearS = course.Locate(rear.X, rear.Y).station;
            var target = Aim(rearS + 3.5f + .47f * speed) - rear;
            float curvature = 2f * Vector2.Dot(target, right) / Max(.01f, target.LengthSquared());
            float lockAngle = .637f / (1 + .0049f * speed * speed);
            return Math.Clamp(1.3f * Atan(2f * DriveModel.Axle * curvature) / lockAngle, -1, 1);
        }
    }

    // ---- Kinematic walker along the route line for the edge cases ----

    sealed class Walker
    {
        public double S;
        public float Speed;
        public bool Paused, Teleported;
        readonly HillRun run;
        readonly PaceLine pace;
        public Walker(HillRun run, PaceLine pace) { this.run = run; this.pace = pace; S = course.Start - 20; }

        HillRunSample Sample(float dt) => SampleAt((float)S, dt);

        HillRunSample SampleAt(float s, float dt)
        {
            var (x, z) = course.At(s);
            return new HillRunSample { Seconds = dt, Paused = Paused, InCar = true, X = x, Z = z, Speed = Speed, Yaw = 0, Teleported = Teleported };
        }

        public void Arm()
        {
            S = course.Start - 20;
            float keep = Speed;
            Speed = 0;
            if (run.Arm(Sample(1 / 60f)) != HillRunRefusal.None) throw new Exception("walker could not arm");
            Speed = keep;
        }

        public void Step(float dt)
        {
            if (!Paused) S += Speed * dt;
            run.Update(Sample(dt));
            pace.Observe(run, dt, Paused);
        }

        public void To(float s, float hz)
        {
            for (int i = 0; i < 2_000_000 && S < s && run.State != HillRunState.Void && run.State != HillRunState.Finished; ++i) Step(1 / hz);
        }

        public void Go(Vector2 from, Vector2 to)
        {
            int n = (int)Ceiling(Vector2.Distance(from, to) / 12f * 60f);
            for (int i = 1; i <= n && run.State == HillRunState.Running; ++i)
            {
                var p = Vector2.Lerp(from, to, i / (float)n);
                run.Update(new HillRunSample { Seconds = 1 / 60f, InCar = true, X = p.X, Z = p.Y, Speed = 12, Yaw = 0 });
                pace.Observe(run, 1 / 60f);
            }
        }

        public void Finish(float hz)
        {
            To(course.Finish + 5, hz);
            pace.Observe(run, 0);
        }

        // A full run at a constant speed from a fresh arm.
        public static void Lap(HillRun run, PaceLine pace, float speed, float hz = 60)
        {
            var w = new Walker(run, pace) { Speed = speed };
            w.Arm();
            w.Finish(hz);
        }

        public static void Suite()
        {
            var run = new HillRun(course);
            var pace = new PaceLine(course);

            // Ties and score-first ordering with an exactly known clock.
            Lap(run, pace, 12);
            float t12 = run.BestTime;
            string first = pace.Export();
            Check(run.State == HillRunState.Finished && run.Score == HillRun.FullScore && pace.Mode == PaceMode.Trace,
                $"walker 12 m/s: {run.Elapsed:F4} s, score {run.Score:F1}, adopted as pace");
            Lap(run, pace, 12);
            Check(!run.NewBest && pace.Export() == first, "an exact tie (same score, same time) keeps the existing pace");
            Lap(run, pace, 11);
            Check(!run.NewBest && pace.Export() == first, "same score, slower: pace unchanged");
            var w15 = new Walker(run, pace) { Speed = 15 };   // 54 km/h: speeding costs score.
            w15.Arm();
            w15.To(course.Start + 600, 60);
            float live15 = pace.LiveDelta;
            float expect = (600 / 15f) - (600 / 12f);
            w15.Finish(60);
            Check(run.Score < HillRun.FullScore && run.Elapsed < t12 && !run.NewBest && pace.Export() == first,
                $"15 m/s is faster ({run.Elapsed:F2} s) but speeding (score {run.Score:F1}): score-first keeps the 12 m/s pace");
            Check(Abs(live15 - expect) < .05f, $"live delta 600 m in is {live15:F3} s against exact {expect:F3} s");
            Lap(run, pace, 13);
            Check(run.NewBest && run.Score == HillRun.FullScore && pace.Mode == PaceMode.Trace && pace.Export() != first,
                "same full score and quicker (13 m/s) replaces the pace");
            string pace13 = pace.Export();

            // Progress toward the next line, against the exact 13 m/s pace, while driving 12 m/s.
            var w = new Walker(run, pace) { Speed = 12 };
            w.Arm();
            w.To(course.Gates[3].Station + 100, 60);
            float s = (float)w.S, a = course.Gates[3].Station, b = course.Gates[4].Station;
            float bestS = course.Start + 13f * run.Elapsed;
            Check(Abs(pace.YouProgress - (s - a) / (b - a)) < .01f && Abs(pace.BestProgress - Math.Clamp((bestS - a) / (b - a), 0, 1)) < .01f,
                $"progress toward {course.Gates[4].Name}: you {pace.YouProgress:F3}, best {pace.BestProgress:F3}");

            // Pause: nothing moves, flash frozen.
            w.To(course.Gates[4].Station + 12, 60);
            float flash = pace.FlashRemaining, live = pace.LiveDelta, gate = pace.FlashGate;
            w.Paused = true;
            for (int i = 0; i < 600; ++i) w.Step(1 / 60f);
            w.Paused = false;
            Check(flash > 0 && pace.FlashRemaining == flash && pace.LiveDelta == live && gate == 4,
                $"10 s of pause freeze the live delta ({live:F3} s) and the line-{gate} flash ({flash:F2} s left)");
            for (int i = 0; i < 182; ++i) w.Step(1 / 60f);   // 3.03 s, 36.4 m: still short of line 5.
            Check(pace.FlashRemaining == 0 && pace.FlashGate == 4, "the line flash clears after 4 s of play");
            w.To(course.Gates[5].Station + 1, 60);
            Check(pace.FlashGate == 5 && pace.FlashRemaining > 3.9f, "the next line replaces it; only one line is shown at a time");

            // Abandoned run: cancel mid-course.
            run.Cancel();
            pace.Observe(run, 1 / 60f);
            Check(!pace.Active && pace.Export() == pace13, "a cancelled run leaves the pace unchanged and hides the comparison");

            // Restart: abandon, re-arm, run again; only the new attempt is recorded.
            run.Dismiss();
            var r = new Walker(run, pace) { Speed = 14 };     // 50.4 km/h: just over the limit.
            r.Arm();
            r.To(course.Start + 300, 60);
            run.Cancel();
            pace.Observe(run, 1 / 60f);
            Lap(run, pace, 13.5f);
            Check(run.NewBest && pace.Mode == PaceMode.Trace && Abs(pace.ReferenceTime(run, course.Start + 300) - 300 / 13.5f) < .02f,
                "a restart records only the new attempt (13.5 m/s trace exact at 300 m)");
            string pace135 = pace.Export();

            // Teleport during a run.
            var t = new Walker(run, pace) { Speed = 16 };
            t.Arm();
            t.To(course.Start + 500, 60);
            t.Teleported = true;
            t.Step(1 / 60f);
            Check(run.VoidReason == HillRunVoid.Discontinuity && !pace.Active && pace.Export() == pace135, "a teleport voids the run and nothing is kept");

            // Shortcut: the cut from Checks/HillRun, outside split 4's line and across split 5, inside the corridor.
            var j = new Walker(run, pace) { Speed = 12 };
            j.Arm();
            j.To(course.Gates[4].Station - 31, 60);
            var g4 = course.Gates[4];
            var side = new Vector2(-g4.DirZ, g4.DirX);
            var cut0 = new Vector2(g4.X, g4.Z) - 6 * new Vector2(g4.DirX, g4.DirZ) + 13 * side;
            var cut1 = new Vector2(course.Gates[5].X, course.Gates[5].Z) + 3 * new Vector2(course.Gates[5].DirX, course.Gates[5].DirZ);
            var (hx, hzz) = course.At((float)j.S);
            j.Go(new Vector2(hx, hzz), cut0);
            j.Go(cut0, cut1);
            Check(run.VoidReason == HillRunVoid.SkippedGate && !pace.Active && pace.Export() == pace135, $"a shortcut past split 4 voids ({run.VoidReason}) and the pace stays");

            // Old saved best without a pace: gate-only mode compares at lines.
            var old = new HillRun(course);
            var oldPace = new PaceLine(course);
            Check(old.ImportBest(run.ExportBest()), "an existing HillRun best string still imports unchanged");
            oldPace.Observe(old, 1 / 60f);
            Check(oldPace.Mode == PaceMode.Gates, "without a stored pace the comparison falls back to the eight split times");
            var g = new Walker(old, oldPace) { Speed = 12 };
            g.Arm();
            g.To(course.Gates[2].Station - 1, 60);
            float expected = (course.Gates[2].Station - 1 - course.Start) * (1 / 12f - 1 / 13.5f);
            Check(Abs(oldPace.LiveDelta - expected) < .05f, $"gate-only live delta before line 2: {oldPace.LiveDelta:F3} s (straight-line estimate {expected:F3} s)");
            g.Finish(60);
            Check(old.State == HillRunState.Finished && !old.NewBest && oldPace.Mode == PaceMode.Gates, "a slower run in gate-only mode keeps gate mode");

            // Frame rate: exact walker trace at 10, 30, 144 Hz equals 60 Hz to float precision.
            float worst = 0;
            foreach (float hz in new[] { 10f, 30f, 144f, 240f })
            {
                var rr = new HillRun(course);
                var pp = new PaceLine(course);
                Lap(rr, pp, 13.5f, hz);
                for (int i = 0; i < pp.Bins; ++i)
                {
                    float st = Min(course.Finish, course.Start + i * PaceLine.BinMetres);
                    worst = Max(worst, Abs(pp.ReferenceTime(rr, st) - (st - course.Start) / 13.5f));
                }
            }
            Check(worst < .01f, $"13.5 m/s trace at 10/30/144/240 Hz within {worst * 1000:F2} ms of the exact clock at every bin");

            // Allocation: Observe is allocation-free once running.
            var ar = new HillRun(course);
            var ap = new PaceLine(course);
            ap.Import(pace135, ar);     // refused (no best): stays None.
            Lap(ar, ap, 13);
            var aw = new Walker(ar, ap) { Speed = 12 };
            aw.Arm();
            aw.To(course.Start + 50, 60);
            long before = GC.GetAllocatedBytesForCurrentThread();
            for (int i = 0; i < 6000; ++i)
            {
                aw.S += 12 / 60.0;
                ar.Update(aw.SampleAt((float)aw.S, 1 / 60f));
                ap.Observe(ar, 1 / 60f);
            }
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            Check(bytes == 0 && ap.Active, $"6,000 running frames allocate {bytes} bytes");
        }
    }
}
