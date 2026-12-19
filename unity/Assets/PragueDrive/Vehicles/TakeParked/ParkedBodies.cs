using System;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>The five parked body styles baked by Tools/Fleet.</summary>
    public enum ParkedStyle { Hatch, Saloon, Estate, Crossover, Delivery }

    /// <summary>
    /// Recognises a parked car among the PG01 obstacles by its envelope.
    /// The halves are Tools/Fleet/parking.py SHAPES plus its envelope
    /// margin (+.075 m width, +.042 m length), rounded to the millimetre
    /// as fleet-collisions.json and Ground.bytes store them.
    /// </summary>
    public static class ParkedBodies
    {
        const float Tolerance = .0006f;

        static readonly (float halfWidth, float halfLength, ParkedStyle style)[] Envelopes =
        {
            (.865f, 1.912f, ParkedStyle.Hatch),
            (.946f, 2.252f, ParkedStyle.Saloon),
            (.964f, 2.345f, ParkedStyle.Estate),
            (.965f, 2.172f, ParkedStyle.Crossover),
            (1.001f, 2.34f, ParkedStyle.Delivery),
        };

        public static bool TryClassify(in DriveObstacle box, out ParkedStyle style)
        {
            foreach (var (w, l, s) in Envelopes)
                if (Abs(box.HalfWidth - w) <= Tolerance && Abs(box.HalfLength - l) <= Tolerance)
                {
                    style = s;
                    return true;
                }
            style = default;
            return false;
        }

        /// <summary>
        /// The drivable body closest to each parked style. Design choice:
        /// the long three-box styles get the saloon, the upright modern ones
        /// the crossover. The 1974 GT stays the classic on F5.
        /// </summary>
        public static VehicleBody Drivable(ParkedStyle style) => style switch
        {
            ParkedStyle.Saloon => VehicleBody.Saloon,
            ParkedStyle.Estate => VehicleBody.Saloon,
            _ => VehicleBody.Crossover,
        };

        public static string Name(ParkedStyle style) => style switch
        {
            ParkedStyle.Hatch => "hatchback",
            ParkedStyle.Saloon => "saloon",
            ParkedStyle.Estate => "estate",
            ParkedStyle.Crossover => "crossover",
            ParkedStyle.Delivery => "delivery van",
            _ => throw new ArgumentOutOfRangeException(nameof(style)),
        };
    }
}
