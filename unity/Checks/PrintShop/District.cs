using System;
using System.IO;
using System.Linq;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    static class PrintShopDistrict
    {
        static string Read(string name) => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, name));

        internal static void Run()
        {
            var visit = new FlatVisit(Read("HillPlan.csv"), Read("CityPlan.csv"), Read("PrintShopPlan.csv"));
            var shop = visit.Shop;
            var landing = shop.At(0, -.644f);
            var map = new FreeDriveMap(Read("Route.csv"));
            var places = new DistrictDirectory(map, Read("Streets.txt"), Read("Places.txt"));
            places.SetFlatApproaches(visit.Hill.At(0, -.68f), visit.City.At(0, -.65f));
            places.SetPrintShopApproach(landing);
            P.Check(places.Flats.Count == 2 && places.Entrances.Count == 3, "two homes and one separately labelled shop entrance");
            foreach (string query in new[] { "Fotografie", "andel fotografie", "print shop" })
            {
                places.Find(query);
                var entry = places.Results.FirstOrDefault(row => row.Kind == "Shop");
                P.Check(entry.Name == "Anděl · Fotografie" &&
                        new Vector2(entry.X, entry.Z) == new Vector2(-18.7f, 5.75f),
                        $"{query} selects Fotografie and the verified Anděl parking approach");
                places.Find(query, true);
                var pedestrian = places.Results.FirstOrDefault(row => row.Kind == "Shop");
                P.Check(new Vector2(pedestrian.X, pedestrian.Z) == landing, "on foot the map targets the pavement landing");
            }
            places.Find("Andel byt", true);
            P.Check(places.Results.Any(s => s.Kind == "Flat" && s.Name.Contains("Photographer")), "legacy Anděl flat alias still works");

            var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
            var surface = ground.Sample(landing.X, landing.Y);
            P.Check(surface.Kind == DriveSurfaceKind.Sidewalk && Abs(surface.Height - shop.ApproachY) < .02f,
                    $"shop target is supported by the baked pavement at Y={surface.Height:F3} m");
            foreach (int hz in new[] { 30, 60, 144 })
                WalkVisit(hz, visit, ground, landing);
        }

        static void WalkVisit(int hz, FlatVisit visit, DistrictGround ground, Vector2 landing)
        {
            var shop = visit.Shop;
            var car = new DriveModel();
            car.SetEnvironment(ground.Sample);
            car.SetObstacles(ground.Obstacles);
            car.Reset(-18.7f, 5.75f, 82.75f);
            var street = new WalkModel(ground, walkSteps: Read("WalkSteps.csv"));
            P.Check(street.TryExit(car), $"{hz} Hz: leave the GT at the Anděl parking approach");
            var parking = new Vector2(street.X, street.Z);
            // Follow the north pavement, then round the south corner of
            // the block on the way to the Fotografie façade.
            var approach = new[] {new Vector2(-18.1f, 9.2f), new Vector2(-16.75f, 13.5f),
                new Vector2(-8.5f, 16), new Vector2(-2.7f, 16.9f), new Vector2(-2f, 24), shop.At(0, -3.2f)};
            foreach (var target in approach)
                P.Check(Go(street, target, hz), $"{hz} Hz: reach the shop approach point {target}");
            P.Check(visit.AtDoor(street) == null, $"{hz} Hz: no entry across the pavement from the door");
            Go(street, landing, hz);
            var reserved = new Vector2(street.X, street.Z);
            P.Check(Vector2.Distance(reserved, landing) < .08f && visit.Enter(street, car) && visit.Inside == shop,
                    $"{hz} Hz: walk the real sidewalk and enter at Fotografie");
            P.Check(new Vector2(street.Body.X, street.Body.Z) == reserved && !visit.Enter(street, car),
                    "the outside landing stays reserved during the visit");
            var inside = shop.Walker;
            P.Check(Vector2.Distance(new Vector2(inside.X, inside.Z), shop.Arrival) < .001f &&
                    Abs(inside.GroundY - shop.FloorY) < .001f, "arrive on the shop floor");
            Go(inside, shop.At(0, 3.6f), hz);
            Go(inside, shop.At(1, 3.94f), hz);
            P.Check(visit.Near("counter") && !visit.CanLeave, "the counter and exit have separate interaction ranges");
            Go(inside, shop.At(0, 3.6f), hz);
            Go(inside, shop.At(0, .65f), hz);
            P.Check(visit.CanLeave, "leave from the interior door");
            visit.Reset();
            P.Check(visit.Inside == null && !inside.Active && new Vector2(street.X, street.Z) == reserved &&
                    car.X == -18.7f && car.Z == 5.75f, "exit returns to the unchanged landing with the GT still parked");
            bool reached = true;
            foreach (var target in approach.Reverse()) reached &= Go(street, target, hz);
            P.Check(reached && Go(street, parking, hz) && street.TryEnter(), $"{hz} Hz: walk back and enter the parked GT");
        }

        static bool Go(WalkModel walk, Vector2 to, int hz)
        {
            float dt = 1f / hz;
            for (int i = 0; i < hz * 12; i++)
            {
                var delta = to - new Vector2(walk.X, walk.Z);
                if (delta.Length() < .055f) return true;
                float yaw = Atan2(delta.X, delta.Y) * (180 / PI);
                walk.Step(dt, Min(1, delta.Length() * 2), 0, false, IEEERemainder(yaw - walk.Yaw, 360), 0);
            }
            Console.WriteLine($"  Stopped at {walk.X:F3}, {walk.Z:F3} while walking to {to}");
            return false;
        }
    }
}
