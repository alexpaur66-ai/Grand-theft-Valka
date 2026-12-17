using System;
using System.IO;
using PragueDrive;

// Offline checks for CityClockSound. Run from the repository root:
//   dotnet run -c Release --project unity/Checks/CityClock
// Preview (stereo 48 kHz WAV, four strikes at different places):
//   dotnet run -c Release --project unity/Checks/CityClock -- --wav city-clock.wav
static class Program
{
    static int failures;

    static void Check(bool ok, string message)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + message);
        if (!ok) failures++;
    }

    static float Db(double v) => (float)(20 * Math.Log10(Math.Max(v, 1e-12)));

    // Listener on the ground facing north (+Z), right vector +X.
    static CityClockListener Ears(float dx, float dz, float indoor = 0, float height = 30) =>
        CityClockListener.At(dx, height, dz, 0, 1.6f, 0, 1, 0, indoor);

    // Render `seconds` after one strike at t = 0, in blocks of `block` frames.
    static float[] Render(CityClockSound s, CityClockListener ears, float seconds, int rate = 48000,
        int block = 512, int channels = 2, float gain = 1, bool strike = true)
    {
        int total = (int)(seconds * rate);
        var output = new float[total * channels];
        var buffer = new float[block * channels];
        if (strike) s.Strike();
        for (int start = 0; start < total; start += block)
        {
            int n = Math.Min(block, total - start);
            var use = n == block ? buffer : new float[n * channels];
            Array.Clear(use, 0, use.Length);
            s.Mix(use, channels, in ears, gain);
            Array.Copy(use, 0, output, start * channels, n * channels);
        }
        return output;
    }

    static double Peak(float[] x)
    {
        double p = 0;
        foreach (var v in x) p = Math.Max(p, Math.Abs(v));
        return p;
    }

    static double Rms(float[] x, int channels, int channel, int from, int to)
    {
        double s = 0;
        int n = 0;
        for (int i = from; i < to; i++, n++) { double v = x[i * channels + channel]; s += v * v; }
        return n > 0 ? Math.Sqrt(s / n) : 0;
    }

    // Mean zero-crossing rate in Hz of left over a window: a cheap brightness measure.
    static double Crossings(float[] x, int channels, int rate, int from, int to)
    {
        int c = 0;
        for (int i = from + 1; i < to; i++)
            if ((x[(i - 1) * channels] < 0) != (x[i * channels] < 0)) c++;
        return c * (double)rate / (2 * (to - from));
    }

    static int Main(string[] args)
    {
        if (args.Length == 2 && args[0] == "--wav") return Preview(args[1]);

        const int R = 48000;
        var near = Ears(0, 40);

        // Partials stay clear of the tram bell and the tram door signal.
        float[] avoid = { 573, 888, 892.2f, 1180, 1523, 2279 };
        float closest = float.MaxValue;
        foreach (var ratio in CityClockSound.Ratios)
            foreach (var hz in avoid)
                closest = Math.Min(closest, Math.Abs(CityClockSound.Note * ratio - hz));
        Check(closest >= 40, $"partials are at least 40 Hz from tram bell and door signal tones (closest {closest:F1} Hz)");

        // Impulse: the first sample after a strike is audible within 1 ms.
        var one = Render(new CityClockSound(R), near, 1);
        int first = -1;
        for (int i = 0; i < one.Length / 2; i++) if (Math.Abs(one[2 * i]) > 1e-4) { first = i; break; }
        Check(first >= 0 && first < R / 1000, $"strike starts within 1 ms of the block (sample {first})");

        // Peak and decay across output rates.
        double refPeak = 0;
        foreach (int rate in new[] { 22050, 44100, 48000, 96000 })
        {
            var s = new CityClockSound(rate);
            var close = CityClockListener.At(0, 1.6f, 0, 0, 1.6f, 0, 1, 0);
            var x = Render(s, close, 20, rate, 512);
            double peak = Peak(x);
            if (rate == 48000) refPeak = peak;
            double e1 = Rms(x, 2, 0, rate, 2 * rate), e10 = Rms(x, 2, 0, 10 * rate, 11 * rate),
                   e19 = Rms(x, 2, 0, 19 * rate, 20 * rate);
            Check(peak < .3 && peak > .12, $"{rate} Hz: peak at the bell {Db(peak):F1} dBFS (target about -12)");
            Check(Db(e10) - Db(e1) > -24 && Db(e10) - Db(e1) < -8,
                  $"{rate} Hz: long tail, 10 s is {Db(e10) - Db(e1):F1} dB below the first second");
            Check(e19 < e10 && e19 > 0, $"{rate} Hz: still decaying at 19 s ({Db(e19):F1} dBFS)");
            Check(s.Sounding, $"{rate} Hz: Sounding is still true at 20 s");
        }
        {
            var a = Render(new CityClockSound(22050), CityClockListener.At(0, 1.6f, 0, 0, 1.6f, 0, 1, 0), 2, 22050);
            var b = Render(new CityClockSound(96000), CityClockListener.At(0, 1.6f, 0, 0, 1.6f, 0, 1, 0), 2, 96000);
            double da = Db(Rms(a, 2, 0, 0, 2 * 22050)), dbb = Db(Rms(b, 2, 0, 0, 2 * 96000));
            Check(Math.Abs(da - dbb) < 1.5, $"loudness matches across 22.05 and 96 kHz ({da:F2} vs {dbb:F2} dB)");
        }

        // Block lengths: identical output for 1, 37, 256, 1024 and 4096 frame blocks.
        var whole = Render(new CityClockSound(R), near, 3, R, 4096);
        foreach (int block in new[] { 1, 37, 256, 1024 })
        {
            var y = Render(new CityClockSound(R), near, 3, R, block);
            double diff = 0;
            for (int i = 0; i < y.Length; i++) diff = Math.Max(diff, Math.Abs(y[i] - whole[i]));
            Check(diff < 1e-6, $"block of {block} frames matches 4096 (max diff {diff:E1})");
        }

        // Distance: quieter and darker further away.
        double lastLevel = double.MaxValue, lastBright = double.MaxValue;
        foreach (float d in new[] { 40f, 300f, 1348f })
        {
            var x = Render(new CityClockSound(R), Ears(0, d), 2);
            double rms = Rms(x, 2, 0, 0, 2 * R), bright = Crossings(x, 2, R, 0, R / 5);
            Check(rms < lastLevel, $"{d} m: {Db(rms):F1} dB RMS, quieter than nearer");
            Check(bright < lastBright, $"{d} m: brightness {bright:F0} Hz, darker than nearer");
            lastLevel = rms;
            lastBright = bright;
        }
        var anchor = CityClockListener.At(CityClockListener.VysehradX, CityClockListener.VysehradY,
            CityClockListener.VysehradZ, -74.023f, 1.6f, -5.895f, 1, 0);
        Check(anchor.Distance > 1300 && anchor.Distance < 1400 && anchor.Delay > 3.8f,
              $"Vyšehrad candidate from the Anděl stop: {anchor.Distance:F0} m, {anchor.Delay:F2} s travel, level {Db(anchor.Level):F1} dB");

        // Indoor attenuation.
        {
            var o = Render(new CityClockSound(R), Ears(0, 120), 2);
            var i = Render(new CityClockSound(R), Ears(0, 120, 1), 2);
            double lo = Rms(o, 2, 0, 0, 2 * R), li = Rms(i, 2, 0, 0, 2 * R);
            double bo = Crossings(o, 2, R, 0, R / 5), bi = Crossings(i, 2, R, 0, R / 5);
            Check(Db(li) - Db(lo) < -10, $"indoors is {Db(li) - Db(lo):F1} dB quieter");
            Check(bi < bo, $"indoors is darker ({bi:F0} vs {bo:F0} Hz)");
        }

        // Stereo: a bell to the right is louder right; width separates channels.
        {
            var x = Render(new CityClockSound(R), Ears(60, 20), 2);
            double l = Rms(x, 2, 0, 0, 2 * R), r = Rms(x, 2, 1, 0, 2 * R);
            Check(Db(r) - Db(l) > 6, $"bell to the right: right is {Db(r) - Db(l):F1} dB louder");
            var c = Render(new CityClockSound(R), Ears(0, 20), 2);
            double diff = 0, sum = 0;
            for (int i = 0; i < 2 * R; i++) { diff += Math.Abs(c[2 * i] - c[2 * i + 1]); sum += Math.Abs(c[2 * i]); }
            Check(diff / sum > .05, $"near bell straight ahead is wide (L-R {diff / sum:P0} of L)");
            var inside = Render(new CityClockSound(R), Ears(0, 20, 1), 2);
            diff = sum = 0;
            for (int i = 0; i < 2 * R; i++) { diff += Math.Abs(inside[2 * i] - inside[2 * i + 1]); sum += Math.Abs(inside[2 * i]); }
            Check(diff / sum < 1e-6, $"indoors straight ahead is a point source (L-R {diff / sum:E1})");
        }

        // Gentle beating: 50 ms RMS wobbles around its 1 s average between 3 and 9 s.
        {
            var x = Render(new CityClockSound(R), near, 9);
            int w = R / 20;
            double deviation = 0;
            for (int start = 3 * R; start + R <= 9 * R; start += w)
            {
                double local = Rms(x, 2, 0, start, start + w);
                double avg = Rms(x, 2, 0, Math.Max(0, start - R / 2), start + R / 2);
                deviation = Math.Max(deviation, Math.Abs(local / avg - 1));
            }
            Check(deviation > .05 && deviation < .9, $"beating: 50 ms level moves {deviation:P0} around the 1 s mean");
        }

        // Pause: fades within 10 ms, holds, resumes; strikes while paused are dropped.
        {
            var s = new CityClockSound(R);
            var buf = new float[2 * 480];
            s.Strike();
            for (int b = 0; b < 50; b++) { Array.Clear(buf, 0, buf.Length); s.Mix(buf, 2, in near, 1); }
            double before = Rms(buf, 2, 0, 0, 480);
            Array.Clear(buf, 0, buf.Length);
            s.Mix(buf, 2, in near, 1, true);
            double tail = Rms(buf, 2, 0, 240, 480);
            s.Strike();
            double held = 0;
            for (int b = 0; b < 200; b++) { Array.Clear(buf, 0, buf.Length); s.Mix(buf, 2, in near, 1, true); held = Math.Max(held, Peak(buf)); }
            Check(tail < before * .01, $"pause: silent after 5 ms ({Db(tail) - Db(before):F1} dB)");
            Check(held == 0, "pause: no output while held");
            for (int b = 0; b < 30; b++) { Array.Clear(buf, 0, buf.Length); s.Mix(buf, 2, in near, 1); }
            // An unpaused twin rendered for the same ring time: held blocks do not advance it.
            var twin = new CityClockSound(R);
            var tb = new float[buf.Length];
            twin.Strike();
            for (int b = 0; b < 80; b++) { Array.Clear(tb, 0, tb.Length); twin.Mix(tb, 2, in near, 1); }
            double after = Rms(buf, 2, 0, 0, 480), expected = Rms(tb, 2, 0, 0, 480);
            Check(Math.Abs(Db(after) - Db(expected)) < .2,
                  $"resume continues the held ring ({Db(after) - Db(expected):F2} dB against an unpaused twin); the paused strike was dropped");
        }

        // Reset and mute.
        {
            var s = new CityClockSound(R);
            var buf = new float[2 * 512];
            s.Strike();
            s.Mix(buf, 2, in near, 1);
            s.Reset();
            Array.Clear(buf, 0, buf.Length);
            s.Mix(buf, 2, in near, 1);
            Check(Peak(buf) == 0 && !s.Sounding, "reset silences immediately");
            s.Strike();
            s.Reset();
            s.Mix(buf, 2, in near, 1);
            Check(Peak(buf) == 0 && !s.Sounding, "reset drops a queued strike");
            s.Reset();
            s.Strike();
            s.Mix(buf, 2, in near, 1);
            Check(Peak(buf) > 0 && s.Sounding, "a strike after reset survives the next block");
            s.Reset();
            Array.Clear(buf, 0, buf.Length);
            s.Strike();
            s.Mix(buf, 2, in near, 0);
            Array.Clear(buf, 0, buf.Length);
            s.Mix(buf, 2, in near, 1);
            Check(Peak(buf) == 0, "a strike while muted is not replayed after unmute");
            var bad = CityClockListener.At(float.NaN, 0, 0, 0, 0, 0, 1, 0);
            s.Strike();
            Array.Clear(buf, 0, buf.Length);
            s.Mix(buf, 2, in bad, 1);
            bool finite = true;
            foreach (var v in buf) finite &= !float.IsNaN(v) && !float.IsInfinity(v);
            Check(finite && Peak(buf) == 0, "non-finite positions give silence, not NaN");
        }

        // Mono and extra channels.
        {
            var st = Render(new CityClockSound(R), Ears(30, 20), .5f);
            var mono = Render(new CityClockSound(R), Ears(30, 20), .5f, R, 512, 1);
            double diff = 0;
            for (int i = 0; i < mono.Length; i++) diff = Math.Max(diff, Math.Abs(mono[i] - .5f * (st[2 * i] + st[2 * i + 1])));
            Check(diff < 1e-6, $"mono is (L + R) / 2 (max diff {diff:E1})");
            var quad = new float[4 * 512];
            for (int i = 0; i < quad.Length; i++) quad[i] = i % 4 >= 2 ? .25f : 0;
            var s = new CityClockSound(R);
            s.Strike();
            s.Mix(quad, 4, in near, 1);
            bool untouched = true;
            for (int i = 0; i < quad.Length; i++) if (i % 4 >= 2) untouched &= quad[i] == .25f;
            Check(untouched && Peak(quad) > .25f - 1e-6, "channels 3 and 4 are untouched");
        }

        // No allocations while rendering.
        {
            var s = new CityClockSound(R);
            var buf = new float[2 * 256];
            s.Mix(buf, 2, in near, 1);
            long start = GC.GetAllocatedBytesForCurrentThread();
            for (int b = 0; b < 2000; b++)
            {
                if (b % 400 == 0) s.Strike();
                s.Mix(buf, 2, in near, 1, b % 700 > 650);
            }
            long used = GC.GetAllocatedBytesForCurrentThread() - start;
            Check(used == 0, $"no allocations over 2,000 blocks ({used} bytes)");
        }

        Console.WriteLine(failures == 0 ? "CityClock: all checks passed" : $"CityClock: {failures} failed");
        return failures == 0 ? 0 : 1;
    }

    // Four strikes, 6 s apart: beside the bell, 300 m to the right, the
    // Vyšehrad candidate heard from the Anděl stop (gain ×4 to be audible),
    // and 120 m away indoors.
    static int Preview(string path)
    {
        const int R = 48000;
        var places = new (CityClockListener ears, float gain)[]
        {
            (Ears(0, 30), 1),
            (Ears(300, 0), 1),
            (CityClockListener.At(CityClockListener.VysehradX, CityClockListener.VysehradY,
                CityClockListener.VysehradZ, -74.023f, 1.6f, -5.895f, 1, 0), 4),
            (Ears(0, 120, 1), 1),
        };
        var all = new float[2 * R * 6 * places.Length];
        int at = 0;
        foreach (var (ears, gain) in places)
        {
            var x = Render(new CityClockSound(R), ears, 6, R, 512, 2, gain);
            Array.Copy(x, 0, all, at, x.Length);
            at += x.Length;
        }
        using var w = new BinaryWriter(File.Create(path));
        int bytes = all.Length * 2;
        w.Write("RIFF".ToCharArray()); w.Write(36 + bytes); w.Write("WAVE".ToCharArray());
        w.Write("fmt ".ToCharArray()); w.Write(16); w.Write((short)1); w.Write((short)2);
        w.Write(R); w.Write(R * 4); w.Write((short)4); w.Write((short)16);
        w.Write("data".ToCharArray()); w.Write(bytes);
        foreach (var v in all) w.Write((short)Math.Clamp(Math.Round(v * 32767), -32768, 32767));
        Console.WriteLine($"Wrote {path}: {places.Length} strikes, {all.Length / 2 / (float)R:F0} s, peak {Db(Peak(all)):F1} dBFS");
        return 0;
    }
}
