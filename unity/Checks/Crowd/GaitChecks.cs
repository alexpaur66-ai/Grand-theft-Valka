using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Numerics;
using PragueDrive;
using static System.MathF;

internal static class GaitChecks
{
    const float Frame = 1f/60, Leg = .432f;

    struct Contact
    {
        internal bool Planted;
        internal Vector3 Heel, Toe, Offset;
        internal float Slide;
    }

    static void Check(bool ok, string message)
    {
        if (!ok) throw new InvalidDataException(message);
    }

    static (Vector3 Heel, Vector3 Toe) Sole(Stride pose, Stride.Joint shoe) =>
        (pose.World(shoe.Point + Vector3.Transform(new Vector3(0,-.086f,-.066f), shoe.Rotation)),
         pose.World(shoe.Point + Vector3.Transform(new Vector3(0,-.086f,.166f), shoe.Rotation)));

    static float Gap((Vector3 Heel, Vector3 Toe) sole, DistrictGround ground) =>
        Min(sole.Heel.Y - ground.Sample(sole.Heel.X, sole.Heel.Z).Height,
            sole.Toe.Y - ground.Sample(sole.Toe.X, sole.Toe.Z).Height);

    static void Stance(ref Contact track, (Vector3 Heel, Vector3 Toe) sole,
                       bool planted, List<float> slides)
    {
        if (planted && track.Planted)
        {
            Vector3 move = sole.Toe.Y < sole.Heel.Y ? sole.Toe-track.Toe : sole.Heel-track.Heel;
            track.Slide += Sqrt(move.X*move.X + move.Z*move.Z);
        }
        if (!planted && track.Planted)
        {
            slides.Add(track.Slide);
            track.Slide = 0;
        }
        track.Planted = planted;
        track.Heel = sole.Heel;
        track.Toe = sole.Toe;
    }

    static void LegPose(Stride pose, Stride.Joint[] original, int hip)
    {
        Vector3 upper = pose.Joints[hip+1].Point-pose.Joints[hip].Point;
        Vector3 lower = pose.Joints[hip+2].Point-pose.Joints[hip+1].Point;
        Check(Abs(upper.Length()-Leg) < .0001f && Abs(lower.Length()-Leg) < .0001f,
              "Pavement correction changed a leg's length");
        Check(Vector3.Dot(Vector3.Normalize(upper),
                  Vector3.Transform(-Vector3.UnitY, pose.Joints[hip].Rotation)) > .9999f &&
              Vector3.Dot(Vector3.Normalize(lower),
                  Vector3.Transform(-Vector3.UnitY, pose.Joints[hip+1].Rotation)) > .9999f,
              "A corrected bone points away from its joint");
        Check(pose.Joints[hip].Point.X == original[hip].Point.X &&
              pose.Joints[hip].Point.Z == original[hip].Point.Z &&
              pose.Joints[hip+2].Rotation == original[hip+2].Rotation,
              "Pavement correction moved a hip sideways or rotated the shoe");
    }

    static void Motions(StreetLife street, DriveModel car, FreeDriveMap map, int hz)
    {
        float dt = 1f/hz;
        var pose = new Stride();
        var gait = new PavementGait(street.Residents.Length);
        var original = new Stride.Joint[Stride.Bind.Length];
        var before = new Contact[street.Residents.Length,2];
        var after = new Contact[street.Residents.Length,2];
        var rawSlides = new List<float>();
        var correctedSlides = new List<float>();
        long allocated = 0;
        foreach (var start in map.Starts)
        {
            car.Reset(start.X, start.Z, start.Yaw);
            street.Reset(car);
            gait.Reset();
            Array.Clear(before, 0, before.Length);
            Array.Clear(after, 0, after.Length);
            for (int f=0; f<10*hz; f++)
            {
                street.Step(car, dt);
                for (int i=0; i<street.Residents.Length; i++)
                {
                    var person = street.Residents[i];
                    if (!person.Visible)
                    {
                        gait.Forget(i);
                        before[i,0] = before[i,1] = after[i,0] = after[i,1] = default;
                        continue;
                    }
                    // Exercise the carry pose as well as the dry leg solve.
                    pose.Solve(street, person, .65f, 1);
                    Vector3 grip = pose.UmbrellaWorld;
                    Array.Copy(pose.Joints, original, original.Length);
                    long bytes = GC.GetAllocatedBytesForCurrentThread();
                    gait.Apply(pose, street, i, dt);
                    if (f >= hz) allocated += GC.GetAllocatedBytesForCurrentThread()-bytes;
                    bool closeWalker = person.Role == 0 && person.DistanceSquared < PavementGait.OuterRange*PavementGait.OuterRange;
                    float drop = original[0].Point.Y-pose.Joints[0].Point.Y;
                    Check(drop >= 0 && drop <= PavementGait.MaxDrop+.000001f, "Body dropped outside the gait limit");
                    Vector3 movedGrip = grip - Vector3.UnitY*(drop*pose.Scale.Y);
                    Check(Vector3.Distance(pose.UmbrellaWorld, movedGrip) < .00001f,
                          "Umbrella grip failed to follow the hand");
                    for (int j=0; j<original.Length; j++)
                    {
                        if (closeWalker && (j is >=9 and <=11 || j is >=15 and <=17)) continue;
                        Vector3 expected = original[j].Point-Vector3.UnitY*drop;
                        if (!closeWalker) Check(drop == 0, "Pavement correction changed an inactive pose");
                        Check(Vector3.Distance(pose.Joints[j].Point, expected) < .000001f &&
                              pose.Joints[j].Rotation == original[j].Rotation,
                              "A joint failed to follow the bounded body adjustment");
                    }
                    for (int foot=0; foot<2; foot++)
                    {
                        if (!closeWalker)
                        {
                            before[i,foot] = after[i,foot] = default;
                            continue;
                        }
                        int hip = 9+6*foot;
                        LegPose(pose, original, hip);
                        var raw = Sole(pose, original[hip+2]);
                        var corrected = Sole(pose, pose.Joints[hip+2]);
                        Vector3 offset = corrected.Heel - raw.Heel;
                        Check(Sqrt(offset.X*offset.X + offset.Z*offset.Z) <= PavementGait.MaxDrift+.001f,
                              "Pavement correction exceeded its horizontal bound");
                        bool planted = pose.Contact(foot) > .98f;
                        if (planted)
                        {
                            float gap = Gap(corrected, street.Ground);
                            Check(gap >= -.010f && gap < .020f, "Corrected stance left the pavement grade");
                        }
                        ref Contact track = ref after[i,foot];
                        if (track.Planted && planted)
                            Check(Vector3.Distance(offset, track.Offset) < (hz == 10 ? .065f : .04f), "Planted shoe jumped on the next frame");
                        Stance(ref before[i,foot], raw, planted, rawSlides);
                        Stance(ref track, corrected, planted, correctedSlides);
                        track.Offset = offset;
                    }
                }
            }
        }
        Check(allocated == 0, "Pavement correction allocated during live steps");
        rawSlides.Sort();
        correctedSlides.Sort();
        Check(correctedSlides.Count == rawSlides.Count && rawSlides.Count > 200, "Incomplete stance comparison");
        int percentile = (int)(.95f*rawSlides.Count);
        float raw95 = rawSlides[percentile], corrected95 = correctedSlides[percentile];
        Check(corrected95 < .65f*raw95, "Near stance travel did not improve");
        Console.WriteLine($"PASS  {rawSlides.Count} live walking stances at {hz} Hz, slide p95 {100*raw95:0.0} → {100*corrected95:0.0} cm, zero allocated bytes");
    }

    static void Lifecycle(StreetLife street, DriveModel car)
    {
        int index = Array.FindIndex(street.Residents, person => person.Role == 0 && person.Style == 8);
        var walker = street.Residents[index];
        var pose = new Stride();
        var gait = new PavementGait(street.Residents.Length);
        var held = new Stride.Joint[Stride.Bind.Length];
        var eye = new DriveObstacle(walker.End.X, walker.End.Y-4, .28f, .28f, 0);
        car.Reset(walker.End.X-40, walker.End.Y-40, 0);
        street.Reset(car);
        void AcquireCorrection()
        {
            for (int i=0; i<8*60; i++)
            {
                street.Step(car, Frame, eye);
                if (!walker.Visible)
                {
                    gait.Forget(index);
                    continue;
                }
                pose.Solve(street, walker);
                Vector3 foot = pose.Joints[11].Point;
                gait.Apply(pose, street, index, Frame);
                if (Vector3.Distance(foot, pose.Joints[11].Point) <= .01f) continue;
                Array.Copy(pose.Joints, held, held.Length);
                return;
            }
            throw new InvalidDataException("Lifecycle test never established a foot correction");
        }

        AcquireCorrection();
        for (int i=0; i<3; i++)
        {
            street.Step(car, 0, eye);
            pose.Solve(street, walker);
            gait.Apply(pose, street, index, 0);
            for (int n=0; n<held.Length; n++)
                Check(pose.Joints[n].Point == held[n].Point && pose.Joints[n].Rotation == held[n].Rotation,
                      "A paused correction moved");
        }
        gait.Reset();
        pose.Solve(street, walker);
        Array.Copy(pose.Joints, held, held.Length);
        gait.Apply(pose, street, index, 0);
        for (int n=0; n<held.Length; n++)
            Check(pose.Joints[n].Point == held[n].Point && pose.Joints[n].Rotation == held[n].Rotation,
                  "Reset retained a foot correction");

        AcquireCorrection();
        street.Step(car, 0, new DriveObstacle(eye.X+220, eye.Z, .28f, .28f, 0));
        Check(!walker.Visible, "Lifecycle test did not leave the visible crowd");
        gait.Forget(index);
        street.Step(car, 0, eye);
        Check(walker.Visible, "Lifecycle test did not return to the visible crowd");
        pose.Solve(street, walker);
        Array.Copy(pose.Joints, held, held.Length);
        gait.Apply(pose, street, index, Frame);
        for (int n=0; n<held.Length; n++)
            Check(pose.Joints[n].Point == held[n].Point && pose.Joints[n].Rotation == held[n].Rotation,
                  "Returning resident used a hidden pose");
        Console.WriteLine("PASS  pavement correction holds on pause and clears on cull and reset");
    }

    static StreetLife KerbStreet()
    {
        using var data = new MemoryStream();
        using (var compressed = new GZipStream(data, CompressionMode.Compress, leaveOpen:true))
        using (var writer = new BinaryWriter(compressed))
        {
            writer.Write(0x31304750);
            writer.Write(2);
            writer.Write(0);
            void Surface(DriveSurfaceKind kind, float y, float a, float b)
            {
                writer.Write((byte)kind);
                writer.Write(2);
                foreach (float v in new[] { a,y,-4, b,y,-4, a,y,4, b,y,4, a,y,4, b,y,-4 }) writer.Write(v);
            }
            Surface(DriveSurfaceKind.Asphalt, 0, -4, 0);
            Surface(DriveSurfaceKind.Sidewalk, .14f, 0, 4);
        }
        const string csv = "style,role,height,build,speed,start,x0,z0,x1,z1,heading,phase\n0,0,1,1,1.4,.25,1.4,0,-1.4,0,0,.5";
        return new StreetLife(csv, new DistrictGround(data.ToArray()), "x,z\n20,20\n20,30");
    }

    static void Kerb(DriveModel car, int hz)
    {
        var street = KerbStreet();
        var pose = new Stride();
        var gait = new PavementGait(1);
        var person = street.Residents[0];
        car.Reset(0, -18, 0);
        street.Reset(car);
        var eye = new DriveObstacle(.6f, 3, .28f, .28f, 0);
        bool crossed = false;
        for (int i=0; i<10*hz; i++)
        {
            street.Step(car, 1f/hz, eye);
            pose.Solve(street, person);
            var rawLeft = Sole(pose, pose.Joints[11]);
            var rawRight = Sole(pose, pose.Joints[17]);
            gait.Apply(pose, street, 0, 1f/hz);
            for (int k=0; k<2; k++)
            {
                var raw = k == 0 ? rawLeft : rawRight;
                var corrected = Sole(pose, pose.Joints[11+6*k]);
                crossed |= street.Ground.Sample(raw.Heel.X, raw.Heel.Z).Kind !=
                           street.Ground.Sample(raw.Toe.X, raw.Toe.Z).Kind;
                Check(Gap(corrected, street.Ground) >= Min(-.01f, Gap(raw, street.Ground)-.003f),
                      "Pavement correction pushed a shoe into the kerb");
            }
        }
        Check(crossed, "Kerb test did not cross two ground surfaces");
        Console.WriteLine($"PASS  a shoe crossing a 14 cm kerb retains its pavement clearance at {hz} Hz");
    }

    internal static void Run(StreetLife street, DriveModel car, FreeDriveMap map)
    {
        Motions(street, car, map, 60);
        Motions(street, car, map, 10);
        Lifecycle(street, car);
        Kerb(car, 60);
        Kerb(car, 10);
    }
}
