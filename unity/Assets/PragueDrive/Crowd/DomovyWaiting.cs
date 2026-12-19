using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Numerics;

namespace PragueDrive
{
    // The waiting schedule uses the real promenade positions. Its actors use
    // the same pavement contacts, poses and right of way as the rest of the crowd.
    internal sealed class DomovyWaiting
    {
        static readonly Vector2 Centre = new Vector2(-33, -410);
        static readonly Vector2 Mouth = new Vector2(-38.60f, -420.79f);
        static readonly Vector2 UpStreet = new Vector2(-17.5f, -385.82f);
        readonly DomovyStop schedule;
        readonly StreetLife street;
        readonly int[] locals;
        readonly HillInflow inflow;
        readonly Vector2[] last, positions, velocities;
        float timeOutOfSight;

        internal readonly StreetLife.Resident[] People;
        internal StreetLife Street => street;
        internal Vector2 HidePoint => schedule.People[0].Path[^1];

        // The optional hill inflow adds walkers who come up Na Konvářce and
        // Pod Závěrkou. They follow the group's three residents in the actor list.
        internal DomovyWaiting(string data, string routes, DistrictGround ground, string track, string returnTrack = null,
                               int companionTiers = 0, bool streetPeople = false, HillInflow inflow = null)
        {
            this.inflow = inflow;
            var homes = new List<DomovyStop.Spot>();
            var paths = new List<Vector2[]>();
            var gates = new List<int[]>();
            var people = new List<StreetLife.Resident>();
            using var input = new StringReader(data);
            if (input.ReadLine()?.TrimStart('\ufeff') != "style,size,build,x,z,heading,phase,path,gates")
                throw new InvalidDataException("Unexpected Na Knížecí waiting group header.");
            string line;
            while ((line = input.ReadLine()) != null)
            {
                if (string.IsNullOrWhiteSpace(line)) continue;
                var fields = line.Split(',');
                if (fields.Length != 9 || people.Count >= 3)
                    throw new InvalidDataException("Invalid Na Knížecí waiting group.");
                var home = new Vector2(Metres(fields[3]), Metres(fields[4]));
                float heading = Metres(fields[5]);
                people.Add(new StreetLife.Resident(int.Parse(fields[0], CultureInfo.InvariantCulture),
                    1, Metres(fields[1]), Metres(fields[2]), 0, 0, home, home, heading, Metres(fields[6]), true));
                homes.Add(new DomovyStop.Spot(home, heading));
                paths.Add(Array.ConvertAll(fields[7].Split(' '), ParsePoint));
                gates.Add(Array.ConvertAll(fields[8].Split(' '), token => int.Parse(token, CultureInfo.InvariantCulture)));
            }
            if (people.Count != 3) throw new InvalidDataException("Missing Na Knížecí waiting places.");
            People = people.ToArray();
            schedule = new DomovyStop(homes.ToArray(), paths.ToArray(), gates.ToArray(), UpStreet, Mouth, 293);
            var actors = People;
            if (inflow != null)
            {
                actors = new StreetLife.Resident[People.Length + inflow.People.Length];
                People.CopyTo(actors, 0);
                inflow.People.CopyTo(actors, People.Length);
            }
            street = new StreetLife(routes, ground, track, returnTrack, actors, companionTiers, streetPeople);

            var nearby = new List<int>();
            for (int i = 0; i < street.RouteCount; i++)
            {
                var resident = street.Residents[i];
                Vector2 span = resident.End - resident.Start;
                float at = Math.Clamp(Vector2.Dot(Centre-resident.Start, span)/Math.Max(.001f,span.LengthSquared()), 0, 1);
                // Leave room for any small position change during a sidestep.
                if (Vector2.DistanceSquared(Centre, resident.Start+at*span) < 38*38)
                    nearby.Add(i);
            }
            locals = nearby.ToArray();
            last = new Vector2[locals.Length];
            positions = new Vector2[locals.Length];
            velocities = new Vector2[locals.Length];
        }

        static float Metres(string value)
        {
            float result = float.Parse(value, CultureInfo.InvariantCulture);
            return Math.Abs(result) < 10000 ? result : throw new InvalidDataException("Invalid waiting group coordinate.");
        }

        static Vector2 ParsePoint(string value)
        {
            var xz = value.Split(':');
            if (xz.Length != 2) throw new InvalidDataException("Invalid waiting group waypoint.");
            return new Vector2(Metres(xz[0]), Metres(xz[1]));
        }

        internal void Reset(DriveModel car)
        {
            schedule.Reset();
            inflow?.Reset();
            timeOutOfSight = 0;
            for (int i = 0; i < locals.Length; i++) last[i] = street.Residents[locals[i]].Position;
            Present(car, 0, default, new Vector2(car.X, car.Z));
        }

        internal void Step(DriveModel car, float dt, DriveObstacle walker = default,
                           Vector2? passenger = null, bool hideInView = true)
        {
            if (!(dt > 0)) return;
            dt = Math.Min(dt, .25f);
            int count = 0;
            for (int i = 0; i < locals.Length; i++)
            {
                var point = street.Residents[locals[i]].Position;
                if (Vector2.DistanceSquared(point, Centre) < 30*30)
                {
                    positions[count] = point;
                    velocities[count++] = (point-last[i])/dt;
                }
                last[i] = point;
            }
            var observer = passenger ?? (walker.HalfWidth > 0
                ? new Vector2(walker.X, walker.Z) : new Vector2(car.X, car.Z));
            timeOutOfSight = hideInView || Vector2.DistanceSquared(observer, Mouth) < 6*6
                ? 0 : Math.Min(.4f, timeOutOfSight+dt);
            // Route ticks can run ahead of a resident yielding on the pavement.
            // Keep their next target nearby and require the visible body to
            // reach the stairwell before the off-camera transfer removes it.
            for (int i = 0; i < People.Length; i++)
            {
                var rider = schedule.People[i];
                var actual = People[i];
                rider.HoldForResident = rider.Visible && (actual.Yielding ||
                    Vector2.DistanceSquared(actual.Position, rider.Position) > .08f*.08f);
                rider.AtExit = Vector2.DistanceSquared(actual.Position, rider.Path[^1]) <= .02f*.02f;
            }
            schedule.Step(dt, walker, positions, velocities, count, timeOutOfSight >= .35f);
            inflow?.Step(dt, observer);
            Present(car, dt, walker, observer);
        }

        void Present(DriveModel car, float dt, DriveObstacle walker, Vector2 observer)
        {
            var vehicle = new StreetLife.Vehicle(car);
            bool yielding = false;
            for (int i = 0; i < People.Length; i++)
            {
                var source = schedule.People[i];
                var pose = new StreetLife.WaitingPose(source.Position, source.Facing, source.Weight, source.HeadYaw, source.Visible);
                var resident = People[i];
                resident.StepWaiting(street, pose, vehicle, walker, observer, dt);
                street.Boxes[street.RouteCount+i] = resident.Visible ? resident.Contact : default;
                yielding |= resident.Yielding;
            }
            if (inflow != null)
                yielding |= inflow.Present(street, vehicle, walker, observer, dt, street.RouteCount + People.Length);
            street.WaitingYielding = yielding;
        }
    }
}
