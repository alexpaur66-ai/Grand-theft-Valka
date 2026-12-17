using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using PragueDrive;

// Replays a saloon on Dobříšská south through the game's DriveSynth.
// Use BeforePanSources to rerun the original prototype against linear panning.
static class Program
{
#if PASSBY_BEFORE
    static readonly bool BeforePan = true;
#else
    static readonly bool BeforePan = false;
#endif
    const string LaneName = "@Dobříšská south";
    const float Meet = 240;    // metres along the lane where the pass happens
    const float Side = 3;      // listener offset from the lane centre line
    const int Block = 1024;    // Unity's default DSP buffer

    static int failures;

    static void Check(bool ok, string what)
    {
        Console.WriteLine((ok ? "ok    " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    struct Lane
    {
        public List<float> X, Z, S;
        public float Speed;

        public void At(float s, float offset, out float x, out float z, out float yaw)
        {
            int i = 1;
            while (i < S.Count - 1 && S[i] < s) i++;
            float u = Math.Clamp((s - S[i - 1]) / (S[i] - S[i - 1]), 0, 1);
            float dx = X[i] - X[i - 1], dz = Z[i] - Z[i - 1], len = MathF.Sqrt(dx * dx + dz * dz);
            float rx = dz / len, rz = -dx / len; // right of travel, clockwise yaw from +Z
            x = X[i - 1] + u * dx + offset * rx;
            z = Z[i - 1] + u * dz + offset * rz;
            yaw = MathF.Atan2(dx, dz) * 180 / MathF.PI;
        }
    }

    static Lane ReadLane(string path)
    {
        var lane = new Lane { X = new(), Z = new(), S = new() };
        bool inside = false;
        foreach (var row in File.ReadLines(path))
        {
            if (row.StartsWith('@')) { inside = row.StartsWith(LaneName + ","); continue; }
            if (!inside) continue;
            var p = row.Split(',');
            float x = float.Parse(p[0], CultureInfo.InvariantCulture), z = float.Parse(p[1], CultureInfo.InvariantCulture);
            lane.Speed = float.Parse(p[2], CultureInfo.InvariantCulture);
            float s = lane.S.Count == 0 ? 0 : lane.S[^1] + MathF.Sqrt(MathF.Pow(x - lane.X[^1], 2) + MathF.Pow(z - lane.Z[^1], 2));
            lane.X.Add(x); lane.Z.Add(z); lane.S.Add(s);
        }
        if (lane.S.Count < 2) throw new InvalidDataException("Lane not found: " + LaneName);
        return lane;
    }

    // Per audio block: the traffic stem, the PassingCar target and geometry.
    sealed class Pass
    {
        public float[] Mix, Reference, Stem;
        public float[] Pan, Distance, FiringHz, Along;
        public int Rate, Blocks;
    }

    // oncoming: the listener drives the other way in the opposite lane.
    static Pass Render(Lane lane, int rate, bool oncoming, float listenerSpeed, bool centred = false)
    {
        float duration = 2 * 70 / lane.Speed;
        int blocks = (int)(duration * rate / Block);
        var pass = new Pass {
            Rate = rate, Blocks = blocks,
            Mix = new float[blocks * Block * 2], Reference = new float[blocks * Block * 2],
            Pan = new float[blocks], Distance = new float[blocks], FiringHz = new float[blocks], Along = new float[blocks]
        };
        var withCar = new DriveSynth(rate, false);
        var without = new DriveSynth(rate, false);
        var chunk = new float[Block * 2];
        var frame = new DriveFrame { Rpm = 900, Gear = 1, Volume = 1 };
        for (int b = 0; b < blocks; b++)
        {
            float t = (float)b * Block / rate - duration / 2; // 0 at the meeting point
            lane.At(Meet + lane.Speed * t, 0, out float cx, out float cz, out float cyaw);
            float ls = oncoming ? Meet - listenerSpeed * t : Meet;
            lane.At(ls, oncoming ? -Side : Side, out float lx, out float lz, out float lyaw);
            if (oncoming) lyaw += 180;
            float a = lyaw * MathF.PI / 180;
            var listener = new TrafficListener(lx, lz, centred ? 0 : MathF.Cos(a), centred ? 0 : -MathF.Sin(a),
                                               lyaw, oncoming ? listenerSpeed : 0);
            var car = listener.Hear(new DriveObstacle(cx, cz, .9f, 2.15f, cyaw), 1, lane.Speed, false);
            pass.Pan[b] = car.Pan;
            pass.FiringHz[b] = car.FiringHz;
            pass.Distance[b] = MathF.Sqrt((cx - lx) * (cx - lx) + (cz - lz) * (cz - lz));
            // Positive once the car is ahead of the listener along its own view.
            pass.Along[b] = (cx - lx) * MathF.Sin(a) + (cz - lz) * MathF.Cos(a);
            frame.Car0 = car;
            withCar.Render(chunk, 2, frame);
            Array.Copy(chunk, 0, pass.Mix, b * chunk.Length, chunk.Length);
            frame.Car0 = default;
            without.Render(chunk, 2, frame);
            Array.Copy(chunk, 0, pass.Reference, b * chunk.Length, chunk.Length);
        }
        pass.Stem = new float[pass.Mix.Length];
        for (int i = 0; i < pass.Stem.Length; i++) pass.Stem[i] = pass.Mix[i] - pass.Reference[i];
        return pass;
    }

    static float[] Shape(Pass pass, bool air, out double nsPerSample, out long allocated)
    {
        var data = (float[])pass.Stem.Clone();
        var shaper = new PassByShaper(pass.Rate, air);
        shaper.Process(data, 0, 1, 0, 0); // JIT warm-up on a sample that is redone below
        shaper.Reset();
        Array.Copy(pass.Stem, data, 2);
        long before = GC.GetAllocatedBytesForCurrentThread();
        long start = Stopwatch.GetTimestamp();
        for (int b = 0; b < pass.Blocks; b++)
            shaper.Process(data, b * Block * 2, Block, pass.Pan[b], pass.Distance[b]);
        long stop = Stopwatch.GetTimestamp();
        allocated = GC.GetAllocatedBytesForCurrentThread() - before;
        nsPerSample = (stop - start) * 1e9 / Stopwatch.Frequency / (pass.Blocks * Block);
        return data;
    }

    // Total stereo power over the power of the mid signal, in dB: the pan-law
    // excess. Equal-power panning of a mono voice gives 0 dB at every bearing
    // when the mid is measured as (l + r) / 2 with the current linear law.
    static double PanExcess(float[] stem, float[] reference, int block)
    {
        double total = 0, mid = 0;
        for (int i = block * Block * 2, e = i + Block * 2; i < e; i += 2)
        {
            total += stem[i] * stem[i] + stem[i + 1] * stem[i + 1];
            double m = .5 * (reference[i] + reference[i + 1]);
            mid += 2 * m * m;
        }
        return 10 * Math.Log10(total / mid);
    }

    static double Balance(float[] data, int block)
    {
        double l = 0, r = 0;
        for (int i = block * Block * 2, e = i + Block * 2; i < e; i += 2)
        {
            l += data[i] * data[i];
            r += data[i + 1] * data[i + 1];
        }
        return 10 * Math.Log10(r / l);
    }

    static double Energy(float[] data, int block)
    {
        double e = 0;
        for (int i = block * Block * 2, end = i + Block * 2; i < end; i++) e += data[i] * data[i];
        return e;
    }

    // Share of energy above about 4 kHz (one-pole high-pass), in dB.
    static double HighShare(float[] data, int block, int rate)
    {
        float k = 1 - MathF.Exp(-2 * MathF.PI * 4000 / rate), lp = 0;
        double hi = 0, all = 0;
        for (int i = block * Block * 2, e = i + Block * 2; i < e; i += 2)
        {
            float m = .5f * (data[i] + data[i + 1]);
            lp += k * (m - lp);
            hi += (m - lp) * (m - lp);
            all += m * m;
        }
        return 10 * Math.Log10(hi / all);
    }

    static float Peak(float[] data)
    {
        float p = 0;
        foreach (var v in data) p = Math.Max(p, Math.Abs(v));
        return p;
    }

    static void Wav(string path, float[] stereo, int rate)
    {
        using var w = new BinaryWriter(File.Create(path));
        int bytes = stereo.Length * 2;
        w.Write(System.Text.Encoding.ASCII.GetBytes("RIFF")); w.Write(36 + bytes); w.Write(System.Text.Encoding.ASCII.GetBytes("WAVE"));
        w.Write(System.Text.Encoding.ASCII.GetBytes("fmt ")); w.Write(16); w.Write((short)1); w.Write((short)2);
        w.Write(rate); w.Write(rate * 4); w.Write((short)4); w.Write((short)16);
        w.Write(System.Text.Encoding.ASCII.GetBytes("data")); w.Write(bytes);
        foreach (var v in stereo) w.Write((short)Math.Round(Math.Clamp(v, -1, 1) * 32767));
    }

    static int Current(Lane lane, string wavDir)
    {
        foreach (int rate in new[] { 44100, 48000, 96000 })
        foreach (bool oncoming in new[] { false, true })
        {
            var pass = Render(lane, rate, oncoming, 11);
            var centred = Render(lane, rate, oncoming, 11, centred: true);
            int closest = 0;
            double loudest = 0;
            for (int b = 0; b < pass.Blocks; ++b)
            {
                if (pass.Distance[b] < pass.Distance[closest]) closest = b;
                loudest = Math.Max(loudest, Energy(centred.Stem, b));
            }
            double drift = 0;
            for (int b = 0; b < pass.Blocks; ++b)
                if (pass.Distance[b] <= 30 && Energy(centred.Stem, b) >= .01 * loudest)
                    drift = Math.Max(drift, Math.Abs(10 * Math.Log10(Energy(pass.Stem, b) / Energy(centred.Stem, b))));
            double balance = Balance(pass.Stem, closest);
            string label = $"{rate} Hz {(oncoming ? "oncoming" : "parked")}";
            // The mix includes delayed reflections, whose phase can reinforce
            // the direct sound differently in each ear.
            Check(drift < .5, $"{label} stereo power within {drift:F3} dB of the centred mix");
            Check(balance < -6 && Peak(pass.Mix) < .56f, $"{label} passes on the left ({balance:F1} dB) below the limiter knee");
            if (rate == 48000 && !oncoming && wavDir != null)
            {
                Directory.CreateDirectory(wavDir);
                Wav(Path.Combine(wavDir, "pass-equal-power.wav"), pass.Mix, rate);
            }
        }
        return failures == 0 ? 0 : 1;
    }

    static int Main(string[] args)
    {
        string wavDir = args.Length == 2 && args[0] == "--wav" ? args[1] : null;
        var lane = ReadLane(Path.Combine(AppContext.BaseDirectory, "Lanes.csv"));
        Console.WriteLine($"Lane {LaneName.TrimStart('@')}: {lane.S[^1]:0} m, {lane.Speed} m/s, pass at {Meet} m, listener {Side} m off the centre line");
        if (!BeforePan) return Current(lane, wavDir);

        // ISO 9613-2 table 2 lists 3.7 dB/km at 1 kHz, 32.8 dB/km at 4 kHz
        // and 117 dB/km at 8 kHz for 10 °C, 70 % relative humidity.
        double a1 = AirAbsorption.DecibelsPerMetre(1000, 10, 70) * 1000;
        double a4 = AirAbsorption.DecibelsPerMetre(4000, 10, 70) * 1000;
        double a8 = AirAbsorption.DecibelsPerMetre(8000, 10, 70) * 1000;
        Console.WriteLine($"Air 10 °C 70 %: {a1:0.00} / {a4:0.0} / {a8:0.0} dB/km at 1 / 4 / 8 kHz");
        Check(Math.Abs(a1 - 3.7) < .2 && Math.Abs(a4 - 32.8) < 1 && Math.Abs(a8 - 117) < 3, "ISO 9613-1 rates match the published table");
        Console.WriteLine($"Air 20 °C 50 % at 4 kHz: {AirAbsorption.DecibelsPerMetre(4000):0.0000} dB/m, {20 * Math.Log10(PassByShaper.AirGain(64)):0.00} dB over 64 m");

        var results = new Dictionary<int, (double before, double after)>();
        foreach (int rate in new[] { 44100, 48000, 96000 })
        {
            foreach (bool oncoming in new[] { false, true })
            {
                string name = oncoming ? "oncoming at 11 m/s" : "parked";
                var pass = Render(lane, rate, oncoming, 11);
                var shaped = Shape(pass, false, out double ns, out long alloc);
                var aired = Shape(pass, true, out double nsAir, out long allocAir);

                int closest = 0;
                double loudest = 0;
                for (int b = 0; b < pass.Blocks; b++)
                {
                    if (pass.Distance[b] < pass.Distance[closest]) closest = b;
                    loudest = Math.Max(loudest, Energy(pass.Stem, b));
                }
                // Blocks within 30 m where the direct voice dominates the
                // street reflections. Predicted excess: 10 log10(1 + p^2).
                double maxBefore = 0, worstModel = 0, worstAfter = 0;
                int used = 0;
                for (int b = 0; b < pass.Blocks; b++)
                {
                    if (pass.Distance[b] > 30 || Energy(pass.Stem, b) < .01 * loudest) continue;
                    double before = PanExcess(pass.Stem, pass.Stem, b);
                    double after = PanExcess(shaped, pass.Stem, b);
                    double model = 10 * Math.Log10(1 + pass.Pan[b] * pass.Pan[b]);
                    maxBefore = Math.Max(maxBefore, before);
                    worstModel = Math.Max(worstModel, Math.Abs(before - model));
                    worstAfter = Math.Max(worstAfter, Math.Abs(after));
                    used++;
                }
                double balanceAhead = 0, balanceShaped = 0, balanceBehind;
                for (int b = Math.Max(0, closest - 2); b <= Math.Min(pass.Blocks - 1, closest + 2); b++)
                {
                    balanceAhead += Balance(pass.Stem, b) / 5;
                    balanceShaped += Balance(shaped, b) / 5;
                }
                balanceBehind = Balance(pass.Stem, Math.Max(0, closest - (int)(1.5 * rate / Block)));

                // Engine pitch 20 m before and after the closest point.
                int Find(float metres, int sign)
                {
                    int best = closest;
                    for (int b = 0; b < pass.Blocks; b++)
                        if (Math.Sign(b - closest) == sign && Math.Abs(pass.Distance[b] - metres) < Math.Abs(pass.Distance[best] - metres)) best = b;
                    return best;
                }
                int early = Find(20, -1), late = Find(20, 1);
                double ratio = pass.FiringHz[early] / pass.FiringHz[late];

                // Upper band share at 10, 30 and 60 m on the approach.
                var hf = new List<string>();
                foreach (float m in new[] { 10f, 30f, 60f })
                {
                    int b = Find(m, -1);
                    hf.Add($"{m:0} m {HighShare(pass.Stem, b, rate):0.0}/{HighShare(aired, b, rate):0.0} dB");
                }

                float peakMix = Peak(pass.Mix);
                var full = (float[])pass.Reference.Clone();
                for (int i = 0; i < full.Length; i++) full[i] += shaped[i];
                float peakNew = Peak(full);

                Console.WriteLine($"{rate} Hz {name}: closest {pass.Distance[closest]:0.00} m, pan-law excess over {used} blocks max {maxBefore:0.00} dB (model error {worstModel:0.00}) -> within {worstAfter:0.00} dB; " +
                    $"balance at closest {balanceAhead:0.0} dB -> {balanceShaped:0.0} dB; 1.5 s earlier {balanceBehind:0.0} dB; " +
                    $"engine 20 m before/after {pass.FiringHz[early]:0.0}/{pass.FiringHz[late]:0.0} Hz (x{ratio:0.000}); " +
                    $"peak mix {peakMix:0.000}, new {peakNew:0.000}; shaper {ns:0.0} ns/sample, with air {nsAir:0.0}; alloc {alloc}/{allocAir} B; " +
                    $"share above 4 kHz before/with air: {string.Join(", ", hf)}");

                Check(maxBefore > .8 && worstModel < .3, $"{rate} {name}: current mix shows the linear pan bump 10 log10(1 + p^2) within 0.3 dB");
                // The stem also holds the street reflections, which the synth
                // adds in the middle and this re-pan scales with the voice, so
                // the measurement floor is the model error above, not zero.
                Check(worstAfter < .3 && maxBefore - worstAfter > 1, $"{rate} {name}: equal-power mix within the 0.3 dB measurement floor, bump reduced by over 1 dB");
                Check(balanceAhead < -6 && Math.Abs(balanceShaped - balanceAhead) < .05, $"{rate} {name}: pass is on the left and the bearing is unchanged");
                Check(peakMix < .56f && peakNew <= peakMix + 1e-6f, $"{rate} {name}: below the limiter knee, no new peak");
                Check(alloc == 0 && allocAir == 0, $"{rate} {name}: no allocation while processing");
                if (!oncoming) Check(ratio > 1.05 && ratio < 1.09, $"{rate} {name}: Doppler pitch drop across the pass");
                else Check(ratio > 1.10, $"{rate} {name}: relative speed raises the Doppler drop");
                if (rate == 48000 && !oncoming && wavDir != null)
                {
                    Directory.CreateDirectory(wavDir);
                    Wav(Path.Combine(wavDir, "pass-linear.wav"), pass.Mix, rate);
                    Wav(Path.Combine(wavDir, "pass-proposal.wav"), full, rate);
                    for (int i = 0; i < full.Length; i++) full[i] = pass.Reference[i] + aired[i];
                    Wav(Path.Combine(wavDir, "pass-proposal-air.wav"), full, rate);
                    Console.WriteLine("WAVs written to " + wavDir);
                }
                results[rate * (oncoming ? -1 : 1)] = (maxBefore, worstAfter);
            }
        }
        Check(Math.Abs(results[44100].before - results[96000].before) < .15 && Math.Abs(results[48000].before - results[96000].before) < .15, "Same bump at every device rate");
        Console.WriteLine(failures == 0 ? "All checks passed" : $"{failures} check(s) failed");
        return failures == 0 ? 0 : 1;
    }
}
