using System;
using System.Collections.Generic;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// Records the GT pose each rendered frame and resamples it on a fixed 1/60 s
// clock, so runs at 30, 60, 120 and 144 Hz can be compared directly.
sealed class FeelTrace
{
    public struct Frame
    {
        public float T, S, X, Z, Heave, C0, C1, C2, C3, Pitch, Roll, Yaw, Steer, Speed, Bump, Impact, Lateral;
        public string Street;
    }

    public readonly List<Frame> Frames = new();
    public const float Grid = 1f / 60f;

    public void Add(Frame f) => Frames.Add(f);

    Frame At(float t)
    {
        int lo = 0, hi = Frames.Count - 1;
        while (hi - lo > 1) { int mid = (lo + hi) / 2; if (Frames[mid].T <= t) lo = mid; else hi = mid; }
        var a = Frames[lo]; var b = Frames[hi];
        float u = b.T > a.T ? Math.Clamp((t - a.T) / (b.T - a.T), 0, 1) : 0;
        static float L(float x, float y, float u) => x + (y - x) * u;
        static float A(float x, float y, float u) => x + (float)Math.IEEERemainder(y - x, 360) * u;
        return new Frame
        {
            T = t, S = L(a.S, b.S, u), X = L(a.X, b.X, u), Z = L(a.Z, b.Z, u), Heave = L(a.Heave, b.Heave, u), C0 = L(a.C0, b.C0, u), C1 = L(a.C1, b.C1, u), C2 = L(a.C2, b.C2, u), C3 = L(a.C3, b.C3, u),
            Pitch = L(a.Pitch, b.Pitch, u), Roll = L(a.Roll, b.Roll, u), Yaw = A(a.Yaw, b.Yaw, u),
            Steer = L(a.Steer, b.Steer, u), Speed = L(a.Speed, b.Speed, u), Bump = Max(a.Bump, b.Bump),
            Impact = Max(a.Impact, b.Impact), Lateral = L(a.Lateral, b.Lateral, u), Street = a.Street,
        };
    }

    public sealed class Sample
    {
        public Frame F;
        public float Vertical;   // body vertical acceleration, m/s² (gravity excluded)
        public float Corner;     // largest vertical acceleration at a body corner above a wheel, m/s²
        public float PitchRate, RollRate, YawAccel, SteerRate; // deg/s, deg/s, deg/s², deg/s
    }

    public List<Sample> Resample()
    {
        var grid = new List<Frame>();
        float end = Frames[^1].T;
        for (float t = Frames[0].T; t <= end; t += Grid) grid.Add(At(t));
        var result = new List<Sample>();
        for (int i = 2; i < grid.Count - 2; ++i)
        {
            var p = grid[i - 1]; var c = grid[i]; var n = grid[i + 1];
            float yawRateA = (float)Math.IEEERemainder(c.Yaw - p.Yaw, 360) / Grid;
            float yawRateB = (float)Math.IEEERemainder(n.Yaw - c.Yaw, 360) / Grid;
            result.Add(new Sample
            {
                F = c,
                Vertical = (n.Heave - 2 * c.Heave + p.Heave) / (Grid * Grid),
                Corner = Max(Max(Abs(n.C0 - 2 * c.C0 + p.C0), Abs(n.C1 - 2 * c.C1 + p.C1)),
                             Max(Abs(n.C2 - 2 * c.C2 + p.C2), Abs(n.C3 - 2 * c.C3 + p.C3))) / (Grid * Grid),
                PitchRate = (n.Pitch - p.Pitch) / (2 * Grid),
                RollRate = (n.Roll - p.Roll) / (2 * Grid),
                YawAccel = (yawRateB - yawRateA) / Grid,
                SteerRate = (n.Steer - p.Steer) / (2 * Grid),
            });
        }
        return result;
    }
}

readonly struct Jolt
{
    public readonly float S, X, Z, Yaw, Speed, Vertical, PitchRate, RollRate, YawAccel;
    public readonly string Street, Run;
    public Jolt(FeelTrace.Sample p, string run)
    {
        S = p.F.S; X = p.F.X; Z = p.F.Z; Yaw = p.F.Yaw; Speed = Abs(p.F.Speed) * 3.6f; Vertical = p.Vertical;
        PitchRate = p.PitchRate; RollRate = p.RollRate; YawAccel = p.YawAccel; Street = p.F.Street; Run = run;
    }
    // One scalar for ranking. 1.0 is roughly "noticeable": 3 m/s² vertical,
    // 20 °/s of pitch or roll, or 400 °/s² of yaw acceleration.
    public float Score => Max(Max(Abs(Vertical) / 3f, Abs(PitchRate) / 20f), Max(Abs(RollRate) / 20f, Abs(YawAccel) / 400f));
}

static class Jolts
{
    // Local maxima above the noticeable threshold, at least 4 m apart.
    public static List<Jolt> Find(List<FeelTrace.Sample> samples, string run, float threshold = 1f)
    {
        var found = new List<Jolt>();
        for (int i = 0; i < samples.Count; ++i)
        {
            var j = new Jolt(samples[i], run);
            if (j.Score < threshold) continue;
            bool peak = true;
            for (int k = Math.Max(0, i - 15); k < Math.Min(samples.Count, i + 16) && peak; ++k)
                if (k != i && new Jolt(samples[k], run).Score > j.Score) peak = false;
            if (!peak) continue;
            if (found.Count > 0 && Abs(found[^1].S - j.S) < 4f)
            {
                if (found[^1].Score < j.Score) found[^1] = j;
                continue;
            }
            found.Add(j);
        }
        return found;
    }
}
