using System;
using System.Collections.Generic;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// Odd job: take a parcel from a shop door and bring it to a drop. Paid
    /// on arrival, with a bonus inside the par time. There is no fail state
    /// and no penalty: a parcel can be handed back at any time. All prices
    /// and times are design values, not measured ones.
    /// </summary>
    internal sealed class DeliveryJob
    {
        /// <summary>Crowns for any delivery before distance (design).</summary>
        internal const int BaseFare = 60;
        /// <summary>Crowns per metre of straight line from pickup to drop (design).</summary>
        internal const float PerMetre = .06f;
        /// <summary>Roads wind: expected drive = straight line × this (estimate).</summary>
        internal const float RoadFactor = 1.5f;
        /// <summary>Average drive speed that sets the par time, m/s (design, about 32 km/h).</summary>
        internal const float ParSpeed = 9f;
        /// <summary>Seconds for loading, turns and parking added to par (design).</summary>
        internal const float ParSlack = 30f;
        internal const float PickupRadius = 3.5f;
        internal const float ArriveRadius = 12f;
        /// <summary>Arrival needs the car (or the walker) below this speed, m/s.</summary>
        internal const float ArriveSpeed = 4f;

        internal enum Mode { Idle, Carrying }

        internal readonly struct Parcel
        {
            internal readonly DistrictDirectory.Spot Pickup, Drop;
            internal readonly int Fare, Bonus;
            internal readonly float Par;
            internal Parcel(DistrictDirectory.Spot pickup, DistrictDirectory.Spot drop)
            {
                Pickup = pickup;
                Drop = drop;
                float straight = DeliveryBoard.Dist(pickup.X, pickup.Z, drop.X, drop.Z);
                Fare = FareFor(straight);
                Bonus = Round5(Fare * .5f);
                Par = ParSlack + straight * RoadFactor / ParSpeed;
            }
        }

        readonly Action<int, string> earn;
        internal Mode State { get; private set; }
        internal Parcel Current { get; private set; }
        internal float Elapsed { get; private set; }
        internal int Delivered { get; private set; }
        internal int Earned { get; private set; }
        string previousDrop = "";

        internal DeliveryJob(Action<int, string> earn)
        {
            this.earn = earn ?? throw new ArgumentNullException(nameof(earn));
        }

        internal static int Round5(float crowns) => (int)(Round(crowns / 5f) * 5f);
        internal static int FareFor(float straightMetres) => Round5(BaseFare + PerMetre * Max(0, straightMetres));

        /// <summary>The nearest pickup door within reach, or -1.</summary>
        internal static int PickupAt(IReadOnlyList<DistrictDirectory.Spot> pickups, float x, float z)
        {
            int best = -1;
            float bestDistance = PickupRadius;
            for (int i = 0; i < pickups.Count; i++)
            {
                float d = DeliveryBoard.Dist(pickups[i].X, pickups[i].Z, x, z);
                if (d > bestDistance) continue;
                bestDistance = d;
                best = i;
            }
            return best;
        }

        /// <summary>
        /// The next drop for this pickup. Walks the offered list one place per
        /// delivery and skips the drop just paid, so six to ten parcels cover
        /// six to ten places.
        /// </summary>
        internal DistrictDirectory.Spot? Next(IReadOnlyList<DistrictDirectory.Spot> drops)
        {
            if (drops.Count == 0) return null;
            for (int i = 0; i < drops.Count; i++)
            {
                var drop = drops[(Delivered + i) % drops.Count];
                if (drop.Name != previousDrop || drops.Count == 1) return drop;
            }
            return drops[Delivered % drops.Count];
        }

        /// <summary>Hands over a parcel when the player stands at a door. False if one is already carried.</summary>
        internal bool TryTake(IReadOnlyList<DistrictDirectory.Spot> pickups, float x, float z,
            Func<DistrictDirectory.Spot, IReadOnlyList<DistrictDirectory.Spot>> dropsFor)
        {
            if (State == Mode.Carrying) return false;
            int at = PickupAt(pickups, x, z);
            if (at < 0) return false;
            var drop = Next(dropsFor(pickups[at]));
            if (drop == null) return false;
            Current = new Parcel(pickups[at], drop.Value);
            State = Mode.Carrying;
            Elapsed = 0;
            return true;
        }

        /// <summary>Gives the parcel back. No cost, no penalty.</summary>
        internal bool HandBack()
        {
            if (State != Mode.Carrying) return false;
            State = Mode.Idle;
            return true;
        }

        /// <summary>
        /// Call every driving frame with the player's position and signed speed.
        /// Returns the crowns paid on the frame the parcel arrives, otherwise 0.
        /// </summary>
        internal int Step(float dt, float x, float z, float speed)
        {
            if (State != Mode.Carrying) return 0;
            if (dt > 0) Elapsed += dt;
            if (DeliveryBoard.Dist(x, z, Current.Drop.X, Current.Drop.Z) > ArriveRadius || Abs(speed) > ArriveSpeed) return 0;
            int bonus = Elapsed <= Current.Par ? Current.Bonus : 0;
            int paid = Current.Fare + bonus;
            earn(paid, "Delivery to " + Current.Drop.Name + (bonus > 0 ? " (quick)" : ""));
            previousDrop = Current.Drop.Name;
            Delivered++;
            Earned += paid;
            LastBonus = bonus;
            LastDrop = Current.Drop.Name;
            State = Mode.Idle;
            return paid;
        }

        internal int LastBonus { get; private set; }
        internal string LastDrop { get; private set; } = "";
    }
}
