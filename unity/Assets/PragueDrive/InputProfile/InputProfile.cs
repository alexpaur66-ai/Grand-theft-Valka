using System;

namespace PragueDrive
{
    /// <summary>
    /// Shaping for an analog steering axis. Raw input runs -1 (left) to +1 (right).
    /// Invalid settings fall back to the defaults, so a bad value never reaches the car.
    /// </summary>
    public readonly struct SteeringProfile
    {
        // Stored values are only meaningful when set is true. default(SteeringProfile) skips the
        // constructor, so the public properties report the Default profile in that case.
        readonly bool set;
        readonly float deadZone, saturation, curve, sensitivity;

        /// <summary>Fraction of travel around centre that reads as zero, 0 to 0.9.</summary>
        public float DeadZone => set ? deadZone : .08f;
        /// <summary>Fraction of travel at which output reaches its limit, above the dead zone, up to 1.</summary>
        public float Saturation => set ? saturation : 1f;
        /// <summary>Response exponent. 1 is linear, above 1 is gentler near centre, below 1 is sharper.</summary>
        public float Curve => set ? curve : 1.5f;
        /// <summary>
        /// Output gain applied after the curve, 0.25 to 4. It scales the output limit as well as the
        /// slope: the result is min(1, Sensitivity * shaped), so a value below 1 caps full travel at
        /// Sensitivity (0.5 never steers past +-0.5), while a value above 1 reaches +-1 before full travel.
        /// </summary>
        public float Sensitivity => set ? sensitivity : 1f;

        public static SteeringProfile Default => new SteeringProfile(.08f, 1f, 1.5f, 1f);

        public SteeringProfile(float deadZone, float saturation, float curve, float sensitivity)
        {
            set = true;
            this.deadZone = InputProfile.Valid(deadZone, 0f, .9f, .08f);
            this.saturation = InputProfile.Valid(saturation, this.deadZone + .05f, 1f, 1f);
            this.curve = InputProfile.Valid(curve, .25f, 4f, 1.5f);
            this.sensitivity = InputProfile.Valid(sensitivity, .25f, 4f, 1f);
        }
    }

    /// <summary>
    /// Normalization for one pedal. Raw readings may be calibrated against any rest and full
    /// values, for example 0 to 1 for a trigger or 1 to -1 for an axis that rests high.
    /// </summary>
    public readonly struct PedalProfile
    {
        // As for SteeringProfile, default(PedalProfile) reports the Default profile.
        readonly bool set;
        readonly float rest, full, deadZone, curve;

        public float Rest => set ? rest : 0f;
        public float Full => set ? full : 1f;
        /// <summary>Fraction of travel from rest that reads as zero, 0 to 0.9.</summary>
        public float DeadZone => set ? deadZone : .03f;
        /// <summary>Response exponent. 1 is linear.</summary>
        public float Curve => set ? curve : 1f;

        public static PedalProfile Default => new PedalProfile(0f, 1f, .03f, 1f);

        public PedalProfile(float rest, float full, float deadZone, float curve)
        {
            // The span is measured in double so opposite finite extremes cannot overflow to infinity.
            bool usable = InputProfile.Finite(rest) && InputProfile.Finite(full) && Math.Abs((double)full - rest) >= .01;
            set = true;
            this.rest = usable ? rest : 0f;
            this.full = usable ? full : 1f;
            this.deadZone = InputProfile.Valid(deadZone, 0f, .9f, .03f);
            this.curve = InputProfile.Valid(curve, .25f, 4f, 1f);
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
            // Intermediates are double: raw - Rest and Full - Rest overflow float for finite extremes
            // such as +-float.MaxValue. The quotient is clamped to 0..1 before narrowing.
            double rest = profile.Rest, dead = profile.DeadZone;
            double t = ((double)raw - rest) / ((double)profile.Full - rest);
            t = Math.Min(1d, Math.Max(0d, t));
            if (t <= dead) return 0f;
            t = (t - dead) / (1d - dead);
            return (float)Math.Min(1d, Math.Pow(t, profile.Curve));
        }

        public static float Pedal(float raw) => Pedal(raw, PedalProfile.Default);
    }
}
