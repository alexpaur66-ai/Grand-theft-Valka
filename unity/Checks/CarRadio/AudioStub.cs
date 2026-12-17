// The minimum transport needed to run CarRadio without a Unity process.
// No decoding, mixer, DSP filters or actual pause/focus events are simulated.
using System;

namespace UnityEngine
{
    sealed class RequireComponent : Attribute { public RequireComponent(Type a, Type b) { } }
    sealed class DisallowMultipleComponent : Attribute { }
    public class Object { public static implicit operator bool(Object o) => o != null; }
    public class MonoBehaviour
    {
        internal readonly AudioSource speaker = new AudioSource();
        internal readonly AudioLowPassFilter filterStub = new AudioLowPassFilter();
        protected T GetComponent<T>() where T : Object =>
            typeof(T) == typeof(AudioSource) ? speaker as T : filterStub as T;
    }

    static class AudioSettings
    {
        public static Action<bool> OnAudioConfigurationChanged;
        public static double dspTime;
        public static int outputSampleRate = 48000;
    }
    static class Time { public static float unscaledDeltaTime; }
    static class Debug { public static int warnings; public static void LogWarning(string s) => warnings++; }
    static class Mathf
    {
        public static float Pow(float a, float b) => MathF.Pow(a, b);
        public static float MoveTowards(float a, float b, float d) => a + Math.Clamp(b - a, -d, d);
        public static float Lerp(float a, float b, float t) => a + (b - a) * t;
        public static float SmoothStep(float a, float b, float t)
        {
            t = Math.Clamp(t, 0, 1);
            return Lerp(a, b, t * t * (3 - 2 * t));
        }
    }

    enum AudioDataLoadState { Unloaded, Loading, Loaded, Failed }
    sealed class AudioClip : Object
    {
        public int channels = 2, frequency = 48000, samples;
        public AudioDataLoadState loadState;
    }
    sealed class AudioLowPassFilter : Object { public bool enabled; public float cutoffFrequency; }
    sealed class AudioSource : Object
    {
        public bool playOnAwake, loop, isPlaying, delay;
        public float volume, spatialBlend, dopplerLevel;
        public int priority, timeSamples, starts;
        public AudioClip clip;
        public void Play()
        {
            if (timeSamples < 0 || timeSamples >= clip.samples || volume != 0) throw new Exception("Unsafe start");
            starts++;
            clip.loadState = delay ? AudioDataLoadState.Loading : AudioDataLoadState.Loaded;
            isPlaying = !delay;
        }
        public void Stop() { isPlaying = false; timeSamples = 0; }
        public void Tick(float dt, bool advanceClock = true)
        {
            if (advanceClock)
            {
                Time.unscaledDeltaTime = dt;
                AudioSettings.dspTime += dt;
            }
            if (!isPlaying) return;
            timeSamples += (int)Math.Round(dt * clip.frequency);
            if (timeSamples >= clip.samples) Stop();
        }
    }
    sealed class ResourceRequest
    {
        public bool isDone => Resources.ready;
        public Object asset;
    }
    static class Resources
    {
        public static int requests;
        public static bool ready, missing;
        public static ResourceRequest LoadAsync<T>(string key)
        {
            requests++;
            int frames = key switch {
                "Radio/01-blue-hour-on-kampa" => 3900000, "Radio/02-last-tram-home" => 3473333,
                "Radio/03-silver-on-the-vltava" => 5952000, "Radio/04-radlice-redline" => 4704000,
                "Radio/05-night-on-the-valley" => 5376000,
                _ => throw new Exception("Unexpected resource " + key)
            };
            return new ResourceRequest { asset = missing ? null : new AudioClip { samples = frames } };
        }
    }
}
