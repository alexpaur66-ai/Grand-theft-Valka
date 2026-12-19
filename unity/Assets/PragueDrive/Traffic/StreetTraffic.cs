using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using PragueDrive.Signals;
using static PragueDrive.DriveObstacle;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>How strongly city drivers react to the player. F6 cycles it in the game.</summary>
    internal enum TrafficTemper { Calm, Normal, Hot }

    // One independent drive per surveyed lane. The GT never follows these
    // paths. All movement, blink cues and arrival holds use simulation time.
    sealed class StreetTraffic
    {
        internal const int CitySaloon = 5;
        // Follower body mix (design): crossover 4, estate 2, hatchback 2, saloon 1, van 1 of 10.
        static readonly int[] FollowerModels = { 3, 3, 2, 0, 3, 1, 3, 0, 2, 4 };
        internal const float CitySaloonHalfWheelbase = 1.210f;
        const float HalfWidth = .90f, HalfLength = 2.15f;
        const float Brake = 3.1f, Pull = 1.85f;
        const float WalkerBrake = 6f;
        const int Rate = 120;
        const float Dt = 1f / Rate;
        const float PullJerk = 4.5f;
        const float Stopped = .02f, StopTarget = .05f, ReleaseTarget = .10f;
        readonly Driver[] drivers;
        readonly DriveObstacle[] tram;
        internal SightLine Occluders { get; }
        WalkingObserver foot;
        double ticks;

        public DriveObstacle[] Boxes { get; }
        public int Count => drivers.Length;
        public int Model(int i) => drivers[i].Model;
        public float Yaw(int i) => Atan2(Boxes[i].S, Boxes[i].C) * (180 / PI);
        public float Steer(int i) => drivers[i].Steer;
        public float Speed(int i) => drivers[i].Speed;
        internal int SoundModel(int i)
        {
            int model = Model(i);
            return model == CitySaloon ? 1 : model;
        }
        internal float Station(int i) => (float)drivers[i].Station;
        public float Travel(int i) => (float)drivers[i].Travel;
        public bool Braking(int i) => drivers[i].BrakeHold > 0;
        public int Signal(int i) => drivers[i].Signal;

        // Reactions to the player: a shove and twist when the GT hits a car,
        // a hard stop, a horn, a small swerve away from a car cutting in, and
        // a horn when the GT sits in the way. Off by default so the existing
        // traffic checks and replays keep the original lane-bound motion.
        internal bool Reactions { get; set; }
        internal TrafficTemper Temper { get; set; } = TrafficTemper.Normal;
        internal const float HitSpeed = .8f, MaxShove = 1.1f, MaxTwist = 12f, MaxDodge = .45f;
        float ShoveShare => Temper == TrafficTemper.Calm ? .35f : Temper == TrafficTemper.Hot ? .8f : .55f;
        float Patience => Temper == TrafficTemper.Calm ? 4.5f : Temper == TrafficTemper.Hot ? 1.2f : 2.5f;
        float ShockTime => Temper == TrafficTemper.Calm ? 1.6f : Temper == TrafficTemper.Hot ? 4f : 2.6f;
        public float Shove(int i) => drivers[i].Shove;
        public float Twist(int i) => drivers[i].Twist;
        internal bool Shaken(int i) => drivers[i].Shock > 0;
        internal int Hits { get; private set; }

        // Followers: extra cars that reuse a surveyed lane behind its own car,
        // keep a following gap and never take the signal-controlled lane.
        // Density picks how many tiers may enter; a car above the setting
        // leaves only where the GT cannot see it.
        internal int BaseCount { get; }
        internal int FollowerTiers { get; }
        int density;
        internal int Density
        {
            get => density;
            set => density = Math.Max(0, Math.Min(FollowerTiers, value));
        }
        internal const float FollowGap = 3f, StuckRelease = 6f;
        static readonly float[] FollowerLane = { 0, 300, 160, 160 };
        internal int Tier(int i) => drivers[i].Tier;
        internal int Onstage
        {
            get
            {
                int n = 0;
                foreach (var box in Boxes) if (box.HalfWidth > 0) n++;
                return n;
            }
        }

        /// <summary>The car on surveyed lane <paramref name="lane"/> closest to the
        /// listener, so each of the eleven engine voices follows a real car.</summary>
        internal int Voice(int lane, float x, float z)
        {
            int best = lane;
            float nearest = float.MaxValue;
            for (int i = 0; i < Count; i++)
            {
                if (drivers[i].Lane != drivers[lane].Lane || Boxes[i].HalfWidth <= 0) continue;
                float dx = Boxes[i].X-x, dz = Boxes[i].Z-z, d = dx*dx + dz*dz;
                if (d < nearest) { nearest = d; best = i; }
            }
            return best;
        }

        /// <summary>Length in seconds of a horn that starts now for car i, or zero.</summary>
        internal float TakeHorn(int i)
        {
            float horn = drivers[i].Horn;
            drivers[i].Horn = 0;
            return horn;
        }

        readonly struct Point
        {
            public readonly float X, Z, Limit;
            public readonly int Turn;
            public readonly bool Crossing;

            public Point(string[] row)
            {
                float Read(int i) => float.Parse(row[i], CultureInfo.InvariantCulture);
                if (row.Length != 5) throw new InvalidDataException("Missing traffic sample.");
                X = Read(0);
                Z = Read(1);
                Limit = Read(2);
                Turn = int.Parse(row[3], CultureInfo.InvariantCulture);
                Crossing = row[4] == "1";
                if (!(Abs(X) < 3000 && Abs(Z) < 3000 && Limit > 0 && Limit < 16)
                    || Turn < -1 || Turn > 1 || (!Crossing && row[4] != "0"))
                    throw new InvalidDataException("Invalid traffic sample.");
            }
        }

        sealed class Driver
        {
            public readonly Point[] Lane;
            public readonly string Name;
            public readonly int Tier;
            public readonly Driver Lead;
            public float Stuck;
            public JunctionDrive Junction;
            public readonly int Model;
            public double Station, Travel;
            public float Speed, BrakeHold, Steer, Retry;
            public float Acceleration, RestartDelay, ExtraGap;
            public uint Restarts;
            public bool WaitingForGap;
            public int Signal;
            // Reaction state, lateral metres to the right of the lane and
            // degrees clockwise. Dodge is the swerve target the spring follows.
            public float Shove, ShoveRate, Twist, TwistRate, Dodge, DodgeHold;
            public float Shock, Contact, Blocked, Horn, NextHorn;
            public bool PlayerAhead;

            public DriveObstacle Displace(in DriveObstacle lane)
            {
                if (Shove == 0 && Twist == 0) return lane;
                return new DriveObstacle(lane.X + Shove*lane.C, lane.Z - Shove*lane.S,
                    lane.HalfWidth, lane.HalfLength, Atan2(lane.S, lane.C)*(180/PI) + Twist);
            }

            public void Settle(float dt)
            {
                if (DodgeHold > 0) DodgeHold -= dt;
                else Dodge = 0;
                // A slow, slightly underdamped spring: the driver steers back to the lane.
                ShoveRate += (-2.6f*(Shove-Dodge) - 3f*ShoveRate)*dt;
                Shove = Max(-MaxShove, Min(MaxShove, Shove + ShoveRate*dt));
                TwistRate += (-4f*Twist - 3.6f*TwistRate)*dt;
                Twist = Max(-MaxTwist, Min(MaxTwist, Twist + TwistRate*dt));
                if (Abs(Shove-Dodge) < .002f && Abs(ShoveRate) < .002f) { Shove = Dodge; ShoveRate = 0; }
                if (Abs(Twist) < .02f && Abs(TwistRate) < .02f) Twist = TwistRate = 0;
                if (Shock > 0) Shock -= dt;
                if (Contact > 0) Contact -= dt;
            }

            public void Calm()
            {
                Shove = ShoveRate = Twist = TwistRate = Dodge = DodgeHold = 0;
                Shock = Contact = Blocked = Horn = NextHorn = 0;
                PlayerAhead = false;
            }
            public int End => Lane.Length - 1;

            public Driver(string[] header, List<Point> lane)
            {
                if (header.Length != 3 || lane.Count < 24)
                    throw new InvalidDataException("Incomplete traffic lane.");
                Name = header[0];
                Model = int.Parse(header[1], CultureInfo.InvariantCulture);
                int start = int.Parse(header[2], CultureInfo.InvariantCulture);
                if (Model < 0 || Model > CitySaloon || start < 0 || start >= lane.Count - 1)
                    throw new InvalidDataException("Invalid traffic departure.");
                Lane = lane.ToArray();
                for (int i = 1; i < Lane.Length; ++i)
                {
                    float dx = Lane[i].X - Lane[i-1].X, dz = Lane[i].Z - Lane[i-1].Z;
                    if (!(dx*dx + dz*dz > .96f && dx*dx + dz*dz < 1.03f))
                        throw new InvalidDataException("Traffic lane is not sampled every metre.");
                }
                Station = start;
                Speed = Lane[start].Limit;
            }

            // A follower shares the lead's surveyed lane and starts offstage.
            public Driver(Driver lead, int tier)
            {
                Lane = lead.Lane;
                Name = lead.Name;
                Model = FollowerModels[(lead.Model*3 + tier*7 + 1) % FollowerModels.Length];
                Tier = tier;
                Lead = lead;
                Station = End;
            }

            Point At(int s) => Lane[Math.Max(0, Math.Min(End, s))];

            public DriveObstacle Pose(float s)
            {
                int i = Math.Min(End - 1, (int)s);
                float t = s - i;
                Point a = Lane[i], b = Lane[i+1], prev = At(i-1), next = At(i+2);
                // Interpolate centred derivatives to keep heading continuous.
                float dx = (b.X-prev.X)*(1-t) + (next.X-a.X)*t;
                float dz = (b.Z-prev.Z)*(1-t) + (next.Z-a.Z)*t;
                return new DriveObstacle(a.X + t*(b.X-a.X), a.Z + t*(b.Z-a.Z),
                    HalfWidth, HalfLength, Atan2(dx, dz) * (180 / PI));
            }

            public void UpdateCues()
            {
                float s = (float)Station;
                DriveObstacle before = Pose(Max(0, s-1)), after = Pose(Min(End, s+1));
                float bend = after.S*before.C - after.C*before.S;
                float axle = Model == CitySaloon ? CitySaloonHalfWheelbase : 1.24f;
                Steer = Max(-24, Min(24, Atan(axle*bend) * (180 / PI)));
                Signal = Lane[(int)s].Turn;
            }

            // If a stationary queue extends back over a zebra, wait on the
            // approach instead of driving onto the paint and then stopping.
            public float KeepClear(float gap)
            {
                int i = (int)Station;
                if (Lane[i].Crossing) return gap;
                for (int j = i+1; j <= Math.Min(End, i+(int)gap+4); ++j)
                {
                    if (!Lane[j].Crossing) continue;
                    int first = j;
                    while (j < End && Lane[j+1].Crossing) ++j;
                    if (j + HalfLength + 1 < Station + gap || first < Station + HalfLength) continue;
                    return Max(0, first - (float)Station - HalfLength - 1.25f);
                }
                return gap;
            }
        }

        public StreetTraffic(string csv, DistrictGround ground, DriveObstacle[] tram, int followerTiers = 0)
        {
            this.tram = tram ?? Array.Empty<DriveObstacle>();
            // Only long wall segments qualify as occluders. A lamp post, tree
            // or parked hatchback is not enough to conceal a departing car.
            var solids = Array.FindAll(ground.Obstacles,
                b => b.HalfLength >= 2.6f && b.HalfWidth <= .18f);
            Occluders = new SightLine(solids);
            using var reader = new StringReader(csv);
            if (reader.ReadLine()?.TrimStart('\ufeff') != "x,z,limit,signal,crossing")
                throw new InvalidDataException("Expected traffic lanes.");
            var routes = new List<Driver>();
            var points = new List<Point>();
            string line;
            string[] header = null;
            while ((line = reader.ReadLine()) != null)
            {
                if (line.Length == 0) continue;
                if (line[0] == '@')
                {
                    if (header != null) routes.Add(new Driver(header, points));
                    header = line.Split(',');
                    points.Clear();
                }
                else if (header != null) points.Add(new Point(line.Split(',')));
                else throw new InvalidDataException("Missing traffic lane name.");
            }
            if (header == null) throw new InvalidDataException("Empty traffic file.");
            routes.Add(new Driver(header, points));
            BaseCount = routes.Count;
            FollowerTiers = Math.Max(0, Math.Min(FollowerLane.Length - 1, followerTiers));
            for (int tier = 1; tier <= FollowerTiers; ++tier)
                for (int j = 0; j < BaseCount; ++j)
                    if (routes[j].End >= FollowerLane[tier]) routes.Add(new Driver(routes[j], tier));
            drivers = routes.ToArray();
            Boxes = new DriveObstacle[Count];
            for (int i = 0; i < Count; ++i)
            {
                var driver = drivers[i];
                driver.ExtraGap = .9f * DriverVariation(i, 0);
                if (driver.Lead != null)
                {
                    driver.Retry = 2.5f + .9f*(i - BaseCount);
                    continue;
                }
                Boxes[i] = driver.Pose((float)driver.Station);
                driver.UpdateCues();
            }
        }

        internal void Signals(SignalController controller, JunctionOccupancy occupancy, int slot)
        {
            var d = Array.Find(drivers, driver => driver.Name == "@Radlická north junction")
                ?? throw new InvalidDataException("Missing Anděl traffic lane.");
            var path = new float[d.Lane.Length * 2];
            for (int i = 0; i < d.Lane.Length; ++i)
            {
                path[2*i] = d.Lane[i].X;
                path[2*i+1] = d.Lane[i].Z;
            }
            // Reserve 15 cm beyond each end of the lane collision box.
            d.Junction = new JunctionDrive(controller, occupancy, slot, "RadlickaSouthbound",
                path, d.Pose, 2 * (HalfLength + .15f), Brake, .3f, 40, .48f);
            d.Junction.Publish(d.Station, d.Speed);
        }

        static float DriverVariation(int lane, uint restart)
        {
            unchecked
            {
                uint hash = (uint)lane * 73856093u ^ restart * 19349663u ^ 0x9e3779b9u;
                hash = (hash ^ (hash >> 15)) * 0x2c1b3c6du;
                hash = (hash ^ (hash >> 12)) * 0x297a2d39u;
                return ((hash ^ (hash >> 15)) & 0xffffffu) / 16777216f;
            }
        }

        bool RailTraffic(in DriveObstacle box, float gap)
        {
            foreach (var b in tram)
                if (b.HalfWidth > 0 && Overlap(in box, in b, gap)) return true;
            return false;
        }

        bool NearRails(in DriveObstacle box, float range)
        {
            foreach (var body in tram)
                if (body.HalfWidth > 0 && Abs(body.X - box.X) < range && Abs(body.Z - box.Z) < range)
                    return true;
            return false;
        }

        // Keep vehicle resets hidden from the coach as well as the parked
        // car. The passenger has a view but no separate body in traffic.
        internal DriveObstacle PassengerCoach { private get; set; }

        bool Hidden(in DriveObstacle gt, in DriveObstacle box) =>
            foot.Hidden(Occluders, box.X, box.Z, 3) && HiddenFrom(gt, box) &&
            (PassengerCoach.HalfWidth <= 0 || HiddenFrom(PassengerCoach, box));

        bool HiddenFrom(in DriveObstacle gt, in DriveObstacle box)
        {
            float dx = box.X-gt.X, dz = box.Z-gt.Z, d = Sqrt(dx*dx + dz*dz);
            if (d > 800) return true;  // Beyond the 780 m far clip plus camera arm.
            if (d < 125) return false;
            // Test the two sides and middle of the chase camera's orbit.
            // A single open ray to either end of the car keeps it in place.
            float x = dz/d, z = -dx/d;
            for (int i = -8; i <= 8; i += 8)
            for (int j = -3; j <= 3; j += 3)
                if (Occluders.ClearBeyond(gt.X + x*i, gt.Z + z*i, box.X + x*j, box.Z + z*j, .97f))
                    return false;
            return true;
        }

        void ParkOffstage(int i)
        {
            var d = drivers[i];
            d.Speed = d.BrakeHold = d.Steer = 0;
            d.Acceleration = d.RestartDelay = 0;
            d.WaitingForGap = false;
            d.Signal = 0;
            d.Junction?.Reset();
            d.Calm();
            d.Stuck = 0;
            d.Retry = 2f + .63f*i;
            Boxes[i] = default;
        }

        // Called on travel or recovery only. Clearing one slot leaves the
        // other vehicles in place and preserves the shared array reference.
        public void MakeRoom(DriveModel car)
        {
            foot = default;
            var gt = car.ContactBox;
            for (int i = 0; i < Count; ++i)
            {
                if (Overlap(in gt, Boxes[i], .4f)) ParkOffstage(i);
                else if (Boxes[i].HalfWidth > 0)
                    drivers[i].Junction?.Publish(drivers[i].Station, drivers[i].Speed);
            }
        }

        public void Step(DriveModel car, float seconds, DriveObstacle walker = default)
        {
            if (!(seconds > 0) || float.IsInfinity(seconds)) return;
            foot.Observe(in walker, seconds);
            ticks += Math.Min(.25, seconds) * Rate;
            int count = (int)(ticks + .00001);
            ticks -= count;
            var gt = car.ContactBox;
            for (int i = 0; i < Count; ++i)
            {
                var d = drivers[i];
                double station = d.Station;
                bool onstage = Boxes[i].HalfWidth > 0;
                if (Reactions && onstage) React(i, d, in gt, car.Speed, Min(.25f, seconds));
                if (onstage && !Wanted(d) && Hidden(in gt, Boxes[i]))
                {
                    ParkOffstage(i);
                    continue;
                }
                for (int k = 0; k < count; ++k)
                {
                    if (Reactions) d.Settle(Dt);
                    if (Boxes[i].HalfWidth == 0 || d.Station >= d.End)
                        Terminal(i, d, in gt);
                    else Advance(i, d, in gt, car.Speed);
                }
                // Wheel steering and indicators are read after all collision ticks.
                if (Boxes[i].HalfWidth > 0)
                {
                    if (!onstage || d.Station != station) d.UpdateCues();
                    d.Junction?.Publish(d.Station, d.Speed);
                }
            }
        }

        // Contact with the GT and the horn, once per frame. Closing speed is
        // measured along the line between the two centres.
        void React(int i, Driver d, in DriveObstacle gt, float playerSpeed, float seconds)
        {
            var box = Boxes[i];
            if (d.Contact <= 0 && Overlap(in gt, in box, .08f))
            {
                float nx = box.X-gt.X, nz = box.Z-gt.Z, length = Sqrt(nx*nx + nz*nz);
                if (length > .01f)
                {
                    nx /= length;
                    nz /= length;
                    float rx = gt.S*playerSpeed - box.S*d.Speed, rz = gt.C*playerSpeed - box.C*d.Speed;
                    float closing = rx*nx + rz*nz;
                    if (closing >= HitSpeed) Hit(d, in box, nx, nz, closing);
                }
            }
            // Honk at a GT that keeps the car waiting, then again every few seconds.
            if (d.PlayerAhead && d.Speed < .1f) d.Blocked += seconds;
            else d.Blocked = d.NextHorn = 0;
            if (d.Blocked >= Patience && d.Blocked >= d.NextHorn)
            {
                d.Horn = Max(d.Horn, .45f);
                d.NextHorn = d.Blocked + 4 + 3*DriverVariation(i, d.Restarts);
            }
        }

        void Hit(Driver d, in DriveObstacle box, float nx, float nz, float closing)
        {
            float push = closing*ShoveShare;
            float side = nx*box.C - nz*box.S, along = nx*box.S + nz*box.C;
            d.ShoveRate += side*push;
            d.TwistRate += Sign(side)*Sign(along == 0 ? 1 : along)*Min(40, 9*closing*ShoveShare);
            // Pushed from behind the car lurches forward, otherwise it stops dead.
            d.Speed = along > 0 ? Min(d.Speed + along*push, 16) : Max(0, d.Speed + along*push);
            d.Shock = ShockTime;
            d.Contact = .6f;
            d.Horn = Max(d.Horn, Min(1.6f, .7f + .1f*closing));
            d.BrakeHold = .4f;
            ++Hits;
        }

        bool Wanted(Driver d) => d.Lead == null || (d.Tier <= density && d.Lead.Junction == null);

        // Another car of any lane within gap of this box.
        bool TrafficAt(in DriveObstacle box, int self, float gap)
        {
            for (int j = 0; j < Count; ++j)
                if (j != self && Boxes[j].HalfWidth > 0 && Overlap(in box, Boxes[j], gap)) return true;
            return false;
        }

        // Free distance to the next car ahead on the same surveyed lane.
        float LeaderGap(int i, Driver d)
        {
            float gap = float.MaxValue;
            for (int j = 0; j < Count; ++j)
            {
                var other = drivers[j];
                if (j == i || other.Lane != d.Lane || Boxes[j].HalfWidth <= 0 || other.Station <= d.Station) continue;
                gap = Min(gap, (float)(other.Station - d.Station) - 2*HalfLength - FollowGap);
            }
            return Max(0, gap);
        }

        // Room at the start of the lane for a whole car and its following gap.
        bool LaneStartClear(int i, Driver d)
        {
            for (int j = 0; j < Count; ++j)
                if (j != i && drivers[j].Lane == d.Lane && Boxes[j].HalfWidth > 0 &&
                    drivers[j].Station < 4*HalfLength + FollowGap + 2) return false;
            return true;
        }

        void Terminal(int i, Driver d, in DriveObstacle gt)
        {
            d.Retry -= Dt;
            if (d.Retry > 0) return;
            d.Retry = .8f;
            if (Boxes[i].HalfWidth > 0)
            {
                if (Hidden(in gt, Boxes[i])) ParkOffstage(i);
                return;
            }
            if (!Wanted(d)) return;
            var origin = d.Pose(0);
            if (!Hidden(in gt, in origin) || RailTraffic(in origin, .8f)) return;
            if (FollowerTiers > 0 && (TrafficAt(in origin, i, 1.5f) || !LaneStartClear(i, d))) return;
            d.Station = 0;
            d.Retry = 0;
            Boxes[i] = origin;
        }

        static float SpeedForTick(int lane, Driver driver, float speed, float target, float brake)
        {
            float braking = Max(0, speed - brake * Dt);
            if (speed <= Stopped && target <= (driver.WaitingForGap ? ReleaseTarget : StopTarget))
            {
                // Require a sustained opening. A fleeting positive target
                // must not move the car or finish an interrupted reaction.
                driver.WaitingForGap = true;
                driver.RestartDelay = 0;
                return braking;
            }
            if (driver.WaitingForGap)
            {
                if (driver.RestartDelay <= 0)
                    driver.RestartDelay = .45f + .60f * DriverVariation(lane, ++driver.Restarts);
                driver.RestartDelay = Max(0, driver.RestartDelay - Dt);
                if (driver.RestartDelay > 0)
                    return Min(speed, Max(target, braking));
                driver.WaitingForGap = false;
            }
            float pull = Min(Pull, driver.Acceleration + PullJerk * Dt);
            return Min(speed + pull * Dt, Max(target, braking));
        }

        void Advance(int i, Driver d, in DriveObstacle gt, float playerSpeed)
        {
            float s = (float)d.Station;
            int index = Math.Min(d.End-1, (int)s);
            float v = d.Speed, gap = d.End - s;
            float limit = d.Lane[index].Limit + (s-index)*(d.Lane[index+1].Limit-d.Lane[index].Limit);
            float horizon = v*v / (2*Brake) + 15;
            DriveObstacle current = Boxes[i];
            float dx = gt.X-current.X, dz = gt.Z-current.Z;
            float front = dx*current.S + dz*current.C;
            float range = horizon + 8 + Abs(playerSpeed);
            bool nearby = dx*dx + dz*dz < range*range;
            bool rails = NearRails(in current, horizon + 14);
            bool crossing = foot.Ahead(current.X, current.Z, current.S, current.C, horizon);
            float decel = Brake;
            d.PlayerAhead = false;
            if (rails || crossing || (nearby && front > -1))
            {
                for (float ahead = 0; ahead < Min(gap, horizon); ahead += .75f)
                {
                    var probe = d.Pose(s + ahead);
                    bool blocked = rails && RailTraffic(in probe, .42f);
                    if (nearby && front > -1)
                    {
                        blocked |= Overlap(in probe, in gt, .48f);
                        if (!blocked && Abs(playerSpeed) > .5f)
                        {
                            // Anticipate a moving cut-in, but never brake
                            // because a faster GT is following from behind.
                            float travel = playerSpeed * Min(1, (ahead+2)/Max(4, v));
                            var predicted = new DriveObstacle(gt.X + travel*gt.S, gt.Z + travel*gt.C,
                                gt.HalfWidth, gt.HalfLength, Atan2(gt.S, gt.C) * (180/PI));
                            blocked = Overlap(in probe, in predicted, .33f);
                        }
                    }
                    bool walker = !blocked && crossing && (Overlap(in probe, in foot.Body, .42f)
                        || (foot.Moving && Overlap(in probe, foot.Predict(ahead, v), .36f)));
                    bool approaching = !blocked && crossing
                        && foot.Enters(probe.X, probe.Z, probe.S, probe.C, HalfWidth, HalfLength, ahead, v);
                    if (!blocked && !walker && !approaching) continue;
                    if (blocked && Reactions && nearby && front > -1 && !(rails && RailTraffic(in probe, .42f)))
                    {
                        d.PlayerAhead = true;
                        // Swerve away from a GT cutting in close ahead.
                        if (v > 1 && ahead < 22 && Abs(playerSpeed) > .5f)
                        {
                            float lateral = (gt.X-probe.X)*probe.C - (gt.Z-probe.Z)*probe.S;
                            if (Abs(lateral) > .3f)
                            {
                                d.Dodge = -Sign(lateral)*MaxDodge;
                                d.DodgeHold = .9f;
                            }
                        }
                    }
                    float room = Max(0, ahead - 2.5f - d.ExtraGap);
                    if (walker || approaching)
                        decel = WalkingObserver.CrossingBrake(v, room, Brake, WalkerBrake, Dt);
                    gap = d.KeepClear(room);
                    break;
                }
            }
            if (FollowerTiers > 0) gap = Min(gap, LeaderGap(i, d));
            // Budget this tick's trapezoidal travel before the final stop.
            double brake = Brake * .99, halfTickBrake = brake * Dt / 2;
            float target = Min(limit, (float)Math.Max(0, Math.Sqrt(Math.Max(0,
                halfTickBrake * halfTickBrake + 2 * brake * Max(0, gap) - brake * Dt * v)) - halfTickBrake));
            double boundary = double.PositiveInfinity;
            if (d.Junction != null)
                target = Min(target, d.Junction.Limit(d.Station, v, Dt, target, in gt, in foot.Body, out boundary));
            if (Reactions && d.Shock > 0)
            {
                // Shaken: a hard stop and a moment before moving on.
                target = 0;
                decel = WalkerBrake;
            }
            float next = SpeedForTick(i, d, v, target, decel);
            double advance = .5 * (next+v) * Dt;
            if (advance > 0 && d.End - d.Station - advance < .004) advance = d.End - d.Station;
            if (d.Station + advance >= boundary)
            {
                advance = boundary - d.Station;
                next = 0;
            }
            var body = d.Displace(d.Pose((float)(d.Station + advance)));
            // Always test the actual walker, even for the final small nudge
            // and the rear corner sweeping behind a turning car.
            bool jammed = FollowerTiers > 0 && TrafficAt(in body, i, 0);
            if (jammed)
            {
                // Two lanes crossing can lock. A follower gives way by leaving
                // once the GT cannot see it.
                d.Stuck += Dt;
                if (d.Lead != null && d.Stuck > StuckRelease && Hidden(in gt, in current))
                {
                    ParkOffstage(i);
                    return;
                }
            }
            else d.Stuck = 0;
            if (jammed || (nearby && Overlap(in body, in gt, 0)) || (rails && RailTraffic(in body, 0))
                || (foot.Active && Overlap(in body, in foot.Body, 0)))
            {
                d.Speed = 0;
                d.BrakeHold = .4f;
                d.Acceleration = d.RestartDelay = 0;
                d.WaitingForGap = true;
                return;
            }
            d.Station += advance;
            d.Travel += advance;
            d.Speed = d.Station < d.End ? next : 0;
            d.Acceleration = Max(0, (d.Speed - v) / Dt);
            d.BrakeHold = d.WaitingForGap || target < v-.004f || target <= StopTarget
                ? .35f : Max(0, d.BrakeHold-Dt);
            Boxes[i] = body;
        }
    }
}
