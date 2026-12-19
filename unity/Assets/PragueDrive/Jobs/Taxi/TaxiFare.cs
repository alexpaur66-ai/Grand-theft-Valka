using System;

namespace PragueDrive
{
    // Taxi odd job: prices, radii and timings. Every number here is a game
    // design choice, not a Prague tariff and not measured. The fare depends on
    // the straight-line distance between pickup and drop, so the route the
    // driver takes does not change what the passenger pays.
    internal static class TaxiFare
    {
        internal const int Flag = 40;               // Kč, covers the first stretch (design)
        internal const float PerKm = 30f;           // Kč per straight-line km (design)
        internal const int Minimum = 70;            // Kč, shortest trips pay this (design)
        internal const int Step = 5;                // fares are rounded to 5 Kč (design)

        internal const float PickupRadius = 8f;     // m from the fare to the car centre (design)
        internal const float PickupSpeed = 1.5f;    // m/s, "stopped next to the fare" (design)
        internal const float DropRadius = 30f;      // m from the street's marked point (design)
        internal const float DropSpeed = 2f;        // m/s (design)
        internal const float MinTrip = 250f;        // m, no shorter trips offered (design)

        internal static int Quote(float metres)
        {
            if (!(metres > 0) || float.IsInfinity(metres)) return Minimum;
            double raw = Flag + PerKm * metres / 1000.0;
            int rounded = (int)(Math.Round(raw / Step, MidpointRounding.AwayFromZero) * Step);
            return Math.Max(Minimum, rounded);
        }

        internal static float Distance(float ax, float az, float bx, float bz)
        {
            float dx = ax - bx, dz = az - bz;
            return (float)Math.Sqrt(dx * dx + dz * dz);
        }

        internal static bool CanBoard(float metres, float speed) =>
            metres <= PickupRadius && Math.Abs(speed) <= PickupSpeed;

        internal static bool CanDrop(float metres, float speed) =>
            metres <= DropRadius && Math.Abs(speed) <= DropSpeed;
    }
}
