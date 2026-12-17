using System;

namespace PragueDrive
{
    // Adapted from the procedural study in Tools/Soundscape/Traction. One
    // inverter and motor per physical coach, with a filtered tap for its floor.
    // Frequencies and levels are authored for these coaches.
    internal struct TramMotor
    {
        const float Tau = 2 * MathF.PI;
        const float GearRatio = 7, PolePairs = 2, GearTeeth = 17, Slip = 1.4f;
        const float WheelHzPerMs = 1 / 2.15f;
        readonly float dt, follow, floorFilter, carrierHz, ratio;
        double stator, carrier, gear;
        float effort, floor;

        public TramMotor(int sampleRate, bool returning)
        {
            dt = 1f / sampleRate;
            follow = 1 - MathF.Exp(-dt / .11f);
            floorFilter = 1 - MathF.Exp(-Tau * 690 * dt);
            carrierHz = returning ? 1090 : 1150;
            ratio = returning ? .975f : 1;
            stator = carrier = gear = 0;
            effort = floor = Floor = 0;
        }

        public float Floor { get; private set; }

        public void Reset()
        {
            stator = carrier = gear = 0;
            effort = floor = Floor = 0;
        }

        // Demand is signed effort from the actual tram tick. Easing wheel
        // speed or bringing a moving coach into range cannot create demand.
        public float Next(float speed, float demand, bool braking)
        {
            if (speed < .025f)
            {
                effort = floor = Floor = 0;
                return 0;
            }
            float load = braking
                ? Math.Min(0, demand) * Math.Clamp((speed - 1.2f) / 2, 0, 1)
                : .19f + .81f * Math.Max(0, demand);
            effort += follow * (load - effort);
            float drawn = Math.Abs(effort);
            float turnOn = Math.Clamp((speed - .025f) / .71f, 0, 1);
            float rotor = speed * (WheelHzPerMs * GearRatio * ratio);
            float hz = rotor * PolePairs + Slip * effort;
            float phase = Advance(ref stator, Math.Max(0, hz));
            float magnetic = .46f * MathF.Sin(phase) + .37f * MathF.Sin(2 * phase)
                           + .40f * MathF.Sin(6 * phase);
            float carrierFade = Math.Clamp((10.6f - speed) / 5.4f, 0, 1);
            float pwm = Advance(ref carrier, carrierHz);
            float sidebands = 0;
            if (carrierFade > 0)
                sidebands = carrierFade * (.36f * MathF.Sin(pwm - 2 * phase) + .27f * MathF.Sin(pwm + 2 * phase));
            float mesh = .0045f * MathF.Sqrt(Math.Min(1, speed / 12)) * (.58f + .42f * drawn)
                       * MathF.Sin(Advance(ref gear, rotor * GearTeeth));
            float regenShade = effort < 0 ? .77f : 1;
            float motor = turnOn * (mesh + .043f * drawn * regenShade * (magnetic + regenShade * sidebands));
            floor += floorFilter * (motor - floor);
            Floor = .74f * floor + .26f * motor;
            return motor;
        }

        float Advance(ref double phase, float hz)
        {
            phase += dt * hz;
            phase -= (int)phase;
            return (float)phase * Tau;
        }
    }
}
