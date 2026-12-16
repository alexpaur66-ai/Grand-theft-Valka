using System;

namespace PragueDrive
{
    /// <summary>
    /// Playback clock for a fixed radio playlist. It knows track durations only: it decodes nothing, loads nothing
    /// and calls no Unity audio. The caller feeds it frame time and reads back the track index, the local elapsed
    /// time in that track and a gain from 0 to 1 to apply to its own audio source.
    /// Memory is fixed at construction, so stepping never allocates.
    /// Time advances only while <see cref="Playing"/>. Gain eases in and out on stop, resume, <see cref="Next"/>
    /// and the natural end of a track. Pausing or stopping freezes the position at once while gain eases to zero.
    /// If a track ends while a <see cref="Next"/> fade is under way, the natural change happens first and the
    /// pending skip is then applied on top of it.
    /// </summary>
    public sealed class RadioClock
    {
        public const int MaxTracks = 256;
        public const float MaxStep = 3600f;        // longer frames are treated as this long
        public const float DefaultFadeSeconds = .75f;

        readonly double[] durations;
        readonly double total;
        readonly float fade;
        double elapsed;
        float slew;                                // 0..1 ease amount for stop, pause and skip
        int skips;                                 // pending Next presses, applied when silent

        public RadioClock(float[] trackSeconds, bool startEnabled = false, float fadeSeconds = DefaultFadeSeconds)
        {
            if (trackSeconds == null) throw new ArgumentNullException(nameof(trackSeconds));
            if (trackSeconds.Length == 0 || trackSeconds.Length > MaxTracks)
                throw new ArgumentException("Playlist must hold 1 to " + MaxTracks + " tracks.", nameof(trackSeconds));
            if (float.IsNaN(fadeSeconds) || float.IsInfinity(fadeSeconds) || fadeSeconds < 0f || fadeSeconds > 60f)
                throw new ArgumentOutOfRangeException(nameof(fadeSeconds));
            durations = new double[trackSeconds.Length];
            for (int i = 0; i < trackSeconds.Length; ++i)
            {
                float d = trackSeconds[i];
                if (float.IsNaN(d) || float.IsInfinity(d) || d <= 0f || d > 86400f)
                    throw new ArgumentException("Track " + i + " has an invalid duration.", nameof(trackSeconds));
                durations[i] = d;
                total += d;
            }
            fade = fadeSeconds;
            Enabled = startEnabled;
            slew = startEnabled ? 1f : 0f;
            UpdateGain();
        }

        public int TrackCount => durations.Length;
        public int TrackIndex { get; private set; }
        /// <summary>Seconds into the current track.</summary>
        public float Elapsed => (float)elapsed;
        public float TrackDuration => (float)durations[TrackIndex];
        public bool Enabled { get; private set; }
        public bool Paused { get; private set; }
        /// <summary>True while the position moves.</summary>
        public bool Playing => Enabled && !Paused;
        /// <summary>0 to 1 volume factor for the caller's audio source.</summary>
        public float Gain { get; private set; }
        /// <summary>True while any sound should still be heard, including a fade-out tail.</summary>
        public bool Audible => Gain > 0f;
        /// <summary>Counts track changes; wraps harmlessly. Compare with the last seen value to switch clips.</summary>
        public int ChangeCount { get; private set; }

        public void SetEnabled(bool on) => Enabled = on;
        public void Toggle() => Enabled = !Enabled;
        public void SetPaused(bool paused) => Paused = paused;

        /// <summary>Go to the next track, wrapping after the last. Eases out first when sound is audible.</summary>
        public void Next()
        {
            if (slew <= 0f) { Advance(1); return; }
            if (skips < durations.Length) ++skips;      // more than a lap adds nothing
        }

        public void Reset(bool enabled = false)
        {
            TrackIndex = 0; elapsed = 0; skips = 0;
            Enabled = enabled; Paused = false;
            slew = enabled ? 1f : 0f;
            ++ChangeCount;
            UpdateGain();
        }

        /// <summary>Advance by one frame. Non-finite or non-positive steps are ignored.</summary>
        public void Step(float dt)
        {
            if (float.IsNaN(dt) || dt <= 0f) return;
            if (dt > MaxStep) dt = MaxStep;

            bool active = Enabled && !Paused && skips == 0;
            if (fade <= 0f) slew = active ? 1f : 0f;
            else slew = Math.Min(1f, Math.Max(0f, slew + (active ? dt : -dt) / fade));

            if (Playing) Move(dt);
            if (skips != 0 && slew <= 0f) { int n = skips; skips = 0; Advance(n); }
            UpdateGain();
        }

        void Move(double dt)
        {
            elapsed += dt;
            if (elapsed < durations[TrackIndex]) return;
            elapsed -= durations[TrackIndex];
            // Whole laps change nothing but the number of change events, so drop them.
            if (elapsed >= total) elapsed %= total;
            int index = (TrackIndex + 1) % durations.Length;
            ++ChangeCount;
            while (elapsed >= durations[index])
            {
                elapsed -= durations[index];
                index = (index + 1) % durations.Length;
                ++ChangeCount;
            }
            TrackIndex = index;
        }

        void Advance(int count)
        {
            TrackIndex = (TrackIndex + count) % durations.Length;
            elapsed = 0;
            ++ChangeCount;
        }

        void UpdateGain()
        {
            double length = durations[TrackIndex];
            double edge = Math.Min(fade, length * .5);
            double boundary = 1;
            if (edge > 0)
                boundary = Math.Min(1, Math.Min(elapsed / edge, (length - elapsed) / edge));
            Gain = (float)(Smooth(slew) * Smooth(boundary));
        }

        static double Smooth(double t)
        {
            t = t < 0 ? 0 : t > 1 ? 1 : t;
            return t * t * (3 - 2 * t);
        }
    }
}
