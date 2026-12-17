using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using PragueDrive;

// Offline checks and a WAV renderer for HillCourtsSound. No Unity.
//   dotnet run -c Release --project Check            run every check
//   dotnet run -c Release --project Check -- --wav out.wav [rate]
static class Program
{
    static int failures;

    static void Check(bool ok, string what)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + what);
        if (!ok) failures++;
    }

    const float LX = HillCourtsPlaces.LogStoreX, LZ = HillCourtsPlaces.LogStoreZ;
    const float WX = HillCourtsPlaces.WindowX, WZ = HillCourtsPlaces.WindowZ;

    // Listener facing north (right = +X); the source lies `east` m east and
    // `north` m north of the listener.
    static HillCourtsListener Ear(float sx, float sz, float east, float north, float indoor = 0, float rain = 0)
        => HillCourtsListener.At(sx - east, sz - north, 1, 0, indoor, rain);

    static float[] Run(HillCourtsSound s, HillCourtsListener ear, float seconds, int rate, int block = 512,
                       bool paused = false)
    {
        int frames = (int)(seconds * rate);
        var data = new float[frames * 2];
        for (int at = 0; at < frames; at += block)
        {
            int n = Math.Min(block, frames - at);
            s.MixInto(data.AsSpan(at * 2, n * 2), 2, ear, 1, paused);
        }
        return data;
    }

    static (double l, double r) Energy(float[] d)
    {
        double l = 0, r = 0;
        for (int i = 0; i < d.Length; i += 2) { l += d[i] * d[i]; r += d[i + 1] * d[i + 1]; }
        return (l, r);
    }

    static double Peak(float[] d) { double p = 0; foreach (var v in d) p = Math.Max(p, Math.Abs(v)); return p; }

    static int Main(string[] args)
    {
        if (args.Length >= 2 && args[0] == "--wav")
            return Render(args[1], args.Length > 2 ? int.Parse(args[2]) : 48000);

        const int rate = 48000;
        const float minutes = 4;

        // 1 · Stereo bearing: source on the right is louder right, and flips.
        foreach (var (name, sx, sz) in new[] { ("garden", LX, LZ), ("court", WX, WZ) })
        {
            // Listener 8 m west of the source, facing north: the source is on the right.
            var right = Energy(Run(new HillCourtsSound(rate), Ear(sx, sz, 8, 0), minutes * 60, rate));
            var left = Energy(Run(new HillCourtsSound(rate), Ear(sx, sz, -8, 0), minutes * 60, rate));
            Check(right.r > 3 * right.l && left.l > 3 * left.r,
                $"{name} bearing: source east r/l {right.r / right.l:F1}, source west l/r {left.l / left.r:F1}");
        }

        // 2 · Attenuation with distance, same seed so the same events play.
        foreach (var (name, sx, sz, reach) in new[] { ("garden", LX, LZ, HillCourtsPlaces.GardenReach),
                                                       ("court", WX, WZ, HillCourtsPlaces.CourtReach) })
        {
            var levels = new List<double>();
            string row = "";
            foreach (float d in new[] { 3f, .25f * reach, .5f * reach, .75f * reach, reach - 1 })
            {
                var e = Energy(Run(new HillCourtsSound(rate), Ear(sx, sz, 0, d), minutes * 60, rate));
                double db = 10 * Math.Log10((e.l + e.r) / (2 * minutes * 60 * rate) + 1e-30);
                levels.Add(db);
                row += $" {d:F0} m {db:F1} dB;";
            }
            bool falls = true;
            for (int i = 1; i < levels.Count; i++) falls &= levels[i] < levels[i - 1] - 1;
            Check(falls, $"{name} RMS falls with distance:{row}");
        }

        // 3 · Silence out of range: exactly zero, and nothing scheduled.
        {
            var s = new HillCourtsSound(rate);
            var far = Ear(LX, LZ, 0, HillCourtsPlaces.GardenReach + .01f);
            var d = Run(s, far, 60, rate);
            Check(Peak(d) == 0 && s.Fired(0) == 0 && s.Fired(1) == 0, "garden silent just beyond reach (exact zero)");
            var town = HillCourtsListener.At(0, 0, 1, 0);   // Anděl, Plzeňská start of the route
            d = Run(s, town, 60, rate);
            Check(Peak(d) == 0 && !town.Audible, "silent at the route start (0, 0)");
            var bad = HillCourtsListener.At(float.NaN, LZ, 1, 0);
            d = Run(s, bad, 5, rate);
            Check(Peak(d) == 0 && !bad.Audible, "non-finite listener is silent");
        }

        // 4 · Timing: first event waits, phrase rests and counts in bounds.
        foreach (var (p, name, sx, sz) in new[] { (0, "garden", LX, LZ), (1, "court", WX, WZ) })
        {
            var s = new HillCourtsSound(rate, 77);
            var ear = Ear(sx, sz, 0, 6);
            int frames = 10 * 60 * rate, block = 480;
            var buf = new float[block * 2];
            var onsets = new List<long>();
            long seen = 0;
            for (int at = 0; at < frames; at += block)
            {
                Array.Clear(buf, 0, buf.Length);
                s.MixInto(buf, 2, ear, 1, false);
                if (s.Fired(p) != seen) { seen = s.Fired(p); onsets.Add(s.LastOnset(p)); }
            }
            double first = onsets.Count > 0 ? onsets[0] / (double)rate : -1;
            double longest = 0, shortest = 1e9;
            for (int i = 1; i < onsets.Count; i++)
            {
                double gap = (onsets[i] - onsets[i - 1]) / (double)rate;
                longest = Math.Max(longest, gap);
                shortest = Math.Min(shortest, gap);
            }
            double perMin = onsets.Count / 10.0;
            Check(first >= HillCourtsSound.SettleSeconds && first <= HillCourtsSound.SettleSeconds + 4.1
                  && longest <= (p == 0 ? 28.5 : 24.5) && shortest >= (p == 0 ? .5 : .13)
                  && perMin > 4 && perMin < 40,
                $"{name} timing: first {first:F2} s, gaps {shortest:F2}–{longest:F2} s, {perMin:F1} events/min");
        }

        // 5 · Rain stops garden work but not the kitchen.
        {
            var s = new HillCourtsSound(rate);
            Run(s, Ear(LX, LZ, 0, 6, 0, .6f), 300, rate);
            var c = new HillCourtsSound(rate);
            Run(c, Ear(WX, WZ, 0, 6, 0, .6f), 300, rate);
            Check(s.Fired(0) == 0 && c.Fired(1) > 10, $"rain: garden events {s.Fired(0)}, court events {c.Fired(1)}");
        }

        // 6 · Determinism: identical for a seed, across block sizes, differs between seeds.
        {
            var ear = Ear(WX, WZ, 3, 7);
            var a = Run(new HillCourtsSound(rate, 5), ear, 120, rate, 128);
            var b = Run(new HillCourtsSound(rate, 5), ear, 120, rate, 2048);
            var c = Run(new HillCourtsSound(rate, 6), ear, 120, rate, 128);
            bool same = true, differ = false;
            for (int i = 0; i < a.Length; i++) { same &= a[i] == b[i]; differ |= a[i] != c[i]; }
            Check(same, "same seed, blocks of 128 and 2048: bit-identical");
            Check(differ, "different seed: different output");
        }

        // 7 · Device rates: onset times in seconds agree across rates.
        {
            var times = new List<string>();
            double[] reference = null;
            bool ok = true;
            foreach (int r in new[] { 44100, 48000, 96000 })
            {
                var s = new HillCourtsSound(r, 11);
                var ear = Ear(WX, WZ, 0, 6);
                var onsets = new List<double>();
                long seen = 0;
                var buf = new float[256 * 2];
                for (int at = 0; at < 90 * r; at += 256)
                {
                    s.MixInto(buf, 2, ear, 1, false);
                    if (s.Fired(1) != seen) { seen = s.Fired(1); onsets.Add(s.LastOnset(1) / (double)r); }
                }
                if (reference == null) reference = onsets.ToArray();
                else
                {
                    ok &= onsets.Count == reference.Length;
                    for (int i = 0; i < Math.Min(onsets.Count, reference.Length); i++)
                        ok &= Math.Abs(onsets[i] - reference[i]) < .002;
                }
                times.Add($"{r} Hz {onsets.Count} onsets");
            }
            Check(ok, "onsets within 2 ms at 44.1/48/96 kHz: " + string.Join(", ", times));
        }

        // 8 · Pause freezes the schedule and outputs nothing.
        {
            var ear = Ear(WX, WZ, 0, 6);
            var s = new HillCourtsSound(rate, 3);
            var t = new HillCourtsSound(rate, 3);
            Run(s, ear, 1, rate);
            Run(t, ear, 1, rate);
            long before = t.WaitSamples(1);
            var paused = Run(t, ear, 30, rate, 512, true);
            Check(Peak(paused) == 0 && t.WaitSamples(1) == before && t.Clock == s.Clock,
                "pause: 30 s silent, phrase clock frozen");
            var a = Run(s, ear, 60, rate);
            var b = Run(t, ear, 60, rate);
            bool same = true;
            for (int i = 0; i < a.Length; i++) same &= a[i] == b[i];
            Check(same, "resume continues the same schedule as never paused");
            // A pause in the middle of a ringing voice cuts it.
            var u = new HillCourtsSound(rate, 3);
            while (u.Fired(1) == 0) Run(u, ear, .01f, rate, 480);
            Run(u, ear, .02f, rate, 480, true);
            var tail = Run(u, ear, .02f, rate, 480);
            Check(Peak(tail) < 1e-6, $"pause cuts a sounding clink (peak after {Peak(tail):E1})");
        }

        // 9 · Teleport: a jump cuts voices and settles before the next event.
        {
            var s = new HillCourtsSound(rate, 9);
            var near = Ear(WX, WZ, 0, 5);
            while (s.Fired(1) == 0) Run(s, near, .01f, rate, 480);
            long fired = s.Fired(1);
            var jump = Ear(WX, WZ, 0, -25);   // other side of the window, 30 m away: still in range
            var tail = Run(s, jump, .005f, rate, 240);
            var after = Run(s, jump, HillCourtsSound.SettleSeconds - .1f, rate, 480);
            Check(Peak(tail) < 1e-6 && Peak(after) < 1e-6 && s.Fired(1) == fired,
                "teleport 30 m within range: voice cut, quiet for the settle time");
            // Walking a few metres is not a teleport.
            var w = new HillCourtsSound(rate, 9);
            while (w.Fired(1) == 0) Run(w, near, .01f, rate, 480);
            var step = Run(w, Ear(WX, WZ, 0, 6), .02f, rate, 480);
            Check(Peak(step) > 1e-5, "a 1 m step keeps the sounding voice");
        }

        // 10 · Inside the GT the layer is quieter and duller.
        {
            var o = Energy(Run(new HillCourtsSound(rate), Ear(LX, LZ, 0, 12), 180, rate));
            var i = Energy(Run(new HillCourtsSound(rate), Ear(LX, LZ, 0, 12, 1), 180, rate));
            double drop = 10 * Math.Log10((o.l + o.r) / (i.l + i.r));
            Check(drop > 14, $"cabin attenuation {drop:F1} dB");
        }

        // 11 · Level: peak at 2 m with gain 1 stays quiet.
        {
            double peak = 0;
            foreach (uint seed in new uint[] { 1, 2, 3, 4 })
            {
                peak = Math.Max(peak, Peak(Run(new HillCourtsSound(rate, seed), Ear(LX, LZ, 0, 2), 120, rate)));
                peak = Math.Max(peak, Peak(Run(new HillCourtsSound(rate, seed), Ear(WX, WZ, 0, 2), 120, rate)));
            }
            double db = 20 * Math.Log10(peak);
            Check(db < -18 && db > -45, $"peak at 2 m, gain 1: {db:F1} dBFS");
        }

        // 12 · Zero allocations in the steady callback.
        {
            var s = new HillCourtsSound(rate);
            var ear = Ear(LX, LZ, 0, 6);
            var buf = new float[1024 * 2];
            for (int i = 0; i < 200; i++) s.MixInto(buf, 2, ear, 1, false);
            var watch = new Stopwatch();
            long before = GC.GetAllocatedBytesForCurrentThread();
            watch.Start();
            int blocks = 60 * rate / 1024;
            for (int i = 0; i < blocks; i++)
            {
                s.MixInto(buf, 2, i % 2 == 0 ? ear : Ear(WX, WZ, 0, 6), 1, i % 97 == 0);
            }
            watch.Stop();
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            double cpu = watch.Elapsed.TotalSeconds / 60 * 100;
            Check(bytes == 0, $"allocations over {blocks} callbacks: {bytes} bytes");
            Console.WriteLine($"INFO CPU {cpu:F3} % of one core for 60 s of audio at {rate} Hz (this machine)");
        }

        // 13 · Mono and surround buffers: only the first two channels are touched.
        {
            var s = new HillCourtsSound(rate, 2);
            var ear = Ear(WX, WZ, 0, 4);
            var buf = new float[512 * 6];
            bool ok = true;
            for (int b = 0; b < 2000; b++)
            {
                Array.Clear(buf, 0, buf.Length);
                s.MixInto(buf, 6, ear, 1, false);
                for (int i = 0; i < buf.Length; i += 6)
                    for (int c = 2; c < 6; c++) ok &= buf[i + c] == 0;
            }
            var m = new HillCourtsSound(rate, 2);
            var mono = new float[512];
            for (int b = 0; b < 2000; b++) m.MixInto(mono, 1, ear, 1, false);
            Check(ok && s.Fired(1) > 0 && m.Clock == 2000 * 512, "5.1 leaves channels 3–6 untouched; mono advances one frame per sample");
        }

        Console.WriteLine(failures == 0 ? "ALL PASS" : $"{failures} FAILED");
        return failures == 0 ? 0 : 1;
    }

    // A 70 s walk: start 60 m north of the window, walk south past the
    // court at 1.4 m/s, then a teleport to the hill and a walk from the
    // W3 gate towards the log store. Plain 16-bit stereo PCM.
    static int Render(string path, int rate)
    {
        var s = new HillCourtsSound(rate);
        int block = 512;
        var all = new List<short>();
        var buf = new float[block * 2];
        double t = 0, dt = block / (double)rate;
        while (t < 70)
        {
            float x, z;
            if (t < 35) { x = WX + 3; z = WZ + 40 - 1.4f * (float)t; }
            else
            {
                double u = (t - 35) / 35;
                x = (float)(7.945 + u * (LX - 4 - 7.945));
                z = (float)(-2076.768 + u * (LZ + 4 + 2076.768));
            }
            var ear = HillCourtsListener.At(x, z, 1, 0);
            Array.Clear(buf, 0, buf.Length);
            s.MixInto(buf, 2, ear, 4, false);   // +12 dB so the layer is easy to audition
            foreach (var v in buf) all.Add((short)Math.Clamp(v * 32767, -32768, 32767));
            t += dt;
        }
        using var w = new BinaryWriter(File.Create(path));
        int bytes = all.Count * 2;
        w.Write("RIFF".ToCharArray()); w.Write(36 + bytes); w.Write("WAVE".ToCharArray());
        w.Write("fmt ".ToCharArray()); w.Write(16); w.Write((short)1); w.Write((short)2);
        w.Write(rate); w.Write(rate * 4); w.Write((short)4); w.Write((short)16);
        w.Write("data".ToCharArray()); w.Write(bytes);
        foreach (var v in all) w.Write(v);
        Console.WriteLine($"wrote {path}: {all.Count / 2 / (double)rate:F1} s, {rate} Hz, garden events {s.Fired(0)}, court events {s.Fired(1)}");
        return 0;
    }
}
