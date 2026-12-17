using UnityEngine;

namespace PragueDrive
{
    // City drivers honk at the GT after a hit or when it blocks them.
    public sealed partial class PragueGame
    {
        const int HornVoices = 3;
        readonly AudioSource[] horns = new AudioSource[HornVoices];
        AudioClip shortHorn, longHorn;
        bool hornsPaused;

        void SetUpTrafficHorns()
        {
            int rate = AudioSettings.outputSampleRate;
            if (rate < 8000 || rate > 384000) rate = 48000;
            shortHorn = HornClip("City horn short", rate, TrafficHorn.Short);
            longHorn = HornClip("City horn long", rate, TrafficHorn.Long);
            for (int i = 0; i < HornVoices; i++)
            {
                var voice = new GameObject("City horn " + i);
                voice.transform.SetParent(transform, false);
                var source = voice.AddComponent<AudioSource>();
                source.playOnAwake = false;
                source.spatialBlend = 1;
                source.dopplerLevel = 0;
                source.rolloffMode = AudioRolloffMode.Logarithmic;
                source.minDistance = 5;
                source.maxDistance = 110;
                horns[i] = source;
            }
        }

        static AudioClip HornClip(string name, int rate, float seconds)
        {
            var data = new float[TrafficHorn.Length(rate, seconds)];
            TrafficHorn.Render(data, rate, seconds);
            var clip = AudioClip.Create(name, data.Length, 1, rate, false);
            clip.SetData(data, 0);
            return clip;
        }

        // Called after traffic steps. Each car's queued horn plays from its bonnet.
        void SoundTrafficHorns()
        {
            var traffic = vehicles?.Traffic;
            if (traffic == null || horns[0] == null) return;
            for (int i = 0; i < traffic.Count; i++)
            {
                float seconds = traffic.TakeHorn(i);
                if (seconds <= 0 || Muted || traffic.Boxes[i].HalfWidth <= 0) continue;
                var box = traffic.Boxes[i];
                AudioSource voice = null;
                foreach (var source in horns)
                    if (!source.isPlaying) { voice = source; break; }
                if (voice == null) continue;
                voice.transform.position = new Vector3(box.X + box.S*1.8f, ground.Sample(box.X, box.Z).Height + .7f,
                                                       box.Z + box.C*1.8f);
                voice.clip = seconds > .8f ? longHorn : shortHorn;
                voice.pitch = .96f + .08f*Mathf.Repeat(i*.37f, 1);
                voice.Play();
            }
        }

        void MixTrafficHorns(float volume, MixLevels levels, bool paused)
        {
            if (horns[0] == null) return;
            float gain = volume > 0 ? volume * Mathf.Sqrt(volume) * levels.Gain(MixBus.Master) * levels.Gain(MixBus.Ambience) : 0;
            foreach (var source in horns)
            {
                source.volume = gain;
                if (paused != hornsPaused)
                {
                    if (paused) source.Pause();
                    else source.UnPause();
                }
            }
            hornsPaused = paused;
        }

        // F6: Calm → Normal → Hot.
        void CycleTrafficTemper()
        {
            var traffic = vehicles?.Traffic;
            if (traffic == null) return;
            traffic.Temper = (TrafficTemper)(((int)traffic.Temper + 1) % 3);
            Show("City drivers   /   " + traffic.Temper);
        }
    }
}
