using UnityEngine;

namespace PragueDrive
{
    // Street side of the print locker. Installed by install.py into
    // Assets/PragueDrive/Runtime. Uses the existing E / A interaction,
    // Shift+E to replace a waiting print and Esc / B to cancel.
    internal sealed partial class FlatView
    {
        readonly PrintLocker<Texture2D> locker;

        static bool LockerReach(WalkModel street) =>
            street != null && street.Active && PrintLocker<Texture2D>.InReach(street.X, street.Z, street.Yaw);

        string LockerPrompt(WalkModel street) => locker.Prompt(LockerReach(street), latest);

        string UseLocker(WalkModel street, bool replace) =>
            locker.Use(LockerReach(street), replace, latest, latest ? latest.width : 0, latest ? latest.height : 0,
                       (paper, w, h) => rack.Offer(paper, w, h, PrintOrigin.ShopPrint));

        bool CancelLockerChoice() => locker.Cancel();
    }
}
