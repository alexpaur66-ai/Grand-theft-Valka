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
            Filter body, sole, edge, grain, cloth, air;
            float weight, grit, clothLevel, pan, gain, heel, toe, crunch, rustle;
            float impulse, impulseDecay, heelDecay, toeDecay, stoneDecay, brushDecay, chance;
            int toeTime, remaining;
            bool releasing;

            public bool Playing => remaining > 0;
            public void Release() => releasing = true;

            public void Start(DriveSynth s, WalkFrame walk, float side)
            {
                this = default;
                float force = walk.Force;
                float pitch = 1 + .09f * s.shoeNoise.Next();
                float pace = 1.38f - .57f * force + .1f * s.shoeNoise.Next();
                float dt = s.dt / pace;
                pan = side;
                gain = force * (.91f + .09f * s.shoeNoise.Next());
                heel = 1;
                impulse = .18f / Sqrt(s.sampleRate / 48000f);
                impulseDecay = Exp(-780 * dt);
                toeTime = (int)(.064f / dt);
                remaining = (int)(.35f / dt);
                heelDecay = Exp(-49 * dt);
                toeDecay = Exp(-27 * dt);
                brushDecay = Exp(-21 * dt);
                stoneDecay = Exp(-449 * dt);
                body.Tune(112 * pitch, s.dt, 1.14f);
                cloth.Tune(1270 * pitch, s.dt, .69f);
                air.Tune(5830 * pitch, s.dt);

                // Impact and scrape are separate. Hard setts ring briefly,
                // grass brushes over, loose stones continue shifting after
                // the toe has landed. Asphalt has a short sandy scuff.
                (float hz, float ring, float hard, float loose, float density) = walk.Surface switch {
                    DriveSurfaceKind.Cobble   => (717, 4.9f, 1.36f, .17f, 178),
                    DriveSurfaceKind.Sidewalk => (467, 1.8f, .93f, .11f, 121),
                    DriveSurfaceKind.Grass    => (230, .72f, .16f, .23f, 994),
                    DriveSurfaceKind.Gravel   => (292, .92f, .46f, .67f, 247),
                    _                         => (263, 1.1f, .7f, .30f, 333)
                };
                weight = hard;
                grit = loose;
                clothLevel = walk.Surface == DriveSurfaceKind.Grass ? .17f : .066f;
                chance = 1 - 2 * density * dt;
                sole.Tune(hz * pitch, s.dt, ring);
                edge.Tune(2.56f * hz * pitch, s.dt, ring);
                grain.Tune((walk.Surface == DriveSurfaceKind.Grass ? 3280 : 2130) * pitch, s.dt, 1.13f);
                gain *= Sqrt(s.sampleRate / 48000f);
            }

            public void Mix(DriveSynth s, ref float l, ref float r)
            {
                remaining--;
                if (releasing)
                {
                    gain *= 1 - 4 * s.attack;
                    if (gain < .0001f) remaining = 0;
                }
                // Heel strike, then a broader sole contact and a softer
                // swish from the opposite arm. All three go to the same
                // short stereo reflections as the rest of the street.
                if (--toeTime == 0) { toe = .69f; rustle = 1; }
                float n = s.shoeNoise.Next();
                float hit = n * (heel + toe) + impulse;
                impulse *= impulseDecay;
                float thud = body.Band(hit) * (.97f + weight);
                float slap = weight * (.84f * sole.Band(hit) + .43f * edge.Band(hit));
                float pressure = heel + rustle;
                if (s.shoeNoise.Next() > chance) crunch = pressure;
                float scrape = grit * grain.Band(n * crunch);
                float brush = clothLevel * cloth.Band(s.shoeNoise.Next()) * rustle * (1 - toe);
                float ground = air.Low(thud + slap + scrape);
                float level = gain * s.ambience.Value;
                l += level * ((1 - pan) * ground + (1 + pan) * brush);
                r += level * ((1 + pan) * ground + (1 - pan) * brush);
                heel *= heelDecay;
                toe *= toeDecay;
                crunch *= stoneDecay;
                rustle *= brushDecay;
            }
        }
    }
}
