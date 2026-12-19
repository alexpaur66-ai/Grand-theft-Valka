using System;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace PragueDrive
{
    // Speed spots and jump spots on the free-drive route. Starts itself after
    // the scene loads, skips smoke and batch runs, and needs no hook in
    // PragueGame.cs. A pass over a spot shows a toast with the mark and the
    // best so far this session. No fine and no police. Logic and the design
    // table live in Challenges/StreetMarks.
    public sealed partial class PragueGame
    {
        /// <summary>Off-switch for the speed and jump spots.</summary>
        public static bool StreetMarksOn = true;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void StartStreetMarks()
        {
            if (!StreetMarksOn || SceneManager.GetActiveScene().name != "Prague" || Application.isBatchMode) return;
            if (Array.IndexOf(Environment.GetCommandLineArgs(), "--prague-smoke") >= 0) return;
            new GameObject("Prague Drive street marks").AddComponent<StreetMarksRunner>();
        }

        sealed class StreetMarksRunner : MonoBehaviour
        {
            PragueGame game;
            StreetMarkTracker tracker;
            float lastX, lastZ;
            bool hadPose;

            void Update()
            {
                if (!StreetMarksOn) return;
                if (!game) { game = FindFirstObjectByType<PragueGame>(); return; }
                if (tracker == null)
                {
                    if (game.State != Mode.Driving || game.Map == null) return;
                    tracker = new StreetMarkTracker(game.Map);
                }
                if (game.State != Mode.Driving || game.lostFocus || game.pausedFromTitle ||
                    game.Indoors || game.OnTram || game.InTransit || game.OnFoot)
                {
                    tracker.Interrupt();
                    hadPose = false;
                    return;
                }
                float x = game.Car.X, z = game.Car.Z;
                // A jump of more than 15 m in one frame is a reset or recovery, not driving.
                if (hadPose && (x - lastX) * (x - lastX) + (z - lastZ) * (z - lastZ) > 225f) tracker.Interrupt();
                lastX = x; lastZ = z; hadPose = true;
                var result = tracker.Step(x, z, game.Car.Speed, true);
                if (result.HasValue) game.Show(result.Value.Text);
            }
        }
    }
}
