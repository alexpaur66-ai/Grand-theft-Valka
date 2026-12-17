using System;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// City drivers react to the GT: hit cars shove, twist, stop and honk, then
// settle back into their lane; a GT left in the way gets a horn.
static partial class Program
{
    static void Reactions()
    {
        var (hits, shove, twist, horn) = Collide(reactions: true, TrafficTemper.Normal);
        Check(hits >= 1 && horn >= .7f, $"Hit car did not react: {hits} hits, horn {horn:F2} s");
        Check(Abs(shove) > .05f || Abs(twist) > 1, "Hit car did not move off its lane");
        var calm = Collide(reactions: true, TrafficTemper.Calm);
        var hot = Collide(reactions: true, TrafficTemper.Hot);
        Check(Abs(hot.Shove) + Abs(hot.Twist)/10 > Abs(calm.Shove) + Abs(calm.Twist)/10, "Hot drivers are not shoved further than calm ones");
        var off = Collide(reactions: false, TrafficTemper.Normal);
        Check(off.Hits == 0 && off.Horn == 0 && off.Shove == 0 && off.Twist == 0, "Reactions leaked into default traffic");

        float dodge = Swerve();
        float normal = Blocked(TrafficTemper.Normal), patient = Blocked(TrafficTemper.Calm), quick = Blocked(TrafficTemper.Hot);
        Check(quick < normal && normal < patient, $"Horn patience out of order: {quick:F2} {normal:F2} {patient:F2}");

        var data = new float[TrafficHorn.Length(48000, TrafficHorn.Long)];
        TrafficHorn.Render(data, 48000, TrafficHorn.Long);
        float peak = 0;
        foreach (float sample in data) peak = Max(peak, Abs(sample));
        Check(peak > .2f && peak <= .43f && data[0] == 0 && Abs(data[^1]) < 1e-4f, "Horn clip level or ends");

        Console.WriteLine($"PASS  hit car shoved {shove:F2} m, twisted {twist:F1}°, horn {horn:F2} s, back in lane; " +
                          $"swerve {dodge:F2} m, blocked horn after {quick:F1}/{normal:F1}/{patient:F1} s hot/normal/calm");
    }

    // Drive into the oncoming car that waits for the GT, off-centre and
    // slightly angled. Returns the largest displacement and the first horn.
    static (int Hits, float Shove, float Twist, float Horn) Collide(bool reactions, TrafficTemper temper)
    {
        var vehicles = new StreetVehicles(new StreetTram(Rail), Ground, Lanes);
        var traffic = vehicles.Traffic;
        traffic.Reactions = reactions;
        traffic.Temper = temper;
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        gt.SetMovingObstacles(vehicles.Boxes);
        Vector2 target = Point(2, 70);
        float yaw = traffic.Yaw(2) + 180;
        Vector2 right = new Vector2(Cos(yaw*PI/180), -Sin(yaw*PI/180));
        target += right*.8f;
        gt.Reset(target.X, target.Y, yaw + 8);
        for (int i = 0; i < 60*10; ++i) vehicles.Step(gt, 1f/60);
        Check(traffic.Speed(2) == 0, "Oncoming car did not wait");
        float shove = 0, twist = 0, horn = 0;
        bool shaken = false;
        for (int i = 0; i < 60*4; ++i)
        {
            vehicles.Step(gt, 1f/60);
            gt.Step(1f/60, 1, 0, 0, false);
            if (Abs(traffic.Shove(2)) > Abs(shove)) shove = traffic.Shove(2);
            if (Abs(traffic.Twist(2)) > Abs(twist)) twist = traffic.Twist(2);
            horn = Max(horn, traffic.TakeHorn(2));
            Check(!Hit(traffic.Boxes[2], Body(gt.X, gt.Z, gt.Yaw)), "GT inside a reacting car");
            shaken |= traffic.Shaken(2);
            if (traffic.Shaken(2)) Check(traffic.Speed(2) < 3, "Hit car drove straight on");
        }
        Check(shaken == (traffic.Hits > 0), "Hit and shock disagree");
        if (reactions && traffic.Hits > 0)
        {
            // Back off and let the driver recover.
            gt.Reset(-310, 160);
            for (int i = 0; i < 60*12; ++i) vehicles.Step(gt, 1f/60);
            Check(Abs(traffic.Shove(2)) < .01f && Abs(traffic.Twist(2)) < .1f && !traffic.Shaken(2), "Hit car did not settle in its lane");
            Check(traffic.Speed(2) > 0 || traffic.Boxes[2].HalfWidth == 0, "Hit car never drove on");
        }
        return (traffic.Hits, shove, twist, horn);
    }

    // A GT coming head-on, half a lane off-centre: the car brakes, edges
    // away, and nothing touches.
    static float Swerve()
    {
        var traffic = new StreetTraffic(Lanes, Ground, null) { Reactions = true };
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        gt.SetObstacles(Ground.Obstacles);
        gt.SetMovingObstacles(traffic.Boxes);
        Vector2 start = Point(2, 55);
        float yaw = traffic.Yaw(2) + 180;
        start += new Vector2(Cos(yaw*PI/180), -Sin(yaw*PI/180))*-1.1f;
        gt.Reset(start.X, start.Y, yaw);
        float dodge = 0;
        for (int frame = 0; frame < 8*60; ++frame)
        {
            bool brake = frame >= 90;
            traffic.Step(gt, 1f/60);
            gt.Step(1f/60, !brake && gt.Speed < 10 ? 1 : 0, brake ? 1 : 0, 0, brake && gt.Speed < .4f);
            dodge = Max(dodge, Abs(traffic.Shove(2)));
            Check(!Hit(traffic.Boxes[2], Body(gt.X, gt.Z, gt.Yaw)), "Swerving car touched the GT");
        }
        Check(dodge > .1f && dodge <= StreetTraffic.MaxDodge + .05f && traffic.Hits == 0, $"Swerve {dodge:F2} m");
        return dodge;
    }

    // Seconds from the car stopping behind a parked GT to its first horn.
    static float Blocked(TrafficTemper temper)
    {
        var traffic = new StreetTraffic(Lanes, Ground, null) { Reactions = true, Temper = temper };
        var gt = new DriveModel();
        Vector2 target = Point(2, 70);
        gt.Reset(target.X, target.Y, traffic.Yaw(2) + 180);
        float stopped = -1;
        for (int i = 0; i < 60*20; ++i)
        {
            traffic.Step(gt, 1f/60);
            float t = i/60f;
            if (stopped < 0 && traffic.Speed(2) == 0) stopped = t;
            float horn = traffic.TakeHorn(2);
            if (horn > 0)
            {
                Check(stopped >= 0 && horn < .5f && traffic.Hits == 0, "Unexpected horn while moving");
                return t - stopped;
            }
        }
        throw new Exception("No horn for a GT blocking the lane");
    }
}
