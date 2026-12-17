using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using PragueDrive;
using static System.MathF;

// Feeds every row the district directory can show to the shipped DrivePin, from
// all six starts. Compiles the player's C# unchanged. No Unity, no network.
// Street lines and places © OpenStreetMap contributors, ODbL 1.0. Stops from
// Prague GTFS 2016, CC0.
static class Program
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static FreeDriveMap map;
    static DistrictGround ground;
    static DrivePin pin;
    static SightLine walls;
    static readonly List<string> failures = new();

    readonly struct Destination
    {
        public readonly string Name, Kind;
        public readonly float X, Z;
        public Destination(string name, string kind, float x, float z) { Name = name; Kind = kind; X = x; Z = z; }
    }

    sealed class Outcome
    {
        public int ExactRouted, SnapRouted, Arrived, AtStart;
        public bool Snapped;
        public float SnapMetres, PinToLine = float.NaN, WorstRise, SurfaceShare = float.NaN, WallHits;
        public float MinMetres = float.PositiveInfinity, MaxMetres;
    }

    static void Fail(string message)
    {
        failures.Add(message);
        Console.Error.WriteLine("FAIL  " + message);
    }

    static float Gap(float ax, float az, float bx, float bz) => Sqrt((ax - bx) * (ax - bx) + (az - bz) * (az - bz));

    static float Length(IReadOnlyList<(float X, float Z)> line)
    {
        float m = 0;
        for (int i = 1; i < line.Count; i++) m += Gap(line[i].X, line[i].Z, line[i - 1].X, line[i - 1].Z);
        return m;
    }

    static bool Finite(IReadOnlyList<(float X, float Z)> line)
    {
        foreach (var p in line) if (!float.IsFinite(p.X) || !float.IsFinite(p.Z)) return false;
        return true;
    }

    static List<Destination> Collect(string streets, string places)
    {
        var directory = new DistrictDirectory(map, streets, places);
        var all = new List<Destination>();
        void Add(DistrictDirectory.Spot s)
        {
            if (!all.Any(d => d.Name == s.Name && d.Kind == s.Kind && d.X == s.X && d.Z == s.Z))
                all.Add(new Destination(s.Name, s.Kind, s.X, s.Z));
        }
        directory.Find("");
        foreach (var s in directory.Results) Add(s);
        directory.Find("hairpin");
        if (directory.Results.Count != 1 || directory.Results[0].Name != "Kesnerka hairpin")
            Fail("Missing downhill drive");
        foreach (var s in directory.Results) Add(s);
        // Each street in the table, as the row a player selects after typing its name.
        foreach (var row in streets.Split('\n'))
        {
            string l = row.TrimEnd('\r');
            if (!l.StartsWith("name,")) continue;
            string name = l.Substring(5);
            directory.Find(name);
            int before = all.Count;
            foreach (var s in directory.Results)
                if (s.Name == name && (s.Kind == "Street" || s.Kind == "On foot")) Add(s);
            if (all.Count == before && !all.Any(d => d.Name == name))
                Fail($"{name}: the directory does not offer its own street row");
        }
        return all;
    }

    // Lateral and along-line sampling of the baked ground. This is a surface proxy,
    // not a sweep of the GT body or a check of parked cars and kerbs.
    static (float share, int wallHits) Corridor(IReadOnlyList<(float X, float Z)> line)
    {
        int good = 0, total = 0, hits = 0;
        for (int i = 1; i < line.Count; i++)
        {
            var a = line[i - 1];
            var b = line[i];
            float len = Gap(a.X, a.Z, b.X, b.Z);
            if (walls.Fraction(a.X, a.Z, b.X, b.Z) < 1) hits++;
            float nx = -(b.Z - a.Z) / len, nz = (b.X - a.X) / len;
            int steps = Math.Max(1, (int)(len / .5f));
            for (int k = 0; k < steps; k++)
            {
                float t = (float)k / steps;
                float x = a.X + t * (b.X - a.X), z = a.Z + t * (b.Z - a.Z);
                foreach (float o in new[] { -DriveModel.HalfWidth, 0, DriveModel.HalfWidth })
                {
                    var kind = ground.Sample(x + o * nx, z + o * nz).Kind;
                    total++;
                    if (kind == DriveSurfaceKind.Asphalt || kind == DriveSurfaceKind.Cobble) good++;
                }
            }
        }
        return (total == 0 ? 1 : (float)good / total, hits);
    }

    static void Probe(Destination d, int startIndex, Outcome o)
    {
        var s = map.Starts[startIndex];
        string tag = $"{d.Name} [{d.Kind}] from start {startIndex + 1}";

        // Exact selection, as DrivePanel.Select does it.
        if (!pin.Set(d.X, d.Z, d.Name, false)) { Fail(tag + ": exact selection refused"); return; }
        pin.Update(s.X, s.Z, false);
        float direct = Gap(pin.X, pin.Z, s.X, s.Z);
        if (!float.IsFinite(pin.Metres)) Fail(tag + ": non-finite distance");
        if (pin.Arrived)
        {
            // The car already stands within the 8 m arrival radius.
            o.AtStart++;
            if (pin.Routed || Abs(pin.Metres - direct) > .01f) Fail(tag + ": arrival kept a trace");
        }
        else if (pin.Routed)
        {
            o.ExactRouted++;
            var line = pin.Line;
            if (!Finite(line)) Fail(tag + ": non-finite polyline");
            if (Gap(line[0].X, line[0].Z, s.X, s.Z) > 2.5f) Fail(tag + ": line does not start at the car");
            float end = Gap(line[^1].X, line[^1].Z, pin.X, pin.Z);
            if (end > 2.5f) Fail(tag + $": line ends {end:F2} m from the pin");
            o.PinToLine = float.IsNaN(o.PinToLine) ? end : Max(o.PinToLine, end);
            if (Abs(Length(line) - pin.Metres) > .01f) Fail(tag + ": displayed metres disagree with the line");
            o.MinMetres = Min(o.MinMetres, pin.Metres);
            o.MaxMetres = Max(o.MaxMetres, pin.Metres);
            if (startIndex == 0)
            {
                var (share, hits) = Corridor(line);
                o.SurfaceShare = share;
                o.WallHits = hits;
            }
            // Drive the shown line at 1 m steps. Guidance must stay and end in arrival.
            var copy = line.ToArray();
            float last = pin.Metres;
            bool arrived = false;
            for (int i = 1; i < copy.Length && !arrived; i++)
            {
                var a = copy[i - 1];
                var b = copy[i];
                float len = Gap(a.X, a.Z, b.X, b.Z);
                for (float t = 1; t <= len; t += 1)
                {
                    float x = a.X + t / len * (b.X - a.X), z = a.Z + t / len * (b.Z - a.Z);
                    pin.Update(x, z, false);
                    if (pin.Arrived) { arrived = true; break; }
                    if (!pin.Routed) { Fail(tag + $": guidance lost {pin.Metres:F1} m before the pin"); return; }
                    o.WorstRise = Max(o.WorstRise, pin.Metres - last);
                    last = pin.Metres;
                }
            }
            if (!arrived)
            {
                pin.Update(copy[^1].X, copy[^1].Z, false);
                arrived = pin.Arrived;
            }
            if (arrived) o.Arrived++;
            else Fail(tag + ": no arrival at the end of the line");
        }
        else if (Abs(pin.Metres - direct) > .01f) Fail(tag + ": unrouted distance is not the straight line");

        // On foot the same pin must give a straight line and no trace.
        pin.Update(s.X, s.Z, true);
        if (pin.Routed || Abs(pin.Metres - direct) > .01f) Fail(tag + ": walking kept a road trace");

        // Plain click with the 15 m snap, for comparison only.
        if (!pin.Set(d.X, d.Z, d.Name, true)) { Fail(tag + ": snapped selection refused"); return; }
        o.Snapped = pin.Snapped;
        o.SnapMetres = pin.Snapped ? Gap(pin.X, pin.Z, d.X, d.Z) : float.NaN;
        pin.Update(s.X, s.Z, false);
        if (pin.Routed) o.SnapRouted++;
        pin.Clear();
    }

    static string Status(Outcome o, int starts)
    {
        if (o.ExactRouted + o.AtStart == starts) return "routed";
        if (o.ExactRouted > 0) return "partial";
        if (o.SnapRouted == starts) return "direct; snap routes";
        return o.Snapped ? "direct; snap direct" : "direct only";
    }

    static int Main()
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        Console.OutputEncoding = Encoding.UTF8;
        map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));
        ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
        pin = new DrivePin(map, ground);
        walls = new SightLine(ground.Obstacles);
        var destinations = Collect(File.ReadAllText(Data("Streets.txt"), Encoding.UTF8),
                                   File.ReadAllText(Data("Places.txt"), Encoding.UTF8));
        int starts = map.Starts.Count;
        if (starts != 6) Fail($"expected six starts, found {starts}");
        if (destinations.Count != 64) Fail($"expected 64 directory rows, found {destinations.Count}");
        if (destinations.Count(d => d.Kind == "Road arrival") != 4) Fail("expected four road arrivals");

        Console.WriteLine($"{destinations.Count} directory rows × {starts} starts");
        Console.WriteLine("| Destination | Kind | Point x, z | Gold gap m | Ground | Exact pin | Routed starts | Route m (min–max) | Pin→line m | 15 m snap | Snap routes | Surface share ±0.915 m | Wall crossings | Worst rise m |");
        Console.WriteLine("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |");
        var groups = new SortedDictionary<string, List<string>>();
        foreach (var d in destinations)
        {
            var o = new Outcome();
            for (int i = 0; i < starts; i++) Probe(d, i, o);
            string status = Status(o, starts);
            if (!groups.TryGetValue(status, out var list)) groups[status] = list = new List<string>();
            list.Add($"{d.Name} ({d.Kind})");
            string range = o.ExactRouted > 0 ? $"{o.MinMetres:F0}–{o.MaxMetres:F0}" : "–";
            string share = float.IsNaN(o.SurfaceShare) ? "–" : $"{100 * o.SurfaceShare:F1} %";
            string snap = o.Snapped ? $"{o.SnapMetres:F1} m" : "none";
            string toLine = float.IsNaN(o.PinToLine) ? "–" : $"{o.PinToLine:F2}";
            string wallHits = o.ExactRouted > 0 ? $"{o.WallHits:F0}" : "–";
            string rise = o.ExactRouted > 0 ? $"{o.WorstRise:F2}" : "–";
            float gold = map.Closest(d.X, d.Z).Gap;
            var kind = ground.Sample(d.X, d.Z).Kind;
            if (d.Kind == "Road arrival")
            {
                if (o.ExactRouted != starts || o.Arrived != starts)
                    Fail($"{d.Name}: road arrival must route and arrive from all starts at the exact pin");
                if ((kind != DriveSurfaceKind.Asphalt && kind != DriveSurfaceKind.Cobble) ||
                    walls.Fraction(d.X, d.Z, d.X, d.Z) != 1)
                    Fail($"{d.Name}: road arrival must sit on clear road surface");
            }
            string routedStarts = o.AtStart > 0 ? $"{o.ExactRouted}/{starts} + {o.AtStart} at start" : $"{o.ExactRouted}/{starts}";
            Console.WriteLine($"| {d.Name} | {d.Kind} | {d.X:F1}, {d.Z:F1} | {gold:F1} | {kind} | {status} | {routedStarts} | {range} | {toLine} | {snap} | {o.SnapRouted}/{starts} | {share} | {wallHits} | {rise} |");
            if (o.ExactRouted > 0 && o.Arrived != o.ExactRouted) Fail($"{d.Name}: {o.ExactRouted - o.Arrived} routed starts without arrival");
        }
        Console.WriteLine();
        foreach (var g in groups)
            Console.WriteLine($"{g.Key} ({g.Value.Count}): {string.Join(", ", g.Value)}");
        Console.WriteLine();
        if (failures.Count == 0)
            Console.WriteLine("PASS  finite lines, endpoints within 2.5 m, metres match the line, arrival on every routed trip, walking and unrouted pins are straight lines");
        Console.WriteLine($"{failures.Count} invariant failures");
        return failures.Count == 0 ? 0 : 1;
    }
}
