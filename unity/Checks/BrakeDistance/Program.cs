using System;
using System.Collections.Generic;
using System.IO;
using PragueDrive;
using static System.MathF;

// Repeatable straight-line stops of the GT on the baked district asphalt.
// The suite compiles the same DriveModel and DistrictGround files as the
// player and only feeds pedals. It never edits or nudges the car's state.
//
// Every stop runs at several display rates. The model integrates internally
// at 240 Hz, so the same stop should cover the same ground at any frame rate.
// Only the speed at which the brake is applied may differ, by at most one
// frame of acceleration. The consistency tolerance below accounts for that.
//
// Distance is horizontal displacement. Deceleration is the equivalent
// constant rate v²/(2d). Times use the first frame observing each event.
// These ranges are gameplay checks, not certification tests.
// * Service brake on level dry asphalt: 5.8 to 12 m/s² mean deceleration.
// * Handbrake alone: 1.5 m/s² to 1 g and weaker than the service brake.
// * Grade: the change in deceleration between uphill, level and downhill
//   should be g·sin(θ) for the measured grade, within 25 %. The model has
//   speed-dependent drag, so a closer match is not expected.
// * Held brake to reverse: the model waits 0.34 s below 0.1 m/s. From rest
//   the gear must change within 0.15 to 0.6 s, with no creep while waiting.
static class BrakeDistance
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));
    static readonly int[] Rates = { 30, 60, 120, 144, 240 };
    const float G = 9.81f, Hold = 1.5f;
    static int failures;
    static float wetness;

    enum Pedal { Service, Handbrake }

    sealed class Site
    {
        public string Name;
        public float X, Z, Yaw;
        public bool Curb;
    }

    struct Stop
    {
        public int Hz;
        public float Target, V0, Distance, Time, Decel, Grade, YawDrift, Lateral;
        public float ReverseAfter, ReverseSpeed, Creep;
        public bool BackBeforeGear, Reversed;
    }

    static void Check(bool ok, string message)
    {
        if (ok) return;
        ++failures;
        Console.Error.WriteLine("FAIL  " + message);
    }

    static float Rad(float degrees) => degrees * (PI / 180f);

    // A lane parallel to the route chord between two stations, offset to the
    // right of travel. Stations come from Resources/Smichov/Route.csv.
    static Site Lane(string name, float from, float to, float right)
    {
        var a = Map.At(from);
        var b = Map.At(to);
        float yaw = Atan2(b.X - a.X, b.Z - a.Z);
        return new Site {
            Name = name, Yaw = yaw * (180 / PI),
            X = a.X + right * Cos(yaw), Z = a.Z - right * Sin(yaw)
        };
    }

    // First change from asphalt to raised pavement to the right of the route.
    static (float x, float z) CurbEdge(float station)
    {
        var p = Map.At(station);
        float yaw = Rad(p.Yaw), rx = Cos(yaw), rz = -Sin(yaw);
        var last = Ground.Sample(p.X, p.Z);
        for (float o = .01f; o < 8; o += .01f)
        {
            var q = Ground.Sample(p.X + rx * o, p.Z + rz * o);
            if (last.Kind == DriveSurfaceKind.Asphalt && q.Kind == DriveSurfaceKind.Sidewalk)
            {
                Check(q.Height - last.Height > .1f && q.Height - last.Height < .2f,
                    $"No raised curb right of station {station}");
                return (p.X + rx * (o - .005f), p.Z + rz * (o - .005f));
            }
            last = q;
        }
        throw new Exception($"No curb right of station {station}");
    }

    // Run parallel to the measured curb line with the centre 0.45 m inside it.
    // The right tyre centres are then 0.32 m onto the pavement and the body
    // keeps about 20 cm from the lamp posts along the kerb.
    static Site Straddle(string name, float from, float to)
    {
        var a = CurbEdge(from);
        var b = CurbEdge(to);
        float yaw = Atan2(b.x - a.x, b.z - a.z);
        const float inside = .45f;
        return new Site {
            Name = name, Curb = true, Yaw = yaw * (180 / PI),
            X = a.x - inside * Cos(yaw), Z = a.z + inside * Sin(yaw)
        };
    }

    static Site Reverse(string name, Site s, float length) => new Site {
        Name = name, Curb = s.Curb, Yaw = s.Yaw + 180,
        X = s.X + length * Sin(Rad(s.Yaw)), Z = s.Z + length * Cos(Rad(s.Yaw))
    };

    // A site that stops matching its description aborts that run.
    static void Surface(DriveModel car, Site site, string phase)
    {
        void Check(bool ok, string message)
        {
            if (!ok) throw new Exception(message);
        }
        if (site.Curb)
            Check(car.SurfaceWeight(DriveSurfaceKind.Sidewalk) == .5f
                  && car.SurfaceWeight(DriveSurfaceKind.Asphalt) == .5f
                  && car.WheelHeight(1) - car.WheelHeight(0) > .08f
                  && car.WheelHeight(3) - car.WheelHeight(2) > .08f,
                $"{site.Name}: lost the curb during {phase} at ({car.X:F1}, {car.Z:F1})");
        else
            Check(car.SurfaceWeight(DriveSurfaceKind.Asphalt) == 1,
                $"{site.Name}: left the asphalt during {phase} at ({car.X:F1}, {car.Z:F1})");
        Check(car.Impact == 0, $"{site.Name}: contact during {phase} at ({car.X:F1}, {car.Z:F1})");
    }

    static Stop Run(Site site, float kph, Pedal pedal, int hz, bool release = false)
    {
        var car = new DriveModel { Wetness = wetness };
        car.SetEnvironment(Ground.Sample);
        car.SetObstacles(Ground.Obstacles);
        car.Reset(site.X, site.Z, site.Yaw);
        Surface(car, site, "start");
        float dt = 1f / hz;
        bool hand = pedal == Pedal.Handbrake;
        float brake = hand ? 0 : 1;
        var stop = new Stop { Hz = hz, Target = kph };

        // Full throttle with the wheel centred. The GT has no lane assist, so it
        // stays on the chord. Brake on the first frame at or above the target.
        int frames = 0;
        while (car.Kph < kph)
        {
            car.Step(dt, 1, 0, 0, false);
            Surface(car, site, "run-up");
            if (++frames > 30 * hz) throw new Exception($"{site.Name}: never reached {kph} km/h");
        }
        stop.V0 = car.Speed;
        float x0 = car.X, z0 = car.Z, yaw0 = car.Yaw, h0 = Ground.Sample(x0, z0).Height;
        float fx = Sin(Rad(site.Yaw)), fz = Cos(Rad(site.Yaw));

        frames = 0;
        while (car.Speed != 0)
        {
            car.Step(dt, 0, brake, 0, hand);
            if (car.Speed < 0) throw new Exception($"{site.Name}: moved backwards while braking at {hz} Hz");
            Surface(car, site, "braking");
            if (++frames > 10 * hz) throw new Exception($"{site.Name}: no stop within 10 s at {hz} Hz");
        }
        float dx = car.X - x0, dz = car.Z - z0;
        stop.Distance = Sqrt(dx * dx + dz * dz);
        stop.Time = frames * dt;
        stop.Decel = stop.V0 * stop.V0 / (2 * stop.Distance);
        stop.Grade = (Ground.Sample(car.X, car.Z).Height - h0) / stop.Distance;
        stop.YawDrift = Abs(IEEERemainder(car.Yaw - yaw0, 360));
        stop.Lateral = Abs(dx * fz - dz * fx);

        float restX = car.X, restZ = car.Z;
        if (release)
        {
            for (int i = 0; i < Hold * hz; i++)
            {
                car.Step(dt, 0, 0, 0, false);
                if (car.Speed != 0 || car.X != restX || car.Z != restZ || car.Reversing)
                    throw new Exception($"{site.Name}: moved or reversed after releasing the brake at {hz} Hz");
            }
            return stop;
        }

        // Keep holding the same pedal and watch for creep and the reverse gear.
        stop.ReverseAfter = float.NaN;
        for (int i = 1; i <= Hold * hz; i++)
        {
            car.Step(dt, 0, brake, 0, hand);
            Surface(car, site, "held brake");
            if (car.Reversing && float.IsNaN(stop.ReverseAfter)) stop.ReverseAfter = i * dt;
            if (!car.Reversing)
            {
                float moved = Sqrt((car.X - restX) * (car.X - restX) + (car.Z - restZ) * (car.Z - restZ));
                stop.Creep = Max(stop.Creep, moved);
                stop.BackBeforeGear |= car.Speed < 0;
            }
        }
        stop.Reversed = car.Reversing;
        stop.ReverseSpeed = -car.Speed;
        return stop;
    }

    static List<Stop> Series(Site site, float kph, Pedal pedal)
    {
        var runs = new List<Stop>();
        foreach (int hz in Rates) runs.Add(Run(site, kph, pedal, hz));
        var reference = runs[runs.Count - 1]; // 240 Hz: one tick per frame.
        foreach (var r in runs)
        {
            string label = $"{site.Name} {kph} km/h {pedal} at {r.Hz} Hz";
            // Brake onset can only lag the target by one frame of full-throttle
            // acceleration. Allow 5.8 m/s² of pull plus 0.7 m/s² downhill.
            Check(r.V0 >= kph / 3.6f && r.V0 - kph / 3.6f <= 6.5f / r.Hz + .01f,
                $"{label}: brake applied at {r.V0 * 3.6f:F2} km/h");
            // Same physics at 240 Hz ticks. A different entry speed changes the
            // distance by Δ(v²)/2a; allow 25 % of that plus one tick of travel.
            float allowed = 1.25f * Abs(r.V0 * r.V0 - reference.V0 * reference.V0) / (2 * reference.Decel)
                + r.V0 / 240 + .002f;
            Check(Abs(r.Distance - reference.Distance) <= allowed,
                $"{label}: {r.Distance:F3} m against {reference.Distance:F3} m at 240 Hz (allowed ±{allowed:F3})");
            // One tick of travel tolerance on the mean deceleration.
            Check(Abs(r.Decel - reference.Decel) <= reference.Decel * (r.V0 / 240) / reference.Distance + .01f,
                $"{label}: mean deceleration {r.Decel:F2} against {reference.Decel:F2} m/s² at 240 Hz");
            Check(r.YawDrift < .5f && r.Lateral < .05f,
                $"{label}: pulled {r.YawDrift:F2}° and {r.Lateral:F3} m sideways");
            Check(r.Creep == 0, $"{label}: crept {r.Creep:F3} m while held at rest");
            Check(!r.BackBeforeGear, $"{label}: rolled back before reverse engaged");
            if (pedal == Pedal.Handbrake)
                Check(!r.Reversed, $"{label}: the handbrake engaged reverse");
            else
            {
                // A frame can end up to one interval after the gear changes.
                Check(r.Reversed && r.ReverseAfter >= .15f && r.ReverseAfter <= .6f,
                    $"{label}: reverse after {r.ReverseAfter:F3} s of held brake");
                Check(Abs(r.ReverseAfter - reference.ReverseAfter) <= 1f / r.Hz + 1f / 240 + 1e-4f,
                    $"{label}: reverse after {r.ReverseAfter:F3} s, {reference.ReverseAfter:F3} s at 240 Hz");
                Check(r.ReverseSpeed > 1 && r.ReverseSpeed <= 7.001f,
                    $"{label}: reversing at {r.ReverseSpeed:F2} m/s after {Hold} s");
            }
        }
        return runs;
    }

    static void Print(Site site, List<Stop> runs, Pedal pedal)
    {
        foreach (var r in runs)
            Console.WriteLine(
                $"{site.Name,-29} {(pedal == Pedal.Handbrake ? "hand" : "foot"),-4} {r.Grade * 100,6:F1} % {r.Target,4:F0} {r.Hz,4} " +
                $"{r.V0 * 3.6f,8:F2} {r.Distance,8:F3} {r.Time,6:F3} {r.Decel,6:F2} {r.Decel / G,5:F2} " +
                (r.Reversed ? $"{r.ReverseAfter,7:F3} {r.ReverseSpeed * 3.6f,7:F1}" : $"{"none",7} {"-",7}"));
    }

    static float Mean(List<Stop> runs, Func<Stop, float> f)
    {
        float sum = 0;
        foreach (var r in runs) sum += f(r);
        return sum / runs.Count;
    }

    static int Main(string[] args)
    {
        if (args.Length > 1 || (args.Length == 1 && args[0] != "--wet"))
        {
            Console.Error.WriteLine("Usage: BrakeDistance [--wet]");
            return 2;
        }
        wetness = args.Length == 1 ? 1 : 0;
        try { Measure(); }
        catch (Exception e) { Check(false, e.Message); }
        Console.WriteLine(failures == 0 ? "PASS  brake distance checks" : $"{failures} brake distance checks failed");
        return failures == 0 ? 0 : 1;
    }

    static void Measure()
    {
        // Straight, measured stretches of the route (stations in metres from Anděl).
        // Radlická 705–765 is near level, straight and has no parked cars in the
        // right lane, 1.62 m from the centre line as at the Radlická start. Its
        // right kerb is raised. Pod Děvínem 2428–2505 climbs on a
        // straight chord with no parked cars on the centre line.
        var level = Lane("Radlická level", 705, 765, 1.62f);
        var curb = Straddle("Radlická right wheels on curb", 705, 765);
        var up = Lane("Pod Děvínem uphill", 2428, 2505, 0);
        var down = Reverse("Pod Děvínem downhill", up, 77);

        Console.WriteLine($"{"site",-29} {"pedal",-4} {"grade",8} {"km/h",4} {"Hz",4} {"v0 km/h",8} {"dist m",8} {"t s",6} " +
                          $"{"m/s²",6} {"g",5} {"rev s",7} {"rev kph",7}");
        var results = new Dictionary<string, List<Stop>>();
        float worst = 0;
        void Do(string key, Site site, float kph, Pedal pedal)
        {
            var runs = Series(site, kph, pedal);
            results[key] = runs;
            Print(site, runs, pedal);
            var reference = runs[runs.Count - 1];
            foreach (var r in runs)
                worst = Max(worst, Abs(r.Distance - reference.Distance
                    - (r.V0 * r.V0 - reference.V0 * reference.V0) / (2 * reference.Decel)));
        }
        foreach (float kph in new[] { 30f, 50f })
        {
            Do("level" + kph, level, kph, Pedal.Service);
            Do("up" + kph, up, kph, Pedal.Service);
            Do("down" + kph, down, kph, Pedal.Service);
        }
        Do("hand50", level, 50, Pedal.Handbrake);
        Do("handdown30", down, 30, Pedal.Handbrake);
        Do("curb30", curb, 30, Pedal.Service);

        // Releasing S at rest must hold the car in either direction on the hill.
        Run(up, 50, Pedal.Service, 240, release: true);
        Run(down, 50, Pedal.Service, 240, release: true);

        // The same inputs must give the very same stop.
        var once = Run(level, 50, Pedal.Service, 144);
        var again = Run(level, 50, Pedal.Service, 144);
        Check(once.V0 == again.V0 && once.Distance == again.Distance && once.ReverseAfter == again.ReverseAfter,
            "Repeated stop differs");

        // Physical relations between the sites.
        foreach (float kph in new[] { 30f, 50f })
        {
            float a = Mean(results["level" + kph], r => r.Decel);
            float u = Mean(results["up" + kph], r => r.Decel);
            float d = Mean(results["down" + kph], r => r.Decel);
            float flat = Mean(results["level" + kph], r => r.Grade);
            float climb = Mean(results["up" + kph], r => r.Grade);
            float descent = Mean(results["down" + kph], r => r.Grade);
            Check(Abs(flat) <= .02f && climb > .03f && descent < -.03f,
                $"{kph} km/h: expected near-level, uphill and downhill stops, got {flat:P1}, {climb:P1}, {descent:P1}");
            Check(a >= 5.8f && a <= 12f, $"Level service brake {a:F2} m/s² outside 5.8–12");
            Check(u > a && a > d, $"{kph} km/h: uphill {u:F2}, level {a:F2}, downhill {d:F2} m/s² out of order");
            float Gravity(float grade) => G * grade / Sqrt(1 + grade * grade);
            float expected = Gravity(climb) - Gravity(descent);
            Check(Abs((u - d) / expected - 1) <= .25f,
                $"{kph} km/h: uphill minus downhill {u - d:F2} m/s², expected {expected:F2} from {climb:P1} and {descent:P1} grades");
        }
        float service = Mean(results["level50"], r => r.Decel);
        float hand = Mean(results["hand50"], r => r.Decel);
        float curbDecel = Mean(results["curb30"], r => r.Decel);
        float level30 = Mean(results["level30"], r => r.Decel);
        Check(hand >= 1.5f && hand <= G && hand < service, $"Handbrake {hand:F2} m/s² outside 1.5 m/s² to 1 g");
        Check(Abs(curbDecel / level30 - 1) <= .15f, $"Curb stop {curbDecel:F2} against {level30:F2} m/s² on asphalt");

        // Isolate surface effects from changes in grade.
        float Synthetic(DriveSurfaceKind kind)
        {
            var car = new DriveModel { Wetness = wetness };
            car.SetEnvironment((x, z) => new DriveSurface(0, kind));
            car.Reset(0, 0);
            for (int i = 0; i < 30 * 60 && car.Kph < 50; i++) car.Step(1f / 60, 1, 0, 0, false);
            if (car.Kph < 50) throw new Exception($"{kind}: failed to reach 50 km/h within 30 s");
            float v = car.Speed, z0 = car.Z;
            for (int i = 0; i < 10 * 60 && car.Speed > 0; i++) car.Step(1f / 60, 0, 1, 0, false);
            if (car.Speed != 0 || !(car.Z > z0)) throw new Exception($"{kind}: no valid stop within 10 s");
            return v * v / (2 * (car.Z - z0));
        }
        float asphalt = Synthetic(DriveSurfaceKind.Asphalt), grass = Synthetic(DriveSurfaceKind.Grass);

        Console.WriteLine();
        Console.WriteLine(wetness > 0 ? "Full shower (means over all frame rates)" : "Readout (means over all frame rates)");
        foreach (float kph in new[] { 30f, 50f })
            Console.WriteLine($"  {kph} km/h service brake: level {Mean(results["level" + kph], r => r.Distance):F2} m, " +
                $"uphill {Mean(results["up" + kph], r => r.Distance):F2} m, downhill {Mean(results["down" + kph], r => r.Distance):F2} m");
        Console.WriteLine($"  Across 30–240 Hz, after correcting for entry speed, stop distances differ by at most {worst * 1000:F1} mm.");
        Console.WriteLine($"  Level service brake averages {service:F2} m/s² ({service / G:F2} g) from 50 km/h.");
        Console.WriteLine($"  Handbrake alone averages {hand:F2} m/s² ({hand / service * 100:F0} % of the service brake).");
        Console.WriteLine($"  Right wheels on the curb: {curbDecel:F2} m/s² against {level30:F2} m/s² on asphalt at 30 km/h.");
        Console.WriteLine($"  Synthetic flat 50 km/h stop: asphalt {asphalt:F2} m/s², grass {grass:F2} m/s².");
        Console.WriteLine($"  Holding the brake on level ground engages reverse {Mean(results["level50"], r => r.ReverseAfter):F2} s after rest.");
    }
}
