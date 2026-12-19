using System;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace PragueDrive
{
    // Corner minimap (Minimap/). It starts itself after the scene loads, like the other self-starting features,
    // and reads the player's pose through the members below. Nothing in PragueGame.cs calls it.
    public sealed partial class PragueGame
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void BootMinimap()
        {
            // The smoke run and batch mode keep to the plain game, so their frame times and shots stay comparable.
            if (Application.isBatchMode || Array.IndexOf(Environment.GetCommandLineArgs(), PragueSmokeChecks.Flag) >= 0) return;
            if (SceneManager.GetActiveScene().name != "Prague" || FindFirstObjectByType<MinimapView>()) return;
            new GameObject("Minimap").AddComponent<MinimapView>();
        }

        // Drawn only while driving or walking outdoors, with the instruments showing.
        internal bool MinimapAvailable => State == Mode.Driving && !Indoors && !HideHud && !lostFocus;

        internal float MinimapGroundHeight => ground != null ? ground.Sample(PlayerX, PlayerZ).Height : 0f;

        internal void MinimapNotice(string text) => Show(text);
    }
}
