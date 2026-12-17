// Approach each house with the production car and walker. Keep the real ground,
// contacts and supports, including the previous porch and the public footway.
using System;
using System.IO;
using System.Numerics;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

static class Program
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static string Read(string file) => File.ReadAllText(Data(file));
    static readonly DistrictGround Ground = new(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly string Steps = Read("WalkSteps.csv");
    static readonly SightLine Sight = new(Ground.Obstacles, null, Read("Overhangs.csv"), Read("CameraTops.csv"));
    static readonly (DriveObstacle area, float height)[] Supports = DistrictGround.ReadRegions(Steps, "height");

    static void Check(bool ok, string what)
    {
        if (!ok) throw new InvalidDataException(what);
    }

    static Vector2 V(JsonElement p) => new(p[0].GetSingle(), p[1].GetSingle());
    static float Angle(Vector2 d) => Atan2(d.X, d.Y)*180/PI;

    static void CheckRoof(Vector2 o, Vector2 n, float sill)
    {
        float eye = sill+1.65f;
        float Cover(Vector2 p) => ShowerField.CoverAt(Sight.Overhangs, p.X, eye, p.Y);
        float Cap(Vector2 p) => Sight.CameraY(p.X, eye, p.Y, p.X, eye+2, p.Y);
        var under = o+.55f*n;
        var open = o+2*n;
        Check(Abs(Cover(under)-.55f/.75f) < .001f && Cover(open) == 0, "Incorrect rain footprint");
        Check(Abs(Cap(under) - (sill+2.61f-.22f)) < .001f && Cap(open) == eye+2,
              "Mismatched soffit or phantom overhead");
    }

    // Both destinations have a straight kerbside approach. Drive in from
    // farther down the climb, then stop under braking without repositioning.
    static DriveModel Park(bool hill, int hz, bool crossover, bool wet)
    {
        var car = new DriveModel { Wetness = wet ? 1 : 0 };
        car.SetEnvironment(Ground.Sample);
        car.SetObstacles(Ground.Obstacles);
        var target = hill ? new Vector2(-47.55f, -1922.57f) : new Vector2(-43.51f, -1964.055f);
        float yaw = hill ? 146.683f : -79.59f;
        var forward = new Vector2(Sin(yaw*PI/180), Cos(yaw*PI/180));
        var start = target - 5.9f * forward;
        car.Reset(start.X, start.Y, yaw);
        if (crossover) Check(car.TrySwitchVehicle(), "Stationary crossover change failed");
        bool stop = false;
        for (int tick = 0; tick < 7*hz; ++tick)
        {
            float along = Vector2.Dot(new Vector2(car.X, car.Z)-start, forward);
            stop |= along >= 5;
            car.Step(1f/hz, !stop && car.Speed < 3 ? .76f : 0, stop ? .85f : 0, 0, false);
            Check(car.SurfaceWeight(DriveSurfaceKind.Asphalt) == 1, $"Tyre off road at {car.X}, {car.Z}");
            Check(!car.TouchedObstacle && !car.RestoredSafePose && car.Impact == 0, "Contact or recovery");
            Check(ShowerField.WheelCover(Sight.Overhangs, car) == 0, "Shelter reached the road");
            if (stop && car.BodySpeed <= WalkModel.MaxExitSpeed) return car;
        }
        throw new InvalidDataException("Failed to park");
    }

    static float Visit(JsonElement entry, int first, int hz, bool crossover, bool sprint)
    {
        bool hill = entry.GetProperty("target").GetString() == "steps";
        Vector2 door = V(entry.GetProperty("door_xz")), n = V(entry.GetProperty("normal"));
        var sill = entry.GetProperty("sill").GetSingle();
        var count = entry.GetProperty("path").GetProperty("pieces").GetArrayLength()+1;
        CheckRoof(door, n, sill);
        var car = Park(hill, hz, crossover, sprint);
        var walk = new WalkModel(Ground, walkSteps: Steps);
        Vector2 Feet() => new(walk.X, walk.Z);
        Check(walk.TryExit(car), "Cannot exit at the kerb");
        Check(walk.Surface == DriveSurfaceKind.Sidewalk, $"No pavement under exit at {Feet()}");
        var foot = door + n*(hill ? 7.96f : 4.56f);
        var route = hill ? new[] { Feet(), new Vector2(-45.14f, -1923.54f), new Vector2(-39.639f, -1924.306f), foot }
                         : new[] { Feet(), foot };
        int seen = 0;
        void Stride(Vector2 dest, bool publicWay)
        {
            var heading = Vector2.Normalize(dest-Feet());
            float yaw = Angle(heading);
            int limit = 30*hz;
            bool stopping = false;
            do
            {
                Check(--limit > 0, $"Stuck at {Feet()} toward {dest}");
                float eye = walk.EyeY;
                float remaining = Vector2.Dot(dest-Feet(), heading);
                stopping = remaining <= walk.Speed*walk.Speed/40 + .54f*walk.Speed/hz + .025f;
                walk.Step(1f/hz, stopping ? 0 : 1, 0, sprint, IEEERemainder(yaw-walk.Yaw, 360), 0);
                Check(Abs(walk.EyeY-eye) < (sprint ? 4.2f : 3f)/hz, $"Eye jump at {Feet()}");
                if (publicWay)
                    Check(walk.Surface == DriveSurfaceKind.Sidewalk, $"Left public paving at {Feet()}");
                for (int j = 0; j < count; j++)
                {
                    var (box, top) = Supports[first+j];
                    float x = walk.X-box.X, z = walk.Z-box.Z;
                    if (Abs(x*box.C - z*box.S) > box.HalfWidth-.01f ||
                        Abs(x*box.S + z*box.C) > box.HalfLength-.01f) continue;
                    Check(Abs(walk.GroundY-top) < .001f && walk.Surface == DriveSurfaceKind.Sidewalk,
                          $"Support mismatch at {Feet()}");
                    seen |= 1<<j;
                }
            } while (!stopping || walk.Speed > 0);
            Check(Vector2.Distance(dest, Feet()) < .18f, $"Missed {dest} at {Feet()}");
        }
        for (int k = 1; k < route.Length; k++) Stride(route[k], true);
        Stride(door+n*.57f, false);
        int all = (1<<count)-1;
        Check(seen == all && Abs(walk.GroundY-sill)<.001f, $"Missed a tread climbing {seen}/{all} at {Feet()}");
        Check(ShowerField.CoverAt(Sight.Overhangs, walk.X, walk.EyeY, walk.Z) > .5f, "No shelter at the door");
        seen = 0;
        Stride(foot, false);
        Check(seen == all, $"Missed a tread leaving {seen}/{all}");
        for (int k = route.Length-2; k >= 0; k--) Stride(route[k], true);
        float distance = walk.Distance;
        Check(walk.TryEnter(), $"Return to car failed at {Feet()}");
        return distance;
    }

    static void Main()
    {
        using var data = JsonDocument.Parse(Read("entries.json"));
        int first = 74;
        foreach (var entry in data.RootElement.GetProperty("entrances").EnumerateArray())
        {
            float shortest = float.MaxValue, longest = 0;
            foreach (int hz in new[] { 30, 60, 144 })
                foreach (bool crossover in new[] { false, true })
                    foreach (bool sprint in new[] { false, true })
                    {
                        float distance = Visit(entry, first, hz, crossover, sprint);
                        shortest = Min(shortest, distance);
                        longest = Max(longest, distance);
                    }
            first += 1 + entry.GetProperty("path").GetProperty("pieces").GetArrayLength();
            Console.WriteLine($"PASS {entry.GetProperty("way")} GT and crossover, walk and run {shortest:F2}–{longest:F2} m, both ways");
        }
    }
}
