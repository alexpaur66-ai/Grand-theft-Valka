using static System.MathF;

namespace PragueDrive
{
    internal sealed partial class DriveSynth
    {
        // Private streams keep every dry source sample-identical, even
        // after a shower. Weather bypasses the shared wall reflections so
        // that fading it out leaves no wet tail in the other groups.
        DriveNoise weather = new DriveNoise(3911), drops = new DriveNoise(8317);
        readonly Drop[] falling = new Drop[10];
        RainSide wetLeft, wetRight;
        DriveNoise wiping = new DriveNoise(4159);
        Filter bladeAir, rubberLip, bladeWash;
        MixRamp blade;
        MixRamp rainShelter, roadShelter;
        float shower;
        int ringing;

        void Rain(float target, ref float l, ref float r)
        {
            float fade = dt * 6;
            shower = shower < target ? Min(target, shower + fade) : Max(target, shower - fade);
            if (shower == 0)
            {
                blade = default;
                ringing = 0;
                return;
            }

            // The tread throws a broader spray as it gathers water. The
            // hard surface hisses more than the verge. Speed is smoothed
            // and unsigned in the main synth, including in reverse.
            float wash = Unit(speed / 23) * (1 - .83f * grass - .63f * gravel);
            wash *= 1 - .82f * roadShelter.Next();
            float cover = rainShelter.Next();
            float a = wetLeft.Sheet(this, wash);
            float b = wetRight.Sheet(this, wash);
            float x = a + .23f * b, y = b + .23f * a;

            // Random arrival times, independent of buffer boundaries.
            // A moving windscreen sweeps through more drops per second.
            float rate = (38 + 79 * shower) * (1 + .43f * cabin * wash);
            if (drops.Next() < 2 * rate * dt - 1 && ringing < falling.Length)
                falling[ringing++].Strike(this);
            float nearDrops = 1 - .70f * cover;
            for (int i = ringing - 1; i >= 0; i--)
                if (!falling[i].Tick(this, nearDrops, ref x, ref y))
                    falling[i] = falling[--ringing];

            if (cover > 0)
            {
                // Close drops fall away under the roof, leaving a darker
                // outside bed. Keep it out of the dry street reflections.
                x += cover * (wetLeft.UnderRoof(x) - x);
                y += cover * (wetRight.UnderRoof(y) - y);
            }

            // Follow the linkage through both stops without a separate clock.
            // The return crosses glass just cleared of most of the water.
            float sweep = blade.Next();
            if (sweep != 0)
            {
                float contact = bladeAir.Low(wiping.Next() * ambienceGain);
                float lip = .033f * rubberLip.Band(contact);
                float film = (sweep > 0 ? .022f : .011f) * bladeWash.Band(contact);
                float brush = Abs(sweep) * (lip + film);
                x += .94f * brush;
                y += 1.06f * brush;
            }

            float gain = shower * ambience.Value;
            l += gain * x;
            r += gain * y;
        }

        struct RainSide
        {
            Filter distant, patter, close, runoff, spray, window, air, roof;
            float surge;

            public void Init(float dt)
            {
                distant.Tune(540, dt, .55f);
                patter.Tune(2130, dt, .72f);
                close.Tune(4900, dt, .89f);
                runoff.Tune(380, dt, .66f);
                spray.Tune(3560, dt, .62f);
                window.Tune(1780, dt);
                air.Tune(6900, dt);
                roof.Tune(980, dt);
            }

            public float UnderRoof(float rain) => .62f * roof.Low(rain) + .09f * rain;

            public float Sheet(DriveSynth s, float wash)
            {
                // Thousands of distant impacts merge into a soft bed.
                // Sparser, brighter spatters come from nearby paving.
                float field = s.weather.Next() * s.ambienceGain;
                float scatter = s.weather.Next() > 1 - 6200 * s.dt
                    ? s.weather.Next() * s.ambienceGain * s.ambienceGain : 0;
                float bed = .049f * distant.Band(field) + .025f * patter.Band(field)
                    + .059f * close.Band(scatter);
                if (s.control == s.controlPeriod) surge += .023f * (s.weather.Next() - surge);
                float water = s.weather.Next() * s.ambienceGain;
                float hiss = .095f * runoff.Band(water) + .041f * spray.Band(water);
                float open = bed * (.83f + .24f * s.gust + surge)
                    + wash * hiss * (1 + 1.8f * surge);
                open = air.Low(open);
                return open + s.cabin * (.75f * window.Low(open) - open);
            }
        }

        // A short pressure pulse excites the surface, followed by the
        // spray as the drop breaks up. Each contact has its own position,
        // size, resonances and decay. Glass rings higher than the roof.
        struct Drop
        {
            Filter body, splash;
            float pan, pulse, burst, decay, level;
            int remaining;

            public void Strike(DriveSynth s)
            {
                this = default;
                float size = .5f + .5f * s.drops.Next();
                float pitch = 1.14f - .32f * size + .24f * s.drops.Next();
                bool inside = s.drops.Next() < 2 * s.cabin - 1;
                bool glass = inside && s.drops.Next() < -.25f;
                float hz = glass ? 2640 : inside ? 718 : 1710;
                body.Tune(hz * pitch, s.dt, glass ? 11 : inside ? 6 : 2.3f);
                splash.Tune((inside ? 3020 : 4850) * pitch, s.dt, .84f);
                pan = .76f * s.drops.Next();
                level = .023f + .099f * size * size * size;
                pulse = (inside ? 9.2f : 1.25f) * s.ambienceGain * s.ambienceGain;
                burst = (inside ? .51f : .73f) * s.ambienceGain;
                decay = Exp(-(700 - 362 * size) * s.dt);
                remaining = (int)((inside ? .026f : .019f) * s.sampleRate);
            }

            public bool Tick(DriveSynth s, float proximity, ref float l, ref float r)
            {
                float hit = body.Band(pulse);
                pulse = 0;
                float scatter = splash.Band(s.weather.Next() * burst);
                burst *= decay;
                float v = level * (hit + scatter) * proximity;
                l += (1 - pan) * v;
                r += (1 + pan) * v;
                return --remaining > 0;
            }
        }
    }
}
