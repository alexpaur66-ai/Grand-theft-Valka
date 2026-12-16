using System;

namespace PragueDrive
{
    internal enum MixBus { Master, Engine, Road, Ambience, Radio }

    // Store the cut from full volume so default (including a fresh audio
    // mailbox) is exactly the original mix. Only the game thread edits it.
    internal readonly struct MixLevels
    {
        readonly byte master, engine, road, ambience, radio;

        MixLevels(byte master, byte engine, byte road, byte ambience, byte radio)
        {
            this.master = master;
            this.engine = engine;
            this.road = road;
            this.ambience = ambience;
            this.radio = radio;
        }

        public int this[MixBus bus] => bus switch {
            MixBus.Master => 100 - master,
            MixBus.Engine => 100 - engine,
            MixBus.Road => 100 - road,
            MixBus.Ambience => 100 - ambience,
            MixBus.Radio => 100 - radio,
            _ => throw new ArgumentOutOfRangeException(nameof(bus))
        };

        public MixLevels With(MixBus bus, int percent)
        {
            byte cut = (byte)(100 - Math.Max(0, Math.Min(100, percent)));
            return bus switch {
                MixBus.Master => new MixLevels(cut, engine, road, ambience, radio),
                MixBus.Engine => new MixLevels(master, cut, road, ambience, radio),
                MixBus.Road => new MixLevels(master, engine, cut, ambience, radio),
                MixBus.Ambience => new MixLevels(master, engine, road, cut, radio),
                MixBus.Radio => new MixLevels(master, engine, road, ambience, cut),
                _ => throw new ArgumentOutOfRangeException(nameof(bus))
            };
        }

        // Same taper as the existing drive volume. No control boosts peaks.
        public float Gain(MixBus bus)
        {
            float value = this[bus] / 100f;
            return value * MathF.Sqrt(value);
        }
    }

    // Owned by the audio thread. A new target starts at the current sample
    // even if the previous fade is still in flight. Repeated publications
    // of the same target never restart the fade.
    internal struct MixRamp
    {
        public float Value { get; private set; }
        float target;
        int remaining;

        public void Set(float gain, int sampleRate, bool silent)
        {
            if (silent)
            {
                Value = target = gain;
                remaining = 0;
            }
            else if (gain != target)
            {
                target = gain;
                remaining = Math.Max(1, (int)(sampleRate * .026f));
            }
        }

        public float Next()
        {
            if (remaining > 0)
            {
                Value += (target - Value) / remaining;
                if (--remaining == 0) Value = target;
            }
            return Value;
        }
    }
}
