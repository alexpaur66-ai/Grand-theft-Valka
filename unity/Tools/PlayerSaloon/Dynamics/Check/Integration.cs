#if LIVE
using System;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;

static partial class Program
{
    static void RackAndSpin()
    {
        var car = Car(VehicleBody.Saloon);
        foreach (float side in new[] { -1f, 1f })
        {
            int inner = side > 0 ? 1 : 0;
            Run(car, 2, steer: side);
            float a = side * car.WheelSteerAngle(inner);
            float b = side * car.WheelSteerAngle(1 - inner);
            Check(Abs(a - 24) < .001f && b > 19 && b < 20, $"front lock {a} / {b}");
            float radius = .68f + 2.42f / Tan(a * PI / 180);
            Check(Abs(radius - (2.42f / Tan(b * PI / 180) - .68f)) < .001f, "different centres of turn");
            Report["inner_outer_lock_deg"] = new[] { a, b };
            Report["rear_axle_turn_radius_m"] = radius;

            car.Reset(0, 0);
            Run(car, 2, gas: 1);
            for (int i = 0; i < 4; i++)
                Check(Abs(IEEERemainder(car.WheelRollAngle(i) - car.Z / .285f * 180 / PI, 360)) < .005f,
                      $"wheel {i} has the wrong rolling radius");
            car.Reset(0, 0);
        }
    }

    static void DriveAxle()
    {
        float SplitGrip(bool grassBehind, bool reverse)
        {
            // Same total tyre resistance. Only the driven pair changes.
            var car = Car(VehicleBody.Saloon, (x, z) => new DriveSurface(0,
                (z < 0) == grassBehind ? DriveSurfaceKind.Grass : DriveSurfaceKind.Asphalt));
            Run(car, reverse ? 1.04f : .7f, reverse ? 0 : 1, reverse ? 1 : 0);
            Check(Abs(car.Z) < 1.21f && car.SurfaceWeight(DriveSurfaceKind.Grass) == .5f, "left split surface");
            return reverse ? -car.Speed : car.Speed;
        }
        foreach (bool reverse in new[] { false, true })
        {
            float paved = SplitGrip(false, reverse), grass = SplitGrip(true, reverse);
            Check(grass > .5f && paved > grass + .3f, $"rear axle speed {grass} grass, {paved} paved");
            Report[(reverse ? "reverse" : "forward") + "_split_surface_mps_asphalt_grass_rear"] = new[] { paved, grass };
        }
        var c = Car(VehicleBody.Saloon);
        Run(c, 25, gas: 1);
        int previous = c.Gear;
        Check(previous == 4, "missing fourth gear");
        for (int i = 0; i < 600 && c.Speed > 0; i++)
        {
            c.Step(1 / 60f, 0, .5f, 0, false);
            Check(c.Rpm >= 900 && c.Rpm <= 6800 && previous - c.Gear is 0 or 1, "invalid downshift");
            previous = c.Gear;
        }
        Check(c.Speed == 0 && previous == 1, "did not stop in first");
    }

    // Independent transform of the contract hubs through the car view's
    // pivot. Test the actual returned wheel and shell poses together.
    static float TravelAt(RidePose pose, int wheel)
    {
        var hub = new Vector3(wheel % 2 == 0 ? -.68f : .68f, .285f, wheel < 2 ? 1.21f : -1.21f);
        var pivot = new Vector3(0, .508f, 0);
        var rotation = Quaternion.CreateFromYawPitchRoll(0, pose.Pitch * PI / 180, pose.Roll * PI / 180);
        float rest = pose.BodyHeight + (pivot + Vector3.Transform(hub - pivot, rotation)).Y;
        return pose.WheelHeight(wheel) - rest;
    }

    static void Travel()
    {
        float max = 0, min = 0;
        foreach (float yaw in new[] { -16f, 0, 16f, 164f, 180f, 196f })
        {
            var car = Car(VehicleBody.Saloon, (x, z) => z < 0 ? new DriveSurface(0)
                : new DriveSurface(.14f, DriveSurfaceKind.Sidewalk));
            bool reverse = yaw > 90;
            car.Reset(0, -9, yaw);
            for (int tick = 0; tick < 1200; tick++)
            {
                car.Step(1f / 240, reverse ? 0 : 1, reverse ? 1 : 0, 0, false);
                var p = RidePose.Of(car);
                for (int i = 0; i < 4; i++)
                {
                    float travel = TravelAt(p, i);
                    max = Max(max, travel);
                    min = Min(min, travel);
                    float z = car.Z + Cos(yaw * PI / 180) * car.End(i) - Sin(yaw * PI / 180) * car.Side(i);
                    Check(p.WheelHeight(i) >= (z < 0 ? 0 : .14f) + .28499f, $"tyre {i} through road");
                }
            }
            Check(car.Z > 3 && car.SurfaceWeight(DriveSurfaceKind.Sidewalk) == 1, "kerb crossing incomplete");
        }
        Check(max > .074f && max < .07501f && min < -.089f && min > -.09001f, $"suspension range {min}..{max}");
        Report["kerb_hub_travel_m_min_max"] = new[] { min, max };
    }

    static void WetReplay()
    {
        foreach (int rate in Rates)
        {
            var car = Car(VehicleBody.Saloon, (x, z) => new DriveSurface(.09f * z, DriveSurfaceKind.Cobble), 1);
            var view = new RidePresentation(car);
            // Repeat a lane change, handbrake turn, brake-to-reverse and
            // launch. Timed segments align at all three render rates.
            for (int lap = 0; lap < 2; lap++)
            {
                for (int frame = 0; frame < 12 * rate; frame++)
                {
                    int t = frame / rate;
                    float steer = t == 3 || t == 6 ? 1 : t == 4 || t == 9 ? -1 : 0;
                    float dt = 1f / rate;
                    car.Step(dt, t < 6 || t >= 10 ? 1 : 0, t >= 7 && t < 10 ? 1 : 0, steer, t == 6);
                    view.Advance(car, dt);
                    var p = view.Pose;
                    Check(!view.Snapped && p.Body == VehicleBody.Saloon && !p.Crossover && car.Wetness == 1,
                          $"unexpected cut {frame} at {rate} Hz");
                    Check(car.BodySpeed < 32 && car.Slip <= 1 && Abs(p.Pitch) < 10 && Abs(p.Roll) < 12 &&
                          Abs(p.SteerFL) < 24.001f && Abs(p.SteerFR) < 24.001f, "unstable wet slide");
                }
            }
            Check(!car.Reversing && car.Speed > 0, "wet throttle did not recover from reverse");
        }
    }

    static void SwitchAndPresentation()
    {
        var car = Car(VehicleBody.Gt, wet: .75f);
        var view = new RidePresentation(car);
        foreach (var next in new[] { VehicleBody.Saloon, VehicleBody.Gt, VehicleBody.Crossover,
                                    VehicleBody.Saloon, VehicleBody.Crossover, VehicleBody.Gt })
        {
            // Prime the reverse timer on the first car. Later swaps start
            // with reverse already engaged and the handbrake still held.
            car.Step(.25f, 0, car.Reversing ? 0 : 1, 1, car.Reversing);
            view.Advance(car, .25f);
            Check(!car.TrySwitchVehicle((VehicleBody)99) && !car.TrySwitchVehicle(car.Body) &&
                  car.SteerAngle > 10, "invalid or redundant selection changed the car");
            RidePose old = view.Pose;
            Check(car.TrySwitchVehicle(next), $"could not select {next}");
            // Deliberately miss the normal Snap call. The guard must work
            // even before the first full tick of the next body.
            car.Step(.002f, 0, 1, 0, false);
            view.Advance(car, .002f);
            var p = view.Pose;
            Check(view.Snapped && p.Body == next && p.Spin0 == 0 && p.SteerFL == 0 &&
                  p.Height0 == car.WheelRadius && RidePose.Lerp(old, p, .1f).Height0 == p.Height0, "mixed-body pose");
            Run(car, .2f, brake: 1);
            Check(car.Gear == 1 && car.Speed == 0 && car.Wetness == .75f, "stale reverse hold or weather");
            Run(car, 1, brake: 1);
            Check(car.Reversing && car.Speed < 0 && !car.TrySwitchVehicle(old.Body), "switched while reversing");
            Run(car, 2, hand: true);
            view.Snap(car);
        }
        Check(view.GuardSnaps == 6 && car.Body == VehicleBody.Gt, "body cuts");
    }

    static void Bumpers()
    {
        foreach (bool moving in new[] { false, true })
        {
            var car = Car(VehicleBody.Gt);
            var wall = new[] { new DriveObstacle(-3, 2.14f, 3, 2.25f) };
            if (moving) car.SetMovingObstacles(wall);
            else car.SetObstacles(wall);
            Check(!car.TrySwitchVehicle(VehicleBody.Saloon) && car.Body == VehicleBody.Gt &&
                  car.ContactHalfLength == 2.12f && car.Z == 0, "accepted a switch into a wall");
            car.Reset(0, -6);
            Check(car.TrySwitchVehicle(VehicleBody.Saloon) && car.ContactHalfLength == 2.15f, "saloon envelope");
            Run(car, 3, gas: 1);
            Check(car.TouchedObstacle && Abs(car.Z + .01f) < .001f, $"bumper at {car.Z + 2.15f}");
        }
        var lane = new DriveModel();
        lane.Reset(0, DriveModel.WallZ - 2.13f);
        Check(!lane.TrySwitchVehicle(VehicleBody.Saloon), "ignored lane limit");
    }

    static void StreetStarts()
    {
        var district = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var map = new FreeDriveMap(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Route.csv")));
        var car = Car(VehicleBody.Saloon);
        car.SetEnvironment(district.Sample);
        car.SetObstacles(district.Obstacles);
        float rollback = 0, peak = 0, shortest = float.PositiveInfinity;
        // Free-drive stops on Na Konvářce and Pod Děvínem, plus a steep
        // off-route straight. Sample 2 m from DriveLinks/Replay's sixth
        // approach waypoint and face uphill (© OpenStreetMap contributors).
        var starts = new[] {
            map.At(2148), map.At(2190), map.At(2340), map.At(2418), map.At(2506),
            new FreeDriveMap.Place(0, 37.4481f, -1506.732f, -168.2261f, "DriveLinks approach")
        };
        foreach (var spot in starts)
        foreach (int wet in new[] { 0, 1 })
        foreach (bool backing in new[] { false, true })
        {
            car.Reset(spot.X, spot.Z, spot.Yaw + (backing ? 180 : 0));
            car.Wetness = wet;
            float grade = (backing ? 1 : -1) * Tan(car.Pitch * PI / 180);
            Check(grade > .06f, $"expected an uphill start at {spot.Name} ({spot.Station}), got {grade}");
            peak = Max(grade, peak);
            Run(car, 1);
            Check(car.Speed == 0 && car.X == spot.X && car.Z == spot.Z, $"crept at {spot.Name} ({spot.Station})");
            float distance = 0;
            for (int frame = 0; frame < 120; frame++)
            {
                car.Step(1f / 60, backing ? 0 : 1, backing ? 1 : 0, 0, false, true);
                distance = (car.X - spot.X) * Sin(spot.Yaw * PI / 180) + (car.Z - spot.Z) * Cos(spot.Yaw * PI / 180);
                rollback = Max(rollback, -distance);
                Check(!car.TouchedObstacle && !car.RestoredSafePose && car.SurfaceWeight(DriveSurfaceKind.Asphalt) == 1,
                      $"left road or contacted obstacle at {spot.Name} ({spot.Station})");
            }
            shortest = Min(shortest, distance);
        }
        Check(peak > .16f && rollback < .002f && shortest > 1.2f, $"launch {shortest}, rollback {rollback}");
        Report["street_start_peak_grade_pct"] = peak * 100;
        Report["street_start_min_forward_or_reverse_m_in_2s"] = shortest;
        Report["street_start_max_rollback_m"] = rollback;
    }
}
#endif
