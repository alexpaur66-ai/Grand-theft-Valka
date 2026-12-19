using System;
using System.Collections.Generic;

namespace PragueDrive
{
    // The respray garage's rules, kept free of Unity types so a dotnet check
    // can run them. A session starts when the car stands in the bay, holds the
    // finish on offer, and either charges the wallet and repaints, or does
    // nothing. Prices are design values, not measurements of any real garage.
    internal sealed class RespraySession
    {
        internal const int RespraySeconds = 2;
        internal const int PaintPrice = 350;
        internal const int DentsOnlyPrice = 150;

        readonly Wallet wallet;
        readonly IReadOnlyList<string> names;
        readonly int current;
        readonly Action<int> setPaint;
        readonly Action repairDents;

        internal int Choice { get; private set; }
        internal bool Done { get; private set; }

        internal RespraySession(Wallet wallet, IReadOnlyList<string> names, int current,
            Action<int> setPaint, Action repairDents)
        {
            if (names.Count == 0) throw new ArgumentException("No finishes", nameof(names));
            this.wallet = wallet;
            this.names = names;
            this.current = current;
            this.setPaint = setPaint;
            this.repairDents = repairDents;
            Choice = current;
        }

        internal bool KeepsColour => Choice == current;
        internal int Price => KeepsColour ? DentsOnlyPrice : PaintPrice;
        internal string Offer => (KeepsColour ? "Keep " + names[Choice] + " and fix the dents" : "Respray " + names[Choice]) +
                                 ": " + Wallet.Format(Price);

        internal void Next() => Choice = (Choice + 1) % names.Count;

        // Charges the wallet, then repaints and clears the dents. Returns the
        // line to show. A wallet that is too short changes nothing.
        internal string Pay()
        {
            if (Done) return "";
            if (!wallet.Spend(Price, KeepsColour ? "Dent repair" : "Respray"))
                return "Not enough money: " + Offer + "    /    Wallet " + wallet.Text;
            if (!KeepsColour) setPaint(Choice);
            repairDents();
            Done = true;
            return (KeepsColour ? "Dents fixed" : names[Choice] + " sprayed") + "    /    Wallet " + wallet.Text;
        }

        // Finish names for a body, read by stepping its palette once round and
        // putting it back. cycle returns the new finish name, index the current one.
        internal static List<string> Names(Func<string> cycle, Func<int> index, Action<int> select)
        {
            int start = index();
            var seen = new List<string>();
            for (int guard = 0; guard < 32; guard++)
            {
                seen.Add(cycle());
                if (index() == start) break;
            }
            // The k-th cycle landed on finish (start + k) % count.
            int n = seen.Count;
            var byIndex = new string[n];
            for (int k = 0; k < n; k++) byIndex[(start + k + 1) % n] = seen[k];
            select(start);
            return new List<string>(byIndex);
        }
    }
}
