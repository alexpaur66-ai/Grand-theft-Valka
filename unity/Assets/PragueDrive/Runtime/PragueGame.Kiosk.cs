using System;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace PragueDrive
{
    // Packet N4: walk up to a corner kiosk, press E, buy the offered snack from
    // the shared wallet. Starts itself; no PragueGame.cs hook. Each purchase
    // moves the offer to the next item. Prices are design values.
    public sealed partial class PragueGame
    {
        /// <summary>Off-switch for kiosk snacks. Default on.</summary>
        public static bool KioskSnacks = true;

        int kioskChoice;
        bool kioskBroken;
        internal string KioskHint { get; private set; } = "";

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void BootKiosk()
        {
            // The plain flag string: PragueSmokeChecks exists only in the built game.
            if (!KioskSnacks || ScriptedRun || SceneManager.GetActiveScene().name != "Prague") return;
            foreach (var a in Environment.GetCommandLineArgs()) if (a == "--prague-smoke") return;
            if (FindFirstObjectByType<KioskRunner>()) return;
            new GameObject("Kiosk snacks").AddComponent<KioskRunner>();
        }

        internal void StepKiosk()
        {
            KioskHint = "";
            if (!KioskSnacks || kioskBroken || Progress < Steps || walk == null) return;
            try
            {
                if (State != Mode.Driving || !OnFoot || InTransit || Indoors || seats.Active || CanEnter ||
                    Interaction.Length != 0 || InCafe || Notice.Length != 0) return;
                var stall = KioskMenu.Nearest(walk.X, walk.Z);
                if (stall == null) return;
                bool parked = takeFleet?.Nearest(walk.X, walk.Z) != null || takeFleet?.Target != null;
                if (!KioskMenu.EBelongsToKiosk(walk.X, walk.Z, parked)) return;
                var wallet = Wallet.Session;
                if (Pressed(KeyCode.E))
                {
                    kioskChoice = KioskMenu.Buy(wallet, kioskChoice, out string message);
                    Show(message);
                    return;
                }
                KioskHint = stall.Value.Name + "    /    " + KioskMenu.Prompt(KioskMenu.Items[kioskChoice], wallet);
            }
            catch (Exception error)
            {
                kioskBroken = true;
                Debug.LogException(error);
            }
        }
    }
}
