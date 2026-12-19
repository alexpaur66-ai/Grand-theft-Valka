using System;
using PragueDrive;

static class Program
{
    static int fails;
    static void Ok(bool c, string n) { Console.WriteLine((c ? "PASS " : "FAIL ") + n); if (!c) fails++; }

    static int Main()
    {
        var w = new Wallet();
        int start = w.Crowns;
        int next = KioskMenu.Buy(w, 0, out var msg);
        Ok(w.Crowns == start - KioskMenu.Items[0].Price, "purchase drops the wallet by the price");
        Ok(next == 1 && msg.StartsWith("Bought"), "offer advances after a purchase");
        Ok(w.Ledger.Count == 1 && w.Ledger[0].Crowns == -KioskMenu.Items[0].Price, "ledger records the spend");
        var poor = new Wallet(); poor.Spend(poor.Crowns - 10);
        int c = poor.Crowns;
        int again = KioskMenu.Buy(poor, 2, out msg);
        Ok(poor.Crowns == c && again == 2 && msg.StartsWith("Not enough"), "too little money buys nothing");
        Ok(KioskMenu.Buy(new Wallet(), 7, out _) == 0, "choice wraps");
        foreach (var s in KioskMenu.Stalls)
        {
            Ok(KioskMenu.Nearest(s.X + 1, s.Z) is KioskMenu.Stall n && n.Id == s.Id, s.Id + " reached from 1 m");
            Ok(KioskMenu.Nearest(s.X + 4, s.Z) == null || KioskMenu.Nearest(s.X + 4, s.Z)?.Id != s.Id, s.Id + " not reached from 4 m");
        }
        var st = KioskMenu.Stalls[0];
        Ok(!KioskMenu.EBelongsToKiosk(st.X, st.Z, true), "E does not fire near a parked car");
        Ok(KioskMenu.EBelongsToKiosk(st.X, st.Z, false), "E fires at a stall with no parked car");
        Ok(!KioskMenu.EBelongsToKiosk(KioskMenu.CafeX + 2, KioskMenu.CafeZ, false), "E does not fire at the café door");
        foreach (var s in KioskMenu.Stalls)
            Ok(Math.Sqrt(Math.Pow(s.X - KioskMenu.CafeX, 2) + Math.Pow(s.Z - KioskMenu.CafeZ, 2)) > KioskMenu.CafeClear + KioskMenu.Reach,
               s.Id + " is clear of the café door");
        Console.WriteLine(fails == 0 ? "ALL PASS" : fails + " FAILED");
        return fails == 0 ? 0 : 1;
    }
}
