using System;
using System.Globalization;
using System.IO;
using static System.MathF;
#if !TRAM_CHECK
using UnityEngine;
#endif

namespace PragueDrive
{
    // A single right-hand service on the mapped rails. Distances are in metres
    // from the southern end. Motion uses simulation time, including door dwell.
    sealed class StreetTram
    {
        const float Bogie = 3.35f, Start = 10, Dwell = 7.8f;
        const int TickRate = 120;
        const float Acceleration = 1.18f, Deceleration = 1.5f;
        readonly Rail[] rail;
        readonly float andel, end;
        float stop, remaining, bellCooldown, retry;
        WalkingObserver foot;
        internal SightLine Occluders { private get; set; }
        double station, steps;
        Pose pose;

        public float X => pose.X;
        public float Z => pose.Z;
        public float Speed { get; private set; }
        public float Bell { get; private set; }
        public float Doors { get; private set; }
        public bool Braking { get; private set; }
        public DriveObstacle[] Boxes { get; } = new DriveObstacle[3];
        internal float Station => (float)station;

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
                float w = 1.27f + margin, l = 7.23f + margin;
                return Abs(dx*C - dz*S) < w + gt.HalfWidth*parallel + gt.HalfLength*across
                    && Abs(dx*S + dz*C) < l + gt.HalfLength*parallel + gt.HalfWidth*across
                    && Abs(dx*gt.C - dz*gt.S) < gt.HalfWidth + w*parallel + l*across
                    && Abs(dx*gt.S + dz*gt.C) < gt.HalfLength + l*parallel + w*across;
            }
        }

        internal StreetTram(string csv)
        {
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
            Depart(andel - 4, 3.4f);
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
            station = s;
            stop = s < andel ? andel : end;
            Speed = speed;
            Braking = s >= andel - 4;
            remaining = Doors = Bell = bellCooldown = retry = 0;
            pose = AtBogieCenters(s);
            Refresh();
        }

        void Refresh()
        {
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
            retry = 0;
            if (!pose.Occupied(Player(car), .15f)) return;
            Depart(Station > end * .5f ? Start : andel - 4, 3.4f);
        }

        public void Step(DriveModel car, float seconds, DriveObstacle walker = default)
        {
            if (!(seconds > 0) || float.IsInfinity(seconds)) return;
            foot.Observe(in walker, seconds);
            var player = Player(car);
            // Match the GT's 250 ms limit and use a fixed clock so station
            // approaches and bell strikes do not vary with the render rate.
            steps += Math.Min(.25, seconds) * TickRate;
            int count = (int)(steps + .00001);
            steps -= count;
            for (int i = 0; i < count; ++i) Tick(in player, 1f / TickRate);
            Refresh();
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

        void Tick(in DriveObstacle gt, float dt)
        {
            Bell = Bell > .0001f ? Bell * Exp(-3.1f * dt) : 0;
            bellCooldown -= dt;
            if (remaining > 0)
            {
                if (remaining > 1.9f && remaining - dt <= 1.9f) Ring();
                remaining = Max(0, remaining - dt);
                Doors = Smooth((Dwell - remaining - .35f) / 1.05f) * Smooth((remaining - .45f) / 1.1f);
                return;
            }
            float dx = gt.X - X, dz = gt.Z - Z;
            if (Station >= end)
            {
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
                Depart(Start, 4);
                return;
            }

            float room = stop - Station;
            float target = Min(At(Station).Limit, Sqrt(2 * Deceleration * room));
            float horizon = Speed*Speed / (2 * Deceleration) + 4;
            bool nearby = dx*dx + dz*dz < (horizon+11)*(horizon+11);
            bool approaching = nearby && dx*pose.S + dz*pose.C > 0;
            bool crossing = foot.Ahead(X, Z, pose.S, pose.C, horizon);
            if (approaching || crossing)
            {
                for (float ahead = 0; ahead <= Min(horizon, room); ++ahead)
                {
                    var probe = AtBogieCenters(Station + ahead);
                    bool blocked = approaching && probe.Occupied(in gt, .16f);
                    if (!blocked && crossing)
                    {
                        blocked = probe.Occupied(in foot.Body, .38f)
                            || (foot.Moving && probe.Occupied(foot.Predict(ahead, Speed), .32f));
                    }
                    if (!blocked) continue;
                    target = Min(target, Sqrt(2 * Deceleration * Max(0, ahead - 2)));
                    if (bellCooldown <= 0 && ahead < 8) Ring();
                    break;
                }
            }
            Braking = target < Speed || target == 0;
            float v = Min(Speed + Acceleration*dt, Max(target, Speed - Deceleration*dt));
            double next = Math.Min(stop, station + .5 * (Speed + v) * dt);
            if (stop - next < .006) next = stop;
            var candidate = AtBogieCenters((float)next);
            // Catch a last-instant cut-in, including the swing of the rear.
            if ((nearby && candidate.Occupied(in gt, 0))
                || (foot.Active && candidate.Occupied(in foot.Body, 0)))
            {
                Braking = true;
                Speed = 0;
                return;
            }
            station = next;
            pose = candidate;
            Speed = v;
            if (station < stop) return;
            Speed = 0;
            Braking = true;
            stop = end;
            remaining = Dwell;
        }

#if !TRAM_CHECK
        readonly DistrictGround ground;
        readonly Transform root, front, rear, collector, shadow;
        readonly Transform[] leaves = new Transform[12];
        readonly Mesh contact;
        readonly Vector3[] patch;
        readonly MeshRenderer brakes;
        readonly MaterialPropertyBlock tint = new MaterialPropertyBlock();
        static readonly int Head = Shader.PropertyToID("_PragueTramHead");
        static readonly int Forward = Shader.PropertyToID("_PragueTramForward");
        static readonly int ColorKey = Shader.PropertyToID("_BaseColor");
        float lastDoor = -1, lastPosition = -1, lastBrake = -1;

        public StreetTram(MeshLibrary art, Transform parent, DistrictGround ground)
            : this(Resources.Load<TextAsset>("Transit/Track").text)
        {
            this.ground = ground;
            root = art.Load("Transit/Tram", parent).transform;
            Transform Part(string name) => root.Find(name) ?? throw new InvalidDataException("Missing tram part " + name);
            front = Part("front");
            rear = Part("rear");
            collector = Part("collector");
            shadow = Part("shadow");
            contact = shadow.GetComponentInChildren<MeshFilter>().sharedMesh;
            patch = contact.vertices;
            brakes = Part("brakes").GetComponentInChildren<MeshRenderer>();
            for (int i = 0; i < leaves.Length; i++) leaves[i] = Part("leaf" + i);
            tint.SetVector(ColorKey, new Vector4(1.95f, 1.84f, 1.76f, 1));
            Part("lamps").GetComponentInChildren<MeshRenderer>().SetPropertyBlock(tint);
            Place();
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

        void Place()
        {
            float level = Braking ? 3.4f : .85f;
            if (level != lastBrake)
            {
                tint.SetVector(ColorKey, new Vector4(level, level, level, 1));
                brakes.SetPropertyBlock(tint);
                lastBrake = level;
            }
            if (Doors != lastDoor)
            {
                float angle = Doors * 1.259f;
                for (int i = 0; i < leaves.Length; ++i)
                {
                    float side = i%4 < 2 ? -1 : 1, link = i%2;
                    float z = (i/4 - 1)*5.4f + side*(.707f - (.5f + link)*.352f*Cos(angle));
                    leaves[i].SetLocalPositionAndRotation(new Vector3(1.243f - .178f*Sin(angle), 0, z),
                        Quaternion.Euler(0, side*angle*(1-2*link)*Mathf.Rad2Deg, 0));
                }
                lastDoor = Doors;
            }
            if (Station == lastPosition) return;
            lastPosition = Station;
            Vector3 a = Road(Station - Bogie), b = Road(Station + Bogie);
            root.SetPositionAndRotation((a+b)*.5f, Quaternion.LookRotation(b-a));
            // The cab lenses follow the shell, including its pitch on grades.
            Vector3 head = root.TransformPoint(0, 1.03f, 7.015f);
            Shader.SetGlobalVector(Head, new Vector4(head.x, head.y, head.z, .65f));
            Shader.SetGlobalVector(Forward, root.forward);
            Truck(front, Station + Bogie);
            Truck(rear, Station - Bogie);

            // Keep the roof pivot fixed and the contact shoe on the wire.
            collector.localPosition = new Vector3(0, 3.421f, 3);
            float extension = (At(Station+3).Wire - collector.position.y) / root.up.y;
            collector.localScale = new Vector3(1, extension / (5.693f - 3.421f), 1);

            shadow.SetPositionAndRotation(new Vector3(X, 0, Z), Quaternion.Euler(0, pose.Yaw, 0));
            for (int i = 0; i < patch.Length; ++i)
            {
                float x = X + patch[i].x*pose.C + patch[i].z*pose.S;
                float z = Z - patch[i].x*pose.S + patch[i].z*pose.C;
                patch[i].y = ground.Sample(x, z).Height + .021f;
            }
            contact.vertices = patch;
            contact.RecalculateBounds();
        }
#endif
    }
}
