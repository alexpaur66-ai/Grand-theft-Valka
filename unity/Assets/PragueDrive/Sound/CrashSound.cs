using System;

namespace PragueDrive
{
    /// <summary>
    /// Procedural crash sounds for the player car: a body thump scaled by the
    /// contact impulse, a glass tinkle for hard hits and a kerb or wall scrape
    /// while the car drags along an obstacle. No clips, like DriveSynth. Every
    /// level and pitch here is a design value, not a recording. Pure C#, so it
    /// compiles in the offline check; the Unity side is in
    /// Runtime/PragueGame.CrashSound.cs.
    /// </summary>
    internal sealed class CrashSound
    {
        /// <summary>Impulse (closing speed along the contact normal, m/s) under which nothing sounds.</summary>
        public const float MinImpulse = .5f;
        /// <summary>Impulse at which a thump is at full level. DriveModel normalises its Impact by 8 m/s.</summary>
        public const float FullImpulse = 8f;
        /// <summary>Impulse from which glass is heard.</summary>
        public const float GlassImpulse = 3.5f;
        /// <summary>Along-surface speed under which a scrape is silent, m/s.</summary>
        public const float MinScrapeSpeed = .5f;
        /// <summary>Speed at which a scrape reaches full level, m/s.</summary>
        public const float FullScrapeSpeed = 12f;
        /// <summary>Peak output of one layer; leaves headroom under the engine and road beds.</summary>
        public const float Headroom = .5f;

        /// <summary>Thump level 0..1, pitch ratio and glass level 0..1 for one impact.</summary>
        public readonly struct Hit
        {
            public readonly float Volume, Pitch, Glass;
            public Hit(float volume, float pitch, float glass) { Volume = volume; Pitch = pitch; Glass = glass; }
        }

        public static Hit Map(float impulse)
        {
            if (!(impulse >= MinImpulse)) return default;
            float t = Math.Min(1f, impulse / FullImpulse);
            float volume = (float)Math.Pow(t, .6);
            // Harder hits are heavier and lower.
            float pitch = 1.25f - .5f * t;
            float glass = impulse < GlassImpulse ? 0f : Math.Min(1f, (impulse - GlassImpulse) / (FullImpulse - GlassImpulse));
            return new Hit(volume, pitch, glass);
        }

        /// <summary>Scrape level 0..1 and the rate (pitch ratio) of its grit.</summary>
        public static void MapScrape(float speed, bool touching, out float volume, out float pitch)
        {
            speed = Math.Abs(speed);
            if (!touching || !(speed >= MinScrapeSpeed)) { volume = 0; pitch = 1; return; }
            float t = Math.Min(1f, speed / FullScrapeSpeed);
            volume = .15f + .85f * t;
            pitch = .8f + .6f * t;
        }

        // Written by the game thread, read by the audio thread.
        readonly object gate = new object();
        float pendingThump, pendingPitch, pendingGlass, scrapeGoal, scrapePitch;

        // Audio-thread state.
        uint rng = 0x9e3779b9u;
        float thumpAge = 9, thumpVol, thumpPitch = 1, thumpLow, thumpNoise;
        float glassAge = 9, glassVol;
        readonly float[] ping = new float[6], pingHz = new float[6], pingPhase = new float[6], pingTau = new float[6];
        float scrapeLevel, bandLow, bandBand;
        float grit;

        public void Strike(float impulse)
        {
            var h = Map(impulse);
            if (h.Volume <= 0) return;
            lock (gate)
            {
                if (h.Volume >= pendingThump) { pendingThump = h.Volume; pendingPitch = h.Pitch; }
                pendingGlass = Math.Max(pendingGlass, h.Glass);
            }
        }

        public void Scrape(float speed, bool touching)
        {
            MapScrape(speed, touching, out float v, out float p);
            lock (gate) { scrapeGoal = v; scrapePitch = p; }
        }

        float Noise()
        {
            rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5;
            return (rng & 0xffffff) / 8388608f - 1f;
        }

        /// <summary>Adds the crash layers to an interleaved buffer.</summary>
        public void Mix(float[] data, int channels, int rate, float gain = 1f)
        {
            float t = 0, p = 1, g = 0, goal, sp;
            lock (gate)
            {
                t = pendingThump; p = pendingPitch; g = pendingGlass;
                pendingThump = pendingGlass = 0;
                goal = scrapeGoal; sp = scrapePitch;
            }
            if (t > 0) { thumpAge = 0; thumpVol = t; thumpPitch = p; thumpLow = 0; thumpNoise = 0; }
            if (g > 0)
            {
                glassAge = 0; glassVol = g;
                for (int i = 0; i < ping.Length; i++)
                {
                    pingHz[i] = 2800 + 4200 * (Noise() * .5f + .5f);
                    pingTau[i] = .05f + .12f * (Noise() * .5f + .5f);
                    ping[i] = .4f + .6f * (Noise() * .5f + .5f);
                    pingPhase[i] = 0;
                }
            }
            float dt = 1f / rate;
            int frames = data.Length / channels;
            float lowK = 1f - (float)Math.Exp(-2 * Math.PI * 220 * dt);
            for (int n = 0; n < frames; n++)
            {
                float s = 0;
                if (thumpVol > 0 && thumpAge < 1.2f)
                {
                    float f = 58f * thumpPitch * (1 + 1.4f * (float)Math.Exp(-40 * thumpAge));
                    thumpNoise += 2 * (float)Math.PI * f * dt;
                    float body = (float)Math.Sin(thumpNoise) * (float)Math.Exp(-11 * thumpAge);
                    thumpLow += lowK * (Noise() - thumpLow);
                    float crunch = thumpLow * 2.4f * (float)Math.Exp(-26 * thumpAge);
                    s += (body + crunch) * thumpVol * Headroom;
                    thumpAge += dt;
                }
                if (glassVol > 0 && glassAge < .6f)
                {
                    float e = 0;
                    for (int i = 0; i < ping.Length; i++)
                    {
                        pingPhase[i] += 2 * (float)Math.PI * pingHz[i] * dt;
                        e += (float)Math.Sin(pingPhase[i]) * ping[i] * (float)Math.Exp(-glassAge / pingTau[i]);
                    }
                    s += e / ping.Length * glassVol * Headroom * .8f;
                    glassAge += dt;
                }
                // Scrape: band-passed noise, level eased so it does not click.
                scrapeLevel += (goal - scrapeLevel) * Math.Min(1f, 30 * dt);
                if (scrapeLevel > 1e-4f)
                {
                    float k = 2 * (float)Math.Sin(Math.PI * Math.Min(.45f, 1500f * sp * dt));
                    float x = Noise();
                    bandLow += k * bandBand;
                    float high = x - bandLow - .45f * bandBand;
                    bandBand += k * high;
                    grit += dt * 38 * sp;
                    if (grit > 1) grit -= 1;
                    float chatter = .65f + .35f * (grit < .5f ? 1 : .25f);
                    s += bandBand * scrapeLevel * chatter * Headroom * .9f;
                }
                s *= gain;
                for (int c = 0; c < channels; c++) data[n * channels + c] += s;
            }
        }
    }
}
