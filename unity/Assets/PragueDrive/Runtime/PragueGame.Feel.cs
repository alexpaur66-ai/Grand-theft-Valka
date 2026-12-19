using UnityEngine;

namespace PragueDrive
{
    // Driving and chase-camera feel presets, live-switchable so the owner can
    // pick by driving. [ cycles how the car drives, ] how the chase camera
    // follows. The choice is kept for later sessions.
    public sealed partial class PragueGame
    {
        const string FeelKey = "PragueDrive.Feel.v1";

        void FeelKeys()
        {
            if (Input.GetKeyDown(KeyCode.LeftBracket))
            {
                Car.Feel = DriveFeel.Next(Car.Feel);
                SaveFeel();
                Show("Driving feel   /   " + Car.Feel.Name + "  ·  " + Car.Feel.Note);
            }
            if (rig != null && Input.GetKeyDown(KeyCode.RightBracket))
            {
                rig.Feel = ChaseFeel.Next(rig.Feel);
                SaveFeel();
                Show("Chase camera   /   " + rig.Feel.Name + "  ·  " + rig.Feel.Note);
            }
        }

        // Two small integers: drive preset, camera preset. Anything else is ignored.
        void RestoreFeel()
        {
            try
            {
                string[] parts = PlayerPrefs.GetString(FeelKey).Split(',');
                if (parts.Length != 2) return;
                if (int.TryParse(parts[0], out int drive)) Car.Feel = DriveFeel.At(drive);
                if (rig != null && int.TryParse(parts[1], out int camera)) rig.Feel = ChaseFeel.At(camera);
            }
            catch (PlayerPrefsException) { }
        }

        void SaveFeel()
        {
            try { PlayerPrefs.SetString(FeelKey, Car.Feel.Index + "," + (rig != null ? rig.Feel.Index : 0)); }
            catch (PlayerPrefsException) { }
        }
    }
}
