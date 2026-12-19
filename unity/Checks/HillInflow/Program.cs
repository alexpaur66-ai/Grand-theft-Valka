using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// Life flowing into Na Konvářce and Pod Závěrkou: walkers on the mapped
// footways, stair and streets, and rare local cars on the one-way climb and
// Pod Závěrkou. Everything runs on the baked district and the production
// crowd, traffic and contact code. No renderer.
static partial class Program
{
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly string Promenades = File.ReadAllText(Data("Promenades.csv"));
    static readonly string Stop = File.ReadAllText(Data("DomovyStop.csv"));
    static readonly string Track = File.ReadAllText(Data("Track.csv"));
    static readonly string ReturnTrack = File.ReadAllText(Data("ReturnTrack.csv"));
    static readonly string Hill = File.ReadAllText(Data("HillClimb.csv"));
    static readonly string Lanes = File.ReadAllText(Data("Lanes.csv"));

    // Far from the hill (Anděl): nothing there is ever in sight of the streets.
    static readonly Vector2 Far = new Vector2(0, 400);

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    static void Main()
    {
        if (Environment.GetCommandLineArgs().Contains("--near"))
        {
            foreach (var o in Ground.Obstacles)
                if (Abs(o.X+139) < 6 && Abs(o.Z+1934) < 6) Console.WriteLine($"{o.X:F2},{o.Z:F2} {o.HalfWidth:F2}x{o.HalfLength:F2} yaw {Atan2(o.S,o.C)*180/PI:F0}");
            return;
        }
        if (Environment.GetCommandLineArgs().Contains("--audit")) { Audit(); return; }
        Original();
        Routes();
        Flow();
        Seen();
        Cars();
        Waits();
        Console.WriteLine("PASS  all hill inflow checks");
    }

    static bool Hit(in DriveObstacle a, in DriveObstacle b)
    {
        if (a.HalfWidth <= 0 || b.HalfWidth <= 0) return false;
        float x = a.X-b.X, z = a.Z-b.Z;
        float c = Abs(a.C*b.C + a.S*b.S), s = Abs(a.C*b.S - a.S*b.C);
        return Abs(x*a.C - z*a.S) < a.HalfWidth + b.HalfWidth*c + b.HalfLength*s
            && Abs(x*a.S + z*a.C) < a.HalfLength + b.HalfLength*c + b.HalfWidth*s
            && Abs(x*b.C - z*b.S) < b.HalfWidth + a.HalfWidth*c + a.HalfLength*s
            && Abs(x*b.S + z*b.C) < b.HalfLength + a.HalfLength*c + a.HalfWidth*s;
    }

    static DriveModel Parked(Vector2 at, float yaw = 0)
    {
        var car = new DriveModel();
        car.SetEnvironment(Ground.Sample);
        car.SetObstacles(Ground.Obstacles);
        car.Reset(at.X, at.Y, yaw);
        return car;
    }

    sealed class Scene
    {
        internal readonly DomovyWaiting Group;
        internal readonly HillInflow Inflow;
        internal readonly DriveModel Car;
        internal readonly int First;

        internal Scene(Vector2 at, bool inflow = true)
        {
            Car = Parked(at);
            Inflow = inflow ? new HillInflow(Ground) : null;
            Group = new DomovyWaiting(Stop, Promenades, Ground, Track, ReturnTrack, inflow: Inflow);
            Group.Street.Reset(Car);
            Group.Reset(Car);
            First = Group.Street.RouteCount + Group.People.Length;
        }

        internal void Step(float dt)
        {
            Group.Street.Step(Car, dt);
            Group.Step(Car, dt, default, null, true);
        }

        internal StreetLife.Resident Person(int i) => Group.Street.Residents[First+i];
    }

    // The crowd without the inflow is exactly what shipped.
    static void Original()
    {
        var car = Parked(Far);
        var plain = new DomovyWaiting(Stop, Promenades, Ground, Track, ReturnTrack);
        var with = new Scene(Far);
        plain.Street.Reset(car);
        plain.Reset(car);
        int added = with.Inflow.Count;
        Check(added == HillInflowRoutes.All.Sum(r => r.Walkers), "Walker count differs from the route table");
        Check(with.Group.Street.RouteCount == plain.Street.RouteCount &&
              with.Group.Street.Residents.Length == plain.Street.Residents.Length + added,
              "The inflow changed the original rows");
        for (int i = 0; i < 60*20; i++)
        {
            plain.Street.Step(car, 1f/20);
            plain.Step(car, 1f/20, default, null, true);
            with.Step(1f/20);
        }
        for (int i = 0; i < plain.Street.Residents.Length; i++)
            Check(plain.Street.Residents[i].Position == with.Group.Street.Residents[i].Position,
                  $"Resident {i} moved differently with the inflow");
        Console.WriteLine($"PASS  {plain.Street.RouteCount} original residents and 3 waiting actors unchanged, {added} walkers added");
    }

    // Every metre of every route on baked walkable ground.
    static void Routes()
    {
        int points = 0;
        foreach (var route in HillInflowRoutes.All)
        {
            int n = route.Track.Length / 3;
            Check(n > 100 && route.Walkers >= 1 && route.Gap >= 120, $"{route.Name}: implausible route");
            float length = 0, grade = 0;
            var kinds = new Dictionary<DriveSurfaceKind, int>();
            for (int i = 1; i < n; i++)
            {
                float dx = route.Track[3*i]-route.Track[3*i-3], dz = route.Track[3*i+1]-route.Track[3*i-2];
                float d = Sqrt(dx*dx + dz*dz);
                Check(d > .2f && d < 1.2f, $"{route.Name}: sample spacing {d:F2} m at {i}");
                length += d;
                var a = Ground.Sample(route.Track[3*i-3], route.Track[3*i-2]);
                var b = Ground.Sample(route.Track[3*i], route.Track[3*i+1]);
                grade = Max(grade, Abs(b.Height-a.Height)/d);
                kinds[b.Kind] = kinds.GetValueOrDefault(b.Kind) + 1;
                Check(Ground.Contains(route.Track[3*i], route.Track[3*i+1]), $"{route.Name}: off the baked ground at {i}");
            }
            Check(length > 120, $"{route.Name}: only {length:F0} m");
            Check(!kinds.ContainsKey(DriveSurfaceKind.Grass) && !kinds.ContainsKey(DriveSurfaceKind.Gravel),
                  $"{route.Name}: centreline on grass or gravel");
            Check(grade < .55f, $"{route.Name}: grade {grade:P0}");
            Console.WriteLine($"      {route.Name}: {length:F0} m, {string.Join(", ", kinds.Select(k => k.Value + " " + k.Key))}, steepest metre {grade:P0}");
            points += n;
        }
        Console.WriteLine($"PASS  {HillInflowRoutes.All.Length} routes, {points} mapped samples, all on baked pavement or asphalt");
    }

    // Hours of walking with nobody watching: trips, pace, position, contact boxes.
    static void Flow()
    {
        var scene = new Scene(Far);
        var inflow = scene.Inflow;
        const float dt = 1f/20;
        const int hours = 3;
        int count = inflow.Count;
        var was = new bool[count];
        var last = new Vector2[count];
        var trips = new Dictionary<string, int>();
        int maxTogether = 0, sampled = 0;
        double sum = 0;
        float fastest = 0;
        for (int step = 0; step < hours*3600*20; step++)
        {
            scene.Step(dt);
            int together = 0;
            for (int i = 0; i < count; i++)
            {
                bool on = inflow.Visible(i);
                if (on)
                {
                    together++;
                    var at = inflow.Position(i);
                    var h = Ground.Sample(at.X, at.Y);
                    Check(h.Kind == DriveSurfaceKind.Sidewalk || h.Kind == DriveSurfaceKind.Asphalt || h.Kind == DriveSurfaceKind.Cobble,
                          $"{inflow.Route(i)}: walker at {at.X:F1},{at.Y:F1} stands on {h.Kind}");
                    var body = new DriveObstacle(at.X, at.Y, .23f, .23f, 0);
                    foreach (var o in Ground.Obstacles)
                        if (Abs(o.X-at.X) < 8 && Abs(o.Z-at.Y) < 8 && Hit(body, o))
                            throw new Exception($"{inflow.Route(i)}: walker at {at.X:F1},{at.Y:F1} inside a box at {o.X:F1},{o.Z:F1} {o.HalfWidth:F2}x{o.HalfLength:F2}");
                    if (was[i])
                    {
                        float v = Vector2.Distance(at, last[i]) / dt;
                        fastest = Max(fastest, v);
                        if (v >= 1.65f)
                        {
                            Console.WriteLine($"prev {last[i].X:F3},{last[i].Y:F3} now {at.X:F3},{at.Y:F3} v {v:F2}");
                            throw new Exception($"{inflow.Route(i)}: walker moved at {v:F2} m/s at {at.X:F1},{at.Y:F1}, t={step*dt:F0}");
                        }
                    }
                    else trips[inflow.Route(i)] = trips.GetValueOrDefault(inflow.Route(i)) + 1;
                    last[i] = at;
                }
                was[i] = on;
            }
            if (step % 20 == 0)
            {
                maxTogether = Math.Max(maxTogether, together);
                sum += together;
                sampled++;
            }
        }
        foreach (var route in HillInflowRoutes.All)
        {
            float perHour = trips.GetValueOrDefault(route.Name) / (float)hours;
            Check(perHour >= 2.5f, $"{route.Name}: only {perHour:F1} trips an hour");
            Check(perHour <= 20, $"{route.Name}: {perHour:F1} trips an hour is not a quiet street");
            Console.WriteLine($"      {route.Name}: {perHour:F1} trips an hour from {route.Walkers} walkers");
        }
        double mean = sum / sampled;
        Check(mean > 1 && mean < 3.5, $"Walkers on stage, mean {mean:F1}, is not a quiet street");
        Console.WriteLine($"PASS  {hours} h unobserved: on average {mean:F1}, at most {maxTogether} of {count} walkers on the streets, fastest {fastest:F2} m/s");
    }

    // Watch from places on the hill. Nobody may appear or vanish in view.
    static void Seen()
    {
        var spots = new (string, Vector2)[]
        {
            ("Na Konvářce 60 m above Křížová", new Vector2(60, -1858)),
            ("Na Konvářce upper bend", new Vector2(-33, -1950)),
            ("Pod Závěrkou at the stair top", new Vector2(-78, -1824)),
            ("Pod Závěrkou middle", new Vector2(-30, -1810)),
            ("Pod Děvínem at the junction", new Vector2(-78, -1953)),
            ("Křížová at the Pod Konvářkou stop", new Vector2(95, -1810)),
        };
        int pops = 0, appearances = 0, vanishes = 0;
        var walls = new SightLine(Array.FindAll(Ground.Obstacles, b => b.HalfLength >= 2.6f && b.HalfWidth <= .18f));
        foreach (var (name, at) in spots)
        {
            var scene = new Scene(at);
            const float dt = 1f/30;
            int count = scene.Inflow.Count;
            var was = new bool[count];
            for (int step = 0; step < 2*3600*30; step++)
            {
                scene.Step(dt);
                for (int i = 0; i < count; i++)
                {
                    bool on = scene.Inflow.Visible(i);
                    var p = scene.Inflow.Position(i);
                    float d = Vector2.Distance(p, at);
                    if (on != was[i])
                    {
                        // A change of presence is legal at 120 m, or 45 m away behind a wall.
                        bool hidden = d >= HillInflow.FreeRange ||
                            (d >= HillInflow.WallRange && walls.Fraction(at.X, at.Y, p.X, p.Y) < 1);
                        if (!hidden) pops++;
                        if (on) appearances++; else vanishes++;
                    }
                    was[i] = on;
                    var person = scene.Person(i);
                    if (on && !person.Yielding && Vector2.Distance(person.Position, p) > 1.5f)
                        throw new Exception($"{name}: a {scene.Inflow.Route(i)} resident is {Vector2.Distance(person.Position, p):F2} m from its route");
                }
            }
        }
        Check(pops == 0, $"{pops} walkers appeared or vanished in plain view");
        Check(appearances > 20 && vanishes > 10, "Too few arrivals to judge");
        Console.WriteLine($"PASS  from {spots.Length} vantage points over 12 h: {appearances} arrivals, {vanishes} departures, none in view");
    }
}
