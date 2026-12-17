using System;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;

// Offline checks for the garden-flat vent runtime (no Unity): ownership of
// E, timing at several rates, pause, reversal, leave and return, the pose
// against the Python geometry, the sound parameters, latch cues and allocation.
static class Program
{
    static int failures;

    static void Check(bool ok, string what)
    {
        Console.WriteLine((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    static float Db(float a) => 20 * MathF.Log10(a);

    static int Main(string[] args)
    {
        string Read(string n) => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, n));
        var hill = new FlatPlan("Hill", Read("HillPlan.csv"));
        if (args.Length == 3 && args[0] == "--listen")
        {
            WindowTake.Record(hill, args[1], args[2]);
            return 0;
        }
        if (args.Length != 0) throw new ArgumentException("Expected --listen SMICHOV OUTPUT");
        var city = new FlatPlan("City", Read("CityPlan.csv"));
        var car = new DriveModel();
        var vent = new GardenVent();

        bool At(FlatPlan plan, float x, float z)
        {
            plan.Walker.Arrive(car, plan.At(x, z), plan.Yaw);
            return vent.Owns(plan);
        }

        // ---------------------------------------------------- who gets E
        Check(At(hill, -3.33f, .704f), "Owns E at the nearest standing point in front of the radiator (-3.33, 0.704)");
        Check(At(hill, -2.90f, .90f), "Owns E from the right of the window (-2.90, 0.90)");
        Check(!At(hill, -4.40f, 1.30f), "Reading lamp keeps E beside it (-4.40, 1.30)");
        Check(!At(hill, -1.30f, 1.40f), "Turntable keeps E (-1.30, 1.40)");
        Check(!At(hill, -3.33f, 1.40f), "Out of reach 1.15 m back in the room (-3.33, 1.40)");
        Check(!At(hill, 0f, .60f), "Not from the entrance stair (0, 0.60)");
        Check(!At(city, -3.33f, .704f) && !vent.Owns(null), "Only in the garden flat");

        bool Standable(float x, float z)
        {
            var p = hill.At(x, z);
            foreach (var b in hill.Walls)
            {
                float dx = p.X - b.X, dz = p.Y - b.Z;
                if (MathF.Abs(dx * b.C - dz * b.S) <= b.HalfWidth + .28f &&
                    MathF.Abs(dx * b.S + dz * b.C) <= b.HalfLength + .28f) return false;
            }
            return true;
        }
        bool LampNear(float x, float z)
        {
            var w = hill.At(x, z);
            return Vector2.Distance(w, hill.Places["lamp"]) <= 1.43f && Vector2.Distance(w, hill.Places["print"]) > 1.43f;
        }
        int owned = 0, ownedStand = 0, lampBefore = 0, lampAfter = 0;
        for (float x = -4.85f; x < 1.55f; x += .02f)
            for (float z = .25f; z < 7.75f; z += .02f)
            {
                hill.Walker.Arrive(car, hill.At(x, z), hill.Yaw);
                if (hill.Walker.GroundY <= hill.FloorY - .01f) continue;
                bool mine = vent.Owns(hill), fits = Standable(x, z);
                if (mine) owned++;
                if (mine && fits) ownedStand++;
                if (fits && LampNear(x, z)) { lampBefore++; if (!mine) lampAfter++; }
            }
        Console.WriteLine($"      vent owns {owned * .0004f:F2} m² of plan, {ownedStand * .0004f:F2} m² where a walker fits; " +
                          $"reading lamp {lampBefore * .0004f:F2} → {lampAfter * .0004f:F2} m²");
        Check(ownedStand > 0 && lampAfter > 0, "Both the vent and the reading lamp keep standing room");

        // ---------------------------------------------------- timing, cues, pause
        foreach (int hz in new[] { 30, 60, 144 })
        {
            var t = new GardenVent();
            float dt = 1f / hz, clock = 0, stayAt = -1;
            t.Toggle();
            int release = 0, stays = 0;
            for (int i = 0; i < hz * 2; ++i)
            {
                var c = t.Step(dt);
                clock += dt;
                if (c == GardenVent.Cue.Release) release++;
                if (c == GardenVent.Cue.Stay) { stays++; stayAt = clock; }
            }
            Console.WriteLine($"      {hz,3} Hz: release cues {release}, stay cue at {stayAt:F3} s");
            Check(release == 1 && stays == 1 && MathF.Abs(stayAt - GardenVent.Seconds) <= dt + 1e-4f && t.Fraction == 1,
                  $"{hz} Hz: one release, one stay at the end of {GardenVent.Seconds} s");
        }
        {
            var t = new GardenVent();
            t.Toggle();
            t.Step(.3f);
            float held = t.Fraction;
            Check(t.Step(0) == GardenVent.Cue.None && t.Fraction == held, "Pause (zero step) freezes the sash");
            t.Toggle();                                  // reverse mid-way
            var cues = Enumerable.Range(0, 120).Select(_ => t.Step(1 / 60f)).Where(c => c != GardenVent.Cue.None).ToArray();
            Check(cues.Length == 1 && cues[0] == GardenVent.Cue.Seat && t.Fraction == 0,
                  "Reversed mid-travel: no stay, no second release, one seat cue when shut");
            t.Toggle();
            t.Step(.2f);
            t.Settle();                                  // leave the flat mid-movement
            Check(t.Open && t.Fraction == 1 && t.Step(1 / 60f) == GardenVent.Cue.None,
                  "Leaving mid-travel settles open silently; the state is kept for the next visit");
        }

        // ---------------------------------------------------- pose against vent.py
        var rows = Read("pose_samples.csv").Split('\n', StringSplitOptions.RemoveEmptyEntries).Skip(1)
            .Select(r => r.Split(',')).ToArray();
        float F(string s) => float.Parse(s, CultureInfo.InvariantCulture);
        var full = new GardenVent();
        full.Toggle();
        full.Step(1);
        full.SashPose(hill, out var q, out var off);
        float worst = 0;
        foreach (var r in rows)
        {
            var closed = new Vector3(F(r[1]), F(r[2]), F(r[3]));
            var open = new Vector3(F(r[4]), F(r[5]), F(r[6]));
            var got = r[0] == "vent" ? Vector3.Transform(closed, q) + off : closed + full.CordOffset;
            worst = MathF.Max(worst, Vector3.Distance(got, open));
        }
        Console.WriteLine($"      pose vs vent.py: worst {worst * 1000:F2} mm over {rows.Length} points");
        Check(worst < .001f, "Runtime pose matches the generator within 1 mm");
        new GardenVent().SashPose(hill, out var q0, out var o0);
        Check(q0 == Quaternion.Identity && o0.Length() < 1e-3f, "Closed pose is the pack as written");

        // ---------------------------------------------------- what the room hears
        Check(vent.WallCutoff(hill) == 2150 && vent.Enclosure(hill) == 1, "Closed: today's 2150 Hz wall and full enclosure");
        Check(full.WallCutoff(hill) == GardenVent.OpenCutoff && full.WallCutoff(city) == 2150 &&
              MathF.Abs(full.Enclosure(hill) - GardenVent.OpenEnclosure) < 1e-6f && full.Enclosure(city) == 1,
              "Open: brighter wall and less enclosure, garden flat only");
        var stand = hill.At(-3.33f, .704f);
        var right = new Vector2(hill.Outward.Y, -hill.Outward.X);   // facing the window
        foreach (var (label, rain, day) in new[] { ("day", 0f, 1f), ("dusk", 0f, .3f), ("rain", .6f, 1f), ("night", 0f, .05f) })
        {
            var shut = HillCourtsListener.At(stand.X, stand.Y, right.X, right.Y, 1, rain, day);
            var wide = HillCourtsListener.At(stand.X, stand.Y, right.X, right.Y, full.Enclosure(hill), rain, day);
            Console.WriteLine($"      {label,-5}: garden layer {Db(wide.GardenLevel / shut.GardenLevel):+0.0;-0.0} dB, " +
                              $"corner {shut.GardenCorner:F0} → {wide.GardenCorner:F0} Hz, pan {shut.GardenPan:F2} → {wide.GardenPan:F2}, quiet {wide.GardenQuiet}");
        }
        var s0 = HillCourtsListener.At(stand.X, stand.Y, right.X, right.Y, 1);
        var s1 = HillCourtsListener.At(stand.X, stand.Y, right.X, right.Y, full.Enclosure(hill));
        Check(s1.GardenLevel > s0.GardenLevel * 2.5f, "Garden layer at least 8 dB louder at the open vent (clear sight line)");

        // ---------------------------------------------------- latch sound
        foreach (int rate in new[] { 44100, 48000 })
        {
            var buf = new float[GardenVent.Length(rate)];
            foreach (var cue in new[] { GardenVent.Cue.Release, GardenVent.Cue.Stay, GardenVent.Cue.Seat })
            {
                GardenVent.Render(cue, buf, rate);
                float peak = buf.Max(MathF.Abs), mean = buf.Average();
                double rms = Math.Sqrt(buf.Select(x => (double)x * x).Average());
                int tail = Array.FindLastIndex(buf, x => MathF.Abs(x) > peak * .001f);
                if (rate == 48000)
                    Console.WriteLine($"      {cue,-7} peak {Db(peak):F1} dBFS, rms {20 * Math.Log10(rms):F1} dBFS, " +
                                      $"-60 dB after {1000f * tail / rate:F0} ms, first sample {buf[0]:F5}, dc {mean:E1}");
                Check(peak <= .064f && tail < buf.Length - 1 && MathF.Abs(buf[0]) < 1e-6f && MathF.Abs(mean) < 1e-3f,
                      $"{cue} at {rate} Hz: under -23.9 dBFS, decays inside the buffer, starts at zero");
            }
            var again = new float[buf.Length];
            GardenVent.Render(GardenVent.Cue.Seat, again, rate);
            Check(again.SequenceEqual(buf), $"Deterministic at {rate} Hz");
        }

        // ---------------------------------------------------- allocation
        hill.Walker.Arrive(car, stand, hill.Yaw);
        var a = new GardenVent();
        vent.Owns(hill); a.Step(.01f); a.SashPose(hill, out _, out _);
        long before = GC.GetAllocatedBytesForCurrentThread();
        int hits = 0;
        for (int i = 0; i < 100000; ++i)
        {
            if (a.Owns(hill)) hits++;
            if (i % 5000 == 0) a.Toggle();
            a.Step(1 / 144f);
            a.SashPose(hill, out var rq, out var ro);
            if (a.WallCutoff(hill) + a.Enclosure(hill) + rq.W + ro.X + a.CordOffset.Y > 1e9f) hits--;
        }
        long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
        Console.WriteLine($"      100,000 frames of Owns + Toggle + Step + pose + sound values: {bytes} bytes allocated");
        Check(bytes == 0 && hits == 100000, "No allocation per frame");
        return failures == 0 ? 0 : 1;
    }
}
