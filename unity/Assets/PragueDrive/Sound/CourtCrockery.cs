using System;

namespace PragueDrive
{
    /// <summary>
    /// The Ženské domovy court ceramics as a small physical scene instead of
    /// single clinks. A fixed set of objects (plates, bowls, mugs, cutlery,
    /// a wire drainer and a worktop) each keep their own four modes for the
    /// whole session. Every action is a short chain of contacts: a plate
    /// set on a pile bounces with a restitution, a mug rocks on its rim,
    /// cutlery rattles into the drainer, a bowl nests with a short scrape.
    /// Contact speed and strike position change the brightness and the mode
    /// balance of each hit, so repeats of the same object differ.
    ///
    /// Uses the existing <see cref="HillCourtsListener"/> court fields
    /// (level, pan, corner) and the same pause, teleport and settle rules as
    /// <see cref="HillCourtsSound"/>. Original code: modal resonators and
    /// filtered noise only. No samples, voices or loops. No allocation
    /// after construction; deterministic for a seed at any block size.
    /// </summary>
    internal sealed class CourtCrockery
    {
        /// <summary>Output scale, matched to the production court layer's
        /// long-term level (see README, A/B table).</summary>
        public const float Loudness = .040f;
        public const float TeleportMetres = HillCourtsSound.TeleportMetres;
        public const float SettleSeconds = HillCourtsSound.SettleSeconds;

        const int VoiceCount = 24, QueueSize = 32;

        public enum Act : byte { None, Plate, Mug, Cutlery, Bowl }
        enum Mat : byte { Stoneware, Porcelain, Steel, Wire, Wood }

        struct Item
        {
            public Mat Mat;
            public float F0, R1, R2, R3;      // fundamental and mode ratios
            public float D0, D1, D2, D3;      // e-fold decay, seconds
            public float Gain;
        }

        struct Contact
        {
            public long At;                   // sample clock
            public byte Item, Partner;        // Partner 255: none
            public float Speed, Pos, Scrape;
        }

        struct Voice
        {
            public bool On;
            public int Age, Length;
            public float Click, ClickDecay, Scrape, ScrapeLength;
            public Biquad Band;
            public double Re0, Im0, Re1, Im1, Re2, Im2, Re3, Im3;
            public double Cr0, Ci0, Cr1, Ci1, Cr2, Ci2, Cr3, Ci3;
        }

        struct Biquad
        {
            float b0, b2, a1, a2, z1, z2;
            public void BandPass(float hz, float q, float rate)
            {
                float w = 2 * MathF.PI * Math.Min(hz, .45f * rate) / rate;
                float alpha = MathF.Sin(w) / (2 * q), a0 = 1 + alpha;
                b0 = alpha / a0; b2 = -alpha / a0;
                a1 = -2 * MathF.Cos(w) / a0; a2 = (1 - alpha) / a0;
                z1 = z2 = 0;
            }
            public float Next(float x)
            {
                float y = b0 * x + z1;
                z1 = -a1 * y + z2;
                z2 = b2 * x - a2 * y;
                return y;
            }
        }

        // Object table indices.
        const int Plates = 0, PlateCount = 4, Bowls = 4, BowlCount = 2, Mugs = 6, MugCount = 2,
                  Cutlery = 8, CutleryCount = 4, Drainer = 12, Worktop = 13, ItemCount = 14;

        readonly float rate, ease, clickNoise;
        readonly Item[] items = new Item[ItemCount];
        readonly Voice[] voices = new Voice[VoiceCount];
        readonly Contact[] queue = new Contact[QueueSize];
        int queued;
        long nextAt = long.MaxValue;
        uint rng, noise;
        long clock, due;
#if COURT_CHECK
        long fired, contacts, lastOnset;
#endif
        double dueSeconds;          // schedule kept in seconds so device rates agree
        int left;
        byte phrase;
        bool armed, here, hasLast, hasVoices;
        float level, pan, low, coefficient, lastX, lastZ;
        int nextVoice;

        public CourtCrockery(int sampleRate, uint seed = 0x2F6B1A93u)
        {
            rate = Math.Max(8000, Math.Min(192000, sampleRate));
            ease = 1 - MathF.Exp(-1 / (.03f * rate));
            clickNoise = MathF.Sqrt(48000f / rate);
            rng = Mix(seed, 0x7C1A55E3u);
            noise = Mix(seed, 0x0BADC0DEu);
            uint table = Mix(seed, 0x3D4C5B6Au);
            // Free circular plate (rim modes), Rayleigh ring for cups and
            // bowls, free–free bar for cutlery. The authored ratios are
            // jittered per object to separate its resonances from the others.
            for (int i = 0; i < PlateCount; i++)
                items[Plates + i] = Make(ref table, Mat.Stoneware, 940, 1380, 1.729f, 2.328f, 3.906f, .21f, .9f);
            for (int i = 0; i < BowlCount; i++)
                items[Bowls + i] = Make(ref table, Mat.Porcelain, 1250, 1750, 2.828f, 5.42f, 8.77f, .3f, .75f);
            for (int i = 0; i < MugCount; i++)
                items[Mugs + i] = Make(ref table, Mat.Stoneware, 610, 860, 2.828f, 5.42f, 8.77f, .16f, .85f);
            for (int i = 0; i < CutleryCount; i++)
                items[Cutlery + i] = Make(ref table, Mat.Steel, 2150, 4300, 2.756f, 5.404f, 8.933f, .42f, .32f);
            items[Drainer] = Make(ref table, Mat.Wire, 720, 980, 2.11f, 3.37f, 4.9f, .06f, .45f);
            items[Worktop] = Make(ref table, Mat.Wood, 165, 235, 2.4f, 3.9f, 6.1f, .018f, .9f);
        }

        static Item Make(ref uint s, Mat mat, float lo, float hi, float r1, float r2, float r3, float decay, float gain)
        {
            var it = new Item { Mat = mat, F0 = lo + (hi - lo) * Unit(ref s) };
            it.R1 = r1 * Jitter(ref s); it.R2 = r2 * Jitter(ref s); it.R3 = r3 * Jitter(ref s);
            it.D0 = decay * Jitter(ref s); it.D1 = decay * .72f * Jitter(ref s);
            it.D2 = decay * .5f * Jitter(ref s); it.D3 = decay * .36f * Jitter(ref s);
            it.Gain = gain * (.85f + .3f * Unit(ref s));
            return it;
        }

        static float Jitter(ref uint s) => 1 + .06f * (Unit(ref s) - .5f);

        static uint Mix(uint seed, uint salt)
        {
            uint x = seed * 0x85EBCA6Bu ^ salt;
            x ^= x >> 13; x *= 0xC2B2AE35u; x ^= x >> 16;
            return x == 0 ? 1u : x;
        }

        static float Unit(ref uint s)
        {
            s ^= s << 13; s ^= s >> 17; s ^= s << 5;
            return (s >> 8) * (1f / 16777216f);
        }

        float Noise()
        {
            noise ^= noise << 13; noise ^= noise >> 17; noise ^= noise << 5;
            return (noise >> 8) * (2f / 16777216f) - 1;
        }

#if COURT_CHECK
        /// <summary>Samples rendered while audible and unpaused.</summary>
        public long Clock => clock;
        /// <summary>Actions started (one per plate, mug, cutlery handful, bowl).</summary>
        public long Fired => fired;
        /// <summary>Individual contacts sounded.</summary>
        public long Contacts => contacts;
        public long LastOnset => lastOnset;
        public long WaitSamples => due - clock;
        /// <summary>Traces actions and contacts in the offline check.</summary>
        public System.Action<long, Act, bool, float> Trace { get; set; }
#endif

        public void Reset()
        {
            Rearm();
            hasLast = false;
        }

        void Rearm()
        {
            armed = here = false;
            left = 0;
            phrase = 0;
            Interrupt();
        }

        public void Interrupt()
        {
            // Freeze the phrase clock and drop an interrupted action.
            if (hasVoices) Array.Clear(voices, 0, voices.Length);
            hasVoices = false;
            low = 0;
            queued = 0;
            nextAt = long.MaxValue;
        }

        /// <summary>
        /// Add the court layer into an interleaved buffer (first two channels),
        /// with the same contract as <see cref="HillCourtsSound.MixInto"/>.
        /// </summary>
        public void MixInto(Span<float> data, int channels, in HillCourtsListener ear, float gain, bool paused)
        {
            if (channels < 1 || data.Length < channels) return;
            if (paused || !(gain > 0) || float.IsInfinity(gain))
            {
                Interrupt();
                return;
            }
            if (!(ear.CourtLevel > 0))
            {
                if (hasLast || here || armed) Reset();
                return;
            }
            if (hasLast)
            {
                float dx = ear.X - lastX, dz = ear.Z - lastZ;
                if (!(dx * dx + dz * dz <= TeleportMetres * TeleportMetres)) Rearm();
            }
            lastX = ear.X;
            lastZ = ear.Z;
            hasLast = true;

            float target = 1 - MathF.Exp(-2 * MathF.PI * Math.Min(ear.CourtCorner, .45f * rate) / rate);
            if (!here)
            {
                here = true;
                level = ear.CourtLevel;
                pan = ear.CourtPan;
                coefficient = target;
            }
            if (!armed)
            {
                armed = true;
                left = 0;
                phrase = 0;
                Due((double)clock / rate + SettleSeconds + 4 * Unit(ref rng));
            }
            float scale = gain * Loudness;
            int frames = data.Length / channels;
            for (int f = 0, i = 0; f < frames; f++, i += channels)
            {
                if (!hasVoices && queued == 0 && MathF.Abs(low) < 1e-9f && clock < due)
                {
                    // A silent gap still advances the device clock. Resume
                    // on the exact cue sample with the current listener pose.
                    int skip = (int)Math.Min(frames - f, due - clock);
                    level = ear.CourtLevel;
                    pan = ear.CourtPan;
                    coefficient = target;
                    low = 0;
                    clock += skip;
                    f += skip;
                    i += skip * channels;
                    if (f == frames) break;
                }
                Schedule();
                while (clock >= nextAt) Sound(Pop());
                float x = 0;
                if (hasVoices)
                {
                    bool any = false;
                    for (int v = 0; v < voices.Length; v++)
                    {
                        if (!voices[v].On) continue;
                        x += Next(ref voices[v]);
                        any |= voices[v].On;
                    }
                    hasVoices = any;
                }
                level += ease * (ear.CourtLevel - level);
                pan += ease * (ear.CourtPan - pan);
                coefficient += ease * (target - coefficient);
                low += coefficient * (x - low);
                float s = low * level;
                float l = s * (1 - pan), r = s * (1 + pan);
                data[i] += (channels == 1 ? (l + r) * .5f : l) * scale;
                if (channels > 1) data[i + 1] += r * scale;
                clock++;
            }
        }

        long Seconds(float s) => Math.Max(1, (long)(s * rate));

        void Due(double seconds)
        {
            dueSeconds = seconds;
            due = Math.Max(clock + 1, (long)Math.Round(seconds * rate));
        }

        // Phrase timing mirrors the production court: a washing-up run of
        // several actions, or a cup or two, then a rest of 7–24 s.
        void Schedule()
        {
            if (!armed || clock < due) return;
            if (left == 0)
            {
                float u = Unit(ref rng), count = Unit(ref rng);
                phrase = (byte)(u < .7f ? 1 : 2);
                left = phrase == 1 ? 3 + (int)(5 * count) : 1 + (int)(2 * count);
            }
            left--;
            Act a;
            if (phrase == 2) a = Act.Mug;
            else
            {
                float w = Unit(ref rng);
                a = w < .42f ? Act.Plate : w < .72f ? Act.Cutlery : w < .86f ? Act.Bowl : Act.Mug;
            }
            Start(a);
            float g = Unit(ref rng);
            // People pick the next thing up: 0.7–2.6 s, longer after a handful of cutlery.
            Due(dueSeconds + (left > 0 ? (a == Act.Cutlery ? 1.1f : .7f) + 1.5f * g : 7 + 17 * g));
            if (left == 0) phrase = 0;
        }

        void Start(Act a)
        {
#if COURT_CHECK
            fired++;
            lastOnset = clock;
            Trace?.Invoke(clock, a, true, 0);
#endif
            float s0 = .55f + .45f * Unit(ref rng);
            switch (a)
            {
                case Act.Plate:
                {
                    // Set on a pile: hit, then 1–3 bounces with restitution e.
                    byte plate = (byte)(Plates + (int)(PlateCount * Unit(ref rng)) % PlateCount);
                    byte below = (byte)(Plates + (plate - Plates + 1 + (int)(3 * Unit(ref rng))) % PlateCount);
                    float e = .32f + .22f * Unit(ref rng), dt = .022f + .03f * Unit(ref rng);
                    int bounces = 1 + (int)(3 * Unit(ref rng)) % 3;
                    long t = clock;
                    float speed = s0;
                    Push(t, plate, below, speed, .12f + .3f * Unit(ref rng), 0);
                    for (int k = 0; k < bounces; k++)
                    {
                        t += Seconds(dt);
                        speed *= e;
                        dt *= e + .25f;
                        Push(t, plate, (byte)255, speed, .1f + .8f * Unit(ref rng), 0);
                    }
                    break;
                }
                case Act.Mug:
                {
                    // Set down slightly tilted: the rim rocks between two
                    // contact points with a shrinking period.
                    byte mug = (byte)(Mugs + (int)(MugCount * Unit(ref rng)) % MugCount);
                    float r = .58f + .17f * Unit(ref rng), dt = .07f + .05f * Unit(ref rng);
                    int rocks = 2 + (int)(4 * Unit(ref rng)) % 4;
                    long t = clock;
                    float speed = s0 * .8f;
                    Push(t, mug, Worktop, speed, .25f, 0);
                    for (int k = 0; k < rocks; k++)
                    {
                        t += Seconds(dt);
                        dt *= r;
                        speed *= .62f;
                        Push(t, mug, k == 0 ? Worktop : (byte)255, speed, (k & 1) == 0 ? .78f : .22f, 0);
                    }
                    break;
                }
                case Act.Cutlery:
                {
                    // A handful into the drainer: 2–4 pieces, each landing and
                    // rattling 1–3 times, with the wire rack answering.
                    int pieces = 2 + (int)(3 * Unit(ref rng)) % 3;
                    for (int p = 0; p < pieces; p++)
                    {
                        byte piece = (byte)(Cutlery + (int)(CutleryCount * Unit(ref rng)) % CutleryCount);
                        long t = clock + Seconds(.13f * Unit(ref rng) * p);
                        float speed = s0 * (.6f + .4f * Unit(ref rng)), dt = .012f + .025f * Unit(ref rng);
                        int hits = 1 + (int)(3 * Unit(ref rng)) % 3;
                        for (int k = 0; k <= hits; k++)
                        {
                            Push(t, piece, k == 0 ? Drainer : (byte)255, speed, .05f + .9f * Unit(ref rng), 0);
                            t += Seconds(dt);
                            dt *= .7f;
                            speed *= .45f;
                        }
                    }
                    break;
                }
                case Act.Bowl:
                {
                    // Nested into another: one contact and a short glazed scrape.
                    byte bowl = (byte)(Bowls + (int)(BowlCount * Unit(ref rng)) % BowlCount);
                    byte other = (byte)(bowl == Bowls ? Bowls + 1 : Bowls);
                    Push(clock, bowl, other, s0 * .7f, .3f + .4f * Unit(ref rng), .06f + .08f * Unit(ref rng));
                    Push(clock + Seconds(.09f + .05f * Unit(ref rng)), bowl, (byte)255, s0 * .2f, .5f, 0);
                    break;
                }
            }
        }

        void Push(long at, int item, int partner, float speed, float pos, float scrape)
        {
            if (queued == QueueSize) return; // bounded: extra contacts are dropped
            queue[queued++] = new Contact { At = at, Item = (byte)item, Partner = (byte)partner, Speed = speed, Pos = pos, Scrape = scrape };
            if (at < nextAt) nextAt = at;
        }

        Contact Pop()
        {
            int best = 0;
            for (int i = 1; i < queued; i++) if (queue[i].At < queue[best].At) best = i;
            var c = queue[best];
            queue[best] = queue[--queued];
            nextAt = long.MaxValue;
            for (int i = 0; i < queued; i++) if (queue[i].At < nextAt) nextAt = queue[i].At;
            return c;
        }

        void Sound(in Contact c)
        {
#if COURT_CHECK
            contacts++;
            Trace?.Invoke(clock, Act.None, false, c.Speed);
#endif
            Strike(c.Item, c.Speed, c.Pos, c.Scrape);
            if (c.Partner != 255) Strike(c.Partner, c.Speed * .45f, 1 - c.Pos, 0);
        }

        void Strike(int item, float speed, float pos, float scrape)
        {
            ref var it = ref items[item];
            ref var v = ref voices[nextVoice];
            nextVoice = (nextVoice + 1) % voices.Length;
            v = default;
            v.On = true;
            hasVoices = true;
            // Harder contacts are shorter and brighter: upper modes and the
            // click grow faster than the fundamental with contact speed.
            float soft = MathF.Sqrt(Math.Clamp(speed, 0, 1));
            float a0 = Shape(1, pos), a1 = Shape(2, pos) * soft, a2 = Shape(3, pos) * speed, a3 = Shape(4, pos) * speed * soft;
            float g = it.Gain * speed;
            Mode(it.F0, a0 * g, it.D0, out v.Re0, out v.Im0, out v.Cr0, out v.Ci0);
            Mode(it.F0 * it.R1, a1 * g * .8f, it.D1, out v.Re1, out v.Im1, out v.Cr1, out v.Ci1);
            Mode(it.F0 * it.R2, a2 * g * .6f, it.D2, out v.Re2, out v.Im2, out v.Cr2, out v.Ci2);
            Mode(it.F0 * it.R3, a3 * g * .45f, it.D3, out v.Re3, out v.Im3, out v.Cr3, out v.Ci3);
            float longest = Math.Max(it.D0, it.D1);
            v.Length = (int)Math.Min(rate * 1.4f, rate * (longest * 7 + .01f));
            v.Click = it.Mat == Mat.Wood ? .5f * speed : .3f * speed * soft;
            v.ClickDecay = it.Mat == Mat.Steel ? .0006f : .0009f + .0014f * (1 - speed);
            if (scrape > 0)
            {
                v.Scrape = .5f * speed;
                v.ScrapeLength = scrape * rate;
                v.Band.BandPass(2400 + 900 * pos, 1.2f, rate);
            }
        }

        // Mode amplitude for a strike at relative position pos (0 centre,
        // 1 rim); never fully zero so a node still rings faintly.
        static float Shape(int n, float pos) => .2f + .8f * MathF.Abs(MathF.Sin(MathF.PI * (n * pos + .5f * (1 - pos))));

        void Mode(float hz, float amount, float decay, out double re, out double im, out double cr, out double ci)
        {
            if (hz >= .45f * rate || amount <= 0) { re = im = cr = ci = 0; return; }
            double w = 2 * Math.PI * hz / rate, g = Math.Exp(-1 / (decay * rate));
            re = amount; im = 0;
            cr = g * Math.Cos(w); ci = g * Math.Sin(w);
        }

        static void Turn(ref double re, ref double im, double cr, double ci)
        {
            double r = re * cr - im * ci;
            im = re * ci + im * cr;
            re = r;
        }

        float Next(ref Voice v)
        {
            int age = v.Age++;
            if (age >= v.Length)
            {
                v = default;
                return 0;
            }
            Turn(ref v.Re0, ref v.Im0, v.Cr0, v.Ci0);
            Turn(ref v.Re1, ref v.Im1, v.Cr1, v.Ci1);
            Turn(ref v.Re2, ref v.Im2, v.Cr2, v.Ci2);
            Turn(ref v.Re3, ref v.Im3, v.Cr3, v.Ci3);
            float x = (float)(v.Im0 + v.Im1 + v.Im2 + v.Im3);
            if (v.Click > 0)
            {
                float time = age / rate;
                x += v.Click * MathF.Exp(-time / v.ClickDecay) * Noise() * clickNoise;
                if (time > 8 * v.ClickDecay) v.Click = 0;
            }
            if (v.Scrape > 0)
            {
                if (age >= v.ScrapeLength) v.Scrape = 0;
                else
                {
                    float t = age / v.ScrapeLength;
                    float env = MathF.Sin(MathF.PI * t);
                    x += v.Band.Next(Noise()) * env * v.Scrape;
                }
            }
            return x;
        }
    }
}
