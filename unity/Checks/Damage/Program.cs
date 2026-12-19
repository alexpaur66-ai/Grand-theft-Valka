using System;
using System.Diagnostics;
using PragueDrive;

static class Program
{
    static int Main()
    {
        Action[] tests = {
            DentsATestPanel, BelowThresholdAndBadInput, FalloffIsSmooth, CapsTravel, NoSpikes, NormalsTiltIntoTheDent,
            DeterministicForAFixedImpulseList, ResetRestoresRest, NoAllocationsAfterFirstDent, AimFrontSideAndSlow, CostOfALargeBody
        };
        int failed = 0;
        foreach (var test in tests)
        {
            try { test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} damage checks passed");
        return failed == 0 ? 0 : 1;
    }

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    // A flat panel in the x, y plane, outward normal +z, with n x n vertices spanning 2 m.
    const int N = 81;
    const float Span = 2f, Step = Span / (N - 1);
    static DentModel Panel()
    {
        var p = new float[N * N * 3];
        var nrm = new float[N * N * 3];
        for (int j = 0; j < N; j++)
        for (int i = 0; i < N; i++)
        {
            int k = (j * N + i) * 3;
            p[k] = -1f + i * Step; p[k + 1] = -1f + j * Step; p[k + 2] = 0;
            nrm[k + 2] = 1;
        }
        return new DentModel(p, nrm);
    }
    static int At(int i, int j) => (j * N + i) * 3;
    static float Depth(DentModel m, int i, int j) => -m.Positions[At(i, j) + 2];

    static void DentsATestPanel()
    {
        var m = Panel();
        int moved = m.Apply(0, 0, 0, 0, 0, -1, 1f);
        Check(moved > 0, "a hard hit moves vertices");
        float centre = Depth(m, N / 2, N / 2);
        Check(Math.Abs(centre - DentModel.MaxDepth) < 1e-4f, "centre depth " + centre + " should be MaxDepth " + DentModel.MaxDepth);
        Check(Depth(m, 0, 0) == 0, "far corner untouched");
        Check(m.Dents == 1, "one dent counted");
        Console.WriteLine($"      hard hit: {moved} of {m.VertexCount} vertices moved, centre depth {centre * 1000:F0} mm");
    }

    static void BelowThresholdAndBadInput()
    {
        var m = Panel();
        Check(m.Apply(0, 0, 0, 0, 0, -1, DentModel.MinImpact - .01f) == 0, "soft hit does nothing");
        Check(m.Apply(0, 0, 0, 0, 0, -1, float.NaN) == 0, "NaN impact");
        Check(m.Apply(float.NaN, 0, 0, 0, 0, -1, 1) == 0, "NaN point");
        Check(m.Apply(0, 0, 0, 0, 0, 0, 1) == 0, "zero direction");
        Check(m.Apply(0, 0, 0, 0, 0, -1, float.PositiveInfinity) == 0, "infinite impact");
        Check(m.Dents == 0 && m.MaxDisplacement() == 0, "nothing changed");
        float threshold = m.Apply(0, 0, 0, 0, 0, -1, DentModel.MinImpact);
        Check(threshold > 0, "exactly the threshold dents");
        Check(Math.Abs(Depth(m, N / 2, N / 2) - DentModel.MinDepth) < 1e-4f, "threshold depth is MinDepth");
    }

    static void FalloffIsSmooth()
    {
        var m = Panel();
        m.Apply(0, 0, 0, 0, 0, -1, 1f);
        float prev = float.MaxValue;
        for (int i = N / 2; i < N; i++)
        {
            float d = Depth(m, i, N / 2);
            Check(d <= prev + 1e-6f, "depth grows towards the edge at column " + i);
            prev = d;
        }
        Check(Depth(m, N / 2 + (int)(DentModel.MaxRadius / Step) + 1, N / 2) == 0, "nothing beyond the radius");
    }

    static void CapsTravel()
    {
        var m = Panel();
        for (int hit = 0; hit < 300; hit++) m.Apply(0, 0, 0, 0, 0, -1, 1f);
        float max = m.MaxDisplacement();
        Check(max <= DentModel.MaxTravel + 1e-5f, "travel " + max + " exceeds cap");
        Check(max >= DentModel.MaxTravel - 1e-4f, "300 hits reach the cap");
        // Hits from two directions at once also respect it.
        for (int hit = 0; hit < 300; hit++) m.Apply(.1f, 0, 0, hit % 2 == 0 ? -1 : 0, 0, hit % 2 == 0 ? 0 : -1, 1f);
        Check(m.MaxDisplacement() <= DentModel.MaxTravel + 1e-5f, "mixed directions respect the cap");
        Console.WriteLine($"      cap: {DentModel.MaxTravel * 1000:F0} mm per vertex; reached {max * 1000:F1} mm after 300 hits");
    }

    static void NoSpikes()
    {
        var m = Panel();
        float worst = 0;
        for (int hit = 0; hit < 40; hit++)
        {
            m.Apply((hit % 5 - 2) * .15f, 0, 0, 0, 0, -1, hit % 2 == 0 ? 1f : .5f);
            for (int j = 0; j < N; j++)
            for (int i = 0; i + 1 < N; i++)
                worst = Math.Max(worst, Math.Abs(Depth(m, i + 1, j) - Depth(m, i, j)) / Step);
        }
        float one = 0;
        var s = Panel();
        s.Apply(0, 0, 0, 0, 0, -1, 1f);
        for (int i = 0; i + 1 < N; i++) one = Math.Max(one, Math.Abs(Depth(s, i + 1, N / 2) - Depth(s, i, N / 2)) / Step);
        Check(one <= DentModel.MaxSlopePerHit * 1.02f, "single hit slope " + one + " over " + DentModel.MaxSlopePerHit);
        Check(worst <= .5f, "stacked slope " + worst + " is a spike");
        Console.WriteLine($"      steepest slope: one hit {one:F2} (limit {DentModel.MaxSlopePerHit:F2}), 40 mixed hits {worst:F2}");
    }

    static void NormalsTiltIntoTheDent()
    {
        var m = Panel();
        m.Apply(0, 0, 0, 0, 0, -1, 1f);
        int rim = N / 2 + (int)(DentModel.MaxRadius * .5f / Step);
        int k = At(rim, N / 2);
        Check(m.Normals[k] < -.01f, "rim normal tilts towards the centre (x " + m.Normals[k] + ")");
        Check(m.Normals[At(0, 0) + 2] == 1f, "far normal untouched");
        for (int i = 0; i < m.Normals.Length; i += 3)
        {
            float l = (float)Math.Sqrt(m.Normals[i] * m.Normals[i] + m.Normals[i + 1] * m.Normals[i + 1] + m.Normals[i + 2] * m.Normals[i + 2]);
            Check(Math.Abs(l - 1f) < 1e-4f, "unit length at " + i);
        }
        var bare = new DentModel(new float[] { 0, 0, 0, .1f, 0, 0 });
        Check(bare.Normals == null && bare.Apply(0, 0, 0, 0, 0, -1, 1) > 0, "a mesh without normals still dents");
    }

    static void DeterministicForAFixedImpulseList()
    {
        (float, float, float, float, float, float)[] list = {
            (0, 0, 0, 0, 0, -1), (.3f, .1f, 0, 0, 0, -1), (-.4f, .2f, 0, 1, 0, 0), (.1f, -.3f, .05f, 0, .2f, -1), (0, 0, 0, 0, 0, -1)
        };
        float[] impacts = { 1f, .6f, .3f, .9f, .25f };
        DentModel Run()
        {
            var m = Panel();
            for (int i = 0; i < list.Length; i++)
            {
                var h = list[i];
                m.Apply(h.Item1, h.Item2, h.Item3, h.Item4, h.Item5, h.Item6, impacts[i]);
            }
            return m;
        }
        var a = Run();
        var b = Run();
        for (int i = 0; i < a.Positions.Length; i++)
            Check(BitConverter.SingleToInt32Bits(a.Positions[i]) == BitConverter.SingleToInt32Bits(b.Positions[i]), "position " + i + " differs between runs");
        for (int i = 0; i < a.Normals.Length; i++)
            Check(BitConverter.SingleToInt32Bits(a.Normals[i]) == BitConverter.SingleToInt32Bits(b.Normals[i]), "normal " + i + " differs between runs");
        Check(a.Dents == b.Dents && a.Dents == 5, "five dents counted");
    }

    static void ResetRestoresRest()
    {
        var m = Panel();
        var fresh = Panel();
        for (int i = 0; i < 20; i++) m.Apply(0, 0, 0, 0, 0, -1, 1f);
        Check(m.MaxDisplacement() > 0, "dented first");
        m.Reset();
        for (int i = 0; i < m.Positions.Length; i++)
        {
            Check(m.Positions[i] == fresh.Positions[i], "position restored " + i);
            Check(m.Normals[i] == fresh.Normals[i], "normal restored " + i);
        }
        Check(m.Dents == 0, "dent count cleared");
    }

    static void NoAllocationsAfterFirstDent()
    {
        var m = Panel();
        m.Apply(0, 0, 0, 0, 0, -1, 1f); // first dent
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 2000; i++) m.Apply((i % 7 - 3) * .1f, 0, 0, 0, 0, -1, .4f + (i % 6) * .1f);
        m.Reset();
        for (int i = 0; i < 100; i++) m.Apply(0, 0, 0, 0, 0, -1, 1f);
        long grew = GC.GetAllocatedBytesForCurrentThread() - before;
        Check(grew == 0, "allocated " + grew + " bytes in 2100 hits and a reset");
    }

    static void AimFrontSideAndSlow()
    {
        // Body 1.8 m wide, 4.2 m long, 1.3 m high.
        bool Aim(float r, float f, out float px, out float pz, out float dx, out float dz)
        {
            bool ok = DentAim.Aim(r, f, -.9f, .9f, 0, 1.3f, -2.1f, 2.1f, out px, out float py, out pz, out dx, out float dy, out dz);
            if (ok) Check(py == .65f && dy == 0, "waist height, level push");
            return ok;
        }
        Check(Aim(0, 8, out float px, out float pz, out float dx, out float dz), "front hit aims");
        Check(Math.Abs(px) < 1e-5f && Math.Abs(pz - 2.1f) < 1e-5f && dz == -1 && dx == 0, "front face pushed back");
        Check(Aim(0, -5, out px, out pz, out dx, out dz) && pz == -2.1f && dz == 1, "reversing into a wall pushes the rear in");
        Check(Aim(4, 0, out px, out pz, out dx, out dz) && px == .9f && dx == -1, "sliding right dents the right side");
        Check(Aim(-4, .5f, out px, out pz, out dx, out dz) && px == -.9f && dx == 1, "sliding left dents the left side");
        Check(Aim(4, 4, out px, out pz, out dx, out dz) && Math.Abs(px - .9f) < 1e-5f && Math.Abs(pz - .9f) < 1e-5f && dx == -1, "diagonal hits the side first");
        Check(!Aim(.2f, .3f, out _, out _, out _, out _), "too slow to aim");
        Check(!DentAim.Aim(float.NaN, 5, -1, 1, 0, 1, -2, 2, out _, out _, out _, out _, out _, out _), "NaN velocity");
        Check(!DentAim.Aim(0, 5, 0, 0, 0, 1, -2, 2, out _, out _, out _, out _, out _, out _), "empty bounds");
    }

    // Informational, with a loose guard: a body of about 40,000 vertices.
    static void CostOfALargeBody()
    {
        const int V = 40000;
        var rnd = new Random(1);
        var p = new float[V * 3];
        var nrm = new float[V * 3];
        for (int i = 0; i < V; i++)
        {
            p[i * 3] = (float)(rnd.NextDouble() * 1.8 - .9);
            p[i * 3 + 1] = (float)(rnd.NextDouble() * 1.3);
            p[i * 3 + 2] = (float)(rnd.NextDouble() * 4.2 - 2.1);
            nrm[i * 3 + 1] = 1;
        }
        var m = new DentModel(p, nrm);
        m.Apply(0, .6f, 2.1f, 0, 0, -1, 1f); // warm up
        var clock = Stopwatch.StartNew();
        const int Hits = 200;
        for (int i = 0; i < Hits; i++) m.Apply(0, .6f, 2.1f, 0, 0, -1, 1f);
        double ms = clock.Elapsed.TotalMilliseconds / Hits;
        Check(ms < 5, "one hit on 40,000 vertices took " + ms + " ms");
        Console.WriteLine($"      one hit on {V} vertices: {ms:F3} ms (release build, this machine; not a game measurement)");
    }
}
