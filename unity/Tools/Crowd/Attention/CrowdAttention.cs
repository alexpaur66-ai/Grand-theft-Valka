using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// Brief, wordless reactions to the player: a glance at someone walking
    /// up, a look at a nearby idling car and a short startle at a close horn.
    /// Pure C# with no engine time. Observe once per simulation step, then
    /// Apply to each solved pose. Only the head, eyelid and jaw joints turn,
    /// and a startle lifts the two upper-arm roots by a few millimetres.
    /// Hips, legs, feet, hands, the tote joint and the umbrella grip are never
    /// written, so gait, seated poses, the locker and umbrellas stay exact.
    /// </summary>
    internal sealed class CrowdAttention
    {
        internal enum Kind : byte { Walking, Waiting, Seated, Talking, Locker }

        /// <summary>Per-resident snapshot taken after StreetLife.Step.</summary>
        internal struct Subject
        {
            internal Vector3 Eye;      // metres, world
            internal float Facing;     // radians, +Z forward at zero
            internal bool Visible;
            internal Kind Kind;
        }

        /// <summary>What the player is doing this step.</summary>
        internal struct Stimulus
        {
            internal bool OnFoot, InCar, Horn;   // Horn is the held state; edges are found here
            internal Vector3 Player;             // walker eye, or the car body centre at 1 m
            internal float CarSpeed;             // signed m/s, ignored on foot
        }

        // Tuning. Distances in metres, times in seconds, angles in radians.
        internal const float WalkerRange = 6.5f, CloseRange = 2.6f, CarRange = 9f, HornRange = 14f;
        internal const float StartCone = 1.40f;   // 80° either side of the body front
        internal const float KeepCone = 1.83f;    // give up beyond 105°: never turn the back of the head
        internal const float MaxYaw = 1.10f;      // total head yaw from the body, 63°
        internal const float MaxYawWalking = .80f;
        internal const float MaxPitch = .22f;
        internal const float Shrug = .018f;       // m, upper-arm roots at full startle
        internal const float SightHz = 10;        // line-of-sight polls per resident per second
        internal const int RayBudget = 48;        // most rays in one step, worst case
        const float IdleKph = .3f / 3.6f;         // "idling" means the car is at rest

        enum Phase : byte { Idle, In, Hold, Out, Cooldown }

        struct State
        {
            internal Phase Phase;
            internal float Timer, Hold, Weight, Yaw, Pitch, Startle, Habit, Sight, Since;
            internal bool Seen, Rolled, Wants, Clear;
            internal uint Seed;
        }

        readonly State[] states;
        readonly SightLine walls;
        readonly uint seed;
        Vector3 last;
        bool hadPlayer, wasHorn;

        internal int Rays { get; private set; }       // line-of-sight tests in the last step
        internal int Glancing { get; private set; }   // residents with weight above zero
        internal float Weight(int i) => states[i].Weight;
        internal float Startle(int i) => states[i].Startle;
        internal bool Active(int i) => states[i].Phase is Phase.In or Phase.Hold or Phase.Out;

        internal CrowdAttention(int residents, SightLine walls, uint seed = 0x5EED_0275)
        {
            states = new State[residents];
            this.walls = walls;
            this.seed = seed;
            Reset();
        }

        /// <summary>Forget all reactions, for a new game, a teleport or a recovery.</summary>
        internal void Reset()
        {
            for (int i=0; i<states.Length; i++)
                states[i] = new State { Seed = Hash(seed ^ (uint)(i*0x9E3779B9u)) | 1,
                                        Sight = (i % 10) / (10*SightHz), Since = 10 };
            hadPlayer = wasHorn = false;
            Rays = Glancing = 0;
        }

        /// <summary>Advance every reaction. dt = 0 (paused) changes nothing.</summary>
        internal void Observe(ReadOnlySpan<Subject> people, in Stimulus s, float dt)
        {
            if (people.Length != states.Length) throw new ArgumentException("Resident count changed.");
            if (!(dt > 0)) return;
            dt = Min(dt, .25f);
            bool present = s.OnFoot || s.InCar;
            // A jump of more than 4 m in one step is a teleport, a recovery
            // or getting on the tram: drop everything rather than whip round.
            if (present && hadPlayer && Vector3.DistanceSquared(s.Player, last) > 16) Reset();
            Vector3 velocity = present && hadPlayer ? (s.Player - last) / dt : default;
            last = s.Player;
            hadPlayer = present;
            bool hornEdge = s.InCar && s.Horn && !wasHorn;
            wasHorn = s.InCar && s.Horn;
            bool idling = s.InCar && Abs(s.CarSpeed) < IdleKph;

            int rays = 0, glancing = 0;
            for (int i=0; i<states.Length; i++)
            {
                ref State st = ref states[i];
                ref readonly Subject p = ref people[i];
                if (!p.Visible)
                {
                    // Out of view: settle instantly, keep the cooldown running.
                    st.Weight = st.Startle = 0;
                    if (st.Phase != Phase.Cooldown) { st.Phase = Phase.Idle; st.Rolled = false; }
                }

                st.Habit = Max(0, st.Habit - dt/10f);
                st.Since += dt;
                Vector3 d = s.Player - p.Eye;
                float flat = Sqrt(d.X*d.X + d.Z*d.Z);
                float bearing = Bearing(p.Facing, d.X, d.Z);

                // Startle: sound needs no sight line and works for every pose.
                if (p.Visible && hornEdge && flat < HornRange && st.Since > .6f)
                {
                    float near = 1 - Smooth((flat - 4) / (HornRange - 4));
                    float amount = near * (1 - .55f*st.Habit);
                    if (amount > st.Startle) st.Startle = amount;
                    st.Habit = Min(1, st.Habit + .7f);
                    st.Since = 0;
                    // Orient towards a horn in view, briefly, even while talking.
                    if (Abs(bearing) < KeepCone && amount > .25f && st.Phase != Phase.Hold)
                    {
                        st.Phase = Phase.In;
                        st.Hold = .35f + .25f*Unit(ref st.Seed);
                        st.Timer = 0;
                        st.Clear = true;
                        st.Sight = 0;
                    }
                }
                st.Startle *= Exp(-dt / .22f);
                if (st.Startle < .002f) st.Startle = 0;

                // Glance triggers. Talking and the locker only react to the horn.
                bool can = p.Visible && present && p.Kind != Kind.Talking && p.Kind != Kind.Locker;
                bool walker = false, car = false;
                if (can && s.OnFoot && flat < WalkerRange)
                {
                    float closing = flat > .01f ? -(velocity.X*d.X + velocity.Z*d.Z)/flat : 0;
                    walker = closing > .35f || flat < CloseRange;
                }
                if (can && idling && flat < CarRange) car = true;
                st.Wants = (walker || car) && Abs(bearing) < StartCone;
                bool keep = present && p.Visible && Abs(bearing) < KeepCone &&
                            flat < (s.OnFoot ? WalkerRange+1.5f : CarRange+2) &&
                            (p.Kind != Kind.Talking || st.Startle > .05f);

                // Sight line, polled at SightHz and only when it matters.
                st.Sight -= dt;
                bool needSight = (st.Phase == Phase.Idle && st.Wants) || st.Phase is Phase.In or Phase.Hold;
                if (needSight && st.Sight <= 0 && rays < RayBudget)
                {
                    st.Sight += 1/SightHz;
                    if (st.Sight < 0) st.Sight = 0;
                    st.Clear = walls == null || walls.Fraction(p.Eye.X, p.Eye.Z, s.Player.X, s.Player.Z) >= .999f;
                    rays++;
                }
                else if (!needSight) st.Clear = false;

                switch (st.Phase)
                {
                    case Phase.Idle:
                        if (!st.Wants) { st.Rolled = false; break; }
                        if (!st.Rolled)
                        {
                            // One deterministic roll per approach: not everyone looks.
                            st.Rolled = true;
                            float chance = p.Kind == Kind.Walking ? .55f : .8f;
                            st.Seen = Unit(ref st.Seed) < chance;
                        }
                        if (st.Seen && st.Clear)
                        {
                            st.Phase = Phase.In;
                            st.Timer = 0;
                            st.Hold = (p.Kind == Kind.Walking ? .6f : .9f) + (p.Kind == Kind.Walking ? .6f : .9f)*Unit(ref st.Seed);
                        }
                        break;
                    case Phase.In:
                    case Phase.Hold:
                        st.Timer += dt;
                        if (st.Phase == Phase.In && st.Timer > .3f) { st.Phase = Phase.Hold; st.Timer = 0; }
                        if (!keep || !st.Clear || (st.Phase == Phase.Hold && st.Timer > st.Hold))
                        { st.Phase = Phase.Out; st.Timer = 0; }
                        break;
                    case Phase.Out:
                        st.Timer += dt;
                        if (st.Weight < .01f)
                        {
                            st.Phase = Phase.Cooldown;
                            st.Timer = 6 + 6*Unit(ref st.Seed);
                        }
                        break;
                    case Phase.Cooldown:
                        st.Timer -= dt;
                        if (st.Timer <= 0) { st.Phase = Phase.Idle; st.Rolled = false; }
                        break;
                }

                // Critically damped approach: quick in, slower return.
                float target = st.Phase is Phase.In or Phase.Hold ? 1 : 0;
                float tau = target > st.Weight ? (st.Startle > .2f ? .07f : .16f) : .28f;
                st.Weight += (target - st.Weight) * (1 - Exp(-dt / tau));
                if (st.Weight < .001f && target == 0) st.Weight = 0;
                if (p.Visible && st.Phase != Phase.Idle && st.Phase != Phase.Cooldown)
                {
                    float limit = p.Kind == Kind.Walking ? MaxYawWalking : MaxYaw;
                    st.Yaw = Math.Clamp(bearing, -limit, limit);
                    st.Pitch = Math.Clamp(-Atan2(d.Y, Max(flat, .5f)), -MaxPitch, MaxPitch);
                }
                if (st.Weight > 0 || st.Startle > 0) glancing++;
            }
            Rays = rays;
            Glancing = glancing;
        }

        /// <summary>Turn the solved head towards the stimulus. Call after
        /// Stride.Solve and PavementGait.Apply, before presenting the rig.</summary>
        internal void Apply(Stride pose, int i)
        {
            ref readonly State st = ref states[i];
            if (st.Weight <= 0 && st.Startle <= 0) return;
            var joints = pose.Joints;
            Stride.Joint head = joints[1];
            Vector3 forward = Vector3.Transform(Vector3.UnitZ, head.Rotation);
            float current = Atan2(forward.X, forward.Z);
            // Blend the idle look towards the target, never past the limits.
            float limit = Max(MaxYaw, Abs(current));
            float yaw = Math.Clamp(current + (st.Yaw - current)*st.Weight, -limit, limit) - current;
            float pitch = st.Pitch*st.Weight - .09f*st.Startle;
            var turn = Quaternion.CreateFromAxisAngle(Vector3.UnitY, yaw);
            var nod = Quaternion.CreateFromAxisAngle(Vector3.UnitX, pitch);
            Quaternion inverse = Quaternion.Inverse(head.Rotation);
            Quaternion rotation = turn * head.Rotation * nod;
            for (int j=2; j<=3; j++)
            {
                Vector3 offset = Vector3.Transform(joints[j].Point - head.Point, inverse);
                Quaternion local = inverse * joints[j].Rotation;
                joints[j] = new Stride.Joint(head.Point + Vector3.Transform(offset, rotation), rotation * local);
            }
            joints[1] = new Stride.Joint(head.Point, rotation);
            if (st.Startle > 0)
            {
                var lift = new Vector3(0, Shrug*st.Startle, 0);
                joints[6] = new Stride.Joint(joints[6].Point + lift, joints[6].Rotation);
                joints[12] = new Stride.Joint(joints[12].Point + lift, joints[12].Rotation);
            }
        }

        /// <summary>Snapshot helper for the game and the replay.</summary>
        internal static void Capture(StreetLife street, Subject[] into)
        {
            var residents = street.Residents;
            for (int i=0; i<residents.Length; i++)
            {
                var r = residents[i];
                Vector2 p = r.Position;
                float eye = r.Seated ? r.SeatHeight + .78f : 1.58f*r.Size;
                into[i] = new Subject
                {
                    Eye = new Vector3(p.X, street.Ground.Sample(p.X, p.Y).Height + eye, p.Y),
                    Facing = r.Facing,
                    Visible = r.Visible,
                    Kind = r.Seated ? Kind.Seated : r.AtLocker || r.Role == 5 ? Kind.Locker :
                           r.Conversation != 0 ? Kind.Talking : r.Walk > .5f ? Kind.Walking : Kind.Waiting,
                };
            }
        }

        internal static float Bearing(float facing, float dx, float dz)
        {
            float c = Cos(facing), s = Sin(facing);
            return Atan2(dx*c - dz*s, dx*s + dz*c);
        }

        static float Smooth(float x) { x = Math.Clamp(x, 0, 1); return x*x*(3-2*x); }

        static uint Hash(uint x)
        {
            x ^= x >> 16; x *= 0x7FEB352Du; x ^= x >> 15; x *= 0x846CA68Bu; x ^= x >> 16;
            return x;
        }

        static float Unit(ref uint state)
        {
            state ^= state << 13; state ^= state >> 17; state ^= state << 5;
            return (state >> 8) * (1f / 16777216f);
        }
    }
}
