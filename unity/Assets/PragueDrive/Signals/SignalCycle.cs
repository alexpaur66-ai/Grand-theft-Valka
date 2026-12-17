using System;
using System.Collections.Generic;

// Task 188: a small Unity-independent, deterministic controller for one
// signalled junction. It knows signal groups (vehicle heads and walking
// crossings), the pairs that may never show go at the same time, and a fixed
// list of stages. Times run on an exact timeline: every change happens at
// a scheduled clock value that does not depend on the frame rate.
//
// See unity/Checks/SignalCycles/README.md for runtime use and checks.
namespace PragueDrive.Signals
{
    public enum Aspect { Red, RedAmber, Green, Amber }
    public enum WalkAspect { DontWalk, Walk, Clearing }
    public enum CyclePhase { Off, Startup, Green, Clear, AllRed, Prepare }

    /// <summary>A mapped highway=traffic_signals node, read as one vehicle head.</summary>
    public sealed class SignalHead
    {
        public readonly string Id, Name, Lanes;
        public readonly long OsmNode, OsmWay;
        /// <summary>Node position, metres from Anděl, +X east, +Z north. OSM puts the node on the
        /// carriageway near the stop line; it is not a measured pole position.</summary>
        public readonly float X, Z;
        /// <summary>Direction of travel of the controlled traffic and the direction the lamps
        /// face, degrees clockwise from north.</summary>
        public readonly float TravelDeg, FacesDeg;

        public SignalHead(string id, long node, long way, string name, string lanes, float x, float z,
            float travel, float faces)
        {
            Id = id; OsmNode = node; OsmWay = way; Name = name; Lanes = lanes;
            X = x; Z = z; TravelDeg = travel; FacesDeg = faces;
        }
    }

    /// <summary>One mapped path a vehicle can take from a head through the junction.</summary>
    public sealed class Movement
    {
        public readonly string Group, Kind;
        public readonly long[] Nodes;
        /// <summary>x0, z0, x1, z1, ...</summary>
        public readonly float[] Points;
        public Movement(string group, string kind, long[] nodes, float[] points)
        { Group = group; Kind = kind; Nodes = nodes; Points = points; }
    }

    /// <summary>A signalled pedestrian crossing as a mapped footway line.</summary>
    public sealed class Crossing
    {
        public readonly string Id, Name;
        public readonly long[] Nodes;
        public readonly float[] Points;
        public readonly float Length;
        public Crossing(string id, string name, long[] nodes, float[] points)
        {
            Id = id; Name = name; Nodes = nodes; Points = points;
            for (int i = 2; i + 1 < points.Length; i += 2)
                Length += MathF.Sqrt(Sq(points[i] - points[i - 2]) + Sq(points[i + 1] - points[i - 1]));
        }
        static float Sq(float v) => v * v;
    }

    /// <summary>Timing values. All defaults are assumptions for a playable cycle, not the
    /// real Anděl signal programme, which is unknown.</summary>
    public sealed class SignalTimings
    {
        public float Amber = 3f;        // assumption
        public float RedAmber = 1.5f;   // assumption
        public float AllRed = 2f;       // assumption
        public float Startup = 3f;      // all red after Start(); assumption
        public float WalkSpeed = 1.2f;  // m/s used to size walking clearance; assumption
        public float MinWalkClear = 4f; // assumption
        /// <summary>Task 227: a held green ends at most this long after its scheduled end.</summary>
        public float MaxHold = 20f;     // assumption
        /// <summary>Task 227: while the junction is not clear for the next stage, all red (or
        /// red-amber) is re-checked on this fixed grid of clock values.</summary>
        public float ClearanceRetry = .25f;
        /// <summary>Task 227: speed (m/s) at which a vehicle that entered at the end of amber
        /// is assumed to clear the junction when sizing the all-red per stage change.</summary>
        public float ClearSpeed = 8f;   // assumption, the turn speed of the route check
        public float VehicleLength = 5f; // assumption
    }

    /// <summary>Task 227: asked before any stage shows red-amber and again before green.
    /// Return false while a vehicle or walker of a conflicting group is still inside the
    /// junction; the controller then keeps every conflicting light red.</summary>
    public interface IJunctionClearance
    {
        bool ClearFor(int stage);
        // A detector stays active only while the vehicle is waiting there.
        bool Detected(int group);
    }

    public sealed class Stage
    {
        public readonly string Name;
        public readonly int[] Go;
        public readonly float Green;
        /// <summary>Skipped unless one of its groups has a pending request (push button).</summary>
        public bool OnDemand;
        public Stage(string name, float green, params int[] go) { Name = name; Green = green; Go = go; }
    }

    public static class Conflicts
    {
        /// <summary>Group pairs whose mapped paths share a node or cross. Paths of the same
        /// group never conflict with each other; two crossings never conflict.</summary>
        public static bool[,] Compute(string[] groups, Movement[] moves, Crossing[] crossings)
        {
            int n = groups.Length;
            var conflict = new bool[n, n];
            var paths = new List<(int group, long[] nodes, float[] pts, bool walk)>();
            foreach (var m in moves) paths.Add((Array.IndexOf(groups, m.Group), m.Nodes, m.Points, false));
            foreach (var c in crossings) paths.Add((Array.IndexOf(groups, c.Id), c.Nodes, c.Points, true));
            foreach (var p in paths)
                if (p.group < 0) throw new ArgumentException("path without a group");
            for (int a = 0; a < paths.Count; ++a)
                for (int b = a + 1; b < paths.Count; ++b)
                {
                    var p = paths[a]; var q = paths[b];
                    if (p.group == q.group || (p.walk && q.walk)) continue;
                    if (Touch(p.nodes, p.pts, q.nodes, q.pts))
                        conflict[p.group, q.group] = conflict[q.group, p.group] = true;
                }
            return conflict;
        }

        static bool Touch(long[] an, float[] ap, long[] bn, float[] bp)
        {
            foreach (var x in an) if (Array.IndexOf(bn, x) >= 0) return true;
            for (int i = 0; i + 3 < ap.Length; i += 2)
                for (int j = 0; j + 3 < bp.Length; j += 2)
                    if (Cross(ap[i], ap[i + 1], ap[i + 2], ap[i + 3], bp[j], bp[j + 1], bp[j + 2], bp[j + 3]))
                        return true;
            return false;
        }

        /// <summary>Task 227: metres along group g's movements from its head to the last point
        /// within <paramref name="radius"/> of, or crossing, any path of group h.</summary>
        public static float[,] Reach(string[] groups, Movement[] moves, Crossing[] crossings, float radius)
        {
            int n = groups.Length;
            var reach = new float[n, n];
            foreach (var m in moves)
            {
                int g = Array.IndexOf(groups, m.Group);
                for (int h = 0; h < n; ++h)
                {
                    if (h == g) continue;
                    var others = new List<float[]>();
                    foreach (var o in moves) if (o.Group == groups[h]) others.Add(o.Points);
                    foreach (var c in crossings) if (c.Id == groups[h]) others.Add(c.Points);
                    float run = 0, last = 0;
                    for (int i = 0; i + 3 < m.Points.Length; i += 2)
                    {
                        float ax = m.Points[i], az = m.Points[i + 1], bx = m.Points[i + 2], bz = m.Points[i + 3];
                        float l = MathF.Sqrt((bx - ax) * (bx - ax) + (bz - az) * (bz - az));
                        foreach (var q in others)
                        {
                            for (int j = 0; j + 3 < q.Length; j += 2)
                                if (Cross(ax, az, bx, bz, q[j], q[j + 1], q[j + 2], q[j + 3])) last = MathF.Max(last, run + l);
                            for (int j = 0; j + 1 < q.Length; j += 2)
                            {
                                float vx = bx - ax, vz = bz - az, l2 = vx * vx + vz * vz;
                                float t = l2 > 0 ? Math.Clamp(((q[j] - ax) * vx + (q[j + 1] - az) * vz) / l2, 0, 1) : 0;
                                float dx = ax + t * vx - q[j], dz = az + t * vz - q[j + 1];
                                if (dx * dx + dz * dz <= radius * radius) last = MathF.Max(last, run + t * l);
                            }
                        }
                        run += l;
                    }
                    reach[g, h] = MathF.Max(reach[g, h], last);
                }
            }
            return reach;
        }

        public static bool Cross(float ax, float az, float bx, float bz, float cx, float cz, float dx, float dz)
        {
            float d1 = Side(cx, cz, dx, dz, ax, az), d2 = Side(cx, cz, dx, dz, bx, bz);
            float d3 = Side(ax, az, bx, bz, cx, cz), d4 = Side(ax, az, bx, bz, dx, dz);
            return d1 * d2 < 0 && d3 * d4 < 0;
        }

        static float Side(float ax, float az, float bx, float bz, float px, float pz)
            => (bx - ax) * (pz - az) - (bz - az) * (px - ax);
    }

    public sealed class SignalPlan
    {
        public readonly string[] Groups;
        public readonly bool[] IsWalk;
        public readonly bool[,] Conflict;
        public readonly Stage[] Stages;
        public readonly SignalTimings Timings;
        /// <summary>Seconds a group needs from the end of its go to red: amber for
        /// vehicles, walking clearance for crossings.</summary>
        public readonly float[] Clear;
        /// <summary>Task 227: seconds a vehicle of group g that entered at the last moment of
        /// amber needs to pass the last point it shares with group h. Zero when unknown.</summary>
        public readonly float[,] Evacuate;

        public SignalPlan(string[] groups, bool[] isWalk, float[] walkLength, bool[,] conflict,
            Stage[] stages, SignalTimings timings)
        {
            Groups = groups; IsWalk = isWalk; Conflict = conflict; Stages = stages; Timings = timings;
            Clear = new float[groups.Length];
            Evacuate = new float[groups.Length, groups.Length];
            for (int g = 0; g < groups.Length; ++g)
                Clear[g] = isWalk[g] ? MathF.Max(timings.MinWalkClear, walkLength[g] / timings.WalkSpeed)
                                     : timings.Amber;
        }

        public int Index(string id) => Array.IndexOf(Groups, id);

        public bool InStage(int stage, int group) => Array.IndexOf(Stages[stage].Go, group) >= 0;

        /// <summary>Problems with the plan: conflicting go in one stage, or a group that never goes.</summary>
        public List<string> Validate()
        {
            var errors = new List<string>();
            var served = new bool[Groups.Length];
            foreach (var s in Stages)
            {
                if (s.Green <= 0) errors.Add($"{s.Name}: green must be positive");
                foreach (var a in s.Go)
                {
                    served[a] = true;
                    foreach (var b in s.Go)
                        if (a < b && Conflict[a, b]) errors.Add($"{s.Name}: {Groups[a]} conflicts with {Groups[b]}");
                }
            }
            for (int g = 0; g < Groups.Length; ++g)
                if (!served[g]) errors.Add($"{Groups[g]} never goes");
            return errors;
        }

        /// <summary>Seconds from one stage's go ending to the next stage's green.</summary>
        public float Intergreen(int from, int to)
        {
            float clear = 0;
            foreach (var g in Stages[from].Go)
                if (!InStage(to, g)) clear = MathF.Max(clear, Clear[g]);
            return clear + AllRedSeconds(from, to) + Timings.RedAmber;
        }

        /// <summary>All red between two stages: at least <see cref="SignalTimings.AllRed"/>, and
        /// long enough for a vehicle that entered at the end of its amber to pass every point
        /// it shares with a group the next stage releases.</summary>
        public float AllRedSeconds(int from, int to)
        {
            float clear = 0;
            foreach (var g in Stages[from].Go) if (!InStage(to, g)) clear = MathF.Max(clear, Clear[g]);
            float allRed = Timings.AllRed;
            foreach (var g in Stages[from].Go)
            {
                if (IsWalk[g] || InStage(to, g)) continue;
                float sinceAmberEnd = clear - Clear[g];
                foreach (var h in Stages[to].Go)
                    if (!InStage(from, h) && Conflict[g, h])
                        allRed = MathF.Max(allRed, Evacuate[g, h] - sinceAmberEnd);
            }
            return allRed;
        }

        /// <summary>Cycle length with every stage served, or with on-demand stages skipped.</summary>
        public float CycleSeconds(bool withDemand)
        {
            var order = new List<int>();
            for (int i = 0; i < Stages.Length; ++i) if (withDemand || !Stages[i].OnDemand) order.Add(i);
            float t = 0;
            for (int k = 0; k < order.Count; ++k) t += Stages[order[k]].Green + Intergreen(order[k], order[(k + 1) % order.Count]);
            return t;
        }
    }

    /// <summary>Runs a plan. Step with the frame's unscaled delta; nothing happens while
    /// paused. Every change is scheduled at an absolute clock value, so the
    /// sequence is the same at any frame rate.</summary>
    public sealed class SignalController
    {
        public readonly SignalPlan Plan;
        public double Clock { get; private set; }
        public CyclePhase Phase { get; private set; }
        /// <summary>Stage that is green, or the stage being left during Clear/AllRed/Prepare.</summary>
        public int Stage { get; private set; } = -1;
        /// <summary>Stage being entered during Clear/AllRed/Prepare, otherwise Stage.</summary>
        public int Next { get; private set; } = -1;
        public bool Paused { get; set; }
        /// <summary>While set, the current (or next) green does not end, for at most
        /// <see cref="SignalTimings.MaxHold"/> past its scheduled end.</summary>
        public bool Holding { get; private set; }
        public int Changes { get; private set; }
        /// <summary>Optional. Checked before red-amber and before green.</summary>
        public IJunctionClearance Clearance;
        /// <summary>Retries spent waiting for a clear junction, and holds cut by MaxHold.</summary>
        public int ClearanceWaits { get; private set; }
        public int HoldsExpired { get; private set; }

        double segmentStart, segmentEnd, greenEnd = double.NaN;
        readonly bool[] requests;
        int priority = -1, resumeAfter = -1;

        public SignalController(SignalPlan plan)
        {
            var errors = plan.Validate();
            if (errors.Count > 0) throw new ArgumentException(string.Join("; ", errors));
            Plan = plan;
            Phase = CyclePhase.Off;
            requests = new bool[plan.Groups.Length];
        }

        /// <summary>Dark to all red, then the first stage.</summary>
        public void Start(int firstStage = 0)
        {
            if (firstStage < 0 || firstStage >= Plan.Stages.Length) throw new ArgumentOutOfRangeException(nameof(firstStage));
            Phase = CyclePhase.Startup;
            Stage = -1; Next = firstStage;
            segmentStart = Clock; segmentEnd = Clock + Plan.Timings.Startup;
            ++Changes;
        }

        /// <summary>Back to Off with the clock at zero. Hold and pause are cleared.</summary>
        public void Reset()
        {
            Clock = 0; Phase = CyclePhase.Off; Stage = Next = -1;
            Holding = false; Paused = false; Changes = ClearanceWaits = HoldsExpired = 0;
            greenEnd = double.NaN;
            Array.Clear(requests, 0, requests.Length);
            priority = resumeAfter = -1;
            segmentStart = segmentEnd = 0;
        }

        public void Hold() => Holding = true;

        /// <summary>Clock value at which a hold is cut, NaN outside a green.</summary>
        double HoldLimit => double.IsNaN(greenEnd) ? double.NaN : greenEnd + Plan.Timings.MaxHold;

        /// <summary>Push button: serve the group's on-demand stage in the next cycle.
        /// Cleared when that group next goes.</summary>
        public void Request(int group) => requests[group] = true;
        public bool Requested(int group) => requests[group] || (Clearance?.Detected(group) ?? false);

        // Real button presses can use the next safe stage. Finish the
        // current green, all clearance and any transition already in progress.
        // Resume the ordinary order where it left off, so repeated requests
        // cannot starve a lane or keep returning to the first stage.
        public void RequestWalk(int group)
        {
            if (!Plan.IsWalk[group]) throw new ArgumentException("Expected a pedestrian group.");
            if (Walk(group) == WalkAspect.Walk || requests[group]) return;
            Request(group);
            if (Next >= 0 && Plan.InStage(Next, group)) return;
            for (int i = 0; i < Plan.Stages.Length; ++i)
            {
                if (!Plan.Stages[i].OnDemand || !Plan.InStage(i, group)) continue;
                priority = i;
                return;
            }
        }

        int NextGreen()
        {
            int turn = Following(resumeAfter >= 0 ? resumeAfter : Stage);
            resumeAfter = -1;
            if (priority < 0 || priority == Stage) return turn;
            if (turn != priority) resumeAfter = Stage;
            int result = priority;
            priority = -1;
            return result;
        }

        int Following(int stage)
        {
            for (int k = 1; k <= Plan.Stages.Length; ++k)
            {
                int s = (stage + k) % Plan.Stages.Length;
                if (!Plan.Stages[s].OnDemand) return s;
                foreach (var g in Plan.Stages[s].Go) if (Requested(g)) return s;
            }
            return stage;
        }

        /// <summary>Lets a held green run out. It ends at its scheduled time, or now if that has passed.</summary>
        public void Release()
        {
            if (!Holding) return;
            Holding = false;
            if (Phase == CyclePhase.Green && segmentEnd < Clock) segmentEnd = Clock;
        }

        public float SecondsInPhase => (float)(Clock - segmentStart);

        /// <summary>Seconds to the next scheduled change; infinity while off or holding a green.</summary>
        public float SecondsToChange
            => Phase == CyclePhase.Off ? float.PositiveInfinity
             : Holding && Phase == CyclePhase.Green ? (float)Math.Max(0, HoldLimit - Clock)
             : (float)Math.Max(0, segmentEnd - Clock);

        public void Step(float dt)
        {
            if (Paused || Phase == CyclePhase.Off || !(dt > 0)) return;
            Clock += dt;
            for (int guard = 0; guard < 4096 && Clock >= segmentEnd; ++guard)
            {
                if (Phase == CyclePhase.Green && Holding)
                {
                    // No green is held for ever: cut it at a fixed clock value.
                    double limit = HoldLimit;
                    if (Clock < limit) break;
                    Holding = false; ++HoldsExpired;
                    if (segmentEnd < limit) { segmentEnd = limit; continue; }
                }
                Advance();
            }
        }

        void Advance()
        {
            var t = Plan.Timings;
            double start = segmentEnd;
            switch (Phase)
            {
                case CyclePhase.Startup:
                    if (Blocked(start)) return;
                    Phase = CyclePhase.Prepare; segmentEnd = start + t.RedAmber; break;
                case CyclePhase.Prepare:
                    if (Blocked(start)) return;
                    Phase = CyclePhase.Green; Stage = Next; segmentEnd = start + Plan.Stages[Stage].Green;
                    greenEnd = segmentEnd;
                    foreach (var g in Plan.Stages[Stage].Go) requests[g] = false;
                    break;
                case CyclePhase.Green:
                    greenEnd = double.NaN;
                    Next = NextGreen();
                    Phase = CyclePhase.Clear; segmentEnd = start + ClearSeconds(Stage, Next); break;
                case CyclePhase.Clear:
                    Phase = CyclePhase.AllRed; segmentEnd = start + Plan.AllRedSeconds(Stage, Next); break;
                case CyclePhase.AllRed:
                    if (Blocked(start)) return;
                    Phase = CyclePhase.Prepare; segmentEnd = start + t.RedAmber; break;
            }
            segmentStart = start;
            ++Changes;
        }

        /// <summary>Task 227: keep the current phase, every conflicting light red, while the
        /// junction is not clear for the next stage. Groups that keep going through the
        /// change are unaffected. Retries land on a fixed grid of clock values.</summary>
        bool Blocked(double start)
        {
            if (Clearance == null || Next < 0 || Clearance.ClearFor(Next)) return false;
            segmentEnd = start + Plan.Timings.ClearanceRetry;
            ++ClearanceWaits;
            return true;
        }

        float ClearSeconds(int from, int to)
        {
            float clear = 0;
            foreach (var g in Plan.Stages[from].Go)
                if (!Plan.InStage(to, g)) clear = MathF.Max(clear, Plan.Clear[g]);
            return clear;
        }

        bool Was(int group) => Stage >= 0 && Plan.InStage(Stage, group);
        bool Will(int group) => Next >= 0 && Plan.InStage(Next, group);

        public Aspect Vehicle(int group)
        {
            switch (Phase)
            {
                case CyclePhase.Green: return Was(group) ? Aspect.Green : Aspect.Red;
                case CyclePhase.Clear:
                    if (Was(group) && Will(group)) return Aspect.Green;
                    if (Was(group) && Clock - segmentStart < Plan.Clear[group]) return Aspect.Amber;
                    return Aspect.Red;
                case CyclePhase.AllRed: return Was(group) && Will(group) ? Aspect.Green : Aspect.Red;
                case CyclePhase.Prepare:
                    if (Was(group) && Will(group)) return Aspect.Green;
                    return Will(group) ? Aspect.RedAmber : Aspect.Red;
                default: return Aspect.Red;
            }
        }

        public WalkAspect Walk(int group)
        {
            switch (Phase)
            {
                case CyclePhase.Green: return Was(group) ? WalkAspect.Walk : WalkAspect.DontWalk;
                case CyclePhase.Clear:
                    if (Was(group) && Will(group)) return WalkAspect.Walk;
                    if (Was(group) && Clock - segmentStart < Plan.Clear[group]) return WalkAspect.Clearing;
                    return WalkAspect.DontWalk;
                case CyclePhase.AllRed:
                case CyclePhase.Prepare:
                    return Was(group) && Will(group) ? WalkAspect.Walk : WalkAspect.DontWalk;
                default: return WalkAspect.DontWalk;
            }
        }

        /// <summary>True when the group's light is anything other than red / don't walk.</summary>
        public bool Live(int group)
            => Plan.IsWalk[group] ? Walk(group) != WalkAspect.DontWalk : Vehicle(group) != Aspect.Red;

        /// <summary>May a vehicle (green) or walker (walk) start into the junction now.</summary>
        public bool MayStart(int group)
            => Plan.IsWalk[group] ? Walk(group) == WalkAspect.Walk : Vehicle(group) == Aspect.Green;
    }
}
