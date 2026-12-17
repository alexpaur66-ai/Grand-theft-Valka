using System;
using System.Collections.Generic;
using System.IO;
using System.Numerics;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

// Inspect the actual support points in this test assembly only.
namespace PragueDrive
{
    public sealed partial class WalkModel
    {
        internal static ReadOnlySpan<Vector3> DoorProfile => SaloonDoor;
        internal const float SwingPad = DoorSweepPad;
    }
}

static partial class Program
{
    // A convex hull is the intersection of the half-spaces defined by its
    // supporting planes. Enumerating triples is small for this 19-point cage.
    static void SaloonFit(string path)
    {
        var door = new HashSet<Vector3>();
        var names = new HashSet<string>();
        var json = new JsonSerializerOptions { IncludeFields = true };
        MeshPack.Read(File.ReadAllBytes(path), s => JsonSerializer.Deserialize<MeshPack.Manifest>(s, json), batch =>
        {
            if (batch.Info.part != "doorL") return;
            names.Add(batch.Info.name);
            var v = batch.Positions;
            for (int i = 0; i < v.Length; i += 3)
                door.Add(new Vector3(v[i], v[i+1], v[i+2]));
        });
        Check(names.SetEquals(new[] { "Paint", "Trim", "Glass", "Mirror" }), "Unexpected saloon door groups");
        var hull = WalkModel.DoorProfile;
        foreach (var v in hull)
            Check(v.Length() <= 1.53f && 2*v.Length()*Sin(PI/360) < WalkModel.SwingPad,
                "Saloon door can escape the midpoint padding or broad phase");

        int planes = 0;
        float gap = float.MaxValue;
        for (int i = 0; i < hull.Length; i++)
        for (int j = 0; j < i; j++)
        for (int k = 0; k < j; k++)
        {
            Vector3 a = hull[i], n = Vector3.Cross(hull[j]-a, hull[k]-a);
            if (n.LengthSquared() < 1e-14f) continue;
            n = Vector3.Normalize(n);
            float low = 0, high = 0;
            foreach (var p in hull)
            {
                float d = Vector3.Dot(n, p-a);
                low = Min(d, low);
                high = Max(d, high);
            }
            if (low < -1e-6f && high > 1e-6f) continue;
            if (high > -low) n = -n;
            planes++;
            foreach (var p in door) gap = Min(gap, Vector3.Dot(n, a-p));
        }
        Check(planes >= 4 && gap >= 0, $"Door outside the swept hull by {-gap*1000:F3} mm");
        Console.WriteLine($"PASS  Saloon door, {door.Count} unique mesh positions in sweep hull, {gap*1000:F3} mm minimum inset");
        SaloonGrades(door);
    }

    static void SaloonGrades(HashSet<Vector3> door)
    {
        var car = Car();
        Check(car.TrySwitchVehicle(VehicleBody.Saloon), "Select saloon on grade");
        float first = 1, last = 0;
        foreach (int yaw in new[] { 0, 45, 131, -170 })
        foreach (int grade in new[] { -1, 1 })
        foreach (int kerb in new[] { -1, 1 })
        {
            const float rad = PI/180;
            Vector2 forward = new(Sin(yaw*rad), Cos(yaw*rad)), right = new(forward.Y, -forward.X);
            DriveSurface Slope(float x, float z)
            {
                var p = new Vector2(x, z);
                return new DriveSurface(.15f*grade*Vector2.Dot(p, forward) +
                    (kerb*Vector2.Dot(p, right) > .35f ? .14f : 0));
            }

            car.SetEnvironment(Slope);
            car.Reset(0, 0, yaw);
            var fence = -1.50f*right + forward;
            var wall = new DriveObstacle(fence.X, fence.Y, .025f, .60f, yaw);
            var walk = new WalkModel(Slope, new[] { wall });
            Check(walk.TryExit(car) && Abs(car.Pitch) > 7 && Abs(car.Roll) > 4 &&
                Vector2.Dot(Position(walk), right) < 0, "Grade and kerb setup");
            float pocket = walk.GtClearance(false);
            walk.Arrive(car, -1.60f*right - .44f*forward, yaw);
            float limit = walk.GtClearance(false);
            Check(limit > .35f && limit < 1, $"Missed fence at {yaw}: {limit*68}°");
            first = Min(first, limit);
            last = Max(last, limit);

            // Independent reference: Rodrigues about the tilted door axis,
            // roll and pitch around the 508 mm suspension pivot, then yaw.
            Vector3 axis = Vector3.Normalize(new Vector3(0, .99364f, .11261f));
            float r = car.Roll*rad, t = car.Pitch*rad;
            var pocketCenter = -1.34f*right + .02f*forward;
            bool hitsBeyondLimit = false;
            for (int half = 0; half <= 136; half++)
            {
                float degrees = half*.5f, angle = degrees*rad;
                foreach (var v in door)
                {
                    var p = new Vector3(-.810f, .240f-.508f, .800f) + v*Cos(angle) +
                        Vector3.Cross(axis,v)*Sin(angle) + axis*Vector3.Dot(v,axis)*(1-Cos(angle));
                    float x = p.X*Cos(r) - p.Y*Sin(r);
                    float z = p.Z*Cos(t) + (p.X*Sin(r) + p.Y*Cos(r))*Sin(t);
                    bool hit = Abs(x+1.50f) < .025f && Abs(z-1) < .60f;
                    if (degrees <= limit*68+.0001f) Check(!hit, "Tilted door crossed the fence");
                    hitsBeyondLimit |= hit;
                    if (degrees <= pocket*68+.0001f)
                    {
                        var d = x*right + z*forward - pocketCenter;
                        Check(Max(Abs(d.X), Abs(d.Y)) > .28f, "Tilted door entered walker square");
                    }
                }
            }
            Check(hitsBeyondLimit && walk.TryEnter(), "Unreachable seat or missing negative control");
        }
        Check(first < last, "Kerb and slope failed to affect door opening");
        Console.WriteLine($"PASS  ±15% grade, 140 mm kerb, oblique fence, safe opening {first*68:F0}–{last*68:F0}°");
    }
}
