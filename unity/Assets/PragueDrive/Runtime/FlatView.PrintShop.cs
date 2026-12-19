using UnityEngine;

namespace PragueDrive
{
    internal sealed partial class FlatView
    {
        const string Counter = "counter", Table = "lamp", Print = "print", Cameras = "cameras";
        static readonly string[] ShopActions = { Counter, Table, Print, Cameras };
        readonly Home shop = new Home();
        readonly PrintShopDesk<Texture2D> desk;
        Texture2D sample;
        bool inspecting;

        internal bool InShop => Inside != null && Inside == visit.Shop;
        bool ChoosingShopPrint => InShop && desk.State == PrintShopDesk<Texture2D>.Mode.Choosing;
        internal Texture2D InspectedPrint => inspecting ? (desk.SampleHung ? sample : desk.Hung) : null;

        internal bool CloseShopInspection()
        {
            if (!inspecting) return false;
            inspecting = false;
            return true;
        }

        string ShopTarget()
        {
            if (!InShop || !Person.Active) return "";
            var position = new System.Numerics.Vector2(Person.X, Person.Z);
            float closest = 1.16f * 1.16f;
            string target = "";
            foreach (string action in ShopActions)
            {
                float distance = System.Numerics.Vector2.DistanceSquared(position, Inside.Places[action]);
                if (distance >= closest) continue;
                closest = distance;
                target = action;
            }
            return target;
        }

        string ShopPrompt()
        {
            if (inspecting) return "E or Esc    Close the print";
            SyncSell();
            string target = ShopTarget();
            return target switch
            {
                Print => desk.Hung || desk.SampleHung ? "E    Inspect the print" : "E    Look at the prints",
                Cameras => "E    Look at the cameras",
                _ when desk.ChoosingSell => Sales.Prompt(Wallet.Text),
                Counter when Sales.Enabled && desk.State == PrintShopDesk<Texture2D>.Mode.Browsing =>
                    "E    Order a print or sell photos",
                _ => desk.Prompt(target == Counter, target == Table)
            };
        }

        string UseShop()
        {
            if (CloseShopInspection()) return "Print view closed";
            switch (ShopTarget())
            {
                case Counter:
                    SyncSell();
                    bool confirmed = desk.State == PrintShopDesk<Texture2D>.Mode.Choosing;
                    string order = desk.Use();
                    ShowShopPrint();
                    if (desk.TakeSellRequest()) return PhotoHuntHook.Claim(Sales.Sell(Wallet), Wallet);
                    if (confirmed)
                    {
                        var paper = desk.SampleHung ? SamplePrint() : desk.Hung;
                        if (paper && rack.Offer(paper, paper.width, paper.height,
                                               desk.SampleHung ? PrintOrigin.ShopSample : PrintOrigin.ShopPrint))
                            return "Print ready    /    Shift+E at a home frame";
                    }
                    return order;
                case Table:
                    string light = desk.ToggleLight();
                    Inside.Lamp = desk.LightTable;
                    return light;
                case Print:
                    inspecting = desk.Hung || desk.SampleHung;
                    return inspecting ? "E or Esc    Close the print" : "Try the counter for a print of your own";
                case Cameras:
                    return "Vintage cameras    /    Rangefinder, twin-lens reflex and compact";
                default:
                    return "Walk close to the counter, light table or display";
            }
        }

        internal string NextShopPhoto()
        {
            if (ShopTarget() != Counter) return "E    Choose a print at the counter";
            SyncSell();
            string message = desk.Next();
            if (message.Length == 0) return "E    Choose a print at the counter";
            ShowShopPrint();
            return message;
        }

        void UpdateShop()
        {
            string target = ShopTarget();
            if (target != Print) CloseShopInspection();
            if (target != Counter) CancelShopChoice();
        }

        bool CancelShopChoice()
        {
            if (!ChoosingShopPrint) return false;
            desk.Cancel();
            ShowShopPrint();
            return true;
        }

        void LeaveShop()
        {
            CloseShopInspection();
            CancelShopChoice();
        }

        void ShowShopPrint()
        {
            if (shop.Frame) MountPrint(shop.Frame, desk.ShowingSample ? SamplePrint() : desk.Showing);
        }

        Texture2D SamplePrint()
        {
            if (sample) return sample;
            sample = new Texture2D(PrintShopSample.Width, PrintShopSample.Height, TextureFormat.RGBA32, true, false)
                { name = "Fotografie sample print", wrapMode = TextureWrapMode.Clamp };
            sample.LoadRawTextureData(PrintShopSample.Pixels());
            sample.Apply(true, true);
            return sample;
        }
    }
}
