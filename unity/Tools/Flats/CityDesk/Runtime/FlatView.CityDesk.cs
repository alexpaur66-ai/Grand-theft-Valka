using UnityEngine;

namespace PragueDrive
{
    // Contact sheet on the photographer's desk (unity/Tools/Flats/CityDesk).
    // Only textures this drive already made are shown: shop prints waiting
    // for a frame, prints on either wall, exposures kept at Fotografie and
    // the latest shot. Nothing is loaded from disk except the original
    // proof sheet in Resources. The sheet never owns a texture.
    internal sealed partial class FlatView
    {
        readonly CityContactSheet<Texture2D> sheet = new CityContactSheet<Texture2D>();
        Texture2D proof;

        internal CityContactSheet<Texture2D> DeskSheet => sheet.Reading ? sheet : null;
        internal Texture2D DeskProof
        {
            get
            {
                if (!sheet.Proof) return null;
                if (!proof) proof = Resources.Load<Texture2D>("Flats/CityDeskProof");
                return proof;
            }
        }

        bool AtDesk => CityContactSheet<Texture2D>.Owns(visit.City, Inside);
        string DeskPrompt(bool pad) => CityContactSheet<Texture2D>.Prompt(sheet.Reading, pad);

        string ToggleDesk()
        {
            if (sheet.Close()) return "Back to the room";
            sheet.Begin();
            for (int i = 0; i < rack.Offered; i++)
                if (rack.OfferAt(i, out var print, out int w, out int h) && print) sheet.Add(print, w, h, SheetSource.ShopPrint);
            foreach (var slot in WallPrintRack<Texture2D>.Slots)
            {
                var hung = rack.Hung(slot.Id);
                if (hung) sheet.Add(hung, hung.width, hung.height, SheetSource.Hung);
            }
            for (int i = 0; i < desk.Count; i++)
            {
                var kept = desk.RecentAt(i);
                if (kept) sheet.Add(kept, kept.width, kept.height, SheetSource.Kept);
            }
            if (latest) sheet.Add(latest, latest.width, latest.height, SheetSource.Latest);
            return sheet.Open();
        }

        internal bool CloseDeskSheet() => sheet.Close();

        void StepDesk()
        {
            if (sheet.Reading) sheet.Step(AtDesk && !ChoosingPrint, t => t);
        }
    }
}
