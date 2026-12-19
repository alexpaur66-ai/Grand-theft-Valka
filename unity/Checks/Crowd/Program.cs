using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

internal static class Program
{
    static readonly string Root = AppContext.BaseDirectory;
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Root+"Ground.bytes"));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Root+"Route.csv"));
    static readonly StreetLife Street = new StreetLife(File.ReadAllText(Root+"Promenades.csv"), Ground,
        File.ReadAllText(Root+"Track.csv"));
    static readonly DriveModel Car = new DriveModel();
    static readonly Stride Pose = new Stride();

    static void Check(bool valid, string message)
    {
        if (!valid) throw new InvalidDataException(message);
    }

    static void Reset(FreeDriveMap.Place place)
    {
        Car.Reset(place.X, place.Z, place.Yaw);
        Street.Reset(Car);
    }

    static void Wardrobe()
    {
        int count = 0;
        var json = new JsonSerializerOptions { IncludeFields = true };
        MeshPack.Read(File.ReadAllBytes(Root+"Residents.bytes"), s => JsonSerializer.Deserialize<MeshPack.Manifest>(s, json),
        batch =>
        {
            Check(batch.Info.part == "resident"+(count/2) && batch.Info.texture == "Crowd/Cloth", "Wrong costume order");
            Check(count%2 == 0 ? batch.Info.ni > 30000 : batch.Info.ni < 15000, "Unexpected detail level");
            Check(batch.Info.hasUV && batch.Info.hasColor, "Missing skin data");
            if (count == 4)
            {
                Check(batch.Info.name.EndsWith(" near wardrobe", StringComparison.Ordinal),
                      "Style 2 is missing its fitted jacket, cuffs and shoes");
                Check(batch.Info.ni <= 3 * 19000, "Style 2 exceeds its near triangle budget");
                var used = new bool[batch.Info.nv];
                foreach (int index in batch.Indices) used[index] = true;
                Check(Array.TrueForAll(used, value => value), "Style 2 includes unreferenced vertices");
            }
            else if (count == 5)
                Check(batch.Info.ni == 3 * 1576, "Style 2 added triangles to the distance mesh");
            var joints = new HashSet<int>();
            for (int i=0; i<batch.Info.nv; i++)
            {
                float u = batch.UVs[2*i], v = batch.UVs[2*i+1];
                Check(u>=0 && u<Stride.Bind.Length && v>=0 && v<Stride.Bind.Length, "Out-of-range bone index");
                joints.Add((int)u);
                if (batch.Colors[4*i+3] != 0) joints.Add((int)v);
            }
            Check(joints.Count >= 13, "Missing limbs");
            count++;
        });
        Check(count == 24, "Incomplete wardrobe");
        Console.WriteLine("PASS  12 adult wardrobes, two skinning levels each");
    }

    static void WardrobeDistance()
    {
        Reset(Map.Starts[0]);
        var actor = Street.Residents[10];
        Check(actor.Style == 2 && actor.Role == 0, "Expected the Anděl walker in style 2");
        Vector2 at = actor.Position;
        foreach (var (distance, batch, visible) in new[]
        {
            (19.98f, 4, true), (20f, 4, true), (20.02f, 5, true),
            (119.98f, 5, true), (120.02f, 5, false)
        })
        {
            Street.Step(Car, 0, passenger: at + new Vector2(distance, 0));
            Check(actor.Batch == batch && actor.Visible == visible, $"Unexpected style 2 LOD at {distance} m");
        }
        Console.WriteLine("PASS  fitted wardrobe at 20 m, lighter mesh through 120 m");
    }

    static void Pavement()
    {
        Reset(Map.Starts[0]);
        int samples = 0;
        float tram = float.MaxValue;
        foreach (var actor in Street.Residents)
        {
            int n = Math.Max(1, (int)Ceiling(Vector2.Distance(actor.Start, actor.End)*5));
            for (int k=0; k<=n; k++)
            {
                var pos = Vector2.Lerp(actor.Start, actor.End, (float)k/n);
                Check(Ground.Sample(pos.X, pos.Y).Kind == DriveSurfaceKind.Sidewalk, "Off the pavement at "+pos);
                foreach (var point in Street.Track)
                    tram = Min(tram, Vector2.DistanceSquared(pos, point));
                if (actor.Seated)
                {
                    // This root is on the physical bench. The seat and shelter can
                    // be directly under or behind it. The shoes must be in the clear.
                    var feet = actor.Contact;
                    var ankle = new DriveObstacle(feet.X+.06f*feet.S, feet.Z+.06f*feet.C,
                                                  .17f, .17f, actor.Facing * (180/PI));
                    var matches = 0;
                    foreach (var box in Ground.Obstacles)
                    {
                        if (Vector2.Distance(pos, new Vector2(box.X,box.Z)) < .001f &&
                            box.HalfWidth >= .84f && box.HalfWidth <= .89f &&
                            box.HalfLength >= .25f && box.HalfLength <= .32f &&
                            Abs(box.C*feet.C + box.S*feet.S) > .9999f) matches++;
                        Check(!DriveObstacle.Overlap(in ankle, in box, 0), "Seated feet inside structure");
                    }
                    Check(matches == 1, "Seat is off the bench at "+pos);
                    Check(Ground.Sample(feet.X, feet.Z).Kind == DriveSurfaceKind.Sidewalk,
                          "Seated feet left the pavement");
                    continue;
                }
                foreach (var box in Ground.Obstacles)
                {
                    float x = pos.X-box.X, z = pos.Y-box.Z;
                    if (Abs(x*box.C-z*box.S) < box.HalfWidth+.43f &&
                        Abs(x*box.S+z*box.C) < box.HalfLength+.43f)
                        throw new Exception("Static obstacle near "+pos);
                }
                samples++;
            }
        }
        Check(tram > 2.45f*2.45f, "Too close to tram envelope");
        Console.WriteLine($"PASS  {Street.Residents.Length} residents, {samples} points clear of roads and obstacles, closest tram sample {Sqrt(tram):0.00} m");
    }

    // The usual six starts miss these pavements. A resident must actually
    // be walking nearby, even when the observer has left the main route.
    static void SideStreets()
    {
        foreach (var at in new[] {
            new Vector2(-80,-342), new Vector2(-21,-364),  // Ostrovského, Stroupežnického
            new Vector2(-77,-372), new Vector2(-28,-416), // north court, Anděl E2
            new Vector2(-75,-434), new Vector2(-8,-420),   // Za Ženskými domovy
            new Vector2(-15,-2006), new Vector2(30,-2090)  // Na Konvářce beyond Pod Děvínem
        })
        foreach (bool onFoot in new[] { false, true })
        {
            var observer = onFoot ? Walker(at) : default;
            if (onFoot) Reset(Map.Starts[0]); // Leave the GT at Anděl.
            else
            {
                Car.Reset(at.X, at.Y, 0);
                Street.Reset(Car);
            }
            Street.Step(Car, 0, observer);
            var nearby = Street.Residents.Where(p => p.Visible && p.Role == 0 && p.DistanceSquared < 20*20)
                .Select(p => (person:p, start:p.Position)).ToArray();
            for (int i=0; i<30; ++i) Street.Step(Car, 1f/30, observer);
            Check(nearby.Any(pair => pair.person.Visible && Vector2.Distance(pair.start, pair.person.Position) > .8f),
                "No walkers in motion near "+at);
        }
        Console.WriteLine("PASS  local walks around Ženské domovy and south on Na Konvářce");
    }

    static void Locker()
    {
        Reset(Map.Starts[4]);
        var actor = Street.Residents.Single(r => r.Role == 5);
        var eye = actor.Start - new Vector2(4, 0);
        // Screen centre relative to the customer, verified against Terminal.bytes
        // by routes.py. The lettering projects another 2 mm towards the hand.
        var screen = new Vector3(-.156f, 1.212f, .710f);
        int levels = 0;
        var json = new JsonSerializerOptions { IncludeFields = true };
        MeshPack.Read(File.ReadAllBytes(Root+"Residents.bytes"), s => JsonSerializer.Deserialize<MeshPack.Manifest>(s, json),
        batch =>
        {
            if (batch.Info.part != "resident"+actor.Style) return;
            Reset(Map.Starts[4]);
            ++levels;
            var hand = new List<(int joint, Vector3 offset)>();
            for (int i=0; i<batch.Info.nv; i++)
            {
                int joint = (int)batch.UVs[i*2];
                int alpha = batch.Colors[i*4+3];
                if (alpha == 255) joint = (int)batch.UVs[i*2+1];
                else if (alpha != 0) continue;
                if (joint != 8 && joint != 18) continue;
                var point = new Vector3(batch.Positions[3*i], batch.Positions[3*i+1], batch.Positions[3*i+2]);
                hand.Add((joint, point - Stride.Bind[joint]));
            }
            int taps = 0;
            bool touching = false, rested = false;
            for (int frame=0; frame<180; ++frame)
            {
                Street.Step(Car, 1f/60, Walker(eye));
                Pose.Solve(Street, actor);
                Check(!actor.Yielding && actor.Position == actor.Start, "Slid away from the screen");
                Vector3 tip = default;
                foreach (var vertex in hand)
                {
                    var joint = Pose.Joints[vertex.joint];
                    var p = joint.Point + Vector3.Transform(vertex.offset, joint.Rotation);
                    if (p.Z > tip.Z) tip = p;
                }
                Check(tip.Z <= screen.Z, "Hand went through the screen");
                if (tip.Z > screen.Z-.003f)
                {
                    var head = Pose.Joints[1];
                    Check(Abs(tip.X-screen.X) < .05f && Abs(tip.Y-screen.Y) < .0335f &&
                          Vector3.Dot(Vector3.Transform(Vector3.UnitZ, head.Rotation),
                                      Vector3.Normalize(screen-head.Point)) > .99f, "Missed the panel");
                    if (!touching) ++taps;
                    touching = true;
                }
                if (tip.Z < screen.Z-.015f) touching = false;
                rested |= Pose.Joints[8].Point.Z < .12f;
            }
            Check(taps == 2 && rested, "Expected two taps then rest");
        });
        Check(levels == 2, "Missing customer mesh");
        Reset(Map.Starts[4]);
        for (int i=0; i<18; ++i) Street.Step(Car, 1f/60, Walker(actor.Start-new Vector2(.5f, 0)));
        Pose.Solve(Street, actor);
        Check(actor.Yielding && Vector2.Distance(actor.Position, actor.Start) > .3f &&
              Pose.Joints[8].Point.Z < .46f, "Kept reaching while giving way");
        for (int i=0; i<180; ++i) Street.Step(Car, 1f/60, Walker(eye));
        Check(!actor.Yielding && actor.Position == actor.Start, "Customer did not return");
        Console.WriteLine("PASS  Radlická locker contact, rest and interrupted pickup");
    }

    static void Benches()
    {
        int seated = 0;
        foreach (var actor in Street.Residents.Where(r => r.Seated))
        {
            ++seated;
            Reset(Map.Starts[4]);
            var forward = new Vector2(Sin(actor.Facing), Cos(actor.Facing));
            var across = new Vector2(forward.Y, -forward.X);
            float heading = actor.Facing;
            int index = Array.IndexOf(Street.Residents, actor);
            Vector3 left = default, right = default;
            Quaternion head = default;
            bool turned = false;
            float highest = float.MinValue, lowest = float.MaxValue;
            for (int i=0; i<=300; i++)
            {
                var eye = actor.Start+forward*1.10f+across*(i/150f-1);
                Street.Step(Car, 1f/30, Walker(eye));
                Check(actor.Visible && !actor.Yielding && actor.Position == actor.Start &&
                      actor.Facing == heading && actor.Walk == 0 && actor.Partner == null,
                      "Resident moved away from bench during walk past");
                var box = Street.Boxes[index];
                Check(!WalkerOverlaps(eye, box) && WalkerOverlaps(actor.Start + forward*.78f, box),
                      "Seated legs outside contact or blocking aisle");
                Pose.Solve(Street, actor);
                Check(Abs(Pose.Joints[4].Point.Y - actor.SeatHeight - .108f) < .001f,
                      "Hips detached from seat");
                if (i == 0)
                {
                    left = Pose.Joints[11].Point;
                    right = Pose.Joints[17].Point;
                    head = Pose.Joints[1].Rotation;
                }
                turned |= Abs(Quaternion.Dot(head, Pose.Joints[1].Rotation)) < .998f;
                float wrist = Pose.Joints[8].Point.Y - actor.SeatHeight;
                highest = Max(highest, wrist);
                lowest = Min(lowest, wrist);
                Check(left == Pose.Joints[11].Point && right == Pose.Joints[17].Point,
                      "Sliding feet on bench");
                for (int knee=10; knee<=16; knee+=6)
                {
                    var thigh = Pose.Joints[knee-1].Point;
                    var bend = Pose.Joints[knee].Point;
                    var ankle = Pose.Joints[knee+1].Point;
                    Check(bend.Z > thigh.Z+.39f && Abs(Vector3.Distance(bend, ankle)-.432f) < .001f,
                          "Seated knee not bent or ankle detached");
                    var sole = Pose.World(ankle-new Vector3(0,.086f,0));
                    Check(Abs(sole.Y-Ground.Sample(sole.X,sole.Z).Height)<.004f,
                          "Bench shoes left the ground");
                }
            }
            Check(turned, "Seated head never turns");
            Console.WriteLine($"Seated style {actor.Style} wrist height above seat {lowest:F3}–{highest:F3} m");
            Check(lowest > .12f && lowest < .24f, "Wrist should rest near the lap");
            if (actor.Style == 10)
                Check(highest-lowest > .22f && highest < .58f, "Watch should rise to chest level");
            else Check(highest-lowest < .03f, "Resting wrist drifting");
            Street.Step(Car, 0, Walker(actor.Start+.57f*forward));
            Check(!actor.Visible && Street.Boxes[index].HalfWidth == 0, "Walker reset inside seated legs");
            Street.Step(Car, 0, Walker(actor.Start+1.5f*forward));
            Check(actor.Visible && Street.Boxes[index].HalfWidth > 0, "Seated pose did not recover");
        }
        Check(seated >= 3, "Missing seated residents");
        Console.WriteLine($"PASS  {seated} seated residents, walk past, knee bend, planted shoes and reset");
    }

    static void Walk()
    {
        int active = 0, samples = 0;
        float minGap = 99;
        foreach (var start in Map.Starts)
        {
            Reset(start);
            var people = Street.Residents.Where(p => p.Visible).ToArray();
            Check(people.Length > 0, "Empty district at "+start.Name);
            active += people.Length;
            var first = people[0].Position;
            for (int frame=0; frame<1200; frame++)
            {
                Street.Step(Car, 1f/24);
                for (int i=0; i<people.Length; i++)
                {
                    var person = people[i];
                    if (!person.Visible) continue;
                    Pose.Solve(Street, person);
                    foreach (var joint in Pose.Joints)
                        Check(Abs(1-joint.Rotation.LengthSquared()) < .001f && joint.Point.Length() < 2, "Broken pose");
                    for (int k=0; k<2; k++)
                    {
                        int knee = 10+6*k;
                        float shin = Vector3.Distance(Pose.Joints[knee].Point, Pose.Joints[knee+1].Point);
                        Check(Abs(shin-.432f)<.001f, "Ankle detached");
                    }
                    for (int j=0; j<i; j++)
                        minGap = Min(minGap, Vector2.Distance(people[j].Position, person.Position));
                    samples++;
                }
            }
            Reset(start);
            Check(first == people[0].Position, "Reset drift");
        }
        Check(minGap > .94f, "Pedestrian paths overlap");
        Console.WriteLine($"PASS  {active} visible at six starts, {samples} poses, minimum spacing {minGap:0.00} m");
    }

    static void Yield()
    {
        var start = Map.Starts[0];
        int retreats = 0;
        foreach (int sign in new[] {1, -1})
        foreach (float speed in new[] {2.5f, 6f, 16f, 24f})
        {
            Reset(start);
            var actor = Street.Residents[5];
            Vector2 center = actor.Position;
            float maxMove = 0;
            for (float distance = -30; distance < 16; distance += speed/30)
            {
                var vehicle = new StreetLife.Vehicle(center.X+distance, center.Y, sign*90, sign*speed);
                Street.Step(vehicle, 1f/30);
                foreach (var p in Street.Residents)
                {
                    if (!p.Visible) continue;
                    Check(!vehicle.Overlap(p.Position, .42f), "Visible pedestrian overlaps the GT");
                    if (p.Yielding)
                        Check(Ground.Sample(p.Position.X, p.Position.Y).Kind == DriveSurfaceKind.Sidewalk, "Stepped onto tracks");
                }
                maxMove = Max(maxMove, Vector2.Distance(center, actor.Position));
            }
            if (maxMove > 1.4f) retreats++;
            for (int i=0;i<240;i++) Street.Step(Car, 1f/30);
            Check(actor.Position == center && !actor.Yielding, "Did not resume conversation");
        }
        Check(retreats == 8, "Failed sidestep in open plaza");
        Console.WriteLine("PASS  eight pavement approaches, forward and reverse, then conversations resume");
    }

    // Deliberately exercise narrow courts and corners, even from headings
    // normally blocked by buildings. A model must never clip through the GT,
    // move onto the tramway, or get stranded after the vehicle departs.
    static void Approaches()
    {
        int attempts = 0, obscured = 0, samples = 0;
        float nearest = float.MaxValue;
        foreach (var subject in Street.Residents)
        foreach (float degrees in new[] {0f, 33f, 109f, 210f, 331f})
        {
            Vector2 path = new Vector2(Sin(degrees*PI/180), Cos(degrees*PI/180));
            Vector2 entry = subject.Start - 13*path;
            Car.Reset(entry.X, entry.Y, degrees);
            Street.Reset(Car);
            Vector2 center = subject.Position;
            bool hidden = false, yielded = false;
            attempts++;
            for (float distance=-17; distance<20; distance+=10f/24)
            {
                Vector2 pos = center + path*distance;
                var car = new StreetLife.Vehicle(pos.X, pos.Y, degrees, 10);
                Street.Step(car, 1f/24);
                hidden |= !subject.Visible;
                yielded |= subject.Yielding;
                foreach (var person in Street.Residents)
                {
                    if (!person.Visible) continue;
                    Check(!car.Overlap(person.Position, .43f), "GT overlap");
                    if (!person.Yielding) continue;
                    Vector2 p = person.Position;
                    Check(Ground.Sample(p.X, p.Y).Kind == DriveSurfaceKind.Sidewalk, "Retreat left the footway");
                    foreach (var rail in Street.Track) nearest = Min(nearest, Vector2.DistanceSquared(p, rail));
                    foreach (var other in Street.Residents)
                        if (other.Visible && other != person)
                            Check(Vector2.DistanceSquared(p, other.Position) > .72f, "Overlapping retreat");
                    samples++;
                }
            }
            if (hidden) obscured++;
            if (subject.Seated)
                Check(hidden && !yielded && subject.Position == center, "Seat moved or missed GT overlap");
            else Check(yielded, "Missed GT approach");
            for (int tick=0; tick<100; tick++)
                Street.Step(new StreetLife.Vehicle(center.X+54, center.Y+54, 0, 0), .08f);
            Check(!subject.Yielding && subject.Visible, "Could not rejoin pavement");
        }
        Check(nearest > 2.45f*2.45f, "Retreat inside tram envelope");
        Console.WriteLine($"PASS  {attempts} approaches, {samples} yielding poses, nearest tram sample {Sqrt(nearest):0.00} m, {obscured} occlusion fallbacks");
    }

    static DriveObstacle Walker(Vector2 p) => new DriveObstacle(p.X, p.Y, .28f, .28f, 0);

    static bool WalkerOverlaps(Vector2 p, DriveObstacle box)
    {
        // Project the square onto the resident axes too, including a seated
        // person's shoe box angled to the kerb.
        float c = Abs(box.C), s = Abs(box.S), x = p.X-box.X, z = p.Y-box.Z;
        return box.HalfWidth > 0 && box.HalfLength > 0 &&
            Abs(x) < .28f+c*box.HalfWidth+s*box.HalfLength &&
            Abs(z) < .28f+s*box.HalfWidth+c*box.HalfLength &&
            Abs(x*box.C-z*box.S) < .28f*(c+s)+box.HalfWidth &&
            Abs(x*box.S+z*box.C) < .28f*(c+s)+box.HalfLength;
    }

    static void CheckBoxes(StreetLife street, DriveObstacle[] boxes, Vector2 walker)
    {
        Check(ReferenceEquals(street.Boxes, boxes), "Resident collision buffer was replaced");
        for (int i = 0; i < boxes.Length; i++)
        {
            var person = street.Residents[i];
            var box = boxes[i];
            if (person.Visible)
            {
                var at = person.Position;
                if (person.Seated) at += .435f*new Vector2(Sin(person.Facing), Cos(person.Facing));
                Check(box.X == at.X && box.Z == at.Y && box.HalfWidth > 0 && box.HalfWidth < .28f &&
                      box.HalfLength > 0 && box.HalfLength < .28f, "Resident box did not match the visible body");
                Check(!WalkerOverlaps(walker, box), "Visible resident overlaps the walker");
            }
            else Check(box.HalfWidth == 0 && box.HalfLength == 0, "Invisible resident blocked the walker");
        }
    }

    // Approach the waiting passengers along the centre of each Na Knížecí
    // bus island. Check the live collision boxes before moving the observer.
    static void TerminalAisles()
    {
        foreach (var (a,b) in new[] {
            (new Vector2(45.10f,-392.45f), new Vector2(70.32f,-372.33f)),
            (new Vector2(34.51f,-379.08f), new Vector2(59.82f,-359.02f)),
            (new Vector2(25.46f,-367.62f), new Vector2(65.18f,-336.07f))
        })
        {
            Reset(Map.Starts[0]);
            Street.Step(Car, 0, Walker(a));
            var boxes = Street.Boxes;
            bool waiting = false, talking = false;
            int steps = (int)Ceiling(Vector2.Distance(a,b)*5);
            for (int i=0; i<=steps; ++i)
            {
                Vector2 at = Vector2.Lerp(a, b, (float)i/steps);
                Check(Ground.Sample(at.X, at.Y).Kind == DriveSurfaceKind.Sidewalk, "Bus aisle left pavement at "+at);
                Check(!boxes.Any(box => WalkerOverlaps(at, box)), "Blocked bus island at "+at);
                Street.Step(Car, .125f, Walker(at));
                CheckBoxes(Street, boxes, at);
                foreach (var person in Street.Residents)
                {
                    if (!person.Visible || person.DistanceSquared > 3*3) continue;
                    waiting |= person.Role == 1;
                    talking |= person.Conversation != 0;
                }
            }
            Check(waiting && talking, "Missing waiting passengers or conversation near "+a);
        }
        Console.WriteLine("PASS  three clear bus aisles with waiting passengers and conversations at Na Knížecí");
    }

    static void WalkPastConversation()
    {
        const float dt = 1f/60;
        var person = Street.Residents[5];
        Vector2 home = person.Start;
        Car.Reset(home.X+200, home.Y, 0);
        Street.Reset(Car);
        DriveObstacle[] boxes = Street.Boxes;
        Check(!person.Visible && boxes[5].HalfWidth == 0, "Distant resident blocked from the GT");

        Vector2 walker = home + Vector2.UnitY*1.8f;
        Street.Step(Car, 0, Walker(walker));
        Check(person.Visible && person.Batch == person.Style*2, "Resident detail did not follow the walker");
        bool yielded = false;
        for (int i = 0; i < 160; i++)
        {
            Vector2 next = walker - Vector2.UnitY*(1.6f*dt);
            if (!boxes.Any(box => WalkerOverlaps(next, box))) walker = next;
            Street.Step(Car, dt, Walker(walker));
            CheckBoxes(Street, boxes, walker);
            if (person.Yielding)
            {
                yielded |= Vector2.Distance(person.Position, home) > .55f;
                Check(Ground.Sample(person.Position.X, person.Position.Y).Kind == DriveSurfaceKind.Sidewalk,
                    "Resident left the pavement to avoid the walker");
            }
        }
        Check(yielded && walker.Y < home.Y-1.3f, "Walker could not pass the conversation");
        for (int i = 0; i < 300; i++) Street.Step(Car, dt, Walker(walker));
        Check(!person.Yielding && person.Position == home && person.Conversation != 0,
            "Conversation did not resume after the walker passed");
        Street.Step(Car, 0);
        Check(!person.Visible && boxes[5].HalfWidth == 0, "Resident detail did not return to the GT");
        Console.WriteLine("PASS  walker-centered detail, stable resident boxes, and a pass through the Anděl plaza");
    }

    static StreetLife SingleResident(DriveSurfaceKind surface)
    {
        using var data = new MemoryStream();
        using (var compressed = new GZipStream(data, CompressionMode.Compress, leaveOpen: true))
        using (var writer = new BinaryWriter(compressed))
        {
            writer.Write(0x31304750);
            writer.Write(1);
            writer.Write(0);
            writer.Write((byte)surface);
            writer.Write(2);
            foreach (float value in new float[] { -4,0,-4, 4,0,-4, -4,0,4, 4,0,4, -4,0,4, 4,0,-4 })
                writer.Write(value);
        }
        const string csv = "style,role,height,build,speed,start,x0,z0,x1,z1,heading,phase\n0,1,1,1,0,0,0,0,0,0,0,.5";
        return new StreetLife(csv, new DistrictGround(data.ToArray()), "x,z\n20,20\n20,30");
    }

    static void WalkerAndParkedGt()
    {
        const float dt = 1f/60;
        var open = SingleResident(DriveSurfaceKind.Sidewalk);
        Car.Reset(20, 20, 0);
        open.Reset(Car);
        var parked = new StreetLife.Vehicle(1.7f, 0, 0, 0);
        var person = open.Residents[0];
        // The GT is close enough to start a retreat, but the walker occupies
        // the route the resident would ordinarily take away from the GT.
        Vector2 walker = new Vector2(-.7f, 0);
        var boxes = open.Boxes;
        for (int i = 0; i < 120; i++)
        {
            open.Step(parked, dt, Walker(walker));
            CheckBoxes(open, boxes, walker);
            Check(!parked.Overlap(person.Position, .44f), "Resident moved into the parked GT");
        }
        Check(person.Visible && person.Position.Length() > .55f, "No shared refuge found beside the parked GT");

        // With nowhere to retreat, preserve the collider until the player
        // is placed inside it, then allow the player to step out.
        var blocked = SingleResident(DriveSurfaceKind.Grass);
        blocked.Reset(Car);
        var waiting = blocked.Residents[0];
        boxes = blocked.Boxes;
        for (int i = 0; i < 120; i++) blocked.Step(Car, dt, Walker(walker));
        Check(waiting.Visible && waiting.Yielding && waiting.Position == Vector2.Zero,
            "Resident retreated across a forbidden surface");
        CheckBoxes(blocked, boxes, walker);
        blocked.Step(Car, dt, Walker(Vector2.Zero));
        Check(!waiting.Visible && boxes[0].HalfWidth == 0, "Overlap trapped the walker in the resident");
        walker = new Vector2(-3, 0);
        for (int i = 0; i < 180; i++) blocked.Step(Car, dt, Walker(walker));
        Check(waiting.Visible && !waiting.Yielding && waiting.Position == Vector2.Zero,
            "Blocked resident did not recover");
        CheckBoxes(blocked, boxes, walker);
        Console.WriteLine("PASS  refuge beside a parked GT and recovery from a blocked retreat");
    }

    // StreetCrowd submits the same index buffer even after all residents have
    // left the shot. Each active prefix must reference only the new vertices.
    static void FootprintRanges()
    {
        var shadow = new Footprints(Street.Residents.Length);
        var topology = (int[])shadow.Indices.Clone();
        var counts = new HashSet<int>();
        int[] first = new int[Map.Starts.Count];
        for (int pass = 0; pass < 3; ++pass)
        for (int i = 0; i < Map.Starts.Count; ++i)
        {
            Reset(Map.Starts[i]);
            shadow.Clear();
            Check(shadow.IndexCount == 0 && shadow.Count == 0, "A previous footprint survived Clear");
            foreach (var person in Street.Residents)
            {
                if (!person.Visible) continue;
                Pose.Solve(Street, person);
                shadow.Add(Pose, Street, person);
            }
            if (pass == 0) first[i] = shadow.IndexCount;
            Check(first[i] == shadow.IndexCount && shadow.IndexCount % 3 == 0, "Footprint prefix drift");
            Check(shadow.IndexCount <= topology.Length && shadow.Count <= shadow.Points.Length, "Contact buffer overrun");
            int highest = -1;
            for (int n = 0; n < shadow.IndexCount; ++n)
            {
                int index = shadow.Indices[n];
                Check(index >= 0 && index < shadow.Count, "Contact refers to an inactive resident");
                highest = Math.Max(highest, index);
            }
            Check(highest + 1 == shadow.Count, "Footprint range omits the last active vertex");
            counts.Add(shadow.IndexCount);
        }
        Check(counts.Count > 1 && shadow.Indices.SequenceEqual(topology), "Expected varied ranges on fixed topology");
        Console.WriteLine($"PASS  {counts.Count} contact ranges over 18 starts, one immutable index buffer");
    }

    // Emit exact skinning matrices for the optional offline shader preview.
    // Each block holds the world-space basis vectors followed by translation.
    static float[] XYZ(Vector3 p) => new[] {p.X, p.Y, p.Z};

    static object Snapshot(FreeDriveMap.Place place, float seconds)
    {
        Reset(place);
        for (int i=0; i<(int)Round(seconds*60); i++) Street.Step(Car, 1f/60);
        var actors = new List<object>();
        var shadow = new Footprints(Street.Residents.Length);
        foreach (var actor in Street.Residents.Where(a=>a.Visible))
        {
            Pose.Solve(Street, actor);
            shadow.Add(Pose, Street, actor);
            int batch = actor.Batch;
            var bones = Pose.Joints.Select((joint, i) =>
            {
                var matrix = Matrix4x4.CreateTranslation(-Stride.Bind[i]) *
                    Matrix4x4.CreateFromQuaternion(joint.Rotation) * Matrix4x4.CreateTranslation(joint.Point) *
                    Matrix4x4.CreateScale(Pose.Scale) * Matrix4x4.CreateFromQuaternion(Pose.Rotation) *
                    Matrix4x4.CreateTranslation(Pose.Origin);
                return new[] {XYZ(Vector3.TransformNormal(Vector3.UnitX, matrix)),
                    XYZ(Vector3.TransformNormal(Vector3.UnitY, matrix)), XYZ(Vector3.TransformNormal(Vector3.UnitZ, matrix)),
                    XYZ(matrix.Translation)};
            }).ToArray();
            actors.Add(new {batch, bones});
        }
        var shade = new
        {
            points = shadow.Points.Take(shadow.Count).Select(XYZ).ToArray(),
            opacity = shadow.Opacity.Take(shadow.Count).Select(a=>(int)a).ToArray(),
            indices = shadow.Indices.Take(shadow.IndexCount).ToArray()
        };
        return new {actors, shade};
    }

    // Tasks 224–226: the three Ženské domovy rows from Tools/Crowd/DomovyLife are
    // appended after the original 213. Every earlier index, and the bytes of
    // the original table, stay as they were so other measurements keep their
    // baseline. The main-door turn keeps a 1.0 m threshold clear.
    static void DomovyRows()
    {
        string[] lines = File.ReadAllLines(Root+"Promenades.csv");
        // BenchConversation (tasks 506–508) appends a standing pair for the seated resident 209.
        Check(lines.Length == 1 + 223, "Expected 213 original, 3 Ženské domovy, 5 hill and 2 bench-conversation residents");
        string original = string.Join("\n", lines.Take(1 + 213)) + "\n";
        string hash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(
            System.Text.Encoding.ASCII.GetBytes(original))).ToLowerInvariant();
        Check(hash == "ec4ad0a6f66aa95039bd9bad9bbfc7534d88f9b53852b6827a1e94628705b251",
            "The original 213 crowd rows changed");
        var people = Street.Residents;
        Check(people.Length == 223 && people[212].Role == 5, "Locker customer is no longer resident 212");
        var expected = new (int style, int role, Vector2 a, Vector2 b)[]
        {
            (9, 0, new(-80.2623f, -353.4084f), new(-76.7587f, -372.8479f)),
            (10, 0, new(-28.3878f, -414.6797f), new(-40.9983f, -417.5155f)),
            (7, 1, new(-41.3f, -422.8f), new(-41.3f, -422.8f)),
        };
        for (int i = 0; i < 3; ++i)
        {
            var r = people[213 + i];
            var e = expected[i];
            Check(r.Style == e.style && r.Role == e.role && Vector2.Distance(r.Start, e.a) < .001f
                && Vector2.Distance(r.End, e.b) < .001f, $"Ženské domovy row {213+i} moved");
        }
        // Main entrance, OSM node 3808331000 (Tools/Smichov/DomovyEdge/sources.json).
        var door = new Vector2(-76.58f, -373.87f);
        float nearest = people.Min(r => DistanceToSpan(door, r.Start, r.End));
        Check(nearest > 1.0f, $"A resident's span reaches within {nearest:F2} m of the main door");
        Console.WriteLine($"PASS  3 Ženské domovy rows after the unchanged 213, main door clear by {nearest:F2} m");
    }

    static void HillRows()
    {
        const int first = 216;
        string[] rows = File.ReadAllLines(Root+"HillLife.csv");
        string[] production = File.ReadAllLines(Root+"Promenades.csv");
        Check(rows.Length == 6 && rows[0] == production[0] &&
              rows.Skip(1).SequenceEqual(production.Skip(first+1).Take(5)), "The hill study must own production rows 216–220");
        var hill = Street.Residents.Skip(first).Take(5).ToArray();
        Check(hill.Select(p => p.Role).SequenceEqual(new[] { 0, 1, 2, 3, 0 }) &&
              hill[2].Partner == hill[3] && hill[3].Partner == hill[2], "Hill routines or conversation partners changed");
        Console.WriteLine("PASS  five hill residents in production order with a paired garden conversation");
    }

    static float DistanceToSpan(Vector2 p, Vector2 a, Vector2 b)
    {
        Vector2 d = b - a;
        float t = d.LengthSquared() > 0 ? Math.Clamp(Vector2.Dot(p - a, d) / d.LengthSquared(), 0, 1) : 0;
        return Vector2.Distance(p, a + t*d);
    }

    static void Main(string[] args)
    {
        if (args.Length == 2 && args[0] == "--pose")
        {
            float seconds = float.Parse(args[1], CultureInfo.InvariantCulture);
            Console.WriteLine(JsonSerializer.Serialize(Map.Starts.Select(p=>Snapshot(p,seconds))));
            return;
        }
        string streetTracks = File.ReadAllText(Root+"Track.csv"), streetReturn = File.ReadAllText(Root+"ReturnTrack.csv");
        if (args.Length == 1 && args[0] == "--street-people")
        {
            StreetPeopleChecks.Run(File.ReadAllText(Root+"Promenades.csv"), Ground, streetTracks, streetReturn, Map, dump: true);
            return;
        }
        Wardrobe();
        WardrobeDistance();
        DomovyRows();
        HillRows();
        Pavement();
        Benches();
        Locker();
        SideStreets();
        TerminalAisles();
        FootprintRanges();
        Walk();
        Yield();
        Approaches();
        WalkPastConversation();
        WalkerAndParkedGt();
        GaitChecks.Run(Street, Car, Map);
        KnockdownChecks.Run(Street, Car, Map, Ground);
        DensityChecks.Run(File.ReadAllText(Root+"Promenades.csv"), Ground, File.ReadAllText(Root+"Track.csv"), Map);
        StreetPeopleChecks.Run(File.ReadAllText(Root+"Promenades.csv"), Ground, streetTracks, streetReturn, Map);
    }
}
