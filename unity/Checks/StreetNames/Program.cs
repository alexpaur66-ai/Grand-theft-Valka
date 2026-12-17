using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

// Compiles the same C# file as the player. No Unity stubs and no network.
// The street table is checked against the raw OSM extract, the route and brute force.
static class Program
{
    static StreetNames names;
    static readonly List<Raw> raw = new List<Raw>();
    static readonly List<(float x, float z, string street)> route = new List<(float, float, string)>();

    sealed class Raw
    {
        public string Name;        // empty when unnamed
        public bool Walk, Drivable, Tunnel;
        public float[] X, Z;
    }

    static int Main()
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        Console.OutputEncoding = Encoding.UTF8;
        string Base(string file) => Path.Combine(AppContext.BaseDirectory, file);
        names = new StreetNames(File.ReadAllText(Base("Streets.txt"), Encoding.UTF8));
        LoadRaw(File.ReadAllText(Base("roads.json"), Encoding.UTF8), "features");
        LoadRaw(File.ReadAllText(Base("terminal.json"), Encoding.UTF8), "street", "yard", "south");
        LoadReturn(File.ReadAllLines(Base("link-path.csv")));
        LoadRoute(File.ReadAllText(Base("Route.csv"), Encoding.UTF8));
        Console.WriteLine($"{names.Names.Count - 1} names, {names.SegmentCount} segments, {raw.Count} raw features");

        Action[] tests = {
            CreditAndDiacritics, ExcludesUndergroundAndNonDriver, GridMatchesBruteForce, MatchesRawExtract,
            RouteBothDirections, DriveWithoutFlicker, StreetExtensions, JunctionHeading, CloseParallelStreets,
            UnnamedRoadsAreUnknown, TunnelsAreUnknown, FarAwayIsUnknown, NoAllocation, RejectsMalformedTables,
        };
        int failed = 0;
        foreach (var test in tests)
        {
            try { test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e.Message); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} street name checks passed");
        return failed == 0 ? 0 : 1;
    }

    static void Check(bool ok, string message) { if (!ok) throw new Exception(message); }

    static void LoadRaw(string json, params string[] groups)
    {
        using var doc = JsonDocument.Parse(json);
        foreach (var f in groups.SelectMany(group => doc.RootElement.GetProperty(group).EnumerateArray()))
        {
            string kind = f.GetProperty("kind").GetString(), detail = f.GetProperty("detail").GetString();
            string name = f.GetProperty("name").GetString() ?? "";
            bool tunnel = f.GetProperty("tunnel").GetBoolean();
            bool road = kind == "major_road" || kind == "minor_road" || kind == "other" && detail == "living_street";
            bool walk = kind == "path" && detail == "pedestrian" && name.Length > 0;
            var pts = f.GetProperty("xz").EnumerateArray().Select(p => (p[0].GetSingle(), p[1].GetSingle())).ToArray();
            raw.Add(new Raw
            {
                Name = name, Walk = walk && !road, Tunnel = tunnel, Drivable = !tunnel && (road || walk),
                X = pts.Select(p => p.Item1).ToArray(), Z = pts.Select(p => p.Item2).ToArray(),
            });
        }
    }

    static void LoadReturn(string[] rows)
    {
        var points = rows.Skip(1).Select(r => r.Split(','))
            .Select(c => (s: float.Parse(c[0]), x: float.Parse(c[1]), z: float.Parse(c[2]))).ToArray();
        // The 2 m road samples round the junction at the 154 m mark.
        foreach (var (name, span) in new[] {
            ("Franty Kocourka", points.Where(p => p.s <= 154)),
            ("Pod Kesnerkou", points.Where(p => p.s >= 154)),
        })
            raw.Add(new Raw { Name = name, Drivable = true,
                X = span.Select(p => p.x).ToArray(), Z = span.Select(p => p.z).ToArray() });
    }

    static void LoadRoute(string csv)
    {
        foreach (var line in csv.Split('\n').Skip(1))
        {
            if (line.Trim().Length == 0) continue;
            var c = line.TrimEnd('\r').Split(',');
            route.Add((float.Parse(c[1]), float.Parse(c[3]), c[4]));
        }
    }

    static float SegmentDistance(float x, float z, float ax, float az, float bx, float bz)
    {
        float dx = bx - ax, dz = bz - az, l2 = dx * dx + dz * dz;
        float t = l2 == 0 ? 0 : Math.Clamp(((x - ax) * dx + (z - az) * dz) / l2, 0, 1);
        return Sqrt(Sq(x - ax - t * dx) + Sq(z - az - t * dz));
    }

    static float Sq(float v) => v * v;

    /// <summary>Best and runner-up (different name) score over the raw, unsimplified extract.</summary>
    static (string name, float distance, float margin, bool edge) RawBest(float x, float z, float yaw)
    {
        bool edge = false;
        float hx = Sin(yaw * PI / 180), hz = Cos(yaw * PI / 180);
        var best = new Dictionary<string, (float score, float distance)>();
        foreach (var f in raw)
        {
            if (!f.Drivable) continue;
            for (int i = 0; i + 1 < f.X.Length; i++)
            {
                float d = SegmentDistance(x, z, f.X[i], f.Z[i], f.X[i + 1], f.Z[i + 1]);
                if (Abs(d - names.Reach) < 0.5f) edge = true;
                if (d > names.Reach) continue;
                float dx = f.X[i + 1] - f.X[i], dz = f.Z[i + 1] - f.Z[i], l = Sqrt(dx * dx + dz * dz);
                if (l == 0) continue;
                float s = d + (float.IsNaN(yaw) ? 0 : StreetNames.TurnWeight * Abs(hx * dz / l - hz * dx / l))
                    + (f.Walk ? StreetNames.PedestrianPenalty : 0) + (f.Name.Length == 0 ? StreetNames.UnnamedPenalty : 0);
                if (!best.TryGetValue(f.Name, out var b) || s < b.score) best[f.Name] = (s, d);
            }
        }
        if (best.Count == 0) return (null, float.PositiveInfinity, float.PositiveInfinity, edge);
        var order = best.OrderBy(p => p.Value.score).ToArray();
        float margin = order.Length > 1 ? order[1].Value.score - order[0].Value.score : float.PositiveInfinity;
        string name = order[0].Key.Length == 0 ? null : order[0].Key;
        return (name, order[0].Value.distance, margin, edge);
    }

    static float NearestRaw(float x, float z, Func<Raw, bool> which)
    {
        float best = float.PositiveInfinity;
        foreach (var f in raw)
            if (which(f))
                for (int i = 0; i + 1 < f.X.Length; i++)
                    best = Min(best, SegmentDistance(x, z, f.X[i], f.Z[i], f.X[i + 1], f.Z[i + 1]));
        return best;
    }

    static float Heading(float dx, float dz) => (Atan2(dx, dz) * 180 / PI + 360) % 360;

    static void CreditAndDiacritics()
    {
        Check(names.Credit.Contains("© OpenStreetMap contributors") && names.Credit.Contains("ODbL 1.0"), "ODbL credit");
        foreach (var n in new[] { "Plzeňská", "Radlická", "Křížová", "Na Konvářce", "Pod Děvínem", "náměstí 14. října", "Dobříšská", "Štefánikova" })
            Check(names.Names.Contains(n), "missing " + n);
        Check(names.Names.Skip(1).All(n => n.Normalize(NormalizationForm.FormC) == n), "names must be NFC");
        var m = names.Find(route[60].x, route[60].z, float.NaN);
        Check(m.Name == route[60].street, $"route point 60 expected {route[60].street}, got {m}");
        Console.WriteLine($"      sample: ({route[60].x:0}, {route[60].z:0}) -> {m}");
    }

    static void ExcludesUndergroundAndNonDriver()
    {
        var surface = raw.Where(f => f.Drivable && f.Name.Length > 0).Select(f => f.Name).ToHashSet();
        var other = raw.Where(f => f.Name.Length > 0 && !surface.Contains(f.Name)).Select(f => f.Name).Distinct().ToList();
        foreach (var n in other)
            Check(!names.Names.Contains(n), n + " must not be indexed (underground or non-driver only)");
        Check(other.Contains("tunel Mrázovka") && other.Contains("Metro B"), "expected underground names in the raw extract");
        Check(names.Names.Skip(1).ToHashSet().SetEquals(surface), "index names must equal surface street names");
        Console.WriteLine($"      excluded: {string.Join(", ", other)}");
    }

    static void GridMatchesBruteForce()
    {
        var rng = new Random(9);
        string[] current = { null, "Radlická", "Plzeňská", "Křížová", "Nonexistent" };
        for (int i = 0; i < 40000; i++)
        {
            float x = -500 + 900 * (float)rng.NextDouble(), z = -2250 + 2500 * (float)rng.NextDouble();
            float yaw = i % 7 == 0 ? float.NaN : 720 * (float)rng.NextDouble() - 360;
            string keep = current[i % current.Length];
            var a = names.Find(x, z, yaw, keep);
            var b = names.FindExhaustive(x, z, yaw, keep);
            Check(a.Name == b.Name && a.Distance.Equals(b.Distance) && a.Pedestrian == b.Pedestrian,
                $"grid {a} != brute force {b} at ({x}, {z}, {yaw})");
        }
    }

    static void MatchesRawExtract()
    {
        // Every sample near the network. The index is simplified to 0.25 m and rounded to 0.1 m,
        // so samples whose two best raw candidates score within 1 m are ambiguous and skipped.
        var rng = new Random(3);
        int compared = 0, skipped = 0, known = 0;
        var drivable = raw.Where(f => f.Drivable).ToArray();
        while (compared < 3000)
        {
            var f = drivable[rng.Next(drivable.Length)];
            int i = rng.Next(f.X.Length - 1);
            float t = (float)rng.NextDouble(), off = 30 * (float)rng.NextDouble() - 15;
            float dx = f.X[i + 1] - f.X[i], dz = f.Z[i + 1] - f.Z[i], l = Sqrt(dx * dx + dz * dz);
            if (l == 0) continue;
            float x = f.X[i] + t * dx + off * dz / l, z = f.Z[i] + t * dz - off * dx / l;
            float yaw = Heading(dx, dz) + (rng.Next(2) == 0 ? 180 : 0) + 40 * (float)rng.NextDouble() - 20;
            var r = RawBest(x, z, yaw);
            if (r.margin < 1 || r.edge) { skipped++; continue; }
            var m = names.Find(x, z, yaw);
            Check(m.Name == r.name, $"index {m} != raw {r.name ?? "unknown"} at ({x}, {z}, {yaw})");
            compared++;
            if (m.Known) known++;
        }
        Console.WriteLine($"      {compared} raw comparisons ({known} named), {skipped} ambiguous skipped");
    }

    static float RouteYaw(int i, bool reverse)
    {
        int a = Math.Max(0, i - 1), b = Math.Min(route.Count - 1, i + 1);
        float yaw = Heading(route[b].x - route[a].x, route[b].z - route[a].z);
        return reverse ? (yaw + 180) % 360 : yaw;
    }

    static void RouteBothDirections()
    {
        int agree = 0;
        var misses = new List<string>();
        for (int i = 0; i < route.Count; i++)
        {
            var (x, z, street) = route[i];
            var fwd = names.Find(x, z, RouteYaw(i, false));
            var back = names.Find(x, z, RouteYaw(i, true));
            Check(fwd.Name == back.Name, $"travel direction changed the name at route point {i}: {fwd} / {back}");
            if (fwd.Name == street) agree++;
            else misses.Add($"{i}:{street}->{fwd}");
        }
        Console.WriteLine($"      route agreement {agree}/{route.Count}; differences: {string.Join("; ", misses)}");
        Check(agree >= route.Count * 0.95f, "route street names disagree with the index");
    }

    static void DriveWithoutFlicker()
    {
        foreach (bool reverse in new[] { false, true })
        {
            string shown = null;
            var changes = new List<string>();
            int steps = 0;
            for (int k = 0; k + 1 < route.Count; k++)
            {
                int i = reverse ? route.Count - 1 - k : k, j = reverse ? i - 1 : i + 1;
                float dx = route[j].x - route[i].x, dz = route[j].z - route[i].z, l = Sqrt(dx * dx + dz * dz);
                float yaw = Heading(dx, dz);
                for (float s = 0; s < l; s += 1, steps++)
                {
                    // Wander up to 1.5 m either side of the centreline with a wobbling heading.
                    float side = 1.5f * Sin(steps * 0.13f), wobble = 8 * Sin(steps * 0.37f);
                    float x = route[i].x + dx * s / l + side * dz / l, z = route[i].z + dz * s / l - side * dx / l;
                    var m = names.Find(x, z, yaw + wobble, shown);
                    if (m.Known && m.Name != shown) { changes.Add($"{m.Name}@{steps}m"); shown = m.Name; }
                }
            }
            Console.WriteLine($"      {(reverse ? "reverse" : "forward")} drive {steps} m: {string.Join(" > ", changes)}");
            var expected = route.Select(p => p.street).Distinct().ToList();
            if (reverse) expected.Reverse();
            var collapsed = changes.Select(c => c.Substring(0, c.IndexOf('@'))).ToList();
            Check(collapsed.SequenceEqual(expected), $"expected {string.Join(" > ", expected)}");
        }
    }

    static void StreetExtensions()
    {
        // Cross the old 150 m clip in both directions. Check walking without a heading too.
        foreach (var (street, x, z, yaw) in new[] {
            ("Na Konvářce", 35.11f, -2100.49f, 157f),
            ("Na Konvářce", 40.12f, -2112.07f, 165f),
            ("Na Konvářce", 45.69f, -2133.14f, 174f),
            ("Na Konvářce", 47.40f, -2149f, 174f),
            ("Ostrovského", 64.59f, -316.79f, 79f),
            ("Nádražní", 163.97f, -352.40f, 155f),
            ("Za Ženskými domovy", 84.37f, -407.08f, 78f),
        })
            foreach (float heading in new[] { yaw, yaw + 180, float.NaN })
            {
                var match = names.Find(x, z, heading);
                Check(match.Name == street && match.Distance < .3f && !match.Pedestrian,
                    $"expected {street} at ({x}, {z}, {heading}), got {match}");
            }
        foreach (Raw link in raw.Skip(raw.Count - 2))
        for (int i = 3; i < link.X.Length - 3; ++i)
        {
            float yaw = Atan2(link.X[i+1] - link.X[i-1], link.Z[i+1] - link.Z[i-1]) * 180 / PI;
            foreach (float heading in new[] { yaw, yaw + 180, float.NaN })
                Check(names.Find(link.X[i], link.Z[i], heading).Name == link.Name,
                      $"Missing {link.Name} on return sample {i} at {heading} degrees");
        }
        // An unnamed service lane runs within reach of Ostrovského.
        var yard = names.Find(112, -312.3f, 118, "Ostrovského");
        Check(!yard.Known, $"unnamed service lane picked up {yard}");
    }

    // Different named road segments that meet at more than 50 degrees.
    static IEnumerable<(float x, float z, string a, float yawA, string b, float yawB)> Junctions()
    {
        var roads = raw.Where(f => f.Drivable && !f.Walk && f.Name.Length > 0).ToArray();
        var seen = new HashSet<string>();
        foreach (var f in roads)
            foreach (int end in new[] { 0, f.X.Length - 1 })
            {
                float x = f.X[end], z = f.Z[end];
                int inner = end == 0 ? 1 : end - 1;
                float yawA = Heading(f.X[inner] - x, f.Z[inner] - z);
                foreach (var g in roads)
                {
                    if (g.Name == f.Name) continue;
                    for (int i = 0; i + 1 < g.X.Length; i++)
                    {
                        if (SegmentDistance(x, z, g.X[i], g.Z[i], g.X[i + 1], g.Z[i + 1]) > 0.5f) continue;
                        // Point into the longer part of g's segment, so a step from the junction stays on g.
                        bool forward = Sq(g.X[i + 1] - x) + Sq(g.Z[i + 1] - z) >= Sq(g.X[i] - x) + Sq(g.Z[i] - z);
                        float yawB = forward ? Heading(g.X[i + 1] - x, g.Z[i + 1] - z) : Heading(g.X[i] - x, g.Z[i] - z);
                        float angle = Abs(Sin((yawA - yawB) * PI / 180));
                        if (angle < Sin(50 * PI / 180)) continue;
                        if (seen.Add($"{f.Name}|{g.Name}|{Round(x)}|{Round(z)}"))
                            yield return (x, z, f.Name, yawA, g.Name, yawB);
                    }
                }
            }
    }

    static void JunctionHeading()
    {
        int n = 0;
        var failures = new List<string>();
        foreach (var j in Junctions())
        {
            n++;
            // Stand 2 m into each street from the junction point, facing along it, both ways.
            foreach (var (name, yaw) in new[] { (j.a, j.yawA), (j.b, j.yawB) })
                foreach (float turn in new[] { 0f, 180f })
                {
                    float y = yaw + turn;
                    float x = j.x + 2 * Sin(yaw * PI / 180), z = j.z + 2 * Cos(yaw * PI / 180);
                    var m = names.Find(x, z, y);
                    if (m.Name != name) failures.Add($"({j.x:0},{j.z:0}) {name}@{y % 360:0} got {m}");
                }
        }
        Console.WriteLine($"      {n} junctions, {4 * n - failures.Count}/{4 * n} heading checks; {string.Join("; ", failures)}");
        Check(n >= 20, "too few junctions found");
        Check(failures.Count <= n / 20, "heading should decide the street at junctions");
    }

    static void CloseParallelStreets()
    {
        var roads = raw.Where(f => f.Drivable && !f.Walk && f.Name.Length > 0).ToArray();
        int pairs = 0;
        var found = new HashSet<string>();
        foreach (var f in roads)
            for (int i = 0; i + 1 < f.X.Length; i++)
            {
                float mx = (f.X[i] + f.X[i + 1]) / 2, mz = (f.Z[i] + f.Z[i + 1]) / 2;
                float yaw = Heading(f.X[i + 1] - f.X[i], f.Z[i + 1] - f.Z[i]);
                float l = Sqrt(Sq(f.X[i + 1] - f.X[i]) + Sq(f.Z[i + 1] - f.Z[i]));
                if (l < 4) continue;
                foreach (var g in roads)
                {
                    if (g.Name == f.Name) continue;
                    for (int k = 0; k + 1 < g.X.Length; k++)
                    {
                        float d = SegmentDistance(mx, mz, g.X[k], g.Z[k], g.X[k + 1], g.Z[k + 1]);
                        if (d < 5 || d > 25) continue;
                        float other = Heading(g.X[k + 1] - g.X[k], g.Z[k + 1] - g.Z[k]);
                        if (Abs(Sin((yaw - other) * PI / 180)) > Sin(20 * PI / 180)) continue;
                        // Parallel and alongside: the foot of the perpendicular lies inside g.
                        if (Abs(d - PerpendicularDistance(mx, mz, g.X[k], g.Z[k], g.X[k + 1], g.Z[k + 1])) > 0.01f) continue;
                        if (NearestRaw(mx, mz, h => h.Drivable && h.Name == f.Name) > 0.01f) continue;
                        pairs++;
                        foreach (float turn in new[] { 0f, 180f })
                        {
                            var m = names.Find(mx, mz, yaw + turn);
                            Check(m.Name == f.Name, $"{f.Name} beside {g.Name} ({d:0.0} m) at ({mx:0.0},{mz:0.0}) got {m}");
                        }
                        found.Add($"{f.Name}/{g.Name} {d:0} m");
                    }
                }
            }
        Console.WriteLine($"      {pairs} parallel samples, e.g. {string.Join(", ", found.Take(6))}");
        Check(pairs >= 5, "no close parallel streets exercised");
    }

    static float PerpendicularDistance(float x, float z, float ax, float az, float bx, float bz)
    {
        float dx = bx - ax, dz = bz - az, l = Sqrt(dx * dx + dz * dz);
        return Abs((x - ax) * dz - (z - az) * dx) / l;
    }

    static void UnnamedRoadsAreUnknown()
    {
        int n = 0;
        foreach (var f in raw.Where(f => f.Drivable && f.Name.Length == 0))
            for (int i = 0; i + 1 < f.X.Length; i++)
            {
                float x = (f.X[i] + f.X[i + 1]) / 2, z = (f.Z[i] + f.Z[i + 1]) / 2;
                float yaw = Heading(f.X[i + 1] - f.X[i], f.Z[i + 1] - f.Z[i]);
                float named = NearestRaw(x, z, h => h.Drivable && h.Name.Length > 0);
                if (named < StreetNames.TurnWeight + StreetNames.PedestrianPenalty + StreetNames.UnnamedPenalty + 1) continue;
                n++;
                foreach (float turn in new[] { 0f, 180f })
                {
                    var m = names.Find(x, z, yaw + turn);
                    Check(!m.Known, $"unnamed road at ({x:0.0},{z:0.0}) named {m} (named road {named:0.0} m away)");
                }
            }
        Console.WriteLine($"      {n} unnamed road samples report unknown");
        Check(n >= 50, "too few unnamed samples");
    }

    static void TunnelsAreUnknown()
    {
        int n = 0;
        foreach (var f in raw.Where(f => f.Tunnel))
            for (int i = 0; i + 1 < f.X.Length; i++)
            {
                float x = (f.X[i] + f.X[i + 1]) / 2, z = (f.Z[i] + f.Z[i + 1]) / 2;
                var m = names.Find(x, z, float.NaN);
                Check(m.Name != f.Name || f.Name.Length == 0 || NearestRaw(x, z, h => h.Drivable && h.Name == f.Name) <= names.Reach,
                    $"underground {f.Name} reported at ({x:0},{z:0})");
                if (NearestRaw(x, z, h => h.Drivable) > names.Reach) { Check(!m.Known, $"tunnel only at ({x:0},{z:0}) gave {m}"); n++; }
            }
        Console.WriteLine($"      {n} tunnel-only samples report unknown");
        Check(n >= 5, "too few tunnel samples");
    }

    static void FarAwayIsUnknown()
    {
        Check(!names.Find(0, 5000, 0).Known, "far north");
        Check(!names.Find(float.NaN, 0, 0).Known && !names.Find(0, float.PositiveInfinity, 0).Known, "invalid input");
        // Step sideways off a quiet street until the name drops.
        var (x, z, street) = route[100];
        float yaw = RouteYaw(100, false), rx = Cos(yaw * PI / 180), rz = -Sin(yaw * PI / 180);
        float last = 0;
        for (float d = 0; d < 60; d += 0.5f)
            if (names.Find(x + d * rx, z + d * rz, yaw).Known) last = d;
        float nearest = NearestRaw(x + (last + 0.5f) * rx, z + (last + 0.5f) * rz, h => h.Drivable);
        Console.WriteLine($"      {street}: known up to {last} m to the side, then unknown ({nearest:0.0} m from any road)");
        Check(nearest >= names.Reach - 0.5f, "unknown must mean far from the network");
        Check(last >= 8 && last <= 40, "reach should cover the street width");
    }

    static void NoAllocation()
    {
        names.Find(1, 1, 1, "Radlická");
        long before = GC.GetAllocatedBytesForCurrentThread();
        float sum = 0;
        for (int i = 0; i < 20000; i++)
        {
            var (x, z, street) = route[i % route.Count];
            sum += names.Find(x + i % 9, z - i % 5, i, street).Distance;
        }
        long allocated = GC.GetAllocatedBytesForCurrentThread() - before;
        Check(allocated == 0, $"Find allocated {allocated} bytes");
        Check(!float.IsNaN(sum), "sum");
    }

    static void RejectsMalformedTables()
    {
        const string head = "streetnames,1\ncredit,© OpenStreetMap contributors, ODbL 1.0\nunit,0.1\nname,Křížová\n";
        var ok = new StreetNames(head + "line,1,0,0,0,100,0\n");
        Check(ok.Find(5, 0.5f, 90).Name == "Křížová", "minimal table");
        Check(!ok.Find(5, 0.5f + StreetNames.DefaultReach + 1, 90).Known, "minimal reach");
        var bad = new[] {
            "", "streetnames,2\n", head, head.Replace("credit", "note") + "line,1,0,0,0,1,0\n",
            head + "line,2,0,0,0,1,0\n", head + "line,0,1,0,0,1,0\n", head + "line,1,0,0,0,0,0\n",
            head + "line,1,0,0,0,1\n", head + "line,1,0,x,0,1,0\n", head + "line,1,0,0,0,1,0\nname,Late\n",
            head + "bogus,1\n", head.Replace("unit,0.1\n", "") + "line,1,0,0,0,1,0\n",
        };
        foreach (var table in bad)
        {
            try { new StreetNames(table); }
            catch (InvalidDataException) { continue; }
            throw new Exception("accepted malformed table: " + table.Replace("\n", "\\n"));
        }
        try { new StreetNames(head + "line,1,0,0,0,1,0\n", 0); throw new Exception("accepted zero reach"); }
        catch (ArgumentOutOfRangeException) { }
    }
}
