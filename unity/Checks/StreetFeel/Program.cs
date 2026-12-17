using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using PragueDrive;
using static System.MathF;

static class StreetFeel
{
    static string Data(string f) => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, f));
    static int failures;
    static void Check(bool ok, string what) { if (!ok) { failures++; Console.WriteLine("FAIL  " + what); } }

    static void CheckDerivatives()
    {
        foreach (int hz in new[] { 30, 60, 120 })
        {
            var trace = new FeelTrace();
            for (int i = 0; i <= hz; ++i)
            {
                float t = i / (float)hz;
                float height = .5f * t * t;
                trace.Add(new FeelTrace.Frame { T = t, Heave = height, C3 = -height,
                    Yaw = (float)Math.IEEERemainder(175 + 30 * height, 360), Roll = -4 * t });
            }
            foreach (int clock in new[] { 30, 60 })
            {
                var data = trace.Resample(clock);
                Check(data.Count == Math.Min(clock, hz) - 3 &&
                    data.All(p => Abs(p.Vertical - 1) < .002f && Abs(p.Corner - 1) < .002f &&
                        Abs(p.YawAccel - 30) < .18f && Abs(p.RollRate + 4) < .001f),
                    $"Accelerating height, corner and wrapped yaw at {hz} Hz on a {clock} Hz clock");
            }
        }
    }

    static int Main(string[] args)
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        CheckDerivatives();
        bool wet = args.Contains("--wet"), quick = args.Contains("--quick");
        if (args.Contains("--sweep")) { Kerbs.Sweep(); return 0; }
        var district = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var evidence = new GroundEvidence(district, Data("signals-and-crossings.csv"), Data("Track.csv"));
        Console.WriteLine($"Ground {district.TriangleCount} triangles, {district.Obstacles.Length} static obstacles, {(wet ? "wet" : "dry")}");

        var all = new List<Jolt>();
        foreach (bool reverse in new[] { false, true })
        {
            var route = new RouteDriver(Data("Route.csv"), district, reverse);
            string dir = reverse ? "return" : "outbound";
            foreach (var (model, make) in new (string, Func<ICar>)[] { ("production", () => new Production()), ("prototype", () => new Rubber()) })
            foreach (float cap in new[] { 48.6f, 15f })
            foreach (int hz in quick ? new[] { 60 } : new[] { 30, 60, 120, 144 })
            {
                string run = $"{dir} {cap:F0}km/h {hz}Hz {model}";
                var r = Drive.Run(route, district.Sample, district.Obstacles, hz, cap, wet ? 1 : 0, make);
                var samples = r.Trace.Resample(30);
                var jolts = Jolts.Find(samples, run, .25f);
                // Drop display-clock artifacts before a stronger 144 Hz peak can
                // hide a neighbouring contact in the five-metre clustering.
                if (model == "production" && hz != 144) all.AddRange(jolts);
                float pv = samples.Max(p => Abs(p.Vertical)), pp = samples.Max(p => Abs(p.PitchRate));
                float pr = samples.Max(p => Abs(p.RollRate)), py = samples.Max(p => Abs(p.YawAccel));
                Console.WriteLine($"{run,-26} {(r.Arrived ? "arrived" : "STOPPED " + r.Failure)} {r.Seconds:F1}s {r.Distance:F0}m peak {r.PeakKph:F1}km/h " +
                    $"| jolts {jolts.Count}, peak vertical {pv:F1} m/s², pitch {pp:F1}°/s, roll {pr:F1}°/s, yaw accel {py:F0}°/s², impacts {r.Impacts}, max offset {r.WorstOffset:F2} m, arch {Max(0, r.Intrusion) * 100:F1} cm");
                Check(r.Arrived, run + " did not arrive");
            }
        }

        // DriveModel advances in whole 240 Hz ticks and GtView draws the latest
        // tick. At 144 Hz a frame holds one or two ticks, so drawn motion
        // judders. Stamping the same poses with tick time removes the jolts.
        Console.WriteLine();
        Console.WriteLine("Presentation timing (outbound, 49 km/h cap): peak vertical m/s² and jolts per run, frame clock vs tick clock");
        var outRoute = new RouteDriver(Data("Route.csv"), district, false);
        foreach (int hz in new[] { 60, 75, 90, 120, 144, 165 })
        {
            var r = Drive.Run(outRoute, district.Sample, district.Obstacles, hz, 48.6f, wet ? 1 : 0, () => new Production());
            var shown = r.Trace.Resample(); var ticked = r.SimTrace.Resample();
            float a = shown.Max(p => Abs(p.Vertical)), b = ticked.Max(p => Abs(p.Vertical));
            int ja = Jolts.Find(shown, "").Count, jb = Jolts.Find(ticked, "").Count;
            Console.WriteLine($"  {hz,3} Hz ({240f / hz:F2} ticks per frame): frame clock {a,5:F1} m/s², {ja,3} jolts | tick clock {b,4:F1} m/s², {jb,2} jolts");
            if (hz % 60 == 0 || hz == 120) Check(a < 4f, $"{hz} Hz shows judder");
            Check(b < 4f, $"{hz} Hz motion itself jolts once stamped with tick time");
        }

        Console.WriteLine();
        Console.WriteLine("Worst places at 30/60/120 Hz (144 Hz excluded: see presentation timing; merged within 5 m across runs; score 1 = 3 m/s² vertical, 20°/s pitch/roll or 400°/s² yaw)");
        var places = new List<List<Jolt>>();
        foreach (var j in all.OrderByDescending(j => j.Score))
        {
            var home = places.FirstOrDefault(p => p[0].Run.Split(' ')[0] == j.Run.Split(' ')[0] &&
                (new System.Numerics.Vector2(p[0].X - j.X, p[0].Z - j.Z)).Length() < 5);
            if (home == null) places.Add(new List<Jolt> { j }); else home.Add(j);
        }
        int rank = 0;
        foreach (var p in places.Take(10))
        {
            var j = p[0];
            var step = evidence.Under(j.X, j.Z, j.Yaw);
            int runs = p.Select(x => x.Run).Distinct().Count();
            Console.WriteLine($"{++rank,2}. {j.Run.Split(' ')[0]} s {j.S:F1} m {j.Street} ({j.X:F1}, {j.Z:F1}) at {j.Speed:F0} km/h: " +
                $"vertical {j.Vertical:F1} m/s², pitch {j.PitchRate:F0}°/s, roll {j.RollRate:F0}°/s, yaw {j.YawAccel:F0}°/s² " +
                $"[score {j.Score:F1}, {runs} of {(quick ? 2 : 6)} production runs, worst {j.Run}] ground: {step}; mapped: {evidence.Mapped(j.X, j.Z)}");
        }

        Console.WriteLine();
        Console.WriteLine("Sudden ground steps on the wheel lines (outbound stations, ≥ 2 cm over 1 cm)");
        var outbound = new RouteDriver(Data("Route.csv"), district, false);
        var steps = evidence.Corridor(outbound);
        Console.WriteLine($"{steps.Count} steps; {steps.Count(x => x.step.Height >= .055f)} ≥ 5.5 cm, {steps.Count(x => x.step.Height > .2f)} > 20 cm");
        foreach (var (s, off, step) in steps.Take(12))
            Console.WriteLine($"  s {s:F2} m offset {off:+0.00;-0.00} m ({step.X:F2}, {step.Z:F2}): {step}; mapped: {evidence.Mapped(step.X, step.Z)}");

        var kerbs = evidence.Kerbs(outbound, district.Obstacles);
        Console.WriteLine();
        Console.WriteLine($"Kerb lips beside the gold line (every 2 m, both sides, within 12 m): {kerbs.Count} found");
        foreach (var (lo, hi) in new[] { (0f, .04f), (.04f, .08f), (.08f, .12f), (.12f, .16f), (.16f, .20f), (.20f, .30f), (.30f, 99f) })
        {
            var band = kerbs.Where(k => k.height >= lo && k.height < hi).ToList();
            Console.WriteLine($"  {lo * 100,3:F0}–{(hi > 9 ? "  " : (hi * 100).ToString("F0")),2} cm: {band.Count,4} lips, {band.Count(k => k.blocked),4} under a static obstacle");
        }
        foreach (var k in kerbs.Where(k => !k.blocked).OrderByDescending(k => k.height).Take(8))
            Console.WriteLine($"  open lip {k.height * 100:F1} cm at s {k.s:F0} m {(k.side < 0 ? "left" : "right")} {k.offset:F2} m ({k.x:F1}, {k.z:F1}) " +
                $"{k.low.ToString().ToLowerInvariant()}→{k.high.ToString().ToLowerInvariant()} on {outbound.Locate(new System.Numerics.Vector2(k.x, k.z)).street}; mapped: {evidence.Mapped(k.x, k.z)}");

        Kerbs.Run(Check, quick);
        Console.WriteLine(failures == 0 ? "PASS  StreetFeel" : $"{failures} failures");
        return failures == 0 ? 0 : 1;
    }
}
