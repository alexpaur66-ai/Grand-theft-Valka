using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using PragueDrive;
using static System.MathF;

// The same trace driver runs on the frozen two-car model and on production.
// SALOON also runs the original 12 scenarios. LIVE adds integration tests.
static partial class Program
{
    static readonly int[] Rates = { 30, 60, 144 };
    static readonly Dictionary<string, object> Report = new Dictionary<string, object>();
    static int failed = 0;

    static int Main(string[] args)
    {
        string outDir = args.Length > 0 ? args[0] : Path.Combine(AppContext.BaseDirectory, "out");
        Directory.CreateDirectory(outDir);
        var hashes = new StringBuilder();
        foreach (bool cross in new[] { false, true })
            foreach (int rate in Rates)
                foreach (var scenario in Scenarios)
                {
                    byte[] trace = Trace(cross, rate, scenario.Value);
                    string name = $"{(cross ? "crossover" : "gt")}_{scenario.Key}_{rate}hz";
                    string hash = Convert.ToHexString(SHA256.HashData(trace)).ToLowerInvariant();
                    hashes.Append(name).Append(' ').Append(trace.Length).Append(' ').Append(hash).Append('\n');
                }
        File.WriteAllText(Path.Combine(outDir, "traces.txt"), hashes.ToString());
        Console.WriteLine($"{2 * Rates.Length * Scenarios.Count} GT/crossover traces hashed");
#if SALOON
        Action[] tests = {
            Geometry, FrontSteering, FourSpeeds, EngineBraking, Roll, LowerGrip, WetBraking,
            HillStarts, ParkAndReverse, Recovery, CarSwap, SaloonRates,
#if LIVE
            RackAndSpin, DriveAxle, Travel, WetReplay, SwitchAndPresentation, Bumpers, StreetStarts
#endif
        };
        foreach (var test in tests)
        {
            try { test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e.Message); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} saloon checks passed");
        var json = new StringBuilder("{\n");
        int n = 0;
        foreach (var kv in Report)
            json.Append($"  \"{kv.Key}\": {Json(kv.Value)}{(++n < Report.Count ? "," : "")}\n");
        json.Append("}\n");
        File.WriteAllText(Path.Combine(outDir, "saloon.json"), json.ToString());
#endif
        return failed == 0 ? 0 : 1;
    }

    static string Json(object v) => v switch
    {
        float f => Math.Round(f, 4).ToString(System.Globalization.CultureInfo.InvariantCulture),
        int i => i.ToString(),
        bool b => b ? "true" : "false",
        float[] a => "[" + string.Join(", ", Array.ConvertAll(a, x => Json(x))) + "]",
        _ => "\"" + v + "\"",
    };

    // ---- Shared traces for GT and crossover --------------------------------

    delegate void Drive(DriveModel car, float t, out float gas, out float brake, out float steer, out bool hand);

    static readonly Dictionary<string, (Func<float, float, DriveSurface> road, float wet, float seconds, Drive drive)> Scenarios =
        new Dictionary<string, (Func<float, float, DriveSurface>, float, float, Drive)>
    {
        ["weave"] = ((x, z) => new DriveSurface(0, Abs(x) > 30 ? DriveSurfaceKind.Cobble : DriveSurfaceKind.Asphalt), .0f, 14f,
            (DriveModel c, float t, out float g, out float b, out float s, out bool h) =>
            { g = t < 9 ? 1 : 0; b = t > 11 ? .8f : 0; s = Sin(t * 1.3f) * .7f; h = t > 10 && t < 10.6f; }),
        ["hill"] = ((x, z) => new DriveSurface(.162f * z + .03f * x, DriveSurfaceKind.Asphalt), .6f, 10f,
            (DriveModel c, float t, out float g, out float b, out float s, out bool h) =>
            { g = t > 1 && t < 6 ? .8f : 0; b = t >= 6 ? 1 : 0; s = t > 3 ? .3f : 0; h = false; }),
        ["reverse"] = ((x, z) => new DriveSurface(.0952f * z, DriveSurfaceKind.Cobble), 1f, 9f,
            (DriveModel c, float t, out float g, out float b, out float s, out bool h) =>
            { g = t > 6 ? .5f : 0; b = t < 4 ? 1 : 0; s = t > 2 && t < 4 ? -1 : 0; h = false; }),
    };

    static byte[] Trace(bool cross, int rate, (Func<float, float, DriveSurface> road, float wet, float seconds, Drive drive) s)
    {
        var car = new DriveModel();
        car.SetEnvironment(s.road);
        car.SetObstacles(new[] { new DriveObstacle(-9, 60, 9, 61), new DriveObstacle(6, -30, 7, 80) });
        car.Reset(0, 0, 0);
        if (cross && !car.TrySwitchVehicle()) throw new Exception("switch refused");
        car.Wetness = s.wet;
        var ms = new MemoryStream();
        var w = new BinaryWriter(ms);
        int frames = (int)(s.seconds * rate);
        float dt = 1f / rate;
        for (int i = 0; i < frames; i++)
        {
            s.drive(car, i * dt, out float g, out float b, out float st, out bool h);
            car.Step(dt, g, b, st, h);
            foreach (float v in new[] { car.X, car.Z, car.Yaw, car.Speed, car.Rpm, car.Gear, car.SteerAngle, car.Pitch,
                                        car.Roll, car.BodyHeight, car.Slip, car.Impact, car.Throttle,
                                        car.WheelRollAngle(0), car.WheelRollAngle(3), car.WheelSteerAngle(1), car.WheelHeight(2) })
                w.Write(v);
        }
        return ms.ToArray();
    }

#if SALOON
    // ---- Saloon checks ------------------------------------------------------

    static void Check(bool ok, string message) { if (!ok) throw new Exception(message); }
    static readonly Func<float, float, DriveSurface> Flat = (x, z) => new DriveSurface(0);

    static DriveModel Car(VehicleBody body, Func<float, float, DriveSurface> road = null, float wet = 0)
    {
        var car = new DriveModel();
        car.SetEnvironment(road ?? Flat);
        car.Reset(0, 0, 0);
        if (body != VehicleBody.Gt && !car.TrySwitchVehicle(body)) throw new Exception("switch refused");
        car.Wetness = wet;
        return car;
    }

    static void Run(DriveModel car, float seconds, float gas = 0, float brake = 0, float steer = 0, bool hand = false, int rate = 60)
    {
        int frames = (int)Math.Round(seconds * rate);
        for (int i = 0; i < frames; i++) car.Step(1f / rate, gas, brake, steer, hand);
    }

    static float TimeTo(DriveModel car, float kph, float limit = 30)
    {
        for (int i = 1; i <= limit * 60; i++) { car.Step(1 / 60f, 1, 0, 0, false); if (car.Kph >= kph) return i / 60f; }
        return float.PositiveInfinity;
    }

    static readonly VehicleBody[] Bodies = { VehicleBody.Gt, VehicleBody.Crossover, VehicleBody.Saloon };

    static void Geometry()
    {
        var road = (Func<float, float, DriveSurface>)((x, z) => new DriveSurface(.08f * x + .12f * z));
        var car = Car(VehicleBody.Saloon, road);
        Check(car.IsSaloon && !car.IsCrossover && car.Body == VehicleBody.Saloon, "body flags");
        Check(car.HalfWheelbase == 1.21f && car.HalfTrack == .68f && car.WheelRadius == .285f, "hub geometry differs from #280");
        float worst = 0;
        for (int i = 0; i < 4; i++)
        {
            float x = car.X + (i % 2 == 0 ? -.68f : .68f), z = car.Z + (i < 2 ? 1.21f : -1.21f);
            worst = Max(worst, Abs(car.WheelHeight(i) - (.08f * x + .12f * z + .285f)));
        }
        Check(worst < 1e-5f, $"wheel centre off the road by {worst} m");
        Report["hub_height_error_m"] = worst;
    }

    static void FrontSteering()
    {
        var car = Car(VehicleBody.Saloon);
        Run(car, 2, gas: .5f);
        Run(car, .5f, gas: .3f, steer: 1);
        float fl = car.WheelSteerAngle(0), fr = car.WheelSteerAngle(1);
        Check(car.WheelSteerAngle(2) == 0 && car.WheelSteerAngle(3) == 0, "rear wheels steer");
        Check(fl > 0 && fr > fl, $"right turn needs inner (right) wheel at more lock: {fl} {fr}");
        Check(car.Yaw > 2, "car did not turn right");
        Report["front_lock_deg_left_right_at_0_5s"] = new[] { fl, fr };
    }

    static void FourSpeeds()
    {
        var times = new float[3]; var tops = new float[3];
        int maxGear = 0; var seq = new List<int>();
        for (int b = 0; b < 3; b++)
        {
            var car = Car(Bodies[b]);
            times[b] = TimeTo(car, 50);
            Run(car, 40, gas: 1);
            tops[b] = car.Kph;
            if (Bodies[b] == VehicleBody.Saloon)
            {
                var c2 = Car(VehicleBody.Saloon);
                for (int i = 0; i < 40 * 60; i++)
                {
                    c2.Step(1 / 60f, 1, 0, 0, false);
                    if (seq.Count == 0 || seq[^1] != c2.Gear) seq.Add(c2.Gear);
                    maxGear = Math.Max(maxGear, c2.Gear);
                }
            }
        }
        Check(string.Join(",", seq) == "1,2,3,4", "gear sequence " + string.Join(",", seq));
        Check(times[2] > times[1] && times[2] > times[0], "saloon must be the slowest to 50 km/h");
        Check(tops[2] < tops[1] && tops[2] < tops[0], "saloon must have the lowest top speed");
        Report["zero_to_50_kph_s_gt_crossover_saloon"] = times;
        Report["top_kph_after_40s_gt_crossover_saloon"] = tops;
        Report["saloon_gear_sequence"] = string.Join("-", seq);
    }

    static void EngineBraking()
    {
        var decel = new float[3];
        for (int b = 0; b < 3; b++)
        {
            var car = Car(Bodies[b]);
            TimeTo(car, 50);
            float v0 = car.Speed;
            Run(car, 2);
            decel[b] = (v0 - car.Speed) / 2;
        }
        Check(decel[2] > 1.3f * decel[0] && decel[2] > 1.3f * decel[1], "saloon lift-off must slow clearly harder");
        // At rest on a 16.2 % hill with no pedals, hill hold still applies.
        var hill = Car(VehicleBody.Saloon, (x, z) => new DriveSurface(.162f * z));
        Run(hill, 3);
        Check(hill.Speed == 0 && Abs(hill.Z) < 1e-4f, "engine brake moved a parked car");
        Report["lift_off_decel_from_50_kph_mps2_gt_crossover_saloon"] = decel;
    }

    static void Roll()
    {
        var roll = new float[3];
        for (int b = 0; b < 3; b++)
        {
            var car = Car(Bodies[b]);
            TimeTo(car, 40);
            float peak = 0;
            for (int i = 0; i < 180; i++) { car.Step(1 / 60f, .35f, 0, .45f, false); peak = Max(peak, Abs(car.Roll)); }
            roll[b] = peak;
        }
        Check(roll[2] > 1.4f * roll[0] && roll[2] > 1.4f * roll[1], "saloon must roll clearly more");
        Report["peak_roll_deg_40kph_turn_gt_crossover_saloon"] = roll;
    }

    static void LowerGrip()
    {
        var lateral = new float[3]; var heading = new float[3];
        for (int b = 0; b < 3; b++)
        {
            var car = Car(Bodies[b]);
            TimeTo(car, 55);
            float y0 = car.Yaw;
            Run(car, 1.5f, gas: .5f, steer: 1);
            heading[b] = car.Yaw - y0;
            // Steady-state lateral acceleration v * yawRate, measured over the last 0.25 s.
            float a = car.Yaw; float v = car.Speed;
            Run(car, .25f, gas: .5f, steer: 1);
            float rate = (car.Yaw - a) / .25f * PI / 180;
            lateral[b] = Abs(.5f * (v + car.Speed) * rate);
        }
        Check(lateral[2] < lateral[0] && lateral[2] < lateral[1], "saloon must hold less lateral g at full lock");
        Report["full_lock_lateral_mps2_from_55kph_gt_crossover_saloon"] = lateral;
        Report["heading_change_deg_1_5s_full_lock_gt_crossover_saloon"] = heading;
    }

    static float StopDistance(VehicleBody body, float wet, float brake)
    {
        var car = Car(body, null, wet);
        TimeTo(car, 50);
        float z0 = car.Z;
        for (int i = 0; i < 1200 && car.Speed > 0; i++) car.Step(1 / 60f, 0, brake, 0, false);
        Check(car.Speed == 0, "did not stop");
        return car.Z - z0;
    }

    static void WetBraking()
    {
        float dry = StopDistance(VehicleBody.Saloon, 0, 1), wet = StopDistance(VehicleBody.Saloon, 1, 1);
        float gtDry = StopDistance(VehicleBody.Gt, 0, 1), gtWet = StopDistance(VehicleBody.Gt, 1, 1);
        Check(wet > dry, "rain must lengthen the stop");
        Check(dry > gtDry, "lower-grip saloon must need more room than the GT");
        Check(wet < 2 * dry, "wet stop runaway");
        // Straight-line braking must stay straight in rain.
        var car = Car(VehicleBody.Saloon, null, 1);
        TimeTo(car, 50);
        for (int i = 0; i < 600 && car.Speed > 0; i++) car.Step(1 / 60f, 0, 1, 0, false);
        Check(Abs(car.X) < 1e-3f && Abs(car.Yaw) < 1e-3f, "wet stop pulled sideways");
        Report["stop_from_50_kph_m_saloon_dry_wet"] = new[] { dry, wet };
        Report["stop_from_50_kph_m_gt_dry_wet"] = new[] { gtDry, gtWet };
    }

    // Grades: 9.52 % fitted route maximum (Smichov/data/ELEVATION.md), 15.4 % DMR steepest
    // (TerrainEvidence), 16.2 % measured axle grade (Smichov/DriveLinks), 18 % map threshold (Grading.md).
    static void HillStarts()
    {
        var grades = new[] { .0952f, .154f, .162f, .18f };
        var climb = new float[grades.Length * 2]; var back = new float[grades.Length * 2];
        for (int g = 0; g < grades.Length; g++)
            for (int w = 0; w < 2; w++)
            {
                float grade = grades[g];
                var car = Car(VehicleBody.Saloon, (x, z) => new DriveSurface(grade * z, DriveSurfaceKind.Cobble), w);
                Run(car, 1);
                Check(car.Speed == 0, "hill hold failed before the start");
                float lowest = car.Z;
                for (int i = 0; i < 300; i++) { car.Step(1 / 60f, 1, 0, 0, false); lowest = Min(lowest, car.Z); }
                climb[g * 2 + w] = car.Z;
                back[g * 2 + w] = -lowest;
                Check(car.Z > 5, $"no hill start at {grade} wet={w}: {car.Z} m in 5 s");
                Check(lowest > -.05f, $"rolled back {-lowest} m at {grade}");
            }
        // Downhill rest, then release: hill hold keeps it, gas moves it.
        var down = Car(VehicleBody.Saloon, (x, z) => new DriveSurface(-.162f * z));
        Run(down, 2);
        Check(down.Speed == 0, "crept downhill without pedals");
        Report["hill_start_metres_in_5s_dry_wet_at_9.52_15.4_16.2_18_pct"] = climb;
        Report["hill_start_rollback_m"] = back;
    }

    static void ParkAndReverse()
    {
        var car = Car(VehicleBody.Saloon, (x, z) => new DriveSurface(.0952f * z));
        Run(car, .3f, brake: 1);
        Check(!car.Reversing, "reverse too early");
        Run(car, .2f, brake: 1);
        Check(car.Reversing, "no reverse after a held stop");
        Run(car, 3, brake: 1, steer: -1);
        Check(car.Speed < -1 && car.Speed >= -7, "reverse speed");
        float rev = car.Speed;
        Run(car, 2, gas: 1);
        Check(!car.Reversing || car.Speed > -.1f, "gas must brake out of reverse");
        Run(car, 3);
        Run(car, 2, hand: true);
        Check(car.BodySpeed == 0, "handbrake park failed on 9.52 %");
        Report["reverse_speed_mps_after_3s"] = rev;
    }

    static void Recovery()
    {
        var car = Car(VehicleBody.Saloon);
        car.SetObstacles(new[] { new DriveObstacle(-3, 400, 3, 401) });
        TimeTo(car, 45);
        Run(car, .6f, gas: .6f, steer: 1, hand: true);
        float spin = Abs(car.Yaw);
        Check(spin > 10, "handbrake turn did not rotate the car");
        Run(car, 4, gas: .4f);
        Check(car.Slip < .05f, "slide did not settle");
        Run(car, 6, gas: 1);
        Run(car, 3, brake: 1);
        car.Reset(2, -10, 90);
        Check(car.IsSaloon && car.BodySpeed == 0 && car.Gear == 1 && car.Yaw == 90, "reset lost the body or pose");
        Run(car, 1);
        Check(car.BodySpeed == 0, "reset car moved");
        Report["handbrake_yaw_deg_0_6s"] = spin;
    }

    static void CarSwap()
    {
        var road = (Func<float, float, DriveSurface>)((x, z) => new DriveSurface(.08f * x + .12f * z));
        var car = Car(VehicleBody.Gt, road, .75f);
        car.Reset(15.25f, -98.5f, 0);
        foreach (var next in new[] { VehicleBody.Saloon, VehicleBody.Crossover, VehicleBody.Saloon, VehicleBody.Gt, VehicleBody.Saloon })
        {
            Check(car.TrySwitchVehicle(next) && car.Body == next, "swap to " + next);
            Check(car.X == 15.25f && car.Z == -98.5f && car.Yaw == 0 && car.Wetness == .75f, "swap moved the car");
            for (int i = 0; i < 4; i++) Check(car.WheelRollAngle(i) == 0 && car.WheelSteerAngle(i) == 0, "wheel state leaked");
            Check(Abs(car.Pitch + Atan(.12f) * 180 / PI) < .001f, "pitch after swap");
        }
        Run(car, 2, gas: .5f);
        Check(!car.TrySwitchVehicle(VehicleBody.Gt) && car.IsSaloon, "swapped while moving");
        Run(car, 1, brake: 1); Run(car, 2, hand: true);
        Check(car.TrySwitchVehicle() && car.Body == VehicleBody.Gt, "legacy F5 toggle from the saloon must give the GT");
        Check(car.TrySwitchVehicle() && car.IsCrossover, "legacy toggle GT -> crossover");
    }

    static void SaloonRates()
    {
        var ends = new List<float>();
        foreach (int rate in Rates)
        {
            var car = Car(VehicleBody.Saloon, (x, z) => new DriveSurface(.154f * z), .5f);
            Run(car, 6, gas: 1, rate: rate);
            Run(car, 1.5f, gas: .3f, steer: .6f, rate: rate);
            Run(car, 3, rate: rate);
            ends.Add(car.X); ends.Add(car.Z); ends.Add(car.Yaw);
        }
        float worst = 0;
        for (int i = 3; i < ends.Count; i++) worst = Max(worst, Abs(ends[i] - ends[i % 3]));
        Check(worst < .05f, $"rate spread {worst}");
        Report["saloon_rate_spread_30_60_144hz"] = worst;
    }
#endif
}
