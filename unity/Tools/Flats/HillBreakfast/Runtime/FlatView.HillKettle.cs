using UnityEngine;

namespace PragueDrive
{
    // Unity side of the garden-flat kettle: its pack, the rocker, indicator and
    // steam transforms, and two audio sources (clicks and the heating loop).
    // HillKettle.cs holds the logic. Installed by
    // Tools/Flats/HillBreakfast/install.py; not compiled against Unity here.
    internal sealed partial class FlatView
    {
        readonly HillKettle kettle = new HillKettle();
        Transform kettleSwitch, kettleSteam;
        MeshRenderer kettleLit, kettleSteamDraw;
        AudioSource kettleClick, kettleLoop;
        AudioClip[] kettleClips;
        AudioClip kettleSimmer;
        bool kettlePaused;

        void LoadKettle(GameObject room)
        {
            art.Load("Flats/HillBreakfast", room.transform, (part, renderer) =>
            {
                if (part == "switch") kettleSwitch = renderer.transform.parent;
                else if (part == "steam") { kettleSteam = renderer.transform.parent; kettleSteamDraw = renderer; }
                else if (part == "lit") kettleLit = renderer;
            });
            var source = new GameObject("Garden flat kettle");
            source.transform.SetParent(room.transform, false);
            var at = HillKettle.SoundPoint(visit.Hill);
            source.transform.localPosition = new Vector3(at.X, at.Y, at.Z);
            kettleClick = Source(source);
            kettleLoop = Source(source);
            kettleLoop.loop = true;
            int rate = AudioSettings.outputSampleRate;
            if (rate < 8000 || rate > 384000) rate = 48000;
            var cues = new[] { HillKettle.Cue.On, HillKettle.Cue.Off, HillKettle.Cue.Boiled };
            kettleClips = new AudioClip[cues.Length];
            var data = new float[HillKettle.CueLength(rate)];
            for (int i = 0; i < cues.Length; ++i)
            {
                HillKettle.Render(cues[i], data, rate);
                kettleClips[i] = AudioClip.Create("Kettle " + cues[i], data.Length, 1, rate, false);
                kettleClips[i].SetData(data, 0);
            }
            var loop = new float[HillKettle.LoopLength(rate)];
            HillKettle.RenderSimmer(loop, rate);
            kettleSimmer = AudioClip.Create("Kettle simmer", loop.Length, 1, rate, false);
            kettleSimmer.SetData(loop, 0);
            kettleLoop.clip = kettleSimmer;
            ShowKettle(HillKettle.Cue.None);

            static AudioSource Source(GameObject host)
            {
                var s = host.AddComponent<AudioSource>();
                s.playOnAwake = false;
                s.volume = 0;
                s.spatialBlend = 1;
                s.minDistance = .5f;
                s.maxDistance = 12;
                s.rolloffMode = AudioRolloffMode.Linear;
                return s;
            }
        }

        // Same taper and buses as the vent latch: Master and Ambience.
        internal void MixKettle(float volume, MixLevels levels, bool paused)
        {
            if (!kettleClick || Inside != visit.Hill) return;
            float gain = volume > 0 ? volume * Mathf.Sqrt(volume)
                * levels.Gain(MixBus.Master) * levels.Gain(MixBus.Ambience) : 0;
            kettleClick.volume = gain;
            kettleLoop.volume = gain * kettle.Simmer;
            if (paused == kettlePaused) return;
            if (paused) { kettleClick.Pause(); kettleLoop.Pause(); }
            else { kettleClick.UnPause(); kettleLoop.UnPause(); }
            kettlePaused = paused;
        }

        void DisposeKettle()
        {
            if (kettleClips != null)
                foreach (var clip in kettleClips) if (clip) Object.Destroy(clip);
            if (kettleSimmer) Object.Destroy(kettleSimmer);
            kettleClips = null;
            kettleSimmer = null;
        }

        void StopKettle()
        {
            kettle.Leave();
            ShowKettle(HillKettle.Cue.None);
            if (kettleClick) kettleClick.Stop();
            if (kettleLoop) kettleLoop.Stop();
            kettlePaused = false;
        }

        void ShowKettle(HillKettle.Cue cue)
        {
            if (kettleSwitch)
            {
                kettle.SwitchPose(visit.Hill, out var q, out var o);
                kettleSwitch.localRotation = new Quaternion(q.X, q.Y, q.Z, q.W);
                kettleSwitch.localPosition = new Vector3(o.X, o.Y, o.Z);
            }
            if (kettleLit) kettleLit.enabled = kettle.On;
            if (kettleSteam)
            {
                bool show = kettle.SteamPose(visit.Hill, out float s, out var o);
                kettleSteamDraw.enabled = show;
                kettleSteam.localScale = new Vector3(s, s, s);
                kettleSteam.localPosition = new Vector3(o.X, o.Y, o.Z);
            }
            if (kettleLoop && !kettlePaused)
            {
                bool want = kettle.Simmer > .01f;
                if (want && !kettleLoop.isPlaying) kettleLoop.Play();
                else if (!want && kettleLoop.isPlaying) kettleLoop.Stop();
            }
            if (cue != HillKettle.Cue.None && kettleClick && !kettlePaused && kettleClick.volume > 0)
                kettleClick.PlayOneShot(kettleClips[(int)cue - 1]);
        }
    }
}
