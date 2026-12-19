using System;
using System.Collections.Generic;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// Where parcels are collected and where they can go. Pickups are the two
    /// shop doors already in DistrictDirectory (Fotografie, the café). Drops
    /// are existing DistrictDirectory points only: public stops, the road
    /// arrivals, the two flats and the route end. Nothing here adds geography.
    /// Most drops are place names, not house numbers: the repository carries
    /// no measured house numbers for them.
    /// </summary>
    internal static class DeliveryBoard
    {
        internal const int MaxDrops = 10;
        /// <summary>A drop closer than this to the pickup is not worth a drive (design).</summary>
        internal const float MinDistance = 150;
        /// <summary>Two drops closer than this are one place (design).</summary>
        internal const float Distinct = 60;

        static readonly string[] DropKinds = { "Stop", "Road arrival", "Flat", "Route end" };

        internal static bool IsPickup(DistrictDirectory.FlatDestination e) => e.Door.Kind == "Shop" || e.Door.Kind == "Café";

        /// <summary>
        /// Pickup doors, in directory order. The pavement landing is where the
        /// player stands to take the parcel.
        /// </summary>
        internal static List<DistrictDirectory.Spot> Pickups(IEnumerable<DistrictDirectory.FlatDestination> entrances)
        {
            var list = new List<DistrictDirectory.Spot>();
            foreach (var e in entrances) if (IsPickup(e)) list.Add(e.Door);
            return list;
        }

        /// <summary>
        /// Every existing point a parcel could go to. Pass a scratch directory
        /// (not the one the map screen uses): this calls Find, which changes
        /// its result list. Flats use their kerb spot, not their door.
        /// </summary>
        internal static List<DistrictDirectory.Spot> Candidates(DistrictDirectory scratch,
            IEnumerable<DistrictDirectory.FlatDestination> entrances)
        {
            var all = new List<DistrictDirectory.Spot>();
            scratch.Find("");
            foreach (var s in scratch.Results) if (Array.IndexOf(DropKinds, s.Kind) >= 0) all.Add(s);
            foreach (var e in entrances) if (!IsPickup(e)) all.Add(e.Road);
            // One entry per place: keep the first of any two within Distinct metres.
            var kept = new List<DistrictDirectory.Spot>();
            foreach (var s in all)
            {
                bool dup = false;
                foreach (var k in kept) if (Dist(k.X, k.Z, s.X, s.Z) < Distinct) { dup = true; break; }
                if (!dup) kept.Add(s);
            }
            return kept;
        }

        /// <summary>
        /// A drop is reachable when the map pin accepts it and its road trace
        /// connects from where the pickup parks the car.
        /// </summary>
        internal static bool Reachable(DrivePin pin, DistrictDirectory.Spot from, DistrictDirectory.Spot to)
        {
            if (!(FreeDriveMap.EdgeDistance(to.X, to.Z) >= FreeDriveMap.DrivingRecoveryInset)) return false;
            if (!pin.Set(to.X, to.Z, to.Name, false)) return false;
            pin.Update(from.X, from.Z, false);
            bool routed = pin.Routed;
            pin.Clear();
            return routed;
        }

        /// <summary>The drops offered for one pickup: far enough, reachable, at most MaxDrops.</summary>
        internal static List<DistrictDirectory.Spot> Drops(IReadOnlyList<DistrictDirectory.Spot> candidates,
            DistrictDirectory.Spot pickup, Func<DistrictDirectory.Spot, bool> reachable)
        {
            var drops = new List<DistrictDirectory.Spot>();
            foreach (var c in candidates)
            {
                if (Dist(c.X, c.Z, pickup.X, pickup.Z) < MinDistance || !reachable(c)) continue;
                drops.Add(c);
                if (drops.Count == MaxDrops) break;
            }
            return drops;
        }

        internal static float Dist(float ax, float az, float bx, float bz)
        {
            float dx = ax - bx, dz = az - bz;
            return Sqrt(dx * dx + dz * dz);
        }
    }
}
