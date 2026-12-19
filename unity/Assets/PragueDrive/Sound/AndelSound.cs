using System;

namespace PragueDrive
{
    /// <summary>
    /// Street bed for Anděl: crowd murmur, tram bells, a far busker and
    /// bottle clinks near bins. Pure model and procedural clips, no Unity
    /// types, so unity/Checks/AndelSound runs it on plain dotnet.
    /// All centres, radii and levels are DESIGN values (not measured).
    /// Nothing is a recorded clip; every sound is synthesised here.
    /// </summary>
    internal static class AndelSound
    {
        public enum Layer { Murmur, Bell, Busker, Clink }

        /// <summary>Game-space centre of the bed, same point as the Anděl grit
        /// decals use (design, taken from the Grit notes, not surveyed).</summary>
        public const float CentreX = -30f, CentreZ = -8f;

        /// <summary>Full bed inside this radius (m) and silent beyond Outer, which
        /// is where Radlická starts: design.</summary>
        public const float Full = 110f, Outer = 240f;

        /// <summary>Peak linear gain per layer before the Ambience bus. Their sum
        /// stays at or under Budget so the bed never crowds out engine and road.</summary>
        public const float Budget = .5f;

        public static float Peak(Layer layer) => layer switch {
            Layer.Murmur => .24f,
            Layer.Bell => .14f,
            Layer.Busker => .07f,
            Layer.Clink => .05f,
            _ => 0f
        };

        // Per layer: radius with full level, radius where it is silent (m from its source).
        static void Radii(Layer layer, out float near, out float far)
        {
            switch (layer)
            {
                case Layer.Murmur: near = Full; far = Outer; break;
                case Layer.Bell: near = 60; far = 200; break;
                case Layer.Busker: near = 25; far = 110; break;
                default: near = 6; far = 40; break;
            }
        }

        /// <summary>Fixed busker spot, 70 m south-east of the centre (design).</summary>
        public const float BuskerX = CentreX + 55f, BuskerZ = CentreZ - 45f;

        /// <summary>Bottle clinks come from these bin spots (design offsets).</summary>
        public static readonly float[] BinX = { CentreX - 14f, CentreX + 18f, CentreX + 4f };
        public static readonly float[] BinZ = { CentreZ + 9f, CentreZ - 12f, CentreZ + 22f };

        static float Smooth(float v) { v = Math.Min(1, Math.Max(0, v)); return v * v * (3 - 2 * v); }

        /// <summary>Linear level 0..1 of a layer from a source at distance metres.</summary>
        public static float Falloff(Layer layer, float distance)
        {
            if (float.IsNaN(distance) || float.IsInfinity(distance)) return 0;
            Radii(layer, out float near, out float far);
            if (distance <= near) return 1;
            if (distance >= far) return 0;
            return 1 - Smooth((distance - near) / (far - near));
        }

        /// <summary>Final gain of a layer on the Ambience bus.
        /// busGain is the product of Master and Ambience MixLevels gains.</summary>
        public static float Gain(Layer layer, float distance, float busGain, bool indoors, bool muted)
        {
            if (muted || indoors) return 0;
            return Peak(layer) * Falloff(layer, distance) * Math.Max(0, Math.Min(1, busGain));
        }

        /// <summary>Distance in metres from the listener to the bed centre.</summary>
        public static float Distance(float x, float z, float sx, float sz)
        {
            float dx = x - sx, dz = z - sz;
            return (float)Math.Sqrt(dx * dx + dz * dz);
        }

        // ---- procedural clips (mono float, -1..1) ------------------------------

        sealed class Rng
        {
            uint s;
            public Rng(uint seed) { s = seed == 0 ? 1u : seed; }
            public float Next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return (s >> 8) / 8388608f - 1f; }
            public float Unit() => (Next() + 1) * .5f;
        }

        /// <summary>Seamless crowd murmur loop: low-passed noise through two
        /// speech-band resonators, with slow swell and soft vowel-like blips.</summary>
        public static float[] Murmur(int rate, float seconds = 8f)
        {
            int n = (int)(rate * seconds);
            var o = new float[n];
            var r = new Rng(0xA2DE1u);
            double lp = 0, b1 = 0, b2 = 0, c1 = 0, c2 = 0;
            double[] centres = { 420, 1100 };
            double q = .985;
            // Voices: a handful of overlapping slow pitch blips.
            const int voices = 9;
            var start = new float[voices]; var len = new float[voices]; var f0 = new float[voices];
            for (int v = 0; v < voices; v++) { start[v] = r.Unit() * seconds; len[v] = .25f + r.Unit() * .5f; f0[v] = 110 + r.Unit() * 130; }
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / rate;
                double white = r.Next();
                lp += .12 * (white - lp);
                // Two resonators
                double a1 = 2 * q * Math.Cos(2 * Math.PI * centres[0] / rate), a2 = 2 * q * Math.Cos(2 * Math.PI * centres[1] / rate);
                double r1 = (1 - q) * lp * 8 + a1 * b1 - q * q * b2; b2 = b1; b1 = r1;
                double r2 = (1 - q) * lp * 8 + a2 * c1 - q * q * c2; c2 = c1; c1 = r2;
                double swell = .75 + .25 * Math.Sin(2 * Math.PI * t / seconds * 2 + 1.3) * Math.Sin(2 * Math.PI * t / seconds * 3);
                double sample = (r1 * .7 + r2 * .5 + lp * .6) * swell;
                for (int v = 0; v < voices; v++)
                {
                    double u = t - start[v]; if (u < 0) u += seconds;
                    if (u > len[v]) continue;
                    double env = Math.Sin(Math.PI * u / len[v]); env *= env;
                    double ph = 2 * Math.PI * (f0[v] * u + 12 * u * u);
                    sample += .05 * env * (Math.Sin(ph) + .5 * Math.Sin(2 * ph + 1) + .25 * Math.Sin(3 * ph + 2));
                }
                o[i] = (float)sample;
            }
            Normalise(o, .8f);
            return Crossfade(o, rate / 4);
        }

        /// <summary>Tram bell: two quick dings (a bell pair near 1.6 kHz). Length 1.4 s.</summary>
        public static float[] TramBell(int rate)
        {
            int n = (int)(rate * 1.4f);
            var o = new float[n];
            double[] f = { 1640, 2480, 3790 }; double[] a = { 1, .55, .3 }; double[] d = { 7, 11, 16 };
            foreach (double at in new[] { 0.0, .32 })
                for (int i = (int)(at * rate); i < n; i++)
                {
                    double t = (double)i / rate - at;
                    double attack = Math.Min(1, t * 900);
                    double s = 0;
                    for (int k = 0; k < f.Length; k++) s += a[k] * Math.Exp(-d[k] * t) * Math.Sin(2 * Math.PI * f[k] * t);
                    o[i] += (float)(s * attack * .5);
                }
            Normalise(o, .7f);
            return o;
        }

        /// <summary>A far guitar-like busker: Karplus-Strong plucks of a short
        /// pentatonic phrase, 10 s, softened (distance filtering is the mixer's job).</summary>
        public static float[] Busker(int rate, float seconds = 10f)
        {
            int n = (int)(rate * seconds);
            var o = new float[n];
            var r = new Rng(0xB05CEu);
            double[] notes = { 196, 220, 261.6, 293.7, 329.6, 392 };
            int[] phrase = { 2, 3, 4, 3, 2, 1, 2, 0, 1, 2, 4, 5, 4, 3, 2, 1 };
            double step = seconds / phrase.Length;
            for (int p = 0; p < phrase.Length; p++)
            {
                int begin = (int)(p * step * rate);
                int period = Math.Max(2, (int)Math.Round(rate / notes[phrase[p]]));
                var line = new float[period];
                for (int i = 0; i < period; i++) line[i] = r.Next();
                int span = Math.Min(n - begin, (int)(step * 1.6 * rate));
                int pos = 0; float prev = 0;
                for (int i = 0; i < span; i++)
                {
                    float cur = line[pos];
                    float next = .5f * (cur + prev) * .997f;
                    prev = cur; line[pos] = next; pos = (pos + 1) % period;
                    float env = Math.Min(1, i / 40f) * (float)Math.Exp(-i / (rate * .9));
                    o[begin + i] += cur * env;
                }
            }
            Normalise(o, .7f);
            return o;
        }

        /// <summary>Bottle clink: a glass tap and a second, quieter one. 0.5 s.</summary>
        public static float[] Clink(int rate)
        {
            int n = (int)(rate * .5f);
            var o = new float[n];
            double[] f = { 3150, 4380, 5890 }; double[] d = { 38, 52, 70 };
            double[] at = { 0, .17 }; double[] amp = { 1, .55 };
            for (int h = 0; h < 2; h++)
                for (int i = (int)(at[h] * rate); i < n; i++)
                {
                    double t = (double)i / rate - at[h];
                    double s = 0;
                    for (int k = 0; k < f.Length; k++) s += Math.Exp(-d[k] * t) * Math.Sin(2 * Math.PI * f[k] * t * (h == 1 ? 1.04 : 1));
                    o[i] += (float)(s * amp[h] * Math.Min(1, t * 3000));
                }
            Normalise(o, .7f);
            return o;
        }

        static void Normalise(float[] x, float peak)
        {
            float m = 0;
            foreach (var v in x) m = Math.Max(m, Math.Abs(v));
            if (m <= 1e-9f) return;
            float g = peak / m;
            for (int i = 0; i < x.Length; i++) x[i] *= g;
        }

        // Make the loop seamless: blend the tail into the head.
        static float[] Crossfade(float[] x, int fade)
        {
            fade = Math.Min(fade, x.Length / 2);
            var y = new float[x.Length - fade];
            Array.Copy(x, y, y.Length);
            for (int i = 0; i < fade; i++)
            {
                float w = (float)i / fade;
                y[i] = x[i] * w + x[y.Length + i] * (1 - w);
            }
            return y;
        }
    }
}
