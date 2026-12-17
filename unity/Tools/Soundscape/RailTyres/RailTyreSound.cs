using System;
using static System.MathF;

namespace PragueDrive
{
    // What the rail tyre layer needs from the frame the drive sound already
    // publishes. Every field is copied from DriveFrame in the hook.
    internal struct RailTyreFrame
    {
        // Car speed in m/s (sign ignored), ordinary 0..1 drive volume.
        public float Speed, Volume;
        // 0 dry .. 1 standing water: DriveFrame.Rain * DriveFrame.RainRoadCover.
        public float Wet;
        public bool Cockpit, Crossover, Paused;
    }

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
        // RailCrossings.FullSpeed: Strength 1 means 8 m/s across the rail.
        const float FullSpeed = 8f;
        const float GtWheel = .309f, CrossoverWheel = .32391f;

        struct Voice
        {
            public int Delay, Age, Length, Slot;
            public float Gain, Pan;
            // Thump and two tick modes as decaying two-pole resonators.
            public float T1, T2, Tc, Tr;
            public float A1, A2, Ac, Ar;
            public float B1, B2, Bc, Br;
            public int Edge;
            public float Tick, Scrub, Splash, ImpA, ImpB;
            public int ScrubLength, SplashLength;
            public float Band1, Band2, BandF, BandQ, High;
            public bool Live;
        }

        readonly int rate;
        readonly float dt;
        readonly Voice[] voices = new Voice[8];
        readonly double[] lastHit = new double[8], lastShallow = new double[8];
        uint noise;
        double railTime;
        int generation;
        float cabin, lpL, lpR, fade = 1;
        readonly float cabinStep, lpCoeff, fadeStep, noiseScale, highCoeff;

        public int Started { get; private set; }
        public int Shallow { get; private set; }
        public int Suppressed { get; private set; }

        public RailTyreSound(int sampleRate, uint seed = 0x2C1B3C6Du)
        {
            if (sampleRate < 8000 || sampleRate > 384000) throw new ArgumentOutOfRangeException(nameof(sampleRate));
            rate = sampleRate;
            dt = 1f / sampleRate;
            noise = seed == 0 ? 1u : seed;
            cabinStep = dt / .02f;
            fadeStep = dt / .002f;
            // One-pole low-pass at 850 Hz for the cabin path.
            lpCoeff = 1 - Exp(-2 * PI * 850 * dt);
            highCoeff = 1 - Exp(-2 * PI * 2500 * dt);
            noiseScale = Sqrt(sampleRate / 48000f);
            Clear();
        }

        void Clear()
        {
            for (int i = 0; i < voices.Length; i++) voices[i] = default;
            for (int i = 0; i < lastHit.Length; i++) lastHit[i] = lastShallow[i] = double.NegativeInfinity;
        }

        // Adds the layer into data (interleaved, any channel count >= 1).
        public void Render(float[] data, int channels, in RailFrame rails, in RailTyreFrame frame)
        {
            if (data == null) throw new ArgumentNullException(nameof(data));
            if (channels < 1) throw new ArgumentOutOfRangeException(nameof(channels));
            bool muted = frame.Paused || !(frame.Volume > 0);
            if (rails.Generation != generation || muted)
            {
                // Teleport, respawn, pause or zero volume: forget pending
                // attacks and silence what rings within 2 ms.
                if (rails.Generation != generation) for (int i = 0; i < lastHit.Length; i++)
                    lastHit[i] = lastShallow[i] = double.NegativeInfinity;
                generation = rails.Generation;
                railTime = 0;
                for (int i = 0; i < voices.Length; i++)
                    if (voices[i].Delay > 0) voices[i].Live = false;
            }
            if (!muted && rails.Time > railTime)
            {
                double start = Math.Max(railTime, rails.Time - .1);
                Strike(0, rails.FrontLeftA, start, frame);
                Strike(1, rails.FrontLeftB, start, frame);
                Strike(2, rails.FrontRightA, start, frame);
                Strike(3, rails.FrontRightB, start, frame);
                Strike(4, rails.RearLeftA, start, frame);
                Strike(5, rails.RearLeftB, start, frame);
                Strike(6, rails.RearRightA, start, frame);
                Strike(7, rails.RearRightB, start, frame);
            }
            railTime = rails.Time;
            float target = frame.Cockpit ? 1 : 0;
            float volume = Math.Clamp(frame.Volume, 0, 1);
            int frames = data.Length / channels;
            for (int n = 0; n < frames; n++)
            {
                if (muted) { fade -= fadeStep; if (fade <= 0) { fade = 0; KillAll(); } }
                else fade = 1;
                cabin += Math.Clamp(target - cabin, -cabinStep, cabinStep);
                float l = 0, r = 0;
                for (int i = 0; i < voices.Length; i++)
                {
                    if (!voices[i].Live) continue;
                    float v = Next(ref voices[i]);
                    l += v * (1 - voices[i].Pan);
                    r += v * (1 + voices[i].Pan);
                }
                lpL += lpCoeff * (l - lpL);
                lpR += lpCoeff * (r - lpR);
                // The cabin keeps the thump and loses the bright tick, 5.2 dB down.
                float g = volume * fade;
                float outL = g * (l + cabin * (.55f * lpL - l));
                float outR = g * (r + cabin * (.55f * lpR - r));
                int at = n * channels;
                if (channels == 1) data[at] += .5f * (outL + outR);
                else
                {
                    data[at] += outL;
                    data[at + 1] += outR;
                }
            }
        }

        void KillAll()
        {
            for (int i = 0; i < voices.Length; i++) voices[i].Live = false;
        }

        void Strike(int slot, RailFrame.Hit hit, double start, in RailTyreFrame frame)
        {
            if (hit.Time <= railTime || hit.Time < start - .04) return;
            float speed = Abs(frame.Speed);
            if (!(speed >= MinSpeed) || !(hit.Strength > 0)) { Suppressed++; return; }
            if (hit.Time - lastHit[slot] < Refractory) { Suppressed++; return; }
            float cross = hit.Strength * FullSpeed;
            float along = Max(speed, cross);
            float sinA = Math.Clamp(cross / along, 0, 1);
            bool shallow = sinA < Sin(ShallowDegrees * PI / 180);
            if (shallow && hit.Time - lastShallow[slot] < ShallowRepeat) { Suppressed++; return; }
            lastHit[slot] = hit.Time;
            if (shallow) { lastShallow[slot] = hit.Time; Shallow++; }
            Started++;

            float wet = Math.Clamp(frame.Wet, 0, 1);
            float speedN = Math.Clamp(speed / 14f, 0, 1.2f);
            bool rear = slot >= 4;
            float wheel = GtWheel / (frame.Crossover ? CrossoverWheel : GtWheel);
            ref var v = ref voices[slot];
            v = default;
            v.Live = true;
            v.Slot = slot;
            v.Delay = Math.Max(0, (int)Math.Round((hit.Time - start) * rate));
            v.Pan = (slot & 2) == 0 ? -.38f : .38f;
            v.Gain = .075f * Sqrt(Max(speedN, .02f)) * (rear ? .88f : 1f) * (shallow ? .45f : 1f);
            float pitch = wheel * (rear ? .94f : 1f);

            // Thump: 95..120 Hz, 28 ms decay. Shallow hits have no thump.
            Tune(105 * pitch * (.9f + .2f * Min(speedN, 1)), .028f, out v.Tc, out v.Tr);
            v.T1 = shallow ? 0 : Sin(2 * PI * 105 * pitch * dt);
            // Two tick modes, half the ring when wet.
            float ring = wet > .5f ? .007f : .014f - .014f * wet * .5f;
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
            if (v.Delay > 0) { v.Delay--; return 0; }
            int a = v.Age++;
            if (a >= v.Length) { v.Live = false; return 0; }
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
