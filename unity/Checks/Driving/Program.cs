using System;
using System.Diagnostics;
using PragueDrive;
using static System.MathF;

// The project compiles the very same C# files as the player. No Unity stubs.
static partial class Program
{
    const float Dt = 1f / 60f;
    static readonly Func<float, float, DriveSurface> Flat = (x, z) => new DriveSurface(0);

    static int Main()
    {
        Action[] tests = {
            StraightAndReverse, StationaryAndReset, ManualSteering, FrameRates, Manoeuvring, SignalReturn,
            PavementAndReturn, WheelContacts, RollingTyres, UTurns, Handbrake, BrakeGrip, WetGrip, GradeAndGrip,
            RotatedCollisions, MovingContact, NarrowGap, LongRoute, RepeatedSlides, VehicleSwap, CrossoverRide, CrossoverStops,
            FeelStandardUnchanged, FeelPresetsMeasured, FeelStaysStable, FeelSwitchMidDrive, CameraFeelTable
        };
        int failed = 0;
        foreach (var test in tests)
        {
            try { test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} driving checks passed");
        return failed == 0 ? 0 : 1;
    }

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    static void Near(float actual, float wanted, float tolerance = .001f) =>
        Check(Abs(actual - wanted) <= tolerance, $"Expected {wanted} ± {tolerance}, received {actual}");

    static void Run(DriveModel car, int frames, float gas = 0f, float brake = 0f, float steer = 0f, bool hand = false)
    {
        for (int i = 0; i < frames; ++i) car.Step(Dt, gas, brake, steer, hand);
    }

    static void VehicleSwap()
    {
        var car = new DriveModel { Wetness = .75f };
        car.SetEnvironment((x, z) => new DriveSurface(.08f * x + .12f * z));
        car.Reset(15.25f, -98.5f, 0);
        Check(!car.IsCrossover && car.HalfWheelbase == DriveModel.Axle, "GT must remain the default");
        Run(car, 19, brake: 1, steer: 1);
        Check(car.TrySwitchVehicle() && car.IsCrossover, "Could not switch on a grade");
        Check(car.X == 15.25f && car.Z == -98.5f && car.Yaw == 0 && car.Wetness == .75f,
              "Switch moved the car or changed the weather");
        Near(car.Pitch, -Atan(.12f) * 180 / PI);
        Near(car.Roll, Atan(.08f) * 180 / PI);
        Near(car.HalfWheelbase, 1.18584f, .00001f);
        Near(car.HalfTrack, .712785f, .00001f);
        Near(car.WheelRadius, .32391f, .00001f);
        for (int i = 0; i < 4; i++)
        {
            float x = car.X + (i % 2 == 0 ? -.712785f : .712785f);
            float z = car.Z + (i < 2 ? 1.18584f : -1.18584f);
            Near(car.WheelHeight(i), .08f * x + .12f * z + .32391f, .00001f);
            Check(car.WheelSteerAngle(i) == 0 && car.WheelRollAngle(i) == 0, "Wheel state leaked");
        }
        Run(car, 6, brake: 1);
        Check(car.Speed == 0 && !car.Reversing, "Old reverse hold carried across");
        Run(car, 40, brake: 1);
        Check(car.Speed < -1 && !car.TrySwitchVehicle() && car.Reversing, "Switched while reversing");
        Run(car, 90, hand: true);
        Check(car.TrySwitchVehicle() && !car.IsCrossover && car.BodySpeed == 0 &&
              car.Gear == 1 && car.Rpm == 900 && car.WheelRadius == DriveModel.TyreRadius,
              "Failed to settle back onto the GT tyres");
    }

    static void CrossoverRide()
    {
        var car = new DriveModel();
        car.SetEnvironment(Flat);
        car.SetObstacles(new[] { new DriveObstacle(-4, 10, 4, 11) });
        Check(car.TrySwitchVehicle(), "Could not select crossover");
        car.Reset(0, 0);
        Run(car, 90, steer: 1);
        Check(car.IsCrossover, "Travel lost the crossover");
        Near(car.WheelSteerAngle(1), Atan2(Tan(.637f), 1 - .712785f * Tan(.637f) / (2 * 1.18584f)) * 180 / PI);
        Check(car.WheelSteerAngle(0) < car.SteerAngle && car.SteerAngle < car.WheelSteerAngle(1),
              "Inside and outside lock reversed");
        car.Reset(0, 0);
        Run(car, 60, 1);
        Check(!car.TrySwitchVehicle() && car.Speed > 4, "Switched under power");
        for (int i = 0; i < 4; ++i)
            Near(IEEERemainder(car.WheelRollAngle(i) - car.Z / .32391f * 180 / PI, 360), 0);
        Run(car, 180, 1);
        Near(car.Z, 10 - DriveModel.HalfLength, .002f);
        Run(car, 30, hand: true);
        Check(car.TrySwitchVehicle() && car.IsCrossover == false, "Blocked switch beside wall");
        Run(car, 30, hand: true);
        Near(car.Z, 10 - DriveModel.HalfLength, .002f);
    }

    // A diagonal change of grade loads one corner on the downhill run.
    // Mirror it to check both front stops, then hit a square kerb with both.
    static void CrossoverStops()
    {
        const float tick = 1f/240f;
        DriveModel Car(float direction)
        {
            var car = new DriveModel();
            car.SetEnvironment((x, z) => new DriveSurface(-.12f*z + .06f*Max(0f, z + direction*x)));
            car.Reset(0, -14);
            Check(car.TrySwitchVehicle(), "Cannot select crossover on a slope");
            return car;
        }

        float Compression(DriveModel car)
        {
            float tilt = Sin(car.Pitch*PI/180), lean = Sin(car.Roll*PI/180);
            float loaded = float.NegativeInfinity;
            for (int i = 0; i < 4; i++)
            {
                float body = car.BodyHeight - tilt*car.End(i) + lean*car.Side(i);
                loaded = Max(loaded, car.WheelHeight(i) - car.WheelRadius - body);
            }
            Check(loaded <= .03201f, $"Tyre exceeded arch travel ({loaded:F5} m)");
            return loaded;
        }

        var right = Car(1);
        var left = Car(-1);
        float previous = right.BodyHeight, rate = 0, peak = 0, compression = 0;
        for (int frame = 0; frame < 1920 && right.Z < 5; frame++)
        {
            right.Step(tick, .06f, 0, 0, false);
            left.Step(tick, .06f, 0, 0, false);
            float vertical = (right.BodyHeight - previous)/tick;
            if (Abs(right.Z) < 3) peak = Max(peak, Abs(vertical-rate)/tick);
            rate = vertical;
            previous = right.BodyHeight;
            compression = Max(compression, Compression(right));
            Near(Compression(left), Compression(right), .00001f);
            Near(left.BodyHeight, right.BodyHeight, .00001f);
            Near(left.Roll, -right.Roll);
            Near(left.Z, right.Z);
        }
        Check(right.Z >= 5 && compression > .026f && peak < 3,
            $"Downhill stop at {right.Z:F2} m, {compression:F5} m compression and {peak:F2} m/s² peak");

        right.SetEnvironment((x, z) => z < 0 ? new DriveSurface(0, DriveSurfaceKind.Cobble)
            : new DriveSurface(DriveModel.CurbHeight, DriveSurfaceKind.Sidewalk));
        right.Reset(0, -6);
        float hit = 0;
        for (int frame = 0; frame < 1440 && right.Z < 6; frame++)
        {
            right.Step(tick, .45f, 0, 0, false);
            hit = Max(hit, Compression(right));
            Near(right.Roll, 0);
        }
        Check(right.Z >= 6 && hit > .0319f, "Square kerb missed the hard stop");
        Run(right, 180, hand: true);
        Near(right.BodyHeight, DriveModel.CurbHeight);
        Check(right.TrySwitchVehicle() && right.TrySwitchVehicle(), "Cannot reselect vehicle");
        right.Reset(0, -6);
        Run(right, 60);
        Near(right.BodyHeight, 0);
        Near(right.Pitch, 0);
        Near(right.Roll, 0);
    }

    static void StraightAndReverse()
    {
        var car = new DriveModel();
        int gears = 0;
        for (int i = 0; i < 420; ++i)
        {
            Run(car, 1, 1f);
            gears |= 1 << car.Gear;
            Check(car.Rpm >= 900 && car.Rpm <= 6800, "Invalid engine speed");
        }
        Check(gears == 30 && car.Speed > 20f && car.Speed < 24.5f, "Did not reach fourth");
        Check(car.Pitch < 0 && !car.Braking, "Body should squat under power");
        Near(car.Kph, 3.6f * car.Speed);
        Run(car, 20, brake: 1f);
        Check(car.Braking && car.Pitch > .6f, "No brake dive");
        for (int i = 0; i < 160 && car.Speed > 0; ++i) Run(car, 1, brake: 1f);
        Near(car.Speed, 0);
        Run(car, 10, brake: 1f);
        Check(!car.Reversing && car.Speed == 0, "Reverse engaged too quickly");
        Run(car, 90, brake: 1f);
        Check(car.Reversing && car.Speed < -2 && car.Gear == -1, "No reverse");
        Run(car, 120, 1f);
        Check(car.Speed > 0 && !car.Reversing, "Could not return to first");
        Run(car, 120, hand: true);
        Near(car.Speed, 0);
    }

    static void StationaryAndReset()
    {
        var car = new DriveModel();
        Run(car, 160, 1f, 0f, 1f);
        car.Reset();
        Run(car, 60, steer: 1f);
        Near(car.X, 3.2f);
        Near(car.Z, -39f);
        Near(car.Yaw, 0);
        Near(car.Rpm, 900);
        Near(car.WheelAngle, 0);
        Near(car.Impact + car.Slip + car.Bump, 0);
        Check(car.Gear == 1, "Reset kept previous gear");
        Check(car.WheelSteerAngle(1) > car.SteerAngle && car.SteerAngle > car.WheelSteerAngle(0),
            "Inside front wheel should turn tighter");
        Near(car.WheelSteerAngle(2), 0);
        Run(car, 6, 1f, 0f, 1f);
        Check(car.WheelRollAngle(2) > car.WheelRollAngle(3), "Outside rear should travel further");
    }

    static void ManualSteering()
    {
        var car = new DriveModel();
        car.SetEnvironment(Flat);
        car.Reset(10, 55, 7f);
        Run(car, 180, 1f);
        Near(car.Yaw, 7f);
        Check(car.X > 12f, "Input heading was lost");
        float a = car.Yaw;
        Run(car, 35, .6f, 0f, 1f);
        Check(car.Roll > .4f && car.Yaw > a + 8f, "Right steering should lift the right side");
        Run(car, 70, .2f, 0f, -1f);
        Check(car.Roll < -.4f && car.Yaw < a, "No countersteer");
    }

    static void FrameRates()
    {
        CompareFrameRates(0);
        CompareFrameRates(1);
    }

    static void CompareFrameRates(float wetness)
    {
        DriveModel reference = null;
        foreach (int hz in new[] { 60, 4, 15, 24, 30, 50, 59, 72, 90, 120, 144, 240 })
        {
            var c = new DriveModel { Wetness = wetness };
            c.SetEnvironment((x, z) => new DriveSurface(23f + .07f * z + (x > 6f ? .14f : 0f)));
            for (int seconds = 0; seconds < 12; ++seconds)
            {
                float steer = seconds == 3 ? .5f : seconds == 6 ? -.3f : 0f;
                for (int i = 0; i < hz; ++i)
                    c.Step(1f / hz, .65f, seconds == 10 ? .8f : 0f, steer, seconds == 6);
            }
            reference ??= c;
            Near(c.X, reference.X);
            Near(c.Z, reference.Z);
            Near(c.Yaw, reference.Yaw);
            Near(c.Speed, reference.Speed);
            Near(c.BodyHeight, reference.BodyHeight);
            Near(c.WheelRollAngle(0), reference.WheelRollAngle(0));
        }
    }

    static void PavementAndReturn()
    {
        var c = new DriveModel();
        c.Reset(3.2f, -39, 8);
        float bump = 0, roll = 0;
        for (int i = 0; i < 600 && c.X < 5.94f; ++i)
        {
            Run(c, 1, .38f);
            bump = Max(bump, c.Bump);
            roll = Max(roll, c.Roll);
            Check(c.Impact == 0, "Sidewalk registered as a barrier");
        }
        Run(c, 135, hand: true);
        Check(c.X > 6 && c.Surface == DriveSurfaceKind.Sidewalk, $"Failed to park on pavement at {c.X}");
        Check(bump > .3f && roll > 4f, "Missing curb feedback");
        Near(c.BodyHeight, .14f);
        for (int i = 0; i < 4; ++i) Near(c.WheelHeight(i), .14f + DriveModel.TyreRadius);
        for (int i = 0; i < 500 && c.X > 3.65f; ++i) Run(c, 1, brake: 1f);
        Run(c, 120, hand: true);
        Check(c.X < 4 && c.Surface == DriveSurfaceKind.Cobble, "Could not reverse back onto road");
        Near(c.BodyHeight, 0);
        Near(c.Roll, 0);
    }

    static void WheelContacts()
    {
        var car = new DriveModel();
        car.Reset(5, 0);
        Near(car.WheelHeight(1) - car.WheelHeight(0), .14f);
        Near(car.BodyHeight, .07f);
        Near(car.SurfaceWeight(DriveSurfaceKind.Sidewalk), .5f);
        Near(car.SurfaceWeight(DriveSurfaceKind.Cobble), .5f);
        Near(car.SurfaceWeight(DriveSurfaceKind.Asphalt), 0f);
        Check(car.Roll > 5 && car.Roll < 5.5f, "Incorrect cross slope");
        car.Reset(-5, 0);
        Check(car.Roll < -5f, "Left side should be elevated");
        car.Reset(5, 0, 90);
        Near(car.WheelHeight(0) - car.WheelHeight(2), .14f);
        Check(car.Pitch < -3f, "Front should be elevated");
        Near(DriveModel.GroundHeight(6, 76), .07f);
        Near(DriveModel.GroundHeight(-7, -78), 0);
    }

    static void Manoeuvring()
    {
        // One held keyboard pedal should give a usable speed both ways on the hill.
        foreach (int hz in new[] { 12, 30, 60, 144, 240 })
        foreach (float grade in new[] { -.15f, 0f, .15f })
        foreach (bool reverse in new[] { false, true })
        {
            var car = new DriveModel();
            car.SetEnvironment((x, z) => new DriveSurface(grade * z));
            float target = reverse ? DriveModel.ManoeuvreReverseKph : DriveModel.ManoeuvreKph;
            float fps = 1f / hz, peak = 0;
            for (int i = 0; i < hz * 7; ++i)
            {
                car.Step(fps, reverse ? 0 : 1, reverse ? 1 : 0, 0, false, true);
                peak = Max(peak, car.Kph);
            }
            Check(car.Reversing == reverse && peak < target + .5f && Abs(car.Kph - target) < .2f,
                $"Manoeuvring at {hz} Hz and {grade} grade, wanted {target}, actual {car.Kph}, peak {peak}");
            for (int i = 0; i < 2 * hz; ++i) car.Step(fps, 0, 0, 0, true, true);
            Check(car.Speed == 0, "Handbrake must still stop the car");
        }

        var fast = new DriveModel();
        fast.SetEnvironment(Flat);
        Run(fast, 180, 1, 0, 0);
        float v = fast.Speed;
        fast.Step(Dt, 1, 0, 0, false, true);
        Check(fast.Speed < v && v - fast.Speed < .08f, "Entering slow mode should brake gently");
        for (int i = 0; i < 480; i++) fast.Step(Dt, 1, 0, 0, false, true);
        Near(fast.Kph, DriveModel.ManoeuvreKph, .1f);
        fast.Step(Dt, 0, 0, 0, false, true);
        Check(!fast.Braking, "No automatic braking with pedals released");
        Run(fast, 60, 1, 0, 0);
        Check(fast.Kph > 25, "Release must restore normal acceleration");
    }

    static void RollingTyres()
    {
        const float r = DriveModel.TyreRadius, step = DriveModel.CurbHeight;
        var car = new DriveModel();
        // A material boundary on a continuous incline is not a step.
        car.SetEnvironment((x, z) => new DriveSurface(.24f * z,
            z < 0 ? DriveSurfaceKind.Cobble : DriveSurfaceKind.Sidewalk));
        car.Reset(0, -DriveModel.Axle - .1f);
        Near(car.WheelHeight(0), r - .024f);

        car.SetEnvironment((x, z) => x < 0 ? new DriveSurface(0, DriveSurfaceKind.Cobble)
            : new DriveSurface(step, DriveSurfaceKind.Sidewalk));
        car.Reset(-DriveModel.Track - .12f, 0); // Parallel and clear of the shoulder.
        Near(car.WheelHeight(1), r);
        foreach (bool reverse in new[] { false, true })
        {
            int wheel = reverse ? 3 : 1;
            float sign = reverse ? -1 : 1;
            // A square approach has an exact solution on the tyre circle.
            car.Reset(-DriveModel.Axle - .18f, 0, sign * 90f);
            Near(car.WheelHeight(wheel), step + Sqrt(r * r - .18f * .18f));
            Near(car.SurfaceWeight(DriveSurfaceKind.Cobble), 1);

            foreach (float yaw in new[] { 15f, 90f })
            {
                float s = Sin(yaw * PI / 180f);
                float lead = DriveModel.Axle * s + DriveModel.Track * Cos(yaw * PI / 180f);
                car.Reset(-lead - 2f * s, 0, sign * yaw);
                float bump = 0;
                for (int i = 0; i < 360 && car.X + lead < .25f; i++)
                {
                    float body = car.BodyHeight, speed = Abs(car.Speed), hub = car.WheelHeight(wheel);
                    Run(car, 1, reverse ? 0 : .205f, reverse ? .34f : 0);
                    bump = Max(bump, car.Bump);
                    Check(Abs(car.BodyHeight - body) < .03f && Abs(car.WheelHeight(wheel) - hub) < .05f,
                        $"Vertical jump at {sign * yaw} degrees");
                    Check(car.Impact == 0 && speed - Abs(car.Speed) < .04f, "Curb stopped the GT");
                }
                Check(car.X + lead >= .25f && bump > .23f, "Missing climb or curb sound");
                Near(car.WheelHeight(wheel), step + r);
            }
        }
    }

    static void SignalReturn()
    {
        foreach (int hz in new[] { 10, 30, 60, 120, 240 })
        foreach (int side in new[] { -1, 1 })
        {
            float dt = 1f / hz;
            var car = new DriveModel();
            car.Reset(0, 0, side * 158); // Turn across the ±180° heading seam.
            var lights = new TurnSignals();
            void Move(float gas, float steering, int command = 0, float reverse = 0)
            {
                car.Step(dt, gas, reverse, steering, false);
                lights.Update(car, dt, command == -1, command == 1, command == 2);
            }
            Move(0, side, side);
            Check(lights.Left == (side < 0) && lights.Right == (side > 0), "First blink");
            for (int i = 0; i < hz / 2; i++) Move(0, side);
            Check(lights.Active && !lights.Left && !lights.Right, "Dark half of flash");
            for (int i = 0; i < hz; ++i) Move(.65f, 0);
            Check(lights.Active, "Parking steer cancelled a turn");
            for (int i = 0; i < hz / 2; ++i) Move(.5f, .15f * side);
            for (int i = 0; i < hz / 2; ++i) Move(.5f, 0);
            Check(lights.Active, "Minor bend cancelled a turn");

            float Turned() => IEEERemainder(side * car.Yaw - 158f, 360f);
            for (int i = 0; i < hz * 4 && Turned() < 80; ++i) Move(.4f, side);
            Check(Turned() >= 80, "Turn did not cross the heading seam");
            Check(lights.Active, "Cancelled before steering unwound");
            for (int i = 0; i < hz; ++i) Move(.3f, 0);
            Check(!lights.Active, $"Indicator stayed on after turn at {hz} Hz");
            Move(0, 0, -side);
            Move(0, 0, -side);
            Check(!lights.Active, "Manual cancellation");
            Move(0, 0, 2);
            for (int i = 0; i < hz * 3; i++)
            {
                Move(.32f, i < hz ? side : 0);
                Check(lights.Active && lights.Left == lights.Right, "Hazards changed during a turn");
            }
            Move(0, 0, 2);
            Check(!lights.Active, "Hazards did not switch off");
            car.Reset();
            Move(0, 0, side);
            for (int i = 0; i < hz * 4; i++) Move(0, i < hz * 2 ? -side : 0, 0, .8f);
            Check(car.Reversing && lights.Active, "Backing out cancelled the signal");
            Move(0, 0, -side);
            Check(lights.Left == (side > 0) && lights.Right == (side < 0), "Direction change");
            lights = default;
            Check(!lights.Active && !lights.Left && !lights.Right, "Vehicle reset");
        }
    }

    static void UTurns()
    {
        foreach (int direction in new[] { -1, 1 })
        {
            var car = new DriveModel();
            car.Reset(-3.2f * direction, 0);
            for (int i = 0; i < 300 && Abs(car.Yaw) < 175; ++i)
            {
                Run(car, 1, .55f, 0f, direction);
                Check(car.Impact == 0, "Turning circle too wide");
            }
            Check(Abs(car.Yaw) >= 175 && car.X * direction > 3f, "Failed to make a U-turn");
        }
    }

    static void Handbrake()
    {
        var car = new DriveModel();
        car.SetEnvironment(Flat);
        Run(car, 240, .85f);
        Run(car, 35, steer: 1, hand: true);
        Check(car.Slip > .8f && car.Braking && car.Yaw > 21, "Handbrake failed to initiate slide");
        float locked = car.WheelRollAngle(2);
        Run(car, 6, steer: 1, hand: true);
        Near(car.WheelRollAngle(2), locked, .01f);
        Run(car, 120, 1f);
        Check(car.Slip < .05f && car.Speed > 5f, "Did not regain grip");
        Check(car.Yaw > 21 && car.Yaw < 150, $"Short handbrake pull spun to {car.Yaw} degrees");
    }

    static void BrakeGrip()
    {
        // Compare energy lost per metre. Each surface reaches 50 km/h
        // on a different tick, so use the actual entry speed.
        float Stop(DriveSurfaceKind surface, bool hand = false, float wet = 0, float pedal = 1)
        {
            var car = new DriveModel { Wetness = wet };
            car.SetEnvironment((x, z) => new DriveSurface(0, surface));
            car.Reset(0, 0);
            for (int i = 0; i < 600 && car.Kph < 50; i++) Run(car, 1, 1);
            Check(car.Kph >= 50, $"Cannot reach test speed on {surface}");
            float speed = car.Speed, start = car.Z;
            for (int i = 0; i < 600 && car.Speed > 0; i++)
                Run(car, 1, brake: hand ? 0 : pedal, hand: hand);
            Check(car.Speed == 0 && car.Z > start, $"Did not stop on {surface}");
            return speed * speed / (2 * (car.Z - start));
        }

        float asphalt = Stop(DriveSurfaceKind.Asphalt), lever = Stop(DriveSurfaceKind.Asphalt, true);
        float gravel = Stop(DriveSurfaceKind.Gravel), grass = Stop(DriveSurfaceKind.Grass);
        Check(grass < gravel && gravel < asphalt, $"Brake grip grass {grass}, gravel {gravel}, asphalt {asphalt}");
        Check(lever > 3 && lever < .55f * asphalt, $"Handbrake {lever}, service {asphalt}");
        Check(Stop(DriveSurfaceKind.Grass, true) < lever, "Grass increased handbrake deceleration");

        float rain = Stop(DriveSurfaceKind.Asphalt, wet: 1);
        float damp = Stop(DriveSurfaceKind.Asphalt, wet: .5f);
        float stone = Stop(DriveSurfaceKind.Cobble);
        float wetStone = Stop(DriveSurfaceKind.Cobble, wet: 1);
        Check(rain < damp && damp < asphalt && rain / asphalt > .82f && rain / asphalt < .95f,
            $"Brake grip dry {asphalt}, damp {damp}, rain {rain}");
        Check(wetStone / stone < rain / asphalt && wetStone / stone > .75f,
            $"Cobble brake grip dry {stone}, rain {wetStone}");
        Near(Stop(DriveSurfaceKind.Asphalt, wet: 1, pedal: .5f), Stop(DriveSurfaceKind.Asphalt, pedal: .5f), 0);
    }

    static void WetGrip()
    {
        var car = new DriveModel();
        car.SetEnvironment(Flat);
        Check(car.Wetness == 0, "Grip must default to dry");

        float Turn()
        {
            car.Reset(0, 0);
            Run(car, 180, 1);
            Run(car, 30, .6f, steer: 1);
            float yaw = car.Yaw;
            Run(car, 90, .6f);
            Check(car.Slip < .05f && car.Speed > 10, "Failed to recover after turn");
            return yaw;
        }

        float dry = Turn();
        car.Wetness = 2;
        float wet = Turn();
        Check(car.Wetness == 1 && wet > .75f * dry && wet < .95f * dry,
            $"Expected a wider turn in rain, dry {dry}°, rain {wet}°");
        car.Wetness = -1;
        Check(car.Wetness == 0 && Turn() == dry, "Clearing the shower changed dry steering");
    }

    static void GradeAndGrip()
    {
        float SpeedOn(float slope, DriveSurfaceKind kind)
        {
            var car = new DriveModel();
            car.SetEnvironment((x, z) => new DriveSurface(140f + slope * z, kind));
            car.Reset(0, 0);
            Run(car, 60);
            Near(car.Z, 0);
            Near(car.BodyHeight, 140);
            Near(car.Pitch, -Atan(slope) * 180f / PI, .005f);
            Run(car, 240, 1f);
            Near(car.BodyHeight, 140f + slope * car.Z, .01f);
            Near(car.Bump, 0f);
            Check(car.Surface == kind, "Wrong surface reported");
            return car.Speed;
        }
        float flat = SpeedOn(0, DriveSurfaceKind.Asphalt);
        float up = SpeedOn(.15f, DriveSurfaceKind.Asphalt);
        float down = SpeedOn(-.15f, DriveSurfaceKind.Asphalt);
        Check(up < flat && flat < down, "No slope resistance");
        Check(SpeedOn(0, DriveSurfaceKind.Grass) < SpeedOn(0, DriveSurfaceKind.Gravel)
              && SpeedOn(0, DriveSurfaceKind.Gravel) < flat, "No unpaved rolling resistance");
    }

    static void RotatedCollisions()
    {
        for (int yaw = -180; yaw < 180; yaw += 9)
        {
            float s = Sin(yaw * PI / 180f), c = Cos(yaw * PI / 180f);
            var car = new DriveModel();
            car.SetEnvironment(Flat);
            car.Reset(-120f * s, -120f * c, yaw);
            car.SetObstacles(new[] { new DriveObstacle(0, 0, 3, .01f, yaw) });
            float peak = 0;
            for (int i = 0; i < 40; ++i)
            {
                car.Step(.25f, 1f, 0f, 0f, false);
                Check(car.X * s + car.Z * c <= -2.1299f, $"Crossed wall at yaw {yaw}");
                peak = Max(peak, car.Impact);
            }
            Check(peak > .08f, "No collision impulse");
            Near(car.Speed, 0f, .05f);
            Run(car, 120, brake: 1f);
            Check(car.Speed < -3f, "Unable to reverse away from a wall");
        }
    }

    static void MovingContact()
    {
        var car = new DriveModel();
        car.SetEnvironment(Flat);
        car.Reset(0, -10);
        var traffic = new DriveObstacle[2];
        car.SetMovingObstacles(traffic);
        traffic[0] = new DriveObstacle(0, 0, 1.25f, 6.7f, 90);
        Run(car, 160, 1);
        Near(car.Z, -1.25f - DriveModel.HalfLength);
        Check(car.Speed < .01f, "GT crossed the side of the tram");
        traffic[0] = new DriveObstacle(13, 0, 1.25f, 6.7f, 90);
        Run(car, 140, 1);
        Check(car.Z > 3, "Vacated track should clear without rebuilding the district");
        traffic[1] = new DriveObstacle(0, 19, 3, .3f, 0);
        Run(car, 100, 1);
        Near(car.Z, 18.7f - DriveModel.HalfLength);
        car.SetMovingObstacles(null);
        Run(car, 100, 1);
        Check(car.Z > 19, "A cleared dynamic obstacle still blocks the way");
    }

    static void NarrowGap()
    {
        // Along a diagonal arcade the front corners clear by just 85 mm.
        var car = new DriveModel();
        car.SetEnvironment(Flat);
        car.Reset(0, 0, 45);
        float offset = 1.1f / Sqrt(2);
        car.SetObstacles(new[] {
            new DriveObstacle(20 + offset, 20 - offset, .1f, 18f, 45f),
            new DriveObstacle(20 - offset, 20 + offset, .1f, 18f, 45f)
        });
        Run(car, 360, 1f);
        Check(car.X > 47 && car.Z > 47 && car.Impact == 0, "Clipped the AABB of a rotated wall");
    }

    static void LongRoute()
    {
        var car = new DriveModel();
        car.SetEnvironment((x, z) => new DriveSurface(z * .03f));
        car.Reset(1000, 0);
        var boxes = new DriveObstacle[10001];
        for (int i = 0; i < boxes.Length - 1; ++i)
            boxes[i] = new DriveObstacle(1000 + (i % 2 == 0 ? -6 : 6), i * .33f, .25f, .7f, i % 180);
        boxes[10000] = new DriveObstacle(995f, 3240f, 1005f, 3241f);
        car.SetObstacles(boxes);
        Run(car, 60, 1f);
        var clock = Stopwatch.StartNew();
        long bytes = GC.GetAllocatedBytesForCurrentThread();
        Run(car, 60 * 180, 1f);
        long allocated = GC.GetAllocatedBytesForCurrentThread() - bytes;
        clock.Stop();
        Near(car.Z, 3240f - DriveModel.HalfLength, .005f);
        Near(car.Speed, 0, .05f);
        Near(car.BodyHeight, car.Z * .03f, .003f);
        Check(allocated == 0, $"Allocated {allocated} bytes while driving");
        Console.WriteLine($"      10,001 boxes / 180 simulated seconds / {clock.ElapsedMilliseconds} ms / {allocated} bytes");
    }

    static void RepeatedSlides()
    {
        var random = new Random(728);
        var car = new DriveModel();
        for (int i = 0; i < 3000; ++i)
        {
            int move = random.Next(8);
            car.Step(.25f, move < 5 ? 1f : 0f, move >= 5 ? 1f : 0f, random.Next(-1, 2), random.Next(7) == 1);
            float s = Abs(Sin(car.Yaw * PI / 180f)), c = Abs(Cos(car.Yaw * PI / 180f));
            Check(Abs(car.X) + s * DriveModel.HalfLength + c * DriveModel.HalfWidth <= DriveModel.WallX + .001f,
                "Side wall overlap");
            Check(Abs(car.Z) + c * DriveModel.HalfLength + s * DriveModel.HalfWidth <= DriveModel.WallZ + .001f,
                "End wall overlap");
            Check(Abs(car.Roll) < 20f && Abs(car.Pitch) < 20f && Abs(car.BodyHeight) < .3f, "Unstable suspension");
            Check(car.Slip >= 0f && car.Slip <= 1f && car.Speed >= -7f && car.Speed <= 24.5f, "Unstable motion");
        }
    }
}
