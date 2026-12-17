using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Text;
using PragueDrive;

// Offline checks for the city saloon voice (tasks 395–397).
//   dotnet run -c Release                      standalone checks
//   dotnet run -c Release -- --write ../results.json --wav /tmp/saloon
//   dotnet run -c Release -p:Hooked=true -p:Assets=<patched> also checks DriveSynth
static class Program
{
    const int Rate = 48000;
    static readonly CultureInfo Inv = CultureInfo.InvariantCulture;
    static readonly Dictionary<string, List<Key>> Scenarios = Load("scenarios.csv");
    static readonly SortedDictionary<string, object> Results = new SortedDictionary<string, object>();
    static int passed;

    struct Key { public float T, Rpm, Pedal, Speed, Braking; public int Gear; }

    static Dictionary<string, List<Key>> Load(string path)
    {
        var all = new Dictionary<string, List<Key>>();
        foreach (var line in File.ReadAllLines(Path.Combine(AppContext.BaseDirectory, path)))
        {
            if (line.StartsWith("scenario")) continue;
            var c = line.Split(',');
            if (!all.TryGetValue(c[0], out var list)) all[c[0]] = list = new List<Key>();
            list.Add(new Key {
                T = F(c[1]), Rpm = F(c[2]), Pedal = F(c[3]), Gear = int.Parse(c[4], Inv),
                Speed = F(c[5]), Braking = F(c[6]) });
        }
        return all;
    }

    static float F(string s) => float.Parse(s, Inv);

    static Key At(List<Key> keys, float t)
    {
        int i = 0;
        while (i + 1 < keys.Count && keys[i + 1].T <= t) i++;
        if (i + 1 >= keys.Count) return keys[i];
        var a = keys[i]; var b = keys[i + 1];
        float u = (t - a.T) / (b.T - a.T);
        return new Key { T = t, Gear = a.Gear,
            Rpm = a.Rpm + u * (b.Rpm - a.Rpm), Pedal = a.Pedal + u * (b.Pedal - a.Pedal),
            Speed = a.Speed + u * (b.Speed - a.Speed), Braking = a.Braking + u * (b.Braking - a.Braking) };
    }

    static float Rev(float rpm) => Math.Max(0, Math.Min(1, (rpm - 900) / 4900));

    // Renders the voice the way DriveSynth drives CrossoverVoice: Tune at
    // the synth's control rate (rate / 800), Next every sample.
    static float[] Saloon(List<Key> keys, int rate, float cabin, float seconds = -1)
    {
        if (seconds < 0) seconds = keys[keys.Count - 1].T;
        float dt = 1f / rate;
        var voice = new SaloonVoice();
        voice.Init(dt, MathF.Sqrt(rate / 48000f));
        int n = (int)(seconds * rate), period = rate / 800;
        var output = new float[n];
        for (int i = 0; i < n; i++)
        {
            var k = At(keys, i * dt);
            if (i % period == 0) voice.Tune(dt, Rev(k.Rpm), k.Pedal, k.Speed);
            output[i] = voice.Next(dt, k.Rpm, Rev(k.Rpm), k.Pedal, k.Speed, k.Gear, k.Braking, cabin, out _);
        }
        return output;
    }

    static float[] Saloon(string name, int rate, float cabin) => Saloon(Scenarios[name], rate, cabin);

    static List<Key> Steady(float rpm, float pedal, int gear, float speed, float braking = 0) =>
        new List<Key> { new Key { T = 0, Rpm = rpm, Pedal = pedal, Gear = gear, Speed = speed, Braking = braking },
                        new Key { T = 2, Rpm = rpm, Pedal = pedal, Gear = gear, Speed = speed, Braking = braking } };

    // The game's crossover voice, reached by reflection for level and
    // character comparisons with the same inputs.
    static float[] Crossover(List<Key> keys, int rate, float cabin, float seconds = -1)
    {
        if (seconds < 0) seconds = keys[keys.Count - 1].T;
        var type = typeof(DriveSynth).GetNestedType("CrossoverVoice", BindingFlags.NonPublic);
        object voice = Activator.CreateInstance(type);
        float dt = 1f / rate;
        type.GetMethod("Init").Invoke(voice, new object[] { dt, MathF.Sqrt(rate / 48000f) });
        var tune = type.GetMethod("Tune");
        var next = type.GetMethod("Next");
        int n = (int)(seconds * rate), period = rate / 800;
        var output = new float[n];
        var args = new object[8];
        for (int i = 0; i < n; i++)
        {
            var k = At(keys, i * dt);
            if (i % period == 0) tune.Invoke(voice, new object[] { dt, Rev(k.Rpm), k.Pedal, k.Speed });
            args[0] = dt; args[1] = k.Rpm; args[2] = Rev(k.Rpm); args[3] = k.Pedal; args[4] = k.Speed;
            args[5] = k.Gear; args[6] = cabin; args[7] = 0f;
            output[i] = (float)next.Invoke(voice, args);
        }
        return output;
    }

    // ---- measures -------------------------------------------------------

    static float[] Slice(float[] x, int rate, double from, double to)
    {
        int a = (int)(from * rate), b = Math.Min(x.Length, (int)(to * rate));
        var y = new float[b - a];
        Array.Copy(x, a, y, 0, y.Length);
        return y;
    }

    static double Rms(float[] x) { double e = 0; foreach (var v in x) e += v * (double)v; return Math.Sqrt(e / x.Length); }
    static double Peak(float[] x) { double p = 0; foreach (var v in x) p = Math.Max(p, Math.Abs(v)); return p; }
    static double Db(double v) => 20 * Math.Log10(Math.Max(v, 1e-12));

    static double Tone(float[] x, int rate, double hz)
    {
        double re = 0, im = 0, w = 2 * Math.PI * hz / rate;
        for (int i = 0; i < x.Length; i++) { re += x[i] * Math.Cos(w * i); im += x[i] * Math.Sin(w * i); }
        return 2 * Math.Sqrt(re * re + im * im) / x.Length;
    }

    static double StrongestBetween(float[] x, int rate, double lo, double hi, double step = .5)
    {
        double best = 0, at = lo;
        for (double f = lo; f <= hi; f += step) { double a = Tone(x, rate, f); if (a > best) { best = a; at = f; } }
        return at;
    }

    // RBJ band-pass, constant 0 dB peak gain.
    static double BandRms(float[] x, int rate, double hz, double q)
    {
        double w = 2 * Math.PI * hz / rate, alpha = Math.Sin(w) / (2 * q), a0 = 1 + alpha;
        double b0 = alpha / a0, b2 = -alpha / a0, a1 = -2 * Math.Cos(w) / a0, a2 = (1 - alpha) / a0;
        double x1 = 0, x2 = 0, y1 = 0, y2 = 0, e = 0;
        foreach (var v in x)
        {
            double y = b0 * v + b2 * x2 - a1 * y1 - a2 * y2;
            x2 = x1; x1 = v; y2 = y1; y1 = y; e += y * y;
        }
        return Math.Sqrt(e / x.Length);
    }

    // Energy above hz through two cascaded RBJ high-passes (24 dB/octave).
    static double HighRms(float[] x, int rate, double hz)
    {
        double w = 2 * Math.PI * hz / rate, alpha = Math.Sin(w) / (2 * .7071), c = Math.Cos(w), a0 = 1 + alpha;
        double b0 = (1 + c) / 2 / a0, b1 = -(1 + c) / a0, a1 = -2 * c / a0, a2 = (1 - alpha) / a0;
        var y = Array.ConvertAll(x, v => (double)v);
        for (int pass = 0; pass < 2; pass++)
        {
            double x1 = 0, x2 = 0, y1 = 0, y2 = 0;
            for (int i = 0; i < y.Length; i++)
            {
                double v = b0 * y[i] + b1 * x1 + b0 * x2 - a1 * y1 - a2 * y2;
                x2 = x1; x1 = y[i]; y2 = y1; y1 = v; y[i] = v;
            }
        }
        double e = 0; foreach (var v in y) e += v * v;
        return Math.Sqrt(e / y.Length);
    }

    // ITU-R BS.1770-4 integrated loudness of a mono signal (K-weighting,
    // 400 ms blocks with 75 % overlap, −70 LUFS absolute and −10 LU relative
    // gates). Coefficients for any rate as in libebur128.
    static double Loudness(float[] x, int rate)
    {
        double K = Math.Tan(Math.PI * 1681.974450955533 / rate), Q = .7071752369554196;
        double Vh = Math.Pow(10, 3.999843853973347 / 20), Vb = Math.Pow(Vh, .4996667741545416);
        double a0 = 1 + K / Q + K * K;
        double[] sb = { (Vh + Vb * K / Q + K * K) / a0, 2 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0 };
        double[] sa = { 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0 };
        K = Math.Tan(Math.PI * 38.13547087602444 / rate); Q = .5003270373238773;
        double h0 = 1 + K / Q + K * K;
        double[] ha = { 2 * (K * K - 1) / h0, (1 - K / Q + K * K) / h0 };
        var z = new double[x.Length];
        double x1 = 0, x2 = 0, y1 = 0, y2 = 0, u1 = 0, u2 = 0, w1 = 0, w2 = 0;
        for (int i = 0; i < x.Length; i++)
        {
            double y = sb[0] * x[i] + sb[1] * x1 + sb[2] * x2 - sa[0] * y1 - sa[1] * y2;
            x2 = x1; x1 = x[i]; y2 = y1; y1 = y;
            double w = y - 2 * u1 + u2 - ha[0] * w1 - ha[1] * w2;
            u2 = u1; u1 = y; w2 = w1; w1 = w;
            z[i] = w * w;
        }
        int block = (int)(.4 * rate), hop = block / 4;
        var blocks = new List<double>();
        for (int s = 0; s + block <= z.Length; s += hop)
        {
            double e = 0; for (int i = s; i < s + block; i++) e += z[i];
            blocks.Add(e / block);
        }
        double Gated(double threshold)
        {
            double sum = 0; int count = 0;
            foreach (var b in blocks) if (-.691 + 10 * Math.Log10(b) > threshold) { sum += b; count++; }
            return count == 0 ? double.NegativeInfinity : -.691 + 10 * Math.Log10(sum / count);
        }
        return Gated(Gated(-70) - 10);
    }

    static void Check(bool ok, string what, string detail)
    {
        Console.WriteLine($"{(ok ? "PASS" : "FAIL")}  {what}: {detail}");
        if (!ok) throw new InvalidOperationException(what + ": " + detail);
        passed++;
    }

    static double R(double v, int digits = 2) => Math.Round(v, digits) + 0.0;

    // ---- checks ---------------------------------------------------------

    static void Main(string[] args)
    {
        string write = null, wav = null;
        for (int i = 0; i < args.Length; i++)
        {
            if (args[i] == "--write") write = args[++i];
            if (args[i] == "--wav") wav = args[++i];
        }

        // The meter itself: a full-scale 997 Hz sine in one channel reads −3.01 LUFS.
        var sine = new float[Rate * 3];
        for (int i = 0; i < sine.Length; i++) sine[i] = (float)Math.Sin(2 * Math.PI * 997 * i / Rate);
        double meter = Loudness(sine, Rate);
        Check(Math.Abs(meter + 3.01) < .05, "Loudness meter", $"{meter:F2} LUFS for a 0 dBFS 997 Hz mono sine");

        // Firing frequency follows rpm/30 for an even-firing four.
        var firing = new SortedDictionary<string, double>();
        foreach (float rpm in new[] { 900f, 1800f, 3000f, 4500f })
        {
            var x = Slice(Saloon(Steady(rpm, .3f, 0, 0), Rate, 0), Rate, .5, 1.5);
            double f = StrongestBetween(x, Rate, 20, 260);
            firing[rpm.ToString(Inv)] = f;
            double order = Math.Max(1, Math.Round(f / (rpm / 30)));
            Check(Math.Abs(f - order * rpm / 30) <= 1.5, $"Firing pitch at {rpm} rpm",
                $"strongest {f:F1} Hz = firing order {order} of {rpm / 30:F1} Hz");
        }
        Results["firing_hz_strongest_20_260"] = firing;

        // Imperfect idle: the lean cylinder and weak firings put energy at
        // half and quarter orders (7.5 Hz cycle) that a perfect four lacks.
        var idle = Saloon("idle", Rate, 0);
        var idleTail = Slice(idle, Rate, 1, 6);
        double main = Tone(idleTail, Rate, 30), half = Tone(idleTail, Rate, 22.5) + Tone(idleTail, Rate, 37.5);
        double[] windows = new double[5];
        for (int s = 0; s < 5; s++) windows[s] = Db(Rms(Slice(idle, Rate, 1 + s, 2 + s)));
        double spread = 0; foreach (var w in windows) spread = Math.Max(spread, Math.Abs(w - windows[0]));
        Check(half / main > .08 && half / main < .9, "Imperfect idle", $"off-order energy {half / main:F3} of the 30 Hz firing tone");
        Results["idle_off_order_ratio"] = R(half / main, 3);
        Results["idle_rms_dbfs_per_second"] = Array.ConvertAll(windows, w => R(w));

        // Load contrast at 3000 rpm.
        double loaded = Rms(Slice(Saloon(Steady(3000, .95f, 0, 0), Rate, 0), Rate, .5, 1.5));
        double light = Rms(Slice(Saloon(Steady(3000, .05f, 0, 0), Rate, 0), Rate, .5, 1.5));
        Check(loaded / light > 1.6, "Load contrast", $"{Db(loaded / light):F1} dB between 95 % and 5 % pedal at 3000 rpm");
        Results["load_contrast_db_3000rpm"] = R(Db(loaded / light));

        // Lift-off: a short intake suck right after the lift, then a quieter
        // driven overrun with burble pops; both differ from steady load.
        var lift = Saloon("liftoff", Rate, 0);
        double before = Rms(Slice(lift, Rate, 1.0, 1.5));
        double suck = BandRms(Slice(lift, Rate, 1.55, 1.80), Rate, 2200, .8);
        double suckLater = BandRms(Slice(lift, Rate, 3.0, 3.25), Rate, 2200, .8);
        double coast = Rms(Slice(lift, Rate, 2.5, 3.5));
        Check(suck > 1.4 * suckLater, "Lift-off transient", $"2.2 kHz band {Db(suck / suckLater):F1} dB above the settled overrun");
        Check(coast < .7 * before, "Lift-off level", $"overrun {Db(coast / before):F1} dB under steady load at similar rpm");
        int pops = 0; var overrun = Slice(lift, Rate, 1.8, 5);
        double coastRms = Rms(overrun);
        for (int i = 0, guard = 0; i < overrun.Length; i++, guard--)
            if (Math.Abs(overrun[i]) > 3.5 * coastRms && guard <= 0) { pops++; guard = Rate / 50; }
        Check(pops >= 2 && pops <= 60, "Overrun burble", $"{pops} pops over 3.2 s of overrun from 4300 to 2600 rpm");
        Results["liftoff"] = new SortedDictionary<string, object> {
            ["intake_suck_db_over_settled"] = R(Db(suck / suckLater)),
            ["overrun_db_under_load"] = R(Db(coast / before)), ["burble_pops_3_2s"] = pops };

        // Gear changes: the clunk and torque dip in the pull-away.
        var pull = Saloon("pullaway", Rate, 0);
        double preShift = BandRms(Slice(pull, Rate, 3.2, 3.33), Rate, 70, 3);
        double shiftHit = BandRms(Slice(pull, Rate, 3.35, 3.5), Rate, 70, 3);
        Check(shiftHit > 1.5 * preShift, "Gear change clunk", $"70 Hz band {Db(shiftHit / preShift):F1} dB up in the 150 ms after 1→2");
        Results["shift_clunk_db_1_to_2"] = R(Db(shiftHit / preShift));

        // Reverse whine versus first gear at the same rpm and speed.
        double rev = Tone(Slice(Saloon(Steady(1500, .3f, -1, 1.5f), Rate, 0), Rate, .5, 1.5), Rate, 1500 / 60.0 * 13.5);
        double first = Tone(Slice(Saloon(Steady(1500, .3f, 1, 1.5f), Rate, 0), Rate, .5, 1.5), Rate, 1500 / 60.0 * 13.5);
        Check(rev > 3 * first, "Reverse whine", $"{Db(rev / first):F1} dB over first gear at 337.5 Hz");
        Results["reverse_whine_db_over_first"] = R(Db(rev / first));

        // Driver's seat: the rear bulkhead dulls the top and keeps the boom.
        var outside = Saloon(Steady(3500, .7f, 0, 0), Rate, 0);
        var seat = Saloon(Steady(3500, .7f, 0, 0), Rate, 1);
        double total = Rms(Slice(seat, Rate, .5, 1.5)) / Rms(Slice(outside, Rate, .5, 1.5));
        double top = HighRms(Slice(seat, Rate, .5, 1.5), Rate, 2000) / HighRms(Slice(outside, Rate, .5, 1.5), Rate, 2000);
        double low = Tone(Slice(seat, Rate, .5, 1.5), Rate, 3500 / 30.0) / Tone(Slice(outside, Rate, .5, 1.5), Rate, 3500 / 30.0);
        Check(total > .35 && total < .9 && top < .3 && low > .6, "Driver's seat",
            $"total {Db(total):F1} dB, above 2 kHz {Db(top):F1} dB, firing tone {Db(low):F1} dB");
        Results["seat_vs_outside_db"] = new SortedDictionary<string, object> {
            ["total"] = R(Db(total)), ["above_2000"] = R(Db(top)), ["firing_tone"] = R(Db(low)) };

        // Sample rates.
        var rates = new SortedDictionary<string, object>();
        foreach (int rate in new[] { 22050, 44100, 48000, 96000 })
        {
            var row = new SortedDictionary<string, object>();
            foreach (var name in new[] { "sweep", "pullaway", "brakereverse" })
                row[name] = R(Db(Rms(Saloon(name, rate, 0))));
            row["firing_hz_at_3000"] = StrongestBetween(Slice(Saloon(Steady(3000, .3f, 0, 0), rate, 0), rate, .5, 1.5), rate, 20, 260);
            rates[rate.ToString(Inv)] = row;
        }
        var reference = (SortedDictionary<string, object>)rates["48000"];
        foreach (var pair in rates)
        {
            var row = (SortedDictionary<string, object>)pair.Value;
            foreach (var name in new[] { "sweep", "pullaway", "brakereverse" })
            {
                double d = (double)row[name] - (double)reference[name];
                Check(Math.Abs(d) < 1.0, $"Rate {pair.Key} {name}", $"{Math.Round(d, 2) + 0:+0.00;-0.00;+0.00} dB against 48 kHz");
            }
            Check(Math.Abs((double)row["firing_hz_at_3000"] - 100) <= 1, $"Rate {pair.Key} pitch", $"{row["firing_hz_at_3000"]} Hz at 3000 rpm");
        }
        Results["rms_dbfs_by_rate"] = rates;

        // Against the crossover voice with the same inputs.
        var compare = new SortedDictionary<string, object>();
        foreach (var (label, keys) in new[] {
            ("idle", Steady(900, 0, 0, 0)), ("part_3000", Steady(3000, .5f, 2, 10)),
            ("full_4500", Steady(4500, 1, 2, 14)), ("coast_2500", Steady(2500, 0, 3, 12)) })
        {
            double s = Rms(Slice(Saloon(keys, Rate, 0), Rate, .5, 1.5)), c = Rms(Slice(Crossover(keys, Rate, 0), Rate, .5, 1.5));
            compare[label] = R(Db(s / c));
            Console.WriteLine($"      {label}: saloon {Db(s):F1} dBFS, crossover {Db(c):F1} dBFS");
        }
        foreach (var name in new[] { "part_3000", "full_4500" })
            Check(Math.Abs((double)compare[name]) < 3, $"Level vs crossover {name}", $"{compare[name]:+0.00;-0.00} dB");
        Results["saloon_minus_crossover_db"] = compare;

        // Headroom, clipping and finite output over every scenario.
        var levels = new SortedDictionary<string, object>();
        double worst = 0;
        foreach (var name in Scenarios.Keys)
            foreach (float cabin in new[] { 0f, 1f })
            {
                var x = Saloon(name, Rate, cabin);
                foreach (var v in x) if (!float.IsFinite(v)) throw new InvalidOperationException("non-finite sample in " + name);
                double p = Peak(x);
                worst = Math.Max(worst, p);
                levels[name + (cabin > 0 ? "_seat" : "_outside")] = new SortedDictionary<string, object> {
                    ["peak_dbfs"] = R(Db(p)), ["rms_dbfs"] = R(Db(Rms(x))), ["lufs_mono"] = R(Loudness(x, Rate)) };
            }
        Check(worst < .5, "Headroom", $"worst voice peak {Db(worst):F1} dBFS before the mixer (under −6 dBFS)");
        Results["voice_levels_48k"] = levels;
        Results["voice_worst_peak_dbfs"] = R(Db(worst));

        // Next() allocates nothing and is deterministic.
        {
            float dt = 1f / Rate; var voice = new SaloonVoice(); voice.Init(dt, 1);
            float sum = 0;
            for (int i = 0; i < 1000; i++) sum += voice.Next(dt, 2000, Rev(2000), .5f, 5, 2, 0, 0, out _);
            long start = GC.GetAllocatedBytesForCurrentThread();
            for (int i = 0; i < Rate * 10; i++)
            {
                if (i % 60 == 0) voice.Tune(dt, Rev(2000 + i % 3000), .5f, 5);
                sum += voice.Next(dt, 2000 + i % 3000, Rev(2000 + i % 3000), .5f, 5, 1 + (i / Rate) % 4, 0, .5f, out float road);
                sum += road;
            }
            long bytes = GC.GetAllocatedBytesForCurrentThread() - start;
            Check(bytes == 0 && float.IsFinite(sum), "Allocation", $"{bytes} bytes over 10 s of samples");
            var a = Saloon("pullaway", Rate, 0); var b = Saloon("pullaway", Rate, 0);
            bool same = a.Length == b.Length; for (int i = 0; same && i < a.Length; i++) same = a[i] == b[i];
            Check(same, "Deterministic", "two renders of the pull-away are identical");
            Results["allocated_bytes_10s"] = bytes;
        }

#if HOOKED
        Hooked.Run(Check, Results);
#endif

        Console.WriteLine($"{passed} checks passed");
        if (write != null) File.WriteAllText(write, Json(Results, 0) + "\n");
        if (wav != null) Clips(wav);
    }

    // ---- clips ----------------------------------------------------------

    static void Clips(string dir)
    {
        Directory.CreateDirectory(dir);
        const double target = -23;
        float[] Match(float[] x) { double g = Math.Pow(10, (target - Loudness(x, Rate)) / 20); var y = new float[x.Length]; for (int i = 0; i < x.Length; i++) y[i] = (float)(x[i] * g); return y; }
        var gap = new float[Rate / 2];
        void Save(string name, params float[][] parts)
        {
            var all = new List<float>();
            foreach (var p in parts) { all.AddRange(Match(p)); all.AddRange(gap); }
            WriteWav(Path.Combine(dir, name + ".wav"), all.ToArray());
        }
        foreach (var name in new[] { "idle", "sweep", "pullaway", "liftoff" })
            Save(name, Saloon(name, Rate, 0), Saloon(name, Rate, 1));
        foreach (var name in new[] { "hillstart", "brakereverse" })
        {
            var keys = Scenarios[name];
            Save(name, Saloon(keys, Rate, 0), Crossover(keys, Rate, 0), Saloon(keys, Rate, 1), Crossover(keys, Rate, 1));
        }
    }

    static void WriteWav(string path, float[] x)
    {
        using var w = new BinaryWriter(File.Create(path));
        w.Write(Encoding.ASCII.GetBytes("RIFF")); w.Write(36 + x.Length * 2); w.Write(Encoding.ASCII.GetBytes("WAVEfmt "));
        w.Write(16); w.Write((short)1); w.Write((short)1); w.Write(Rate); w.Write(Rate * 2); w.Write((short)2); w.Write((short)16);
        w.Write(Encoding.ASCII.GetBytes("data")); w.Write(x.Length * 2);
        foreach (var v in x) w.Write((short)Math.Round(Math.Max(-1, Math.Min(1, v)) * 32767));
    }

    static string Json(object o, int depth)
    {
        string pad = new string(' ', depth * 2 + 2), end = new string(' ', depth * 2);
        switch (o)
        {
            case SortedDictionary<string, object> d:
                var parts = new List<string>();
                foreach (var p in d) parts.Add($"{pad}\"{p.Key}\": {Json(p.Value, depth + 1)}");
                return "{\n" + string.Join(",\n", parts) + "\n" + end + "}";
            case SortedDictionary<string, double> d:
                var nums = new List<string>();
                foreach (var p in d) nums.Add($"{pad}\"{p.Key}\": {Json(p.Value, depth + 1)}");
                return "{\n" + string.Join(",\n", nums) + "\n" + end + "}";
            case double[] a: return "[" + string.Join(", ", Array.ConvertAll(a, v => v.ToString("R", Inv))) + "]";
            case double v: return v.ToString("R", Inv);
            case long v: return v.ToString(Inv);
            case int v: return v.ToString(Inv);
            case bool v: return v ? "true" : "false";
            default: return "\"" + o + "\"";
        }
    }
}
