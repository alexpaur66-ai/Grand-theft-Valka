using System;
using System.Globalization;
using System.IO;
using System.Numerics;
using PragueDrive;
using PragueDrive.Signals;
using static System.MathF;

// End-to-end actor checks on the actual district. No renderer or test-only
// movement hooks. Only travel and recovery can reposition the GT.
static partial class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));
    static readonly string Steps = File.ReadAllText(Data("WalkSteps.csv"));
    static readonly string Track = File.ReadAllText(Data("Track.csv"));
    static readonly string Lanes = File.ReadAllText(Data("Lanes.csv"));
    static readonly string People = File.ReadAllText(Data("Promenades.csv"));

    static float Yaw(Vector2 f) => Atan2(f.X,f.Y)*(180/PI);
    static Vector2 Pos(DriveObstacle b) => new Vector2(b.X, b.Z);
    static Vector2 Right(Vector2 f) => new Vector2(f.Y, -f.X);

    static bool Overlap(in DriveObstacle a, in DriveObstacle b)
    {
        if (a.HalfWidth <= 0 || b.HalfWidth <= 0) return false;
        float x = a.X-b.X, z = a.Z-b.Z;
        float c = Abs(a.C*b.C + a.S*b.S), s = Abs(a.C*b.S - a.S*b.C);
        return Abs(x*a.C - z*a.S) < a.HalfWidth + b.HalfWidth*c + b.HalfLength*s
            && Abs(x*a.S + z*a.C) < a.HalfLength + b.HalfLength*c + b.HalfWidth*s
            && Abs(x*b.C - z*b.S) < b.HalfWidth + a.HalfWidth*c + a.HalfLength*s
            && Abs(x*b.S + z*b.C) < b.HalfLength + a.HalfLength*c + a.HalfWidth*s;
    }

    static (Vector2 at, Vector2 f) Crossing(int lane, int station)
    {
        int road = -1, index = 0;
        Vector2 a = default, b = default;
        foreach (string row in Lanes.Split('\n', StringSplitOptions.RemoveEmptyEntries))
        {
            if (row[0] == '@') { ++road; index = 0; continue; }
            if (road != lane) continue;
            string[] parts = row.Split(',');
            var p = new Vector2(float.Parse(parts[0], CultureInfo.InvariantCulture),
                                float.Parse(parts[1], CultureInfo.InvariantCulture));
            if (Math.Abs(index-station) <= 3)
                Check(parts[4].Trim() == "1", "Expected all seven marked crossing samples");
            if (index == station-3) a = p;
            if (index == station) b = p;
            if (index == station+3) return (b, Vector2.Normalize(p-a));
            ++index;
        }
        throw new Exception("Missing crossing");
    }

    static void Check(bool condition, string message)
    {
        if (!condition) throw new Exception(message);
    }

    sealed class Street
    {
        public readonly int Hz;
        public readonly DriveModel Car = new DriveModel();
        public readonly StreetVehicles Vehicles;
        readonly SignalController signals = new SignalController(AndelJunction.Plan());
        readonly JunctionOccupancy occupancy;
        public readonly StreetLife Crowd;
        public readonly WalkModel Walk;
        public readonly bool[] Yielded;
        public Vector2 At => Pos(Walk.Body);
        public Vector2 Door { get; private set; }
        DriveObstacle parked;
        DriveObstacle[] walls;
        readonly DriveObstacle[] vehicles, people;
        int frames;

        public Street(int hz, bool returnService = false)
        {
            Hz = hz;
            string returnTrack = returnService ? File.ReadAllText(Data("ReturnTrack.csv")) : null;
            var returnTram = returnService ? new StreetTram(returnTrack, returnService: true) : null;
            Vehicles = new StreetVehicles(new StreetTram(Track), Ground, Lanes, returnTram);
            Crowd = new StreetLife(People, Ground, Track, returnTrack);
            occupancy = new JunctionOccupancy(signals.Plan, 2);
            signals.Clearance = occupancy;
            signals.Start();
            Vehicles.Signals(signals, occupancy);
            Car.SetEnvironment(Ground.Sample);
            Car.SetObstacles(Ground.Obstacles);
            Car.SetMovingObstacles(Vehicles.Boxes);
            vehicles = Vehicles.Boxes;
            people = Crowd.Boxes;
            Walk = new WalkModel(Ground, vehicles, people, walkSteps: Steps);
            Yielded = new bool[Crowd.Residents.Length];
        }

        public void Reset(FreeDriveMap.Place p) => Reset(new Vector2(p.X, p.Z), p.Yaw);

        public void Reset(Vector2 p, float yaw)
        {
            Walk.Reset();
            Car.Reset(p.X, p.Y, yaw);
            signals.Reset();
            occupancy.Clear();
            signals.Start();
            Vehicles.MakeRoom(Car);
            Crowd.Reset(Car);
            parked = new DriveObstacle(Car.X, Car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, Car.Yaw);
            walls = Array.FindAll(Ground.Obstacles, b => Vector2.Distance(Pos(b), p) <
                40 + b.HalfLength + b.HalfWidth);
            Check(!Walk.Active && Walk.Body.HalfWidth == 0 && Walk.Distance == 0 && Crowd.Clock == 0,
                "Stale actor on reset");
            Check(ReferenceEquals(vehicles, Vehicles.Boxes) && ReferenceEquals(people, Crowd.Boxes),
                "Lost live obstacle buffers on reset");
            foreach (var b in walls) Check(!Overlap(in parked, in b), "Invalid GT placement");
            foreach (var b in Vehicles.Boxes) Check(!Overlap(in parked, in b), "Vehicle did not make room");
        }

        public void Exit()
        {
            parked = new DriveObstacle(Car.X, Car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, Car.Yaw);
            Check(Walk.TryExit(Car) && Walk.CanEnter, "Unable to leave and return");
            Door = At;
            Verify();
        }

        void Verify()
        {
            var body = Walk.Body;
            Check(Walk.Active && Walk.CarDistance < 38 && !Overlap(in body, in parked), "GT overlap or outside check radius");
            Check(Car.X == parked.X && Car.Z == parked.Z && Car.Speed == 0, "GT moved on foot");
            foreach (var b in walls) Check(!Overlap(in body, in b), "Walker hit wall");
            foreach (var b in Vehicles.Boxes) Check(!Overlap(in body, in b), "Walker entered vehicle");
            for (int i = 0; i < Crowd.Residents.Length; ++i)
            {
                var person = Crowd.Residents[i];
                var b = Crowd.Boxes[i];
                Check(person.Visible == (b.HalfWidth > 0) && person.Visible == (b.HalfLength > 0),
                    "Invisible resident left a collision box");
                if (!person.Visible)
                {
                    if (person.DistanceSquared <= 120*120)
                        throw new Exception($"Hidden {i} at {person.Position} near {At}, parked {Pos(parked)}");
                    continue;
                }
                var occupied = person.Position;
                if (person.Seated)
                    occupied += .435f*new Vector2(MathF.Sin(person.Facing), MathF.Cos(person.Facing));
                Check(Pos(b) == occupied && !Overlap(in body, in b) && !Overlap(in parked, in b),
                    "Resident hit walker or GT");
                foreach (var other in vehicles)
                    Check(!Overlap(in b, in other), "Resident in moving vehicle");
                for (int j=0; j<i; ++j)
                    if (Overlap(in b, in people[j])) throw new Exception($"Residents {i} and {j} overlapping");
                if (person.Yielding) Yielded[i] = true;
            }
        }

        public void StepVehicles(float dt, DriveObstacle walker)
        {
            signals.Step(dt);
            Vehicles.Step(Car, dt, walker);
        }

        // Observe the previous body, advance the walker against refreshed
        // vehicle boxes, then let residents react. Check each contact boundary.
        public void Tick(float axis, float yaw, bool sprint = false)
        {
            float dt = 1f/Hz;
            var old = Walk.Body;
            StepVehicles(dt, old);
            foreach (var b in Vehicles.Boxes)
                Check(!Overlap(in old, in b) && !Overlap(in parked, in b), "Vehicle entered walker or GT");
            Walk.Step(dt, axis, 0, sprint, yaw-Walk.Yaw, 0);
            foreach (var b in Crowd.Boxes) Check(!Overlap(Walk.Body, in b), "Walker entered resident");
            Crowd.Step(Car, dt, Walk.Body);
            Verify();
            ++frames;
        }

        public void Wait(float seconds)
        {
            for (int i=0; i<seconds*Hz; ++i) Tick(0, Walk.Yaw);
        }

        // Aim the camera and walk forward. The model handles acceleration,
        // slope contact, stopping and any obstruction on the way.
        public void Go(Vector2 target, bool sprint = false, string name = "target")
        {
            for (int i=0; i<8*Hz; ++i)
            {
                Vector2 delta = target - At;
                float d = delta.Length();
                if (d < .12f) { Wait(.24f); return; }
                Tick(Min(1, d*1.5f), Yaw(delta), sprint);
            }
            throw new Exception($"Blocked path to {name} {target} at {At}, {frames} frames at {Hz} Hz");
        }

        public void Return()
        {
            Check(Walk.TryEnter() && !Walk.Active, $"Cannot enter GT from {At}, door {Door}");
            for (int i = 0; i < Hz/2; ++i) DriveFrame(1, 0);
            Check(Car.Speed > 0 && Car.Impact == 0 && Walk.Body.HalfLength == 0, "Could not drive away");
        }

        void DriveFrame(float gas, float brake, bool hold = false, bool manoeuvre = false)
        {
            float dt = 1f/Hz;
            StepVehicles(dt, Walk.Body);
            Car.Step(dt, gas, brake, 0, hold, manoeuvre);
            Crowd.Step(Car, dt, Walk.Body);
        }

        public void DriveToCurb(Vector2 target, float yaw)
        {
            float angle = yaw * PI / 180;
            var forward = new Vector2(Sin(angle), Cos(angle));
            Reset(target - 10*forward, yaw);
            Vector2 Position() => new(Car.X, Car.Z);
            float remaining = Vector2.Dot(target - Position(), forward);
            for (int i = 0; i < 12*Hz && remaining > .15f; ++i)
            {
                float speed = Math.Clamp(remaining * 1.25f, .5f, 3f);
                float effort = 2.5f * (speed - Car.Speed) + .48f;
                DriveFrame(Math.Clamp(effort / 5.7f, 0, 1), Math.Clamp(-effort / 9.6f, 0, 1), manoeuvre: true);
                Check(Car.Impact == 0 && Car.SurfaceWeight(DriveSurfaceKind.Asphalt) +
                    Car.SurfaceWeight(DriveSurfaceKind.Cobble) >= .999f, $"Curb approach left the road at {Position()}");
                remaining = Vector2.Dot(target - Position(), forward);
            }
            for (int i = 0; i < Hz/2; ++i) DriveFrame(0, 0, hold: true);
            Check(Car.BodySpeed <= WalkModel.MaxExitSpeed && Vector2.Distance(Position(), target) < .25f,
                $"Could not park near {target} at {Hz} Hz, stopped at {Position()}");
        }
    }

    static void Starts(int hz)
    {
        var scene = new Street(hz);
        Check(Map.Starts.Count == 6, "Missing a starting position");
        foreach (var p in Map.Starts)
        {
            scene.Reset(p);
            scene.Exit();
            Vector2 away = scene.At - new Vector2(p.X,p.Z);
            for (int i = 0; i < hz*3 && scene.Walk.Surface != DriveSurfaceKind.Sidewalk; ++i)
                scene.Tick(1, Yaw(away), true);
            Check(scene.Walk.Surface == DriveSurfaceKind.Sidewalk, "No sidewalk at " + p.Name);
            scene.Wait(1);
            Check(!scene.Walk.TryEnter(), "Entered GT remotely");
            scene.Go(scene.Door);
            scene.Return();
        }
        Console.WriteLine($"PASS  Six starts at {hz} Hz");
    }

    static void Zebra(int hz, int lane, int station, string name)
    {
        var scene = new Street(hz);
        var (p, f) = Crossing(lane, station);
        Vector2 side = Right(f);
        var traffic = scene.Vehicles.Traffic;
        scene.Reset(p - 2.75f*side - 6*f, Yaw(f));
        scene.Exit();
        Vector2 near = p-5*side, far = p+2.9f*side;
        scene.Go(near);
        Check(scene.Walk.Surface == DriveSurfaceKind.Sidewalk, "First kerb");
        scene.Go(p);
        for (int i=0; i<hz*15 && traffic.Speed(lane)>0; ++i) scene.Tick(0, scene.Walk.Yaw);
        scene.Wait(.5f);
        float hold = Vector2.Dot(p-Pos(traffic.Boxes[lane]), f);
        // The entire bumper must stop before the marked seven metres.
        var box = traffic.Boxes[lane];
        float nose = hold - box.HalfLength*Abs(f.X*box.S + f.Y*box.C)
                           - box.HalfWidth*Abs(f.X*box.C - f.Y*box.S);
        Check(box.HalfWidth > 0 && traffic.Speed(lane) == 0 && traffic.Braking(lane) && nose >= 3.5f && nose < 8,
            $"{name} at {hz} Hz, bumper {nose:F2} m from crossing centre");
        scene.Go(far);
        Check(scene.Walk.Surface == DriveSurfaceKind.Sidewalk, "Other kerb");
        scene.Wait(4);
        Check(traffic.Boxes[lane].HalfWidth > 0 && traffic.Speed(lane) > 0 &&
            Vector2.Dot(Pos(traffic.Boxes[lane]) - p, f) > 4, "Did not pass");
        scene.Go(near);
        scene.Go(scene.Door);
        scene.Return();
        Console.WriteLine($"PASS  {name} at {hz} Hz, stopped {nose:F2} m from centre and passed");
    }

    static void Platform(int hz, bool ahead)
    {
        var scene = new Street(hz);
        var tram = scene.Vehicles.Tram;
        var coach = tram.Boxes[0];
        Vector2 f = new Vector2(coach.S, coach.C), side = Right(f);
        Vector2 at = Pos(coach) + f*(ahead ? 10 : 0);
        scene.Reset(at-side*3.65f, Yaw(-f));
        scene.Exit();
        float start = tram.Station;
        if (ahead)
        {
            scene.Go(at, true);
            scene.Wait(3);
            Check(tram.Speed == 0 && tram.Doors == 0 && tram.Braking &&
                tram.Station > start+1 && tram.Station < start+4, "Tram failed to hold");
            scene.Go(at+side*2.35f);
            Check(scene.Walk.Surface == DriveSurfaceKind.Sidewalk, "Tram stop kerb");
        }
        else
        {
            for (int i=0; i<hz; ++i) scene.Tick(1, Yaw(side), true);
            float gap = Vector2.Dot(at-scene.At,side);
            Check(gap > 1.5f && gap < 1.75f && tram.Station > start+1, "Crossed moving tram");
            scene.Go(scene.Door);
        }
        bool opened = false;
        for (int i=0; i<hz*20; ++i)
        {
            scene.Tick(0, scene.Walk.Yaw);
            opened |= tram.Doors > .9f;
            if (Vector2.Dot(Pos(tram.Boxes[0])-at, f)>9) break;
        }
        Check(opened && Vector2.Dot(Pos(tram.Boxes[0])-at,f)>9, "Tram did not leave");
        if (!ahead) scene.Go(at+side*3.5f);
        scene.Go(scene.Door);
        scene.Return();
        string test = ahead ? "Tram yields then serves platform" : "Crossing blocked until tram departs";
        Console.WriteLine($"PASS  {test} at {hz} Hz");
    }

    static void Plaza(int hz)
    {
        var scene = new Street(hz);
        scene.Reset(Map.Starts[0]);
        scene.Exit();
        Vector2 corner = new Vector2(-42,-.8f);
        Vector2 plaza = new Vector2(-42,8.35f);
        scene.Go(corner);
        scene.Go(plaza);
        int visible = Array.FindAll(scene.Crowd.Residents, p => p.Visible).Length;
        Check(visible >= 15, "Expected a busy Anděl pavement");
        scene.Go(new Vector2(-31,8.35f));
        scene.Go(plaza, true);
        scene.Go(corner);
        scene.Go(scene.Door);
        scene.Return();
        int count = Array.FindAll(scene.Yielded,b=>b).Length;
        Check(count >= 2, "Residents failed to yield on the round trip");
        Console.WriteLine($"PASS  Anděl at {hz} Hz, {visible} visible and {count} gave way");
    }

    // SouthGardens/passable.json on Na Konvářce. Approach both gates at
    // an angle to clear their open leaves. Walk the bank past the washing line.
    static void SouthGardens(int hz)
    {
        var scene = new Street(hz);
        scene.Reset(new Vector2(7.016f,-2044.101f), -31.183f);
        scene.Exit();
        var iron = new Vector2(3.531f,-2035.207f);
        var kerb = new Vector2(10.102f,-2045.858f);
        var foot = new Vector2(3.611f,-2049.786f);
        var landing = new Vector2(-3.176f,-2053.894f);
        var arch = new Vector2(9.412f,-2074.662f);
        var bank = (landing+arch)/2;

        void Door(Vector2 target, float level, string name)
        {
            scene.Go(target, name: name);
            Check(Abs(scene.Walk.GroundY-level) < .001f && scene.Walk.Surface == DriveSurfaceKind.Sidewalk,
                $"Missed {name} landing at {scene.At}, height {scene.Walk.GroundY} at {hz} Hz");
        }

        void EighthTread()
        {
            scene.Go(new Vector2(-.237f,-2052.115f), name: "W1 tread 8");
            Check(Abs(scene.Walk.GroundY-55.333666f) < .001f,
                $"Missed W1 tread at {scene.At}, height {scene.Walk.GroundY} at {hz} Hz");
        }

        scene.Go(scene.Door + new Vector2(-1.76f,2.91f)); // around the nose
        scene.Go(iron);
        scene.Go(new Vector2(7.161f,-2031.415f), name: "E3 garden");
        scene.Go(iron, name: "E3 pavement");
        scene.Go((iron+kerb)/2);
        scene.Go(kerb);
        scene.Go(foot, name: "W1 foot");
        EighthTread();
        scene.Go(landing, name: "W1 landing");
        Door(new Vector2(-9.107f,-2055.262f), 58.455f, "W1 front door");
        scene.Go(landing, name: "W1 landing");
        scene.Go(bank);
        scene.Go(arch);
        var garden = new Vector2(5.357f,-2078.466f);
        scene.Go(garden, name: "W3 garden");
        Door(new Vector2(3.219f,-2081.386f), 59.695f, "W3 front door");
        scene.Go(garden, name: "W3 garden");
        scene.Go(arch, name: "W3 approach");
        scene.Go(bank);
        scene.Go(landing, name: "W1 landing");
        EighthTread();
        scene.Go(foot, name: "W1 foot");
        scene.Go(new Vector2(7.217f,-2047.603f));
        scene.Go(scene.Door);
        scene.Return();
        Console.WriteLine($"PASS  Na Konvářce gates, bank stair and both front doors at {hz} Hz");
    }

    static FlatVisit LoadFlats() => new(File.ReadAllText(Data("HillPlan.csv")),
        File.ReadAllText(Data("CityPlan.csv")));

    static void WalkThroughFlat(Street scene, FlatVisit visit, bool hillside)
    {
        var plan = hillside ? visit.Hill : visit.City;
        var outside = scene.Walk;
        var landing = scene.At;
        float pavement = outside.GroundY;
        float dt = 1f/scene.Hz;
        var car = scene.Car;
        var parked = (car.X, car.Z, car.Yaw, car.BodyHeight);
        Check(outside.Surface == DriveSurfaceKind.Sidewalk && Abs(pavement-plan.ApproachY) < .02f,
            $"Missed {plan.Name} entrance at {scene.At}, Y={pavement}");
        var wrongHeight = new WalkModel((_, _) => new DriveSurface(pavement+.35f), Array.Empty<DriveObstacle>());
        wrongHeight.Arrive(car, landing, outside.Yaw);
        Check(!visit.Enter(wrongHeight, car), "Accepted the flat entrance at the wrong height");
        outside.Step(dt, 0, 0, false, 25, 16);
        Check(visit.AtDoor(outside) == plan && visit.Enter(outside, car), "Apartment did not open");

        var inside = plan.Walker;
        var rack = new WallPrintRack<object>(_ => { });
        var latest = new object();
        var order = new object();
        string slot = hillside ? "hill.sofa" : "city.hall";
        void PreviewOrder()
        {
            Check(visit.Near("print"), $"{plan.Name} photo frame is out of reach");
            Check(rack.FrameLatest(slot, latest, 960, 720), "Could not frame latest photo");
            Check(rack.Offer(order, 960, 720, PrintOrigin.ShopPrint), "Could not offer a shop print");
            rack.Begin(slot);
            Tick(0, inside.Yaw);
            Check(rack.Choosing && rack.Candidate == order, "Preview did not stay active in reach of the mount");
        }
        void CheckWalkAway()
        {
            Check(!visit.Near("print") && !rack.Choosing && rack.Candidate == null && rack.Hung(slot) == latest,
                $"Walking away did not restore the framed photo in {plan.Name}");
        }
        Vector2 At() => new(inside.X, inside.Z);
        float HeadingError(float heading) => Abs(IEEERemainder(inside.Yaw-heading, 360));
        void Height(float level) =>
            Check(Abs(inside.GroundY-level) < .001f, $"{plan.Name} expected Y={level}, got {inside.GroundY}");
        void Tick(float axis, float heading)
        {
            scene.Tick(0, outside.Yaw); // Keep the outside landing reserved while actors move.
            inside.Step(dt, axis, 0, false, heading-inside.Yaw, 0);
            if (rack.Choosing) rack.Step(visit.Near("print"));
        }
        void Go(float x, float depth, float level)
        {
            var target = plan.At(x, depth);
            for (int i = 0; i < 4*scene.Hz && Vector2.Distance(target, At()) > .045f; ++i)
            {
                var delta = target - At();
                Tick(Min(1, delta.Length()*3), Yaw(delta));
            }
            for (int i = 0; i < scene.Hz/4; ++i) Tick(0, inside.Yaw);
            Check(Vector2.Distance(target, At()) < .065f, $"Blocked inside {plan.Name} near {x}, {depth}, {Vector2.Distance(target, At())} m short");
            Height(level);
        }

        Check(visit.Inside == plan && inside.Active && At() == plan.Arrival &&
              inside.Speed == 0 && inside.Distance == 0 && HeadingError(plan.ArrivalYaw) < .001f &&
              outside.Pitch == 0 && Abs(IEEERemainder(outside.Yaw-plan.Yaw-180, 360)) < .001f,
              "Wrong apartment arrival or exterior orientation");
        Check(!visit.Enter(outside, car) && !outside.TryEnter() && !inside.TryEnter(),
            "Accepted a nested flat visit or remote GT entry");
        inside.Step(dt, 0, 0, false, 90, -15);
        Check(HeadingError(plan.ArrivalYaw+90) < .001f && At() == plan.Arrival && inside.Pitch == -15,
            "Turning in an apartment moved the walker or lost look input");

        Height(hillside ? 59.720f : 4.427961f);
        Check(!plan.OnRug(inside.X, inside.Z), "The foyer is not carpeted");
        if (hillside)
        {
            for (int i = 0; i < 4; ++i)
            {
                Go(0, 1.1085f+.289f*i, 59.872f+.152f*i);
                Check(!visit.Near("music"), "Reached the record player through the stair wall");
            }
            Go(0, 2.9f, 60.480f);
            Check(!visit.CanLeave, "Could leave the hill apartment from the top of the stairs");
            Go(-1.605f, 2.814f, plan.FloorY);
            Go(-1.896f, 1.92f, plan.FloorY);
            Check(visit.Near("music"), "Record player is out of reach");
            Go(-2.949f, 1.819f, plan.FloorY);
            Go(-3.207f, 1.048f, plan.FloorY);
            Check(visit.Near("lamp"), "Reading lamp is out of reach");
            Go(-2.949f, 1.819f, plan.FloorY);
            Go(-1.896f, 1.92f, plan.FloorY);
            Go(-1.56f, 2.921f, plan.FloorY);
            Go(-1.558f, 4.441f, plan.FloorY);
            Go(-2.572f, 4.441f, plan.FloorY);
            Go(-2.572f, 6.415f, plan.FloorY);
            Go(-2.572f, 4.441f, plan.FloorY);
            Go(-3.401f, 4.44f, plan.FloorY);
            Go(-3.401f, 3.732f, plan.FloorY);
            Check(plan.OnRug(inside.X, inside.Z), "No rug by the garden sofa");
            PreviewOrder();
            Go(-3.401f, 4.44f, plan.FloorY);
            Go(-1.558f, 4.441f, plan.FloorY);
            CheckWalkAway();
            Go(-.067f, 4.468f, plan.FloorY);
            Go(-.067f, 6.32f, plan.FloorY);
            Go(0, 2.92f, plan.FloorY);
            for (int i = 3; i >= 0; --i) Go(0, 1.1085f+.289f*i, 59.872f+.152f*i);
            Go(0, .77f, 59.720f);
        }
        else
        {
            Go(2.67f, 7.2f, 4.427961f);
            Check(!visit.CanLeave, "Could leave the city apartment away from its exit");
            Go(1.647f, 6.794f, plan.FloorY);
            PreviewOrder();
            Go(1.373f, 4.4f, plan.FloorY);
            CheckWalkAway();
            Go(-.524f, 4.416f, plan.FloorY);
            Check(!plan.OnRug(inside.X, inside.Z), "The city rug covers the hall");
            var carpet = plan.At(-1.61f, 3.73f);
            Check(plan.OnRug(carpet.X, carpet.Y), "No rug by the city sofa");
            Go(-.53f, 5.997f, plan.FloorY);
            Go(-.964f, 7.318f, plan.FloorY);
            Check(visit.Near("music"), "Bedroom radio is out of reach");
            Go(-.53f, 5.997f, plan.FloorY);
            Go(-.524f, 4.416f, plan.FloorY);
            Go(.169f, 3.984f, plan.FloorY);
            Go(.17f, 1.754f, plan.FloorY);
            Go(-1.63f, 1.62f, plan.FloorY);
            Check(visit.Near("lamp"), "Desk lamp is out of reach");
            Go(.02f, .941f, plan.FloorY);
            Go(.183f, 3.9f, plan.FloorY);
            Go(1.51f, 4.373f, plan.FloorY);
            Go(1.905f, 6.103f, plan.FloorY);
            Go(2.67f, 8.08f, 4.427961f);
        }

        // Walking into the closed exit stays inside. Only the explicit exit releases the visit.
        float exitHeading = plan.Yaw + (hillside ? 180 : 0);
        for (int i = 0; i < scene.Hz; ++i) Tick(1, exitHeading);
        float depth = Vector2.Dot(plan.Door-At(), plan.Outward);
        Check(visit.Inside == plan && visit.CanLeave && depth > .25f && depth < 8.75f,
            "Walker slipped through the apartment exit or lost its exit prompt");
        Check(scene.At == landing && outside.GroundY == pavement && outside.Active &&
              (car.X, car.Z, car.Yaw, car.BodyHeight) == parked && car.Speed == 0,
              "Moved the reserved landing or parked GT during an apartment visit");
        visit.Reset();
        Check(visit.Inside == null && !visit.CanLeave && !inside.Active &&
              inside.Body.HalfWidth == 0 && inside.Distance == 0 &&
              scene.At == landing && visit.AtDoor(outside) == plan, "Leaving left stale apartment state");
        Check(visit.Enter(outside, car) && At() == plan.Arrival && inside.Pitch == 0,
            "Re-entry reused the previous interior pose");
        visit.Reset();
        Console.WriteLine($"PASS  {plan.Name} apartment enter, cancel print by walking away, exit and reset at {scene.Hz} Hz");
    }

    static Vector2[] HillApproach()
    {
        var route = File.ReadAllLines(Data("BankRoute.csv"));
        var points = new Vector2[route.Length - 1];
        points[0] = new(14.60f, -2069.40f);
        // Keep the kerb crossing. Join the bank stairs at the foot and aim
        // along their centres through W3's arch to the existing red door.
        for (int i = 2; i < route.Length; ++i)
        {
            var fields = route[i].Split(',');
            points[i-1] = new(float.Parse(fields[1], CultureInfo.InvariantCulture),
                              float.Parse(fields[2], CultureInfo.InvariantCulture));
        }
        return points;
    }

    static void FlatApproach(int hz, bool hillside)
    {
        var scene = new Street(hz);
        var visit = LoadFlats();
        var plan = hillside ? visit.Hill : visit.City;
        Vector2 curb = hillside ? new(21.80f,-2068.60f) : new(-18.70f,5.75f);
        scene.DriveToCurb(curb, hillside ? -31 : 82.75f);
        Check(!visit.Enter(scene.Walk, scene.Car), "Entered a flat while still driving");
        scene.Exit();
        Check(!visit.Enter(scene.Walk, scene.Car), "Entered a flat from the kerb");
        // At Anděl the GT's left door already opens onto the north pavement.
        Vector2[] approach = hillside ? HillApproach() : new Vector2[] { new(-18.10f,9.20f), new(-16.75f,13.50f) };
        foreach (var target in approach) scene.Go(target);
        scene.Go(plan.At(0, hillside ? -.68f : -.65f), name: plan.Name + " street door");
        WalkThroughFlat(scene, visit, hillside);
        if (hillside)
        {
            for (int i = approach.Length-1; i >= 0; --i) scene.Go(approach[i]);
        }
        else
        {
            scene.Go(new(-19.1f,14.4f), name: "north pavement return");
            scene.Go(approach[0]);
        }
        scene.Go(scene.Door);
        scene.Return();
        Console.WriteLine($"PASS  {plan.Name} curb drive, street door and return to the GT at {hz} Hz");
    }

    static void Travel(int hz)
    {
        var scene = new Street(hz);
        scene.Reset(Map.Starts[0]);
        scene.Exit();
        for (int i = 0; i < hz/2; ++i) scene.Tick(1, scene.Walk.Yaw);
        Check(scene.Walk.Distance > .5f, "Travel fixture needs a moving walker");
        const int lane = 2;
        var traffic = scene.Vehicles.Traffic;
        // Land on an occupied road, then recover to the mapped route.
        // Both resets happen on foot, with the original live buffers.
        var vehicle = traffic.Boxes[lane];
        scene.Reset(Pos(vehicle), Yaw(new Vector2(vehicle.S, vehicle.C)));
        scene.Exit();
        scene.Wait(4);
        var slot = scene.Vehicles.Boxes[scene.Vehicles.Tram.Boxes.Length + lane];
        Check(slot.HalfWidth == 0 && slot.HalfLength == 0 && traffic.Speed(lane) == 0, "Slot stayed active");
        var p = Map.Recover(scene.Car.X, scene.Car.Z, scene.Car.Yaw);
        scene.Reset(p);
        scene.Exit();
        scene.Wait(.2f);
        scene.Return();
        Console.WriteLine($"PASS  Recovery at {hz} Hz");
    }

    static void Benches()
    {
        var seats = new StreetSeats(File.ReadAllText(Data("Benches.csv")));
        Check(seats.All.Length >= 20, "Lost the public seats");
        foreach (int hz in new[] { 10, 60, 144 })
        {
            var street = new Street(hz);
            street.Reset(Map.Starts[0]);
            var p = street.Walk;
            Check(!seats.Sit(p) && p.TryExit(street.Car), "Sitting while driving");
            int tested = 0;
            foreach (var spot in seats.All)
            {
                string name = spot.Id + " at " + hz + " Hz";
                Check(p.TryLanding(spot.Feet, spot.Ground, spot.Facing - 105), "Blocked stand point " + name);
                Check(seats.Near(p).Id == spot.Id && seats.Sit(p), "Unreachable bench " + name);
                var parked = street.At;
                var first = seats.Eye;
                seats.Step(p, 0, 100, -20);
                Check(seats.Eye == first && seats.Resting, "Seat shifted in pause");
                for (int i = 0; i < hz; i++)
                {
                    float dt = 1f / hz;
                    street.StepVehicles(dt, p.Body);
                    street.Crowd.Step(street.Car, dt, p.Body);
                    seats.Step(p, dt, 0, 0);
                    Check(street.At == parked && p.Speed == 0, "Seat slid " + name);
                }
                Check(Abs(seats.Eye.Y - spot.Slat - .81f) < .001f && seats.Id == spot.Id &&
                    Abs(IEEERemainder(p.Yaw - spot.Facing, 360)) < .003f, "Bench pose " + name);
                seats.Step(p, .1f, 27, -10);
                Check(Abs(IEEERemainder(p.Yaw - spot.Facing - 27, 360)) < .003f && Abs(p.Pitch + 10) < .01f,
                    "Unable to look while seated");
                foreach (var pin in seats.Featured)
                    Check(seats.Reached(pin.name, p) == (pin.id == spot.Id), "Wrong bench arrival " + name);
                var tramBox = street.Vehicles.Boxes[0];
                street.Vehicles.Boxes[0] = p.Body;
                Check(!seats.Rise(p) && seats.Resting && street.At == parked, "Rose into traffic " + name);
                street.Vehicles.Boxes[0] = tramBox;
                Check(!seats.Sit(p) && seats.Rise(p) && Abs(p.Pitch + 10) < .01f, "No way up " + name);
                for (int i = 0; i < hz; i++) seats.Step(p, 1f / hz, 0, 0);
                Check(!seats.Active && street.At == parked && p.Active && Abs(p.EyeY - seats.Eye.Y) < .001f,
                    "Bad landing " + name);
                tested++;
            }
            var block = street.Vehicles.Boxes[0];
            street.Vehicles.Boxes[0] = p.Body;
            Check(seats.Near(p).Id == null && !seats.Sit(p), "Sat through a live obstacle");
            street.Vehicles.Boxes[0] = block;
            Check(!p.TryLanding(new Vector2(street.Car.X, street.Car.Z), street.Car.BodyHeight, 0),
                "Landed in parked GT");
            Check(!p.TryLanding(new Vector2(float.NaN, 0), 0, 0) && !p.TryLanding(Vector2.Zero, float.NaN, 0),
                "Invalid transfer accepted");
            Check(p.Active && !p.TryExit(street.Car), "Stale actor");
            Console.WriteLine($"PASS  {tested} public seats, blocked transfer, paused eye, view and stand at {hz} Hz");
        }
    }

    static void Main(string[] args)
    {
        if (Array.IndexOf(args, "--return") >= 0)
        {
            TramRoundTrip(60, false, withReturn: true);
            ReturnService(60);
            TrafficAtReturn();
            return;
        }
        TramPlatforms();
        TramRoundTrip(30, false);
        TramRoundTrip(60, true);
        TramRoundTrip(144, true);
        TramRoundTrip(30, false, withReturn: true);
        TramRoundTrip(60, false, withReturn: true);
        TramRoundTrip(144, true, withReturn: true);
        ReturnService(10);
        ReturnService(60);
        ReturnService(144);
        TrafficAtReturn();
        Benches();
        foreach (int hz in new[] { 10, 60 })
        {
            Starts(hz);
            Zebra(hz, 5, 115, "Kováků");
            Zebra(hz, 4, 129, "Kroupova");
            Platform(hz, true);
            Platform(hz, false);
            Plaza(hz);
            SouthGardens(hz);
            FlatApproach(hz, true);
            FlatApproach(hz, false);
            Travel(hz);
        }
        // Duplicate poses between 120 Hz physics ticks used to make the
        // approaching driver release the brake and enter the zebra.
        Zebra(144, 5, 115, "Kováků");
        Zebra(240, 5, 115, "Kováků");
    }
}
