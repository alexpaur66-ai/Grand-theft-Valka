using System;
using PragueDrive;

// Offline checks for AndelSound. Run from the repository root:
//   dotnet run -c Release --project unity/Checks/AndelSound
static class Program
{
    static int failures;

    static void Check(bool ok, string message)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + message);
        if (!ok) failures++;
    }

    static float Peak(float[] x) { float p = 0; foreach (var v in x) p = Math.Max(p, Math.Abs(v)); return p; }

    static int Main()
    {
        var layers = (AndelSound.Layer[])Enum.GetValues(typeof(AndelSound.Layer));
        float sum = 0;
        foreach (var l in layers) sum += AndelSound.Peak(l);
        Check(sum <= AndelSound.Budget + 1e-6f, "layer peaks sum " + sum.ToString("0.000") + " within budget " + AndelSound.Budget);

        // Fade radii: full inside Full, zero at Outer, monotone in between.
        Check(AndelSound.Falloff(AndelSound.Layer.Murmur, 0) == 1, "murmur full at the centre");
        Check(AndelSound.Falloff(AndelSound.Layer.Murmur, AndelSound.Full) == 1, "murmur full at " + AndelSound.Full + " m");
        Check(AndelSound.Falloff(AndelSound.Layer.Murmur, AndelSound.Outer) == 0, "murmur silent at " + AndelSound.Outer + " m (Radlická)");
        Check(AndelSound.Falloff(AndelSound.Layer.Murmur, 400) == 0, "murmur silent past the outer radius");
        foreach (var l in layers)
        {
            float last = 2; bool mono = true;
            for (float d = 0; d <= 300; d += 1) { float f = AndelSound.Falloff(l, d); if (f > last + 1e-6f || f < 0 || f > 1) mono = false; last = f; }
            Check(mono, l + " falloff is monotone in 0..1");
        }
        float mid = AndelSound.Falloff(AndelSound.Layer.Murmur, (AndelSound.Full + AndelSound.Outer) / 2);
        Check(Math.Abs(mid - .5f) < .01f, "murmur is half level midway (" + mid.ToString("0.000") + ")");
        Check(AndelSound.Falloff(AndelSound.Layer.Murmur, float.NaN) == 0, "non-finite distance is silent");
        Check(AndelSound.Falloff(AndelSound.Layer.Clink, 40) == 0 && AndelSound.Falloff(AndelSound.Layer.Clink, 5) == 1, "clink is only near bins");
        Check(AndelSound.Falloff(AndelSound.Layer.Busker, 111) == 0, "busker is silent past 110 m");

        // Headroom under MixLevels: worst case at full sliders, and with cuts.
        float worst = 0;
        foreach (var l in layers) worst += AndelSound.Gain(l, 0, 1, false, false);
        Check(worst <= AndelSound.Budget + 1e-6f, "total gain at full sliders " + worst.ToString("0.000"));
        var cut = new MixLevels().With(MixBus.Ambience, 50).With(MixBus.Master, 80);
        float bus = cut.Gain(MixBus.Master) * cut.Gain(MixBus.Ambience);
        Check(AndelSound.Gain(AndelSound.Layer.Murmur, 0, bus, false, false) < AndelSound.Peak(AndelSound.Layer.Murmur), "Ambience/Master cuts lower the bed");
        Check(AndelSound.Gain(AndelSound.Layer.Murmur, 0, new MixLevels().With(MixBus.Ambience, 0).Gain(MixBus.Ambience), false, false) == 0, "Ambience at 0 is silent");
        Check(AndelSound.Gain(AndelSound.Layer.Murmur, 0, 1, true, false) == 0, "silent indoors");
        Check(AndelSound.Gain(AndelSound.Layer.Murmur, 0, 1, false, true) == 0, "silent when muted");

        // Positions: busker and bins are inside the bed.
        Check(AndelSound.Distance(AndelSound.BuskerX, AndelSound.BuskerZ, AndelSound.CentreX, AndelSound.CentreZ) < 110, "busker sits inside the full-bed radius");
        for (int i = 0; i < AndelSound.BinX.Length; i++)
            Check(AndelSound.Distance(AndelSound.BinX[i], AndelSound.BinZ[i], AndelSound.CentreX, AndelSound.CentreZ) < 30, "bin " + i + " is near the centre");

        // Clips: finite, not clipped, not silent, loop ends match.
        int rate = 48000;
        var murmur = AndelSound.Murmur(rate);
        var bell = AndelSound.TramBell(rate);
        var busker = AndelSound.Busker(rate);
        var clink = AndelSound.Clink(rate);
        foreach (var (name, clip) in new[] { ("murmur", murmur), ("bell", bell), ("busker", busker), ("clink", clink) })
        {
            bool finite = true; foreach (var v in clip) if (float.IsNaN(v) || float.IsInfinity(v)) finite = false;
            float p = Peak(clip);
            Check(finite && p > .3f && p <= .8f + 1e-4f, name + " clip finite, peak " + p.ToString("0.00") + ", " + (clip.Length / (float)rate).ToString("0.0") + " s");
        }
        float seam = Math.Abs(murmur[0] - murmur[murmur.Length - 1]);
        Check(seam < .1f, "murmur loop seam step " + seam.ToString("0.000"));
        Check(AndelSound.Murmur(rate)[1000] == murmur[1000], "clips are deterministic");

        Console.WriteLine(failures == 0 ? "ALL PASS" : failures + " FAILED");
        return failures == 0 ? 0 : 1;
    }
}
