using System;
using System.Collections.Generic;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// Walkers who arrive from Křížová and the Pod Děvínem junction: up the Na
    /// Konvářce pavements, the 70-step stair, the footway chain and Pod Závěrkou.
    /// The routes are mapped ways (HillInflowRoutes.cs). Each walker makes one
    /// trip, appears and vanishes only where the player cannot see, rests for a
    /// few minutes and goes the other way. The residents are waiting-route
    /// actors, so they share the crowd's pavement contact, poses and give-way
    /// rules. DomovyWaiting steps them with the rest of its group.
    /// </summary>
    internal sealed class HillInflow
    {
        // Resident draw range is 120 m. Closer than this, an arrival or a
        // departure needs a wall in the line of sight.
        internal const float FreeRange = 120f, WallRange = 45f;
        const float Lag = .3f, BodyClear = .32f;

        sealed class Trail
        {
            internal readonly string Name;
            internal readonly float[] X, Z, Lat, At, Ease, Tx, Tz;
            // Extra offset to the left of a walker, per direction (0 forward, 1
            // returning), that keeps a walker clear of baked posts and bins.
            internal readonly float[][] Nudge = new float[2][];
            internal readonly float Length;

            internal Trail(HillInflowRoutes.Route route, DistrictGround ground)
            {
                Name = route.Name;
                int n = route.Track.Length / 3;
                if (n < 8) throw new ArgumentException("Short hill route.");
                X = new float[n];
                Z = new float[n];
                Lat = new float[n];
                At = new float[n];
                Ease = new float[n];
                Tx = new float[n];
                Tz = new float[n];
                for (int i = 0; i < n; i++)
                {
                    X[i] = route.Track[3*i];
                    Z[i] = route.Track[3*i+1];
                    Lat[i] = route.Track[3*i+2];
                    if (i > 0)
                        At[i] = At[i-1] + Sqrt((X[i]-X[i-1])*(X[i]-X[i-1]) + (Z[i]-Z[i-1])*(Z[i]-Z[i-1]));
                }
                Length = At[n-1];
                // Heading at each sample from its neighbours, so the sideways
                // offset turns smoothly through a bend instead of at each joint.
                for (int i = 0; i < n; i++)
                {
                    int a = Math.Max(0, i-1), b = Math.Min(n-1, i+1);
                    float dx = X[b]-X[a], dz = Z[b]-Z[a], d = Max(.001f, Sqrt(dx*dx + dz*dz));
                    Tx[i] = dx/d;
                    Tz[i] = dz/d;
                }
                // Slow down on steep ground. The 70 steps climb about a
                // quarter of their run, a pavement stays below one in ten.
                var grade = new float[n];
                for (int i = 1; i < n; i++)
                {
                    float rise = ground.Sample(X[i], Z[i]).Height - ground.Sample(X[i-1], Z[i-1]).Height;
                    grade[i] = Abs(rise) / Max(.25f, At[i]-At[i-1]);
                }
                grade[0] = grade[1];
                for (int i = 0; i < n; i++)
                {
                    float sum = 0;
                    int count = 0;
                    for (int j = Math.Max(0, i-3); j <= Math.Min(n-1, i+3); j++, count++) sum += grade[j];
                    Ease[i] = Max(.5f, 1f / (1f + 4f*Max(0, sum/count - .05f)));
                }
                for (int d = 0; d < 2; d++) Nudge[d] = Avoid(ground.Obstacles, d == 0 ? 1 : -1);
            }

            // Sidestep posts, bins, parked cars and wall ends on the way.
            float[] Avoid(DriveObstacle[] obstacles, int direction)
            {
                int n = X.Length;
                var near = new List<DriveObstacle>();
                foreach (var o in obstacles)
                {
                    float reach = 3 + o.HalfWidth + o.HalfLength;
                    for (int i = 0; i < n; i += 2)
                        if (Abs(o.X-X[i]) < reach && Abs(o.Z-Z[i]) < reach) { near.Add(o); break; }
                }
                // Cheapest sequence of sideways offsets that keeps the body
                // clear, changing by at most one step (30 cm) per metre.
                const int Steps = 5;
                var cost = new float[n, 2*Steps+1];
                var from = new int[n, 2*Steps+1];
                for (int i = 0; i < n; i++)
                    for (int k = 0; k <= 2*Steps; k++)
                    {
                        float off = (k-Steps) * Step;
                        float here = Abs(off) + (Clear(i, direction, off, near) ? 0 : 1000);
                        if (i == 0)
                        {
                            cost[i, k] = here + (k == Steps ? 0 : 1000);
                            continue;
                        }
                        float best = float.MaxValue;
                        for (int j = Math.Max(0, k-1); j <= Math.Min(2*Steps, k+1); j++)
                        {
                            // Test halfway between the samples too, with the mean offset.
                            float c = cost[i-1, j] + (j == k ? 0 : .05f) +
                                (Clear(i-.5f, direction, (j+k-2*Steps) * Step * .5f, near) ? 0 : 1000);
                            if (c < best) { best = c; from[i, k] = j; }
                        }
                        cost[i, k] = here + best;
                    }
                var nudge = new float[n];
                int at = Steps;
                for (int i = n-1; i >= 0; i--)
                {
                    nudge[i] = (at-Steps) * Step;
                    if (i > 0) at = from[i, at];
                }
                return nudge;
            }

            const float Step = .3f;
            // Is a body at (fractional) sample index i, extra metres left of the
            // walker's own side of the path, clear of every box?
            bool Clear(float index, int direction, float extra, List<DriveObstacle> near)
            {
                int i = (int)Floor(index), k = Math.Min(i+1, X.Length-1);
                float t = index - i;
                float x = X[i] + t*(X[k]-X[i]), z = Z[i] + t*(Z[k]-Z[i]);
                Heading(i, k, t, out float tx, out float tz);
                float lat = (Lat[i] + t*(Lat[k]-Lat[i])) * direction + extra;
                var body = new DriveObstacle(x - tz*lat, z + tx*lat, BodyClear, BodyClear, 0);
                foreach (var o in near)
                    if (DriveObstacle.Overlap(in body, in o, 0)) return false;
                return true;
            }

            void Heading(int i, int k, float t, out float tx, out float tz)
            {
                tx = Tx[i] + t*(Tx[k]-Tx[i]);
                tz = Tz[i] + t*(Tz[k]-Tz[i]);
                float d = Max(.001f, Sqrt(tx*tx + tz*tz));
                tx /= d;
                tz /= d;
            }

            internal int Segment(float s)
            {
                int lo = 0, hi = At.Length - 2;
                while (lo < hi)
                {
                    int mid = (lo + hi + 1) / 2;
                    if (At[mid] <= s) lo = mid; else hi = mid - 1;
                }
                return lo;
            }

            /// <summary>Centre line point, left normal of a forward walker, the offset to keep, heading and pace factor.</summary>
            internal (Vector2 Centre, Vector2 Left, float Offset, float Heading, float Ease) Pose(float s, int direction)
            {
                s = Math.Clamp(s, 0, Length);
                int i = Segment(s), k = i+1;
                float span = Max(.001f, At[k]-At[i]), t = (s-At[i]) / span;
                Heading(i, k, t, out float tx, out float tz);
                float x = X[i] + t*(X[k]-X[i]), z = Z[i] + t*(Z[k]-Z[i]);
                // Lat is the offset to the left of a forward walker. A walker
                // returning keeps to their own left, the other edge.
                float[] nudge = Nudge[direction > 0 ? 0 : 1];
                float lat = (Lat[i] + t*(Lat[k]-Lat[i])) * direction + nudge[i] + t*(nudge[k]-nudge[i]);
                float ease = Ease[i] + t*(Ease[k]-Ease[i]);
                return (new Vector2(x, z), new Vector2(-tz, tx), lat, Atan2(direction*tx, direction*tz), ease);
            }
        }

        enum Phase { Resting, Walking, Turning }

        sealed class Walker
        {
            internal readonly StreetLife.Resident Person;
            internal readonly Trail Trail;
            internal readonly Random Dice;
            internal readonly float Pace, Gap;
            internal Phase Phase;
            internal int Direction;
            internal float At, Timer;
            internal Vector2 Position;
            internal float Heading, Lateral;

            internal Walker(StreetLife.Resident person, Trail trail, Random dice, float pace, float gap)
            {
                Person = person;
                Trail = trail;
                Dice = dice;
                Pace = pace;
                Gap = gap;
            }
        }

        readonly Walker[] walkers;
        readonly SightLine walls;

        /// <summary>The waiting-route residents. Append them to the crowd's actor list.</summary>
        internal StreetLife.Resident[] People { get; }

        internal int Count => walkers.Length;
        internal bool Visible(int i) => walkers[i].Phase != Phase.Resting;
        internal string Route(int i) => walkers[i].Trail.Name;
        internal Vector2 Position(int i) => walkers[i].Position;

        // Wardrobe styles with and without a tote, in the order walkers are drawn.
        // Move onto the walker's side of the street no faster than this, in m/s.
        const float Cross = .5f;

        static readonly int[] Styles = { 3, 7, 0, 10, 5, 8, 2, 11, 4, 6, 1, 9 };

        internal HillInflow(DistrictGround ground, int seed = 20261219)
        {
            walls = new SightLine(Array.FindAll(ground.Obstacles, b => b.HalfLength >= 2.6f && b.HalfWidth <= .18f));
            var people = new System.Collections.Generic.List<StreetLife.Resident>();
            var list = new System.Collections.Generic.List<Walker>();
            var routes = HillInflowRoutes.All;
            for (int r = 0; r < routes.Length; r++)
            {
                var trail = new Trail(routes[r], ground);
                for (int k = 0; k < routes[r].Walkers; k++)
                {
                    int id = list.Count;
                    var dice = new Random(seed + 7919*id);
                    float size = .93f + .14f*(float)dice.NextDouble();
                    float build = .92f + .16f*(float)dice.NextDouble();
                    float phase = (float)dice.NextDouble();
                    var home = new Vector2(trail.X[0], trail.Z[0]);
                    var person = new StreetLife.Resident(Styles[id % Styles.Length], 1, size, build, 0, 0,
                        home, home, 0, phase, true);
                    people.Add(person);
                    list.Add(new Walker(person, trail, dice, 1.05f + .2f*(float)dice.NextDouble(), routes[r].Gap));
                }
            }
            walkers = list.ToArray();
            People = people.ToArray();
        }

        // True when nobody at the observer's position can see the point.
        internal bool Unseen(Vector2 point, Vector2 observer)
        {
            float d2 = Vector2.DistanceSquared(point, observer);
            if (d2 >= FreeRange*FreeRange) return true;
            if (d2 < WallRange*WallRange) return false;
            return walls.Fraction(observer.X, observer.Y, point.X, point.Y) < 1;
        }

        internal void Reset()
        {
            foreach (var w in walkers)
            {
                w.Phase = Phase.Resting;
                // Spread the first arrivals over the first few minutes.
                w.Timer = 8 + .4f * w.Gap * (float)w.Dice.NextDouble();
                w.Direction = w.Dice.Next(2) == 0 ? 1 : -1;
                w.At = 0;
                w.Position = new Vector2(w.Trail.X[0], w.Trail.Z[0]);
            }
        }

        internal void Step(float dt, Vector2 observer)
        {
            foreach (var w in walkers)
            {
                switch (w.Phase)
                {
                    case Phase.Resting:
                        w.Timer -= dt;
                        if (w.Timer > 0) break;
                        float s = w.Direction > 0 ? 0 : w.Trail.Length;
                        var start = w.Trail.Pose(s, w.Direction);
                        if (!Unseen(start.Centre + start.Left*start.Offset, observer)) break;
                        w.At = s;
                        w.Lateral = start.Offset;
                        w.Position = start.Centre + start.Left*start.Offset;
                        w.Heading = start.Heading;
                        w.Phase = Phase.Walking;
                        break;

                    case Phase.Walking:
                        // A walker who gave way, or still has to catch up, waits.
                        bool held = w.Person.Yielding ||
                            Vector2.DistanceSquared(w.Person.Position, w.Position) > Lag*Lag;
                        var pose = w.Trail.Pose(w.At, w.Direction);
                        if (!held)
                        {
                            // Walk at the pace on the ground, not along the centre line:
                            // the outer edge of a bend is longer than the middle.
                            float want = dt * w.Pace * pose.Ease;
                            float lateral = w.Lateral;
                            float next = w.At + w.Direction * want;
                            for (int pass = 0; pass < 2; pass++)
                            {
                                next = Math.Clamp(next, 0, w.Trail.Length);
                                pose = w.Trail.Pose(next, w.Direction);
                                lateral = w.Lateral + Math.Clamp(pose.Offset - w.Lateral, -Cross*dt, Cross*dt);
                                float moved = Vector2.Distance(pose.Centre + pose.Left*lateral, w.Position);
                                if (moved <= want * 1.01f || moved < .0001f) break;
                                next = w.At + (next - w.At) * (want / moved);
                            }
                            bool done = w.Direction > 0 ? next >= w.Trail.Length : next <= 0;
                            w.At = next;
                            w.Lateral = lateral;
                            if (done)
                            {
                                w.Position = pose.Centre + pose.Left*w.Lateral;
                                w.Heading = pose.Heading;
                                if (Unseen(w.Position, observer))
                                {
                                    w.Phase = Phase.Resting;
                                    w.Timer = w.Gap * (.6f + .8f*(float)w.Dice.NextDouble());
                                    w.Direction = -w.Direction;
                                }
                                else
                                {
                                    // Seen at the end: pause, then walk back the way they came.
                                    w.Phase = Phase.Turning;
                                    w.Timer = 2f + 2f*(float)w.Dice.NextDouble();
                                }
                                break;
                            }
                        }
                        w.Position = pose.Centre + pose.Left*w.Lateral;
                        w.Heading = pose.Heading;
                        break;

                    case Phase.Turning:
                        w.Timer -= dt;
                        if (w.Timer > 0) break;
                        w.Direction = -w.Direction;
                        w.Phase = Phase.Walking;
                        break;
                }
            }
        }

        /// <summary>Drive the residents. Returns true while any of them gives way.</summary>
        internal bool Present(StreetLife street, StreetLife.Vehicle car, DriveObstacle walker,
                              Vector2 observer, float dt, int firstBox)
        {
            bool yielding = false;
            for (int i = 0; i < walkers.Length; i++)
            {
                var w = walkers[i];
                var pose = new StreetLife.WaitingPose(w.Position, w.Heading, 0, 0, w.Phase != Phase.Resting);
                w.Person.StepWaiting(street, pose, car, walker, observer, dt);
                street.Boxes[firstBox+i] = w.Person.Visible ? w.Person.Contact : default;
                yielding |= w.Person.Yielding;
            }
            return yielding;
        }
    }
}
