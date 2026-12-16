using static System.MathF;

namespace PragueDrive
{
    // A default listener means the player is in the GT. Distance counts
    // actual metres walked, including when sliding along an obstruction.
    internal readonly struct WalkListener
    {
        public readonly bool Active;
        public readonly float X, Z, Speed, Distance;
        public readonly DriveSurfaceKind Surface;

        public WalkListener(float x, float z, float speed, float distance, DriveSurfaceKind surface)
        {
            Active = true;
            X = x;
            Z = z;
            Speed = speed;
            Distance = distance;
            Surface = surface;
        }
    }

    internal struct WalkFrame
    {
        public bool Active;
        public float Motor, Pan;
        public int Generation, Step;
        public float Force;
        public DriveSurfaceKind Surface;
    }

    // Main thread only. Keep one recent contact in the mailbox. Neither a
    // stalled callback nor a long frame should play several steps at once.
    internal struct WalkAcoustics
    {
        WalkListener previous;
        WalkFrame state;
        float phase, age;

        public void Stop() => previous = default;

        public TrafficListener Update(ref DriveFrame frame, DriveModel car, WalkListener walk,
                                      float rightX, float rightZ, float dt)
        {
            float dx = walk.X - previous.X, dz = walk.Z - previous.Z;
            float travel = walk.Distance - previous.Distance;
            float limit = 6 * dt + .06f; // Include a fixed simulation tick.
            float yaw = 0, speed = 0;
            if (!previous.Active || frame.Paused || frame.Volume <= 0 || !(dt > 0 && dt <= .1f)
                || !(travel >= 0 && travel <= limit && dx * dx + dz * dz <= limit * limit))
            {
                state.Generation = unchecked(state.Generation + 1);
                state.Force = 0;
                phase = .57f;
            }
            else
            {
                // Only the body's velocity contributes Doppler. Orbiting the
                // camera and changing the view cannot pull the pitch around.
                speed = walk.Speed >= 0 && walk.Speed < 6 ? walk.Speed : 0;
                yaw = Atan2(dx, dz) * (180 / PI);
                if (dx == 0 && dz == 0) speed = 0;
                float run = Min(1, Max(0, (speed - 1.68f) / 2.92f));
                age += dt;
                if (age > .12f) state.Force = 0;
                phase += travel / (.82f + .62f * run);
                if (phase >= 1)
                {
                    phase -= 1;
                    age = 0;
                    state.Step = unchecked(state.Step + 1);
                    state.Force = .55f + .45f * run;
                    state.Surface = walk.Surface;
                }
            }
            previous = walk;
            dx = car.X - walk.X;
            dz = car.Z - walk.Z;
            float d2 = dx * dx + dz * dz;
            float fade = Max(0, 1 - d2 / (54 * 54));
            state.Active = true;
            state.Motor = .63f * fade * fade / Sqrt(1 + d2 / 7);
            state.Pan = .69f * (dx * rightX + dz * rightZ) / Sqrt(3 + d2);
            frame.Walk = state;
            frame.Rpm = 900;
            frame.Speed = frame.Slip = frame.Throttle = frame.Bump = frame.Impact = 0;
            frame.Cockpit = frame.Horn = frame.Braking = false;
            return new TrafficListener(walk.X, walk.Z, rightX, rightZ, yaw, speed);
        }
    }

    internal sealed partial class DriveSynth
    {
        float motorGain = 1, motorPan;
        int lastStep, walkGeneration;
        DriveNoise shoeNoise = new DriveNoise(1109);
        Shoe leftShoe, rightShoe;

        void Footfalls(in WalkFrame walk, bool muted)
        {
            if (muted || !walk.Active || walk.Generation != walkGeneration)
            {
                leftShoe.Release();
                rightShoe.Release();
            }
            walkGeneration = walk.Generation;
            if (!muted && walk.Active && walk.Step != lastStep && walk.Force > 0)
            {
                if ((walk.Step & 1) == 1) leftShoe.Start(this, walk, -.18f);
                else rightShoe.Start(this, walk, .18f);
            }
            lastStep = walk.Step;
        }

        struct Shoe
        {
            DriveNoise texture;
            Filter body, sole, grain, cloth, air;
            float weight, grit, clothLevel, pan, gain, crunch;
            float heelTail, heelRise, toeTail, toeRise;
            float heelDecay, heelAttack, toeDecay, toeAttack, stoneDecay, chance;
            int toeTime, remaining;
            bool releasing;

            public bool Playing => remaining > 0;
            public void Release() => releasing = true;

            public void Start(DriveSynth s, WalkFrame walk, float side)
            {
                this = default;
                float force = walk.Force;
                // Give each contact its own weight, timing and audio-rate texture.
                float pitch = 1 + .115f * s.shoeNoise.Next();
                float pace = 1.27f - .46f * force + .14f * s.shoeNoise.Next();
                float dt = s.dt / pace;
                pan = side;
                gain = force * (.72f + .13f * s.shoeNoise.Next()) * s.ambienceGain;
                toeTime = (int)((.078f + .013f * s.shoeNoise.Next()) / dt);
                texture = new DriveNoise(1 + (uint)((s.shoeNoise.Next() + 1) * 8388608));
                heelTail = heelRise = 1;
                remaining = (int)(.34f / dt);
                heelDecay = Exp(-42 * dt);
                toeAttack = Exp(-127 * dt);
                toeDecay = Exp(-26 * dt);
                stoneDecay = Exp(-258 * dt);

                // The shoe body is shared. Surface texture comes from a
                // damped sole contact, grit, and softer leaves or fabric.
                (float hz, float ring, float hard, float loose, float density, float brush) = walk.Surface switch {
                    DriveSurfaceKind.Cobble   => (493, 1.28f, .92f, .14f, 145, .10f),
                    DriveSurfaceKind.Sidewalk => (387, 1.02f, .65f, .08f, 112, .09f),
                    DriveSurfaceKind.Grass    => (211, .74f, .14f, .25f, 660, .33f),
                    DriveSurfaceKind.Gravel   => (292, .89f, .43f, .66f, 238, .16f),
                    _                         => (279, .93f, .58f, .24f, 300, .11f)
                };
                weight = hard;
                grit = loose;
                clothLevel = brush;
                chance = 1 - 2 * density * s.dt;
                heelAttack = Exp(-(160 + 67 * hard) * dt);
                body.Tune((136 - 16 * hard) * pitch, s.dt, 1.03f);
                sole.Tune(hz * pitch, s.dt, ring);
                grain.Tune((walk.Surface == DriveSurfaceKind.Grass ? 1620 : 1320) * pitch, s.dt, .91f);
                cloth.Tune(930 * pitch, s.dt, .71f);
                air.Tune(2500 * pitch, s.dt);
            }

            public void Mix(DriveSynth s, ref float l, ref float r)
            {
                remaining--;
                if (releasing)
                {
                    gain *= 1 - 4 * s.attack;
                    if (gain < .0001f) remaining = 0;
                }
                // Load the heel over several milliseconds. The softer toe
                // follows with a separate envelope as weight rolls forward.
                if (--toeTime == 0) toeTail = toeRise = .67f;
                float heel = heelTail - heelRise, toe = toeTail - toeRise;
                float n = texture.Next();
                float thud = (1.66f + .40f * weight) * body.Band(n * (heel + .62f * toe));
                float scuff = weight * sole.Band(n * (.74f * heel + .53f * toe));
                if (texture.Next() > chance) crunch = .59f * heel + toe;
                float scrape = grit * grain.Band(n * crunch);
                float brush = clothLevel * cloth.Band(texture.Next() * (.35f * heel + toe));
                float ground = air.Low(thud + scuff + scrape);
                float level = gain * s.ambience.Value;
                l += level * ((1 - pan) * ground + (1 - .45f * pan) * brush);
                r += level * ((1 + pan) * ground + (1 + .45f * pan) * brush);
                heelTail *= heelDecay;
                heelRise *= heelAttack;
                toeTail *= toeDecay;
                toeRise *= toeAttack;
                crunch *= stoneDecay;
            }
        }
    }
}
