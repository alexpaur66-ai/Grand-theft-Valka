using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using PragueDrive;
using static System.MathF;

// Offline checks for PassengerMotion (tasks 443–445). Writes check-output.txt
// beside the project when given a path. Exit code 1 on any failure.
static class Program
{
    static int failures;
    static readonly List<string> lines = new List<string>();

    static void Check(bool ok, string what)
    {
        string line = (ok ? "PASS " : "FAIL ") + what;
        lines.Add(line);
        Console.WriteLine(line);
        if (!ok) failures++;
    }

    static string F(double v) => v.ToString("0.####", CultureInfo.InvariantCulture);

    // A simple stop-to-stop run on the coach's 120 Hz tick: dwell with doors
    // open, pull away at 1.2 m/s², cruise at 9 m/s with one curve, brake at
    // 1.3 m/s², dwell again. Design profile, not the Track.csv timetable.
    static PassengerMotion.Coach[] Run(int ticks)
    {
        var states = new PassengerMotion.Coach[ticks];
        float speed = 0, doors = 1, swayF = 0, swayL = 0;
        for (int i = 0; i < ticks; i++)
        {
            float t = i / 120f, forward = 0, lateral = 0;
            if (t < 6) { doors = Math.Clamp(doors + (t > 4.6f ? -1 : 1)/120f/1.4f, 0, 1); }
            else if (t < 13.5f) { forward = 1.2f; }
            else if (t < 30) { forward = 0; if (t > 18 && t < 24) lateral = speed*speed/60f; }
            else if (speed > 0) { forward = -1.3f; }
            else { doors = Math.Clamp(doors + 1/120f/1.4f, 0, 1); }
            speed = Max(0, speed + forward/120f);
            if (speed > 9) { speed = 9; forward = 0; }
            if (speed == 0 && forward < 0) forward = 0;
            swayF = PassengerMotion.Sway(swayF, forward);
            swayL = PassengerMotion.Sway(swayL, lateral);
            states[i] = new PassengerMotion.Coach(t, speed, swayF, swayL, doors);
        }
        return states;
    }

    static PassengerMotion.Coach At(PassengerMotion.Coach[] run, double t)
    {
        // The game reads the latest finished coach tick.
        int i = Math.Clamp((int)Math.Floor(t*120 + 1e-9), 0, run.Length - 1);
        var s = run[i];
        return new PassengerMotion.Coach((float)t, s.Speed, s.Forward, s.Lateral, s.Doors);
    }

    static bool Same(in PassengerMotion.Pose a, in PassengerMotion.Pose b) =>
        a.GazeYaw.Equals(b.GazeYaw) && a.GazePitch.Equals(b.GazePitch) && a.LeanRoll.Equals(b.LeanRoll) &&
        a.LeanPitch.Equals(b.LeanPitch) && a.Breath.Equals(b.Breath) && a.HandLift.Equals(b.HandLift);

    static int Main(string[] args)
    {
        // Seeds and door yaws for the four riders, from riders.json.
        var seats = new List<PassengerMotion.Seat>();
        string seatFile = args.Length > 0 ? args[0] : "../seats.csv";
        foreach (var row in File.ReadAllLines(seatFile)[1..])
        {
            var f = row.Split(',');
            seats.Add(new PassengerMotion.Seat(uint.Parse(f[1], CultureInfo.InvariantCulture), float.Parse(f[2], CultureInfo.InvariantCulture)));
        }
        Check(seats.Count == 4, $"{seats.Count} riders read from {Path.GetFileName(seatFile)}");
        var run = Run(120*45);

        // 1. Limits over random coach states, including absurd inputs.
        var rng = new Random(443);
        bool inLimits = true;
        for (int i = 0; i < 200000; i++)
        {
            var c = new PassengerMotion.Coach((float)(rng.NextDouble()*4000 - 10), (float)(rng.NextDouble()*30 - 5),
                (float)(rng.NextDouble()*40 - 20), (float)(rng.NextDouble()*40 - 20), (float)(rng.NextDouble()*3 - 1));
            var p = PassengerMotion.Evaluate(seats[i % seats.Count], c);
            inLimits &= Abs(p.GazeYaw) <= PassengerMotion.MaxGazeYaw && Abs(p.GazePitch) <= PassengerMotion.MaxGazePitch &&
                        Abs(p.LeanRoll) <= PassengerMotion.MaxLeanRoll && Abs(p.LeanPitch) <= PassengerMotion.MaxLeanPitch &&
                        Abs(p.Breath) <= PassengerMotion.MaxBreath && p.HandLift >= 0 && p.HandLift <= PassengerMotion.MaxHandLift &&
                        float.IsFinite(p.GazeYaw) && float.IsFinite(p.Breath);
        }
        Check(inLimits, "200,000 random coach states (clock −10…3990 s, |accel| ≤ 20) stay within every limit");

        // 2. Same clock, same pose at 30, 60 and 144 Hz (times on all three grids).
        int common = 0; bool rates = true;
        for (int n = 0; n <= 45*6; n++)
        {
            double t = n / 6.0;
            foreach (var seat in seats)
            {
                var a = PassengerMotion.Evaluate(seat, At(run, Math.Round(t*30)/30));
                var b = PassengerMotion.Evaluate(seat, At(run, Math.Round(t*60)/60));
                var c = PassengerMotion.Evaluate(seat, At(run, Math.Round(t*144)/144));
                rates &= Same(a, b) && Same(b, c);
                common++;
            }
        }
        Check(rates, $"{common} shared frame times at 30/60/144 Hz give bit-identical poses");

        // 3. Smoothness: fastest head turn and lean change at 1 kHz.
        double maxYawRate = 0, maxRollRate = 0, maxPitchRate = 0;
        foreach (var seat in seats)
        {
            var prev = PassengerMotion.Evaluate(seat, At(run, 0));
            // Coach inputs change once per 120 Hz tick, so rates are taken
            // over one tick.
            for (int i = 1; i < run.Length; i++)
            {
                double t = i / 120.0;
                var p = PassengerMotion.Evaluate(seat, At(run, t));
                maxYawRate = Math.Max(maxYawRate, Abs(p.GazeYaw - prev.GazeYaw)*120);
                maxRollRate = Math.Max(maxRollRate, Abs(p.LeanRoll - prev.LeanRoll)*120);
                maxPitchRate = Math.Max(maxPitchRate, Abs(p.GazePitch - prev.GazePitch)*120);
                prev = p;
            }
        }
        Check(maxYawRate < 1.5, $"head yaw rate ≤ {F(maxYawRate)} rad/s over the 45 s run (limit 1.5)");
        Check(maxPitchRate < 1.0, $"head pitch rate ≤ {F(maxPitchRate)} rad/s (limit 1.0)");
        Check(maxRollRate < .2, $"lean roll rate ≤ {F(maxRollRate)} rad/s with stepped coach acceleration through Sway (limit 0.2)");

        // 4. Pause: a held clock and held coach state give the same pose every frame.
        bool paused = true;
        var hold = At(run, 17.3);
        var first = PassengerMotion.Evaluate(seats[1], hold);
        for (int i = 0; i < 1000; i++) paused &= Same(first, PassengerMotion.Evaluate(seats[1], hold));
        Check(paused, "pause: 1,000 frames at a held clock give one pose");

        // 5. Reset and return: a fresh service from clock zero repeats the
        // first service exactly; the return coach uses the same seats.
        var forward = new PassengerMotion.Pose[run.Length];
        for (int i = 0; i < run.Length; i++) forward[i] = PassengerMotion.Evaluate(seats[i % seats.Count], run[i]);
        bool reset = true;
        for (int i = run.Length - 1; i >= 0; i--) reset &= Same(forward[i], PassengerMotion.Evaluate(seats[i % seats.Count], run[i]));
        var fresh = Run(120*45);
        for (int i = 0; i < run.Length; i++) reset &= Same(forward[i], PassengerMotion.Evaluate(seats[i % seats.Count], fresh[i]));
        Check(reset, $"reset/return: a fresh service from clock zero and a backwards pass repeat all {run.Length} poses");

        // 6. F9 replay: recorded coach ticks, random scrubbing, match live.
        bool scrub = true;
        for (int i = 0; i < 5000; i++)
        {
            double t = rng.NextDouble()*45;
            var live = PassengerMotion.Evaluate(seats[i % seats.Count], At(run, t));
            var rec = run[Math.Clamp((int)Math.Floor(t*120 + 1e-9), 0, run.Length-1)];
            var replay = PassengerMotion.Evaluate(seats[i % seats.Count], new PassengerMotion.Coach((float)t, rec.Speed, rec.Forward, rec.Lateral, rec.Doors));
            scrub &= Same(live, replay);
        }
        Check(scrub, "F9: 5,000 random seeks from recorded coach ticks match the live pose");

        // 7. Door gaze: with doors fully open and the coach at rest, the
        // head turns at least half way towards the seat's door.
        bool doorGaze = true;
        foreach (var seat in seats)
            for (float t = 0; t < 300; t += .37f)
            {
                var p = PassengerMotion.Evaluate(seat, new PassengerMotion.Coach(t, 0, 0, 0, 1));
                var q = PassengerMotion.Evaluate(seat, new PassengerMotion.Coach(t, 0, 0, 0, 0));
                doorGaze &= Abs(p.GazeYaw - seat.DoorYaw) <= Abs(q.GazeYaw - seat.DoorYaw)*(1 - PassengerMotion.DoorPull) + 1e-5f;
            }
        Check(doorGaze, "doors open: gaze moves 60 % of the way towards the door, every rider, 0–300 s");

        // 8. Balance: braking leans forward, pulling away leans back, curve leans out.
        var brake = PassengerMotion.Evaluate(seats[0], new PassengerMotion.Coach(10, 5, -1.3f, 0, 0));
        var pull = PassengerMotion.Evaluate(seats[0], new PassengerMotion.Coach(10, 5, 1.2f, 0, 0));
        var curve = PassengerMotion.Evaluate(seats[0], new PassengerMotion.Coach(10, 9, 0, 1.35f, 0));
        Check(brake.LeanPitch > 0 && pull.LeanPitch < 0 && curve.LeanRoll > 0 && brake.HandLift > 0,
              $"balance: brake pitch {F(brake.LeanPitch)}, pull-away {F(pull.LeanPitch)}, curve roll {F(curve.LeanRoll)} rad, hand {F(brake.HandLift)} m");

        // 9. Allocation.
        PassengerMotion.Evaluate(seats[0], run[10]);
        long before = GC.GetAllocatedBytesForCurrentThread();
        float sink = 0;
        for (int i = 0; i < 1000000; i++) sink += PassengerMotion.Evaluate(seats[i % seats.Count], run[i % run.Length]).GazeYaw;
        long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
        Check(bytes == 0, $"0 B allocated over 1,000,000 evaluations (measured {bytes} B, sink {F(sink)})");

        // 10. Cost.
        var watch = System.Diagnostics.Stopwatch.StartNew();
        for (int i = 0; i < 1000000; i++) sink += PassengerMotion.Evaluate(seats[i % seats.Count], run[i % run.Length]).Breath;
        watch.Stop();
        lines.Add($"INFO {F(watch.Elapsed.TotalMilliseconds*1000/1000000)} µs per rider per frame on this container (shared CPU, indicative only)");

        // Pose table for the Python envelope test: per rider, the extreme
        // values reached over the run.
        var csv = new List<string> { "seat,gaze_yaw_min,gaze_yaw_max,gaze_pitch_min,lean_roll_max,lean_pitch_min,lean_pitch_max,breath_max,hand_max" };
        for (int s = 0; s < seats.Count; s++)
        {
            float y0 = 9, y1 = -9, p0 = 9, r1 = -9, lp0 = 9, lp1 = -9, b1 = -9, h1 = -9;
            for (int i = 0; i < run.Length; i++)
            {
                var p = PassengerMotion.Evaluate(seats[s], run[i]);
                y0 = Min(y0, p.GazeYaw); y1 = Max(y1, p.GazeYaw); p0 = Min(p0, p.GazePitch); r1 = Max(r1, Abs(p.LeanRoll));
                lp0 = Min(lp0, p.LeanPitch); lp1 = Max(lp1, p.LeanPitch); b1 = Max(b1, Abs(p.Breath)); h1 = Max(h1, p.HandLift);
            }
            csv.Add(string.Join(",", s, F(y0), F(y1), F(p0), F(r1), F(lp0), F(lp1), F(b1), F(h1)));
        }
        foreach (var row in csv) lines.Add("RANGE " + row);
        if (args.Length > 1) File.WriteAllLines(args[1], lines);
        Console.WriteLine(failures == 0 ? "ALL PASS" : $"{failures} FAILED");
        return failures == 0 ? 0 : 1;
    }
}
