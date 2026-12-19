using UnityEngine;

namespace PragueDrive
{
    // Tram pass-by, tram interior, glass clinks, sparrows and roof rain, layered
    // on top of the existing tram, rain, Anděl and garden voices (nothing is
    // replaced). Starts itself, no edit to PragueGame.cs, and does not start in
    // Smoke or batch runs. Clips: Resources/Ambience (CC0, see SOURCE.md). Model
    // and levels: Sound/CityClips.cs. Not compiled in Unity (cloud).
    public sealed partial class PragueGame
    {
        /// <summary>Off-switch for the city clip layers.</summary>
        public static bool CityClipSound = true;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void BootCityClips()
        {
            if (!CityClipSound || ScriptedRun || Application.isBatchMode) return;
            if (System.Array.IndexOf(System.Environment.GetCommandLineArgs(), "--prague-smoke") >= 0) return;
            var game = FindFirstObjectByType<PragueGame>();
            if (game == null || game.GetComponentInChildren<CityClipsHost>() != null) return;
            var obj = new GameObject("City clips");
            obj.transform.SetParent(game.transform, false);
            obj.AddComponent<CityClipsHost>().game = game;
        }

        sealed class CityClipsHost : MonoBehaviour
        {
            internal PragueGame game;
            AudioSource pass, bell, interior, glass, sparrows, roof;
            AudioClip[] passClips, glassClips;
            float lastPass = -999, nextGlass = 7, rainFade;
            int passCount, glassCount;
            bool missing;

            static AudioSource Voice(Transform parent, string label, AudioClip clip, bool loop, bool spatial, float min, float max)
            {
                var obj = new GameObject(label);
                obj.transform.SetParent(parent, false);
                var source = obj.AddComponent<AudioSource>();
                source.clip = clip;
                source.loop = loop;
                source.playOnAwake = false;
                source.spatialBlend = spatial ? 1 : 0;
                source.dopplerLevel = 0;
                source.rolloffMode = AudioRolloffMode.Linear;
                source.minDistance = min;
                source.maxDistance = max;
                source.volume = 0;
                return source;
            }

            static AudioClip Make(string name, float[] data, int rate)
            {
                var clip = AudioClip.Create(name, data.Length, 1, rate, false);
                clip.SetData(data, 0);
                return clip;
            }

            static AudioClip Load(string path) => Resources.Load<AudioClip>(path);

            void Start()
            {
                int rate = AudioSettings.outputSampleRate;
                if (rate < 8000 || rate > 384000) rate = 48000;
                passClips = new[] { Load(CityClips.PassClips[0]), Load(CityClips.PassClips[1]) };
                glassClips = new AudioClip[CityClips.GlassClips.Length];
                for (int i = 0; i < glassClips.Length; i++) glassClips[i] = Load(CityClips.GlassClips[i]);
                var inside = Load(CityClips.InteriorClip);
                // A missing clip only drops that layer; the synthesised ones still play.
                missing = inside == null || passClips[0] == null || passClips[1] == null || System.Array.IndexOf(glassClips, null) >= 0;
                if (missing) Debug.LogWarning("City clips: a clip under Resources/Ambience did not load.");
                pass = Voice(transform, "Tram pass-by", passClips[0], false, true, CityClips.PassFull, CityClips.PassFar);
                bell = Voice(transform, "Tram bell", Make("City tram bell", CityClips.TramBell(rate), rate), false, true, CityClips.PassFull, CityClips.PassFar);
                interior = Voice(transform, "Tram interior", inside, true, false, 1, 10);
                glass = Voice(transform, "Glass clink", glassClips[0], false, true, CityClips.GlassFull, CityClips.GlassFar);
                sparrows = Voice(transform, "Sparrows", Make("City sparrows", CityClips.Sparrows(rate), rate), true, true, CityClips.SparrowFull, CityClips.SparrowFar);
                roof = Voice(transform, "Roof rain", Make("City roof rain", CityClips.RoofRain(rate), rate), true, false, 1, 10);
            }

            static float Flat(Vector3 a, float x, float z) => AndelSound.Distance(a.x, a.z, x, z);

            void Update()
            {
                if (game == null || roof == null || game.lens == null) return;
                var ear = game.lens.transform.position;
                var levels = game.Levels;
                float bus = levels.Gain(MixBus.Master) * levels.Gain(MixBus.Ambience);
                bool muted = game.Muted, indoors = game.Indoors, onTram = game.OnTram;
                var vehicles = game.vehicles;
                float now = Time.time;

                // Tram pass-by: the nearer moving tram, with a bell on every other pass.
                StreetTram tram = null; float distance = float.PositiveInfinity;
                if (vehicles != null)
                    foreach (var t in new[] { vehicles.Tram, vehicles.ReturnTram })
                    {
                        if (t == null || t.Aboard) continue;
                        float d = Flat(ear, t.X, t.Z);
                        if (d < distance) { distance = d; tram = t; }
                    }
                if (tram != null)
                {
                    var at = new Vector3(tram.X, 3, tram.Z);
                    pass.transform.position = at;
                    bell.transform.position = at;
                    float speed = tram.Speed;
                    pass.volume = CityClips.Gain(CityClips.Layer.TramPass, distance, speed, bus, muted, indoors, onTram);
                    bell.volume = CityClips.Gain(CityClips.Layer.TramBell, distance, speed, bus, muted, indoors, onTram);
                    if (!pass.isPlaying && !muted && CityClips.ShouldPass(distance, speed, now - lastPass, onTram) && passClips[0] != null)
                    {
                        lastPass = now;
                        pass.clip = passClips[CityClips.PassIndex(passCount)];
                        pass.Play();
                        if ((passCount & 2) == 0) bell.PlayDelayed(1.2f);
                        passCount++;
                    }
                }
                else { pass.volume = 0; bell.volume = 0; }

                // Riding a tram: the interior bed follows the tram's speed.
                var ridden = vehicles?.PassengerTram;
                interior.volume = CityClips.Gain(CityClips.Layer.TramInterior, 0, ridden != null ? ridden.Speed : 0, bus, muted, indoors, onTram);
                if (interior.volume > 0 && !interior.isPlaying && interior.clip != null) interior.Play();
                else if (interior.volume <= 0 && interior.isPlaying) interior.Stop();

                // Glass clinks from the Anděl bin spots, the same places AndelSound uses.
                if (now >= nextGlass)
                {
                    nextGlass = now + 11 + 17 * Mathf.Repeat(now * .53f, 1);
                    int bin = glassCount % AndelSound.BinX.Length;
                    glass.transform.position = new Vector3(AndelSound.BinX[bin], 1, AndelSound.BinZ[bin]);
                    glass.clip = glassClips[CityClips.GlassIndex(glassCount)];
                    glassCount++;
                    glass.volume = CityClips.Gain(CityClips.Layer.Glass, Flat(ear, AndelSound.BinX[bin], AndelSound.BinZ[bin]), 0, bus, muted, indoors, onTram);
                    if (glass.volume > 0 && glass.clip != null) glass.Play();
                }

                // Sparrows near the garden perches, by day and dry only.
                float perch = CityClips.NearestPerch(ear.x, ear.z, out int index);
                float daylight = game.SignalDaylight;
                float rain = game.Raining ? 1 : 0;
                bool sing = CityClips.SparrowsOn(daylight, rain) && index >= 0;
                if (sing) sparrows.transform.position = new Vector3(MorningSites.SparrowX[index], 3, MorningSites.SparrowZ[index]);
                sparrows.volume = sing ? CityClips.Gain(CityClips.Layer.Sparrows, perch, 0, bus, muted, indoors, onTram) : 0;
                if (sparrows.volume > 0 && !sparrows.isPlaying) sparrows.Play();
                else if (sparrows.volume <= 0 && sparrows.isPlaying) sparrows.Stop();

                // Rain on the roof when it rains and the player is inside a flat or room.
                rainFade = Mathf.MoveTowards(rainFade, rain, Time.deltaTime / 4f);
                roof.volume = CityClips.RoofRainGain(rainFade, indoors, onTram, bus, muted);
                if (roof.volume > 0 && !roof.isPlaying) roof.Play();
                else if (roof.volume <= 0 && roof.isPlaying) roof.Stop();
            }
        }
    }
}
