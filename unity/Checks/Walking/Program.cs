using System;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;

static partial class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));
    static readonly string Steps = File.ReadAllText(Data("WalkSteps.csv"));
    static readonly string Track = File.ReadAllText(Data("Track.csv"));
    static readonly string Lanes = File.ReadAllText(Data("Lanes.csv"));

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    static DriveSurface Flat(float x, float z) => new DriveSurface(0);
    static Vector2 Position(WalkModel walk) => new Vector2(walk.X, walk.Z);
    static DriveModel Car(float x = 0, float z = 0, float yaw = 0)
    {
        var gt = new DriveModel();
        gt.Reset(x, z, yaw);
        return gt;
    }

    static void Move(WalkModel walk, int frames, float forward, float right = 0, bool sprint = false, int hz = 60)
    {
        for (int i = 0; i < frames; ++i)
            walk.Step(1f/hz, forward, right, sprint, 0, 0);
    }

    // Static overlap check independent of the swept movement calculation.
    static bool Hits(DriveObstacle person, in DriveObstacle b)
    {
        if (b.HalfWidth <= 0 || b.HalfLength <= 0) return false;
        float dx = person.X-b.X, dz = person.Z-b.Z;
        float r = person.HalfWidth, c = Abs(b.C), s = Abs(b.S);
        return Abs(dx) < r + c*b.HalfWidth + s*b.HalfLength &&
               Abs(dz) < r + s*b.HalfWidth + c*b.HalfLength &&
               Abs(dx*b.C - dz*b.S) < b.HalfWidth + (c+s)*r &&
               Abs(dx*b.S + dz*b.C) < b.HalfLength + (c+s)*r;
    }

    static void Starts()
    {
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        var vehicles = new StreetVehicles(new StreetTram(Track), Ground, Lanes);
        var walk = new WalkModel(Ground, vehicles.Boxes, walkSteps: Steps);
        Check(Map.Starts.Count == 6, "Wrong number of starts");
        foreach (var p in Map.Starts)
        {
            gt.Reset(p.X,p.Z,p.Yaw);
            vehicles.MakeRoom(gt);
            Check(walk.TryExit(gt) && walk.CanEnter, $"Blocked door at {p.Name}");
            Check(Abs(walk.Yaw-gt.Yaw) < .001f && walk.Pitch == 0, "Unexpected initial view");
            Check(walk.Body.HalfWidth == .28f && walk.Body.HalfLength == .28f && walk.Body.C == 1,
                "Walker clearance differs from vehicle observer");
            float yaw = gt.Yaw*PI/180;
            float away = Sign((walk.X-p.X)*Cos(yaw) - (walk.Z-p.Z)*Sin(yaw));
            bool sidewalk = false;
            for (int i = 0; i < 90; ++i)
            {
                Move(walk, 1, 0, away, true);
                var ground = Ground.Sample(walk.X,walk.Z);
                Check(ground.Height == walk.GroundY && ground.Kind == walk.Surface &&
                    Abs(walk.EyeY - walk.GroundY - 1.65f) < .23f,
                    $"Lost ground at {p.Name}");
                foreach (var box in Ground.Obstacles)
                    Check(!Hits(walk.Body, in box), "Walker overlapped street geometry");
                foreach (var box in vehicles.Boxes)
                    Check(!Hits(walk.Body, in box), "Walker overlapped a vehicle");
                if (ground.Kind == DriveSurfaceKind.Sidewalk) { sidewalk = true; break; }
            }
            Check(sidewalk && walk.Distance > 1 && !walk.TryEnter(), $"No accessible sidewalk at {p.Name}");
            for (int i = 0; i < 180 && !walk.CanEnter; ++i) Move(walk, 1, 0, -away);
            Check(walk.TryEnter() && !walk.Active && walk.Body.HalfWidth == 0, $"Failed return at {p.Name}");
            Check(gt.X == p.X && gt.Z == p.Z && gt.Speed == 0, "Parked GT moved");
            Check(walk.Distance == 0 && walk.Speed == 0, "Old footsteps carried over");
        }
        Console.WriteLine("PASS  Six mapped starts, clear doors, sidewalk access and return");
    }

    static void Arcades()
    {
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        gt.SetObstacles(Ground.Obstacles);
        var walk = new WalkModel(Ground, walkSteps: Steps);

        void Row(Vector2 a, Vector2 b, float depth, float[] doors, float[] posts)
        {
            Vector2 t = Vector2.Normalize(b - a), n = new Vector2(t.Y, -t.X);
            float heading = Atan2(t.X, t.Y) * 180/PI;
            void Park(float u)
            {
                walk.Reset();
                Vector2 p = a + t*u + n*4;
                gt.Reset(p.X, p.Y, heading);
                Check(walk.TryExit(gt), $"Cannot exit at {p}");
            }
            foreach (float u in doors)
            {
                Park(u);
                Move(walk, 205, 0, -1);
                float gap = Vector2.Dot(Position(walk)-a, n) + depth;
                Check(walk.Surface == DriveSurfaceKind.Sidewalk && gap > .36f && gap < .44f,
                      $"Wrong shop clearance at {a}, u={u}: {gap}");
                for (int i = 0; i < 180 && !walk.CanEnter; ++i) Move(walk, 1, 0, 1);
                Check(walk.TryEnter(), "Cannot return from shop");
                gt.Reset(gt.X, gt.Z, heading-90);
                for (int i = 0; i < 240; ++i) gt.Step(1f/60, 1, 0, 0, false, true);
                for (int i = 0; i < 20; ++i) gt.Step(1f/60, 0, 0, 0, true);
                gap = Vector2.Dot(new Vector2(gt.X, gt.Z)-a, n) + depth - DriveModel.HalfLength;
                Check(Abs(gap-.09f) < .01f && walk.TryExit(gt) && walk.TryEnter(),
                      $"Cannot park by shop at {a}, u={u}");
            }
            foreach (float u in posts)
            {
                Park(u);
                Move(walk, 150, 0, -1);
                Vector2 p = Position(walk), c = a + t*u - n*.31f, half = new Vector2(walk.Body.HalfWidth);
                float gap = Vector2.Distance(c, Vector2.Clamp(c, p-half, p+half));
                Check(gap > .289f && gap < .315f, $"Column missed at {c}");
            }
            if (posts.Length > 1)
            {
                Park(1.3f);
                Move(walk, 120, 0, -1);
                Move(walk, 12, 0);
                Move(walk, 1100, 1);
                Check(Vector2.Dot(Position(walk)-a,t) > 31.9f && Vector2.Dot(Position(walk)-a,n) < -.8f,
                      "Cannot walk behind the Nádražní columns");
                Move(walk, 12, 0);
                Move(walk, 1100, -1);
                Move(walk, 12, 0);
                Check(Abs(Vector2.Dot(Position(walk)-a,t)-1.3f) < .1f, "Blocked on return through colonnade");
            }
        }
        // Ground-floor edges 32, 21 and 25 in Tools/Architecture/andel-bays.json.
        Row(new(-4.637f,-14.903f), new(-31.903f,-19.499f), 2, new[]{1.43f}, new[]{4.6f});
        Row(new(7.268f,-72.54f), new(1.124f,-36.349f), 1.6f, new[]{4.8f,12.274f,18.5f,26.6f},
            new[]{2.5f,8.9f,15.3f,21.7f,28.1f});
        Row(new(1.316f,-31.371f), new(1.508f,-24.094f), 1.6f, new[]{5.92f}, new[]{3.6f});
        var sight = new SightLine(Ground.Obstacles);
        Check(sight.Fraction(.46f,-17.55f,.46f,-17.55f) == 0, "Missing bakery corner column");
        Check(sight.Fraction(20,-85.65f,14,-85.65f) < .5f, "E6 scenery must remain closed");
        Console.WriteLine("PASS  Anděl recesses, walk behind columns, parking and return");
    }

    static void Doors()
    {
        var gt = Car();
        var left = new DriveObstacle(-1.02f,0,.01f,2,0);
        var right = new DriveObstacle(1.62f,0,.16f,.16f,0);
        var walk = new WalkModel(Flat, new[] { left, right });
        Check(!walk.TryExit(gt) && !walk.Active && !walk.CanEnter, "Blocked both sides");
        var pocket = new[] {
            new DriveObstacle(-1.65f,.55f,.65f,.02f,0), new DriveObstacle(-1.65f,-.55f,.65f,.02f,0),
            new DriveObstacle(-2.2f,0,.02f,.60f,0), right
        };
        Check(!new WalkModel(Flat, pocket).TryExit(gt), "Exited into a closed pocket");
        var people = new DriveObstacle[1];
        var moving = new DriveObstacle[1];
        walk = new WalkModel(Flat, new[] { left }, moving, people);
        people[0] = right;
        Check(!walk.TryExit(gt), "Exited through a person");
        people[0] = default;
        Check(walk.TryExit(gt) && walk.X > 0 && !walk.TryExit(gt), "Passenger door fallback failed");
        moving[0] = new DriveObstacle(1.05f,0,.01f,2,0);
        Check(!Hits(walk.Body, moving[0]) && !walk.TryEnter() && walk.Active, "Entered through barrier");
        moving[0] = default;
        Check(walk.TryEnter() && !walk.TryEnter(), "Door state did not reset");
        gt.Step(.25f,1,0,0,false);
        Check(!walk.TryExit(gt), "Exited a moving GT");
        gt.Reset(0,0);
        walk = new WalkModel(Flat, Array.Empty<DriveObstacle>());
        Check(walk.TryExit(gt) && walk.X < 0, "Driver door preference");
        Move(walk, 120, 0, 1, true);
        Check(walk.X <= -DriveModel.HalfWidth-.28f && walk.CanEnter, "Walked into the GT");
        Move(walk, 60, 1, 0, true);
        Check(!walk.TryEnter() && walk.CarDistance > 3, "Entered remotely");
        walk.Reset();
        Check(!walk.Active && walk.Speed == 0 && walk.Body.HalfLength == 0, "Recovery kept walker");
        Check(walk.TryExit(gt), "Exit after reset failed");
        gt.Reset(0,0,90);
        Check(!walk.TryEnter(), "Returned through a rotated GT");
        gt.Reset(12,0);
        Check(!walk.TryEnter(), "Returned to a relocated GT");
        Console.WriteLine("PASS  Stationary GT, alternate door, disabled slots and obstructed passages");
    }

    static void Contacts()
    {
        var gt = Car();
        foreach (var barrier in new[] {
            new DriveObstacle(-1.635f,3,.012f,.004f,23),
            new DriveObstacle(-1.635f,5,.88f,1.95f,0),
            new DriveObstacle(-1.635f,3,5,.01f,0) })
        {
            var walk = new WalkModel(Flat, new[] { barrier });
            Check(walk.TryExit(gt), "Door blocked by distant obstacle");
            Move(walk, 10, 1, 0, true, 4);
            Check(!Hits(walk.Body, in barrier) && walk.Z > 2 && walk.Z < 3, "Passed through street furniture");
            Move(walk, 40, -1);
            Check(walk.Z < 2, "Could not back away from contact");
        }

        // Repeated glancing contact exposes float drift at the far end
        // of the district. Check sustained sliding and the release as well.
        for (int angle = -40; angle <= 40; angle += 2)
        {
            var wall = new DriveObstacle(-1.635f,-2095,10,.005f,angle);
            var slide = new WalkModel(Flat, new[] { wall });
            Check(slide.TryExit(Car(0,-2100)), "Slide setup");
            for (int i = 0; i < 180; ++i)
            {
                Move(slide, 1, 1, 0, true);
                Check(!Hits(slide.Body, in wall), "Clipped an angled wall");
            }
            Check(Abs(angle) < 10 || Abs(slide.X+1.635f) > .85f, "Could not slide along wall");
            float z = slide.Z;
            Move(slide, 90, -1, 0, true);
            Check(slide.Z < z-2, "Trapped after extended wall contact");
        }
        Console.WriteLine("PASS  Thin post, parked car, straight and angled walls, contact release");
    }

    static void Terrain()
    {
        DriveSurface Step(float x, float z) => new DriveSurface(.15f*z + (z >= 2 ? .14f : 0) + (z >= 6 ? .6f : 0));
        var walk = new WalkModel(Step, Array.Empty<DriveObstacle>());
        Check(walk.TryExit(Car()), "Curb setup");
        float largest = 0;
        for (int i = 0; i < 180; ++i)
        {
            float eye = walk.EyeY;
            Move(walk, 1, 1, 0, true);
            largest = Max(largest, Abs(walk.EyeY-eye));
        }
        Check(walk.Z > 5 && walk.Z < 6 && largest < .05f, "Curb or step limit failed");
        Check(Abs(walk.EyeY - walk.GroundY - 1.65f) < .001f, "Eye did not settle");
        Move(walk, 70, -1, 0, true);
        Check(walk.Z < 2 && walk.Z > 0, "Could not descend curb");

        foreach (int sign in new[] { 1,-1 })
        {
            var steep = new WalkModel((x,z) => new DriveSurface(sign*Max(0,z-2)), Array.Empty<DriveObstacle>());
            Check(steep.TryExit(Car()), "Grade setup");
            Move(steep, 240, .5f);
            Check(steep.Z > 1.5f && steep.Z < 2.2f, "Traversed impossible grade");
        }
        var drop = new WalkModel((x,z) => new DriveSurface(Abs(x) > 1.2f ? -.85f : 0), Array.Empty<DriveObstacle>());
        Check(!drop.TryExit(Car()), "Exited over a drop");
        Console.WriteLine($"PASS  Curb on 15% grade, eye step {largest*1000:F1} mm/frame at 60 Hz, steep slopes and drops");
    }

    static void EdgeRecovery()
    {
        float north = FreeDriveMap.North;
        Check(!FreeDriveMap.NeedsRecovery(0, north - 10, onFoot: false) &&
               FreeDriveMap.NeedsRecovery(0, north - 9.9f, onFoot: false) &&
              !FreeDriveMap.NeedsRecovery(0, north - 2, onFoot: true),
              "Wrong automatic recovery buffer");
        foreach (bool onFoot in new[] { false, true })
        {
            Check(FreeDriveMap.NeedsRecovery(0, north + .1f, onFoot) &&
                  FreeDriveMap.NeedsRecovery(float.NaN, 0, onFoot) &&
                  FreeDriveMap.NeedsRecovery(0, float.PositiveInfinity, onFoot),
                  "Invalid player position did not request recovery");
        }
        var start = Map.Recover(float.NaN, float.PositiveInfinity, 0);
        Check(start.Station == Map.Starts[0].Station, "Invalid GT position did not recover to Anděl");

        var gt = Car(0, north - 14);
        var walk = new WalkModel(Flat, Array.Empty<DriveObstacle>());
        Check(walk.TryExit(gt), "Edge setup");
        Move(walk, 240, 1, 0, true);
        float edge = FreeDriveMap.EdgeDistance(walk.X, walk.Z);
        Check(edge >= 2 && edge <= 2.05f && walk.Active &&
              !FreeDriveMap.NeedsRecovery(walk.X, walk.Z, walk.Active), "Walker could not stay at the edge");
        walk.Step(1f/60, 0, 0, false, 180, 0);
        for (int frame = 0; frame < 240 && !walk.CanEnter; ++frame)
            Move(walk, 1, 1, 0, true);
        Check(walk.TryEnter() && gt.X == 0 && gt.Z == north - 14 && gt.Yaw == 0 && gt.BodySpeed == 0,
              "Walker could not turn back to the parked GT");
        Console.WriteLine("PASS  Driving recovery buffer, invalid positions and walking back from the district edge");
    }

    static void Controls()
    {
        float distance = 0;
        foreach (int hz in new[] { 20,60,144 })
        {
            var walk = new WalkModel(Flat, Array.Empty<DriveObstacle>());
            Check(walk.TryExit(Car()), "Movement setup");
            Vector2 start = Position(walk);
            Move(walk, hz, 1, 0, false, hz);
            Check(walk.Speed > 1.6f && walk.Speed < 1.7f && walk.EyeY == 1.65f, "Walk speed or head bob");
            Move(walk, hz, 1, -1, true, hz);
            Check(Abs(walk.Speed-4.6f) < .01f, "Diagonal sprint boost");
            Move(walk, hz, 0, 0, false, hz);
            Check(walk.Speed == 0, "Did not come to rest");
            float d = Vector2.Distance(start, Position(walk));
            Check(distance == 0 || Abs(d-distance) < .001f, "Frame dependent movement");
            distance = d;
            walk.Step(.1f, 0, 0, false, 450, -140);
            Check(walk.Yaw == 90 && walk.Pitch == -82 && walk.Body.C == 1, "Mouse yaw, pitch or body rotation");
            float x = walk.X;
            Move(walk, hz, 1, 0, false, hz);
            Check(walk.X > x+1.4f, "Movement ignored view direction");
        }
        var first = new WalkModel(Flat, Array.Empty<DriveObstacle>());
        Check(first.TryExit(Car()), "Resume setup");
        first.Step(0, 1, 1, true, 90, 90);
        Check(first.Yaw == 0 && first.Distance == 0, "Paused input changed state");
        first.Step(7, 1, 0, true, 0, 0);
        Check(first.Distance < .4f, "Unbounded catch-up after stall");
        Console.WriteLine("PASS  First-person controls, walking, sprint and stop at 20/60/144 Hz");
    }

    static void Tram()
    {
        var tram = new StreetTram(Track);
        var side = tram.Boxes[0];
        var gt = Car(side.X + 4.25f*side.C + 2*side.S, side.Z - 4.25f*side.S + 2*side.C,
                     Atan2(side.S,side.C)*(180/PI));
        var walk = new WalkModel(Flat, Array.Empty<DriveObstacle>(), tram.Boxes);
        Check(walk.TryExit(gt), "Tram setup");
        float station = tram.Station;
        for (int i = 0; i < 90; ++i)
        {
            tram.Step(gt, 1f/60);
            Move(walk, 1, 0, -1, true);
            foreach (var b in tram.Boxes)
                Check(!Hits(walk.Body, in b), "Clipped tram while crossing");
        }
        float gap = (walk.X-tram.X)*tram.Boxes[0].C - (walk.Z-tram.Z)*tram.Boxes[0].S;
        Check(tram.Station > station+1 && gap > 1.54f && gap < 1.8f, "Crossed a moving tram");
        Console.WriteLine("PASS  Moving tram prevents crossing");
    }

    static void Parked()
    {
        var walk = new WalkModel(Flat, Array.Empty<DriveObstacle>());
        var gt = Car();
        gt.SetEnvironment(Flat);
        gt.SetObstacles(Array.Empty<DriveObstacle>());
        // A handbrake stop after reversing should neither keep reverse lights
        // illuminated nor roll the GT when the player gets back in.
        for (int i = 0; i < 90; ++i) gt.Step(1f/60, 0, 1, 0, false);
        Check(gt.Reversing && !walk.TryExit(gt), "Reverse speed not respected");
        for (int i = 0; i < 90; ++i) gt.Step(1f/60, 0, 0, 0, true);
        float x = gt.X, z = gt.Z, spin = gt.WheelRollAngle(2);
        Check(gt.Reversing && gt.Braking && walk.TryExit(gt), "Could not park after reversing");
        Check(!gt.Reversing && !gt.Braking && gt.Rpm == 900 && gt.BodySpeed == 0 &&
              gt.Throttle == 0 && gt.WheelRollAngle(2) == spin, "Park did not settle car");
        Check(walk.TryEnter(), "Driver could not return");
        gt.Step(.1f, 0, 0, 0, false);
        Check(gt.X == x && gt.Z == z && gt.Gear == 1, "Uncommanded motion on re-entry");
        Console.WriteLine("PASS  Reverse, park, quiet idle and stationary re-entry");
    }

    // W1, South Gardens. Match the rendered treads and two landing tops
    // independently of the CSV, in metres along the centreline from the foot.
    // On the lidar-fitted street grade the first tread is 1.08 m higher than
    // on the earlier ground (13 treads from 54.173553 m in 0.1657304 m risers).
    // The run keeps 10 treads of 0.5 m, so the risers shrink to 0.112 m.
    const int Treads = 10;
    const float FirstTop = 55.256299f, Rise = .1123514f;

    static void GardenStairs()
    {
        const float yaw = -121.18316f;
        var foot = new Vector2(2.230799f, -2050.6212f);
        var up = new Vector2(Sin(yaw*PI/180), Cos(yaw*PI/180));
        var left = new Vector2(-up.Y, up.X);
        var start = foot - up*5.3f;
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        gt.SetObstacles(Ground.Obstacles);
        var walk = new WalkModel(Ground, walkSteps: Steps);
        float Along() => Vector2.Dot(Position(walk)-foot, up);
        float Across() => Vector2.Dot(Position(walk)-foot, left);
        void Begin()
        {
            walk.Reset();
            gt.Reset(start.X, start.Y, yaw+90);
            Check(walk.TryExit(gt), "Cannot leave GT below W1");
        }

        foreach (bool sprint in new[] { false, true })
        {
            Begin();
            foreach (int side in new[] { -1, 1 })
            {
                int seen = 0;
                for (int i = 0; i < 500 && (side < 0 ? Along() < 6.1f : !walk.CanEnter); ++i)
                {
                    float eye = walk.EyeY;
                    Move(walk, 1, 0, side, sprint);
                    Check(Abs(walk.EyeY-eye) < (sprint ? .07f : .05f), "Abrupt eye movement on W1");
                    float d = Along();
                    if (d < .005f || d > 5.895f) continue;
                    float index = d < 5 ? d*Treads/5 : Treads + (d-5)/.45f;
                    if (Abs(index-Round(index)) < .01f) continue;
                    int step = (int)index;
                    float top = FirstTop + step*Rise;
                    Check(Abs(walk.GroundY-top) < .001f && walk.Surface == DriveSurfaceKind.Sidewalk,
                          $"Missed W1 tread {step+1} at {d} m");
                    seen |= 1 << step;
                }
                Check(seen == (1 << (Treads+2))-1, "Incomplete stair crossing");
                if (side > 0) break;
                Move(walk, 60, 0);
                Check(Along() > 6 && Abs(walk.GroundY-56.795f) < .001f && walk.Surface == DriveSurfaceKind.Sidewalk,
                      "Cannot continue from the upper landing onto the garden steps");
            }
            Check(walk.TryEnter(), "Cannot return from W1");
        }

        // Try both walls, then the open landing where the left drop is
        // too tall to step off but the right bank is within reach.
        foreach (int side in new[] { -1, 1 })
        foreach (bool landing in new[] { false, true })
        {
            Begin();
            for (int i = 0; i < 400 && Along() < (landing ? 5.41f : 2.4f); ++i)
                Move(walk, 1, 0, -1);
            Move(walk, 30, 0);
            Move(walk, 45, side);
            float offset = -side*Across();
            if (!landing) Check(offset > .09f && offset < .11f, "Missed W1 retaining wall");
            else if (side < 0) Check(offset > .49f && offset < .502f, "Stepped off a high landing edge");
            else Check(offset > .9f, "Cannot leave landing on the low side");
        }
        Console.WriteLine("PASS  W1 stair ascent, landing, descent, retaining walls and side drops");
    }

    // Na Konvářce. Follow the game's paths through gaps listed in Konvarce/passable.json.
    // Street lines and building footprints © OpenStreetMap contributors, ODbL 1.0.
    // Stations locate the GT on the road. Slanted paths meet the garden edge
    // at a different station. The targets are closed thresholds or a wall.
    static void Hillside()
    {
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        gt.SetObstacles(Ground.Obstacles);
        var walk = new WalkModel(Ground, walkSteps: Steps);

        void Visit(float station, Vector2 target, bool path)
        {
            var p = Map.At(station);
            float yaw = Atan2(target.X-p.X, target.Y-p.Z) * 180/PI;
            gt.Reset(p.X, p.Z, yaw+90); // left door faces the path
            Check(walk.TryExit(gt), $"Cannot leave GT at {station}");
            for (int i = 0; i < 15*60; ++i)
            {
                Move(walk, 1, 0, -1);
                if (path && walk.Distance > 2.5f)
                    Check(walk.Surface == DriveSurfaceKind.Sidewalk, $"Left path at {Position(walk)}");
            }
            float gap = Vector2.Distance(Position(walk), target);
            Check(gap > .2f && gap < 1 && walk.Speed < .1f, $"Missed boundary at {target}");
            for (int i = 0; i < 15*60 && !walk.CanEnter; ++i) Move(walk, 1, 0, 1);
            Check(walk.TryEnter(), $"Cannot return from {target}");
        }

        Visit(2222.6f, new(-6.43f, -1877.24f), true); // left gate at 2220 m
        Visit(2346.2f, new(-81.32f, -1904.68f), true); // right gate on the bank
        Visit(2180.7f, new(36.23f, -1874.32f), false); // stone wall beside the drive

        void Approach(Vector2 start, Vector2 end)
        {
            var d = Vector2.Normalize(end-start);
            gt.Reset(start.X, start.Y, Atan2(d.X, d.Y) * 180/PI);
            float remaining = Vector2.Distance(start, end);
            for (int i = 0; i < 4*60; ++i)
            {
                bool brake = remaining < DriveModel.HalfLength + 2.5f;
                gt.Step(1f/60, brake ? 0 : 1, 0, 0, brake, true);
                Check(gt.Impact == 0 && gt.SurfaceWeight(DriveSurfaceKind.Grass) == 0,
                      $"Obstructed driveway at {gt.X}, {gt.Z}");
                remaining = Vector2.Dot(end-new Vector2(gt.X, gt.Z), d);
            }
            float gap = remaining - DriveModel.HalfLength;
            Check(gt.Speed == 0 && gap > .2f && gap < 2, $"Missed parking point at {end}");
        }

        Approach(new(46.46f, -1865.54f), new(46.07f, -1876.26f)); // service drive at 2169 m
        // At 2236 m pass one metre left of the garage centreline, between a pole and the new pier.
        Approach(new(-16.22f, -1852.28f), new(-18.85f, -1859.31f));
        Console.WriteLine("PASS  Na Konvářce gates, stone wall, service drive and garage approach");
    }

    // E1 and E2 stairheads, Tools/Smichov/DomovyEdge/sources.json.
    // Pavements 141693320 and 141693321 © OpenStreetMap contributors (ODbL).
    static void MetroWalk()
    {
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        gt.SetObstacles(Ground.Obstacles);
        var walk = new WalkModel(Ground, walkSteps: Steps);
        gt.Reset(-51, -428.9f, 78);
        Check(walk.TryExit(gt), "Cannot leave GT at Za Ženskými domovy");

        void WalkTo(Vector2 target, bool paved = true)
        {
            for (int i = 0; i < 20*60; ++i)
            {
                var d = target - Position(walk);
                if (d.Length() < .1f) return;
                walk.Step(1f/60, 1, 0, false, Atan2(d.X, d.Y)*180/PI - walk.Yaw, 0);
                if (paved && walk.Surface != DriveSurfaceKind.Sidewalk)
                    throw new Exception($"Walk to {target} hit {walk.Surface} at {Position(walk)}");
            }
            throw new Exception($"Blocked at {Position(walk)} heading to {target}");
        }

        // Walk between a sign post and the parapet on each side of the
        // open mouth. The game has a flat well with a solid wall at its end.
        void Well(Vector2 mouth, Vector2 end)
        {
            var axis = Vector2.Normalize(end-mouth);
            var side = new Vector2(axis.Y, -axis.X);
            foreach (float offset in new[] { -.85f, .85f })
            {
                var lane = side*offset;
                var entry = mouth + lane - axis*2.35f;
                WalkTo(entry, false);
                WalkTo(end + lane - axis, false);
                Move(walk, 90, 1);
                var gap = Vector2.Dot(end - Position(walk), axis);
                Check(gap > .25f && gap < .75f, $"Missed stairhead wall at {end}");
                WalkTo(entry, false);
            }
        }

        WalkTo(new(-51, -425), false);
        WalkTo(new(-42.1f, -422.92f));
        WalkTo(new(-41.16f, -421.57f));
        Well(new(-38.60f, -420.79f), new(-30.87f, -419.11f)); // E2
        WalkTo(new(-41.16f, -421.57f), false);
        WalkTo(new(-41.73f, -417.68f));
        WalkTo(new(-27.9f, -414.57f));
        WalkTo(new(-31.97f, -388.08f));
        WalkTo(new(-36.58f, -362.54f));
        WalkTo(new(-37.75f, -355.67f));
        Well(new(-34.05f, -361.77f), new(-32.55f, -370.83f)); // E1
        WalkTo(new(-37.75f, -355.67f), false);
        WalkTo(new(-36.58f, -362.54f));
        WalkTo(new(-31.97f, -388.08f));
        WalkTo(new(-27.9f, -414.57f));
        WalkTo(new(-26.6f, -418.7f));
        WalkTo(new(-25.45f, -419.9f));
        WalkTo(new(-24.35f, -419.94f));
        WalkTo(new(-17.4f, -417.94f));
        walk.Reset();

        void Pass(Vector2 start, Vector2 end)
        {
            var d = end-start;
            gt.Reset(start.X, start.Y, Atan2(d.X, d.Y)*180/PI);
            for (int i = 0; i < 15*60; ++i)
            {
                gt.Step(1f/60, 1, 0, 0, false, true);
                if (gt.Impact > 0 || gt.SurfaceWeight(DriveSurfaceKind.Asphalt) < 1)
                    throw new Exception($"GT blocked at {gt.X}, {gt.Z}");
                if (Vector2.Distance(new(gt.X, gt.Z), end) < .5f) return;
            }
            throw new Exception($"GT failed to pass {end}");
        }
        Pass(new(-51, -428.9f), new(-16, -421.25f));
        Pass(new(-16, -421.25f), new(-51, -428.9f));
        Pass(new(-24.54f, -346.63f), new(-17.49f, -385.77f));
        Pass(new(-17.49f, -385.77f), new(-24.54f, -346.63f));
        Console.WriteLine("PASS  E1 and E2 sidewalk, stairhead walls and GT passage");
    }

    static void Main(string[] args)
    {
        if (args.Length == 1 && args[0] == "--recycling")
        {
            RecyclingWalk();
            return;
        }
        if (args.Length > 0 && args[0] == "--saloon")
        {
            SaloonDoors();
            SaloonContacts();
            SaloonFit(args.Length > 1 ? args[1] : Data("Saloon.bytes"));
            return;
        }
        Parked();
        Starts();
        Arcades();
        MetroWalk();
        RecyclingWalk();
        Hillside();
        GardenStairs();
        Doors();
        DoorClearance();
        DoorClearance(true);
        DistrictDoorClearance();
        DistrictDoorClearance(true);
        SaloonDoors();
        SaloonContacts();
        SaloonFit(Data("Saloon.bytes"));
        Contacts();
        Terrain();
        EdgeRecovery();
        Controls();
        Tram();
    }

    static void DoorClearance(bool crossover = false)
    {
        foreach (var (x, z) in new[] { (108f, -2090f), (11.98f, -12.02f) })
        foreach (float yaw in new[] { 0f, 37f, -93f, 179f })
        foreach (int side in new[] { -1, 1 })
        {
            var gt = Car(x,z,yaw);
            if (crossover) Check(gt.TrySwitchVehicle(), "Switch for door check");
            float angle = gt.Yaw * PI / 180;
            Vector2 origin = new(gt.X, gt.Z), forward = new(Sin(angle), Cos(angle));
            Vector2 right = new(forward.Y, -forward.X);
            Vector2 At(float lateral, float depth) => origin + right * (lateral * side) + forward * depth;
            DriveObstacle Box(float lateral, float depth, float w, float l, float turn = 0)
            {
                var p = At(lateral,depth);
                return new DriveObstacle(p.X,p.Y,w,l,gt.Yaw + turn);
            }

            var staticBoxes = side > 0 ? new[] { Box(-1.35f, 0, .13f, .34f) } : Array.Empty<DriveObstacle>();
            var traffic = new DriveObstacle[1];
            var residents = new DriveObstacle[1];
            var walk = new WalkModel(Flat, staticBoxes, traffic, residents);
            Check(!walk.TryGetGtDoor(out _, out _, out _), "Inactive walker had a door");
            Check(walk.TryExit(gt), "Door clearance setup");

            float Query(float expectedAlong)
            {
                Check(walk.TryGetGtDoor(out bool isRight, out float fraction, out float along) &&
                      isRight == (side > 0) && Abs(along-expectedAlong) < .05f &&
                      fraction >= 0 && fraction <= 1, $"Wrong door result at yaw {yaw}, side {side}");
                return fraction;
            }

            float bodyStop = Query(0);
            Check(bodyStop > 0 && bodyStop < .6f, $"Door swing ignored the walker at {yaw}: {bodyStop}");
            var target = At(1.47f, -1.09f);
            for (int i = 0; i < 180; ++i)
            {
                Vector2 delta = target - Position(walk);
                walk.Step(1f/60, Vector2.Dot(delta,forward)*2, Vector2.Dot(delta,right)*2, false, 0, 0);
            }
            Check(Query(-1.09f) == 1, "Door did not clear the walker after stepping aft");

            // This small post sits behind the full-open door but intersects it partway through the swing.
            traffic[0] = crossover ? Box(1.39f, .12f, .015f, .015f, 18)
                                   : Box(1.63f, -.34f, .015f, .015f, 18);
            float postStop = Query(-1.09f);
            Check(postStop > .4f && postStop < .65f, "Checked only the final door pose");
            traffic[0] = Box(crossover ? 2.55f : 2.90f, crossover ? 1.70f : -.10f, .85f, 1.95f);
            float trafficStop = Query(-1.09f);
            Check(trafficStop > .55f && trafficStop < 1, "Door ignored the side of another GT");
            traffic[0] = default;
            residents[0] = crossover ? Box(1.73f, .4f, .28f, .28f, -gt.Yaw)
                                     : Box(2.01f, -.24f, .28f, .28f, -gt.Yaw);
            float personStop = Query(-1.09f);
            Check(personStop > 0 && personStop < trafficStop, "Door ignored a resident entering its sweep");
            residents[0] = default;
            Check(Query(-1.09f) == 1, "Cleared contacts still constrained the door");

            long before = GC.GetAllocatedBytesForCurrentThread();
            bool alwaysClear = true;
            for (int i = 0; i < 100; ++i)
                alwaysClear &= walk.TryGetGtDoor(out _, out float fraction, out _) && fraction == 1;
            Check(alwaysClear && GC.GetAllocatedBytesForCurrentThread() == before,
                "Repeated clear-door queries allocated or changed its state");
            Check(walk.TryEnter() && !walk.TryGetGtDoor(out _, out _, out _) &&
                gt.X == origin.X && gt.Z == origin.Y && Abs(gt.Yaw-yaw) < .0001f, "Query changed the parked GT or enter state");

            var mirror = Box(crossover ? .93f : 1.04f, .65f, .025f, .020f, 21);
            var blocked = new WalkModel(Flat, side > 0 ? new[] { mirror, staticBoxes[0] } : new[] { mirror });
            Check(blocked.TryExit(gt) && blocked.TryGetGtDoor(out bool blockedRight, out float shut, out _) &&
                blockedRight == (side > 0) && shut == 0 && blocked.TryEnter(),
                "A static obstruction at the mirror must suppress the swing and preserve the landing");

            Check(walk.TryExit(gt), "Relocation fixture failed");
            gt.Reset(gt.X, gt.Z, yaw+10);
            Check(!walk.TryGetGtDoor(out _, out _, out _) && !walk.TryEnter(), "Turned GT kept its old door");
        }
        Console.WriteLine($"PASS  {(crossover ? "Crossover" : "GT")} door sweep, mirrors, live obstacles, walker and allocation-free refresh");
    }

    static void DistrictDoorClearance(bool crossover = false)
    {
        var gt = new DriveModel();
        if (crossover) Check(gt.TrySwitchVehicle(), "Select crossover for district exits");
        gt.SetEnvironment(Ground.Sample);
        gt.SetObstacles(Ground.Obstacles);
        var vehicles = new StreetVehicles(new StreetTram(Track), Ground, Lanes);
        var walk = new WalkModel(Ground, vehicles.Boxes, walkSteps: Steps);
        void At(string name, float x, float z, float yaw, float minimumOpening = 0)
        {
            gt.Reset(x,z,yaw);
            vehicles.MakeRoom(gt);
            Check(walk.TryExit(gt), $"Cannot leave GT at {name}");
            Check(walk.TryGetGtDoor(out bool right, out float fraction, out float along) &&
                  Abs(along) < .001f && walk.TryEnter(), $"Door query changed access at {name}");
            Check(fraction >= minimumOpening, $"Pitch reduced {name} to {fraction*60:F0}°");
            Console.WriteLine($"PASS  {name} {(crossover ? "crossover" : "GT")} door {(right ? "right" : "left")}, safe {fraction:F3} ({fraction*60:F0}°)");
        }
        foreach (var start in Map.Starts)
        {
            // The steep Na Konvářce start needs less across-door padding
            // than along-door padding. Preserve a visible opening on that grade.
            At(start.Name, start.X, start.Z, start.Yaw, start.Name == "Na Konvářce" ? .2f : 0);
        }
        At("Na Konvářce flat", 21.80f, -2068.60f, -31);
        At("Anděl flat", -18.70f, 5.75f, 82.75f);
    }
}
