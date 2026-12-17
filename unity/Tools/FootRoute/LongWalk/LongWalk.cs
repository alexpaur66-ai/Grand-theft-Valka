using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    public enum LongWalkResult
    {
        NotWalking,
        /// <summary>FootRoute can plan this start itself. LongWalk publishes nothing.</summary>
        Direct,
        Running,
        /// <summary>A walkable route to a door landing. The precise FootRoute takes over at Handover.</summary>
        Staged,
        /// <summary>The search ran out of budget. The points lead to the walkable place closest to the car.</summary>
        Partial,
        /// <summary>Every lattice point reachable from the start was tried at both spacings. No door landing among them.</summary>
        Exhausted,
        /// <summary>The search ran out of budget and no safe partial path gets usefully closer.</summary>
        OverBudget,
        StartBlocked,
        /// <summary>Neither door passage of the parked car is open.</summary>
        NoDoor,
        Cancelled
    }

    /// <summary>
    /// Staged walking directions to the parked car from beyond FootRoute's
    /// reach (320 m, or a window wider than its 360 × 360 lattice). Searches a
    /// coarse 3.6 m lattice over the district first, then a 1.8 m lattice
    /// when the coarse one is exhausted, so a gate or alley narrower than
    /// the coarse step is not mistaken for a wall. Every leg is tested with
    /// WalkModel.Walkable: the walker's own footing, step, grade and swept
    /// body, against walls, treads and the parked car. Roads cost more away
    /// from mapped crossings. The goal is a door landing whose passage is
    /// open, as in FootRoute. The precise FootRoute plan takes over from the
    /// first point where it can run (Handover).
    ///
    /// Begin, then Step with a leg-test budget each frame, as FootRoute.
    /// All buffers are allocated once. Never moves the walker or the car.
    /// </summary>
    internal sealed class LongWalk
    {
        public const float Coarse = FootRoute.Spacing*4, Fine = FootRoute.Spacing*2;
        public const int MaxCells = 220*660, DefaultExpansions = MaxCells, MaxPoints = 384;
        /// <summary>
        /// Queue order inflates the straight-line estimate by this factor: a
        /// route at most this much longer than the cheapest, for far fewer
        /// expanded points on a district-wide lattice.
        /// </summary>
        public const float Greed = 1.4f;
        /// <summary>Asphalt within this distance of a mapped crossing costs as much as a FootRoute road leg.</summary>
        public const float CrossingRadius = 7;
        /// <summary>A partial path must end at least this much closer (straight line) than the start.</summary>
        public const float PartialGain = 40;
        /// <summary>
        /// Restart a plan in progress only after this much movement. A long
        /// plan takes many frames and residents nudge a waiting walker; the
        /// published route is rechecked from the walker (BlockedUpdates).
        /// </summary>
        public const float RestartDistance = 12, StrayDistance = 8;
        /// <summary>After a failed plan, try again once the walker has moved this far (as FootRoute).</summary>
        public const float RetryDistance = FootRoute.RestartDistance;
        const float Margin = 60, Clearance = FootRoute.Clearance, CrossingCost = 1.35f, RoadCost = 3,
                    CobbleCost = 1.35f, GrassCost = 1.15f, ClimbCost = 2;
        const int RawLimit = 4096, Lookahead = 24;
        /// <summary>Longest published leg. Keeps the live check from the walker to the next point cheap.</summary>
        public const float MaxLeg = 16;
        /// <summary>Update calls in a row with a wall between the walker and the next point before a replan.</summary>
        public const int BlockedUpdates = 30;

        static readonly int[] Dx = { 1, -1, 0, 0, 1, 1, -1, -1 };
        static readonly int[] Dz = { 0, 0, 1, -1, 1, -1, 1, -1 };

        enum Phase { Idle, Search, Reduce, Done }

        readonly float[] cost = new float[MaxCells], level = new float[MaxCells];
        readonly int[] parent = new int[MaxCells], stamp = new int[MaxCells];
        readonly byte[] closed = new byte[MaxCells];
        readonly int heapLimit;
        readonly int[] heap;
        readonly float[] key;
        readonly Vector2[] raw = new Vector2[RawLimit];
        readonly float[] rawLevel = new float[RawLimit];
        readonly Vector2[] points = new Vector2[MaxPoints];
        readonly Vector2[] crossings;
        readonly int maxExpansions;

        Phase phase;
        WalkModel planner;
        Vector2 origin, start, left, right, centre, axis;
        float spacing, startLevel, best, initial, closest, built, doorLink, nearestH;
        bool leftOpen, rightOpen, partial, escaped;
        Vector2 escape;
        float escapeLevel;
        int blocked, generation, heapCount, width, depth, tier, goal, goalSide, nearest, rawCount, reduceFrom, reduceTo, made, cursor;

        /// <param name="crossings">Mapped crossing points (X east, Y north). Optional.</param>
        public LongWalk(Vector2[] crossings = null, int maxExpansions = DefaultExpansions)
        {
            this.crossings = crossings ?? Array.Empty<Vector2>();
            this.maxExpansions = Math.Max(1, maxExpansions);
            heapLimit = (int)Math.Min(this.maxExpansions*8L, MaxCells*4L) + 16;
            heap = new int[heapLimit];
            key = new float[heapLimit];
        }

        public LongWalkResult Result { get; private set; } = LongWalkResult.NotWalking;
        public int Count { get; private set; }
        public Vector2 this[int i] => (uint)i < (uint)Count ? points[i] : throw new IndexOutOfRangeException();
        public float Length { get; private set; }
        /// <summary>First point from which FootRoute can plan the rest precisely; -1 when none.</summary>
        public int Handover { get; private set; } = -1;
        /// <summary>Lattice spacing of the published route, 0 when none.</summary>
        public float Spacing { get; private set; }
        public int Expanded { get; private set; }
        public int LegTests { get; private set; }
        /// <summary>Coarse lattice points expanded before a fine search started, for reports.</summary>
        public int CoarseExpanded { get; private set; }
        /// <summary>True when the fine lattice ran. Exhausted without it means only the coarse lattice was searched.</summary>
        public bool FineTried { get; private set; }
        public int Side { get; private set; }
        public int Next => cursor;
        public int Version { get; private set; }
        public bool Planning => phase == Phase.Search || phase == Phase.Reduce;
        public float Progress =>
            phase == Phase.Done ? 1 :
            phase == Phase.Search ? .8f * Math.Clamp(1 - closest / Max(initial, 1e-3f), 0, 1) :
            phase == Phase.Reduce ? .8f + .2f * reduceFrom / Max(1, rawCount - 1) : 0;

        public int CopyTo(Vector2[] target)
        {
            int n = Math.Min(Count, target?.Length ?? 0);
            Array.Copy(points, target ?? Array.Empty<Vector2>(), n);
            return n;
        }

        public void Clear()
        {
            Count = made = cursor = Side = Expanded = LegTests = CoarseExpanded = blocked = 0;
            FineTried = false;
            Length = built = Spacing = 0;
            Handover = -1;
            phase = Phase.Idle;
            planner = null;
            Result = LongWalkResult.NotWalking;
        }

        public void Cancel()
        {
            bool was = Planning;
            Clear();
            if (was) Result = LongWalkResult.Cancelled;
        }

        /// <summary>
        /// True when FootRoute.Begin would accept a walker at <paramref name="at"/>
        /// for this parked car: within its range and its lattice window.
        /// Mirrors FootRoute.Begin; constant time.
        /// </summary>
        public static bool DirectFits(Vector2 at, Vector2 centre, Vector2 left, Vector2 right)
        {
            if (Vector2.Distance(at, centre) > FootRoute.MaxRange) return false;
            Vector2 low = Vector2.Min(at, Vector2.Min(left, right)) - new Vector2(FootRoute.Margin);
            Vector2 high = Vector2.Max(at, Vector2.Max(left, right)) + new Vector2(FootRoute.Margin);
            long w = (long)Ceiling((high.X - low.X) / FootRoute.Spacing) + 1;
            long d = (long)Ceiling((high.Y - low.Y) / FootRoute.Spacing) + 1;
            return w*d <= FootRoute.MaxCells;
        }

        public static bool DirectFits(WalkModel walker) =>
            walker != null && walker.Active &&
            DirectFits(walker.Position, walker.ParkedCentre, walker.DoorLanding(-1), walker.DoorLanding(1));

        public LongWalkResult Plan(WalkModel walker)
        {
            if (Begin(walker) != LongWalkResult.Running) return Result;
            while (Step(int.MaxValue) == LongWalkResult.Running) { }
            return Result;
        }

        public LongWalkResult Begin(WalkModel walker)
        {
            Clear();
            ++Version;
            if (walker == null || !walker.Active) return Result;
            start = walker.Position;
            centre = walker.ParkedCentre;
            axis = walker.ParkedRight;
            left = walker.DoorLanding(-1);
            right = walker.DoorLanding(1);
            if (DirectFits(start, centre, left, right)) return Result = LongWalkResult.Direct;
            leftOpen = walker.DoorPassage(-1);
            rightOpen = walker.DoorPassage(1);
            LegTests += 2;
            if (!leftOpen && !rightOpen) return Finish(LongWalkResult.NoDoor);
            startLevel = walker.GroundY;
            planner = walker;
            initial = closest = Heuristic(start);
            partial = false;
            return Tier(0, walker);
        }

        // Start the search at one lattice spacing. Tier 0 is coarse, 1 fine.
        LongWalkResult Tier(int t, WalkModel walker)
        {
            tier = t;
            spacing = t == 0 ? Coarse : Fine;
            doorLink = Max(4, spacing*1.25f);
            // The coarse lattice covers the whole district: a walk between
            // two ends of the drive can need a detour far to one side. The
            // fine lattice keeps a margin around both ends.
            Vector2 low = t == 0 ? new Vector2(FreeDriveMap.West, FreeDriveMap.South)
                                 : Vector2.Min(start, Vector2.Min(left, right)) - new Vector2(Margin);
            Vector2 high = t == 0 ? new Vector2(FreeDriveMap.East, FreeDriveMap.North)
                                  : Vector2.Max(start, Vector2.Max(left, right)) + new Vector2(Margin);
            low = Vector2.Max(low, new Vector2(FreeDriveMap.West, FreeDriveMap.South));
            high = Vector2.Min(high, new Vector2(FreeDriveMap.East, FreeDriveMap.North));
            width = (int)Ceiling((high.X - low.X) / spacing) + 1;
            depth = (int)Ceiling((high.Y - low.Y) / spacing) + 1;
            // A fine lattice over a long walk is too large: the coarse result stands.
            if ((long)width*depth > MaxCells) return Finish(t == 0 ? LongWalkResult.OverBudget : LongWalkResult.Exhausted);
            origin = low;
            if (++generation == int.MaxValue) { Array.Clear(stamp, 0, MaxCells); generation = 1; }
            heapCount = 0;
            nearest = -1;
            nearestH = float.PositiveInfinity;
            FineTried |= t == 1;
            goal = -1;
            best = float.PositiveInfinity;
            int sx = (int)Round((start.X - origin.X) / spacing), sz = (int)Round((start.Y - origin.Y) / spacing);
            for (int dz = -1; dz <= 1; ++dz)
            for (int dx = -1; dx <= 1; ++dx)
            {
                int x = sx + dx, z = sz + dz;
                if (x < 0 || z < 0 || x >= width || z >= depth) continue;
                int i = Index(x, z);
                float h = startLevel;
                if (!Leg(walker, start, At(i), ref h)) continue;
                Touch(i);
                float c = Vector2.Distance(start, At(i));
                if (c < cost[i]) { cost[i] = c; level[i] = h; parent[i] = -2; Push(i, c + Greed*Heuristic(At(i))); }
            }
            // Pressed into a recess, a walker can reach no lattice point in a
            // straight leg. Step out first along one short open leg.
            escaped = false;
            for (int k = 0; k < 16 && heapCount == 0; ++k)
            {
                float a = k * (PI / 8), r = k < 8 ? .6f : 1.2f;
                Vector2 e = start + new Vector2(Cos(a), Sin(a)) * r;
                float he = startLevel;
                if (!Leg(walker, start, e, ref he)) continue;
                int ex = (int)Round((e.X - origin.X) / spacing), ez = (int)Round((e.Y - origin.Y) / spacing);
                for (int dz = -1; dz <= 1; ++dz)
                for (int dx = -1; dx <= 1; ++dx)
                {
                    int x = ex + dx, z = ez + dz;
                    if (x < 0 || z < 0 || x >= width || z >= depth) continue;
                    int i = Index(x, z);
                    float h = he;
                    if (!Leg(walker, e, At(i), ref h)) continue;
                    Touch(i);
                    float c = r + Vector2.Distance(e, At(i));
                    if (c < cost[i]) { cost[i] = c; level[i] = h; parent[i] = -2; Push(i, c + Greed*Heuristic(At(i))); }
                }
                if (heapCount > 0) { escaped = true; escape = e; escapeLevel = he; }
            }
            if (heapCount == 0)
                return t == 0 ? Tier(1, walker) : Finish(LongWalkResult.StartBlocked);
            phase = Phase.Search;
            return Result = LongWalkResult.Running;
        }

        public LongWalkResult Step(int budget)
        {
            if (!Planning) return Result;
            budget = Math.Max(1, budget);
            long limit = (long)LegTests + budget;
            if (phase == Phase.Search && !Search(limit, Math.Min(heapLimit, 2L*budget))) return Result;
            if (phase == Phase.Reduce) Reduce(limit);
            return Result;
        }

        /// <summary>
        /// Per-frame driver: plans when there is no plan, restarts after a
        /// move or a car change, drops a route the walker strayed from.
        /// Returns true when the shown points changed.
        /// </summary>
        public bool Update(WalkModel walker, int budget)
        {
            int version = Version, shown = Count;
            if (walker == null || !walker.Active)
            {
                if (Result != LongWalkResult.NotWalking || Count > 0) Clear();
                return shown > 0;
            }
            bool carMoved = walker.ParkedCentre != centre || walker.ParkedRight != axis;
            float moved = Vector2.Distance(walker.Position, start);
            if (Planning) { if (carMoved || moved > RestartDistance) Begin(walker); }
            else if (phase == Phase.Done)
            {
                // A push from a resident or a cut corner can leave a wall
                // between the walker and the next point. Replan if it stays.
                blocked = Count > 1 && !Reachable(walker) ? blocked + 1 : 0;
                // A partial path is a stage: plan again from its end.
                bool arrived = Result == LongWalkResult.Partial && Vector2.Distance(walker.Position, points[Count-1]) < 4;
                if (carMoved || arrived || Stray(walker.Position) > StrayDistance || blocked >= BlockedUpdates) Begin(walker);
            }
            else if (Result == LongWalkResult.NotWalking || Result == LongWalkResult.Cancelled || carMoved ||
                     moved > RetryDistance) Begin(walker); // Failed or Direct: try again after a step.
            Step(budget);
            return Version != version ? shown > 0 || Count > 0 : Count != shown;
        }

        public int Track(Vector2 at, float reached = 2f)
        {
            if (Count == 0) return -1;
            cursor = Math.Max(cursor, 1);
            while (cursor < Count - 1)
            {
                Vector2 a = points[cursor - 1], b = points[cursor], leg = b - a;
                float t = Vector2.Dot(at - a, leg) / Max(1e-6f, leg.LengthSquared());
                if (Vector2.Distance(at, b) > reached && t < 1) break;
                ++cursor;
            }
            return Math.Min(cursor, Count - 1);
        }

        bool Reachable(WalkModel walker)
        {
            float h = walker.GroundY;
            // The caller's Track keeps the cursor; do not move it here.
            return walker.Walkable(walker.Position, points[Math.Clamp(cursor, 1, Count - 1)], ref h);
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

        LongWalkResult Finish(LongWalkResult result)
        {
            if (result != LongWalkResult.Staged && result != LongWalkResult.Partial)
            { Count = made = 0; Length = 0; Side = 0; Handover = -1; Spacing = 0; }
            phase = result == LongWalkResult.Staged || result == LongWalkResult.Partial ? Phase.Done : Phase.Idle;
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
                if (closed[i] != 0) continue;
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
                    if (cost[i] + d < best) { best = cost[i] + d; goal = i; goalSide = s; }
                }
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
                    float h = level[i];
                    if (!Leg(walker, p, q, ref h)) continue;
                    float c = cost[i] + step*Weight(walker, p, q) + ClimbCost*Abs(h - level[i]);
                    if (c >= cost[j]) continue;
                    cost[j] = c;
                    level[j] = h;
                    parent[j] = i;
                    if (heapCount < heapLimit) Push(j, c + Greed*Heuristic(q));
                }
            }
            if (goal >= 0) return Collect(goal, true);
            if (!outOfBudget)
            {
                // Every reachable lattice point was tried. A gap narrower than
                // the coarse step can still exist, so retry on the fine lattice.
                if (tier == 0) { CoarseExpanded = Expanded; Expanded = 0; Tier(1, walker); return false; }
                Finish(LongWalkResult.Exhausted);
                return true;
            }
            // Out of budget: lead to the walkable place closest to the car, if that helps.
            if (nearest >= 0 && Heuristic(At(nearest)) <= initial - PartialGain) return Collect(nearest, false);
            Finish(LongWalkResult.OverBudget);
            return true;
        }

        bool Collect(int end, bool toDoor)
        {
            int n = 0;
            for (int i = end; i >= 0 && n < RawLimit - 3; i = parent[i]) ++n;
            if (n >= RawLimit - 3) { Finish(LongWalkResult.OverBudget); return true; }
            partial = !toDoor;
            int lead = escaped ? 2 : 1;
            rawCount = n + lead + (toDoor ? 1 : 0);
            raw[0] = start; rawLevel[0] = startLevel;
            if (escaped) { raw[1] = escape; rawLevel[1] = escapeLevel; }
            for (int i = end, k = n + lead - 1; i >= 0; i = parent[i], --k) { raw[k] = At(i); rawLevel[k] = level[i]; }
            if (toDoor)
            {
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
                if (made >= points.Length) { Finish(LongWalkResult.OverBudget); return; }
                built += Vector2.Distance(raw[reduceFrom], raw[pick]);
                points[made++] = raw[pick];
                reduceFrom = pick;
                reduceTo = Math.Min(rawCount - 1, reduceFrom + Lookahead);
            }
            Count = made;
            Length = built;
            Spacing = spacing;
            Side = partial ? 0 : goalSide == 0 ? -1 : 1;
            Handover = -1;
            for (int i = 0; i < Count; ++i)
                if (DirectFits(points[i], centre, left, right)) { Handover = i; break; }
            Finish(partial ? LongWalkResult.Partial : LongWalkResult.Staged);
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
            return true;
        }

        void Push(int i, float f)
        {
            int c = heapCount++;
            while (c > 0)
            {
                int p = (c - 1) >> 1;
                if (key[p] <= f) break;
                heap[c] = heap[p]; key[c] = key[p]; c = p;
            }
            heap[c] = i; key[c] = f;
        }

        int Pop(out float f)
        {
            int top = heap[0];
            f = key[0];
            int last = heap[--heapCount];
            float lk = key[heapCount];
            int c = 0;
            while (true)
            {
                int l = 2*c + 1;
                if (l >= heapCount) break;
                int r = l + 1;
                int m = r < heapCount && key[r] < key[l] ? r : l;
                if (key[m] >= lk) break;
                heap[c] = heap[m]; key[c] = key[m]; c = m;
            }
            heap[c] = last; key[c] = lk;
            return top;
        }
    }
}
