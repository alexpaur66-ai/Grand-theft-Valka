using System;
using System.Globalization;
using System.IO;
using static System.MathF;

namespace PragueDrive
{
    // One wheel passing over one steel rail, for a future rail clack or hum.
    // Pure geometry. This type reads no clock, plays no sound and moves nothing.
    public readonly struct RailPulse
    {
        // Index of the wheel in the array given to RailCrossings.Step.
        public readonly int Wheel;
        // -1 for the rail on the left of the track and +1 for the rail on the
        // right, looking along increasing row order of Track.csv.
        public readonly int Side;
        // 0..1, linear in the speed across the rail (see RailCrossings.FullSpeed).
        public readonly float Strength;
        // Speed of the wheel across the rail in m/s, never negative.
        public readonly float CrossSpeed;
        // True when the wheel moved toward the track centre.
        public readonly bool Inward;
        // Metres along the mapped track from its first row, at the crossing:
        // linearly interpolated between the previous and current along-track
        // positions of the wheel, separately for each rail.
        public readonly float Along;

        public RailPulse(int wheel, int side, float strength, float crossSpeed, bool inward, float along)
        {
            Wheel = wheel;
            Side = side;
            Strength = strength;
            CrossSpeed = crossSpeed;
            Inward = inward;
            Along = along;
        }
    }

    // Detects wheels crossing the two rails of the mapped tram line.
    //
    // Rails lie at +-Gauge/2 from the mapped centre line, measured to the inner
    // face of each running head, as in the project's rail texture. The tram
    // alignment is the polyline of Transit/Track.csv (X east, Z north, metres).
    // A wheel is a point. Its signed distance to the polyline is continuous
    // across every joint of the polyline, so a vertex cannot count twice.
    // Each wheel and rail keeps a side with a small dead band, so a car parked
    // on a rail or rocking on it does not retrigger.
    //
    // Coverage limits:
    //  - Only the centre of each wheel is tested. Tyre width and the width of the
    //    rail head are not modelled; the pulse fires when the wheel centre passes
    //    the inner face line of a rail.
    //  - Height is ignored. Rails are flush with the street, so a wheel that is
    //    airborne above the track still counts.
    //  - Crossings are found by comparing each step with the previous one. A wheel
    //    that crosses a rail and returns within one step is missed. A wheel moving
    //    more than MaxStep metres in one step is a teleport, so it starts anew
    //    without any pulse. The same holds for a step longer than MaxDelta seconds.
    //  - Wheels more than Reach metres from the track, beyond either end of the
    //    track, or with a non-finite position are not covered and forget their side.
    //  - Where two tracks meet or cross (junctions) only the nearest segment of
    //    the single mapped line is used. Branch rails are not in the data.
    //  - Strength depends on the speed across the rail only. Rail wear, wheel load,
    //    tyre and suspension are not modelled.
    //  - A rail is reported when the wheel has left the dead band on the far side,
    //    but at the station where it actually crossed the rail line, remembered
    //    from the step that crossed it. Going back over the line first (a retreat),
    //    a reset, a teleport or leaving coverage drops the pending contact.
    //  - Stations are interpolated linearly between the two samples of the step
    //    that crossed, never outside them. On a bend that is a chord of the true
    //    path, so the error is bounded by the sagitta over one step.
    //  - A step that crosses both rails of a track gives two pulses in the order
    //    travelled, both with the step's mean crossing speed.
    public sealed class RailCrossings
    {
        public const float Gauge = 1.435f;
        public const float HalfGauge = Gauge / 2f;
        // Dead band either side of a rail, in metres.
        public const float Hysteresis = .03f;
        // Crossing speed in m/s that gives Strength 1.
        public const float FullSpeed = 8f;
        // Wheels farther than this from the track line are ignored.
        public const float Reach = 6f;
        public const float MaxStep = 8f, MaxDelta = .5f;
        public const int MaxWheels = 8;

        const float Cell = 2f * Reach;
        readonly float[] px, pz, length, sum;
        readonly int count, cellsX, cellsZ;
        readonly float minX, minZ;
        readonly int[] cellStart, cellItems;

        readonly float[] lastX = new float[MaxWheels], lastZ = new float[MaxWheels];
        readonly float[] lastLateral = new float[MaxWheels];
        readonly float[] lastAlong = new float[MaxWheels];
        readonly bool[] known = new bool[MaxWheels];
        readonly sbyte[] side = new sbyte[MaxWheels * 2];
        readonly float[] lateral = new float[MaxWheels];
        readonly float[] along = new float[MaxWheels];
        readonly bool[] covered = new bool[MaxWheels];
        readonly RailPulse[] pulses = new RailPulse[MaxWheels * 2];
        // Rail crossings seen but not yet confirmed by leaving the dead band.
        readonly bool[] pending = new bool[MaxWheels * 2], pendInward = new bool[MaxWheels * 2];
        readonly float[] pendAt = new float[MaxWheels * 2], pendFrac = new float[MaxWheels * 2];
        readonly float[] pendStrength = new float[MaxWheels * 2], pendCross = new float[MaxWheels * 2];
        readonly long[] pendFrame = new long[MaxWheels * 2];
        readonly double[] pulseKey = new double[MaxWheels * 2];
        long frame;
        int pulseCount;

        // Pulses of the latest Step. Valid for indices below PulseCount.
        public int PulseCount => pulseCount;
        public RailPulse this[int index] => pulses[index];
        // Total length of the mapped track in metres.
        public float TrackLength => sum[count - 1];

        public RailCrossings(string trackCsv) : this(Parse(trackCsv)) { }

        RailCrossings((float[] x, float[] z) points) : this(points.x, points.z) { }

        // Builds from a polyline directly. Consecutive duplicates are dropped.
        public RailCrossings(float[] x, float[] z)
        {
            if (x == null || z == null || x.Length != z.Length) throw new ArgumentException("Track needs matching X and Z.");
            var tx = new float[x.Length];
            var tz = new float[x.Length];
            int n = 0;
            for (int i = 0; i < x.Length; ++i)
            {
                if (float.IsNaN(x[i]) || float.IsNaN(z[i]) || float.IsInfinity(x[i]) || float.IsInfinity(z[i]))
                    throw new InvalidDataException("Invalid tram track point.");
                if (n > 0 && Hypot(x[i] - tx[n - 1], z[i] - tz[n - 1]) < 1e-4f) continue;
                tx[n] = x[i];
                tz[n] = z[i];
                ++n;
            }
            if (n < 2) throw new InvalidDataException("Tram track needs two distinct points.");
            count = n;
            px = new float[n];
            pz = new float[n];
            length = new float[n - 1];
            sum = new float[n];
            Array.Copy(tx, px, n);
            Array.Copy(tz, pz, n);
            float minx = px[0], maxx = px[0], minz = pz[0], maxz = pz[0];
            for (int i = 0; i < n; ++i)
            {
                minx = Min(minx, px[i]); maxx = Max(maxx, px[i]);
                minz = Min(minz, pz[i]); maxz = Max(maxz, pz[i]);
                if (i > 0)
                {
                    length[i - 1] = Hypot(px[i] - px[i - 1], pz[i] - pz[i - 1]);
                    sum[i] = sum[i - 1] + length[i - 1];
                }
            }
            minX = minx - Reach;
            minZ = minz - Reach;
            cellsX = (int)((maxx + Reach - minX) / Cell) + 1;
            cellsZ = (int)((maxz + Reach - minZ) / Cell) + 1;
            // Two passes build a dense grid of segments within Reach of each cell.
            cellStart = new int[cellsX * cellsZ + 1];
            Fill(null);
            for (int c = 0; c < cellsX * cellsZ; ++c) cellStart[c + 1] += cellStart[c];
            cellItems = new int[cellStart[cellsX * cellsZ]];
            Fill(new int[cellsX * cellsZ]);
        }

        void Fill(int[] fill)
        {
            for (int i = 0; i < count - 1; ++i)
            {
                int x0 = CellOf(Min(px[i], px[i + 1]) - Reach, minX, cellsX);
                int x1 = CellOf(Max(px[i], px[i + 1]) + Reach, minX, cellsX);
                int z0 = CellOf(Min(pz[i], pz[i + 1]) - Reach, minZ, cellsZ);
                int z1 = CellOf(Max(pz[i], pz[i + 1]) + Reach, minZ, cellsZ);
                for (int cz = z0; cz <= z1; ++cz)
                    for (int cx = x0; cx <= x1; ++cx)
                    {
                        int c = cz * cellsX + cx;
                        if (fill == null) ++cellStart[c + 1];
                        else cellItems[cellStart[c] + fill[c]++] = i;
                    }
            }
        }

        static int CellOf(float v, float min, int cells) => Math.Max(0, Math.Min(cells - 1, (int)((v - min) / Cell)));

        static float Hypot(float x, float z) => Sqrt(x * x + z * z);

        static (float[], float[]) Parse(string csv)
        {
            if (csv == null) throw new ArgumentNullException(nameof(csv));
            var lines = csv.Split('\n');
            var x = new float[lines.Length];
            var z = new float[lines.Length];
            int n = 0;
            for (int i = 1; i < lines.Length; ++i)
            {
                string line = lines[i].Trim();
                if (line.Length == 0) continue;
                var cell = line.Split(',');
                if (cell.Length < 2
                    || !float.TryParse(cell[0], NumberStyles.Float, CultureInfo.InvariantCulture, out x[n])
                    || !float.TryParse(cell[1], NumberStyles.Float, CultureInfo.InvariantCulture, out z[n]))
                    throw new InvalidDataException("Invalid tram track row.");
                ++n;
            }
            Array.Resize(ref x, n);
            Array.Resize(ref z, n);
            return (x, z);
        }

        // Forgets every wheel. Call after a teleport, respawn or scene reset.
        public void Reset()
        {
            Array.Clear(known, 0, known.Length);
            Array.Clear(side, 0, side.Length);
            Array.Clear(covered, 0, covered.Length);
            Array.Clear(pending, 0, pending.Length);
            pulseCount = 0;
        }

        // Signed distance of wheel w to the mapped line in metres, positive on the
        // right of increasing row order. NaN until the wheel has been covered.
        public float Lateral(int wheel) => covered[wheel] ? lateral[wheel] : float.NaN;

        // Metres along the track nearest to wheel w, or NaN when not covered.
        public float Along(int wheel) => covered[wheel] ? along[wheel] : float.NaN;

        // True when the wheel is on the track corridor (within Reach and both ends).
        public bool Covered(int wheel) => covered[wheel];

        // True when the wheel centre is within the dead band of either rail.
        public bool OnRail(int wheel) => covered[wheel]
            && (Abs(Abs(lateral[wheel]) - HalfGauge) <= Hysteresis);

        // Advances one step. Positions are world metres of each wheel centre,
        // in a stable order. Returns the number of pulses, also in PulseCount.
        // No allocation. Invalid, zero or negative dt leaves all state alone.
        public int Step(float dt, float[] wheelX, float[] wheelZ, int wheels)
        {
            pulseCount = 0;
            ++frame;
            if (wheelX == null || wheelZ == null) throw new ArgumentNullException(wheelX == null ? nameof(wheelX) : nameof(wheelZ));
            if (wheels < 0 || wheels > MaxWheels || wheels > wheelX.Length || wheels > wheelZ.Length)
                throw new ArgumentOutOfRangeException(nameof(wheels));
            if (!(dt > 0f) || float.IsInfinity(dt)) return 0;
            for (int w = 0; w < wheels; ++w)
            {
                bool gap = dt > MaxDelta;
                float x = wheelX[w], z = wheelZ[w];
                bool valid = !(float.IsNaN(x) || float.IsNaN(z) || float.IsInfinity(x) || float.IsInfinity(z));
                if (valid && known[w] && Hypot(x - lastX[w], z - lastZ[w]) > MaxStep) gap = true;
                if (!valid || !Locate(x, z, out float d, out float s))
                {
                    Forget(w);
                    continue;
                }
                lateral[w] = d;
                along[w] = s;
                covered[w] = true;
                if (gap || !known[w])
                {
                    Learn(w, d);
                    known[w] = true;
                    lastX[w] = x; lastZ[w] = z; lastLateral[w] = d; lastAlong[w] = s;
                    continue;
                }
                float cross = Abs(d - lastLateral[w]) / dt;
                float strength = Min(1f, cross / FullSpeed);
                // Left rail sits at -HalfGauge, right rail at +HalfGauge. Report them
                // in the order travelled.
                bool rising = d > lastLateral[w];
                int first = pulseCount;
                for (int k = 0; k < 2; ++k)
                {
                    int rail = rising == (k == 0) ? -1 : 1;
                    int slot = w * 2 + (rail < 0 ? 0 : 1);
                    float e = d - rail * HalfGauge;
                    int now = side[slot];
                    if (now == 0)
                    {
                        if (Abs(e) > Hysteresis) side[slot] = (sbyte)(e > 0 ? 1 : -1);
                        continue;
                    }
                    // A touch at zero keeps the pending crossing. Only a return
                    // to the original side counts as a retreat.
                    if (e * now < 0f && !pending[slot])
                    {
                        // The rail line was crossed in this step. Remember where, in
                        // case the dead band delays the confirmation to a later step.
                        pending[slot] = true;
                        pendAt[slot] = Crossing(w, rail, s);
                        pendFrac[slot] = Fraction(w, rail, d);
                        pendFrame[slot] = frame;
                        pendStrength[slot] = strength;
                        pendCross[slot] = cross;
                        pendInward[slot] = rail * (d - lastLateral[w]) < 0f;
                    }
                    else if (e * now > 0f && pending[slot])
                    {
                        // The wheel went back over the line before leaving the dead
                        // band. Nothing was confirmed, so nothing is reported.
                        pending[slot] = false;
                    }
                    if (e * now < -Hysteresis)
                    {
                        side[slot] = (sbyte)-now;
                        if (!pending[slot])
                        {
                            // No remembered crossing (cannot normally happen):
                            // interpolate within this step only.
                            pendAt[slot] = Crossing(w, rail, s);
                            pendFrac[slot] = Fraction(w, rail, d);
                            pendFrame[slot] = frame;
                            pendStrength[slot] = strength;
                            pendCross[slot] = cross;
                            pendInward[slot] = rail * (d - lastLateral[w]) < 0f;
                        }
                        pending[slot] = false;
                        pulses[pulseCount++] = new RailPulse(w, rail, pendStrength[slot], pendCross[slot], pendInward[slot], pendAt[slot]);
                        pulseKey[pulseCount - 1] = pendFrame[slot] + pendFrac[slot];
                    }
                }
                // Two pulses of one wheel are given in the order crossed, which a
                // delayed confirmation can disturb.
                if (pulseCount - first == 2 && pulseKey[first + 1] < pulseKey[first])
                {
                    var tmp = pulses[first]; pulses[first] = pulses[first + 1]; pulses[first + 1] = tmp;
                }
                lastX[w] = x; lastZ[w] = z; lastLateral[w] = d; lastAlong[w] = s;
            }
            // Wheels no longer supplied are forgotten.
            for (int w = wheels; w < MaxWheels; ++w) Forget(w);
            return pulseCount;
        }

        // Along-track position where wheel w was on the rail line between the
        // previous and the current sample: linear interpolation, clamped to the two
        // samples so it can never extrapolate. On a bend this is the chord between
        // two stations, which is exact on a straight line and, at tram speeds
        // (a few cm of lateral travel per frame), differs from the true arc by far
        // less than the Along tolerance of a rail clack.
        float Crossing(int w, int rail, float s)
        {
            float f = Fraction(w, rail, lateral[w]);
            return lastAlong[w] + f * (s - lastAlong[w]);
        }

        float Fraction(int w, int rail, float d)
        {
            float span = d - lastLateral[w];
            if (!(Abs(span) > 1e-9f)) return 1f;
            float f = (rail * HalfGauge - lastLateral[w]) / span;
            return f < 0f ? 0f : f > 1f ? 1f : f;
        }

        void Learn(int w, float d)
        {
            Array.Clear(pending, w * 2, 2);
            for (int r = 0; r < 2; ++r)
            {
                float e = d - (r == 0 ? -HalfGauge : HalfGauge);
                side[w * 2 + r] = (sbyte)(Abs(e) > Hysteresis ? (e > 0 ? 1 : -1) : 0);
            }
        }

        void Forget(int w)
        {
            known[w] = false;
            covered[w] = false;
            pending[w * 2] = pending[w * 2 + 1] = false;
            side[w * 2] = side[w * 2 + 1] = 0;
        }

        // Nearest point on the polyline. Fails outside Reach or beyond the ends.
        bool Locate(float x, float z, out float signed, out float s)
        {
            signed = s = 0f;
            // Check bounds before converting large finite coordinates to integers.
            float cx = (x - minX) / Cell, cz = (z - minZ) / Cell;
            if (x < minX || z < minZ || cx >= cellsX || cz >= cellsZ) return false;
            int c = (int)cz * cellsX + (int)cx, best = -1;
            float bestD = float.MaxValue, bestT = 0f, bestRaw = 0f;
            for (int k = cellStart[c]; k < cellStart[c + 1]; ++k)
            {
                int i = cellItems[k];
                float ax = px[i], az = pz[i];
                float dx = px[i + 1] - ax, dz = pz[i + 1] - az;
                float raw = ((x - ax) * dx + (z - az) * dz) / (length[i] * length[i]);
                float t = raw < 0f ? 0f : raw > 1f ? 1f : raw;
                float qx = x - (ax + t * dx), qz = z - (az + t * dz);
                float d2 = qx * qx + qz * qz;
                if (d2 < bestD) { bestD = d2; best = i; bestT = t; bestRaw = raw; }
            }
            if (best < 0 || bestD > Reach * Reach) return false;
            // Past either end of the line, nothing is under the wheel.
            if (best == 0 && bestRaw < 0f) return false;
            if (best == count - 2 && bestRaw > 1f) return false;
            float nx, nz;
            RightNormal(best, out nx, out nz);
            if (bestT <= 0f && best > 0 || bestT >= 1f && best < count - 2)
            {
                // At a joint use the mean normal of both segments, which keeps the
                // distance and its sign continuous around the bend.
                int other = bestT <= 0f ? best - 1 : best + 1;
                RightNormal(other, out float ox, out float oz);
                float mx = nx + ox, mz = nz + oz, m = Hypot(mx, mz);
                if (m > 1e-3f) { nx = mx / m; nz = mz / m; }
            }
            float ex = x - (px[best] + bestT * (px[best + 1] - px[best]));
            float ez = z - (pz[best] + bestT * (pz[best + 1] - pz[best]));
            float dist = Sqrt(bestD);
            float dot = ex * nx + ez * nz;
            signed = dot >= 0f ? dist : -dist;
            s = sum[best] + bestT * length[best];
            return true;
        }

        void RightNormal(int i, out float nx, out float nz)
        {
            // For direction (dx, dz) with +X east and +Z north, right is (dz, -dx).
            nx = (pz[i + 1] - pz[i]) / length[i];
            nz = -(px[i + 1] - px[i]) / length[i];
        }
    }
}
