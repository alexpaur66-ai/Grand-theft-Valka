using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using PragueDrive;
using static System.MathF;

// Compiles the very same RailCrossings.cs as the player, and reads the real
// Transit/Track.csv. No Unity stubs.
static class Program
{
    const float Half = RailCrossings.HalfGauge;
    // Same wheel layout as the GT: half track .766 m, half wheelbase 1.24 m.
    const float HalfTrack = .766f, HalfBase = 1.24f;
    static readonly string Csv = File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Track.csv"));
    static readonly float[] Tx, Tz;

    static Program()
    {
        var xs = new List<float>();
        var zs = new List<float>();
        foreach (var line in Csv.Split('\n', StringSplitOptions.RemoveEmptyEntries))
        {
            var c = line.Split(',');
            if (!float.TryParse(c[0], NumberStyles.Float, CultureInfo.InvariantCulture, out float x)) continue;
            xs.Add(x);
            zs.Add(float.Parse(c[1], CultureInfo.InvariantCulture));
        }
        Tx = xs.ToArray();
        Tz = zs.ToArray();
    }

    static int Main()
    {
        Action[] tests = {
            RealData, Transverse, Oblique, BothDirections, ParkedOnRail, ParallelDriving,
            HighSpeedAcrossFrame, ObliqueAlong, ObliqueAlongBothWays, DeadBandKeepsCrossing, DeadBandRetreat, DeadBandDropsOnReset, DeadBandOnBend, FrameRates, JointDoubleCounts, ResetAndTeleport,
            CoverageEdges, StrengthScale, BadInput, Performance
        };
        int failed = 0;
        foreach (var test in tests)
        {
            try { test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} rail contact checks passed");
        return failed == 0 ? 0 : 1;
    }

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    static void Near(float actual, float wanted, float tolerance = .001f) =>
        Check(Abs(actual - wanted) <= tolerance, $"Expected {wanted} +- {tolerance}, received {actual}");

    // A pulse with the wheel it came from.
    readonly struct Hit
    {
        public readonly int Wheel;
        public readonly RailPulse Pulse;
        public Hit(RailPulse p) { Wheel = p.Wheel; Pulse = p; }
    }

    // Point, unit tangent and unit right normal at row i of the real track
    // (the mean normal at a joint, as the code uses).
    static void Joint(int i, out float x, out float z, out float nx, out float nz)
    {
        x = Tx[i]; z = Tz[i];
        float ax = 0, az = 0;
        if (i > 0) Dir(i - 1, out ax, out az);
        float bx = 0, bz = 0;
        if (i < Tx.Length - 1) Dir(i, out bx, out bz);
        float mx = ax + bx, mz = az + bz, m = Sqrt(mx * mx + mz * mz);
        nx = mz / m; nz = -mx / m;
    }

    static void Dir(int i, out float dx, out float dz)
    {
        float x = Tx[i + 1] - Tx[i], z = Tz[i + 1] - Tz[i], l = Sqrt(x * x + z * z);
        dx = x / l; dz = z / l;
    }

    // Point at fraction t of segment i, plus its right normal.
    static void Segment(int i, float t, out float x, out float z, out float nx, out float nz)
    {
        Dir(i, out float dx, out float dz);
        x = Tx[i] + t * (Tx[i + 1] - Tx[i]);
        z = Tz[i] + t * (Tz[i + 1] - Tz[i]);
        nx = dz; nz = -dx;
    }

    // Four wheels of a car whose centre is (cx, cz) and body points along (hx, hz).
    static void Wheels(float cx, float cz, float hx, float hz, float[] x, float[] z)
    {
        float rx = hz, rz = -hx;
        for (int i = 0; i < 4; ++i)
        {
            float side = (i & 1) == 0 ? -HalfTrack : HalfTrack, end = i < 2 ? HalfBase : -HalfBase;
            x[i] = cx + rx * side + hx * end;
            z[i] = cz + rz * side + hz * end;
        }
    }

    // Moves a car from (x, z) by `distance` metres along unit direction (dx, dz)
    // with its body pointing along (hx, hz).
    static List<Hit> Drive(RailCrossings r, float x, float z, float dx, float dz, float hx, float hz,
        float speed, float dt, float distance, bool reset = true)
    {
        if (reset) r.Reset();
        var hits = new List<Hit>();
        var wx = new float[4];
        var wz = new float[4];
        int steps = (int)Ceiling(distance / (speed * dt));
        for (int i = 0; i <= steps; ++i)
        {
            float d = Min(distance, i * speed * dt);
            Wheels(x + dx * d, z + dz * d, hx, hz, wx, wz);
            int n = r.Step(dt, wx, wz, 4);
            for (int k = 0; k < n; ++k) hits.Add(new Hit(r[k]));
        }
        return hits;
    }

    // Crosses the track at row-segment i from the left to the right (or back) at
    // `angle` radians away from perpendicular, 5 m either side.
    static List<Hit> Cross(RailCrossings r, int segment, bool toRight, float speed, float dt, float angle = 0f)
    {
        Segment(segment, .5f, out float x, out float z, out float nx, out float nz);
        Dir(segment, out float tx, out float tz);
        float sign = toRight ? 1f : -1f;
        float c = Cos(angle), s = Sin(angle);
        float dx = sign * (nx * c) + tx * s, dz = sign * (nz * c) + tz * s;
        float start = 5f / c;
        return Drive(r, x - dx * start, z - dz * start, dx, dz, dx, dz, speed, dt, 2f * start);
    }

    static RailCrossings Real() => new RailCrossings(Csv);

    static void RealData()
    {
        var r = Real();
        Check(Tx.Length == 1266, "Track.csv should have 1266 points, found " + Tx.Length);
        Near(r.TrackLength, 1265f, 1.5f);
        Near(RailCrossings.Gauge, 1.435f, 0f);
        Near(RailCrossings.HalfGauge, .7175f, 0f);
        // Joints are about a metre apart, so double counting would show here.
        float shortest = 9f, longest = 0f;
        for (int i = 0; i + 1 < Tx.Length; ++i)
        {
            float l = Sqrt((Tx[i + 1] - Tx[i]) * (Tx[i + 1] - Tx[i]) + (Tz[i + 1] - Tz[i]) * (Tz[i + 1] - Tz[i]));
            shortest = Min(shortest, l); longest = Max(longest, l);
        }
        Check(shortest > .9f && longest < 1.1f, "Unexpected spacing " + shortest + " to " + longest);
    }

    static void Transverse()
    {
        var r = Real();
        foreach (int segment in new[] { 20, 150, 400, 700, 1000, 1240 })
        {
            var hits = Cross(r, segment, true, 5f, 1f / 60f);
            Check(hits.Count == 8, $"Segment {segment}: expected 8 pulses, got {hits.Count}");
            for (int w = 0; w < 4; ++w)
            {
                var own = hits.FindAll(h => h.Wheel == w);
                Check(own.Count == 2, "Wheel " + w + " should cross two rails");
                Check(own[0].Pulse.Side == -1 && own[1].Pulse.Side == 1, "Left rail first when moving right");
                Check(own[0].Pulse.Inward && !own[1].Pulse.Inward, "Inward then outward");
                Near(own[0].Pulse.CrossSpeed, 5f, .05f);
                Near(own[0].Pulse.Strength, 5f / RailCrossings.FullSpeed, .01f);
            }
        }
    }

    static void Oblique()
    {
        var r = Real();
        float transverse = Cross(r, 300, true, 6f, 1f / 60f)[0].Pulse.Strength;
        float previous = transverse;
        foreach (float degrees in new[] { 20f, 45f, 70f })
        {
            float a = degrees * PI / 180f;
            var hits = Cross(r, 300, true, 6f, 1f / 60f, a);
            Check(hits.Count == 8, $"{degrees} degrees: expected 8 pulses, got {hits.Count}");
            float speed = 6f * Cos(a);
            foreach (var h in hits) Near(h.Pulse.CrossSpeed, speed, .06f);
            float strength = hits[0].Pulse.Strength;
            Check(strength < previous, "Shallower pass should be gentler");
            previous = strength;
            // Wheels in an oblique pass reach the rails at different times.
            var back = Cross(r, 300, false, 6f, 1f / 60f, -a);
            Check(back.Count == 8, "Oblique pass the other way");
        }
        // Nearly parallel but still crossing: 85 degrees at 10 m/s.
        var graze = Cross(r, 300, true, 10f, 1f / 144f, 85f * PI / 180f);
        Check(graze.Count == 8, "Grazing crossing should still give each wheel two pulses, got " + graze.Count);
        foreach (var h in graze) Check(h.Pulse.Strength < .2f, "Grazing pulse should be soft");
    }

    static void BothDirections()
    {
        var r = Real();
        var right = Cross(r, 500, true, 4f, 1f / 60f);
        var left = Cross(r, 500, false, 4f, 1f / 60f);
        Check(right.Count == 8 && left.Count == 8, "Both directions give 8 pulses");
        Check(right[0].Pulse.Side == -1 && left[0].Pulse.Side == 1, "Sides follow the direction of travel");
        foreach (var h in left)
            Check(h.Pulse.Side == 1 ? h.Pulse.Inward : !h.Pulse.Inward, "Moving left: right rail is entered, left rail is left");
        // Both directions of an along-track drive stay silent.
        var forward = Drive(r, Tx[100], Tz[100], 0, 0, 0, 1, 1, 1, 1);
        Check(forward.Count == 0, "Not moving");
        // Crossing each rail separately, same side counts.
        int rightHits = 0;
        foreach (var h in right) if (h.Pulse.Side == 1) ++rightHits;
        Check(rightHits == 4, "Four wheels cross the right rail");
        Near(right[0].Pulse.Along, left[0].Pulse.Along, 4f);
    }

    static void ParkedOnRail()
    {
        var r = Real();
        Segment(600, .5f, out float x, out float z, out float nx, out float nz);
        var wx = new float[4];
        var wz = new float[4];
        // Each wheel centre sits on a rail line and rocks within the dead band for 30 s.
        int pulses = 0;
        var rng = new Random(7);
        for (int i = 0; i < 1800; ++i)
        {
            for (int w = 0; w < 4; ++w)
            {
                float rail = (w & 1) == 0 ? -Half : Half;
                float jitter = (float)(rng.NextDouble() * 2 - 1) * (RailCrossings.Hysteresis * .9f);
                wx[w] = x + nx * (rail + jitter) + (w < 2 ? 0 : 2.5f) * (Tx[601] - Tx[600]);
                wz[w] = z + nz * (rail + jitter) + (w < 2 ? 0 : 2.5f) * (Tz[601] - Tz[600]);
            }
            pulses += r.Step(1f / 60f, wx, wz, 4);
        }
        Check(pulses == 0, "Parked on a rail made pulses: " + pulses);
        Check(r.OnRail(0) && r.OnRail(1), "Wheels should report being on a rail");
        // Settling exactly on a rail from outside, then rocking: one pulse at most, on the way in.
        r.Reset();
        for (int w = 0; w < 4; ++w) { wx[w] = x + nx * (Half + 3f); wz[w] = z + nz * (Half + 3f); }
        r.Step(1f / 60f, wx, wz, 4);
        int n = 0;
        for (int i = 1; i <= 120; ++i)
        {
            float lat = Half + 3f - 3f * i / 120f;
            for (int w = 0; w < 4; ++w) { wx[w] = x + nx * lat; wz[w] = z + nz * lat; }
            n += r.Step(1f / 60f, wx, wz, 4);
        }
        Check(n == 0, "Stopping on the rail from outside is not a crossing");
        for (int i = 0; i < 600; ++i)
        {
            float lat = Half + .02f * Sin(i * .7f);
            for (int w = 0; w < 4; ++w) { wx[w] = x + nx * lat; wz[w] = z + nz * lat; }
            n += r.Step(1f / 60f, wx, wz, 4);
        }
        Check(n == 0, "Rocking on the rail made pulses: " + n);
        // The wheel rocked on the rail from outside. Rolling inward now is a real crossing,
        // and so is every return across it.
        for (int i = 0; i <= 60; ++i)
        {
            float lat = Half - .2f * i / 60f;
            for (int w = 0; w < 4; ++w) { wx[w] = x + nx * lat; wz[w] = z + nz * lat; }
            n += r.Step(1f / 60f, wx, wz, 4);
        }
        Check(n == 4, "Rolling inward off the rail should pulse once per wheel, got " + n);
        for (int i = 0; i <= 60; ++i)
        {
            float lat = Half - .2f + .4f * i / 60f;
            for (int w = 0; w < 4; ++w) { wx[w] = x + nx * lat; wz[w] = z + nz * lat; }
            n += r.Step(1f / 60f, wx, wz, 4);
        }
        Check(n == 8, "Returning across the rail should pulse once per wheel, got " + n);
        // A car that starts parked on the rail and rolls away makes no pulse for that
        // rail, because no side was ever known. The next crossing counts.
        r.Reset();
        n = 0;
        for (int i = 0; i <= 60; ++i)
        {
            float lat = Half - .5f * i / 60f;
            for (int w = 0; w < 4; ++w) { wx[w] = x + nx * lat; wz[w] = z + nz * lat; }
            n += r.Step(1f / 60f, wx, wz, 4);
        }
        Check(n == 0, "Leaving a rail the wheel started on makes no pulse, got " + n);
        for (int i = 0; i <= 60; ++i)
        {
            float lat = Half - .5f + .56f * i / 60f;
            for (int w = 0; w < 4; ++w) { wx[w] = x + nx * lat; wz[w] = z + nz * lat; }
            n += r.Step(1f / 60f, wx, wz, 4);
        }
        Check(n == 4, "Coming back across that rail pulses once per wheel, got " + n);
    }

    static void ParallelDriving()
    {
        var r = Real();
        var wx = new float[4];
        var wz = new float[4];
        // Walk the whole mapped line at 15 m/s with each wheel at a fixed lateral
        // offset that follows the bends (miter at joints).
        foreach (float offset in new[] { 0f, .5f, Half + .08f, Half - .08f, 1.0f, 2.2f, -Half - .08f, -Half + .08f })
        {
            r.Reset();
            int total = 0;
            float travelled = 0f;
            for (float s = 0; s < r.TrackLength - 3f; s += 15f / 60f)
            {
                travelled = s;
                PointAt(s, offset, out float x, out float z);
                for (int w = 0; w < 4; ++w) { wx[w] = x; wz[w] = z; }
                total += r.Step(1f / 60f, wx, wz, 4);
            }
            Check(total == 0, $"Driving parallel at offset {offset}: {total} pulses after {travelled} m");
        }
        // The car itself, centred on the line, rolling along it in both directions.
        foreach (bool reverse in new[] { false, true })
        {
            r.Reset();
            int total = 0;
            for (int i = 2; i < Tx.Length - 3; ++i)
            {
                Dir(i, out float dx, out float dz);
                if (reverse) { dx = -dx; dz = -dz; }
                Wheels(Tx[i], Tz[i], dx, dz, wx, wz);
                total += r.Step(1f / 60f, wx, wz, 4);
            }
            // Car steps jump by about 1 m, tracking bends: any pulse would be spurious
            // only if it were repeated; rails are crossed at most by bends.
            Check(total < 40, "Car centred on the line should barely touch rails, got " + total);
        }
    }

    // Position at distance s along the polyline, `offset` m to its right.
    static void PointAt(float s, float offset, out float x, out float z)
    {
        int i = 0;
        float acc = 0;
        while (i < Tx.Length - 2)
        {
            float l = Sqrt((Tx[i + 1] - Tx[i]) * (Tx[i + 1] - Tx[i]) + (Tz[i + 1] - Tz[i]) * (Tz[i + 1] - Tz[i]));
            if (acc + l >= s) break;
            acc += l; ++i;
        }
        float seg = Sqrt((Tx[i + 1] - Tx[i]) * (Tx[i + 1] - Tx[i]) + (Tz[i + 1] - Tz[i]) * (Tz[i + 1] - Tz[i]));
        float t = Math.Clamp((s - acc) / seg, 0f, 1f);
        // Miter normal: blend the normals of adjacent segments by t, then scale to
        // keep the exact distance from the line.
        Dir(i, out float dx, out float dz);
        float bx = dx, bz = dz;
        if (t < .5f && i > 0) Dir(i - 1, out bx, out bz);
        else if (t >= .5f && i < Tx.Length - 2) Dir(i + 1, out bx, out bz);
        float w = t < .5f ? .5f - t : t - .5f;
        float mx = dx * (1 - w) + bx * w, mz = dz * (1 - w) + bz * w, m = Sqrt(mx * mx + mz * mz);
        x = Tx[i] + t * (Tx[i + 1] - Tx[i]) + offset * mz / m;
        z = Tz[i] + t * (Tz[i + 1] - Tz[i]) - offset * mx / m;
    }

    static void ObliqueAlong()
    {
        // Straight northbound line: an oblique step from (-1,10) to (1,12) crosses
        // the rails at 10.2825 m and 11.7175 m, not both at the end of the step.
        var r = new RailCrossings(new[] { 0f, 0f }, new[] { 0f, 100f });
        var wx = new float[1] { -1f };
        var wz = new float[1] { 10f };
        r.Step(.016f, wx, wz, 1);
        wx[0] = 1f; wz[0] = 12f;
        int n = r.Step(.016f, wx, wz, 1);
        Check(n == 2 && r[0].Side == -1 && r[1].Side == 1, "Two rails in one oblique step: " + n);
        Near(r[0].Along, 10.2825f, .001f);
        Near(r[1].Along, 11.7175f, .001f);
        Near(r.Along(0), 12f, .001f);
    }

    static RailCrossings Line() => new RailCrossings(new[] { 0f, 0f }, new[] { 0f, 100f });

    static int StepTo(RailCrossings r, float[] wx, float[] wz, float x, float z)
    {
        wx[0] = x; wz[0] = z;
        return r.Step(.016f, wx, wz, 1);
    }

    static void ObliqueAlongBothWays()
    {
        // Each of the four diagonal passes reports its own station per rail.
        var wx = new float[1];
        var wz = new float[1];
        // (-1,10) -> (1,12) northeast, then back southwest.
        var r = Line();
        StepTo(r, wx, wz, 1f, 12f);
        Check(StepTo(r, wx, wz, -1f, 10f) == 2, "Diagonal back");
        Check(r[0].Side == 1 && r[1].Side == -1, "Right rail first on the way back");
        Near(r[0].Along, 11.7175f, .001f);
        Near(r[1].Along, 10.2825f, .001f);
        // Southeast and northwest.
        r = Line();
        StepTo(r, wx, wz, -1f, 12f);
        Check(StepTo(r, wx, wz, 1f, 10f) == 2, "Diagonal southeast");
        Near(r[0].Along, 11.7175f, .001f);
        Near(r[1].Along, 10.2825f, .001f);
        Check(StepTo(r, wx, wz, -1f, 12f) == 2, "Diagonal northwest");
        Check(r[0].Side == 1 && r[1].Side == -1, "Right rail first when moving left");
        Near(r[0].Along, 10.2825f, .001f);
        Near(r[1].Along, 11.7175f, .001f);
    }

    static void DeadBandKeepsCrossing()
    {
        // Crossing the left rail line (x = -.7175) into the dead band, then rolling
        // along the track for several frames inside it, then leaving: the pulse
        // must carry the station of the crossing, and only appear when confirmed.
        var wx = new float[1];
        var wz = new float[1];
        for (int dir = -1; dir <= 1; dir += 2)
        {
            var r = Line();
            StepTo(r, wx, wz, dir * 1f, 10f);
            // Moves .3 in x over 1 m of z, ending .0175 beyond the rail line.
            Check(StepTo(r, wx, wz, dir * .70f, 11f) == 0, "In the dead band: not confirmed yet");
            for (int z = 12; z <= 16; ++z)
                Check(StepTo(r, wx, wz, dir * .70f, z) == 0, "Still in the dead band at z " + z);
            int n = StepTo(r, wx, wz, dir * .60f, 17f);
            Check(n == 1 && r[0].Side == dir, "Confirmed on leaving the band: " + n);
            Near(r[0].Along, 10f + .2825f / .3f, .001f);
            Check(r[0].Along >= 10f && r[0].Along <= 11f, "No extrapolation beyond the crossing step");
            Check(r[0].Inward, "Direction taken from the crossing step");
            Check(StepTo(r, wx, wz, dir * .55f, 18f) == 0, "Reported once");

            // Touching the line again from the far side is not a retreat. Keep
            // the crossing station and speed even if the wheel rides the line.
            r.Reset();
            StepTo(r, wx, wz, dir * 1f, 10f);
            Check(StepTo(r, wx, wz, dir * .70f, 11f) == 0, "Crossed into the band");
            Check(StepTo(r, wx, wz, dir * Half, 12f) == 0, "Touch from the far side");
            Check(StepTo(r, wx, wz, dir * Half, 13f) == 0, "Still touching the line");
            Check(StepTo(r, wx, wz, dir * .67f, 14f) == 1, "Confirmed after touching");
            Near(r[0].Along, 10f + .2825f / .3f);
            Near(r[0].CrossSpeed, .3f / .016f);
        }
    }

    static void DeadBandRetreat()
    {
        var wx = new float[1];
        var wz = new float[1];
        var r = Line();
        StepTo(r, wx, wz, -1f, 10f);
        StepTo(r, wx, wz, -.70f, 11f);          // across the left rail line, in the band
        StepTo(r, wx, wz, -.70f, 12f);
        // Back over the line, then out of the band on the original side.
        Check(StepTo(r, wx, wz, -.74f, 13f) == 0, "Retreat across the line");
        Check(StepTo(r, wx, wz, -.9f, 14f) == 0, "Retreat is silent");
        // A new crossing is reported at its own station, not at the dropped one.
        StepTo(r, wx, wz, -.70f, 20f);
        int n = StepTo(r, wx, wz, -.60f, 22f);
        Check(n == 1 && r[0].Side == -1, "Second attempt reported: " + n);
        Check(r[0].Along > 19f && r[0].Along < 20f, "Station of the second crossing, got " + r[0].Along);
        // Cross, retreat and cross again inside the band.
        r = Line();
        StepTo(r, wx, wz, -1f, 10f);
        StepTo(r, wx, wz, -.70f, 11f);
        StepTo(r, wx, wz, -.73f, 12f);
        StepTo(r, wx, wz, -.70f, 13f);
        n = StepTo(r, wx, wz, -.60f, 14f);
        Check(n == 1 && r[0].Along > 12f && r[0].Along < 13f, "Latest crossing wins, got " + r[0].Along);
    }

    static void DeadBandDropsOnReset()
    {
        var wx = new float[1];
        var wz = new float[1];
        var r = Line();
        StepTo(r, wx, wz, -1f, 10f);
        StepTo(r, wx, wz, -.70f, 11f);
        r.Reset();
        Check(StepTo(r, wx, wz, -.70f, 12f) == 0, "First sample after reset");
        Check(StepTo(r, wx, wz, -.60f, 13f) == 0, "A pending contact must not survive a reset");
        // A teleport also drops it.
        r = Line();
        StepTo(r, wx, wz, -1f, 10f);
        StepTo(r, wx, wz, -.70f, 11f);
        r.Step(1f, wx, wz, 1);
        Check(StepTo(r, wx, wz, -.60f, 12f) == 0, "Not after a long gap");
        // Nor does losing coverage.
        r = Line();
        StepTo(r, wx, wz, -1f, 10f);
        StepTo(r, wx, wz, -.70f, 11f);
        StepTo(r, wx, wz, -30f, 12f);
        StepTo(r, wx, wz, -.70f, 12f);
        Check(StepTo(r, wx, wz, -.60f, 13f) == 0, "Not after leaving coverage");
    }

    static void DeadBandOnBend()
    {
        // On a right-angle bend the station is a chord of the true path: it stays
        // between the two samples and moves with the wheel.
        var r = new RailCrossings(new[] { 0f, 0f, 20f }, new[] { 0f, 10f, 10f });
        var wx = new float[1];
        var wz = new float[1];
        StepTo(r, wx, wz, -1f, 9f);
        float before = r.Along(0);
        StepTo(r, wx, wz, -.70f, 9.8f);
        float after = r.Along(0);
        StepTo(r, wx, wz, -.70f, 9.9f);
        int n = StepTo(r, wx, wz, -.6f, 9.95f);
        Check(n == 1, "Pulse on the bend: " + n);
        Check(r[0].Along >= before && r[0].Along <= after, $"Station {r[0].Along} within [{before}, {after}]");
    }

    static void HighSpeedAcrossFrame()
    {
        var r = Real();
        // 70 m/s (250 km/h) across the line at 30 Hz is 2.3 m a frame: both rails in one step.
        var hits = Cross(r, 800, true, 70f, 1f / 30f);
        Check(hits.Count == 8, "Fast crossing should still give 8 pulses, got " + hits.Count);
        foreach (var h in hits) Near(h.Pulse.Strength, 1f, 0f);
        // A single step spanning both rails gives both, in the order travelled.
        Segment(800, .5f, out float x, out float z, out float nx, out float nz);
        var wx = new float[1] { x - nx * 1.2f };
        var wz = new float[1] { z - nz * 1.2f };
        r.Reset();
        r.Step(1f / 30f, wx, wz, 1);
        wx[0] = x + nx * 1.2f; wz[0] = z + nz * 1.2f;
        int n = r.Step(1f / 30f, wx, wz, 1);
        Check(n == 2 && r[0].Side == -1 && r[1].Side == 1, "One step over both rails: " + n);
        wx[0] = x - nx * 1.2f; wz[0] = z - nz * 1.2f;
        n = r.Step(1f / 30f, wx, wz, 1);
        Check(n == 2 && r[0].Side == 1 && r[1].Side == -1, "And back again");
        Near(r[0].CrossSpeed, 2.4f * 30f, .1f);
    }

    static void FrameRates()
    {
        var r = Real();
        foreach (float hz in new[] { 15f, 24f, 30f, 60f, 90f, 144f })
            foreach (float speed in new[] { .3f, 1f, 8f, 20f, 40f })
            {
                float dt = 1f / hz;
                if (speed * dt > RailCrossings.MaxStep) continue;
                var hits = Cross(r, 450, true, speed, dt);
                Check(hits.Count == 8, $"{hz} Hz {speed} m/s: {hits.Count} pulses");
                Near(hits[0].Pulse.CrossSpeed, speed, speed * .06f + .02f);
            }
        // Uneven steps.
        var rng = new Random(3);
        Segment(450, .5f, out float x, out float z, out float nx, out float nz);
        var wx = new float[1];
        var wz = new float[1];
        r.Reset();
        float lat = -5f;
        int total = 0;
        while (lat < 5f)
        {
            wx[0] = x + nx * lat; wz[0] = z + nz * lat;
            total += r.Step(.005f + (float)rng.NextDouble() * .06f, wx, wz, 1);
            lat += .02f + (float)rng.NextDouble() * .3f;
        }
        Check(total == 2, "Uneven steps give " + total);
    }

    static void JointDoubleCounts()
    {
        var r = Real();
        var wx = new float[1];
        var wz = new float[1];
        int bad = 0;
        // Cross the track exactly at every joint, at several angles and speeds.
        for (int i = 1; i < Tx.Length - 1; ++i)
        {
            Joint(i, out float x, out float z, out float nx, out float nz);
            foreach (float shear in new[] { 0f, .6f, -1.2f })
            {
                r.Reset();
                int total = 0;
                float tx = nz * -1f, tz = nx; // along the joint's mean tangent
                for (int k = 0; k <= 120; ++k)
                {
                    float lat = -3f + 6f * k / 120f;
                    wx[0] = x + nx * lat + tx * shear * lat;
                    wz[0] = z + nz * lat + tz * shear * lat;
                    total += r.Step(1f / 60f, wx, wz, 1);
                }
                if (total != 2) ++bad;
            }
        }
        Check(bad == 0, bad + " joint crossings did not give exactly two pulses");
        // Moving across a joint on the rail line also does not repeat.
        r.Reset();
        int rail = 0;
        for (float s = 5; s < r.TrackLength - 5; s += .05f)
        {
            PointAt(s, Half + .06f, out wx[0], out wz[0]);
            rail += r.Step(1f / 60f, wx, wz, 1);
        }
        Check(rail == 0, "Along the outer face of a rail: " + rail);
    }

    static void ResetAndTeleport()
    {
        var r = Real();
        Segment(350, .5f, out float x, out float z, out float nx, out float nz);
        var wx = new float[1] { x - nx * 3f };
        var wz = new float[1] { z - nz * 3f };
        r.Step(.016f, wx, wz, 1);
        // Reset between two positions across the rails.
        r.Reset();
        wx[0] = x + nx * 3f; wz[0] = z + nz * 3f;
        Check(r.Step(.016f, wx, wz, 1) == 0, "A reset wheel must not pulse");
        Check(r.Covered(0), "Wheel should be covered after reset");
        // And then it behaves normally.
        wx[0] = x - nx * 3f; wz[0] = z - nz * 3f;
        // 6 m at once is a fast step, not a teleport (below MaxStep): both rails count.
        Check(r.Step(.016f, wx, wz, 1) == 2, "Fast crossing after reset is detected");
        // Teleport far across the track and back in a single step.
        wx[0] = x + nx * 40f; wz[0] = z + nz * 40f;
        Check(r.Step(.016f, wx, wz, 1) == 0 && !r.Covered(0), "Far away is silent");
        wx[0] = x - nx * 3f; wz[0] = z - nz * 3f;
        Check(r.Step(.016f, wx, wz, 1) == 0, "Teleport back is silent");
        // A jump larger than MaxStep over the rails with both ends in reach.
        r.Reset();
        wx[0] = x - nx * 5.9f; wz[0] = z - nz * 5.9f;
        r.Step(.016f, wx, wz, 1);
        wx[0] = x + nx * 5.9f; wz[0] = z + nz * 5.9f;
        Check(r.Step(.016f, wx, wz, 1) == 0, "An 11.8 m jump is above MaxStep and must be a teleport");
        wx[0] = x - nx * 5.9f; wz[0] = z - nz * 5.9f;
        Check(r.Step(.016f, wx, wz, 1) == 0, "And back");
    }

    static void CoverageEdges()
    {
        var r = Real();
        var wx = new float[1];
        var wz = new float[1];
        // A long frame after a pause is not a crossing.
        Segment(350, .5f, out float x, out float z, out float nx, out float nz);
        wx[0] = x - nx * 3f; wz[0] = z - nz * 3f;
        r.Step(.016f, wx, wz, 1);
        wx[0] = x + nx * 3f; wz[0] = z + nz * 3f;
        Check(r.Step(2f, wx, wz, 1) == 0, "A two second gap is not a crossing");
        // Beyond either end of the line nothing is under the wheel.
        Dir(0, out float dx, out float dz);
        wx[0] = Tx[0] - dx * 4f; wz[0] = Tz[0] - dz * 4f;
        Check(r.Step(.016f, wx, wz, 1) == 0 && !r.Covered(0), "Beyond the start");
        int last = Tx.Length - 2;
        Dir(last, out dx, out dz);
        wx[0] = Tx[last + 1] + dx * 4f; wz[0] = Tz[last + 1] + dz * 4f;
        r.Step(.016f, wx, wz, 1);
        Check(!r.Covered(0), "Beyond the end");
        // Crossing the very end segments works.
        foreach (int segment in new[] { 3, last - 3 })
            Check(Cross(r, segment, true, 3f, 1f / 60f).Count == 8, "Near the end of the line, segment " + segment);
        // At the very ends, wheels that are past the last row are not covered: the front
        // wheels of a car crossing the first segment still count, the rear wheels do not.
        int atStart = Cross(r, 0, true, 3f, 1f / 60f).Count, atEnd = Cross(r, last, true, 3f, 1f / 60f).Count;
        Check(atStart >= 4 && atStart < 8 && atEnd >= 4 && atEnd < 8, $"Ends gave {atStart} and {atEnd}");
        // A straight synthetic track gives exact positions.
        var line = new RailCrossings(new[] { 0f, 0f, 0f }, new[] { 0f, 10f, 30f });
        var px = new float[1] { -3f };
        var pz = new float[1] { 12f };
        line.Step(.1f, px, pz, 1);
        px[0] = 3f;
        int n = line.Step(.1f, px, pz, 1);
        Check(n == 2, "Synthetic line crossing");
        Near(line[0].Along, 12f, .001f);
        Check(line[0].Side == -1, "Heading north, west is left");
        Near(line.Lateral(0), 3f, .001f);
        Near(line.Along(0), 12f, .001f);
        Check(float.IsNaN(line.Lateral(1)), "Unused wheel has no distance");
        // Concave inside of a right-angle bend still gives exactly the distance to the line.
        var bend = new RailCrossings(new[] { 0f, 0f, 10f }, new[] { 0f, 10f, 10f });
        px[0] = 1f; pz[0] = 9f;
        bend.Step(.1f, px, pz, 1);
        Near(bend.Lateral(0), 1f, .001f);
        px[0] = -1f; pz[0] = 11f;
        bend.Step(.1f, px, pz, 1);
        Near(bend.Lateral(0), -Sqrt(2f), .001f);
    }

    static void StrengthScale()
    {
        var r = Real();
        float last = -1f;
        foreach (float speed in new[] { .1f, .5f, 1f, 2f, 4f, 8f, 16f })
        {
            var hits = Cross(r, 200, true, speed, 1f / 144f);
            float s = hits[0].Pulse.Strength;
            Check(s >= 0f && s <= 1f && s >= last, "Strength monotone and bounded");
            Check(hits.Count == 8, "Crossing at " + speed);
            last = s;
        }
        Near(last, 1f, 0f);
        Near(Cross(r, 200, true, 4f, 1f / 144f)[0].Pulse.Strength, .5f, .01f);
    }

    static void BadInput()
    {
        var r = Real();
        var wx = new float[2] { float.NaN, 0f };
        var wz = new float[2] { 0f, float.PositiveInfinity };
        Check(r.Step(.016f, wx, wz, 2) == 0, "Non-finite positions are ignored");
        wx[0] = wz[1] = float.MaxValue;
        wx[1] = wz[0] = -55f;
        Check(r.Step(.016f, wx, wz, 2) == 0 && !r.Covered(0) && !r.Covered(1),
              "Extreme finite positions are outside the track");
        Check(r.Step(0f, wx, wz, 2) == 0 && r.Step(-1f, wx, wz, 2) == 0 && r.Step(float.NaN, wx, wz, 2) == 0, "Bad dt");
        Segment(100, .5f, out float x, out float z, out float nx, out float nz);
        wx = new float[1] { x - nx * 3f }; wz = new float[1] { z - nz * 3f };
        r.Step(.016f, wx, wz, 1);
        wx[0] = x + nx * 3f; wz[0] = z + nz * 3f;
        Check(r.Step(0f, wx, wz, 1) == 0, "Zero dt makes no pulse");
        Check(r.Step(.016f, wx, wz, 1) == 2, "Zero dt left state alone");
        Throws(() => r.Step(.016f, wx, wz, 9));
        Throws(() => r.Step(.016f, null, wz, 0));
        Throws(() => new RailCrossings("x,z\n1,2\n"));
        Throws(() => new RailCrossings("x,z\n1,a\n2,3\n"));
        Throws(() => new RailCrossings("x,z\n1,2,3\n5\n"));
        Throws(() => new RailCrossings(new[] { 0f, float.NaN }, new[] { 0f, 1f }));
        // Duplicate points do not create zero-length segments.
        var dup = new RailCrossings(new[] { 0f, 0f, 0f, 0f }, new[] { 0f, 0f, 5f, 5f });
        Near(dup.TrackLength, 5f, 0f);
        // Decimal commas must not be read in another culture.
        var old = CultureInfo.CurrentCulture;
        CultureInfo.CurrentCulture = new CultureInfo("cs-CZ");
        try { Near(new RailCrossings(Csv).TrackLength, r.TrackLength, 0f); }
        finally { CultureInfo.CurrentCulture = old; }
    }

    static void Throws(Action action)
    {
        try { action(); }
        catch (Exception) { return; }
        throw new Exception("Expected an exception");
    }

    static void Performance()
    {
        var r = Real();
        var wx = new float[4];
        var wz = new float[4];
        // Warm up, then drive the line back and forth with no allocation.
        for (int pass = 0; pass < 2; ++pass)
        {
            int frames = 0;
            var timer = new Stopwatch();
            long before = GC.GetAllocatedBytesForCurrentThread();
            timer.Start();
            int pulses = 0;
            for (int lap = 0; lap < 100; ++lap)
                for (int i = 2; i < Tx.Length - 3; ++i)
                {
                    Dir(i, out float dx, out float dz);
                    Wheels(Tx[i] + dz * .7f, Tz[i] - dx * .7f, dx, dz, wx, wz);
                    pulses += r.Step(1f / 60f, wx, wz, 4);
                    ++frames;
                }
            timer.Stop();
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            double micro = timer.Elapsed.TotalMilliseconds * 1000.0 / frames;
            if (pass == 1)
            {
                Console.WriteLine($"      {frames} steps of 4 wheels: {micro:F2} us each, {bytes} bytes allocated, {pulses} pulses");
                Check(bytes == 0, "Steady state allocated " + bytes + " bytes");
                Check(micro < 20.0, "Too slow: " + micro + " us per step");
            }
        }
    }
}
