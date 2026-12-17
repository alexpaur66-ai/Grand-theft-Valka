using System;
using System.Numerics;
using PragueDrive;

static class Program
{
    static int fails, passes;
    static void Check(bool ok, string what)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + what);
        if (ok) passes++; else fails++;
    }

    static int Main()
    {
        // 1. Poses: sample 0 is the parked table entry, continuous over the sweep.
        SaloonWipers.Pose(true, 0, out var p0, out var s0, out var h0, out var b0);
        Check(p0 == SaloonWipers.DriverPivot, "driver pivot fixed at sweep 0");
        float worstStep = 0;
        foreach (bool driver in new[] { true, false })
        {
            SaloonWipers.Pose(driver, 0, out _, out _, out var last, out _);
            for (int i = 1; i <= 2000; i++)
            {
                SaloonWipers.Pose(driver, i / 2000f, out _, out var sp, out var h, out var bl);
                worstStep = MathF.Max(worstStep, Vector3.Distance(h, last));
                last = h;
                if (MathF.Abs(sp.Length() - 1) > 1e-4f || MathF.Abs(bl.Length() - 1) > 1e-4f) { Check(false, "unit quaternions"); return 1; }
            }
        }
        Check(worstStep < .002f, $"hinge moves at most {worstStep * 1000:F2} mm per 1/2000 sweep");
        SaloonWipers.Pose(true, -1, out _, out _, out var hl, out _);
        SaloonWipers.Pose(true, 2, out _, out _, out var hh, out _);
        SaloonWipers.Pose(true, 1, out _, out _, out var h1, out _);
        Check(hl == h0 && hh == h1, "sweep clamped to 0..1");

        // 2. Zero rain: never moves, never binds the shader.
        var wet = new SaloonWetScreen();
        bool anyBind = false, anyMove = false;
        for (int i = 0; i <= 600; i++)
        {
            wet.Step(i < 300 ? 0 : .015f, i / 60f, 12);
            anyBind |= wet.Uniforms(true, out _, out _);
            anyMove |= wet.Drive.Sweep != 0;
        }
        Check(!anyBind && !anyMove, "dry and drizzle below 0.02: parked, shader unbound (rain 0 path)");

        // 3. Rain: binds with flag 2, strokes, and the seat flag gates it.
        var rain = new SaloonWetScreen();
        float maxSweep = 0; int strokes = 0; float lastStart = -1000;
        for (int i = 0; i <= 600; i++)
        {
            rain.Step(.8f, i / 60f, 10);
            maxSweep = MathF.Max(maxSweep, rain.Drive.Sweep);
            if (rain.Drive.StrokeStart != lastStart) { strokes++; lastStart = rain.Drive.StrokeStart; }
        }
        bool bound = rain.Uniforms(true, out var glass, out var wipe);
        Check(bound && wipe.W == 2f && glass.X == .8f && wipe.Z == WiperDrive.Stroke, "rain binds (0.8, …) and wipe flag 2");
        Check(!rain.Uniforms(false, out _, out _), "outside the seat the block is cleared");
        Check(maxSweep > .999f && strokes >= 5, $"full range reached, {strokes} strokes in 10 s at rain 0.8");

        // 4. Swap clock reset: restart parks and forgets strokes, mid-stroke too.
        var swap = new SaloonWetScreen();
        for (int i = 0; i <= 100; i++) swap.Step(1, i / 60f, 0);
        float before = swap.Drive.Sweep;
        swap.Step(1, 101 / 60f, 0, restart: true);
        Check(before > 0, $"mid-stroke before swap (sweep {before:F3})");
        swap.Uniforms(true, out _, out var w2);
        Check(w2.Y == -1000 && (w2.X == -1000 || w2.X >= 101 / 60f - 1e-4f), "after swap: previous stroke forgotten, new stroke starts now or later");
        var clockBack = new SaloonWetScreen();
        clockBack.Step(1, 5, 0); clockBack.Step(1, 6, 0); clockBack.Step(1, 1, 0);
        Check(clockBack.Drive.Time == 1 && clockBack.Drive.PreviousStroke == -1000, "a drive clock that runs backwards resets the crank");

        // 5. Same rates: sweep at 30/60/144 Hz agrees at shared instants.
        float[] at = new float[3]; int k = 0;
        foreach (int hz in new[] { 30, 60, 144 })
        {
            var d = new SaloonWetScreen();
            for (int i = 0; i <= 6 * hz; i++) d.Step(.6f, i / (float)hz, 0);
            at[k++] = d.Drive.Sweep;
        }
        Check(MathF.Abs(at[0] - at[1]) < .02f && MathF.Abs(at[1] - at[2]) < .02f, $"sweep at 6 s: {at[0]:F4} / {at[1]:F4} / {at[2]:F4} (30/60/144 Hz)");

        // 6. No allocation in the per-frame path.
        var alloc = new SaloonWetScreen();
        alloc.Step(.5f, 0, 0);
        long a0 = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 1; i <= 100000; i++)
        {
            alloc.Step(.5f, i / 120f, 9);
            if (alloc.PoseChanged()) { alloc.Pose(true, out _, out _, out _, out _); alloc.Pose(false, out _, out _, out _, out _); }
            alloc.Uniforms(true, out _, out _);
        }
        long bytes = GC.GetAllocatedBytesForCurrentThread() - a0;
        Check(bytes == 0, $"{bytes} B allocated over 100,000 frames");

        Console.WriteLine($"{passes} passed, {fails} failed");
        return fails == 0 ? 0 : 1;
    }
}
