using UnityEngine;

namespace PragueDrive
{
    internal sealed partial class FlatView
    {
        readonly WallPrintRack<Texture2D> rack;

        string HomeSlot => home == hill ? "hill.sofa" : "city.hall";
        internal bool ChoosingWallPrint => rack.Choosing;

        string WallPrintPrompt() => latest ? "E   Frame latest photo    Shift+E   Shop prints"
            : "Shift+E   Shop prints    U   Take a photo";

        string UseHomeFrame(bool chooseShopPrint)
        {
            if (!home.Frame) return "Picture frame unavailable";
            if (ChoosingWallPrint)
            {
                if (chooseShopPrint) return rack.ChoicePrompt;
                string message = rack.Confirm();
                RefreshHomeFrame();
                return message;
            }
            if (chooseShopPrint)
            {
                string message = rack.Begin(HomeSlot);
                if (ChoosingWallPrint) RefreshHomeFrame();
                return message;
            }
            if (!latest) return "U    Take a photograph first";
            if (!rack.FrameLatest(HomeSlot, latest, latest.width, latest.height)) return "Picture frame unavailable";
            RefreshHomeFrame();
            return "Your photograph is on the wall for this drive";
        }

        internal void NextWallPrint()
        {
            rack.Next();
            RefreshHomeFrame();
        }

        internal bool CancelWallPrintChoice()
        {
            if (!rack.Cancel()) return false;
            RefreshHomeFrame();
            return true;
        }

        void RefreshHomeFrame()
        {
            if (home.Frame) MountPrint(home.Frame, ChoosingWallPrint ? rack.Candidate : rack.Hung(HomeSlot));
        }
    }
}
