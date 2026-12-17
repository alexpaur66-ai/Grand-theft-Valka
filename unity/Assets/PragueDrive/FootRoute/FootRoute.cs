using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    public enum FootRouteResult { Found, NotWalking, StartBlocked, TooFar, OverBudget, Unreachable }

    /// <summary>
    /// Short-range walking directions from the player on foot to a door of the
    /// parked GT. A bounded A* search on a 0.9 m lattice tests every leg with
    /// the walker's own footing, step, grade and body sweep, then removes
    /// corners only where the straight leg and two side-offset legs are clear.
    /// All buffers are allocated once. Plan never moves the walker or the car.
    /// </summary>
    public sealed class FootRoute
    {
        public const float Spacing = .9f, MaxRange = 320, Margin = 40, Clearance = .2f;
        public const int MaxCells = 360*360, MaxExpansions = 60000, MaxPoints = 192;
        const int RawLimit = 4096, HeapLimit = MaxExpansions*8 + 16, Lookahead = 40;
        // Prefer footways. Crossing a road is allowed but costs a third more.
        const float RoadCost = 1.35f, GrassCost = 1.15f, ClimbCost = 2;

        static readonly int[] Dx = { 1, -1, 0, 0, 1, 1, -1, -1 };
        static readonly int[] Dz = { 0, 0, 1, -1, 1, -1, 1, -1 };

        readonly float[] cost = new float[MaxCells], level = new float[MaxCells];
        readonly int[] parent = new int[MaxCells], stamp = new int[MaxCells];
        readonly byte[] closed = new byte[MaxCells];
        readonly int[] heap = new int[HeapLimit];
        readonly float[] key = new float[HeapLimit];
        readonly Vector2[] raw = new Vector2[RawLimit];
        readonly float[] rawLevel = new float[RawLimit];
        readonly Vector2[] points = new Vector2[MaxPoints];
        int generation, heapCount, width, depth, cursor;
        Vector2 origin;

        public FootRouteResult Result { get; private set; } = FootRouteResult.NotWalking;
        /// <summary>Points from the walker to the chosen door landing.</summary>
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

        /// <summary>Copy the direction points for the map without allocating.</summary>
        public int CopyTo(Vector2[] target)
        {
            int n = Math.Min(Count, target?.Length ?? 0);
            Array.Copy(points, target ?? Array.Empty<Vector2>(), n);
            return n;
        }

        public void Clear()
        {
            Count = 0;
            Length = 0;
            Side = cursor = Expanded = LegTests = 0;
            Result = FootRouteResult.NotWalking;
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

        public FootRouteResult Plan(WalkModel walker)
        {
            Clear();
            if (walker == null || !walker.Active) return Result;
            if (++generation == int.MaxValue) { Array.Clear(stamp, 0, MaxCells); generation = 1; }
            Vector2 start = walker.Position;
            Vector2 left = walker.DoorLanding(-1), right = walker.DoorLanding(1);
            if (Vector2.Distance(start, walker.ParkedCentre) > MaxRange) return Result = FootRouteResult.TooFar;

            // A window around both ends. Detours beyond the margin are out of scope.
            Vector2 low = Vector2.Min(start, Vector2.Min(left, right)) - new Vector2(Margin);
            Vector2 high = Vector2.Max(start, Vector2.Max(left, right)) + new Vector2(Margin);
            width = (int)Ceiling((high.X - low.X) / Spacing) + 1;
            depth = (int)Ceiling((high.Y - low.Y) / Spacing) + 1;
            if ((long)width*depth > MaxCells) return Result = FootRouteResult.TooFar;
            origin = low;

            float startLevel = walker.GroundY;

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
                if (c < cost[i]) { cost[i] = c; level[i] = h; parent[i] = -2; Push(i, c + Heuristic(At(i), left, right)); }
            }
            if (heapCount == 0) return Result = FootRouteResult.StartBlocked;

            int goal = -1, goalSide = 0;
            float best = float.PositiveInfinity;
            while (heapCount > 0)
            {
                int i = Pop(out float f);
                if (closed[i] != 0) continue;
                if (f >= best) break;
                closed[i] = 1;
                if (++Expanded > MaxExpansions) return Result = FootRouteResult.OverBudget;
                Vector2 p = At(i);
                // Finish at a door landing once the last leg is walkable.
                for (int s = 0; s < 2; ++s)
                {
                    Vector2 door = s == 0 ? left : right;
                    float d = Vector2.Distance(p, door);
                    if (d > Spacing*1.5f) continue;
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
                    if (heapCount < HeapLimit) Push(j, c + Heuristic(q, left, right));
                }
            }
            if (goal < 0) return Result = FootRouteResult.Unreachable;

            // Collect the lattice route start → goal.
            int n = 0;
            for (int i = goal; i >= 0 && n < RawLimit - 2; i = parent[i]) ++n;
            if (n >= RawLimit - 2) return Result = FootRouteResult.OverBudget;
            int count = n + 2;
            raw[0] = start; rawLevel[0] = startLevel;
            raw[count-1] = goalSide == 0 ? left : right; rawLevel[count-1] = walker.LevelAt(raw[count-1]);
            for (int i = goal, k = n; i >= 0; i = parent[i], --k) { raw[k] = At(i); rawLevel[k] = level[i]; }
            Reduce(walker, count);
            Side = goalSide == 0 ? -1 : 1;
            return Result = FootRouteResult.Found;
        }

        static float Heuristic(Vector2 p, Vector2 a, Vector2 b) => Min(Vector2.Distance(p, a), Vector2.Distance(p, b));

        static float Weight(DriveSurfaceKind kind) =>
            kind == DriveSurfaceKind.Asphalt || kind == DriveSurfaceKind.Cobble ? RoadCost :
            kind == DriveSurfaceKind.Grass ? GrassCost : 1;

        // Keep a corner only where the body would graze a wall or a step
        // edge on the shortcut, testing the centre line and both shoulders.
        void Reduce(WalkModel walker, int count)
        {
            int i = 0;
            points[0] = raw[0];
            Count = 1;
            while (i < count - 1 && Count < MaxPoints)
            {
                int pick = i + 1;
                for (int j = Math.Min(count - 1, i + Lookahead); j > i + 1; --j)
                    if (Clear(walker, i, j)) { pick = j; break; }
                Length += Vector2.Distance(raw[i], raw[pick]);
                points[Count++] = raw[pick];
                i = pick;
            }
            if (i != count - 1) Result = FootRouteResult.OverBudget;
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
