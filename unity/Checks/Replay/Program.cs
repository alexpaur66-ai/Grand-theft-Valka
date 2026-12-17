using System;
using PragueDrive;
using static System.Math;

// Compiles the same Replay source as the player. No Unity stubs.
static class Program
{
    const double Radius = .309; // DriveModel.TyreRadius, for realistic wheel spin.
    const double Deg = 180 / PI;

    static int Main()
    {
        Action[] tests = {
            FrameRates, HighRatesStayBounded, Stationary, Reversing, AngleWrap, WheelHint,
            UnevenSteps, LongGap, Teleport, MarkedReset, ClearAndRestart, Capacity,
            InvalidInput, FirstDelta, SameInstantCuts, SegmentBoundaries, CutsBeyondCapacity, NoAllocation,
            StreetResidents.PoseAndAppearance, StreetResidents.CutsAndClear, StreetResidents.BoundedCrowd
        };
        int failed = 0;
        foreach (var test in tests)
        {
            try { test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} replay checks passed");
        return failed == 0 ? 0 : 1;
    }

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    static void Near(double actual, double wanted, double tolerance, string what) =>
        Check(Abs(actual - wanted) <= tolerance, $"{what}: expected {wanted} ± {tolerance}, received {actual}");

    static void NearAngle(double actual, double wanted, double tolerance, string what) =>
        Check(Abs(IEEERemainder(actual - wanted, 360)) <= tolerance,
            $"{what}: expected {wanted}° ± {tolerance}, received {actual}°");

    // A steady circle at speed v (signed) and yaw rate w (deg/s). Yaw 0 faces +Z, positive yaw turns to +X.
    static DriveSample Circle(double t, double v, double w)
    {
        double yaw = w * t, r = v / (w / Deg);
        double x = r * (1 - Cos(yaw / Deg)), z = r * Sin(yaw / Deg);
        double wheelRate = v / Radius * Deg;
        return new DriveSample((float)x, (float)(.2 * Sin(t)), (float)z,
            (float)IEEERemainder(yaw, 360), (float)(2 * Sin(t * 3)), (float)(3 * Cos(t * 2)),
            (float)(10 * Sin(t)), (float)((wheelRate * t) % 360), (float)wheelRate);
    }

    static void Expect(DriveRecorder rec, double now, double age, Func<double, DriveSample> truth, double posTol, string what)
    {
        Check(rec.TryGet(age, out var got), $"{what}: no pose at age {age}");
        var want = truth(now - age);
        Near(got.X, want.X, posTol, what + " X");
        Near(got.Y, want.Y, posTol, what + " Y");
        Near(got.Z, want.Z, posTol, what + " Z");
        NearAngle(got.Yaw, want.Yaw, .01, what + " yaw");
        NearAngle(got.Pitch, want.Pitch, .1, what + " pitch");
        NearAngle(got.Roll, want.Roll, .1, what + " roll");
        Near(got.Steer, want.Steer, .5, what + " steer");
        NearAngle(got.Wheel, want.Wheel, .05, what + " wheel");
        Check(got.Yaw >= -180 && got.Yaw < 180 && got.Wheel >= 0 && got.Wheel < 360, what + ": output range");
    }

    static double Drive(DriveRecorder rec, double hz, double seconds, Func<double, DriveSample> path, double start = 0)
    {
        float dt = (float)(1 / hz);
        double t = start;
        if (rec.Count == 0) Check(rec.Record(0, path(t)), "First sample refused");
        while (t < start + seconds)
        {
            t += dt;
            Check(rec.Record(dt, path(t)), "Sample refused");
        }
        return t;
    }

    static void FrameRates()
    {
        foreach (double hz in new double[] { 15, 20, 24, 30, 48, 50, 60, 75, 90, 100, 120, 144 })
        {
            // 15 m/s on a 15 m radius: yaw passes ±180° every 6.3 s and the wheel turns
            // 185° per frame at 15 Hz, so both wrap paths are exercised.
            Func<double, DriveSample> path = t => Circle(t, 15, 57.29578);
            var rec = new DriveRecorder();
            double now = Drive(rec, hz, 25, path);
            Near(rec.Duration, 20, 1e-9, $"{hz} Hz window");
            Check(rec.Segment == 0, $"{hz} Hz: steady drive must not split");
            var random = new Random((int)hz);
            for (int i = 0; i < 400; ++i)
                Expect(rec, now, random.NextDouble() * 20, path, .02, $"{hz} Hz");
            Expect(rec, now, 0, path, 1e-4, $"{hz} Hz newest");
            Expect(rec, now, 20, path, .02, $"{hz} Hz oldest");
            Check(!rec.TryGet(20.0001, out _), $"{hz} Hz: beyond window");
        }
    }

    static void HighRatesStayBounded()
    {
        foreach (double hz in new double[] { 165, 240, 360, 1000 })
        {
            Func<double, DriveSample> path = t => Circle(t, 12, -40);
            var rec = new DriveRecorder();
            double now = Drive(rec, hz, 30, path);
            Check(rec.Count <= rec.Capacity, "Ring overflow");
            Near(rec.Duration, 20, 1e-9, $"{hz} Hz keeps the whole window");
            for (double age = 0; age <= 20; age += .0371)
                Expect(rec, now, age, path, .01, $"{hz} Hz");
        }
    }

    static void Stationary()
    {
        var rec = new DriveRecorder();
        var parked = new DriveSample(3.2f, .05f, -39f, -179.5f, .3f, -.2f, 0f, 359.9f);
        rec.Record(0, parked);
        for (int i = 0; i < 60 * 40; ++i) rec.Record(1f / 60, parked);
        Check(rec.Segment == 0, "Parked car split");
        for (double age = 0; age <= 20; age += .013)
        {
            Check(rec.TryGet(age, out var got), "Parked pose missing");
            Check(got.X == parked.X && got.Y == parked.Y && got.Z == parked.Z && got.Steer == 0, "Parked car moved");
            NearAngle(got.Yaw, parked.Yaw, 1e-4, "Parked yaw");
            NearAngle(got.Wheel, parked.Wheel, 1e-4, "Parked wheel");
        }
    }

    static void Reversing()
    {
        // Back out at 4 m/s while turning, as in a three-point turn; the wheel rolls backwards.
        Func<double, DriveSample> path = t => Circle(t, -4, 25);
        var rec = new DriveRecorder();
        double now = Drive(rec, 30, 21, path);
        for (double age = 0; age <= 20; age += .0173) Expect(rec, now, age, path, .005, "Reverse");
        rec.TryGet(1, out var older);
        rec.TryGet(.5, out var newer);
        Check(IEEERemainder(newer.Wheel - older.Wheel, 360) < 0, "Wheel should roll backwards");

        // Stop, then pull forwards from the same spot.
        var stop = new DriveRecorder();
        float dt = 1f / 60;
        double speed = -3, wheel = 0, z = 0;
        stop.Record(0, new DriveSample(0, 0, 0, 0, 0, 0, 0, 0, (float)(speed / Radius * Deg)));
        for (int i = 1; i <= 360; ++i)
        {
            speed = Min(3, speed + 1.0 * dt);
            z += speed * dt;
            wheel += speed / Radius * Deg * dt;
            stop.Record(dt, new DriveSample(0, 0, (float)z, 0, 0, 0, 0, (float)(wheel % 360), (float)(speed / Radius * Deg)));
        }
        Check(stop.Segment == 0, "Direction change split the record");
        Check(stop.TryGet(3, out var still) && Abs(still.Z - z) > 1, "Missing turning point");
    }

    static void AngleWrap()
    {
        var rec = new DriveRecorder();
        rec.Record(0, new DriveSample(0, 0, 0, 179f, 179f, -179f, 0, 350f, 0));
        rec.Record(.1f, new DriveSample(0, 0, 0, -179f, -179f, 179f, 0, 10f, 0));
        Check(rec.TryGet(.05, out var mid), "No midpoint");
        NearAngle(mid.Yaw, 180, 1e-3, "Yaw across ±180");
        NearAngle(mid.Pitch, 180, 1e-3, "Pitch across ±180");
        NearAngle(mid.Roll, 180, 1e-3, "Roll across ±180");
        NearAngle(mid.Wheel, 0, 1e-3, "Wheel across 0");
        Check(rec.TryGet(.075, out var quarter), "No quarter");
        NearAngle(quarter.Yaw, 179.5, 1e-3, "Yaw takes the short way");

        // Several full turns: unwrapping must not drift.
        var spin = new DriveRecorder();
        double yaw = 0;
        spin.Record(0, new DriveSample(0, 0, 0, 0, 0, 0, 0, 0));
        for (int i = 0; i < 2000; ++i)
        {
            yaw += 1.7;
            spin.Record(1f / 100, new DriveSample(0, 0, 0, (float)IEEERemainder(yaw, 360), 0, 0, 0, 0));
        }
        Check(spin.TryGet(.005, out var half), "No pose");
        NearAngle(half.Yaw, yaw - .85, 1e-3, "Yaw after many turns");
    }

    static void WheelHint()
    {
        // 240° per step forwards looks like -120° without a rate; the rate resolves it either way.
        foreach (float rate in new[] { 2400f, -1200f, 0f })
        {
            var rec = new DriveRecorder();
            rec.Record(0, new DriveSample(0, 0, 0, 0, 0, 0, 0, 0, rate));
            rec.Record(.1f, new DriveSample(0, 0, 0, 0, 0, 0, 0, 240, rate));
            rec.TryGet(.05, out var mid);
            double wanted = rate > 0 ? 120 : 300; // Halfway along +240 or -120.
            NearAngle(mid.Wheel, wanted, 1e-3, $"Wheel half step at {rate}°/s");
        }
    }

    static void UnevenSteps()
    {
        // Straight line at changing speed with jittered frame times and hitches up to 0.4 s.
        Func<double, DriveSample> path = t => new DriveSample((float)(2 + .5 * t), 0, (float)(10 * t + .1 * t * t),
            (float)(2.86 * Atan(1 / (20 + .2 * t))), 0, 0, 0, 0);
        var rec = new DriveRecorder();
        var random = new Random(5);
        double t = 0;
        rec.Record(0, path(t));
        int hitches = 0;
        while (t < 24)
        {
            float dt = random.Next(40) == 0 ? .2f + (float)random.NextDouble() * .2f : (float)(1 / 144.0 + random.NextDouble() * (1 / 15.0 - 1 / 144.0));
            if (dt > .2f) ++hitches;
            t += dt;
            Check(rec.Record(dt, path(t)), "Uneven step refused");
        }
        Check(hitches > 3 && rec.Segment == 0, "Hitches below the gap limit must be bridged");
        for (double age = 0; age <= 20; age += .0123)
        {
            Check(rec.TryGet(age, out var got), "Missing uneven pose");
            var want = path(t - age);
            Near(got.X, want.X, .002, "Uneven X");
            Near(got.Z, want.Z, .02, "Uneven Z"); // Quadratic term over a 0.4 s chord.
        }
    }

    static void LongGap()
    {
        Func<double, DriveSample> path = t => Circle(t, 8, 10);
        var rec = new DriveRecorder();
        double t = Drive(rec, 60, 5, path);
        var before = path(t);
        t += 2; // A two second stall: no data, so nothing is invented.
        rec.Record(2f, path(t));
        double now = Drive(rec, 60, 5, path, t);
        Check(rec.Segment == 1, "Long gap should start a segment");
        double cut = now - t;
        Check(rec.TryGet(cut + 1, out var held, out int seg) && seg == 0, "Gap pose missing");
        Check(held.X == before.X && held.Z == before.Z && held.Yaw == before.Yaw, "Gap was interpolated");
        Check(rec.TryGet(cut, out _, out seg) && seg == 1, "Cut belongs to the new segment");
        Expect(rec, now, cut - .1, path, .01, "After gap");
        Expect(rec, now, cut + 2.1, path, .01, "Before gap");
    }

    static void Teleport()
    {
        foreach (double hz in new double[] { 15, 60, 144 })
        {
            float dt = (float)(1 / hz);
            var rec = new DriveRecorder();
            Func<double, DriveSample> a = t => Circle(t, 20, 15);
            double t = Drive(rec, hz, 5, a);
            var last = a(t);
            // Respawn 60 m away facing the other way, then keep driving.
            Func<double, DriveSample> b = s => new DriveSample(100, 0, (float)(-60 + 5 * s), 180, 0, 0, 0, 0);
            t += dt;
            rec.Record(dt, b(t));
            double cutTime = t;
            for (int i = 0; i < 30; ++i) { t += dt; rec.Record(dt, b(t)); }
            Check(rec.Segment == 1, $"{hz} Hz: teleport not detected");
            for (double age = t - cutTime + 1e-6; age < t - cutTime + dt; age += dt / 7)
            {
                Check(rec.TryGet(age, out var got, out int seg), "Missing pose before cut");
                Check(seg == 0 && got.X == last.X && got.Z == last.Z && got.Yaw == last.Yaw, $"{hz} Hz: blended across teleport");
            }

            // A pure heading reset in place is also a cut.
            var turn = new DriveRecorder();
            turn.Record(0, new DriveSample(0, 0, 0, 0, 0, 0, 0, 0));
            turn.Record(dt, new DriveSample(0, 0, 0, 170, 0, 0, 0, 0));
            Check(turn.Segment == 1, $"{hz} Hz: heading reset not detected");
            turn.TryGet(dt / 2, out var h);
            Check(h.Yaw == 0, "Blended across heading reset");
        }
    }

    static void MarkedReset()
    {
        // DriveModel.Reset close to the current spot cannot be detected, so the game marks it.
        var rec = new DriveRecorder();
        rec.Record(0, new DriveSample(3.2f, 0, -38f, 10, 0, 0, 5, 90));
        rec.MarkDiscontinuity();
        rec.Record(1f / 60, new DriveSample(3.2f, 0, -39f, 0, 0, 0, 0, 0));
        Check(rec.Segment == 1, "Marked reset ignored");
        rec.TryGet(1 / 120.0, out var held);
        Check(held.Z == -38f && held.Steer == 5 && held.Wheel == 90, "Blended across marked reset");
        rec.Record(1f / 60, new DriveSample(3.2f, 0, -38.9f, 0, 0, 0, 0, 0));
        Check(rec.Segment == 1, "Mark must apply once");
    }

    static void ClearAndRestart()
    {
        var rec = new DriveRecorder();
        Drive(rec, 60, 10, t => Circle(t, 10, 20));
        rec.Clear();
        Check(rec.Count == 0 && rec.Duration == 0 && !rec.TryGet(0, out _), "Clear kept data");
        Func<double, DriveSample> path = t => Circle(t, 5, -10);
        double now = Drive(rec, 60, 3, path);
        Near(rec.Duration, now, 1e-9, "Restarted duration");
        Check(!rec.TryGet(now + .01, out _), "Pose before restart");
        Expect(rec, now, now, path, 1e-4, "Restart first sample");
        Expect(rec, now, 1.234, path, .01, "Restart");
    }

    static void Capacity()
    {
        var rec = new DriveRecorder();
        int capacity = rec.Capacity;
        Check(capacity >= 20 * 144 && capacity < 4000, $"Unexpected capacity {capacity}");
        // One hour at 144 Hz with occasional teleports.
        float dt = 1f / 144;
        double t = 0;
        rec.Record(0, Circle(0, 15, 30));
        for (int i = 0; i < 144 * 3600; ++i)
        {
            t += dt;
            var s = Circle(t, 15, 30);
            if (i % 50000 == 0) s = new DriveSample(s.X + 500, s.Y, s.Z, s.Yaw, s.Pitch, s.Roll, s.Steer, s.Wheel, s.WheelRate);
            rec.Record(dt, s);
            Check(rec.Count <= capacity, "Count exceeded capacity");
        }
        Check(rec.Capacity == capacity && rec.Count == capacity, "Ring did not stay full and fixed");
        Near(rec.Duration, 20, 1e-9, "Hour-long window");
        Check(rec.TryGet(20, out _) && !rec.TryGet(20.001, out _) && !rec.TryGet(-.001, out _), "Window edges");
        Expect(rec, t, 7.77, t2 => Circle(t2, 15, 30), .01, "Hour-long pose");
        Check(rec.Segment > 0, "Teleports not counted");

        var small = new DriveRecorder(2, 30);
        Check(small.Capacity <= 80, "Custom window not honoured");
        double now = Drive(small, 30, 10, t2 => Circle(t2, 6, 12));
        Near(small.Duration, 2, 1e-9, "Short window");
        Expect(small, now, 1.99, t2 => Circle(t2, 6, 12), .01, "Short window pose");
    }

    static void InvalidInput()
    {
        var rec = new DriveRecorder();
        Check(!rec.TryGet(0, out _), "Empty recorder returned a pose");
        var ok = new DriveSample(1, 0, 1, 0, 0, 0, 0, 0);
        Check(!rec.Record(0, new DriveSample(float.NaN, 0, 0, 0, 0, 0, 0, 0)) && rec.Count == 0, "NaN accepted");
        rec.Record(0, ok);
        Check(!rec.Record(-.01f, ok) && !rec.Record(float.NaN, ok) && !rec.Record(float.PositiveInfinity, ok), "Bad delta accepted");
        Check(!rec.Record(.01f, new DriveSample(1, 0, 1, float.PositiveInfinity, 0, 0, 0, 0)), "Infinite yaw accepted");
        Check(rec.Count == 1 && rec.Duration == 0, "Rejected input changed state");
        rec.Record(.1f, new DriveSample(2, 0, 1, 0, 0, 0, 0, 0));
        rec.Record(0, new DriveSample(3, 0, 1, 0, 0, 0, 0, 0)); // Same instant replaces.
        Check(rec.Count == 2, "Zero step appended");
        rec.TryGet(.05, out var mid);
        Near(mid.X, 2, 1e-5, "Zero step replacement");
        Check(!rec.TryGet(double.NaN, out _) && !rec.TryGet(.11, out _), "Bad age accepted");
        bool threw = false;
        try { new DriveRecorder(0); } catch (ArgumentOutOfRangeException) { threw = true; }
        Check(threw, "Zero window accepted");
    }

    static void FirstDelta()
    {
        // The first delta is ignored, but an invalid one is refused like any other.
        var ok = new DriveSample(1, 0, 1, 0, 0, 0, 0, 0);
        var rec = new DriveRecorder();
        for (int pass = 0; pass < 2; ++pass)
        {
            foreach (float bad in new[] { -.01f, float.NaN, float.PositiveInfinity, float.NegativeInfinity })
                Check(!rec.Record(bad, ok) && rec.Count == 0, $"Invalid first delta {bad} accepted (pass {pass})");
            rec.MarkDiscontinuity();
            int before = rec.Segment;
            Check(!rec.Record(float.NaN, ok) && rec.Segment == before, "Refused first sample consumed the mark");
            Check(rec.Record(5f, ok) && rec.Count == 1 && rec.Duration == 0, "Valid first delta not ignored");
            Check(rec.Segment == before + 1, "Mark lost before the first sample");
            rec.Clear();
        }
    }

    static void SameInstantCuts()
    {
        foreach (double hz in new double[] { 60, 144, 1000 })
        {
            Func<double, DriveSample> path = t => Circle(t, 15, 30);
            var rec = new DriveRecorder();
            double now = Drive(rec, hz, 25, path);
            int filled = rec.Count;
            var before = path(now);
            var last = before;
            for (int i = 0; i < 5000; ++i)
            {
                int seg = rec.Segment;
                // Alternate a marked respawn, a detected teleport and a plain correction, all at one instant.
                DriveSample s;
                if (i % 3 == 0) { rec.MarkDiscontinuity(); s = new DriveSample(50, 0, 50, 90, 0, 0, 0, 0); }
                else if (i % 3 == 1) s = new DriveSample(-400 - i, 0, 7, -90, 0, 0, 0, 0);
                else s = new DriveSample(-400 - i + 1, 0, 7, -89, 0, 0, 0, 0);
                Check(rec.Record(0, s), "Same-instant sample refused");
                last = s;
                Check(rec.Count <= filled + 1, $"{hz} Hz: same-instant cut {i} consumed history ({rec.Count} > {filled + 1})");
                Check(i % 3 == 2 ? rec.Segment == seg : rec.Segment == seg + 1, $"{hz} Hz: cut {i} lost its identity");
                Check(rec.TryGet(0, out var got, out int gotSeg) && gotSeg == rec.Segment && got.X == s.X && got.Yaw == s.Yaw,
                    $"{hz} Hz: newest pose is not the correction");
                // Just before the instant, the drive up to the first cut is kept, unblended with the cuts.
                Check(rec.TryGet(1e-7, out var held, out int heldSeg) && heldSeg == 0
                    && Abs(held.X - before.X) < 1e-4 && Abs(held.Z - before.Z) < 1e-4,
                    $"{hz} Hz: pose before the cut was lost or blended");
            }
            Near(rec.Duration, 20, 1e-9, $"{hz} Hz: window after repeated cuts");
            Expect(rec, now, 19.99, path, .02, $"{hz} Hz oldest after repeated cuts");
            Expect(rec, now, 10, path, .02, $"{hz} Hz middle after repeated cuts");

            // Driving on from the corrected pose continues the new segment, never blending back.
            int cutSegment = rec.Segment;
            float dt = (float)(1 / Min(hz, 144));
            Check(rec.Record(dt, new DriveSample(last.X + .1f, 0, last.Z, last.Yaw, 0, 0, 0, 0)) && rec.Segment == cutSegment, "Drive after cut split");
            Check(rec.TryGet(dt / 2, out var mid, out int midSeg) && midSeg == cutSegment, "Mid pose after cut");
            Near(mid.X, last.X + .05, 1e-3, "Interpolated after the corrected cut");
        }

        // A zero-delta cut on the very first sample replaces it instead of appending.
        var first = new DriveRecorder();
        first.Record(0, new DriveSample(0, 0, 0, 0, 0, 0, 0, 0));
        first.MarkDiscontinuity();
        first.Record(0, new DriveSample(9, 0, 9, 0, 0, 0, 0, 0));
        Check(first.Count == 1 && first.Segment == 1, "Zero-delta cut of the first sample appended");
    }

    static void SegmentBoundaries()
    {
        // Seek exactly at, and just either side of, each cut, including after reset and eviction.
        float dt = 1f / 60;
        var rec = new DriveRecorder(2, 60);
        double t = 0;
        var cuts = new System.Collections.Generic.List<(double time, int seg, float x)>();
        rec.Record(0, new DriveSample(0, 0, 0, 0, 0, 0, 0, 0));
        for (int i = 1; i <= 60 * 6; ++i)
        {
            t += dt;
            bool cut = i % 50 == 0;
            if (cut) rec.MarkDiscontinuity();
            float x = (float)(1000 * (i / 50) + t);
            rec.Record(dt, new DriveSample(x, 0, 0, 0, 0, 0, 0, 0));
            if (cut) cuts.Add((t, rec.Segment, x));
        }
        double now = t;
        int seen = 0;
        foreach (var (time, seg, x) in cuts)
        {
            double age = now - time;
            if (age > rec.Duration) { Check(!rec.TryGet(age + 1e-6, out _), "Pose before the history"); continue; }
            ++seen;
            Check(rec.TryGet(age, out var at, out int atSeg) && atSeg == seg && Abs(at.X - x) < 1e-3, $"Seek at cut {seg}");
            Check(rec.TryGet(age - 1e-6, out var after, out int afterSeg) && afterSeg == seg && Abs(after.X - x) < 1e-3, $"Seek after cut {seg}");
            if (age + 1e-6 <= rec.Duration)
            {
                Check(rec.TryGet(age + 1e-6, out var prior, out int priorSeg) && priorSeg == seg - 1, $"Seek before cut {seg}");
                Check(Abs(prior.X - x) > 500, $"Blended across cut {seg}");
            }
        }
        Check(seen >= 2, "Too few cuts inside the window");
        Check(rec.TryGet(rec.Duration, out _) && !rec.TryGet(rec.Duration + 1e-6, out _), "Oldest edge after eviction");

        // Reset at a boundary: clear right after a cut, then seek in the new record.
        rec.MarkDiscontinuity();
        rec.Record(dt, new DriveSample(-5, 0, 0, 0, 0, 0, 0, 0));
        int beforeClear = rec.Segment;
        rec.Clear();
        Check(rec.Segment > beforeClear && rec.Count == 0 && !rec.TryGet(0, out _), "Clear at a cut kept data");
        rec.MarkDiscontinuity();
        rec.Record(0, new DriveSample(7, 0, 0, 0, 0, 0, 0, 0));
        int restart = rec.Segment;
        Check(restart > beforeClear + 1, "Mark after Clear ignored");
        rec.Record(dt, new DriveSample(7.1f, 0, 0, 0, 0, 0, 0, 0));
        Check(rec.TryGet(dt, out var oldest, out int oldestSeg) && oldestSeg == restart && oldest.X == 7, "Seek to the reset start");
        Check(!rec.TryGet(dt + 1e-6, out _), "Seek before the reset");
        Check(rec.TryGet(dt / 2, out var half) && Abs(half.X - 7.05) < 1e-4, "Interpolation after the reset");
    }

    static void CutsBeyondCapacity()
    {
        // A cut every sample at 1000 Hz cannot be thinned: the ring fills before 20 s.
        var rec = new DriveRecorder();
        float dt = 1f / 1000;
        rec.Record(0, new DriveSample(0, 0, 0, 0, 0, 0, 0, 0));
        int n = 10000;
        for (int i = 1; i <= n; ++i)
        {
            rec.MarkDiscontinuity();
            Check(rec.Record(dt, new DriveSample(i, 0, 0, 0, 0, 0, 0, 0)), "Cut refused");
            Check(rec.Count <= rec.Capacity, "Ring overflow");
        }
        Check(rec.Count == rec.Capacity && rec.Segment == n, "Every cut must be kept");
        double expected = (rec.Capacity - 1) * (double)dt;
        Near(rec.Duration, expected, 1e-6, "Shortened history");
        Check(rec.Duration < rec.WindowSeconds, "Duration claims the whole window");
        Check(rec.TryGet(rec.Duration, out var oldest) && oldest.X == n - rec.Capacity + 1, "Oldest surviving cut");
        Check(!rec.TryGet(rec.Duration + .002, out _), "Pose from overwritten history");
        for (int k = 0; k < rec.Capacity - 1; k += 97)
        {
            // Between cuts the pose is held, never blended.
            Check(rec.TryGet((k + .5) * dt, out var held, out int seg), "Held pose");
            Check(held.X == n - k - 1 && seg == n - k - 1, $"Cut {k} blended or misnumbered");
        }

        // Ordinary driving afterwards restores the whole window.
        Func<double, DriveSample> path = t => new DriveSample((float)(n + 10 + 5 * t), 0, 0, 0, 0, 0, 0, 0);
        rec.MarkDiscontinuity();
        double s = 0;
        rec.Record(dt, path(0));
        while (s < 21) { s += 1f / 144; rec.Record(1f / 144, path(s)); }
        Near(rec.Duration, 20, 1e-9, "Window after cuts stop");
    }

    static void NoAllocation()
    {
        var rec = new DriveRecorder();
        var samples = new DriveSample[1000];
        for (int i = 0; i < samples.Length; ++i) samples[i] = Circle(i / 90.0, 14, 33);
        rec.Record(0, samples[0]);
        for (int i = 1; i < 200; ++i) { rec.Record(1f / 90, samples[i]); rec.TryGet(.01, out _); rec.TryGet(.01, out _, out _); }
        rec.MarkDiscontinuity();
        rec.Clear();

        long before = GC.GetAllocatedBytesForCurrentThread();
        double sum = 0;
        for (int lap = 0; lap < 200; ++lap)
        {
            for (int i = 0; i < samples.Length; ++i)
            {
                rec.Record(1f / 90, samples[i]);
                if (rec.TryGet(i % 1700 * .01, out var pose, out int seg)) sum += pose.X + seg;
            }
            if (lap % 37 == 0) rec.MarkDiscontinuity();
            if (lap % 11 == 0) { rec.MarkDiscontinuity(); rec.Record(0, samples[lap]); rec.Record(0, samples[lap + 1]); }
            if (lap % 53 == 0) { rec.Clear(); rec.Record(0, samples[lap]); }
        }
        long allocated = GC.GetAllocatedBytesForCurrentThread() - before;
        Check(allocated == 0, $"Recording allocated {allocated} bytes");
        Check(!double.IsNaN(sum), "Unused");
    }
}
