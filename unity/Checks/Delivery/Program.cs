using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // Odd job: deliveries. A scripted pickup at each shop door and a drive
    // to each offered drop, without Unity. The drops are only existing
    // DistrictDirectory points; fares and par times are design values.
    static class P
    {
        static int fails;

        static void Check(bool ok, string what)
        {
            Console.WriteLine($"{(ok ? "PASS" : "FAIL")}  {what}");
            if (!ok) fails++;
        }

        static string Read(string name) => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, name));

        static void Main()
        {
            var visit = new FlatVisit(Read("HillPlan.csv"), Read("CityPlan.csv"), Read("PrintShopPlan.csv"), Read("CafePlan.csv"));
            var map = new FreeDriveMap(Read("Route.csv"));
            var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
            // The same registration order as FlatView.
            var live = new DistrictDirectory(map, Read("Streets.txt"), Read("Places.txt"));
            live.SetFlatApproaches(visit.Hill.At(0, -.68f), visit.City.At(0, -.65f));
            live.SetPrintShopApproach(visit.Shop.At(0, -.644f));
            live.SetCafeApproach(visit.Cafe.At(0, -.644f));

            var pickups = DeliveryBoard.Pickups(live.Entrances);
            Check(pickups.Count == 2 && pickups.Any(p => p.Kind == "Shop") && pickups.Any(p => p.Kind == "Café"),
                  "pickups are exactly the Fotografie door and the café door");

            var scratch = new DistrictDirectory(map, Read("Streets.txt"), Read("Places.txt"));
            var candidates = DeliveryBoard.Candidates(scratch, live.Entrances);
            Console.WriteLine($"INFO  {candidates.Count} candidate points: " + string.Join("; ", candidates.Select(c => $"{c.Name} [{c.Kind}]")));
            Check(candidates.Count >= 6, "at least six existing points could take a parcel");
            Check(candidates.All(c => c.Kind != "Shop" && c.Kind != "Café" && c.Kind != "Junction" && c.Kind != "Hill start"),
                  "no pickup door, junction or drive start is offered as an address");

            var pin = new DrivePin(map, ground);
            var allDrops = new Dictionary<string, List<DistrictDirectory.Spot>>();
            foreach (var shop in pickups)
            {
                var from = live.Entrances.First(e => e.Door.Name == shop.Name).Road;
                var drops = DeliveryBoard.Drops(candidates, shop, c => DeliveryBoard.Reachable(pin, from, c));
                allDrops[shop.Name] = drops;
                Console.WriteLine($"INFO  {shop.Name}: " + string.Join("; ", drops.Select(d => d.Name)));
                Check(drops.Count >= 6 && drops.Count <= DeliveryBoard.MaxDrops, $"{shop.Name}: {drops.Count} drops, between 6 and 10");
                Check(drops.All(d => DeliveryBoard.Dist(d.X, d.Z, shop.X, shop.Z) >= DeliveryBoard.MinDistance),
                      $"{shop.Name}: every drop is at least {DeliveryBoard.MinDistance:F0} m away");
                Check(drops.Select(d => d.Name).Distinct().Count() == drops.Count, $"{shop.Name}: no drop twice");
                foreach (var d in drops)
                {
                    scratch.Find(d.Name);
                    bool found = scratch.Results.Any(r => r.Name == d.Name && r.X == d.X && r.Z == d.Z) ||
                        live.Entrances.Any(e => e.Road.Name == d.Name && e.Road.X == d.X && e.Road.Z == d.Z);
                    Check(found && FreeDriveMap.EdgeDistance(d.X, d.Z) >= FreeDriveMap.DrivingRecoveryInset &&
                          DeliveryBoard.Reachable(pin, live.Entrances.First(e => e.Door.Name == shop.Name).Road, d),
                          $"{shop.Name} → {d.Name}: a DistrictDirectory point inside the district with a road trace");
                }
            }

            Prices();
            Drive(live, pickups, allDrops);
            Environment.Exit(fails);
        }

        static void Prices()
        {
            Check(DeliveryJob.FareFor(0) == 60, "a parcel to the next door pays the 60 Kč base");
            Check(DeliveryJob.FareFor(400) == 85 && DeliveryJob.FareFor(2000) == 180,
                  $"fares grow with distance: 400 m = {DeliveryJob.FareFor(400)} Kč, 2000 m = {DeliveryJob.FareFor(2000)} Kč");
            Check(DeliveryJob.FareFor(100) % 5 == 0 && DeliveryJob.FareFor(777) % 5 == 0, "fares are in 5 Kč steps");
        }

        static void Drive(DistrictDirectory live, List<DistrictDirectory.Spot> pickups,
            Dictionary<string, List<DistrictDirectory.Spot>> drops)
        {
            int wallet = 400;
            var ledger = new List<(int kc, string why)>();
            var job = new DeliveryJob((kc, why) => { wallet += kc; ledger.Add((kc, why)); });
            IReadOnlyList<DistrictDirectory.Spot> For(DistrictDirectory.Spot s) => drops[s.Name];

            // Out of reach: nothing happens.
            Check(!job.TryTake(pickups, pickups[0].X + 20, pickups[0].Z, For) && job.State == DeliveryJob.Mode.Idle,
                  "no parcel from 20 m away");
            Check(DeliveryJob.PickupAt(pickups, pickups[0].X + 3.0f, pickups[0].Z) == 0 &&
                  DeliveryJob.PickupAt(pickups, pickups[0].X + 4.0f, pickups[0].Z) == -1,
                  "pickup reach is 3.5 m");

            // Quick run: leave the door at once, 10 m/s straight at the drop, brake inside the ring.
            Check(job.TryTake(pickups, pickups[0].X, pickups[0].Z, For) && job.State == DeliveryJob.Mode.Carrying,
                  $"parcel taken at {pickups[0].Name}");
            var first = job.Current;
            Check(!job.TryTake(pickups, pickups[1].X, pickups[1].Z, For), "one parcel at a time");
            int before = wallet;
            int paid = RunTo(job, first.Pickup, first.Drop, 10f, 0f);
            Check(paid == first.Fare + first.Bonus && wallet == before + paid && ledger.Count == 1,
                  $"quick delivery to {first.Drop.Name} paid {paid} Kč = fare {first.Fare} + bonus {first.Bonus}; wallet {before} → {wallet}");
            Check(ledger[0].why.StartsWith("Delivery to " + first.Drop.Name), "the wallet line names the drop");
            Check(job.State == DeliveryJob.Mode.Idle && job.Delivered == 1, "job is idle again after paying");

            // Slow run: dawdle past par. Fare only, no fail state.
            Check(job.TryTake(pickups, pickups[1].X, pickups[1].Z, For), $"parcel taken at {pickups[1].Name}");
            var second = job.Current;
            Check(second.Drop.Name != first.Drop.Name, "the second drop is a different place");
            before = wallet;
            paid = RunTo(job, second.Pickup, second.Drop, 10f, second.Par + 120f);
            Check(paid == second.Fare && wallet == before + second.Fare,
                  $"late delivery to {second.Drop.Name} still pays the fare {second.Fare} Kč, no bonus");

            // Driving through the drop without stopping does not pay; stopping does.
            Check(job.TryTake(pickups, pickups[0].X, pickups[0].Z, For), "third parcel");
            var third = job.Current;
            Check(job.Step(.1f, third.Drop.X, third.Drop.Z, 12f) == 0 && job.State == DeliveryJob.Mode.Carrying,
                  "passing the drop at 43 km/h does not deliver");
            Check(job.Step(.1f, third.Drop.X + 30, third.Drop.Z, 0f) == 0, "stopping 30 m away does not deliver");
            Check(job.Step(.1f, third.Drop.X + 11, third.Drop.Z, 3f) > 0, "stopping within 12 m delivers");

            // Hand back costs nothing.
            Check(job.TryTake(pickups, pickups[1].X, pickups[1].Z, For), "fourth parcel");
            before = wallet;
            Check(job.HandBack() && job.State == DeliveryJob.Mode.Idle && wallet == before && !job.HandBack(),
                  "handing a parcel back changes no money and cannot be done twice");

            // A shop's whole list in turn: ten parcels, no immediate repeat, every drop paid exactly once per visit.
            var seen = new List<string>();
            string last = "";
            var run = new DeliveryJob((kc, why) => { });
            for (int i = 0; i < 12; i++)
            {
                if (!run.TryTake(pickups, pickups[0].X, pickups[0].Z, For)) { Check(false, "parcel " + i); break; }
                seen.Add(run.Current.Drop.Name);
                RunTo(run, run.Current.Pickup, run.Current.Drop, 10f, 0f);
                last = run.LastDrop;
            }
            Check(seen.Zip(seen.Skip(1), (a, b) => a != b).All(x => x), "twelve parcels in a row never repeat the previous drop");
            Check(seen.Distinct().Count() == drops[pickups[0].Name].Count,
                  $"twelve parcels visit all {drops[pickups[0].Name].Count} drops of that shop");

            // Timer: no time passes at dt 0 and while idle.
            var idle = new DeliveryJob((kc, why) => { });
            Check(idle.Step(5, 0, 0, 0) == 0 && idle.Elapsed == 0, "an idle job has no clock and pays nothing");
        }

        // Moves in a straight line at 'speed' m/s, then stops inside the ring.
        // 'waitSeconds' is spent standing at the door before leaving.
        static int RunTo(DeliveryJob job, DistrictDirectory.Spot from, DistrictDirectory.Spot to, float speed, float waitSeconds)
        {
            float x = from.X, z = from.Z;
            for (float t = 0; t < waitSeconds; t += .5f) job.Step(.5f, x, z, 0);
            float total = DeliveryBoard.Dist(from.X, from.Z, to.X, to.Z);
            float dx = (to.X - from.X) / total, dz = (to.Z - from.Z) / total;
            float run = Max(0, total - 8f);
            for (float d = 0; d < run; d += speed * .1f)
            {
                int p = job.Step(.1f, from.X + dx * d, from.Z + dz * d, speed);
                if (p > 0) return p;
            }
            // Stopped 6 m short of the drop point.
            for (int i = 0; i < 60; i++)
            {
                int p = job.Step(.1f, from.X + dx * run, from.Z + dz * run, 0);
                if (p > 0) return p;
            }
            return 0;
        }
    }
}
