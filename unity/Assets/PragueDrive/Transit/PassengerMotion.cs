using System;
using static System.MathF;

namespace PragueDrive
{
    // Analytic pose shared by live presentation, F9 and the offline checks.
    internal static class PassengerMotion
    {
        internal const float MaxYaw = .31f, MaxPitch = .074f;
        internal const float MaxRoll = .035f, MaxLeanPitch = .032f, MaxBreath = .009f, MaxHandLift = .018f;

        internal readonly struct Seat
        {
            internal readonly uint Seed;
            internal readonly float X, Z, RestYaw, DoorYaw;

            internal Seat(uint seed, float x, float z, float restYaw, float doorYaw)
            {
                Seed = seed;
                X = x;
                Z = z;
                RestYaw = restYaw;
                DoorYaw = doorYaw;
            }
        }

        // Same slots as carriage() in src/tram.js. Head angles are offsets
        // from the original portraits, including each seated person's bias.
        internal static readonly Seat[] Seats =
        {
            new Seat(431, -.834f, -4.208f, -.213f, .26f),
            new Seat(902,  .834f, -3.414f,  .102f, .22f),
            new Seat(623,  .834f,  2.938f, -.176f, .30f),
            new Seat(317, -.834f,  4.526f,  .427f, .20f),
        };

        internal readonly struct Coach
        {
            internal readonly double Clock;
            internal readonly float Speed, Forward, Lateral, Doors;

            internal Coach(double clock, float speed, float forward, float lateral, float doors)
            {
                Clock = clock;
                Speed = speed;
                Forward = forward;
                Lateral = lateral;
                Doors = doors;
            }

            internal bool SamePose(in Coach other) => Clock == other.Clock && Speed == other.Speed &&
                Forward == other.Forward && Lateral == other.Lateral && Doors == other.Doors;
        }

        internal readonly struct Pose
        {
            internal readonly float Yaw, Pitch, Roll, Lean, Breath, Hand;

            internal Pose(float yaw, float pitch, float roll, float lean, float breath, float hand)
            {
                Yaw = yaw;
                Pitch = pitch;
                Roll = roll;
                Lean = lean;
                Breath = breath;
                Hand = hand;
            }
        }

        static uint Hash(uint a, uint b)
        {
            unchecked
            {
                uint h = a * 0x9E3779B1u ^ (b + 0x7F4A7C15u + (a << 6) + (a >> 2));
                h ^= h >> 16;
                h *= 0x85EBCA6Bu;
                h ^= h >> 13;
                h *= 0xC2B2AE35u;
                return h ^ (h >> 16);
            }
        }

        static float Unit(uint a, uint b) => (Hash(a, b) & 0xFFFFFF) / 16777215f;

        internal static float Smooth(float t)
        {
            t = Math.Clamp(t, 0, 1);
            return t*t*(3 - 2*t);
        }

        // Time alone selects held glances and their eased transitions. No
        // blended or mutable random state can survive an arbitrary F9 seek.
        static void Glance(uint seed, double clock, out float yaw, out float pitch)
        {
            double Start(int i) => i*5.0 + (Unit(seed, unchecked((uint)i*2+1)) - .5f)*1.5;
            int k = (int)Math.Floor(clock / 5);
            if (clock < Start(k)) k--;
            else if (clock >= Start(k+1)) k++;
            float Yaw(int i) => (Unit(seed, unchecked((uint)i*2)) - .5f) * 1.6f * MaxYaw;
            float Pitch(int i) => (.2f + .8f*Unit(seed ^ 0xA5A5u, unchecked((uint)i))) * MaxPitch;
            float t = Smooth((float)((clock - Start(k)) / 1.2));
            yaw = Yaw(k-1) + (Yaw(k) - Yaw(k-1))*t;
            pitch = Pitch(k-1) + (Pitch(k) - Pitch(k-1))*t;
        }

        internal static Pose Evaluate(in Seat seat, in Coach coach, bool returnService, float strength)
        {
            double clock = Math.Max(0, coach.Clock);
            uint seed = returnService ? seat.Seed ^ 0x228Au : seat.Seed;
            Glance(seed, clock, out float yaw, out float pitch);
            yaw += (seat.DoorYaw - yaw) * (.6f * Math.Clamp(coach.Doors, 0, 1));
            float roll = Math.Clamp(coach.Lateral * .018f, -MaxRoll, MaxRoll);
            float lean = Math.Clamp(-coach.Forward * .018f, -MaxLeanPitch, MaxLeanPitch);
            double rate = .217 + .066*Unit(seed, 0xB0u);
            float depth = .7f + .3f*(1 - Math.Clamp(coach.Speed / 3, 0, 1));
            float breath = MaxBreath * depth * (float)Math.Sin(2*Math.PI*(rate*clock + Unit(seed, 0xB1u)));
            float hand = MaxHandLift * Math.Clamp((Abs(coach.Forward) - .45f) / .9f, 0, 1);
            return new Pose(yaw*strength, pitch*strength, roll*strength, lean*strength, breath*strength, hand*strength);
        }

        internal static float BodyWeight(float y) => Smooth((y - 1.35f) / .33f);
        internal static float NeckWeight(float y) => Smooth((y - 1.815f) / .110f);
        internal static float HandWeight(float y) => Smooth((1.515f - y) / .104f);
        internal static float NearStrength(float distance) => 1 - Smooth((distance - 16) / 12);
    }
}
