using System;
using System.Collections.Generic;
using System.IO;
using System.Numerics;
using System.Runtime.InteropServices;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

static class Program
{
    static void Check(bool ok, string reason)
    {
        if (!ok) throw new InvalidDataException(reason);
    }

    static void Travel()
    {
        foreach (int sign in new[] { -1, 1 })
        {
            var motion = new GloveMotion(0);
            bool leftOpened = false, rightOpened = false;
            for (int i = 1; i <= 438; ++i)
            {
                var left = motion.Left;
                var right = motion.Right;
                motion.Step(i * sign, .01f);
                float dl = motion.Left.Angle - left.Angle;
                float dr = motion.Right.Angle - right.Angle;
                bool holdLeft = Abs(dl + sign) < .001f, holdRight = Abs(dr - sign) < .001f;
                Check(holdLeft || holdRight, "Both hands sliding at low speed");
                if (i <= 22) Check(holdLeft && holdRight, "Loose steering at centre");
                leftOpened |= motion.Left.Open > .9f;
                rightOpened |= motion.Right.Open > .9f;
            }
            Check(leftOpened && rightOpened, "No grip transfer at full lock");
            for (int i = 0; i < 30; ++i) motion.Step(438 * sign, .01f);
            Check(motion.Left.Open == 0 && motion.Right.Open == 0, "Stationary wheel");
        }
        Console.WriteLine("PASS  two-hand hold, alternating return strokes, grip closes at rest");
    }

    static void Steering()
    {
        foreach (int fps in new[] { 15, 30, 60, 120, 144 })
        {
            var car = new DriveModel();
            car.SetEnvironment((x, z) => new DriveSurface(0));
            var motion = new GloveMotion(0);
            float dt = 1f / fps;
            foreach (int key in new[] { 1, -1, 0 })
            {
                for (int i = 0; i < fps; ++i)
                {
                    var left = motion.Left;
                    var right = motion.Right;
                    car.Step(dt, 0, 0, key, true);
                    float wheel = new CabinReadings(car, false, false, false).Wheel;
                    motion.Step(wheel, dt);
                    void Test(GloveMotion.Grip before, GloveMotion.Grip now)
                    {
                        Check(Abs(now.Angle - before.Angle) <= 410 * dt + .001f, "Wrist jump");
                        Check(Abs(now.Open - before.Open) <= 11 * dt + .001f, "Finger jump");
                        Check(Abs(now.Angle) < 43 && now.Open >= 0 && now.Open <= 1, "Overextended");
                        var sleeve = new GloveMotion.Pose(now).Sleeve;
                        var elbow = sleeve.Point + Vector3.Transform(-.270f * Vector3.UnitY, sleeve.Rotation);
                        float length = Vector3.Distance(elbow, new Vector3(.178f, -.103f, -.512f));
                        Check(Abs(length - .285f) < .0001f && elbow.Y < sleeve.Point.Y, "Elbow solve");
                    }
                    Test(left, motion.Left);
                    Test(right, motion.Right);
                }
                if (key != 0)
                    Check(car.SteerAngle * key > 36 && (motion.Left.Angle - motion.Right.Angle) * key > 14,
                          "Missed the turn");
            }
            Check(Abs(motion.Left.Angle - 14) < .01f && Abs(motion.Right.Angle - 12) < .01f,
                  "Wheel centred but the grip drifted");
        }
        Console.WriteLine("PASS  GT 12:1 steering through both stops and back at 15–144 Hz");
    }

    static void Mesh()
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory != null && !Directory.Exists(Path.Combine(directory.FullName, "Assets", "PragueDrive")))
            directory = directory.Parent;
        if (directory == null) throw new DirectoryNotFoundException("Unity project");
        string art = Path.Combine(directory.FullName, "Assets/PragueDrive/Resources/Cabin");
        Check(File.Exists(Path.Combine(art, "Nappa.png")), "Missing cloth and leather");
        var fields = new JsonSerializerOptions { IncludeFields = true };
        var parts = new HashSet<string>();
        MeshPack.Read(File.ReadAllBytes(Path.Combine(art, "Glove.bytes")),
            json => JsonSerializer.Deserialize<MeshPack.Manifest>(json, fields), mesh =>
        {
            var info = mesh.Info;
            Check(parts.Add(info.part + "/" + info.name), "Duplicate part");
            Check(info.hasColor && info.hasUV && info.texture == "Cabin/Nappa" && info.mode == "solid",
                  "Missing glove material");
            foreach (var uv in mesh.UVs) Check(uv >= 0 && uv <= 1, "Texture bleed");
            var vertices = MemoryMarshal.Cast<float, Vector3>(mesh.Positions);
            if (info.part == "sleeve")
            {
                // At the deepest glance the bottom edge is 47 degrees down.
                // Check even the upper side of the sleeve's hidden end ring.
                var tilt = Quaternion.CreateFromAxisAngle(Vector3.UnitX, 23 * PI / 180);
                for (int angle = -43; angle <= 43; ++angle)
                {
                    var wrist = new GloveMotion.Pose(new GloveMotion.Grip(angle)).Sleeve;
                    foreach (var v in vertices)
                    {
                        var arm = wrist.Point + Vector3.Transform(v, wrist.Rotation);
                        Check(arm.X < .320f, "Through the door");
                        if (v.Y > -.39f) continue;
                        var p = Vector3.Transform(arm, tilt) - new Vector3(0, .286f, -.428f);
                        Check(-p.Y > Tan(47 * PI / 180) * Sqrt(p.X * p.X + p.Z * p.Z), "Sleeve end visible");
                    }
                }
                return;
            }
            if (info.name != "nappa") return;
            foreach (float open in new[] { 0f, .5f, 1f })
            {
                var pose = new GloveMotion.Pose(new GloveMotion.Grip(0, open));
                var joint = info.part switch
                {
                    "hand" => pose.Palm, "fingers" => pose.Fingers, "thumb" => pose.Thumb,
                    _ => throw new InvalidDataException("Unknown glove part")
                };
                float nearest = float.PositiveInfinity;
                foreach (var point in vertices)
                {
                    var p = joint.Point + Vector3.Transform(point, joint.Rotation);
                    float r = Sqrt(p.X * p.X + p.Y * p.Y);
                    float gap = r - .176f;
                    nearest = Min(nearest, Sqrt(gap * gap + p.Z * p.Z));
                    Check(p.Z < .044f, "Touches column switch");
                    Check(r > .177f || p.Z < .010f || p.Z > .0215f, "Through a dished spoke");
                }
                Check(nearest >= .014f, "Through the 15 mm timber");
                if (open == 0) Check(nearest < .015f, "Floating grip");
                if (open == 1 && info.part != "hand") Check(nearest > .016f, "No clearance on release");
            }
        });
        Check(parts.SetEquals(new[] { "hand/nappa", "hand/brass", "fingers/nappa", "thumb/nappa", "sleeve/worsted" }),
              "Incomplete glove");
        Console.WriteLine("PASS  grip contact, spoke and stalk clearance, hidden sleeve ends and door trim");
    }

    static void Main()
    {
        Travel();
        Steering();
        Mesh();
    }
}
