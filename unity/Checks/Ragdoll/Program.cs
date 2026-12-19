using System;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text;
using PragueDrive;
using static System.MathF;

// Knockdown ragdoll on the street crowd's own rig, without StreetCrowd.
// A car hits the same walker at 4, 8.4 and 12 m/s. Each frame solves the
// Stride pose as StreetCrowd.Draw does and hands it to RagdollCrowd.
// Usage: dotnet run [-- --trace <folder>] writes one CSV of points per speed.
internal static class Program
{
    static readonly string Root = AppContext.BaseDirectory;
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Root+"Ground.bytes"));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Root+"Route.csv"));
    static readonly StreetLife Street = new StreetLife(File.ReadAllText(Root+"Promenades.csv"), Ground,
        File.ReadAllText(Root+"Track.csv"));
    static readonly DriveModel Car = new DriveModel();
    const float Dt = 1f/60;
    const float SettleBy = 2.5f, Below = .01f;

    static void Check(bool valid, string message)
    {
        if (!valid) throw new InvalidDataException(message);
    }

    static float Floor(Vector3 p) => Ground.Sample(p.X, p.Z).Height;

    sealed class Run
    {
        internal float Speed, Settled = float.NaN, Deepest, RiseAt = float.NaN, HandBack = float.NaN;
        internal float InBox, Stopped = float.NaN;
        internal float LyingOff, WorstRiseJump, WorstHandJump, PeakLift;
        internal Vector3[] Final = new Vector3[KnockdownRagdoll.Count];
        internal StringBuilder Trace;
    }

    // The n-th walker on an open route (not the tram-stop queue).
    static (StreetLife.Resident, int) Walker(int n = 0)
    {
        for (int i = 0; i < Street.RouteCount; i++)
        {
            var r = Street.Residents[i];
            if (r.Role == 0 && !r.UsesWaitingRoute && n-- == 0) return (r, i);
        }
        throw new InvalidDataException("No walker");
    }

    static Run Hit(float speed, bool trace, int who = 0)
    {
        var start = Map.Starts[0];
        Car.Reset(start.X, start.Z, start.Yaw);
        Street.Reset(Car);
        Street.Knockdowns = true;
        var crowd = new RagdollCrowd(Street.Residents.Length);
        var pose = new Stride();
        var (victim, index) = Walker(who);
        var run = new Run { Speed = speed, Trace = trace ? new StringBuilder() : null };
        Vector2 at = victim.Position;
        float heading = victim.Facing + PI/2;
        Vector2 forward = new Vector2(Sin(heading), Cos(heading));
        float degrees = heading*180/PI;
        Vector2 centre = at - forward*1.6f;
        Street.Step(new StreetLife.Vehicle(centre.X, centre.Y, degrees, speed), Dt);
        Check(victim.Knock == KnockState.Thrown, $"No knockdown at {speed} m/s");
        Street.TakeStrike();
        Vector2 parked = at - forward*40;
        var still = new StreetLife.Vehicle(parked.X, parked.Y, degrees, 0);

        float time = 0;
        Vector3[] last = new Vector3[Stride.Bind.Length], before = new Vector3[Stride.Bind.Length], walk = new Vector3[Stride.Bind.Length];
        Vector3[] walkLast = new Vector3[Stride.Bind.Length], walkBefore = new Vector3[Stride.Bind.Length];
        int frames = 0, walkFrames = 0;
        bool wasKnocked = true, released = false;
        var lying = new System.Collections.Generic.List<(float Time, Vector3[] Points)>();
        Vector2 lastPosition = victim.Position;
        for (int frame = 0; frame < 20*60; frame++)
        {
            pose.Solve(Street, victim);
            bool drawn = crowd.Apply(index, victim, pose, Ground, frame == 0 ? 0 : Dt);
            var body = crowd.Body(index);
            if (!drawn)
            {
                Check(!victim.Knocked, $"{speed} m/s: ragdoll dropped a knocked resident");
                // Hand-back: the last ragdoll frame already matched that frame's walk pose.
                float jump = 0;
                for (int j = 0; j < last.Length; j++) jump = Max(jump, Vector3.Distance(last[j], walk[j]));
                run.WorstHandJump = jump;
                run.HandBack = time;
                released = true;
                break;
            }
            Check(body != null && body.Active, "Drawn without a body");
            // Limbs stay out of the ground: every collision sphere and every drawn joint.
            for (int i = 0; i < KnockdownRagdoll.Count; i++)
            {
                Vector3 p = body.Point(i);
                float depth = Floor(p) - (p.Y - body.PointRadius(i));
                run.Deepest = Max(run.Deepest, depth);
                // Not inside a wall or kiosk either (the sphere's centre, with a 1 cm allowance).
                foreach (var box in Ground.Obstacles)
                {
                    float dx = p.X-box.X, dz = p.Z-box.Z;
                    if (dx*dx + dz*dz > 900) continue;
                    float inX = box.HalfWidth - Abs(dx*box.C-dz*box.S), inZ = box.HalfLength - Abs(dx*box.S+dz*box.C);
                    if (inX > 0 && inZ > 0) run.InBox = Max(run.InBox, Min(inX, inZ));
                }
            }
            // The walk pose's own step change this frame (StreetLife starting to
            // walk back changes the gait at once); the blend may follow it.
            float walkJerk = 0;
            for (int j = 0; j < Stride.Bind.Length; j++)
            {
                Vector3 w = pose.World(pose.Joints[j].Point);
                if (!victim.Knocked && walkFrames >= 2) walkJerk = Max(walkJerk, (w - 2*walkLast[j] + walkBefore[j]).Length());
                walkBefore[j] = walkLast[j];
                walkLast[j] = w;
            }
            walkFrames = victim.Knocked ? 0 : walkFrames+1;
            // A pop shows as a sudden change of a joint's step between frames.
            float jerk = 0;
            for (int j = 0; j < Stride.Bind.Length; j++)
            {
                Vector3 p = crowd.Frame.World(crowd.Frame.Points[j]);
                Check(Vector3.Distance(p, Approx(body, j, crowd.Frame)) < 1e-3f, "Frame does not match the body");
                run.Deepest = Max(run.Deepest, Floor(p) - p.Y);
                if (frames >= 2)
                {
                    jerk = Max(jerk, (p - 2*last[j] + before[j]).Length());
                }
                before[j] = last[j];
                last[j] = p;
            }
            frames++;
            if (!victim.Knocked)
                for (int j = 0; j < walk.Length; j++) walk[j] = pose.World(pose.Joints[j].Point);
            run.PeakLift = Max(run.PeakLift, body.Point(KnockdownRagdoll.Pelvis).Y - Floor(body.Point(KnockdownRagdoll.Pelvis)));
            if (victim.Knock == KnockState.Rising || (!victim.Knocked && wasKnocked))
            {
                if (float.IsNaN(run.RiseAt)) run.RiseAt = time;
                run.WorstRiseJump = Max(run.WorstRiseJump, jerk - walkJerk);
            }
            wasKnocked = victim.Knocked;
            // When StreetLife's own body stopped sliding.
            if (victim.Knock == KnockState.Down && float.IsNaN(run.Stopped) && victim.Position == lastPosition) run.Stopped = time;
            lastPosition = victim.Position;
            if (victim.Knock == KnockState.Thrown || victim.Knock == KnockState.Down)
            {
                var points = new Vector3[KnockdownRagdoll.Count];
                for (int i = 0; i < points.Length; i++) points[i] = body.Point(i);
                lying.Add((time, points));
                if (victim.Knock == KnockState.Down && time < 6)
                {
                    // Lying where StreetLife's body (and its car contact box) lies.
                    pose.Solve(Street, victim);
                    pose.Topple(victim);
                    Vector3 master = pose.World(pose.Joints[4].Point);
                    Vector3 mine = body.Point(KnockdownRagdoll.Pelvis);
                    run.LyingOff = Vector2.Distance(new Vector2(master.X, master.Z), new Vector2(mine.X, mine.Z));
                }
            }
            for (int i = 0; i < KnockdownRagdoll.Count; i++) run.Final[i] = body.Point(i);
            if (run.Trace != null)
            {
                run.Trace.Append(time.ToString("0.000", CultureInfo.InvariantCulture)).Append(',').Append((int)victim.Knock);
                for (int j = 0; j < Stride.Bind.Length; j++)
                {
                    Vector3 p = crowd.Frame.World(crowd.Frame.Points[j]);
                    run.Trace.Append(',').Append(p.X.ToString("0.0000", CultureInfo.InvariantCulture))
                        .Append(',').Append(p.Y.ToString("0.0000", CultureInfo.InvariantCulture))
                        .Append(',').Append(p.Z.ToString("0.0000", CultureInfo.InvariantCulture));
                }
                run.Trace.Append('\n');
            }
            Street.Step(still, Dt);
            time += Dt;
            if (victim.Fatal && time > 8) break;
        }
        run.Settled = Settled(lying);
        if (victim.Fatal)
        {
            Check(!released && victim.Knock == KnockState.Down, $"{speed} m/s: a fatal hit got up");
            // Drive out of range: StreetLife resets the route and the ragdoll lets go at once.
            var far = new StreetLife.Vehicle(at.X + 200, at.Y, 0, 0);
            Street.Step(far, Dt);
            pose.Solve(Street, victim);
            Check(!victim.Knocked, "Did not respawn out of range");
            Check(!crowd.Apply(index, victim, pose, Ground, Dt) && crowd.InUse == 0, "Ragdoll held a respawned resident");
        }
        else Check(released, $"{speed} m/s: never handed back to the walk");
        Street.Knockdowns = false;
        return run;
    }

    // Earliest time after which no point of the lying body strays more than
    // Drift from where it was then (so a centimetre of solver jitter is still).
    const float Drift = .03f;
    static float Settled(System.Collections.Generic.List<(float Time, Vector3[] Points)> lying)
    {
        float settled = float.NaN;
        for (int t = lying.Count-1; t >= 0; t--)
        {
            bool still = true;
            for (int u = t+1; u < lying.Count && still; u++)
                for (int i = 0; i < KnockdownRagdoll.Count && still; i++)
                    still = Vector3.Distance(lying[u].Points[i], lying[t].Points[i]) <= Drift;
            if (!still) break;
            settled = lying[t].Time;
        }
        return settled;
    }

    // Frame.World of a drawn joint equals the body's own joint, unless the walk blend is mixing them.
    static Vector3 Approx(KnockdownRagdoll body, int j, PragueDrive.LookBack.ResidentFrame frame) =>
        body.Blending ? frame.World(frame.Points[j]) : body.Joint(j);

    static void Main(string[] args)
    {
        string traceDir = args.Length >= 2 && args[0] == "--trace" ? args[1] : null;
        var (_, idx) = Walker();
        const int Walkers = 16;
        foreach (float speed in new[] { 4f, 8.4f, 12f })
        for (int who = 0; who < Walkers; who++)
        {
            var run = Hit(speed, traceDir != null && who == 0, who);
            if (run.Trace != null)
            {
                Directory.CreateDirectory(traceDir);
                File.WriteAllText(Path.Combine(traceDir, $"ragdoll-{speed.ToString("0.0", CultureInfo.InvariantCulture)}.csv"), run.Trace.ToString());
            }
            Console.WriteLine(string.Format(CultureInfo.InvariantCulture,
                "{0,4:0.0} m/s walker {10}  deepest {1,5:0.000} m  in box {9:0.000} m  settled {2,4:0.00} s (StreetLife body stopped {11:0.00} s)  lying off {3:0.00} m  peak pelvis {4:0.00} m" +
                "  rise {5,4:0.00} s  hand-back {6,4:0.00} s  worst get-up step change {7:0.000} m  hand-back step {8:0.000} m",
                speed, run.Deepest, run.Settled, run.LyingOff, run.PeakLift, run.RiseAt, run.HandBack, run.WorstRiseJump, run.WorstHandJump, run.InBox, who, run.Stopped));
            string tag = $"{speed} m/s, walker {who}";
            Check(run.Deepest <= Below, $"{tag}: a limb went {run.Deepest:0.000} m into the ground");
            Check(run.InBox <= Below, $"{tag}: a limb went {run.InBox:0.000} m into a district box");
            Check(run.Settled <= SettleBy, $"{tag}: still moving after {SettleBy} s (settled at {run.Settled:0.00} s)");
            Check(run.LyingOff < .6f, $"{tag}: lies {run.LyingOff:0.00} m from StreetLife's body");
            if (speed < StreetLife.Resident.FatalSpeed)
            {
                Check(run.WorstHandJump < .02f, $"{tag}: hand-back jumps {run.WorstHandJump:0.000} m");
                Check(run.WorstRiseJump < .07f, $"{tag}: get-up pops: a joint's step changed by {run.WorstRiseJump:0.000} m between frames");
            }
        }
        Console.WriteLine($"PASS  falls at 4, 8.4 and 12 m/s for {Walkers} walkers: limbs above the ground, settled within 2.5 s, get-up hands back to the walk");

        // Same hit, same result.
        var a = Hit(12, false).Final;
        var b = Hit(12, false).Final;
        Check(a.SequenceEqual(b), "Not deterministic");
        Console.WriteLine("PASS  deterministic for a repeated 12 m/s hit");

        Allocation();
        Switches(idx);
    }

    // No garbage per frame once a body is running.
    static void Allocation()
    {
        var start = Map.Starts[0];
        Car.Reset(start.X, start.Z, start.Yaw);
        Street.Reset(Car);
        Street.Knockdowns = true;
        var crowd = new RagdollCrowd(Street.Residents.Length);
        var pose = new Stride();
        var (victim, index) = Walker();
        float heading = victim.Facing + PI/2;
        Vector2 forward = new Vector2(Sin(heading), Cos(heading));
        Vector2 centre = victim.Position - forward*1.6f;
        Street.Step(new StreetLife.Vehicle(centre.X, centre.Y, heading*180/PI, 8), Dt);
        Street.TakeStrike();
        pose.Solve(Street, victim);
        crowd.Apply(index, victim, pose, Ground, 0);
        long total = 0;
        for (int f = 0; f < 240; f++)
        {
            pose.Solve(Street, victim);
            long before = GC.GetAllocatedBytesForCurrentThread();
            crowd.Apply(index, victim, pose, Ground, Dt);
            total += GC.GetAllocatedBytesForCurrentThread() - before;
        }
        Street.Knockdowns = false;
        Check(total == 0, $"Ragdoll allocated {total} bytes over 240 frames");
        Console.WriteLine("PASS  no allocation over 240 ragdoll frames");
    }

    // Off draws the rigid topple; a full pool falls back to it too.
    static void Switches(int index)
    {
        var start = Map.Starts[0];
        Car.Reset(start.X, start.Z, start.Yaw);
        Street.Reset(Car);
        Street.Knockdowns = true;
        var (victim, _) = Walker();
        float heading = victim.Facing + PI/2;
        Vector2 forward = new Vector2(Sin(heading), Cos(heading));
        Vector2 centre = victim.Position - forward*1.6f;
        Street.Step(new StreetLife.Vehicle(centre.X, centre.Y, heading*180/PI, 8), Dt);
        Street.TakeStrike();
        for (int f = 0; f < 20; f++) Street.Step(new StreetLife.Vehicle(centre.X - 40, centre.Y, 0, 0), Dt);
        var reference = new Stride();
        reference.Solve(Street, victim);
        reference.Topple(victim);

        var off = new RagdollCrowd(Street.Residents.Length) { On = false };
        var pose = new Stride();
        pose.Solve(Street, victim);
        Check(!off.Apply(index, victim, pose, Ground, Dt) && pose.Origin == reference.Origin && pose.Rotation == reference.Rotation,
            "Off did not draw the rigid topple");
        var full = new RagdollCrowd(Street.Residents.Length, 0);
        pose.Solve(Street, victim);
        Check(!full.Apply(index, victim, pose, Ground, Dt) && pose.Rotation == reference.Rotation, "A full pool did not fall back to the topple");
        Street.Knockdowns = false;
        Console.WriteLine("PASS  off-switch and a full pool draw the rigid topple");
    }
}
