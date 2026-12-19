using System;
using UnityEngine;
using NVec = System.Numerics.Vector3;

namespace PragueDrive
{
    // Hook between the photo mode, the print shop and the hidden-details hunt
    // (Photo/Hunt/PhotoHunt.cs). The logic and the twenty details live there;
    // this file only reads the camera, asks the street's static line of sight,
    // keeps progress in Unity's local preferences and passes the shop's pay.
    // Scripted and smoke runs leave the hunt off so they never write
    // preferences. See Tools/Photo/Hunt/README.md for the wiring patch.
    internal static class PhotoHuntHook
    {
        internal const string Key = "gtv.photohunt";
        internal static readonly PhotoHunt Hunt = new PhotoHunt(PhotoHuntData.Spots);
        // A line of sight counts as clear above this share, as for the camera arm.
        const float Clear = .98f;
        static SightLine sight;
        static bool live;

        static bool Smoke
        {
            get
            {
                foreach (string arg in Environment.GetCommandLineArgs())
                    if (arg == "--prague-smoke") return true;
                return false;
            }
        }

        internal static void Start(SightLine line, bool scripted)
        {
            sight = line;
            live = !scripted && !Smoke;
            Hunt.Enabled = live;
            if (!live) return;
            try { Hunt.Restore(PlayerPrefs.GetInt(Key, 0)); }
            catch (PlayerPrefsException) { Hunt.Restore(0); }
        }

        static bool Visible(NVec eye, NVec end) =>
            sight == null || sight.CameraFractionStatic(eye.X, eye.Y, eye.Z, end.X, end.Y, end.Z) >= Clear;

        // Called after a photo is saved. Returns the status line for a counted
        // detail, or null when the photo shows none.
        internal static string Taken(Camera lens)
        {
            if (!live || !lens) return null;
            var p = lens.transform.position;
            var f = lens.transform.forward;
            var hit = Hunt.Take(new NVec(p.x, p.y, p.z), new NVec(f.x, f.y, f.z), lens.fieldOfView, lens.aspect, Visible);
            if (hit == null) return null;
            if (hit.Value.New)
            {
                try { PlayerPrefs.SetInt(Key, Hunt.Saved); }
                catch (PlayerPrefsException) { return Hunt.Toast(hit.Value) + "    /    progress is temporary"; }
            }
            return Hunt.Toast(hit.Value);
        }

        // At the Fotografie counter: pay what the hunt owes next to the photo sale.
        internal static string Claim(string sold, Wallet wallet)
        {
            string hunt = Hunt.Claim(wallet);
            if (hunt.Length == 0) return sold;
            return string.IsNullOrEmpty(sold) || sold.StartsWith("Fotografie only") ? hunt : sold + "    /    " + hunt;
        }
    }

    public sealed partial class PragueGame
    {
        void SetUpPhotoHunt() => PhotoHuntHook.Start(sight, ScriptedRun);
    }
}
