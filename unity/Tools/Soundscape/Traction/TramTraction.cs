using System;

namespace PragueDrive
{
    /// <summary>
    /// Procedural traction layer for one street coach, built for an
    /// inverter-fed traction drive (see Tools/Soundscape/Traction/README.md).
    /// It reads only the coach speed the mixer already smooths and the coach's
    /// braking flag, so the game side needs no new state.
    ///
    /// Three drive states come from the estimated acceleration:
    /// motoring (departure and cruise), coasting (no current, only the gears)
    /// and electric braking, which fades out near standstill so the existing
    /// friction-shoe sound finishes the stop. Every frequency, ratio, level and
    /// threshold below is an authored sound parameter, not a measurement of a
    /// Prague vehicle. Allocation-free after construction; one instance per
    /// coach, audio thread only.
    /// </summary>
    internal sealed class TramTraction
    {
        // Authored drive geometry. The wheel turn rate matches the mixer's
        // existing speed / 2.15 wheel term (rolling radius about 0.342 m).
        const float WheelHzPerMs = 1 / 2.15f;
        const float GearRatio = 7f, PolePairs = 2, GearTeeth = 17;
        const float Carrier = 1150, CarrierFadeFrom = 5.5f, CarrierFadeTo = 11f;
        const float Slip = 1.4f;
        // Drive-state thresholds (m/s and m/s²). StreetTram accelerates at
        // 1.18 m/s² and brakes at 1.5 m/s²; these are its game constants.
        const float FullAccel = 1.18f, FullBrake = 1.5f;
        const float MotorAccel = .08f, CoastAccel = -.08f;
        const float RegenFloor = 1.2f, RegenFull = 3.2f;
        const float CruiseLoad = .22f;
        // Output scale: full departure effort peaks near the old hum's 0.041.
        const float Gain = .046f, GearGain = .0055f;

        readonly float dt, tau;
        readonly float accelEase, effortEase;
        double stator, stator2, stator6, carrierLo, carrierHi, gear;
        float lastSpeed, accel, effort;
        bool primed;

        /// <summary>Signed drive effort: + motoring, − electric braking, 0 coasting.</summary>
        public float Effort => effort;

        public TramTraction(int sampleRate)
        {
            sampleRate = Math.Min(192000, Math.Max(16000, sampleRate));
            dt = 1f / sampleRate;
            tau = 2 * MathF.PI;
            accelEase = 1 - MathF.Exp(-dt / .15f);
            effortEase = 1 - MathF.Exp(-dt / .12f);
        }

        /// <summary>Restart phases and envelopes from silence (relocation, scene change).</summary>
        public void Reset()
        {
            stator = stator2 = stator6 = carrierLo = carrierHi = gear = 0;
            lastSpeed = accel = effort = 0;
            primed = false;
        }

        /// <summary>
        /// One mono sample. <paramref name="speed"/> is the mixer's smoothed
        /// coach speed in m/s; <paramref name="braking"/> is StreetTram.Braking.
        /// </summary>
        public float Next(float speed, bool braking)
        {
            speed = speed > 0 && speed < 40 ? speed : 0;
            if (!primed) { lastSpeed = speed; primed = true; }
            float a = (speed - lastSpeed) / dt;
            lastSpeed = speed;
            accel += accelEase * (a - accel);

            float target;
            if (braking && speed > RegenFloor)
                target = -Math.Clamp((speed - RegenFloor) / (RegenFull - RegenFloor), 0, 1)
                       * Math.Clamp(Math.Max(.35f, -accel / FullBrake), 0, 1);
            else if (braking)
                target = 0;
            else if (accel > MotorAccel)
                target = Math.Clamp(Math.Max(.2f, accel / FullAccel), 0, 1);
            else if (accel > CoastAccel && speed > .5f)
                target = CruiseLoad;
            else
                target = 0;
            effort += effortEase * (target - effort);
            if (effort > -1e-6f && effort < 1e-6f && target == 0) effort = 0;

            float wheelHz = speed * WheelHzPerMs;
            float rotorHz = wheelHz * GearRatio;
            if (speed <= 0 && effort == 0) return 0;

            // Stator frequency leads the rotor when motoring and lags it when
            // generating, so braking tones sit just under the departure ones.
            float load = Math.Abs(effort);
            float fs = rotorHz * PolePairs + Slip * effort;
            float magnetic = .55f * Tone(ref stator, fs) + .30f * Tone(ref stator2, 2 * fs)
                           + .38f * Tone(ref stator6, 6 * fs);
            // Fixed-carrier inverter sidebands at carrier ± 2 × stator frequency.
            // They spread apart with speed and fade out by cruising speed.
            float carrierWeight = Math.Clamp((CarrierFadeTo - speed) / (CarrierFadeTo - CarrierFadeFrom), 0, 1);
            float whine = carrierWeight * (.42f * Tone(ref carrierLo, Math.Max(40, Carrier - 2 * fs))
                                         + .30f * Tone(ref carrierHi, Carrier + 2 * fs));
            float brakingShade = effort < 0 ? .78f : 1;
            float drive = Gain * load * brakingShade * (magnetic + whine);
            float meshing = GearGain * MathF.Sqrt(Math.Min(1, speed / 12)) * (.6f + .4f * load)
                          * Tone(ref gear, rotorHz * GearTeeth);
            return drive + meshing;
        }

        float Tone(ref double phase, float hz)
        {
            phase += dt * hz;
            phase -= (int)phase;
            return MathF.Sin((float)phase * tau);
        }
    }
}
