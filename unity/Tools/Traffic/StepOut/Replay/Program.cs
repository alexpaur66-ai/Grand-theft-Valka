using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using PragueDrive;
using PragueDrive.Signals;
using static System.MathF;

// The original step-out scripts, now comparing exact queue-only sources
// with the live traffic and tram models.
static partial class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly string Lanes = File.ReadAllText(Data("Lanes.csv"));
    static readonly string Track = File.ReadAllText(Data("Track.csv"));
    static readonly string ReturnTrack = File.ReadAllText(Data("ReturnTrack.csv"));
    static readonly Dictionary<string, (float x, float z)[]> Paths = ReadPaths();
    static readonly string[] Names = Paths.Keys.ToArray();
    const float WalkHalf = .28f, Walk = 1.68f, Sprint = 4.6f;  // WalkModel: 1.68 walk, 4.6 sprint
    static readonly CultureInfo C = CultureInfo.InvariantCulture;
    static int failures;
    static readonly List<string> Table = new List<string>();
    static readonly string[] Local = { "@Radlická", "@Radlická north junction", "@Radlická to Anděl", "@Ostrovského", "@Kováků" };

    static Dictionary<string, (float, float)[]> ReadPaths()
    {
        var d = new Dictionary<string, (float, float)[]>();
        string name = null; var pts = new List<(float, float)>();
        foreach (var line in Lanes.Split('\n').Skip(1))
        {
            var l = line.Trim();
            if (l.Length == 0) continue;
            if (l[0] == '@') { if (name != null) d[name] = pts.ToArray(); name = l.Split(',')[0]; pts.Clear(); continue; }
            var r = l.Split(',');
            pts.Add((float.Parse(r[0], C), float.Parse(r[1], C)));
        }
        d[name] = pts.ToArray();
        return d;
    }

    static string F(float v, string f = "0.00") => float.IsInfinity(v) || float.IsNaN(v) ? "-" : v.ToString(f, C);
    static void Check(bool ok, string what) { Console.WriteLine((ok ? "pass  " : "FAIL  ") + what); if (!ok) ++failures; }

    static float Clearance(in DriveObstacle a, in DriveObstacle b)
    {
        if (a.HalfWidth <= 0 || b.HalfWidth <= 0) return float.PositiveInfinity;
        if (DriveObstacle.Overlap(in a, in b, 0)) return 0;
        float lo = 0, hi = 60;
        if (!DriveObstacle.Overlap(in a, in b, hi)) return hi;
        for (int k = 0; k < 30; ++k) { float m = .5f*(lo+hi); if (DriveObstacle.Overlap(in a, in b, m)) hi = m; else lo = m; }
        return lo;
    }

    // ---- One adapter for a single vehicle: a lane car or a tram service. ----
    interface IVehicle
    {
        void Tick(float dt, DriveObstacle walker);
        bool Onstage { get; }
        float Speed { get; }
        float Station { get; }      // metres along its own path, increasing forward
        float Odo { get; }          // metres travelled, unaffected by respawns
        float Clear(in DriveObstacle walker);
        (float x, float z, float s, float c) Pose { get; }
        (float x, float z, float s, float c) Ahead(float distance);
    }

    sealed class LaneCar : IVehicle
    {
        readonly DriveModel car = new DriveModel();
        readonly SignalController ctl;
        readonly StreetTramQueue tram, returnTram;
        readonly StreetVehicles live;
        readonly StreetTrafficQueue queued;
        readonly DriveObstacle[] coaches;
        readonly (float x, float z)[] path;
        readonly int i;
        public LaneCar(bool after, string lane)
        {
            car.Reset(-325, -2030);
            var plan = AndelJunction.Plan();
            var box = new JunctionOccupancy(plan, 4);
            ctl = new SignalController(plan) { Clearance = box };
            ctl.Start(0);
            if (after)
            {
                live = new StreetVehicles(new StreetTram(Track), Ground, Lanes, new StreetTram(ReturnTrack, true));
                live.Signals(ctl, box);
            }
            else
            {
                tram = new StreetTramQueue(Track);
                returnTram = new StreetTramQueue(ReturnTrack, true);
                coaches = new DriveObstacle[tram.Boxes.Length + returnTram.Boxes.Length];
                tram.Boxes.CopyTo(coaches, 0);
                returnTram.Boxes.CopyTo(coaches, tram.Boxes.Length);
                queued = new StreetTrafficQueue(Lanes, Ground, coaches);
                tram.Other = returnTram;
                returnTram.Other = tram;
                tram.RoadTraffic = returnTram.RoadTraffic = queued.Boxes;
                tram.Occluders = returnTram.Occluders = queued.Occluders;
                tram.Signals(ctl, box, 0);
                queued.Signals(ctl, box, 1);
            }
            i = Array.IndexOf(Names, lane);
            path = Paths[lane];
        }
        public void Tick(float dt, DriveObstacle w)
        {
            ctl.Step(dt);
            if (live != null)
            {
                live.Step(car, dt, w);
                return;
            }
            tram.Step(car, dt, w);
            returnTram.Step(car, dt, w);
            tram.Boxes.CopyTo(coaches, 0);
            returnTram.Boxes.CopyTo(coaches, tram.Boxes.Length);
            queued.Step(car, dt, w);
        }
        DriveObstacle Box => live != null ? live.Traffic.Boxes[i] : queued.Boxes[i];
        public bool Onstage => Box.HalfWidth > 0;
        public float Speed => live != null ? live.Traffic.Speed(i) : queued.Speed(i);
        public float Station => live != null ? live.Traffic.Station(i) : queued.Station(i);
        public float Odo => live != null ? live.Traffic.Travel(i) : queued.Travel(i);
        public float Clear(in DriveObstacle w) => Clearance(Box, w);
        public (float, float, float, float) Pose { get { var x = Box; return (x.X, x.Z, x.S, x.C); } }
        public (float x, float z, float s, float c) Ahead(float distance) => PathPose(path, Station + distance, 1, 1);
        public DriveObstacle[] LaneBoxes => live?.Traffic.Boxes ?? queued.Boxes;
        public DriveObstacle[] OutboundBoxes => live?.Tram.Boxes ?? tram.Boxes;
        public DriveObstacle[] ReturnBoxes => live?.ReturnTram.Boxes ?? returnTram.Boxes;
        public float LaneSpeed(int lane) => live != null ? live.Traffic.Speed(lane) : queued.Speed(lane);
        public float LaneTravel(int lane) => live != null ? live.Traffic.Travel(lane) : queued.Travel(lane);
        public bool LaneBraking(int lane) => live != null ? live.Traffic.Braking(lane) : queued.Braking(lane);
        public float OutboundSpeed => live?.Tram.Speed ?? tram.Speed;
        public float ReturnSpeed => live?.ReturnTram.Speed ?? returnTram.Speed;
    }

    sealed class Tram : IVehicle
    {
        readonly DriveModel car = new DriveModel();
        readonly StreetTramQueue b;
        readonly StreetTram a;
        readonly (float x, float z)[] path;
        readonly bool rideThenReverse;
        bool boarded, released;

        public Tram(bool after, bool ret, bool reverse = false)
        {
            car.Reset(-325, -2030);
            string t = ret ? ReturnTrack : Track;
            if (after) a = new StreetTram(t, ret); else b = new StreetTramQueue(t, ret);
            path = t.Split('\n', StringSplitOptions.RemoveEmptyEntries).Skip(1).Select(row =>
            {
                var fields = row.Split(',');
                return (float.Parse(fields[0], C), float.Parse(fields[1], C));
            }).ToArray();
            rideThenReverse = reverse;
        }
        float odo;
        public float Odo => odo;
        public void Tick(float dt, DriveObstacle w)
        {
            float s0 = Station;
            if (a != null) a.Step(car, dt, w); else b.Step(car, dt, w);
            if (rideThenReverse && !boarded && (a?.SafeBoarding ?? b.SafeBoarding))
            {
                float x, z;
                if (a != null) a.Door(0, out x, out z, out _, out _);
                else b.Door(0, out x, out z, out _, out _);
                var landing = new DriveObstacle(x, z, WalkHalf, WalkHalf, 0);
                boarded = a?.Board(car, landing) ?? b.Board(car, landing);
            }
            if (rideThenReverse && boarded && !released && (a?.SafeAlighting ?? b.SafeAlighting)
                && (a?.StopType ?? b.StopType) == TramStop.FarEnd)
                released = a?.Release(car, 0) ?? b.Release(car, 0);
            float d = Abs(Station - s0);
            if (d < 1) odo += d;  // ignore a respawn jump
        }
        DriveObstacle[] Boxes => a != null ? a.Boxes : b.Boxes;
        public bool Onstage => Boxes[0].HalfWidth > 0 && (!rideThenReverse || (a?.Repositioning ?? b.Repositioning));
        public float Speed => a != null ? a.Speed : b.Speed;
        public float Station => a != null ? a.Station : b.Station;
        public float Clear(in DriveObstacle w) { float m = float.PositiveInfinity; foreach (var x in Boxes) m = Min(m, Clearance(x, w)); return m; }
        public (float, float, float, float) Pose => a != null ? (a.X, a.Z, 0f, 0f) : (b.X, b.Z, 0f, 0f);
        public (float x, float z, float s, float c) Ahead(float distance)
        {
            int direction = (a?.Repositioning ?? b.Repositioning) ? -1 : 1;
            return PathPose(path, Station + direction*distance, 3.35f, direction);
        }
    }

    static (float x, float z, float s, float c) PathPose((float x, float z)[] path, float station, float span, int direction)
    {
        (float x, float z) At(float s)
        {
            s = Math.Clamp(s, 0, path.Length - 1);
            int i = Math.Min((int)s, path.Length - 2);
            var a = path[i]; var b = path[i+1];
            return (a.x + (s-i)*(b.x-a.x), a.z + (s-i)*(b.z-a.z));
        }
        var back = At(station - span); var front = At(station + span);
        float dx = front.x - back.x, dz = front.z - back.z;
        float scale = direction / Sqrt(dx*dx + dz*dz);
        var centre = span > 1 ? (x: (front.x + back.x) / 2, z: (front.z + back.z) / 2) : At(station);
        return (centre.x, centre.z, dx*scale, dz*scale);
    }

    // ---- Walker scripts: lateral offset (m, + = starting side) over time. ----
    enum Script { Literal, Cross, KerbWait, StepBack, SprintCross, PauseCross, Abrupt }
    static float Offset(Script s, float t, float half, out bool active)
    {
        active = true;
        float kerb = half + 1.5f, stepIn = half - .2f;
        switch (s)
        {
            case Script.Literal:  // #261 case: appears 4 m out already moving, 1.4 m/s, 3 s pause mid-lane
                { float o = 4 - 1.4f*t; if (o > 0) return o; float u = t - 4/1.4f; if (u < 3) return 0; o = -1.4f*(u-3); active = o > -4; return o; }
            case Script.Cross:
                { float o = 8 - Walk*t; active = o > -4; return o; }
            case Script.SprintCross:
                { float o = 8 - Walk*t; if (o > kerb) return o; float u = t - (8-kerb)/Walk; o = kerb - Sprint*u; active = o > -4; return o; }
            case Script.PauseCross:
                { float o = 8 - Walk*t; if (o > 0) return o; float u = t - 8/Walk; if (u < 3) return 0; o = -Walk*(u-3); active = o > -4; return o; }
            case Script.KerbWait:
                { float o = 8 - Walk*t; if (o > kerb) return o; float u = t - (8-kerb)/Walk; if (u < 4) return kerb; o = kerb + Walk*(u-4); active = o < 8; return o; }
            case Script.StepBack:
                { float o = 8 - Walk*t; if (o > stepIn) return o; float u = t - (8-stepIn)/Walk; if (u < .6f) return stepIn; o = stepIn + Walk*(u-.6f); active = o < 8; return o; }
            case Script.Abrupt:
                { float o = -Walk*Max(0, t-2); active = o > -4; return o; }
        }
        active = false; return 0;
    }

    struct Result
    {
        public float V0, MinMoving, SpeedAtMin, PeakDecel, RestartDelay, Lost;
        public int Freezes, Contacts, StandingOverlap, Yielded, Warps;
        public bool Ok;
    }

    // Wait until the vehicle is onstage at speed with room ahead, then script
    // the walker `ahead` metres in front (body centre), crossing its path.
    static Result Run(Func<IVehicle> make, float half, float ahead, Script script, float rate, float minSpeed, bool mapped = false)
    {
        var v = make();
        var twin = make();  // the same vehicle with no walker, for metres lost
        var r = new Result { MinMoving = float.PositiveInfinity, RestartDelay = -1 };
        float dt = 1f / rate;
        double pending = 0;
        int Tick(DriveObstacle walker)
        {
            pending += dt * 120.0;
            int count = (int)(pending + .00001);
            pending -= count;
            v.Tick(dt, walker);
            twin.Tick(dt, default);
            return count;
        }
        for (int f = 0; f < rate * 400; ++f)
        {
            Tick(default);
            if (v.Onstage && v.Speed > minSpeed) break;
        }
        if (!v.Onstage || v.Speed <= minSpeed) return r;
        var p0 = v.Pose;
        Tick(default);
        var p = v.Pose;
        { float hx = p.x - p0.x, hz = p.z - p0.z, hl = Sqrt(hx*hx + hz*hz); p = (p.x, p.z, hx/hl, hz/hl); }
        var point = mapped ? v.Ahead(ahead) : (x: p.x + p.s*ahead, z: p.z + p.c*ahead, s: p.s, c: p.c);
        float px = point.x, pz = point.z, rx = point.c, rz = -point.s;
        r.V0 = v.Speed; r.Ok = true;
        float startStation = v.Odo, twinStart = twin.Odo;
        float lastV = v.Speed, cleared = -1, width = half + WalkHalf + .42f;
        bool stoppedWhileIn = false;
        float t = 0;
        for (int f = 0; f < rate * 25; ++f)
        {
            t += dt;
            float o = Offset(script, t, half, out bool active);
            var w = active ? new DriveObstacle(px + rx*o, pz + rz*o, WalkHalf, WalkHalf, 0) : default;
            float s0 = v.Station;
            bool visible = v.Onstage;
            int ticks = Tick(w);
            float sp = v.Speed;
            bool moved = v.Station != s0;
            if (active)
            {
                float g = v.Clear(in w);
                if (moved && g < r.MinMoving) { r.MinMoving = g; r.SpeedAtMin = sp; }
                if (g <= 0 && moved) ++r.Contacts;
                if (g <= 0 && !moved) ++r.StandingOverlap;
                if (visible && v.Onstage && Abs(v.Station - s0) > .4f + Max(lastV, sp)*dt) ++r.Warps;
            }
            float decel = ticks > 0 ? (lastV - sp) * 120f / ticks : 0;
            r.PeakDecel = Max(r.PeakDecel, decel);
            // Faster than either braking rate: the contact safeguard's instant stop.
            if (decel > 6.3f && lastV > 1 && active) ++r.Freezes;
            bool inPath = active && Abs(o) < width;
            if (inPath && sp < .05f) stoppedWhileIn = true;
            if (sp < .05f && lastV >= .05f) ++r.Yielded;
            if (stoppedWhileIn && !inPath && cleared < 0) cleared = t;
            if (cleared >= 0 && r.RestartDelay < 0 && sp > .05f) r.RestartDelay = t - cleared;
            lastV = sp;
        }
        r.Lost = (twin.Odo - twinStart) - (v.Odo - startStation);
        return r;
    }


    static int Main(string[] args)
    {
        bool quick = args.Contains("--quick");
        var offsets = quick ? new float[] { 18, 24, 33 } : new float[] { 18, 21, 24, 27, 30, 33 };
        const float CarHalf = .9f, CarFront = 2.15f, TramHalf = 1.27f, TramFront = 7.23f;

        Console.WriteLine("# Lane cars: walker centre `ahead` m in front of the car centre, crossing right to left");
        Console.WriteLine("lane | script | ahead | v0 | min clearance moving b/a | speed there b/a | instant stops b/a | peak decel b/a | yields b/a | restart after clear b/a | metres lost b/a | contacts b/a");
        var agg = new Dictionary<(Script, bool), (float min, int freeze, int contact, float lost, int n, float restart)>();
        foreach (var lane in Local)
        foreach (Script sc in Enum.GetValues(typeof(Script)).Cast<Script>().Where(sc => sc != Script.Abrupt))
        foreach (var ah in offsets)
        {
            var b = Run(() => new LaneCar(false, lane), CarHalf, ah, sc, 120, 2);
            var a = Run(() => new LaneCar(true, lane), CarHalf, ah, sc, 120, 2);
            if (!b.Ok || !a.Ok) { Check(false, $"{lane} | {sc} | {ah} m: did not reach the approach"); continue; }
            // Stopping distance needed from v0 vs room to the walker's near edge.
            float room = ah - CarFront - WalkHalf;
            string phys = room < b.V0*b.V0/(2*6f) + .5f ? "beyond 6 m/s²" : room < b.V0*b.V0/(2*3.1f) + 2.5f ? "beyond service" : "service ok";
            Console.WriteLine($"{lane} | {sc} | {ah} | {F(b.V0)} ({phys}) | {F(b.MinMoving,"0.000")} / {F(a.MinMoving,"0.000")} | {F(b.SpeedAtMin)} / {F(a.SpeedAtMin)} | {b.Freezes} / {a.Freezes} | {F(b.PeakDecel,"0.0")} / {F(a.PeakDecel,"0.0")} | {b.Yielded} / {a.Yielded} | {F(b.RestartDelay)} / {F(a.RestartDelay)} | {F(b.Lost,"0.0")} / {F(a.Lost,"0.0")} | {b.Contacts} / {a.Contacts}");
            Table.Add(string.Join(",", "car", lane.TrimStart('@'), sc, ah.ToString(C), F(b.V0), phys, F(b.MinMoving,"0.000"), F(a.MinMoving,"0.000"), b.Freezes.ToString(C), a.Freezes.ToString(C), F(b.PeakDecel,"0.0"), F(a.PeakDecel,"0.0"), F(b.RestartDelay), F(a.RestartDelay), F(b.Lost,"0.0"), F(a.Lost,"0.0"), b.Contacts.ToString(C), a.Contacts.ToString(C)));
            foreach (var (res, after) in new[] { (b, false), (a, true) })
            {
                agg.TryGetValue((sc, after), out var g);
                if (g.n == 0) g.min = float.PositiveInfinity;
                g.min = Min(g.min, res.MinMoving); g.freeze += res.Freezes; g.contact += res.Contacts; g.lost += res.Lost; g.n++;
                if (res.RestartDelay >= 0) g.restart = Max(g.restart, res.RestartDelay);
                agg[(sc, after)] = g;
            }
        }
        Console.WriteLine("\n# Lane car summary (5 lanes × offsets)");
        foreach (Script sc in Enum.GetValues(typeof(Script)).Cast<Script>().Where(sc => sc != Script.Abrupt))
        {
            var b = agg[(sc, false)]; var a = agg[(sc, true)];
            Console.WriteLine($"{sc}: min clearance while moving {F(b.min,"0.000")} / {F(a.min,"0.000")} m | instant stops {b.freeze} / {a.freeze} | contacts {b.contact} / {a.contact} | mean metres lost {F(b.lost/b.n,"0.0")} / {F(a.lost/a.n,"0.0")} | longest restart after clear {F(b.restart)} / {F(a.restart)} s");
            Table.Add(string.Join(",", "car_summary", "all", sc, "", "", "", F(b.min,"0.000"), F(a.min,"0.000"), b.freeze.ToString(C), a.freeze.ToString(C), "", "", F(b.restart), F(a.restart), F(b.lost/b.n,"0.0"), F(a.lost/a.n,"0.0"), b.contact.ToString(C), a.contact.ToString(C)));
            Check(a.contact == 0, $"{sc}: no car moves into the walker after");
            Check(a.min >= b.min - .02f, $"{sc}: minimum clearance not reduced");
        }
        var lit = agg[(Script.Literal, true)];
        Check(lit.min >= .5f, $"Literal #261 case: clearance while moving ≥ 0.5 m after ({F(lit.min,"0.000")})");
        Check(agg[(Script.Cross, true)].freeze == 0 && agg[(Script.PauseCross, true)].freeze == 0, "Ordinary walking crossings: no instant stops after");

        Console.WriteLine("\n# Outbound tram, walker crossing ahead");
        var tramOffsets = quick ? new float[] { 30, 45 } : new float[] { 25, 30, 35, 40, 45, 50, 60 };
        // Stress.cs exercises the actual return coach after board, ride and release.
        int tramContactsAfter = 0, tramFreezeAfter = 0, tramFreezeBefore = 0; float tramMinB = float.PositiveInfinity, tramMinA = float.PositiveInfinity;
        foreach (var ret in new[] { false })
        foreach (Script sc in new[] { Script.Literal, Script.Cross, Script.PauseCross, Script.KerbWait })
        foreach (var ah in tramOffsets)
        {
            var b = Run(() => new Tram(false, ret), TramHalf, ah, sc, 120, 7);
            var a = Run(() => new Tram(true, ret), TramHalf, ah, sc, 120, 7);
            string svc = ret ? "return" : "outbound";
            if (!b.Ok || !a.Ok) { Check(false, $"{svc} | {sc} | {ah} m: did not reach the approach"); continue; }
            float room = ah - TramFront - WalkHalf;
            string phys = room < b.V0*b.V0/(2*2.5f) + .5f ? "beyond 2.5 m/s²" : room < b.V0*b.V0/(2*1.5f) + 2 ? "beyond service" : "service ok";
            Console.WriteLine($"{svc} | {sc} | {ah} | {F(b.V0)} ({phys}) | {F(b.MinMoving,"0.000")} / {F(a.MinMoving,"0.000")} | {F(b.SpeedAtMin)} / {F(a.SpeedAtMin)} | {b.Freezes} / {a.Freezes} | {F(b.PeakDecel,"0.0")} / {F(a.PeakDecel,"0.0")} | {F(b.RestartDelay)} / {F(a.RestartDelay)} | {F(b.Lost,"0.0")} / {F(a.Lost,"0.0")} | {b.Contacts} / {a.Contacts}");
            Table.Add(string.Join(",", "tram", svc, sc, ah.ToString(C), F(b.V0), phys, F(b.MinMoving,"0.000"), F(a.MinMoving,"0.000"), b.Freezes.ToString(C), a.Freezes.ToString(C), F(b.PeakDecel,"0.0"), F(a.PeakDecel,"0.0"), F(b.RestartDelay), F(a.RestartDelay), F(b.Lost,"0.0"), F(a.Lost,"0.0"), b.Contacts.ToString(C), a.Contacts.ToString(C)));
            tramContactsAfter += a.Contacts; tramFreezeAfter += a.Freezes; tramFreezeBefore += b.Freezes;
            if (sc != Script.KerbWait) { tramMinB = Min(tramMinB, b.MinMoving); tramMinA = Min(tramMinA, a.MinMoving); }
        }
        Console.WriteLine($"trams: min clearance while moving {F(tramMinB,"0.000")} / {F(tramMinA,"0.000")} m | instant stops {tramFreezeBefore} / {tramFreezeAfter}");
        Check(tramContactsAfter == 0, "Trams: no contact after");
        Check(tramMinA >= tramMinB - .001f, "Trams: minimum clearance not reduced");

        Console.WriteLine("\n# Frame rates, literal case, Radlická 18 m");
        foreach (var rate in new[] { 12f, 30f, 60f, 120f, 144f })
        {
            var a = Run(() => new LaneCar(true, "@Radlická"), CarHalf, 18, Script.Literal, rate, 2);
            Console.WriteLine($"{rate} Hz: min clearance {F(a.MinMoving,"0.000")} m, instant stops {a.Freezes}, contacts {a.Contacts}");
            Table.Add(string.Join(",", "rate", "Radlická", "Literal", "18", rate.ToString(C), "", "", F(a.MinMoving,"0.000"), "", a.Freezes.ToString(C), "", "", "", "", "", "", "", a.Contacts.ToString(C)));
            Check(a.Contacts == 0 && a.Freezes == 0 && a.MinMoving >= .5f, $"{rate} Hz: ≥ 0.5 m, no contact or instant stop");
        }

        Console.WriteLine("\n# Whole fleet without a walker, and with a walker standing at a kerb");
        foreach (var standing in new[] { false, true })
        {
            float tb = 0, ta = 0; long bytes = 0;
            foreach (var after in new[] { false, true })
            {
                var plan = AndelJunction.Plan(); var box = new JunctionOccupancy(plan, 4);
                var ctl = new SignalController(plan) { Clearance = box }; ctl.Start(0);
                var car = new DriveModel(); car.Reset(-325, -2030);
                var tram = new StreetTramQueue(Track); tram.Signals(ctl, box, 0);
                StreetTrafficQueue b = null; StreetTraffic a = null;
                if (after) { a = new StreetTraffic(Lanes, Ground, tram.Boxes); a.Signals(ctl, box, 1); }
                else { b = new StreetTrafficQueue(Lanes, Ground, tram.Boxes); b.Signals(ctl, box, 1); }
                // Walker waits 2.4 m right of the Radlická lane, 200 m along it.
                var path = Paths["@Radlická"]; var q = path[200]; var q2 = path[201];
                float sx = q2.z - q.z, sz = -(q2.x - q.x);
                var w = standing ? new DriveObstacle(q.x + sx*2.4f, q.z + sz*2.4f, WalkHalf, WalkHalf, 0) : default;
                const float dt = 1f/120;
                for (int f = 0; f < 120 * 600; ++f)
                {
                    if (f == 120 * 300) bytes = GC.GetAllocatedBytesForCurrentThread();
                    ctl.Step(dt); tram.Step(car, dt, w);
                    if (after) a.Step(car, dt, w); else b.Step(car, dt, w);
                    if (f == 120 * 300 + 599) bytes = GC.GetAllocatedBytesForCurrentThread() - bytes;
                }
                float total = 0;
                for (int i = 0; i < Names.Length; ++i) total += after ? a.Travel(i) : b.Travel(i);
                if (after) ta = total; else tb = total;
                if (after) Console.WriteLine($"{(standing ? "kerb walker" : "no walker")}: steady bytes after {bytes} over 600 ticks");
                if (after) Check(bytes == 0, "Zero steady allocations after");
            }
            Console.WriteLine($"{(standing ? "kerb walker" : "no walker")}: fleet travel {F(tb,"0.0")} / {F(ta,"0.0")} m ({F(100*(ta/tb-1),"0.00")} %)");
            Table.Add(string.Join(",", "fleet", standing ? "kerb walker" : "no walker", "", "", "", "", F(tb,"0.0"), F(ta,"0.0")));
            if (!standing) Check(ta == tb, "No walker: fleet travel identical to before");
            else Check(ta >= .97f*tb, "Kerb walker: fleet travel within 3 %");
        }

        Stress();
        File.WriteAllLines(Path.Combine(AppContext.BaseDirectory, "results.csv"),
            new[] { "kind,lane,script,ahead_m,v0,physics,min_moving_before,min_moving_after,instant_before,instant_after,peak_decel_before,peak_decel_after,restart_before,restart_after,lost_before,lost_after,contacts_before,contacts_after" }.Concat(Table));
        Console.WriteLine(failures == 0 ? "\nAll checks passed." : $"\n{failures} check(s) failed.");
        return failures == 0 ? 0 : 1;
    }
}
