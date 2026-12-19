using System;
using System.Numerics;
using PragueDrive;

// Offline checks for the passage echo: where the listener counts as inside,
// that the blend through a portal has no jump, and the tail's level and length.
static class Program
{
    static int failures;
    static void Check(bool ok, string message)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + message);
        if (!ok) failures++;
    }

    static int Main()
    {
        // 1. Data: every way has at least two points, finite, inside a sane box.
        int ways = PassageSites.Ways.Length;
        bool sane = ways > 0;
        foreach (var w in PassageSites.Ways)
        {
            sane &= w.Points.Length >= 4 && w.Points.Length % 2 == 0;
            foreach (float v in w.Points) sane &= float.IsFinite(v) && Math.Abs(v) < 4000;
        }
        Check(sane, $"{ways} OSM ways, all with finite points");

        // 2. Depth: pick the longest closed passage, walk its axis and across it.
        float[] best = null; float bestLen = 0;
        foreach (var w in PassageSites.Ways)
        {
            if (w.Open) continue;
            float len = 0;
            for (int i = 0; i + 3 < w.Points.Length; i += 2)
                len += MathF.Sqrt(Sq(w.Points[i + 2] - w.Points[i]) + Sq(w.Points[i + 3] - w.Points[i + 1]));
            if (len > bestLen && len < 60) { bestLen = len; best = w.Points; }
        }
        float mx = (best[0] + best[2]) / 2, mz = (best[1] + best[3]) / 2;
        float depthMid = PassageField.DepthAt(mx, mz);
        Check(depthMid > .95f, $"mid-axis of a {bestLen:F0} m passage reads depth {depthMid:F2} (>= 0.95)");
        Check(PassageField.DepthAt(50000, 50000) == 0, "far outside reads exactly 0");
        float sx = best[2] - best[0], sz = best[3] - best[1], sl = MathF.Sqrt(sx * sx + sz * sz);
        float nx = -sz / sl, nz = sx / sl; // perpendicular to the first segment
        // Walk straight away from the axis in 1 cm steps: no jump above 0.02 per step.
        float prev = depthMid, worst = 0; bool mono = true;
        for (int i = 1; i <= 450; i++)
        {
            float d = PassageField.DepthAt(mx + i * .01f * nx, mz + i * .01f * nz);
            worst = Math.Max(worst, Math.Abs(d - prev));
            mono &= d <= prev + 1e-6f;
            prev = d;
        }
        Check(worst < .02f && mono && prev == 0, $"leaving the axis fades monotonically to 0 within 4.5 m, worst 1 cm step {worst:F4}");
        Check(PassageField.DepthAt(float.NaN, 0) == 0 && PassageField.DepthAt(0, float.PositiveInfinity) == 0,
              "non-finite position reads 0");

        // 3. Tail: a single shoe click at depth 1.
        const int rate = 48000;
        var room = new PassageRoom(rate);
        room.Follow(1, true);
        var l = new float[rate * 3]; var r = new float[rate * 3];
        long bytesBefore = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < l.Length; i++)
        {
            var click = i < 24 ? new Vector2(.5f * MathF.Sin(i * .9f) * (1 - i / 24f)) : default;
            float a = 0, b = 0;
            room.Mix(click, 0, ref a, ref b);
            l[i] = a; r[i] = b;
        }
        long allocated = GC.GetAllocatedBytesForCurrentThread() - bytesBefore;
        Check(allocated == 0, $"Mix allocates {allocated} bytes over 3 s");
        bool finite = true; float peak = 0;
        for (int i = 0; i < l.Length; i++) { finite &= float.IsFinite(l[i]) && float.IsFinite(r[i]); peak = Math.Max(peak, Math.Max(Math.Abs(l[i]), Math.Abs(r[i]))); }
        Check(finite && peak < .5f, $"finite, peak return {peak:F3} for a 0.5 peak click (< 0.5)");
        // Time to -60 dB below the peak of the tail.
        int last = 0; float thr = peak * .001f;
        for (int i = 0; i < l.Length; i++) if (Math.Abs(l[i]) > thr) last = i;
        float rt = last / (float)rate;
        Check(rt > .3f && rt < 1.6f, $"tail to -60 dB at {rt:F2} s (expected 0.3 to 1.6 s)");
        // First arrivals: nothing before the first wall slap at 9 ms.
        double early = 0; for (int i = 0; i < (int)(.0085f * rate); i++) early += Math.Abs(l[i]);
        Check(early == 0, "silent until the first wall slap at 9 ms");
        // Left and right differ (stereo, not mono).
        double diff = 0; for (int i = 0; i < rate / 2; i++) diff += Math.Abs(l[i] - r[i]);
        Check(diff > 0, "left and right returns differ");

        // 4. Leaving: depth to 0 stops new input, tail rings out, then Active turns off exactly.
        room = new PassageRoom(rate);
        room.Follow(1, true);
        float a2 = 0, b2 = 0;
        for (int i = 0; i < 2000; i++) room.Mix(new Vector2(.3f), 0, ref a2, ref b2);
        room.Follow(0, false);
        int offAt = -1;
        for (int i = 0; i < rate * 4 && offAt < 0; i++)
        {
            a2 = b2 = 0;
            room.Mix(new Vector2(.3f), 0, ref a2, ref b2); // input must be ignored: cover is 0
            if (!room.Active) offAt = i;
        }
        Check(offAt > 0 && offAt / (float)rate < 2.4f, $"after leaving, room switches off at {offAt / (float)rate:F2} s");
        float c = 0, d2 = 0; room.Mix(new Vector2(1), 0, ref c, ref d2);
        Check(c == 0 && d2 == 0, "inactive room adds exactly nothing");
        room.Follow(0, false);
        Check(!room.Active, "depth 0 from silence stays inactive");

        // 5. Hard reset (scene change) clears at once.
        room.Follow(1, true);
        for (int i = 0; i < 500; i++) room.Mix(new Vector2(.5f), 0, ref a2, ref b2);
        room.Follow(0, true);
        Check(!room.Active, "reset clears the room");

        // 6. Level: a footstep at walking force, 2-5 per second, stays under the dry level.
        room = new PassageRoom(rate);
        room.Follow(1, true);
        double dry = 0, wetSum = 0;
        for (int i = 0; i < rate * 4; i++)
        {
            bool step = i % (rate / 2) < 30;
            float s = step ? .4f * MathF.Sin(i * .7f) : 0;
            float x = 0, y = 0; room.Mix(new Vector2(s), 0, ref x, ref y);
            dry += s * s; wetSum += .5 * (x * x + y * y);
        }
        double ratioDb = 10 * Math.Log10(wetSum / dry);
        Check(ratioDb < 6 && ratioDb > -12, $"wet/dry energy for steady steps {ratioDb:F1} dB (between -12 and +6)");

        Console.WriteLine(failures == 0 ? "ALL PASS" : failures + " FAILED");
        return failures == 0 ? 0 : 1;
    }

    static float Sq(float v) => v * v;
}
