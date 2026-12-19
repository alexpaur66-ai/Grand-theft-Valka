using System;
using System.Collections.Generic;
using System.Globalization;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// Where the shared scooters stand at the start of a session. Design
    /// positions: flat, clear pavement next to the drive route, found by
    /// scanning Ground.bytes (see Checks/Scooter/README.md). No operator's real parking spots.
    /// Yaw is the street direction, clockwise from +Z.
    /// </summary>
    public static class ScooterDocks
    {
        public readonly struct Dock
        {
            public readonly string Name;
            public readonly float X, Z, Yaw;
            public readonly int Count;
            public Dock(string name, float x, float z, float yaw, int count)
            {
                Name = name; X = x; Z = z; Yaw = yaw; Count = count;
            }
        }

        /// <summary>Scooters in a dock stand side by side, this far apart (design).</summary>
        public const float Spacing = .75f;

        public static readonly Dock[] All =
        {
            new Dock("Plzeňská at Anděl", -29.7f, 6.8f, -97, 3),
            new Dock("Plzeňská, west", -117.7f, -5.7f, -96, 2),
            new Dock("Radlická", -148.2f, -391.1f, 162, 2),
            new Dock("Křížová corner", 121.6f, -1014.2f, 157, 3),
            new Dock("Křížová", 149.6f, -1528.4f, -178, 2),
            new Dock("Na Konvářce", 92.6f, -1817.7f, -155, 2),
        };

        /// <summary>Each scooter's stand: dock centre, then steps to the right of the street direction.</summary>
        public static IEnumerable<(string dock, float x, float z, float yaw)> Stands(IEnumerable<Dock> docks)
        {
            foreach (var d in docks)
            {
                float r = d.Yaw * (PI / 180), rx = Cos(r), rz = -Sin(r);
                for (int i = 0; i < d.Count; i++)
                {
                    float offset = (i - (d.Count - 1) * .5f) * Spacing;
                    yield return (d.Name, d.X + rx * offset, d.Z + rz * offset, d.Yaw);
                }
            }
        }
    }

    /// <summary>
    /// The fare of one ride (design prices, no operator's tariff): an unlock
    /// fee paid at once, then a price per started minute. The minutes are
    /// paid in one go when the ride ends, and each new minute starts only if
    /// the wallet still covers it.
    /// </summary>
    public sealed class ScooterFare
    {
        public const int Unlock = 20, PerMinute = 5;
        public float Seconds { get; private set; }
        public int Minutes => Math.Max(1, (int)Ceiling(Seconds / 60 - 1e-4f));
        public int Owed => Minutes * PerMinute;
        public int Total => Unlock + Owed;
        public static string Price => Wallet.Format(Unlock) + " + " + Wallet.Format(PerMinute) + "/min";

        /// <summary>Cost of a ride of this many seconds, unlock included.</summary>
        public static int For(float seconds) => Unlock + PerMinute * Math.Max(1, (int)Ceiling(seconds / 60 - 1e-4f));

        /// <summary>Advance the clock. False when the next started minute is not covered.</summary>
        internal bool Advance(float seconds, Wallet wallet)
        {
            int before = Minutes;
            float next = Seconds + Math.Max(0, seconds);
            int after = Math.Max(1, (int)Ceiling(next / 60 - 1e-4f));
            if (after > before && wallet.Crowns < after * PerMinute) return false;
            Seconds = next;
            return true;
        }
    }

    /// <summary>One ride, as the HUD and the end message show it.</summary>
    public readonly struct ScooterTrip
    {
        public readonly float Seconds, Metres;
        public readonly int Paid;
        public ScooterTrip(float seconds, float metres, int paid) { Seconds = seconds; Metres = metres; Paid = paid; }
        public string Text => (Metres >= 1000 ? (Metres / 1000).ToString("0.0", CultureInfo.InvariantCulture) + " km"
                                  : ((int)Round(Metres)).ToString(CultureInfo.InvariantCulture) + " m") +
                              "  ·  " + ((int)Ceiling(Seconds / 60 - 1e-4f)).ToString(CultureInfo.InvariantCulture) + " min  ·  " +
                              Wallet.Format(Paid);
    }

    /// <summary>
    /// The session's scooters. Unity-free: Checks/Scooter runs it against the
    /// real ground. Scooters stay where they are left (standing) or where
    /// the rider fell (lying) until the next launch.
    /// </summary>
    public sealed class ScooterFleet
    {
        public sealed class Scooter
        {
            public readonly int Id;
            public readonly string Dock;
            public float X, Z, Yaw, GroundY;
            public bool Lying;
            internal Scooter(int id, string dock, float x, float z, float yaw, float y)
            {
                Id = id; Dock = dock; X = x; Z = z; Yaw = yaw; GroundY = y;
            }
        }

        /// <summary>How close a walker must stand to unlock a scooter (design).</summary>
        public const float Reach = 1.1f;
        /// <summary>Step off only at or below this speed (design, about 8 km/h).</summary>
        public const float StepOffSpeed = 2.2f;

        readonly List<Scooter> scooters = new List<Scooter>();
        readonly Func<float, float, DriveSurface> sample;
        public IReadOnlyList<Scooter> Scooters => scooters;
        public ScooterModel Model { get; }
        public Scooter Ridden { get; private set; }
        public ScooterFare Fare { get; private set; }

        public ScooterFleet(Func<float, float, DriveSurface> sample, DriveObstacle[] obstacles,
                            DriveObstacle[] traffic, IEnumerable<ScooterDocks.Dock> docks)
        {
            this.sample = sample ?? throw new ArgumentNullException(nameof(sample));
            Model = new ScooterModel(sample, obstacles, traffic);
            foreach (var (dock, x, z, yaw) in ScooterDocks.Stands(docks))
                scooters.Add(new Scooter(scooters.Count, dock, x, z, yaw, sample(x, z).Height));
        }

        /// <summary>The closest scooter within reach that nobody rides, or null.</summary>
        public Scooter Nearest(float x, float z)
        {
            Scooter best = null;
            float bestDistance = Reach * Reach;
            foreach (var s in scooters)
            {
                if (s == Ridden) continue;
                // Measure to the deck, not the centre: the scooter is 1.2 m long.
                float r = s.Yaw * (PI / 180), fx = Sin(r), fz = Cos(r);
                float along = Math.Clamp((x - s.X) * fx + (z - s.Z) * fz, -ScooterModel.HalfLength, ScooterModel.HalfLength);
                float dx = x - (s.X + fx * along), dz = z - (s.Z + fz * along);
                float d = dx * dx + dz * dz;
                if (d <= bestDistance)
                {
                    bestDistance = d;
                    best = s;
                }
            }
            return best;
        }

        /// <summary>Pay the unlock fee and the first minute's cover, and start riding.</summary>
        internal string Unlock(Scooter s, Wallet wallet)
        {
            if (s == null || Ridden != null) return "";
            if (wallet.Crowns < ScooterFare.Unlock + ScooterFare.PerMinute)
                return "Not enough money    /    " + ScooterFare.Price;
            // A lying scooter is stood up first; it must fit where it lies.
            if (!Model.Fits(s.X, s.Z, s.Yaw)) return "No room to ride off here";
            wallet.Spend(ScooterFare.Unlock, "Scooter unlock");
            s.Lying = false;
            Ridden = s;
            Fare = new ScooterFare();
            Model.Place(s.X, s.Z, s.Yaw);
            return "Scooter unlocked    /    W ride  ·  S brake  ·  A D steer  ·  E step off";
        }

        /// <summary>Ride one frame. Ends the ride by itself when the next minute is not covered.</summary>
        internal ScooterEvent Step(float seconds, float throttle, float brake, float steer, Wallet wallet, out bool broke)
        {
            broke = false;
            if (Ridden == null) return ScooterEvent.None;
            var result = Model.Step(seconds, throttle, brake, steer);
            Sync();
            if (!Fare.Advance(seconds, wallet)) broke = true;
            return result;
        }

        void Sync()
        {
            Ridden.X = Model.X;
            Ridden.Z = Model.Z;
            Ridden.Yaw = Model.Yaw;
            Ridden.GroundY = Model.GroundY;
        }

        /// <summary>Leave the scooter standing where it is and pay the minutes.</summary>
        internal ScooterTrip Park(Wallet wallet) => End(wallet, false);

        /// <summary>The rider came off: the scooter lies where it stopped and the minutes are paid.</summary>
        internal ScooterTrip Fall(Wallet wallet) => End(wallet, true);

        ScooterTrip End(Wallet wallet, bool lying)
        {
            if (Ridden == null) return default;
            Sync();
            Ridden.Lying = lying;
            int owed = Fare.Owed;
            int paid = Math.Min(owed, wallet.Crowns);
            if (paid > 0) wallet.Spend(paid, "Scooter, " + Fare.Minutes.ToString(CultureInfo.InvariantCulture) + " min");
            var trip = new ScooterTrip(Fare.Seconds, Model.Distance, ScooterFare.Unlock + paid);
            Ridden = null;
            Fare = null;
            return trip;
        }

        /// <summary>A free spot for the rider's feet beside the scooter, or its centre.</summary>
        public (float x, float z) StandBeside(Scooter s, Func<float, float, bool> clear)
        {
            float r = s.Yaw * (PI / 180), rx = Cos(r), rz = -Sin(r);
            foreach (float side in new[] { -.75f, .75f, -1.2f, 1.2f })
            {
                float x = s.X + rx * side, z = s.Z + rz * side;
                if (Abs(sample(x, z).Height - s.GroundY) <= .2f && clear(x, z)) return (x, z);
            }
            return (s.X, s.Z);
        }
    }
}
