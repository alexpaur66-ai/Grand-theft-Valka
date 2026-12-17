#if TRACTION_PATCHED || TRACTION_LIVE
using System;
using PragueDrive;

// Both street coaches through the patched game mixer (DriveSynth), at a quiet
// street with every other bus muted, as unity/Checks/Sound/TwoTrams.cs does.
static class GameMixer
{
    static DriveFrame Street => new DriveFrame {
        Rpm = 900, Gear = 1, Volume = .72f,
        Levels = default(MixLevels).With(MixBus.Engine, 0).With(MixBus.Road, 0)
    };

    static TramExterior Departure(float x, float z, float speed) =>
        TramExterior.At(x, z, 1, 0, speed, 0, false, x, z
#if TRACTION_LIVE
                       , speed > 0 ? 1 : 0
#endif
        );

    // A departure from standstill at StreetTram's 1.18 m/s², published at
    // gameHz, rendered in 10 ms device blocks.
    static float[] Depart(int rate, double gameHz, bool outward, bool other, double seconds,
                          double resetAt = -1, int channels = 2)
    {
        var synth = new DriveSynth(rate, false);
        int block = rate / 100, blocks = (int)(seconds * 100);
        var data = new float[block * channels];
        var all = new float[block * channels * blocks];
        double nextTick = 0; float speed = 0; uint epoch = 0;
        for (int b = 0; b < blocks; ++b)
        {
            double t = b / 100.0;
            while (nextTick <= t) { speed = (float)Math.Max(0, (nextTick - .3) * 1.18); nextTick += 1 / gameHz; }
            if (resetAt >= 0 && t >= resetAt && epoch == 0) epoch = 1;
            var f = Street;
            f.TramExteriorEpoch = epoch;
            if (outward) f.Tram = Departure(-6, 2, speed);
            if (other) f.ReturnTram = Departure(6, 3, speed);
            synth.Render(data, channels, f);
            Array.Copy(data, 0, all, b * data.Length, data.Length);
        }
        return all;
    }

    public static void Run(Action<bool, string> check)
    {
        const int rate = 48000;
        double seconds = 4;
        var none = Depart(rate, 60, false, false, seconds);
        var a = Depart(rate, 60, true, false, seconds);
        var b = Depart(rate, 60, false, true, seconds);
        var both = Depart(rate, 60, true, true, seconds);
        double al = 0, ar = 0, bl = 0, br = 0, err = 0; float peak = 0;
        for (int i = 0; i < none.Length; i += 2)
        {
            double x = a[i] - none[i], y = a[i + 1] - none[i + 1], u = b[i] - none[i], v = b[i + 1] - none[i + 1];
            al += x * x; ar += y * y; bl += u * u; br += v * v;
            err = Math.Max(err, Math.Abs(both[i] - none[i] - x - u) + Math.Abs(both[i + 1] - none[i + 1] - y - v));
            peak = Math.Max(peak, Math.Max(Math.Abs(both[i]), Math.Abs(both[i + 1])));
        }
        double lb = 10 * Math.Log10(ar / al), rb = 10 * Math.Log10(br / bl);
        Console.WriteLine($"Game mixer, two departing coaches: outward R/L {lb:F1} dB, return R/L {rb:F1} dB, " +
                          $"worst superposition error {err:G3}, peak {20 * Math.Log10(peak):F1} dBFS");
        check(lb < -6 && rb > 6, "Departing coaches lost their own stereo bearings");
        check(err < 1e-5, "The two coaches' traction layers interfere");
        check(peak < .49f, "Two departures approach the limiter");

        // Departure contribution at three game rates (same audio path).
        double Energy(float[] s) { double e = 0; for (int i = 0; i < s.Length; ++i) { double d = s[i] - none[i]; e += d * d; } return e; }
        double e60 = Energy(a);
        foreach (double hz in new[] { 30.0, 144.0 })
        {
            double db = 10 * Math.Log10(Energy(Depart(rate, hz, true, false, seconds)) / e60);
            Console.WriteLine($"Departure energy at {hz} Hz game clock vs 60 Hz: {db:+0.00;-0.00} dB");
            check(Math.Abs(db) < .5, $"Departure loudness depends on the game rate at {hz} Hz");
        }

        // Phase restart: a scene epoch change during departure resets the layer.
        var reset = Depart(rate, 60, true, false, seconds, 2.5);
        int at = (int)(2.5 * 100) * rate / 100 * 2;
        // The mixer's existing Silence() cuts the coach at the reset sample
        // (unchanged); measure the restart after that cut.
        float cut = 0, jump = 0, steady = 0;
        for (int i = 2; i < reset.Length; i += 2)
        {
            float d = Math.Abs(reset[i] - reset[i - 2]);
            if (i >= at - 2 * (rate / 100) && i < at + 4) cut = Math.Max(cut, d);
            else if (i >= at && i < at + rate / 10 * 2) jump = Math.Max(jump, d);
            else if (i > rate) steady = Math.Max(steady, d);
        }
        Console.WriteLine($"Epoch reset mid-departure: cut {cut:F4} (existing Silence), then max step {jump:F4} " +
                          $"over the next 100 ms (steady max {steady:F4})");
        check(jump <= steady * 1.5f + 1e-4f, "Epoch reset clicks");

        // Stationary closed coaches stay silent, and the callback does not allocate.
        var synth = new DriveSynth(rate, false);
        var standing = Street;
        standing.Tram = TramExterior.At(-4, 3, 1, 0, 0, 0, true, -4, 3);
        standing.ReturnTram = TramExterior.At(4, -3, 1, 0, 0, 0, true, 4, -3);
        var quiet = new DriveSynth(rate, false);
        var buf = new float[rate / 100 * 2]; var qb = new float[buf.Length];
        double diff = 0;
        for (int i = 0; i < 100; ++i)
        {
            synth.Render(buf, 2, standing); quiet.Render(qb, 2, Street);
            for (int j = 0; j < buf.Length; ++j) diff += Math.Abs(buf[j] - qb[j]);
        }
        check(diff == 0, "Standing coaches add a traction sound");
        var moving = Street;
        moving.Tram = TramExterior.At(-6, 2, 1, 0, 3, 0, false, -6, 2);
        moving.ReturnTram = TramExterior.At(6, 3, 1, 0, 9, 0, true, 6, 3);
        synth.Render(buf, 2, moving);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 300; ++i) synth.Render(buf, 2, moving);
        long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
        Console.WriteLine($"300 callbacks with both coaches moving: {bytes} B allocated");
        check(bytes == 0, "The patched mixer allocated");
    }
}
#endif
