using System;
using System.Collections.Generic;
using System.IO;
using PragueDrive;
using static System.MathF;

static class Check
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static readonly FreeDriveMap map = new(File.ReadAllText(Data("Route.csv")));
    static readonly DistrictGround ground = new(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly Wayfinding routes = new(map, ground);
    static readonly List<(float X, float Z)> line = new(384);

    static (float X, float Z) At(float station)
    {
        var point = map.At(station);
        return (point.X, point.Z);
    }

    static void Require(bool valid, string message)
    {
        if (!valid) throw new Exception(message);
    }

    static void Hint(string scenario, PinTurn hint, string action, float metres, float tolerance = .01f)
    {
        Require(hint.Visible && hint.Action == action && Abs(hint.Metres - metres) <= tolerance,
                $"{scenario}: expected {action} at {metres}, got {hint.Action ?? "hidden"} at {hint.Metres}");
    }

    static void Hidden(string scenario, PinTurn hint)
    {
        Require(!hint.Visible, $"{scenario}: unexpected {hint.Action} at {hint.Metres}");
    }

    static void Route((float X, float Z) start, (float X, float Z) end)
    {
        Require(routes.TryRoute(start.X, start.Z, end.X, end.Z, line, out _),
                $"No map route from {start} to {end}");
    }

    static float InitialHeading()
    {
        return Atan2(line[1].X - line[0].X, line[1].Z - line[0].Z) * (180 / PI);
    }

    static void Geometry()
    {
        (float X, float Z)[] right = { (0, 0), (0, 40), (40, 40) };
        (float X, float Z)[] reverse = { (40, 40), (0, 40), (0, 0) };
        Hint("Heading clockwise from north", PinTurns.Next(right, -360), "RIGHT", 40);
        Hint("Same corner in reverse", PinTurns.Next(reverse, 270), "LEFT", 40);
        Require(!PinTurns.Next(right, 0).Tight, "Right angle marked tight");
        foreach (int side in new[] { -1, 1 })
        foreach (int angle in new[] { 114, 116, 154, 156 })
        {
            float turn = angle * PI / 180;
            var bend = new (float, float)[] { (0, 0), (0, 40), (side * 20 * Sin(turn), 40 + 20 * Cos(turn)) };
            var cue = PinTurns.Next(bend, 0);
            Hint("Near-reversal", cue, angle >= 155 ? "TURN BACK" : side > 0 ? "RIGHT" : "LEFT", 40);
            Require(cue.Tight == (angle >= 115 && angle < 155), "Tight bend threshold");
            Require(cue.Label == (cue.Tight ? "TIGHT " + cue.Action : cue.Action), "Wrong turn label");
        }
        Hidden("Unknown heading", PinTurns.Next(right, float.NaN));
        Hidden("Missing line", PinTurns.Next(null, 0));
        Hidden("Pin reached", PinTurns.Next(new (float, float)[] { (0, 0) }, 180));

        var shortEdges = new (float, float)[] { (0, 0), (0, 15), (0, 15), (.03f, 15.03f), (.06f, 15), (30, 15) };
        Hint("Sub-metre corner segments", PinTurns.Next(shortEdges, 0), "RIGHT", 15);
        Hidden("Tiny dogleg", PinTurns.Next(new (float, float)[] { (0, 0), (0, 30), (.2f, 30), (.2f, 65) }, 0));
        Hidden("Tiny final leg", PinTurns.Next(new (float, float)[] { (0, 0), (0, 45), (3, 45) }, 0));
        Hidden("Bend outside lookahead", PinTurns.Next(new (float, float)[] { (0, 0), (0, 161), (30, 161) }, 0));

        var crossing = new (float, float)[] { (0, 0), (0, 40), (40, 40), (40, -20), (-20, -20), (-20, 20), (20, 20) };
        Hint("Ordered path at a self-crossing", PinTurns.Next(crossing, 0), "RIGHT", 40);
        Hint("A tight bend that reverses direction", PinTurns.Next(new (float, float)[] { (0, 0), (0, 55), (8, 20) }, 0), "TURN BACK", 55);

        var arc = new (float, float)[31];
        for (int i = 0; i < arc.Length; i++)
        {
            float angle = i * PI / 60;
            arc[i] = (65 * (1 - Cos(angle)), 65 * Sin(angle));
        }
        Hidden("Long sweeping bend", PinTurns.Next(arc, 0));
        Console.WriteLine("PASS  Left, right, hairpin, self-crossing, short edges and long bend");
    }

    static void HeadingAndProgress()
    {
        for (int i = -5; i <= 5; i++)
        {
            float metres = 20 + i * .1f;
            var approach = new (float, float)[] { (0, 40 - metres), (0, 40), (30, 40) };
            Hint("Small changes during approach", PinTurns.Next(approach, i), "RIGHT", metres);
            Hidden("Crossing the route", PinTurns.Next(approach, 90 + i));
            Hidden("Oblique heading", PinTurns.Next(approach, 135 + i));
            Hint("Route starts clearly behind the car", PinTurns.Next(approach, 180 + i), "TURN BACK", 0);
        }
        Hint("Closing in on the right", PinTurns.Next(new (float, float)[] { (0, 34), (0, 40), (30, 40) }, 0), "RIGHT", 6);
        Hidden("Insufficient approach at the corner", PinTurns.Next(new (float, float)[] { (0, 37), (0, 40), (30, 40) }, 0));
        Hidden("Corner behind the projection", PinTurns.Next(new (float, float)[] { (1, 40), (30, 40) }, 0));
        Hidden("Short backtrack near the pin", PinTurns.Next(new (float, float)[] { (0, 0), (0, 12) }, 180));
        Hidden("Opposite heading before a sharp bend", PinTurns.Next(new (float, float)[] { (0, 0), (0, 7), (35, 7) }, 180));
        Console.WriteLine("PASS  Approach jitter, heading deadband, turn-back confirmation and passing a corner");
    }

    // Street coordinates derived from Tools/Smichov/data/{roads,terminal}.json
    // (© OpenStreetMap contributors, ODbL 1.0).
    static void Smichov()
    {
        Route(At(40), (-52, -203));
        Hint("Plzeňská into Stroupežnického", PinTurns.Next(line, InitialHeading()), "LEFT", 47, .5f);
        Hint("Opposite the selected detour at Anděl", PinTurns.Next(line, InitialHeading() + 180), "TURN BACK", 0);
        Route(At(80), (-52, -203));
        Hint("Approaching the Stroupežnického crossing", PinTurns.Next(line, InitialHeading()), "LEFT", 7, .5f);
        Route(At(87.144f), (-52, -203));
        Hidden("Crosswise at the Stroupežnického crossing", PinTurns.Next(line, -90));

        Route((-65, -130), (-146, -222.6f));
        Hint("Stroupežnického into Karla Engliše", PinTurns.Next(line, InitialHeading()), "RIGHT", 74, .5f);
        Route((-115, -216), (-63, -140));
        Hint("Karla Engliše into Stroupežnického", PinTurns.Next(line, InitialHeading()), "LEFT", 64, .5f);
        Route((-158, -225), At(470));
        Hint("Karla Engliše bend toward Radlická", PinTurns.Next(line, InitialHeading()), "LEFT", 11, .5f);

        // The curved Ostrovského link forks at both ends. Count down to
        // the fork before the following right onto Za Ženskými domovy.
        Route((99.32f, -309.81f), (22.984543f, -413.69806f));
        Hint("Take the link to Nádražní", PinTurns.Next(line, InitialHeading()), "RIGHT", 27.35f, .1f);
        Route((160.85f, -345.87f), (-82.955695f, -342.868696f));
        Hint("Return to Ostrovského", PinTurns.Next(line, InitialHeading()), "LEFT", 28.93f, .1f);
        Route((135.73f, -308.26f), (22.984543f, -413.69806f));
        Hint("Next turn on Za Ženskými domovy", PinTurns.Next(line, InitialHeading()), "RIGHT", 89.46f, .1f);
        Route((135.73f, -308.26f), (-82.955695f, -342.868696f));
        Hidden("Merge onto Ostrovského", PinTurns.Next(line, InitialHeading()));

        Route((-41.32f, -426.8f), (-59.35f, -418.78f));
        Hint("Right into Ženské domovy parking", PinTurns.Next(line, InitialHeading()), "RIGHT", 16.8f, .1f);

        var south = (26.29f, -2080.08f);
        Route(At(2457), south);
        Hint("Pod Děvínem into Na Konvářce south", PinTurns.Next(line, InitialHeading()), "RIGHT", 29.8f, .1f);
        Route(At(2397), south);
        Hidden("Continue south on Na Konvářce", PinTurns.Next(line, InitialHeading()));

        Route((-299, -1825), (-211, -1725));
        Hint("Kroupova into K Závěrce", PinTurns.Next(line, InitialHeading()), "RIGHT", 73, .5f);
        Route((-211, -1725), (-299, -1825));
        Hint("K Závěrce into Kroupova", PinTurns.Next(line, InitialHeading()), "LEFT", 159, .5f);
        Route(At(2720), (-359, -1784));
        var downhill = PinTurns.Next(line, InitialHeading());
        Hint("Downhill into Kroupova", downhill, "RIGHT", 76, .5f);
        Require(downhill.Label == "TIGHT RIGHT", "Missing tight turn into Kroupova");
        Route((-261, -1849), At(2720));
        var uphill = PinTurns.Next(line, InitialHeading());
        Hint("Kroupova into Pod Děvínem", uphill, "LEFT", 48, 1);
        Require(uphill.Label == "TIGHT LEFT", "Missing tight turn out of Kroupova");
        Route((-211, -1725), (-132, -1611));
        Hidden("Broad K Závěrce curve uphill", PinTurns.Next(line, InitialHeading()));
        Route((-132, -1611), (-211, -1725));
        Hidden("Broad K Závěrce curve downhill", PinTurns.Next(line, InitialHeading()));
        Route((-142.36f, -1869.56f), (25, -1791.25f));
        Hidden("Continuous Pod Závěrkou bend", PinTurns.Next(line, InitialHeading()));
        Console.WriteLine("PASS  Smíchov detours, route crossing and long bends in the baked map");
    }

    static void Allocations()
    {
        Route((-65, -130), (-146, -222.6f));
        float heading = InitialHeading();
        for (int i = 0; i < 500; i++) PinTurns.Next(line, heading);
        long before = GC.GetAllocatedBytesForCurrentThread();
        int visible = 0;
        for (int i = 0; i < 1000; i++)
        {
            if (PinTurns.Next(line, heading).Visible) visible++;
            if (PinTurns.Next(line, heading + 180).Visible) visible++;
        }
        Require(before == GC.GetAllocatedBytesForCurrentThread(), "Steady-state hints allocate");
        Require(visible == 2000, "Lost a steady-state cue");
        Console.WriteLine("PASS  No managed allocations on repeat hints");
    }

    static void Main()
    {
        Geometry();
        HeadingAndProgress();
        Smichov();
        Allocations();
    }
}
