using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using PragueDrive;
using static System.MathF;

// Packet N6: shared e-scooters. The production ScooterModel, ScooterFleet,
// Wallet, DistrictGround and FreeDriveMap are compiled unchanged and run on
// the real Ground.bytes. Unity-only parts (the runner, the drawn scooters,
// the rider camera and the fall) need the Windows player check.
static class ScooterCheck
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static readonly List<string> Failures = new List<string>();
    const float Dt = 1f / 60;
    static readonly DriveObstacle[] NoTraffic = Array.Empty<DriveObstacle>();

    static void Expect(bool ok, string what)
    {
        Console.WriteLine((ok ? "  ok    " : "  FAIL  ") + what);
        if (!ok) Failures.Add(what);
    }

    static string F(float v, string format = "0.00") => v.ToString(format, CultureInfo.InvariantCulture);

    static int Main()
    {
        CultureInfo.DefaultThreadCurrentCulture = CultureInfo.InvariantCulture;
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        var ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
        var map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));

        Docks(ground, map);
        MountAndDismount(ground);
        SpeedCap();
        Kerbs(ground);
        Fare();
        Hits();
        RouteRide(ground, map);

        Console.WriteLine();
        if (Failures.Count == 0)
        {
            Console.WriteLine("Scooter checks passed.");
            return 0;
        }
        Console.WriteLine(Failures.Count + " scooter check(s) failed.");
        return 1;
    }

    static void Docks(DistrictGround ground, FreeDriveMap map)
    {
        Console.WriteLine("Docks on the real ground");
        var model = new ScooterModel(ground.Sample, ground.Obstacles);
        var stands = ScooterDocks.Stands(ScooterDocks.All).ToList();
        Expect(stands.Count == ScooterDocks.All.Sum(d => d.Count) && stands.Count >= 10,
            $"{stands.Count} scooters in {ScooterDocks.All.Length} docks");
        foreach (var d in ScooterDocks.All)
        {
            var mine = stands.Where(s => s.dock == d.Name).ToList();
            bool pavement = mine.All(s => ground.Sample(s.x, s.z).Kind == DriveSurfaceKind.Sidewalk);
            bool fits = mine.All(s => model.Fits(s.x, s.z, s.yaw));
            // A walker can stand within reach of each scooter, off its deck.
            bool reachable = mine.All(s => Reachable(model, ground, s.x, s.z, s.yaw));
            float flat = mine.Max(s => Abs(ground.Sample(s.x, s.z).Height - ground.Sample(d.X, d.Z).Height));
            string street = map.Closest(d.X, d.Z).Name;
            Expect(pavement && fits && reachable && flat < .2f,
                $"{d.Name} ({F(d.X, "0.0")}, {F(d.Z, "0.0")}) on {street}: {d.Count} on pavement {pavement}, clear {fits}, " +
                $"reachable on foot {reachable}, height spread {F(flat)} m");
        }
    }

    static bool Reachable(ScooterModel model, DistrictGround ground, float x, float z, float yaw)
    {
        float r = yaw * (PI / 180), rx = Cos(r), rz = -Sin(r);
        foreach (float side in new[] { -.85f, .85f })
        {
            float px = x + rx * side, pz = z + rz * side;
            if (model.Free(px, pz, .28f) && Abs(ground.Sample(px, pz).Height - ground.Sample(x, z).Height) < .2f) return true;
        }
        return false;
    }

    static void MountAndDismount(DistrictGround ground)
    {
        Console.WriteLine("Unlock, ride, step off, ride again");
        var wallet = new Wallet();
        var fleet = new ScooterFleet(ground.Sample, ground.Obstacles, NoTraffic, ScooterDocks.All);
        var first = fleet.Scooters[0];
        float r = first.Yaw * (PI / 180);
        float wx = first.X + Cos(r) * .8f, wz = first.Z - Sin(r) * .8f;
        var near = fleet.Nearest(wx, wz);
        Expect(near != null && fleet.Nearest(first.X + 3, first.Z + 3)?.Id != first.Id,
            $"a walker 0.8 m beside scooter 0 is offered a scooter ({near?.Id}); one 4 m away is not offered that one");
        string said = fleet.Unlock(first, wallet);
        Expect(fleet.Ridden == first && wallet.Crowns == Wallet.Start - ScooterFare.Unlock && said.StartsWith("Scooter unlocked"),
            $"unlock charges {ScooterFare.Unlock} Kč and starts the ride (wallet {wallet.Text})");
        Expect(fleet.Nearest(first.X, first.Z) != first, "the ridden scooter is not offered to anyone else");
        float x0 = first.X, z0 = first.Z;
        // Ride off the pavement and along Plzeňská for 30 s.
        for (int i = 0; i < 30 * 60; i++) fleet.Step(Dt, 1, 0, i < 90 ? .25f : 0, wallet, out _);
        for (int i = 0; i < 4 * 60 && Abs(fleet.Model.Speed) > 0; i++) fleet.Step(Dt, 0, 1, 0, wallet, out _);
        float moved = Sqrt((first.X - x0) * (first.X - x0) + (first.Z - z0) * (first.Z - z0));
        Expect(moved > 40 && fleet.Model.Speed == 0, $"rode {F(moved, "0.0")} m and braked to a stop");
        var model = fleet.Model;
        var trip = fleet.Park(wallet);
        Expect(fleet.Ridden == null && !first.Lying && wallet.Crowns == Wallet.Start - ScooterFare.Unlock - ScooterFare.PerMinute &&
               trip.Paid == ScooterFare.Unlock + ScooterFare.PerMinute,
            $"stepping off after {F(trip.Seconds, "0.0")} s pays one minute; scooter stands where it was left ({trip.Text})");
        var feet = fleet.StandBeside(first, (x, z) => model.Free(x, z, .3f));
        Expect((feet.x != first.X || feet.z != first.Z) && model.Free(feet.x, feet.z, .28f),
            $"the rider steps off beside the scooter, onto a clear spot ({F(feet.x, "0.0")}, {F(feet.z, "0.0")})");
        Expect(fleet.Nearest(feet.x, feet.z) == first, "the left scooter is offered again from there");
        fleet.Unlock(first, wallet);
        Expect(fleet.Ridden == first && Abs(fleet.Model.X - first.X) < 1e-4f, "it unlocks again where it was left");
        fleet.Park(wallet);

        var poor = new Wallet();
        poor.Spend(Wallet.Start - (ScooterFare.Unlock + ScooterFare.PerMinute - 1));
        string refused = fleet.Unlock(fleet.Scooters[1], poor);
        Expect(fleet.Ridden == null && poor.Crowns == ScooterFare.Unlock + ScooterFare.PerMinute - 1 && refused.StartsWith("Not enough"),
            $"with {poor.Text} the unlock is refused and nothing is charged");
    }

    static DriveSurface Flat(float x, float z) => new DriveSurface(0, DriveSurfaceKind.Asphalt);

    static (float top, float seconds) Run(ScooterModel m, float seconds, float throttle = 1)
    {
        float top = 0, reach = -1;
        for (int i = 0; i < seconds / Dt; i++)
        {
            m.Step(Dt, throttle, 0, 0);
            top = Max(top, m.Speed);
            if (reach < 0 && m.Speed >= ScooterModel.TopSpeed * .98f) reach = (i + 1) * Dt;
        }
        return (top, reach);
    }

    static void SpeedCap()
    {
        Console.WriteLine("Speed cap");
        var m = new ScooterModel(Flat, null);
        m.Place(0, -1000, 0);
        var (top, reach) = Run(m, 30);
        Expect(top <= ScooterModel.TopSpeed + 1e-4f && top > ScooterModel.TopSpeed * .99f,
            $"flat asphalt, full throttle 30 s: top {F(top * 3.6f, "0.0")} km/h (cap 20), 98% of it after {F(reach, "0.0")} s");
        // A 20 % hill down, throttle open and then coasting.
        var hill = new ScooterModel((x, z) => new DriveSurface(z * .2f, DriveSurfaceKind.Asphalt), null);
        hill.Place(0, -100, 180);
        float a = Run(hill, 20).top;
        float b = Run(hill, 20, 0).top;
        Expect(Max(a, b) <= ScooterModel.TopSpeed + 1e-4f, $"20 % downhill: top {F(a * 3.6f, "0.0")} km/h with throttle, {F(b * 3.6f, "0.0")} coasting");
        var up = new ScooterModel((x, z) => new DriveSurface(z * .12f, DriveSurfaceKind.Asphalt), null);
        up.Place(0, -100, 0);
        float climb = Run(up, 20).top;
        Expect(climb > 1 && climb < ScooterModel.TopSpeed, $"12 % uphill: it still climbs, slower ({F(climb * 3.6f, "0.0")} km/h)");
        var setts = new ScooterModel((x, z) => new DriveSurface(0, DriveSurfaceKind.Cobble), null);
        setts.Place(0, -100, 0);
        float cobble = Run(setts, 20).top;
        Expect(cobble <= 15 / 3.6f + 1e-4f && cobble > 14 / 3.6f, $"setts hold it to {F(cobble * 3.6f, "0.0")} km/h");
        var back = new ScooterModel(Flat, null);
        back.Place(0, 0, 0);
        for (int i = 0; i < 120; i++) back.Step(Dt, 0, 1, 0);
        Expect(back.Speed < 0 && back.Speed >= -.6f && back.Z < 0, $"brake held at a standstill walks it backwards ({F(back.Speed)} m/s)");
    }

    // Ground with a straight kerb across the road at z = 10.
    static Func<float, float, DriveSurface> Step(float rise) => (x, z) =>
        z < 10 ? new DriveSurface(0, DriveSurfaceKind.Asphalt) : new DriveSurface(rise, DriveSurfaceKind.Sidewalk);

    // Hold a speed with the motor, from well back, into the kerb at z = 10.
    static (ScooterEvent worst, float z, float before, float after) Approach(Func<float, float, DriveSurface> ground,
        float speed)
    {
        var m = new ScooterModel(ground, null);
        m.Place(0, -40, 0);
        var worst = ScooterEvent.None;
        float before = m.Speed, after = m.Speed;
        for (int i = 0; i < 120 / Dt && m.Z < 13; i++)
        {
            float v = m.Speed;
            var e = m.Step(Dt, m.Speed < speed ? 1 : 0, 0, 0);
            if (m.Z < 8) continue;
            if (e > worst) worst = e;
            if (e == ScooterEvent.Climbed) { before = v; after = m.Speed; }
            if (e >= ScooterEvent.Blocked) break;
        }
        return (worst, m.Z, before, after);
    }

    static void Kerbs(DistrictGround ground)
    {
        Console.WriteLine("Kerbs");
        var up = Approach(Step(.14f), ScooterModel.TopSpeed);
        Expect(up.worst == ScooterEvent.Climbed && up.z > 10.5f,
            $"0.14 m kerb at 20 km/h: climbs, {F(up.before * 3.6f, "0.0")} → {F(up.after * 3.6f, "0.0")} km/h");
        var slow = Approach(Step(.14f), .6f);
        Expect(slow.worst == ScooterEvent.Blocked && slow.z < 10,
            $"0.14 m kerb at 2 km/h: no run-up, stops at the kerb ({slow.worst})");
        var low = Approach(Step(.03f), .6f);
        Expect(low.worst <= ScooterEvent.Climbed && low.z > 10.5f, "a 0.03 m lip rolls over even at 2 km/h");
        var wall = Approach(Step(.3f), 2.5f);
        Expect(wall.worst == ScooterEvent.Blocked && wall.z < 10, "a 0.30 m step at 9 km/h stops it, rider stays on");
        var hard = Approach(Step(.3f), ScooterModel.TopSpeed);
        Expect(hard.worst == ScooterEvent.Crashed, "a 0.30 m step at 20 km/h throws the rider off");
        var down = Approach(Step(-.14f), 3);
        Expect(down.worst <= ScooterEvent.Climbed && down.z > 10.5f, "rides off a 0.14 m kerb");

        // A real kerb on Plzeňská, west of Anděl: x ≈ -25.9 rises 0.14 m onto the pavement.
        var real = new ScooterModel(ground.Sample, ground.Obstacles);
        real.Place(-38, 0, 90);
        var seen = ScooterEvent.None;
        float y0 = real.GroundY;
        for (int i = 0; i < 6 / Dt && real.X < -22; i++)
        {
            var e = real.Step(Dt, 1, 0, 0);
            if (e > seen) seen = e;
        }
        Expect(seen == ScooterEvent.Climbed && real.X >= -22 && real.Surface == DriveSurfaceKind.Sidewalk,
            $"Plzeňská (-38, 0) east: climbs the real kerb onto the pavement ({F(y0)} → {F(real.GroundY)} m, {real.Surface})");
    }

    static void Fare()
    {
        Console.WriteLine("Fare (design prices)");
        Expect(ScooterFare.For(0) == 25 && ScooterFare.For(30) == 25 && ScooterFare.For(60) == 25 &&
               ScooterFare.For(61) == 30 && ScooterFare.For(600) == 70,
            "unlock 20 Kč + 5 Kč per started minute: 0 s 25, 30 s 25, 60 s 25, 61 s 30, 10 min 70");
        var wallet = new Wallet();
        wallet.Spend(Wallet.Start - 27);
        var fleet = new ScooterFleet(Flat, null, NoTraffic, new[] { new ScooterDocks.Dock("test", 0, -1000, 0, 1) });
        fleet.Unlock(fleet.Scooters[0], wallet);
        float ended = -1;
        for (int i = 0; i < 300 / Dt; i++)
        {
            fleet.Step(Dt, 1, 0, 0, wallet, out bool broke);
            if (broke) { ended = (i + 1) * Dt; break; }
        }
        var trip = fleet.Park(wallet);
        Expect(ended > 60 && ended < 60.1f && wallet.Crowns == 2 && trip.Paid == 25,
            $"with 27 Kč: unlock leaves 7, the ride ends at {F(ended, "0.0")} s when minute 2 is not covered, minute 1 paid, 2 Kč left");
    }

    static void Hits()
    {
        Console.WriteLine("Hits");
        // A car (1.0 x 2.3 m half sizes) drives across the scooter's path.
        var traffic = new DriveObstacle[1];
        var m = new ScooterModel(Flat, null, traffic);
        m.Place(0, 0, 0);
        var e = ScooterEvent.None;
        for (int i = 0; i < 120 && e != ScooterEvent.KnockedOff; i++)
        {
            traffic[0] = new DriveObstacle(-8 + 8 * i * Dt, 0, .9f, 2.3f, 90); // 8 m/s eastwards
            e = m.Step(Dt, 0, 0, 0);
        }
        Expect(e == ScooterEvent.KnockedOff && m.Impact > 7 && m.Impact < 9,
            $"a car at 29 km/h into a standing rider knocks them off (impact {F(m.Impact * 3.6f, "0")} km/h)");

        traffic[0] = default;
        m.Place(0, 0, 0);
        e = ScooterEvent.None;
        for (int i = 0; i < 600 && e != ScooterEvent.KnockedOff; i++)
        {
            traffic[0] = new DriveObstacle(-11 + 3 * i * Dt, 8, .9f, 2.3f, 90); // 11 km/h across the scooter's way
            e = m.Step(Dt, 1, 0, 0);
        }
        Expect(e == ScooterEvent.KnockedOff, $"riding into the side of a car crossing at 11 km/h knocks the rider off ({e})");

        traffic[0] = new DriveObstacle(0, 8, .9f, 2.3f, 90); // standing car
        m.Place(0, 0, 0);
        m.Step(Dt, 0, 0, 0);
        e = ScooterEvent.None;
        for (int i = 0; i < 600; i++)
        {
            var s = m.Step(Dt, m.Speed < 1.5f ? 1 : 0, 0, 0);
            if (s > e) e = s;
            if (s >= ScooterEvent.Bumped) break;
        }
        Expect(e == ScooterEvent.Bumped && m.Speed == 0 && m.Z < 8 - .9f - ScooterModel.HalfLength + .05f,
            "rolling into a standing car at 5 km/h: bumps and stops, rider stays on");

        var wall = new[] { new DriveObstacle(-20, 10, 20, 11) };
        var w = new ScooterModel(Flat, wall);
        w.Place(0, -10, 0);
        e = ScooterEvent.None;
        for (int i = 0; i < 600 && e < ScooterEvent.Bumped; i++) e = w.Step(Dt, 1, 0, 0);
        Expect(e == ScooterEvent.Crashed && w.Impact > ScooterModel.CrashSpeed,
            $"a wall at {F(w.Impact * 3.6f, "0")} km/h throws the rider off");
        w.Place(0, 6, 0);
        e = ScooterEvent.None;
        for (int i = 0; i < 600 && e < ScooterEvent.Bumped; i++) e = w.Step(Dt, w.Speed < 2 ? 1 : 0, 0, 0);
        Expect(e == ScooterEvent.Bumped, "the same wall at 7 km/h: a bump, rider stays on");
        w.Place(-5, 6, 30);
        float x0 = 0;
        for (int i = 0; i < 300; i++) w.Step(Dt, 1, 0, 0);
        x0 = w.X;
        for (int i = 0; i < 60; i++) w.Step(Dt, 1, 0, 0);
        Expect(w.X > x0 + 1 && w.Z < 10 - ScooterModel.HalfLength + .05f, "at 30° to the wall it glances and slides along it");
    }

    // Ride from the Anděl dock along the drive route to the start of
    // Křížová with a simple look-ahead rider. Static ground obstacles only.
    static void RouteRide(DistrictGround ground, FreeDriveMap map)
    {
        Console.WriteLine("Anděl to Křížová on the real ground");
        var rows = File.ReadAllLines(Data("Route.csv")).Skip(1).Where(l => l.Length > 0)
            .Select(l => l.Split(',')).Select(c => (s: float.Parse(c[0]), x: float.Parse(c[1]), z: float.Parse(c[3]))).ToArray();
        float goal = rows.First(r => r.s >= 1271.3f).s;
        (float x, float z) At(float s)
        {
            for (int i = 1; i < rows.Length; i++)
                if (rows[i].s >= s)
                {
                    var a = rows[i - 1];
                    var b = rows[i];
                    float t = (s - a.s) / (b.s - a.s);
                    return (a.x + (b.x - a.x) * t, a.z + (b.z - a.z) * t);
                }
            return (rows[^1].x, rows[^1].z);
        }
        float Station(float x, float z, float near)
        {
            float best = near, bestD = float.MaxValue;
            for (float s = Max(0, near - 30); s <= near + 30; s += .5f)
            {
                var p = At(s);
                float d = (p.x - x) * (p.x - x) + (p.z - z) * (p.z - z);
                if (d < bestD) { bestD = d; best = s; }
            }
            return best;
        }
        var dock = ScooterDocks.All[0];
        var m = new ScooterModel(ground.Sample, ground.Obstacles);
        m.Place(dock.X, dock.Z, dock.Yaw);
        float station = 30, time = 0, top = 0, lastProgress = 0, stationAtProgress = 30;
        int climbs = 0, bumps = 0;
        bool crashed = false;
        float lowest = float.MaxValue, highest = float.MinValue;
        while (time < 900)
        {
            station = Station(m.X, m.Z, station);
            if (station >= goal) break;
            var target = At(station + 7);
            float want = Atan2(target.x - m.X, target.z - m.Z) * (180 / PI);
            float error = (float)Math.IEEERemainder(want - m.Yaw, 360);
            var e = m.Step(Dt, Abs(error) > 60 ? 0 : 1, Abs(error) > 60 && m.Speed > 1.5f ? 1 : 0, Math.Clamp(error / 15, -1, 1));
            if (e == ScooterEvent.Climbed) climbs++;
            if (e == ScooterEvent.Bumped || e == ScooterEvent.Blocked) bumps++;
            if (e >= ScooterEvent.Crashed) { crashed = true; break; }
            time += Dt;
            top = Max(top, m.Speed);
            lowest = Min(lowest, m.GroundY);
            highest = Max(highest, m.GroundY);
            if (station > stationAtProgress + 2) { stationAtProgress = station; lastProgress = time; }
            if (time - lastProgress > 10) break;
        }
        string where = map.Closest(m.X, m.Z).Name;
        Expect(!crashed && station >= goal && top <= ScooterModel.TopSpeed + 1e-4f,
            $"reached Křížová (route {F(station, "0")} m) in {F(time / 60, "0.0")} min, top {F(top * 3.6f, "0.0")} km/h, " +
            $"ground {F(lowest, "0.0")}–{F(highest, "0.0")} m, {climbs} kerbs climbed, {bumps} bump ticks, ended on {where}");
    }
}
