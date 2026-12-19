using System;
using System.Globalization;

namespace PragueDrive
{
    // Money carried on foot for this session. There is no saving and no way
    // to earn yet; odd jobs are a later packet. Amounts are whole crowns.
    internal sealed class Wallet
    {
        internal const int Start = 400;
        internal int Crowns { get; private set; } = Start;

        internal bool Spend(int crowns)
        {
            if (crowns < 0) throw new ArgumentOutOfRangeException(nameof(crowns));
            if (crowns > Crowns) return false;
            Crowns -= crowns;
            return true;
        }

        internal void Earn(int crowns)
        {
            if (crowns < 0) throw new ArgumentOutOfRangeException(nameof(crowns));
            Crowns += crowns;
        }

        internal string Text => Format(Crowns);
        internal static string Format(int crowns) => crowns.ToString(CultureInfo.InvariantCulture) + " Kč";
    }

    // The fictional Plzeňská café. One order at a time: choose at the till,
    // pay, wait while it is made, pick it up from the end of the counter and
    // put it down at a table, or walk out with it. The menu and prices are
    // invented for the game.
    internal sealed class CafeCounter
    {
        internal enum Mode { Idle, Choosing, Making, Ready, Carrying }
        internal enum Serving { Cup, Pastry, Sandwich }

        internal readonly struct Item
        {
            internal readonly string Name;
            internal readonly int Price;
            internal readonly float Making, Lingering;
            internal readonly Serving Serving;
            internal Item(string name, int price, float making, float lingering, Serving serving)
            {
                Name = name; Price = price; Making = making; Lingering = lingering; Serving = serving;
            }
            internal string Lower => Name.ToLowerInvariant();
        }

        internal static readonly Item[] Menu =
        {
            new Item("Espresso", 55, 5, 25, Serving.Cup),
            new Item("Cappuccino", 79, 9, 45, Serving.Cup),
            new Item("Hot chocolate", 69, 8, 45, Serving.Cup),
            new Item("Koláč", 45, 2, 35, Serving.Pastry),
            new Item("Chlebíček", 49, 2, 35, Serving.Sandwich),
        };

        internal const int Tables = 4;
        readonly Wallet wallet;
        readonly Action changed;
        int choice;
        float making;
        internal Mode State { get; private set; }
        internal Item Order { get; private set; }
        internal Item Choice => Menu[choice];
        internal int Table { get; private set; } = -1;
        internal Item OnTable { get; private set; }
        float lingering;

        internal CafeCounter(Wallet wallet, Action changed = null)
        {
            this.wallet = wallet ?? throw new ArgumentNullException(nameof(wallet));
            this.changed = changed;
        }

        internal Wallet Wallet => wallet;
        internal float MakingLeft => State == Mode.Making ? making : 0;

        // What stands on the counter's pickup spot, or on a table.
        internal bool ShowsAtCounter(Serving s) => State == Mode.Ready && Order.Serving == s;
        internal bool ShowsAt(int table, Serving s) => Table == table && OnTable.Serving == s;

        internal string Prompt(bool atTill, bool atPickup, int table)
        {
            switch (State)
            {
                case Mode.Choosing when atTill:
                    return $"{Choice.Name}  {Wallet.Format(Choice.Price)}    /    T next    E pay    ·    wallet {wallet.Text}";
                case Mode.Making when atTill || atPickup:
                    return $"Your {Order.Lower} is being made…";
                case Mode.Ready when atTill || atPickup:
                    return $"E    Pick up your {Order.Lower}";
                case Mode.Carrying when table >= 0:
                    return $"E    Put your {Order.Lower} on the table";
                case Mode.Carrying when atTill || atPickup:
                    return $"Find a table for your {Order.Lower}, or take it outside";
            }
            if (table >= 0 && table == Table) return $"E    Finish your {OnTable.Lower}";
            if (atTill) return State == Mode.Idle ? $"E    Order    ·    wallet {wallet.Text}" : "";
            return "";
        }

        internal string Use(bool atTill, bool atPickup, int table)
        {
            switch (State)
            {
                case Mode.Idle when atTill:
                    choice = 0;
                    State = Mode.Choosing;
                    return Prompt(true, false, -1);
                case Mode.Choosing when atTill:
                    var item = Choice;
                    if (!wallet.Spend(item.Price))
                        return $"Not enough money for the {item.Lower}    ·    wallet {wallet.Text}";
                    Order = item;
                    making = item.Making;
                    State = Mode.Making;
                    return $"Paid {Wallet.Format(item.Price)}    /    Your {item.Lower} will be ready at the end of the counter";
                case Mode.Making when atTill || atPickup:
                    return Prompt(true, false, -1);
                case Mode.Ready when atTill || atPickup:
                    State = Mode.Carrying;
                    changed?.Invoke();
                    return $"Find a table for your {Order.Lower}, or take it outside";
                case Mode.Carrying when table >= 0:
                    Table = table;
                    OnTable = Order;
                    lingering = Order.Lingering;
                    State = Mode.Idle;
                    changed?.Invoke();
                    return $"Your {OnTable.Lower} is on the table    /    E here to finish it";
            }
            if (table >= 0 && table == Table) return Finish();
            if (table >= 0) return "Order at the till first";
            return atTill || atPickup ? "" : "Walk up to the till to order";
        }

        internal string Next()
        {
            if (State != Mode.Choosing) return "";
            choice = (choice + 1) % Menu.Length;
            return Prompt(true, false, -1);
        }

        internal bool Cancel()
        {
            if (State != Mode.Choosing) return false;
            State = Mode.Idle;
            return true;
        }

        internal void Step(float dt)
        {
            if (State == Mode.Making)
            {
                making -= dt;
                if (making <= 0)
                {
                    making = 0;
                    State = Mode.Ready;
                    changed?.Invoke();
                }
            }
            if (Table >= 0)
            {
                lingering -= dt;
                if (lingering <= 0) Finish();
            }
        }

        string Finish()
        {
            if (Table < 0) return "";
            string done = OnTable.Serving == Serving.Cup ? "You finish your " + OnTable.Lower
                : "You finish the " + OnTable.Lower;
            Table = -1;
            changed?.Invoke();
            return done;
        }

        // Leaving with an order in hand takes it away. A paid order that is
        // still on the counter waits there for the next visit.
        internal string Leave()
        {
            Cancel();
            string message = "";
            if (State == Mode.Carrying)
            {
                message = $"Took the {Order.Lower} to go";
                State = Mode.Idle;
            }
            if (Table >= 0) Table = -1;
            changed?.Invoke();
            return message;
        }
    }
}
