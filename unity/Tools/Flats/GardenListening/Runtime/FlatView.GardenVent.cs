using UnityEngine;

namespace PragueDrive
{
    // Unity side of the garden-flat vent: its pack, the sash and cord
    // transforms and the latch clips. GardenVent.cs holds the logic. The
    // calls in FlatView.cs are partial methods, so offline checks that do
    // not compile this file (PhotoLoop) drop them.
    internal sealed partial class FlatView
    {
        Transform ventSash, ventCord;
        AudioSource latch;
        AudioClip[] latchClips;
        DriveSound ears;

        partial void LoadVent(GameObject room)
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
            latch.spatialBlend = 1;
            latch.minDistance = .6f;
            latch.maxDistance = 14;
            latch.rolloffMode = AudioRolloffMode.Linear;
            int rate = AudioSettings.outputSampleRate;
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

        partial void EnterVent(DriveSound sound) => ears = sound;

        partial void ShowVent(GardenVent.Cue cue)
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
            if (cue != GardenVent.Cue.None && latch && ears && ears.Volume > 0)
                latch.PlayOneShot(latchClips[(int)cue - 1], ears.Volume);
        }
    }
}
