using System;
using UnityEngine;

namespace PragueDrive
{
    // Crash and scrape sounds for the player car. Starts itself after the
    // scene loads, reads PragueGame.Car, and plays CrashSound through its own
    // AudioSource. Not started in batch or Smoke runs. Set Enabled false to
    // silence it.
    public sealed partial class PragueGame
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void BootCrashSound()
        {
            if (Application.isBatchMode) return;
            if (Array.IndexOf(Environment.GetCommandLineArgs(), PragueSmokeChecks.Flag) >= 0) return;
            if (UnityEngine.SceneManagement.SceneManager.GetActiveScene().name != "Prague") return;
            if (!FindFirstObjectByType<CrashSoundDriver>())
                new GameObject("Crash sound").AddComponent<CrashSoundDriver>();
        }

        internal sealed class CrashSoundDriver : MonoBehaviour
        {
            public bool Enabled = true;
            readonly CrashSound sound = new CrashSound();
            PragueGame game;
            float lastImpact;
            int rate;

            void Awake()
            {
                rate = AudioSettings.outputSampleRate;
                var src = gameObject.AddComponent<AudioSource>();
                src.spatialBlend = 0;
                src.playOnAwake = false;
                src.loop = true;
                // A silent looping clip keeps OnAudioFilterRead running.
                var clip = AudioClip.Create("crash-carrier", 1024, 1, rate, false);
                clip.SetData(new float[1024], 0);
                src.clip = clip;
                src.Play();
            }

            void Update()
            {
                if (!game) game = FindFirstObjectByType<PragueGame>();
                if (!game || !Enabled) { sound.Scrape(0, false); return; }
                var car = game.Car;
                float impact = car.Impact;
                // Impact decays on its own; a rise means a fresh contact.
                if (impact > lastImpact + .02f) sound.Strike(impact * CrashSound.FullImpulse);
                lastImpact = impact;
                sound.Scrape(car.Speed, car.TouchedObstacle);
            }

            void OnAudioFilterRead(float[] data, int channels) => sound.Mix(data, channels, rate);
        }
    }
}
