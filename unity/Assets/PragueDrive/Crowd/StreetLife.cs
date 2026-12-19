using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>What happens to a resident after the player's car hits them.</summary>
    internal enum KnockState { None, Thrown, Down, Rising }

    // XZ only. Resident boxes are used for walking contacts. The GT can still
    // mount a kerb anywhere.
    internal sealed class StreetLife
    {
        const float BodyHalfSize = .23f, RefugeCellSize = 32f, RefugeReachPadding = 5f;
        readonly Dictionary<(int, int), List<int>> refugeObstacles = new Dictionary<(int, int), List<int>>();
        internal readonly Resident[] Residents;
        internal readonly DriveObstacle[] Boxes;
        internal readonly int RouteCount;
        internal readonly DistrictGround Ground;
        internal readonly Vector2[] Track;
        internal float Clock { get; private set; }
        bool anyYielding;
        internal bool WaitingYielding { private get; set; }
        // Off by default so offline tools and the yielding checks keep the
        // original behaviour: a resident under the car is hidden, never hit.
        internal bool Knockdowns { get; set; }
        float strike;

        /// <summary>Fastest hit since the last call, in m/s, or zero.</summary>
        internal float TakeStrike()
        {
            float hit = strike;
            strike = 0;
            return hit;
        }

        // Anyone close enough to see a knockdown runs from it for a few seconds.
        // Seated and bus-stop residents keep their places.
        void Witness(Resident victim)
        {
            foreach (var other in Residents)
                if (other != victim && !other.Dormant && !other.Knocked && !other.Anchored && !other.UsesWaitingRoute &&
                    Vector2.DistanceSquared(other.Position, victim.Position) < 16*16)
                    other.Flee(this, victim.Position);
        }

        // Extra walkers for a busier street. Each tier adds at most one
        // companion per pavement walker, on a parallel line that passes the
        // same pavement, tram and obstacle tests. Density picks how many
        // tiers are awake; the rest are skipped and never drawn.
        internal int CompanionTiers { get; }
        int density;
        internal int Density
        {
            get => density;
            set => density = Math.Clamp(value, 0, CompanionTiers);
        }
        internal int AwakeCount { get; private set; }
        static readonly float[] CompanionOffsets = { .8f, -.8f, 1.2f, -1.2f, .6f, -.6f };

        // People sleeping rough, begging and drifting around Anděl. They are
        // appended after every surveyed, companion and waiting row, so all
        // earlier indices stay the same, and stay dormant until switched on.
        internal int StreetPeopleStart { get; }
        internal int StreetPeopleCount => Residents.Length - StreetPeopleStart;
        internal int StreetPeopleAwake { get; private set; }
        bool streetPeople;
        internal bool StreetPeople
        {
            get => streetPeople;
            set => streetPeople = value && StreetPeopleCount > 0;
        }

        internal StreetLife(string csv, DistrictGround ground, string tram, string returnTram = null,
                            Resident[] waiting = null, int companionTiers = 0, bool streetPeople = false)
        {
            Ground = ground;
            Track = ReadTracks(tram, returnTram);
            IndexRefugeObstacles();
            CompanionTiers = Math.Clamp(companionTiers, 0, 3);
            var rows = new List<Resident>();
            using var input = new StringReader(csv);
            if (input.ReadLine()?.TrimStart('\ufeff') != "style,role,height,build,speed,start,x0,z0,x1,z1,heading,phase")
                throw new InvalidDataException("Unexpected promenade header.");
            string line;
            while ((line = input.ReadLine()) != null)
            {
                if (string.IsNullOrWhiteSpace(line)) continue;
                string[] fields = line.Split(',');
                if (fields.Length != 12) throw new InvalidDataException("Invalid pavement route.");
                float F(int i)
                {
                    float value = float.Parse(fields[i], CultureInfo.InvariantCulture);
                    if (!(Abs(value) < 10000)) throw new InvalidDataException("Invalid route value.");
                    return value;
                }
                rows.Add(new Resident(int.Parse(fields[0], CultureInfo.InvariantCulture),
                    int.Parse(fields[1], CultureInfo.InvariantCulture), F(2), F(3), F(4), F(5),
                    new Vector2(F(6), F(7)), new Vector2(F(8), F(9)), F(10), F(11)));
            }
            AddCompanions(rows);
            RouteCount = rows.Count;
            if (waiting != null) rows.AddRange(waiting);
            StreetPeopleStart = rows.Count;
            if (streetPeople) AddStreetPeople(rows);
            Residents = rows.ToArray();
            for (int i = StreetPeopleStart; i < Residents.Length; i++) Residents[i].Wake(false);
            Boxes = new DriveObstacle[Residents.Length];
            for (int i=0; i<RouteCount; i++)
            {
                Resident person = Residents[i];
                if (person.Conversation == 0) continue;
                int partner = i-person.Conversation;
                if ((uint)partner >= RouteCount || Residents[partner].Conversation != -person.Conversation)
                    throw new InvalidDataException("A conversation needs two residents.");
                person.Partner = Residents[partner];
            }
        }

        void AddCompanions(List<Resident> rows)
        {
            int count = rows.Count;
            for (int tier = 1; tier <= CompanionTiers; tier++)
            for (int i = 0; i < count; i++)
            {
                var r = rows[i];
                if (r.Role != 0) continue;
                Vector2 along = Vector2.Normalize(r.End - r.Start);
                Vector2 right = new Vector2(along.Y, -along.X);
                foreach (float offset in CompanionOffsets)
                {
                    Vector2 shift = right * (tier % 2 == 1 ? offset : -offset);
                    Vector2 a = r.Start + shift, b = r.End + shift;
                    if (!CompanionPath(a, b)) continue;
                    float start = (r.StartFraction + tier/(CompanionTiers+1f)) % 1;
                    rows.Add(new Resident((r.Style + 4*tier + 1) % 12, 0, r.Size, r.Build,
                        Math.Min(2, r.Pace * (.88f + .09f*tier)), start, a, b, 0, (r.Phase + .37f*tier) % 1) { Tier = tier });
                    break;
                }
            }
        }

        // A companion line must stay on the pavement with the same margins as a
        // retreat, keep 2.6 m from the tram and clear every district box.
        bool CompanionPath(Vector2 a, Vector2 b)
        {
            Vector2 leg = b - a;
            int n = Math.Max(1, (int)Ceiling(leg.Length()/.4f));
            const float margin = .38f;
            for (int i = 0; i <= n; i++)
            {
                Vector2 p = a + leg*(i/(float)n);
                if (Ground.Sample(p.X, p.Y).Kind != DriveSurfaceKind.Sidewalk ||
                    Ground.Sample(p.X-margin, p.Y).Kind != DriveSurfaceKind.Sidewalk ||
                    Ground.Sample(p.X+margin, p.Y).Kind != DriveSurfaceKind.Sidewalk ||
                    Ground.Sample(p.X, p.Y-margin).Kind != DriveSurfaceKind.Sidewalk ||
                    Ground.Sample(p.X, p.Y+margin).Kind != DriveSurfaceKind.Sidewalk) return false;
                foreach (var rail in Track)
                    if (Vector2.DistanceSquared(rail, p) < 2.6f*2.6f) return false;
                if (!refugeObstacles.TryGetValue((RefugeCell(p.X), RefugeCell(p.Y)), out var entries)) continue;
                foreach (int index in entries)
                {
                    var box = Ground.Obstacles[index];
                    Vector2 d = p - new Vector2(box.X, box.Z);
                    if (Abs(d.X*box.C-d.Y*box.S) < box.HalfWidth+.55f &&
                        Abs(d.X*box.S+d.Y*box.C) < box.HalfLength+.55f) return false;
                }
            }
            return true;
        }

        static int RefugeCell(float coordinate) => (int)Floor(coordinate / RefugeCellSize);

        // Street people stay within this radius of the Anděl junction. The
        // places are an artistic choice made from the district geometry:
        // a wall on a public pavement, a walking route within sight, no
        // tram, no district box and no surveyed walking line close by.
        internal static readonly Vector2 AndelCentre = new Vector2(-30, -8);
        internal static readonly Vector2[] Gatherings = { new Vector2(-74.02f, -5.90f), new Vector2(-30, -8) };
        internal const float StreetPeopleRadius = 160;
        const int MaxSitters = 7, MaxSleepers = 4, MaxDrifters = 4, MaxLoiterers = 3;
        // Styles without a tote or the tailored jacket for people sitting and lying.
        static readonly int[] RoughStyles = { 0, 3, 4, 6, 7, 8, 11, 10 };

        static uint Mix(uint x)
        {
            x ^= x >> 16; x *= 0x7FEB352Du; x ^= x >> 15; x *= 0x846CA68Bu; x ^= x >> 16;
            return x;
        }

        static float Unit(uint a, uint b) => (Mix(a*0x9E3779B1u ^ Mix(b + 0x632BE5ABu)) >> 8) * (1f/16777216f);

        readonly struct Wall
        {
            internal readonly Vector2 Face, Out, Along;
            internal readonly int Box;
            internal readonly float Key;
            internal Wall(Vector2 face, Vector2 outward, Vector2 along, int box, float key)
            {
                Face = face; Out = outward; Along = along; Box = box; Key = key;
            }
        }

        static float SegmentDistance(Vector2 p, Vector2 a, Vector2 b)
        {
            Vector2 ab = b - a;
            float t = ab.LengthSquared() > 0 ? Math.Clamp(Vector2.Dot(p-a, ab)/ab.LengthSquared(), 0, 1) : 0;
            return Vector2.Distance(p, a + t*ab);
        }

        // Distance from any surveyed or companion walking line, or from any
        // resident who stands, sits or waits, to a point.
        static float RouteGap(List<Resident> rows, int count, Vector2 p)
        {
            float best = float.MaxValue;
            for (int i = 0; i < count; i++)
            {
                var r = rows[i];
                best = Min(best, r.Walker ? SegmentDistance(p, r.Start, r.End) : Vector2.Distance(p, r.Start));
            }
            return best;
        }

        bool Paved(Vector2 p, float margin) =>
            Ground.Sample(p.X, p.Y).Kind == DriveSurfaceKind.Sidewalk &&
            Ground.Sample(p.X-margin, p.Y).Kind == DriveSurfaceKind.Sidewalk &&
            Ground.Sample(p.X+margin, p.Y).Kind == DriveSurfaceKind.Sidewalk &&
            Ground.Sample(p.X, p.Y-margin).Kind == DriveSurfaceKind.Sidewalk &&
            Ground.Sample(p.X, p.Y+margin).Kind == DriveSurfaceKind.Sidewalk;

        bool NearTrack(Vector2 p, float gap)
        {
            foreach (var rail in Track)
                if (Vector2.DistanceSquared(rail, p) < gap*gap) return true;
            return false;
        }

        // Every sample of a footprint must be paved, off the tram and clear
        // of district boxes other than the wall it leans on.
        internal bool FootprintClear(in DriveObstacle box, float pad, int ownWall = -1)
        {
            Vector2 c = new Vector2(box.X, box.Z), w = new Vector2(box.C, -box.S), l = new Vector2(box.S, box.C);
            for (float u = -1; u <= 1.001f; u += .25f)
            for (float v = -1; v <= 1.001f; v += .25f)
            {
                Vector2 p = c + w*(u*(box.HalfWidth+pad)) + l*(v*(box.HalfLength+pad));
                if (!Paved(p, .2f) || NearTrack(p, 2.6f)) return false;
                if (!refugeObstacles.TryGetValue((RefugeCell(p.X), RefugeCell(p.Y)), out var entries)) continue;
                foreach (int index in entries)
                {
                    if (index == ownWall) continue;
                    var o = Ground.Obstacles[index];
                    Vector2 d = p - new Vector2(o.X, o.Z);
                    if (Abs(d.X*o.C-d.Y*o.S) < o.HalfWidth+.05f && Abs(d.X*o.S+d.Y*o.C) < o.HalfLength+.05f) return false;
                }
            }
            return true;
        }

        // A face is public when open pavement runs out to a street within
        // 9 m and someone already walks within 14 m of it.
        bool PublicFace(Vector2 face, Vector2 outward, List<Resident> rows, int count)
        {
            bool street = false;
            for (float d = .6f; d <= 9; d += .6f)
            {
                Vector2 p = face + outward*d;
                var kind = Ground.Sample(p.X, p.Y).Kind;
                if (kind == DriveSurfaceKind.Asphalt || kind == DriveSurfaceKind.Cobble) { street = true; break; }
                if (kind != DriveSurfaceKind.Sidewalk) return false;
                if (refugeObstacles.TryGetValue((RefugeCell(p.X), RefugeCell(p.Y)), out var entries))
                    foreach (int index in entries)
                    {
                        var o = Ground.Obstacles[index];
                        Vector2 q = p - new Vector2(o.X, o.Z);
                        if (Abs(q.X*o.C-q.Y*o.S) < o.HalfWidth && Abs(q.X*o.S+q.Y*o.C) < o.HalfLength) return false;
                    }
            }
            return street && RouteGap(rows, count, face) < 14;
        }

        List<Wall> Walls(List<Resident> rows, int count)
        {
            var walls = new List<Wall>();
            for (int i = 0; i < Ground.Obstacles.Length; i++)
            {
                var o = Ground.Obstacles[i];
                if (o.HalfWidth > .3f || o.HalfLength < 1.6f) continue;
                Vector2 centre = new Vector2(o.X, o.Z);
                if (Vector2.Distance(centre, AndelCentre) > StreetPeopleRadius) continue;
                Vector2 along = new Vector2(o.S, o.C), across = new Vector2(o.C, -o.S);
                for (int side = -1; side <= 1; side += 2)
                for (float t = -o.HalfLength+1.3f; t <= o.HalfLength-1.3f; t += 2.4f)
                {
                    Vector2 outward = across*side, face = centre + along*t + outward*o.HalfWidth;
                    if (!PublicFace(face, outward, rows, count)) continue;
                    float near = 1 - Vector2.Distance(face, AndelCentre)/StreetPeopleRadius;
                    walls.Add(new Wall(face, outward, along*side, i, Unit((uint)i, (uint)(t*8+64)+(uint)(side+1)*977u) * (.4f + .6f*near)));
                }
            }
            walls.Sort((a, b) => b.Key.CompareTo(a.Key));
            return walls;
        }

        bool Spaced(List<Vector2> taken, Vector2 p, float gap)
        {
            foreach (var q in taken)
                if (Vector2.DistanceSquared(p, q) < gap*gap) return false;
            return true;
        }

        void AddStreetPeople(List<Resident> rows)
        {
            int count = rows.Count;
            var walls = Walls(rows, count);
            var taken = new List<Vector2>();
            int sitters = 0, sleepers = 0, loiterers = 0, n = 0;
            int Style(int k) => RoughStyles[(int)(Unit((uint)k, 71u)*RoughStyles.Length) % RoughStyles.Length];
            float Size(int k) => .9f + .16f*Unit((uint)k, 5u);
            float Build(int k) => .9f + .22f*Unit((uint)k, 6u);
            float Phase(int k) => Unit((uint)k, 9u);

            foreach (var wall in walls)
            {
                if (sitters >= MaxSitters && sleepers >= MaxSleepers) break;
                bool sleep = sleepers < MaxSleepers && (sitters >= MaxSitters || Unit((uint)wall.Box, 41u) < .5f);
                float degrees = Atan2(wall.Out.X, wall.Out.Y) * 180/PI;
                Vector2 at = wall.Face + wall.Out*(sleep ? .30f : .32f);
                // A sleeper lies along the wall with the body centred on the face sample.
                if (sleep) at -= new Vector2(wall.Out.Y, -wall.Out.X)*(.45f*Size(n));
                var probe = new Resident(Style(n), sleep ? 7 : 6, Size(n), Build(n), 0, sleep ? .07f : .015f,
                    at, at, degrees, Phase(n));
                var box = probe.Contact;
                if (!Spaced(taken, at, 10)) continue;
                if (!FootprintClear(box, .25f, wall.Box)) continue;
                // Leave the footprint and a passing lane clear of every walking line.
                Vector2 c = new Vector2(box.X, box.Z);
                if (RouteGap(rows, count, c) < Max(box.HalfWidth, box.HalfLength) + 1.1f) continue;
                Vector2 front = c + wall.Out*(box.HalfWidth + (sleep ? .1f : box.HalfLength) + 1.2f);
                if (!Paved(front, .3f)) continue;
                rows.Add(probe);
                taken.Add(at);
                n++;
                if (sleep) sleepers++; else sitters++;
            }

            // Loiterers pace a couple of metres along a wall near the tram stop
            // or the junction, a step out from the face.
            foreach (var wall in walls)
            {
                if (loiterers >= MaxLoiterers) break;
                Vector2 middle = wall.Face + wall.Out*.8f;
                bool near = false;
                foreach (var g in Gatherings) near |= Vector2.Distance(middle, g) < 90;
                if (!near || !Spaced(taken, middle, 9)) continue;
                Vector2 a = middle - wall.Along*1.1f, b = middle + wall.Along*1.1f;
                if (!CompanionPath(a, b)) continue;
                if (RouteGap(rows, count, a) < .8f || RouteGap(rows, count, b) < .8f ||
                    RouteGap(rows, count, middle) < .8f) continue;
                rows.Add(new Resident(Unit((uint)wall.Box, 13u) < .5f ? 9 : 5, 9, Size(n), Build(n), .45f, Unit((uint)n, 3u),
                    a, b, 0, Phase(n)));
                taken.Add(middle);
                n++;
                loiterers++;
            }

            // Drifters take a short stretch of a surveyed route on a line of
            // their own, like a companion, and stop along it.
            var drifts = new List<Vector2>();
            for (int i = 0, drifters = 0; i < RouteCount && drifters < MaxDrifters; i++)
            {
                var r = rows[i];
                if (r.Role != 0 || r.Tier != 0) continue;
                Vector2 mid = (r.Start + r.End)/2;
                if (Vector2.Distance(mid, AndelCentre) > StreetPeopleRadius - 20 || Unit((uint)i, 17u) > .45f) continue;
                float span = Vector2.Distance(r.Start, r.End);
                if (span < 10 || !Spaced(drifts, mid, 30) || !Spaced(taken, mid, 6)) continue;
                Vector2 along = (r.End - r.Start)/span, right = new Vector2(along.Y, -along.X);
                float reach = Min(12, span*.8f), from = Unit((uint)i, 19u)*(span-reach);
                foreach (float offset in new[] { 1.4f, -1.4f, 1.0f, -1.0f })
                {
                    Vector2 a = r.Start + along*from + right*offset, b = a + along*reach;
                    if (!CompanionPath(a, b) || !Spaced(taken, a, 3) || !Spaced(taken, b, 3)) continue;
                    rows.Add(new Resident(Unit((uint)i, 23u) < .5f ? 1 + 4*(i % 3) : Style(n), 8, Size(n), Build(n),
                        .55f + .2f*Unit((uint)i, 29u), Unit((uint)i, 31u), a, b, 0, Phase(n)));
                    drifts.Add(mid);
                    n++;
                    drifters++;
                    break;
                }
            }
        }

        void IndexRefugeObstacles()
        {
            for (int i = 0; i < Ground.Obstacles.Length; i++)
            {
                var box = Ground.Obstacles[i];
                // The farther the start of a retreat can be from this obstacle,
                // the more cells must look it up. Allow for float rounding at
                // cell edges before the clearance check applies the exact limit.
                float reach = box.HalfWidth + box.HalfLength + RefugeReachPadding + .01f;
                int xMax = RefugeCell(box.X + reach), zMax = RefugeCell(box.Z + reach);
                for (int x = RefugeCell(box.X - reach); x <= xMax; x++)
                for (int z = RefugeCell(box.Z - reach); z <= zMax; z++)
                {
                    if (!refugeObstacles.TryGetValue((x, z), out var entries))
                        refugeObstacles.Add((x, z), entries = new List<int>());
                    entries.Add(i);
                }
            }
        }

        // The mapped track curves away from the asphalt edge at switches.
        // Keep a wider margin there than a regular pavement test provides.
        static Vector2[] ReadTracks(string outbound, string inbound)
        {
            var rails = new List<Vector2>();
            Add(outbound);
            if (inbound != null) Add(inbound);
            return rails.ToArray();

            void Add(string csv)
            {
                int start = rails.Count;
                using var input = new StringReader(csv);
                input.ReadLine();
                string line;
                while ((line = input.ReadLine()) != null)
                {
                    if (string.IsNullOrWhiteSpace(line)) continue;
                    string[] row = line.Split(',');
                    rails.Add(new Vector2(float.Parse(row[0], CultureInfo.InvariantCulture),
                        float.Parse(row[1], CultureInfo.InvariantCulture)));
                }
                if (rails.Count - start < 2) throw new InvalidDataException("Missing tram alignment.");
            }
        }

        internal void Reset(DriveModel car)
        {
            Clock = 0;
            strike = 0;
            WaitingYielding = false;
            foreach (var resident in Residents) resident.Reset();
            Step(car, 0);
        }

        internal void Step(DriveModel car, float dt, DriveObstacle walker = default, Vector2? passenger = null)
            => Step(new Vehicle(car), dt, walker, passenger);

        internal void Step(Vehicle car, float dt, DriveObstacle walker = default, Vector2? passenger = null)
        {
            dt = Math.Clamp(dt, 0, .25f);
            Clock += dt;
            bool onFoot = walker.HalfWidth > 0 && walker.HalfLength > 0;
            // Draw and update the crowd around the passenger, while the car
            // remains a parked obstacle and no invisible walker occupies the stop.
            Vector2 observer = passenger ?? (onFoot ? new Vector2(walker.X, walker.Z) : car.Position);
            bool active = false;
            int awake = 0, people = 0;
            // Settle the switch first, so a dormant person never takes part
            // in another resident's clearance test this frame.
            for (int i = StreetPeopleStart; i < Residents.Length; i++)
                if (!Residents[i].Wake(streetPeople)) Boxes[i] = default;
            for (int i = 0; i < RouteCount; i++)
            {
                Resident resident = Residents[i];
                if (!resident.Wake(resident.Tier <= density))
                {
                    Boxes[i] = default;
                    continue;
                }
                awake++;
                resident.Step(this, car, walker, onFoot, observer, dt);
                Boxes[i] = resident.Visible ? resident.Contact : default;
                active |= resident.Yielding;
                anyYielding |= active;
            }
            if (streetPeople)
                for (int i = StreetPeopleStart; i < Residents.Length; i++)
                {
                    Resident person = Residents[i];
                    people++;
                    person.Step(this, car, walker, onFoot, observer, dt);
                    Boxes[i] = person.Visible ? person.Contact : default;
                    active |= person.Yielding;
                }
            AwakeCount = awake;
            StreetPeopleAwake = people;
            anyYielding = active;
        }

        // Combine only active conversation partners, using the same turn
        // as the gesture animation. No residents cross the audio mailbox.
        internal (float Level, float Pan, float Colour) Conversations(float x, float z, float rightX, float rightZ)
        {
            float sum = 0, pan = 0, colour = 0;
            foreach (var p in Residents)
            {
                if (p.Conversation == 0 || !p.Visible || !p.Partner.Visible) continue;
                float dx = p.Position.X-x, dz = p.Position.Y-z, d2 = dx*dx + dz*dz;
                if (d2 >= 14*14) continue;
                float fade = 1 - d2/(14*14);
                float turn = Math.Clamp((p.SpeakingTurn(Clock)+.25f)/1.03f, 0, 1);
                float weight = turn*turn*(3-2*turn) * fade*fade / Sqrt(1 + d2/9);
                sum += weight;
                pan += weight * .78f * (dx*rightX + dz*rightZ) / Sqrt(1 + d2);
                colour += weight * (.5f + .29f*p.Conversation + .2f*(p.Phase-.5f));
            }
            return sum > .0001f ? (Min(1, sum), pan/sum, colour/sum) : default;
        }

        internal readonly struct Vehicle
        {
            internal readonly Vector2 Position, Forward, Right;
            internal readonly float Speed;
            readonly float halfLength;

            internal Vehicle(DriveModel car) : this(car.ContactBox, car.Speed) { }

            internal Vehicle(float x, float z, float degrees, float speed)
                : this(new DriveObstacle(x, z, DriveModel.HalfWidth, DriveModel.HalfLength, degrees), speed) { }

            Vehicle(DriveObstacle box, float speed)
            {
                halfLength = box.HalfLength;
                Position = new Vector2(box.X, box.Z);
                Forward = new Vector2(box.S, box.C);
                Right = new Vector2(Forward.Y, -Forward.X);
                Speed = speed;
            }

            internal bool Approaching(Vector2 at, float seconds = 1.48f)
            {
                Vector2 delta = at - Position;
                float along = Vector2.Dot(Forward, delta);
                return Abs(Vector2.Dot(Right, delta)) < DriveModel.HalfWidth + .94f &&
                    along > -halfLength - 1.4f + Min(0, Speed * seconds) &&
                    along < halfLength + 1.4f + Max(0, Speed * seconds);
            }

            internal bool Overlap(Vector2 at, float margin)
            {
                Vector2 delta = at - Position;
                return Abs(Vector2.Dot(Right, delta)) < DriveModel.HalfWidth + margin &&
                    Abs(Vector2.Dot(Forward, delta)) < halfLength + margin;
            }

            internal float Clearance(Vector2 at)
            {
                Vector2 delta = at - Position;
                return Max(Abs(Vector2.Dot(Right, delta)) - DriveModel.HalfWidth,
                    Abs(Vector2.Dot(Forward, delta)) - halfLength);
            }
        }

        internal readonly struct WaitingPose
        {
            internal readonly Vector2 Position;
            internal readonly float Facing, Weight, Look;
            internal readonly bool Visible;

            internal WaitingPose(Vector2 position, float heading, float weight, float look, bool visible)
            {
                Position = position;
                Facing = heading * (PI/180);
                Weight = weight;
                Look = look;
                Visible = visible;
            }
        }

        internal sealed class Resident
        {
            static readonly int[] RefugeTurns = { 2, -2, 1, -1, 0, 3, -3, 4 };
            internal readonly int Style, Role;
            internal readonly float Size, Build, Pace, Phase;
            internal readonly Vector2 Start, End;
            internal readonly float SeatHeight;
            internal readonly bool UsesWaitingRoute;
            internal int Tier { get; set; }
            internal bool Dormant { get; private set; }
            internal float StartFraction => length > 0 ? initial/length : 0;
            // The flattened cardboard under someone sitting or sleeping rough:
            // centre right and ahead of the start, and half sizes, in metres.
            internal (float Right, float Ahead, float HalfRight, float HalfAhead) Board =>
                Role == 6 ? (0, .30f, .42f, .48f) : (.45f, .18f, .88f, .43f);
            internal const float BoardThickness = .012f;

            /// <summary>Top of the cardboard, resting on the highest pavement under it.</summary>
            internal float BoardTop(DistrictGround ground)
            {
                var b = Board;
                Vector2 forward = new Vector2(Sin(heading), Cos(heading)), right = new Vector2(forward.Y, -forward.X);
                float top = float.MinValue;
                for (int i = -1; i <= 1; i++)
                for (int j = -1; j <= 1; j++)
                {
                    Vector2 q = Start + right*(b.Right + i*b.HalfRight) + forward*(b.Ahead + j*b.HalfAhead);
                    top = Max(top, ground.Sample(q.X, q.Y).Height);
                }
                return top + BoardThickness;
            }

            /// <summary>Route or seat heading in radians, clockwise from +Z.</summary>
            internal float Heading => heading;

            // Returns whether the resident takes part this frame. A companion
            // woken by a density change starts fresh from its route.
            internal bool Wake(bool awake)
            {
                if (awake == !Dormant) return awake;
                Dormant = !awake;
                if (awake) Reset();
                return awake;
            }
            readonly DriveObstacle legs;
            internal bool Seated => Role == 4 || Role == 6;
            // Role 6 sits on cardboard against a wall, 7 sleeps on its side,
            // 8 drifts slowly with long stops and 9 hangs about a short beat.
            internal bool Sleeping => Role == 7;
            internal bool Anchored => Seated || Sleeping;
            internal bool Walker => Role == 0 || Role == 8 || Role == 9;
            internal bool Rough => Role >= 6;
            internal bool AtLocker => Role == 5 && !Yielding;
            internal float LockerTime { get; private set; }
            internal DriveObstacle Contact => Anchored ? legs : Knocked
                ? new DriveObstacle(Position.X + Sin(FallHeading)*.8f*Size*Fall, Position.Y + Cos(FallHeading)*.8f*Size*Fall,
                                    .25f, .25f + .6f*Size*Fall, FallHeading*180/PI)
                : new DriveObstacle(Position.X, Position.Y, BodyHalfSize, BodyHalfSize, 0);

            // A hit from the player's car above walking pace throws the resident.
            // Below FatalSpeed they get up after a few seconds and walk back to
            // their route. Above it they stay down until the player is out of
            // sight range, then the route resets.
            internal const float KnockSpeed = 2.2f, FatalSpeed = 8.4f, RespawnRange = 125f;
            const float Gravity = 9.81f, SlideFriction = 6.5f, RiseTime = 1.4f;
            static readonly float[] FleeReach = { 5f, 3.2f };
            static readonly float[] FleeTurns = { 0, .6f, -.6f, 1.2f, -1.2f };
            internal KnockState Knock { get; private set; }
            internal bool Knocked => Knock != KnockState.None;
            internal bool Fatal { get; private set; }
            internal float Fall { get; private set; }         // 0 standing, 1 lying
            internal float FallHeading { get; private set; }  // radians clockwise from +Z, feet to head
            internal float Lift { get; private set; }         // metres above the ground while thrown
            Vector2 flight;
            float climb, spin, down;
            readonly Vector2 direction;
            readonly float length, initial, heading;
            float distance, sign, pause, caution, reconsider, acceleration;
            // Street walkers stop now and then; a long stop may become a nod.
            float untilStop, nap;
            uint dice;
            /// <summary>0 awake, 1 head fully dropped while standing still.</summary>
            internal float Nod => nap > 0 ? Smooth01((nap-pause)/3.2f)*Smooth01(pause/.7f) : 0;
            static float Smooth01(float t)
            {
                t = Math.Clamp(t, 0, 1);
                return t*t*(3-2*t);
            }
            float Dice()
            {
                dice ^= dice << 13; dice ^= dice >> 17; dice ^= dice << 5;
                return (dice >> 8) * (1f/16777216f);
            }
            Vector2 home, refuge;
            bool obscured, obscuredByWalker, waitingBelow;

            internal Vector2 Position { get; private set; }
            internal float Facing { get; private set; }
            internal float Walk { get; private set; }
            internal float Beat { get; private set; }
            internal float Pivot { get; private set; }
            internal float DistanceSquared { get; private set; }
            internal bool Yielding { get; private set; }
            internal float WaitingWeight { get; private set; }
            internal float WaitingLook { get; private set; }
            internal int Batch => 2*Style + (DistanceSquared <= 20*20 ? 0 : 1);
            internal bool Visible => !Dormant && !waitingBelow && !obscured && !obscuredByWalker && DistanceSquared <= 120*120;
            internal Resident Partner { get; set; }
            internal int Conversation => Yielding || (Partner?.Yielding ?? false) ? 0 :
                Role == 2 ? -1 : Role == 3 ? 1 : 0;
            internal float SpeakingTurn(float time) => Conversation == 0 ? 0 :
                Conversation * Sin(1.41f*time + .19f*Position.X + .16f*Position.Y);
            internal bool Tote => Style == 1 || Style == 5 || Style == 9;

            internal Resident(int style, int role, float size, float build, float speed, float start,
                Vector2 a, Vector2 b, float degrees, float phase, bool waitingRoute = false)
            {
                Style = style;
                Role = role;
                Size = size;
                Build = build;
                Pace = speed;
                Phase = phase;
                UsesWaitingRoute = waitingRoute;
                Start = a;
                End = b;
                length = Vector2.Distance(a, b);
                direction = length > 0 ? (b-a) / length : Vector2.Zero;
                bool walker = role == 0 || role == 8 || role == 9;
                heading = walker ? Atan2(direction.X, direction.Y) : degrees * PI / 180;
                initial = length * start;
                if (style < 0 || style >= 12 || role < 0 || role > 9 ||
                    !(size > .8f && size < 1.2f && build > .75f && build < 1.25f) ||
                    !(start >= 0 && start <= 1 && phase >= 0 && phase <= 1) ||
                    (walker ? !(length > 1 && speed > 0 && speed <= 2) : length != 0 || speed != 0))
                    throw new InvalidDataException("Invalid resident.");
                if (role >= 6 && Tote && role <= 7)
                    throw new InvalidDataException("Invalid street pose.");
                if (role == 5 && (size != 1 || build != 1 || Tote))
                    throw new InvalidDataException("Invalid locker pose.");
                if (role == 6)
                {
                    // On flattened cardboard against a wall: start records the
                    // board's thickness. Knees up, shoes about 43 cm ahead; the
                    // box also covers the bags beside them and the cup in front.
                    if (start > .06f) throw new InvalidDataException("Invalid pavement seat.");
                    SeatHeight = start;
                    legs = new DriveObstacle(a.X+.33f*Sin(heading), a.Y+.33f*Cos(heading), .66f, .53f, degrees);
                }
                else if (role == 7)
                {
                    // Curled on the right side, head towards the right of the
                    // heading, back to the wall. The box covers body and bag.
                    if (start > .12f) throw new InvalidDataException("Invalid sleeping place.");
                    SeatHeight = start;
                    Vector2 forward = new Vector2(Sin(heading), Cos(heading)), right = new Vector2(forward.Y, -forward.X);
                    Vector2 centre = a + right*(.45f*size) + forward*.18f;
                    legs = new DriveObstacle(centre.X, centre.Y, .45f, .92f, degrees+90);
                }
                else if (Seated)
                {
                    // For a fixed seat, start records slat height above grade.
                    // The bench covers the hips. Protect the knees and shoes
                    // in front of it without widening the bench across the aisle.
                    if (start < .40f || start > .53f || size != 1 || build != 1 || Tote)
                        throw new InvalidDataException("Invalid bench pose.");
                    SeatHeight = start;
                    legs = new DriveObstacle(a.X+.435f*Sin(heading), a.Y+.435f*Cos(heading),
                                             .21f, .235f, degrees);
                }
            }

            internal void Reset()
            {
                sign = 1;
                pause = caution = reconsider = Pivot = 0;
                acceleration = 1;
                distance = initial;
                home = Position = refuge = Start + direction*distance;
                Facing = heading;
                Beat = Phase;
                LockerTime = Phase*8;
                Walk = Walker ? 1 : 0;
                dice = 0x9E3779B9u ^ (uint)(Phase*16777216) ^ (uint)Style*0x85EBCA6Bu;
                if (dice == 0) dice = 1;
                nap = 0;
                untilStop = Role == 8 ? 2 + 6*Phase : Role == 9 ? .6f + Phase : 0;
                Yielding = obscured = obscuredByWalker = false;
                waitingBelow = UsesWaitingRoute;
                WaitingWeight = WaitingLook = 0;
                Knock = KnockState.None;
                Fatal = false;
                Fall = FallHeading = Lift = climb = spin = down = 0;
                flight = Vector2.Zero;
            }

            // With knockdowns on, each resident notices a car later, so a
            // driver who aims at someone can hit them.
            bool Danger(StreetLife street, Vehicle car, Vector2 at) =>
                car.Approaching(at, street.Knockdowns ? .2f + .5f*Phase : 1.48f);

            void Strike(StreetLife street, Vehicle car)
            {
                float speed = Abs(car.Speed);
                float side = Vector2.Dot(car.Right, Position - car.Position) >= 0 ? 1 : -1;
                flight = car.Forward*(car.Speed*.7f) + car.Right*(side*(.5f + .16f*speed));
                climb = Min(4.4f, .8f + .17f*speed);
                spin = side*(1.2f + .22f*speed);
                // The legs go with the car, so the head lands towards it.
                FallHeading = Atan2(-flight.X, -flight.Y);
                Fatal = speed >= FatalSpeed;
                down = 3.2f + 2.4f*Phase;
                Lift = Fall = 0;
                Knock = KnockState.Thrown;
                Yielding = obscured = obscuredByWalker = false;
                pause = caution = reconsider = 0;
                Walk = Pivot = 0;
                street.strike = Max(street.strike, speed);
                street.Witness(this);
            }

            void StepKnocked(StreetLife street, float dt)
            {
                if (DistanceSquared > RespawnRange*RespawnRange)
                {
                    Reset();
                    return;
                }
                if (dt <= 0) return;
                Walk = Pivot = 0;
                if (Knock == KnockState.Thrown)
                {
                    climb -= Gravity*dt;
                    Lift = Max(0, Lift + climb*dt);
                    Facing += spin*dt;
                    Fall = Min(1, Fall + 3.2f*dt);
                    if (Lift <= 0 && climb < 0)
                    {
                        Knock = KnockState.Down;
                        Fall = 1;
                    }
                }
                else if (Knock == KnockState.Down)
                {
                    float speed = flight.Length();
                    float slowed = Max(0, speed - SlideFriction*dt);
                    flight = speed > 0 ? flight*(slowed/speed) : flight;
                    if (slowed == 0 && !Fatal && (down -= dt) <= 0) Knock = KnockState.Rising;
                }
                else
                {
                    Fall = Max(0, Fall - dt/RiseTime);
                    if (Fall == 0)
                    {
                        // Walk back to the route through the normal give-way step.
                        Knock = KnockState.None;
                        Yielding = true;
                        refuge = Position;
                        caution = 0;
                    }
                }
                if (flight == Vector2.Zero) return;
                Vector2 next = Position + flight*dt;
                if (Blocked(street, next)) flight = Vector2.Zero;
                else Position = next;
            }

            // Stop a thrown body at a wall or other district box.
            static bool Blocked(StreetLife street, Vector2 p)
            {
                if (!street.refugeObstacles.TryGetValue((RefugeCell(p.X), RefugeCell(p.Y)), out var entries))
                    return false;
                foreach (int index in entries)
                {
                    var box = street.Ground.Obstacles[index];
                    Vector2 d = p - new Vector2(box.X, box.Z);
                    if (Abs(d.X*box.C-d.Y*box.S) < box.HalfWidth+.2f &&
                        Abs(d.X*box.S+d.Y*box.C) < box.HalfLength+.2f) return true;
                }
                return false;
            }

            internal void Flee(StreetLife street, Vector2 from)
            {
                Vector2 away = Position - from;
                float heading = away.LengthSquared() > .0001f ? Atan2(away.X, away.Y) : Facing;
                foreach (float reach in FleeReach)
                foreach (float turn in FleeTurns)
                {
                    Vector2 at = Position + reach*new Vector2(Sin(heading+turn), Cos(heading+turn));
                    if (!Clear(street, Position, at)) continue;
                    refuge = at;
                    Yielding = true;
                    caution = reconsider = 2.6f + 1.5f*Phase;
                    return;
                }
            }

            static float Turn(float from, float to, float amount)
            {
                float delta = to - from;
                return from + Math.Clamp(Atan2(Sin(delta), Cos(delta)), -amount, amount);
            }

            void Promenade(StreetLife street, float dt)
            {
                if (!Walker) return;
                if (pause > 0)
                {
                    pause = Max(0, pause - dt);
                    if (pause == 0) nap = 0;
                    if (pause < 1.25f)
                        Facing = Turn(Facing, heading + (sign < 0 ? PI : 0), 3.28f*dt);
                    return;
                }
                float remaining = sign > 0 ? length-distance : distance;
                acceleration = Min(1, acceleration + dt*2.6f);
                float move = dt * Pace * acceleration * Min(1, Sqrt(Max(.018f, remaining*1.7f)));
                float next = distance + sign * Min(move, remaining);
                Vector2 future = Start + direction*next;
                // A person giving way on a wide plaza can temporarily cross
                // an empty walking lane. Keep their path back open.
                if (street.anyYielding || street.WaitingYielding)
                    foreach (var other in street.Residents)
                        if (other.Yielding && !other.Dormant && !other.waitingBelow && other.Occupies(future))
                        {
                            acceleration = 0;
                            return;
                        }
                distance = next;
                home = Position = future;
                if (remaining <= move)
                {
                    sign = -sign;
                    acceleration = 0;
                    pause = 1.68f + Phase*2.83f;
                }
                else if (Role >= 8 && (untilStop -= move) <= 0)
                {
                    // A drifter stops for a few seconds, or stands for a long
                    // while; one who drifts may nod off on their feet.
                    bool longStop = Dice() < .27f;
                    pause = longStop ? 12 + 16*Dice() : 2.2f + 5.5f*Dice();
                    nap = longStop && Role == 8 ? pause : 0;
                    untilStop = Role == 8 ? 2.5f + 7*Dice() : .7f + 1.6f*Dice();
                    acceleration = 0;
                }
            }

            bool Occupies(Vector2 p)
            {
                if (Sleeping) return DriveObstacle.Overlap(in legs, new DriveObstacle(p.X, p.Y, .45f, .45f, 0), 0);
                Vector2 across = (Seated ? new Vector2(legs.X, legs.Z) : refuge) - home;
                float t = Math.Clamp(Vector2.Dot(p-home, across)/Max(.0001f, across.LengthSquared()), 0, 1);
                return Vector2.DistanceSquared(p, home + t*across) < .83f;
            }

            // Test the entire retreat against pavement, tram clearance,
            // nearby residents, and the same district boxes used by the GT.
            bool Clear(StreetLife street, Vector2 start, Vector2 destination)
            {
                Vector2 leg = destination - start;
                float lengthSquared = leg.LengthSquared();
                foreach (var rail in street.Track)
                {
                    Vector2 delta = rail-start;
                    if (delta.LengthSquared() > 8*8) continue;
                    float fraction = Math.Clamp(Vector2.Dot(delta,leg)/lengthSquared, 0, 1);
                    if ((delta-leg*fraction).LengthSquared() < 2.51f*2.51f) return false;
                }
                int n = (int)Ceiling(leg.Length()/.19f);
                for (int i = 1; i <= n; i++)
                {
                    Vector2 p = start + leg * (i/(float)n);
                    var ground = street.Ground;
                    const float margin = .38f;
                    if (ground.Sample(p.X, p.Y).Kind != DriveSurfaceKind.Sidewalk ||
                        ground.Sample(p.X-margin, p.Y).Kind != DriveSurfaceKind.Sidewalk ||
                        ground.Sample(p.X+margin, p.Y).Kind != DriveSurfaceKind.Sidewalk ||
                        ground.Sample(p.X, p.Y-margin).Kind != DriveSurfaceKind.Sidewalk ||
                        ground.Sample(p.X, p.Y+margin).Kind != DriveSurfaceKind.Sidewalk) return false;
                    foreach (var other in street.Residents)
                        if (other != this && !other.Dormant && !other.waitingBelow && Vector2.DistanceSquared(p,other.home) < 7*7 && other.Occupies(p))
                            return false;
                }
                if (!street.refugeObstacles.TryGetValue((RefugeCell(start.X), RefugeCell(start.Y)), out var entries))
                    return true;
                foreach (int index in entries)
                {
                    var box = street.Ground.Obstacles[index];
                    Vector2 d = start - new Vector2(box.X, box.Z);
                    float reach = box.HalfWidth + box.HalfLength + RefugeReachPadding;
                    if (d.LengthSquared() > reach*reach) continue;
                    for (int i = 1; i <= n; i++)
                    {
                        Vector2 p = d + leg * (i/(float)n);
                        if (Abs(p.X*box.C-p.Y*box.S) < box.HalfWidth+.55f &&
                            Abs(p.X*box.S+p.Y*box.C) < box.HalfLength+.55f) return false;
                    }
                }
                return true;
            }

            Vector2 ChooseRefuge(StreetLife street, Vehicle car)
            {
                float offset = Vector2.Dot(home - car.Position, car.Right);
                Vector2 away = car.Right * (offset >= 0 ? 1 : -1);
                // Prefer a generous gap. On a narrow pavement a shorter
                // sidestep can still leave over half a metre to the GT.
                for (int attempt = 0; attempt < 2; attempt++)
                for (int side = 0; side < 2; side++)
                {
                    float width = attempt == 0 ? 1.93f : 1.55f;
                    if (Abs(offset) >= width) return home;
                    float travel = width + (side == 0 ? -Abs(offset) : Abs(offset));
                    Vector2 across = home + away * (side == 0 ? travel : -travel);
                    for (int i = 0; i < 11; i++)
                    {
                        int along = i%2 == 0 ? i/2 : -(i+1)/2;
                        Vector2 at = across + car.Forward * (.54f*along);
                        if (Clear(street, home, at)) return at;
                    }
                }
                // A narrow pavement may have no side exit. Wait clear along
                // the footway when the car is still several metres away.
                Vector2 retreat = car.Forward * (Vector2.Dot(home-car.Position, car.Forward) >= 0 ? 1 : -1);
                Vector2 fallback = home + retreat*2.68f;
                return Clear(street, home, fallback) ? fallback : home;
            }

            static float WalkerClearance(DriveObstacle walker, Vector2 at)
            {
                float dx = at.X-walker.X, dz = at.Y-walker.Z;
                return Max(Abs(dx*walker.C-dz*walker.S)-walker.HalfWidth,
                    Abs(dx*walker.S+dz*walker.C)-walker.HalfLength);
            }

            // Allow a resident caught inside a body when it appears to step out.
            static bool CanAdvance(Vehicle car, DriveObstacle walker, Vector2 from, Vector2 to)
            {
                float gap = WalkerClearance(walker, to);
                return (gap >= BodyHalfSize || gap >= WalkerClearance(walker, from)) &&
                    (!car.Overlap(to, .45f) || car.Clearance(to) >= car.Clearance(from));
            }

            bool ClearWalkingRefuge(StreetLife street, Vehicle car, DriveObstacle walker, Vector2 at)
            {
                if (WalkerClearance(walker, at) < .38f || car.Overlap(at, .52f)) return false;
                int steps = (int)Ceiling(Vector2.Distance(Position, at)/.15f);
                Vector2 from = Position;
                for (int i = 1; i <= steps; i++)
                {
                    Vector2 to = Vector2.Lerp(Position, at, i/(float)steps);
                    if (!CanAdvance(car, walker, from, to)) return false;
                    from = to;
                }
                return Clear(street, home, at) && (Position == home || Clear(street, Position, at));
            }

            Vector2 ChooseWalkingRefuge(StreetLife street, Vehicle car, DriveObstacle walker, bool carDanger)
            {
                if (carDanger)
                {
                    Vector2 carRefuge = ChooseRefuge(street, car);
                    if (ClearWalkingRefuge(street, car, walker, carRefuge)) return carRefuge;
                }

                Vector2 away = Position - new Vector2(walker.X, walker.Z);
                float heading = Atan2(away.X, away.Y);
                // Try a sidestep first so the walker can continue past. A
                // narrow footway may only have room to retreat along it.
                for (int radius = 0; radius < 2; radius++)
                foreach (int turn in RefugeTurns)
                {
                    float angle = heading + turn*(PI/4);
                    Vector2 at = Position + new Vector2(Sin(angle), Cos(angle))*(radius == 0 ? .95f : .55f);
                    if (Vector2.DistanceSquared(at, home) < 2.7f*2.7f &&
                        ClearWalkingRefuge(street, car, walker, at)) return at;
                }
                return Position;
            }

            void GiveWay(StreetLife street, Vehicle car, DriveObstacle walker, bool onFoot, float dt)
            {
                bool carDanger = Danger(street, car, home);
                bool walkerDanger = onFoot && (WalkerClearance(walker, home) < .78f ||
                    WalkerClearance(walker, Position) < .60f);
                if (carDanger || walkerDanger)
                {
                    caution = .79f + .45f*Phase;
                    bool blocked = onFoot
                        ? WalkerClearance(walker, refuge) < .60f || car.Overlap(refuge, .52f)
                        : Danger(street, car, refuge) && Position == home;
                    if (!Yielding || (reconsider <= 0 && blocked))
                    {
                        refuge = onFoot ? ChooseWalkingRefuge(street, car, walker, carDanger) : ChooseRefuge(street, car);
                        reconsider = onFoot ? .32f : .8f;
                    }
                    Yielding = true;
                }
                else caution = Max(0, caution-dt);
                reconsider -= dt;
                Vector2 target = caution > 0 ? refuge : home;
                Vector2 travel = target - Position;
                float distanceLeft = travel.Length();
                if (distanceLeft > .0001f)
                {
                    float aim = Atan2(travel.X, travel.Y);
                    Facing = Turn(Facing, aim, dt*6.3f);
                    float step = dt * (caution > 0 ? 2.4f : 1.26f);
                    Vector2 next = step >= distanceLeft ? target : Position + travel*(step/distanceLeft);
                    if (!onFoot || CanAdvance(car, walker, Position, next)) Position = next;
                }
                else if (caution > 0)
                {
                    Vector2 source = walkerDanger ? new Vector2(walker.X, walker.Z) : car.Position;
                    Facing = Turn(Facing, Atan2(source.X-Position.X, source.Y-Position.Y), dt*3.7f);
                }
                else
                {
                    Position = refuge = home;
                    float resume = heading + (sign < 0 ? PI : 0);
                    Facing = Turn(Facing, resume, dt*4.5f);
                    if (Cos(Facing-resume) > .998f) Yielding = false;
                }
            }

            internal void Step(StreetLife street, Vehicle car, DriveObstacle walker, bool onFoot, Vector2 observer, float dt)
            {
                DistanceSquared = Vector2.DistanceSquared(observer, Position);
                if (Knocked)
                {
                    StepKnocked(street, dt);
                    return;
                }
                if (DistanceSquared > 135*135 && !Yielding) return;
                if (Anchored)
                {
                    // A bench is a fixed solid. Suppress the seated pose if a
                    // reset places a car or a walker over the occupied space.
                    float margin = obscured ? .10f : 0;
                    obscured = car.Overlap(Position, .45f+margin) ||
                        car.Overlap(new Vector2(legs.X, legs.Z), .32f+margin);
                    obscuredByWalker = onFoot && (WalkerClearance(walker, Position) < BodyHalfSize ||
                        DriveObstacle.Overlap(in legs, in walker, obscuredByWalker ? .01f : 0));
                    return;
                }
                Vector2 previous = Position;
                float yaw = Facing;
                if (Yielding || ((onFoot || DistanceSquared < 46*46) && Danger(street, car, home)) ||
                    (onFoot && WalkerClearance(walker, home) < .78f))
                    GiveWay(street, car, walker, onFoot, dt);
                else
                {
                    Promenade(street, dt);
                    refuge = home;
                }
                if (Role == 5)
                {
                    // Cancel the tap when giving way. Start a fresh cycle only
                    // once the resident is back in front of the screen.
                    LockerTime = Yielding ? 0 : (LockerTime+dt)%8;
                    if (!Yielding) Facing = heading;
                }
                // With knockdowns on, a moving car throws the resident. Otherwise,
                // or if the driver teleports or creeps over someone, suppress the
                // model until clear.
                if (street.Knockdowns && Abs(car.Speed) >= KnockSpeed && car.Overlap(Position, .25f))
                {
                    Strike(street, car);
                    return;
                }
                UpdateContactAndMotion(car, walker, onFoot, previous, yaw, dt);
            }

            internal void StepWaiting(StreetLife street, in WaitingPose route, Vehicle car,
                                      DriveObstacle walker, Vector2 observer, float dt)
            {
                if (!route.Visible)
                {
                    waitingBelow = true;
                    Yielding = false;
                    return;
                }
                if (waitingBelow)
                {
                    Position = refuge = route.Position;
                    Facing = route.Facing;
                    Walk = Pivot = reconsider = caution = 0;
                    Yielding = obscured = obscuredByWalker = false;
                    waitingBelow = false;
                }
                home = route.Position;
                DistanceSquared = Vector2.DistanceSquared(observer, Position);
                Vector2 previous = Position;
                float yaw = Facing;
                bool onFoot = walker.HalfWidth > 0 && walker.HalfLength > 0;
                if (Yielding || car.Approaching(home) ||
                    (onFoot && (WalkerClearance(walker, home) < .78f || WalkerClearance(walker, Position) < .60f)))
                    GiveWay(street, car, walker, onFoot, dt);
                else
                {
                    Vector2 travel = home - Position;
                    float gap = travel.Length();
                    Position += gap <= 1.65f*dt ? travel : travel * (1.65f*dt/gap);
                    Facing = Turn(Facing, route.Facing, 4.5f*dt);
                    refuge = home;
                }
                WaitingWeight = Yielding ? 0 : route.Weight;
                WaitingLook = Yielding ? 0 : route.Look;
                UpdateContactAndMotion(car, walker, onFoot, previous, yaw, dt);
            }

            void UpdateContactAndMotion(Vehicle car, DriveObstacle walker, bool onFoot, Vector2 previous, float yaw, float dt)
            {
                obscured = car.Overlap(Position, obscured ? .88f : .45f);
                obscuredByWalker = onFoot && WalkerClearance(walker, Position) <
                    (obscuredByWalker ? .27f : BodyHalfSize);
                if (dt <= 0) return;
                float travelled = Vector2.Distance(previous, Position);
                float intent = Min(1, travelled / (dt*Max(1.06f, Pace)));
                Walk += Math.Clamp(intent-Walk, -4.4f*dt, 4.4f*dt);
                float turn = Facing - yaw;
                float pivot = Math.Clamp(turn/(3*dt), -1, 1)*(1-Walk);
                Pivot += Math.Clamp(pivot-Pivot, -6*dt, 6*dt);
                Beat += travelled / (1.37f*Size) + Abs(turn)*(1-Walk)/PI;
                Beat -= Floor(Beat);
            }
        }
    }
}
