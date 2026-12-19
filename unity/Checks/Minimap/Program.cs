using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using PragueDrive;

// Compiles the same pure files as the player (MinimapMath, MinimapMarkers, MinimapLabels). No Unity types.
// MinimapView.cs (the camera and the drawing) needs the Unity editor and is not covered here.
static class Program
{
    static int Main()
    {
        Action[] tests = {
            NorthUpMapIsWorld, HeadingUpPutsForwardUp, HeadingUpPutsLeftOnTheLeft, RotationRoundTripsAtManyYaws,
            RotationKeepsDistance, FullTurnIsIdentity, PixelMapRoundTrip, CentreIsMiddleOfSquare, NorthIsUpInPixels,
            ClampLeavesInsidePointsAlone, ClampKeepsBearing, ClampLandsOnTheEdge, ClampHandlesCornersAndAxes,
            OffMapMarkerClampsAtItsBearing, OffMapMarkerInHeadingUpUsesRotatedBearing, ClampRejectsBadInset,
            BearingMatchesCompass,
            MarkersAddMoveRemove, MarkersKeepOrder, MarkersCapacity, MarkersRejectBadInput, MarkersClear,
            LabelsFromSyntheticTable, LabelsSitNearTheRing, LabelsRotateWithView, LabelsAreLimitedAndNearestFirst,
            LabelsEmptyFarFromAnyStreet, LabelsRealTableOnPlzenska, LabelsRealTableDoNotAllocatePerCall,
            LabelsRejectBadTable, AcceptLabelsDropsOverlaps, AcceptLabelsKeepsInsideSquare, AcceptLabelsKeepsArrowFree
        };
        int failed = 0;
        foreach (var test in tests)
        {
            try { test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} minimap checks passed");
        return failed == 0 ? 0 : 1;
    }

    static void Check(bool ok, string message) { if (!ok) throw new Exception(message); }
    static void Near(float actual, float wanted, float tol = .001f) =>
        Check(Math.Abs(actual - wanted) <= tol, $"Expected {wanted}, received {actual}");

    // --- world <-> map ---------------------------------------------------------------------------------------

    static void NorthUpMapIsWorld()
    {
        MinimapMath.WorldToMap(110, 220, 100, 200, 0, out float x, out float y);
        Near(x, 10); Near(y, 20);
    }

    static void HeadingUpPutsForwardUp()
    {
        // Facing east: a point 10 m east is straight ahead.
        MinimapMath.WorldToMap(110, 200, 100, 200, 90, out float x, out float y);
        Near(x, 0); Near(y, 10);
        // Facing south: a point 10 m south is straight ahead.
        MinimapMath.WorldToMap(100, 190, 100, 200, 180, out x, out y);
        Near(x, 0); Near(y, 10);
        // Facing north-east: a point 10 m along that line is straight ahead.
        float d = 10 / MathF.Sqrt(2);
        MinimapMath.WorldToMap(100 + d, 200 + d, 100, 200, 45, out x, out y);
        Near(x, 0); Near(y, 10);
    }

    static void HeadingUpPutsLeftOnTheLeft()
    {
        // Facing east, north is on the left, south on the right.
        MinimapMath.WorldToMap(100, 210, 100, 200, 90, out float x, out float y);
        Near(x, -10); Near(y, 0);
        MinimapMath.WorldToMap(100, 190, 100, 200, 90, out x, out y);
        Near(x, 10); Near(y, 0);
        // Facing north, east is on the right.
        MinimapMath.WorldToMap(110, 200, 100, 200, 0, out x, out y);
        Near(x, 10);
    }

    static void RotationRoundTripsAtManyYaws()
    {
        var random = new Random(7);
        for (int i = 0; i < 500; i++)
        {
            float cx = (float)(random.NextDouble() * 700 - 400), cz = (float)(random.NextDouble() * 2000 - 2000);
            float wx = cx + (float)(random.NextDouble() * 400 - 200), wz = cz + (float)(random.NextDouble() * 400 - 200);
            float yaw = (float)(random.NextDouble() * 720 - 360);
            MinimapMath.WorldToMap(wx, wz, cx, cz, yaw, out float mx, out float my);
            MinimapMath.MapToWorld(mx, my, cx, cz, yaw, out float bx, out float bz);
            Near(bx, wx, .01f); Near(bz, wz, .01f);
        }
    }

    static void RotationKeepsDistance()
    {
        for (float yaw = -180; yaw <= 360; yaw += 17)
        {
            MinimapMath.WorldToMap(37, -12, 0, 0, yaw, out float x, out float y);
            Near(MathF.Sqrt(x * x + y * y), MathF.Sqrt(37 * 37 + 12 * 12), .001f);
        }
    }

    static void FullTurnIsIdentity()
    {
        MinimapMath.WorldToMap(31, 17, 5, 3, 360, out float x, out float y);
        Near(x, 26, .001f); Near(y, 14, .001f);
        Near(MinimapMath.ViewYaw(false, 123), 0);
        Near(MinimapMath.ViewYaw(true, 123), 123);
    }

    // --- map <-> pixel ---------------------------------------------------------------------------------------

    static void CentreIsMiddleOfSquare()
    {
        MinimapMath.MapToPixel(0, 0, 70, 220, out float px, out float py);
        Near(px, 110); Near(py, 110);
        MinimapMath.MapToPixel(70, 70, 70, 220, out px, out py);
        Near(px, 220); Near(py, 0);
        MinimapMath.MapToPixel(-70, -70, 70, 220, out px, out py);
        Near(px, 0); Near(py, 220);
    }

    static void NorthIsUpInPixels()
    {
        MinimapMath.MapToPixel(0, 35, 70, 200, out float px, out float py);
        Near(px, 100); Near(py, 50);
    }

    static void PixelMapRoundTrip()
    {
        for (float half = 45; half <= 110; half += 32.5f)
            foreach (float size in new[] { 165f, 220f, 352f })
            {
                MinimapMath.MapToPixel(12.5f, -33f, half, size, out float px, out float py);
                MinimapMath.PixelToMap(px, py, half, size, out float mx, out float my);
                Near(mx, 12.5f, .01f); Near(my, -33f, .01f);
            }
    }

    // --- markers off the map clamp to the edge ---------------------------------------------------------------

    static void ClampLeavesInsidePointsAlone()
    {
        Check(!MinimapMath.ClampToEdge(10, -20, 70, 5, out float x, out float y), "inside point reported clamped");
        Near(x, 10); Near(y, -20);
        Check(!MinimapMath.ClampToEdge(65, 0, 70, 5, out x, out y), "point exactly at the inset is inside");
        Near(x, 65);
    }

    static void ClampKeepsBearing()
    {
        foreach (var (px, py) in new[] { (300f, 100f), (-50f, 400f), (-900f, -90f), (20f, -130f) })
        {
            Check(MinimapMath.ClampToEdge(px, py, 70, 5, out float x, out float y), "outside point not clamped");
            Near(MinimapMath.Bearing(x, y), MinimapMath.Bearing(px, py), .01f);
        }
    }

    static void ClampLandsOnTheEdge()
    {
        MinimapMath.ClampToEdge(300, 100, 70, 5, out float x, out float y);
        Near(x, 65); Near(y, 65f * 100 / 300, .01f);
        MinimapMath.ClampToEdge(-50, 400, 70, 5, out x, out y);
        Near(y, 65); Near(x, -65f * 50 / 400, .01f);
        // Never outside the square.
        var random = new Random(3);
        for (int i = 0; i < 500; i++)
        {
            float a = (float)(random.NextDouble() * 4000 - 2000), b = (float)(random.NextDouble() * 4000 - 2000);
            MinimapMath.ClampToEdge(a, b, 70, 5, out x, out y);
            Check(MathF.Abs(x) <= 65.0001f && MathF.Abs(y) <= 65.0001f, $"({a},{b}) -> ({x},{y}) is outside");
        }
    }

    static void ClampHandlesCornersAndAxes()
    {
        MinimapMath.ClampToEdge(500, 500, 70, 5, out float x, out float y);
        Near(x, 65); Near(y, 65);
        MinimapMath.ClampToEdge(0, -500, 70, 5, out x, out y);
        Near(x, 0); Near(y, -65);
        MinimapMath.ClampToEdge(-500, 0, 70, 5, out x, out y);
        Near(x, -65); Near(y, 0);
    }

    static void OffMapMarkerClampsAtItsBearing()
    {
        // A target 500 m due east of a player facing north, on a north-up map: it sits on the right edge, mid-height.
        MinimapMath.WorldToMap(600, 0, 100, 0, 0, out float mx, out float my);
        Check(!MinimapMath.Inside(mx, my, 70), "target should be off the map");
        Check(MinimapMath.ClampToEdge(mx, my, 70, 7, out mx, out my), "target should clamp");
        MinimapMath.MapToPixel(mx, my, 70, 220, out float px, out float py);
        Near(px, 220 - 7 * 220 / 140f, .01f); Near(py, 110, .01f);
    }

    static void OffMapMarkerInHeadingUpUsesRotatedBearing()
    {
        // Same target, player facing east: the target is dead ahead, so it sits on the top edge, mid-width.
        MinimapMath.WorldToMap(600, 0, 100, 0, 90, out float mx, out float my);
        Check(MinimapMath.ClampToEdge(mx, my, 70, 7, out mx, out my), "target should clamp");
        MinimapMath.MapToPixel(mx, my, 70, 220, out float px, out float py);
        Near(px, 110, .01f); Near(py, 7 * 220 / 140f, .01f);
        // Player facing west: it is dead behind, on the bottom edge.
        MinimapMath.WorldToMap(600, 0, 100, 0, 270, out mx, out my);
        MinimapMath.ClampToEdge(mx, my, 70, 7, out mx, out my);
        MinimapMath.MapToPixel(mx, my, 70, 220, out px, out py);
        Near(px, 110, .01f); Near(py, 220 - 7 * 220 / 140f, .01f);
    }

    static void ClampRejectsBadInset()
    {
        bool threw = false;
        try { MinimapMath.ClampToEdge(1, 1, 70, 70, out _, out _); } catch (ArgumentOutOfRangeException) { threw = true; }
        Check(threw, "inset as large as the half extent must be rejected");
    }

    static void BearingMatchesCompass()
    {
        Near(MinimapMath.Bearing(0, 1), 0);
        Near(MinimapMath.Bearing(1, 0), 90);
        Near(MinimapMath.Bearing(0, -1), 180);
        Near(MinimapMath.Bearing(-1, 0), -90);
    }

    // --- marker registry -------------------------------------------------------------------------------------

    static void MarkersAddMoveRemove()
    {
        var m = new MinimapMarkers();
        Check(m.Add("job", 1, 2, .1f, .2f, .3f, 1), "add");
        Check(m.Count == 1 && m.Contains("job"), "count");
        Check(m.Add("job", 5, 6, 1, 1, 1, .5f), "move");
        Check(m.Count == 1, "same id must not grow the list");
        Near(m[0].X, 5); Near(m[0].Z, 6); Near(m[0].A, .5f);
        Check(m.Remove("job") && m.Count == 0, "remove");
        Check(!m.Remove("job"), "second remove");
    }

    static void MarkersKeepOrder()
    {
        var m = new MinimapMarkers();
        foreach (var id in new[] { "a", "b", "c", "d" }) m.Add(id, 0, 0, 1, 1, 1, 1);
        m.Remove("b");
        Check(string.Join(",", Enumerable.Range(0, m.Count).Select(i => m[i].Id)) == "a,c,d", "order after remove");
    }

    static void MarkersCapacity()
    {
        var m = new MinimapMarkers();
        for (int i = 0; i < MinimapMarkers.Capacity; i++) Check(m.Add("m" + i, i, i, 1, 1, 1, 1), "fill " + i);
        Check(!m.Add("extra", 0, 0, 1, 1, 1, 1), "a full registry must refuse a new id");
        Check(m.Add("m3", 9, 9, 1, 1, 1, 1), "a full registry still moves an existing id");
        Check(m.Count == MinimapMarkers.Capacity, "capacity");
    }

    static void MarkersRejectBadInput()
    {
        var m = new MinimapMarkers();
        Check(!m.Add(null, 0, 0, 1, 1, 1, 1) && !m.Add("", 0, 0, 1, 1, 1, 1), "empty id");
        Check(!m.Add("x", float.NaN, 0, 1, 1, 1, 1) && !m.Add("x", 0, float.PositiveInfinity, 1, 1, 1, 1), "bad position");
        Check(!m.Add("x", 0, 0, 1, float.NaN, 1, 1), "bad colour");
        Check(m.Count == 0, "nothing stored");
        bool threw = false;
        try { _ = m[0]; } catch (ArgumentOutOfRangeException) { threw = true; }
        Check(threw, "index past the end");
    }

    static void MarkersClear()
    {
        var m = new MinimapMarkers();
        m.Add("a", 0, 0, 1, 1, 1, 1); m.Add("b", 0, 0, 1, 1, 1, 1);
        m.Clear();
        Check(m.Count == 0 && !m.Contains("a"), "clear");
        Check(m.Add("a", 0, 0, 1, 1, 1, 1), "add after clear");
    }

    // --- street labels ---------------------------------------------------------------------------------------

    // A 400 m street running east along z = 0 and one running north along x = 0 (unit 0.1 m, so 2000 = 200 m).
    const string Table =
        "streetnames,1\ncredit,Street names © OpenStreetMap contributors, ODbL 1.0\nunit,0.1\n" +
        "name,Eastova\nname,Northova\nname,Farova\n" +
        "line,1,0,-2000,0,2000,0,2000,0\n" +      // Eastova: (-200,0) to (+200,0) in two 200 m legs
        "line,2,0,0,-2000,0,2000,0,2000\n" +      // Northova: (0,-200) to (0,+200)
        "line,3,0,60000,0,1000,0\n";          // Farova: 6 km east, 100 m long

    static void LabelsFromSyntheticTable()
    {
        var labels = new MinimapLabels(Table);
        Check(labels.NameCount == 3 && labels.SegmentCount == 5, $"parsed {labels.NameCount}/{labels.SegmentCount}");
        Check(labels.Credit.Contains("ODbL"), "credit");
        var list = new List<MinimapLabels.Label>();
        labels.Collect(50, 20, 0, 70, 8, list);
        var found = list.Select(l => l.Name).OrderBy(n => n).ToArray();
        Check(found.SequenceEqual(new[] { "Eastova", "Northova" }), "got " + string.Join(",", found));
    }

    static void LabelsSitNearTheRing()
    {
        var labels = new MinimapLabels(Table);
        var list = new List<MinimapLabels.Label>();
        labels.Collect(0, 0, 0, 70, 8, list);
        float ring = 70 * MinimapLabels.RingShare;
        foreach (var l in list)
        {
            Check(Math.Abs(l.Distance - ring) <= MinimapLabels.Step, $"{l.Name} at {l.Distance} m, ring {ring} m");
            Check(MinimapMath.Inside(l.MapX, l.MapY, 70), l.Name + " outside the square");
            MinimapMath.WorldToMap(l.X, l.Z, 0, 0, 0, out float mx, out float my);
            Near(mx, l.MapX, .01f); Near(my, l.MapY, .01f);
        }
        // Both streets pass through the player, so neither label sits under the arrow.
        Check(list.Count == 2, "two streets expected");
    }

    static void LabelsRotateWithView()
    {
        var labels = new MinimapLabels(Table);
        var list = new List<MinimapLabels.Label>();
        labels.Collect(0, 0, 90, 70, 8, list);
        foreach (var l in list)
        {
            MinimapMath.WorldToMap(l.X, l.Z, 0, 0, 90, out float mx, out float my);
            Near(mx, l.MapX, .01f); Near(my, l.MapY, .01f);
            Check(MinimapMath.Inside(l.MapX, l.MapY, 70), "inside after rotation");
        }
    }

    static void LabelsAreLimitedAndNearestFirst()
    {
        var labels = new MinimapLabels(Table);
        var list = new List<MinimapLabels.Label>();
        labels.Collect(30, 0, 0, 70, 1, list);
        Check(list.Count == 1, "limit");
        labels.Collect(30, 0, 0, 70, 8, list);
        for (int i = 1; i < list.Count; i++) Check(list[i - 1].Distance <= list[i].Distance, "order");
        Check(labels.Collect(0, 0, 0, 70, 0, list) == 0 && list.Count == 0, "max 0 clears");
        Check(labels.Collect(0, 0, 0, 0, 8, list) == 0, "half extent 0");
    }

    static void LabelsEmptyFarFromAnyStreet()
    {
        var labels = new MinimapLabels(Table);
        var list = new List<MinimapLabels.Label>();
        Check(labels.Collect(3000, 3000, 0, 70, 8, list) == 0, "nothing near");
        Check(labels.Collect(6000, 0, 0, 70, 8, list) == 1 && list[0].Name == "Farova", "far street found at its own place");
    }

    static string Streets() => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Streets.txt"));

    static void LabelsRealTableOnPlzenska()
    {
        var labels = new MinimapLabels(Streets());
        Check(labels.NameCount >= 40 && labels.Credit.Contains("OpenStreetMap"), "real table size or credit");
        var route = File.ReadAllLines(Path.Combine(AppContext.BaseDirectory, "Route.csv")).Skip(1)
            .Where(l => l.Trim().Length > 0).Select(l => l.Split(',')).ToArray();
        var list = new List<MinimapLabels.Label>();
        // Start of the route, in Plzeňská.
        float x = float.Parse(route[0][1]), z = float.Parse(route[0][3]);
        labels.Collect(x, z, 0, 70, 8, list);
        string atStart = string.Join(", ", list.Select(l => l.Name));
        Check(list.Any(l => l.Name == "Plzeňská"), "Plzeňská near the start: " + atStart);
        Check(list.All(l => MinimapMath.Inside(l.MapX, l.MapY, 70)), "labels inside the square");
        // Every route point has at least one street within a 110 m map, and no label is ever off the square.
        int empty = 0;
        for (int i = 0; i < route.Length; i += 5)
        {
            labels.Collect(float.Parse(route[i][1]), float.Parse(route[i][3]), 37, 110, 8, list);
            if (list.Count == 0) empty++;
            Check(list.All(l => MinimapMath.Inside(l.MapX, l.MapY, 110)), "label off the square at route point " + i);
        }
        Check(empty == 0, empty + " route points had no street label");
        Console.WriteLine($"      real table: {labels.NameCount} names, {labels.SegmentCount} segments; at the start {atStart}");
    }

    static void LabelsRealTableDoNotAllocatePerCall()
    {
        var labels = new MinimapLabels(Streets());
        var list = new List<MinimapLabels.Label>(16);
        labels.Collect(0, 0, 0, 70, 8, list);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 200; i++) labels.Collect(i * .5f, 0, i, 70, 8, list);
        long used = GC.GetAllocatedBytesForCurrentThread() - before;
        // Sorting with a comparison delegate may allocate a little; a table walk per call must not.
        Check(used < 200 * 512, $"{used} bytes in 200 calls");
        Console.WriteLine($"      200 collects allocated {used} bytes");
    }

    static void LabelsRejectBadTable()
    {
        foreach (var bad in new[] { "", "streetnames,2\n", "streetnames,1\nunit,0.1\nname,A\nline,1,0,0,10,0\n",
                                    "streetnames,1\ncredit,OpenStreetMap ODbL\nunit,0.1\nname,A\n" })
        {
            bool threw = false;
            try { new MinimapLabels(bad); } catch (InvalidDataException) { threw = true; }
            Check(threw, "accepted a bad table: " + bad.Replace("\n", "|"));
        }
    }

    // --- label layout ----------------------------------------------------------------------------------------

    static void AcceptLabelsDropsOverlaps()
    {
        var ok = new bool[3];
        int kept = MinimapMath.AcceptLabels(new float[] { 60, 70, 150 }, new float[] { 40, 44, 150 },
            new float[] { 60, 60, 60 }, new float[] { 16, 16, 16 }, 3, 220, 3, 0, ok);
        Check(kept == 2 && ok[0] && !ok[1] && ok[2], $"kept {kept}: {ok[0]} {ok[1]} {ok[2]}");
    }

    static void AcceptLabelsKeepsInsideSquare()
    {
        var ok = new bool[3];
        MinimapMath.AcceptLabels(new float[] { 10, 210, 110 }, new float[] { 110, 110, 5 },
            new float[] { 60, 60, 60 }, new float[] { 16, 16, 16 }, 3, 220, 3, 0, ok);
        Check(!ok[0] && !ok[1] && !ok[2], "labels poking out of the square must be dropped");
    }

    static void AcceptLabelsKeepsArrowFree()
    {
        var ok = new bool[2];
        MinimapMath.AcceptLabels(new float[] { 110, 110 }, new float[] { 110, 160 },
            new float[] { 60, 60 }, new float[] { 16, 16 }, 2, 220, 3, 16, ok);
        Check(!ok[0] && ok[1], "label over the arrow dropped, label clear of it kept");
    }
}
