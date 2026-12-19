using System;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace PragueDrive
{
    // Little street events: every few minutes, out of sight somewhere near the
    // player, one small scene starts and ends by itself (a van unloading, a
    // busker with a few listeners, a dog walker, someone dropping shopping,
    // two cars swapping a parking space). The logic lives in Events/; this
    // file only starts it after the scene loads, skips Smoke and batch runs,
    // and hands over the few private members of the game it needs, so
    // PragueGame.cs stays untouched. Off switch: StreetEvents (before the
    // scene loads) or StreetEventRunner.Enabled.
    public sealed partial class PragueGame
    {
        /// <summary>Off-switch for the little street events. Default on.</summary>
        public static bool StreetEvents = true;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void StartStreetEvents()
        {
            if (!StreetEvents || ScriptedRun || SceneManager.GetActiveScene().name != "Prague") return;
            if (!FindFirstObjectByType<StreetEventRunner>())
                new GameObject("Street events director").AddComponent<StreetEventRunner>();
        }

        // Everything built and the route and ground loaded.
        internal bool EventsBuilt => Progress >= Steps && Map != null && ground != null;
        // Outdoors, on foot or in a car, in the live game.
        internal bool EventsLive => State == Mode.Driving && !Indoors && !InTransit;
        // The map or the photo mode: the world stands still, and so does the event.
        internal bool EventsPaused => State == Mode.Map || State == Mode.Photo;
        internal FreeDriveMap EventsMap => Map;
        internal DistrictGround EventsGround => ground;
        internal MeshLibrary EventsArt => art;
    }
}
