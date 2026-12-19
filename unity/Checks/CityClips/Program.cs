using System;
using System.IO;
using PragueDrive;

// Offline checks for CityClips. Run from the repository root:
//   dotnet run -c Release --project unity/Checks/CityClips
static class Program
{
    static int failures;

    static void Check(bool ok, string message)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + message);
        if (!ok) failures++;
    }

    static string Root()
    {
        var dir = AppContext.BaseDirectory;
        while (dir != null && !Directory.Exists(Path.Combine(dir, "unity", "Assets"))) dir = Path.GetDirectoryName(dir);
        return dir ?? throw new InvalidOperationException("repository root not found");
    }

    static float Peak(float[] x) { float m = 0; foreach (var v in x) m = Math.Max(m, Math.Abs(v)); return m; }
    static double Rms(float[] x) { double s = 0; foreach (var v in x) s += v * v; return Math.Sqrt(s / x.Length); }
    static bool Finite(float[] x) { foreach (var v in x) if (float.IsNaN(v) || float.IsInfinity(v)) return false; return true; }

    static int Main()
    {
        string res = Path.Combine(Root(), "unity", "Assets", "PragueDrive", "Resources");

        // Clips on disk, each with a .meta, each quoted in SOURCE.md.
        string source = File.ReadAllText(Path.Combine(Root(), "unity", "Tools", "Soundscape", "CityClips", "SOURCE.md"));
        long bytes = 0;
        var names = new System.Collections.Generic.List<string>(CityClips.PassClips);
        names.Add(CityClips.InteriorClip);
        names.AddRange(CityClips.GlassClips);
        foreach (var name in names)
        {
            string file = Path.Combine(res, name + ".ogg");
            Check(File.Exists(file) && File.Exists(file + ".meta"), name + " has an ogg and a meta");
            if (File.Exists(file)) bytes += new FileInfo(file).Length;
            string leaf = Path.GetFileName(name);
            string key = leaf.StartsWith("glass-clink") ? "glass-clink-1..4" : leaf;
            Check(source.Contains(key + ".ogg"), leaf + " is listed in SOURCE.md");
        }
        Check(source.Contains("CC0 (public domain)") && source.Contains("bigsoundbank.com/tram-passing-2-s3372")
              && source.Contains("tram-passing-4-s3374") && source.Contains("tram-interior-1-s3525")
              && source.Contains("tintement-de-verre-vide-toast-s0471"), "SOURCE.md quotes the licence and all four source URLs");
        Console.WriteLine($"INFO added to the build: {bytes} bytes");
        Check(bytes < 2_000_000, "clips add under 2 MB");

        // Mix levels: each layer follows the Master and Ambience buses and none boosts.
        var full = new MixLevels();
        float bus = full.Gain(MixBus.Master) * full.Gain(MixBus.Ambience);
        Check(Math.Abs(bus - 1) < 1e-6, "default mix gives bus gain 1");
        var half = full.With(MixBus.Ambience, 50);
        float halfBus = half.Gain(MixBus.Master) * half.Gain(MixBus.Ambience);
        foreach (CityClips.Layer layer in Enum.GetValues(typeof(CityClips.Layer)))
        {
            float a = CityClips.Gain(layer, 0, 8, bus, false, false, layer == CityClips.Layer.TramInterior);
            float b = CityClips.Gain(layer, 0, 8, halfBus, false, false, layer == CityClips.Layer.TramInterior);
            if (layer == CityClips.Layer.RoofRain)
            {
                a = CityClips.RoofRainGain(1, true, false, bus, false);
                b = CityClips.RoofRainGain(1, true, false, halfBus, false);
            }
            Check(a <= CityClips.Peak(layer) + 1e-6 && a > 0, layer + " peaks at its design level " + a.ToString("0.000"));
            Check(b < a && Math.Abs(b / a - halfBus) < 1e-4, layer + " follows the Ambience bus");
            Check(CityClips.Gain(layer, 0, 8, bus, true, false, layer == CityClips.Layer.TramInterior) == 0, layer + " is silent when muted");
        }
        Check(CityClips.Peak(CityClips.Layer.TramPass) + CityClips.Peak(CityClips.Layer.TramBell)
              + CityClips.Peak(CityClips.Layer.Glass) + CityClips.Peak(CityClips.Layer.Sparrows) <= CityClips.OutdoorBudget,
              "outdoor layers stay under the budget");

        // Tram pass-by: needs a moving tram, in range, not riding, and a cooldown.
        Check(CityClips.ShouldPass(30, 6, 99, false), "a moving tram at 30 m starts a pass");
        Check(!CityClips.ShouldPass(60, 6, 99, false), "a tram at 60 m does not");
        Check(!CityClips.ShouldPass(30, .2f, 99, false), "a standing tram does not");
        Check(!CityClips.ShouldPass(30, 6, 5, false), "no second pass inside the cooldown");
        Check(!CityClips.ShouldPass(30, 6, 99, true), "no pass-by while riding");
        Check(CityClips.Gain(CityClips.Layer.TramPass, 10, 8, 1, false, false, false)
              > CityClips.Gain(CityClips.Layer.TramPass, 50, 8, 1, false, false, false), "the pass gets quieter with distance");
        Check(CityClips.Gain(CityClips.Layer.TramPass, 100, 8, 1, false, false, false) == 0, "the pass is silent past 80 m");
        Check(CityClips.Gain(CityClips.Layer.TramPass, 10, 8, 1, false, true, false) == 0, "no pass-by indoors");
        Check(CityClips.Gain(CityClips.Layer.TramInterior, 0, 0, 1, false, false, true)
              < CityClips.Gain(CityClips.Layer.TramInterior, 0, 12, 1, false, false, true), "interior is fuller when the tram moves");
        Check(CityClips.Gain(CityClips.Layer.TramInterior, 0, 8, 1, false, false, false) == 0, "no interior outside a tram");
        Check(CityClips.PassIndex(0) != CityClips.PassIndex(1), "pass clips alternate");
        var seen = new bool[CityClips.GlassClips.Length];
        for (int i = -3; i < 9; i++) seen[CityClips.GlassIndex(i)] = true;
        Check(Array.TrueForAll(seen, v => v), "glass clips all get used and negative counts stay in range");

        // Rain and sparrows.
        Check(CityClips.RoofRainGain(1, true, false, 1, false) > CityClips.RoofRainGain(.3f, true, false, 1, false), "roof rain grows with the shower");
        Check(CityClips.RoofRainGain(1, false, false, 1, false) == 0, "no roof rain outdoors");
        Check(CityClips.RoofRainGain(0, true, false, 1, false) == 0, "no roof rain when dry");
        Check(CityClips.RoofRainGain(1, true, true, 1, false) == 0, "no roof rain on a tram");
        float near = CityClips.NearestPerch(MorningSites.SparrowX[2] + 3, MorningSites.SparrowZ[2], out int perch);
        Check(perch == 2 && Math.Abs(near - 3) < .01f, "nearest perch found");
        Check(CityClips.SparrowsOn(1, 0) && !CityClips.SparrowsOn(.2f, 0) && !CityClips.SparrowsOn(1, .5f), "sparrows sing by day and dry only");
        Check(CityClips.Gain(CityClips.Layer.Sparrows, 5, 0, 1, false, false, false) > CityClips.Gain(CityClips.Layer.Sparrows, 50, 0, 1, false, false, false)
              && CityClips.Gain(CityClips.Layer.Sparrows, 70, 0, 1, false, false, false) == 0, "sparrows fade with distance");
        Check(CityClips.Gain(CityClips.Layer.Glass, float.NaN, 0, 1, false, false, false) == 0, "NaN distance is silent");

        // Synthesised clips.
        foreach (int rate in new[] { 44100, 48000 })
        {
            CheckClip("tram bell", CityClips.TramBell(rate), rate, 1.6, .7f, false);
            CheckClip("sparrows", CityClips.Sparrows(rate), rate, 8, .6f, true);
            CheckClip("roof rain", CityClips.RoofRain(rate), rate, 6, .6f, false);
        }
        var bell = CityClips.TramBell(48000);
        Check(Rms(bell) > .02, "tram bell is not silent");
        var sp = CityClips.Sparrows(48000);
        int quiet = 0; for (int i = 0; i + 4800 <= sp.Length; i += 4800) { double s = 0; for (int k = 0; k < 4800; k++) s += sp[i + k] * sp[i + k]; if (Math.Sqrt(s / 4800) < .01) quiet++; }
        Check(quiet >= 5, "sparrows have gaps between groups (" + quiet + " quiet 0.1 s blocks)");
        Check(Rms(CityClips.RoofRain(48000)) > .1, "roof rain is a steady bed");

        Console.WriteLine(failures == 0 ? "ALL PASS" : failures + " FAILED");
        return failures == 0 ? 0 : 1;
    }

    static void CheckClip(string name, float[] x, int rate, double seconds, float peak, bool loop)
    {
        Check(Math.Abs(x.Length - seconds * rate) < 2, $"{name} at {rate} Hz is {seconds} s long");
        Check(Finite(x), $"{name} at {rate} Hz is finite");
        Check(Peak(x) <= peak + 1e-4 && Peak(x) > .1f, $"{name} at {rate} Hz peaks at {Peak(x):0.00}");
        if (loop) Check(Math.Abs(x[0]) < .05f && Math.Abs(x[x.Length - 1]) < .05f, $"{name} at {rate} Hz starts and ends near zero (loop)");
    }
}
