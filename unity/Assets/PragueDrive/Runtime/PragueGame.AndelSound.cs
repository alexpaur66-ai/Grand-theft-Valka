using System;
using UnityEngine;

namespace PragueDrive
{
    // Anděl street sound: crowd murmur, tram bells, a far busker, bottle
    // clinks near bins. Starts itself, no edit to PragueGame.cs. The model
    // and clips live in Sound/AndelSound.cs. Not compiled in Unity (cloud).
    public sealed partial class PragueGame
    {
        /// <summary>Off-switch for the Anděl street bed.</summary>
        public static bool AndelStreetSound = true;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void BootAndelSound()
        {
            if (!AndelStreetSound || ScriptedRun) return;
            var game = FindFirstObjectByType<PragueGame>();
            if (game == null || game.GetComponentInChildren<AndelSoundHost>() != null) return;
            var obj = new GameObject("Andel street sound");
            obj.transform.SetParent(game.transform, false);
            obj.AddComponent<AndelSoundHost>().game = game;
        }

        sealed class AndelSoundHost : MonoBehaviour
        {
            internal PragueGame game;
            AudioSource murmur, bell, busker, clink;
            float nextBell = 6, nextClink = 4;
            int bin;

            AudioSource Voice(string label, AudioClip clip, bool loop, float minDistance, float maxDistance)
            {
                var obj = new GameObject(label);
                obj.transform.SetParent(transform, false);
                var source = obj.AddComponent<AudioSource>();
                source.clip = clip;
                source.loop = loop;
                source.playOnAwake = false;
                source.spatialBlend = 1;
                source.dopplerLevel = 0;
                source.rolloffMode = AudioRolloffMode.Linear;
                source.minDistance = minDistance;
                source.maxDistance = maxDistance;
                source.volume = 0;
                return source;
            }

            static AudioClip Make(string name, float[] data, int rate)
            {
                var clip = AudioClip.Create(name, data.Length, 1, rate, false);
                clip.SetData(data, 0);
                return clip;
            }

            void Start()
            {
                int rate = AudioSettings.outputSampleRate;
                if (rate < 8000 || rate > 384000) rate = 48000;
                murmur = Voice("Andel murmur", Make("Andel murmur", AndelSound.Murmur(rate), rate), true, 1, 400);
                bell = Voice("Andel tram bell", Make("Andel tram bell", AndelSound.TramBell(rate), rate), false, 10, 400);
                busker = Voice("Andel busker", Make("Andel busker", AndelSound.Busker(rate), rate), true, 5, 200);
                clink = Voice("Andel bottle clink", Make("Andel bottle clink", AndelSound.Clink(rate), rate), false, 2, 80);
                murmur.transform.position = new Vector3(AndelSound.CentreX, 2, AndelSound.CentreZ);
                bell.transform.position = new Vector3(AndelSound.CentreX + 6, 4, AndelSound.CentreZ + 3);
                busker.transform.position = new Vector3(AndelSound.BuskerX, 1.5f, AndelSound.BuskerZ);
                murmur.Play();
                busker.Play();
            }

            void Update()
            {
                if (game == null || murmur == null || game.lens == null) return;
                var ear = game.lens.transform.position;
                var levels = game.Levels;
                float bus = levels.Gain(MixBus.Master) * levels.Gain(MixBus.Ambience);
                bool silent = game.Muted || game.Indoors;
                Set(murmur, AndelSound.Layer.Murmur, ear, murmur.transform.position, bus, silent);
                Set(bell, AndelSound.Layer.Bell, ear, bell.transform.position, bus, silent);
                Set(busker, AndelSound.Layer.Busker, ear, busker.transform.position, bus, silent);
                float now = Time.time;
                if (now >= nextBell)
                {
                    nextBell = now + 18 + 22 * Mathf.Repeat(now * .37f, 1);
                    if (AndelSound.Falloff(AndelSound.Layer.Bell, Flat(ear, bell.transform.position)) > 0 && !silent) bell.Play();
                }
                if (now >= nextClink)
                {
                    nextClink = now + 9 + 14 * Mathf.Repeat(now * .61f, 1);
                    bin = (bin + 1) % AndelSound.BinX.Length;
                    clink.transform.position = new Vector3(AndelSound.BinX[bin], 1, AndelSound.BinZ[bin]);
                    clink.volume = AndelSound.Gain(AndelSound.Layer.Clink, Flat(ear, clink.transform.position), bus, silent, false);
                    if (!silent && clink.volume > 0) clink.Play();
                }
            }

            static float Flat(Vector3 a, Vector3 b) => AndelSound.Distance(a.x, a.z, b.x, b.z);

            static void Set(AudioSource source, AndelSound.Layer layer, Vector3 ear, Vector3 at, float bus, bool silent)
            {
                float v = AndelSound.Gain(layer, Flat(ear, at), bus, silent, false);
                source.volume = v;
            }
        }
    }
}
