// Tasks 137-139: walk the Na Konvářce bank path with the game's WalkModel.
// Street lines and building footprints © OpenStreetMap contributors, ODbL 1.0.
// Ground heights adapted from ČÚZK ZABAGED® DMR 5G, CC BY 4.0.
//
//   dotnet run --project unity/Tools/Smichov/BankPath/Check
//
// Parks the GT on the road beside the path, steps out, climbs the 21 new
// treads and W3's 20 supports to the red-door landing, comes back down and
// gets in again, at 60 Hz and 10 Hz, walking and running. Also checks that
// the open lawn beside the path is still walkable.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;
using static System.MathF;

static class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly string Installed = File.ReadAllText(Data("WalkSteps.csv"));
    static readonly string Bank = File.ReadAllText(Data("BankSteps.csv"));
    const float DoorLanding = 59.695f;

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    struct Point { public string Kind; public Vector2 At; public float Height; }

    static List<Point> Route()
    {
        var rows = new List<Point>();
        foreach (var line in File.ReadAllLines(Data("BankRoute.csv"))[1..])
        {
            var f = line.Split(',');
            rows.Add(new Point { Kind = f[0], At = new Vector2(Parse(f[1]), Parse(f[2])), Height = Parse(f[3]) });
        }
        return rows;
    }

    static float Parse(string s) => float.Parse(s, CultureInfo.InvariantCulture);

    static (DriveObstacle box, float height)[] Treads()
    {
        var list = new List<(DriveObstacle, float)>();
        foreach (var line in Bank.Split('\n')[1..])
        {
            if (line.Trim().Length == 0) continue;
            var f = line.Split(',');
            list.Add((new DriveObstacle(Parse(f[0]), Parse(f[1]), Parse(f[2]), Parse(f[3]), Parse(f[4])), Parse(f[5])));
        }
        return list.ToArray();
    }

    static bool Inside(in DriveObstacle b, Vector2 p, float margin)
    {
        float dx = p.X - b.X, dz = p.Y - b.Z;
        return Abs(dx*b.C - dz*b.S) <= b.HalfWidth - margin && Abs(dx*b.S + dz*b.C) <= b.HalfLength - margin;
    }

    static string[] Rows(string source) => source.Split('\n', StringSplitOptions.RemoveEmptyEntries)
        .Skip(1).Select(line => line.TrimEnd('\r')).ToArray();

    static string WithoutBank()
    {
        var installedRows = Rows(Installed);
        var bankRows = Rows(Bank);
        int start = Array.IndexOf(installedRows, bankRows[0]);
        Check(start >= 0 && start + bankRows.Length < installedRows.Length,
              "Bank supports missing from the installed WalkSteps.csv");
        Check(installedRows.Skip(start).Take(bankRows.Length).SequenceEqual(bankRows),
              "Bank supports must be contiguous and in uphill order");
        var unique = new HashSet<string>(bankRows);
        Check(installedRows.Count(unique.Contains) == bankRows.Length,
              "Bank supports are duplicated in WalkSteps.csv");
        var w3 = Route().First(p => p.Kind == "w3");
        var row = installedRows[start + bankRows.Length].Split(',').Select(Parse).ToArray();
        Check(Vector2.Distance(w3.At, new Vector2(row[0], row[1])) < .001f && Abs(w3.Height - row[5]) < .001f,
              "The installed bank supports must join the first W3 tread");
        return Installed.Split('\n')[0] + "\n" + string.Join('\n', installedRows.Where(p => !unique.Contains(p)));
    }

    static Vector2 Position(WalkModel walk) => new Vector2(walk.X, walk.Z);

    // Turn towards a point and walk until within reach of it.
    static bool Reach(WalkModel walk, Vector2 target, bool sprint, int hz, Action<float> frame, float within = .12f)
    {
        for (int i = 0; i < 40*hz; ++i)
        {
            var d = target - Position(walk);
            if (d.Length() < within) return true;
            float want = Atan2(d.X, d.Y)*180/PI;
            float turn = MathF.IEEERemainder(want - walk.Yaw, 360);
            float eye = walk.EyeY;
            walk.Step(1f/hz, 1, 0, sprint, turn, 0);
            frame(walk.EyeY - eye);
        }
        return false;
    }

    static void Climb(bool sprint, int hz)
    {
        var route = Route();
        var treads = Treads();
        var walk = new WalkModel(Ground, walkSteps: Installed);
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        gt.SetObstacles(Ground.Obstacles);
        var park = route[0].At;
        var first = route[1].At;
        float yaw = Atan2(first.X - park.X, first.Y - park.Y)*180/PI;
        gt.Reset(park.X, park.Y, yaw + 90);   // the left door faces the path
        Check(walk.TryExit(gt), "Cannot leave the GT beside the bank path");
        var feet = Position(walk);
        float limit = sprint ? .07f : .05f, worst = 0;
        // A frame covers 0.08-0.46 m. Every tread is sampled only when a
        // frame is shorter than the shortest going (0.19 m).
        float stride = (sprint ? 4.6f : 1.68f)/hz, within = Max(.12f, .6f*stride);
        bool every = stride < .19f;
        int seen = 0;
        void Frame(float eye)
        {
            worst = Max(worst, Abs(eye));
            Check(Abs(eye) < limit*60/hz, $"Abrupt eye movement {eye:F3} at {Position(walk)}");
            for (int k = 0; k < treads.Length; ++k)
            {
                if (!Inside(treads[k].box, Position(walk), .03f)) continue;
                // Only the higher stone counts where the bend overlaps.
                bool higher = k + 1 < treads.Length && Inside(treads[k+1].box, Position(walk), 0);
                if (higher) continue;
                Check(Abs(walk.GroundY - treads[k].height) < .001f && walk.Surface == DriveSurfaceKind.Sidewalk,
                      $"Not on tread {k+1} at {Position(walk)}: {walk.GroundY} against {treads[k].height}");
                seen |= 1 << k;
            }
        }
        for (int i = 1; i < route.Count; ++i)
            Check(Reach(walk, route[i].At, sprint, hz, Frame, within), $"Stuck before {route[i].Kind} point {i} at {Position(walk)}");
        Check(!every || seen == (1 << treads.Length) - 1, $"Missed treads: {Convert.ToString(seen, 2)}");
        Check(Abs(walk.GroundY - DoorLanding) < .001f, $"Not on the red-door landing: {walk.GroundY}");
        // Back down the same way and into the car.
        seen = 0;
        for (int i = route.Count - 2; i >= 1; --i)
            Check(Reach(walk, route[i].At, sprint, hz, Frame, within), $"Stuck going down before point {i} at {Position(walk)}");
        Check(Reach(walk, feet, sprint, hz, Frame, Max(.1f, within)), "Cannot return to the GT");
        Check(!every || seen == (1 << treads.Length) - 1, $"Missed treads on the way down: {Convert.ToString(seen, 2)}");
        int count = 0;
        for (int k = 0; k < treads.Length; ++k) count += (seen >> k) & 1;
        for (int i = 0; i < 4*hz && !walk.CanEnter; ++i) walk.Step(1f/hz, 0, 0, false, 0, 0);
        Check(walk.TryEnter(), "Cannot get back into the GT");
        Console.WriteLine($"PASS  {(sprint ? "run " : "walk")} {hz,2} Hz: pavement to red door and back, stood on {count} of 21 treads going down, eye step <= {worst:F3} m");
    }

    // The lawn beside the stones stays walkable: the path adds no obstacle.
    static void Lawn()
    {
        var route = Route();
        foreach (var steps in new[] { WithoutBank(), Installed })
        {
            var walk = new WalkModel(Ground, walkSteps: steps);
            var gt = new DriveModel();
            gt.SetEnvironment(Ground.Sample);
            gt.SetObstacles(Ground.Obstacles);
            var park = route[0].At;
            var target = new Vector2(14.60f, -2069.40f);      // the task's west pavement point
            float yaw = Atan2(target.X - park.X, target.Y - park.Y)*180/PI;
            gt.Reset(park.X, park.Y, yaw + 90);
            Check(walk.TryExit(gt), "Cannot leave the GT");
            Check(Reach(walk, target, false, 60, _ => {}), "Cannot reach the pavement point");
            // Straight up the grass to the arch, 0.9 m south of the stones.
            Check(Reach(walk, new Vector2(10.10f, -2075.30f), false, 60, _ => {}), "Lawn approach blocked");
            foreach (var point in route)
                if (point.Kind == "w3")
                    Check(Reach(walk, point.At, false, 60, _ => {}), $"Cannot climb W3 from the lawn at {Position(walk)}");
            Check(Abs(walk.GroundY - DoorLanding) < .001f, "Lawn route does not end on the red-door landing");
        }
        Console.WriteLine("PASS  open lawn beside the stones walkable before and after");
    }

    static int Main()
    {
        try
        {
            foreach (int hz in new[] { 60, 10 })
            foreach (bool sprint in new[] { false, true })
                Climb(sprint, hz);
            Lawn();
            return 0;
        }
        catch (Exception e)
        {
            Console.WriteLine("FAIL  " + e.Message);
            return 1;
        }
    }
}
