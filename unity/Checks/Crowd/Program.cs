using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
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

    static void Pavement()
    {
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
            Check(yielded, "Missed GT approach");
            for (int tick=0; tick<100; tick++)
                Street.Step(new StreetLife.Vehicle(center.X+54, center.Y+54, 0, 0), .08f);
            Check(!subject.Yielding && subject.Visible, "Could not rejoin pavement");
        }
        Check(nearest > 2.45f*2.45f, "Retreat inside tram envelope");
        Console.WriteLine($"PASS  {attempts} approaches, {samples} yielding poses, nearest tram sample {Sqrt(nearest):0.00} m, {obscured} occlusion fallbacks");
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

    static void Main(string[] args)
    {
        if (args.Length == 2 && args[0] == "--pose")
        {
            float seconds = float.Parse(args[1], CultureInfo.InvariantCulture);
            Console.WriteLine(JsonSerializer.Serialize(Map.Starts.Select(p=>Snapshot(p,seconds))));
            return;
        }
        Wardrobe();
        Pavement();
        Walk();
        Yield();
        Approaches();
    }
}
