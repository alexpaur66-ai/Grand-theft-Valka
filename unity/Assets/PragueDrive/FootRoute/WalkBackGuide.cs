using System;
using System.Diagnostics;
using System.Numerics;

namespace PragueDrive
{
    // Owns one explicit request. A changed vehicle or mode requires a new request.
    internal sealed class WalkBackGuide
    {
        const int LegSlice = 16, MapSlices = 32, WalkSlices = 12;
        const float HandoverDistance = 180, ProbeAhead = 7, ProbeInterval = .24f;
        // A walker who has moved less than StuckMove in StuckSeconds, with a
        // post, a wall end or a standing resident in the first BlockAhead
        // metres toward the next point, is shown a way round it.
        const float StuckSeconds = 1.5f, StuckMove = .5f, BlockAhead = 2;
        static readonly float[] DetourReach = { .7f, 1.4f, 2.1f };
        const int DetourAngles = 16;
        /// <summary>
        /// Most contact probes one stuck search can make: three to confirm the
        /// block, two for a straight skip, and six for each candidate. Searches
        /// are at least StuckSeconds apart, so a walker who stays blocked costs
        /// at most MaxSearchProbes / StuckSeconds probes a second.
        /// </summary>
        internal const int MaxSearchProbes = 5 + 6 * DetourAngles * 3;
        internal const float SearchInterval = StuckSeconds;
        /// <summary>Stuck searches and the contact probes they made since the request.</summary>
        internal int Searches { get; private set; }
        internal int Probes { get; private set; }
        static readonly long MapTicks = Stopwatch.Frequency * 2 / 1000;
        static readonly long WalkTicks = Stopwatch.Frequency / 1000;
        readonly FootRoute route = new FootRoute();
        readonly Func<Vector2, Vector2, bool> redCrossing;
        DistrictRoute far;
        VehicleBody body;
        bool distant, triedPrecise;
        float checkIn;
        int missedNext;
        Vector2 preciseStart, stuckAt;
        float stuckFor;

        internal WalkBackGuide(Func<Vector2, Vector2, bool> redCrossing = null) => this.redCrossing = redCrossing;

        internal FootRoute Route => route;
        internal DistrictRoute Far => far;
        internal bool Requested { get; private set; }
        internal bool Distant => distant;
        internal int Count => distant ? far.Count : route.Count;
        internal int Next => distant ? far.Next : route.Next;
        internal Vector2 this[int i] => distant ? far[i] : route[i];
        internal float Progress => distant ? far.Progress : route.Progress;
        internal bool Planning => Requested && Count == 0 && (distant ? far.Planning :
            route.Planning || route.Result == FootRouteResult.NotWalking);
        internal bool Blocked { get; private set; }
        internal bool WaitForSignal { get; private set; }
        internal bool Waiting => Blocked || WaitForSignal;

        internal bool Request(WalkModel walker, DriveModel car)
        {
            if (walker == null || car == null || !walker.AtParkedVehicle(car)) return false;
            if (!Requested)
            {
                route.Clear();
                body = car.Body;
                Requested = true;
            }
            return true;
        }

        internal void Cancel()
        {
            if (!Requested) return;
            route.Cancel();
            far?.Cancel();
            Requested = Blocked = WaitForSignal = distant = triedPrecise = false;
            Searches = Probes = 0;
            checkIn = stuckFor = 0;
            missedNext = 0;
        }

        internal void Step(WalkModel walker, DriveModel car, bool street, bool pausedMap, float seconds)
        {
            if (!Requested) return;
            if (!street || walker == null || !walker.AtParkedVehicle(car) || body != car.Body)
            {
                Cancel();
                return;
            }

            long deadline = Stopwatch.GetTimestamp() + (pausedMap ? MapTicks : WalkTicks);
            int remaining = pausedMap ? MapSlices : WalkSlices;
            bool changed;
            if (!distant)
            {
                changed = route.Update(walker, LegSlice);
                while (--remaining > 0 && route.Planning && Stopwatch.GetTimestamp() < deadline)
                {
                    route.Step(LegSlice);
                    changed |= !route.Planning;
                }
                if (route.Result == FootRouteResult.TooFar)
                {
                    far ??= new DistrictRoute();
                    distant = true;
                    StartDistant(walker);
                }
            }
            else changed = StepDistant(walker, pausedMap, remaining, deadline);

            if (Count == 0)
            {
                Blocked = WaitForSignal = false;
                return;
            }
            if (!pausedMap)
            {
                if (distant) far.Track(walker);
                else
                {
                    route.Track(walker);
                    if (float.IsFinite(seconds)) changed |= Unstick(walker, Math.Max(seconds, 0));
                }
                if (float.IsFinite(seconds)) checkIn -= Math.Max(seconds, 0);
            }
            if (changed || (!pausedMap && checkIn <= 0))
            {
                if (!pausedMap && distant) missedNext = far.Reachable(walker) ? 0 : missedNext + 1;
                Inspect(walker);
            }
        }

        void StartDistant(WalkModel walker)
        {
            far.Begin(walker);
            route.Clear();
            triedPrecise = false;
            missedNext = 0;
        }

        bool StepDistant(WalkModel walker, bool pausedMap, int remaining, long deadline)
        {
            if (!pausedMap)
            {
                bool retry = far.Planning ? far.MovedSinceStart(walker, DistrictRoute.RestartDistance) :
                    far.Count == 0 ? far.MovedSinceStart(walker, DistrictRoute.RetryDistance) :
                    far.AtStageEnd(walker) || far.Strayed(walker) || missedNext >= 3;
                if (retry) StartDistant(walker);
            }

            if (far.Planning)
            {
                do far.Step(LegSlice);
                while (--remaining > 0 && far.Planning && Stopwatch.GetTimestamp() < deadline);
                return !far.Planning;
            }

            // Leave the validated long line on screen while looking for the
            // precise door approach. A failed refinement keeps that line usable.
            if (far.Count < 2) return false;
            Vector2 here = walker.Position;
            if (route.Planning && Vector2.DistanceSquared(here, preciseStart) > 12 * 12)
                route.Cancel();
            if (!route.Planning && Vector2.DistanceSquared(here, walker.ParkedCentre) <= HandoverDistance * HandoverDistance &&
                (!triedPrecise || Vector2.DistanceSquared(here, preciseStart) >= 8 * 8))
            {
                preciseStart = here;
                triedPrecise = true;
                route.Begin(walker);
            }
            if (!route.Planning) return false;
            do route.Step(LegSlice);
            while (--remaining > 0 && route.Planning && Stopwatch.GetTimestamp() < deadline);
            if (route.Result != FootRouteResult.Found) return false;
            int next = route.Track(here);
            float level = walker.GroundY;
            if (!walker.Walkable(here, route[next], ref level))
            {
                route.Cancel();
                return false;
            }
            far.Clear();
            distant = triedPrecise = false;
            missedNext = 0;
            return true;
        }

        // The live walk slides along walls but stops head-on against a post,
        // the inside of a fence corner or a resident who is waiting for the
        // walker to pass. Moving traffic and red signals are waited out.
        // Returns true when a detour point was put before the next point.
        bool Unstick(WalkModel walker, float seconds)
        {
            Vector2 here = walker.Position;
            if (route.Planning || route.Count < 2 || Vector2.DistanceSquared(here, stuckAt) > StuckMove * StuckMove)
            {
                stuckAt = here;
                stuckFor = 0;
                return false;
            }
            if ((stuckFor += seconds) < StuckSeconds) return false;
            // Counting restarts here, so the next search is StuckSeconds away
            // however long the walker stays blocked.
            stuckFor = 0;
            if (WaitForSignal) return false;
            ++Searches;
            int next = route.Next;
            Vector2 goal = route[next];
            Vector2 near = Toward(here, goal, BlockAhead);
            float level = walker.GroundY;
            Probes += 3;
            if (!walker.TrafficClear(here, near)) return false;
            if (walker.Walkable(here, near, ref level) && walker.LiveClear(here, near)) return false;

            // A resident standing on a corner point: go straight on to the
            // point after it when that whole leg is open.
            bool after = next + 1 < route.Count;
            int probes = 0;
            if (after && Open(walker, here, walker.GroundY, route[next + 1], ref probes)) { Probes += probes; return route.Skip(); }

            // The shortest way to the next point through one side step whose
            // first ProbeAhead metres onward are clear of walls and people.
            // With no way round, as in a narrow footway with a resident
            // pressed against the far side, step back to give them room.
            Vector2 best = default, back = default;
            float shortest = float.PositiveInfinity, roomiest = 0;
            foreach (float reach in DetourReach)
            for (int k = 0; k < DetourAngles; ++k)
            {
                float angle = k * (2 * MathF.PI / DetourAngles);
                Vector2 via = here + new Vector2(MathF.Sin(angle), MathF.Cos(angle)) * reach;
                float length = reach + Vector2.Distance(via, goal), room = Vector2.Distance(via, near);
                if (length >= shortest && room <= roomiest) continue;
                float h = walker.GroundY;
                probes += 2;
                if (!walker.Walkable(here, via, ref h) || !walker.LiveClear(here, via)) continue;
                if (room > roomiest) { back = via; roomiest = room; }
                if (length >= shortest) continue;
                Vector2 onward = Toward(via, goal, ProbeAhead);
                float g = h;
                probes += 2;
                if ((!walker.Walkable(via, onward, ref g) || !walker.LiveClear(via, onward)) &&
                    !(after && Open(walker, via, h, route[next + 1], ref probes))) continue;
                best = via;
                shortest = length;
            }
            Probes += probes;
            if (float.IsFinite(shortest)) return route.Detour(here, best);
            return roomiest > 0 && route.Detour(here, back);
        }

        // The whole leg is walkable and its first ProbeAhead metres are clear of people and traffic.
        static bool Open(WalkModel walker, Vector2 from, float level, Vector2 to, ref int probes)
        {
            probes += 2;
            return walker.Walkable(from, to, ref level) && walker.LiveClear(from, Toward(from, to, ProbeAhead));
        }

        static Vector2 Toward(Vector2 from, Vector2 to, float most)
        {
            Vector2 leg = to - from;
            float length = leg.Length();
            return length <= most ? to : from + leg * (most / length);
        }

        // Check only the next seven metres for moving actors and signals.
        // No movement or crossing request is made by the guide.
        internal void Inspect(WalkModel walker)
        {
            Blocked = WaitForSignal = false;
            checkIn = ProbeInterval;
            if (!Requested || Count < 2) return;
            Vector2 from = walker.Position;
            float ahead = ProbeAhead;
            for (int i = Math.Max(1, Next); i < Count && ahead > .001f; ++i)
            {
                var leg = this[i] - from;
                float length = leg.Length();
                if (length < .001f) continue;
                var to = from + leg * Math.Min(1, ahead / length);
                if (!Blocked && !walker.LiveClear(from, to)) Blocked = true;
                if (!WaitForSignal && redCrossing?.Invoke(from, to) == true) WaitForSignal = true;
                if (Blocked || WaitForSignal) break;
                ahead -= length;
                from = this[i];
            }
        }
    }
}
