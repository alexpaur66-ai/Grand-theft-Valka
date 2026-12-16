using System;

namespace PragueDrive
{
    internal readonly struct BusListener
    {
        // Centre of the PŘESTÁVKA bus rear grille in the baked Terminal mesh.
        const float GrilleX = 67.536f, GrilleZ = -380.290f, Range = 25f;
        public readonly float Level, Pan, X, Z;

        BusListener(float level, float pan, float x, float z)
        {
            Level = level;
            Pan = pan;
            X = x;
            Z = z;
        }

        public static BusListener At(float x, float z, float rightX, float rightZ)
        {
            float dx = GrilleX - x, dz = GrilleZ - z;
            float d2 = dx * dx + dz * dz;
            if (!(d2 < Range * Range)) return default;
            float edge = 1 - d2 / (Range * Range);
            float level = edge * edge / MathF.Sqrt(1 + d2 / 16);
            float pan = (dx * rightX + dz * rightZ) / MathF.Sqrt(5 + d2);
            pan = float.IsNaN(pan) ? 0 : .68f * Math.Clamp(pan, -1, 1);
            return new BusListener(level, pan, x, z);
        }
    }

    internal sealed partial class DriveSynth
    {
        struct ParkedBus
        {
            BusListener listener;
            uint epoch;
            float level, pan, airAge;
            double firing, sway;
            int untilPurge;
            DriveNoise noise, timing;
            Filter bodywork, air;
            public bool Playing => listener.Level > 0;

            public void Init(float dt)
            {
                bodywork.Tune(398, dt, 1.28f);
                air.Tune(1220, dt, .64f);
                timing = new DriveNoise(14567);
                Reset();
            }

            public void Reset()
            {
                listener = default;
                level = pan = 0;
                firing = sway = 0;
                airAge = 1;
                bodywork.Reset();
                air.Reset();
            }

            public void Listen(DriveSynth s, BusListener next, uint nextEpoch, bool enabled)
            {
                float dx = next.X - listener.X, dz = next.Z - listener.Z;
                if (Playing && (next.Level == 0 || (enabled && (nextEpoch != epoch || dx * dx + dz * dz > 64))))
                    Reset();
                if (next.Level == 0 || !enabled) return;
                if (!Playing)
                {
                    noise = new DriveNoise(7891);
                    untilPurge = (int)(s.sampleRate * (5.8f + 2.6f * (1 + timing.Next())));
                }
                listener = next;
                epoch = nextEpoch;
            }

            public void Mix(DriveSynth s, float masterGain, ref float l, ref float r)
            {
                if (masterGain == 0 || s.ambience.Value == 0)
                {
                    Reset();
                    return;
                }
                level += s.mid * (listener.Level - level);
                pan += s.mid * (listener.Pan - pan);

                // Six-cylinder four-stroke at roughly 634 RPM, with a lightly
                // uneven governor and broad panel vibration near the vent.
                float drift = s.Tone(ref sway, .71f);
                float fundamental = s.Tone(ref firing, 31.7f + .42f * drift);
                float cosine = MathF.Cos((float)firing * Tau);
                float second = 2 * fundamental * cosine;
                float square = fundamental * fundamental;
                float third = fundamental * (3 - 4 * square);
                float idle = (.0075f * fundamental + .0105f * second + .0054f * third
                    + .0041f * second * (1 - 2 * square)) * (1 + .055f * drift);
                float turbulence = noise.Next() * s.ambienceGain;
                float rattle = bodywork.Band(turbulence) * (.009f + .017f * Math.Max(0, cosine));

                // A soft reservoir purge with no door mechanism, about twice a minute.
                if (--untilPurge == 0)
                {
                    airAge = 0;
                    untilPurge = (int)(s.sampleRate * (18 + 7 * (1 + timing.Next())));
                }
                float hiss = 0;
                if (airAge < .62f)
                {
                    float decay = 1 - airAge / .62f;
                    hiss = .036f * air.Band(turbulence) * Unit(airAge / .075f) * decay * decay;
                    airAge += s.dt;
                }
                float cabin = s.cabin;
                float sound = level * s.ambience.Value * (idle * (1 - .58f * cabin)
                    + rattle * (1 - .83f * cabin) + hiss * (1 - .87f * cabin));
                float spread = pan * (1 - .22f * cabin);
                l += sound * (1 - spread);
                r += sound * (1 + spread);
            }
        }
    }
}
