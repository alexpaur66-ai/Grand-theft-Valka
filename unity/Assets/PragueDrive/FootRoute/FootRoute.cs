using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    public enum FootRouteResult { Found, NotWalking, StartBlocked, TooFar, OverBudget, Unreachable, Running, Cancelled }

    /// <summary>
    /// Short-range walking directions from the player on foot to a door of the
    /// parked car. A bounded A* search on a 0.9 m lattice tests every leg with
    /// the walker's own footing, step, grade and body sweep, then removes
    /// corners only where the straight leg and two side-offset legs are clear.
    /// A door landing is a goal only when the walker could also get in from
    /// it: the door-to-landing passage must be open, as for WalkModel.TryEnter.
    /// All buffers are allocated once. Planning never moves the walker or the car.
    ///
    /// Plan runs to completion. For the map, Begin and then Step (or Update)
    /// with a leg-test budget each frame: the search and the corner reduction
    /// both pause and resume between legs, so no frame pays for the whole plan.
    /// Points are published only when a plan completes, for the walker and
    /// car pose it started from.
    /// </summary>
    public sealed class FootRoute
    {
        public const float Spacing = .9f, MaxRange = 320, Margin = 40, Clearance = .2f;
        public const int MaxCells = 360*360, MaxExpansions = 60000, DefaultMaxPoints = 192;
        /// <summary>Restart a plan in progress when the walker has moved this far from its start.</summary>
        public const float RestartDistance = 1f;
        /// <summary>Restart a finished plan when the walker is this far from every leg of it.</summary>
        public const float StrayDistance = 6f;
        const float OnPoint = .2f;
        const int RawLimit = 4096, HeapLimit = MaxExpansions*8 + 16, Lookahead = 40;
        // A narrow aisle beside a parked car can fit the swept body but miss
        // the grid centres. Link to the door only after a full sweep of the leg.
        const float DoorLink = 4f;
        // Prefer footways. Crossing a road is allowed but costs a third more.
        const float RoadCost = 1.35f, GrassCost = 1.15f, ClimbCost = 2;

        static readonly int[] Dx = { 1, -1, 0, 0, 1, 1, -1, -1 };
        static readonly int[] Dz = { 0, 0, 1, -1, 1, -1, 1, -1 };

        enum Phase { Idle, Search, Reduce, Done }

        readonly float[] cost = new float[MaxCells], level = new float[MaxCells];
        readonly int[] parent = new int[MaxCells], stamp = new int[MaxCells];
        readonly byte[] closed = new byte[MaxCells];
        readonly int[] heap = new int[HeapLimit];
        readonly float[] key = new float[HeapLimit];
        readonly Vector2[] raw = new Vector2[RawLimit];
        readonly float[] rawLevel = new float[RawLimit];
        readonly Vector2[] points;
        int generation, heapCount, width, depth, cursor, detour = -1;
        Vector2 origin, detourFrom;

        // The plan in progress.
        Phase phase;
        WalkModel planner;
        Vector2 start, left, right, centre, axis;
        float startLevel, best, initial, closest, built;
        bool leftOpen, rightOpen;
        int goal, goalSide, rawCount, reduceFrom, reduceTo, made;

        public FootRoute(int maxPoints = DefaultMaxPoints)
        {
            if (maxPoints < 2) throw new ArgumentOutOfRangeException(nameof(maxPoints));
            points = new Vector2[maxPoints];
        }

        public int MaxPoints => points.Length;
        public FootRouteResult Result { get; private set; } = FootRouteResult.NotWalking;
        /// <summary>Points from the walker to the chosen door landing. Zero unless Result is Found.</summary>
        public int Count { get; private set; }
        public Vector2 this[int i] => (uint)i < (uint)Count ? points[i] : throw new IndexOutOfRangeException();
        /// <summary>Walked length of the corner-reduced route in metres.</summary>
        public float Length { get; private set; }
        public int Expanded { get; private set; }
        public int LegTests { get; private set; }
        /// <summary>-1 driver's side, +1 passenger's side, 0 when no route.</summary>
        public int Side { get; private set; }
        /// <summary>The next point to show while walking, from Track.</summary>
        public int Next => cursor;
        /// <summary>True while a plan has started and not finished.</summary>
        public bool Planning => phase == Phase.Search || phase == Phase.Reduce;
        /// <summary>Plans started, including restarts. A new number means older points are gone.</summary>
        public int Version { get; private set; }
        /// <summary>
        /// Rough share of the work done, 0 to 1, in constant time. The search
        /// counts as the first 80 % by how close it has come to a door; the
        /// corner reduction as the rest by its position along the route.
        /// </summary>
        public float Progress =>
            phase == Phase.Done ? 1 :
            phase == Phase.Search ? .8f * Math.Clamp(1 - closest / Max(initial, 1e-3f), 0, 1) :
            phase == Phase.Reduce ? .8f + .2f * reduceFrom / Max(1, rawCount - 1) : 0;

        /// <summary>Copy the direction points for the map without allocating.</summary>
        public int CopyTo(Vector2[] target)
        {
            int n = Math.Min(Count, target?.Length ?? 0);
            Array.Copy(points, target ?? Array.Empty<Vector2>(), n);
            return n;
        }

        public void Clear()
        {
            Count = made = 0;
            Length = built = 0;
            Side = cursor = Expanded = LegTests = Detours = 0;
            detour = -1;
            phase = Phase.Idle;
            planner = null;
            Result = FootRouteResult.NotWalking;
        }

        /// <summary>Stop the plan in progress and drop any points.</summary>
        public void Cancel()
        {
            bool was = Planning;
            Clear();
            if (was) Result = FootRouteResult.Cancelled;
        }

        int Index(int x, int z) => z*width + x;
        Vector2 At(int i) => origin + new Vector2(i % width, i / width) * Spacing;

        void Touch(int i)
        {
            if (stamp[i] == generation) return;
            stamp[i] = generation;
            cost[i] = float.PositiveInfinity;
            parent[i] = -1;
            closed[i] = 0;
        }

        bool Leg(WalkModel walker, Vector2 a, Vector2 b, ref float h)
        {
            ++LegTests;
            return walker.Walkable(a, b, ref h);
        }

        FootRouteResult Finish(FootRouteResult result)
        {
            if (result != FootRouteResult.Found) { Count = made = 0; Length = 0; Side = 0; }
            phase = result == FootRouteResult.Found ? Phase.Done : Phase.Idle;
            planner = null;
            return Result = result;
        }

        /// <summary>Plan the whole route synchronously. Long routes can take several seconds.</summary>
        public FootRouteResult Plan(WalkModel walker)
        {
            if (Begin(walker) != FootRouteResult.Running) return Result;
            while (Step(int.MaxValue) == FootRouteResult.Running) { }
            return Result;
        }

        /// <summary>
        /// Start a plan from the walker's current place. Constant work apart
        /// from up to 11 leg tests. Returns Running, or a failure at once.
        /// </summary>
        public FootRouteResult Begin(WalkModel walker)
        {
            Clear();
            ++Version;
            if (walker == null || !walker.Active) return Result;
            if (++generation == int.MaxValue) { Array.Clear(stamp, 0, MaxCells); generation = 1; }
            start = walker.Position;
            centre = walker.ParkedCentre;
            axis = walker.ParkedRight;
            left = walker.DoorLanding(-1);
            right = walker.DoorLanding(1);
            if (Vector2.Distance(start, centre) > MaxRange) return Finish(FootRouteResult.TooFar);
            // Only a landing the walker can get in from is a goal.
            leftOpen = walker.DoorPassage(-1);
            rightOpen = walker.DoorPassage(1);
            LegTests += 2;
            if (!leftOpen && !rightOpen) return Finish(FootRouteResult.Unreachable);

            // A window around both ends. Detours beyond the margin are out of scope.
            Vector2 low = Vector2.Min(start, Vector2.Min(left, right)) - new Vector2(Margin);
            Vector2 high = Vector2.Max(start, Vector2.Max(left, right)) + new Vector2(Margin);
            width = (int)Ceiling((high.X - low.X) / Spacing) + 1;
            depth = (int)Ceiling((high.Y - low.Y) / Spacing) + 1;
            if ((long)width*depth > MaxCells) return Finish(FootRouteResult.TooFar);
            origin = low;
            startLevel = walker.GroundY;

            // Seed with the lattice points the walker can step to directly.
            heapCount = 0;
            int sx = (int)Round((start.X - origin.X) / Spacing), sz = (int)Round((start.Y - origin.Y) / Spacing);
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
                if (c < cost[i]) { cost[i] = c; level[i] = h; parent[i] = -2; Push(i, c + Heuristic(At(i))); }
            }
            if (heapCount == 0) return Finish(FootRouteResult.StartBlocked);
            goal = -1;
            goalSide = 0;
            best = float.PositiveInfinity;
            initial = closest = Heuristic(start);
            planner = walker;
            phase = Phase.Search;
            return Result = FootRouteResult.Running;
        }

        /// <summary>
        /// Continue the plan for about <paramref name="budget"/> leg tests
        /// (one expanded point can add up to ten). Returns Running until done.
        /// Allocates nothing. The walker and car must not have moved since
        /// Begin; Update checks that for you.
        /// </summary>
        public FootRouteResult Step(int budget)
        {
            if (!Planning) return Result;
            budget = Math.Max(1, budget);
            long limit = (long)LegTests + budget;
            // Obsolete heap entries can be discarded without testing a leg.
            // They still count as work in a frame slice.
            if (phase == Phase.Search && !Search(limit, Math.Min(HeapLimit, 2L * budget))) return Result;
            if (phase == Phase.Reduce) Reduce(limit);
            return Result;
        }

        /// <summary>
        /// Per-frame driver for the map. Starts a plan when there is none,
        /// restarts it when the walker moved or the car changed pose, drops a
        /// finished route that the walker has strayed from, then steps.
        /// Returns true when the shown points changed (new route or none).
        /// </summary>
        public bool Update(WalkModel walker, int budget)
        {
            int version = Version;
            int shown = Count;
            if (walker == null || !walker.Active)
            {
                if (Result != FootRouteResult.NotWalking || Count > 0) Clear();
                return shown > 0;
            }
            bool carMoved = walker.ParkedCentre != centre || walker.ParkedRight != axis;
            if (Planning)
            {
                if (carMoved || Vector2.Distance(walker.Position, start) > RestartDistance) Begin(walker);
            }
            else if (phase == Phase.Done)
            {
                if (carMoved || Stray(walker.Position) > StrayDistance) Begin(walker);
            }
            else if (Result == FootRouteResult.NotWalking || Result == FootRouteResult.Cancelled ||
                     carMoved || Vector2.Distance(walker.Position, start) > RestartDistance)
                Begin(walker); // No plan yet, or a failed one: try again only after a move.
            Step(budget);
            return Version != version ? shown > 0 || Count > 0 : Count != shown;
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

        // Returns true when the search has finished, successfully or not.
        bool Search(long limit, long popsLeft)
        {
            var walker = planner;
            while (heapCount > 0)
            {
                if (LegTests >= limit || popsLeft-- <= 0) return false;
                int i = Pop(out float f);
                if (closed[i] != 0) continue;
                if (f >= best) break;
                closed[i] = 1;
                if (++Expanded > MaxExpansions) { Finish(FootRouteResult.OverBudget); return true; }
                Vector2 p = At(i);
                closest = Min(closest, Heuristic(p));
                // Finish at a door landing once the last leg is walkable.
                for (int s = 0; s < 2; ++s)
                {
                    if (!(s == 0 ? leftOpen : rightOpen)) continue;
                    Vector2 door = s == 0 ? left : right;
                    float d = Vector2.Distance(p, door);
                    if (d > DoorLink) continue;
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
                    float step = k < 4 ? Spacing : Spacing*1.41421356f;
                    if (cost[i] + step >= cost[j]) continue;
                    float h = level[i];
                    if (!Leg(walker, p, q, ref h)) continue;
                    float c = cost[i] + step*Weight(walker.KindAt(q)) + ClimbCost*Abs(h - level[i]);
                    if (c >= cost[j]) continue;
                    cost[j] = c;
                    level[j] = h;
                    parent[j] = i;
                    if (heapCount < HeapLimit) Push(j, c + Heuristic(q));
                }
            }
            if (goal < 0) { Finish(FootRouteResult.Unreachable); return true; }

            // Collect the lattice route start → goal (at most 4 096 cheap steps).
            int n = 0;
            for (int i = goal; i >= 0 && n < RawLimit - 2; i = parent[i]) ++n;
            if (n >= RawLimit - 2) { Finish(FootRouteResult.OverBudget); return true; }
            rawCount = n + 2;
            raw[0] = start; rawLevel[0] = startLevel;
            raw[rawCount-1] = goalSide == 0 ? left : right; rawLevel[rawCount-1] = walker.LevelAt(raw[rawCount-1]);
            for (int i = goal, k = n; i >= 0; i = parent[i], --k) { raw[k] = At(i); rawLevel[k] = level[i]; }
            points[0] = raw[0];
            made = 1;
            built = 0;
            reduceFrom = 0;
            reduceTo = Math.Min(rawCount - 1, Lookahead);
            phase = Phase.Reduce;
            return true;
        }

        float Heuristic(Vector2 p) =>
            Min(leftOpen ? Vector2.Distance(p, left) : float.PositiveInfinity,
                rightOpen ? Vector2.Distance(p, right) : float.PositiveInfinity);

        static float Weight(DriveSurfaceKind kind) =>
            kind == DriveSurfaceKind.Asphalt || kind == DriveSurfaceKind.Cobble ? RoadCost :
            kind == DriveSurfaceKind.Grass ? GrassCost : 1;

        // Keep a corner only where the body would graze a wall or a step
        // edge on the shortcut, testing the centre line and both shoulders.
        // Resumable: (reduceFrom, reduceTo) is the next shortcut to test.
        void Reduce(long limit)
        {
            var walker = planner;
            while (reduceFrom < rawCount - 1)
            {
                int pick = -1;
                while (reduceTo > reduceFrom + 1)
                {
                    if (LegTests >= limit) return;
                    if (Clear(walker, reduceFrom, reduceTo)) { pick = reduceTo; break; }
                    --reduceTo;
                }
                if (pick < 0) pick = reduceFrom + 1;
                if (made >= points.Length) { Finish(FootRouteResult.OverBudget); return; }
                built += Vector2.Distance(raw[reduceFrom], raw[pick]);
                points[made++] = raw[pick];
                reduceFrom = pick;
                reduceTo = Math.Min(rawCount - 1, reduceFrom + Lookahead);
            }
            Count = made;
            Length = built;
            Side = goalSide == 0 ? -1 : 1;
            Finish(FootRouteResult.Found);
        }

        /// <summary>
        /// The first route point whose leg, from the walker onward, a live
        /// actor (traffic, tram or resident) now crosses, looking at most
        /// <paramref name="ahead"/> metres along the route; -1 when clear or
        /// with no route. Call before unpausing to warn about a blocked start.
        /// Bounded by the route length and the live actor count; allocates nothing.
        /// </summary>
        public int LiveObstruction(WalkModel walker, float ahead = 25)
        {
            if (Count < 2 || walker == null || !walker.Active) return -1;
            Vector2 at = walker.Position;
            float run = 0;
            for (int i = Math.Max(1, cursor); i < Count && run < ahead; ++i)
            {
                Vector2 to = points[i];
                float l = Vector2.Distance(at, to);
                if (l > ahead - run) to = at + (to - at) * ((ahead - run) / l);
                if (!walker.LiveClear(at, to)) return i;
                run += l;
                at = points[i];
            }
            return -1;
        }

        bool Clear(WalkModel walker, int a, int b)
        {
            Vector2 leg = raw[b] - raw[a];
            float l = leg.Length();
            if (l < 1e-4f) return true;
            Vector2 side = new Vector2(-leg.Y, leg.X) * (Clearance / l);
            float h = rawLevel[a];
            if (!Leg(walker, raw[a], raw[b], ref h)) return false;
            // Shoulders are a margin, not a landing, so the endpoints stay exact.
            for (int s = -1; s <= 1; s += 2)
            {
                float g = rawLevel[a];
                Vector2 o = side * s;
                if (!Leg(walker, raw[a] + o*.5f, raw[b] + o*.5f, ref g) &&
                    !Leg(walker, raw[a] + o, raw[b] + o, ref g)) return false;
            }
            return true;
        }

        /// <summary>
        /// Advance the hint past points the walker has reached or passed.
        /// Returns the next point to show. Never steers the player.
        /// </summary>
        public int Track(Vector2 at, float reached = 1.2f)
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

        /// <summary>
        /// Advance the hint for a walker on the street. A point within
        /// <paramref name="reached"/> is passed early only when the walker can
        /// walk straight on to the point after it; otherwise the hint holds
        /// until the walker has passed the point or stands on it. This keeps
        /// a corner on screen until the walker is round it. Never steers the player.
        /// </summary>
        public int Track(WalkModel walker, float reached = 1.2f)
        {
            if (Count == 0) return -1;
            if (walker == null || !walker.Active) return Math.Clamp(cursor, 1, Count - 1);
            Vector2 at = walker.Position;
            cursor = Math.Max(cursor, 1);
            while (cursor < Count - 1)
            {
                // A detour's leg starts where the walker stood when it was shown.
                Vector2 a = cursor == detour ? detourFrom : points[cursor - 1], b = points[cursor], leg = b - a;
                float t = Vector2.Dot(at - a, leg) / Max(1e-6f, leg.LengthSquared());
                float d = Vector2.Distance(at, b);
                if (t < 1 && d > OnPoint)
                {
                    // A detour leads round something the walker could not
                    // pass, so it is shown until it is reached.
                    if (d > reached || cursor == detour) break;
                    float h = walker.GroundY;
                    if (!walker.Walkable(at, points[cursor + 1], ref h)) break;
                }
                ++cursor;
            }
            return Math.Min(cursor, Count - 1);
        }

        /// <summary>Times the guide led round a blocker: a point put before the next one, or a point skipped.</summary>
        public int Detours { get; private set; }

        /// <summary>
        /// Show <paramref name="via"/> before the next point, as a leg from
        /// the walker's place <paramref name="from"/>, or move a detour shown
        /// now and not yet reached. The rest of the
        /// route is kept, so this is not a new plan and Version is unchanged.
        /// False when there is no route to extend or the buffer is full.
        /// </summary>
        public bool Detour(Vector2 from, Vector2 via)
        {
            if (phase != Phase.Done || Count < 2) return false;
            cursor = Math.Clamp(cursor, 1, Count - 1);
            // A detour the walker has not reached yet is replaced, so a
            // walker who stays blocked never grows the route.
            if (cursor != detour)
            {
                if (Count >= points.Length) return false;
                Array.Copy(points, cursor, points, cursor + 1, Count - cursor);
                ++Count;
            }
            points[cursor] = via;
            detour = cursor;
            detourFrom = from;
            ++Detours;
            return true;
        }

        /// <summary>Show the point after the next one. False at the last point.</summary>
        public bool Skip()
        {
            if (phase != Phase.Done || cursor < 1 || cursor >= Count - 1) return false;
            ++cursor;
            ++Detours;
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
