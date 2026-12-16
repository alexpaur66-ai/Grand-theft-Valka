using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using PragueDrive;
using static System.MathF;

// Compiles the same TurnCues.cs and FreeDriveMap.cs as the player and reads the real Route.csv.
// Turn signs are cross-checked against vertex headings computed here from the CSV,
// independently of the map's interpolation.
static class Program
{
    static FreeDriveMap map;
    static TurnCues cues;
    static string table;

    static int Main()
    {
        table = File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Route.csv"));
        map = new FreeDriveMap(table);
        cues = new TurnCues(map);
        Action[] tests = {
            DerivedFromRoute, Forward, Reverse, JunctionJitter, DrivingAway, SharpBends,
            SyntheticCorners, Endpoints, ResetClearsHysteresis, InvalidInput, NoAllocations, Examples,
            OppositeNeighbourNearCorner
        };
        int failed = 0;
        foreach (var test in tests)
        {
            try { cues.Reset(); test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} navigation checks passed");
        return failed == 0 ? 0 : 1;
    }

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    static void Near(float actual, float wanted, float tolerance, string what) =>
        Check(Abs(actual - wanted) <= tolerance, $"{what}: expected {wanted} ± {tolerance}, received {actual}");

    // A car on the line at a station, optionally offset to the right of travel and rotated.
    static TurnCue Drive(TurnCues c, float station, bool reverse, float lateral = 0, float yawOffset = 0)
    {
        var p = map.At(station, reverse);
        float r = p.Yaw * (PI / 180);
        return c.Update(p.X + lateral * Cos(r), p.Z - lateral * Sin(r), p.Yaw + yawOffset);
    }

    struct Row { public float S, X, Z; public string Street; }

    static List<Row> Rows(string csv)
    {
        var rows = new List<Row>();
        foreach (var line in csv.Split('\n'))
        {
            var cells = line.Trim().Split(',');
            if (cells.Length != 5 || cells[0].TrimStart('﻿') == "s") continue;
            rows.Add(new Row
            {
                S = float.Parse(cells[0], CultureInfo.InvariantCulture),
                X = float.Parse(cells[1], CultureInfo.InvariantCulture),
                Z = float.Parse(cells[3], CultureInfo.InvariantCulture),
                Street = cells[4]
            });
        }
        return rows;
    }

    // Sum of vertex deflections within ±range of a station, straight from the CSV. Positive is right.
    static float VertexTurn(List<Row> rows, float station, float range)
    {
        float sum = 0;
        for (int i = 1; i + 1 < rows.Count; ++i)
        {
            if (Abs(rows[i].S - station) > range) continue;
            float a = Atan2(rows[i].X - rows[i - 1].X, rows[i].Z - rows[i - 1].Z);
            float b = Atan2(rows[i + 1].X - rows[i].X, rows[i + 1].Z - rows[i].Z);
            float d = (b - a) * (180 / PI);
            while (d > 180) d -= 360;
            while (d <= -180) d += 360;
            sum += d;
        }
        return sum;
    }

    static void DerivedFromRoute()
    {
        var rows = Rows(table);
        Check(rows.Count > 100 && Abs(rows[rows.Count - 1].S - map.Length) < .001f, "Route rows disagree with map");
        // Every street change in the CSV is a junction at its vertex, with the right names.
        var changes = new List<int>();
        for (int i = 1; i < rows.Count; ++i) if (rows[i].Street != rows[i - 1].Street) changes.Add(i);
        int junctions = 0;
        foreach (var t in cues.Turns) if (t.Junction) ++junctions;
        Check(changes.Count == 4 && junctions == changes.Count, $"Expected 4 junctions, found {junctions}");
        foreach (int i in changes)
        {
            RouteTurn match = default;
            foreach (var t in cues.Turns) if (t.Junction && Abs(t.Station - rows[i].S) < .01f) match = t;
            Check(match.Junction, $"No junction at {rows[i].S}");
            Check(match.Before == rows[i - 1].Street && match.After == rows[i].Street, $"Wrong names at {rows[i].S}");
            float vertex = VertexTurn(rows, rows[i].S, TurnCues.MergeRange + TurnCues.Window);
            if (Abs(match.Angle) >= TurnCues.TurnDegrees)
                Check(Sign(vertex) == Sign(match.Angle), $"Junction sign disagrees with CSV at {rows[i].S}");
        }
        // Consistent with docs/PLAN.md: a left turn out of Plzeňská onto Radlická.
        Check(cues.Turns[0].After == "Radlická" && cues.Turns[0].Kind(false) == CueKind.Left, "First turn should be left");
        for (int i = 1; i < cues.Turns.Count; ++i)
            Check(cues.Turns[i].Station > cues.Turns[i - 1].Station + 2 * TurnCues.PassMargin, "Turns overlap");
        foreach (var t in cues.Turns)
        {
            CueKind up = t.Kind(false), down = t.Kind(true);
            Check(up != CueKind.None && down != CueKind.None, "Turn without a cue");
            Check(up == CueKind.Left ? down == CueKind.Right : up == CueKind.Right ? down == CueKind.Left : down == CueKind.Continue,
                  "Reverse not mirrored");
            Console.WriteLine($"      {t.Station,8:F1} m {t.Angle,7:F1}°  {t.Before} → {t.After}  uphill {up}, downhill {down}");
        }
    }

    static List<TurnCue> Sweep(bool reverse, float lateral = 0)
    {
        var c = new TurnCues(map);
        var seen = new List<TurnCue>();
        const float step = .5f;
        int n = (int)(map.Length / step);
        for (int k = 0; k <= n; ++k)
        {
            float s = reverse ? map.Length - k * step : k * step;
            var cue = Drive(c, s, reverse, lateral);
            Check(cue.Visible && cue.Reverse == reverse, $"Cue hidden or wrong direction at {s}");
            float expected = reverse ? Max(0, s - cue.Station) : Max(0, cue.Station - s);
            // Off the centre line the nearest station shifts near corners by up to lateral·tan(angle/2).
            Near(cue.Metres, expected, .25f + 3 * Abs(lateral), $"Metres at {s}");
            if (seen.Count == 0 || seen[seen.Count - 1].Station != cue.Station) seen.Add(cue);
            else
            {
                Check(cue.Metres <= seen[seen.Count - 1].Metres + .3f + 3 * Abs(lateral), $"Distance grew at {s}");
                seen[seen.Count - 1] = cue;
            }
        }
        return seen;
    }

    static void Forward()
    {
        foreach (float lateral in new[] { 0f, 1.62f, -3f })
        {
            var seen = Sweep(false, lateral);
            Check(seen.Count == cues.Turns.Count + 1, $"Expected {cues.Turns.Count + 1} cues, saw {seen.Count}");
            for (int i = 0; i < cues.Turns.Count; ++i)
            {
                var t = cues.Turns[i];
                Check(seen[i].Station == t.Station && seen[i].Kind == t.Kind(false) && seen[i].Street == t.After,
                      $"Forward cue {i} wrong");
                Near(seen[i].Degrees, t.Angle, .001f, "Forward degrees");
            }
            Check(seen[seen.Count - 1].Kind == CueKind.End && seen[seen.Count - 1].Street == "Pod Děvínem", "No end cue");
        }
    }

    static void Reverse()
    {
        var seen = Sweep(true);
        Check(seen.Count == cues.Turns.Count + 1, "Wrong number of reverse cues");
        for (int i = 0; i < cues.Turns.Count; ++i)
        {
            var t = cues.Turns[cues.Turns.Count - 1 - i];
            Check(seen[i].Station == t.Station && seen[i].Kind == t.Kind(true) && seen[i].Street == t.Before,
                  $"Reverse cue {i} wrong");
            Near(seen[i].Degrees, -t.Angle, .001f, "Reverse degrees");
        }
        Check(seen[seen.Count - 1].Kind == CueKind.End && seen[seen.Count - 1].Street == "Plzeňská", "No end cue at Anděl");
        var last = seen[seen.Count - 2];
        Check(last.Kind == CueKind.Right && last.Street == "Plzeňská", "Radlická should end with a right onto Plzeňská");
    }

    static void JunctionJitter()
    {
        var random = new Random(7);
        foreach (var t in cues.Turns)
        {
            foreach (bool reverse in new[] { false, true })
            {
                var c = new TurnCues(map);
                Drive(c, t.Station + (reverse ? 40 : -40), reverse);
                int hidden = 0;
                for (int k = 0; k < 2000; ++k)
                {
                    float s = t.Station + (float)(random.NextDouble() * 12 - 6);
                    float lateral = (float)(random.NextDouble() * 3 - 1.5);
                    float yaw = (float)(random.NextDouble() * 20 - 10);
                    var cue = Drive(c, s, reverse, lateral, yaw);
                    if (!cue.Visible) { ++hidden; continue; }
                    Check(cue.Station == t.Station && cue.Kind == t.Kind(reverse) && cue.Reverse == reverse &&
                          cue.Street == t.Destination(reverse), $"Cue flipped at {t.Station} reverse={reverse}");
                    Check(cue.Metres <= 8, "Jitter distance too large");
                }
                Check(hidden == 0, $"Cue hidden {hidden} times near {t.Station} reverse={reverse}");
            }
        }
        // Wobbling around the alignment and gap thresholds does not flicker.
        var w = new TurnCues(map);
        Drive(w, 100, false);
        for (int k = 0; k < 400; ++k)
            Check(Drive(w, 100 + k * .1f, false, 0, 60 + (k % 2 == 0 ? 4 : -4)).Visible, "Alignment flickered");
        for (int k = 0; k < 400; ++k)
            Check(Drive(w, 100 + k * .1f, false, 15 + (k % 2 == 0 ? 2.5f : -2.5f)).Visible, "Gap flickered");
        w.Reset();
        Check(!Drive(w, 100, false, 30).Visible, "Should start hidden far away");
        for (int k = 0; k < 400; ++k)
            Check(!Drive(w, 100 + k * .1f, false, 15 + (k % 2 == 0 ? 2.5f : -2.5f)).Visible, "Gap flickered on approach");
    }

    static void DrivingAway()
    {
        // Straight off the line at right angles: hidden immediately.
        var c = new TurnCues(map);
        Check(Drive(c, 600, false).Visible, "Should start visible");
        Check(!Drive(c, 600, false, 2, 90).Visible, "Cue while pointing across the street");
        // Drifting away at 30°: visible while near, hidden beyond the leave gap,
        // and still hidden on the way back until within the join gap.
        c.Reset();
        Check(Drive(c, 600, false).Visible, "Should start visible");
        float leftAt = -1;
        for (float d = 0; d < 40; d += .5f)
        {
            bool v = Drive(c, 600 + d * 1.7f, false, d, 30).Visible;
            if (!v && leftAt < 0) leftAt = d;
            if (leftAt >= 0) Check(!v, "Cue returned while driving away");
        }
        Check(leftAt > TurnCues.LeaveGap - .6f && leftAt <= TurnCues.LeaveGap + .6f, $"Left the line at {leftAt} m");
        for (float d = 40; d > TurnCues.JoinGap + .5f; d -= .5f)
            Check(!Drive(c, 700, false, d, -30).Visible, $"Cue too early at {d} m");
        Check(Drive(c, 700, false, TurnCues.JoinGap - .5f, -30).Visible, "Did not rejoin");
        // Far off the line: always hidden.
        var far = new TurnCues(map);
        Check(!far.Update(300, 150, 0).Visible && !far.Update(-400, -2100, 180).Visible, "Cue far from the line");
        // A U-turn on the line passes through the hidden band and then reverses the cue.
        var u = new TurnCues(map);
        var before = Drive(u, 1000, false);
        bool sawHidden = false;
        for (int a = 0; a <= 180; a += 5) sawHidden |= !Drive(u, 1000, false, 0, a).Visible;
        var after = Drive(u, 1000, true);
        Check(sawHidden && !before.Reverse && after.Reverse && after.Visible, "U-turn did not reverse the cue");
        Check(before.Street == "Křížová" && after.Street == "Plzeňská", "Wrong cue after U-turn");
    }

    static void SharpBends()
    {
        var rows = Rows(table);
        int bends = 0;
        foreach (var t in cues.Turns)
        {
            if (t.Junction) continue;
            ++bends;
            Check(Abs(t.Angle) >= TurnCues.BendDegrees, "Bend below threshold");
            float vertex = VertexTurn(rows, t.Station, TurnCues.Window + 5);
            Check(Sign(vertex) == Sign(t.Angle) && Abs(vertex) >= TurnCues.BendDegrees * .8f,
                  $"Bend at {t.Station} not supported by CSV vertices ({vertex:F1}°)");
            // Each bend is cued ahead and cleared once well past it.
            var c = new TurnCues(map);
            var ahead = Drive(c, t.Station - 50, false);
            Check(ahead.Station == t.Station && ahead.Street == t.After && Abs(ahead.Metres - 50) < .5f,
                  $"Bend at {t.Station} not cued 50 m ahead");
            Check(Drive(c, t.Station + TurnCues.PassMargin + 1, false).Station != t.Station, "Bend never cleared");
        }
        Check(bends >= 3, $"Expected at least three sharp bends, found {bends}");
        // Wherever the CSV turns at least 60° within a 30 m window there is a cue nearby.
        for (float s = TurnCues.Window; s < map.Length - TurnCues.Window; s += 1)
        {
            if (Abs(VertexTurn(rows, s, TurnCues.Window)) < 60) continue;
            bool covered = false;
            foreach (var t in cues.Turns) covered |= Abs(t.Station - s) <= TurnCues.MergeRange + TurnCues.Window;
            Check(covered, $"Sharp change at {s} has no cue");
        }
    }

    static string Synthetic(params (float x, float z, string street)[] points)
    {
        var b = new StringBuilder("s,x,y,z,street\n");
        double s = 0;
        for (int i = 0; i < points.Length; ++i)
        {
            if (i > 0)
            {
                double dx = points[i].x - points[i - 1].x, dz = points[i].z - points[i - 1].z;
                s += Math.Sqrt(dx * dx + dz * dz);
            }
            b.Append(string.Format(CultureInfo.InvariantCulture, "{0:F3},{1:F3},0,{2:F3},{3}\n",
                                   s, points[i].x, points[i].z, points[i].street));
        }
        return b.ToString();
    }

    static void SyntheticCorners()
    {
        // South 2000 m on A, right onto B heading west, then a right-angle bend north on B.
        var corners = new TurnCues(new FreeDriveMap(Synthetic(
            (0, 150, "A"), (0, -1850, "B"), (-300, -1850, "B"), (-300, -950, "B"))));
        Check(corners.Turns.Count == 2, $"Expected 2 turns, found {corners.Turns.Count}");
        var j = corners.Turns[0];
        var bend = corners.Turns[1];
        Check(j.Junction && Abs(j.Station - 2000) < .01f && j.Kind(false) == CueKind.Right && j.Kind(true) == CueKind.Left,
              "Synthetic junction");
        Near(j.Angle, 90, 2, "Junction angle");
        Check(!bend.Junction && Abs(bend.Station - 2300) <= 1 && bend.Kind(false) == CueKind.Right &&
              bend.Kind(true) == CueKind.Left, "Synthetic bend");
        Near(bend.Angle, 90, 2, "Bend angle");
        // A 180° hairpin keeps its sign after unwrapping.
        var hairpin = new TurnCues(new FreeDriveMap(Synthetic(
            (0, 150, "A"), (0, -1450, "A"), (-20, -1450, "A"), (-20, 150, "A"))));
        Check(hairpin.Turns.Count == 1 && hairpin.Turns[0].Angle > 135 && hairpin.Turns[0].Angle < 181 &&
              hairpin.Turns[0].Kind(false) == CueKind.Right, "Hairpin should be one right bend");
        // A mirrored route gives mirrored cues.
        var mirror = new TurnCues(new FreeDriveMap(Synthetic(
            (0, 150, "A"), (0, -1850, "B"), (300, -1850, "B"), (300, -950, "B"))));
        Check(mirror.Turns.Count == 2 && mirror.Turns[0].Kind(false) == CueKind.Left &&
              mirror.Turns[1].Kind(false) == CueKind.Left, "Mirror should turn left");
        // A straight street change is a continue cue.
        var straight = new TurnCues(new FreeDriveMap(Synthetic(
            (0, 150, "A"), (0, -1500, "B"), (0, -2100, "B"), (-400, -2100, "B"), (-400, -1500, "B"))));
        Check(straight.Turns[0].Kind(false) == CueKind.Continue && straight.Turns[0].After == "B", "Straight change");
    }

    static void Endpoints()
    {
        var c = new TurnCues(map);
        var end = Drive(c, map.Length, false);
        Check(end.Kind == CueKind.End && end.Metres == 0 && end.Street == "Pod Děvínem" && !end.Reverse, "Uphill end");
        // Past the end along the last segment the cue stays at zero.
        var p = map.At(map.Length);
        float r = p.Yaw * (PI / 180);
        var past = c.Update(p.X + 5 * Sin(r), p.Z + 5 * Cos(r), p.Yaw);
        Check(past.Kind == CueKind.End && past.Metres == 0, "Past the uphill end");
        c.Reset();
        var start = Drive(c, 0, true);
        Check(start.Kind == CueKind.End && start.Metres == 0 && start.Street == "Plzeňská" && start.Reverse, "Anděl end");
        // The hill start faces downhill, the Anděl start uphill.
        c.Reset();
        var hill = map.Starts[map.Starts.Count - 1];
        var down = c.Update(hill.X, hill.Z, hill.Yaw);
        Check(down.Visible && down.Reverse && down.Station < hill.Station, "Hill start should cue downhill");
        c.Reset();
        var first = map.Starts[0];
        var up = c.Update(first.X, first.Z, first.Yaw);
        Check(up.Kind == CueKind.Left && up.Street == "Radlická" && !up.Reverse, "Anděl start should cue Radlická");
        Near(up.Metres, cues.Turns[0].Station - first.Station, .25f, "Distance from Anděl start");
        Check(cues.Next(map.Length - 17, false).Kind == CueKind.End, "No end cue near the end");
        Near(cues.Next(map.Length - 17, false).Metres, 17, .001f, "End distance");
        Check(cues.Next(-50, true).Metres == 0 && cues.Next(1e6f, false).Metres == 0, "Stations not clamped");
    }

    static void ResetClearsHysteresis()
    {
        var c = new TurnCues(map);
        Check(Drive(c, 800, false).Visible, "Should start visible");
        Check(Drive(c, 800, false, 0, 60).Visible, "Leave threshold should hold the cue at 60°");
        c.Reset();
        Check(!c.Current.Visible, "Reset kept the cue");
        Check(!Drive(c, 800, false, 0, 60).Visible, "Reset kept the alignment");
        c.Reset();
        Check(Drive(c, 800, false).Visible && Drive(c, 800, false, 15).Visible, "Leave threshold should hold at 15 m");
        c.Reset();
        Check(!Drive(c, 800, false, 15).Visible, "Reset kept the on-route state");
        // A reset instance replays a drive exactly like a new one.
        var fresh = new TurnCues(map);
        c.Reset();
        var random = new Random(3);
        for (int k = 0; k < 3000; ++k)
        {
            float s = (float)(random.NextDouble() * map.Length);
            float lateral = (float)(random.NextDouble() * 40 - 20);
            float yaw = (float)(random.NextDouble() * 360 - 180);
            bool reverse = random.Next(2) == 0;
            var a = Drive(c, s, reverse, lateral, yaw);
            var b = Drive(fresh, s, reverse, lateral, yaw);
            Check(a.Kind == b.Kind && a.Station == b.Station && a.Metres == b.Metres && a.Reverse == b.Reverse,
                  "Reset instance diverged");
        }
    }

    static void InvalidInput()
    {
        bool threw = false;
        try { new TurnCues(null); } catch (ArgumentNullException) { threw = true; }
        Check(threw, "Null map accepted");
        var c = new TurnCues(map);
        Check(Drive(c, 500, false).Visible, "Should start visible");
        Check(!c.Update(float.NaN, 0, 0).Visible && !c.Update(0, float.PositiveInfinity, 0).Visible &&
              !c.Update(-100, -100, float.NaN).Visible, "Invalid input produced a cue");
        Check(Drive(c, 500, false).Visible, "Did not recover after invalid input");
        Check(Drive(c, 500, false, 0, 720).Kind == Drive(c, 500, false).Kind, "Yaw not periodic");
    }

    static void NoAllocations()
    {
        var c = new TurnCues(map);
        Drive(c, 10, false);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int k = 0; k < 5000; ++k) Drive(c, k * .6f, k % 3 == 0, k % 7, k % 11);
        long used = GC.GetAllocatedBytesForCurrentThread() - before;
        Check(used == 0, $"Update allocated {used} bytes");
    }

    static void Examples()
    {
        // Two examples from the real line, at the first and last free-drive starts.
        var c = new TurnCues(map);
        var andel = map.Starts[0];
        var a = c.Update(andel.X, andel.Z, andel.Yaw);
        c.Reset();
        var hill = map.Starts[map.Starts.Count - 1];
        var b = c.Update(hill.X, hill.Z, hill.Yaw);
        Check(a.Kind == CueKind.Left && a.Street == "Radlická", "Anděl example");
        Check(b.Visible && b.Reverse, "Hill example");
        Console.WriteLine($"      Start at {andel.Station:F0} m on {andel.Name}, uphill: {a.Kind} onto {a.Street} in {a.Metres:F1} m");
        Console.WriteLine($"      Start at {hill.Station:F0} m on {hill.Name}, downhill: {b.Kind} " +
                          $"{(b.Street == hill.Name ? "bend on" : "onto")} {b.Street} in {b.Metres:F1} m");
    }

    static void OppositeNeighbourNearCorner()
    {
        // At 210 m a yaw of -41.42° is 45° from the local heading, but the line 8 m ahead
        // faces the other way (dot ≈ -0.725). The car still follows the line uphill toward
        // the left onto Radlická and must not be treated as heading back to Plzeňská.
        var p = map.At(210);
        var c = new TurnCues(map);
        var cue = c.Update(p.X, p.Z, -41.42f);
        Check(cue.Visible && !cue.Reverse, $"Cue at 210 m reversed or hidden ({cue.Kind}, reverse={cue.Reverse})");
        Check(cue.Kind == CueKind.Left && cue.Street == "Radlická", $"Expected left onto Radlická, received {cue.Kind} onto {cue.Street}");
        // Also after an established uphill drive into the same spot.
        c.Reset();
        Drive(c, 150, false);
        cue = c.Update(p.X, p.Z, -41.42f);
        Check(cue.Visible && !cue.Reverse && cue.Street == "Radlická", "Established uphill cue reversed at 210 m");
    }
}
