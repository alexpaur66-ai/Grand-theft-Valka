using System;
using System.IO;
using System.Linq;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // The fictional Plzeňská café: production plan, sidewalk, map directory
    // and counter logic, without Unity. Walks from the Anděl parking approach
    // to the door at 30, 60 and 144 Hz, orders, waits, picks up, uses a table
    // and takes an order away.
    static class P
    {
        static int fails;

        internal static void Check(bool ok, string what)
        {
            Console.WriteLine($"{(ok ? "PASS" : "FAIL")}  {what}");
            if (!ok) fails++;
        }

        static string Read(string name) => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, name));

        static void Main()
        {
            var visit = new FlatVisit(Read("HillPlan.csv"), Read("CityPlan.csv"), Read("PrintShopPlan.csv"), Read("CafePlan.csv"));
            var cafe = visit.Cafe;
            Check(cafe.Title == "Kavárna" && cafe.Name == "Plzeňská", "the café plan loads under its own key");
            Check(Abs(cafe.Yaw - -6.263f) < .01f, $"the door faces Plzeňská (inward yaw {cafe.Yaw:F3}°)");
            var landing = cafe.At(0, -.644f);
            Directory(visit, landing);
            var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
            var surface = ground.Sample(landing.X, landing.Y);
            Check(surface.Kind == DriveSurfaceKind.Sidewalk && Abs(surface.Height - cafe.ApproachY) < .02f,
                  $"café landing is on the baked pavement at Y={surface.Height:F3} m");
            foreach (int hz in new[] { 30, 60, 144 })
                Visit(hz, visit, ground, landing);
            Room(cafe);
            Counter();
            Environment.Exit(fails);
        }

        static void Directory(FlatVisit visit, Vector2 landing)
        {
            var map = new FreeDriveMap(Read("Route.csv"));
            var places = new DistrictDirectory(map, Read("Streets.txt"), Read("Places.txt"));
            places.SetFlatApproaches(visit.Hill.At(0, -.68f), visit.City.At(0, -.65f));
            places.SetPrintShopApproach(visit.Shop.At(0, -.644f));
            places.SetCafeApproach(landing);
            places.SetCafeApproach(landing);
            Check(places.Entrances.Count == 4 && places.Entrances.Count(e => e.Door.Kind == "Café") == 1,
                  "one café entrance beside the homes and Fotografie, even if registered twice");
            foreach (string query in new[] { "cafe", "kavarna", "Kavárna", "coffee", "plzenska kavarna" })
            {
                places.Find(query);
                var road = places.Results.FirstOrDefault(row => row.Kind == "Café");
                Check(road.Name == "Plzeňská · Kavárna" && new Vector2(road.X, road.Z) == new Vector2(-18.7f, 5.75f),
                      $"\"{query}\" finds the café and the Anděl parking approach");
                places.Find(query, true);
                var foot = places.Results.FirstOrDefault(row => row.Kind == "Café");
                Check(new Vector2(foot.X, foot.Z) == landing, $"\"{query}\" on foot targets the pavement landing");
            }
            places.Find("Fotografie");
            Check(places.Results.Any(r => r.Kind == "Shop"), "Fotografie is still found");
        }

        static void Visit(int hz, FlatVisit visit, DistrictGround ground, Vector2 landing)
        {
            var cafe = visit.Cafe;
            var car = new DriveModel();
            car.SetEnvironment(ground.Sample);
            car.SetObstacles(ground.Obstacles);
            car.Reset(-18.7f, 5.75f, 82.75f);
            var street = new WalkModel(ground, walkSteps: Read("WalkSteps.csv"));
            Check(street.TryExit(car), $"{hz} Hz: leave the GT at the Anděl parking approach");
            var parking = new Vector2(street.X, street.Z);
            // West along the north pavement of Plzeňská, in front of 23/2 and 232/4.
            var approach = new[] { new Vector2(-18.1f, 9.2f), new Vector2(-24, 11.6f), new Vector2(-34, 11.9f),
                cafe.At(0, -2.2f) };
            foreach (var target in approach)
                Check(Go(street, target, hz), $"{hz} Hz: reach the café approach point {target}");
            Check(visit.AtDoor(street) == null, $"{hz} Hz: no entry from across the pavement");
            Go(street, landing, hz);
            var reserved = new Vector2(street.X, street.Z);
            Check(Vector2.Distance(reserved, landing) < .08f && visit.AtDoor(street) == cafe &&
                  visit.Enter(street, car) && visit.Inside == cafe, $"{hz} Hz: walk the real pavement and enter the café");
            var inside = cafe.Walker;
            Check(Vector2.Distance(new Vector2(inside.X, inside.Z), cafe.Arrival) < .001f &&
                  Abs(inside.GroundY - cafe.FloorY) < .001f, "arrive on the café floor");
            foreach (var (name, path) in Routes)
            {
                foreach (var p in path) Go(inside, cafe.At(p.X, p.Y), hz);
                Check(visit.Near(name) && !visit.CanLeave, $"{hz} Hz: walk to {name}");
                Go(inside, cafe.At(1.4f, 3.2f), hz);
                Go(inside, cafe.At(0, 2.2f), hz);
            }
            Go(inside, cafe.At(0, .65f), hz);
            Check(visit.CanLeave, $"{hz} Hz: leave from the café door");
            visit.Reset();
            Check(visit.Inside == null && new Vector2(street.X, street.Z) == reserved &&
                  car.X == -18.7f && car.Z == 5.75f, "exit returns to the same landing with the GT still parked");
            bool back = true;
            foreach (var target in approach.Reverse()) back &= Go(street, target, hz);
            Check(back && Go(street, parking, hz) && street.TryEnter(), $"{hz} Hz: walk back and get into the GT");
        }

        static readonly (string, Vector2[])[] Routes =
        {
            ("counter", new[] { new Vector2(0, 2.2f), new Vector2(1.4f, 3.2f), new Vector2(3.95f, 3.95f) }),
            ("pickup", new[] { new Vector2(0, 2.2f), new Vector2(1.4f, 3.2f), new Vector2(2.3f, 3.95f) }),
            ("table0", new[] { new Vector2(0, 2.2f), new Vector2(1.45f, 2.0f) }),
            ("table1", new[] { new Vector2(0, 2.2f), new Vector2(3.65f, 2.0f) }),
            ("table2", new[] { new Vector2(0, 2.2f), new Vector2(1.4f, 3.2f), new Vector2(3.8f, 2.95f) }),
            ("table3", new[] { new Vector2(0, 2.2f), new Vector2(.3f, 4.5f) }),
        };

        static void Room(FlatPlan cafe)
        {
            // The walls hold: sprint into the west wall and along the window wall.
            cafe.Walker.Arrive(new DriveModel(), cafe.Arrival, cafe.ArrivalYaw);
            for (int i = 0; i < 300; i++) cafe.Walker.Step(1 / 60f, 0, -1, true, 0, 0);
            var leg = new Vector2(cafe.Walker.X, cafe.Walker.Z) - cafe.Door;
            float across = -(leg.Y * cafe.Outward.X - leg.X * cafe.Outward.Y);
            Check(across > -.75f + .27f, $"sprint into the west wall stops at local x {across:F3}");
            // Nobody gets behind the counter.
            cafe.Walker.Arrive(new DriveModel(), cafe.Arrival, cafe.ArrivalYaw);
            Go(cafe.Walker, cafe.At(1.4f, 3.2f), 60);
            bool behind = Go(cafe.Walker, cafe.At(3.4f, 5.4f), 60, quiet: true);
            var at = new Vector2(cafe.Walker.X, cafe.Walker.Z) - cafe.Door;
            Check(!behind && -Vector2.Dot(at, cafe.Outward) < 4.4f - .27f + .02f, "the staff side behind the counter stays closed");
            cafe.Walker.Reset();
        }

        static void Counter()
        {
            int changes = 0;
            var wallet = new Wallet();
            var counter = new CafeCounter(wallet, () => changes++);
            Check(wallet.Crowns == Wallet.Start && wallet.Text == "400 Kč", "the wallet starts with 400 Kč");
            Check(counter.Prompt(true, false, -1).StartsWith("E    Order"), "the till offers an order");
            Check(counter.Prompt(false, false, 0) == "" && counter.Use(false, false, 0) == "Order at the till first",
                  "an empty table asks for an order first");
            counter.Use(true, false, -1);
            Check(counter.State == CafeCounter.Mode.Choosing && counter.Choice.Name == "Espresso", "E at the till opens the menu");
            counter.Next();
            Check(counter.Choice.Name == "Cappuccino" && counter.Prompt(true, false, -1).Contains("79 Kč"), "T shows the next item and its price");
            Check(counter.Cancel() && counter.State == CafeCounter.Mode.Idle && wallet.Crowns == 400, "walking away cancels without paying");
            counter.Use(true, false, -1);
            counter.Next();
            string paid = counter.Use(true, false, -1);
            Check(paid.StartsWith("Paid 79 Kč") && wallet.Crowns == 321 && counter.State == CafeCounter.Mode.Making,
                  "paying takes 79 Kč and starts the cappuccino");
            Check(counter.Use(true, false, -1).Contains("being made") && counter.State == CafeCounter.Mode.Making,
                  "E while it is being made does not pay again");
            for (int i = 0; i < 60 * 8; i++) counter.Step(1 / 60f);
            Check(counter.State == CafeCounter.Mode.Making && !counter.ShowsAtCounter(CafeCounter.Serving.Cup), "still making after 8 s");
            for (int i = 0; i < 60 * 2; i++) counter.Step(1 / 60f);
            Check(counter.State == CafeCounter.Mode.Ready && counter.ShowsAtCounter(CafeCounter.Serving.Cup) &&
                  !counter.ShowsAtCounter(CafeCounter.Serving.Pastry) && changes == 1, "a cup appears at the pickup after 9 s");
            counter.Use(false, true, -1);
            Check(counter.State == CafeCounter.Mode.Carrying && !counter.ShowsAtCounter(CafeCounter.Serving.Cup),
                  "pick it up from the end of the counter");
            Check(counter.Prompt(false, false, 2) == "E    Put your cappuccino on the table", "a table offers a place for it");
            counter.Use(false, false, 2);
            Check(counter.Table == 2 && counter.ShowsAt(2, CafeCounter.Serving.Cup) && !counter.ShowsAt(1, CafeCounter.Serving.Cup) &&
                  counter.State == CafeCounter.Mode.Idle, "the cup stands on table 2");
            Check(counter.Prompt(false, false, 2).Contains("Finish"), "near it you can finish it");
            for (int i = 0; i < 60 * 44; i++) counter.Step(1 / 60f);
            Check(counter.Table == 2, "it lasts 45 s");
            for (int i = 0; i < 60 * 2; i++) counter.Step(1 / 60f);
            Check(counter.Table == -1 && !counter.ShowsAt(2, CafeCounter.Serving.Cup), "then the table is cleared");

            // A koláč to go.
            counter.Use(true, false, -1);
            for (int i = 0; i < 3; i++) counter.Next();
            counter.Use(true, false, -1);
            for (int i = 0; i < 60 * 3; i++) counter.Step(1 / 60f);
            Check(counter.ShowsAtCounter(CafeCounter.Serving.Pastry) && wallet.Crowns == 276, "a koláč for 45 Kč shows on a plate");
            Check(counter.Leave() == "" && counter.State == CafeCounter.Mode.Ready, "a ready order waits on the counter while you are out");
            counter.Use(true, false, -1);
            Check(counter.Leave() == "Took the koláč to go" && counter.State == CafeCounter.Mode.Idle, "walking out with it takes it away");

            // Running out of money.
            var poor = new Wallet();
            Check(poor.Spend(380) && poor.Crowns == 20, "spend most of the wallet");
            var broke = new CafeCounter(poor);
            broke.Use(true, false, -1);
            string refused = broke.Use(true, false, -1);
            Check(refused.StartsWith("Not enough money") && poor.Crowns == 20 && broke.State == CafeCounter.Mode.Choosing,
                  "too little money: nothing is charged and the menu stays open");
            Check(!poor.Spend(21) && poor.Crowns == 20, "the wallet never goes below zero");
            Check(CafeCounter.Menu.All(m => m.Price > 0 && m.Making > 0 && m.Lingering > m.Making), "every menu item is complete");
        }

        static bool Go(WalkModel walk, Vector2 to, int hz, bool quiet = false)
        {
            float dt = 1f / hz;
            for (int i = 0; i < hz * 12; i++)
            {
                var delta = to - new Vector2(walk.X, walk.Z);
                if (delta.Length() < .055f) return true;
                float yaw = Atan2(delta.X, delta.Y) * (180 / PI);
                walk.Step(dt, Min(1, delta.Length() * 2), 0, false, IEEERemainder(yaw - walk.Yaw, 360), 0);
            }
            if (!quiet) Console.WriteLine($"  Stopped at {walk.X:F3}, {walk.Z:F3} while walking to {to}");
            return false;
        }
    }
}
