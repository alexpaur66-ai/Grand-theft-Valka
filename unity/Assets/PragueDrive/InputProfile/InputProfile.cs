using System;

namespace PragueDrive
{
    /// <summary>
    /// Shaping for an analog steering axis. Raw input runs -1 (left) to +1 (right).
    /// Invalid settings fall back to the defaults, so a bad value never reaches the car.
    /// </summary>
    public readonly struct SteeringProfile
    {
        /// <summary>Fraction of travel around centre that reads as zero, 0 to 0.9.</summary>
        public readonly float DeadZone;
        /// <summary>Fraction of travel at which output reaches its limit, above the dead zone, up to 1.</summary>
        public readonly float Saturation;
        /// <summary>Response exponent. 1 is linear, above 1 is gentler near centre, below 1 is sharper.</summary>
        public readonly float Curve;
        /// <summary>Output gain applied after the curve, 0.25 to 4. The result is still limited to -1..1.</summary>
        public readonly float Sensitivity;

        public static SteeringProfile Default => new SteeringProfile(.08f, 1f, 1.5f, 1f);

        public SteeringProfile(float deadZone, float saturation, float curve, float sensitivity)
        {
            DeadZone = InputProfile.Valid(deadZone, 0f, .9f, .08f);
            Saturation = InputProfile.Valid(saturation, DeadZone + .05f, 1f, 1f);
            Curve = InputProfile.Valid(curve, .25f, 4f, 1.5f);
            Sensitivity = InputProfile.Valid(sensitivity, .25f, 4f, 1f);
        }
    }

    /// <summary>
    /// Normalization for one pedal. Raw readings may be calibrated against any rest and full
    /// values, for example 0 to 1 for a trigger or 1 to -1 for an axis that rests high.
    /// </summary>
    public readonly struct PedalProfile
    {
        public readonly float Rest, Full;
        /// <summary>Fraction of travel from rest that reads as zero, 0 to 0.9.</summary>
        public readonly float DeadZone;
        /// <summary>Response exponent. 1 is linear.</summary>
        public readonly float Curve;

        public static PedalProfile Default => new PedalProfile(0f, 1f, .03f, 1f);

        public PedalProfile(float rest, float full, float deadZone, float curve)
        {
            bool usable = InputProfile.Finite(rest) && InputProfile.Finite(full) && Math.Abs(full - rest) >= .01f;
            Rest = usable ? rest : 0f;
            Full = usable ? full : 1f;
            DeadZone = InputProfile.Valid(deadZone, 0f, .9f, .03f);
            Curve = InputProfile.Valid(curve, .25f, 4f, 1f);
        }
    }

    /// <summary>
    /// Pure input shaping with no state, allocation, device access or Unity types.
    /// Non-finite readings count as neutral. Digital W, A, S and D keys are not handled here.
    /// </summary>
    public static class InputProfile
    {
        public static bool Finite(float value) => !float.IsNaN(value) && !float.IsInfinity(value);

        internal static float Valid(float value, float min, float max, float fallback) =>
            Finite(value) ? Math.Min(max, Math.Max(min, value)) : fallback;

        /// <summary>Returns steering from -1 to 1. Odd, monotonic and exactly zero inside the dead zone.</summary>
        public static float Steering(float raw, in SteeringProfile profile)
        {
            if (!Finite(raw)) return 0f;
            float magnitude = Math.Min(1f, Math.Abs(raw));
            float span = profile.Saturation - profile.DeadZone;
            if (magnitude <= profile.DeadZone) return 0f;
            float t = Math.Min(1f, (magnitude - profile.DeadZone) / span);
            float shaped = Math.Min(1f, profile.Sensitivity * MathF.Pow(t, profile.Curve));
            return raw < 0f ? -shaped : shaped;
        }

        public static float Steering(float raw) => Steering(raw, SteeringProfile.Default);

        /// <summary>Returns pedal travel from 0 (rest) to 1 (full). Monotonic along the calibrated direction.</summary>
        public static float Pedal(float raw, in PedalProfile profile)
        {
            if (!Finite(raw)) return 0f;
            float t = (raw - profile.Rest) / (profile.Full - profile.Rest);
            t = Math.Min(1f, Math.Max(0f, t));
            if (t <= profile.DeadZone) return 0f;
            t = (t - profile.DeadZone) / (1f - profile.DeadZone);
            return Math.Min(1f, MathF.Pow(t, profile.Curve));
        }

        public static float Pedal(float raw) => Pedal(raw, PedalProfile.Default);
    }
}
