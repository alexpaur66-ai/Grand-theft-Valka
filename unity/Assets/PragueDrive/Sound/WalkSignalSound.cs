using System;
using System.Threading;
using PragueDrive.Signals;

// Tasks 284–286: an audible walk request at the Anděl south crossing.
//
// An original, dry mechanical tick from the two walk poles of the south
// crossing (AndelJunction.WalkPoles[2] and [3]). It mirrors the game's own
// walk lamp for that crossing: a slow tick while the lamp shows don't walk,
// a fast tick while it shows walk, and nothing during clearance, while the
// signals are off, while paused or out of range.
//
// The cadences (1.5 and 8 ticks a second) and the 450–550 Hz pitch band
// follow the Czech traffic-signs decree 294/2015 Sb., § 14, so the sound is
// recognisable to a Prague listener. It is game ambience that follows the
// game's invented signal plan. It is not an accessibility aid and must not
// be described to players as one.
namespace PragueDrive
{
    /// <summary>What the walk lamp of the south crossing is telling the street.</summary>
    internal enum WalkCue : byte { Silent, Wait, Walk }

    /// <summary>
    /// Game-thread record of the current cue and how long it has been showing
    /// on the simulation clock. Update once per frame after the controller
    /// has stepped, with the same dt.
    /// </summary>
    internal struct WalkCueTracker
    {
        public WalkCue Cue { get; private set; }
        /// <summary>Increments on every cue change and on <see cref="Reset"/>.</summary>
        public uint Epoch { get; private set; }
        /// <summary>Simulation seconds since the cue began (0 on the frame it changed).</summary>
        public double Since { get; private set; }

        public static WalkCue From(SignalController controller, int group)
        {
            if (controller == null || controller.Phase == CyclePhase.Off || group < 0) return WalkCue.Silent;
            switch (controller.Walk(group))
            {
                case WalkAspect.Walk: return WalkCue.Walk;
                case WalkAspect.DontWalk: return WalkCue.Wait;
                default: return WalkCue.Silent; // clearing: cut at once
            }
        }

        public void Update(WalkCue cue, float dt, bool paused)
        {
            if (cue != Cue)
            {
                Cue = cue;
                Since = 0;
                Epoch = unchecked(Epoch + 1);
                return;
            }
            if (!paused && dt > 0 && dt < 1) Since += dt;
        }

        /// <summary>District reset or teleport: start counting again.</summary>
        public void Reset()
        {
            Cue = WalkCue.Silent;
            Since = 0;
            Epoch = unchecked(Epoch + 1);
        }
    }

    /// <summary>
    /// Where the listener hears the two south-crossing poles. Built on the
    /// game thread, passed by value to the audio thread like CityClockListener.
    /// </summary>
    internal readonly struct WalkSignalListener
    {
        /// <summary>South crossing walk poles, AndelJunction.WalkPoles[2] and [3]
        /// (route frame metres, +X east, +Z north). The tick is placed at the pole.</summary>
        public const float EastX = -196.313f, EastZ = -38.166f, WestX = -212.459f, WestZ = -39.903f;
        /// <summary>Assumed ear-to-box height difference, metres (box ≤ 1.2 m, ear ~1.6 m).</summary>
        public const float Height = .6f;
        /// <summary>Distance in metres where a tick is at half its 0 m level.</summary>
        public const float Reference = 3f;
        /// <summary>Full inverse-distance level up to Fade; a smooth fade to exactly zero at Range.</summary>
        public const float Fade = 20f, Range = 30f;
        public const float SoundSpeed = 343f;

        public readonly WalkCue Cue;
        public readonly uint Epoch;
        public readonly float Since;
        public readonly float LevelEast, PanEast, DelayEast;
        public readonly float LevelWest, PanWest, DelayWest;
        /// <summary>One-pole low-pass corner, Hz (walls and car glass).</summary>
        public readonly float Corner;

        WalkSignalListener(WalkCue cue, uint epoch, float since, float le, float pe, float de,
                           float lw, float pw, float dw, float corner)
        {
            Cue = cue; Epoch = epoch; Since = since;
            LevelEast = le; PanEast = pe; DelayEast = de;
            LevelWest = lw; PanWest = pw; DelayWest = dw;
            Corner = corner;
        }

        /// <summary>True when something could be heard from this frame.</summary>
        public bool Audible => Cue != WalkCue.Silent && (LevelEast > 0 || LevelWest > 0);

        /// <summary>
        /// listener and right: AudioListener position and right vector (x, z).
        /// indoor: 0 outside to 1 inside a room, the GT cabin or the tram.
        /// Non-finite input gives a silent listener.
        /// </summary>
        public static WalkSignalListener At(in WalkCueTracker cue, float listenerX, float listenerZ,
                                            float rightX, float rightZ, float indoor = 0)
        {
            if (!(Finite(listenerX) && Finite(listenerZ) && Finite(rightX) && Finite(rightZ))) return default;
            indoor = indoor >= 0 ? Math.Min(1, indoor) : 0;
            float rl = MathF.Sqrt(rightX * rightX + rightZ * rightZ);
            if (rl > 1e-6f) { rightX /= rl; rightZ /= rl; } else { rightX = 1; rightZ = 0; }
            Pole(EastX - listenerX, EastZ - listenerZ, rightX, rightZ, indoor, out float le, out float pe, out float de);
            Pole(WestX - listenerX, WestZ - listenerZ, rightX, rightZ, indoor, out float lw, out float pw, out float dw);
            float corner = Math.Max(300f, 12000f * (1 - .9f * indoor));
            return new WalkSignalListener(cue.Cue, cue.Epoch, (float)cue.Since, le, pe, de, lw, pw, dw, corner);
        }

        /// <summary>Distance law alone, outside, for checks and tables.</summary>
        public static float LevelAt(float d)
        {
            if (!(d >= 0) || d >= Range) return 0;
            float level = Reference / (Reference + d);
            if (d > Fade)
            {
                float u = (Range - d) / (Range - Fade);
                level *= u * u * (3 - 2 * u);
            }
            return level;
        }

        static void Pole(float dx, float dz, float rx, float rz, float indoor,
                         out float level, out float pan, out float delay)
        {
            float flat = MathF.Sqrt(dx * dx + dz * dz);
            float d = MathF.Sqrt(flat * flat + Height * Height);
            level = LevelAt(d) * (1 - .85f * indoor);
            float side = (dx * rx + dz * rz) / MathF.Sqrt(1 + flat * flat);
            pan = Math.Clamp(.9f * side * (1 - .55f * indoor), -.9f, .9f);
            delay = d / SoundSpeed;
        }

        static bool Finite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
    }

    /// <summary>
    /// The tick: a relay-like click (a short noise burst) exciting three damped
    /// modes, the lowest inside 450–550 Hz. Two voices, one per pole, each with
    /// its own travel delay, so the far pole is heard a little later. Each tick
    /// latches the level and pan of its moment, so walking or a teleport cannot
    /// smear a tick already sounding. No allocation after construction.
    /// </summary>
    internal sealed class WalkSignalSound
    {
        /// <summary>Ticks per second. Decree 294/2015 Sb. § 14 (4) and (5).</summary>
        public const float WaitRate = 1.5f, WalkRate = 8f;
        /// <summary>Lowest mode, Hz; decree 294/2015 Sb. § 14 (2) gives 450–550 Hz.</summary>
        public const float Body = 505f;
        static readonly float[] Ratios = { 1f, 3.07f, 7.9f };
        static readonly float[] Amounts = { .55f, .30f, .22f };
        static readonly float[] Decays = { .009f, .004f, .0012f };
        const int ModeCount = 3;
        /// <summary>Linear peak scale at level 1, gain 1 (see the check for dBFS).</summary>
        public const float Loudness = .30f;

        readonly float rate;
        readonly float hush, cutDecay, burstDecay, walkShorten;
        readonly double[] cr = new double[ModeCount], ci = new double[ModeCount];
        readonly double[] crWalk = new double[ModeCount], ciWalk = new double[ModeCount];
        readonly Voice east, west;
        float fader, lowL, lowR;
        uint epoch;
        bool synchronised;
        WalkCue cue;
        long counter;
        bool cutting;
        int pending;

        sealed class Voice
        {
            public readonly double[] Re = new double[ModeCount], Im = new double[ModeCount];
            public long NextTick;
            public float Burst, Hp, GainL, GainR, Cut = 1;
            public uint Seed;
            public bool Active, Fading;
        }

        public WalkSignalSound(int sampleRate, uint seed = 0x6A09E667u)
        {
            rate = Math.Max(8000, sampleRate);
            float dt = 1 / rate;
            hush = 1 - MathF.Exp(-dt / .001f);
            cutDecay = MathF.Exp(-dt / .0004f);
            burstDecay = MathF.Exp(-dt / .0003f);
            walkShorten = .7f;
            for (int m = 0; m < ModeCount; m++)
            {
                double hz = Math.Min(Body * Ratios[m], .45 * rate);
                double w = 2 * Math.PI * hz / rate;
                double r = Math.Exp(-1.0 / (Decays[m] * rate));
                double rw = Math.Exp(-1.0 / (Decays[m] * walkShorten * rate));
                cr[m] = r * Math.Cos(w); ci[m] = r * Math.Sin(w);
                crWalk[m] = rw * Math.Cos(w); ciWalk[m] = rw * Math.Sin(w);
            }
            uint s = seed == 0 ? 1u : seed;
            east = new Voice { Seed = s };
            west = new Voice { Seed = s * 747796405u + 2891336453u | 1u };
        }

        /// <summary>Ticks started since construction (both poles), for checks.</summary>
        public int Ticks { get; private set; }

        /// <summary>True while a tick is still ringing.</summary>
        public bool Sounding => east.Active || west.Active;

        /// <summary>Silence at the next Mix (teleport, district reset, menu). Thread safe.</summary>
        public void Reset() => Interlocked.Exchange(ref pending, 1);

        public void Mix(float[] data, int channels, in WalkSignalListener ears, float gain, bool paused = false)
        {
            if (data == null || channels < 1) return;
            MixInto(data, channels, ears, gain, paused);
        }

        /// <summary>
        /// Add the ticks to an interleaved buffer. Channel 0 left, 1 right; mono
        /// gets (left + right) / 2; extra channels are untouched. gain is the
        /// linear master × ambience gain. Writes nothing while silent.
        /// </summary>
        internal void MixInto(Span<float> data, int channels, in WalkSignalListener ears, float gain, bool paused)
        {
            if (Interlocked.Exchange(ref pending, 0) != 0)
            {
                Clear();
                synchronised = false;
            }
            if (!(gain > 0) || float.IsInfinity(gain))
            {
                // A muted bus can span several beats of an unchanged lamp.
                // Drop the filter tail, then rejoin on the live controller clock.
                if (synchronised) Clear();
                synchronised = false;
                return;
            }
            if (!synchronised || ears.Epoch != epoch)
            {
                // A new cue: Walk or Wait start on their own clock; Silent cuts.
                synchronised = true;
                epoch = ears.Epoch;
                cue = ears.Cue;
                cutting = cue == WalkCue.Silent;
                // A tick of the old meaning is cut, so the change is crisp.
                east.Fading = east.Active;
                west.Fading = west.Active;
                if (!cutting)
                {
                    counter = (long)Math.Round(Math.Max(0, ears.Since) * rate);
                    Schedule(east, ears.DelayEast);
                    Schedule(west, ears.DelayWest);
                }
            }
            bool quiet = !Sounding && lowL == 0 && lowR == 0;
            if (quiet && (paused || cue == WalkCue.Silent)) return;
            if (!paused && quiet && !ears.Audible) { if (cue != WalkCue.Silent) Advance(data.Length / channels, ears); return; }
            float volume = Math.Min(gain, 2);
            float pole = 1 - MathF.Exp(-2 * MathF.PI * Math.Min(ears.Corner > 0 ? ears.Corner : 300, .45f * rate) / rate);
            double period = rate / (cue == WalkCue.Walk ? WalkRate : WaitRate);
            int frames = data.Length / channels;
            bool walk = cue == WalkCue.Walk;
            for (int f = 0, k = 0; f < frames; f++, k += channels)
            {
                fader += (paused ? hush : 1f) * ((paused ? 0 : volume) - fader);
                if (!paused && !cutting && cue != WalkCue.Silent)
                {
                    Due(east, ears.LevelEast, ears.PanEast, ears.DelayEast, period, walk);
                    Due(west, ears.LevelWest, ears.PanWest, ears.DelayWest, period, walk);
                    ++counter;
                }
                float l = 0, r = 0;
                Ring(east, walk, ref l, ref r);
                Ring(west, walk, ref l, ref r);
                lowL += pole * (l - lowL);
                lowR += pole * (r - lowR);
                if (paused && fader < 1e-5f) { Clear(); continue; }
                if (!east.Active && !west.Active && Math.Abs(lowL) < 1e-7f && Math.Abs(lowR) < 1e-7f) lowL = lowR = 0;
                float s = Loudness * fader;
                float outL = s * lowL, outR = s * lowR;
                if (channels == 1) data[k] += .5f * (outL + outR);
                else { data[k] += outL; data[k + 1] += outR; }
            }
        }

        // Keep the cadence moving while nothing is heard, so walking into range
        // lands on the same beat as the lamp.
        void Advance(int frames, in WalkSignalListener ears)
        {
            double period = rate / (cue == WalkCue.Walk ? WalkRate : WaitRate);
            counter += frames;
            Catch(east, ears.DelayEast, period);
            Catch(west, ears.DelayWest, period);
        }

        void Schedule(Voice v, float delay)
        {
            double period = rate / (cue == WalkCue.Walk ? WalkRate : WaitRate);
            double d = delay * rate;
            // First tick at the cue start (plus travel); skip any already past.
            long n = (long)Math.Ceiling((counter - d) / period - 1e-9);
            v.NextTick = Math.Max(0, n);
        }

        void Catch(Voice v, float delay, double period)
        {
            double d = delay * rate;
            long n = (long)Math.Ceiling((counter - d) / period - 1e-9);
            if (n > v.NextTick) v.NextTick = n;
        }

        void Due(Voice v, float level, float pan, float delay, double period, bool walk)
        {
            double at = v.NextTick * period + delay * rate;
            if (counter < at) return;
            // Listener moved far enough to skip whole beats: do not burst.
            if (counter - at >= period) { Catch(v, delay, period); return; }
            ++v.NextTick;
            if (!(level > 0)) return;
            if (v.Fading) Silence(v);
            float force = level * (.95f + .1f * Unit(ref v.Seed)) * (walk ? .9f : 1f);
            double a = .25 * Math.PI * (pan + 1);
            v.GainL = (float)Math.Cos(a);
            v.GainR = (float)Math.Sin(a);
            for (int m = 0; m < ModeCount; m++) v.Re[m] += force * Amounts[m];
            v.Burst = Math.Min(2f, v.Burst + force);
            v.Cut = 1;
            v.Active = true;
            ++Ticks;
        }

        void Ring(Voice v, bool walk, ref float l, ref float r)
        {
            if (!v.Active) return;
            var rr = walk ? crWalk : cr;
            var ri = walk ? ciWalk : ci;
            float sum = 0;
            double energy = 0;
            for (int m = 0; m < ModeCount; m++)
            {
                double x = v.Re[m], y = v.Im[m];
                v.Re[m] = x * rr[m] - y * ri[m];
                v.Im[m] = x * ri[m] + y * rr[m];
                sum += (float)v.Im[m];
                energy += v.Re[m] * v.Re[m] + v.Im[m] * v.Im[m];
            }
            if (v.Burst > 1e-6f)
            {
                float n = Unit(ref v.Seed) * 2 - 1;
                float x = n * v.Burst;
                v.Hp += .5f * (x - v.Hp);
                sum += .35f * (x - v.Hp);
                v.Burst *= burstDecay;
            }
            if (cutting || v.Fading)
            {
                v.Cut *= cutDecay;
                if (v.Cut < 1e-4f) { Silence(v); return; }
            }
            sum *= v.Cut;
            l += sum * v.GainL;
            r += sum * v.GainR;
            if (energy < 1e-12 && v.Burst < 1e-6f) Silence(v);
        }

        static void Silence(Voice v)
        {
            Array.Clear(v.Re, 0, ModeCount);
            Array.Clear(v.Im, 0, ModeCount);
            v.Burst = v.Hp = 0;
            v.Cut = 1;
            v.Active = v.Fading = false;
        }

        void Clear()
        {
            Silence(east);
            Silence(west);
            fader = lowL = lowR = 0;
        }

        static float Unit(ref uint s)
        {
            s ^= s << 13; s ^= s >> 17; s ^= s << 5;
            return (s >> 8) * (1f / 16777216f);
        }
    }
}
