using System;

namespace PragueDrive
{
    /// <summary>
    /// Where the listener hears the three right-hand doorways of the street
    /// tram. Build it on the game thread from <see cref="StreetTram"/> state and
    /// pass it to the audio thread by value, for example inside DriveFrame.
    /// </summary>
    internal readonly struct TramDoorListener
    {
        // Doorway centres in the tram's local frame, from the leaf placement
        // in StreetTram.Place: leaves at local x 1.243 m, doorways at local z
        // -5.4, 0 and +5.4 m from the bogie midpoint. Range is a design value.
        const float Side = 1.243f, Pitch = 5.4f, Range = 40f;

        /// <summary>StreetTram.Doors, 0 closed to 1 fully open.</summary>
        public readonly float Doors;
        /// <summary>Summed doorway level, 0 to about 1.7 beside a doorway.</summary>
        public readonly float Level;
        /// <summary>-1 left to +1 right, weighted over the doorways.</summary>
        public readonly float Pan;
        /// <summary>Listener position, used to detect travel.</summary>
        public readonly float X, Z;

        TramDoorListener(float doors, float level, float pan, float x, float z)
        {
            Doors = doors;
            Level = level;
            Pan = pan;
            X = x;
            Z = z;
        }

        /// <summary>
        /// tramX, tramZ: StreetTram.X and Z. headingS, headingC: sine and cosine
        /// of the coach yaw, clockwise from +Z (StreetTram.Boxes[0].S and .C).
        /// listener and right: the AudioListener position and right vector,
        /// as already passed to DriveFrame.SetDistrict.
        /// </summary>
        public static TramDoorListener At(float doors, float tramX, float tramZ,
            float headingS, float headingC, float listenerX, float listenerZ,
            float rightX, float rightZ)
        {
            if (!(doors >= 0)) doors = 0;
            doors = Math.Min(1, doors);
            if (!(Finite(tramX) && Finite(tramZ) && Finite(headingS) && Finite(headingC)
                && Finite(listenerX) && Finite(listenerZ) && Finite(rightX) && Finite(rightZ)))
                return new TramDoorListener(doors, 0, 0, float.NaN, float.NaN);
            float level = 0, pan = 0;
            for (int i = -1; i <= 1; ++i)
            {
                float x = tramX + headingC * Side + headingS * Pitch * i;
                float z = tramZ - headingS * Side + headingC * Pitch * i;
                float dx = x - listenerX, dz = z - listenerZ, d2 = dx * dx + dz * dz;
                if (!(d2 < Range * Range)) continue;
                float edge = 1 - d2 / (Range * Range);
                float weight = edge * edge / MathF.Sqrt(1 + d2 / 9);
                level += weight;
                pan += weight * Math.Clamp((dx * rightX + dz * rightZ) / MathF.Sqrt(2 + d2), -1, 1);
            }
            pan = level > 0 ? .75f * pan / level : 0;
            return new TramDoorListener(doors, level, pan, listenerX, listenerZ);
        }

        static bool Finite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
    }

    /// <summary>
    /// Original procedural sounds for the tram doors: a geared door motor
    /// while the leaves move, an unlatch and a latch, a short rattle as the
    /// leaves and step reach their open stop, and a three-pulse departure
    /// signal as the doors start to close. Every event is derived from the
    /// door position alone, so it follows StreetTram's dwell exactly.
    /// Render on the audio thread. No allocation after construction.
    /// </summary>
    internal sealed class TramDoorSound
    {
        enum Phase : byte { Closed, Opening, Open, Closing }

        // Two-pole resonator: impulse response r^n sin((n+1)w), scaled to unit peak.
        struct Ring
        {
            float a1, a2, norm, y1, y2;

            public void Tune(float hz, float decaySeconds, float rate)
            {
                float w = 2 * MathF.PI * Math.Min(hz, .45f * rate) / rate;
                float r = MathF.Exp(-1 / (decaySeconds * rate));
                a1 = 2 * r * MathF.Cos(w);
                a2 = r * r;
                norm = MathF.Sin(w);
                y1 = y2 = 0;
            }

            public float Next(float x)
            {
                float y = a1 * y1 - a2 * y2 + norm * x;
                y2 = y1;
                y1 = y;
                return y;
            }

            public bool Quiet => Math.Abs(y1) < 1e-5f && Math.Abs(y2) < 1e-5f;
            public void Reset() { y1 = y2 = 0; }
        }

        readonly float rate, dt, follow, glide, fade, hush, clickDecay, tickDecay, motorFade, grain;
        uint seed;
        Phase phase;
        bool primed, active;
        float doors, motor, motorDirection, level, pan, gain, lastX, lastZ;
        double motorPhase, wobblePhase, signalPhase;

        // Impact voices: excitation envelopes decay each sample.
        float latchBurst, latchKick, rattleBurst;
        int rattleLeft, rattleWait;
        float rattleStrength;
        int signalSample;
        readonly int signalLength, pulse, gap;
        Ring latchHigh, latchLow, latchBody, tickHigh, tickLow, motorCase, guide, step;

        public TramDoorSound(int sampleRate, uint seed = 0x9E3779B9u)
        {
            this.seed = seed;
            rate = Math.Max(8000, sampleRate);
            dt = 1 / rate;
            follow = 1 - MathF.Exp(-dt / .025f);
            glide = 1 - MathF.Exp(-dt / .02f);
            fade = 1 - MathF.Exp(-dt / .012f);
            hush = 1 - MathF.Exp(-dt / .005f);
            clickDecay = MathF.Exp(-dt / .002f);
            tickDecay = MathF.Exp(-dt / .0015f);
            // Noise into a resonator gains energy with the sample count.
            motorFade = 1 - MathF.Exp(-dt / .0052f);
            grain = MathF.Sqrt(48000 / rate);
            pulse = (int)(.14f * rate);
            gap = (int)(.09f * rate);
            signalLength = 3 * pulse + 2 * gap;
            signalSample = signalLength;
            latchHigh.Tune(1350, .035f, rate);
            latchLow.Tune(2650, .02f, rate);
            latchBody.Tune(152, .07f, rate);
            tickHigh.Tune(3100, .012f, rate);
            tickLow.Tune(1880, .018f, rate);
            motorCase.Tune(880, .006f, rate);
            guide.Tune(428, .0045f, rate);
            step.Tune(196, .044f, rate);
        }

        /// <summary>True while any voice is sounding.</summary>
        public bool Sounding => active;

        /// <summary>
        /// Add the door sounds to an interleaved buffer. Channel 0 is left and
        /// channel 1 right; mono receives (left + right) / 2; extra channels
        /// are untouched. gain is the linear master × ambience gain, cabin
        /// is the GT cockpit damping from 0 (outside) to 1 (inside).
        /// </summary>
        public void Mix(float[] data, int channels, in TramDoorListener ears, float gain,
                        float cabin = 0, bool paused = false)
        {
            if (data == null || channels < 1 || !Listen(ears, gain, paused)) return;
            if (!(cabin >= 0)) cabin = 0;
            for (int k = 0; k <= data.Length - channels; k += channels)
            {
                if (!Next(Math.Min(1, cabin), out float l, out float r)) break;
                if (channels == 1) data[k] += .5f * (l + r);
                else
                {
                    data[k] += l;
                    data[k + 1] += r;
                }
            }
            EndBlock();
        }

        // DriveSynth calls this path directly, before the ambience fader,
        // limiter and master. No second output buffer is needed.
        TramDoorListener listener;
        bool held;
        float volume;

        internal bool Listen(in TramDoorListener ears, float gain, bool paused)
        {
            if (!(gain > 0) || float.IsInfinity(gain) || float.IsNaN(ears.Doors))
            {
                // Muted: keep following the doors so unmuting replays nothing.
                Silence(ears);
                return false;
            }
            if (!primed || Travelled(ears))
                Silence(ears);
            lastX = ears.X;
            lastZ = ears.Z;
            if (!active && (paused || ears.Level == 0 || (doors < 1e-6f && ears.Doors == 0)))
            {
                // Nothing audible: track the doors silently instead of rendering.
                Silence(ears);
                return false;
            }
            listener = ears;
            volume = Math.Min(gain, 2);
            held = paused;
            return true;
        }

        internal bool Next(float cabin, out float left, out float right)
        {
            float targetGain = held ? 0 : volume * (1 - .78f * cabin);
            if (!held) Advance(listener.Doors);
            level += glide * (listener.Level - level);
            pan += glide * (listener.Pan - pan);
            gain += (held ? hush : fade) * (targetGain - gain);
            float sound = Voices() * (level * gain);
            if (held && gain < 1e-3f)
            {
                ClearVoices();
                gain = left = right = 0;
                return false;
            }
            float p = pan * (1 - .22f * cabin);
            left = sound * (1 - p);
            right = sound * (1 + p);
            return true;
        }

        internal void EndBlock()
        {
            if (!held) active = Busy();
        }

        bool Travelled(in TramDoorListener ears)
        {
            if (float.IsNaN(ears.X) || float.IsNaN(lastX)) return !(float.IsNaN(ears.X) && float.IsNaN(lastX));
            float dx = ears.X - lastX, dz = ears.Z - lastZ;
            return dx * dx + dz * dz > 64;
        }

        // Follow the published door position without inventing events.
        internal void Silence(in TramDoorListener ears)
        {
            ClearVoices();
            doors = float.IsNaN(ears.Doors) ? 0 : ears.Doors;
            phase = PhaseOf(doors);
            level = ears.Level;
            pan = ears.Pan;
            gain = 0;
            lastX = ears.X;
            lastZ = ears.Z;
            primed = true;
        }

        // Resume mid-travel as moving, so the next stop still sounds but no
        // missed unlatch or signal is replayed.
        static Phase PhaseOf(float d) => d <= .03f ? Phase.Closed : d >= .985f ? Phase.Open : Phase.Opening;

        void ClearVoices()
        {
            motor = latchBurst = latchKick = rattleBurst = 0;
            rattleLeft = rattleWait = 0;
            signalSample = signalLength;
            latchHigh.Reset(); latchLow.Reset(); latchBody.Reset();
            tickHigh.Reset(); tickLow.Reset(); motorCase.Reset();
            guide.Reset(); step.Reset();
            active = false;
        }

        float Noise()
        {
            seed = seed * 1664525u + 1013904223u;
            return (int)seed * (1f / 2147483648f);
        }

        float Grain() => Noise() * grain;

        void Advance(float target)
        {
            // A jump larger than any frame step is a reset, not a door motion.
            if (Math.Abs(target - doors) > .5f)
            {
                ClearVoices();
                doors = target;
                phase = PhaseOf(doors);
                return;
            }
            float previous = doors;
            doors += follow * (target - doors);
            float speed = (doors - previous) * rate;
            motor += motorFade * (Math.Min(1, Math.Abs(speed) / 1.1f) - motor);
            if (Math.Abs(speed) > .02f) motorDirection = speed > 0 ? 1 : -1;
            if (motor < 1e-5f && Math.Abs(speed) < .002f) motor = 0;
            switch (phase)
            {
                case Phase.Closed when doors > .03f:
                    Latch(.55f);
                    phase = Phase.Opening;
                    break;
                case Phase.Opening when doors > .985f:
                    rattleLeft = 6;
                    rattleWait = 0;
                    rattleStrength = 1;
                    phase = Phase.Open;
                    break;
                case Phase.Opening when doors < .015f:
                case Phase.Closing when doors < .015f:
                    Latch(1);
                    phase = Phase.Closed;
                    break;
                case Phase.Open when doors < .975f:
                    signalSample = 0;
                    phase = Phase.Closing;
                    break;
                case Phase.Closing when doors > .985f:
                    phase = Phase.Open;
                    break;
            }
        }

        void Latch(float strength)
        {
            latchBurst = strength;
            latchKick = strength;
        }

        float Voices()
        {
            float output = 0;

            // Geared DC door motor: a low hum with a case resonance and
            // brush noise, slightly lower under the closing load.
            if (motor > 0)
            {
                float hz = (motorDirection < 0 ? 104 : 118) + 70 * motor;
                motorPhase += hz * dt;
                if (motorPhase >= 1) motorPhase -= 1;
                wobblePhase += 7.3 * dt;
                if (wobblePhase >= 1) wobblePhase -= 1;
                float a = (float)motorPhase * 2 * MathF.PI;
                float wobble = 1 + .12f * MathF.Sin((float)wobblePhase * 2 * MathF.PI);
                float hum = .55f * MathF.Sin(a) + .3f * MathF.Sin(2 * a) + .18f * MathF.Sin(5 * a);
                float brush = motorCase.Next(Grain() * .9f);
                // The lower roller and the gear case shake at different
                // frequencies. Friction builds near the ends of the run.
                float friction = guide.Next(Grain());
                float pressure = MathF.Abs(2 * doors - 1);
                output += .0052f * motor * wobble * (hum + .11f * brush)
                          + .00082f * motor * (.45f + pressure) * friction;
            }

            // Latch: short noise click into two metal modes and a body thump.
            if (latchBurst > 0 || latchKick > 0 || !latchHigh.Quiet || !latchLow.Quiet || !latchBody.Quiet)
            {
                float x = Grain() * latchBurst;
                latchBurst *= clickDecay;
                if (latchBurst < 1e-4f) latchBurst = 0;
                output += .003f * (latchHigh.Next(x) + .7f * latchLow.Next(x));
                output += .018f * latchBody.Next(latchKick);
                latchKick = 0;
            }

            // Step and leaves on their open stop: a few decaying ticks.
            if (rattleLeft > 0 && --rattleWait <= 0)
            {
                rattleBurst = rattleStrength;
                rattleStrength *= .62f;
                rattleWait = (int)(rate * (.022f + .013f * (1 + Noise())));
                --rattleLeft;
            }
            if (rattleBurst > 1e-4f || !tickHigh.Quiet || !tickLow.Quiet || !step.Quiet)
            {
                float x = Grain() * rattleBurst;
                rattleBurst *= tickDecay;
                if (rattleBurst < 1e-4f) rattleBurst = 0;
                // A hollow metal step under the two lighter contacts.
                output += .0018f * (tickHigh.Next(x) + .8f * tickLow.Next(x))
                          + .0021f * step.Next(x);
            }

            // Departure signal: three 140 ms pulses with 90 ms gaps.
            if (signalSample < signalLength)
            {
                // One continuous oscillator, gated, so every pulse starts cleanly.
                if (signalSample == 0) signalPhase = 0;
                signalPhase += 1180 * dt;
                if (signalPhase >= 1) signalPhase -= 1;
                int inPulse = signalSample % (pulse + gap);
                if (inPulse < pulse)
                {
                    float t = inPulse * dt, rest = (pulse - inPulse) * dt;
                    float env = Math.Min(1, Math.Min(t, rest) / .006f);
                    float a = (float)signalPhase * 2 * MathF.PI;
                    output += .0085f * env * (MathF.Sin(a) + .22f * MathF.Sin(3 * a));
                }
                ++signalSample;
            }
            return output;
        }

        bool Busy() => motor > 0 || latchBurst > 0 || rattleBurst > 0 || rattleLeft > 0
            || signalSample < signalLength || !latchHigh.Quiet || !latchLow.Quiet
            || !latchBody.Quiet || !tickHigh.Quiet || !tickLow.Quiet || !step.Quiet;
    }
}
