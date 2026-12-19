using System;
using System.Numerics;

namespace PragueDrive
{
    // Where the listener stands inside a mapped building passage or covered
    // way. Positions come from OpenStreetMap (PassageEcho.g.cs). Main thread.
    internal static class PassageField
    {
        // Half the walkable width plus the wall, then a blend out through the
        // portal. Beyond HalfWidth + Blend the listener is in the open.
        public const float HalfWidth = 1.3f, Blend = 2.2f;
        // Arcades are open on one side: weaker and shorter than a closed passage.
        public const float OpenWeight = .45f;

        // 0 outside, 1 deep inside a long closed passage. Short passages stay
        // below 1 so a doorway does not ring like a tunnel.
        public static float DepthAt(float x, float z)
        {
            if (!(float.IsFinite(x) && float.IsFinite(z))) return 0;
            float best = 0;
            foreach (var way in PassageSites.Ways)
            {
                var p = way.Points;
                float d = float.MaxValue, length = 0;
                for (int i = 0; i + 3 < p.Length; i += 2)
                {
                    float ax = p[i], az = p[i + 1], bx = p[i + 2], bz = p[i + 3];
                    float dx = bx - ax, dz = bz - az, l2 = dx * dx + dz * dz;
                    length += MathF.Sqrt(l2);
                    float t = l2 == 0 ? 0 : Math.Clamp(((x - ax) * dx + (z - az) * dz) / l2, 0, 1);
                    float ex = x - ax - t * dx, ez = z - az - t * dz;
                    d = Math.Min(d, MathF.Sqrt(ex * ex + ez * ez));
                }
                if (d >= HalfWidth + Blend) continue;
                float edge = Math.Clamp((HalfWidth + Blend - d) / Blend, 0, 1);
                edge = edge * edge * (3 - 2 * edge);
                float size = Math.Clamp((length - 4) / 8, .35f, 1);
                best = Math.Max(best, edge * size * (way.Open ? OpenWeight : 1));
            }
            return best;
        }
    }

    // Stone tunnel tail: four damped combs plus two allpasses, and two early
    // slaps from the walls. Fed with the shoe send, returned in stereo. All
    // buffers are made once; Mix allocates nothing.
    internal sealed class PassageRoom
    {
        public const float TailSeconds = 1.6f;
        readonly int rate;
        readonly float[] c0, c1, c2, c3, a0, a1, slap;
        readonly int[] cn = new int[4];
        readonly int n0, n1, n2, n3, na0, na1, ns;
        int i0, i1, i2, i3, ia0, ia1, isl, quiet;
        readonly float combFeedback;
        float damp0, damp1, damp2, damp3;
        float cover, coverTarget, step;
        public bool Active { get; private set; }

        public PassageRoom(int sampleRate)
        {
            rate = sampleRate;
            n0 = Samples(.0173f); n1 = Samples(.0239f); n2 = Samples(.0291f); n3 = Samples(.0377f);
            na0 = Samples(.0051f); na1 = Samples(.0077f);
            ns = Samples(.0137f);
            c0 = new float[n0]; c1 = new float[n1]; c2 = new float[n2]; c3 = new float[n3];
            a0 = new float[na0]; a1 = new float[na1]; slap = new float[ns];
            // Feedback 0.80 at the mean comb delay of 26 ms gives about 0.8 s
            // to -60 dB before the in-loop damping shortens the highs.
            combFeedback = .80f;
        }

        int Samples(float s) => Math.Max(2, (int)MathF.Round(s * rate));
        public float Cover => cover;

        public void Clear()
        {
            Array.Clear(c0, 0, c0.Length); Array.Clear(c1, 0, c1.Length); Array.Clear(c2, 0, c2.Length); Array.Clear(c3, 0, c3.Length);
            Array.Clear(a0, 0, a0.Length); Array.Clear(a1, 0, a1.Length); Array.Clear(slap, 0, slap.Length);
            damp0 = damp1 = damp2 = damp3 = 0;
            cover = coverTarget = 0;
            quiet = 0;
            Active = false;
        }

        // Called once per game frame. The ramp covers 30 ms so a step across
        // the portal never clicks.
        public void Follow(float depth, bool reset)
        {
            if (reset) Clear();
            depth = float.IsFinite(depth) ? Math.Clamp(depth, 0, 1) : 0;
            if (!Active && depth == 0) return;
            if (!Active) cover = depth; // first entry from silence: no ramp from zero
            coverTarget = depth;
            step = (coverTarget - cover) / Math.Max(1, (int)(rate * .03f));
            Active = true;
        }

        // shoes: the dry shoe send before its bus fader. Adds the return to l, r.
        public void Mix(Vector2 shoes, float ambient, ref float l, ref float r)
        {
            if (!Active) return;
            cover += step;
            if ((step > 0 && cover > coverTarget) || (step < 0 && cover < coverTarget)) cover = coverTarget;
            float feed = cover * (shoes.X + shoes.Y) * .5f;
            // Early slaps from the two walls: left 9 ms, right 13.7 ms.
            int s0 = isl - Samples(.0091f); if (s0 < 0) s0 += ns;
            float earlyL = slap[s0], earlyR = slap[isl];
            slap[isl] = feed;
            if (++isl >= ns) isl = 0;

            float sum = 0;
            sum += Comb(c0, n0, ref i0, ref damp0, feed);
            sum += Comb(c1, n1, ref i1, ref damp1, feed * .93f);
            sum += Comb(c2, n2, ref i2, ref damp2, feed * .87f);
            sum += Comb(c3, n3, ref i3, ref damp3, feed * .8f);
            sum *= .25f;
            sum = Allpass(a0, na0, ref ia0, sum);
            sum = Allpass(a1, na1, ref ia1, sum);
            float wet = sum;
            float gain = .85f;
            float lo = wet + .32f * earlyL - .12f * earlyR;
            float ro = wet + .32f * earlyR - .12f * earlyL;
            // The tail follows the street ambience a little so a loud street at
            // the portal covers it, without cutting the tail off.
            float duck = 1 - .3f * Math.Clamp(ambient, 0, 1);
            if (!float.IsFinite(lo) || !float.IsFinite(ro)) { Clear(); return; }
            l += gain * duck * lo;
            r += gain * duck * ro;
            if (coverTarget == 0 && cover == 0)
            {
                // The input is gone. Let the tail ring out, then switch off.
                if (++quiet > (int)(TailSeconds * rate)) Clear();
            }
            else quiet = 0;
        }

        float Comb(float[] line, int n, ref int index, ref float lp, float input)
        {
            float y = line[index];
            // One-pole damping in the loop: stone returns lose the highs first.
            lp += .42f * (y - lp);
            line[index] = input + combFeedback * lp;
            if (++index >= n) index = 0;
            return y;
        }

        static float Allpass(float[] line, int n, ref int index, float x)
        {
            float d = line[index];
            float y = d - .6f * x;
            line[index] = x + .6f * d;
            if (++index >= n) index = 0;
            return y;
        }
    }
}
