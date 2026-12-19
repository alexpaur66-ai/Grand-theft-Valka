using System;
using System.Collections.Generic;
using System.IO;
using static System.MathF;

namespace PragueDrive
{
    // Taxi odd job without Unity: fare formula, pickup and drop radii, the
    // job's states and payment into the real Wallet, and fare spots and
    // destination streets on the production route, ground bake and street
    // table. Prices and radii are game design values (see TaxiFare).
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
            Formula();
            Radii();
            Job();
            var map = new FreeDriveMap(Read("Route.csv"));
            var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
            var streets = new StreetSearch(Read("Streets.txt"));
            Spots(map, ground);
            Destinations(map, ground, streets);
            Console.WriteLine(fails == 0 ? "ALL PASS" : $"{fails} FAILED");
            Environment.Exit(fails);
        }

        static void Formula()
        {
            Check(TaxiFare.Quote(0) == TaxiFare.Minimum && TaxiFare.Quote(-5) == TaxiFare.Minimum &&
                  TaxiFare.Quote(float.NaN) == TaxiFare.Minimum, "no distance, negative or NaN pays the minimum");
            Check(TaxiFare.Quote(250) == 70 && TaxiFare.Quote(1000) == 70, "250 m and 1 km both pay 70 Kč (minimum, then 40 + 30 per km)");
            Check(TaxiFare.Quote(1500) == 85 && TaxiFare.Quote(2000) == 100 && TaxiFare.Quote(3000) == 130,
                  "1.5 km pays 85 Kč, 2 km 100 Kč, 3 km 130 Kč");
            bool steps = true, rising = true;
            int last = 0;
            for (int m = 0; m <= 6000; m += 7)
            {
                int fare = TaxiFare.Quote(m);
                steps &= fare % TaxiFare.Step == 0;
                rising &= fare >= last;
                last = fare;
            }
            Check(steps && rising, "fares are multiples of 5 Kč and never fall as the distance grows");
        }

        static void Radii()
        {
            Check(TaxiFare.CanBoard(0, 0) && TaxiFare.CanBoard(8, 1.5f) && TaxiFare.CanBoard(8, -1.5f),
                  "pickup works at 8 m and 1.5 m/s, forward or in reverse");
            Check(!TaxiFare.CanBoard(8.01f, 0) && !TaxiFare.CanBoard(2, 1.51f) && !TaxiFare.CanBoard(2, -3),
                  "pickup fails just outside 8 m and when the car is rolling");
            Check(TaxiFare.CanDrop(30, 2) && !TaxiFare.CanDrop(30.01f, 0) && !TaxiFare.CanDrop(10, 2.01f),
                  "drop works at 30 m and 2 m/s, not beyond either");
        }

        static void Job()
        {
            var wallet = new Wallet();
            int payments = 0;
            var job = new TaxiJob(c => { wallet.Earn(c); payments++; });
            Check(!job.OnDuty && !job.Offer(0, 0, "Radlická", 500, 0) &&
                  job.Step(1, 0, 0, 0, true) == TaxiJob.Event.None, "off duty: no offer, no events");
            job.GoOnDuty();
            Check(job.OnDuty && !job.WantsFare, "going on duty waits before the first fare");
            job.Step(TaxiJob.LookSeconds + .1f, 0, 0, 10, true);
            Check(job.WantsFare, "a fare is wanted after the pause");
            Check(!job.Offer(0, 0, "", 500, 0), "a fare without a destination name is refused");
            Check(job.Offer(0, 0, "Radlická", 1500, 0) && job.State == TaxiJob.Phase.Waving && job.Fare == 85,
                  "offering a fare 1.5 km away waves and quotes 85 Kč");
            Check(!job.Offer(0, 0, "Křížová", 900, 0), "a second fare cannot be offered while one waves");

            Check(job.Step(.1f, 20, 0, 0, true) == TaxiJob.Event.None, "stopped 20 m away: no pickup");
            Check(job.Step(.1f, 5, 0, 6, true) == TaxiJob.Event.None, "5 m away but rolling at 6 m/s: no pickup");
            Check(job.Step(.1f, 5, 0, 0, false) == TaxiJob.Event.None, "5 m away stopped but not in a car: no pickup");
            Check(job.Step(.1f, 5, 0, 1, true) == TaxiJob.Event.Boarded && job.State == TaxiJob.Phase.Riding,
                  "5 m away at 1 m/s in a car: the fare boards");
            Check(job.Step(.1f, 5, 0, 0, true) == TaxiJob.Event.None && payments == 0, "boarding pays nothing");
            Check(job.Step(.1f, 1500 - 40, 0, 0, true) == TaxiJob.Event.None && payments == 0,
                  "40 m from the destination: not paid");
            Check(job.Step(.1f, 1500 - 20, 0, 8, true) == TaxiJob.Event.None && payments == 0,
                  "20 m from the destination but rolling at 8 m/s: not paid");
            Check(job.Step(.1f, 1500 - 20, 0, 0, false) == TaxiJob.Event.None && payments == 0,
                  "20 m from the destination out of the car: not paid");
            Check(job.Step(.1f, 1500 - 20, 0, .5f, true) == TaxiJob.Event.Paid, "20 m from the destination, stopped: paid");
            Check(payments == 1 && wallet.Crowns == Wallet.Start + 85 && job.Trips == 1 && job.Earned == 85,
                  $"the wallet rose from {Wallet.Start} to {wallet.Crowns} Kč, paid once");
            Check(job.Step(.1f, 1500 - 20, 0, 0, true) == TaxiJob.Event.None && payments == 1 &&
                  job.State == TaxiJob.Phase.Looking, "no second payment; back to looking");

            job.Step(TaxiJob.LookSeconds + 1, 0, 0, 10, true);
            job.Offer(0, 0, "Radlická", 600, 0);
            Check(job.Step(TaxiJob.WaveSeconds + 1, 100, 0, 10, true) == TaxiJob.Event.Gone && job.Fare == 0 &&
                  payments == 1, "a fare left waving too long walks off and nothing is paid");
            job.Step(TaxiJob.LookSeconds + 1, 0, 0, 10, true);
            job.Offer(0, 0, "Radlická", 600, 0);
            Check(job.Step(.1f, TaxiJob.GoneMetres + 1, 0, 10, true) == TaxiJob.Event.Gone,
                  "a fare left more than 250 m behind walks off");
            job.Step(TaxiJob.LookSeconds + 1, 0, 0, 10, true);
            job.Offer(0, 0, "Radlická", 600, 0);
            job.Step(.1f, 0, 0, 0, true);
            job.GoOffDuty();
            Check(!job.OnDuty && job.Step(1, 600, 0, 0, true) == TaxiJob.Event.None && payments == 1 &&
                  wallet.Crowns == Wallet.Start + 85, "going off duty with a fare aboard pays nothing");
        }

        static void Spots(FreeDriveMap map, DistrictGround ground)
        {
            int tried = 0, found = 0;
            float minOffset = float.MaxValue, maxOffset = 0;
            bool onPavement = true, clear = true, side = true;
            for (float s = 0; s <= map.Length; s += 20)
                foreach (bool reverse in new[] { false, true })
                {
                    tried++;
                    if (!TaxiHail.TryKerb(map, ground, s, reverse, out var spot)) continue;
                    found++;
                    onPavement &= ground.TrySample(spot.X, spot.Z, out var surface) && surface.Kind == DriveSurfaceKind.Sidewalk;
                    clear &= !TaxiHail.Blocked(ground, spot.X, spot.Z);
                    float dx = spot.X - spot.RoadX, dz = spot.Z - spot.RoadZ, offset = Sqrt(dx * dx + dz * dz);
                    minOffset = Min(minOffset, offset);
                    maxOffset = Max(maxOffset, offset);
                    // Right of travel: the cross product with the travel direction is negative.
                    float travel = (reverse ? map.At(s, true).Yaw : map.At(s).Yaw) * (PI / 180);
                    side &= dx * Cos(travel) - dz * Sin(travel) > 0;
                }
            Console.WriteLine($"info  kerb spots on {found} of {tried} route positions (every 20 m, both directions), " +
                              $"{minOffset:F1}–{maxOffset:F1} m from the route line");
            Check(found > 0 && onPavement, "every kerb spot lies on baked pavement");
            Check(clear, "no kerb spot overlaps a baked obstacle");
            Check(side, "every kerb spot is on the right of the direction of travel");
            Check(found >= tried / 3, $"at least a third of route positions have a kerb spot ({found}/{tried})");

            var rng = new Random(1974);
            int picks = 0, attempts = 0;
            bool ahead = true;
            for (float s = 30; s < map.Length - 30; s += 150)
                foreach (bool back in new[] { false, true })
                {
                    var at = map.At(s, back);
                    attempts++;
                    if (!TaxiHail.TryPick(map, ground, at.X, at.Z, at.Yaw, rng, out var spot)) continue;
                    picks++;
                    var from = map.Closest(at.X, at.Z);
                    float delta = (map.Closest(spot.RoadX, spot.RoadZ).Station - from.Station) * (back ? -1 : 1);
                    ahead &= delta >= TaxiHail.AheadMin - 5 && delta <= TaxiHail.AheadMin + TaxiHail.AheadSpan + 5;
                }
            Console.WriteLine($"info  fares placed {picks} of {attempts} times from cars on the route");
            Check(picks > attempts / 2, "most cars on the route get a fare placed ahead");
            Check(ahead, $"fares are {TaxiHail.AheadMin:F0}–{TaxiHail.AheadMin + TaxiHail.AheadSpan:F0} m ahead along the route");
            var off = map.Closest(0, 0);
            Check(!TaxiHail.TryPick(map, ground, off.X + 500, off.Z + 500, 0, new Random(1), out _),
                  "a car far from the route gets no fare");
        }

        static void Destinations(FreeDriveMap map, DistrictGround ground, StreetSearch streets)
        {
            var roads = new Wayfinding(map, ground);
            int reachable = 0;
            foreach (string name in TaxiDestinations.Names)
            {
                bool known = streets.TryGet(name, out var street);
                bool road = known && roads.TrySnap(street.X, street.Z, 15, out _, out _);
                if (road) reachable++;
                Console.WriteLine($"info  {name,-14} found={known} pedestrian={(known && street.Pedestrian)} " +
                                  $"at ({(known ? street.X : 0):F0}, {(known ? street.Z : 0):F0}) road within 15 m={road}");
            }
            Check(reachable >= 3, $"at least 3 destination streets can be led to by road ({reachable} of {TaxiDestinations.Names.Length})");

            var rng = new Random(7);
            var seen = new HashSet<string>();
            bool far = true, drivable = true;
            int made = 0;
            var anchor = map.At(10);
            for (int i = 0; i < 60; i++)
            {
                if (!TaxiDestinations.TryPick(streets, anchor.X, anchor.Z, rng,
                        (x, z) => roads.TrySnap(x, z, 15, out _, out _), out var to)) continue;
                made++;
                seen.Add(to.Name);
                far &= TaxiFare.Distance(anchor.X, anchor.Z, to.X, to.Z) >= TaxiFare.MinTrip;
                drivable &= roads.TrySnap(to.X, to.Z, 15, out _, out _);
            }
            Console.WriteLine($"info  destinations asked for from Anděl: {string.Join(", ", seen)}");
            Check(made == 60 && far && drivable, "every destination is a named street, 250 m+ away and reachable by road");
            Check(seen.Count >= 2, "more than one destination street comes up");
            var table = new List<string>();
            foreach (string name in seen)
            {
                streets.TryGet(name, out var s);
                table.Add($"{name} {TaxiFare.Quote(TaxiFare.Distance(anchor.X, anchor.Z, s.X, s.Z))} Kč");
            }
            Console.WriteLine("info  fares from the start of the route: " + string.Join(", ", table));
            Check(!TaxiDestinations.TryPick(streets, anchor.X, anchor.Z, new Random(1), (x, z) => false, out _),
                  "no reachable street means no destination");
        }
    }
}
