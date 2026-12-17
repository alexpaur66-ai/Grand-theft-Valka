using System;
using static System.MathF;

namespace PragueDrive
{
    internal readonly struct TrafficListener
    {
        readonly float x, z, rightX, rightZ, vx, vz;

        public TrafficListener(float x, float z, float rightX, float rightZ, float yaw, float speed)
        {
            this.x = x;
            this.z = z;
            this.rightX = rightX;
            this.rightZ = rightZ;
            // Use the GT's signed velocity. Differencing camera positions
            // would turn a change of view or a recovery into a pitch sweep.
            float angle = yaw * (PI / 180);
            vx = speed * Sin(angle);
            vz = speed * Cos(angle);
        }

        public PassingCar Hear(in DriveObstacle box, int model, float speed, bool braking)
        {
            float dx = box.X - x, dz = box.Z - z;
            float d2 = dx * dx + dz * dz;
            if (box.HalfWidth == 0 || !(d2 < 64 * 64) || !(speed >= 0 && speed <= 16))
                return default;

            // Soften the centre for a chase camera directly over the roof.
            float inverse = 1 / Sqrt(4 + d2);
            float pan = (dx * rightX + dz * rightZ) * inverse;
            float away = (dx * box.S + dz * box.C) * inverse;
            float listener = (dx * vx + dz * vz) * inverse;
            if (!(Abs(pan) <= 1.01f && Abs(away) <= 1.01f && Abs(listener) <= 75))
                return default;
            float doppler = (343 + listener) / (343 + speed * away);
            float fade = 1 - d2 / (64 * 64);
            float level = fade * fade / Sqrt(1 + d2 / 24);
            return new PassingCar(level, pan, away, doppler, model, speed, braking);
        }
    }

    internal readonly struct PassingCar
    {
        public readonly float Level, Pan, FiringHz, Engine, Roll, Brightness, TreadHz;

        public PassingCar(float level, float pan, float away, float doppler, int model, float speed, bool braking)
        {
            // Hatch, saloon, estate, crossover and van. Smaller engines
            // rev higher, with less low-end pressure and narrower tires.
            float size = model * .25f;
            float motion = Min(1, speed / 13);
            Level = level;
            Pan = .71f * pan;
            FiringHz = (30 - 5 * size + (4.4f - 1.35f * size) * speed) * doppler;
            Engine = (.058f + (braking ? .031f : .088f) * motion) * (1 + .27f * size + .22f * away);
            Roll = motion * (.82f + .33f * size);
            TreadHz = (898 + 421 * motion - 244 * size) * doppler;
            Brightness = (.28f + .72f * level) * (1 - .22f * away);
        }
    }

    internal sealed partial class DriveSynth
    {
        readonly Pass[] passingCars = new Pass[DriveFrame.TrafficVoices];
        readonly int[] active = new int[DriveFrame.TrafficVoices];
        int audible;

        void Listen(in DriveFrame frame)
        {
            audible = 0;
            Listen(0, frame.Car0);
            Listen(1, frame.Car1);
            Listen(2, frame.Car2);
            Listen(3, frame.Car3);
            Listen(4, frame.Car4);
            Listen(5, frame.Car5);
            Listen(6, frame.Car6);
            Listen(7, frame.Car7);
            Listen(8, frame.Car8);
            Listen(9, frame.Car9);
            Listen(10, frame.Car10);
        }

        void Listen(int lane, in PassingCar car)
        {
            if (passingCars[lane].Track(this, lane, in car))
                active[audible++] = lane;
        }

        void SilenceTraffic()
        {
            if (audible == 0) return;
            Array.Clear(passingCars, 0, passingCars.Length);
            audible = 0;
        }

        struct Pass
        {
            PassingCar target;
            DriveNoise noise;
            Filter silencer, contact, tread;
            double phase;
            float level, hz, engine, roll, pan, brightness, noiseGain, treadHz, flutter;

            public bool Track(DriveSynth s, int lane, in PassingCar car)
            {
                if (car.Level == 0)
                {
                    // Keep the last pan and pitch until the voice fades out.
                    if (level == 0) return false;
                    target = default;
                    return true;
                }
                if (hz == 0)
                {
                    noise = new DriveNoise((uint)(3137 + 1789 * lane));
                    phase = 3971 * lane;
                    hz = car.FiringHz;
                    pan = car.Pan;
                    silencer.Tune(540 + lane * 43, s.dt);
                    contact.Tune(124 + lane * 9, s.dt, 1.2f);
                    treadHz = car.TreadHz;
                    tread.Tune(treadHz, s.dt);
                    noiseGain = Sqrt(s.sampleRate / 48000f);
                }
                target = car;
                return true;
            }

            public float Mix(DriveSynth s, ref float l, ref float r)
            {
                level += s.fast * (target.Level - level);
                if (target.Level == 0 && level < .00001f)
                {
                    this = default;
                    return 0;
                }
                if (target.Level > 0)
                {
                    hz += s.mid * (target.FiringHz - hz);
                    pan += s.fast * (target.Pan - pan);
                    roll += s.mid * (target.Roll - roll);
                    engine += s.mid * (target.Engine - engine);
                    brightness += s.mid * (target.Brightness - brightness);
                }
                if (s.control == s.controlPeriod)
                {
                    // Random idle variation, diminishing at road speed.
                    flutter += .018f * (noise.Next() - flutter);
                    if (target.Level > 0 && Abs(target.TreadHz - treadHz) > 1)
                    {
                        treadHz += .045f * (target.TreadHz - treadHz);
                        tread.Tune(treadHz, s.dt);
                    }
                }
                // Reuse the generated manifold pressure pulses at independent
                // firing phases. Higher bands travel less far than exhaust.
                phase += DriveWaves.PerFire * s.dt * (hz + 3 * flutter);
                if (phase >= s.bank.Exhaust.Length) phase -= s.bank.Exhaust.Length;
                float motor = silencer.Low(Loop(s.bank.Exhaust, phase)) * engine;
                float tire = .27f * contact.Band(noise.Next()) + .15f * brightness * tread.Band(noise.Next());
                float voice = (motor + tire * roll * noiseGain) * level * (1 - .54f * s.cabin) * s.ambience.Value;
                float direct = voice / Sqrt(1 + pan * pan);
                l += direct * (1 - pan);
                r += direct * (1 + pan);
                return voice;
            }
        }
    }
}
