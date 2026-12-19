using System;
using PragueDrive;

// Offline checks for CrashSound. Run from the repository root:
//   dotnet run -c Release --project unity/Checks/CrashSound
static class Program
{
    static int failures;

    static void Check(bool ok, string message)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + message);
        if (!ok) failures++;
    }

    static float Peak(float[] b) { float m = 0; foreach (var v in b) m = Math.Max(m, Math.Abs(v)); return m; }

    static float[] Render(CrashSound s, double seconds, int rate = 48000)
    {
        var all = new float[(int)(seconds * rate) * 2];
        var blk = new float[1024];
        for (int o = 0; o < all.Length; o += blk.Length)
        {
            int n = Math.Min(blk.Length, all.Length - o);
            var use = n == blk.Length ? blk : new float[n];
            Array.Clear(use, 0, use.Length);
            s.Mix(use, 2, rate);
            Array.Copy(use, 0, all, o, n);
        }
        return all;
    }

    static int Main()
    {
        // Five impulses (m/s) to volume, pitch, glass.
        float[] impulses = { .4f, 1f, 2.5f, 5f, 8f };
        var maps = new CrashSound.Hit[impulses.Length];
        for (int i = 0; i < impulses.Length; i++)
        {
            maps[i] = CrashSound.Map(impulses[i]);
            Console.WriteLine($"  {impulses[i],4} m/s  volume {maps[i].Volume:0.00}  pitch {maps[i].Pitch:0.00}  glass {maps[i].Glass:0.00}");
        }
        Check(maps[0].Volume == 0 && maps[0].Glass == 0, "0.4 m/s is silent");
        Check(CrashSound.Map(.5f).Volume > 0, "0.5 m/s is the first audible impulse");
        bool up = true, down = true;
        for (int i = 2; i < impulses.Length; i++) { up &= maps[i].Volume > maps[i - 1].Volume; down &= maps[i].Pitch < maps[i - 1].Pitch; }
        Check(up && maps[1].Volume < maps[2].Volume, "volume rises with impulse");
        Check(down, "pitch falls with impulse");
        Check(maps[2].Glass == 0 && maps[3].Glass > 0 && maps[4].Glass == 1, "glass only on hard hits, full at 8 m/s");
        Check(CrashSound.Map(30f).Volume == 1f, "volume is capped at 1");
        Check(CrashSound.Map(float.NaN).Volume == 0, "non-finite impulse is silent");

        CrashSound.MapScrape(.4f, true, out float v0, out _);
        CrashSound.MapScrape(.5f, true, out float v1, out float p1);
        CrashSound.MapScrape(12f, true, out float v2, out float p2);
        CrashSound.MapScrape(12f, false, out float v3, out _);
        Check(v0 == 0 && v3 == 0, "no scrape under 0.5 m/s or without contact");
        Check(v1 > 0 && v2 > v1 && p2 > p1, "scrape level and grit rate rise with speed");

        // Rendered audio.
        var quiet = new CrashSound();
        quiet.Strike(.4f);
        quiet.Scrape(.4f, true);
        Check(Peak(Render(quiet, .5)) == 0, "rendered output is exactly silent below 0.5 m/s");

        var soft = new CrashSound(); soft.Strike(1f);
        var hard = new CrashSound(); hard.Strike(8f);
        float ps = Peak(Render(soft, 1)), ph = Peak(Render(hard, 1));
        Console.WriteLine($"  peak soft {ps:0.000}, hard {ph:0.000}");
        Check(ph > ps && ps > 0, "a harder hit is louder in the render");
        Check(ph <= CrashSound.Headroom * 2.2f && ph < 1f, "hard hit leaves headroom (peak < 1)");

        var tail = Render(hard, 2);
        float late = 0;
        for (int i = tail.Length - 9600; i < tail.Length; i++) late = Math.Max(late, Math.Abs(tail[i]));
        Check(late == 0 || late < 1e-3f, "thump and glass have died away after 2 s");

        var scr = new CrashSound(); scr.Scrape(10f, true);
        float sp = Peak(Render(scr, 1));
        Check(sp > .02f && sp < 1f, "scrape at 10 m/s is audible and within headroom (peak " + sp.ToString("0.000") + ")");
        scr.Scrape(10f, false);
        var after = Render(scr, 1);
        float tailPeak = 0;
        for (int i = after.Length - 4800; i < after.Length; i++) tailPeak = Math.Max(tailPeak, Math.Abs(after[i]));
        Check(tailPeak < 1e-3f, "scrape fades out when contact ends");

        foreach (var x in Render(new CrashSound(), .01)) if (float.IsNaN(x)) { failures++; break; }

        Console.WriteLine(failures == 0 ? "All checks passed." : failures + " check(s) failed.");
        return failures == 0 ? 0 : 1;
    }
}
