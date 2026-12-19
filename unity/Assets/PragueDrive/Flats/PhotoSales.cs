using System;
using System.Collections.Generic;

namespace PragueDrive
{
    // The photo-selling odd job. Fotografie buys photographs of the guide's
    // listed spots (the framed views in photo mode) and pays into the
    // session Wallet. Snapshots of anything else are not wanted.
    //
    // Pure C#: no Unity types, files, network or save data. Prices are
    // invented for the game, not taken from any real shop. A spot pays in
    // full the first time it is sold and a small amount for repeats, so the
    // job rewards walking to new places.
    internal sealed class PhotoSales
    {
        internal const int First = 90, Repeat = 25, BlueHourBonus = 20, NightBonus = 30, Capacity = 24;

        readonly struct Shot
        {
            internal readonly string Subject, Light;
            internal Shot(string subject, string light) { Subject = subject; Light = light; }
        }

        readonly List<Shot> waiting = new List<Shot>(Capacity);
        readonly HashSet<string> sold = new HashSet<string>();

        // The odd job can be switched off; nothing is recorded or offered then.
        internal bool Enabled { get; set; } = true;
        internal int Waiting => waiting.Count;
        internal int SoldSpots => sold.Count;

        static int Bonus(string light) =>
            light == "Blue hour" ? BlueHourBonus : light == "Moonlight" ? NightBonus : 0;

        static int Pay(string light, bool repeat) => repeat ? Repeat : First + Bonus(light);

        // A framed photo of a listed spot was taken. Returns what the shop
        // would pay for it now, or -1 when the job is off or the title is empty.
        internal int Note(string subject, string light)
        {
            if (!Enabled || string.IsNullOrEmpty(subject)) return -1;
            bool repeat = sold.Contains(subject) || Has(subject);
            if (waiting.Count == Capacity) waiting.RemoveAt(0);
            waiting.Add(new Shot(subject, light ?? ""));
            return Pay(light, repeat);
        }

        bool Has(string subject)
        {
            foreach (var shot in waiting)
                if (shot.Subject == subject) return true;
            return false;
        }

        // What selling everything now would pay: taken in order, the first
        // photo of each unsold spot at full price and the rest as repeats.
        internal int Total
        {
            get
            {
                int total = 0;
                var seen = new HashSet<string>(sold);
                foreach (var shot in waiting) total += Pay(shot.Light, !seen.Add(shot.Subject));
                return total;
            }
        }

        internal string Prompt(string wallet) => !Enabled ? "" : waiting.Count == 0
            ? "E    Sell photos: none to sell. Frame a listed view in photo mode    /    T next    Esc cancel"
            : $"E    Sell {waiting.Count} photo{(waiting.Count == 1 ? "" : "s")} for {Wallet.Format(Total)}    /    T next    Esc cancel    ·    wallet {wallet}";

        // Pays out every waiting photo and returns the status line.
        internal string Sell(Wallet wallet)
        {
            if (wallet == null) throw new ArgumentNullException(nameof(wallet));
            if (!Enabled) return "";
            if (waiting.Count == 0) return "Fotografie only buys framed photos of the listed views";
            int count = waiting.Count, pay = Total;
            foreach (var shot in waiting) sold.Add(shot.Subject);
            waiting.Clear();
            wallet.Earn(pay);
            return $"Sold {count} photo{(count == 1 ? "" : "s")}    +{Wallet.Format(pay)}    /    wallet {wallet.Text}";
        }
    }
}
