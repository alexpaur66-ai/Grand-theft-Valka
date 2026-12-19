using System;
using System.Collections.Generic;

namespace PragueDrive
{
    // Corner-kiosk snacks (packet N4). Pure logic, no Unity types, so a check
    // program can run it. Prices and items are DESIGN values, not real tariffs.
    // Stall positions: see the label on each stall.
    internal static class KioskMenu
    {
        internal const float Reach = 3f;        // m from the stall point to press E
        internal const float ParkedClear = 5f;  // E belongs to a parked car inside this
        internal const float CafeClear = 6f;    // E belongs to the café door inside this
        // Café door (flat frame of Flats/Cafe build, game metres; see Flats/CafeCounter.cs).
        internal const float CafeX = -43.691f, CafeZ = 13.479f;

        internal readonly struct Item
        {
            internal readonly string Name; internal readonly int Price;
            internal Item(string name, int price) { Name = name; Price = price; }
        }

        internal readonly struct Stall
        {
            internal readonly string Id, Name, Source; internal readonly float X, Z;
            internal Stall(string id, string name, float x, float z, string source)
            { Id = id; Name = name; X = x; Z = z; Source = source; }
        }

        // DESIGN prices in Kč, invented for the game; no real shop's price list.
        internal static readonly Item[] Items =
        {
            new Item("Bottle of water", 25), new Item("Lemonade", 35),
            new Item("Sausage roll", 45), new Item("Pastry", 39),
        };

        // Positions measured from OpenStreetMap (ODbL, (c) OpenStreetMap contributors).
        // Names are generic design text: no brand is used. Door/pavement side is unknown.
        internal static readonly Stall[] Stalls =
        {
            new Stall("grocery", "Corner grocery", -93f, -1711f, "OSM node 6066759121 via CornerShops/shops.json (PR 395)"),
            new Stall("bar", "Corner bar hatch", -91f, -1701f, "OSM node 6066758524 via CornerShops/shops.json (PR 395)"),
            new Stall("andel-kiosk", "Anděl kiosk", -107.74f, 36.60f, "OSM way 651254368 (kiosk), projected with Tools/Smichov/data/projection.py"),
        };

        internal static Stall? Nearest(float x, float z)
        {
            Stall? best = null; float bd = Reach * Reach;
            foreach (var s in Stalls)
            {
                float d = (s.X - x) * (s.X - x) + (s.Z - z) * (s.Z - z);
                if (d <= bd) { bd = d; best = s; }
            }
            return best;
        }

        // E is shared. A parked car or the café door that is closer wins, so a
        // snack counter never fires there.
        internal static bool EBelongsToKiosk(float x, float z, bool parkedCarNear)
        {
            if (parkedCarNear) return false;
            float dx = x - CafeX, dz = z - CafeZ;
            return dx * dx + dz * dz > CafeClear * CafeClear;
        }

        internal static string Prompt(Item item, Wallet wallet) =>
            "E    Buy " + item.Name + " " + Wallet.Format(item.Price) + "    /    wallet " + wallet.Text;

        // Sells the item at 'choice' (wraps) and returns the next choice.
        internal static int Buy(Wallet wallet, int choice, out string message)
        {
            int i = ((choice % Items.Length) + Items.Length) % Items.Length;
            var item = Items[i];
            if (!wallet.Spend(item.Price, item.Name)) { message = "Not enough money for " + item.Name; return i; }
            message = "Bought " + item.Name + "    -" + Wallet.Format(item.Price) + "    /    wallet " + wallet.Text;
            return (i + 1) % Items.Length;
        }
    }
}
