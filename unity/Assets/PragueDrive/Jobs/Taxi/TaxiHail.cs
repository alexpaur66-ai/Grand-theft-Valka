using System;
using static System.MathF;

namespace PragueDrive
{
    // Where a fare stands and which street they ask for, without Unity.
    // Fares stand on the baked pavement beside the Anděl to Pod Děvínem route
    // a little ahead of the car. They are the taxi job's own pedestrians and do
    // not come from the StreetLife rows. Positions are read from the route and
    // the ground bake; nothing about Prague is invented here.
    internal static class TaxiHail
    {
        internal const float AheadMin = 110f, AheadSpan = 150f;   // m along the route (design)
        internal const float RouteReach = 60f;                     // m the car may be off the route (design)
        internal const float KerbFrom = 1.5f, KerbTo = 9f, KerbStep = .25f; // m right of the route line
        internal const float StandBack = .9f;                      // m beyond the first pavement point
        internal const int Tries = 16;

        internal readonly struct Spot
        {
            internal readonly float X, Z, Yaw, RoadX, RoadZ, Station;
            internal Spot(float x, float z, float yaw, float roadX, float roadZ, float station)
            {
                X = x; Z = z; Yaw = yaw; RoadX = roadX; RoadZ = roadZ; Station = station;
            }
        }

        // Yaw is clockwise from +Z in degrees, as everywhere in the project. The
        // fare faces the road, so their yaw is the travel yaw turned 90° left.
        internal static bool TryPick(FreeDriveMap map, DistrictGround ground, float carX, float carZ, float carYaw,
                                     Random rng, out Spot spot)
        {
            spot = default;
            if (map == null || ground == null || rng == null) return false;
            var here = map.Closest(carX, carZ);
            if (here.Gap > RouteReach) return false;
            bool forward = Cos((carYaw - here.Yaw) * (PI / 180)) >= 0;
            for (int i = 0; i < Tries; i++)
            {
                float ahead = AheadMin + (float)rng.NextDouble() * AheadSpan;
                float station = here.Station + (forward ? ahead : -ahead);
                if (station < 0 || station > map.Length) continue;
                if (TryKerb(map, ground, station, !forward, out spot)) return true;
            }
            return false;
        }

        // The kerb on the right of the direction of travel at this station.
        internal static bool TryKerb(FreeDriveMap map, DistrictGround ground, float station, bool reverse, out Spot spot)
        {
            spot = default;
            var road = map.At(station, reverse);
            float yaw = road.Yaw * (PI / 180);
            float rightX = Cos(yaw), rightZ = -Sin(yaw);
            for (float o = KerbFrom; o <= KerbTo; o += KerbStep)
            {
                float x = road.X + rightX * o, z = road.Z + rightZ * o;
                if (!OnPavement(ground, x, z)) continue;
                float sx = road.X + rightX * (o + StandBack), sz = road.Z + rightZ * (o + StandBack);
                if (!OnPavement(ground, sx, sz) || Blocked(ground, sx, sz)) continue;
                spot = new Spot(sx, sz, road.Yaw - 90, road.X, road.Z, road.Station);
                return true;
            }
            return false;
        }

        static bool OnPavement(DistrictGround ground, float x, float z) =>
            ground.TrySample(x, z, out var surface) && surface.Kind == DriveSurfaceKind.Sidewalk;

        // A 0.6 m square must clear every baked obstacle.
        internal static bool Blocked(DistrictGround ground, float x, float z)
        {
            var person = new DriveObstacle(x, z, .3f, .3f, 0);
            foreach (var wall in ground.Obstacles)
                if (DriveObstacle.Overlap(person, wall, 0)) return true;
            return false;
        }
    }

    // Destination streets come from the street search table, so the name the
    // passenger asks for is one the player can also look up on the map.
    internal static class TaxiDestinations
    {
        // The streets of the district the game already names (PragueGame.Destinations
        // minus the Anděl area, which is not a street) plus the two main side streets.
        internal static readonly string[] Names =
        {
            "Radlická", "Křížová", "Na Konvářce", "Pod Děvínem", "K Závěrce", "Plzeňská", "Děvínská",
        };

        internal readonly struct Destination
        {
            internal readonly string Name;
            internal readonly float X, Z;
            internal Destination(string name, float x, float z) { Name = name; X = x; Z = z; }
        }

        // reachable says whether a car can be led to the point (the game passes
        // a Wayfinding snap). Streets closer than TaxiFare.MinTrip are skipped.
        internal static bool TryPick(StreetSearch streets, float fromX, float fromZ, Random rng,
                                     Func<float, float, bool> reachable, out Destination destination)
        {
            destination = default;
            if (streets == null || rng == null) return false;
            var options = new System.Collections.Generic.List<Destination>(Names.Length);
            foreach (string name in Names)
            {
                if (!streets.TryGet(name, out var street) || street.Pedestrian) continue;
                if (TaxiFare.Distance(fromX, fromZ, street.X, street.Z) < TaxiFare.MinTrip) continue;
                if (reachable != null && !reachable(street.X, street.Z)) continue;
                options.Add(new Destination(street.Name, street.X, street.Z));
            }
            if (options.Count == 0) return false;
            destination = options[rng.Next(options.Count)];
            return true;
        }
    }
}
