using System.Collections.Generic;
using UnityEngine;

namespace PragueDrive
{
    internal sealed partial class FlatView
    {
        const string Till = "counter", Pickup = "pickup";
        const float CafeReach = 1.16f;
        static readonly string[] CafeActions = { Till, Pickup, "table0", "table1", "table2", "table3" };
        static readonly string[] Servings = { "cup", "pastry", "sandwich" };
        readonly Home cafeRoom = new Home();
        readonly Dictionary<string, MeshRenderer> cafeParts = new Dictionary<string, MeshRenderer>();
        CafeCounter cafe;
        string cafeNews = "";

        internal readonly Wallet Wallet = Wallet.Session;
        internal bool InCafe => Inside != null && Inside == visit.Cafe;
        internal bool ChoosingCafeItem => InCafe && cafe.State == CafeCounter.Mode.Choosing;

        void SetUpCafe() => cafe = new CafeCounter(Wallet, ShowCafe);

        string CafeTarget()
        {
            if (!InCafe || !Person.Active) return "";
            var position = new System.Numerics.Vector2(Person.X, Person.Z);
            float closest = CafeReach * CafeReach;
            string target = "";
            foreach (string action in CafeActions)
            {
                if (!Inside.Places.TryGetValue(action, out var where)) continue;
                float distance = System.Numerics.Vector2.DistanceSquared(position, where);
                if (distance >= closest) continue;
                closest = distance;
                target = action;
            }
            return target;
        }

        static int TableOf(string target) =>
            target.Length == 6 && target.StartsWith("table") ? target[5] - '0' : -1;

        string CafePrompt()
        {
            string target = CafeTarget();
            string prompt = cafe.Prompt(target == Till, target == Pickup, TableOf(target));
            return prompt.Length > 0 || target.Length > 0 ? prompt : "";
        }

        string UseCafe()
        {
            string target = CafeTarget();
            string result = cafe.Use(target == Till, target == Pickup, TableOf(target));
            return result.Length > 0 ? result : "Walk up to the till to order";
        }

        internal string NextCafeItem()
        {
            if (CafeTarget() != Till) return "E    Order at the till";
            string next = cafe.Next();
            return next.Length > 0 ? next : CafePrompt();
        }

        void UpdateCafe(float dt)
        {
            var before = cafe.State;
            cafe.Step(dt);
            if (before == CafeCounter.Mode.Making && cafe.State == CafeCounter.Mode.Ready)
                cafeNews = "Your " + cafe.Order.Lower + " is ready at the end of the counter";
            if (CafeTarget() != Till) cafe.Cancel();
        }

        // One message per event, read once by the game after Step.
        internal string TakeNews()
        {
            string news = cafeNews;
            cafeNews = "";
            return news;
        }

        string LeaveCafe()
        {
            cafeNews = "";
            return cafe.Leave();
        }

        void KeepCafePart(string part, MeshRenderer renderer)
        {
            if (part == FlatPlan.Cafe) return;
            cafeParts[part] = renderer;
            renderer.enabled = false;
        }

        void ShowCafe()
        {
            foreach (var pair in cafeParts)
            {
                int split = pair.Key.IndexOf(' ');
                if (split < 0) continue;
                string place = pair.Key.Substring(0, split);
                int kind = System.Array.IndexOf(Servings, pair.Key.Substring(split + 1));
                if (kind < 0) continue;
                var serving = (CafeCounter.Serving)kind;
                pair.Value.enabled = place == Till ? cafe.ShowsAtCounter(serving)
                    : cafe.ShowsAt(TableOf(place), serving);
            }
        }
    }
}
