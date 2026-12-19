using System;

namespace PragueDrive
{
    /// <summary>
    /// Layers on top of the existing tram, rain and Anděl voices: recorded CC0
    /// clips (tram pass-by, tram interior, glass clinks, see
    /// Tools/Soundscape/CityClips/SOURCE.md) and three synthesised clips where no CC0
    /// recording was found (a tram bell, sparrows, rain on a roof). Nothing here
    /// replaces an existing voice. Pure C#, no Unity types, so
    /// unity/Checks/CityClips runs it on plain dotnet. Every radius, level and
    /// timing is a DESIGN value, not measured; the Paris trams are not Prague trams.
    /// </summary>
    internal static class CityClips
    {
        public enum Layer { TramPass, TramBell, TramInterior, Glass, Sparrows, RoofRain }

        /// <summary>Resource names under Resources/Ambience (no extension).</summary>
        public static readonly string[] PassClips = { "Ambience/tram-pass-2", "Ambience/tram-pass-4" };
        public const string InteriorClip = "Ambience/tram-interior-1";
        public static readonly string[] GlassClips =
            { "Ambience/glass-clink-1", "Ambience/glass-clink-2", "Ambience/glass-clink-3", "Ambience/glass-clink-4" };

        /// <summary>Peak linear gain before the Master and Ambience buses.</summary>
        public static float Peak(Layer layer) => layer switch {
            Layer.TramPass => .30f,
            Layer.TramBell => .10f,
            Layer.TramInterior => .22f,
            Layer.Glass => .06f,
            Layer.Sparrows => .05f,
            Layer.RoofRain => .16f,
            _ => 0f
        };

        /// <summary>Layers that can sound at once outdoors (pass, bell, glass, sparrows) stay under this,
        /// the same headroom rule as AndelSound.Budget plus the tram.</summary>
        public const float OutdoorBudget = .55f;

        /// <summary>A tram within this many metres, moving, starts a pass-by clip.</summary>
        public const float PassTrigger = 45f;
        public const float PassCooldown = 30f;
        public const float PassFull = 12f, PassFar = 80f;
        /// <summary>Slower than this (m/s) a tram makes no pass-by.</summary>
        public const float MinTramSpeed = 1.5f;
        public const float GlassFull = 5f, GlassFar = 40f;
        public const float SparrowFull = 10f, SparrowFar = 60f;

        static float Clamp01(float v) => float.IsNaN(v) ? 0 : Math.Min(1, Math.Max(0, v));
        static float Smooth(float v) { v = Clamp01(v); return v * v * (3 - 2 * v); }
        static float Fall(float d, float near, float far) =>
            float.IsNaN(d) || float.IsInfinity(d) ? 0 : d <= near ? 1 : d >= far ? 0 : 1 - Smooth((d - near) / (far - near));

        /// <summary>True when a tram at this distance and speed should start a pass-by now.</summary>
        public static bool ShouldPass(float distance, float speed, float secondsSinceLast, bool onTram) =>
            !onTram && distance <= PassTrigger && Math.Abs(speed) >= MinTramSpeed && secondsSinceLast >= PassCooldown;

        public static int PassIndex(int count) => (count & 1);
        public static int GlassIndex(int count) => (count % GlassClips.Length + GlassClips.Length) % GlassClips.Length;

        /// <summary>Final gain of a layer, bus is Master gain times Ambience gain.</summary>
        public static float Gain(Layer layer, float distance, float speed, float bus, bool muted, bool indoors, bool onTram)
        {
            if (muted) return 0;
            bus = Clamp01(bus);
            switch (layer)
            {
                case Layer.TramPass:
                case Layer.TramBell:
                    return indoors || onTram ? 0 : Peak(layer) * Fall(distance, PassFull, PassFar) * Smooth(Math.Abs(speed) / 3f) * bus;
                case Layer.TramInterior:
                    // Only while riding: quiet at a stop, fuller when moving.
                    return onTram ? Peak(layer) * (.35f + .65f * Smooth(Math.Abs(speed) / 12f)) * bus : 0;
                case Layer.Glass:
                    return indoors || onTram ? 0 : Peak(layer) * Fall(distance, GlassFull, GlassFar) * bus;
                case Layer.Sparrows:
                    return indoors || onTram ? 0 : Peak(layer) * Fall(distance, SparrowFull, SparrowFar) * bus;
                default:
                    return 0;
            }
        }

        /// <summary>Rain on the roof: indoors, in a flat or a room, while it rains. Not on a tram.</summary>
        public static float RoofRainGain(float rain, bool indoors, bool onTram, float bus, bool muted) =>
            muted || !indoors || onTram ? 0 : Peak(Layer.RoofRain) * Clamp01(rain) * Clamp01(bus);

        /// <summary>Distance (m) to the nearest sparrow perch of MorningSites, or infinity.</summary>
        public static float NearestPerch(float x, float z, out int perch)
        {
            perch = -1; float best = float.PositiveInfinity;
            for (int i = 0; i < MorningSites.SparrowX.Length; i++)
            {
                float dx = MorningSites.SparrowX[i] - x, dz = MorningSites.SparrowZ[i] - z;
                float d = (float)Math.Sqrt(dx * dx + dz * dz);
                if (d < best) { best = d; perch = i; }
            }
            return best;
        }

        /// <summary>Sparrows sing by day and dry weather only.</summary>
        public static bool SparrowsOn(float daylight, float rain) => daylight > .5f && rain < .02f;

        // ---- synthesised clips (mono float, -1..1) ---------------------------

        sealed class Rng
        {
            uint s;
            public Rng(uint seed) { s = seed == 0 ? 1u : seed; }
            public float Next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return (s >> 8) / 8388608f - 1f; }
            public float Unit() => (Next() + 1) * .5f;
        }

        static void Normalise(float[] x, float peak)
        {
            float m = 0; foreach (var v in x) m = Math.Max(m, Math.Abs(v));
            if (m <= 0) return;
            float k = peak / m; for (int i = 0; i < x.Length; i++) x[i] *= k;
        }

        /// <summary>A tram bell: a lower, heavier triple strike than AndelSound.TramBell (one note near 880 Hz
        /// with inharmonic partials, three strikes 0.22 s apart). 1.6 s.</summary>
        public static float[] TramBell(int rate)
        {
            int n = (int)(rate * 1.6f);
            var o = new float[n];
            double[] f = { 880, 1397, 2210, 3120 }, a = { 1, .6, .35, .2 }, d = { 5, 8, 12, 18 };
            for (int hit = 0; hit < 3; hit++)
            {
                int at = (int)(hit * .22 * rate);
                for (int i = at; i < n; i++)
                {
                    double t = (double)(i - at) / rate, s = 0;
                    for (int k = 0; k < f.Length; k++) s += a[k] * Math.Exp(-d[k] * t) * Math.Sin(2 * Math.PI * f[k] * t);
                    o[i] += (float)(s * Math.Min(1, t * 1200) * (hit == 2 ? 1 : .8));
                }
            }
            Normalise(o, .7f);
            return o;
        }

        /// <summary>Sparrows: short chirps (a rising then falling tone near 3.2 kHz, 40 to 90 ms)
        /// in small groups with silences, a loop of 8 s with faded ends.</summary>
        public static float[] Sparrows(int rate, float seconds = 8f)
        {
            int n = (int)(rate * seconds);
            var o = new float[n];
            var r = new Rng(0x5A44u);
            double t0 = .3;
            while (t0 < seconds - 1)
            {
                int group = 2 + (int)(r.Unit() * 4);
                for (int c = 0; c < group; c++)
                {
                    double len = .04 + r.Unit() * .05, f0 = 2700 + r.Unit() * 1200, sweep = (r.Unit() - .3) * 1500;
                    int start = (int)(t0 * rate), count = (int)(len * rate);
                    double ph = 0;
                    for (int i = 0; i < count && start + i < n; i++)
                    {
                        double u = (double)i / count, env = Math.Sin(Math.PI * u);
                        ph += 2 * Math.PI * (f0 + sweep * Math.Sin(Math.PI * u)) / rate;
                        o[start + i] += (float)(env * env * (Math.Sin(ph) + .3 * Math.Sin(2 * ph)));
                    }
                    t0 += len + .06 + r.Unit() * .08;
                }
                t0 += .8 + r.Unit() * 1.6;
            }
            int fade = rate / 10;
            for (int i = 0; i < fade; i++) { float g = (float)i / fade; o[i] *= g; o[n - 1 - i] *= g; }
            Normalise(o, .6f);
            return o;
        }

        /// <summary>Rain on a roof: dense band-passed noise (hiss near 4 kHz) with random fat drops
        /// (short resonant taps at 600 to 1800 Hz), a seamless 6 s loop.</summary>
        public static float[] RoofRain(int rate, float seconds = 6f)
        {
            int n = (int)(rate * seconds);
            var o = new float[n];
            var r = new Rng(0xA1B7u);
            double lp1 = 0, lp2 = 0;
            for (int i = 0; i < n; i++)
            {
                double w = r.Next();
                lp1 += .55 * (w - lp1);       // low-pass 1
                lp2 += .06 * (lp1 - lp2);     // low-pass 2: hiss minus rumble
                o[i] = (float)(.7 * (lp1 - lp2));
            }
            int drops = (int)(seconds * 70);
            for (int k = 0; k < drops; k++)
            {
                int at = (int)(r.Unit() * n);
                double f = 600 + r.Unit() * 1200, amp = .15 + r.Unit() * .45, decay = 220 + r.Unit() * 260;
                int len = (int)(rate * .03);
                for (int i = 0; i < len; i++)
                {
                    double t = (double)i / rate;
                    o[(at + i) % n] += (float)(amp * Math.Exp(-decay * t) * Math.Sin(2 * Math.PI * f * t));
                }
            }
            Normalise(o, .6f);
            return o;
        }
    }
}
