using System;
using System.Numerics;
using PragueDrive;

static class Program
{
    const float Dt = 1f / 60f;

    static int Main()
    {
        Action[] tests = {
            StraightSkid, BelowThresholdAndSurfaces, Stationary, SharpSteering, Reversing,
            JumpNoBridge, HitchAndBadInput, ResetAndBreak, RingWrap, Fade, GrassAndKerbTransitions,
            PerTyreSurface, CobbleWeaker, CurveJoins, WindingBothDirections, ReversalFresh, InvalidDt, FrameRates, DeterministicAndBounded, NoSteadyStateAllocation
        };
        int failed = 0;
        foreach (var test in tests)
        {
            try { test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} skid checks passed");
        return failed == 0 ? 0 : 1;
    }

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    static void Near(float actual, float wanted, float tolerance = .001f) =>
        Check(Math.Abs(actual - wanted) <= tolerance, $"Expected {wanted} +/- {tolerance}, received {actual}");

    static bool Finite(Vector3 v) => float.IsFinite(v.X) && float.IsFinite(v.Y) && float.IsFinite(v.Z);

    // Car with its rear axle centred on (x, z), heading along +Z when yaw = 0.
    static void Feed(SkidTrail t, float x, float z, float yaw, SkidSurface s = SkidSurface.Asphalt,
        float slip = .8f, float dt = Dt)
    {
        var right = new Vector3(MathF.Cos(yaw), 0, -MathF.Sin(yaw)) * .8f;
        var c = new Vector3(x, 0, z);
        t.Update(dt, c - right, c + right, s, slip);
    }

    static void Straight(SkidTrail t, float x, float z0, float z1, float step, SkidSurface s = SkidSurface.Asphalt, float slip = .8f)
    {
        for (float z = z0; z <= z1 + 1e-4f; z += step) Feed(t, x, z, 0, s, slip);
    }

    static void CheckAll(SkidTrail t)
    {
        for (int i = 0; i < t.Count; i++)
        {
            var s = t[i];
            Check(Finite(s.StartLeft) && Finite(s.StartRight) && Finite(s.EndLeft) && Finite(s.EndRight), "Non-finite vertex");
            Check(s.Opacity >= 0 && s.Opacity <= 1 && s.Age >= 0, "Opacity or age out of range");
        }
    }

    static void StraightSkid()
    {
        var t = new SkidTrail();
        Straight(t, 0, 0, 10, .2f);
        Check(t.Count > 80 && t.Count < 110, "Expected two ribbons, got " + t.Count);
        var s = t[0];
        Near((s.StartRight - s.StartLeft).Length(), .22f, .002f);
        Near(s.StartRight.X - s.StartLeft.X, .22f, .002f);
        Check(s.EndLeft.Z > s.StartLeft.Z, "Segment should run forward");
        Check(s.Opacity > .5f && s.Opacity <= 1f && s.Age >= 0, "Fresh mark should be strong");
        int left = 0, right = 0;
        for (int i = 0; i < t.Count; i++) { if (t[i].Tyre == 0) left++; else right++; }
        Check(left == right, "Both tyres should mark equally");
        CheckAll(t);
    }

    static void BelowThresholdAndSurfaces()
    {
        var t = new SkidTrail();
        Straight(t, 0, 0, 10, .2f, slip: .2f);
        Check(t.Count == 0, "Low slip must not mark");
        foreach (var s in new[] { SkidSurface.Grass, SkidSurface.Kerb, SkidSurface.Other })
        {
            Straight(t, 0, 0, 10, .2f, s);
            Check(t.Count == 0, s + " must not take a mark");
        }
    }

    static void Stationary()
    {
        var t = new SkidTrail();
        for (int i = 0; i < 600; i++) Feed(t, 3, 4, 0, slip: 1f); // wheelspin on the spot
        Check(t.Count == 0, "Stationary tyres left marks");
        for (int i = 0; i < 600; i++) Feed(t, 3, 4 + i * .0004f, 0, slip: 1f); // 2.4 cm/s creep
        Check(t.Count <= 8, "Creep produced a dense scribble: " + t.Count);
        var before = t.Count;
        for (int i = 0; i < 100; i++) t.Update(0f, Vector3.Zero, Vector3.One, SkidSurface.Asphalt, 1f); // paused
        Check(t.Count == before, "Paused update changed the trail");
    }

    static void SharpSteering()
    {
        var t = new SkidTrail();
        // Quarter circle of radius 4 m at 10 m/s, then a hairpin: a full half-turn in 0.3 s.
        float x = 0, z = 0, yaw = 0;
        for (int i = 0; i < 120; i++)
        {
            yaw += (i < 60 ? 1.5f : 6f) * Dt * (i < 60 ? 1 : -1);
            x += MathF.Sin(yaw) * 10 * Dt; z += MathF.Cos(yaw) * 10 * Dt;
            Feed(t, x, z, yaw);
        }
        Check(t.Count > 100, "Cornering should mark: " + t.Count);
        CheckAll(t);
        for (int i = 0; i < t.Count; i++)
        {
            var s = t[i];
            Near((s.EndRight - s.EndLeft).Length(), .22f, .003f);
            Near((s.StartRight - s.StartLeft).Length(), .22f, .003f);
            // Each quad stays a strip: its edges are as long as the travel and not twisted.
            var along1 = s.EndLeft - s.StartLeft; var along2 = s.EndRight - s.StartRight;
            Check(Vector3.Dot(along1, along2) > 0, "Twisted quad");
        }
    }

    static void CheckUp(SkidSegment s)
    {
        var n1 = Vector3.Cross(s.EndLeft - s.StartLeft, s.StartRight - s.StartLeft);
        var n2 = Vector3.Cross(s.EndLeft - s.StartRight, s.EndRight - s.StartRight);
        Check(n1.Y > 0 && n2.Y > 0, "Triangle normal not facing up");
    }

    static void Reversing()
    {
        var fwd = new SkidTrail(); var rev = new SkidTrail();
        Straight(fwd, 0, 0, 5, .2f);
        for (float z = 5; z >= -1e-4f; z -= .2f) Feed(rev, 0, z, 0);
        Check(rev.Count > 40, "Reversing should mark");
        // Left/Right follow the direction of travel, so the triangle normals face
        // up for forward and reverse alike.
        for (int i = 0; i < rev.Count; i++)
        {
            var s = rev[i];
            Check(s.EndLeft.Z < s.StartLeft.Z, "Reverse segment should run backwards");
            Check(s.StartRight.X < s.StartLeft.X, "Reverse left/right should follow travel");
            CheckUp(s);
        }
        for (int i = 0; i < fwd.Count; i++)
        {
            Check(fwd[i].StartRight.X > fwd[i].StartLeft.X, "Forward winding");
            CheckUp(fwd[i]);
        }
        // Forward then reverse in one trail: no gap, no NaN.
        var both = new SkidTrail();
        Straight(both, 0, 0, 5, .2f);
        for (float z = 5; z >= 0; z -= .2f) Feed(both, 0, z, 0);
        CheckAll(both);
        Check(both.Count > fwd.Count + 40, "Cusp lost segments");
    }

    static float SignedArea(SkidSegment s)
    {
        // Quad StartLeft, EndLeft, EndRight, StartRight, shoelace in the XZ plane.
        var p = new[] { s.StartLeft, s.EndLeft, s.EndRight, s.StartRight };
        float a = 0;
        for (int i = 0; i < 4; i++) { var u = p[i]; var v = p[(i + 1) % 4]; a += u.X * v.Z - v.X * u.Z; }
        return a / 2f;
    }

    static void Drive(SkidTrail t, float radius, float speed, int steps, float start = 0, float direction = 1)
    {
        // Circle of the given radius; the car moves with direction +1 or -1 along it.
        float w = speed / radius * direction;
        for (int i = 0; i <= steps; i++)
        {
            float a = start + w * i * Dt;
            Feed(t, radius * (1 - MathF.Cos(a)), radius * MathF.Sin(a), 0);
        }
    }

    static void CurveJoins()
    {
        foreach (float radius in new[] { 3f, 8f, 40f })
        {
            var t = new SkidTrail(capacity: 2048);
            Drive(t, radius, 8f, 150);
            int joins = 0;
            for (int tyre = 0; tyre < 2; tyre++)
            {
                bool have = false; SkidSegment prev = default;
                for (int i = 0; i < t.Count; i++)
                {
                    var s = t[i];
                    if (s.Tyre != tyre) continue;
                    if (have)
                    {
                        Check(s.StartLeft == prev.EndLeft && s.StartRight == prev.EndRight,
                            $"Gap between marks at tyre {tyre} segment {i}, radius {radius}");
                        joins++;
                    }
                    Near((s.EndRight - s.EndLeft).Length(), .22f, .003f);
                    Near((s.StartRight - s.StartLeft).Length(), .22f, .003f);
                    prev = s; have = true;
                }
            }
            Check(joins > 100, "Expected many joins, got " + joins);
            CheckAll(t);
        }
    }

    static void WindingBothDirections()
    {
        // Signed area keeps one sign forward, reverse and on a curve, and every
        // quad faces up.
        float sign = 0;
        foreach (int dir in new[] { 1, -1 })
        foreach (bool curve in new[] { false, true })
        {
            var t = new SkidTrail(capacity: 2048);
            if (curve)
            {
                var yawFix = dir;
                // Travel along a circle forward or backward (car yaw irrelevant to the marks).
                float r = 6, w = 8f / r * dir;
                float a0 = dir > 0 ? 0 : 1.2f;
                for (int i = 0; i <= 100; i++) { float a = a0 + w * i * Dt; Feed(t, r * (1 - MathF.Cos(a)), r * MathF.Sin(a), 0); }
            }
            else
            {
                if (dir > 0) Straight(t, 0, 0, 5, .2f);
                else for (float z = 5; z >= -1e-4f; z -= .2f) Feed(t, 0, z, 0);
            }
            Check(t.Count > 20, "Setup produced too few marks");
            for (int i = 0; i < t.Count; i++)
            {
                float area = SignedArea(t[i]);
                if (sign == 0) sign = Math.Sign(area);
                Check(Math.Sign(area) == sign && Math.Abs(area) > 1e-5f, $"Signed area {area} flips (dir {dir}, curve {curve})");
                CheckUp(t[i]);
            }
        }
    }

    static void ReversalFresh()
    {
        var t = new SkidTrail();
        Straight(t, 0, 0, 3, .2f);
        int before = t.Count;
        // Drive straight back: the first reverse step starts fresh, nothing is drawn for it.
        Feed(t, 0, 2.8f, 0);
        Check(t.Count == before, "Reversal step should not draw: " + (t.Count - before));
        Feed(t, 0, 2.6f, 0);
        Check(t.Count == before + 2, "Marking resumes after the reversal");
        var u = t[t.Count - 1];
        Check(u.StartLeft.Z < 2.9f && u.StartLeft.Z > 2.7f, "Reverse ribbon starts at the cusp, not the old anchor");
        Check(Vector3.Distance(u.StartLeft, u.EndLeft) < .3f, "Reverse segment has a spike");
        // Teleport and a spike-free check over the whole trail.
        Feed(t, 200, 2.4f, 0); Feed(t, 200, 2.6f, 0); Feed(t, 200, 2.8f, 0);
        for (int i = 0; i < t.Count; i++)
        {
            var s = t[i];
            Check((s.EndLeft - s.StartLeft).Length() < .5f && (s.EndRight - s.StartRight).Length() < .5f, "Spike or bridge at " + i);
            Near((s.EndRight - s.EndLeft).Length(), .22f, .003f);
            Near((s.StartRight - s.StartLeft).Length(), .22f, .003f);
        }
        Check(t[t.Count - 1].StartLeft.X > 199f, "Teleported ribbon should start at the new place");
        // A right-angle-plus turn also starts fresh.
        var v = new SkidTrail();
        Feed(v, 0, 0, 0); Feed(v, 0, .2f, 0); Feed(v, 0, .4f, 0);
        int n = v.Count;
        Feed(v, 0, .2f, 0);
        Check(v.Count == n, "Sharp fold must not draw");
        CheckAll(v);
    }

    static void InvalidDt()
    {
        var t = new SkidTrail();
        Straight(t, 0, 0, 2, .2f);
        int n = t.Count;
        float opacity = t[0].Opacity;
        foreach (float dt in new[] { float.PositiveInfinity, float.NegativeInfinity, float.NaN, -1f, 0f })
        {
            Feed(t, 0, 2.2f, 0, dt: dt);
            Check(t.Count == n, "Invalid dt " + dt + " changed the trail");
        }
        Feed(t, 0, 2.2f, 0);
        Check(t.Count == n + 2, "Valid step after bad dt should draw");
        for (int i = 0; i < t.Count; i++)
            Check(float.IsFinite(t[i].Opacity) && float.IsFinite(t[i].Age) && t[i].Opacity >= 0 && t[i].Opacity <= 1, "Non-finite opacity or age");
        Check(t[0].Opacity > 0 && t[0].Opacity <= opacity, "Marks must still fade normally");
    }

    static void JumpNoBridge()
    {
        var t = new SkidTrail();
        Straight(t, 0, 0, 3, .2f);
        int before = t.Count;
        Straight(t, 500, 0, 3, .2f); // teleport 500 m east in one step
        Check(t.Count > before, "Marks should resume after the jump");
        for (int i = 0; i < t.Count; i++)
        {
            var s = t[i];
            Check(Math.Abs(s.EndLeft.X - s.StartLeft.X) < .01f && (s.EndLeft - s.StartLeft).Length() <= t.MaxStep, "Bridged a jump");
        }
        // Jump exactly over MaxStep, and just under it.
        var u = new SkidTrail();
        Feed(u, 0, 0, 0); Feed(u, 0, 4.5f, 0); Feed(u, 0, 4.7f, 0);
        Check(u.Count == 2 && u[0].Tyre == 0 && u[0].EndLeft.Z < 5f && u[0].StartLeft.Z > 4.4f, "Mark began only after the jump");
        var v = new SkidTrail();
        Feed(v, 0, 0, 0); Feed(v, 0, 3.9f, 0);
        Check(v.Count == 2, "Step under MaxStep should mark");
    }

    static void HitchAndBadInput()
    {
        var t = new SkidTrail();
        Straight(t, 0, 0, 2, .2f);
        int n = t.Count;
        Feed(t, 0, 2.1f, 0, dt: .5f);   // hitch
        Feed(t, 0, 2.3f, 0);           // restarts anchor only
        Check(t.Count == n, "A hitch must not draw");
        Feed(t, 0, 2.5f, 0);
        Check(t.Count == n + 2, "Marking resumes after hitch");
        var bad = new Vector3(float.NaN, 0, 0);
        t.Update(Dt, bad, bad, SkidSurface.Asphalt, .9f);
        t.Update(Dt, Vector3.Zero, Vector3.UnitX, SkidSurface.Asphalt, float.NaN);
        Feed(t, 0, 2.7f, 0);
        Check(t.Count == n + 2, "NaN input must break and not draw");
        CheckAll(t);
    }

    static void ResetAndBreak()
    {
        var t = new SkidTrail();
        Straight(t, 0, 0, 5, .2f);
        Check(t.Count > 0, "setup");
        t.Reset();
        Check(t.Count == 0, "Reset keeps marks");
        Feed(t, 100, 100, 0); // first step after reset only anchors
        Check(t.Count == 0, "Reset must not connect to the old anchor");
        Feed(t, 100, 100.2f, 0);
        Check(t.Count == 2 && t[0].Age == 0, "Clock should restart");
        int n = t.Count;
        t.Break();
        Feed(t, 100, 100.4f, 0); // re-anchors
        Check(t.Count == n, "Break leaves marks but ends ribbons");
        Feed(t, 100, 100.6f, 0);
        Check(t.Count == n + 2, "Marking resumes after Break");
    }

    static void RingWrap()
    {
        var t = new SkidTrail(capacity: 10, lifetime: 100);
        Straight(t, 0, 0, 20, .2f); // about 200 segments, far above capacity
        Check(t.Count == 10 && t.Capacity == 10, "Ring must stay full at capacity");
        float last = -1;
        for (int i = 0; i < t.Count; i++)
        {
            Check(t[i].Age >= 0, "age");
            Check(i == 0 || t[i].Age <= t[i - 1].Age + 1e-5f, "Not ordered oldest first");
            Check(t[i].EndLeft.Z >= last - 1e-4f || t[i].Tyre != 0, "Spatial order lost");
        }
        Check(t[t.Count - 1].EndLeft.Z > 19f, "Newest mark should be at the end of the run");
        Check(t[0].EndLeft.Z > 18f, "Oldest must be recent after wrap: " + t[0].EndLeft.Z);
        var buffer = new SkidSegment[4];
        Check(t.CopyTo(buffer) == 4, "CopyTo clipped length");
        Check(buffer[3].Age == t[3].Age, "CopyTo order");
        Check(t.CopyTo(new SkidSegment[32]) == 10, "CopyTo count");
        try { _ = t[10]; Check(false, "Index past count"); } catch (ArgumentOutOfRangeException) { }
    }

    static void Fade()
    {
        var t = new SkidTrail(lifetime: 2f);
        Feed(t, 0, 0, 0); Feed(t, 0, .5f, 0);
        Near(t[0].Age, 0);
        float fresh = t[0].Opacity;
        for (int i = 0; i < 60; i++) t.Update(Dt, new Vector3(-9, 0, 0), new Vector3(9, 0, 0), SkidSurface.Grass, 0f);
        Near(t[0].Age, 1f, .02f);
        Near(t[0].Opacity, fresh * .5f, .02f);
        for (int i = 0; i < 70; i++) t.Update(Dt, new Vector3(-9, 0, 0), new Vector3(9, 0, 0), SkidSurface.Grass, 0f);
        Check(t.Count == 0, "Expired marks should be removed");
        // Harder slip is darker.
        var a = new SkidTrail(); var b = new SkidTrail();
        Feed(a, 0, 0, 0, slip: .5f); Feed(a, 0, .5f, 0, slip: .5f);
        Feed(b, 0, 0, 0, slip: 1f); Feed(b, 0, .5f, 0, slip: 1f);
        Check(b[0].Opacity > a[0].Opacity && a[0].Opacity > 0, "Opacity should follow slip");
        Near(b[0].Opacity, 1f);
    }

    static void GrassAndKerbTransitions()
    {
        foreach (var off in new[] { SkidSurface.Grass, SkidSurface.Kerb })
        {
            var t = new SkidTrail();
            Straight(t, 0, 0, 2, .2f);                  // asphalt
            int onRoad = t.Count;
            Straight(t, 0, 2.2f, 4, .2f, off);          // off the road
            Check(t.Count == onRoad, off + " must not extend the ribbon");
            // Back on the asphalt: the first step anchors, so nothing joins the old ribbon.
            Feed(t, 0, 4.2f, 0);
            Check(t.Count == onRoad, "No segment across " + off);
            Feed(t, 0, 4.4f, 0);
            Check(t.Count == onRoad + 2, "Marking resumes on asphalt");
            for (int i = onRoad; i < t.Count; i++) Check(t[i].StartLeft.Z >= 4.19f, "Bridged " + off);
        }
    }

    static void PerTyreSurface()
    {
        var t = new SkidTrail();
        var c = new Vector3(0, 0, 0);
        for (int i = 0; i < 20; i++)
        {
            var p = c + new Vector3(0, 0, i * .2f);
            t.Update(Dt, p - Vector3.UnitX * .8f, p + Vector3.UnitX * .8f, SkidSurface.Asphalt, SkidSurface.Grass, .9f);
        }
        Check(t.Count > 10, "Left tyre on asphalt should mark");
        for (int i = 0; i < t.Count; i++) Check(t[i].Tyre == 0, "Right tyre on grass must not mark");
    }

    static void CobbleWeaker()
    {
        var a = new SkidTrail(); var c = new SkidTrail();
        Straight(a, 0, 0, 1, .2f, SkidSurface.Asphalt);
        Straight(c, 0, 0, 1, .2f, SkidSurface.Cobble);
        Check(c.Count > 0 && c[0].Surface == SkidSurface.Cobble, "Cobbles take a mark");
        Check(c[0].Opacity < a[0].Opacity && c[0].Opacity > 0, "Cobble mark should be fainter");
        // Asphalt to cobble keeps one ribbon.
        var m = new SkidTrail();
        Straight(m, 0, 0, 2, .2f, SkidSurface.Asphalt);
        Straight(m, 0, 2.2f, 4, .2f, SkidSurface.Cobble);
        Check(m.Count >= 36, "Asphalt/cobble should join: " + m.Count);
    }

    static void FrameRates()
    {
        foreach (var hz in new[] { 15, 30, 60, 144 })
        {
            var t = new SkidTrail(capacity: 4096);
            float dt = 1f / hz, z = 0;
            for (int i = 0; i < hz * 4; i++) { z += 15 * dt; Feed(t, 0, z, 0, dt: dt); }
            float length = 0;
            for (int i = 0; i < t.Count; i++) if (t[i].Tyre == 0) length += (t[i].EndLeft - t[i].StartLeft).Length();
            Near(length, 15 * 4 - 15f / hz, .5f); // all but the anchoring step
            CheckAll(t);
        }
    }

    static void DeterministicAndBounded()
    {
        SkidSegment[] Run()
        {
            var t = new SkidTrail(capacity: 64);
            var rng = new Random(7);
            float x = 0, z = 0, yaw = 0;
            for (int i = 0; i < 5000; i++)
            {
                yaw += (float)(rng.NextDouble() - .5) * .4f;
                x += MathF.Sin(yaw) * .2f; z += MathF.Cos(yaw) * .2f;
                Feed(t, x, z, yaw, (SkidSurface)(rng.Next(5)), (float)rng.NextDouble());
                Check(t.Count <= 64, "Capacity exceeded");
            }
            var copy = new SkidSegment[t.Count];
            t.CopyTo(copy);
            return copy;
        }
        var one = Run(); var two = Run();
        Check(one.Length == two.Length, "Counts differ");
        for (int i = 0; i < one.Length; i++)
            Check(one[i].EndLeft == two[i].EndLeft && one[i].Opacity == two[i].Opacity && one[i].Age == two[i].Age, "Nondeterministic");
    }

    static void NoSteadyStateAllocation()
    {
        var t = new SkidTrail(capacity: 128, lifetime: 3f);
        var buffer = new SkidSegment[128];
        float z = 0, yaw = 0;
        void Frame(int i)
        {
            yaw += .01f; z += .15f;
            Feed(t, MathF.Sin(i * .01f) * 5, z, yaw, i % 400 < 300 ? SkidSurface.Asphalt : SkidSurface.Grass);
            t.CopyTo(buffer);
            if (t.Count > 0) _ = t[t.Count - 1];
        }
        for (int i = 0; i < 3000; i++) Frame(i); // warm up and wrap the ring
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 3000; i < 30000; i++) Frame(i);
        long used = GC.GetAllocatedBytesForCurrentThread() - before;
        Check(used == 0, "Steady state allocated " + used + " bytes");
    }
}
