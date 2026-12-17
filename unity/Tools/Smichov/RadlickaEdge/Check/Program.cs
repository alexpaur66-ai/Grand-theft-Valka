// Radlická, northbound. In the game frame the west wall's north corner is
// the origin of this check. U runs along the building and D out to the lawn.
using System;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;

static class Program
{
    static readonly Vector2 Origin = new(-118.318f, -359.393f);
    static readonly Vector2 Along = Vector2.Normalize(new Vector2(-108.142f, -422.205f)-Origin);
    static readonly Vector2 Out = new(Along.Y, -Along.X);
    static Vector2 Where(float u, float d) => Origin + u*Along + d*Out;
    static float Yaw(Vector2 v) => Atan2(v.X, v.Y)*180/PI;
    static string FileAt(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new(File.ReadAllBytes(FileAt("Ground.bytes")));
    static readonly string Steps = File.ReadAllText(FileAt("WalkSteps.csv"));
    static readonly SightLine Sight = new(Ground.Obstacles, null,
        File.ReadAllText(FileAt("Overhangs.csv")), File.ReadAllText(FileAt("CameraTops.csv")));

    static void Require(bool ok, string message)
    {
        if (!ok) throw new InvalidDataException(message);
    }

    static DriveModel Approach(int hz, bool crossover, bool wet)
    {
        var car = new DriveModel { Wetness = wet ? 1 : 0 };
        car.SetEnvironment(Ground.Sample);
        car.SetObstacles(Ground.Obstacles);
        var forward = Vector2.Normalize(-Along+.18f*Out);
        var start = Where(57.5f, 11.53f) - forward*6;
        car.Reset(start.X, start.Y, Yaw(forward));
        if (crossover) Require(car.TrySwitchVehicle(), "Cannot change vehicle at rest");
        bool stop = false;
        for (int i = 0; i < 8*hz; i++)
        {
            stop |= Vector2.Dot(new Vector2(car.X, car.Z)-start, forward) > 5;
            car.Step(1f/hz, car.Speed < 3 && !stop ? .76f : 0, stop ? .85f : 0, 0, false);
            Require(car.SurfaceWeight(DriveSurfaceKind.Asphalt) == 1, $"Wheel off asphalt {car.X},{car.Z}");
            Require(!car.TouchedObstacle && !car.RestoredSafePose && car.Impact == 0, "Blocked approach");
            Require(ShowerField.WheelCover(Sight.Overhangs, car) == 0, "Unintended vehicle shelter");
            if (stop && car.BodySpeed <= WalkModel.MaxExitSpeed) return car;
        }
        throw new InvalidDataException("Did not stop at kerb");
    }

    static float Visit(int hz, bool crossover, bool run)
    {
        var car = Approach(hz, crossover, run);
        var walker = new WalkModel(Ground, walkSteps: Steps);
        Vector2 Feet() => new(walker.X, walker.Z);
        Require(walker.TryExit(car), "No exit at kerb");
        var start = Feet();
        int crossings = 0;
        void Go(Vector2 destination, bool wall = false)
        {
            var unit = Vector2.Normalize(destination-Feet());
            float yaw = Yaw(unit);
            int limit = 45*hz;
            bool stop;
            do
            {
                Require(--limit > 0, $"Blocked at {Feet()} on way to {destination}");
                float remaining = Vector2.Dot(destination-Feet(), unit);
                stop = remaining < walker.Speed*walker.Speed/40 + walker.Speed*.5f/hz + .025f;
                float eye = walker.EyeY;
                var before = walker.Surface;
                walker.Step(1f/hz, stop ? 0 : 1, 0, run, yaw-walker.Yaw, 0);
                float u = Vector2.Dot(Feet()-Origin, Along);
                float d = Vector2.Dot(Feet()-Origin, Out);
                if (wall)
                {
                    Require(walker.Surface == DriveSurfaceKind.Sidewalk && d > .42f && d < 2.84f,
                            $"Off pavement at {Feet()}");
                    Require(Abs(walker.EyeY-eye) < 1f/hz, "Abrupt eye movement on pavement");
                }
                if (before != walker.Surface && (before == DriveSurfaceKind.Grass || walker.Surface == DriveSurfaceKind.Grass))
                    ++crossings;
                if (u >= 4 && u <= 63 && d < 10)
                {
                    Require(ShowerField.CoverAt(Sight.Overhangs, walker.X, walker.EyeY, walker.Z) == 0,
                            "Phantom pedestrian shelter");
                    float top = Sight.CameraY(walker.X, walker.EyeY, walker.Z, walker.X, walker.EyeY+1, walker.Z);
                    Require(top == walker.EyeY+1, "Phantom overhead obstruction");
                }
            } while (!stop || walker.Speed != 0);
            Require(Vector2.Distance(destination, Feet()) < .18f, $"Missed {destination} from {Feet()}");
        }

        // Walk round the back of the parked car, across both granite seams
        // and up to the generator door near the north corner. Return farther
        // out on the same pavement for the opposite view of the openings.
        var behind = Where(60.8f, 12.6f);
        var curb = Where(60.8f, 8.35f);
        Go(behind);
        Go(curb);
        Require(walker.Surface == DriveSurfaceKind.Sidewalk, "Missed outer pavement");
        Go(Where(60.8f, 5));
        Require(walker.Surface == DriveSurfaceKind.Grass, "Missed lawn");
        Go(Where(60.8f, 2.2f));
        Go(Where(63, .64f), true);
        Go(Where(2.30f, .77f), true);
        Go(Where(5, 2.48f), true);
        Go(Where(60.8f, 2.48f), true);
        Go(curb);
        Go(behind);
        Go(start);
        Require(crossings == 4, "Unexpected lawn crossings");
        float distance = walker.Distance;
        Require(walker.TryEnter(), "Cannot return to parked car");
        return distance;
    }

    static void Main()
    {
        foreach (bool crossover in new[] {false, true})
        {
            float lo = float.MaxValue, hi = 0;
            foreach (int hz in new[] {30, 60, 144})
                foreach (bool run in new[] {false, true})
                {
                    float metres = Visit(hz, crossover, run);
                    lo = Min(lo, metres);
                    hi = Max(hi, metres);
                }
            Console.WriteLine($"PASS {(crossover ? "Crossover" : "GT")} Radlická kerb and door, " +
                              $"walk and run {lo:F2}–{hi:F2} m, no roof or blocking prop");
        }
    }
}
