using System;

namespace PragueDrive
{
    // All angles in degrees around the instrument's local forward axis.
    // At +132 the upright needle points down and left at the zero mark.
    readonly struct CabinReadings
    {
        public readonly float Wheel, Tach, Speed, Oil;
        internal const float CrossoverSpeedLimit = 120f;
        public readonly float CrossoverSpeed;
        public readonly int Gear;
        public readonly bool Left, Right, Brake, Lights;

        static float Dial(float reading, float limit) =>
            132f - 264f * Math.Min(1f, Math.Max(0f, reading / limit));

        internal static float CrossoverSpeedAngle(float kph) => Dial(kph, CrossoverSpeedLimit);

        public CabinReadings(DriveModel car, bool lights, bool left, bool right)
            : this(car, car.SteerAngle, lights, left, right) { }

        // steerAngle comes from the presented pose (Tools/RideInterpolation)
        // so the rim and gloves turn with the drawn front wheels.
        public CabinReadings(DriveModel car, float steerAngle, bool lights, bool left, bool right)
        {
            // A 12:1 steering box. Use the virtual front axle, before the
            // Ackermann corrections for the inner and outer wheels.
            Wheel = -12f * steerAngle;
            Tach = Dial(car.Rpm, 7000f);
            Speed = Dial(car.Kph, 160f);
            CrossoverSpeed = CrossoverSpeedAngle(car.Kph);
            // The drive model has no oil circuit. Suggest a mechanically
            // driven pump with a pressure relief valve at 5.25 bar.
            Oil = Dial(Math.Min(5.25f, .5f + .00105f * car.Rpm), 6f);
            Gear = car.Reversing ? 0 : car.Gear;
            Left = left;
            Right = right;
            Brake = car.Braking;
            Lights = lights;
        }
    }
}
