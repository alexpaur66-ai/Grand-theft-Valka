using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Numerics;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

// Production Wayfinding, DrivePin and PinTurns with the four-block return installed.
// PREBAKE: missing paving along the new centrelines is supplied by PreBake.cs.
// Otherwise: the shipped Ground.bytes as it is today (the "unavailable road" case).
// Map data © OpenStreetMap contributors, ODbL 1.0 (via #324 at 9ee85cd).
static class Check
{
    static string Data(string f) => Path.Combine(AppContext.BaseDirectory, f);
    static readonly FreeDriveMap map = new(File.ReadAllText(Data("Route.csv")));
    static readonly DistrictGround ground = new(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly List<(float s, Vector2 p, string street)> loop = new();
    static int failures;
    static readonly List<string> lines = new();

    static int pending;
    static void Require(bool ok, string what)
    {
        if (!ok) { failures++; pending++; Console.WriteLine("FAIL  " + what); }
    }

    // Report a group as passed only if none of its requirements failed.
    static void Pass(string what)
    {
        if (pending == 0) { lines.Add(what); Console.WriteLine("PASS  " + what); }
        pending = 0;
    }

    static void Drive(DrivePin pin, float total, out long bytes, out int n, out double us)
    {
        n = 0;
        var sw = Stopwatch.StartNew(); // allocated before the count starts
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (float s = 0; s < total - 20; s += .25f, n++) { var p = At(s); pin.Update(p.X, p.Y, false); }
        bytes = GC.GetAllocatedBytesForCurrentThread() - before;
        us = sw.Elapsed.TotalMilliseconds * 1000 / n;
    }

    static Vector2 At(float s)
    {
        for (int i = 1; i < loop.Count; i++)
            if (s <= loop[i].s)
            {
                float t = (s - loop[i - 1].s) / (loop[i].s - loop[i - 1].s);
                return Vector2.Lerp(loop[i - 1].p, loop[i].p, t);
            }
        return loop[^1].p;
    }

    static float Heading(float s)
    {
        var d = At(Min(s + 1, loop[^1].s)) - At(Max(s - 1, 0));
        return Atan2(d.X, d.Y) * 180 / PI;
    }

    static float Length(IReadOnlyList<(float X, float Z)> l)
    {
        float m = 0;
        for (int i = 1; i < l.Count; i++) m += Vector2.Distance(new(l[i].X, l[i].Z), new(l[i - 1].X, l[i - 1].Z));
        return m;
    }

    static float MinDistance(IReadOnlyList<(float X, float Z)> l, Vector2 a, Vector2 b)
    {
        float best = float.MaxValue;
        for (int i = 0; i < l.Count; i++)
        {
            var p = new Vector2(l[i].X, l[i].Z);
            var d = b - a;
            float t = Max(0, Min(1, Vector2.Dot(p - a, d) / d.LengthSquared()));
            best = Min(best, Vector2.Distance(p, a + t * d));
        }
        return best;
    }

    static void Main()
    {
        using (var doc = JsonDocument.Parse(File.ReadAllText(Data("graph.json"))))
            foreach (var p in doc.RootElement.GetProperty("line").EnumerateArray())
                loop.Add((p.GetProperty("s").GetSingle(),
                          new Vector2(p.GetProperty("x").GetSingle(), p.GetProperty("z").GetSingle()),
                          p.GetProperty("street").GetString()));
        float total = loop[^1].s, mid = 860f; // Vrázova, inside the atlas
        var probe = new Wayfinding(map, ground);
        var scratch = new List<(float X, float Z)>(384);

        // Which metres of the loop the shipped ground already supports (1 m steps).
        int paved = 0, samples = 0;
        var holes = new List<(float from, float to)>();
        for (float s = 0; s <= total; s += 1, samples++)
        {
            var p = At(s);
            bool ok = probe.TryRoute(p.X, p.Y, p.X, p.Y, scratch, out _);
            if (ok) paved++;
            else if (holes.Count > 0 && holes[^1].to >= s - 1) holes[^1] = (holes[^1].from, s);
            else holes.Add((s, s));
        }
        Console.WriteLine($"INFO  Routable on the loop: {paved}/{samples} one-metre samples; gaps:");
        foreach (var (a, b) in holes) Console.WriteLine($"INFO    s {a:F0}–{b:F0} ({b - a + 1:F0} m)");
#if PREBAKE
        for (int i = 1; i < loop.Count; i++)
        {
            foreach (var (a, b) in holes)
                if (loop[i].s >= a - 2 && loop[i - 1].s <= b + 2) { PreBake.Segments.Add((loop[i - 1].p, loop[i].p)); break; }
        }
        Console.WriteLine($"INFO  PREBAKE paving stand-in on {PreBake.Segments.Count} centreline segments");
#endif
        var pin = new DrivePin(map, ground);
        Vector2 andel = new(map.At(0).X, map.At(0).Z), midP = At(mid);
        var konvarce = map.At(2427.234f);
        var busA = new Vector2(146.95f, 29.42f); var busB = new Vector2(39.14f, 13.63f);

#if PREBAKE
        // 1. Anděl to the midpoint (Vrázova, s 860).
        pin.Set(midP.X, midP.Y, "Vrázova", true);
        pin.Update(andel.X, andel.Y, false);
        float expect = 565.637f + mid;
        Require(pin.Routed && Abs(pin.Metres - expect) < 3, $"Anděl→midpoint {pin.Metres:F1} m, expected ≈{expect:F1}");
        float bus = MinDistance(pin.Line, busA, busB);
        Require(bus > 20, $"route comes {bus:F1} m from the Lidická busway");
        Pass($"Anděl → midpoint routed {pin.Metres:F1} m (gold 565.6 + loop {mid:F1}); nearest point to the Lidická busway {bus:F1} m");

        // 2. Midpoint back uphill to Na Konvářce and back to Anděl: leave at the loop's end (Karla Engliše).
        pin.Set(konvarce.X, konvarce.Z, "Na Konvářce", true);
        pin.Update(midP.X, midP.Y, false);
        expect = total - mid + (2427.234f - 455);
        Require(pin.Routed && Abs(pin.Metres - expect) < 3, $"midpoint→Na Konvářce {pin.Metres:F1}, expected ≈{expect:F1}");
        float up = pin.Metres;
        pin.Set(andel.X, andel.Y, "Anděl", true);
        pin.Update(midP.X, midP.Y, false);
        expect = total - mid + 455;
        Require(pin.Routed && Abs(pin.Metres - expect) < 3, $"midpoint→Anděl {pin.Metres:F1}, expected ≈{expect:F1}");
        Pass($"Midpoint → Na Konvářce {up:F1} m and midpoint → Anděl {pin.Metres:F1} m, both via Bozděchova and Karla Engliše");

        // 3. Wrong-way avoidance: a pin 40 m behind on the one-way loop goes round, never back.
        int wrong = 0, checkedPairs = 0;
        for (float s = 340; s < total - 150; s += 37)
        {
            if (s > 880 && s < 1060) continue; // the stretch beside the atlas edge, see below
            var a = At(s); var b = At(s - 40);
            pin.Set(b.X, b.Y, "behind", true);
            pin.Update(a.X, a.Y, false);
            if (!pin.Routed) continue;
            checkedPairs++;
            var first = new Vector2(pin.Line[1].X - pin.Line[0].X, pin.Line[1].Z - pin.Line[0].Z);
            var ahead = At(s + 1) - At(s - 1);
            if (pin.Metres < 200 || Vector2.Dot(first, ahead) < 0) wrong++;
        }
        Require(checkedPairs > 20 && wrong == 0, $"wrong-way traces {wrong}/{checkedPairs}");
        Pass($"Wrong-way avoidance: {checkedPairs} pins 40 m behind on the loop all routed forward round the block, 0 against the one-way");

        // 3b. The loop runs along the atlas east edge (East = 336, recovery inset 10 m).
        int edgeMetres = 0;
        float maxX = float.MinValue;
        for (float s = 0; s <= total; s += 1)
        {
            var p = At(s); maxX = Max(maxX, p.X);
            if (FreeDriveMap.NeedsRecovery(p.X, p.Y, false)) edgeMetres++;
        }
        Console.WriteLine($"INFO  {edgeMetres} m of the loop need driving recovery (x up to {maxX:F2}, atlas East {FreeDriveMap.East})");
        Require(edgeMetres > 0, "expected the recorded edge conflict");
        Pass($"Atlas edge measured: {edgeMetres} m of Vrázova, Svornosti and Jindřicha Plachty trigger FreeDriveMap.NeedsRecovery");

        // 4. Turn cues approaching each corner of the four blocks, heading along the loop.
        pin.Set(midP.X, midP.Y, "Vrázova", true);
        var firstSeen = new Dictionary<string, (float metres, string action)>();
        string lastKey = null;
        for (float s = 280; s < mid - 5; s += .5f)
        {
            var p = At(s);
            pin.Update(p.X, p.Y, false);
            var cue = PinTurns.Next(pin.Line, Heading(s));
            if (!cue.Visible) continue;
            float at = s + cue.Metres;
            int i = 1; while (i < loop.Count - 1 && loop[i].s < at - 6) i++;
            string key = $"{loop[i].street} s≈{loop[i].s:F0}";
            if (key == lastKey) continue;
            lastKey = key;
            if (!firstSeen.ContainsKey(key)) firstSeen[key] = (cue.Metres, cue.Label);
        }
        foreach (var kv in firstSeen) Console.WriteLine($"INFO  cue {kv.Value.action,-11} first shown {kv.Value.metres,6:F1} m before {kv.Key}");
        Require(firstSeen.Count >= 4, "fewer than four corner cues");
        Pass($"Turn cues: {firstSeen.Count} distinct corners cued between Ostrovského and the midpoint");

        // 4b. Shared prefix: the loop repeats the Na Knížecí branch from Radlická to the fork.
        // Nearest keeps the earlier road on ties, so a car there is traced back via Radlická.
        foreach (float sp in new[] { 60f, 150f, 280f })
        {
            pin.Set(midP.X, midP.Y, "Vrázova", true);
            var q = At(sp);
            pin.Update(q.X, q.Y, false);
            Console.WriteLine($"INFO  car on Ostrovského at loop s {sp}: traced {pin.Metres:F1} m, along the loop {mid - sp:F1} m");
        }
        Pass("Shared Ostrovského prefix measured (see README)");

        // 5. Reverse heading on Na Bělidle: advise turning back.
        pin.Set(midP.X, midP.Y, "Vrázova", true);
        var nb = At(610);
        pin.Update(nb.X, nb.Y, false);
        var back = PinTurns.Next(pin.Line, Heading(610) + 180);
        Require(back.Visible && back.Action == "TURN BACK", $"heading west on Na Bělidle gave '{back.Label}'");
        Pass("Facing west on one-way Na Bělidle with the pin ahead: TURN BACK");

        // 6. Self-crossing at Nádražní / Jindřicha Plachty (the loop passes the node twice).
        var node = new Vector2(88.52f, -181.03f);
        pin.Set(node.X, node.Y, "Nádražní", true);
        var app = At(1245);
        pin.Update(app.X, app.Y, false);
        Console.WriteLine($"INFO  pin on the shared node from 11 m west along Plachty: {pin.Metres:F1} m routed (direct {Vector2.Distance(app, node):F1} m)");
        Pass($"Self-crossing node measured: {pin.Metres:F1} m routed vs {Vector2.Distance(app, node):F1} m direct (see README)");
#endif
        // 7. Foot access: walking clears the trace and shows the direct distance.
        pin.Set(midP.X, midP.Y, "Vrázova", true);
        var w = At(900);
        pin.Update(w.X, w.Y, true);
        Require(!pin.Routed && Abs(pin.Metres - Vector2.Distance(w, new(pin.X, pin.Z))) < .01f, "on foot kept a road trace");
        Pass("On foot: no road trace, direct distance only");

        // 8. Parallel carriageways on Lidická: clicks on the busway and the service way do not snap to the loop.
        foreach (var (name, x, z) in new[] { ("busway", 93.0f, 21.5f), ("service way", 94.3f, 18.4f), ("Staropramenná north", 223.6f, -5f) })
        {
            bool snapped = pin.Set(x, z, name, true) && pin.Snapped;
            pin.Update(At(700).X, At(700).Y, false);
            Require(!snapped && !pin.Routed, $"{name} click snapped or routed");
        }
        var off = At(860) + new Vector2(0, 3);
        bool snapV = pin.Set(off.X, off.Y, "Vrázova", true) && pin.Snapped;
        float snapErr = Vector2.Distance(new(pin.X, pin.Z), At(860));
#if PREBAKE
        Require(snapV && snapErr < .5f, $"Vrázova click snapped {snapV} error {snapErr:F2}");
#endif
        Pass($"Lidická busway, service way and Staropramenná north clicks stay unsnapped and unrouted; Vrázova click 3 m off snaps {(snapV ? "onto Vrázova" : "nowhere")}");

        // 9. Rerouting: leaving the loop by 6 m drops the trace; returning restores it.
        pin.Set(midP.X, midP.Y, "Vrázova", true);
        var on = At(870); var side = On(870, 6);
        pin.Update(side.X, side.Y, false);
        bool dropped = !pin.Routed;
        pin.Update(on.X, on.Y, false);
#if PREBAKE
        Require(dropped && pin.Routed, "off-road / back-on rerouting");
#else
        Require(dropped && !pin.Routed, "unbaked Vrázova should stay direct");
#endif
        Pass($"Rerouting: 6 m off Vrázova drops the trace; back on the centreline it is {(pin.Routed ? "restored" : "direct (no paving yet)")}");

        // 10. Stale pin and unavailable road: invalid player, cleared pin, unpaved street.
        pin.Update(float.NaN, 0, false);
        Require(!pin.Routed && pin.Metres == 0, "NaN player kept a trace");
        pin.Clear(); pin.Update(on.X, on.Y, false);
        Require(!pin.Active && !pin.Routed, "cleared pin routed");
        var cut = At(655.68f + 20);
        pin.Set(cut.X, cut.Y, "Na Bělidle", true);
        pin.Update(andel.X, andel.Y, false);
#if PREBAKE
        Require(pin.Routed, "pin 20 m past the old cut not routed with paving stand-in");
#else
        Require(!pin.Routed && pin.Metres > 0, "pin 20 m past the cut routed on unpaved ground");
#endif
        Pass($"Stale/unavailable: NaN player and cleared pin leave no trace; pin 20 m past the old Na Bělidle cut {(pin.Routed ? $"routed {pin.Metres:F1} m" : $"direct {pin.Metres:F1} m (road not baked)")}");

        // 11. Allocation over a full loop drive at 0.25 m.
        pin.Set(At(total - 1).X, At(total - 1).Y, "Karla Engliše", true);
        for (float s = 0; s < total - 20; s += .25f) { var p = At(s); pin.Update(p.X, p.Y, false); }
        Drive(pin, total, out _, out _, out _);
        Drive(pin, total, out long a2, out int n, out double us);
        Require(a2 == 0, $"{a2} B allocated driving the loop");
        Pass($"Loop drive at 0.25 m (second pass): {n} updates, {a2} B allocated, {us:F2} µs/update");

        Console.WriteLine(failures == 0 ? $"ALL PASS ({lines.Count})" : $"{failures} FAILED");
        Environment.Exit(failures == 0 ? 0 : 1);
    }

    static Vector2 On(float s, float left)
    {
        var d = Vector2.Normalize(At(s + 1) - At(s - 1));
        return At(s) + left * new Vector2(-d.Y, d.X);
    }
}
