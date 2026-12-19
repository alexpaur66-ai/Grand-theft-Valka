using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// Brief, wordless reactions to the player: a glance at someone walking
    /// up, a look at a nearby idling car and a short startle at a close horn.
    /// Pure C# with no engine time. Observe once per simulation step, then
    /// Apply to each solved pose. The head, eyelid and jaw turn together
    /// around the animated neck pivot.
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
            internal bool OnFoot, InCar, Horn;   // Horn is a driver's press, once per tap
            internal Vector3 Player;             // player's eye on foot, car windscreen otherwise
            internal float CarSpeed;             // signed m/s, ignored on foot
        }

        // Tuning. Distances in metres, times in seconds, angles in radians.
        internal const float WalkerRange = 6.5f, CloseRange = 2.6f, CarRange = 9f, HornRange = 14f;
        internal const float StartCone = 1.40f;   // 80° either side of the body front
        internal const float KeepCone = 1.83f;    // give up beyond 105°: never turn the back of the head
        internal const float MaxYaw = 1.10f;      // total head yaw from the body, 63°
        internal const float MaxYawWalking = .80f;
        internal const float MaxPitch = .22f;
        internal const float SightHz = 10;        // line-of-sight polls per resident per second
        internal const int RayBudget = 48;        // most rays in one step, worst case
        const float IdleSpeed = .3f / 3.6f;       // .3 km/h, in metres per second

        enum Phase : byte { Idle, In, Hold, Out, Cooldown }

        struct State
        {
            internal Phase Phase;
            internal float Timer, Hold, Weight, Yaw, Pitch, Pulse, Startle, Habit, Sight, Since;
            internal bool Seen, Rolled, HornLook, Clear;
            internal uint Seed;
        }

        readonly State[] states;
        readonly SightLine walls;
        readonly uint seed;
        Vector3 last;
        bool hadPlayer, wasWalking;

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
            hadPlayer = wasWalking = false;
            Rays = Glancing = 0;
        }

        /// <summary>Advance every reaction. dt = 0 (paused) changes nothing.</summary>
        internal void Observe(ReadOnlySpan<Subject> people, in Stimulus s, float dt)
        {
            if (people.Length != states.Length) throw new ArgumentException("Resident count changed.");
            if (!(dt > 0) || !float.IsFinite(dt)) return;
            dt = Min(dt, .25f);
            bool present = s.OnFoot || s.InCar;
            // A jump of more than 4 m in one step is a teleport, a recovery
            // or getting on the tram: drop everything rather than whip round.
            if (present && hadPlayer && Vector3.DistanceSquared(s.Player, last) > 16) Reset();
            Vector3 velocity = s.OnFoot && hadPlayer && wasWalking ? (s.Player - last) / dt : default;
            last = s.Player;
            hadPlayer = present;
            wasWalking = s.OnFoot;
            bool idling = s.InCar && Abs(s.CarSpeed) < IdleSpeed;
            float calm = 1 - Exp(-dt / .16f);
            float release = 1 - Exp(-dt / .28f);
            float flinch = 1 - Exp(-dt / .037f);
            float pulseFade = Exp(-dt / .22f);

            int rays = 0, glancing = 0;
            for (int i=0; i<states.Length; i++)
            {
                ref State st = ref states[i];
                ref readonly Subject p = ref people[i];
                st.Habit = Max(0, st.Habit - dt/10f);
                st.Since = Min(10, st.Since + dt);
                if (!p.Visible)
                {
                    // Out of view: settle instantly, keep the cooldown running.
                    st.Weight = st.Pulse = st.Startle = 0;
                    if (st.Phase != Phase.Cooldown) { st.Phase = Phase.Idle; st.Rolled = false; }
                    else if ((st.Timer -= dt) <= 0) st.Phase = Phase.Idle;
                    st.Clear = false;
                    continue;
                }

                Vector3 d = s.Player - p.Eye;
                float flat = Sqrt(d.X*d.X + d.Z*d.Z);
                float bearing = present && flat <= HornRange ? Bearing(p.Facing, d.X, d.Z) : PI;
                bool can = present && p.Kind != Kind.Talking && p.Kind != Kind.Locker;
                bool walker = false;
                if (can && s.OnFoot && flat < WalkerRange)
                {
                    float closing = flat > .01f ? -(velocity.X*d.X + velocity.Z*d.Z)/flat : 0;
                    walker = closing > .35f || flat < CloseRange;
                }
                bool wants = (walker || can && idling && flat < CarRange) && Abs(bearing) < StartCone;
                bool keep = Abs(bearing) < KeepCone &&
                            (st.HornLook ? s.InCar && flat < HornRange :
                             can && (s.OnFoot ? flat < WalkerRange+1.5f : idling && flat < CarRange+2));
                bool horn = s.InCar && s.Horn && flat < HornRange && st.Since > .6f;
                // An occluded horn gives no visible reaction. A resident facing
                // away may flinch at a clear horn and keep looking ahead.
                st.Sight -= dt;
                bool needSight = st.Phase == Phase.Idle && wants || keep && Turning(st);
                if (horn || needSight && st.Sight <= 0)
                {
                    st.Clear = rays < RayBudget &&
                        (walls == null || walls.ClearForAttention(p.Eye.X, p.Eye.Z, s.Player.X, s.Player.Z,
                                                                 p.Kind == Kind.Seated));
                    if (rays < RayBudget)
                    {
                        ++rays;
                        st.Sight += 1 / SightHz;
                        if (horn || st.Sight < 0) st.Sight = 1 / SightHz;
                    }
                }
                else if (!needSight) st.Clear = false;

                if (horn && st.Clear)
                {
                    float amount = (1 - Smooth((flat - 4) / (HornRange - 4))) * (1 - .55f*st.Habit);
                    st.Pulse = Max(amount, st.Pulse);
                    st.Habit = Min(1, st.Habit + .7f);
                    st.Since = 0;
                    if (Abs(bearing) < StartCone && amount > .25f && !Turning(st) && p.Kind != Kind.Locker)
                    {
                        st.Phase = Phase.In;
                        st.HornLook = keep = true;
                        st.Timer = 0;
                        st.Hold = .35f + .25f*Unit(ref st.Seed);
                    }
                }
                st.Startle += (st.Pulse - st.Startle) * flinch;
                st.Pulse *= pulseFade;
                if (st.Startle < .002f && st.Pulse < .002f) st.Startle = st.Pulse = 0;

                switch (st.Phase)
                {
                    case Phase.Idle:
                        if (!wants) { st.Rolled = false; break; }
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
                            st.HornLook = false;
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

                // Keep the last visible aim as the head returns. When the
                // player crosses close by, rate-limit the target as well as the weight.
                if (Turning(st))
                {
                    float limit = p.Kind == Kind.Walking ? MaxYawWalking : MaxYaw;
                    float yaw = Math.Clamp(bearing, -limit, limit);
                    float pitch = Math.Clamp(-Atan2(d.Y, Max(flat, .5f)), -MaxPitch, MaxPitch);
                    st.Yaw += Math.Clamp(yaw - st.Yaw, -3.25f*dt, 3.25f*dt);
                    st.Pitch += Math.Clamp(pitch - st.Pitch, -1.45f*dt, 1.45f*dt);
                    st.Weight += (1 - st.Weight) * calm;
                }
                else
                {
                    st.Weight *= 1 - release;
                    if (st.Weight < .001f) st.Weight = 0;
                }
                if (st.Weight > 0 || st.Startle > 0) glancing++;
            }
            Rays = rays;
            Glancing = glancing;
        }

        static bool Turning(in State state) => state.Phase is Phase.In or Phase.Hold;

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
            float restPitch = -Atan2(forward.Y, Sqrt(forward.X*forward.X + forward.Z*forward.Z));
            float pitch = (st.Pitch-restPitch)*st.Weight - .09f*st.Startle;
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
        }

        /// <summary>Snapshot helper for the game and the replay.</summary>
        internal static void Capture(StreetLife street, Subject[] into)
        {
            var residents = street.Residents;
            for (int i=0; i<residents.Length; i++)
            {
                var r = residents[i];
                // A sleeper does not turn to look at anyone.
                if (!r.Visible || r.Sleeping) { into[i] = default; continue; }
                Vector2 p = r.Position;
                float eye = r.Seated ? r.SeatHeight + .86f*r.Size : 1.69f*r.Size;
                into[i] = new Subject
                {
                    Eye = new Vector3(p.X, street.Ground.Sample(p.X, p.Y).Height + eye, p.Y),
                    Facing = r.Facing,
                    Visible = true,
                    Kind = r.Seated ? Kind.Seated : r.Role == 5 ? Kind.Locker :
                           r.Role is 2 or 3 ? Kind.Talking : r.Walk > .5f ? Kind.Walking : Kind.Waiting,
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
