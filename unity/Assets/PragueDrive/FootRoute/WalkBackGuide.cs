using System.Diagnostics;

namespace PragueDrive
{
    // Owns one explicit request. The planner can retry after a step off the
    // route, but a changed vehicle or mode requires a fresh player request.
    internal sealed class WalkBackGuide
    {
        const int LegSlice = 16, MapSlices = 32, WalkSlices = 12;
        static readonly long MapTicks = Stopwatch.Frequency * 2 / 1000;
        static readonly long WalkTicks = Stopwatch.Frequency / 1000;
        readonly FootRoute route = new FootRoute();
        bool crossover;
        float checkIn;

        internal FootRoute Route => route;
        internal bool Requested { get; private set; }
        internal bool Planning => Requested && (route.Planning || route.Result == FootRouteResult.NotWalking);
        internal bool Blocked { get; private set; }

        internal bool Request(WalkModel walker, DriveModel car)
        {
            if (!walker.AtParkedVehicle(car)) return false;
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
            Requested = Blocked = false;
            checkIn = 0;
        }

        internal void Step(WalkModel walker, DriveModel car, bool street, bool pausedMap, float seconds)
        {
            if (!Requested) return;
            if (!street || !walker.AtParkedVehicle(car) || crossover != car.IsCrossover)
            {
                Cancel();
                return;
            }

            long deadline = Stopwatch.GetTimestamp() + (pausedMap ? MapTicks : WalkTicks);
            int remaining = pausedMap ? MapSlices : WalkSlices;
            bool changed = route.Update(walker, LegSlice);
            while (--remaining > 0 && route.Planning && Stopwatch.GetTimestamp() < deadline)
            {
                route.Step(LegSlice);
                changed |= !route.Planning;
            }

            if (route.Count == 0)
            {
                Blocked = false;
                return;
            }
            route.Track(walker.Position);
            checkIn -= seconds;
            if (changed || checkIn <= 0) Inspect(walker);
        }

        internal void Inspect(WalkModel walker)
        {
            Blocked = Requested && route.LiveObstruction(walker, 7) > 0;
            checkIn = .24f;
        }
    }
}
