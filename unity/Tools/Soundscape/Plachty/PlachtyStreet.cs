using System;
using System.Numerics;

namespace PragueDrive
{
    // Copied to the audio thread by value. Distances are metres from the
    // listener to the nearest wall on each side; Side is the pan of that wall
    // in the listener's ears (-1 left, +1 right).
    internal struct PlachtyFrame
    {
        internal float Depth, WallA, SideA, WallB, SideB, Openness, Daylight;
        internal bool Blocked;
    }

    // Game-thread lookup into the precomputed wall table (PlachtyTable.g.cs).
    // No raycasts: a linear scan over 165 stations, no allocation.
    internal static partial class PlachtyPlaces
    {
        const float Full = 6f, Reach = 14f, EndFade = 16f, Cap = 40f;

        public static PlachtyFrame At(float x, float z, float rightX, float rightZ, bool blocked, float daylight)
        {
            var frame = new PlachtyFrame { Blocked = blocked };
            if (blocked || !(float.IsFinite(x) && float.IsFinite(z))) { frame.Blocked = true; return frame; }
            int best = -1;
            float bestD2 = Reach * Reach;
            for (int i = 0; i < X.Length; i++)
            {
                float dx = x - X[i], dz = z - Z[i];
                float d2 = dx * dx + dz * dz;
                if (d2 < bestD2) { bestD2 = d2; best = i; }
            }
            if (best < 0) return frame;
            float station = best * Step;
            float lateral = (x - X[best]) * LeftX[best] + (z - Z[best]) * LeftZ[best];
            float d = MathF.Sqrt(bestD2);
            float depth = Math.Clamp((Reach - d) / (Reach - Full), 0, 1);
            // Fade over the first and last metres so the joins to the shipped
            // streets keep their existing sound.
            depth *= Math.Clamp(station / EndFade, 0, 1) * Math.Clamp((Length - station) / EndFade, 0, 1);
            if (depth <= 0) return frame;
            float left = Math.Max(.5f, LeftWall[best] - lateral);
            float right = Math.Max(.5f, RightWall[best] + lateral);
            float rl = MathF.Sqrt(rightX * rightX + rightZ * rightZ);
            float pan = rl > 1e-4f ? (LeftX[best] * rightX + LeftZ[best] * rightZ) / rl : 0;
            frame.Depth = depth;
            frame.WallA = Math.Min(Cap, left);
            frame.SideA = Math.Clamp(pan, -1, 1);
            frame.WallB = Math.Min(Cap, right);
            frame.SideB = -frame.SideA;
            frame.Openness = Math.Clamp(Openness[best], 0, 1);
            frame.Daylight = float.IsFinite(daylight) ? Math.Clamp(daylight, 0, 1) : 0;
            return frame;
        }
    }

    // A single-wall slap on each side of a narrow street plus a quiet, open
    // city bed at broad corners. The send holds the player's motor and shoes
    // and the passing-traffic street send, all before their bus faders.
    internal sealed class PlachtyEcho
    {
        const float Speed = 343f, MaxWall = 40f;
        readonly int rate, size;
        readonly float[] line;
        readonly float dt, glide, hpPole, lpStep, lowStep, midStep, mid2Step;
        int write, written;
        float delayA, delayB, targetA, targetB;
        float levelA, levelB, panA, panB, depth, openness, bed;
        float tLevelA, tLevelB, tPanA, tPanB, tDepth, tOpen, tBed;
        float hp, hpIn, lp, bedLow, bedMid, bedMid2;
        uint seed = 0x2545F491u;
        long clock;
        public bool Active { get; private set; }

        public PlachtyEcho(int sampleRate)
        {
            rate = Math.Min(192000, Math.Max(16000, sampleRate));
            dt = 1f / rate;
            size = (int)(2 * MaxWall / Speed * rate) + 4;
            line = new float[size];
            glide = 1 - MathF.Exp(-dt / .25f);
            hpPole = MathF.Exp(-2 * MathF.PI * 130 * dt);
            lpStep = 1 - MathF.Exp(-2 * MathF.PI * 2600 * dt);
            lowStep = 1 - MathF.Exp(-2 * MathF.PI * 180 * dt);
            midStep = 1 - MathF.Exp(-2 * MathF.PI * 900 * dt);
            mid2Step = 1 - MathF.Exp(-2 * MathF.PI * 400 * dt);
        }

        public void Follow(in PlachtyFrame frame, bool reset)
        {
            if (reset || frame.Blocked) Clear();
            if (frame.Blocked) return;
            float d = float.IsFinite(frame.Depth) ? Math.Clamp(frame.Depth, 0, 1) : 0;
            if (!Active && d == 0) return;
            float wa = Wall(frame.WallA), wb = Wall(frame.WallB);
            float open = float.IsFinite(frame.Openness) ? Math.Clamp(frame.Openness, 0, 1) : 0;
            targetA = 2 * wa / Speed * rate;
            targetB = 2 * wb / Speed * rate;
            // Level falls with path length; a wide-open corner returns less.
            tLevelA = Reflect(wa, open);
            tLevelB = Reflect(wb, open);
            tPanA = Pan(frame.SideA);
            tPanB = Pan(frame.SideB);
            tDepth = d;
            tOpen = open;
            float day = float.IsFinite(frame.Daylight) ? Math.Clamp(frame.Daylight, 0, 1) : 0;
            tBed = d * open * (.35f + .65f * day);
            if (!Active)
            {
                delayA = targetA; delayB = targetB;
                levelA = tLevelA; levelB = tLevelB; panA = tPanA; panB = tPanB;
                depth = 0; openness = tOpen; bed = 0;
            }
            Active = true;
        }

        static float Wall(float w) => float.IsFinite(w) ? Math.Clamp(w, .5f, MaxWall) : MaxWall;
        static float Pan(float p) => float.IsFinite(p) ? Math.Clamp(p, -1, 1) : 0;
        static float Reflect(float wall, float open) => .30f * Math.Min(1, 3f / (wall + 1.5f)) * (1 - .55f * open);

        public void Clear()
        {
            if (!Active) return;
            write = written = 0;
            hp = hpIn = lp = bedLow = bedMid = bedMid2 = 0;
            depth = bed = 0;
            Active = false;
        }

        // Call once per output sample while Active, unless paused or muted.
        public void Mix(Vector2 motorSend, Vector2 shoeSend, float passSend, float cabin,
                        float engineGain, float ambientGain, ref float l, ref float r)
        {
            depth += glide * (tDepth - depth);
            delayA += glide * (targetA - delayA);
            delayB += glide * (targetB - delayB);
            levelA += glide * (tLevelA - levelA);
            levelB += glide * (tLevelB - levelB);
            panA += glide * (tPanA - panA);
            panB += glide * (tPanB - panB);
            openness += glide * (tOpen - openness);
            bed += glide * (tBed - bed);
            if (tDepth == 0 && depth < 1e-5f)
            {
                Clear();
                return;
            }

            float send = .5f * (motorSend.X + motorSend.Y) * engineGain
                       + (.5f * (shoeSend.X + shoeSend.Y) * 1.6f + .6f * passSend) * ambientGain;
            if (!float.IsFinite(send)) send = 0;
            // 130 Hz high-pass, 2.6 kHz low-pass: stone returns little rumble or hiss.
            float hpOut = hpPole * (hp + send - hpIn);
            hpIn = send; hp = hpOut;
            lp += lpStep * (hpOut - lp);
            line[write] = lp;
            float a = Tap(delayA), b = Tap(delayB);
            if (++write == size) write = 0;
            if (written < size) written++;

            float outside = depth * (1 - .62f * cabin);
            float ea = a * levelA * outside, eb = b * levelB * outside;
            // Equal-power pans with a little cross-feed so mono keeps both.
            l += ea * (.62f - .38f * panA) + eb * (.62f - .38f * panB);
            r += ea * (.62f + .38f * panA) + eb * (.62f + .38f * panB);

            // Distant city life: a slow low swell with a faint mid band, only
            // where the street opens out. Deterministic noise.
            clock++;
            if (bed > 1e-5f)
            {
                seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5;
                float n = (seed * (1f / 4294967296f)) * 2 - 1;
                bedLow += lowStep * (n - bedLow);
                bedMid += midStep * (n - bedMid);
                bedMid2 += mid2Step * (n - bedMid2);
                float lfo = .7f + .3f * MathF.Sin(2 * MathF.PI * .071f * (float)(clock * (double)dt));
                float city = (1.6f * bedLow + .5f * (bedMid - bedMid2)) * lfo * bed * .018f * ambientGain * (1 - .7f * cabin);
                l += city;
                r += city * .93f;
            }
        }

        float Tap(float delay)
        {
            int whole = (int)delay;
            if (written <= whole + 1) return 0;
            float frac = delay - whole;
            int i0 = write - whole, i1 = i0 - 1;
            if (i0 < 0) i0 += size;
            if (i1 < 0) i1 += size;
            return line[i0] + frac * (line[i1] - line[i0]);
        }
    }
}
