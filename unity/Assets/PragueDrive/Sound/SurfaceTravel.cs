using System;
using static System.MathF;

namespace PragueDrive
{
    // The material under each of the four wheel centres, in DriveModel order
    // (front left, front right, rear left, rear right). Main thread only.
    internal struct SurfaceContact
    {
        public DriveSurfaceKind FrontLeft, FrontRight, RearLeft, RearRight;
        public bool Valid;

        public DriveSurfaceKind this[int wheel] =>
            wheel == 0 ? FrontLeft : wheel == 1 ? FrontRight : wheel == 2 ? RearLeft : RearRight;

        public static SurfaceContact Uniform(DriveSurfaceKind kind) =>
            new SurfaceContact { FrontLeft = kind, FrontRight = kind, RearLeft = kind, RearRight = kind, Valid = true };

        public static SurfaceContact From(DriveModel car) => car == null ? default : new SurfaceContact {
            FrontLeft = car.WheelSurface(0), FrontRight = car.WheelSurface(1),
            RearLeft = car.WheelSurface(2), RearRight = car.WheelSurface(3), Valid = true };
    }

    // Original procedural rolling detail, one voice per wheel. Spray and
    // rain stay with RainSound; a wet road only softens the stone tick here. Each wheel
    // keeps its own travelled distance and its own blend of materials, so
    // the left pair can be on the kerb while the right pair is on asphalt,
    // and the rear axle reaches a seam after the front axle does.
    //
    //  - Cobbles: a soft carcass thump and a short stone tick at every sett
    //    edge (SettPitch, jittered), the familiar granite patter.
    //  - Footway paving: a duller, regular slab joint every SlabPitch.
    //  - Asphalt: sparse repair seams and cracks (mean CrackSpacing).
    //  - Rough verge (grass): irregular low thumps from ruts and clumps.
    //    Gravel keeps the existing rattle in DriveSynth and adds nothing here.
    //
    // Seams: each wheel's material weights move toward the new material in
    // proportion to the distance it rolls (BlendMetres, about a contact
    // patch), so a seam is a short crossfade in space, never a switch in
    // time, and nothing changes while the car stands still.
    // Rails: a wheel that has just touched a rail head skips its own joint
    // events for RailGuard seconds, leaving the rail click from
    // RailTyreSound as the single impact.
    // At rest: no event starts below MinSpeed, the voices decay to exact
    // zero, and Mix then adds nothing at all.
    //
    // Audio thread only after construction. No allocation in Prepare or Mix.
    internal sealed class SurfaceTravel
    {
        public const float SettPitch = .11f, SlabPitch = .50f, CrackSpacing = 7f, VergeMin = .22f, VergeMax = .65f;
        public const float BlendMetres = .22f, MinSpeed = .25f, RailGuard = .16f;
        const int Kinds = 5;

        struct Voice
        {
            // Thump and tick as decaying two-pole resonators.
            public float T1, T2, K1, K2;
            public float Tc, Tr, Ts, Kc, Kr, Ks;
        }

        readonly int rate;
        readonly float dt, smooth, lpCoeff, wetCoeff, fadeStep;
        readonly float[] weights = new float[4 * Kinds];
        readonly double[] nextSett = new double[4], nextSlab = new double[4], nextCrack = new double[4], nextVerge = new double[4];
        readonly double[] travelled = new double[4];
        readonly double[] lastRail = new double[4];
        readonly int[] guard = new int[4];
        readonly DriveSurfaceKind[] target = new DriveSurfaceKind[4];
        readonly Voice[] voices = new Voice[4];
        uint noise;
        int generation;
        bool primed, held;
        float speedTarget, speed, wet, fade = 1, lpL, lpR, wetL, wetR;

        public int Events { get; private set; }
        public int Suppressed { get; private set; }
        public bool Idle { get; private set; } = true;
        // Weight of the older shared cobble and slab loops in DriveSynth.Side:
        // off while per-wheel contact arrives, kept for frames without it.
        public float Legacy { get; private set; } = 1;

        public SurfaceTravel(int sampleRate, uint seed = 0x6A09E667u)
        {
            if (sampleRate < 8000 || sampleRate > 384000) throw new ArgumentOutOfRangeException(nameof(sampleRate));
            rate = sampleRate;
            dt = 1f / sampleRate;
            noise = seed == 0 ? 1u : seed;
            smooth = 1 - Exp(-dt / .037f);
            lpCoeff = 1 - Exp(-2 * PI * 900 * dt);
            wetCoeff = 1 - Exp(-2 * PI * 2600 * dt);
            fadeStep = dt / .005f;
            for (int w = 0; w < 4; w++) Tune(ref voices[w]);
            Forget();
        }

        void Tune(ref Voice v)
        {
            // Two-pole resonators: centre frequency and decay time.
            Resonator(115, .030f, out v.Tc, out v.Tr, out v.Ts);
            Resonator(1650, .009f, out v.Kc, out v.Kr, out v.Ks);
        }

        // y[n] = c y[n-1] - r2 y[n-2]. An impulse scaled by sin(w) gives the
        // same peak at every sample rate; the decay is set in seconds.
        void Resonator(float hz, float decay, out float c, out float r2, out float sine)
        {
            float r = Exp(-dt / decay), w = 2 * PI * Min(hz * dt, .45f);
            c = 2 * r * Cos(w);
            r2 = r * r;
            sine = Sin(w);
        }

        void Forget()
        {
            Array.Clear(weights, 0, weights.Length);
            for (int w = 0; w < 4; w++)
            {
                weights[w * Kinds] = 1; // Asphalt until the first contact.
                travelled[w] = 0;
                lastRail[w] = double.NegativeInfinity;
                guard[w] = 0;
                nextSett[w] = SettPitch * (.5 + .5 * Uniform());
                nextSlab[w] = SlabPitch * (.5 + .5 * Uniform());
                nextCrack[w] = CrackSpacing * (.2 + 1.6 * Uniform());
                nextVerge[w] = VergeMin + (VergeMax - VergeMin) * Uniform();
                voices[w].T1 = voices[w].T2 = voices[w].K1 = voices[w].K2 = 0;
            }
            primed = false;
            speed = 0;
            lpL = lpR = wetL = wetR = 0;
            Idle = true;
        }

        float Uniform()
        {
            noise ^= noise << 13;
            noise ^= noise >> 17;
            noise ^= noise << 5;
            return (noise >> 8) * (1f / 16777216f);
        }

        float Signed() => 2 * Uniform() - 1;

        // Once per published frame. Speed is signed (m/s); wet is 0..1.
        public void Prepare(in SurfaceContact contact, in RailFrame rails, float signedSpeed, float wetness, bool paused)
        {
            if (rails.Generation != generation)
            {
                generation = rails.Generation;
                for (int w = 0; w < 4; w++) lastRail[w] = double.NegativeInfinity;
            }
            Legacy = contact.Valid ? 0 : 1;
            if (!contact.Valid)
            {
                speedTarget = 0;
                held = true;
                return;
            }
            for (int w = 0; w < 4; w++) target[w] = contact[w];
            if (!primed)
            {
                // A fresh pose starts already blended, without a seam.
                for (int w = 0; w < 4; w++)
                {
                    for (int k = 0; k < Kinds; k++) weights[w * Kinds + k] = 0;
                    weights[w * Kinds + (int)target[w]] = 1;
                }
                primed = true;
            }
            Rail(0, rails.Outward.FrontLeftA, rails.Outward.FrontLeftB, rails.Parallel.FrontLeftA, rails.Parallel.FrontLeftB);
            Rail(1, rails.Outward.FrontRightA, rails.Outward.FrontRightB, rails.Parallel.FrontRightA, rails.Parallel.FrontRightB);
            Rail(2, rails.Outward.RearLeftA, rails.Outward.RearLeftB, rails.Parallel.RearLeftA, rails.Parallel.RearLeftB);
            Rail(3, rails.Outward.RearRightA, rails.Outward.RearRightB, rails.Parallel.RearRightA, rails.Parallel.RearRightB);
            speedTarget = paused || !(Abs(signedSpeed) < 100) ? 0 : signedSpeed;
            wet = Math.Max(0, Math.Min(1, wetness));
            if (!held && paused) fade = Math.Min(fade, 1);
            if (held && !paused) fade = 1;
            held = paused;
        }

        void Rail(int wheel, in RailFrame.Hit a, in RailFrame.Hit b, in RailFrame.Hit c, in RailFrame.Hit d)
        {
            double latest = Math.Max(Math.Max(a.Confirmed, b.Confirmed), Math.Max(c.Confirmed, d.Confirmed));
            if (latest > 0 && latest > lastRail[wheel])
            {
                lastRail[wheel] = latest;
                guard[wheel] = (int)(RailGuard * rate);
            }
        }

        // Once per output sample, after the main road layer. road is the
        // existing road fader (0..1), cabin and sealed the cockpit blends.
        public void Mix(float road, float cabin, float sealedCabin, ref float l, ref float r)
        {
            if (held)
            {
                if (Idle) return;
                fade -= fadeStep;
                if (fade <= 0)
                {
                    fade = 0;
                    for (int w = 0; w < 4; w++)
                        voices[w].T1 = voices[w].T2 = voices[w].K1 = voices[w].K2 = 0;
                    lpL = lpR = wetL = wetR = 0;
                    speed = 0;
                    Idle = true;
                    return;
                }
            }
            speed += smooth * (speedTarget - speed);
            if (speedTarget == 0 && Abs(speed) < .005f) speed = 0;
            float step = Abs(speed) * dt;
            if (step == 0 && Idle) return;

            float energy = Math.Min(1, Abs(speed) / 9f);
            float level = Sqrt(energy) * road;
            float outL = 0, outR = 0, active = 0;
            for (int w = 0; w < 4; w++)
            {
                ref var v = ref voices[w];
                if (step > 0) Roll(w, ref v, step, energy);
                if (guard[w] > 0) guard[w]--;
                float thump = v.Tc * v.T1 - v.Tr * v.T2;
                v.T2 = v.T1; v.T1 = thump;
                float tick = v.Kc * v.K1 - v.Kr * v.K2;
                v.K2 = v.K1; v.K1 = tick;
                float sum = .062f * thump + .021f * tick * (1 - .55f * wet);
                active += Abs(v.T1) + Abs(v.T2) + Abs(v.K1) + Abs(v.K2);
                // Left wheels lead the left channel. The rear pair is a little
                // further from the cabin and the listener.
                float g = (w < 2 ? 1 : .82f);
                if ((w & 1) == 0) { outL += g * sum; outR += .27f * g * sum; }
                else { outR += g * sum; outL += .27f * g * sum; }
            }
            if (active < 1e-6f && step == 0)
            {
                for (int w = 0; w < 4; w++) voices[w].T1 = voices[w].T2 = voices[w].K1 = voices[w].K2 = 0;
                lpL = lpR = wetL = wetR = 0;
                Idle = true;
                return;
            }
            Idle = false;
            // A wet road softens the tick: cut part of the top end.
            wetL += wetCoeff * (outL - wetL);
            wetR += wetCoeff * (outR - wetR);
            outL += .5f * wet * (wetL - outL);
            outR += .5f * wet * (wetR - outR);
            // Inside, the body passes the thump and blocks most of the tick.
            lpL += lpCoeff * (outL - lpL);
            lpR += lpCoeff * (outR - lpR);
            float inside = .8f * cabin;
            outL += inside * (lpL - outL);
            outR += inside * (lpR - outR);
            float gain = level * (1 - .30f * cabin) * (1 - .28f * sealedCabin) * fade;
            l += gain * outL;
            r += gain * outR;
        }

        void Roll(int w, ref Voice v, float step, float energy)
        {
            int at = w * Kinds;
            // Move the blend toward this wheel's material by distance rolled.
            float move = step / BlendMetres;
            float sum = 0;
            for (int k = 0; k < Kinds; k++)
            {
                float goal = (int)target[w] == k ? 1 : 0;
                float x = weights[at + k];
                x = x < goal ? Math.Min(goal, x + move) : Math.Max(goal, x - move);
                weights[at + k] = x;
                sum += x;
            }
            if (sum > 0) for (int k = 0; k < Kinds; k++) weights[at + k] /= sum;

            double d = travelled[w] += step;
            bool moving = Abs(speed) >= MinSpeed;
            bool guarded = guard[w] > 0;
            float asphalt = weights[at + (int)DriveSurfaceKind.Asphalt];
            float cobble = weights[at + (int)DriveSurfaceKind.Cobble];
            float slab = weights[at + (int)DriveSurfaceKind.Sidewalk];
            float verge = weights[at + (int)DriveSurfaceKind.Grass];
            if (d >= nextSett[w])
            {
                nextSett[w] += SettPitch * (.8f + .4f * Uniform());
                if (moving && cobble > .01f) Strike(ref v, cobble * energy, .8f + .4f * Uniform(), 1, guarded);
            }
            if (d >= nextSlab[w])
            {
                nextSlab[w] += SlabPitch * (.97f + .06f * Uniform());
                if (moving && slab > .01f) Strike(ref v, 1.35f * slab * energy, .9f, .45f, guarded);
            }
            if (d >= nextCrack[w])
            {
                nextCrack[w] += CrackSpacing * -Math.Log(Math.Max(1e-6, Uniform()));
                if (moving && asphalt > .01f) Strike(ref v, .7f * asphalt * energy, .7f, .6f, guarded);
            }
            if (d >= nextVerge[w])
            {
                nextVerge[w] += VergeMin + (VergeMax - VergeMin) * Uniform();
                if (moving && verge > .01f) Strike(ref v, 1.6f * verge * energy * (.5f + .5f * Uniform()), 1.4f, .1f, guarded);
            }
            // Keep the distance small so float precision never drifts.
            if (d > 1000)
            {
                travelled[w] -= 1000;
                nextSett[w] -= 1000; nextSlab[w] -= 1000; nextCrack[w] -= 1000; nextVerge[w] -= 1000;
            }
        }

        void Strike(ref Voice v, float amp, float thumpScale, float tickScale, bool guarded)
        {
            // Draw the same randoms either way, so a suppressed joint never
            // shifts the pattern of the joints that follow it.
            float sign = Signed();
            if (guarded) { Suppressed++; return; }
            Events++;
            float a = Sqrt(Math.Max(0, amp));
            v.T1 += a * thumpScale * v.Ts * .55f;
            v.K1 += a * tickScale * sign * v.Ks * .30f;
        }
    }
}
