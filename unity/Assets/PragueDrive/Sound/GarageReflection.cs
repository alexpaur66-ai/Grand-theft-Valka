using System;
using System.Numerics;

namespace PragueDrive
{
    internal struct GarageFrame
    {
        internal float Listener, Motor, Doors, Across;
        internal bool Blocked;
    }

    internal sealed partial class DriveSynth
    {
        // A short set of reflected paths for the concrete bay. The send
        // contains only the nearby player sources, before their bus faders.
        sealed class GarageRoom
        {
            readonly int rate, ceiling, nearWall, farWall, back, second, scatter, last;
            StereoLine motor, local;
            MixRamp listener, motorCover, doorCover, across;
            int next, written;
            public bool Active { get; private set; }

            public GarageRoom(int sampleRate, float dt)
            {
                rate = sampleRate;
                ceiling = Samples(.0062f);
                nearWall = Samples(.0107f);
                farWall = Samples(.0139f);
                back = Samples(.0228f);
                second = Samples(.0351f);
                scatter = Samples(.0535f);
                last = Samples(.0712f);
                motor = new StereoLine(last + 1, dt, 86, 2400);
                local = new StereoLine(last + 1, dt, 105, 3400);
            }

            int Samples(float seconds) => Math.Max(1, (int)Math.Round(seconds * rate));

            public void Follow(in GarageFrame frame, bool reset)
            {
                if (reset || frame.Blocked) Clear();
                if (frame.Blocked) return;
                float target = Cover(frame.Listener);
                if (!Active && target == 0) return;
                // A first attack still takes the physical delay even when
                // initialized at a stable pose. Later moves fade samplewise.
                listener.Set(target, rate, !Active);
                motorCover.Set(Cover(frame.Motor), rate, !Active);
                doorCover.Set(Cover(frame.Doors), rate, !Active);
                across.Set(float.IsFinite(frame.Across) ? Math.Clamp(frame.Across, -1, 1) : 0, rate, !Active);
                Active = true;
            }

            static float Cover(float value) => value > 0 ? Math.Min(1, value) : 0;

            public void Clear()
            {
                if (!Active) return;
                // Invalidating the history keeps the reset cost constant, even
                // on high-rate devices. No taps can reach the old samples.
                next = written = 0;
                listener = motorCover = doorCover = across = default;
                motor.Reset();
                local.Reset();
                Active = false;
            }

            public void Mix(Vector2 powertrain, Vector2 shoes, Vector2 doors, float cabin,
                            float engineGain, float ambientGain, ref float l, ref float r)
            {
                float depth = listener.Next();
                if (depth == 0)
                {
                    Clear();
                    return;
                }

                motor.Push(next, powertrain * motorCover.Next());
                local.Push(next, shoes + doors * doorCover.Next());
                float side = .5f + .5f * across.Next();
                var wet = Bounce(in motor, side) * (.55f * engineGain) + Bounce(in local, side) * (1.10f * ambientGain);
                float returnLevel = depth * (1 - .60f * cabin);
                l += returnLevel * wet.X;
                r += returnLevel * wet.Y;
                if (++next > last) next = 0;
                if (written < last) written++;
            }

            Vector2 Bounce(in StereoLine line, float side)
            {
                var a = Tap(in line, nearWall);
                var b = Tap(in line, farWall);
                // Facing out or turning to face the back swaps the leading
                // wall arrival. Cross-feed leaves both sides audible in mono.
                var close = new Vector2(.74f * a.X + .26f * a.Y, .74f * b.Y + .26f * b.X);
                var reverse = new Vector2(.74f * b.X + .26f * b.Y, .74f * a.Y + .26f * a.X);
                var reflected = .20f * Vector2.Lerp(reverse, close, side);
                reflected += .11f * Tap(in line, ceiling) + .09f * Tap(in line, back);
                var diffuse = Tap(in line, second);
                reflected += .074f * new Vector2(diffuse.Y, diffuse.X);
                return reflected + .035f * Tap(in line, scatter) + .016f * Tap(in line, last);
            }

            Vector2 Tap(in StereoLine line, int delay)
            {
                if (written < delay) return default;
                int index = next - delay;
                return line.At(index < 0 ? index + last + 1 : index);
            }

            struct StereoLine
            {
                readonly Vector2[] samples;
                Filter highLeft, highRight, lowLeft, lowRight;

                public StereoLine(int length, float dt, float high, float low)
                {
                    samples = new Vector2[length];
                    highLeft = highRight = lowLeft = lowRight = default;
                    highLeft.Tune(high, dt);
                    highRight.Tune(high, dt);
                    lowLeft.Tune(low, dt);
                    lowRight.Tune(low, dt);
                }

                public void Push(int i, Vector2 stereo) =>
                    samples[i] = new Vector2(lowLeft.Low(highLeft.High(stereo.X)), lowRight.Low(highRight.High(stereo.Y)));
                public readonly Vector2 At(int i) => samples[i];

                public void Reset()
                {
                    highLeft.Reset();
                    highRight.Reset();
                    lowLeft.Reset();
                    lowRight.Reset();
                }
            }
        }
    }
}
