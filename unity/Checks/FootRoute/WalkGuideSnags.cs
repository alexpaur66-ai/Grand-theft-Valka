using System;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// The three places where the walk-back guide used to hold a walker on the
// lidar ground beside Radlická, rebuilt on level ground so that they do not
// depend on a bake: the inside of a fence corner, a post straight ahead
// after a push off the planned leg, and a resident standing on the last leg.
// The walker steers straight at the shown point, as in Replay.
static partial class Program
{
    const int SnagDetours = 3;

    static void GuideSnags()
    {
        // A fence corner. Two thin walls meet at (-5, -14): one runs north,
        // one runs east. The walker starts west of the north wall and the
        // car stands south of the east wall, so the route turns round the
        // outside of the corner. Passing the corner point 1.2 m early aims
        // the walker through the east wall.
        var fence = new[]
        {
            new DriveObstacle(-5, -4, .09f, 10, 0),
            new DriveObstacle(1, -14, .09f, 6, 90),
        };
        Snag("Fence corner", fence, Array.Empty<DriveObstacle>(), new Vector2(-9, -4), new Vector2(3, -19));

        // A post straight ahead. Beside Radlická residents pushed the walker
        // off the planned leg until a post stood between them and the next
        // point. Here the walker is planned a clear leg due north to the
        // door landing, and then walks it with a post on that line: the
        // walker meets the post's face square on and cannot slide off.
        var door = new Vector2(-(DriveModel.HalfWidth + .72f), 10);
        Snag("Post ahead", Array.Empty<DriveObstacle>(), Array.Empty<DriveObstacle>(), new Vector2(door.X, -8), new Vector2(0, 10),
             post: door - new Vector2(0, 5));

        // A resident who stands still on the last leg, 1.6 m short of the
        // door landing. Plans leave residents out, so the leg runs through them.
        var resident = new DriveObstacle[1];
        Snag("Resident on the last leg", Array.Empty<DriveObstacle>(), resident, new Vector2(door.X, -6), new Vector2(0, 10),
             standing: resident);
    }

    static void Snag(string name, DriveObstacle[] walls, DriveObstacle[] residents, Vector2 start, Vector2 car,
                     Vector2? post = null, DriveObstacle[] standing = null)
    {
        int before = failures;
        foreach (int hz in new[] { 30, 144 })
        {
            if (standing != null) standing[0] = default;
            var gt = new DriveModel();
            gt.Reset(car.X, car.Y, 0);
            var walker = new WalkModel((x, z) => new DriveSurface(0, DriveSurfaceKind.Sidewalk), walls, null, residents);
            if (!walker.TryExit(gt)) throw new InvalidOperationException(name + " fixture could not leave the car");
            walker.Arrive(gt, start, 0);
            var guide = new WalkBackGuide();
            Check(guide.Request(walker, gt), name + " could not request the guide");
            for (int i = 0; i < 10000 && guide.Planning; ++i)
                guide.Step(walker, gt, street: true, pausedMap: true, 1f / hz);
            var route = guide.Route;
            if (route.Result != FootRouteResult.Found || route.Count < 2)
                throw new InvalidOperationException($"{name} fixture planned {route.Result}");
            int version = route.Version;
            Vector2 landing = route[route.Count - 1];

            if (standing != null)
            {
                // On the last leg, square across it, 1.6 m short of the landing.
                Vector2 last = landing - route[route.Count - 2];
                Vector2 at = landing - Vector2.Normalize(last) * 1.6f;
                standing[0] = new DriveObstacle(at.X, at.Y, .23f, .23f, 0);
            }
            if (post is Vector2 spot)
            {
                // The same walker and car with the post in place, 4.5 cm
                // short of touching it, on the line to the next point.
                Check(route.Count == 2 && Abs(route[1].X - spot.X) < .01f, name + " fixture did not plan one leg through the post");
                walker = new WalkModel((x, z) => new DriveSurface(0, DriveSurfaceKind.Sidewalk),
                                       new[] { new DriveObstacle(spot.X, spot.Y, .125f, .125f, 0) });
                if (!walker.TryExit(gt)) throw new InvalidOperationException(name + " fixture could not leave the car");
                walker.Arrive(gt, spot - new Vector2(0, WalkModel.BodyHalf + .125f + .045f), 0);
                float level = walker.GroundY;
                Check(!walker.Walkable(walker.Position, route[1], ref level), name + " fixture does not put the post in the way");
            }

            var rng = new Random(hz);
            float time = 0;
            int shown = Math.Max(1, route.Next), blind = 0;
            bool entered = false;
            while (time < 120)
            {
                float dt = (1f / hz) * (.7f + .6f * (float)rng.NextDouble());
                int detours = route.Detours;
                guide.Step(walker, gt, street: true, pausedMap: false, dt);
                if (route.Count == 0) break;
                int next = route.Next;
                // A point reached by moving on must be in plain sight: the
                // straight leg from the walker is walkable. Detours are new
                // points and are checked when they are chosen.
                if (next != shown && route.Detours == detours)
                {
                    float level = walker.GroundY;
                    if (!walker.Walkable(walker.Position, route[next], ref level)) ++blind;
                }
                shown = next;
                Vector2 aim = route[next] - walker.Position;
                bool last = next == route.Count - 1;
                if (last && aim.Length() < .15f && walker.CanEnter) { entered = true; break; }
                walker.Step(dt, Min(1, aim.Length() * (last ? 2.4f : 4)), 0, false, Yaw(aim) - walker.Yaw, 0);
                time += dt;
            }
            int replans = route.Version - version, used = route.Detours;
            entered &= walker.TryEnter();
            Console.WriteLine($"  {name} at {hz} Hz: {time:F1} s, {replans} replans, {used} detours, " +
                              $"{blind} points shown out of sight, entered={entered}");
            Check(entered, $"{name} at {hz} Hz did not reach the car from {walker.Position}");
            Check(replans == 0, $"{name} at {hz} Hz replanned {replans} times");
            Check(used <= SnagDetours, $"{name} at {hz} Hz needed {used} detours");
            Check(blind == 0, $"{name} at {hz} Hz showed {blind} points the walker could not walk straight to");
            if (standing == null && post == null)
                Check(used == 0, $"{name} at {hz} Hz needed a detour instead of holding the corner");
            else
                Check(used > 0, $"{name} at {hz} Hz reached the car without the case it is meant to test");
        }
        if (failures == before) Console.WriteLine("PASS  " + name + ": the guide leads the walker to the door");
    }
}
