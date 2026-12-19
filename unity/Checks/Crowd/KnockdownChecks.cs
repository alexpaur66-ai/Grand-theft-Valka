using System;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// A moving car throws a resident instead of hiding them. Fast hits stay
// down until the player leaves; slow hits get up and walk back to the route.
internal static class KnockdownChecks
{
    static void Check(bool valid, string message)
    {
        if (!valid) throw new InvalidDataException(message);
    }

    internal static void Run(StreetLife street, DriveModel car, FreeDriveMap map, DistrictGround ground)
    {
        street.Knockdowns = true;
        try
        {
            int fled = Hit(street, car, map, ground, 12f, fatal: true);
            Hit(street, car, map, ground, 4f, fatal: false);
            Creep(street, car, map);
            var (hits, tries) = Aim(street, car, 10f);
            Check(hits*4 > tries && hits < tries, $"Aimed hits {hits}/{tries}: expected some dodges and mostly hits");
            Console.WriteLine($"PASS  knockdowns at 12 and 4 m/s, {fled} witnesses ran, fatal respawn and slow get-up");
            Console.WriteLine($"PASS  driving at a walker at 36 km/h hits {hits} of {tries}, the rest dodge");
        }
        finally
        {
            street.Knockdowns = false;
            car.Reset(map.Starts[0].X, map.Starts[0].Z, map.Starts[0].Yaw);
            street.Reset(car);
        }
    }

    static StreetLife.Resident Walker(StreetLife street) =>
        street.Residents.Take(street.RouteCount).First(r => r.Role == 0 && !r.UsesWaitingRoute);

    static int Hit(StreetLife street, DriveModel car, FreeDriveMap map, DistrictGround ground, float speed, bool fatal)
    {
        var start = map.Starts[0];
        car.Reset(start.X, start.Z, start.Yaw);
        street.Reset(car);
        var victim = Walker(street);
        Vector2 at = victim.Position, origin = at;
        float heading = victim.Facing + PI/2;
        Vector2 forward = new Vector2(Sin(heading), Cos(heading));
        float degrees = heading*180/PI;
        // The front bumper is already past the resident's centre.
        Vector2 centre = at - forward*1.6f;
        street.Step(new StreetLife.Vehicle(centre.X, centre.Y, degrees, speed), 1f/60);
        Check(victim.Knock == KnockState.Thrown, $"No knockdown at {speed} m/s");
        Check(victim.Visible, "Knocked resident was hidden");
        Check(victim.Fatal == fatal, "Wrong fatal flag");
        float strike = street.TakeStrike();
        Check(Abs(strike-speed) < .001f && street.TakeStrike() == 0, "Strike was not reported once");
        int fled = street.Residents.Count(r => r != victim && r.Yielding);

        // Park the car well clear but within sight range.
        Vector2 parked = at - forward*40;
        var still = new StreetLife.Vehicle(parked.X, parked.Y, degrees, 0);
        float peak = 0;
        for (int i = 0; i < 90; i++)
        {
            street.Step(still, 1f/60);
            peak = Max(peak, victim.Lift);
        }
        Check(peak > .05f && peak < 1.5f, $"Implausible throw height {peak:0.00} m");
        Check(victim.Knock == KnockState.Down && victim.Fall == 1 && victim.Lift == 0, "Did not land");
        float thrown = Vector2.Distance(at, victim.Position);
        Check(thrown > .3f, "Not thrown");
        foreach (var box in ground.Obstacles)
        {
            Vector2 d = victim.Position - new Vector2(box.X, box.Z);
            Check(!(Abs(d.X*box.C-d.Y*box.S) < box.HalfWidth && Abs(d.X*box.S+d.Y*box.C) < box.HalfLength),
                "Thrown into a district obstacle");
        }
        var pose = new Stride();
        pose.Solve(street, victim);
        pose.Topple(victim);
        float floor = ground.Sample(victim.Position.X, victim.Position.Y).Height;
        Vector3 head = pose.World(pose.Joints[1].Point);
        Check(head.Y - floor < .5f, $"Head {head.Y-floor:0.00} m above the ground while lying");
        Vector2 lying = new Vector2(head.X, head.Z) - victim.Position;
        Check(lying.Length() > 1f, "Body did not fall along the ground");
        Vector2 expected = new Vector2(Sin(victim.FallHeading), Cos(victim.FallHeading));
        Check(Vector2.Dot(Vector2.Normalize(lying), expected) > .9f, "Body fell away from its fall heading");
        Check(Vector2.Dot(expected, forward) < 0, "Head landed away from the car");

        if (fatal)
        {
            for (int i = 0; i < 30*60; i++) street.Step(still, 1f/60);
            Check(victim.Knock == KnockState.Down, "A fatal hit got up");
            var far = new StreetLife.Vehicle(at.X + 200, at.Y, 0, 0);
            street.Step(far, 1f/60);
            Check(!victim.Knocked && victim.Position == origin && !victim.Yielding, "Did not respawn out of range");
        }
        else
        {
            for (int i = 0; i < 12*60 && victim.Knocked; i++) street.Step(still, 1f/60);
            Check(!victim.Knocked, "A slow hit never got up");
            for (int i = 0; i < 20*60 && victim.Yielding; i++) street.Step(still, 1f/60);
            Check(!victim.Yielding, "Did not walk back to the route");
            Check(ground.Sample(victim.Position.X, victim.Position.Y).Kind == DriveSurfaceKind.Sidewalk, "Resumed off the pavement");
        }
        return fled;
    }

    // Drive head-on at each walker from 30 m, aiming until 1.2 s before
    // contact. Most are hit; some dodge in time.
    static (int, int) Aim(StreetLife street, DriveModel car, float speed)
    {
        int hits = 0, tries = 0;
        foreach (var subject in street.Residents.Take(street.RouteCount))
        {
            if (subject.Role != 0 || subject.UsesWaitingRoute) continue;
            car.Reset(subject.Start.X, subject.Start.Y - 60, 0);
            street.Reset(car);
            Vector2 target = subject.Position;
            // Head-on along the pavement, so walking alone never clears the car's line.
            float heading = subject.Facing + PI;
            Vector2 path = new Vector2(Sin(heading), Cos(heading));
            tries++;
            Vector2 side = new Vector2(path.Y, -path.X);
            for (float d = -30; d < 6; d += speed/60)
            {
                // Steer like a driver: keep the walker on the car's line
                // until 1.2 s before contact, then hold the wheel straight.
                if (d < -12) target += side*Vector2.Dot(subject.Position - target, side);
                Vector2 p = target + path*d;
                street.Step(new StreetLife.Vehicle(p.X, p.Y, heading*180/PI, speed), 1f/60);
                if (subject.Knocked) { hits++; break; }
            }
            street.TakeStrike();
        }
        return (hits, tries);
    }

    // Creeping over someone below KnockSpeed keeps the old behaviour.
    static void Creep(StreetLife street, DriveModel car, FreeDriveMap map)
    {
        var start = map.Starts[0];
        car.Reset(start.X, start.Z, start.Yaw);
        street.Reset(car);
        var victim = Walker(street);
        Vector2 centre = victim.Position;
        street.Step(new StreetLife.Vehicle(centre.X, centre.Y, 0, 1f), 1f/60);
        Check(!victim.Knocked && street.TakeStrike() == 0, "Knocked down at a crawl");
    }
}
