using System;
using System.Globalization;
using System.IO;
using PragueDrive.Signals;
using static System.MathF;
#if !TRAM_CHECK
using UnityEngine;
#endif

namespace PragueDrive
{
    // Where the coach stands with its doors cycling. None while moving or
    // holding between stops.
    enum TramStop { None, Andel, FarEnd }

    // Answer to a request to wait at Anděl. Only Moved needs a fade: the
    // coach has been placed at the stop. Arriving and Holding leave it where
    // it is, already on its way in or already at the stop.
    enum TramWait { Moved, Arriving, Holding, NotOnFoot, TooFar, Aboard, CarBlocks, WalkerBlocks }

    // A coach root at rail-top level: +X is the door (right) side, +Z forward.
    readonly struct TramFrame
    {
        public readonly float X, Z, Yaw;
        readonly float s, c;

        internal TramFrame(float x, float z, float s, float c)
        {
            X = x;
            Z = z;
            this.s = s;
            this.c = c;
            Yaw = Atan2(s, c) * (180 / PI);
        }

        public float WorldX(float localX, float localZ) => X + localX*c + localZ*s;
        public float WorldZ(float localX, float localZ) => Z - localX*s + localZ*c;
    }

    // A right-hand service on the mapped rails. Distances are in metres from
    // the southern end. Motion uses simulation time, including door dwell.
    sealed partial class StreetTram
    {
        const float Bogie = 3.35f, Start = 10, Dwell = 7.8f;
        const float ReverseLimit = 6, Turnaround = 3;
        const float HalfLength = 7.23f;
        JunctionDrive junction;
        const int TickRate = 120;
        const float Acceleration = 1.18f, Deceleration = 1.5f;
        const float WalkerBrake = 2.5f, WalkerRelease = .8f;
        // Remaining dwell at which a held stop freezes. The doors are fully
        // open from 6.4 s down to 1.55 s, and the bell rings at 1.9 s.
        const float HoldAt = 3;
        // Door centres along the coach and the pavement landing beside them,
        // from Tools/TramRide (2.28–2.48 m at the six measured doors).
        public const float DoorSpacing = 5.4f, LandingX = 2.4f, InsideX = .45f, Floor = .834f;
        readonly Rail[] rail;
        readonly float andel, end;
        readonly bool returnService;
        float stop, remaining, bellCooldown, retry, walkerHold;
        float turnaround;
        int direction = 1;
        WalkingObserver foot;
        internal SightLine Occluders { private get; set; }
        internal StreetTram Other { private get; set; }
        internal DriveObstacle[] RoadTraffic { private get; set; } = Array.Empty<DriveObstacle>();
        double station, steps;
        long passengerTicks;
        static readonly float PassengerSway = 1 - Exp(-1f / (TickRate * .35f));
        Pose pose;
        bool waiting;

        public float X => pose.X;
        public float Z => pose.Z;
        public float Speed { get; private set; }
        public float Bell { get; private set; }
        public float Doors { get; private set; }
        public bool Braking { get; private set; }
        // Motor effort along the current direction of travel, including an
        // empty reverse. +1 is full acceleration and -1 full braking.
        internal float DriveEffort { get; private set; }
        public DriveObstacle[] Boxes { get; } = new DriveObstacle[3];
        internal float Station => (float)station;
        internal bool IsReturn => returnService;
        internal bool Repositioning => returnService && direction < 0;
        internal bool OutOfService => Repositioning || returnService && Station >= end && !Aboard && remaining <= 0;
        internal double PassengerClock => passengerTicks / (double)TickRate;
        internal float PassengerForward { get; private set; }
        internal float PassengerLateral { get; private set; }

        /// <summary>True from Board until Release or a player teleport.</summary>
        public bool Aboard { get; private set; }
        /// <summary>True while a wait request holds the coach at Anděl.</summary>
        public bool Waiting => waiting;
        internal float RideFraction => Math.Clamp((Station - andel) / (end - andel), 0, 1);
        public TramFrame Frame => new TramFrame(pose.X, pose.Z, pose.S, pose.C);
        /// <summary>The coach pose at Anděl and at the far end of the run.</summary>
        public TramFrame StopFrame(TramStop where)
        {
            if (where == TramStop.None) throw new ArgumentException("Choose a stop.");
            var p = AtBogieCenters(where == TramStop.Andel ? andel : end);
            return new TramFrame(p.X, p.Z, p.S, p.C);
        }

        public TramStop StopType =>
            Speed != 0 || remaining <= 0 ? TramStop.None
            : Station == andel ? TramStop.Andel
            : Station >= end ? TramStop.FarEnd : TramStop.None;

        // Doors fully open with the coach at rest. The dwell decides the
        // rest: the leaves only reach 1 between 6.4 s and 1.55 s remaining.
        bool Open => Speed == 0 && remaining > 0 && Doors == 1;
        /// <summary>The player may board now: Anděl, coach at rest, doors fully open.</summary>
        public bool SafeBoarding => !Aboard && Open && Station == andel;
        /// <summary>The rider may step off now: coach at rest at either stop, doors fully open.</summary>
        public bool SafeAlighting => Aboard && Open && StopType != TramStop.None;

        readonly struct Rail
        {
            public readonly float X, Z, Wire, Limit;

            public Rail(float x, float z, float wire, float limit)
            {
                X = x;
                Z = z;
                Wire = wire;
                Limit = limit;
            }
        }

        // Average the bogie positions, not the path tangent. This allows the
        // outer end of a long coach to swing wide through a sharp turnout.
        readonly struct Pose
        {
            public readonly float X, Z, S, C;
            public float Yaw => Atan2(S, C) * (180 / PI);

            public Pose(Rail rear, Rail front)
            {
                X = (rear.X + front.X) * .5f;
                Z = (rear.Z + front.Z) * .5f;
                float x = front.X - rear.X, z = front.Z - rear.Z;
                float length = Sqrt(x*x + z*z);
                S = x / length;
                C = z / length;
            }

            // Use the rectangular clearance envelope ahead of the tram.
            // Contacts use the narrower, rounded ends of the physical coach.
            public bool Occupied(in DriveObstacle gt, float margin)
            {
                float dx = gt.X - X, dz = gt.Z - Z;
                float parallel = Abs(C * gt.C + S * gt.S), across = Abs(S * gt.C - C * gt.S);
                float w = 1.27f + margin, l = HalfLength + margin;
                return Abs(dx*C - dz*S) < w + gt.HalfWidth*parallel + gt.HalfLength*across
                    && Abs(dx*S + dz*C) < l + gt.HalfLength*parallel + gt.HalfWidth*across
                    && Abs(dx*gt.C - dz*gt.S) < gt.HalfWidth + w*parallel + l*across
                    && Abs(dx*gt.S + dz*gt.C) < gt.HalfLength + l*parallel + w*across;
            }
        }

        internal StreetTram(string csv, bool returnService = false)
        {
            this.returnService = returnService;
            var lines = csv.Split(new[] { '\n' }, StringSplitOptions.RemoveEmptyEntries);
            if (lines.Length < 80 || lines[0].Trim().TrimStart('\ufeff') != "x,z,wire,limit,andel")
                throw new InvalidDataException("Expected a metre-spaced tram line.");
            rail = new Rail[lines.Length - 1];
            for (int i = 0; i < rail.Length; ++i)
            {
                var row = lines[i+1].Trim().Split(',');
                if (row.Length != 5 || (row[4] != "0" && row[4] != "1"))
                    throw new InvalidDataException("Invalid tram track row.");
                float Read(int k) => float.Parse(row[k], CultureInfo.InvariantCulture);
                var p = new Rail(Read(0), Read(1), Read(2), Read(3));
                if (!(Abs(p.X) < 3000 && Abs(p.Z) < 3000 && Abs(p.Wire) < 150 && p.Limit > 0 && p.Limit <= 15))
                    throw new InvalidDataException("Invalid tram sample.");
                if (i > 0)
                {
                    float x = p.X - rail[i-1].X, z = p.Z - rail[i-1].Z;
                    if (!(x*x + z*z > .89f && x*x + z*z < 1.01f))
                        throw new InvalidDataException("Discontinuous tram track.");
                }
                rail[i] = p;
                if (row[4] == "1")
                {
                    if (andel > 0) throw new InvalidDataException("Duplicate Anděl stop.");
                    andel = i;
                }
            }
            end = rail.Length - 1 - Start;
            if (andel < Start + 10 || andel >= end)
                throw new InvalidDataException("Missing Anděl stop.");
            Depart(returnService ? Start : andel - 4, returnService ? 0 : 3.4f);
        }

        internal void Signals(SignalController controller, JunctionOccupancy occupancy, int slot)
        {
            var path = new float[rail.Length * 2];
            for (int i = 0; i < rail.Length; ++i)
            {
                path[2*i] = rail[i].X;
                path[2*i+1] = rail[i].Z;
            }
            DriveObstacle Envelope(float s)
            {
                var p = AtBogieCenters(s);
                return new DriveObstacle(p.X, p.Z, 1.27f, HalfLength, p.Yaw);
            }
            junction = new JunctionDrive(controller, occupancy, slot, "RadlickaNorthbound",
                path, Envelope, 2 * HalfLength, Deceleration, 1, 80, .16f);
            junction.Publish(station, Speed);
        }

        Rail At(float s)
        {
            int i = (int)s;
            float t = s - i;
            Rail a = rail[i], b = rail[i+1];
            return new Rail(a.X + t*(b.X-a.X), a.Z + t*(b.Z-a.Z),
                            a.Wire + t*(b.Wire-a.Wire), a.Limit + t*(b.Limit-a.Limit));
        }

        Pose AtBogieCenters(float s) => new Pose(At(s - Bogie), At(s + Bogie));

        void Depart(float s, float speed)
        {
            junction?.Reset();
            direction = 1;
            station = s;
            stop = s < andel ? andel : end;
            Speed = speed;
            DriveEffort = 0;
            Braking = s >= andel - 4;
            remaining = Doors = Bell = bellCooldown = retry = turnaround = walkerHold = 0;
            PassengerForward = PassengerLateral = 0;
            pose = AtBogieCenters(s);
            Refresh();
        }

        void Refresh()
        {
            junction?.Publish(station, Speed);
            float yaw = pose.Yaw;
            Boxes[0] = new DriveObstacle(X, Z, 1.27f, 6.32f, yaw);
            Boxes[1] = new DriveObstacle(X + pose.S*6.765f, Z + pose.C*6.765f, .98f, .465f, yaw);
            Boxes[2] = new DriveObstacle(X - pose.S*6.765f, Z - pose.C*6.765f, .98f, .465f, yaw);
#if !TRAM_CHECK
            if (root != null) Place();
#endif
        }

        static DriveObstacle Player(DriveModel car) =>
            new DriveObstacle(car.X, car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, car.Yaw);

        // Only called on player teleport. Ordinary traffic never warps away.
        public void MakeRoom(DriveModel car)
        {
            foot = default;
            retry = walkerHold = 0;
            Aboard = waiting = false;
            var player = Player(car);
            if (pose.Occupied(in player, .15f))
            {
                float preferred = returnService || Station > end * .5f ? Start : andel - 4;
                for (float offset = 0; offset <= end - Start; offset += 1)
                {
                    if (TryPlace(preferred - offset, in player) ||
                        offset > 0 && TryPlace(preferred + offset, in player)) break;
                }
            }
            else junction?.Publish(station, Speed);
        }

        bool TryPlace(float at, in DriveObstacle player)
        {
            if (at < Start || at >= end) return false;
            var candidate = AtBogieCenters(at);
            if (candidate.Occupied(in player, .15f) || MovingBlocked(in candidate, .13f, .15f)) return false;
            Depart(at, returnService ? 0 : 3.4f);
            return true;
        }

        public void Step(DriveModel car, float seconds, DriveObstacle walker = default)
        {
            if (!(seconds > 0) || float.IsInfinity(seconds)) return;
            // A rider stands inside the coach. Their body must not stop it.
            foot.Observe(Aboard ? default : walker, seconds);
            if (waiting && !Aboard && !NearStop(foot)) waiting = false;
            var player = Player(car);
            // Match the GT's 250 ms limit and use a fixed clock so station
            // approaches and bell strikes do not vary with the render rate.
            steps += Math.Min(.25, seconds) * TickRate;
            int count = (int)(steps + .00001);
            steps -= count;
            for (int i = 0; i < count; ++i)
            {
                double before = station;
                var axis = pose;
                float speed = Speed;
                int travelDirection = direction;
                Tick(in player, 1f / TickRate);
                if (Math.Abs(station - before) > 1) continue; // Depart placed the coach at a new station.
                float along = (Speed - speed) * TickRate * travelDirection;
                float turn = pose.S * axis.C - pose.C * axis.S;
                float across = turn * (.5f * (Speed + speed)) * TickRate * travelDirection;
                PassengerForward += (Math.Clamp(along, -3, 3) - PassengerForward) * PassengerSway;
                PassengerLateral += (Math.Clamp(across, -3, 3) - PassengerLateral) * PassengerSway;
            }
            passengerTicks += count;
            if (waiting && Station > andel && !returnService) waiting = false;
            Refresh();
        }

        // A wait lasts while the player stays on foot near the Anděl stop.
        bool NearStop(in WalkingObserver walker)
        {
            if (!walker.Active) return false;
            var stopPose = AtBogieCenters(andel);
            float dx = walker.Body.X - stopPose.X, dz = walker.Body.Z - stopPose.Z;
            return dx*dx + dz*dz < 60*60;
        }

        TramWait Blocked(in DriveObstacle gt, in DriveObstacle walker)
        {
            for (float s = andel; s <= end; ++s)
            {
                var probe = AtBogieCenters(Min(s, end));
                if (probe.Occupied(in gt, .16f)) return TramWait.CarBlocks;
                if (walker.HalfWidth > 0 && probe.Occupied(in walker, .38f)) return TramWait.WalkerBlocks;
            }
            return TramWait.Moved;
        }

        /// <summary>What RequestWait would do now, without changing anything.</summary>
        public TramWait CanWait(DriveModel car, DriveObstacle walker)
        {
            if (Aboard) return TramWait.Aboard;
            if (!(walker.HalfWidth > 0 && walker.HalfLength > 0)) return TramWait.NotOnFoot;
            var probe = new WalkingObserver();
            probe.Observe(in walker, 1f / TickRate);
            if (!NearStop(probe)) return TramWait.TooFar;
            // A player cannot move the parked car once aboard. Check the
            // whole ride even when the coach has arrived on its own.
            var result = Blocked(Player(car), in walker);
            if (result != TramWait.Moved) return result;
            // The return coach always approaches physically, including
            // when it is finishing its empty run back to the platform.
            if (returnService) return Station == andel && remaining > 0 ? TramWait.Holding : TramWait.Arriving;
            // Within 30 m the coach is already braking for the stop.
            if (Station < andel && Station >= andel - 30) return TramWait.Arriving;
            if (Station == andel && remaining > 0) return TramWait.Holding;
            var landing = AtBogieCenters(andel);
            if (MovingBlocked(in landing, .13f, .15f)) return TramWait.Arriving;
            return TramWait.Moved;
        }

        /// <summary>
        /// The player, on foot within 60 m of Anděl, asks the coach to wait.
        /// Moved: the coach now stands at Anděl, doors starting to open. Call
        /// it only behind a full fade. Arriving and Holding: nothing moved and
        /// the coach holds its doors open at Anděl. The hold ends on Board,
        /// CancelWait, MakeRoom, or when the player drives or walks 60 m away.
        /// Refusals change nothing. The GT is never moved.
        /// </summary>
        public TramWait RequestWait(DriveModel car, DriveObstacle walker)
        {
            var answer = CanWait(car, walker);
            if (answer > TramWait.Holding) return answer;
            waiting = true;
            foot.Observe(in walker, 1f / TickRate);
            if (answer == TramWait.Holding && remaining < HoldAt)
            {
                // Mirror the closing parameter onto the opening curve. The
                // two smoothsteps meet at the same aperture, even if the bell
                // has already rung or the leaves have nearly shut.
                float aperture = Math.Clamp((remaining - .45f) / 1.1f, 0, 1);
                remaining = aperture >= 1 ? HoldAt : Dwell - .35f - 1.05f * aperture;
            }
            if (answer != TramWait.Moved) return answer;
            junction?.Reset();
            station = andel;
            stop = end;
            Speed = 0;
            DriveEffort = 0;
            Braking = true;
            remaining = Dwell;
            Doors = Bell = bellCooldown = retry = walkerHold = 0;
            pose = AtBogieCenters(andel);
            Refresh();
            return answer;
        }

        public void CancelWait() => waiting = false;

        /// <summary>Starts the ride. False unless SafeBoarding.</summary>
        public bool Board(DriveModel car, DriveObstacle walker)
        {
            if (!SafeBoarding || CanWait(car, walker) != TramWait.Holding) return false;
            Aboard = true;
            waiting = false;
            return true;
        }

        /// <summary>
        /// The pavement landing beside door -1, 0 or 1 (rear, middle, front)
        /// and its point just inside the coach on the floor.
        /// </summary>
        public void Door(int door, out float landingX, out float landingZ, out float insideX, out float insideZ)
        {
            if (door < -1 || door > 1) throw new ArgumentOutOfRangeException(nameof(door));
            var frame = Frame;
            landingX = frame.WorldX(LandingX, door*DoorSpacing);
            landingZ = frame.WorldZ(LandingX, door*DoorSpacing);
            insideX = frame.WorldX(InsideX, door*DoorSpacing);
            insideZ = frame.WorldZ(InsideX, door*DoorSpacing);
        }

        internal bool CanRelease(DriveModel car, int door)
        {
            if (!SafeAlighting) return false;
            Door(door, out float x, out float z, out _, out _);
            var landing = new DriveObstacle(x, z, .45f, .45f, Frame.Yaw);
            return !DriveObstacle.Overlap(Player(car), in landing, .1f);
        }

        /// <summary>
        /// Ends the ride through door -1, 0 or 1. False, and the rider stays
        /// aboard with the doors held, unless SafeAlighting and the GT is
        /// clear of that landing. True lets the dwell finish normally.
        /// </summary>
        public bool Release(DriveModel car, int door)
        {
            if (!CanRelease(car, door)) return false;
            Aboard = false;
            return true;
        }

        static float Smooth(float value)
        {
            float t = Min(1, Max(0, value));
            return t*t*(3 - 2*t);
        }

        void Ring()
        {
            Bell = 1;
            bellCooldown = 6;
        }

        bool MovingNearby(float range)
        {
            if (Other != null && Abs(X - Other.X) < range && Abs(Z - Other.Z) < range) return true;
            foreach (var box in RoadTraffic)
                if (box.HalfWidth > 0 && Abs(X - box.X) < range && Abs(Z - box.Z) < range) return true;
            return false;
        }

        bool MovingBlocked(in Pose candidate, float coachGap, float roadGap)
        {
            if (Other != null)
                foreach (var box in Other.Boxes)
                    if (candidate.Occupied(in box, coachGap)) return true;
            foreach (var box in RoadTraffic)
                if (box.HalfWidth > 0 && candidate.Occupied(in box, roadGap)) return true;
            return false;
        }

        void Tick(in DriveObstacle gt, float dt)
        {
            DriveEffort = 0;
            Bell = Bell > .0001f ? Bell * Exp(-3.1f * dt) : 0;
            bellCooldown -= dt;
            if (remaining > 0)
            {
                float left = remaining - dt;
                // Hold the doors open for a rider at the far end, or for a
                // requested wait at Anděl. Release resumes the same dwell.
                bool hold = Station == andel ? (returnService || waiting) && !Aboard : Aboard;
                if (hold && remaining >= HoldAt && left < HoldAt) left = HoldAt;
                if (remaining > 1.9f && left <= 1.9f) Ring();
                remaining = Max(0, left);
                Doors = Smooth((Dwell - remaining - .35f) / 1.05f) * Smooth((remaining - .45f) / 1.1f);
                return;
            }
            float dx = gt.X - X, dz = gt.Z - Z;
            if (Station >= end && !Repositioning)
            {
                // Never despawn the coach with a rider inside.
                if (Aboard) return;
                if (returnService)
                {
                    turnaround += dt;
                    if (turnaround < Turnaround) return;
                    turnaround = 0;
                    direction = -1;
                    stop = andel;
                    return;
                }
                // Hold at the terminus if either end is near the player.
                var origin = At(Start);
                float x = gt.X - origin.X, z = gt.Z - origin.Z;
                if (dx*dx + dz*dz <= 145*145 || x*x + z*z <= 145*145) return;
                if (foot.Active)
                {
                    retry -= dt;
                    if (retry > 0) return;
                    retry = .5f;
                    if (!foot.Hidden(Occluders, X, Z, 8)
                        || !foot.Hidden(Occluders, origin.X, origin.Z, 8)) return;
                }
                // The other rider may still see this service even while
                // their GT and physical walking body are elsewhere.
                if (Other?.Aboard == true &&
                    (!HiddenFromPassenger(X, Z) || !HiddenFromPassenger(origin.X, origin.Z))) return;
                var spawn = AtBogieCenters(Start);
                if (!MovingBlocked(in spawn, .13f, .15f) &&
                    (!foot.Active || !spawn.Occupied(in foot.Body, .38f)))
                    Depart(Start, 4);
                return;
            }

            float room = (stop - Station) * direction;
            float limit = Repositioning ? Min(ReverseLimit, At(Station).Limit) : At(Station).Limit;
            float target = Min(limit, Sqrt(2 * Deceleration * room));
            float horizon = Speed*Speed / (2 * Deceleration) + 4;
            bool nearby = dx*dx + dz*dz < (horizon+11)*(horizon+11);
            bool approaching = nearby && (dx*pose.S + dz*pose.C)*direction > 0;
            bool crossing = foot.Ahead(X, Z, direction*pose.S, direction*pose.C, horizon);
            bool moving = MovingNearby(horizon + 17);
            float decel = Deceleration;
            bool heldByWalker = false;
            if (approaching || crossing || moving)
            {
                for (float ahead = 0; ahead <= Min(horizon, room); ++ahead)
                {
                    var probe = AtBogieCenters(Station + ahead*direction);
                    bool blocked = approaching && probe.Occupied(in gt, .16f)
                                   || moving && MovingBlocked(in probe, .13f, .35f);
                    bool walker = !blocked && crossing && (probe.Occupied(in foot.Body, .38f)
                        || (foot.Moving && probe.Occupied(foot.Predict(ahead, Speed), .32f)));
                    bool approachingWalker = !blocked && crossing
                        && foot.Enters(probe.X, probe.Z, probe.S, probe.C, 1.27f, HalfLength, ahead, Speed);
                    if (!blocked && !walker && !approachingWalker) continue;
                    float gap = Max(0, ahead - 2);
                    if (walker || approachingWalker)
                        decel = WalkingObserver.CrossingBrake(Speed, gap, Deceleration, WalkerBrake, dt);
                    heldByWalker = (walker || approachingWalker) && gap == 0 && Speed < .05f;
                    target = Min(target, Sqrt(2 * Deceleration * gap));
                    if (bellCooldown <= 0 && ahead < 8) Ring();
                    break;
                }
            }
            if (heldByWalker) walkerHold = WalkerRelease;
            else walkerHold = Max(0, walkerHold - dt);
            if (walkerHold > 0 && Speed < .05f) target = 0;
            double boundary = double.PositiveInfinity;
            if (junction != null)
                target = Min(target, junction.Limit(station, Speed, dt, target, in gt, in foot.Body, out boundary));
            Braking = target < Speed || target == 0;
            float v = Min(Speed + Acceleration*dt, Max(target, Speed - decel*dt));
            double travel = Math.Min((stop - station)*direction, .5 * (Speed + v) * dt);
            double next = station + direction*travel;
            if ((stop - next)*direction < .006) next = stop;
            // A signal halt never enters station dwell or cycles the doors.
            if (next >= boundary) { next = boundary; v = 0; Braking = true; }
            var candidate = AtBogieCenters((float)next);
            // Catch a last-instant cut-in, including the swing of the rear.
            if ((nearby && candidate.Occupied(in gt, 0))
                || (foot.Active && candidate.Occupied(in foot.Body, 0))
                || (moving && MovingBlocked(in candidate, 0, 0)))
            {
                Braking = true;
                Speed = 0;
                return;
            }
            station = next;
            pose = candidate;
            float change = v - Speed;
            DriveEffort = Math.Clamp(change / ((change < 0 ? Deceleration : Acceleration) * dt), -1, 1);
            Speed = v;
            if (station != stop) return;
            Speed = 0;
            DriveEffort = 0;
            Braking = true;
            direction = 1;
            stop = end;
            remaining = Dwell;
            walkerHold = 0;
        }

        bool HiddenFromPassenger(float x, float z)
        {
            var watcher = new WalkingObserver();
            var body = Other.Boxes[0];
            watcher.Observe(in body, 1f / TickRate);
            return watcher.Hidden(Occluders, x, z, 8);
        }

#if !TRAM_CHECK
        readonly DistrictGround ground;
        readonly Transform root, front, rear, collector, shadow;
        readonly TramPassengers passengers;
        PassengerMotion.Coach replayPassengers;
        bool showingReplay;
        internal Transform Saloon => root;

        internal void SetReplayHidden(bool hidden)
        {
            if (root.gameObject.activeSelf != hidden) return;
            root.gameObject.SetActive(!hidden);
            SetBeam(!hidden, lastReverse);
        }
        readonly Transform[] leaves = new Transform[12];
        readonly Mesh contact;
        readonly Vector3[] patch;
        readonly MeshRenderer brakes, lamps, blind, fleet;
        readonly Texture2D returnBoard, emptyBoard;
        readonly int head, forward;
        readonly MaterialPropertyBlock tint = new MaterialPropertyBlock();
        static readonly int Head = Shader.PropertyToID("_PragueTramHead");
        static readonly int Forward = Shader.PropertyToID("_PragueTramForward");
        static readonly int ReturnHead = Shader.PropertyToID("_PragueReturnTramHead");
        static readonly int ReturnForward = Shader.PropertyToID("_PragueReturnTramForward");
        static readonly int ReversedEnd = Shader.PropertyToID("_PragueTramEnd");
        static readonly int ColorKey = Shader.PropertyToID("_BaseColor");
        static readonly int BaseMap = Shader.PropertyToID("_BaseMap");
        float lastDoor = -1, lastPosition = -1, lastBrake = -1;
        bool lastReverse, lastOutOfService;

        public StreetTram(MeshLibrary art, Transform parent, DistrictGround ground, bool returnService = false)
            : this(Resources.Load<TextAsset>(returnService ? "Transit/ReturnTrack" : "Transit/Track").text, returnService)
        {
            this.ground = ground;
            head = returnService ? ReturnHead : Head;
            forward = returnService ? ReturnForward : Forward;
            MeshRenderer destination = null, number = null, riders = null;
            root = art.Load("Transit/Tram", parent, (part, renderer) =>
            {
                if (part == "passengers") riders = renderer;
                else if (renderer.gameObject.name == "Destination blinds") destination = renderer;
                else if (renderer.gameObject.name == "Fleet numbers") number = renderer;
            }).transform;
            passengers = new TramPassengers(riders ?? throw new InvalidDataException("Missing tram riders."), returnService);
            Transform Part(string name) => root.Find(name) ?? throw new InvalidDataException("Missing tram part " + name);
            front = Part("front");
            rear = Part("rear");
            collector = Part("collector");
            shadow = Part("shadow");
            contact = shadow.GetComponentInChildren<MeshFilter>().sharedMesh;
            patch = contact.vertices;
            brakes = Part("brakes").GetComponentInChildren<MeshRenderer>();
            lamps = Part("lamps").GetComponentInChildren<MeshRenderer>();
            for (int i = 0; i < leaves.Length; i++) leaves[i] = Part("leaf" + i);
            if (returnService)
            {
                root.name = "Tram to Anděl";
                blind = destination ?? throw new InvalidDataException("Missing tram destination board.");
                fleet = number ?? throw new InvalidDataException("Missing tram fleet number.");
                returnBoard = Resources.Load<Texture2D>("Transit/ReturnBoards");
                emptyBoard = Resources.Load<Texture2D>("Transit/EmptyBoards");
                if (!returnBoard || !emptyBoard) throw new InvalidDataException("Missing return tram sign textures.");
                SetBoard(fleet, returnBoard);
                SetBoard(blind, returnBoard);
            }
            SetLamps(false);
            Place();
        }

        void SetBoard(MeshRenderer sign, Texture2D map)
        {
            tint.Clear();
            tint.SetTexture(BaseMap, map);
            sign.SetPropertyBlock(tint);
        }

        void SetLamps(bool reverse)
        {
            tint.Clear();
            tint.SetVector(ColorKey, reverse ? new Vector4(.85f, .85f, .85f, 1)
                                            : new Vector4(1.95f, 1.84f, 1.76f, 1));
            tint.SetFloat(ReversedEnd, reverse ? 1 : 0);
            lamps.SetPropertyBlock(tint);
        }

        Vector3 Road(float s)
        {
            Rail track = At(s);
            return new Vector3(track.X, ground.Sample(track.X, track.Z).Height + .012f, track.Z);
        }

        void Truck(Transform part, float s)
        {
            Vector3 a = Road(s - .76f), b = Road(s + .76f);
            part.SetPositionAndRotation((a+b)*.5f, Quaternion.LookRotation(b-a));
        }

        // Actor transforms and material overrides are presentation state.
        // Scrubbing them does not change either service's simulated station.
        internal void PlaceReplay(in LookBack.StreetTramPose frame)
        {
            if (!frame.Present)
            {
                SetReplayHidden(true);
                return;
            }
            showingReplay = true;
            replayPassengers = new PassengerMotion.Coach(frame.PassengerClock, frame.PassengerSpeed,
                frame.PassengerForward, frame.PassengerLateral, frame.Doors);
            bool showing = !root.gameObject.activeSelf;
            if (showing) root.gameObject.SetActive(true);
            Place(frame.Station, frame.Doors, (frame.Flags & LookBack.StreetTramFlags.Braking) != 0,
                (frame.Flags & LookBack.StreetTramFlags.Reverse) != 0,
                (frame.Flags & LookBack.StreetTramFlags.OutOfService) != 0, showing, replay: true);
        }

        internal void PlaceLive()
        {
            showingReplay = false;
            bool showing = !root.gameObject.activeSelf;
            if (showing) root.gameObject.SetActive(true);
            Place(Station, Doors, Braking, Repositioning, OutOfService, showing);
        }

        internal void DrawPassengers(Vector3 eye, double liveClock, bool photoFreeze)
        {
            if (!root.gameObject.activeInHierarchy) return;
            var coach = showingReplay ? replayPassengers
                : new PassengerMotion.Coach(liveClock, Speed, PassengerForward, PassengerLateral, Doors);
            passengers.Show(eye, in coach, photoFreeze);
        }

        void Place() => Place(Station, Doors, Braking, Repositioning, OutOfService);

        void Place(float atStation, float doors, bool braking, bool reverse, bool outOfService,
                   bool showing = false, bool replay = false)
        {
            bool changedDirection = lastReverse != reverse;
            if (changedDirection) SetLamps(reverse);
            lastReverse = reverse;
            if (lastOutOfService != outOfService)
            {
                lastOutOfService = outOfService;
                SetBoard(blind, outOfService ? emptyBoard : returnBoard);
            }
            float level = reverse ? 1.65f : braking ? 3.4f : .85f;
            if (level != lastBrake || changedDirection)
            {
                tint.Clear();
                tint.SetVector(ColorKey, new Vector4(level, level, level, 1));
                tint.SetFloat(ReversedEnd, reverse ? -1 : 0);
                brakes.SetPropertyBlock(tint);
                lastBrake = level;
            }
            if (doors != lastDoor)
            {
                float angle = doors * 1.259f;
                for (int i = 0; i < leaves.Length; ++i)
                {
                    float side = i%4 < 2 ? -1 : 1, link = i%2;
                    float z = (i/4 - 1)*5.4f + side*(.707f - (.5f + link)*.352f*Cos(angle));
                    leaves[i].SetLocalPositionAndRotation(new Vector3(1.243f - .178f*Sin(angle), 0, z),
                        Quaternion.Euler(0, side*angle*(1-2*link)*Mathf.Rad2Deg, 0));
                }
                lastDoor = doors;
            }
            if (atStation == lastPosition && !changedDirection)
            {
                if (showing) SetBeam(true, reverse);
                return;
            }
            lastPosition = atStation;
            Vector3 a = Road(atStation - Bogie), b = Road(atStation + Bogie);
            root.SetPositionAndRotation((a+b)*.5f, Quaternion.LookRotation(b-a));
            // The cab lenses follow the shell, including its pitch on grades.
            SetBeam(true, reverse);
            Truck(front, atStation + Bogie);
            Truck(rear, atStation - Bogie);

            // Keep the roof pivot fixed and the contact shoe on the wire.
            collector.localPosition = new Vector3(0, 3.421f, 3);
            float extension = (At(atStation+3).Wire - collector.position.y) / root.up.y;
            collector.localScale = new Vector3(1, extension / (5.693f - 3.421f), 1);

            var at = replay ? AtBogieCenters(atStation) : pose;
            shadow.SetPositionAndRotation(new Vector3(at.X, 0, at.Z), Quaternion.Euler(0, at.Yaw, 0));
            for (int i = 0; i < patch.Length; ++i)
            {
                float x = at.X + patch[i].x*at.C + patch[i].z*at.S;
                float z = at.Z - patch[i].x*at.S + patch[i].z*at.C;
                patch[i].y = ground.Sample(x, z).Height + .021f;
            }
            contact.vertices = patch;
            contact.RecalculateBounds();
        }

        void SetBeam(bool visible, bool reverse)
        {
            Vector3 lamp = reverse ? root.TransformPoint(0, .918f, -6.96f) : root.TransformPoint(0, 1.03f, 7.015f);
            float strength = reverse ? .37f : .65f;
            Shader.SetGlobalVector(head, new Vector4(lamp.x, lamp.y, lamp.z, visible ? strength : 0));
            Shader.SetGlobalVector(forward, reverse ? -root.forward : root.forward);
        }
#endif
    }
}
