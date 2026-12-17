using System;
using static System.MathF;

namespace PragueDrive
{
    // Original procedural tyre-over-rail sound, one short voice per wheel and
    // rail, driven by the RailFrame that WheelRails already produces from the
    // production RailCrossings detector. Nothing here reads geometry.
    //
    // Each voice has four parts, all synthesised:
    //  - a low tyre thump (carcass hitting the rail head),
    //  - a pair of short metallic ticks, the tread meeting the near and far
    //    edge of the groove; the gap between them is the groove width over the
    //    sideways speed, so a square crossing clicks and a shallow one smears,
    //  - a band of scrub noise whose length also grows as the angle flattens,
    //  - on a wet road, a short high splash; wet ticks ring for half as long.
    // Crossings flatter than ShallowDegrees (running along a rail, a lane
    // change, a wobble on the line) only get a soft scrub, at most one per
    // wheel and rail every ShallowRepeat seconds, so tracking a rail never
    // turns into a stream of clacks. No voice lasts longer than MaxVoice.
    //
    // Audio thread only. No allocation after construction.
    internal sealed class RailTyreSound
    {
        public const float ShallowDegrees = 6f, ShallowRepeat = 1.5f, Refractory = .12f;
        public const float MinSpeed = .5f, MaxVoice = .17f, GrooveWidth = .04f;
        static readonly float ShallowSin = Sin(ShallowDegrees * PI / 180);

        struct Voice
        {
            public int Delay, Age, Length;
            public float Gain, Pan;
            // Thump and two tick modes as decaying two-pole resonators.
            public float T1, T2, Tc, Tr;
            public float A1, A2, Ac, Ar;
            public float B1, B2, Bc, Br;
            public int Edge;
            public float Tick, Scrub, Splash, ImpA, ImpB;
            public int ScrubLength, SplashLength;
            public float Band1, Band2, BandF, BandQ, High;
        }

        readonly int rate;
        readonly float dt;
        readonly Voice[] voices = new Voice[16];
        readonly double[] lastHit = new double[16], lastShallow = new double[16];
        uint noise;
        double railTime;
        int generation, activeBits;
        bool held;
        float lpL, lpR, fade = 1;
        readonly float lpCoeff, fadeStep, noiseScale, highCoeff;

        public bool Active => activeBits != 0;

        public int Started { get; private set; }
        public int Shallow { get; private set; }
        public int Suppressed { get; private set; }

        public RailTyreSound(int sampleRate, uint seed = 0x2C1B3C6Du)
        {
            if (sampleRate < 8000 || sampleRate > 384000) throw new ArgumentOutOfRangeException(nameof(sampleRate));
            rate = sampleRate;
            dt = 1f / sampleRate;
            noise = seed == 0 ? 1u : seed;
            fadeStep = dt / .002f;
            // One-pole low-pass at 850 Hz for the cabin path.
            lpCoeff = 1 - Exp(-2 * PI * 850 * dt);
            highCoeff = 1 - Exp(-2 * PI * 2500 * dt);
            noiseScale = Sqrt(sampleRate / 48000f);
            ForgetContacts();
        }

        void ForgetContacts()
        {
            for (int i = 0; i < lastHit.Length; i++) lastHit[i] = lastShallow[i] = double.NegativeInfinity;
        }

        public void Silence()
        {
            activeBits = 0;
            lpL = lpR = 0;
        }

        public void Prepare(in RailFrame rails, float speed, float wet, bool crossover, bool paused)
        {
            if (rails.Generation != generation)
            {
                generation = rails.Generation;
                railTime = 0;
                ForgetContacts();
                if (!paused) Silence();
            }
            if (paused)
            {
                // Cancel future attacks, but fade an already audible one.
                if (!held && Active)
                    for (int i = 0; i < voices.Length; i++)
                        if (voices[i].Age == 0) activeBits &= ~(1 << i);
            }
            else
            {
                if (held) { Silence(); fade = 1; }
                if (rails.Time > railTime && speed >= MinSpeed)
                {
                    double start = Math.Max(railTime, rails.Time - .1);
                    PrepareTrack(rails.Outward, 0, start, speed, wet, crossover);
                    PrepareTrack(rails.Parallel, 8, start, speed, wet, crossover);
                }
            }
            held = paused;
            railTime = rails.Time;
        }

        void PrepareTrack(in RailFrame.Track track, int slot, double start, float speed, float wet, bool crossover)
        {
            Strike(slot,     track.FrontLeftA,  start, speed, wet, crossover);
            Strike(slot + 1, track.FrontLeftB,  start, speed, wet, crossover);
            Strike(slot + 2, track.FrontRightA, start, speed, wet, crossover);
            Strike(slot + 3, track.FrontRightB, start, speed, wet, crossover);
            Strike(slot + 4, track.RearLeftA,   start, speed, wet, crossover);
            Strike(slot + 5, track.RearLeftB,   start, speed, wet, crossover);
            Strike(slot + 6, track.RearRightA, start, speed, wet, crossover);
            Strike(slot + 7, track.RearRightB, start, speed, wet, crossover);
        }

        public void Mix(float cabin, float roadGain, ref float left, ref float right)
        {
            if (held)
            {
                fade = Max(0, fade - fadeStep);
                if (fade == 0) { Silence(); return; }
            }
            float l = 0, r = 0;
            for (int i = 0; i < voices.Length; i++)
            {
                int voice = 1 << i;
                if ((activeBits & voice) == 0) continue;
                ref var v = ref voices[i];
                if (v.Delay > 0) { v.Delay--; continue; }
                if (v.Age >= v.Length) { activeBits &= ~voice; continue; }
                float sample = Next(ref v);
                l += sample * (1 - v.Pan);
                r += sample * (1 + v.Pan);
            }
            lpL += lpCoeff * (l - lpL);
            lpR += lpCoeff * (r - lpR);
            float g = roadGain * fade;
            left += g * (l + cabin * (.55f * lpL - l));
            right += g * (r + cabin * (.55f * lpR - r));
            if (!Active) lpL = lpR = 0;
        }

        void Strike(int slot, in RailFrame.Hit hit, double start, float speed, float wet, bool crossover)
        {
            if (hit.Confirmed <= railTime || hit.Confirmed < start - .04) return;
            float cross = hit.CrossSpeed;
            if (!(cross > 0 && cross < float.PositiveInfinity)) return;
            if (hit.Time - lastHit[slot] < Refractory) { Suppressed++; return; }
            float sinA = cross / Max(speed, cross);
            bool shallow = sinA < ShallowSin;
            if (shallow && hit.Time - lastShallow[slot] < ShallowRepeat) { Suppressed++; return; }
            lastHit[slot] = hit.Time;
            if (shallow) { lastShallow[slot] = hit.Time; Shallow++; }
            Started++;

            float speedN = Math.Clamp(speed / 14f, 0, 1.2f);
            bool rear = (slot & 4) != 0;
            float wheel = crossover ? DriveModel.TyreRadius / DriveModel.CrossoverTyreRadius : 1;
            ref var v = ref voices[slot];
            v = default;
            activeBits |= 1 << slot;
            v.Delay = Math.Max(0, (int)Math.Round((hit.Time - start) * rate));
            v.Pan = (slot & 2) == 0 ? -.38f : .38f;
            v.Gain = .075f * Sqrt(Max(speedN, .02f)) * (rear ? .88f : 1f) * (shallow ? .45f : 1f);
            float pitch = wheel * (rear ? .94f : 1f);

            // Thump: 95..120 Hz, 28 ms decay. Shallow hits have no thump.
            Tune(105 * pitch * (.9f + .2f * Min(speedN, 1)), .028f, out v.Tc, out v.Tr);
            v.T1 = shallow ? 0 : Sin(2 * PI * 105 * pitch * dt);
            // Two tick modes, half the ring when wet.
            float ring = .014f * (1 - .5f * wet);
            Tune(1530 * pitch, ring, out v.Ac, out v.Ar);
            Tune(2710 * pitch, ring * .8f, out v.Bc, out v.Br);
            v.Tick = shallow ? 0 : .45f * (.4f + .6f * sinA);
            v.ImpA = v.Tick * Sin(2 * PI * 1530 * pitch * dt);
            v.ImpB = .6f * v.Tick * Sin(2 * PI * 2710 * pitch * dt);
            v.A1 = v.ImpA;
            v.B1 = v.ImpB;
            v.Edge = Math.Min((int)(rate * .03f), Math.Max((int)(rate * .002f), (int)(rate * GrooveWidth / Max(cross, .01f))));

            v.Scrub = .08f + .35f * (1 - sinA);
            v.ScrubLength = (int)(rate * Math.Clamp(.05f / Max(cross, .01f), .006f, .09f));
            float f = 1100 * pitch, q = 1.2f;
            v.BandF = 2 * Sin(PI * Min(f * dt, .24f));
            v.BandQ = 1 / q;

            v.Splash = .5f * wet * Sqrt(Min(speedN, 1));
            v.SplashLength = (int)(rate * .045f);

            int ringEnd = v.Edge + (int)(rate * 6 * ring);
            v.Length = Math.Min((int)(rate * MaxVoice),
                Math.Max(Math.Max(ringEnd, (int)(rate * 5 * .028f)), Math.Max(v.ScrubLength, v.SplashLength)));
        }

        void Tune(float hz, float tau, out float c, out float r)
        {
            r = Exp(-dt / tau);
            c = 2 * r * Cos(2 * PI * Min(hz * dt, .45f));
        }

        float Noise()
        {
            noise ^= noise << 13;
            noise ^= noise >> 17;
            noise ^= noise << 5;
            return (noise >> 8) * (1f / 8388608f) - 1f;
        }

        float Next(ref Voice v)
        {
            int a = v.Age++;
            // Thump resonator: y[n] = c y[n-1] - r^2 y[n-2].
            float thump = v.T1;
            v.T1 = v.Tc * v.T1 - v.Tr * v.Tr * v.T2;
            v.T2 = thump;
            // Ticks: restrike both modes at the far groove edge.
            if (a == v.Edge && v.Tick > 0)
            {
                v.A1 += .7f * v.ImpA;
                v.B1 += .7f * v.ImpB;
            }
            float tick = v.A1 + v.B1;
            float na = v.Ac * v.A1 - v.Ar * v.Ar * v.A2; v.A2 = v.A1; v.A1 = na;
            float nb = v.Bc * v.B1 - v.Br * v.Br * v.B2; v.B2 = v.B1; v.B1 = nb;
            float s = thump + 1.6f * tick;
            // Equal noise loudness in the audible band at any device rate.
            float n = noiseScale * Noise();
            if (a < v.ScrubLength)
            {
                // Chamberlin band-pass with a sine-shaped envelope.
                v.Band1 += v.BandF * v.Band2;
                float high = n - v.Band1 - v.BandQ * v.Band2;
                v.Band2 += v.BandF * high;
                s += v.Scrub * v.Band2 * Sin(PI * a / v.ScrubLength);
            }
            if (a < v.SplashLength && v.Splash > 0)
            {
                float hp = n - v.High;
                v.High += highCoeff * hp;
                float e = 1 - (float)a / v.SplashLength;
                s += v.Splash * hp * e * e;
            }
            // 3 ms fade at the hard end.
            int left = v.Length - a;
            float end = left < rate * .003f ? left / (rate * .003f) : 1;
            float attack = a < rate * .0015f ? a / (rate * .0015f) : 1;
            return v.Gain * s * end * attack;
        }
    }
}
