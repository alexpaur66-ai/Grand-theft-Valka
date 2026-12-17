using System;
using System.Threading;

namespace PragueDrive
{
    /// <summary>
    /// Where the listener hears a distant bell. Build it on the game thread
    /// and pass it to the audio thread by value, like TramDoorListener.
    /// </summary>
    internal readonly struct CityClockListener
    {
        /// <summary>
        /// Candidate anchor that exists in the game's assets today: midpoint
        /// of the two mapped spire centres of the Basilica of Saints Peter and
        /// Paul in Tools/Architecture/Horizon/VYSEHRAD.md (X, Z from the map).
        /// The bell height is not mapped; Y is an estimate halfway between the
        /// estimated base (32.35 m) and spire top (92.35 m) in that document.
        /// No game building near Anděl is a church or clock tower; the only
        /// place of worship there is the synagogue (OSM way 8111177).
        /// </summary>
        public const float VysehradX = 982.335f, VysehradY = 62.35f, VysehradZ = -842.76f;

        /// <summary>Distance in metres at which Level is 0.5.</summary>
        public const float Reference = 80f;
        /// <summary>Speed of sound used for <see cref="Delay"/>, m/s.</summary>
        public const float SoundSpeed = 343f;

        /// <summary>Linear distance and indoor level, 0 to 1.</summary>
        public readonly float Level;
        /// <summary>-1 left to +1 right.</summary>
        public readonly float Pan;
        /// <summary>Air and wall low-pass corner in Hz.</summary>
        public readonly float Corner;
        /// <summary>Spread of the paired bell modes, 0 (point) to 1.</summary>
        public readonly float Width;
        /// <summary>Travel time from the source in seconds. The caller may
        /// delay <see cref="CityClockSound.Strike"/> by this much.</summary>
        public readonly float Delay;
        /// <summary>Straight-line distance in metres.</summary>
        public readonly float Distance;

        CityClockListener(float level, float pan, float corner, float width, float delay, float distance)
        {
            Level = level;
            Pan = pan;
            Corner = corner;
            Width = width;
            Delay = delay;
            Distance = distance;
        }

        /// <summary>
        /// source: bell position. listener and right: the AudioListener
        /// position and right vector as already passed to DriveFrame.SetDistrict.
        /// indoor: 0 outside to 1 inside a closed room or the GT cabin.
        /// Non-finite input gives a silent listener.
        /// </summary>
        public static CityClockListener At(float sourceX, float sourceY, float sourceZ,
            float listenerX, float listenerY, float listenerZ,
            float rightX, float rightZ, float indoor = 0)
        {
            if (!(Finite(sourceX) && Finite(sourceY) && Finite(sourceZ) && Finite(listenerX)
                && Finite(listenerY) && Finite(listenerZ) && Finite(rightX) && Finite(rightZ)))
                return default;
            indoor = indoor >= 0 ? Math.Min(1, indoor) : 0;
            float dx = sourceX - listenerX, dy = sourceY - listenerY, dz = sourceZ - listenerZ;
            float d = MathF.Sqrt(dx * dx + dy * dy + dz * dz);
            float level = Reference / (Reference + d) * (1 - .8f * indoor);
            float side = (dx * rightX + dz * rightZ) / MathF.Sqrt(25 + dx * dx + dz * dz);
            float pan = Math.Clamp(.8f * side * (1 - .55f * indoor), -.8f, .8f);
            // Air absorption softens the clang with distance; a wall more so.
            float corner = 15000f / (1 + d / 260f) * (1 - .86f * indoor);
            // A near bell is wide; far away or indoors it narrows to a point.
            float width = (1 - indoor) * 60f / (60f + d);
            return new CityClockListener(level, pan, Math.Max(180, corner), width, d / SoundSpeed, d);
        }

        static bool Finite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
    }

    // A fictional two-stroke call over the valley. No dependency on wall
    // time or system timezone. Let the sound travel from the distant spires.
    internal struct CityClockScore
    {
        double seconds;
        bool secondTone;
        public uint Call { get; private set; }

        public uint Step(float dt, float delay)
        {
            if (!(dt > 0) || dt > .5f) return Call;
            seconds += dt;
            double arrival = 12 + (delay >= 0 && delay < 20 ? delay : 0);
            if (seconds >= arrival + (secondTone ? 2.45 : 0))
            {
                if (secondTone) seconds -= 180;
                secondTone = !secondTone;
                Call = unchecked(Call + 1);
            }
            return Call;
        }
    }

    /// <summary>
    /// An original procedural bronze chime: nine bell partials, each a pair of
    /// slightly detuned modes that beat gently, a short struck clang and a
    /// long hum tail. Call <see cref="Strike"/> from any thread; render with
    /// <see cref="Mix"/> on the audio thread. No allocation after construction.
    /// </summary>
    internal sealed class CityClockSound
    {
        // Partials relative to the strike note (an original tuning in the
        // usual minor-third bell family). Avoid the tram bell (573, 888, 892,
        // 1523, 2279 Hz in DriveWaves) and the tram door signal (1180 Hz).
        public const float Note = 262f;
        public static readonly float[] Ratios = { .5f, 1f, 1.19f, 1.5f, 2f, 2.5f, 2.66f, 4f, 5.33f };
        static readonly float[] Amounts = { .30f, .50f, .44f, .20f, .52f, .22f, .17f, .14f, .08f };
        // Decay time constants in seconds: the hum carries the tail.
        static readonly float[] Decays = { 15f, 8.5f, 6f, 4f, 3.4f, 2.1f, 1.8f, 1.1f, .7f };
        // Split of each mode pair in Hz: the beat rate of each partial.
        static readonly float[] Beats = { .31f, .47f, .83f, 1.1f, .62f, 1.7f, 1.3f, 2.3f, 2.9f };
        const int Modes = 18;
        /// <summary>Linear output peak of one strike at full level and gain 1, about -12 dBFS.</summary>
        public const float Loudness = .2f;

        readonly float rate, follow, hush, clangDecay;
        // Complex phasors: state (re, im) and per-sample rotation × decay.
        readonly double[] re = new double[Modes], im = new double[Modes];
        readonly double[] cr = new double[Modes], ci = new double[Modes];
        readonly float[] side = new float[Modes], strength = new float[Modes];
        float clang, band1, band2, lowL, lowR, level, pan, width, corner, fader, volume, pole;
        uint seed;
        bool active, held;
        // Reset and count share one atomic word so a block sees the calls
        // after the most recent reset, even when both arrive together.
        int pending;

        public CityClockSound(int sampleRate, uint variation = 0x2545F491u)
        {
            rate = Math.Max(8000, sampleRate);
            float dt = 1 / rate;
            follow = 1 - MathF.Exp(-dt / .03f);
            hush = 1 - MathF.Exp(-dt / .006f);
            clangDecay = MathF.Exp(-dt / .0045f);
            seed = variation == 0 ? 1u : variation;
            for (int p = 0; p < Ratios.Length; p++)
            {
                for (int k = 0; k < 2; k++)
                {
                    int m = 2 * p + k;
                    double hz = Note * Ratios[p] + (k == 0 ? -.5 : .5) * Beats[p];
                    hz = Math.Min(hz, .45 * rate);
                    double w = 2 * Math.PI * hz / rate;
                    double r = Math.Exp(-1.0 / (Decays[p] * (k == 0 ? 1 : .86) * rate));
                    cr[m] = r * Math.Cos(w);
                    ci[m] = r * Math.Sin(w);
                    // Pair members sit either side of the centre for width.
                    side[m] = k == 0 ? -1 : 1;
                    strength[m] = Amounts[p] * (k == 0 ? .56f : .44f);
                }
            }
            corner = 15000;
            pole = Pole(corner);
        }

        /// <summary>True while any mode is still sounding.</summary>
        public bool Sounding => active;

        /// <summary>Queue one strike. Thread safe; played at the start of the
        /// next Mix. Strikes queued while paused or muted are dropped.</summary>
        public void Strike() => Interlocked.Increment(ref pending);

        /// <summary>Silence everything at the next Mix, e.g. after a teleport,
        /// a district reload or leaving to the menu. Thread safe.</summary>
        public void Reset() => Interlocked.Exchange(ref pending, int.MinValue);

        /// <summary>
        /// Add the chime to an interleaved buffer. Channel 0 is left, 1 right;
        /// mono receives (left + right) / 2; extra channels are untouched.
        /// gain is the linear master × ambience gain. While paused the output
        /// fades within a few milliseconds and the ring holds its place.
        /// </summary>
        public void Mix(float[] data, int channels, in CityClockListener ears, float gain, bool paused = false)
        {
            if (data == null || channels < 1) return;
            MixInto(data, channels, ears, gain, paused);
        }

        internal void MixInto(Span<float> data, int channels, in CityClockListener ears, float gain, bool paused)
        {
            int events = Interlocked.Exchange(ref pending, 0);
            if (events < 0) Clear();
            int strikes = events & int.MaxValue;
            bool mute = !(gain > 0) || float.IsInfinity(gain);
            if (!paused && !mute && strikes > 0)
            {
                if (!active)
                {
                    // A fresh strike starts at the listener's place, not a fade.
                    level = ears.Level;
                    pan = ears.Pan;
                    width = ears.Width;
                    corner = ears.Corner > 0 ? ears.Corner : 180;
                    fader = Math.Min(gain, 2);
                }
                for (int s = 0; s < Math.Min(strikes, 4); s++) Excite();
            }
            if (mute)
            {
                // Muted: nothing heard and nothing kept to replay on unmute.
                if (active) Clear();
                return;
            }
            if (!active) return;
            held = paused;
            volume = Math.Min(gain, 2);
            float targetCorner = ears.Corner > 0 ? ears.Corner : 180;
            int frames = data.Length / channels;
            for (int f = 0, k = 0; f < frames; f++, k += channels)
            {
                Next(in ears, targetCorner, out float l, out float r);
                if (channels == 1) data[k] += .5f * (l + r);
                else
                {
                    data[k] += l;
                    data[k + 1] += r;
                }
            }
            if (!held) active = Energy() > 1e-9 || clang > 1e-6f;
        }

        void Next(in CityClockListener ears, float targetCorner, out float left, out float right)
        {
            level += follow * (ears.Level - level);
            pan += follow * (ears.Pan - pan);
            width += follow * (ears.Width - width);
            float target = held ? 0 : volume;
            fader += (held ? hush : follow) * (target - fader);
            if (held && fader < 1e-5f)
            {
                fader = 0;
                left = right = 0;
                return;
            }
            corner += follow * (targetCorner - corner);
            pole = Pole(corner);
            float a = 0, b = 0;
            if (!held)
            {
                for (int m = 0; m < Modes; m++)
                {
                    double x = re[m], y = im[m];
                    re[m] = x * cr[m] - y * ci[m];
                    im[m] = x * ci[m] + y * cr[m];
                    float v = (float)im[m];
                    if (side[m] < 0) a += v; else b += v;
                }
                // Struck clang: bright noise through two resonant one-poles.
                if (clang > 1e-6f)
                {
                    float noise = Noise() * clang;
                    band1 += .38f * (noise - band1);
                    band2 += .38f * (band1 - band2);
                    float bright = noise - band2;
                    a += .26f * bright;
                    b += .26f * bright;
                    clang *= clangDecay;
                }
            }
            // Width: pair members spread apart; at zero both reach both ears.
            float spread = .35f * width;
            float l = (.5f + spread) * a + (.5f - spread) * b;
            float r = (.5f - spread) * a + (.5f + spread) * b;
            lowL += pole * (l - lowL);
            lowR += pole * (r - lowR);
            float s = Loudness * level * fader;
            left = s * lowL * (1 - pan);
            right = s * lowR * (1 + pan);
        }

        float Pole(float hz) => 1 - MathF.Exp(-2 * MathF.PI * Math.Min(hz, .45f * rate) / rate);

        void Excite()
        {
            // Slight, deterministic variation between strikes.
            float force = .94f + .12f * (.5f * (Noise() + 1));
            // Adding to the real part starts each mode at its rest crossing
            // (output amount × r^n sin(nw)), so overlapping strikes superpose
            // like real impulse responses.
            for (int m = 0; m < Modes; m++) re[m] += force * strength[m];
            clang = Math.Min(1.5f, clang + force);
            active = true;
        }

        double Energy()
        {
            double e = 0;
            for (int m = 0; m < Modes; m++) e += re[m] * re[m] + im[m] * im[m];
            return e;
        }

        void Clear()
        {
            Array.Clear(re, 0, Modes);
            Array.Clear(im, 0, Modes);
            clang = band1 = band2 = lowL = lowR = fader = 0;
            active = held = false;
        }

        float Noise()
        {
            seed ^= seed << 13;
            seed ^= seed >> 17;
            seed ^= seed << 5;
            return (seed >> 8) * (2f / 16777216f) - 1;
        }
    }
}
