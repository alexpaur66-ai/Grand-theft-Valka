using System;
using System.Globalization;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// End-to-end actor checks on the actual district. No renderer or test-only
// movement hooks. Only travel and recovery can reposition the GT.
static class Program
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
        public readonly StreetVehicles Vehicles = new StreetVehicles(new StreetTram(Track), Ground, Lanes);
        public readonly StreetLife Crowd = new StreetLife(People, Ground, Track);
        public readonly WalkModel Walk;
        public readonly bool[] Yielded;
        public Vector2 At => Pos(Walk.Body);
        public Vector2 Door { get; private set; }
        DriveObstacle parked;
        DriveObstacle[] walls;
        readonly DriveObstacle[] vehicles, people;
        int frames;

        public Street(int hz)
        {
            Hz = hz;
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

        // Observe the previous body, advance the walker against refreshed
        // vehicle boxes, then let residents react. Check each contact boundary.
        public void Tick(float axis, float yaw, bool sprint = false)
        {
            float dt = 1f/Hz;
            var old = Walk.Body;
            Vehicles.Step(Car, dt, old);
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
            for (int i = 0; i < Hz/2; ++i)
            {
                float dt = 1f/Hz;
                Vehicles.Step(Car, dt, Walk.Body);
                Car.Step(dt, 1, 0, 0, false);
                Crowd.Step(Car, dt, Walk.Body);
            }
            Check(Car.Speed > 0 && Car.Impact == 0 && Walk.Body.HalfLength == 0, "Could not drive away");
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

    static void Main()
    {
        foreach (int hz in new[] { 10, 60 })
        {
            Starts(hz);
            Zebra(hz, 5, 115, "Kováků");
            Zebra(hz, 4, 129, "Kroupova");
            Platform(hz, true);
            Platform(hz, false);
            Plaza(hz);
            SouthGardens(hz);
            Travel(hz);
        }
        // Duplicate poses between 120 Hz physics ticks used to make the
        // approaching driver release the brake and enter the zebra.
        Zebra(144, 5, 115, "Kováků");
        Zebra(240, 5, 115, "Kováků");
    }
}
