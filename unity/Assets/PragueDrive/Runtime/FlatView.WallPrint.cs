using UnityEngine;

namespace PragueDrive
{
    internal sealed partial class FlatView
    {
        readonly WallPrintRack<Texture2D> rack;

        string HomeSlot => home == hill ? "hill.sofa" : "city.hall";
        internal bool ChoosingWallPrint => rack.Choosing;

        string WallPrintPrompt(bool pad)
        {
            if (pad) return latest ? "A  Frame latest    X  Pick a print" : "X  Pick a print    View  Photo";
            return latest ? "E  Frame latest    Shift+E  Pick a print" : "Shift+E  Pick a print    U  Photo";
        }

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
