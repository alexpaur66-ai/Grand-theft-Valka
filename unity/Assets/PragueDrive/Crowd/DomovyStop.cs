// A small waiting group by bus stop Na Knížecí W (tasks 293–295). Plain C#, no Unity types.
// People stand, shift their weight and look up the street. Now and then one
// gives up waiting and walks to the E2 metro mouth, and later someone comes
// back up. No bus is involved: nobody boards anything and nothing drives off.
// Places and paths come from Crowd/DomovyStop.csv. Timings are design choices.
using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    internal sealed class DomovyStop
    {
        internal enum Phase : byte { Waiting, Leaving, Below, Arriving }

        // Fixed substep: the same seed gives the same motion at any frame rate.
        internal const float Tick = 1f/60;
        const float BodyHalf = .23f, Ahead = .75f, PlayerAhead = .95f, HideClearance = 6f;
        const float MaxHeadYaw = 55f*PI/180, HeadRate = 2.4f, WeightRate = 1.6f, TurnRate = 3.0f;

        internal readonly struct Spot
        {
            internal readonly Vector2 At;
            internal readonly float Heading;   // degrees, clockwise from +Z
            internal Spot(Vector2 at, float heading) { At = at; Heading = heading; }
        }

        internal sealed class Person
        {
            internal Phase State;
            internal Vector2 Position;
            internal float Facing, Weight, HeadYaw, Beat, Walk;
            internal bool Visible => State != Phase.Below;
            internal DriveObstacle Contact => Visible ? new DriveObstacle(Position.X, Position.Y, BodyHalf, BodyHalf, 0) : default;
            // The visible body can pause or step aside independently of this
            // route. Standalone timetable runs use the route as the body.
            internal bool HoldForResident, AtExit = true;
            internal float Pace;
            internal float Timer, Along, WeightTarget, WeightTimer, LookTimer, LookLeft, HoldAtMouth;
            internal uint Rng;
            internal readonly Spot Home;
            internal readonly Vector2[] Path;   // home → … → hide point inside the stairwell
            internal readonly float[] Lengths;
            internal readonly float Total;

            internal readonly int[] Gates;      // waypoint index pairs: enter only when clear

            internal Person(Spot home, Vector2[] path, int[] gates)
            {
                Home = home;
                Path = path;
                Gates = gates;
                Lengths = new float[path.Length];
                for (int i = 1; i < path.Length; i++)
                    Lengths[i] = Lengths[i-1] + Vector2.Distance(path[i-1], path[i]);
                Total = Lengths[path.Length-1];
            }

            internal Vector2 At(float s, out Vector2 dir)
            {
                s = Math.Clamp(s, 0, Total);
                int i = 1;
                while (i < Path.Length-1 && Lengths[i] < s) i++;
                float seg = Lengths[i]-Lengths[i-1];
                dir = seg > 0 ? (Path[i]-Path[i-1])/seg : Vector2.UnitY;
                return Path[i-1] + dir*(seg > 0 ? s-Lengths[i-1] : 0);
            }
        }

        internal readonly Person[] People;
        readonly Vector2 upStreet, mouth;
        readonly uint seed;
        float pending;
        Vector2[] velocities;
        internal float Clock { get; private set; }

        internal DomovyStop(Spot[] homes, Vector2[][] paths, int[][] gates, Vector2 upStreet, Vector2 mouth, uint seed)
        {
            if (homes.Length != paths.Length || homes.Length != gates.Length || homes.Length < 2)
                throw new ArgumentException("Need one path and gate list per person and two or more people.");
            People = new Person[homes.Length];
            for (int i = 0; i < homes.Length; i++)
            {
                if (paths[i].Length < 4 || paths[i][0] != homes[i].At)
                    throw new ArgumentException("The waiting path must start at its waiting spot.");
                if (gates[i].Length % 5 != 0) throw new ArgumentException("Gates come in fives.");
                foreach (int g in gates[i])
                    if (g < -1 || g >= paths[i].Length) throw new ArgumentException("Gate outside the path.");
                People[i] = new Person(homes[i], paths[i], gates[i]);
            }
            this.upStreet = upStreet;
            this.mouth = mouth;
            this.seed = seed;
            Reset();
        }

        static float Next(ref uint s)
        {
            s ^= s << 13; s ^= s >> 17; s ^= s << 5;
            return (s >> 8) * (1f/16777216);
        }

        internal void Reset()
        {
            Clock = pending = 0;
            for (int i = 0; i < People.Length; i++)
            {
                var p = People[i];
                p.Rng = seed*2654435761u + (uint)i*40503u + 1;
                if (p.Rng == 0) p.Rng = 1;
                p.State = Phase.Waiting;
                p.Position = p.Home.At;
                p.Facing = p.Home.Heading;
                p.Weight = 0;
                p.HeadYaw = 0;
                p.HoldForResident = false;
                p.AtExit = true;
                p.Walk = 0;
                p.Beat = Next(ref p.Rng);
                p.Pace = 1.18f + .16f*Next(ref p.Rng);
                // Stagger the first departures so the group never empties at once.
                p.Timer = 40 + 55*i + 30*Next(ref p.Rng);
                p.WeightTarget = Next(ref p.Rng) < .5f ? -1 : 1;
                p.WeightTimer = 2 + 5*Next(ref p.Rng);
                p.LookTimer = 4 + 10*Next(ref p.Rng);
                p.LookLeft = 0;
                p.Along = p.HoldAtMouth = 0;
            }
        }

        /// <summary>Advance by dt seconds. player is the on-foot box (default when driving).
        /// others and velocities hold the positions and m/s velocities of nearby visible
        /// residents (the caller's buffers, read only during the call).</summary>
        internal void Step(float dt, DriveObstacle player, Vector2[] others, Vector2[] velocities, int otherCount,
                           bool allowTransfer = true)
        {
            if (!(dt > 0)) return;              // paused or invalid: nothing moves
            this.velocities = velocities;
            pending += Math.Min(dt, .25f);
            while (pending >= Tick)
            {
                pending -= Tick;
                Clock += Tick;
                for (int i = 0; i < People.Length; i++) Advance(People[i], player, others, otherCount, allowTransfer);
            }
            this.velocities = null;
        }

        int Away()
        {
            int n = 0;
            foreach (var p in People) if (p.State != Phase.Waiting) n++;
            return n;
        }

        void Advance(Person p, DriveObstacle player, Vector2[] others, int otherCount, bool allowTransfer)
        {
            bool onFoot = player.HalfWidth > 0;
            bool canTransfer = allowTransfer &&
                (!onFoot || Vector2.DistanceSquared(new Vector2(player.X, player.Z), mouth) >= HideClearance*HideClearance);
            Vector2 me = p.Position;
            switch (p.State)
            {
                case Phase.Waiting:
                    Idle(p);
                    p.Timer -= Tick;
                    if (p.Timer <= 0)
                    {
                        // One person at a time leaves; the others keep waiting.
                        if (Away() > 0) { p.Timer = 8 + 10*Next(ref p.Rng); break; }
                        p.State = Phase.Leaving;
                        p.Along = p.HoldAtMouth = 0;
                    }
                    break;
                case Phase.Leaving:
                case Phase.Arriving:
                {
                    p.Weight = Approach(p.Weight, 0, WeightRate*Tick);
                    p.HeadYaw = Approach(p.HeadYaw, 0, HeadRate*Tick);
                    if (p.HoldForResident)
                    {
                        p.Walk = Approach(p.Walk, 0, 4*Tick);
                        break;
                    }
                    float sign = p.State == Phase.Leaving ? 1 : -1;
                    p.At(p.Along, out Vector2 dir);
                    Vector2 heading = dir*sign;
                    bool blocked = onFoot && Blocks(new Vector2(player.X, player.Z), me, heading, PlayerAhead + player.HalfWidth);
                    for (int k = 0; !blocked && k < otherCount; k++)
                        blocked = Blocks(others[k], me, heading, Ahead);
                    foreach (var q in People)
                        if (!blocked && q != p && q.Visible) blocked = Blocks(q.Position, me, heading, Ahead);
                    float target = Atan2(heading.X, heading.Y)*180/PI;
                    p.Facing = TurnTowards(p.Facing, target, TurnRate*180/PI*Tick);
                    float walk = Approach(p.Walk, 1, 3*Tick);
                    float next = p.Along + sign*p.Pace*walk*Tick;
                    // The playable stairhead is flat. Wait outside its mouth
                    // while it is in view, then turn back if it stays in view.
                    if (sign > 0 && !canTransfer && next >= p.Lengths[^3])
                    {
                        if (!blocked && p.Along < p.Lengths[^3])
                        {
                            p.Along = p.Lengths[^3];
                            p.Position = p.At(p.Along, out _);
                        }
                        p.Walk = Approach(p.Walk, 0, 4*Tick);
                        if ((p.HoldAtMouth += Tick) >= 7f) p.State = Phase.Arriving;
                        break;
                    }
                    if (!blocked) blocked = !GateOpen(p, p.Along, next, others, otherCount);
                    if (blocked) { p.Walk = Approach(p.Walk, 0, 4*Tick); break; }
                    p.Walk = walk;
                    p.Along = next;
                    p.Beat = (p.Beat + p.Walk*p.Pace*Tick/1.42f) % 1;
                    p.Position = p.At(p.Along, out _);
                    if (p.State == Phase.Leaving && p.Along >= p.Total)
                    {
                        p.Along = p.Total;
                        p.Walk = 0;
                        if (!p.AtExit) break;
                        p.State = Phase.Below;
                        p.Timer = 25 + 45*Next(ref p.Rng);
                    }
                    else if (p.State == Phase.Arriving && p.Along <= 0)
                    {
                        p.Along = 0;
                        p.Position = p.Home.At;
                        p.Walk = 0;
                        p.State = Phase.Waiting;
                        p.Timer = 75 + 85*Next(ref p.Rng);
                    }
                    break;
                }
                case Phase.Below:
                    p.Timer -= Tick;
                    if (p.Timer <= 0 && canTransfer)
                    {
                        p.State = Phase.Arriving;
                        p.Along = p.Total;
                        p.Position = p.At(p.Along, out _);
                    }
                    break;
            }
            if (p.State == Phase.Waiting)
                p.Facing = TurnTowards(p.Facing, p.Home.Heading, TurnRate*180/PI*Tick);
        }

        // Gates come in fives: direction (1 out, -1 back), waypoint to wait at, first and
        // last waypoint of the stretch shared with another resident's line, and mode.
        // Mode 0 waits until everyone within 2 m of the stretch is moving away from it,
        // or standing more than 0.9 m from it and 1.6 m from the end stepped on at. Mode 1 also
        // lets the person follow someone walking the same way 1.2–2.0 m beyond the waiting
        // point: close enough to leave the stretch before that walker turns round at its end.
        // In mode 1 someone moving away counts only from 1.5 m off the stretch, since a
        // walker just past its far end will turn and come back along it; for the same reason
        // someone standing within 1.5 m of the stretch holds the gate.
        bool GateOpen(Person p, float from, float to, Vector2[] others, int count)
        {
            var g = p.Gates;
            bool leaving = to > from;
            for (int i = 0; i+4 < g.Length; i += 5)
            {
                if (g[i] != (leaving ? 1 : -1)) continue;
                float at = p.Lengths[g[i+1]];
                if (leaving ? !(from < at && to >= at) : !(from > at && to <= at)) continue;
                int a = g[i+2], b = g[i+3];
                Vector2 start = p.Path[g[i+1]];
                Vector2 dir = Vector2.Normalize(leaving ? p.Path[b] - p.Path[a] : p.Path[a] - p.Path[b]);
                for (int k = 0; k < count; k++)
                {
                    Vector2 q = others[k], v = velocities != null ? velocities[k] : Vector2.Zero;
                    float d = StretchDistance(p, a, b, q);
                    if (d > 2f) continue;
                    if (v.LengthSquared() < .01f)
                    {
                        if (d < (g[i+4] == 1 ? 1.5f : .9f) || Vector2.Distance(q, p.Path[leaving ? a : b]) < 1.6f) return false;
                        continue;
                    }
                    if (StretchDistance(p, a, b, q + v*.25f) > d + .01f && (g[i+4] == 0 || d > 1.5f)) continue;
                    if (g[i+4] == 1 && Vector2.Dot(v, dir) > .3f && Vector2.Dot(q - start, dir) is >= 1.2f and <= 2f) continue;
                    return false;
                }
            }
            return true;
        }

        static float StretchDistance(Person p, int a, int b, Vector2 q)
        {
            float best = float.MaxValue;
            for (int i = a; i < b; i++)
            {
                Vector2 u = p.Path[i], w = p.Path[i+1], e = w-u;
                float t = Math.Clamp(Vector2.Dot(q-u, e)/Max(1e-6f, e.LengthSquared()), 0, 1);
                best = Min(best, Vector2.Distance(q, u + e*t));
            }
            return best;
        }

        // Another body in front, within reach and roughly in the walking direction.
        static bool Blocks(Vector2 other, Vector2 me, Vector2 heading, float reach)
        {
            Vector2 d = other - me;
            float along = Vector2.Dot(d, heading);
            if (along <= 0) return false;
            float across = Abs(heading.X*d.Y - heading.Y*d.X);
            return along < reach + BodyHalf && across < 2*BodyHalf + .25f;
        }

        void Idle(Person p)
        {
            // Weight shifts from one foot to the other every few seconds.
            p.WeightTimer -= Tick;
            if (p.WeightTimer <= 0)
            {
                p.WeightTarget = -p.WeightTarget;
                p.WeightTimer = 4 + 5*Next(ref p.Rng);
            }
            p.Weight = Approach(p.Weight, p.WeightTarget, WeightRate*Tick);
            // A look up the street, then back.
            float want = 0;
            if (p.LookLeft > 0)
            {
                p.LookLeft -= Tick;
                Vector2 d = upStreet - p.Position;
                float yaw = Atan2(d.X, d.Y) - p.Facing*PI/180;
                yaw = Atan2(Sin(yaw), Cos(yaw));
                want = Math.Clamp(yaw, -MaxHeadYaw, MaxHeadYaw);
            }
            else if ((p.LookTimer -= Tick) <= 0)
            {
                p.LookLeft = 1.8f + 1.4f*Next(ref p.Rng);
                p.LookTimer = 9 + 13*Next(ref p.Rng);
            }
            p.HeadYaw = Approach(p.HeadYaw, want, HeadRate*Tick);
        }

        static float Approach(float from, float to, float step)
            => from < to ? Min(to, from + step) : Max(to, from - step);

        static float TurnTowards(float from, float to, float stepDegrees)
        {
            float d = to - from;
            d = (d % 360 + 540) % 360 - 180;
            return from + Math.Clamp(d, -stepDegrees, stepDegrees);
        }
    }
}
