using System;
using System.Collections.Generic;
using System.Globalization;

namespace PragueDrive
{
    // Money carried on foot for this session, shared by the café and the odd
    // jobs. There is no saving. Amounts are whole crowns. Every change is
    // written to a short ledger so the corner readout can show where it came from.
    internal sealed class Wallet
    {
        internal const int Start = 400;
        internal const int LedgerSize = 5;

        internal readonly struct Entry
        {
            internal readonly int Crowns;
            internal readonly string Why;
            internal Entry(int crowns, string why) { Crowns = crowns; Why = why; }
            internal string Text => (Crowns >= 0 ? "+" : "-") + Format(Math.Abs(Crowns)) + "  " + Why;
        }

        // The one wallet every job and shop uses. Check programs make their own.
        internal static readonly Wallet Session = new Wallet();

        readonly List<Entry> ledger = new List<Entry>();

        internal int Crowns { get; private set; } = Start;
        // Bumped on every change so a readout can show a short flash.
        internal int Changes { get; private set; }
        // Newest first, at most LedgerSize entries.
        internal IReadOnlyList<Entry> Ledger => ledger;

        internal bool Spend(int crowns, string why = "Purchase")
        {
            if (crowns < 0) throw new ArgumentOutOfRangeException(nameof(crowns));
            if (crowns > Crowns) return false;
            Crowns -= crowns;
            Record(-crowns, why);
            return true;
        }

        internal void Earn(int crowns, string why = "Earned")
        {
            if (crowns < 0) throw new ArgumentOutOfRangeException(nameof(crowns));
            Crowns += crowns;
            Record(crowns, why);
        }

        void Record(int crowns, string why)
        {
            Changes++;
            if (crowns == 0) return;
            ledger.Insert(0, new Entry(crowns, string.IsNullOrEmpty(why) ? "-" : why));
            if (ledger.Count > LedgerSize) ledger.RemoveAt(LedgerSize);
        }

        internal string Text => Format(Crowns);
        internal static string Format(int crowns) => crowns.ToString(CultureInfo.InvariantCulture) + " Kč";
    }
}
