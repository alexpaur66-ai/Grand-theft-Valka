using System;
using PragueDrive;
using static System.MathF;

static class Program
{
    static readonly float[] Album = { 10f, 20f, 15f };   // synthetic durations, not real tracks

    static int Main()
    {
        Action[] tests = {
            InitiallyOff, InitiallyOn, ToggleFades, NextFades, NextWhileOff, SequentialWrap,
            PauseHoldsPosition, PauseResumeGain, FrameRates, HugeAndUnevenSteps, ManyLoops,
            TrackEndFade, ShortTracks, ZeroFade, InvalidInput, NoAllocation, ResetState, FiveTrackAlbum
        };
        int failed = 0;
        foreach (var test in tests)
        {
            try { test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} radio checks passed");
        return failed == 0 ? 0 : 1;
    }

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    static void Near(float actual, float wanted, float tolerance = .001f) =>
        Check(Abs(actual - wanted) <= tolerance, $"Expected {wanted} ± {tolerance}, received {actual}");

    static void Run(RadioClock c, float seconds, float dt = .25f)
    {
        int n = (int)Round(seconds / dt);
        for (int i = 0; i < n; ++i) c.Step(dt);
    }

    static RadioClock On() { var c = new RadioClock(Album, true, 1f); Run(c, 2f); return c; }

    static void InitiallyOff()
    {
        var c = new RadioClock(Album);
        Check(!c.Enabled && !c.Playing && c.Gain == 0f && !c.Audible, "Starts off and silent");
        Run(c, 100f);
        Near(c.Elapsed, 0f);
        Check(c.TrackIndex == 0 && c.ChangeCount == 0, "Off clock does not progress");
        Check(c.Gain == 0f, "Silent while off");
    }

    static void InitiallyOn()
    {
        var c = new RadioClock(Album, true, 1f);
        Check(c.Playing && c.Gain == 0f, "Opening track eases in from silence");
        Run(c, .5f);
        Check(c.Gain > 0f && c.Gain < 1f, "Mid fade-in");
        Run(c, 1.5f);
        Near(c.Gain, 1f); Near(c.Elapsed, 2f);
    }

    static void ToggleFades()
    {
        var c = On();
        c.Toggle();
        Check(!c.Playing, "Toggle stops");
        float last = c.Gain;
        for (int i = 0; i < 4; ++i)
        {
            c.Step(.25f);
            Check(c.Gain <= last, "Gain falls monotonically");
            last = c.Gain;
        }
        Near(c.Gain, 0f);
        float at = c.Elapsed;
        Run(c, 30f);
        Near(c.Elapsed, at);
        c.Toggle();
        Run(c, .5f);
        Check(c.Gain > 0f && c.Gain < 1f, "Fades back in");
        Check(c.Elapsed > at, "Resumes from the held position");
        Run(c, 1f);
        Near(c.Gain, 1f);
    }

    static void NextFades()
    {
        var c = On();
        c.Next();
        Check(c.TrackIndex == 0, "Track holds while fading out");
        Run(c, .5f);
        Check(c.TrackIndex == 0 && c.Gain < 1f && c.Gain > 0f, "Easing out");
        Run(c, .5f);
        Check(c.TrackIndex == 1, "Switches once silent");
        Check(c.Gain == 0f && c.Elapsed < .001f, "New track starts silent at zero");
        Run(c, 1.25f);
        Near(c.Gain, 1f);
        c.Next(); c.Next();
        Run(c, 2f);
        Check(c.TrackIndex == 0, "Two skips from 1 land on 0 in a three-track list");
        for (int i = 0; i < 1000; ++i) c.Next();
        Run(c, 2f);
        Check(c.TrackIndex >= 0 && c.TrackIndex < 3, "Index stays valid");
    }

    static void NextWhileOff()
    {
        var c = new RadioClock(Album);
        c.Next();
        Check(c.TrackIndex == 1 && c.Gain == 0f && c.Elapsed == 0f, "Silent skip is immediate");
        c.SetPaused(true); c.SetEnabled(true);
        c.Next();
        Check(c.TrackIndex == 2, "Skip while paused is immediate");
    }

    static void SequentialWrap()
    {
        var c = new RadioClock(Album, true, 0f);
        float[] lengths = { 10f, 20f, 15f, 10f, 20f };
        for (int i = 0; i < lengths.Length; ++i)
        {
            Check(c.TrackIndex == i % 3, $"Track {i} expected {i % 3} got {c.TrackIndex}");
            Run(c, lengths[i] - .5f, .5f);
            Check(c.TrackIndex == i % 3, "Still inside the track");
            Run(c, .5f, .5f);
        }
        Check(c.TrackIndex == 2 && c.ChangeCount == 5, "Wrapped through two laps");
    }

    static void PauseHoldsPosition()
    {
        var c = On();
        c.SetPaused(true);
        float at = c.Elapsed;
        Run(c, 50f);
        Near(c.Elapsed, at);
        Check(c.TrackIndex == 0, "No progress while paused");
        Near(c.Gain, 0f);
        Check(!c.Playing && c.Enabled, "Paused is not stopped");
    }

    static void PauseResumeGain()
    {
        var c = On();
        c.SetPaused(true);
        Run(c, .5f);
        float mid = c.Gain;
        Check(mid > 0f && mid < 1f, "Pause eases out");
        c.SetPaused(false);
        Run(c, .25f);
        Check(c.Gain > mid, "Resume rises from where it was");
        Run(c, 2f);
        Near(c.Gain, 1f);
    }

    static void FrameRates()
    {
        foreach (float hz in new[] { 15f, 30f, 60f, 144f })
        {
            var c = new RadioClock(Album, true, .5f);
            int frames = (int)(hz * 40f);
            float dt = 1f / hz;
            for (int i = 0; i < frames; ++i) c.Step(dt);
            // 40 s = 10 + 20 + 10 s into the third track.
            Check(c.TrackIndex == 2, $"{hz} Hz index {c.TrackIndex}");
            Near(c.Elapsed, 10f, .05f);
            Near(c.Gain, 1f);
        }
    }

    static void HugeAndUnevenSteps()
    {
        var c = new RadioClock(Album, true, .5f);
        c.Step(float.MaxValue);   // clamps to one hour = 80 laps of 45 s
        Check(c.TrackIndex == 0 && c.Elapsed < .001f, $"Hour is whole laps {c.TrackIndex} {c.Elapsed}");
        float[] odd = { .001f, 3f, .016f, 7.5f, .2f, 12f };
        double sum = 0;
        var d = new RadioClock(Album, true, .5f);
        foreach (float s in odd) { d.Step(s); sum += s; }
        double m = sum % 45.0;
        int idx = m < 10 ? 0 : m < 30 ? 1 : 2;
        double start = idx == 0 ? 0 : idx == 1 ? 10 : 30;
        Check(d.TrackIndex == idx, "Uneven steps index");
        Near(d.Elapsed, (float)(m - start), .01f);
    }

    static void ManyLoops()
    {
        var c = new RadioClock(Album, true, .75f);
        const int frames = 600000;                      // 10000 s at 60 Hz, about 222 laps
        for (int i = 0; i < frames; ++i)
        {
            c.Step(1f / 60f);
            if (c.Gain < 0f || c.Gain > 1f || c.TrackIndex < 0 || c.TrackIndex > 2 || c.Elapsed < 0f || c.Elapsed > c.TrackDuration)
                throw new Exception("Out of range at frame " + i);
        }
        double m = 10000.0 % 45.0;
        int idx = m < 10 ? 0 : m < 30 ? 1 : 2;
        Check(c.TrackIndex == idx, $"Index after many loops {c.TrackIndex} vs {idx}");
        Check(c.ChangeCount >= 222 * 3, "Counted track changes " + c.ChangeCount);
    }

    static void TrackEndFade()
    {
        var c = new RadioClock(Album, true, 1f);
        Run(c, 9.5f);
        Check(c.Gain > 0f && c.Gain < 1f, "Easing out toward the end of the track");
        float low = c.Gain;
        Run(c, .5f);
        Check(c.TrackIndex == 1 && c.Gain < low, "Next track opens quietly");
        Run(c, .25f);
        Check(c.Gain > 0f, "and rises");
        Run(c, 1.5f);
        Near(c.Gain, 1f);
    }

    static void ShortTracks()
    {
        // A fade longer than a track is limited to half its length.
        var c = new RadioClock(new[] { 1f, 1f }, true, 5f);
        for (int i = 0; i < 400; ++i)
        {
            c.Step(.05f);
            Check(c.Gain >= 0f && c.Gain <= 1f, "Gain range");
            Check(c.TrackIndex == 0 || c.TrackIndex == 1, "Index range");
        }
        var one = new RadioClock(new[] { 2f }, true, .5f);
        Run(one, 5f, .125f);
        Check(one.TrackIndex == 0 && one.ChangeCount == 2, "Single track loops onto itself " + one.ChangeCount);
    }

    static void ZeroFade()
    {
        var c = new RadioClock(Album, true, 0f);
        c.Step(.5f);
        Near(c.Gain, 1f);
        c.Toggle(); c.Step(.016f);
        Near(c.Gain, 0f);
        c.Toggle(); c.Step(.016f);
        Near(c.Gain, 1f);
        c.Next(); c.Step(.016f);
        Check(c.TrackIndex == 1 && c.Elapsed < .1f, "Zero-fade skip is prompt");
    }

    static void InvalidInput()
    {
        Action[] bad = {
            () => new RadioClock(null),
            () => new RadioClock(new float[0]),
            () => new RadioClock(new float[RadioClock.MaxTracks + 1]),
            () => new RadioClock(new[] { 5f, 0f }),
            () => new RadioClock(new[] { 5f, -1f }),
            () => new RadioClock(new[] { float.NaN }),
            () => new RadioClock(new[] { float.PositiveInfinity }),
            () => new RadioClock(Album, false, -1f),
            () => new RadioClock(Album, false, float.NaN),
            () => new RadioClock(Album, false, 1e9f)
        };
        foreach (var make in bad)
        {
            bool threw = false;
            try { make(); } catch (ArgumentException) { threw = true; }
            Check(threw, "Invalid construction must throw");
        }
        var src = new[] { 4f, 4f };
        var c = new RadioClock(src, true, 0f);
        src[0] = 1f;
        Near(c.TrackDuration, 4f);   // the playlist is copied

        foreach (float dt in new[] { 0f, -1f, float.NaN, float.NegativeInfinity })
        {
            c.Step(dt);
            Near(c.Elapsed, 0f);
        }
        c.Step(float.PositiveInfinity);   // clamps rather than poisoning state
        Check(c.TrackIndex < 2 && !float.IsNaN(c.Elapsed) && !float.IsNaN(c.Gain), "Infinite step stays finite");
    }

    static void NoAllocation()
    {
        var c = new RadioClock(Album, true, .75f);
        for (int i = 0; i < 1000; ++i) c.Step(1f / 60f);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 100000; ++i)
        {
            c.Step(1f / 60f);
            if (i % 500 == 0) c.Next();
            if (i % 1700 == 0) c.Toggle();
            if (i % 2300 == 0) c.SetPaused(!c.Paused);
            _ = c.Gain + c.Elapsed + c.TrackIndex;
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Stepping allocates nothing");
    }

    static void ResetState()
    {
        var c = On();
        c.Next(); Run(c, 3f);
        c.Reset();
        Check(c.TrackIndex == 0 && c.Elapsed == 0f && !c.Enabled && c.Gain == 0f, "Reset to off");
        c.Reset(true);
        Check(c.Playing && c.Gain == 0f, "Reset on starts at the top");
        Run(c, 2f);
        Near(c.Gain, 1f);
    }

    // The in-car playlist as CarRadio builds it: imported sample counts over 48 kHz.
    static void FiveTrackAlbum()
    {
        int[] frames = { 3900000, 3473333, 5952000, 4704000, 5376000 };
        var lengths = new float[frames.Length];
        for (int i = 0; i < frames.Length; ++i) lengths[i] = frames[i] / 48000f;
        Near(lengths[4], 112f, 0f);
        var c = new RadioClock(lengths, true, .24f);
        Check(c.TrackCount == 5, "Five tracks");
        // One lap at 60 Hz visits every track once and returns to the start.
        int changes = c.ChangeCount, last = 0, visited = 1;
        for (int i = 0; i < 60 * 488; ++i)
        {
            c.Step(1f / 60f);
            if (c.TrackIndex != last) { Check(c.TrackIndex == (last + 1) % 5, "Album order"); last = c.TrackIndex; ++visited; }
        }
        Check(c.ChangeCount - changes == 5 && c.TrackIndex == 0 && visited == 6, "One lap through five tracks");
        Near(c.Elapsed, 60 * 488 / 60f - 487.61105f, .02f);
        // Skip from track five wraps to track one.
        for (int i = 0; i < 4; ++i) { c.Next(); Run(c, .5f, 1f / 60f); }
        Check(c.TrackIndex == 4, "Skip to track five");
        Near(c.TrackDuration, 112f, 0f);
        c.SetPaused(true); Run(c, 5f, 1f / 60f);
        Check(c.TrackIndex == 4 && c.Gain == 0f, "Pause in track five");
        c.SetPaused(false); Run(c, 111.6f, 1f / 60f);
        Check(c.TrackIndex == 4 && c.Gain < 1f, "Track five fades at its end");
        Run(c, 1f, 1f / 60f);
        Check(c.TrackIndex == 0, "Track five ends into track one");
        c.Next(); c.Next(); c.Next(); c.Next(); c.Next();
        Run(c, 1f, 1f / 60f);
        Check(c.TrackIndex == 0, "Five skips make a lap");
    }
}
