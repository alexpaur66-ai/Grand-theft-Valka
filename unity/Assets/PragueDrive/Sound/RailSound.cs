using System;
using static System.MathF;

namespace PragueDrive
{
    // One value per wheel and rail. Carry the last crossing forward through
    // the frame mailbox even when multiple updates precede an audio callback.
    internal struct RailFrame
    {
        public struct Hit
        {
            public double Time;
            public float Strength;
        }

        public double Time;
        public int Generation;
        // A and B are the two fixed rails, regardless of travel direction.
        public Hit FrontLeftA, FrontLeftB, FrontRightA, FrontRightB;
        public Hit RearLeftA, RearLeftB, RearRightA, RearRightB;

        public void Add(RailPulse pulse, double when)
        {
            var hit = new Hit { Time = when, Strength = pulse.Strength };
            switch (2 * pulse.Wheel + (pulse.Side > 0 ? 1 : 0))
            {
                case 0: FrontLeftA = hit; break;
                case 1: FrontLeftB = hit; break;
                case 2: FrontRightA = hit; break;
                case 3: FrontRightB = hit; break;
                case 4: RearLeftA = hit; break;
                case 5: RearLeftB = hit; break;
                case 6: RearRightA = hit; break;
                case 7: RearRightB = hit; break;
            }
        }
    }

    // Main thread only. Match DriveModel.ReadRoad's wheel centres, including
    // the yaw and axle offsets, independently of camera position or view.
    internal sealed class WheelRails
    {
        readonly RailCrossings track;
        readonly float[] x = new float[4], z = new float[4];
        RailFrame frame;

        public WheelRails(RailCrossings track) { this.track = track; }

        public RailFrame Step(DriveModel car, float dt, bool silent)
        {
            bool reset = silent || car == null || !(dt > 0 && dt <= RailCrossings.MaxDelta);
            if (reset)
            {
                track.Reset();
                frame = new RailFrame { Generation = unchecked(frame.Generation + 1) };
                if (car == null) return frame;
            }
            float yaw = car.Yaw * (PI / 180), s = Sin(yaw), c = Cos(yaw);
            for (int w = 0; w < 4; w++)
            {
                float side = (w & 1) == 0 ? -DriveModel.Track : DriveModel.Track;
                float end = w < 2 ? DriveModel.Axle : -DriveModel.Axle;
                x[w] = car.X + side * c + end * s;
                z[w] = car.Z - side * s + end * c;
            }
            // A zero-step publication (arrival, recovery or resume) primes
            // the new pose, including jumps shorter than the detector limit.
            int count = track.Step(reset ? RailCrossings.MaxDelta : dt, x, z, 4);
            if (reset) return frame;
            frame.Time += dt;
            for (int i = 0; i < count; i++)
            {
                var pulse = track[i];
                if (!(pulse.Strength > .04f)) continue;
                // Recover the sub-frame time, even across both rails in one
                // step. Hysteresis can confirm a crossing one update late.
                float past = Abs(track.Lateral(pulse.Wheel) - pulse.Side * RailCrossings.HalfGauge);
                float age = Min(dt * .9999f, past / pulse.CrossSpeed);
                frame.Add(pulse, frame.Time - age);
            }
            return frame;
        }
    }

    internal sealed partial class DriveSynth
    {
        struct RailVoice
        {
            public Shot Sound;
            public int Delay;
        }

        readonly RailVoice[] railVoices = new RailVoice[8];
        double railTime;
        int railGeneration, railTail;

        void Crossings(in RailFrame frame, bool muted)
        {
            if (frame.Generation != railGeneration || muted)
            {
                railGeneration = frame.Generation;
                railTime = 0;
                // Cancel delayed attacks, let any audible decay finish.
                if (railTail > 0)
                    for (int i = 0; i < railVoices.Length; i++)
                        if (railVoices[i].Delay >= 0) railVoices[i] = default;
            }
            if (!muted && frame.Time > railTime)
            {
                // Preserve intervals between crossings instead of quantizing
                // both wheels or both rails to the start of the buffer.
                double start = Math.Max(railTime, frame.Time - .1);
                Strike(0, frame.FrontLeftA, start);
                Strike(1, frame.FrontLeftB, start);
                Strike(2, frame.FrontRightA, start);
                Strike(3, frame.FrontRightB, start);
                Strike(4, frame.RearLeftA, start);
                Strike(5, frame.RearLeftB, start);
                Strike(6, frame.RearRightA, start);
                Strike(7, frame.RearRightB, start);
            }
            railTime = frame.Time;
        }

        void Strike(int slot, RailFrame.Hit hit, double start)
        {
            // Avoid replaying an old hit after an audio device stall.
            if (hit.Time <= railTime || hit.Time < start - .04) return;
            int delay = Math.Max(0, (int)Math.Round((hit.Time - start) * sampleRate));
            float pitch = (slot < 4 ? 1.03f : .91f) + .022f * (slot & 3);
            float gain = (slot < 4 ? .092f : .082f) * Sqrt(hit.Strength);
            railVoices[slot].Delay = delay;
            railVoices[slot].Sound.Play(bank.Rail, gain, pitch);
            railTail = Math.Max(railTail, delay + (int)(bank.Rail.Length / (oneShotRate * pitch)) + 2);
        }

        void MixRails(ref float l, ref float r)
        {
            railTail--;
            for (int i = 0; i < railVoices.Length; i++)
            {
                if (railVoices[i].Delay-- > 0) continue;
                float v = railVoices[i].Sound.PlayNext(oneShotRate) * roadMix.Value;
                float pan = (i & 2) == 0 ? -.38f : .38f;
                l += v * (1 - pan);
                r += v * (1 + pan);
            }
        }
    }
}
