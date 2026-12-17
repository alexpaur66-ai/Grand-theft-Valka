using static System.MathF;

namespace PragueDrive
{
    internal enum TramPlatformPhase { Boarding, AtStop, Approach, Return, Turnaround, OnTrip, OnRequest }

    sealed partial class StreetTram
    {
        internal TramPlatformPhase PlatformPhase
        {
            get
            {
                if (SafeBoarding) return TramPlatformPhase.Boarding;
                if (Station == andel && Speed == 0 && remaining > 0) return TramPlatformPhase.AtStop;
                if (stop == andel) return Repositioning ? TramPlatformPhase.Return : TramPlatformPhase.Approach;
                if (Aboard) return TramPlatformPhase.OnTrip;
                if (!returnService) return TramPlatformPhase.OnRequest;
                return Station >= end ? TramPlatformPhase.Turnaround : TramPlatformPhase.OnTrip;
            }
        }

        // Free run to the pickup platform. There is no scheduled arrival
        // until the last passenger has left the return coach at Anděl.
        internal float PickupEstimate(TramPlatformPhase phase)
        {
            if (phase != TramPlatformPhase.Approach && phase != TramPlatformPhase.Return &&
                phase != TramPlatformPhase.Turnaround) return float.NaN;

            bool turning = phase == TramPlatformPhase.Turnaround;
            int way = turning ? -1 : direction;
            float from = turning ? end : Station;
            float speed = turning ? 0 : Speed;
            float distance = (andel - from) * way;
            float seconds = turning ? remaining + Max(0, Turnaround - turnaround) : 0;
            for (float travelled = 0; travelled < distance;)
            {
                float step = Min(.5f, distance - travelled);
                float mid = travelled + step * .5f;
                float limit = At(from + way * mid).Limit;
                if (way < 0) limit = Min(ReverseLimit, limit);
                float attainable = Sqrt(speed * speed + 2 * Acceleration * mid);
                float braking = Sqrt(2 * Deceleration * (distance - mid));
                seconds += step / Max(.25f, Min(limit, Min(attainable, braking)));
                travelled += step;
            }
            return seconds;
        }
    }
}
