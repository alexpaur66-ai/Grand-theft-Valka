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
        static readonly long MapTicks = Stopwatch.Frequency * 2 / 1000;
        static readonly long WalkTicks = Stopwatch.Frequency / 1000;
        readonly FootRoute route = new FootRoute();
        readonly Func<Vector2, Vector2, bool> redCrossing;
        DistrictRoute far;
        bool crossover, distant, triedPrecise;
        float checkIn;
        int missedNext;
        Vector2 preciseStart;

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
                crossover = car.IsCrossover;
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
            checkIn = 0;
            missedNext = 0;
        }

        internal void Step(WalkModel walker, DriveModel car, bool street, bool pausedMap, float seconds)
        {
            if (!Requested) return;
            if (!street || walker == null || !walker.AtParkedVehicle(car) || crossover != car.IsCrossover)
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
                else route.Track(walker.Position);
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
