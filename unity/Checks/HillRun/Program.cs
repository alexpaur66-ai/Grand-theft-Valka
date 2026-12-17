using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// Tasks 167–169. The real GT drives the course with production physics,
// ground, parked cars, traffic and tram; a kinematic walker along the route
// line then exercises every rule of the HillRun state machine.
static class Program
{
    static int failures;
    static string routeCsv;
    static HillRunCourse course;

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
        CourseShape();
        var district = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var results = new List<(int hz, bool wet, HillRun run)>();
        foreach (bool wet in new[] { false, true })
            foreach (int hz in new[] { 30, 60, 144 })
                results.Add((hz, wet, new GtDriver(district, wet).Drive(hz)));
        RealDriveAgreement(results);
        var eager = new GtDriver(district, false).Drive(60, fullThrottle: true);
        var careful = results[1].run;
        Check(eager.State == HillRunState.Finished && eager.Score < careful.Score && eager.Elapsed < careful.Elapsed,
            $"same route with Checks/Route's full-throttle law: {eager.Elapsed:F1} s (careful {careful.Elapsed:F1} s), score {eager.Score:F1} (careful {careful.Score:F1})");
        Synthetic();
        Console.WriteLine(failures == 0 ? "PASS  HillRun" : $"FAIL  HillRun ({failures} failures)");
        return failures == 0 ? 0 : 1;
    }

    static void CourseShape()
    {
        var g = course.Gates;
        Console.WriteLine($"Course {g[0].Name} → {g[^1].Name}: {g[^1].Station - g[0].Station:F1} m along Route.csv, {g.Length - 2} intermediate splits");
        for (int i = 0; i < g.Length; ++i)
        {
            var (station, offset) = course.Locate(g[i].X, g[i].Z);
            Console.WriteLine($"  {i} {g[i].Name,-32} s {g[i].Station,7:F1} m  centre ({g[i].X,8:F1}, {g[i].Z,9:F1})  heading {Atan2(g[i].DirX, g[i].DirZ) * 180 / PI,7:F1}°");
            if (Abs(station - g[i].Station) > .5f || offset > .01f) Check(false, $"gate {g[i].Name} does not sit on the route");
        }
        Check(g.Length - 2 >= 6 && g.Length - 2 <= 10, "six to ten ordered, named split lines between start and finish");
        // Gate lines must not overlap each other's crossing segments.
        float closest = float.MaxValue;
        for (int i = 1; i < g.Length; ++i) closest = Min(closest, g[i].Station - g[i - 1].Station);
        Check(closest > 2 * 12f * .5f, $"neighbouring lines at least {closest:F1} m apart along the route");
    }

    static void RealDriveAgreement(List<(int hz, bool wet, HillRun run)> results)
    {
        foreach (bool wet in new[] { false, true })
        {
            float lo = float.MaxValue, hi = 0, sLo = float.MaxValue, sHi = 0;
            foreach (var r in results)
            {
                if (r.wet != wet) continue;
                lo = Min(lo, r.run.Elapsed); hi = Max(hi, r.run.Elapsed);
                sLo = Min(sLo, r.run.Score); sHi = Max(sHi, r.run.Score);
            }
            string label = wet ? "wet" : "dry";
            Check(hi - lo < .02f * lo, $"{label} times agree across 30/60/144 Hz: {lo:F2}–{hi:F2} s");
            Check(sHi - sLo <= 25f, $"{label} scores agree across frame rates: {sLo:F1}–{sHi:F1}");
        }
    }

    // ---- Kinematic walker for the rule checks ----

    sealed class Walker
    {
        public double S;
        // The walker follows the route line but reports its own heading, which
        // only YawRate turns, so that polyline vertices do not read as swerves.
        public float Offset, Speed = 12f, Yaw, YawRate;
        public bool InCar = true, Paused, Teleported, Airborne;
        public float Impact, Pavement;
        public readonly HillRun Run;
        public Walker(HillRun run, float s) { Run = run; S = s; }

        public HillRunSample Sample(float dt, float speedSign = 1)
        {
            var (x, z) = course.At((float)S);
            var (ax, az) = course.At((float)S - 1);
            var (bx, bz) = course.At((float)S + 1);
            float dx = bx - ax, dz = bz - az, len = Sqrt(dx * dx + dz * dz);
            x += Offset * dz / len;
            z += Offset * -dx / len;
            return new HillRunSample
            {
                Seconds = dt, Paused = Paused, InCar = InCar, X = x, Z = z, Speed = Speed * speedSign, Yaw = Yaw,
                Impact = Impact, Pavement = Pavement, Airborne = Airborne, Teleported = Teleported,
            };
        }

        public void Step(float dt, float speed)
        {
            Speed = Abs(speed);
            if (!Paused) { S += speed * dt; Yaw += YawRate * dt; }
            Run.Update(Sample(dt, Sign(speed) == 0 ? 1 : Sign(speed)));
        }

        public void DriveTo(float s, float hz, float speed = 12f)
        {
            float dt = 1f / hz;
            for (int i = 0; i < 100000 && S < s && Run.State != HillRunState.Void && Run.State != HillRunState.Finished; ++i)
                Step(dt, speed);
        }
    }

    static Walker ArmedWalker(float hz = 60, HillRun run = null)
    {
        run ??= new HillRun(course);
        var w = new Walker(run, course.Start - 20f) { Speed = 0 };
        var refusal = run.Arm(w.Sample(1f / hz));
        if (refusal != HillRunRefusal.None) throw new Exception($"Arm refused: {refusal}");
        return w;
    }

    static void Synthetic()
    {
        var c = course;
        // Arming rules.
        {
            var run = new HillRun(c);
            var w = new Walker(run, c.Start - 20f) { Speed = 5 };
            Check(run.Arm(w.Sample(1 / 60f)) == HillRunRefusal.Moving, "arm refused while moving");
            w.Speed = 0; w.InCar = false;
            Check(run.Arm(w.Sample(1 / 60f)) == HillRunRefusal.NotInCar, "arm refused on foot");
            w.InCar = true; w.S = c.Start + 30;
            Check(run.Arm(w.Sample(1 / 60f)) == HillRunRefusal.NotAtStart, "arm refused past the start line");
            w.S = c.Start - 20; w.Offset = 20;
            Check(run.Arm(w.Sample(1 / 60f)) == HillRunRefusal.NotAtStart, "arm refused 20 m off the route");
            w.Offset = 0;
            // Without arming, driving the whole course does nothing.
            var idle = new HillRun(c);
            var free = new Walker(idle, c.Start - 20f);
            free.DriveTo(c.Finish + 5, 60);
            Check(idle.State == HillRunState.Idle && idle.Splits.Count == 0, "unarmed free drive is never timed");
        }
        // Frame-rate independence of time and split times along the full course.
        float reference = float.NaN;
        foreach (float hz in new[] { 10f, 30f, 60f, 144f })
        {
            var w = ArmedWalker(hz);
            w.DriveTo(c.Finish + 5, hz);
            float expected = (c.Finish - c.Start) / 12f;
            Check(w.Run.State == HillRunState.Finished && Abs(w.Run.Elapsed - expected) < .002f,
                $"{hz} Hz kinematic run finishes in {w.Run.Elapsed:F4} s (exact {expected:F4} s), {w.Run.Splits.Count} splits, score {w.Run.Score:F1}");
            if (float.IsNaN(reference)) reference = w.Run.Splits[3].Time;
            Check(Abs(w.Run.Splits[3].Time - reference) < .002f, $"{hz} Hz split 4 at {w.Run.Splits[3].Time:F4} s");
        }
        // Approach mistakes: back over the start line and drive forwards again, then pause.
        {
            var w = ArmedWalker();
            w.DriveTo(c.Start + 3, 60, 3);
            // Clean rolling start. Now a fresh arm, roll over backwards before going.
            var run = new HillRun(c);
            var a = new Walker(run, c.Start - 5) { Speed = 0 };
            run.Arm(a.Sample(1 / 60f));
            for (int i = 0; i < 60; ++i) a.Step(1 / 60f, -2f);   // Reversing away from the line.
            for (int i = 0; i < 60; ++i) a.Step(1 / 60f, 2f);    // And back to where it was.
            Check(run.State == HillRunState.Armed, "reversing during the approach keeps the run armed");
            a.DriveTo(c.Start + 10, 60, 4);
            Check(run.State == HillRunState.Running, "first forward crossing of the start line starts the run");
            float before = run.Elapsed;
            a.Paused = true;
            for (int i = 0; i < 600; ++i) a.Step(1 / 60f, 0);
            a.Paused = false;
            Check(run.State == HillRunState.Running && run.Elapsed == before, "ten seconds of pause add no time and keep the run");
            for (int i = 0; i < 120; ++i) a.Step(0, 4f);
            Check(run.State == HillRunState.Running && run.Elapsed == before, "zero-length frames add no time");
            // A stop and a short reverse mid-course is allowed.
            a.DriveTo(c.Gates[2].Station + 40, 60);
            for (int i = 0; i < 300; ++i) a.Step(1 / 60f, -4f);   // 20 m back, behind no line.
            Check(run.State == HillRunState.Running, "20 m reverse mid-course is allowed");
            a.DriveTo(c.Finish + 5, 60);
            Check(run.State == HillRunState.Finished, "run still finishes after the pause and the reverse");
        }
        // Voids.
        {
            var w = ArmedWalker(); w.DriveTo(c.Gates[2].Station + 40, 60);
            for (int i = 0; i < 600 && w.Run.State == HillRunState.Running; ++i) w.Step(1 / 60f, -6f);
            Check(w.Run.VoidReason == HillRunVoid.WrongWay, $"reversing back through split 2 voids: {w.Run.VoidReason}");

            w = ArmedWalker(); w.DriveTo(c.Gates[3].Station + 50, 60);
            w.Speed = 0; w.InCar = false; w.Step(1 / 60f, 0);
            Check(w.Run.VoidReason == HillRunVoid.LeftCar, $"stepping out of the GT voids: {w.Run.VoidReason}");

            w = ArmedWalker(); w.DriveTo(c.Gates[1].Station + 50, 60);
            w.S = c.Gates[2].Station + 5; w.Step(1 / 60f, 12);
            Check(w.Run.VoidReason == HillRunVoid.Discontinuity, $"a jump of a kilometre in one frame voids: {w.Run.VoidReason}");

            w = ArmedWalker(); w.DriveTo(c.Gates[1].Station + 50, 60);
            w.Teleported = true; w.Step(1 / 60f, 12);
            Check(w.Run.VoidReason == HillRunVoid.Discontinuity, "a caller-flagged reset or rollback voids");

            w = ArmedWalker(); w.DriveTo(c.Gates[1].Station + 50, 60);
            w.Airborne = true; w.Step(1 / 60f, 12);
            Check(w.Run.VoidReason == HillRunVoid.Jump, "an airborne flag voids");

            w = ArmedWalker(); w.DriveTo(c.Gates[1].Station + 50, 60);
            for (int i = 0; i < 600 && w.Run.State == HillRunState.Running; ++i) { w.Offset += .05f; w.Step(1 / 60f, 2); }
            Check(w.Run.VoidReason == HillRunVoid.LeftCourse, $"leaving the corridor sideways voids: {w.Run.VoidReason}");

            // A cut: a straight line from just before split 4 to just past split 5,
            // staying near the route but skipping a line. Use Na Konvářce's
            // junction (split 4) and Pod Konvářkou (split 5), 49 m apart.
            // A cut: approach split 4 (Na Konvářce) outside its line, inside the
            // corridor, and cross split 5 (Pod Konvářkou) 49 m later.
            var g4 = c.Gates[4];
            var side = new Vector2(-g4.DirZ, g4.DirX);
            var p0 = new Vector2(g4.X, g4.Z) - 6 * new Vector2(g4.DirX, g4.DirZ) + 13 * side;
            var p1 = new Vector2(c.Gates[5].X, c.Gates[5].Z) + 3 * new Vector2(c.Gates[5].DirX, c.Gates[5].DirZ);
            Check(SkipGate(p0, p1), "crossing split 5 without split 4 voids as a skipped gate");
        }
        // Scoring: contact, pavement, speeding, harsh braking; and best/deltas.
        {
            var clean = ArmedWalker(); clean.DriveTo(c.Finish + 5, 60);
            float cleanScore = clean.Run.Score;
            Check(cleanScore == HillRun.FullScore, $"steady 43 km/h run scores the full {cleanScore:F0}");

            var w = ArmedWalker(); w.DriveTo(c.Gates[1].Station + 20, 60);
            w.Impact = .3f; w.Step(1 / 60f, 12); w.Step(1 / 60f, 12); w.Impact = 0; w.Step(1 / 60f, 12);
            w.Pavement = 1; for (int i = 0; i < 60; ++i) w.Step(1 / 60f, 12); w.Pavement = 0;
            w.DriveTo(c.Finish + 5, 60);
            Check(w.Run.Contacts == 1 && w.Run.PavementSeconds > .99f && w.Run.Score < cleanScore - 120,
                $"one held contact counts once and a second on the pavement costs: {w.Run.Contacts} contacts, {w.Run.PavementSeconds:F2} s, score {w.Run.Score:F1}");

            var fast = ArmedWalker(); fast.DriveTo(c.Finish + 5, 60, 19f);
            Check(fast.Run.State == HillRunState.Finished && fast.Run.Score < cleanScore && fast.Run.Elapsed < clean.Run.Elapsed,
                $"68 km/h run is quicker ({fast.Run.Elapsed:F1} s vs {clean.Run.Elapsed:F1} s) but scores lower ({fast.Run.Score:F1})");

            var swerve = ArmedWalker(); swerve.DriveTo(c.Gates[2].Station + 20, 60);
            swerve.YawRate = 10; for (int i = 0; i < 60; ++i) swerve.Step(1 / 60f, 12);
            float gentle = swerve.Run.HarshLateralSeconds;
            swerve.YawRate = 35; for (int i = 0; i < 60; ++i) swerve.Step(1 / 60f, 12);
            swerve.YawRate = 0; swerve.DriveTo(c.Finish + 5, 60);
            Check(gentle == 0 && swerve.Run.HarshLateralSeconds > .5f && swerve.Run.Score < cleanScore,
                $"2.1 m/s² turning is free, 7.3 m/s² for a second is penalised: {swerve.Run.HarshLateralSeconds:F2} s, score {swerve.Run.Score:F1}");

            var harsh = ArmedWalker(); harsh.DriveTo(c.Gates[2].Station + 20, 60);
            for (int i = 0; i < 60; ++i) harsh.Step(1 / 60f, 12 - 10 * i / 60f);   // 10 m/s² stop.
            harsh.DriveTo(c.Finish + 5, 60);
            Check(harsh.Run.HarshSeconds > .2f && harsh.Run.Score < cleanScore, $"10 m/s² braking is penalised: {harsh.Run.HarshSeconds:F2} s harsh, score {harsh.Run.Score:F1}");

            // Local best and deltas across runs on one HillRun instance.
            var run = new HillRun(c);
            var a = ArmedWalker(60, run); a.DriveTo(c.Finish + 5, 60, 12f);
            Check(run.NewBest && float.IsNaN(run.Splits[0].DeltaTime), "first finish is the local best, without deltas");
            string stored = run.ExportBest();
            run.Dismiss();
            var b = ArmedWalker(60, run); b.DriveTo(c.Finish + 5, 60, 10f);
            Check(!run.NewBest && run.Splits[^1].DeltaTime > 0 && run.Splits[^1].DeltaScore == 0,
                $"slower equal-score run: not a new best, finish delta +{run.Splits[^1].DeltaTime:F2} s");
            var restored = new HillRun(c);
            Check(restored.ImportBest(stored) && restored.BestScore == run.BestScore && restored.BestTime == run.BestTime,
                $"best survives export/import: \"{stored.Substring(0, Math.Min(40, stored.Length))}…\"");
            Check(!restored.ImportBest("1000;12"), "a best stored for another course is rejected");
            run.Dismiss();
            Check(run.State == HillRunState.Idle && run.BestTimes != null, "dismiss keeps the local best");
            var d = ArmedWalker(60, run); d.DriveTo(c.Gates[3].Station, 60); run.Cancel();
            Check(run.State == HillRunState.Void && run.VoidReason == HillRunVoid.Cancelled, "cancel voids a running attempt");
            Check(run.NextGateName != null, $"next cue exposed: {run.NextGateName}");
        }
    }

    static bool SkipGate(Vector2 p0, Vector2 p1)
    {
        // Arm, drive the route to p0's station, then step straight from p0 to p1.
        var run = new HillRun(course);
        var w = ArmedWalker(60, run);
        float s0 = course.Locate(p0.X, p0.Y).station;
        w.DriveTo(s0 - 25, 60);
        // Slide sideways to p0 at walking pace, staying inside the corridor.
        var start = course.At((float)w.S);
        var a = new Vector2(start.x, start.z);
        void Go(Vector2 from, Vector2 to)
        {
            int n = (int)Ceiling(Vector2.Distance(from, to) / 12f * 60f);
            for (int i = 1; i <= n && run.State == HillRunState.Running; ++i)
            {
                var p = Vector2.Lerp(from, to, i / (float)n);
                run.Update(new HillRunSample { Seconds = 1 / 60f, InCar = true, X = p.X, Z = p.Y, Speed = 12, Yaw = 0 });
            }
        }
        Go(a, p0);
        Go(p0, p1);
        Console.WriteLine($"      skip test: {run.State} {run.VoidReason}, next line was {run.NextGateName}");
        return run.VoidReason == HillRunVoid.SkippedGate;
    }

    // ---- The real GT on the real course ----

    sealed class GtDriver
    {
        readonly DistrictGround district;
        readonly bool wet;
        readonly List<(float s, Vector2 p)> path = new();
        readonly List<(float s, float speed)> corners = new();
        readonly List<(float s, Vector2 bias)> bays = new();
        float Length => path[^1].s;

        public GtDriver(DistrictGround district, bool wet)
        {
            this.district = district;
            this.wet = wet;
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
            // Same parked-car offsets as Checks/Route.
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

        Vector2 At(float s) { var (x, z) = course.At(s); return new Vector2(x, z); }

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

        float Target(float s, float stopAt)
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

        float Steer(Vector2 centre, Vector2 forward, float speed)
        {
            var right = new Vector2(forward.Y, -forward.X);
            var rear = centre - DriveModel.Axle * forward;
            float rearS = course.Locate(rear.X, rear.Y).station;
            var target = Aim(rearS + 3.5f + .47f * speed) - rear;
            float curvature = 2f * Vector2.Dot(target, right) / Max(.01f, target.LengthSquared());
            float lockAngle = .637f / (1 + .0049f * speed * speed);
            return Math.Clamp(1.3f * Atan(2f * DriveModel.Axle * curvature) / lockAngle, -1, 1);
        }

        public HillRun Drive(int hz, bool fullThrottle = false)
        {
            float dt = 1f / hz;
            var car = new DriveModel { Wetness = wet ? 1 : 0 };
            car.SetEnvironment(district.Sample);
            car.SetObstacles(district.Obstacles);
            float s0 = course.Start - 40f;
            var forward0 = Vector2.Normalize(At(s0 + 2) - At(s0 - 2));
            var p0 = At(s0);
            car.Reset(p0.X, p0.Y, Atan2(forward0.X, forward0.Y) * 180f / PI);
            var tram = new StreetTram(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Track.csv")));
            var vehicles = new StreetVehicles(tram, district, File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Lanes.csv")));
            car.SetMovingObstacles(vehicles.Boxes);
            vehicles.MakeRoom(car);
            for (int i = 0; i < hz * 4; ++i) vehicles.Step(car, .25f);
            var run = new HillRun(course);
            // Settle a second, then arm from rest.
            for (int i = 0; i < hz; ++i) { vehicles.Step(car, dt); car.Step(dt, 0, 0, 0, true); }
            var refusal = run.Arm(HillRunSample.Of(car, dt));
            if (refusal != HillRunRefusal.None) throw new Exception($"Arm refused from rest: {refusal}");
            float stopAt = course.Finish + 25f, peakBump = 0;
            int n = 0;
            for (; n < 600 * hz; ++n)
            {
                var centre = new Vector2(car.X, car.Z);
                float s = course.Locate(car.X, car.Z).station;
                if (run.State == HillRunState.Finished && car.Kph < .1f) break;
                if (run.State == HillRunState.Void) break;
                float speed = car.Speed;
                var forward = new Vector2(Sin(car.Yaw * PI / 180), Cos(car.Yaw * PI / 180));
                float steer = Steer(centre, forward, speed);
                float desired = Target(s, stopAt);
                // Checks/Route's speed law. The careful driver caps the asked-for
                // acceleration at 2.5 m/s²; fullThrottle keeps Route's law as is.
                float resist = .32f + .054f * speed + .0011f * speed * speed;
                float force = 2.5f * (desired - speed) + resist;
                if (!fullThrottle) force = Min(force, 2.5f + resist);
                float traction = 5.79f * (1f - .66f * speed * speed / (24.5f * 24.5f));
                float gas = Math.Clamp(force / traction, 0, 1), brake = Math.Clamp(-force / 9.6f, 0, 1);
                vehicles.Step(car, dt);
                car.Step(dt, gas, brake, steer, stopAt - s < 1.8f);
                peakBump = Max(peakBump, car.Bump);
                run.Update(HillRunSample.Of(car, dt));
            }
            string label = $"{hz,3} Hz {(wet ? "wet" : "dry")}{(fullThrottle ? " Route law" : "")}";
            Console.WriteLine($"GT {label}: {run.State} {run.VoidReason} in {run.Elapsed:F2} s, score {run.Score:F1}, contacts {run.Contacts}, " +
                $"pavement {run.PavementSeconds:F2} s, harsh {run.HarshSeconds:F2} s (lat {run.HarshLateralSeconds:F2}, brake {run.HarshBrakingSeconds:F2}, accel {run.HarshAccelSeconds:F2}), speeding {run.SpeedingSeconds:F2} s, peak {run.PeakKph:F1} km/h, " +
                $"peak |a_lat| filter {run.LateralAccel:F2}, bump {peakBump:F2}");
            var splits = new List<string>();
            foreach (var sp in run.Splits) splits.Add($"{sp.Time:F1}");
            Console.WriteLine($"      splits {string.Join(" ", splits)}");
            Check(run.State == HillRunState.Finished && run.Splits.Count == course.Gates.Length - 1,
                $"GT {label} finishes {course.Gates[0].Name} → {course.Gates[^1].Name} with all {course.Gates.Length - 1} lines");
            if (fullThrottle) return run;
            Check(run.Contacts == 0 && run.Score >= 900, $"GT {label} careful drive scores at least 900 ({run.Score:F1})");
            return run;
        }
    }
}
