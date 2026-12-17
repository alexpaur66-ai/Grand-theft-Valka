using System;
using UnityEngine;

namespace PragueDrive
{
    /// <summary>Attach to a dedicated child of PragueGame on the first power press.</summary>
    [RequireComponent(typeof(AudioSource), typeof(AudioLowPassFilter))]
    [DisallowMultipleComponent]
    public sealed class CarRadio : MonoBehaviour
    {
        const float Fade = .24f;
        static readonly (string Path, string Name)[] Songs = {
            ("Radio/01-blue-hour-on-kampa", "Blue Hour on Kampa"),
            ("Radio/02-last-tram-home", "Last Tram Home"),
            ("Radio/03-silver-on-the-vltava", "Silver on the Vltava"),
            ("Radio/04-radlice-redline", "Radlice Redline"),
            ("Radio/05-night-on-the-valley", "Night on the Valley")
        };

        readonly AudioClip[] clips = new AudioClip[Songs.Length];
        ResourceRequest[] requests;
        RadioClock clock;
        AudioSource source;
        AudioLowPassFilter filter;
        bool paused, unfocused, muted, starting;
        float outside, attenuation, muffle, waiting, unmute = 1;
        int skips;
        double previous;
        float radioGain = 1;
        volatile float outputGain = 1;
        volatile int sampleRate, stream;
        // Only the audio callback touches this ramp and its stream ID.
        MixRamp output;
        int playing;

        internal bool Powered { get; private set; }
        internal bool Failed { get; private set; }
        internal bool Loading => Powered && !Failed && (clock == null || starting);
        public static int TrackCount => Songs.Length;
        public static string ResourcePath(int index) => Songs[index].Path;
        internal int TrackNumber => Powered && !Failed && !Loading && clock != null ? clock.TrackIndex + 1 : 0;
        internal string Title => !Powered ? "Off" : Failed ? "Unavailable" : Loading ? "Tuning…" : Songs[clock.TrackIndex].Name;
        internal float Elapsed => TrackNumber == 0 ? 0 : clock.Elapsed;
        internal float Duration => TrackNumber == 0 ? 0 : clock.TrackDuration;
        internal float DriveGain { get; private set; } = 1;

        void Awake()
        {
            sampleRate = AudioSettings.outputSampleRate;
            source = GetComponent<AudioSource>();
            source.playOnAwake = false;
            source.loop = false;
            source.volume = 0;
            source.spatialBlend = 0;
            source.dopplerLevel = 0;
            source.priority = 32;
            filter = GetComponent<AudioLowPassFilter>();
            filter.enabled = false;
        }

        internal string Toggle()
        {
            Powered = !Powered;
            Failed = false;
            return "Valka Radio   /   " + Title;
        }

        internal string Next()
        {
            if (!Powered || Failed) return "Valka Radio   /   " + Title;
            skips = skips % Songs.Length + 1;
            return "Next   /   " + Songs[((clock?.TrackIndex ?? 0) + skips) % Songs.Length].Name;
        }

        internal void Mix(bool muted, bool paused, bool onFoot, float distanceMetres,
                          MixLevels levels = default)
        {
            radioGain = levels.Gain(MixBus.Radio);
            outputGain = levels.Gain(MixBus.Master) * radioGain;
            this.muted = muted;
            if (muted)
            {
                source.volume = unmute = 0;
                DriveGain = 1;
            }
            this.paused = paused;
            outside = onFoot ? 1 : 0;
            // Measure from the pedestrian, independent of the chase camera.
            attenuation = .23f * Mathf.SmoothStep(1, 0, distanceMetres / 16);
        }

        void OnEnable() => AudioSettings.OnAudioConfigurationChanged += DeviceChanged;

        void OnDisable()
        {
            AudioSettings.OnAudioConfigurationChanged -= DeviceChanged;
            StopStream();
        }

        void DeviceChanged(bool changed)
        {
            sampleRate = AudioSettings.outputSampleRate;
            StopStream();
        }

        // Apply only the user's attenuation here. The stream, transport
        // fades and spatial filter stay under Unity's control.
        void OnAudioFilterRead(float[] data, int channels)
        {
            if (channels <= 0 || data.Length % channels != 0)
            {
                Array.Clear(data, 0, data.Length);
                return;
            }
            int current = stream;
            float gain = outputGain;
            output.Set(gain, sampleRate, current != playing);
            playing = current;
            if (gain == 1 && output.Value == 1) return;
            for (int i = 0; i < data.Length; i += channels)
            {
                float level = output.Next();
                for (int c = 0; c < channels; c++) data[i + c] *= level;
            }
        }

        void OnApplicationFocus(bool focus)
        {
            unfocused = !focus;
            // There may be no more frames until the player returns.
            if (unfocused) StopStream();
        }

        void StopStream()
        {
            if (source)
            {
                source.volume = 0;
                source.Stop();
                source.clip = null;
            }
            DriveGain = 1;
            starting = false;
            if (clock == null) return;
            clock.SetPaused(true);
            clock.Step(Fade);
        }

        // Resolve only local clip headers. Unity streams the compressed stereo
        // data when Play starts. Never pull samples into managed memory.
        void Load()
        {
            if (requests == null)
            {
                waiting = 0;
                requests = new ResourceRequest[Songs.Length];
                for (int i = 0; i < requests.Length; i++)
                    requests[i] = Resources.LoadAsync<AudioClip>(Songs[i].Path);
            }
            foreach (var request in requests)
            {
                if (request.isDone) continue;
                waiting += Time.unscaledDeltaTime;
                if (waiting > 15) throw new TimeoutException("Clip load timed out");
                return;
            }
            var lengths = new float[Songs.Length];
            for (int i = 0; i < clips.Length; i++)
            {
                var clip = requests[i].asset as AudioClip;
                if (!clip || clip.channels != 2 || clip.frequency <= 0 || clip.samples <= 0 ||
                    clip.loadState == AudioDataLoadState.Failed)
                    throw new InvalidOperationException(Songs[i].Path);
                clips[i] = clip;
                lengths[i] = clip.samples / (float)clip.frequency;
            }
            clock = new RadioClock(lengths, fadeSeconds: Fade);
            requests = null;
        }

        void LateUpdate()
        {
            if (unfocused || Failed || (!Powered && !source.clip)) return;
            try
            {
                if (clock == null) Load();
                if (clock != null) PlayFrame();
            }
            catch (Exception error)
            {
                StopStream();
                requests = null;
                clock = null;
                skips = 0;
                Failed = true;
                Debug.LogWarning("Valka Radio unavailable. " + error.Message);
            }
        }

        void PlayFrame()
        {
            double now = AudioSettings.dspTime;
            float dt = source.clip ? (float)Math.Max(0, now - previous) : 0;
            previous = now;
            clock.SetEnabled(Powered);
            if (source.clip && (clock.Paused || paused || !Powered || skips != 0))
            {
                // Freeze the clock during the outgoing audio tail. Complete
                // the fade even on rapid resume so playback never drifts.
                clock.SetPaused(true);
                clock.Step(Time.unscaledDeltaTime);
                if (!starting && clock.Audible)
                {
                    SetLevel(dt);
                    return;
                }
                StopStream();
            }
            if (paused || !Powered) return;
            if (!source.clip)
            {
                // Apply skips at silence. A natural boundary during a skip
                // fade must not turn one button press into a double skip.
                for (int i = 0; i < skips; i++) clock.Next();
                skips = 0;
                muffle = outside;
                dt = 0;
            }
            clock.SetPaused(false);
            int before = clock.ChangeCount;
            if (!starting) clock.Step(dt);
            if (!source.clip || clock.ChangeCount != before)
            {
                source.volume = 0;
                source.Stop();
                var clip = clips[clock.TrackIndex];
                source.clip = clip;
                source.timeSamples = Math.Min(clip.samples - 1, (int)(clock.Elapsed * clip.frequency));
                stream = unchecked(stream + 1);
                source.Play();
                starting = true;
                waiting = 0;
            }
            // With preload disabled the stream may need time to open.
            // Keep the radio clock still until playback actually starts.
            var state = source.clip.loadState;
            if (state == AudioDataLoadState.Failed) throw new InvalidOperationException(Songs[clock.TrackIndex].Path);
            if (!source.isPlaying || state == AudioDataLoadState.Loading)
            {
                waiting += Time.unscaledDeltaTime;
                if (waiting > (starting ? 10 : 2)) throw new TimeoutException(Songs[clock.TrackIndex].Path);
                if (starting) return;
            }
            else
            {
                starting = false;
                waiting = 0;
            }
            SetLevel(dt);
        }

        void SetLevel(float dt)
        {
            muffle = Mathf.MoveTowards(muffle, outside, dt / .38f);
            if (filter.enabled != (muffle > 0)) filter.enabled = muffle > 0;
            if (muffle > 0) filter.cutoffFrequency = 22000 * Mathf.Pow(.05f, muffle);
            float gain = clock.Gain * Mathf.Lerp(1, attenuation, muffle);
            if (!muted) unmute = Mathf.MoveTowards(unmute, 1, dt / .12f);
            source.volume = .48f * gain * unmute;
            DriveGain = 1 - .35f * gain * radioGain * unmute;
        }
    }
}
