using System;
using PragueDrive;
using static System.MathF;

static partial class RideCheck
{
    // Cross a kerb, shelter the glass under a roof, brake to a standstill,
    // open a door, get back in and swap twice. The trace receives the same
    // inputs as the presented body, including sub-tick and paused frames.
    static void WetReplay(bool cross)
    {
        // A short raised crossing leads onto asphalt so the rear tyres can mark it.
        DriveSurface Road(float x, float z) => z < 0 ? new DriveSurface(0) :
            new DriveSurface(.15f, z < 2 ? DriveSurfaceKind.Sidewalk : DriveSurfaceKind.Asphalt);
        var roof = new[] { (new DriveObstacle(0, 4, 6, 4, 0), 3f) };
        var p = new Pair();
        p.SetEnvironment(Road);
        p.SetObstacles(Array.Empty<DriveObstacle>());
        p.Reset(0, -10, 0);
        if (cross) Check(p.Switch(), "wet start");
        var walk = new WalkModel(Road, Array.Empty<DriveObstacle>());
        var wipers = new WiperDrive();
        var marks = new GtSkids(Road);
        var replay = new DriveRecorder(10, 500);
        float rain = 0, time = 0, maxBump = 0, angle = 0;
        int sheltered = 0, sliding = 0, partial = 0, edge = 0;
        for (int n = 0; n < 1600; n++)
        {
            float dt = n % 3 == 0 ? 1f / 360 : 1f / 144;
            bool brake = p.Z > 6;
            if (brake && p.Car.BodySpeed <= DriveModel.Stopped) break;
            rain = ShowerField.Ramp(rain, true, dt);
            p.Wetness = ShowerField.RoadWetness(rain, ShowerField.WheelCover(roof, p.Car));
            time += dt;
            p.Step(dt, brake ? 0 : 1, brake ? 1 : 0, 0, brake);
            var pose = p.View.Pose;
            if (p.View.LastTicks == 0) partial++;
            maxBump = Max(maxBump, p.Car.Bump);
            float glass = ShowerField.GlassRain(rain, roof, pose);
            wipers.Step(glass, time, p.Speed);
            if (glass == 0 && rain == 1) sheltered++;
            if (Abs(glass - ShowerField.GlassRain(rain, roof, p.Car)) > .001f) edge++;
            angle = Max(angle, wipers.Sweep);
            marks.Step(p.Car, pose, dt, dt, brake ? 0 : 1, brake ? 1 : 0, brake);
            sliding += marks.WriteCount;
            for (int i = 0; i < marks.WriteCount; ++i)
            {
                int slot = (marks.WriteStart + i) % GtSkids.Limit;
                int end = (slot + 1) * GtSkids.VerticesPerStrip;
                var centre = (marks.Vertices[end - 2].Position + marks.Vertices[end - 1].Position) * .5f;
                Check(Abs(centre.Z - ((float)pose.Z - p.Car.HalfWheelbase)) < .0001f &&
                      Abs(Abs(centre.X) - p.Car.HalfTrack) < .0001f, "wet strip ahead of presented rear tyre");
            }
            var sample = new DriveSample((float)pose.X, pose.BodyHeight, (float)pose.Z, pose.Yaw, pose.Pitch,
                pose.Roll, pose.SteerAngle, pose.Spin0, p.Speed / p.Car.WheelRadius * 180 / PI);
            if (!replay.Record(dt, sample) || !replay.TryGet(0, out var saved) || saved.Z != sample.Z ||
                saved.Y != sample.Y || Abs(IEEERemainder(saved.Wheel - sample.Wheel, 360)) > .001f)
                throw new InvalidOperationException($"wet replay diverged at {n}");
            if (n == 230)
            {
                Check(!p.Switch() && !walk.TryExit(p.Car), "moving vehicle allowed a swap or exit");
                float phase = p.View.Fraction;
                p.Step(0, 0, 0, 0, false);
                Check(Pair.Same(pose, p.View.Pose) && phase == p.View.Fraction, "pause advanced a partial tick");
            }
        }
        Console.WriteLine($"{Name(cross)} wet replay: {replay.Count} poses, {partial} sub-tick, {sheltered} sheltered, {sliding} skid strips, bump {maxBump:F2}");
        Check(maxBump > 0 && partial > 0 && angle > 0 && sheltered > 0 && edge > 0 && sliding > 0, "wet replay coverage");
        Check(p.Car.BodySpeed <= DriveModel.Stopped && walk.TryExit(p.Car), "wet exit");
        p.Copy.Park();
        p.View.Snap(p.Car);
        Check(Pair.Same(p.View.Pose, Pair.Of(p.Copy)) && walk.TryGetGtDoor(out _, out _, out _), "wet parked pose");
        walk.Step(.02f, 0, 0, false, 0, 0);
        Check(walk.TryEnter(), "wet re-entry");
        p.View.Snap(p.Car);
        for (int i = 0; i < 2; ++i)
        {
            float grip = p.Car.Wetness;
            bool switched = p.Switch();
            Check(switched && p.Car.Wetness == grip && p.View.Fraction == 0 &&
                Pair.Same(p.View.Pose, RidePose.Of(p.Car)) && Pair.Same(p.View.Pose, Pair.Of(p.Copy)), "wet swap");
            p.Step(.001f, 0, 0, 0, true);
            Check(p.View.LastTicks == 0 && Pair.Same(p.View.Pose, RidePose.Of(p.Car)), "sub-tick after swap");
        }
        Check(p.View.GuardSnaps == 0 && p.Mismatches == 0 && p.FractionMismatches == 0, "wet physics or accumulator mismatch");
    }
}
