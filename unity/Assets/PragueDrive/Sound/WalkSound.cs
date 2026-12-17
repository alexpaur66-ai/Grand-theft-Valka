using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // Street follows the outdoor surface. Indoor floors supply their own response.
    internal enum WalkFloor : byte { Street, Oak, Parquet, Rug, Terrazzo }

    // A default listener means the player is in the GT. Distance counts
    // actual metres walked, including when sliding along an obstruction.
    internal readonly struct WalkListener
    {
        public readonly bool Active;
        public readonly float X, Z, Speed, Distance;
        public readonly DriveSurfaceKind Surface;
        public readonly WalkFloor Floor;

        public WalkListener(float x, float z, float speed, float distance, DriveSurfaceKind surface,
                            WalkFloor floor = WalkFloor.Street)
        {
            Active = true;
            X = x;
            Z = z;
            Speed = speed;
            Distance = distance;
            Surface = surface;
            Floor = floor;
        }
    }

    internal struct WalkFrame
    {
        public bool Active;
        public float Motor, Pan;
        public int Generation, Step;
        public float Force, Damp;
        public DriveSurfaceKind Surface;
        // The floor of the latest contact. Threshold marks the first contact
        // after the floor changed, which blends the two floors.
        public WalkFloor Floor, From;
        public bool Threshold;
    }

    // Main thread only. Keep one recent contact in the mailbox. Neither a
    // stalled callback nor a long frame should play several steps at once.
    internal struct WalkAcoustics
    {
        WalkListener previous;
        WalkFrame state;
        float phase, age;
        bool placed;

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
                    state.Force = .36f + .19f * Min(1, speed / 1.68f) + .45f * run;
                    state.Surface = walk.Surface;
                    state.Damp = walk.Floor == WalkFloor.Street ? ShowerField.RoadWetness(frame.Rain, frame.RainCover) : 0;
                    state.From = placed ? state.Floor : walk.Floor;
                    state.Threshold = state.From != walk.Floor;
                    state.Floor = walk.Floor;
                    placed = true;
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
            Filter body, sole, grain, cloth, air, board;
            float weight, grit, clothLevel, pan, gain, crunch, timber;
            float heelTail, heelRise, toeTail, toeRise, toeLoad;
            float heelDecay, heelAttack, toeDecay, toeAttack, stoneDecay, chance;
            float heelPress, heelPressStep;
            int toeTime, remaining;
            bool releasing;

            public bool Playing => remaining > 0;
            public void Release() => releasing = true;

            public void Start(DriveSynth s, WalkFrame walk, float side)
            {
                this = default;
                float force = walk.Force;
                // Vary the landing pressure and how far the foot rolls. The
                // floor keeps nearly the same resonances from step to step.
                float pitch = 1 + .035f * s.shoeNoise.Next();
                float landing = .5f + .5f * s.shoeNoise.Next();
                float roll = .5f + .5f * s.shoeNoise.Next();
                float pace = 1.25f - .42f * force + .16f * s.shoeNoise.Next();
                float dt = s.dt / pace;
                pan = side;
                gain = force * (.53f + .16f * landing + .12f * Max(0, (force - .55f) / .45f)) * s.ambienceGain;
                toeTime = (int)((.051f + .057f * roll) / dt);
                toeLoad = .20f + .62f * roll + .06f * force;
                texture = new DriveNoise(1 + (uint)((s.shoeNoise.Next() + 1) * 8388608));
                heelTail = heelRise = (1.10f - .34f * roll) * (.92f + .16f * landing);
                heelPressStep = s.dt / Max(.006f, .013f + .005f * roll - .007f * landing - .004f * force);
                remaining = (int)(.34f / dt);
                heelDecay = Exp(-(34 + 15 * landing) * dt);
                toeAttack = Exp(-(102 + 32 * landing) * dt);
                toeDecay = Exp(-(24 + 5 * roll) * dt);
                stoneDecay = Exp(-258 * dt);

                // The shoe body is shared. Surface texture comes from a
                // damped sole contact, grit, and softer leaves or fabric.
                (float bodyHz, float hz, float grainHz, float ring, float hard, float loose, float density, float brush) = walk.Surface switch {
                    DriveSurfaceKind.Cobble   => (146, 493, 1530, 1.28f, .92f, .14f, 145, .10f),
                    DriveSurfaceKind.Sidewalk => (128, 387, 1320, 1.02f, .65f, .08f, 112, .09f),
                    DriveSurfaceKind.Grass    => (104, 211, 1620, .74f, .14f, .25f, 660, .33f),
                    DriveSurfaceKind.Gravel   => (122, 292, 1700, .89f, .43f, .66f, 238, .16f),
                    _                         => (98,  279, 1110, .93f, .58f, .24f, 300, .11f)
                };
                if (walk.Floor != WalkFloor.Street || walk.Threshold)
                {
                    var street = new Floorboard {
                        BodyHz = bodyHz, Hz = hz, GrainHz = grainHz, Ring = ring, Hard = hard,
                        Loose = loose, Density = density, Brush = brush,
                        BoardHz = 178, BoardQ = 1, Body = 1, Air = 2500, Level = 1
                    };
                    Indoors(s, walk, street, pitch, dt, landing, roll);
                    return;
                }
                float damp = walk.Damp > 0 ? Min(1, walk.Damp) : 0;
                weight = hard * (1 - .09f * damp);
                grit = loose * (1 - .4f * damp);
                clothLevel = (brush + .055f * damp) * (.79f + .42f * roll);
                chance = 1 - 2 * density * s.dt;
                heelAttack = Exp(-(160 + 67 * hard) * (.85f + .27f * landing) * dt);
                body.Tune(bodyHz * pitch, s.dt, 1.03f);
                sole.Tune(hz * pitch, s.dt, ring);
                grain.Tune(grainHz * pitch * (1 - .15f * damp), s.dt, .91f);
                cloth.Tune(930 * pitch, s.dt, .71f);
                air.Tune(2500 * pitch, s.dt);
            }

            // One contact on an indoor floor, or the first contact after the
            // floor changed. The outdoor values arrive as the Street floor.
            struct Floorboard
            {
                public float Hz, Ring, Hard, Loose, Density, Brush;
                public float GrainHz, BoardHz, BoardQ, Timber, Body, Air, Level;
                public float BodyHz;
            }

            static Floorboard Board(WalkFloor floor, in Floorboard street)
            {
                switch (floor)
                {
                    // Warm boards: a low, slightly hollow timber ring.
                    case WalkFloor.Oak: return new Floorboard {
                        BodyHz = 127.68f, Hz = 302, Ring = 1.12f, Hard = .52f, Loose = .02f, Density = 90, Brush = .07f,
                        GrainHz = 1900, BoardHz = 178, BoardQ = 16, Timber = 3.2f, Body = 1, Air = 2100, Level = .9f };
                    // Herringbone blocks: tighter and brighter, a short knock.
                    case WalkFloor.Parquet: return new Floorboard {
                        BodyHz = 120.8f, Hz = 640, Ring = 1.52f, Hard = .95f, Loose = .14f, Density = 150, Brush = .05f,
                        GrainHz = 2650, BoardHz = 420, BoardQ = 9, Timber = 1.7f, Body = .88f, Air = 3800, Level = .85f };
                    // Rug: the heel sinks in, little more than cloth and a dull thud.
                    case WalkFloor.Rug: return new Floorboard {
                        BodyHz = 135.04f, Hz = 166, Ring = .58f, Hard = .06f, Loose = 0, Density = 60, Brush = .08f,
                        GrainHz = 1320, BoardHz = 120, BoardQ = 1.2f, Timber = 0, Body = .55f, Air = 800, Level = .85f };
                    case WalkFloor.Terrazzo: return new Floorboard {
                        BodyHz = 121.44f, Hz = 715, Ring = .88f, Hard = .91f, Loose = .05f, Density = 120, Brush = .055f,
                        GrainHz = 2860, BoardHz = 220, BoardQ = 2, Timber = 0, Body = .82f, Air = 4350, Level = .82f };
                    default: return street;
                }
            }

            void Indoors(DriveSynth s, in WalkFrame walk, in Floorboard street, float pitch, float dt,
                         float landing, float roll)
            {
                var f = Board(walk.Floor, street);
                if (walk.Threshold)
                {
                    // A smooth threshold: the first contact across a doorway
                    // sits halfway between the two floors, a little softer.
                    var g = Board(walk.From, street);
                    f.BodyHz = .5f * (f.BodyHz + g.BodyHz);
                    f.Hz = .5f * (f.Hz + g.Hz);
                    f.Ring = .5f * (f.Ring + g.Ring);
                    f.Hard = .5f * (f.Hard + g.Hard);
                    f.Loose = .5f * (f.Loose + g.Loose);
                    f.Density = .5f * (f.Density + g.Density);
                    f.Brush = .5f * (f.Brush + g.Brush);
                    f.GrainHz = .5f * (f.GrainHz + g.GrainHz);
                    f.BoardHz = .5f * (f.BoardHz + g.BoardHz);
                    f.BoardQ = .5f * (f.BoardQ + g.BoardQ);
                    f.Timber = .5f * (f.Timber + g.Timber);
                    f.Body = .5f * (f.Body + g.Body);
                    f.Air = .5f * (f.Air + g.Air);
                    f.Level = .45f * (f.Level + g.Level);
                }
                weight = f.Hard;
                grit = f.Loose;
                clothLevel = f.Brush * (.79f + .42f * roll);
                timber = f.Timber;
                gain *= f.Level;
                chance = 1 - 2 * f.Density * s.dt;
                // A soft floor loads the heel more slowly.
                heelAttack = Exp(-(160 + 67 * f.Hard) * f.Body * (.85f + .27f * landing) * dt);
                body.Tune(f.BodyHz * pitch, s.dt, 1.03f);
                sole.Tune(f.Hz * pitch, s.dt, f.Ring);
                grain.Tune(f.GrainHz * pitch, s.dt, .91f);
                cloth.Tune(930 * pitch, s.dt, .71f);
                air.Tune(f.Air * pitch, s.dt);
                board.Tune(f.BoardHz * pitch, s.dt, f.BoardQ);
            }

            public void Mix(DriveSynth s, ref float l, ref float r, bool reflect, ref Vector2 send)
            {
                remaining--;
                if (releasing)
                {
                    gain *= 1 - 4 * s.attack;
                    if (gain < .0001f) remaining = 0;
                }
                // Load the heel over several milliseconds. The softer toe
                // follows with a separate envelope as weight rolls forward.
                if (--toeTime == 0) toeTail = toeRise = toeLoad;
                heelPress = Min(1, heelPress + heelPressStep);
                float heel = heelPress * (heelTail - heelRise), toe = toeTail - toeRise;
                float n = texture.Next();
                float thud = (1.62f + .40f * weight) * body.Band(n * (heel + .62f * toe));
                float scuff = weight * sole.Band(n * (.74f * heel + .53f * toe));
                if (texture.Next() > chance) crunch = .59f * heel + toe;
                float scrape = grit * grain.Band(n * crunch);
                // Floorboards keep ringing a little after the heel has landed.
                if (timber > 0) scrape += timber * board.Band(n * (heel + .4f * toe) + .35f * heel);
                float brush = clothLevel * cloth.Band(texture.Next() * (.35f * heel + toe));
                float ground = air.Low(thud + scuff + scrape);
                float level = gain * s.ambience.Value;
                float left = (1 - pan) * ground + (1 - .45f * pan) * brush;
                float right = (1 + pan) * ground + (1 + .45f * pan) * brush;
                l += level * left;
                r += level * right;
                if (reflect) send += gain * new Vector2(left, right);
                heelTail *= heelDecay;
                heelRise *= heelAttack;
                toeTail *= toeDecay;
                toeRise *= toeAttack;
                crunch *= stoneDecay;
            }
        }
    }
}
