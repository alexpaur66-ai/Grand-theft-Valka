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
        public float WheelHeight(int index)
        {
            float y = contact[index] + WheelRadius;
            // On a diagonal step a fully extended wheel can lose contact.
            // Keep its hub tied to the shell without lifting the road samples.
            return IsSaloon ? Max(y, RestingHub(index) - Saloon.Droop) : y;
        }

        /// <summary>Fraction of the four wheel centres over this material.</summary>
        public float SurfaceWeight(DriveSurfaceKind kind)
        {
            float weight = 0f;
            for (int i = 0; i < 4; ++i)
                if (materials[i] == kind) weight += .25f;
            return weight;
        }

        /// <summary>Material under one wheel centre (front left, front right, rear left, rear right).</summary>
        public DriveSurfaceKind WheelSurface(int index) => materials[index & 3];

        Func<float, float, DriveSurface> sample;
        readonly DriveSurfaceKind[] materials = new DriveSurfaceKind[4];
        readonly float[] ground = new float[4], contact = new float[4], droop = new float[4];
        float grade, bank, roadGrip, rearGrip, rollingResistance;
        readonly float[] lastStop = new float[4];
        bool sampledStops;
        float pitch, roll, pitchRate, rollRate, heaveRate, acceleration;
        double heave;

        /// <summary>
        /// Override the built-in test lane. The callback supplies ground Y across
        /// each tread, in metres above the visible road's datum. A custom road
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
            sampledStops = false;
            ReadRoad(Sin(yaw), Cos(yaw), true);
            heave = MeanContact();
            pitch = -Atan(grade);
            roll = Atan(bank);
            if (IsSaloon) SaloonStops();
        }

        // Body-relative zero-travel hub height in the Y-X-Z pitched and
        // rolled shell, around the same 508 mm pivot as the car view.
        float restingOffset, hubBank, hubPitch;
        float RestingHub(int i) => BodyHeight + restingOffset + hubBank * Side(i) - hubPitch * End(i);

        void SaloonStops()
        {
            const float pivot = .508f;
            restingOffset = pivot + Cos(pitch) * Cos(roll) * (WheelRadius - pivot);
            hubBank = Cos(pitch) * Sin(roll);
            hubPitch = Sin(pitch);
            float rise = 0;
            for (int i = 0; i < 4; i++)
                rise = Max(rise, contact[i] + WheelRadius - RestingHub(i) - Saloon.BumpStop);
            if (rise <= 0) return;
            heave += rise;
            heaveRate = Max(0, heaveRate);
        }

        DriveSurface Sample(float x, float z) => sample == null ? TestLane(x, z) : sample(x, z);

        // At a step, the leading tread touches before the hub passes the
        // lip. Follow the round tyre over it on either lock and in reverse.
        float TyreSupport(int wheel, float x, float z, float s, float c, DriveSurface centre)
        {
            if (wheel < 2)
            {
                float angle = WheelSteerAngle(wheel) / Degrees;
                float a = Sin(angle), b = Cos(angle);
                (s, c) = (s * b + c * a, c * b - s * a);
            }
            // Project the rolling arc onto the four corners of the tread.
            // The shoulders pick up shallow approaches. Even a 20 cm step
            // first touches within sqrt(2 * radius * height - height²).
            float reach = IsSaloon ? Saloon.StepReach : IsCrossover ? .30f : .29f;
            float shoulder = IsSaloon ? Saloon.TyreWidth * .5f : .08f;
            float y = centre.Height;
            for (int i = 0; i < 4; i++)
            {
                float along = i < 2 ? reach : -reach;
                float across = (i & 1) == 0 ? shoulder : -shoulder;
                float dx = s * along + c * across, dz = c * along - s * across;
                var corner = Sample(x + dx, z + dz);
                float low = centre.Height, high = corner.Height;
                // Skip normal road grades. At a material change also
                // check for a lower lip, as at the end of the test lane.
                if (high - low < (corner.Kind == centre.Kind ? .055f : .02f)) continue;

                // Only refine candidates. Locate the lip to about 1 mm
                // and reject continuous grades or a drop out of the map.
                float inner = 0, outer = 1, split = (low + high) * .5f;
                for (int j = 0; j < 8; j++)
                {
                    float mid = (inner + outer) * .5f;
                    float h = Sample(x + mid * dx, z + mid * dz).Height;
                    if (h < split) { inner = mid; low = h; }
                    else { outer = mid; high = h; }
                }
                if (high - low < .02f || high - low > .20f) continue;
                float d = (inner + outer) * .5f * reach;
                y = Max(y, high + Sqrt(WheelRadius * WheelRadius - d * d) - WheelRadius);
            }
            return y;
        }

        void ReadRoad(float s, float c, bool reset)
        {
            float travel = (Abs(Speed) + Abs(sideSpeed) + 1.5f * Abs(yawRate)) * Dt;
            // Ignore normal grades and sub-millimetre sampling noise.
            float slope = .18f * travel + .0003f;
            float grip = 0, drag = 0, rise = 0;
            rearGrip = 0;
            Bump *= Exp(-13f * Dt);
            for (int i = 0; i < 4; ++i)
            {
                float x = X + Side(i) * c + End(i) * s;
                float z = Z - Side(i) * s + End(i) * c;
                var road = Sample(x, z);
                materials[i] = road.Kind;
                float tyreGrip;
                switch (road.Kind)
                {
                    case DriveSurfaceKind.Grass: tyreGrip = .63f; drag += 1.35f; break;
                    case DriveSurfaceKind.Gravel: tyreGrip = .77f; drag += .81f; break;
                    case DriveSurfaceKind.Sidewalk: tyreGrip = .89f; drag += .26f; break;
                    case DriveSurfaceKind.Cobble: tyreGrip = .96f; drag += .055f; break;
                    default: tyreGrip = 1f; break;
                }
                grip += tyreGrip;
                if (i >= 2) rearGrip += .5f * tyreGrip;
                float dy = road.Height - ground[i];
                ground[i] = road.Height;
                float support = TyreSupport(i, x, z, s, c, road);
                float climb = support - contact[i];
                if (reset || support >= contact[i])
                {
                    contact[i] = support;
                    droop[i] = 0f;
                }
                else
                {
                    // A wheel unloading over an edge takes time to extend.
                    // Stop accelerating as soon as the tyre catches the slope.
                    droop[i] = Max(droop[i] - 38f * Dt, climb / Dt);
                    contact[i] = Max(support, contact[i] + droop[i] * Dt);
                }
                if (reset) continue;
                // Apply resistance over the actual climb, keeping the
                // short audio pulse at the material crossing.
                rise += Max(0f, climb - slope);
                float edge = Max(0f, Abs(dy) - slope);
                Bump = Min(1f, Bump + edge * (3.4f + Min(3.6f, Abs(Speed) * .32f)));
            }
            // Prefer front contact on equal splits. The individual weights let
            // the audio mixer transition across the kerb wheel by wheel.
            Surface = materials[0];
            if (materials[1] == materials[2] || materials[1] == materials[3]) Surface = materials[1];
            else if (materials[2] == materials[3] && materials[0] != materials[1]) Surface = materials[2];
            roadGrip = .25f * grip;
            rollingResistance = .25f * drag;
            grade = Clamp((contact[0] + contact[1] - contact[2] - contact[3]) / (4f * HalfWheelbase), -.3f, .3f);
            bank = Clamp((contact[1] + contact[3] - contact[0] - contact[2]) / (4f * HalfTrack), -.3f, .3f);
            // Limit the extra deceleration to 4 m/s², even when a whole
            // axle meets the lip within one physics tick.
            Speed = Resist(Speed, Min(4f * Dt, Min(.14f * Abs(Speed), .45f * rise)));
        }

        // The crossover has a shorter arch than the GT. The final 15 mm compress a
        // progressive rubber stop before the rigid limit protects the tyre shoulder.
        void CrossoverStops(float tilt, float lean, float maxSlopeRate)
        {
            const float travel = .015f, limit = .032f, fullPush = 4.5f; // metres, metres, m/s²
            float floor = float.NegativeInfinity, rate = 0, push = 0;
            for (int i = 0; i < 4; ++i)
            {
                // Use the same predicted body position for all four springs. Applying
                // a hard correction inside this loop would unload the later wheels.
                float stop = contact[i] + tilt * End(i) - lean * Side(i) - limit;
                float compression = (float)(stop - heave) + travel;
                if (compression > 0)
                {
                    float ratio = Min(1, compression / travel);
                    push += fullPush * ratio * ratio;
                }
                // At a tie the faster rising corner sets the next limit,
                // regardless of the order in which the wheels are sampled.
                if (stop >= floor)
                {
                    float velocity = sampledStops ? (stop - lastStop[i]) / Dt : 0;
                    rate = stop == floor ? Max(rate, velocity) : velocity;
                    floor = stop;
                }
                lastStop[i] = stop;
            }
            sampledStops = true;
            heaveRate += push * Dt;
            if (heave >= floor) return;
            heave = floor;
            // Leave the hard stop at the road's velocity. A kerb step cannot
            // inject more velocity than a steep continuous grade at this speed.
            heaveRate = Max(heaveRate, Clamp(rate, -maxSlopeRate, maxSlopeRate));
        }

        float MeanContact() => (contact[0] + contact[1] + contact[2] + contact[3]) * .25f;

        void UpdateRide(float s, float c, float previous, float lateral)
        {
            float previousHeight = MeanContact();
            ReadRoad(s, c, false);
            acceleration = Clamp(Approach(acceleration, (Speed - previous) / Dt, 8f), -15f, 15f);
            float desiredPitch = IsSaloon
                ? -Atan(grade) - Clamp(acceleration * Saloon.PitchGain * feel.Body, -Saloon.PitchCapBrake * feel.Body, Saloon.PitchCapSquat * feel.Body)
                : -Atan(grade) - Clamp(acceleration * .003f * feel.Body, -.032f * feel.Body, .018f * feel.Body);
            float desiredRoll = IsSaloon
                ? Atan(bank) + Clamp(lateral * Saloon.RollGain * feel.Body, -Saloon.RollCap * feel.Body, Saloon.RollCap * feel.Body)
                : Atan(bank) + Clamp(lateral * .005f * feel.Body, -.048f * feel.Body, .048f * feel.Body);
            // Damped pitch, roll and vertical modes transfer the four contact
            // heights to the cabin. The wheels still track their own surfaces.
            pitchRate += ((desiredPitch - pitch) * 195f - 19f * pitchRate) * Dt;
            rollRate += IsSaloon
                ? ((desiredRoll - roll) * Saloon.RollSpring - Saloon.RollDamping * rollRate) * Dt
                : ((desiredRoll - roll) * 225f - 20f * rollRate) * Dt;
            // Damping is relative to the moving road. Using world velocity here
            // would leave the body floating behind its wheels on a downhill run.
            float elevationRate = (MeanContact() - previousHeight) / Dt;
            float maxSlopeRate = .2f * (Abs(Speed) + Abs(sideSpeed));
            elevationRate = Clamp(elevationRate, -maxSlopeRate, maxSlopeRate);
            heaveRate += ((previousHeight - BodyHeight) * 306f + 22f * (elevationRate - heaveRate)) * Dt;
            pitch += pitchRate * Dt;
            roll += rollRate * Dt;
            heave += heaveRate * Dt;

            if (IsSaloon)
            {
                SaloonStops();
                return;
            }
            if (IsCrossover)
            {
                CrossoverStops(Sin(pitch), Sin(roll), maxSlopeRate);
                return;
            }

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
