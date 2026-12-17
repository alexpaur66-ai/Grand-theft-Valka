using System;

namespace PragueDrive
{
    /// <summary>
    /// Fixed places of the two hill-court sound layers, in game metres
    /// (+X east, +Z north). See README.md for provenance.
    /// </summary>
    internal static class HillCourtsPlaces
    {
        // Fictional yard work at the garden verge, away from the flat entrance.
        public const float GardenX = 14f, GardenY = 58.54f, GardenZ = -2092.5f;

        // Shared service sounds at the south edge of the public north court.
        public const float CourtX = -86.2f, CourtY = 7.95f, CourtZ = -371.7f;

        /// <summary>Audible radius in metres. Beyond it the layer adds exactly zero.</summary>
        public const float GardenReach = 42f, CourtReach = 30f;
    }

    /// <summary>
    /// Where the player hears the two places. Build it on the game thread
    /// from the AudioListener position and right vector already passed to
    /// DriveFrame.SetDistrict, and pass it to the audio thread by value.
    /// </summary>
    internal readonly struct HillCourtsListener
    {
        public readonly float X, Z;
        public readonly float GardenLevel, GardenPan, GardenCorner;
        public readonly float CourtLevel, CourtPan, CourtCorner;
        public readonly bool GardenQuiet;

        HillCourtsListener(float x, float z, (float L, float P, float C) garden,
                           (float L, float P, float C) court, bool gardenQuiet)
        {
            X = x;
            Z = z;
            GardenLevel = garden.L;
            GardenPan = garden.P;
            GardenCorner = garden.C;
            CourtLevel = court.L;
            CourtPan = court.P;
            CourtCorner = court.C;
            GardenQuiet = gardenQuiet;
        }

        public bool Audible => GardenLevel > 0 || CourtLevel > 0;

        /// <summary>indoor: 0 outside to 1 inside the GT cabin or a room.
        /// Non-finite input gives a silent listener.</summary>
        public static HillCourtsListener At(float x, float z, float rightX, float rightZ,
                                            float indoor = 0, float rain = 0, float daylight = 1,
                                            float gardenOpening = 1, float courtOpening = 1)
        {
            if (!(Finite(x) && Finite(z) && Finite(rightX) && Finite(rightZ))) return default;
            indoor = indoor > 0 ? Math.Min(1, indoor) : 0;
            // The garden is behind pickets and a bank: a little duller with distance.
            var garden = Place(HillCourtsPlaces.GardenX - x, HillCourtsPlaces.GardenZ - z,
                               rightX, rightZ, HillCourtsPlaces.GardenReach, 60, 6500, 70, indoor, gardenOpening);
            // The ceramics carry through a service opening and across the court.
            var court = Place(HillCourtsPlaces.CourtX - x, HillCourtsPlaces.CourtZ - z,
                              rightX, rightZ, HillCourtsPlaces.CourtReach, 40, 1500, 45, indoor, courtOpening);
            return new HillCourtsListener(x, z, garden, court, rain > .25f || daylight <= .1f);
        }

        static (float, float, float) Place(float dx, float dz, float rightX, float rightZ,
                                           float reach, float soft, float corner, float dull, float indoor, float opening)
        {
            float d2 = dx * dx + dz * dz;
            if (!(d2 < reach * reach)) return default;
            float edge = 1 - d2 / (reach * reach);
            float level = edge * edge / MathF.Sqrt(1 + d2 / soft) * (1 - .8f * indoor) * (.18f + .82f * opening);
            float side = (dx * rightX + dz * rightZ) / MathF.Sqrt(4 + d2);
            float pan = Math.Clamp(.75f * side * (1 - .5f * indoor), -.75f, .75f);
            float c = corner / (1 + MathF.Sqrt(d2) / dull) * (1 - .7f * indoor) * (.32f + .68f * opening);
            return (level, Finite(pan) ? pan : 0, Math.Max(250, c));
        }

        static bool Finite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
    }

    /// <summary>
    /// Garden tools and stacked wood on Na Konvářce, and ceramics from
    /// a shared service space on the Ženské domovy court. Modal synthesis
    /// and filtered noise only. No samples,
    /// voices or loops. Render on the audio thread with <see cref="MixInto"/>.
    /// No allocation after construction; deterministic for a seed.
    /// </summary>
    internal sealed class HillCourtsSound
    {
        /// <summary>Output scale. One knock at full level and gain 1 peaks
        /// well under −20 dBFS; see the Check program.</summary>
        public const float Loudness = .055f;
        /// <summary>A listener jump longer than this between blocks is a teleport.</summary>
        public const float TeleportMetres = 20f;
        /// <summary>Shortest wait before anything starts after entering range,
        /// a resume from silence or a teleport, in seconds.</summary>
        public const float SettleSeconds = 2.5f;

        const int Modes = 4, VoiceCount = 8, Garden = 0, Court = 1;

        enum Kind : byte { None, Knock, Rake, Plate, Cutlery, Cup }

        struct Voice
        {
            public Kind Kind;
            public int Place, Age, Length;
            public float Click, ClickDecay, Gain;
            public Biquad Band;
            public double Re0, Im0, Re1, Im1, Re2, Im2, Re3, Im3;
            public double Cr0, Ci0, Cr1, Ci1, Cr2, Ci2, Cr3, Ci3;
        }

        struct Biquad
        {
            float b0, b1, b2, a1, a2, z1, z2;
            public void BandPass(float hz, float q, float rate)
            {
                float w = 2 * MathF.PI * Math.Min(hz, .45f * rate) / rate;
                float alpha = MathF.Sin(w) / (2 * q), a0 = 1 + alpha;
                b0 = alpha / a0; b1 = 0; b2 = -alpha / a0;
                a1 = -2 * MathF.Cos(w) / a0; a2 = (1 - alpha) / a0;
                z1 = z2 = 0;
            }
            public float Next(float x)
            {
                float y = b0 * x + z1;
                z1 = b1 * x - a1 * y + z2;
                z2 = b2 * x - a2 * y;
                return y;
            }
        }

        // Each place keeps its own clock and random stream, so one never
        // reshuffles the other.
        struct Place
        {
            public uint Rng;
            public long Wait;          // samples until the next phrase or hit
            public int Left;           // hits left in the current phrase
            public byte Phrase;        // 0 rest, 1/2 phrase kinds
            public bool Armed, Here;
            public float Level, Pan, Low, Coefficient;
            public long Fired;         // events started, for tests
            public long LastOnset;     // sample clock of the last onset
        }

        readonly float rate, ease, clickNoise;
        readonly bool includeCourt;
        readonly Voice[] voices = new Voice[VoiceCount];
        readonly Place[] places = new Place[2];
        uint noise;
        int nextVoice;
        long clock;
        float lastX, lastZ;
        bool hasLast;
        bool hasVoices;

        public HillCourtsSound(int sampleRate, uint seed = 0x6A1D2C3Bu, bool includeCourt = true)
        {
            this.includeCourt = includeCourt;
            rate = Math.Max(8000, Math.Min(192000, sampleRate));
            ease = 1 - MathF.Exp(-1 / (.03f * rate));
            clickNoise = MathF.Sqrt(48000f / rate);
            noise = seed ^ 0x9E3779B9u;
            if (noise == 0) noise = 1;
            places[Garden].Rng = Mix(seed, 0x51ED270Bu);
            places[Court].Rng = Mix(seed, 0x2F6B1A93u);
        }

        static uint Mix(uint seed, uint salt)
        {
            uint x = seed * 0x85EBCA6Bu ^ salt;
            x ^= x >> 13; x *= 0xC2B2AE35u; x ^= x >> 16;
            return x == 0 ? 1u : x;
        }

        /// <summary>Samples rendered while audible and unpaused.</summary>
        public long Clock => clock;
        public long Fired(int place) => places[place].Fired;
        public long LastOnset(int place) => places[place].LastOnset;
        public long WaitSamples(int place) => places[place].Wait;

        /// <summary>Cut every voice and re-arm both places, as on a scene change.</summary>
        public void Reset()
        {
            Array.Clear(voices, 0, voices.Length);
            for (int p = 0; p < 2; p++) Rearm(p);
            hasLast = false;
            hasVoices = false;
        }

        void Rearm(int p)
        {
            places[p].Armed = false;
            places[p].Here = false;
            places[p].Left = 0;
            places[p].Phrase = 0;
            places[p].Low = 0;
            for (int i = 0; i < voices.Length; i++)
                if (voices[i].Kind != Kind.None && voices[i].Place == p) voices[i] = default;
        }

        /// <summary>
        /// Add the layer into an interleaved buffer (first two channels).
        /// paused or gain ≤ 0: freeze the phrase clocks and cut sounding
        /// voices, so a resume continues the same schedule silently.
        /// </summary>
        public void MixInto(Span<float> data, int channels, in HillCourtsListener ear, float gain, bool paused)
        {
            if (channels < 1 || data.Length < channels) return;
            if (paused || !(gain > 0) || float.IsInfinity(gain))
            {
                if (hasVoices)
                {
                    Array.Clear(voices, 0, voices.Length);
                    places[Garden].Low = places[Court].Low = 0;
                    hasVoices = false;
                }
                return;
            }
            if (!(ear.GardenLevel > 0 || (includeCourt && ear.CourtLevel > 0)))
            {
                if (hasLast) Reset();
                return;
            }
            if (hasLast)
            {
                float dx = ear.X - lastX, dz = ear.Z - lastZ;
                if (!(dx * dx + dz * dz <= TeleportMetres * TeleportMetres))
                {
                    Rearm(Garden);
                    Rearm(Court);
                }
            }
            lastX = ear.X;
            lastZ = ear.Z;
            hasLast = true;

            float gLow = Coefficient(ear.GardenCorner), cLow = Coefficient(ear.CourtCorner);
            Enter(Garden, ear.GardenLevel, ear.GardenPan, gLow);
            if (includeCourt) Enter(Court, ear.CourtLevel, ear.CourtPan, cLow);
            float scale = gain * Loudness;
            int frames = data.Length / channels;
            for (int f = 0, i = 0; f < frames; f++, i += channels)
            {
                Schedule(Garden, ear.GardenQuiet);
                if (includeCourt) Schedule(Court, false);
                float g = 0, c = 0;
                for (int v = 0; v < voices.Length; v++)
                {
                    if (voices[v].Kind == Kind.None) continue;
                    float s = Sound(ref voices[v]);
                    if (voices[v].Place == Garden) g += s; else c += s;
                }
                float l = 0, r = 0;
                Pan(Garden, ear.GardenLevel, ear.GardenPan, gLow, g, ref l, ref r);
                if (includeCourt) Pan(Court, ear.CourtLevel, ear.CourtPan, cLow, c, ref l, ref r);
                data[i] += (channels == 1 ? (l + r) * .5f : l) * scale;
                if (channels > 1) data[i + 1] += r * scale;
                clock++;
            }
        }

        float Coefficient(float corner) => 1 - MathF.Exp(-2 * MathF.PI * Math.Min(corner, .45f * rate) / rate);

        void Enter(int p, float level, float pan, float low)
        {
            ref var place = ref places[p];
            if (!(level > 0))
            {
                if (place.Here || place.Armed) Rearm(p);
                return;
            }
            if (!place.Here)
            {
                place.Here = true;
                place.Level = level;
                place.Pan = pan;
                place.Coefficient = low;
            }
            if (!place.Armed)
            {
                place.Armed = true;
                place.Phrase = 0;
                place.Left = 0;
                place.Wait = Seconds(SettleSeconds + 4 * Unit(ref place.Rng));
            }
        }

        void Pan(int p, float level, float pan, float low, float x, ref float l, ref float r)
        {
            ref var place = ref places[p];
            if (!place.Here) return;
            place.Level += ease * (level - place.Level);
            place.Pan += ease * (pan - place.Pan);
            place.Coefficient += ease * (low - place.Coefficient);
            place.Low += place.Coefficient * (x - place.Low);
            float v = place.Low * place.Level;
            l += v * (1 - place.Pan);
            r += v * (1 + place.Pan);
        }

        long Seconds(float s) => Math.Max(1, (long)(s * rate));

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

        void Schedule(int p, bool quiet)
        {
            ref var place = ref places[p];
            if (!place.Armed || --place.Wait > 0) return;
            if (place.Left == 0)
            {
                // Finish an ongoing phrase when rain starts, then wait.
                if (quiet)
                {
                    place.Wait = RestGap(p);
                    return;
                }
                float u = Unit(ref place.Rng), count = Unit(ref place.Rng);
                if (p == Garden)
                {
                    place.Phrase = (byte)(u < .62f ? 1 : 2); // stacking or raking
                    place.Left = place.Phrase == 1 ? 3 + (int)(5 * count) : 4 + (int)(5 * count);
                }
                else
                {
                    place.Phrase = (byte)(u < .7f ? 1 : 2);  // washing up or a cup set down
                    place.Left = place.Phrase == 1 ? 4 + (int)(7 * count) : 1 + (int)(2 * count);
                }
            }
            place.Left--;
            Start(p, place.Phrase);
            place.Wait = place.Left > 0 ? HitGap(p) : RestGap(p);
            if (place.Left == 0) place.Phrase = 0;
        }

        long HitGap(int p)
        {
            ref var place = ref places[p];
            float u = Unit(ref place.Rng);
            if (p == Garden)
                return Seconds(place.Phrase == 1 ? .55f + 1.1f * u : .9f + .5f * u);
            return Seconds(place.Phrase == 1 ? .14f + .8f * u * u : .7f + .6f * u);
        }

        long RestGap(int p)
        {
            float u = Unit(ref places[p].Rng);
            return Seconds(p == Garden ? 9 + 19 * u : 7 + 17 * u);
        }

        void Start(int p, byte phrase)
        {
            ref var place = ref places[p];
            place.Fired++;
            place.LastOnset = clock;
            hasVoices = true;
            float u = Unit(ref place.Rng), w = Unit(ref place.Rng);
            ref var v = ref voices[nextVoice];
            nextVoice = (nextVoice + 1) % voices.Length;
            v = default;
            v.Place = p;
            if (p == Garden && phrase == 2)
            {
                v.Kind = Kind.Rake;
                v.Length = (int)Seconds(.32f + .26f * u);
                v.Gain = .55f + .3f * w;
                v.Band.BandPass(1900 + 900 * w, .9f, rate);
                return;
            }
            Kind kind;
            if (p == Garden) kind = Kind.Knock;
            else if (phrase == 2) kind = Kind.Cup;
            else kind = w < .58f ? Kind.Plate : Kind.Cutlery;
            v.Kind = kind;
            switch (kind)
            {
                // A split log dropped onto the stack: hollow, short, woody.
                case Kind.Knock:
                    Modes4(ref v, 175 + 95 * u, 1, 2.17f, 3.61f, 5.1f, 1, .55f, .3f, .12f,
                           .075f, .048f, .03f, .018f);
                    v.Gain = .8f + .25f * w;
                    v.Click = .6f; v.ClickDecay = .004f;
                    break;
                // Glazed plate rim on another plate.
                case Kind.Plate:
                    Modes4(ref v, 1080 + 420 * u, 1, 1.47f, 2.09f, 2.71f, .8f, .55f, .4f, .25f,
                           .34f, .26f, .19f, .14f);
                    v.Gain = .3f + .25f * w;
                    v.Click = .25f; v.ClickDecay = .0015f;
                    break;
                // Cutlery dropped in a drainer.
                case Kind.Cutlery:
                    Modes4(ref v, 2350 + 950 * u, 1, 1.33f, 2.2f, 2.95f, .7f, .6f, .35f, .2f,
                           .12f, .09f, .07f, .05f);
                    v.Gain = .25f + .2f * w;
                    v.Click = .3f; v.ClickDecay = .001f;
                    break;
                // A mug set down on a worktop: a dull tap, a short ring.
                case Kind.Cup:
                    Modes4(ref v, 640 + 160 * u, 1, 1.9f, 2.8f, 4.2f, 1, .45f, .3f, .15f,
                           .07f, .11f, .08f, .05f);
                    v.Gain = .45f + .2f * w;
                    v.Click = .5f; v.ClickDecay = .003f;
                    break;
            }
            v.Length = (int)Seconds(1.2f);
        }

        void Modes4(ref Voice v, float f0, float r0, float r1, float r2, float r3,
                    float a0, float a1, float a2, float a3, float d0, float d1, float d2, float d3)
        {
            Mode(f0 * r0, a0, d0, out v.Re0, out v.Im0, out v.Cr0, out v.Ci0);
            Mode(f0 * r1, a1, d1, out v.Re1, out v.Im1, out v.Cr1, out v.Ci1);
            Mode(f0 * r2, a2, d2, out v.Re2, out v.Im2, out v.Cr2, out v.Ci2);
            Mode(f0 * r3, a3, d3, out v.Re3, out v.Im3, out v.Cr3, out v.Ci3);
        }

        void Mode(float hz, float amount, float decay, out double re, out double im, out double cr, out double ci)
        {
            // Above Nyquist (low device rates) a mode is simply left out.
            if (hz >= .45f * rate) { re = im = cr = ci = 0; return; }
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

        float Sound(ref Voice v)
        {
            int age = v.Age++;
            if (age >= v.Length)
            {
                v = default;
                return 0;
            }
            if (v.Kind == Kind.Rake)
            {
                // Raised-cosine stroke of band-passed noise with a scratchy flutter.
                float t = (float)age / v.Length;
                float env = .5f - .5f * MathF.Cos(2 * MathF.PI * t);
                float tines = .7f + .3f * MathF.Sin(2 * MathF.PI * 23 * age / rate);
                return v.Band.Next(Noise()) * env * env * tines * v.Gain * 1.6f;
            }
            Turn(ref v.Re0, ref v.Im0, v.Cr0, v.Ci0);
            Turn(ref v.Re1, ref v.Im1, v.Cr1, v.Ci1);
            Turn(ref v.Re2, ref v.Im2, v.Cr2, v.Ci2);
            Turn(ref v.Re3, ref v.Im3, v.Cr3, v.Ci3);
            float body = (float)(v.Im0 + v.Im1 + v.Im2 + v.Im3);
            float click = 0;
            if (v.Click > 0)
            {
                float time = age / rate;
                click = v.Click * MathF.Exp(-time / v.ClickDecay) * Noise() * clickNoise;
                if (time > 8 * v.ClickDecay) v.Click = 0;
            }
            return (body + click) * v.Gain;
        }
    }
}
