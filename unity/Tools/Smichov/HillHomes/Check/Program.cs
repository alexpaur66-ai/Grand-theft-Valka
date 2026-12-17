// Tasks 242-244: walk each fitted HillHomes entrance with the game's WalkModel.
// Footprints © OpenStreetMap contributors, ODbL 1.0. Ground from ČÚZK DMR 5G, CC BY 4.0.
//
//   dotnet run -c Release --project unity/Tools/Smichov/HillHomes/Check
//
// For every fitted entrance, leave each player car, walk or run to the front
// of the house, cross the installed landing and tread where present, then
// return to the car. The check also measures the low cheek's effect on the
// camera and confirms the three approaches are outside the rain cover regions.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

static class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly string Installed = File.ReadAllText(Data("WalkSteps.csv"));

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    class Door
    {
        public string Name = "";
        public List<(DriveObstacle box, float top)> Steps = new();
        public List<DriveObstacle> Cheeks = new();
        public Vector2[] Route = Array.Empty<Vector2>();
        public float Sill;
        public List<float[]> StepRows = new();
    }

    static float F(JsonElement e) => e.GetSingle();

    static List<Door> Doors()
    {
        using var json = JsonDocument.Parse(File.ReadAllText(Data("layer.json")));
        var list = new List<Door>();
        foreach (var d in json.RootElement.GetProperty("doors").EnumerateArray())
        {
            var door = new Door { Name = $"way {d.GetProperty("way").GetInt64()} door {d.GetProperty("door").GetInt32()}",
                                  Sill = F(d.GetProperty("landing_top")) };
            door.StepRows = d.GetProperty("walk_steps").EnumerateArray()
                .Select(row => row.EnumerateArray().Select(F).ToArray()).ToList();
            foreach (var it in d.GetProperty("items").EnumerateArray())
            {
                string kind = it.GetProperty("kind").GetString();
                if (kind != "landing" && kind != "tread" && kind != "cheek") continue;
                var b = it.GetProperty("box").EnumerateArray().Select(F).ToArray();
                var box = new DriveObstacle(b[0], b[1], b[2], b[3], b[4]);
                if (kind == "cheek") door.Cheeks.Add(box);
                else door.Steps.Add((box, F(it.GetProperty("top"))));
            }
            door.Route = d.GetProperty("walk_route").EnumerateArray()
                .Select(p => new Vector2(F(p[0]), F(p[1]))).ToArray();
            list.Add(door);
        }
        return list;
    }

    static bool SameBox(DriveObstacle a, DriveObstacle b) =>
        a.X == b.X && a.Z == b.Z && a.HalfWidth == b.HalfWidth && a.HalfLength == b.HalfLength &&
        a.S == b.S && a.C == b.C;

    static void CheckInstalled(List<Door> doors)
    {
        var ready = Installed.TrimEnd().Split('\n').Skip(1)
            .Select(line => line.TrimEnd('\r').Split(',').Select(v => float.Parse(v, CultureInfo.InvariantCulture)).ToArray())
            .ToArray();
        var expected = doors.SelectMany(d => d.StepRows).ToArray();
        const int prefix = 72; // SouthGardens and the bank walk precede this porch.
        Check(ready.Length >= prefix + expected.Length, "Missing HillHomes steps");
        for (int i = 0; i < expected.Length; ++i)
        {
            Check(ready[prefix + i].SequenceEqual(expected[i]),
                  "HillHomes steps must follow the existing walking rows in door order");
            Check(ready.Count(row => row.SequenceEqual(expected[i])) == 1, "Duplicate HillHomes step");
        }

        var canopy = File.ReadAllText(Data("Overhangs.csv"));
        var cameraRows = File.ReadAllText(Data("CameraTops.csv"));
        var tops = DistrictGround.ReadRegions(cameraRows, "top");
        foreach (Door door in doors)
        {
            foreach (DriveObstacle cheek in door.Cheeks)
            {
                Check(Ground.Obstacles.Count(b => SameBox(b, cheek)) == 1, $"{door.Name}: missing or repeated cheek contact");
                var matches = tops.Where(t => SameBox(t.Item1, cheek)).ToArray();
                Check(matches.Length == 1, $"{door.Name}: missing or repeated cheek camera top");
                var sight = new SightLine(new[] { cheek }, overhangs: canopy, lowWalls: cameraRows);
                float top = matches[0].Item2;
                Check(sight.CameraFraction(cheek.X - 1, top - .15f, cheek.Z,
                                           cheek.X + 1, top - .05f, cheek.Z) < 1, "Camera ray clips through cheek");
                Check(sight.CameraFraction(cheek.X - 1, top + .50f, cheek.Z,
                                           cheek.X + 1, top + .60f, cheek.Z) == 1, "Cheek blocks a clear camera rise");
            }
            var weather = new SightLine(Array.Empty<DriveObstacle>(), overhangs: canopy);
            foreach (Vector2 p in door.Route)
            {
                float eye = Ground.Sample(p.X, p.Y).Height + 1.68f;
                Check(ShowerField.CoverAt(weather.Overhangs, p.X, eye, p.Y) == 0,
                      $"{door.Name}: an overhead region extends into the open approach");
            }
        }
    }

    static bool Inside(in DriveObstacle b, Vector2 p, float margin)
    {
        float dx = p.X - b.X, dz = p.Y - b.Z;
        return Abs(dx*b.C - dz*b.S) <= b.HalfWidth - margin && Abs(dx*b.S + dz*b.C) <= b.HalfLength - margin;
    }

    static Vector2 Position(WalkModel walk) => new Vector2(walk.X, walk.Z);

    static bool Reach(WalkModel walk, Vector2 target, bool sprint, int hz, Action frame, float within)
    {
        for (int i = 0; i < 40*hz; ++i)
        {
            var d = target - Position(walk);
            if (d.Length() < within) return true;
            float want = Atan2(d.X, d.Y)*180/PI;
            float turn = MathF.IEEERemainder(want - walk.Yaw, 360);
            walk.Step(1f/hz, 1, 0, sprint, turn, 0);
            frame();
        }
        return false;
    }

    static void Walk(Door door, bool sprint, int hz, bool crossover)
    {
        var walk = new WalkModel(Ground, walkSteps: Installed);
        var gt = new DriveModel();
        if (crossover) Check(gt.TrySwitchVehicle(), "Crossover could not be selected");
        gt.SetEnvironment(Ground.Sample);
        gt.SetObstacles(Ground.Obstacles);
        var park = door.Route[0];
        var foot = door.Route[1];
        float yaw = Atan2(foot.X - park.X, foot.Y - park.Y)*180/PI;
        gt.Reset(park.X, park.Y, yaw + 90);       // the left door faces the house
        Check(walk.TryExit(gt), $"{door.Name}: cannot leave the car");
        var start = Position(walk);
        float stride = (sprint ? 4.6f : 1.68f)/hz, within = Max(.12f, .6f*stride);
        bool every = stride < .25f;               // every 0.30 m tread is sampled
        float limit = (sprint ? .07f : .05f)*60/hz, worst = 0, eye = walk.EyeY;
        int seen = 0;
        void Frame()
        {
            worst = Max(worst, Abs(walk.EyeY - eye));
            Check(Abs(walk.EyeY - eye) < limit, $"{door.Name}: abrupt eye step {walk.EyeY - eye:F3} at {Position(walk)}");
            eye = walk.EyeY;
            foreach (var c in door.Cheeks)
                Check(!Inside(c, Position(walk), -.05f), $"{door.Name}: walker inside a cheek at {Position(walk)}");
            for (int k = 0; k < door.Steps.Count; ++k)
            {
                if (!Inside(door.Steps[k].box, Position(walk), .03f)) continue;
                Check(Abs(walk.GroundY - door.Steps[k].top) < .001f,
                      $"{door.Name}: not on step {k} at {Position(walk)}: {walk.GroundY} against {door.Steps[k].top}");
                seen |= 1 << k;
            }
        }
        int all = (1 << door.Steps.Count) - 1;
        Check(Reach(walk, foot, sprint, hz, Frame, within), $"{door.Name}: stuck before the foot at {Position(walk)}");
        seen = 0;
        Check(Reach(walk, door.Route[2], sprint, hz, Frame, within), $"{door.Name}: stuck climbing at {Position(walk)}");
        Check(!every || seen == all, $"{door.Name}: missed steps going up: {Convert.ToString(seen, 2)}");
        if (door.Steps.Count > 0)
            Check(Abs(walk.GroundY - door.Sill) < .001f, $"{door.Name}: not on the landing: {walk.GroundY}");
        seen = 0;
        Check(Reach(walk, foot, sprint, hz, Frame, within), $"{door.Name}: stuck going down at {Position(walk)}");
        Check(!every || seen == all, $"{door.Name}: missed steps going down: {Convert.ToString(seen, 2)}");
        Check(Reach(walk, start, sprint, hz, Frame, Max(.1f, within)), $"{door.Name}: cannot return to the car");
        for (int i = 0; i < 4*hz && !walk.CanEnter; ++i) walk.Step(1f/hz, 0, 0, false, 0, 0);
        Check(walk.TryEnter(), $"{door.Name}: cannot get back into the car");
        Console.WriteLine($"PASS  {door.Name,-24} {(crossover ? "Crossover" : "GT"),9} {(sprint ? "run " : "walk")} {hz,2} Hz: up {door.Steps.Count} step(s) and down, eye step <= {worst:F3} m");
    }

    static int Main()
    {
        try
        {
            var doors = Doors();
            Check(doors.Count > 0, "No fitted doors in layer.json");
            CheckInstalled(doors);
            foreach (var door in doors)
                foreach (bool crossover in new[] { false, true })
                    foreach (int hz in new[] { 60, 10 })
                        foreach (bool sprint in new[] { false, true })
                            Walk(door, sprint, hz, crossover);
            return 0;
        }
        catch (Exception e)
        {
            Console.WriteLine("FAIL  " + e.Message);
            return 1;
        }
    }
}
