using UnityEngine;

namespace PragueDrive
{
    // Unity side of the garden-flat vent: its pack, the sash and cord
    // transforms and the latch clips. GardenVent.cs holds the logic. The
    // PhotoLoop exercises the real interaction, latch gain and clip lifetime.
    internal sealed partial class FlatView
    {
        Transform ventSash, ventCord;
        AudioSource latch;
        AudioClip[] latchClips;
        bool latchPaused;

        void LoadVent(GameObject room)
        {
            art.Load("Flats/GardenListening", room.transform, (part, renderer) =>
            {
                if (part == "vent") ventSash = renderer.transform.parent;
                else if (part == "cord") ventCord = renderer.transform.parent;
            });
            var source = new GameObject("Garden vent latch");
            source.transform.SetParent(room.transform, false);
            var at = GardenVent.LatchPoint(visit.Hill);
            source.transform.localPosition = new Vector3(at.X, at.Y, at.Z);
            latch = source.AddComponent<AudioSource>();
            latch.playOnAwake = false;
            latch.volume = 0;
            latch.spatialBlend = 1;
            latch.minDistance = .6f;
            latch.maxDistance = 14;
            latch.rolloffMode = AudioRolloffMode.Linear;
            int rate = AudioSettings.outputSampleRate;
            if (rate < 8000 || rate > 384000) rate = 48000;
            var cues = new[] { GardenVent.Cue.Release, GardenVent.Cue.Stay, GardenVent.Cue.Seat };
            latchClips = new AudioClip[cues.Length];
            var data = new float[GardenVent.Length(rate)];
            for (int i = 0; i < cues.Length; ++i)
            {
                GardenVent.Render(cues[i], data, rate);
                latchClips[i] = AudioClip.Create("Garden vent " + cues[i], data.Length, 1, rate, false);
                latchClips[i].SetData(data, 0);
            }
            ShowVent(GardenVent.Cue.None);
        }

        // This source sits at the window, outside the street low-pass.
        // Apply the same taper as DriveSynth and keep already playing clicks
        // in sync with the mix when the player pauses or moves a fader.
        internal void MixVent(float volume, MixLevels levels, bool paused)
        {
            MixKettle(volume, levels, paused);
            if (!latch || Inside != visit.Hill) return;
            latch.volume = volume > 0 ? volume * Mathf.Sqrt(volume)
                * levels.Gain(MixBus.Master) * levels.Gain(MixBus.Ambience) : 0;
            if (paused == latchPaused) return;
            if (paused) latch.Pause();
            else latch.UnPause();
            latchPaused = paused;
        }

        void DisposeVent()
        {
            if (latchClips == null) return;
            foreach (var clip in latchClips) if (clip) Object.Destroy(clip);
            latchClips = null;
        }

        void ShowVent(GardenVent.Cue cue)
        {
            if (ventSash)
            {
                vent.SashPose(visit.Hill, out var q, out var o);
                ventSash.localRotation = new Quaternion(q.X, q.Y, q.Z, q.W);
                ventSash.localPosition = new Vector3(o.X, o.Y, o.Z);
            }
            if (ventCord)
            {
                var c = vent.CordOffset;
                ventCord.localPosition = new Vector3(c.X, c.Y, c.Z);
            }
            if (cue != GardenVent.Cue.None && latch && !latchPaused && latch.volume > 0)
                latch.PlayOneShot(latchClips[(int)cue - 1]);
        }
    }
}
