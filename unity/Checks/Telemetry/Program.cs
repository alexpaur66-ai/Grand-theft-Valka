using System;
using PragueDrive;

// Compiles the same C# file as the player. No Unity stubs.
static class Program
{
    static int Main()
    {
        Action[] tests = {
            EmptyWindow, KnownSequence, EvenCountMedian, PercentOverBudget, RingWrap, LongSession,
            FrameSpikes, ExcludesInvalid, ExcludesPaused, ResetClears, SecondsVariant, NoAllocationAfterWarmup, BadCapacity
        };
        int failed = 0;
        foreach (var test in tests)
        {
            try { test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} telemetry checks passed");
        return failed == 0 ? 0 : 1;
    }

    static void Check(bool ok, string message) { if (!ok) throw new Exception(message); }
    static void Near(float actual, float wanted, float tol = .0005f) =>
        Check(Math.Abs(actual - wanted) <= tol, $"Expected {wanted}, received {actual}");

    static void EmptyWindow()
    {
        var s = new FramePacing(8).Snapshot();
        Check(s.Count == 0 && s.MedianMs == 0 && s.P95Ms == 0 && s.P99Ms == 0 && s.WorstMs == 0 && s.PercentOver33Ms == 0, "empty must be zero");
    }

    static void KnownSequence()
    {
        var f = new FramePacing(200);
        for (int i = 100; i >= 1; --i) f.Add(i); // 1..100 ms, added out of order
        var s = f.Snapshot();
        Check(s.Count == 100, "count");
        Near(s.MedianMs, 50.5f); Near(s.P95Ms, 95); Near(s.P99Ms, 99); Near(s.WorstMs, 100);
        Near(s.PercentOver33Ms, 67f); // 34..100
        var one = new FramePacing(4); one.Add(16.7f);
        var o = one.Snapshot();
        Near(o.MedianMs, 16.7f); Near(o.P99Ms, 16.7f); Near(o.WorstMs, 16.7f); Near(o.PercentOver33Ms, 0);
    }

    static void EvenCountMedian()
    {
        var f = new FramePacing(4);
        foreach (var v in new[] { 10f, 30f, 20f, 40f }) f.Add(v);
        Near(f.Snapshot().MedianMs, 25f);
        var g = new FramePacing(4);
        foreach (var v in new[] { 5f, 1f, 3f }) g.Add(v);
        Near(g.Snapshot().MedianMs, 3f);
    }

    static void PercentOverBudget()
    {
        var f = new FramePacing(10);
        for (int i = 0; i < 8; ++i) f.Add(16.67f);
        f.Add(33.33f); // exactly the limit is not over
        f.Add(33.34f);
        Near(f.Snapshot().PercentOver33Ms, 10f);
    }

    static void RingWrap()
    {
        var f = new FramePacing(5);
        for (int i = 1; i <= 12; ++i) f.Add(i); // keeps 8..12
        var s = f.Snapshot();
        Check(s.Count == 5 && f.Count == 5 && f.Capacity == 5, "bounded");
        Near(s.MedianMs, 10); Near(s.WorstMs, 12); Near(s.P95Ms, 12);
        Check(f.TotalAccepted == 12, "lifetime count");
        // an old spike must roll out
        var g = new FramePacing(3);
        g.Add(500); g.Add(10); g.Add(10);
        Near(g.Snapshot().WorstMs, 500);
        g.Add(10);
        Near(g.Snapshot().WorstMs, 10);
    }

    static void LongSession()
    {
        var f = new FramePacing(600);
        // two hours at 60 Hz with a slow final minute: the window reflects only the end
        long frames = 60L * 60 * 60 * 2;
        for (long i = 0; i < frames; ++i) f.Add(i < frames - 600 ? 16.67f : 40f);
        var s = f.Snapshot();
        Check(s.Count == 600 && f.TotalAccepted == frames, "long counts");
        Near(s.MedianMs, 40f); Near(s.PercentOver33Ms, 100f);
        for (int i = 0; i < 600; ++i) f.Add(16.67f);
        s = f.Snapshot();
        Near(s.MedianMs, 16.67f); Near(s.WorstMs, 16.67f); Near(s.PercentOver33Ms, 0f);
    }

    static void FrameSpikes()
    {
        var f = new FramePacing(300);
        for (int i = 0; i < 296; ++i) f.Add(16.67f);
        f.Add(250); f.Add(120); f.Add(900); f.Add(200);
        var s = f.Snapshot();
        Near(s.MedianMs, 16.67f); Near(s.P95Ms, 16.67f); Near(s.P99Ms, 120f); Near(s.WorstMs, 900f);
        Near(s.PercentOver33Ms, 100f * 4 / 300, .001f);
        Check(f.Add(FramePacing.MaxValidMs), "limit itself is valid");
    }

    static void ExcludesInvalid()
    {
        var f = new FramePacing(8);
        foreach (var v in new[] { 0f, -1f, float.NaN, float.PositiveInfinity, float.NegativeInfinity, FramePacing.MaxValidMs + 1 })
            Check(!f.Add(v), "should reject " + v);
        Check(f.Count == 0 && f.TotalRejected == 6 && f.TotalAccepted == 0, "nothing stored");
        Check(f.Add(16f) && f.Count == 1, "valid kept");
    }

    static void ExcludesPaused()
    {
        var f = new FramePacing(8);
        f.Add(10); f.Add(5000, paused: true); f.Add(30);
        var s = f.Snapshot();
        Check(s.Count == 2 && f.TotalRejected == 1, "paused excluded");
        Near(s.WorstMs, 30); Near(s.MedianMs, 20);
    }

    static void ResetClears()
    {
        var f = new FramePacing(4);
        for (int i = 0; i < 9; ++i) f.Add(50);
        f.Add(-1);
        f.Reset();
        Check(f.Count == 0 && f.TotalAccepted == 0 && f.TotalRejected == 0 && f.Snapshot().Count == 0, "reset");
        f.Add(8); f.Add(12);
        var s = f.Snapshot();
        Check(s.Count == 2, "reuse count"); Near(s.WorstMs, 12); Near(s.MedianMs, 10); Near(s.PercentOver33Ms, 0);
    }

    static void SecondsVariant()
    {
        var f = new FramePacing(4);
        Check(f.AddSeconds(.02f), "seconds");
        Near(f.Snapshot().WorstMs, 20f, .001f);
    }

    static void NoAllocationAfterWarmup()
    {
        var f = new FramePacing(600);
        for (int i = 0; i < 1200; ++i) f.Add(10 + i % 40);
        for (int i = 0; i < 50; ++i) { f.Snapshot(); f.Add(-1); f.Add(5, true); } // warm up JIT paths
        GC.Collect(); GC.WaitForPendingFinalizers();
        long before = GC.GetAllocatedBytesForCurrentThread();
        float sink = 0;
        for (int i = 0; i < 20000; ++i)
        {
            f.Add(8 + (i * 7) % 60);
            f.Add(float.NaN); f.Add(12, paused: true);
            if (i % 10 == 0) sink += f.Snapshot().P99Ms;
        }
        long after = GC.GetAllocatedBytesForCurrentThread();
        Check(sink > 0, "used");
        Check(after == before, $"allocated {after - before} bytes");
    }

    static void BadCapacity()
    {
        try { new FramePacing(0); }
        catch (ArgumentOutOfRangeException) { return; }
        throw new Exception("capacity 0 must throw");
    }
}
