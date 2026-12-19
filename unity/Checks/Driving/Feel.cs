using System;
using PragueDrive;
using static System.MathF;

// Driving-feel and chase-camera presets. Standard must be the model as built;
// the others must differ in the direction they claim, and stay bounded.
static partial class Program
{
    sealed class Measure
    {
        public float To50, Stop50, TurnIn, Cornering, SlideHand, TurnHand, HandSpeed, PitchBrake, RollCorner, Settle;
    }

    static DriveModel Fresh(DriveFeel feel, VehicleBody body = VehicleBody.Gt)
    {
        var car = new DriveModel { Feel = feel };
        car.SetEnvironment(Flat);
        car.Reset(0, 0);
        if (body != VehicleBody.Gt) Check(car.TrySwitchVehicle(body), "Could not switch body");
        return car;
    }

    static Measure Take(DriveFeel feel, VehicleBody body = VehicleBody.Gt)
    {
        var m = new Measure();
        // 0 to 50 km/h flat out, then 50 to 0 with the pedal.
        var car = Fresh(feel, body);
        int frames = 0;
        for (; frames < 1200 && car.Kph < 50; frames++) Run(car, 1, 1f);
        Check(car.Kph >= 50, $"{feel.Name}: never reached 50 km/h");
        m.To50 = frames * Dt;
        float z0 = car.Z, startPitch = car.Pitch, worst = 0;
        for (int i = 0; i < 1200 && car.Speed > 0; i++)
        {
            Run(car, 1, brake: 1f);
            worst = Max(worst, Abs(car.Pitch - startPitch));
        }
        Check(car.Speed == 0, $"{feel.Name}: did not stop");
        m.Stop50 = car.Z - z0;
        m.PitchBrake = worst;

        // Turn-in at 12 m/s: heading change in the half second after full steer.
        car = Fresh(feel, body);
        for (int i = 0; i < 1200 && car.Speed < 12; i++) Run(car, 1, 1f);
        float yaw0 = car.Yaw;
        Run(car, 30, gas: .35f, steer: 1f);
        m.TurnIn = Abs(Wrap(car.Yaw - yaw0));
        // Settled corner: maximum roll and the lateral acceleration the heading rate implies.
        float roll = 0, yawRate = 0;
        for (int i = 0; i < 180; i++)
        {
            float y = car.Yaw;
            Run(car, 1, gas: .3f, steer: .6f);
            roll = Max(roll, Abs(car.Roll));
            yawRate = Abs(Wrap(car.Yaw - y)) / Dt;
        }
        m.RollCorner = roll;
        m.Cornering = yawRate * PI / 180 * Abs(car.Speed);

        // Handbrake turn at 14 m/s: peak slide angle, heading change after 1.2 s, speed kept.
        car = Fresh(feel, body);
        for (int i = 0; i < 1200 && car.Speed < 14; i++) Run(car, 1, 1f);
        float yaw1 = car.Yaw, slide = 0;
        for (int i = 0; i < 72; i++)
        {
            Run(car, 1, steer: 1f, hand: true);
            slide = Max(slide, Abs(car.SlideAngle));
        }
        m.SlideHand = slide;
        m.TurnHand = Abs(Wrap(car.Yaw - yaw1));
        m.HandSpeed = car.Speed;

        // How quickly a slide settles with the wheel straight and the throttle on.
        int settled = 0;
        for (int i = 0; i < 600; i++)
        {
            Run(car, 1, gas: .6f);
            if (Abs(car.SlideAngle) < 3 && car.Slip < .05f) { settled = i; break; }
            settled = i;
        }
        m.Settle = settled * Dt;
        return m;
    }

    static float Wrap(float degrees) => IEEERemainder(degrees, 360);

    static string Row(DriveFeel f, Measure m) =>
        $"{f.Name,-9} 0-50 {m.To50,4:F2} s  50-0 {m.Stop50,5:F1} m  turn-in {m.TurnIn,5:F1}°  corner {m.Cornering / 9.81f,4:F2} g  " +
        $"roll {m.RollCorner,4:F2}°  pitch {m.PitchBrake,4:F2}°  handbrake slide {m.SlideHand,5:F1}° turn {m.TurnHand,5:F1}° " +
        $"exit {m.HandSpeed * 3.6f,4:F1} km/h  settles {m.Settle,4:F2} s";

    static void FeelStandardUnchanged()
    {
        Check(new DriveModel().Feel.Name == "Standard", "A new car must drive as built");
        var odd = new DriveModel { Feel = default };
        Check(odd.Feel.Name == "Standard" && odd.Feel.Pull == 1f, "An unset feel must fall back to Standard");
        Check(DriveFeel.At(-1).Name == "Standard" && DriveFeel.At(99).Name == "Standard", "Bad index must be Standard");
        var s = DriveFeel.Standard;
        Check(s.Pull == 1 && s.Brake == 1 && s.SteerRate == 1 && s.Lock == 1 && s.Grip == 1 && s.RearGrip == 1 &&
              s.Stiffness == 1 && s.YawInertia == 1 && s.YawDamping == 0 && s.HandbrakeSlide == 1 && s.Body == 1,
              "Standard must be the identity");
        // Cycling visits every preset and returns.
        var f = DriveFeel.Standard;
        for (int i = 0; i < DriveFeel.All.Length; i++) f = DriveFeel.Next(f);
        Check(f.Name == "Standard", "Cycle did not return to Standard");
        // Identical to a car whose feel was set and set back.
        var a = Fresh(DriveFeel.Standard);
        var b = Fresh(DriveFeel.Arcade);
        b.Feel = DriveFeel.Standard;
        for (int i = 0; i < 600; i++)
        {
            float steer = Sin(i * .03f);
            a.Step(Dt, .7f, i % 200 > 150 ? .5f : 0, steer, i % 300 > 280);
            b.Step(Dt, .7f, i % 200 > 150 ? .5f : 0, steer, i % 300 > 280);
        }
        Check(a.X == b.X && a.Z == b.Z && a.Yaw == b.Yaw && a.Speed == b.Speed, "Standard drifted after a switch");
    }

    static void FeelPresetsMeasured()
    {
        var rows = new Measure[DriveFeel.All.Length];
        for (int i = 0; i < rows.Length; i++)
        {
            rows[i] = Take(DriveFeel.All[i]);
            Console.WriteLine("      GT        " + Row(DriveFeel.All[i], rows[i]));
        }
        foreach (var body in new[] { VehicleBody.Crossover, VehicleBody.Saloon })
            for (int i = 0; i < rows.Length; i++)
                Console.WriteLine($"      {body,-9} " + Row(DriveFeel.All[i], Take(DriveFeel.All[i], body)));
        Measure std = rows[0], arcade = rows[1], heavy = rows[2], drift = rows[3];
        Check(arcade.To50 < std.To50 && std.To50 < heavy.To50, "Pull order: Arcade quickest, Heavy slowest");
        Check(arcade.Stop50 < std.Stop50 && std.Stop50 < heavy.Stop50, "Braking order: Arcade shortest, Heavy longest");
        Check(arcade.TurnIn > std.TurnIn && std.TurnIn > heavy.TurnIn, "Turn-in order: Arcade quickest, Heavy slowest");
        Check(arcade.Cornering > std.Cornering, "Arcade must corner harder than Standard");
        Check(heavy.RollCorner > std.RollCorner && heavy.PitchBrake > std.PitchBrake, "Heavy must lean and dive more");
        Check(drift.SlideHand > std.SlideHand, "Drift must hold a bigger slide angle on the handbrake");
        Check(arcade.Settle <= std.Settle + .01f, "Arcade must settle a slide at least as fast as Standard");
        // Physical sanity: nothing exceeds what the tyres and the clamp allow.
        foreach (var m in rows)
        {
            Check(m.Cornering / 9.81f < 1.3f, $"Cornering {m.Cornering / 9.81f:F2} g is implausible");
            Check(m.To50 > 1.8f && m.Stop50 > 6.5f, "A preset must not launch or stop like a wall");
        }
    }

    static void FeelStaysStable()
    {
        foreach (var body in new[] { VehicleBody.Gt, VehicleBody.Crossover, VehicleBody.Saloon })
            foreach (var feel in DriveFeel.All)
            {
                var car = Fresh(feel, body);
                float maxSpeed = 0;
                for (int i = 0; i < 60 * 40; i++)
                {
                    // A weaving, throttle-heavy, handbrake-yanking driver for 40 seconds.
                    float t = i * Dt;
                    car.Step(Dt, t % 9 < 6 ? 1f : 0f, t % 9 > 7 ? 1f : 0f, Sin(t * 1.7f) * (t % 5 < 2.5f ? 1 : .4f), t % 11 > 10.4f);
                    maxSpeed = Max(maxSpeed, Abs(car.Speed));
                    Check(!float.IsNaN(car.X + car.Z + car.Yaw + car.Speed) && !float.IsInfinity(car.Speed), $"{feel.Name}/{body}: NaN");
                    Check(Abs(car.Roll) < 12 && Abs(car.Pitch) < 12, $"{feel.Name}/{body}: body angle {car.Roll:F1}/{car.Pitch:F1}");
                }
                Check(maxSpeed <= 24.51f, $"{feel.Name}/{body}: speed {maxSpeed}");
                // Straight wheel on the throttle: the car must end up pointing where it goes.
                Run(car, 240, 1f);
                Run(car, 480, .6f);
                Check(Abs(car.SlideAngle) < 6, $"{feel.Name}/{body}: still sliding {car.SlideAngle:F1}° after 8 s straight");
            }
    }

    static void FeelSwitchMidDrive()
    {
        var car = Fresh(DriveFeel.Standard);
        Run(car, 300, 1f);
        float x = car.X, z = car.Z, yaw = car.Yaw, speed = car.Speed;
        car.Feel = DriveFeel.Drift;
        Check(car.X == x && car.Z == z && car.Yaw == yaw && car.Speed == speed, "Changing feel moved the car");
        Run(car, 120, .5f, steer: .5f);
        car.Feel = DriveFeel.Heavy;
        Run(car, 120, 0, 1f);
        car.Feel = DriveFeel.Standard;
        Run(car, 300);
        Check(!float.IsNaN(car.Speed) && car.Speed >= 0, "Switching presets mid-drive broke the car");
        // Reset and body changes keep the preset.
        car.Feel = DriveFeel.Arcade;
        for (int i = 0; i < 1200 && car.Speed > 0; i++) Run(car, 1, brake: 1f);
        Run(car, 20);
        Check(car.Speed == 0, "Car must be stopped before a body change");
        Check(car.TrySwitchVehicle(VehicleBody.Saloon) && car.Feel.Name == "Arcade", "A body change must keep the feel");
        car.Reset(0, 0);
        Check(car.Feel.Name == "Arcade", "Reset must keep the feel");
    }

    // The camera itself needs Unity. Its presets are plain data, so check the
    // table: Standard is zero offsets, every preset is bounded, the cycle closes.
    static void CameraFeelTable()
    {
        var s = ChaseFeel.Standard;
        Check(s.Follow == ChaseFeel.BaseFollow && s.Distance == 0 && s.SpeedPullBack == 0 && s.Lift == 0 && s.Fov == 0 &&
              s.FovSpeed == 0 && s.FovKick == 0 && s.SlipFollow == 0 && s.SteerLead == 0, "Standard camera must add nothing");
        var c = ChaseFeel.Standard;
        for (int i = 0; i < ChaseFeel.All.Length; i++)
        {
            Check(c.Index == i, "Index must follow the cycle");
            c = ChaseFeel.Next(c);
        }
        Check(c.Name == "Standard", "Camera cycle did not close");
        Check(ChaseFeel.At(-3).Name == "Standard" && ChaseFeel.At(40).Name == "Standard", "Bad index must be Standard");
        foreach (var f in ChaseFeel.All)
        {
            Console.WriteLine($"      camera {f.Name,-9} follow {f.Follow,4:F1}/s  distance {6.05f + f.Distance,4:F2} m  lift {2.45f + f.Lift,4:F2} m  " +
                              $"FOV {57 + f.Fov,4:F1}° → {57 + f.Fov + f.FovSpeed + f.FovKick,4:F1}° at 90 km/h on the throttle  slip {f.SlipFollow:F2}  lead {f.SteerLead:F0}°");
            Check(f.Follow >= 3 && f.Follow <= 30, f.Name + ": follow rate out of range");
            Check(6.05f + f.Distance >= 5.2f && 6.05f + f.Distance + f.SpeedPullBack <= 8f, f.Name + ": distance out of range");
            Check(57 + f.Fov + f.FovSpeed + f.FovKick <= 80 && 57 + f.Fov >= 48, f.Name + ": field of view out of range");
            Check(f.SlipFollow >= 0 && f.SlipFollow <= 1 && Abs(f.SteerLead) <= 12, f.Name + ": lead out of range");
        }
    }
}
