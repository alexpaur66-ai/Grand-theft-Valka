// Offline replay for the Na Knížecí W waiting group (tasks 293–295).
// Loads the production crowd, ground and tram alignment; nothing in Resources changes.
// Run: dotnet run -c Release --project unity/Tools/Crowd/DomovyStop/Replay
using System;
using System.Diagnostics;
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
    static readonly string Track = File.ReadAllText(Root+"Track.csv");
    static readonly string Crowd = File.ReadAllText(Root+"Promenades.csv");
    static readonly JsonElement Data = JsonDocument.Parse(File.ReadAllText(Root+"stop.json")).RootElement;
    static readonly Vector2 Mouth = new Vector2(-38.60f, -420.79f);
    static readonly Vector2 UpStreet = new Vector2(-17.5f, -385.82f);   // Stroupežnického, north of the stop
    static readonly Vector2 StopNode = new Vector2(-23.748f, -403.321f);
    static readonly Vector2 LaneA = new Vector2(-31.2f, -393.5f), LaneB = new Vector2(-28.6f, -411.5f);
    static readonly StreetLife.Vehicle FarCar = new StreetLife.Vehicle(0, 400, 0, 0);   // GT left well away
    static readonly Vector2 Observer = new Vector2(-26, -405);   // crowd drawn as for a passenger at the stop
    static int failures;

    static void Check(bool ok, string message)
    {
        Console.WriteLine((ok ? "PASS  " : "FAIL  ") + message);
        if (!ok) failures++;
    }

    static DomovyStop Build(uint seed = 293)
    {
        var people = Data.GetProperty("people").EnumerateArray().ToArray();
        var homes = people.Select(p => new DomovyStop.Spot(new Vector2(p.GetProperty("x").GetSingle(), p.GetProperty("z").GetSingle()),
            p.GetProperty("heading").GetSingle())).ToArray();
        var paths = Data.GetProperty("leave").EnumerateArray().Select(l => l.GetProperty("points").EnumerateArray()
            .Select(v => new Vector2(v[0].GetSingle(), v[1].GetSingle())).ToArray()).ToArray();
        var gates = Data.GetProperty("leave").EnumerateArray().Select(l => l.GetProperty("gates").EnumerateArray()
            .SelectMany(pair => pair.EnumerateArray().Select(v => v.GetInt32())).ToArray()).ToArray();
        return new DomovyStop(homes, paths, gates, UpStreet, Mouth, seed);
    }

    static DriveObstacle Walker(Vector2 p) => new DriveObstacle(p.X, p.Y, .28f, .28f, 0);

    static float BoxGap(DriveObstacle box, Vector2 p)
    {
        float x = p.X-box.X, z = p.Y-box.Z;
        return Max(Abs(x*box.C-z*box.S)-box.HalfWidth, Abs(x*box.S+z*box.C)-box.HalfLength);
    }

    static void Main()
    {
        RuntimeChecks.Run();
        var stop = Build();
        int n = stop.People.Length;
        Check(n == 3, $"{n} people from stop.json");

        // Placement and feet: every corner of each standing body on Sidewalk, level, clear of obstacle boxes.
        foreach (var p in stop.People)
        {
            float lo = float.MaxValue, hi = float.MinValue;
            bool paved = true;
            foreach (var (dx, dz) in new[] { (-.23f,-.23f), (.23f,-.23f), (.23f,.23f), (-.23f,.23f), (0f,0f) })
            {
                var s = Ground.Sample(p.Home.At.X+dx, p.Home.At.Y+dz);
                paved &= s.Kind == DriveSurfaceKind.Sidewalk;
                lo = Min(lo, s.Height); hi = Max(hi, s.Height);
            }
            float box = Ground.Obstacles.Min(b => BoxGap(b, p.Home.At));
            Check(paved && hi-lo < .05f && box > .43f,
                $"standing at ({p.Home.At.X:F2}, {p.Home.At.Y:F2}): feet on pavement, {1000*(hi-lo):F0} mm across the feet, {box:F2} m from the nearest obstacle box, {Vector2.Distance(p.Home.At, StopNode):F2} m from the mapped stop");
        }
        // The walk: on Sidewalk and clear of obstacle boxes up to the E2 mouth. Past the
        // mouth the game has walls but no modelled stair, so the surface there is reported.
        foreach (var p in stop.People)
        {
            float worst = float.MaxValue; int off = 0, samples = 0;
            Vector2 where = default;
            float mouthAt = p.Lengths[p.Path.Length-3];   // last point outside the stair walls
            for (float s = 0; s <= mouthAt; s += .1f)
            {
                var at = p.At(s, out _);
                samples++;
                if (Ground.Sample(at.X, at.Y).Kind != DriveSurfaceKind.Sidewalk) off++;
                foreach (var b in Ground.Obstacles)
                {
                    float g = BoxGap(b, at);
                    if (g < worst) { worst = g; where = at; }
                }
            }
            var hide = p.Path[^1];
            Check(off == 0 && worst > .23f, $"walk from ({p.Home.At.X:F2}, {p.Home.At.Y:F2}) to the E2 mouth: {mouthAt:F1} m, {samples - off}/{samples} samples on pavement, closest {worst:F2} m to an obstacle box at ({where.X:F2}, {where.Y:F2}); {p.Total - mouthAt:F1} m on into the well, surface there {Ground.Sample(hide.X, hide.Y).Kind}");
        }
        var rails = Track.Split('\n').Skip(1).Where(l => l.Trim().Length > 0)
            .Select(l => { var f = l.Split(','); return new Vector2(float.Parse(f[0]), float.Parse(f[1])); }).ToArray();
        float tram = stop.People.SelectMany(p => p.Path).Min(q => rails.Min(r => Vector2.Distance(q, r)));
        Check(tram > 20, $"tram: nearest game track point {tram:F1} m from any stand or path point (no tram runs past this stop in the game)");

        // Determinism at any rate and pause, with no other people around.
        Vector2[] none = new Vector2[0];
        var reference = Snapshot(Run(Build(), 60, 900, none));
        foreach (int hz in new[] { 10, 30, 59, 144, 240 })
        {
            var got = Snapshot(Run(Build(), hz, 900, none));
            float diff = reference.Zip(got, (a, b) => Vector2.Distance(a.pos, b.pos) + Abs(a.yaw-b.yaw)).Max();
            bool sameState = reference.Zip(got, (a, b) => a.state == b.state).All(x => x);
            Check(diff < .03f && sameState, $"{hz} Hz vs 60 Hz after 900 s: states equal, largest difference {diff:F4}");
        }
        {
            var s = Build();
            Run(s, 60, 200, none);
            var before = Snapshot(s);
            for (int i = 0; i < 600; i++) s.Step(0, default, none, none, 0);
            var after = Snapshot(s);
            Check(before.Zip(after, (a, b) => a == b).All(x => x),
                "pause: 600 zero steps change nothing");
        }

        // With the production crowd at three rates: spacing, rota and idle behaviour.
        foreach (int hz in new[] { 10, 60, 144 })
            CrowdRun(hz, 3600);

        // Player on foot walks the pavement past the group, then stands at the E2 mouth.
        PlayerRun();

        // Allocation and cost.
        {
            var s = Build();
            var buffer = new Vector2[64];
            for (int i = 0; i < 600; i++) s.Step(1/60f, default, buffer, buffer, 0);
            var clock = new Stopwatch();
            long bytes = GC.GetAllocatedBytesForCurrentThread();
            clock.Start();
            for (int i = 0; i < 36000; i++) s.Step(1/60f, Walker(LaneA), buffer, buffer, 8);
            clock.Stop();
            bytes = GC.GetAllocatedBytesForCurrentThread() - bytes;
            Check(bytes == 0, $"steady allocation over 36,000 steps: {bytes} B; {1e6*clock.Elapsed.TotalSeconds/36000:F2} µs per step");
        }

        Console.WriteLine(failures == 0 ? "All checks passed" : $"{failures} check(s) failed");
        Environment.Exit(failures == 0 ? 0 : 1);
    }

    static DomovyStop Run(DomovyStop s, int hz, float seconds, Vector2[] others)
    {
        int steps = (int)Round(seconds*hz);
        for (int i = 0; i < steps; i++) s.Step(1f/hz, default, others, others, 0);
        return s;
    }

    static (Vector2 pos, float yaw, DomovyStop.Phase state)[] Snapshot(DomovyStop s)
        => s.People.Select(p => (p.Position, p.Facing + p.HeadYaw + p.Weight, p.State)).ToArray();

    static void CrowdRun(int hz, float seconds)
    {
        var street = new StreetLife(Crowd, Ground, Track);
        var car = new DriveModel();
        car.Reset(FarCar.Position.X, FarCar.Position.Y, 0);
        street.Reset(car);
        var s = Build();
        var buffer = new Vector2[64];
        var velocity = new Vector2[64];
        var previous = street.Residents.Select(r => r.Position).ToArray();
        int steps = (int)(seconds*hz);
        float minResident = float.MaxValue, minMember = float.MaxValue, maxYaw = 0, maxBlocked = 0;
        int leaves = 0, returns = 0, fewest = int.MaxValue, offPaving = 0;
        var blocked = new float[s.People.Length];
        var last = s.People.Select(p => p.State).ToArray();
        var lastPos = s.People.Select(p => p.Position).ToArray();
        for (int i = 0; i < steps; i++)
        {
            street.Step(FarCar, 1f/hz, default, Observer);
            int count = 0;
            for (int r = 0; r < street.Residents.Length; r++)
            {
                var res = street.Residents[r];
                if (Vector2.DistanceSquared(res.Position, new Vector2(-33, -410)) < 30*30 && count < buffer.Length)
                {
                    velocity[count] = (res.Position - previous[r])*hz;
                    buffer[count++] = res.Position;
                }
                previous[r] = res.Position;
            }
            s.Step(1f/hz, default, buffer, velocity, count);
            int waiting = 0;
            for (int k = 0; k < s.People.Length; k++)
            {
                var p = s.People[k];
                if (p.State == DomovyStop.Phase.Waiting) waiting++;
                if (last[k] == DomovyStop.Phase.Leaving && p.State == DomovyStop.Phase.Below) leaves++;
                if (last[k] == DomovyStop.Phase.Arriving && p.State == DomovyStop.Phase.Waiting) returns++;
                last[k] = p.State;
                if (!p.Visible) continue;
                maxYaw = Max(maxYaw, Abs(p.HeadYaw));
                bool moving = p.State == DomovyStop.Phase.Leaving || p.State == DomovyStop.Phase.Arriving;
                blocked[k] = moving && p.Position == lastPos[k] ? blocked[k] + 1f/hz : 0;
                maxBlocked = Max(maxBlocked, blocked[k]);
                lastPos[k] = p.Position;
                if (moving && p.Along < p.Lengths[p.Path.Length-3] && Ground.Sample(p.Position.X, p.Position.Y).Kind != DriveSurfaceKind.Sidewalk) offPaving++;
                for (int j = 0; j < count; j++) minResident = Min(minResident, Vector2.Distance(p.Position, buffer[j]));
                for (int j = k+1; j < s.People.Length; j++)
                    if (s.People[j].Visible) minMember = Min(minMember, Vector2.Distance(p.Position, s.People[j].Position));
            }
            fewest = Math.Min(fewest, waiting);
        }
        Check(minResident > .5f && minMember > .5f && offPaving == 0,
            $"{hz} Hz, {seconds:F0} s with the {street.Residents.Length} residents (all within 30 m, hidden or not, fed with velocities): closest resident {minResident:F2} m, closest group member {minMember:F2} m, {offPaving} frames off pavement");
        Check(leaves > 0 && returns > 0 && fewest >= s.People.Length-1 && maxYaw <= 55*PI/180 + 1e-4f && maxBlocked < 45,
            $"{hz} Hz rota: {leaves} walked down to the metro, {returns} came back, at least {fewest} of {s.People.Length} always waiting, head turn ≤ {maxYaw*180/PI:F1}°, longest hold {maxBlocked:F1} s");
    }

    static void PlayerRun()
    {
        var s = Build();
        var none = new Vector2[0];
        float minGap = float.MaxValue;
        // Walk A→B→A at 1.4 m/s past the group, ten times, at 60 Hz.
        float len = Vector2.Distance(LaneA, LaneB);
        int leg = (int)(len/1.4f*60);
        for (int rep = 0; rep < 10; rep++)
        for (int i = 0; i < 2*leg; i++)
        {
            float t = i < leg ? i/(float)leg : 2 - i/(float)leg;
            // Keep to the side of the lane away from the group, as a player would.
            Vector2 at = Vector2.Lerp(LaneA, LaneB, t) + new Vector2(.25f, 0);
            s.Step(1/60f, Walker(at), none, none, 0);
            foreach (var p in s.People)
                if (p.Visible) minGap = Min(minGap, Max(Abs(p.Position.X-at.X), Abs(p.Position.Y-at.Y)) - .28f - .23f);
        }
        Check(minGap > 0, $"player walking the pavement past the group 20 times: closest body gap {minGap:F2} m");

        // Standing at the E2 mouth: nobody appears or vanishes there.
        var t2 = Build();
        int pops = 0;
        var prev = t2.People.Select(p => p.Visible).ToArray();
        for (int i = 0; i < 60*1800; i++)
        {
            t2.Step(1/60f, Walker(Mouth + new Vector2(-1.5f, -.5f)), none, none, 0);
            for (int k = 0; k < t2.People.Length; k++)
            {
                if (t2.People[k].Visible != prev[k]) pops++;
                prev[k] = t2.People[k].Visible;
            }
        }
        Check(pops == 0, $"player standing 1.6 m from the E2 mouth for 30 min: {pops} appear/vanish events");
    }
}
