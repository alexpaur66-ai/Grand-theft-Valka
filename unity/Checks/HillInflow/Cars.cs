using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using PragueDrive;
using static System.MathF;

static partial class Program
{
    static DriveObstacle[] Others() => new DriveObstacle[16];

    // Station of lane i, read independently from the CSV text.
    static List<Vector2>[] LanePoints()
    {
        var lanes = new List<List<Vector2>>();
        foreach (string line in Hill.Split('\n', StringSplitOptions.RemoveEmptyEntries))
        {
            if (line[0] == '@') lanes.Add(new List<Vector2>());
            else if (lanes.Count > 0)
            {
                var f = line.Split(',');
                lanes[^1].Add(new Vector2(float.Parse(f[0]), float.Parse(f[1])));
            }
        }
        return lanes.ToArray();
    }

    // Walk each lane at one-metre steps with a car-sized box and report the trouble spots.
    static void Audit()
    {
        var lanes = LanePoints();
        string[] names = Hill.Split('\n').Where(l => l.StartsWith("@")).ToArray();
        for (int n = 0; n < lanes.Length; n++)
        {
            var p = lanes[n];
            float cross = 0, grade = 0, twist = 0;
            for (int i = 1; i < p.Count-1; i++)
            {
                var d = p[i+1]-p[i-1];
                float yaw = Atan2(d.X, d.Y)*180/PI;
                var b = new DriveObstacle(p[i].X, p[i].Y, .90f, 2.15f, yaw);
                string trouble = "";
                foreach (var o in Ground.Obstacles)
                    if (Abs(o.X-b.X) < 10 && Abs(o.Z-b.Z) < 10 && Hit(in b, in o)) { trouble += $" box {o.X:F1},{o.Z:F1} {o.HalfWidth:F2}x{o.HalfLength:F2}"; break; }
                float xs = 0, zs = 0, warp = 0;
                for (int j = 0; j < 4; j++)
                {
                    float u = j < 2 ? -.68f : .68f, v = (j&1) == 0 ? -1.25f : 1.25f;
                    var w = Ground.Sample(b.X+b.C*u+b.S*v, b.Z-b.S*u+b.C*v);
                    if (w.Kind != DriveSurfaceKind.Asphalt) trouble += " " + w.Kind;
                    xs += w.Height/(4*u); zs += w.Height/(4*v); warp += Sign(u*v)*w.Height*.25f;
                }
                cross = Max(cross, Abs(xs)); grade = Max(grade, Abs(zs)); twist = Max(twist, Abs(warp));
                if (Abs(xs) > .12f || Abs(zs) > .18f || Abs(warp) > .018f) trouble += $" cross {xs:P0} grade {zs:P0} twist {warp*1000:F0} mm";
                if (trouble != "") Console.WriteLine($"{names[n].Split(',')[0]} m{i} ({p[i].X:F1},{p[i].Y:F1}):{trouble}");
            }
            Console.WriteLine($"{names[n].Split(',')[0]}: {p.Count-1} m, worst cross {cross:P1}, grade {grade:P1}, twist {twist*1000:F1} mm");
        }
    }

    // Hours of rare cars with the GT far away: trips, quiet spells, ground contact.
    static void Cars()
    {
        var ground = Ground;
        var others = Others();
        var hill = new HillClimb(Hill, ground, others, new DriveObstacle[220]);
        Check(hill.Count == 3, "Expected the climb and two Pod Závěrkou lanes");
        Check(hill.Boxes.Length == others.Length + 3, "Combined box array has the wrong size");
        var boxes = hill.Boxes;
        var gt = Parked(Far);
        const float dt = 1f/30;
        const int hours = 3;
        var on = new bool[3];
        var born = new float[3];
        var gone = new float[3];
        var trips = new int[3];
        var shortest = new float[] { 1e9f, 1e9f, 1e9f };
        float cross = 0, grade = 0, twist = 0, worstSpeed = 0;
        int poses = 0;
        bool exclusive = true;
        for (int step = 0; step < hours*3600*30; step++)
        {
            float now = step*dt;
            hill.Step(gt, dt);
            Check(ReferenceEquals(boxes, hill.Boxes), "Combined array replaced");
            int active = 0;
            for (int i = 0; i < 3; i++)
            {
                var b = hill.Traffic.Boxes[i];
                Check(boxes[others.Length+i].X == b.X && boxes[others.Length+i].Z == b.Z,
                      "Combined array is out of step with the lanes");
                bool live = b.HalfWidth > 0;
                if (live && !on[i])
                {
                    born[i] = now;
                    trips[i]++;
                    if (gone[i] > 0) shortest[i] = Min(shortest[i], now-gone[i]);
                }
                if (!live && on[i]) gone[i] = now;
                on[i] = live;
                if (!live) continue;
                if (i > 0) active++;
                worstSpeed = Max(worstSpeed, hill.Traffic.Speed(i));
                if (step % 3 != 0) continue;
                poses++;
                foreach (var o in ground.Obstacles)
                    if (Hit(in b, in o)) throw new Exception($"{hill.Name(i)} hits a static box at {b.X:F1},{b.Z:F1}");
                float xSlope = 0, zSlope = 0, warp = 0;
                for (int j = 0; j < 4; j++)
                {
                    float u = j < 2 ? -.68f : .68f, v = (j&1) == 0 ? -1.25f : 1.25f;
                    var wheel = ground.Sample(b.X+b.C*u+b.S*v, b.Z-b.S*u+b.C*v);
                    Check(wheel.Kind == DriveSurfaceKind.Asphalt, $"{hill.Name(i)}: tyre left asphalt at {b.X:F1},{b.Z:F1}");
                    xSlope += wheel.Height / (4*u);
                    zSlope += wheel.Height / (4*v);
                    warp += Sign(u*v)*wheel.Height*.25f;
                }
                cross = Max(cross, Abs(xSlope));
                grade = Max(grade, Abs(zSlope));
                twist = Max(twist, Abs(warp));
            }
            exclusive &= active <= 1;
        }
                Check(exclusive, "Both Pod Závěrkou cars were on the street together");
        // The same limits as Checks/Traffic for the main lanes.
        Check(cross <= .12f && grade <= .18f && twist <= .018f,
              $"Unsuitable ground, cross {cross:P1}, grade {grade:P1}, twist {twist*1000:F1} mm");
        Check(trips[0] >= 3*5 && trips[0] <= 3*12, $"{trips[0]} climbs in {hours} h is not rare");
        for (int i = 1; i < 3; i++) Check(trips[i] >= 3 && trips[i] <= 3*4, $"{trips[i]} {hill.Name(i)} drives in {hours} h");
        Check(shortest[0] >= 240 && shortest[1] >= 900 && shortest[2] >= 900, "A car returned before its quiet spell ended");
        Check(worstSpeed < 9, $"A hill car reached {worstSpeed:F1} m/s");
        Console.WriteLine($"      climb {trips[0]/(float)hours:F1} an hour, Pod Závěrkou in {trips[1]/(float)hours:F1}, out {trips[2]/(float)hours:F1}; quietest gap {shortest[0]:F0}/{shortest[1]:F0}/{shortest[2]:F0} s");
        Console.WriteLine($"PASS  {hours} h of rare cars: {poses} poses on asphalt and clear of every static box, crossfall {cross:P1}, grade {grade:P1}, twist {twist*1000:F1} mm, top speed {worstSpeed:F1} m/s");
    }

    // A person in the lane stops the car, and it goes on when they leave.
    // A GT in the lane stops it too, without contact.
    static void Waits()
    {
        var lanes = LanePoints();
        for (int lane = 0; lane < 3; lane++)
        {
            foreach (bool person in new[] { true, false })
            {
                var others = Others();
                var people = new DriveObstacle[220];
                var gt = Parked(Far);
                var hill = new HillClimb(Hill, Ground, others, people, seed: 7 + lane);
                int at = (int)(lanes[lane].Count * .55f);
                var spot = lanes[lane][at];
                var ahead = lanes[lane][at+1];
                float yaw = Atan2(ahead.X-spot.X, ahead.Y-spot.Y) * 180/PI;
                var block = person ? new DriveObstacle(spot.X, spot.Y, .23f, .23f, 0) : default;
                var gtBox = new DriveObstacle(spot.X, spot.Y, DriveModel.HalfWidth, DriveModel.HalfLength, yaw);
                                float stoppedFor = 0, released = -1, nearest = 1e9f;
                bool moved = false, arrived = false;
                for (int step = 0; step < 30*2400 && !moved; step++)
                {
                    float t = step/30f;
                    bool holding = released < 0;
                    if (person) people[10] = holding ? block : default;
                    else if (holding && arrived) gt.Reset(spot.X, spot.Y, yaw);
                    else gt.Reset(Far.X, Far.Y, 0);
                    hill.Step(gt, 1f/30);
                    var b = hill.Traffic.Boxes[lane];
                    if (b.HalfWidth <= 0) continue;
                    float d = Sqrt((b.X-spot.X)*(b.X-spot.X) + (b.Z-spot.Y)*(b.Z-spot.Y));
                    // A GT drives up the street and stops ahead of a car that is out of its sight.
                    arrived |= d < 45;
                    if (holding)
                    {
                        Check(!(person ? Hit(in b, in block) : Hit(in b, in gtBox)), $"{hill.Name(lane)} drove into the {(person ? "person" : "GT")}");
                        if (d < 12 && hill.Traffic.Speed(lane) < .02f) stoppedFor += 1f/30;
                        if (d < 12) nearest = Min(nearest, d);
                        if (stoppedFor > 8) released = t;
                    }
                    else if (hill.Traffic.Speed(lane) > 1) moved = true;
                }
                Check(released >= 0, $"{hill.Name(lane)} did not stop for the {(person ? "person" : "GT")}");
                Check(moved, $"{hill.Name(lane)} did not move on");
                Check(nearest >= (person ? 1.2f : 3.0f), $"{hill.Name(lane)} stopped only {nearest:F2} m from the {(person ? "person" : "GT")}");
            }
        }
        Console.WriteLine("PASS  each lane stops short of a person or a GT in its way and moves on after");
    }
}
