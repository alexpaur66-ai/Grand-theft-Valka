using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    public enum DistrictRouteResult
    {
        NotWalking,
        Running,
        /// <summary>A walkable route to a door landing.</summary>
        Staged,
        /// <summary>The search ran out of budget. The points lead to the walkable place closest to the car.</summary>
        Partial,
        /// <summary>The tested lattices did not connect the walker to a door.</summary>
        Exhausted,
        /// <summary>The search ran out of budget and no safe partial path gets usefully closer.</summary>
        OverBudget,
        StartBlocked,
        /// <summary>Neither door passage of the parked car is open.</summary>
        NoDoor,
        Cancelled
    }

    /// <summary>
    /// District-wide fallback for the local FootRoute search. Based on the
    /// recorded #288 study. Published legs use the same swept contacts and
    /// footing as walking. The search and all retries advance in bounded slices.
    /// </summary>
    internal sealed class DistrictRoute
    {
        const float Coarse = FootRoute.Spacing*4, Fine = FootRoute.Spacing*2;
        const int MaxCells = 220*660, MaxPoints = 384;
        const float Greed = 1.8f;
        /// <summary>Asphalt within this distance of a mapped crossing costs as much as a FootRoute road leg.</summary>
        const float CrossingRadius = 7;
        /// <summary>A partial path must end at least this much closer (straight line) than the start.</summary>
        const float PartialGain = 40;
        /// <summary>
        /// Restart a plan in progress only after this much movement. A long
        /// plan takes many frames and residents nudge a waiting walker; the
        /// published route is rechecked from the walker (BlockedUpdates).
        /// </summary>
        public const float RestartDistance = 12;
        const float StrayDistance = 8;
        /// <summary>After a failed plan, try again once the walker has moved this far (as FootRoute).</summary>
        public const float RetryDistance = FootRoute.RestartDistance;
        const float Margin = 60, Clearance = FootRoute.Clearance, CrossingCost = 1.35f, RoadCost = 3,
                    CobbleCost = 1.35f, GrassCost = 1.15f, ClimbCost = 2;
        const int RawLimit = 4096, Lookahead = 24, DoorGrid = 25;
        const float DoorSpacing = FootRoute.Spacing;
        /// <summary>Longest published leg. Keeps the live check from the walker to the next point cheap.</summary>
        public const float MaxLeg = 16;

        static readonly int[] Dx = { 1, -1, 0, 0, 1, 1, -1, -1 };
        static readonly int[] Dz = { 0, 0, 1, -1, 1, -1, 1, -1 };
        // Marked crossings on the route, from Smichov/data/crossings.csv.
        static readonly Vector2[] MarkedCrossings = {
            new(-1.742f, 1.347f), new(-95.760f, -7.449f), new(-190.248f, -13.125f),
            new(-207.026f, -39.546f), new(-176.987f, -233.721f), new(-159.577f, -342.713f),
            new(-149.622f, -371.537f), new(-129.084f, -434.135f), new(-9.916f, -790.511f),
            new(113.213f, -1017.557f), new(150.657f, -1440.020f), new(151.100f, -1606.088f),
            new(99.263f, -1797.407f)
        };

        enum Phase { Idle, DoorLinks, Seed, Search, Reduce, Done }

        readonly float[] cost = new float[MaxCells], level = new float[MaxCells];
        readonly int[] parent = new int[MaxCells], stamp = new int[MaxCells];
        readonly byte[] closed = new byte[MaxCells];
        readonly int[] heap = new int[MaxCells], heapAt = new int[MaxCells];
        readonly float[] key = new float[MaxCells];
        readonly int[] doorParent = new int[DoorGrid * DoorGrid], doorQueue = new int[DoorGrid * DoorGrid];
        readonly float[] doorCost = new float[DoorGrid * DoorGrid];
        readonly Vector2[] raw = new Vector2[RawLimit];
        readonly float[] rawLevel = new float[RawLimit];
        readonly Vector2[] points = new Vector2[MaxPoints];
        readonly Vector2[] crossings;
        readonly int maxExpansions;

        Phase phase;
        WalkModel planner;
        Vector2 origin, start, left, right, centre, doorOrigin;
        float spacing, startLevel, best, initial, closest, built, doorLink, nearestH;
        bool leftOpen, rightOpen, partial, escaped, searched;
        Vector2 escape;
        float escapeLevel;
        int generation, heapCount, width, depth, tier, goal, goalSide, goalLink, nearest, rawCount, reduceFrom, reduceTo, made, cursor;
        int doorSeed, doorHead, doorTail;
        int seed, seedCell, seedX, seedZ;
        Vector2 seedPoint;
        float seedLevel, seedLength;

        /// <param name="crossings">Mapped crossing points (X east, Y north). Optional.</param>
        public DistrictRoute(Vector2[] crossings = null, int maxExpansions = MaxCells)
        {
            this.crossings = crossings ?? MarkedCrossings;
            this.maxExpansions = Math.Max(1, maxExpansions);
        }

        public DistrictRouteResult Result { get; private set; } = DistrictRouteResult.NotWalking;
        public int Count { get; private set; }
        public Vector2 this[int i] => (uint)i < (uint)Count ? points[i] : throw new IndexOutOfRangeException();
        public float Length { get; private set; }
        public int Expanded { get; private set; }
        public int LegTests { get; private set; }
        /// <summary>True when the fine lattice ran. Exhausted without it means only the coarse lattice was searched.</summary>
        public bool FineTried { get; private set; }
        public int Side { get; private set; }
        public int Next => cursor;
        public int Version { get; private set; }
        public bool Planning => phase == Phase.DoorLinks || phase == Phase.Seed || phase == Phase.Search || phase == Phase.Reduce;
        public float Progress =>
            phase == Phase.Done ? 1 :
            phase == Phase.Seed || phase == Phase.Search ? .8f * Math.Clamp(1 - closest / Max(initial, 1e-3f), 0, 1) :
            phase == Phase.Reduce ? .8f + .2f * reduceFrom / Max(1, rawCount - 1) : 0;

        public void Clear()
        {
            Count = made = cursor = Side = Expanded = LegTests = 0;
            FineTried = false;
            searched = false;
            Length = built = 0;
            phase = Phase.Idle;
            planner = null;
            Result = DistrictRouteResult.NotWalking;
        }

        public void Cancel()
        {
            bool was = Planning;
            Clear();
            if (was) Result = DistrictRouteResult.Cancelled;
        }

        public DistrictRouteResult Plan(WalkModel walker)
        {
            if (Begin(walker) != DistrictRouteResult.Running) return Result;
            while (Step(int.MaxValue) == DistrictRouteResult.Running) { }
            return Result;
        }

        public DistrictRouteResult Begin(WalkModel walker)
        {
            Clear();
            ++Version;
            if (walker == null || !walker.Active) return Result;
            start = walker.Position;
            centre = walker.ParkedCentre;
            left = walker.DoorLanding(-1);
            right = walker.DoorLanding(1);
            leftOpen = walker.DoorPassage(-1);
            rightOpen = walker.DoorPassage(1);
            LegTests += 2;
            if (!leftOpen && !rightOpen) return Finish(DistrictRouteResult.NoDoor);
            startLevel = walker.GroundY;
            planner = walker;
            initial = closest = Heuristic(start);
            partial = false;
            // Work out the last few metres first. A car inside a narrow bay
            // may have a usable door that no point on the far lattice can
            // see directly. The tiny reverse grid links it to the apron.
            doorOrigin = centre - new Vector2((DoorGrid / 2) * DoorSpacing);
            doorSeed = doorHead = doorTail = 0;
            Array.Fill(doorParent, -1);
            phase = Phase.DoorLinks;
            return Result = DistrictRouteResult.Running;
        }

        Vector2 DoorPoint(int i) => doorOrigin + new Vector2(i % DoorGrid, i / DoorGrid) * DoorSpacing;

        void LinkDoors(long limit)
        {
            var walker = planner;
            while (doorSeed < 18 && LegTests < limit)
            {
                int door = doorSeed / 9, pos = doorSeed++ % 9;
                if (door == 0 ? !leftOpen : !rightOpen) continue;
                Vector2 landing = door == 0 ? left : right;
                int x = (int)Round((landing.X - doorOrigin.X) / DoorSpacing) + pos % 3 - 1;
                int z = (int)Round((landing.Y - doorOrigin.Y) / DoorSpacing) + pos / 3 - 1;
                if ((uint)x >= DoorGrid || (uint)z >= DoorGrid) continue;
                int i = z*DoorGrid + x;
                JoinDoor(walker, i, landing, -2 - door, 0);
            }
            if (doorSeed < 18) return;
            while (doorHead < doorTail)
            {
                if (LegTests >= limit) return;
                int i = doorQueue[doorHead++], x = i % DoorGrid, z = i / DoorGrid;
                Vector2 at = DoorPoint(i);
                for (int k = 0; k < Dx.Length; ++k)
                {
                    int nx = x + Dx[k], nz = z + Dz[k];
                    if ((uint)nx >= DoorGrid || (uint)nz >= DoorGrid) continue;
                    int j = nz*DoorGrid + nx;
                    if (doorParent[j] == -1) JoinDoor(walker, j, at, i, doorCost[i]);
                }
            }
            Tier(0);
        }

        void JoinDoor(WalkModel walker, int from, Vector2 to, int next, float remaining)
        {
            Vector2 point = DoorPoint(from);
            float cost = remaining + Vector2.Distance(point, to);
            if (doorParent[from] != -1 && doorCost[from] <= cost) return;
            float h = walker.LevelAt(point);
            if (!Leg(walker, point, to, ref h)) return;
            if (doorParent[from] == -1) doorQueue[doorTail++] = from;
            doorParent[from] = next;
            doorCost[from] = cost;
        }

        // Try the whole district first, then a finer window if it fits.
        // An offset coarse grid is another chance to catch a narrow gate
        // on a route that is too wide for the fine window.
        DistrictRouteResult Tier(int t)
        {
            tier = t;
            spacing = t == 1 ? Fine : Coarse;
            doorLink = Max(4, spacing*1.25f);
            Vector2 low = new Vector2(FreeDriveMap.West, FreeDriveMap.South);
            Vector2 high = new Vector2(FreeDriveMap.East, FreeDriveMap.North);
            if (t == 1)
            {
                low = Vector2.Max(low, Vector2.Min(start, Vector2.Min(left, right)) - new Vector2(Margin));
                high = Vector2.Min(high, Vector2.Max(start, Vector2.Max(left, right)) + new Vector2(Margin));
            }
            else if (t == 2) low += new Vector2(spacing*.5f);
            width = (int)Ceiling((high.X - low.X) / spacing) + 1;
            depth = (int)Ceiling((high.Y - low.Y) / spacing) + 1;
            if ((long)width*depth > MaxCells)
                return t == 1 ? Tier(2) : Finish(DistrictRouteResult.OverBudget);
            origin = low;
            if (++generation == int.MaxValue) { Array.Clear(stamp, 0, MaxCells); generation = 1; }
            heapCount = seed = 0;
            nearest = goal = goalLink = -1;
            nearestH = best = float.PositiveInfinity;
            FineTried |= t == 1;
            escaped = false;
            phase = Phase.Seed;
            seedCell = 9;
            return Result = DistrictRouteResult.Running;
        }

        void NextTier(DistrictRouteResult failure)
        {
            if (tier == 2) { Finish(searched ? DistrictRouteResult.Exhausted : failure); return; }
            Tier(tier + 1);
        }

        // Test the lattice next to the current point first. Where a wall
        // blocks those links, try a short exit from the recess. Both the
        // exit and each link take the same swept contact test as a route leg.
        void Seed(long limit)
        {
            var walker = planner;
            while (LegTests < limit)
            {
                if (seedCell == 9)
                {
                    if (heapCount > 0)
                    {
                        escaped = seed > 1;
                        escape = seedPoint;
                        escapeLevel = seedLevel;
                        searched = true;
                        phase = Phase.Search;
                        return;
                    }
                    if (seed == 33) { NextTier(DistrictRouteResult.StartBlocked); return; }
                    seedPoint = start;
                    seedLevel = startLevel;
                    seedLength = 0;
                    if (seed++ > 0)
                    {
                        int k = seed - 2;
                        float angle = (k % 8 + ((k / 8) & 1)*.5f) * (PI/4);
                        seedLength = k < 8 ? .6f : k < 16 ? 1.2f : k < 24 ? 2.4f : 3.6f;
                        seedPoint += new Vector2(Cos(angle), Sin(angle)) * seedLength;
                        if (!Leg(walker, start, seedPoint, ref seedLevel)) continue;
                    }
                    seedX = (int)Round((seedPoint.X - origin.X) / spacing);
                    seedZ = (int)Round((seedPoint.Y - origin.Y) / spacing);
                    seedCell = 0;
                }
                int x = seedX + seedCell % 3 - 1, z = seedZ + seedCell / 3 - 1;
                ++seedCell;
                if (x < 0 || z < 0 || x >= width || z >= depth) continue;
                int i = Index(x, z);
                Vector2 q = At(i);
                float h = seedLevel;
                if (!Leg(walker, seedPoint, q, ref h)) continue;
                Touch(i);
                float c = seedLength + Vector2.Distance(seedPoint, q);
                if (c >= cost[i]) continue;
                cost[i] = c;
                level[i] = h;
                parent[i] = -2;
                Push(i, c + Greed * Heuristic(q));
            }
        }

        public DistrictRouteResult Step(int budget)
        {
            if (!Planning) return Result;
            budget = Math.Max(1, budget);
            long limit = (long)LegTests + budget;
            if (phase == Phase.DoorLinks) LinkDoors(limit);
            if (phase == Phase.Seed) Seed(limit);
            if (phase == Phase.Search && !Search(limit, 2L * budget)) return Result;
            if (phase == Phase.Reduce) Reduce(limit);
            return Result;
        }

        public bool MovedSinceStart(WalkModel walker, float distance) =>
            Vector2.DistanceSquared(walker.Position, start) > distance * distance;

        public bool Strayed(WalkModel walker) => Count > 1 && Stray(walker.Position) > StrayDistance;

        public bool AtStageEnd(WalkModel walker) => Result == DistrictRouteResult.Partial && Count > 1 && cursor == Count - 1 &&
            Vector2.DistanceSquared(walker.Position, points[cursor]) < .6f*.6f;

        public int Track(WalkModel walker)
        {
            if (Count == 0) return -1;
            Vector2 at = walker.Position;
            cursor = Math.Max(cursor, 1);
            while (cursor < Count - 1)
            {
                Vector2 a = points[cursor - 1], b = points[cursor], leg = b - a;
                float t = Vector2.Dot(at - a, leg) / Max(1e-6f, leg.LengthSquared());
                if (Vector2.DistanceSquared(at, b) > .6f*.6f && t < 1) break;
                // A small radius alone can skip the turn out of a doorway.
                // Only show a shortcut the walker can actually take.
                float h = walker.GroundY;
                if (!walker.Walkable(at, points[cursor + 1], ref h)) break;
                ++cursor;
            }
            return Math.Min(cursor, Count - 1);
        }

        public bool Reachable(WalkModel walker)
        {
            if (Count < 2) return true;
            float h = walker.GroundY;
            int i = Math.Clamp(cursor, 1, Count - 1);
            if (i < Count - 1 && Vector2.DistanceSquared(walker.Position, points[i]) < .2f*.2f) ++i;
            return walker.Walkable(walker.Position, points[i], ref h);
        }

        float Stray(Vector2 at)
        {
            float d = float.MaxValue;
            for (int i = Math.Max(1, cursor); i < Count; ++i)
            {
                Vector2 a = points[i-1], ab = points[i] - a;
                float t = Math.Clamp(Vector2.Dot(at - a, ab) / Max(1e-6f, ab.LengthSquared()), 0, 1);
                d = Min(d, Vector2.Distance(at, a + ab*t));
            }
            return Count < 2 ? 0 : d;
        }

        int Index(int x, int z) => z*width + x;
        Vector2 At(int i) => origin + new Vector2(i % width, i / width) * spacing;

        void Touch(int i)
        {
            if (stamp[i] == generation) return;
            stamp[i] = generation;
            cost[i] = float.PositiveInfinity;
            parent[i] = -1;
            closed[i] = 0;
            heapAt[i] = -1;
        }

        // A long leg counts as the FootRoute legs (0.9 m) it spans, so a step
        // budget buys about the same contact work as it does in FootRoute.
        bool Leg(WalkModel walker, Vector2 a, Vector2 b, ref float h)
        {
            LegTests += Math.Max(1, (int)Ceiling(Vector2.Distance(a, b) / FootRoute.Spacing - .01f));
            return walker.Walkable(a, b, ref h);
        }

        float Heuristic(Vector2 p) =>
            Min(leftOpen ? Vector2.Distance(p, left) : float.PositiveInfinity,
                rightOpen ? Vector2.Distance(p, right) : float.PositiveInfinity);

        bool NearCrossing(Vector2 p)
        {
            float r2 = CrossingRadius*CrossingRadius;
            for (int i = 0; i < crossings.Length; ++i)
                if (Vector2.DistanceSquared(p, crossings[i]) <= r2) return true;
            return false;
        }

        // Long legs can jump a narrow road, so sample the middle as well as the end.
        float Weight(WalkModel walker, Vector2 a, Vector2 b) =>
            Max(Weight(walker, (a + b)*.5f), Weight(walker, b));

        float Weight(WalkModel walker, Vector2 p)
        {
            var kind = walker.KindAt(p);
            return kind == DriveSurfaceKind.Asphalt ? (NearCrossing(p) ? CrossingCost : RoadCost) :
                   kind == DriveSurfaceKind.Cobble ? CobbleCost :
                   kind == DriveSurfaceKind.Grass ? GrassCost : 1;
        }

        DistrictRouteResult Finish(DistrictRouteResult result)
        {
            if (result != DistrictRouteResult.Staged && result != DistrictRouteResult.Partial)
            { Count = made = 0; Length = 0; Side = 0; }
            phase = result == DistrictRouteResult.Staged || result == DistrictRouteResult.Partial ? Phase.Done : Phase.Idle;
            planner = null;
            return Result = result;
        }

        bool Search(long limit, long popsLeft)
        {
            var walker = planner;
            bool outOfBudget = false;
            while (heapCount > 0)
            {
                if (LegTests >= limit || popsLeft-- <= 0) return false;
                int i = Pop(out float f);
                if (f >= best) break;
                closed[i] = 1;
                if (++Expanded > maxExpansions) { outOfBudget = true; break; }
                Vector2 p = At(i);
                float hp = Heuristic(p);
                closest = Min(closest, hp);
                if (hp < nearestH) { nearestH = hp; nearest = i; }
                for (int s = 0; s < 2; ++s)
                {
                    if (!(s == 0 ? leftOpen : rightOpen)) continue;
                    Vector2 door = s == 0 ? left : right;
                    float d = Vector2.Distance(p, door);
                    if (d > doorLink) continue;
                    float h = level[i];
                    if (!Leg(walker, p, door, ref h)) continue;
                    if (cost[i] + d < best) { best = cost[i] + d; goal = i; goalSide = s; goalLink = -1; }
                }
                if (Abs(p.X - centre.X) <= DoorGrid/2*DoorSpacing + doorLink &&
                    Abs(p.Y - centre.Y) <= DoorGrid/2*DoorSpacing + doorLink)
                    TryDoorLink(walker, p, i);
                int x = i % width, z = i / width;
                for (int k = 0; k < 8; ++k)
                {
                    int nx = x + Dx[k], nz = z + Dz[k];
                    if (nx < 0 || nz < 0 || nx >= width || nz >= depth) continue;
                    int j = Index(nx, nz);
                    Touch(j);
                    if (closed[j] != 0) continue;
                    Vector2 q = At(j);
                    float step = k < 4 ? spacing : spacing*1.41421356f;
                    if (cost[i] + step >= cost[j]) continue;
                    float c = cost[i] + step*Weight(walker, p, q);
                    if (c >= cost[j]) continue;
                    float h = level[i];
                    if (!Leg(walker, p, q, ref h)) continue;
                    c += ClimbCost*Abs(h - level[i]);
                    if (c >= cost[j]) continue;
                    cost[j] = c;
                    level[j] = h;
                    parent[j] = i;
                    Push(j, c + Greed*Heuristic(q));
                }
            }
            if (goal >= 0) return Collect(goal, true);
            if (!outOfBudget)
            {
                // Every reachable lattice point was tried. A gap narrower than
                // the coarse step can still exist, so retry on the fine lattice.
                NextTier(DistrictRouteResult.Exhausted);
                return false;
            }
            // Out of budget: lead to the walkable place closest to the car, if that helps.
            if (nearest >= 0 && Heuristic(At(nearest)) <= initial - PartialGain) return Collect(nearest, false);
            Finish(DistrictRouteResult.OverBudget);
            return true;
        }

        void TryDoorLink(WalkModel walker, Vector2 point, int node)
        {
            // Keep link checks local to a nearby coarse point. Reaching a
            // bridge point still requires a complete swept walkable leg.
            int cx = (int)Round((point.X - doorOrigin.X) / DoorSpacing);
            int cz = (int)Round((point.Y - doorOrigin.Y) / DoorSpacing);
            for (int dz = -2; dz <= 2; ++dz)
            for (int dx = -2; dx <= 2; ++dx)
            {
                int x = cx + dx, z = cz + dz;
                if ((uint)x >= DoorGrid || (uint)z >= DoorGrid) continue;
                int link = z*DoorGrid + x;
                if (doorParent[link] == -1) continue;
                Vector2 q = DoorPoint(link);
                float candidate = cost[node] + Vector2.Distance(point, q) + doorCost[link];
                if (candidate >= best) continue;
                float h = level[node];
                if (!Leg(walker, point, q, ref h)) continue;
                best = candidate;
                goal = node;
                goalLink = link;
            }
        }

        bool Collect(int end, bool toDoor)
        {
            int n = 0;
            for (int i = end; i >= 0 && n < RawLimit - 3; i = parent[i]) ++n;
            int linked = 0, tail = goalLink;
            for (int i = goalLink; toDoor && i >= 0; i = tail) { ++linked; tail = doorParent[i]; }
            if (n + linked >= RawLimit - 3) { Finish(DistrictRouteResult.OverBudget); return true; }
            partial = !toDoor;
            int lead = escaped ? 2 : 1;
            rawCount = n + lead + linked + (toDoor ? 1 : 0);
            raw[0] = start; rawLevel[0] = startLevel;
            if (escaped) { raw[1] = escape; rawLevel[1] = escapeLevel; }
            for (int i = end, k = n + lead - 1; i >= 0; i = parent[i], --k) { raw[k] = At(i); rawLevel[k] = level[i]; }
            if (toDoor)
            {
                int at = n + lead;
                for (int i = goalLink; i >= 0; i = doorParent[i], ++at)
                {
                    raw[at] = DoorPoint(i);
                    rawLevel[at] = planner.LevelAt(raw[at]);
                }
                if (linked > 0) goalSide = tail == -2 ? 0 : 1;
                raw[rawCount-1] = goalSide == 0 ? left : right;
                rawLevel[rawCount-1] = planner.LevelAt(raw[rawCount-1]);
            }
            points[0] = raw[0];
            made = 1;
            built = 0;
            reduceFrom = 0;
            reduceTo = Math.Min(rawCount - 1, Lookahead);
            phase = Phase.Reduce;
            return true;
        }

        void Reduce(long limit)
        {
            var walker = planner;
            while (reduceFrom < rawCount - 1)
            {
                int pick = -1;
                while (reduceTo > reduceFrom + 1)
                {
                    if (LegTests >= limit) return;
                    if (Vector2.Distance(raw[reduceFrom], raw[reduceTo]) <= MaxLeg &&
                        Clear(walker, reduceFrom, reduceTo)) { pick = reduceTo; break; }
                    --reduceTo;
                }
                if (pick < 0) pick = reduceFrom + 1;
                if (made >= points.Length)
                {
                    if (Heuristic(points[made - 1]) > initial - PartialGain)
                    { Finish(DistrictRouteResult.OverBudget); return; }
                    partial = true;
                    break;
                }
                built += Vector2.Distance(raw[reduceFrom], raw[pick]);
                points[made++] = raw[pick];
                reduceFrom = pick;
                reduceTo = Math.Min(rawCount - 1, reduceFrom + Lookahead);
            }
            Count = made;
            Length = built;
            Side = partial ? 0 : goalSide == 0 ? -1 : 1;
            Finish(partial ? DistrictRouteResult.Partial : DistrictRouteResult.Staged);
        }

        bool Clear(WalkModel walker, int a, int b)
        {
            Vector2 leg = raw[b] - raw[a];
            float l = leg.Length();
            if (l < 1e-4f) return true;
            Vector2 side = new Vector2(-leg.Y, leg.X) * (Clearance / l);
            float h = rawLevel[a];
            if (!Leg(walker, raw[a], raw[b], ref h)) return false;
            for (int s = -1; s <= 1; s += 2)
            {
                float g = rawLevel[a];
                Vector2 o = side * s;
                if (!Leg(walker, raw[a] + o*.5f, raw[b] + o*.5f, ref g) &&
                    !Leg(walker, raw[a] + o, raw[b] + o, ref g)) return false;
            }
            // A clear diagonal should not turn a footway route into a walk
            // along the carriageway. Allow one sample of kerb rounding.
            float extra = RoadMetres(walker, raw[a], raw[b]) - FootRoute.Spacing;
            for (int i = a; i < b && extra > 0; ++i)
                extra -= RoadMetres(walker, raw[i], raw[i + 1]);
            return extra <= 0;
        }

        float RoadMetres(WalkModel walker, Vector2 a, Vector2 b)
        {
            float length = Vector2.Distance(a, b);
            int n = Math.Max(1, (int)Ceiling(length / FootRoute.Spacing));
            int road = 0;
            for (int i = 0; i < n; ++i)
                if (walker.KindAt(Vector2.Lerp(a, b, (i + .5f) / n)) == DriveSurfaceKind.Asphalt) ++road;
            LegTests += (n + 3) / 4;
            return road * (length / n);
        }

        // Keep one live entry per lattice cell. Updating its priority avoids
        // duplicate heap entries during retries and bounds the search memory.
        void Push(int i, float f)
        {
            int c = heapAt[i];
            if (c < 0) c = heapCount++;
            key[i] = f;
            while (c > 0)
            {
                int p = (c - 1) >> 1;
                if (key[heap[p]] <= f) break;
                heap[c] = heap[p];
                heapAt[heap[c]] = c;
                c = p;
            }
            heap[c] = i;
            heapAt[i] = c;
        }

        int Pop(out float f)
        {
            int top = heap[0];
            f = key[top];
            heapAt[top] = -1;
            int last = heap[--heapCount];
            if (heapCount == 0) return top;
            int c = 0;
            while (true)
            {
                int l = 2*c + 1;
                if (l >= heapCount) break;
                int r = l + 1;
                int m = r < heapCount && key[heap[r]] < key[heap[l]] ? r : l;
                if (key[heap[m]] >= key[last]) break;
                heap[c] = heap[m];
                heapAt[heap[c]] = c;
                c = m;
            }
            heap[c] = last;
            heapAt[last] = c;
            return top;
        }
    }
}
