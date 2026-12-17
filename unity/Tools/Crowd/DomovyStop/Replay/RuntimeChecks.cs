using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;
using static System.MathF;

static class RuntimeChecks
{
    static readonly string Root = AppContext.BaseDirectory;
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Root+"Ground.bytes"));
    static readonly string Track = File.ReadAllText(Root+"Track.csv");
    static readonly string ReturnTrack = File.ReadAllText(Root+"ReturnTrack.csv");
    static readonly string Routes = File.ReadAllText(Root+"Promenades.csv");
    static readonly string Waiting = File.ReadAllText(Root+"DomovyStop.csv");
    static readonly Vector2 LaneA = new Vector2(-31.2f, -393.5f), LaneB = new Vector2(-28.6f, -411.5f);
    static readonly Vector2 Camera = new Vector2(-21, -399);
    static readonly DriveObstacle[] LocalWalls = Ground.Obstacles.Where(b =>
        Abs(b.X + 34) < 30 + b.HalfWidth + b.HalfLength && Abs(b.Z + 410) < 30 + b.HalfWidth+b.HalfLength).ToArray();

    static void Expect(bool pass, string message)
    {
        if (!pass) throw new InvalidOperationException(message);
    }

    static (DomovyWaiting,DriveModel) Start(bool crossover = false)
    {
        var car = new DriveModel();
        car.SetEnvironment(Ground.Sample);
        car.SetObstacles(Ground.Obstacles);
        car.Reset(Camera.X, Camera.Y, 0);
        if (crossover) Expect(car.TrySwitchVehicle(), "Cannot load crossover");
        var waiting = new DomovyWaiting(Waiting, Routes, Ground, Track, ReturnTrack);
        waiting.Street.Reset(car);
        waiting.Reset(car);
        return (waiting,car);
    }

    static void Step(DomovyWaiting group, DriveModel car, float dt, DriveObstacle body = default,
                     bool watchingExit = true, Vector2? observer = null)
    {
        group.Street.Step(car, dt, body, observer);
        group.Step(car, dt, body, observer, watchingExit);
    }

    static void PriorResidents()
    {
        var (group, car) = Start();
        car.Reset(0, 400, 0);
        var original = new StreetLife(Routes, Ground, Track, ReturnTrack);
        original.Reset(car);
        group.Street.Reset(car);
        group.Reset(car);
        Expect(group.Street.RouteCount == original.RouteCount && group.Street.Residents.Length == original.RouteCount + 3,
            "The waiting group changed the original row count");
        for (int frame = 0; frame < 3600; frame++)
        {
            original.Step(car, 1f/60);
            Step(group, car, 1f/60);
            for (int i = 0; i < original.RouteCount; i++)
            {
                var a = original.Residents[i];
                var b = group.Street.Residents[i];
                Expect(a.Position == b.Position && a.Facing == b.Facing && a.Beat == b.Beat && a.Visible == b.Visible,
                    "An existing resident changed offsite");
            }
        }
        Expect(group.Street.Clock == original.Clock, "Street clock changed");
        Console.WriteLine($"PASS {original.RouteCount} original actors exact offsite for 60 s");
    }

    static void Transfers()
    {
        foreach (int rate in new[] { 10, 30, 60, 144 })
        {
            var (group, car) = Start();
            var actors = group.People;
            int hidden = -1, leaves = 0, returns = 0;
            float closest = float.PositiveInfinity;
            for (int i = 0; i < 600*rate; i++)
            {
                bool watching = i < 130*rate || i >= 250*rate && i < 350*rate;
                Step(group, car, 1f/rate, watchingExit: watching);
                int nextHidden = -1;
                for (int a = 0; a < actors.Length; a++)
                {
                    var person = actors[a];
                    var box = group.Street.Boxes[group.Street.RouteCount+a];
                    Expect(person.Visible == (box.HalfWidth > 0), "Invisible waiting body can collide");
                    if (!person.Visible)
                    {
                        Expect(nextHidden < 0, "Two waiting places vacated simultaneously");
                        nextHidden = a;
                        continue;
                    }
                    Expect(person.Position == new Vector2(box.X, box.Z), "Waiting body and rig locations disagree");
                    Expect(Ground.Contains(box.X, box.Z), "Waiting actor left the district");
                    foreach (var wall in LocalWalls)
                        Expect(!DriveObstacle.Overlap(wall, box, -.01f), "Waiting route intersects a static district box");
                    for (int b = 0; b < group.Street.RouteCount; b++)
                    {
                        var neighbor = group.Street.Residents[b];
                        if (!neighbor.Visible) continue;
                        closest = Min(closest, Vector2.Distance(neighbor.Position, person.Position));
                    }
                }
                if (hidden != nextHidden)
                {
                    Expect(!watching, "An actor transferred while the E2 mouth was visible");
                    if (nextHidden >= 0)
                    {
                        Expect(Vector2.Distance(actors[nextHidden].Position, group.HidePoint) <= .02f,
                            "An actor left the pavement away from the stairwell");
                        leaves++;
                    }
                    else returns++;
                    hidden = nextHidden;
                }
            }
            Expect(leaves >= 2 && returns >= 2 && closest >= .51f,
                $"Waiting route did not circulate safely ({leaves}/{returns} transfers, closest {closest:F2} m)");
            Console.WriteLine($"PASS actual crowd at {rate} Hz, {leaves}/{returns} offscreen transfers, closest resident {closest:F2} m");
        }
    }

    // A car pulls close enough to make a person step away from the route while
    // the player still sees the pavement, with the metro stairwell out of view.
    static void YieldOnDeparture()
    {
        foreach (int rate in new[] { 30, 10, 60, 144 })
        {
            var (group, car) = Start(crossover: rate >= 60);
            var person = group.People[0];
            float step = 1f / rate;
            int stopped = -1;
            bool yielded = false, transferred = false;
            for (int i = 0; i < 210 * rate; i++)
            {
                if (stopped < 0 && person.Position.Y < -421.0f && person.Position.X < -40)
                {
                    stopped = i;
                    car.Reset(-36.05f, -418.08f, 90);
                }
                if (stopped >= 0 && i == stopped + 42*rate)
                    car.Reset(Camera.X, Camera.Y, 0);
                Step(group, car, step, watchingExit: false, observer: Camera);
                yielded |= person.Yielding;
                bool contact = group.Street.Boxes[group.Street.RouteCount].HalfWidth > 0;
                Expect(person.Visible == contact, "Contact lost before the waiting body");
                if (person.Visible) continue;
                float gap = Vector2.Distance(person.Position, group.HidePoint);
                Expect(i > stopped + 42*rate, $"Unexpected disappearance after {(i-stopped)*step:F2} s at {rate} Hz near {person.Position}");
                Expect(gap <= .02f, $"At {rate} Hz a yielding rider vanished {gap:F3} m from E2");
                transferred = true;
                break;
            }
            Expect(stopped > 0 && yielded && transferred, $"Missed delayed departure at {rate} Hz ({stopped}/{yielded}/{transferred})");
            Console.WriteLine($"PASS {rate} Hz, E2 transfer after yielding, with synchronized contact");
        }
    }

    static void Walking()
    {
        var (group, car) = Start();
        var walk = new WalkModel(Ground, residents: group.Street.Boxes, walkSteps: File.ReadAllText(Root+"WalkSteps.csv"));
        walk.Arrive(car, LaneA, 180);
        var first = group.People[0];
        bool yielding = false;
        void To(Vector2 target, float stop, int frames)
        {
            for (int i = 0; i < frames; i++)
            {
                var delta = target-new Vector2(walk.X,walk.Z);
                if (delta.Length() <= stop) break;
                walk.Step(1f/60, .8f, 0, false, Atan2(delta.X, delta.Y)*180/PI-walk.Yaw, 0);
                Step(group, car, 1f/60, walk.Body);
                yielding |= first.Yielding;
                foreach (var person in group.People)
                    if (person.Visible)
                        Expect(!DriveObstacle.Overlap(walk.Body, person.Contact, -.01f), "Player overlaps a drawn waiting body");
            }
        }
        To(first.Start, .45f, 620);
        Expect(yielding, "A waiting actor did not react to an approaching player");
        To(LaneB, .16f, 960);
        Expect(Vector2.Distance(new Vector2(walk.X,walk.Z),LaneB) < .2f, "Player could not pass the waiting group");
        Console.WriteLine("PASS WalkModel approaches, gets a sidestep and passes along the E2 footway");
    }

    static void Cars()
    {
        foreach (bool crossover in new[] { false, true })
        {
            var (group, car) = Start(crossover);
            var actor = group.People[0];
            float x = actor.Start.X, z = actor.Start.Y;
            car.Reset(-14.5f, -414, 0);
            for (int i = 0; i < 400; i++)
            {
                car.Step(1f/60, .65f, 0, 0, false, true);
                Step(group,car,1f/60);
                Expect(!car.TouchedObstacle && group.People.All(p => p.Visible && p.Position == p.Start),
                    "Normal roadway traffic disturbed the group");
            }
            Expect(car.Z > -395, $"The normal roadway pass fell short at {car.Z:F2}");
            car.Reset(x+11, z, -90);
            bool gaveWay = false;
            for (int i = 0; i < 480; i++)
            {
                car.Step(1f/60, car.X > x-1.25f ? .76f : 0, car.X > x-1.25f ? 0 : .6f, 0, false, true);
                Step(group, car, 1f/60);
                gaveWay |= actor.Yielding;
                var body = new DriveObstacle(car.X, car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, car.Yaw);
                foreach (var person in group.People)
                    if (person.Visible)
                        Expect(!DriveObstacle.Overlap(body, person.Contact, -.01f), "Visible waiting body overlaps player vehicle");
            }
            Expect(gaveWay && car.X < x + 4,
                $"Vehicle did not reach the group or trigger its reaction (x={car.X:F2}, z={car.Z:F2}, yielded={gaveWay})");
            // Teleports use the same clipped-body fallback as an ordinary resident.
            car.Reset(x,z,-90);
            group.Street.Reset(car);
            group.Reset(car);
            Expect(!actor.Visible && group.Street.Boxes[group.Street.RouteCount].HalfWidth == 0,
                "Reset inside a parked body left an actor's contact enabled");
            car.Reset(Camera.X,Camera.Y,0);
            for (int i=0; i<180; i++) Step(group,car,1f/60);
            Expect(actor.Visible, "Waiting body did not recover after vehicle moved away");
            Console.WriteLine($"PASS {(crossover ? "crossover" : "GT")} normal roadway, off-pavement approach, avoidance and overlapping reset");
        }
    }

    static void Animation()
    {
        var (group, car) = Start();
        var pose = new Stride();
        var street = group.Street;
        var gait = new PavementGait(street.Residents.Length);
        var attention = new CrowdAttention(street.Residents.Length, new SightLine(Ground.Obstacles));
        var subjects = new CrowdAttention.Subject[street.Residents.Length];
        float wetness = 0, shift = 0, look = 0, umbrella = 0, geometry = 0;
        bool reacted = false, startled = false;
        for (int i=0; i<60*26; i++)
        {
            Step(group, car, 1f/60);
            wetness = Umbrellas.Advance(wetness, 1, 1f/60);
            CrowdAttention.Capture(street, subjects);
            var first = subjects[street.RouteCount];
            var incoming = new CrowdAttention.Stimulus
            {
                OnFoot = i >= 120, InCar = i < 120, Horn = i == 60, CarSpeed = 0,
                Player = first.Eye + new Vector3(1.7f,0,.3f)
            };
            attention.Observe(subjects, incoming, 1f/60);
            reacted |= attention.Active(street.RouteCount);
            startled |= attention.Startle(street.RouteCount) > 0;
            for (int j = 0; j < group.People.Length; j++)
            {
                var actor = group.People[j];
                shift = Max(shift, Abs(actor.WaitingWeight));
                look = Max(look, Abs(actor.WaitingLook));
                float deployment = Umbrellas.Deploy(actor, wetness);
                umbrella = Max(umbrella, deployment);
                pose.Solve(street, actor, Umbrellas.Arm(deployment), Umbrellas.Open(deployment));
                gait.Apply(pose, street, street.RouteCount+j, 1f/60);
                attention.Apply(pose, street.RouteCount+j);
                geometry = Max(geometry, pose.UmbrellaOpen);
                Expect(float.IsFinite(pose.Joints[1].Point.Y), "Broken actor pose");
            }
        }
        Expect(wetness == 1 && shift > .95f && look > .40f && umbrella > .98f && geometry > .98f &&
            reacted && startled, $"Missing shift, look, reaction or real umbrella ({shift:F2}, {look:F2}, {umbrella:F2}, {geometry:F2}, {reacted}, {startled})");
        var outdoorUmbrellas = group.People.Where(a => Umbrellas.Deploy(a, wetness) > .98f).ToArray();
        Expect(outdoorUmbrellas.Length == 2 && Umbrellas.Palette(outdoorUmbrellas[0]) != Umbrellas.Palette(outdoorUmbrellas[1]),
            "The wet group should show its two distinct umbrellas");
        var before = group.People.Select(a=>(a.Position, a.Facing, a.Walk, a.WaitingWeight, a.WaitingLook)).ToArray();
        for (int i=0; i<240; i++)
        {
            group.Step(car, 0, new DriveObstacle(group.People[0].Start.X, group.People[0].Start.Y, .28f,.28f,0));
            wetness = Umbrellas.Advance(wetness, 0, 0);
        }
        Expect(wetness == 1 && before.SequenceEqual(group.People.Select(a=>(a.Position, a.Facing, a.Walk, a.WaitingWeight, a.WaitingLook))),
            "Pause changed rain or group pose");
        street.Reset(car);
        group.Reset(car);
        Expect(group.People.All(a => a.Position == a.Start && a.WaitingWeight == 0 && a.WaitingLook == 0),
            "Reset did not restore the original waiting poses");
        Console.WriteLine("PASS shared umbrellas, idle shift/look, attention, pause and reset");

        var steady = Stopwatch.StartNew();
        for (int i=0; i<1000; i++) Step(group,car,1f/60);
        steady.Restart();
        long start = GC.GetAllocatedBytesForCurrentThread();
        for (int i=0; i<36000; i++)
            group.Step(car,1f/60,hideInView:false);
        long bytes = GC.GetAllocatedBytesForCurrentThread()-start;
        steady.Stop();
        Expect(bytes == 0, "Waiting group allocated in the simulation loop");
        Console.WriteLine($"PASS shipping group step {1e6*steady.Elapsed.TotalSeconds/36000:F2} µs, {bytes} B over 36,000 steps");
    }

    internal static void Run()
    {
        PriorResidents();
        YieldOnDeparture();
        Transfers();
        Walking();
        Cars();
        Animation();
    }
}
