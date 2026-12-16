using System;
using static System.MathF;

namespace PragueDrive
{
    public enum DriveSurfaceKind { Asphalt, Cobble, Sidewalk, Grass, Gravel }

    public readonly struct DriveSurface
    {
        public readonly float Height;
        public readonly DriveSurfaceKind Kind;

        public DriveSurface(float height, DriveSurfaceKind kind = DriveSurfaceKind.Asphalt)
        {
            Height = height;
            Kind = kind;
        }
    }

    public sealed partial class DriveModel
    {
        public float BodyHeight => (float)heave;
        public float Pitch => pitch * Degrees; // Positive tips the nose down.
        public float Roll => roll * Degrees;   // Positive raises the right side.
        public float Bump { get; private set; }
        public DriveSurfaceKind Surface { get; private set; }
        public float WheelHeight(int index) => contact[index] + TyreRadius;

        /// <summary>Fraction of the four tyres touching this material.</summary>
        public float SurfaceWeight(DriveSurfaceKind kind)
        {
            float weight = 0f;
            for (int i = 0; i < 4; ++i)
                if (materials[i] == kind) weight += .25f;
            return weight;
        }

        Func<float, float, DriveSurface> sample;
        readonly DriveSurfaceKind[] materials = new DriveSurfaceKind[4];
        readonly float[] ground = new float[4], contact = new float[4], droop = new float[4];
        float grade, bank, roadGrip, rollingResistance;
        float pitch, roll, pitchRate, rollRate, heaveRate, acceleration;
        double heave;

        /// <summary>
        /// Override the built-in test lane. The callback supplies ground Y at each
        /// wheel, in metres above the same datum as the visible road. A custom road
        /// has no implicit perimeter. Supply physical barriers via SetObstacles.
        /// </summary>
        public void SetEnvironment(Func<float, float, DriveSurface> sample)
        {
            this.sample = sample;
            ResetRide();
        }

        public static float GroundHeight(float x, float z) =>
            Abs(x) < CurbX ? 0f : CurbHeight * Clamp((78f - Abs(z)) / 4f, 0f, 1f);

        static DriveSurface TestLane(float x, float z)
        {
            float y = GroundHeight(x, z);
            return new DriveSurface(y, y > 0 ? DriveSurfaceKind.Sidewalk : DriveSurfaceKind.Cobble);
        }

        void ResetRide()
        {
            Bump = heaveRate = pitchRate = rollRate = acceleration = 0f;
            ReadRoad(Sin(yaw), Cos(yaw), true);
            heave = MeanContact();
            pitch = -Atan(grade);
            roll = Atan(bank);
        }

        void ReadRoad(float s, float c, bool reset)
        {
            float travel = (Abs(Speed) + Abs(sideSpeed) + 1.5f * Abs(yawRate)) * Dt;
            float grip = 0, drag = 0, rise = 0;
            Bump *= Exp(-13f * Dt);
            for (int i = 0; i < 4; ++i)
            {
                float x = X + Side(i) * c + End(i) * s;
                float z = Z - Side(i) * s + End(i) * c;
                var road = sample == null ? TestLane(x, z) : sample(x, z);
                materials[i] = road.Kind;
                switch (road.Kind)
                {
                    case DriveSurfaceKind.Grass: grip += .63f; drag += 1.35f; break;
                    case DriveSurfaceKind.Gravel: grip += .77f; drag += .81f; break;
                    case DriveSurfaceKind.Sidewalk: grip += .89f; drag += .26f; break;
                    case DriveSurfaceKind.Cobble: grip += .96f; drag += .055f; break;
                    default: grip += 1f; break;
                }
                float dy = road.Height - ground[i];
                ground[i] = road.Height;
                if (reset || road.Height >= contact[i])
                {
                    contact[i] = road.Height;
                    droop[i] = 0f;
                }
                else
                {
                    // A wheel unloading over an edge takes time to extend.
                    droop[i] -= 38f * Dt;
                    contact[i] = Max(road.Height, contact[i] + droop[i] * Dt);
                }
                if (reset) continue;
                // Ignore gradual grades and the millimetre-scale variation caused
                // by sampling a mesh far from the world origin.
                float edge = Max(0f, Abs(dy) - .18f * travel - .0003f);
                if (dy > 0) rise += edge;
                Bump = Min(1f, Bump + edge * (3.4f + Min(3.6f, Abs(Speed) * .32f)));
            }
            // Prefer front contact on equal splits. The individual weights let
            // the audio mixer transition across the kerb wheel by wheel.
            Surface = materials[0];
            if (materials[1] == materials[2] || materials[1] == materials[3]) Surface = materials[1];
            else if (materials[2] == materials[3] && materials[0] != materials[1]) Surface = materials[2];
            roadGrip = .25f * grip;
            rollingResistance = .25f * drag;
            grade = Clamp((ground[0] + ground[1] - ground[2] - ground[3]) / (4f * Axle), -.3f, .3f);
            bank = Clamp((contact[1] + contact[3] - contact[0] - contact[2]) / (4f * Track), -.3f, .3f);
            // Crossing a kerb bleeds momentum but never creates a horizontal wall.
            Speed = Resist(Speed, Min(.14f * Abs(Speed), .45f * rise));
        }

        float MeanContact() => (contact[0] + contact[1] + contact[2] + contact[3]) * .25f;

        void UpdateRide(float s, float c, float previous, float lateral)
        {
            float previousHeight = MeanContact();
            ReadRoad(s, c, false);
            acceleration = Clamp(Approach(acceleration, (Speed - previous) / Dt, 8f), -15f, 15f);
            float desiredPitch = -Atan(grade) - Clamp(acceleration * .003f, -.032f, .018f);
            float desiredRoll = Atan(bank) + Clamp(lateral * .005f, -.048f, .048f);
            // Damped pitch, roll and vertical modes transfer the four contact
            // heights to the cabin. The wheels still track their own surfaces.
            pitchRate += ((desiredPitch - pitch) * 195f - 19f * pitchRate) * Dt;
            rollRate += ((desiredRoll - roll) * 225f - 20f * rollRate) * Dt;
            // Damping is relative to the moving road. Using world velocity here
            // would leave the body floating behind its wheels on a downhill run.
            float elevationRate = (MeanContact() - previousHeight) / Dt;
            float maxSlopeRate = .2f * (Abs(Speed) + Abs(sideSpeed));
            elevationRate = Clamp(elevationRate, -maxSlopeRate, maxSlopeRate);
            heaveRate += ((previousHeight - BodyHeight) * 306f + 22f * (elevationRate - heaveRate)) * Dt;
            pitch += pitchRate * Dt;
            roll += rollRate * Dt;
            heave += heaveRate * Dt;

            float tilt = Sin(pitch), lean = Sin(roll);
            for (int i = 0; i < 4; ++i)
            {
                float minHeight = contact[i] + tilt * End(i) - lean * Side(i) - .058f;
                if (heave >= minHeight) continue;
                heave = minHeight;
                heaveRate = Max(0, heaveRate);
            }
        }
    }
}
