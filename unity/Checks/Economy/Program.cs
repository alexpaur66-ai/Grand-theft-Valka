using System;
using PragueDrive;

static class Program
{
    static int failures;
    static void Check(bool ok, string what) { Console.WriteLine((ok ? "PASS " : "FAIL ") + what); if (!ok) failures++; }

    static int Main()
    {
        var w = new Wallet();
        Check(w.Crowns == Wallet.Start && w.Text == "400 Kč" && w.Ledger.Count == 0, "starts with 400 Kč and an empty ledger");
        w.Earn(120, "Delivery");
        Check(w.Crowns == 520 && w.Ledger[0].Crowns == 120 && w.Ledger[0].Why == "Delivery", "earn adds and records");
        Check(w.Spend(55, "Café: Espresso") && w.Crowns == 465 && w.Ledger[0].Text == "-55 Kč  Café: Espresso", "spend subtracts, newest first");
        Check(!w.Spend(466) && w.Crowns == 465 && w.Ledger.Count == 2, "overspend refused, not recorded");
        for (int i = 0; i < 8; i++) w.Earn(1, "tip" + i);
        Check(w.Ledger.Count == Wallet.LedgerSize && w.Ledger[0].Why == "tip7" && w.Ledger[4].Why == "tip3", "ledger keeps the last five");
        int before = w.Changes; w.Earn(0, "zero");
        Check(w.Changes == before + 1 && w.Ledger[0].Why == "tip7", "zero earn flashes but is not listed");
        bool threw = false; try { w.Earn(-1); } catch (ArgumentOutOfRangeException) { threw = true; }
        Check(threw, "negative earn throws");
        Wallet.Session.Earn(10, "job A"); Wallet.Session.Earn(15, "job B");
        Check(Wallet.Session.Crowns == 425 && ReferenceEquals(Wallet.Session, Wallet.Session), "jobs share one session wallet");
        Console.WriteLine(failures == 0 ? "ALL PASS" : failures + " FAILED");
        return failures;
    }
}
