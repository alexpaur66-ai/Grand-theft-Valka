using System;

namespace PragueDrive
{
    // The photo-selling odd job without Unity: pricing, the sale into the
    // Wallet, the switch, and the print-shop menu choice that triggers it.
    static class P
    {
        static int fails;

        static void Check(bool ok, string what)
        {
            Console.WriteLine($"{(ok ? "PASS" : "FAIL")}  {what}");
            if (!ok) fails++;
        }

        sealed class Photo { }

        static void Main()
        {
            Pricing();
            Sale();
            Switch();
            Menu();
            Environment.Exit(fails);
        }

        static void Pricing()
        {
            var sales = new PhotoSales();
            Check(sales.Note("Anděl glass", "Afternoon") == 90, "first afternoon view of a spot is quoted 90 Kč");
            Check(sales.Note("Anděl shops", "Blue hour") == 110, "blue hour adds 20 Kč");
            Check(sales.Note("Na Knížecí lights", "Moonlight") == 120, "moonlight adds 30 Kč");
            Check(sales.Note("Anděl glass", "Afternoon") == 25, "a second photo of the same spot waiting is quoted 25 Kč");
            Check(sales.Waiting == 4 && sales.Total == 90 + 110 + 120 + 25, "total pays in the order taken (345 Kč)");
            Check(sales.Note("", "Afternoon") == -1 && sales.Note(null, null) == -1 && sales.Waiting == 4,
                  "a snapshot with no listed view is not recorded or quoted");
            var full = new PhotoSales();
            for (int i = 0; i < PhotoSales.Capacity + 5; i++) full.Note("Spot " + i, "Afternoon");
            Check(full.Waiting == PhotoSales.Capacity, "the shop remembers at most 24 photos, dropping the oldest");
        }

        static void Sale()
        {
            var wallet = new Wallet();
            var sales = new PhotoSales();
            Check(sales.Sell(wallet).StartsWith("Fotografie only buys") && wallet.Crowns == Wallet.Start,
                  "selling with nothing waiting pays nothing and says what the shop wants");
            sales.Note("Anděl glass", "Afternoon");
            sales.Note("Anděl shops", "Blue hour");
            Check(sales.Prompt(wallet.Text).Contains("Sell 2 photos for 200 Kč"), "the prompt names count and total");
            string said = sales.Sell(wallet);
            Check(wallet.Crowns == Wallet.Start + 200 && said.Contains("+200 Kč") && said.Contains("600 Kč"),
                  "the sale adds 200 Kč to the café's Wallet and reports it");
            Check(sales.Waiting == 0 && sales.SoldSpots == 2, "sold photos leave the queue and the spots are remembered");
            Check(sales.Note("Anděl glass", "Afternoon") == 25, "an already sold spot now pays the 25 Kč repeat price");
            Check(sales.Note("Anděl shops", "Blue hour") == 25 && sales.Total == 50, "repeat prices do not depend on light");
            sales.Sell(wallet);
            Check(wallet.Crowns == Wallet.Start + 250, "repeats pay 50 Kč in all");
            Check(wallet.Spend(55), "the earned money can be spent at the café");
        }

        static void Switch()
        {
            var sales = new PhotoSales { Enabled = false };
            var wallet = new Wallet();
            Check(sales.Note("Anděl glass", "Afternoon") == -1 && sales.Waiting == 0, "switched off: nothing is recorded");
            Check(sales.Prompt("0 Kč") == "" && sales.Sell(wallet) == "" && wallet.Crowns == Wallet.Start,
                  "switched off: no prompt and no payment");
            sales.Enabled = true;
            Check(sales.Note("Anděl glass", "Afternoon") == 90, "switched back on: photos count again");
        }

        static void Menu()
        {
            int released = 0;
            var desk = new PrintShopDesk<Photo>(_ => released++);
            desk.Keep(new Photo());
            // Off by default: the menu is photo, sample, as before.
            desk.Use();
            desk.Next();
            Check(desk.ChoosingSample && !desk.ChoosingSell, "off: choices are photo then sample");
            desk.Next();
            Check(desk.Candidate != null && !desk.ChoosingSell, "off: the menu wraps around without a sell choice");
            desk.Cancel();

            desk.SellOption = true;
            desk.Use();
            Check(desk.Next() == "Sample print", "on: second choice is the sample");
            Check(desk.Next() == "Sell photos" && desk.ChoosingSell && !desk.ChoosingSample, "on: third choice is selling");
            Check(desk.Prompt(true, false).StartsWith("E   Sell photos"), "the desk prompt names the sell choice");
            Check(desk.Showing == null && !desk.ShowingSample, "the wall shows what already hangs, not a candidate");
            Check(desk.Use() == "" && desk.TakeSellRequest() && !desk.TakeSellRequest(), "confirming raises one sell request");
            Check(desk.State == PrintShopDesk<Photo>.Mode.Browsing && desk.Hung == null && !desk.SampleHung,
                  "selling does not hang a print");
            desk.Use();
            desk.Next(); desk.Next();
            desk.SellOption = false;
            Check(!desk.ChoosingSell && desk.ChoosingSample, "switching off while on the sell choice falls back to the sample");
            Check(released == 0, "the menu never releases kept photos");
        }
    }
}
