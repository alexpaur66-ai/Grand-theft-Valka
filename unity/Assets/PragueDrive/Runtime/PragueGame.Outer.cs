using System;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace PragueDrive
{
    public sealed partial class PragueGame
    {
        // Tools/OuterStreets: streets, pavements and trees on the outer terrain,
        // outside the playable rectangle and within the camera's 780 m reach.
        // Scenery only: no collisions, paths or drivable ground. The pack starts
        // itself once the far band is in place, so PragueGame.cs stays untouched.
        public static class OuterStreets
        {
            // Off-switch for the pack. Set before the Prague scene loads.
            public static bool Enabled = true;
            internal const string Pack = "Architecture/Outer";
            // Loading step 5 places Architecture/Distance and Architecture/FarBand.
            internal const int AfterStep = 6;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void StartOuterStreets()
        {
            if (!OuterStreets.Enabled || ScriptedRun || SceneManager.GetActiveScene().name != "Prague") return;
            new GameObject("Outer streets loader").AddComponent<OuterStreetsLoader>();
        }

        sealed class OuterStreetsLoader : MonoBehaviour
        {
            PragueGame game;
            float waited;

            void Update()
            {
                if (!game) game = FindFirstObjectByType<PragueGame>();
                waited += Time.unscaledDeltaTime;
                if (!game)
                {
                    // PragueGame boots in the same frame; give up quietly if it never appears.
                    if (waited > 30) Destroy(gameObject);
                    return;
                }
                if (game.State == Mode.Error)
                {
                    Destroy(gameObject);
                    return;
                }
                if (game.Progress < OuterStreets.AfterStep || game.art == null) return;
                try
                {
                    game.art.Load(OuterStreets.Pack, game.transform);
                }
                catch (Exception error)
                {
                    // The district still drives without the outer scenery.
                    Debug.LogWarning("Outer streets not loaded: " + error.Message);
                }
                Destroy(gameObject);
            }
        }
    }
}
