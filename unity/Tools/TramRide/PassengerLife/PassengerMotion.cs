using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // Restrained motion for a few seated tram riders (tasks 443–445).
    // Pure and allocation-free: a pose depends only on the rider's seat seed
    // and the coach state passed in, never on frame rate or earlier calls, so
    // a paused clock freezes it, a reset clock restarts it and F9 replays it
    // from recorded coach state. Angles are radians in the coach frame of the
    // seat (riders face +Z; positive yaw turns towards +X, the door side;
    // positive pitch looks up; positive lean pitch tips forward; positive
    // lean roll tips towards +X).
    internal static class PassengerMotion
    {
        // Limits. These are design values, kept small on purpose.
        internal const float MaxGazeYaw = .44f;     // 25°
        internal const float MaxGazePitch = .17f;   // 10°
        internal const float MaxLeanRoll = .07f;    // 4°
        internal const float MaxLeanPitch = .05f;   // 2.9°
        internal const float MaxBreath = .012f;     // chest scale, ±1.2 %
        internal const float MaxHandLift = .05f;    // metres
        internal const float GazeBlend = 1.2f;      // seconds to turn the head
        internal const float LeanPerAccel = .018f;  // rad per m/s²
        internal const float DoorPull = .6f;        // share of gaze towards the open door

        internal const float SwayLag = .35f;        // seconds, acceleration smoothing

        // One step of the acceleration filter, run on the tram's fixed
        // 120 Hz tick (never per rendered frame). The filtered values are
        // what Coach carries, and what F9 records, so riders ease into a
        // lean instead of popping when the coach changes notch.
        internal static float Sway(float filtered, float input, float tick = 1/120f) =>
            filtered + (input - filtered) * (1 - Exp(-tick / SwayLag));

        internal readonly struct Seat
        {
            internal readonly uint Seed;
            internal readonly float DoorYaw;   // seat-frame yaw towards the nearest door
            internal Seat(uint seed, float doorYaw)
            {
                Seed = seed;
                DoorYaw = Math.Clamp(doorYaw, -MaxGazeYaw, MaxGazeYaw);
            }
        }

        // Coach state, all from the tram's own fixed 120 Hz tick so that every
        // render rate sees the same numbers. Longitudinal and lateral
        // acceleration are in the coach frame, m/s², already passed through
        // Sway on that tick.
        internal readonly struct Coach
        {
            internal readonly float Clock, Speed, Forward, Lateral, Doors;
            internal Coach(float clock, float speed, float forward, float lateral, float doors)
            {
                Clock = clock;
                Speed = speed;
                Forward = forward;
                Lateral = lateral;
                Doors = doors;
            }
        }

        internal readonly struct Pose
        {
            internal readonly float GazeYaw, GazePitch, LeanRoll, LeanPitch, Breath, HandLift;
            internal Pose(float gazeYaw, float gazePitch, float leanRoll, float leanPitch, float breath, float handLift)
            {
                GazeYaw = gazeYaw;
                GazePitch = gazePitch;
                LeanRoll = leanRoll;
                LeanPitch = leanPitch;
                Breath = breath;
                HandLift = handLift;
            }
        }

        static uint Hash(uint a, uint b)
        {
            uint h = a * 0x9E3779B1u ^ (b + 0x7F4A7C15u + (a << 6) + (a >> 2));
            h ^= h >> 16; h *= 0x85EBCA6Bu; h ^= h >> 13; h *= 0xC2B2AE35u; h ^= h >> 16;
            return h;
        }

        static float Unit(uint a, uint b) => (Hash(a, b) & 0xFFFFFF) / 16777215f;

        static float Smooth(float t)
        {
            t = Math.Clamp(t, 0, 1);
            return t*t*(3 - 2*t);
        }

        // Each rider holds a glance for 3.5–6.5 s, then turns over GazeBlend.
        // Segments are indexed from clock zero so the choice is a pure
        // function of the clock.
        static void Glance(uint seed, float clock, out float yaw, out float pitch)
        {
            const float Period = 5f;
            const float Jitter = 1.5f;
            float Start(int i) => i*Period + (Unit(seed, (uint)i*2+1) - .5f)*Jitter;
            int k = (int)Floor(clock / Period);
            if (clock < Start(k)) k--;
            else if (clock >= Start(k+1)) k++;
            float start = Start(k);
            float Yaw(int i) => (Unit(seed, (uint)i*2) - .5f) * 2 * MaxGazeYaw * .8f;
            float Pitch(int i) => -Unit(seed ^ 0xA5A5u, (uint)i) * MaxGazePitch;
            float t = Smooth((clock - start) / GazeBlend);
            yaw = Yaw(k-1) + (Yaw(k) - Yaw(k-1))*t;
            pitch = Pitch(k-1) + (Pitch(k) - Pitch(k-1))*t;
        }

        internal static Pose Evaluate(in Seat seat, in Coach coach)
        {
            float clock = Max(0, coach.Clock);
            Glance(seat.Seed, clock, out float yaw, out float pitch);
            float doors = Math.Clamp(coach.Doors, 0, 1);
            yaw += (seat.DoorYaw - yaw) * DoorPull * doors;

            // Riders sway against the coach's acceleration: forward on
            // braking, outward in a curve. Clamped to the limits.
            float leanPitch = Math.Clamp(-coach.Forward * LeanPerAccel, -MaxLeanPitch, MaxLeanPitch);
            float leanRoll = Math.Clamp(coach.Lateral * LeanPerAccel, -MaxLeanRoll, MaxLeanRoll);

            // 13–17 breaths a minute, deeper while the coach is at rest.
            float rate = .217f + .066f*Unit(seat.Seed, 0xB0u);
            float rest = Speed01(coach.Speed);
            float breath = MaxBreath * (.7f + .3f*(1 - rest)) * Sin(2*PI*(rate*clock + Unit(seat.Seed, 0xB1u)));

            // A hand lifts slightly off the knee for balance when the coach
            // pulls away or brakes hard.
            float hand = MaxHandLift * Math.Clamp((Abs(coach.Forward) - .4f) / .8f, 0, 1);

            return new Pose(Math.Clamp(yaw, -MaxGazeYaw, MaxGazeYaw), Math.Clamp(pitch, -MaxGazePitch, MaxGazePitch),
                            leanRoll, leanPitch, breath, hand);
        }

        static float Speed01(float speed) => Math.Clamp(Abs(speed) / 3f, 0, 1);
    }
}
