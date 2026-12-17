using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// Third player profile: a modest four-speed rear-drive family saloon.
    /// Every number here is a design value chosen for feel, not a measurement
    /// of a real car, except the wheel geometry, which is read from the
    /// CitySaloon road model (PR #280, head d56b3c5): hubs at (±0.68, 0.285, ±1.21).
    /// GT and crossover values stay inline in DriveModel and DriveRide.
    /// </summary>
    public sealed partial class DriveModel
    {
        internal static class Saloon
        {
            public const float HalfWheelbase = 1.21f, HalfTrack = .68f, TyreRadius = .285f;
            public const float HalfLength = 2.15f, TyreWidth = .165f;
            public const float InnerLock = 24f, BumpStop = .075f, Droop = .090f;
            public const float HingeX = -.810f, HingeY = .240f, HingeZ = .800f;
            public const float AxisY = .99364f, AxisZ = .11261f, OpenDegrees = 68f;
            public static readonly float RackLock = Atan(2 * HalfWheelbase /
                (HalfTrack + 2 * HalfWheelbase / Tan(InnerLock / Degrees)));
            public const float StepReach = .28f;          // tread corner reach for kerb lips
            public const float FrontCap = 5.0f, RearCap = 5.35f; // m/s² lateral per unit grip
            public const float FrontStiffness = 80f, RearStiffness = 82f;
            public const float YawInertia = 1.85f;
            public const float BrakeDecel = 8.4f;         // m/s² per unit grip at full pedal (GT/crossover 9.6)
            public const float RollGain = .0085f, RollCap = .078f, RollSpring = 150f, RollDamping = 15f;
            public const float PitchGain = .0042f, PitchCapBrake = .045f, PitchCapSquat = .026f;
            // Rear-drive traction: static rear share and the transfer that a
            // 0.55 m centre of gravity over a 2.42 m wheelbase gives per unit grade
            // or per g of acceleration (0.55 / 2.42 = 0.227).
            public const float RearShare = .47f, Transfer = .227f;
            public static readonly float[] Upshift = { 0, 6.4f, 11.1f, 15.6f };
            public static readonly float[] Downshift = { 0, 0, 4.6f, 8.6f, 12.8f };
            public static readonly float[] RpmRatio = { 0, 360, 228, 152, 112 };
            // Lift-off deceleration in m/s² for gears 1–4 at 3000 rpm, scaled by rpm.
            public static readonly float[] EngineBrake = { 0, 1.15f, .72f, .46f, .32f };
            // Full-throttle pull in m/s² for gears 1–4, before the shared shift dip and torque falloff.
            public static readonly float[] GearPull = { 0, 4.3f, 3.9f, 3.5f, 3.15f };
        }

        // Limit both forward and reverse drive at the rear axle. At the
        // limit, force = grip * (static load + transfer * force). Solving
        // for force avoids counting the grade twice: the pull overcoming
        // gravity is already part of the tyre force. Reversing unloads it.
        float SaloonTraction(float push, float speed)
        {
            float grip = rearGrip;
            if (wetness > 0)
            {
                float loss = .12f;
                for (int i = 2; i < 4; i++)
                    if (materials[i] == DriveSurfaceKind.Cobble) loss += .025f;
                grip -= loss * wetness * Clamp((speed - 2f) / 5f, 0, 1);
            }
            float normal = 9.81f / Sqrt(1 + grade * grade);
            float limit = grip * Saloon.RearShare * normal / (1 - Sign(push) * grip * Saloon.Transfer);
            return Clamp(push, -limit, limit);
        }

        // Lift-off engine braking in forward gears, scaled by rpm and fading
        // out below walking pace so a stopped car still rests on hill hold.
        // Off while braking: the tyres, not the engine, limit a hard stop.
        float SaloonEngineBrake(float speed, float throttle, bool clutch)
        {
            if (Reversing || Braking || clutch || throttle > .05f || speed < .5f) return 0;
            float fade = Clamp((speed - .5f) / 1.5f, 0, 1);
            return Saloon.EngineBrake[Gear] * Clamp(Rpm / 3000f, .3f, 2.2f) * fade;
        }
    }
}
