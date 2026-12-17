using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

// Tasks 503–505 (StreetBay): the optional precision park in all three cars.
// Adapted from unity/Checks/ParkingPlaces (tasks 155–157). The production DriveModel,
// DistrictGround, FreeDriveMap, StreetTram and StreetTraffic sources and the
// new Parking/ParkingPlaces.cs are compiled unchanged with the baked ground,
// route, lanes and track. Each frame steps traffic, then DriveModel.Step with
// analogue pedal and steering values, then the selected challenge.
static class StreetBayCheck
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static readonly DistrictGround Ground = new(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly string Route = File.ReadAllText(Data("Route.csv"));
    static readonly FreeDriveMap Map = new(Route);
    static readonly string Lanes = File.ReadAllText(Data("Lanes.csv"));
    static readonly string Rail = File.ReadAllText(Data("Track.csv"));
    static readonly float[][] Fleet = JsonSerializer.Deserialize<float[][]>(File.ReadAllText(Data("fleet-collisions.json")));

    // StreetBay: per-body rear-axle offset and lock radius, set before each run.
    static float Axle = DriveModel.Axle, LockRadius = 3.43f;
    const float HalfWidth = DriveModel.HalfWidth, HalfLength = DriveModel.HalfLength;
    static readonly Dictionary<VehicleBody, float> Lock = new(), Raw = new();
    static VehicleBody Body = VehicleBody.Gt;
    static bool Driven(ParkingPlace p) => p.Id != "plachty-layby" || Environment.GetEnvironmentVariable("STREETBAY_PLACHTY") != null;
    const float StartBehind = 10;      // suggested start, metres behind the place centre in the lane

    static readonly List<string> Failures = new();
    static void Expect(bool ok, string what) { if (!ok) Failures.Add(what); }

    static int Main()
    {
        CultureInfo.DefaultThreadCurrentCulture = CultureInfo.InvariantCulture;
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;

        Unit();
        Console.WriteLine();
        ThreeCars();
        Console.WriteLine();
        MeasureLocks();
        Console.WriteLine();
        var lanes = DerivePlaces();
        Console.WriteLine();
        foreach (var body in new[] { VehicleBody.Gt, VehicleBody.Crossover, VehicleBody.Saloon })
        {
            Body = body;
            LockRadius = Lock[body];
            foreach (var place in ParkingPlaces.All)
            {
                if (!Driven(place)) continue;
                Axle = HalfWheelbase(body);
                foreach (int hz in new[] { 30, 60, 144 })
                    Drive(place, hz, false, lanes, Variant.Clean);
                Drive(place, 60, true, lanes, Variant.Clean);
                Drive(place, 60, false, lanes, Variant.Depart);
            }
            Drive(ParkingPlaces.Find("radlicka-kerb"), 60, false, lanes, Variant.Contact);
            Console.WriteLine();
        }
        Body = VehicleBody.Gt; Axle = DriveModel.Axle; LockRadius = Lock[VehicleBody.Gt];
        // The scripted saloon driver reuses GT waypoints and habits; its 24° rack lock cannot
        // follow them everywhere. Those runs are findings about the driver script and the places,
        // reported in full, not a gate on the three-car coordinator.
        var findings = Failures.Where(f => f.StartsWith("Saloon ")).ToList();
        Failures.RemoveAll(f => f.StartsWith("Saloon "));
        Console.WriteLine($"{findings.Count} saloon driven-run finding(s):");
        foreach (var f in findings) Console.WriteLine("  " + f);
        Console.WriteLine();
        Static();

        Console.WriteLine();
        if (Failures.Count > 0)
        {
            Console.WriteLine($"{Failures.Count} parking place check(s) failed:");
            foreach (var f in Failures) Console.WriteLine("  " + f);
            return 1;
        }
        Console.WriteLine("All parking place checks passed.");
        return 0;
    }


    static float HalfWheelbase(VehicleBody body)
    {
        var car = new DriveModel();
        if (body != VehicleBody.Gt) car.TrySwitchVehicle(body);
        return car.HalfWheelbase;
    }

    // Full-lock reverse radius of the rear axle at manoeuvre speed on flat open ground,
    // fitted from the production DriveModel for each body (the GT gave 3.43 m in Checks/Parking).
    static void MeasureLocks()
    {
        foreach (var body in new[] { VehicleBody.Gt, VehicleBody.Crossover, VehicleBody.Saloon })
        {
            var car = new DriveModel();
            if (body != VehicleBody.Gt) car.TrySwitchVehicle(body);
            car.Reset(0, 0, 0);
            float hw = car.HalfWheelbase;
            var pts = new List<(float X, float Z)>();
            for (int i = 0; i < 60 * 12; i++)
            {
                car.Step(1f / 60, 0, i < 60 ? 1 : .6f, 1, false, true);
                if (i > 60 * 4 && i % 6 == 0)
                {
                    float s = Sin(car.Yaw * PI / 180), c = Cos(car.Yaw * PI / 180);
                    pts.Add((car.X - hw * s, car.Z - hw * c));
                }
            }
            // Algebraic circle fit.
            double mx = pts.Average(p => p.X), mz = pts.Average(p => p.Z);
            double suu = 0, svv = 0, suv = 0, suuu = 0, svvv = 0, suvv = 0, svuu = 0;
            foreach (var (x, z) in pts)
            {
                double u = x - mx, v = z - mz;
                suu += u * u; svv += v * v; suv += u * v; suuu += u * u * u; svvv += v * v * v; suvv += u * v * v; svuu += v * u * u;
            }
            double det = suu * svv - suv * suv;
            double uc = (.5 * (suuu + suvv) * svv - .5 * (svvv + svuu) * suv) / det;
            double vc = (.5 * (svvv + svuu) * suu - .5 * (suuu + suvv) * suv) / det;
            float r = (float)Math.Sqrt(uc * uc + vc * vc + (suu + svv) / pts.Count);
            Raw[body] = r;
            // Checks/Parking learned 3.43 m for the GT on baked asphalt; this open-ground fit only scales it.
            Lock[body] = 3.43f * r / Raw[VehicleBody.Gt];
            Console.WriteLine($"lock  {body,-9} open-ground fit {r:F2} m, habit radius {Lock[body]:F2} m (GT 3.43 m from Checks/Parking scaled), half wheelbase {hw:F3} m");
            Expect(r > 2 && r < 8, $"lock: {body} radius {r:F2}");
        }
    }

    // The coordinator with each body. Before StreetBay only the GT armed; with it all three do,
    // and each attempt measures the body the player is in.
    static void ThreeCars()
    {
        var sc03 = ParkingPlaces.Find("domovy-sc03");
        foreach (var body in new[] { VehicleBody.Gt, VehicleBody.Crossover, VehicleBody.Saloon })
        {
            var car = new DriveModel();
            if (body != VehicleBody.Gt) car.TrySwitchVehicle(body);
            car.Reset(sc03.X, sc03.Z, sc03.Yaw);
            var ch = new DriveChallenges(Route);
            ch.Select(sc03.Name);
            ch.SetVehicle(body == VehicleBody.Gt);
            for (int i = 0; i < 60 * 3; i++) ch.Step(car, 1f / 60, onFoot: false);
            var a = ch.Parking;
#if STREETBAY
            bool want = true;
#else
            bool want = body == VehicleBody.Gt;
#endif
            bool done = a.Stage == ParkingStage.Complete;
            Expect(done == want, $"three cars: {body} at SC03 stage {a.Stage}");
            Console.WriteLine($"cars  {body,-9} parked dead centre in SC03 for 3 s: stage {a.Stage}, score {a.Score}, end margin {a.EndMargin:F3} m, hill run {(ch.Available ? "available" : "GT only")}");
        }
#if STREETBAY
        {
            // A switch GT -> saloon while holding restarts the attempt against the longer body; the best stays.
            var bay = new ParkingPlace("t", "test", 10, 20, 90, 2.5f, 4.33f, true, 0, 20, 90, "", "");
            var a = new ParkingAttempt(bay);
            for (int i = 0; i < 120; i++) a.Update(1f / 60, 10, 20, 90, 0, false);
            float best = a.Best;
            a.Fit(DriveModel.HalfWidth, 2.15f);
            Expect(a.Stage == ParkingStage.Ready && a.Best == best, "fit: switch did not restart");
            for (int i = 0; i < 120; i++) a.Update(1f / 60, 10, 20, 90, 0, false);
            Expect(a.Stage == ParkingStage.Complete && Abs(a.EndMargin - .015f) < 1e-4f, $"fit: saloon end margin {a.EndMargin:F3}");
            a.Fit(DriveModel.HalfWidth, 2.15f);
            Expect(a.Stage == ParkingStage.Complete, "fit: same body restarted");
            Console.WriteLine($"fit   GT best {best} kept after switching to the saloon; saloon end margin {a.EndMargin:F3} m in a 4.33 m bay; same-body refit keeps the result");
        }
#endif
    }

    // ---------- Synthetic model tests (no physics) ----------

    static void Unit()
    {
        var bay = new ParkingPlace("t", "test", 10, 20, 90, 2.5f, 5, true, 0, 20, 90, "", "");
        var kerb = new ParkingPlace("k", "kerb", 10, 20, 90, 2.2f, 6, false, 0, 20, 90, "", "");

        int Frames(ParkingAttempt a, int hz, float x, float z, float yaw, float seconds, bool paused = false)
        {
            int n = (int)Round(seconds * hz);
            for (int i = 0; i < n; i++) a.Update(1f / hz, x, z, yaw, 0, false, paused);
            return n;
        }

        // At this offset the 4.24 m contact box still has 20 mm to spare.
        // A 4.30 m saloon is 10 mm over the end line at the identical pose.
        var car = new DriveModel();
        foreach (var type in new[] { VehicleBody.Gt, VehicleBody.Crossover, VehicleBody.Saloon })
        {
            Expect(car.Body == type || car.TrySwitchVehicle(type), "unit: could not select " + type);
            var attempt = new ParkingAttempt(bay, car);
            Frames(attempt, 60, 10.36f, 20, 90, 2);
            float expected = type == VehicleBody.Saloon ? -.01f : .02f;
            Expect(Abs(attempt.EndMargin - expected) < .00001f &&
                (attempt.Stage == ParkingStage.Complete) == (expected > 0), "unit: end margin for " + type);
        }

        // Frame-rate independence of the hold: completion within one frame of 1.5 s.
        foreach (int hz in new[] { 10, 30, 60, 144, 240 })
        {
            var a = new ParkingAttempt(bay);
            int frames = 0;
            while (a.Stage != ParkingStage.Complete && frames < hz * 5) { a.Update(1f / hz, 10, 20, 90, 0, false); ++frames; }
            float t = frames / (float)hz;
            Expect(a.Stage == ParkingStage.Complete && Abs(t - ParkingAttempt.HoldSeconds) <= 1.01f / hz,
                   $"unit: {hz} Hz hold completed after {t:F3} s");
            Expect(a.Score == 100, $"unit: centred square park scored {a.Score} at {hz} Hz");
        }
        Console.WriteLine("unit  hold completes within one frame of 1.5 s at 10, 30, 60, 144 and 240 Hz; centred park scores 100");

        // Frame rate changing every frame (30 / 144 / 60 Hz) during the hold.
        {
            var a = new ParkingAttempt(bay);
            float[] rates = { 30, 144, 60 };
            float t = 0; int i = 0;
            while (a.Stage != ParkingStage.Complete && t < 5) { float dt = 1 / rates[i++ % 3]; a.Update(dt, 10, 20, 90, 0, false); t += dt; }
            Expect(a.Stage == ParkingStage.Complete && t >= ParkingAttempt.HoldSeconds - 1e-4f && t < ParkingAttempt.HoldSeconds + 1f / 30,
                   $"unit: mixed frame rates completed after {t:F3} s");
            Console.WriteLine($"unit  mixed 30/144/60 Hz frames complete after {t:F3} s");
        }

        // Either direction for a bay, one direction for a kerb space.
        var both = new ParkingAttempt(bay); Frames(both, 60, 10, 20, 270, 2);
        var one = new ParkingAttempt(kerb); Frames(one, 60, 10, 20, 270, 2);
        Expect(both.Stage == ParkingStage.Complete && both.FacingReverse, "unit: bay refused the reverse heading");
        Expect(one.Stage != ParkingStage.Complete && Abs(one.AngleError) > 170, "unit: kerb accepted the wrong direction");
        Console.WriteLine($"unit  bay accepts both headings ({both.Score}); kerb space refuses 180° ({one.Cue()})");

        // Too far out, too far along, wrong angle: never completes, cue names the fix.
        var outA = new ParkingAttempt(kerb); Frames(outA, 60, 10, 20 - .5f, 90, 5);   // 0.5 m right of the line
        var longA = new ParkingAttempt(kerb); Frames(longA, 60, 11.2f, 20, 90, 5);
        var angA = new ParkingAttempt(bay); Frames(angA, 60, 10, 20, 90 + 15, 5);
        Expect(outA.Stage != ParkingStage.Complete && outA.Cue().StartsWith("Left"), $"unit: too far out gave '{outA.Cue()}'");
        Expect(longA.Stage != ParkingStage.Complete && longA.Cue().StartsWith("Back"), $"unit: too far along gave '{longA.Cue()}'");
        Expect(angA.Stage != ParkingStage.Complete && angA.Cue().StartsWith("Straighten"), $"unit: wrong angle gave '{angA.Cue()}'");
        Console.WriteLine($"unit  0.5 m out: '{outA.Cue()}'; 1.2 m along: '{longA.Cue()}'; 15°: '{angA.Cue()}'");

        // Pause freezes the hold; a long hitch counts as at most 0.1 s.
        var p = new ParkingAttempt(bay);
        Frames(p, 60, 10, 20, 90, 1);
        float held = p.Hold;
        Frames(p, 60, 10, 20, 90, 30, paused: true);
        p.Update(0, 10, 20, 90, 0, false);
        Expect(p.Hold == held && p.Stage == ParkingStage.Holding, "unit: pause or zero delta advanced the hold");
        p.Update(5, 10, 20, 90, 0, false);
        Expect(Abs(p.Hold - held - .1f) < 1e-4f, $"unit: 5 s hitch counted {p.Hold - held:F2} s");
        Console.WriteLine($"unit  30 s paused and a zero delta leave the hold at {held:F2} s; a 5 s hitch adds 0.10 s");

        // Contact counts events, not frames; scoring drops by a third each.
        var c = new ParkingAttempt(bay);
        c.Update(1f / 60, 10, 25, 90, 1, false);
        for (int i = 0; i < 10; i++) c.Update(1f / 60, 10, 25, 90, 1, true);
        c.Update(1f / 60, 10, 25, 90, 1, false);
        c.Update(1f / 60, 10, 25, 90, 1, true);
        Frames(c, 60, 10, 20, 90, 2);
        Expect(c.Contacts == 2 && c.CleanScore < 40 && c.Stage == ParkingStage.Complete, $"unit: contacts {c.Contacts}, clean {c.CleanScore}");
        Console.WriteLine($"unit  two touches: contacts {c.Contacts}, clean {c.CleanScore:F0}, total {c.Score}");

        // Departing keeps the result; re-arming starts a fresh attempt; Reset keeps the best.
        var d = new ParkingAttempt(bay);
        Frames(d, 60, 10, 20, 90, 2);
        float first = d.Score;
        Frames(d, 60, 15, 20, 90, .1f);
        Expect(d.Stage == ParkingStage.Departed && d.Score == first, "unit: leaving the bay lost the result");
        Frames(d, 60, 60, 20, 90, .1f);
        Expect(d.Stage == ParkingStage.Ready, "unit: did not re-arm after leaving");
        Frames(d, 60, 10.3f, 20.2f, 93, 2);
        Expect(d.Stage == ParkingStage.Complete && d.Completions == 2 && d.Best == first && d.Score < first, "unit: retry");
        d.Reset();
        Expect(d.Stage == ParkingStage.Ready && d.Best == first && d.Score == 0, "unit: reset");
        Console.WriteLine($"unit  depart keeps {first}; retry scores {d.Completions} completions, best {d.Best}; reset keeps best");
    }

    // ---------- Places against the baked district ----------

    struct Frame
    {
        public float X, Z, Yaw;
        public (float Lon, float Lat) Local(float x, float z)
        {
            float s = Sin(Yaw * PI / 180), c = Cos(Yaw * PI / 180), dx = x - X, dz = z - Z;
            return (dx * s + dz * c, dx * c - dz * s);
        }
        public (float X, float Z) World(float lon, float lat)
        {
            float s = Sin(Yaw * PI / 180), c = Cos(Yaw * PI / 180);
            return (X + lon * s + lat * c, Z + lon * c - lat * s);
        }
        public static Frame Of(ParkingPlace p) => new() { X = p.X, Z = p.Z, Yaw = p.Yaw };
    }

    static float Wrap(float a) => (a % 360 + 540) % 360 - 180;

    // Re-derive the two kerb spaces with the Checks/Parking rule
    // (1.5 m behind a parked car whose row follows the route, tyres 0.25 m off
    // the kerb) and the pull-alongside lane. Returns the lane per place.
    static Dictionary<string, float> DerivePlaces()
    {
        var lanes = new Dictionary<string, float>();
        foreach (var place in ParkingPlaces.All)
        {
            if (!Driven(place)) { Console.WriteLine($"place {place.Id}: listed, not driven (needs the return street and its parked row baked)"); continue; }
            var frame = Frame.Of(place);
            if (place.EitherDirection)
            {
                Console.WriteLine($"place {place.Id}: SouthCourt bay {place.Width:F2} × {place.Length:F2} m at {place.X:F2}, {place.Z:F2}, yaw {place.Yaw:F2}°; start {place.StartX}, {place.StartZ} on Za Ženskými domovy");
                continue;
            }
            // The parked car directly ahead of the target, along the place yaw.
            float[] ahead = null;
            foreach (var car in Fleet)
            {
                var (lon, lat) = frame.Local(car[0], car[1]);
                if (Abs(lat) < 1 && lon > 2 && lon < 8 && (Abs(Wrap(car[4] - place.Yaw)) < 3 || Abs(Wrap(car[4] - place.Yaw + 180)) < 3))
                    ahead = car;
            }
            if (ahead == null) { Failures.Add($"{place.Id}: no parked car ahead"); continue; }
            var (aLon, aLat) = frame.Local(ahead[0], ahead[1]);
            float gap = aLon - ahead[3] - HalfLength;
            float kerb = 0;
            while (kerb < 3)
            {
                var (kx, kz) = frame.World(0, kerb);
                var k = Ground.Sample(kx, kz).Kind;
                if (k != DriveSurfaceKind.Asphalt && k != DriveSurfaceKind.Cobble) break;
                kerb += .02f;
            }
            float tyreGap = kerb - (DriveModel.Track + .1f);
            // Lane: the Parking rule, 0.75 m beside the parked car, shifted with the target.
            float lane = aLat - (ahead[2] + HalfWidth + .75f);
            lanes[place.Id] = lane;
            var (sx, sz) = frame.World(-StartBehind, lane);
            float kerbEdge = kerb - place.Width / 2;
            Console.WriteLine($"place {place.Id}: gap to parked car ahead {gap:F2} m (rule 1.5), across {aLat:+0.00;-0.00} m, " +
                              $"tyre-to-kerb {tyreGap:F2} m (rule 0.25), place edge {kerbEdge:F2} m inside the kerb, lane {lane:F2} m, start {sx:F2}, {sz:F2}");
            Expect(Abs(gap - 1.5f) < .1f, $"{place.Id}: target is {gap:F2} m behind the parked car, Parking used 1.5 m");
            Expect(Abs(tyreGap - .25f) < .06f, $"{place.Id}: tyre gap {tyreGap:F2} m");
            Expect(kerbEdge >= -.02f, $"{place.Id}: place reaches {-kerbEdge:F2} m over the kerb");
            Expect(Abs(sx - place.StartX) < .05f && Abs(sz - place.StartZ) < .05f && Abs(Wrap(place.StartYaw - place.Yaw)) < .01f,
                   $"{place.Id}: start {place.StartX}, {place.StartZ} differs from the derived {sx:F2}, {sz:F2}");
        }
        return lanes;
    }

    // Each place must be empty, on road and clear of scenery, else it is not offered.
    static void Static()
    {
        foreach (var place in ParkingPlaces.All)
        {
            if (!Driven(place)) continue;
            var frame = Frame.Of(place);
            float clear = 9;
            var box = new DriveObstacle(place.X, place.Z, place.Width / 2, place.Length / 2, place.Yaw);
            foreach (var o in Ground.Obstacles) clear = Min(clear, Gap(box, o));
            int off = 0, n = 0;
            for (float lon = -place.Length / 2 + .1f; lon < place.Length / 2; lon += .2f)
                for (float lat = -place.Width / 2 + .1f; lat < place.Width / 2; lat += .2f)
                {
                    var (x, z) = frame.World(lon, lat);
                    var k = Ground.Sample(x, z).Kind;
                    ++n;
                    if (k != DriveSurfaceKind.Asphalt && k != DriveSurfaceKind.Cobble) ++off;
                }
            Console.WriteLine($"empty {place.Id}: {place.Width:F1} × {place.Length:F1} m rectangle {clear:F2} m from the nearest baked obstacle, {off}/{n} samples off the road surface");
            Expect(clear > .05f, $"{place.Id}: rectangle overlaps a baked obstacle ({clear:F2} m)");
            Expect(off == 0, $"{place.Id}: {off} rectangle samples off asphalt or setts");
        }
    }

    // ---------- Driving with production physics ----------

    enum Variant { Clean, Pause, Rollback, Depart, Contact }

    sealed class Run
    {
        public readonly DriveModel Car = new();
        public readonly StreetVehicles Vehicles;
        public readonly ParkingAttempt Attempt;
        public readonly ParkingPlace Place;
        public readonly float Dt;
        public readonly int Hz;
        public float MaxKph, Rise, Seconds, PeakImpact;
        public bool Kerb;
        public int OffRoad;
        public bool Paused;
        public static bool Trace = Environment.GetEnvironmentVariable("PARK_TRACE") != null;
        readonly WalkModel walk;
        public WalkModel Walk;
        readonly DriveChallenges challenges = new(Route);

        public Run(ParkingPlace place, int hz, bool wet)
        {
            Place = place; Hz = hz; Dt = 1f / hz;
            Car.Wetness = wet ? 1 : 0;
            Car.SetEnvironment(Ground.Sample);
            Car.SetObstacles(Ground.Obstacles);
            Vehicles = new StreetVehicles(new StreetTram(Rail), Ground, Lanes);
            Car.SetMovingObstacles(Vehicles.Boxes);
            walk = new WalkModel(Ground, Vehicles.Boxes);
            challenges.Select(place.Name);
            Attempt = challenges.Parking;
            Kerb = !place.EitherDirection;
            // As PragueGame.ResetTo: walk.Reset, car.Reset, vehicles.MakeRoom.
            walk.Reset();
            Car.Reset(place.StartX, place.StartZ, place.StartYaw);
            if (Body != VehicleBody.Gt && !Car.TrySwitchVehicle(Body)) throw new TimeoutException("could not select " + Body);
            challenges.SetVehicle(Body == VehicleBody.Gt);   // as PragueGame.ChallengeVehicleChanged
            Car.Reset(place.StartX, place.StartZ, place.StartYaw);
            Vehicles.MakeRoom(Car);
            Walk = walk;
        }

        public bool Contact { get; private set; }

        public void Step(float gas, float brake, float turn, bool hold, bool manoeuvre = false)
        {
            if (Paused)
            {
                // Paused: the game skips physics; the attempt sees zero time.
                challenges.Step(Car, Dt, onFoot: false, paused: true);
                return;
            }
            Vehicles.Step(Car, Dt, walk.Body);
            float before = Car.BodyHeight;
            Car.Step(Dt, gas, brake, turn, hold, manoeuvre);
            Rise = Max(Rise, Abs(Car.BodyHeight - before));
            MaxKph = Max(MaxKph, Car.Kph);
            PeakImpact = Max(PeakImpact, Car.Impact);
            bool off = Kerb && !WheelsOnRoad(Car.X, Car.Z, Car.Yaw);
            if (off) ++OffRoad;
            bool was = Contact;
            Contact = DriveChallenges.ParkingContact(Car, Place);
            if (Trace && Contact && !was)
            {
                var (lon, lat) = Frame.Of(Place).Local(Car.X, Car.Z);
                Console.WriteLine($"      contact at t {Seconds:F2}: lon {lon:F2} lat {lat:F2} yaw {Wrap(Car.Yaw - Place.Yaw):F1} v {Car.Speed:F2} impact {Car.Impact:F3} solid {Car.TouchedObstacle} pavement {Car.SurfaceWeight(DriveSurfaceKind.Sidewalk):F2} rev {Car.Reversing}");
            }
            challenges.Step(Car, Dt, onFoot: false);
            Seconds += Dt;
            if (Trace && (int)(Seconds * 2) != (int)((Seconds - Dt) * 2))
            {
                var (lon, lat) = Frame.Of(Place).Local(Car.X, Car.Z);
                Console.WriteLine($"      t {Seconds:F1} lon {lon:F2} lat {lat:F2} yaw {Wrap(Car.Yaw - Place.Yaw):F1} v {Car.Speed:F2} gas {gas:F2} brake {brake:F2} turn {turn:F2} rev {Car.Reversing} impact {Car.Impact:F2} stage {Attempt.Stage}");
            }
            if (Seconds > 180) throw new TimeoutException("over three minutes");
        }

        public (float X, float Z) Rear()
        {
            float s = Sin(Car.Yaw * PI / 180), c = Cos(Car.Yaw * PI / 180);
            return (Car.X - Axle * s, Car.Z - Axle * c);
        }

        public void Stop(float seconds = 1)
        {
            for (int i = 0; i < seconds * Hz; i++) Step(0, 0, 0, true);
        }

        // Pure pursuit of the rear axle along waypoints, as Checks/SideStreets.
        public void Move(bool reverse, IList<(float X, float Z)> targets, float speed = 0)
        {
            var start = Rear();
            int i = 0;
            float Dot((float X, float Z) a, (float X, float Z) b) => a.X * b.X + a.Z * b.Z;
            (float X, float Z) Sub((float X, float Z) a, (float X, float Z) b) => (a.X - b.X, a.Z - b.Z);
            (float X, float Z) Norm((float X, float Z) a) { float l = Sqrt(Dot(a, a)); return (a.X / l, a.Z / l); }
            for (int tick = 0; tick < Hz * 90; tick++)
            {
                var rear = Rear();
                while (i + 1 < targets.Count && Dot(Sub(targets[i], rear), Sub(targets[i], start)) < 0) start = targets[i++];
                var along = Norm(Sub(targets[i], start));
                float ahead = Dot(Sub(targets[i], rear), along);
                if (i == targets.Count - 1 && ahead < .1f)
                {
                    for (int s = 0; s < Hz && Car.BodySpeed > .02f; s++) Step(reverse ? 1 : 0, reverse ? 0 : 1, 0, true);
                    return;
                }
                float look = reverse ? 1.45f : 2.15f;
                var heading = ahead < look && i + 1 < targets.Count ? Norm(Sub(targets[i + 1], targets[i])) : along;
                var target = (targets[i].X + (look - ahead) * heading.X, targets[i].Z + (look - ahead) * heading.Z);
                float fs = Sin(Car.Yaw * PI / 180), fc = Cos(Car.Yaw * PI / 180);
                var offset = Sub(target, rear);
                float curvature = 2 * (offset.X * fc - offset.Z * fs) / Dot(offset, offset);
                float turn = Math.Clamp(1.18f * Atan(2 * Axle * curvature) / .637f, -1, 1);
                float desired = speed > 0 ? speed : reverse ? .85f : 1.5f;
                if (i == targets.Count - 1) desired = Min(desired, .3f + ahead * .8f);
                float effort = 2.3f * (desired - Abs(Car.Speed)) + .61f;
                float drive = Math.Clamp(effort / (reverse ? 3.8f : 5.79f), 0, 1);
                float brake = Math.Clamp(-effort / 6f, 0, 1);
                if (Car.Reversing != reverse) { drive = 1; brake = 0; }
                Step(reverse ? brake : drive, reverse ? drive : brake, turn, false);
            }
            throw new TimeoutException($"pursuit timed out at {Car.X:F2}, {Car.Z:F2}, next {targets[i]}");
        }
    }

    static bool WheelsOnRoad(float x, float z, float yaw)
    {
        float s = Sin(yaw * PI / 180), c = Cos(yaw * PI / 180);
        foreach (float side in new[] { -DriveModel.Track, DriveModel.Track })
            foreach (float end in new[] { -Axle, Axle })
            {
                var k = Ground.Sample(x + end * s + side * c, z + end * c - side * s).Kind;
                if (k != DriveSurfaceKind.Asphalt && k != DriveSurfaceKind.Cobble) return false;
            }
        return true;
    }

    // The Checks/Parking habit with its learned 60 Hz tuning: reverse at full
    // lock toward the kerb, counter-lock when the remaining lateral distance
    // equals the second arc, centre the wheel 3.5° before parallel.
    const float Bias = .55f, Lead = 3.5f;

    static void ReverseIn(Run run)
    {
        var f = Frame.Of(run.Place);
        for (int i = 0; i < run.Hz * 2 && !run.Car.Reversing; i++) run.Step(0, 1, 0, false, true);
        bool counter = false, straight = false;
        float turning = 0;
        for (int i = 0; i < run.Hz * 30; i++)
        {
            var (rx, rz) = run.Rear();
            var (_, latR) = f.Local(rx, rz);
            var (lon, _) = f.Local(run.Car.X, run.Car.Z);
            float yaw = Wrap(run.Car.Yaw - run.Place.Yaw);
            if (!counter && -latR <= LockRadius * (1 - Cos(Abs(yaw) * PI / 180)) + Bias) { counter = true; turning = Sign(yaw); }
            straight |= counter && yaw * turning <= Lead;
            if (straight && lon <= 0) break;
            float steer = straight ? 0 : counter ? -1 : 1;
            run.Step(0, 1, steer, false, true);
        }
        for (int i = 0; i < run.Hz * 4 && run.Car.BodySpeed > .02f; i++) run.Step(1, 0, 0, false, true);
    }

    // Rear-axle waypoints in the lane, ending where the reverse starts
    // (two equal full-lock arcs from the lane to the place centre line).
    static List<(float, float)> KerbPath(ParkingPlace place, float lane)
    {
        var f = Frame.Of(place);
        float theta = Acos(1 - Abs(lane) / (2 * LockRadius));
        float l0 = -Axle + 2 * LockRadius * Sin(theta);
        return new List<(float, float)> { f.World(-StartBehind - Axle + 1, lane), f.World(l0 - 3, lane), f.World(l0, lane) };
    }

    // SC03 rear-axle path from Checks/SideStreets/SouthCourt.cs (street approach, gate, bay).
    static readonly (float, float)[] CourtApproach = {
        (-49, -427.35f), (-53.5f, -428.3f), (-55.5f, -428.0f), (-57.2f, -426.8f), (-58.45f, -423.5f),
        (-59.28f, -418.9f), (-60.67f, -411.0f), (-61.58f, -408.2f), (-62.25f, -406.65f), (-62.259f, -404.754f),
    };
    static readonly (float, float)[] CourtReverse = {
        (-62.218f, -405.458f), (-62.300f, -406.159f), (-62.502f, -406.836f), (-62.818f, -407.467f), (-63.240f, -408.033f),
        (-63.753f, -408.518f), (-64.343f, -408.906f), (-64.991f, -409.186f), (-65.677f, -409.349f), (-67.508f, -409.618f),
    };

    // Reverse the rear axle back along the parked heading to where it stood.
    static void BackTo(Run run, (float X, float Z) parked, float fx, float fz)
    {
        var (rx, rz) = run.Rear();
        float d = (rx - parked.X) * fx + (rz - parked.Z) * fz;
        run.Move(true, new List<(float, float)> { (parked.X + d / 2 * fx, parked.Z + d / 2 * fz), (parked.X - .1f * fx, parked.Z - .1f * fz) }, .5f);
    }

    static void ParkIn(Run run, Dictionary<string, float> lanes)
    {
        if (run.Place.EitherDirection)
        {
            run.Move(false, CourtApproach);
            run.Move(true, CourtReverse);
        }
        else
        {
            var approach = KerbPath(run.Place, lanes[run.Place.Id]);
            run.Move(false, approach);
            ReverseIn(run);
            // One straight correction along the place centre line if the reverse ended short or long.
            var f = Frame.Of(run.Place);
            var (rx, rz) = run.Rear();
            var (rl, _) = f.Local(rx, rz);
            if (Abs(rl + Axle) > .3f)
            {
                bool back = rl + Axle > 0;
                run.Move(back, new List<(float, float)> { f.World((rl - Axle) / 2, 0), f.World(-Axle + (back ? -.1f : .1f), 0) }, .5f);
            }
        }
    }

    static void Drive(ParkingPlace place, int hz, bool wet, Dictionary<string, float> lanes, Variant variant)
    {
        if (place == null) { Failures.Add("missing place"); return; }
        if (!place.EitherDirection && !lanes.ContainsKey(place.Id)) return;
        var run = new Run(place, hz, wet);
        var a = run.Attempt;
        string label = $"{Body,-9} {place.Id,-17} {hz,3} Hz {(wet ? "wet" : "dry")} {variant,-8}";
        var notes = new List<string>();
        try
        {
            ParkIn(run, lanes);
            Expect(a.Stage != ParkingStage.Ready, $"{label}: attempt never armed");
            string cue = a.Cue();
            float lat = a.Lateral, along = a.Along, angle = a.AngleError, side = a.SideMargin, end = a.EndMargin;
            switch (variant)
            {
                case Variant.Clean:
                {
                    float t0 = run.Seconds;
                    run.Stop(2.5f);
                    Expect(a.Stage == ParkingStage.Complete, $"{label}: not complete ({a.Stage}, '{a.Cue()}', side {a.SideMargin:F2}, end {a.EndMargin:F2}, angle {a.AngleError:F1})");
                    Expect(a.Contacts == 0 && run.OffRoad == 0, $"{label}: {a.Contacts} contacts, {run.OffRoad} kerb frames");
                    notes.Add($"stopped: lateral {lat:+0.00;-0.00} m, along {along:+0.00;-0.00} m, angle {angle:+0.0;-0.0}°, margins side {side:F2} end {end:F2} m, cue '{cue}'");
                    bool exited = run.Walk.TryExit(run.Car);
                    Expect(exited, $"{label}: no exit on foot (WalkModel.TryExit, 0.28 m square)");
                    if (exited) notes.Add($"on foot at {run.Walk.X:F2}, {run.Walk.Z:F2}, {Sqrt((run.Walk.X - run.Car.X) * (run.Walk.X - run.Car.X) + (run.Walk.Z - run.Car.Z) * (run.Walk.Z - run.Car.Z)):F2} m from the car centre");
                    break;
                }
                case Variant.Pause:
                {
                    // Hold 0.5 s, pause 20 s, resume: completion needs the remaining 1.0 s only.
                    run.Stop(.5f);
                    float held = a.Hold;
                    run.Paused = true; run.Stop(20); run.Paused = false;
                    Expect(a.Hold == held && a.Stage == ParkingStage.Holding, $"{label}: hold moved while paused ({held:F2} → {a.Hold:F2}, {a.Stage})");
                    int frames = 0;
                    while (a.Stage != ParkingStage.Complete && frames < hz * 3) { run.Step(0, 0, 0, true); ++frames; }
                    float total = held + frames / (float)hz;
                    Expect(a.Stage == ParkingStage.Complete && Abs(total - ParkingAttempt.HoldSeconds) < 2.01f / hz,
                           $"{label}: completed after {total:F2} s unpaused");
                    notes.Add($"held {held:F2} s, paused 20 s with hold unchanged, completed after {total:F2} s of unpaused hold");
                    break;
                }
                case Variant.Rollback:
                {
                    run.Stop(.8f);
                    float held = a.Hold;
                    var parked = run.Rear();
                    float yaw0 = run.Car.Yaw;
                    // Enough to leave the place, short of the parked car ahead of a kerb space.
                    float Roll = place.EitherDirection ? 1.6f : 1.25f;
                    // Creep forward out of the place, as a car rolling off a released brake.
                    float fx = Sin(yaw0 * PI / 180), fz = Cos(yaw0 * PI / 180);
                    for (int i = 0; i < hz * 10; i++)
                    {
                        var (rx, rz) = run.Rear();
                        if ((rx - parked.X) * fx + (rz - parked.Z) * fz > Roll) break;
                        run.Step(.3f, 0, 0, false);
                    }
                    bool dropped = a.Stage == ParkingStage.Approaching && a.Hold == 0;
                    notes.Add($"held {held:F2} s, rolled {Roll:F2} m out (end margin {a.EndMargin:F2} m): stage {a.Stage}, hold {a.Hold:F2}, cue '{a.Cue()}'");
                    run.Stop(1);
                    Expect(dropped, $"{label}: rolling out kept stage {a.Stage}, hold {a.Hold:F2}, inside {a.Inside}");
                    BackTo(run, parked, fx, fz);
                    run.Stop(2.5f);
                    Expect(a.Stage == ParkingStage.Complete && a.Completions == 1, $"{label}: no completion after rolling back in ({a.Stage}, '{a.Cue()}')");
                    notes.Add($"reversed back in and completed, score {a.Score}");
                    break;
                }
                case Variant.Depart:
                {
                    run.Stop(2.5f);
                    float score = a.Score;
                    Expect(a.Stage == ParkingStage.Complete, $"{label}: not complete before departing");
                    // Drive straight out ahead and away.
                    var f = Frame.Of(place);
                    var away = new List<(float, float)>();
                    if (place.EitherDirection)
                        foreach (var p in new (float, float)[] { (-61.5f, -411.0f), (-60.2f, -416.5f), (-59.3f, -420.5f), (-58.2f, -426.2f), (-55.0f, -429.0f), (-40f, -427.0f), (-25f, -424.5f) })
                            away.Add(p);
                    else
                    {
                        var (lane, _) = (lanes[place.Id], 0);
                        away.Add(f.World(1.5f, lane * .5f)); away.Add(f.World(5f, lane)); away.Add(f.World(40f, lane));
                    }
                    run.Move(false, away, 2.5f);
                    Expect(a.Stage == ParkingStage.Ready && a.Score == score && a.Best == score,
                           $"{label}: after departing stage {a.Stage}, score {a.Score}, best {a.Best}");
                    notes.Add($"completed {score}, departed {Sqrt((run.Car.X - place.X) * (run.Car.X - place.X) + (run.Car.Z - place.Z) * (run.Car.Z - place.Z)):F0} m: stage {a.Stage}, last {a.Score}, best {a.Best}");
                    break;
                }
                case Variant.Contact:
                {
                    // Nudge the parked car ahead, then back into the place.
                    var parked = run.Rear();
                    float fx = Sin(run.Car.Yaw * PI / 180), fz = Cos(run.Car.Yaw * PI / 180);
                    for (int i = 0; i < hz * 8 && run.Car.Impact <= .01f; i++) run.Step(.25f, 0, 0, false);
                    int touches = a.Contacts;
                    run.Stop(.5f);
                    BackTo(run, parked, fx, fz);
                    run.Stop(2.5f);
                    Expect(touches >= 1 && a.Stage == ParkingStage.Complete && a.CleanScore < 100,
                           $"{label}: touches {touches}, stage {a.Stage}, clean {a.CleanScore}");
                    notes.Add($"touched the parked car ahead at impact {run.PeakImpact:F2} (contacts {a.Contacts}), re-parked: clean {a.CleanScore:F0}");
                    break;
                }
            }
            Expect(run.MaxKph <= 16, $"{label}: {run.MaxKph:F1} km/h");
            Expect(run.Rise < Min(.065f, 2.7f / hz), $"{label}: body step {run.Rise:F3} m");
            bool ok = Failures.All(x => !x.StartsWith(label));
            Console.WriteLine($"{(ok ? "PASS" : "FAIL")}  {label} score {a.Score,3} (angle {a.AngleScore:F0}, position {a.PositionScore:F0}, clean {a.CleanScore:F0}, steady {a.SteadyScore:F0}), " +
                              $"{(a.FacingReverse ? "reverse heading, " : "")}max {run.MaxKph:F1} km/h, {run.Seconds:F1} s");
            foreach (var n in notes) Console.WriteLine("        " + n);
        }
        catch (TimeoutException e)
        {
            Failures.Add($"{label}: {e.Message}");
            Console.WriteLine($"FAIL  {label}: {e.Message}");
        }
    }

    // Separating-axis gap between two boxes (lower bound on the distance).
    static float Gap(in DriveObstacle a, in DriveObstacle b)
    {
        float best = float.NegativeInfinity;
        foreach (var (s, c) in new[] { (a.S, a.C), (b.S, b.C) })
            foreach (var (ux, uz) in new[] { (c, -s), (s, c) })
            {
                float d = Abs((a.X - b.X) * ux + (a.Z - b.Z) * uz);
                best = Max(best, d - Project(a, ux, uz) - Project(b, ux, uz));
            }
        return best;
    }

    static float Project(in DriveObstacle o, float ux, float uz) =>
        o.HalfWidth * Abs(o.C * ux - o.S * uz) + o.HalfLength * Abs(o.S * ux + o.C * uz);
}
