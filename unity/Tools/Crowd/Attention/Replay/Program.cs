using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Numerics;
using System.Text;
using PragueDrive;
using static System.MathF;
using Subject = PragueDrive.CrowdAttention.Subject;
using Stimulus = PragueDrive.CrowdAttention.Stimulus;
using Kind = PragueDrive.CrowdAttention.Kind;

// Offline checks for CrowdAttention. Part one uses synthetic subjects with a
// single wall; part two replays the production crowd (Promenades.csv on the
// baked Smíchov ground) with a scripted walker, the GT idling and a horn.
internal static class Program
{
    static readonly string Root = AppContext.BaseDirectory;
    static int failures;
    static readonly StringBuilder Report = new StringBuilder();

    static void Check(bool ok, string name, string detail = "")
    {
        string line = (ok ? "PASS  " : "FAIL  ") + name + (detail.Length > 0 ? "  (" + detail + ")" : "");
        Console.WriteLine(line);
        Report.AppendLine(line);
        if (!ok) failures++;
    }

    static string F(float v, string f = "0.00") => v.ToString(f, CultureInfo.InvariantCulture);

    static int Main(string[] args)
    {
        Synthetic();
        District();
        File.WriteAllText(Path.Combine(Root, "attention-report.txt"), Report.ToString());
        Console.WriteLine(failures == 0 ? "All attention checks passed." : failures + " check(s) failed.");
        return failures == 0 ? 0 : 1;
    }

    // ---------------------------------------------------------------- synthetic

    static Subject Person(Kind kind = Kind.Waiting, float facing = 0) =>
        new Subject { Eye = new Vector3(0, 1.6f, 0), Facing = facing, Visible = true, Kind = kind };

    // Walk straight at the subject from (x0, z0) at 1.4 m/s, then stand 1.6 m away.
    static Stimulus Walker(float t, float x0, float z0, float stop = 1.6f)
    {
        var from = new Vector2(x0, z0);
        float dist = from.Length(), travel = Min(1.4f*t, dist - stop);
        Vector2 at = from - Vector2.Normalize(from)*travel;
        return new Stimulus { OnFoot = true, Player = new Vector3(at.X, 1.62f, at.Y) };
    }

    struct Trace { public float Onset, Release, Peak, HeldFor; public int Glances; }

    static Trace Run(CrowdAttention a, Subject[] people, float hz, float seconds, Func<float, Stimulus> stim, int who = 0)
    {
        float dt = 1/hz;
        var t = new Trace { Onset = -1, Release = -1 };
        bool on = false;
        int steps = (int)Round(seconds*hz);
        for (int k=0; k<steps; k++)
        {
            float time = k*dt;
            a.Observe(people, stim(time), dt);
            float w = a.Weight(who);
            t.Peak = Max(t.Peak, w);
            if (w > .5f) t.HeldFor += dt;
            if (!on && w > .5f) { on = true; t.Glances++; if (t.Onset < 0) t.Onset = time+dt; }
            if (on && w < .5f) { on = false; if (t.Release < 0) t.Release = time+dt; }
        }
        return t;
    }

    static void Synthetic()
    {
        Console.WriteLine("-- synthetic");
        var one = new[] { Person() };
        int looked = 0, lookedWalled = 0, lookedBehind = 0;
        var wall = new SightLine(new[] { new DriveObstacle(0, 3.2f, 1.5f, .15f, 0) });
        for (uint seed = 1; seed <= 200; seed++)
        {
            if (Run(new CrowdAttention(1, null, seed), one, 60, 8, t => Walker(t, 0, 8)).Glances > 0) looked++;
            if (Run(new CrowdAttention(1, wall, seed), one, 60, 8, t => Walker(t, 0, 8, 4)).Glances > 0) lookedWalled++;
            if (Run(new CrowdAttention(1, null, seed), one, 60, 8, t => Walker(t, 0, -8)).Glances > 0) lookedBehind++;
        }
        Check(looked > 130 && looked < 190, "Waiting person glances at an approach in front", looked + "/200 seeds, chance 0.8");
        Check(lookedWalled == 0, "No glance through a wall between them", lookedWalled + "/200");
        Check(lookedBehind == 0, "No glance at an approach from behind", lookedBehind + "/200");
        Check(Run(new CrowdAttention(1, null, 3), one, 60, 8, t => Walker(t, 8, 0)).Glances == 0,
            "Side-on approach stays outside the front cone");
        var seated = new[] { Person(Kind.Seated) };
        var bench = new DriveObstacle(0, 0, .883f, .312f, 0);
        var seatedSight = new SightLine(new[] { bench });
        var shelter = new SightLine(new[] { bench, new DriveObstacle(0, 3.2f, 1.5f, .15f, 0) });
        Check(Run(new CrowdAttention(1, seatedSight, 3), seated, 60, 8, t => Walker(t, 0, 8)).Glances > 0,
            "Seated person sees over their own bench");
        Check(Run(new CrowdAttention(1, shelter, 3), seated, 60, 8, t => Walker(t, 0, 8, 4)).Glances == 0,
            "A shelter wall still blocks a seated person's gaze");

        // Hold, return and cooldown: the player stands 1.6 m away for 20 s.
        float longest = 0, gap = 1e9f; int most = 0, people = 0;
        for (uint seed = 1; seed <= 50; seed++)
        {
            var b = new CrowdAttention(1, null, seed);
            float dt = 1/60f, held = 0, lastOff = -1; int glances = 0; bool on = false;
            for (int k=0; k<20*60; k++)
            {
                b.Observe(one, Walker(k*dt, 0, 8), dt);
                bool now = b.Weight(0) > .5f;
                if (now) { held += dt; longest = Max(longest, held); } else held = 0;
                if (now && !on) { glances++; if (lastOff >= 0) gap = Min(gap, k*dt - lastOff); }
                if (!now && on) lastOff = k*dt;
                on = now;
            }
            most = Math.Max(most, glances);
            if (glances > 0) people++;
        }
        Check(people > 0 && longest <= 2.35f, "No staring: longest look above half weight", F(longest) + " s over 50 seeds, bound 2.35 s = 0.3 s in + 1.8 s longest hold + return");
        Check(most <= 3 && gap >= 6, "Gaze returns and cools down", "at most " + most + " looks in 20 s, shortest gap " + (gap > 1e8f ? "n/a" : F(gap)) + " s");

        var a = new CrowdAttention(1, null, 3);
        // Pause: dt = 0 leaves state untouched.
        for (int k=0; k<36; k++) a.Observe(one, Walker(k/60f, 0, 3), 1/60f);
        float before = a.Weight(0);
        for (int k=0; k<300; k++) a.Observe(one, Walker(36/60f, 0, 3), 0);
        Check(before > .5f && a.Weight(0) == before, "Paused steps hold an active glance", "weight " + F(before, "0.000"));

        // Teleport: a jump of more than 4 m drops all reactions at once.
        a.Observe(one, new Stimulus { OnFoot = true, Player = new Vector3(60, 1.6f, 60) }, 1/60f);
        Check(a.Weight(0) == 0 && !a.Active(0), "Teleport clears reactions");

        // Horn: close startle, habituation, distance cut-off, talking people.
        var talk = new[] { Person(Kind.Talking) };
        Stimulus Horn(bool down, float z) => new Stimulus { InCar = true, Horn = down, Player = new Vector3(0, 1, z), CarSpeed = 0 };
        a = new CrowdAttention(1, null, 5);
        float first = 0, second = 0, latency = -1;
        for (int k=0; k<180; k++)
        {
            float t = k/60f;
            bool down = k == 30 || k == 90;
            a.Observe(talk, Horn(down, 5), 1/60f);
            if (t < 1.4f) { first = Max(first, a.Startle(0)); if (latency < 0 && a.Startle(0) > .3f) latency = t + 1/60f - .5f; }
            else second = Max(second, a.Startle(0));
        }
        Check(first > .5f && latency >= 0 && latency <= .05f, "Horn at 5 m startles at once", "peak " + F(first) + ", " + F(latency*1000, "0") + " ms");
        Check(second < first*.7f && second > 0, "Second horn 1 s later is weaker", F(second));
        var far = new CrowdAttention(1, null, 5);
        float farPeak = 0;
        for (int k=0; k<60; k++) { far.Observe(talk, Horn(k == 10, 20), 1/60f); farPeak = Max(farPeak, far.Startle(0)); }
        Check(farPeak == 0, "No startle beyond " + CrowdAttention.HornRange + " m");
        a = new CrowdAttention(1, wall, 3);
        for (int k = 0; k < 60; k++) a.Observe(one, Horn(k == 3, 5), 1/60f);
        Check(a.Weight(0) == 0 && a.Startle(0) == 0, "A wall blocks the horn reaction");
        a = new CrowdAttention(1, null, 3);
        for (int k = 0; k < 240; k++)
            a.Observe(one, new Stimulus { InCar = true, Player = new Vector3(0, 1, 5), CarSpeed = 2 }, 1/60f);
        Check(a.Weight(0) == 0, "A moving car cannot trigger an idle look");
        for (int k = 0; k < 6; k++)
            a.Observe(one, new Stimulus { InCar = true, Horn = k == 0, Player = new Vector3(0, 1, 5), CarSpeed = 2 }, 1/60f);
        Check(a.Startle(0) > .5f && a.Active(0), "A moving car can still prompt a horn reaction");
        a = new CrowdAttention(1, null, 3);
        float rearFlinch = 0, rearTurn = 0;
        for (int k = 0; k < 20; k++)
        {
            a.Observe(one, Horn(k == 0, -5), 1/60f);
            rearFlinch = Max(rearFlinch, a.Startle(0));
            rearTurn = Max(rearTurn, a.Weight(0));
        }
        Check(rearFlinch > .3f && rearTurn == 0, "A rear horn can flinch without turning the head");
        var chat = new CrowdAttention(1, null, 5);
        Check(Run(chat, talk, 60, 8, t => Walker(t, 0, 8)).Glances == 0, "Talking people ignore a walker");

        // Refresh rates: same onset and release within 0.1 s.
        var rates = new[] { 30f, 59.94f, 60f, 120f, 143.856f, 240f };
        var traces = new List<(float, Trace)>();
        foreach (float hz in rates) traces.Add((hz, Run(new CrowdAttention(1, null, 11), one, hz, 10, t => Walker(t, 0, 8))));
        float onsetSpread = 0, releaseSpread = 0; bool same = true;
        foreach (var (_, t) in traces)
        {
            onsetSpread = Max(onsetSpread, Abs(t.Onset - traces[2].Item2.Onset));
            releaseSpread = Max(releaseSpread, Abs(t.Release - traces[2].Item2.Release));
            same &= t.Glances == traces[2].Item2.Glances;
        }
        Check(same && traces[2].Item2.Glances > 0 && onsetSpread <= .1f && releaseSpread <= .12f,
            "30–240 Hz agree", "onset ±" + F(onsetSpread*1000, "0") + " ms, release ±" + F(releaseSpread*1000, "0") + " ms vs 60 Hz");

        // Pose: only head, eyelid and jaw change.
        PoseIsolation();
    }

    static void PoseIsolation()
    {
        var ground = new DistrictGround(File.ReadAllBytes(Root+"Ground.bytes"));
        var street = new StreetLife(File.ReadAllText(Root+"Promenades.csv"), ground, File.ReadAllText(Root+"Track.csv"));
        var map = new FreeDriveMap(File.ReadAllText(Root+"Route.csv"));
        var car = new DriveModel();
        var pose = new Stride();
        var att = new CrowdAttention(street.Residents.Length, null, 1);
        var people = new Subject[street.Residents.Length];
        // Force a full glance and a full startle on every resident: the player
        // stands 2 m to the front-left of each in turn, horn held from the car.
        int moved = 0, tested = 0;
        float worstYaw = 0, worstJoint = 0;
        foreach (var start in map.Starts)
        {
        car.Reset(start.X, start.Z, start.Yaw);
        street.Reset(car);
        for (int i=0; i<street.Residents.Length; i++)
        {
            var r = street.Residents[i];
            if (!r.Visible) continue;
            pose.Solve(street, r, Umbrellas.Arm(.8f), Umbrellas.Open(.8f));
            var original = (Stride.Joint[])pose.Joints.Clone();
            var grip = pose.UmbrellaGrip;
            CrowdAttention.Capture(street, people);
            var one = new[] { people[i] };
            var single = new CrowdAttention(1, null, (uint)i);
            float side = .9f;
            var eye = one[0].Eye + new Vector3(Sin(r.Facing+side), 0, Cos(r.Facing+side))*3;
            for (int k=0; k<30; k++)
                single.Observe(one, new Stimulus { InCar = true, Horn = k == 1, Player = eye }, 1/60f);
            ApplyInto(single, pose);
            tested++;
            for (int j=0; j<original.Length; j++)
            {
                bool allowed = j == 1 || j == 2 || j == 3;
                float dp = Vector3.Distance(original[j].Point, pose.Joints[j].Point);
                float dq = original[j].Rotation == pose.Joints[j].Rotation ? 0 : 1 - Abs(Quaternion.Dot(original[j].Rotation, pose.Joints[j].Rotation));
                if (!allowed) worstJoint = Max(worstJoint, dp + dq + (original[j].Rotation == pose.Joints[j].Rotation ? 0 : 1));
                else if (dp > 0 || dq > 0) moved++;
            }
            Vector3 f = Vector3.Transform(Vector3.UnitZ, pose.Joints[1].Rotation);
            worstYaw = Max(worstYaw, Abs(Atan2(f.X, f.Z)));
            if (pose.UmbrellaGrip != grip) worstJoint = 1;
        }
        }
        Check(tested > 100 && worstJoint == 0, "Hips, legs, feet, hands, tote and umbrella untouched",
              tested + " resident poses at " + map.Starts.Count + " starts, " + moved + " head, eyelid and jaw joint changes");
        Check(worstYaw <= CrowdAttention.MaxYaw + .25f, "Head never turns past the limit", "max " + F(worstYaw*180/PI, "0.0") + "°, limit " + F(CrowdAttention.MaxYaw*180/PI, "0") + "° (+ idle look)");
    }

    static void ApplyInto(CrowdAttention a, Stride pose) => a.Apply(pose, 0);

    // ---------------------------------------------------------------- district

    static float Hz = 60;
    static readonly List<(float, List<int>)> Rates = new List<(float, List<int>)>();

    static void District()
    {
        foreach (float hz in new[] { 30f, 144f, 240f }) { Hz = hz; DistrictAt(); }
        Hz = 60;
        DistrictAt();
    }

    static void DistrictAt()
    {
        Console.WriteLine("-- district replay");
        var ground = new DistrictGround(File.ReadAllBytes(Root+"Ground.bytes"));
        var map = new FreeDriveMap(File.ReadAllText(Root+"Route.csv"));
        var street = new StreetLife(File.ReadAllText(Root+"Promenades.csv"), ground, File.ReadAllText(Root+"Track.csv"));
        var walls = new SightLine(ground.Obstacles);
        int n = street.Residents.Length;
        var people = new Subject[n];
        var car = new DriveModel();
        var pose = new Stride();
        var gait = new PavementGait(n);
        if (Hz == 60) Console.WriteLine("residents " + n);

        var looks = new List<int>();
        // Scripted approaches: for each walking or waiting resident pick a
        // straight 8 m pavement line ending 1.6 m in front, then walk it.
        var rng = new Random(275);
        int scenarios = 0, glanced = 0, wallFrames = 0, maxRays = 0;
        long rays = 0, steps = 0;
        double worstMs = 0, totalMs = 0;
        var watch = new Stopwatch();
        var samples = new List<double>();
        for (int i=0; i<n && scenarios < 60; i += 3)
        {
            var r = street.Residents[i];
            if (r.Seated || r.Role == 5 || r.Conversation != 0) continue;
            car.Reset(map.Starts[0].X, map.Starts[0].Z, map.Starts[0].Yaw);
            street.Reset(car);
            Vector2 home = r.Position;
            // Try eight directions inside the front cone for a clear pavement line.
            Vector2 from = default; bool found = false;
            for (int k=0; k<8 && !found; k++)
            {
                float a = r.Facing + (k-3.5f)*.3f;
                var dir = new Vector2(Sin(a), Cos(a));
                found = true;
                for (float s = 1.6f; s <= 8; s += .25f)
                {
                    var p = home + dir*s;
                    if (ground.Sample(p.X, p.Y).Kind != DriveSurfaceKind.Sidewalk ||
                        walls.Fraction(home.X, home.Y, p.X, p.Y) < .999f) { found = false; break; }
                }
                from = home + dir*8;
            }
            if (!found) continue;
            car.Reset(from.X + 40, from.Y + 40, 0);
            scenarios++;
            var att = new CrowdAttention(n, walls, 275);
            bool any = false;
            float occluded = 0;
            for (int k=0; k<(int)Round(6*Hz); k++)
            {
                float t = k/Hz;
                Vector2 to = street.Residents[i].Position + Vector2.Normalize(from - street.Residents[i].Position)*1.6f;
                Vector2 at = Vector2.Lerp(from, to, Min(1, t*1.4f/Max(.01f, Vector2.Distance(from, to))));
                float gy = ground.Sample(at.X, at.Y).Height;
                street.Step(car, 1/Hz, new DriveObstacle(at.X, at.Y, .25f, .25f, 0));
                CrowdAttention.Capture(street, people);
                var stim = new Stimulus { OnFoot = true, Player = new Vector3(at.X, gy+1.62f, at.Y) };
                watch.Restart();
                att.Observe(people, stim, 1/Hz);
                watch.Stop();
                double ms = watch.Elapsed.TotalMilliseconds;
                if (k > 30) { worstMs = Math.Max(worstMs, ms); totalMs += ms; steps++; samples.Add(ms); }
                rays += att.Rays; maxRays = Math.Max(maxRays, att.Rays);
                any |= att.Weight(i) > .5f;
                // Independent check: everyone with a strong look must have a clear line.
                for (int j=0; j<n; j++)
                {
                    if (att.Weight(j) <= .5f || att.Startle(j) > 0) continue;
                    if (walls.Fraction(people[j].Eye.X, people[j].Eye.Z, at.X, at.Y) < .999f) occluded += 1/60f;
                }
            }
            if (occluded > .3f) wallFrames++;
            if (any) { glanced++; looks.Add(i); }
        }
        if (Hz != 60) { Rates.Add((Hz, looks)); return; }
        foreach (var (hz, other) in Rates)
            Check(string.Join(",", other) == string.Join(",", looks), "Same residents look at " + F(hz, "0") + " Hz as at 60 Hz", other.Count + " vs " + looks.Count);
        Check(scenarios >= 20, "Scripted pavement approaches", scenarios + " residents with a clear 8 m line");
        Check(glanced > scenarios*.35f && glanced < scenarios, "Some, not all, look up", glanced + "/" + scenarios);
        Check(wallFrames == 0, "No sustained look through a wall (>0.3 s)", wallFrames + " scenarios");
        Check(maxRays <= CrowdAttention.RayBudget, "Sight-line budget", "max " + maxRays + " rays/step, mean " + F((float)rays/Math.Max(1, scenarios*360), "0.00"));
        samples.Sort();
        double p99 = samples[(int)(samples.Count*.99)];
        Check(p99 < .5, "Observe cost, " + n + " residents", "mean " + F((float)(totalMs/steps)*1000, "0") + " µs, p99 " + F((float)p99*1000, "0") + " µs, worst " + F((float)worstMs*1000, "0") + " µs over " + samples.Count + " steps (this container, includes JIT and scheduler noise)");

        // Idling GT and horn at each start.
        int idleLooks = 0, inRange = 0, startled = 0, hornRange = 0;
        foreach (var start in map.Starts)
        {
            car.Reset(start.X, start.Z, start.Yaw);
            street.Reset(car);
            var att = new CrowdAttention(n, walls, 2);
            var seen = new bool[n];
            var shocked = new bool[n];
            var near = new bool[n];
            for (int k=0; k<15*60; k++)
            {
                street.Step(car, 1/60f);
                CrowdAttention.Capture(street, people);
                bool horn = k == 10*60;
                att.Observe(people, new Stimulus { InCar = true, Horn = horn, CarSpeed = car.Speed,
                    Player = new Vector3(car.X, ground.Sample(car.X, car.Z).Height + 1, car.Z) }, 1/60f);
                for (int j=0; j<n; j++)
                {
                    if (k == 10*60 && people[j].Visible &&
                        Vector2.Distance(street.Residents[j].Position, new Vector2(car.X, car.Z)) < 8 &&
                        walls.Fraction(people[j].Eye.X, people[j].Eye.Z, car.X, car.Z) >= .999f) near[j] = true;
                    if (k < 10*60 && att.Weight(j) > .5f) seen[j] = true;
                    if (att.Startle(j) > .3f) shocked[j] = true;
                }
            }
            for (int j=0; j<n; j++)
            {
                float d = Vector2.Distance(street.Residents[j].Position, new Vector2(car.X, car.Z));
                if (d < CrowdAttention.CarRange && street.Residents[j].Visible) inRange++;
                if (near[j]) hornRange++;
                if (seen[j]) idleLooks++;
                if (shocked[j]) startled++;
            }
        }
        Check(idleLooks <= inRange + 6, "Idling GT: glances stay near the car", idleLooks + " residents looked over 10 s at " + map.Starts.Count + " starts; " + inRange + " within " + CrowdAttention.CarRange + " m at the end");
        Check(startled >= hornRange, "Horn startles those close by", startled + " startled; " + hornRange + " within 8 m");

        // Determinism and steady allocations over the full crowd with Apply.
        car.Reset(map.Starts[0].X, map.Starts[0].Z, map.Starts[0].Yaw);
        float[] RunSeed(uint seed)
        {
            street.Reset(car);
            gait.Reset();
            var att = new CrowdAttention(n, walls, seed);
            var w = new float[n];
            Vector2 c = new Vector2(car.X, car.Z);
            for (int k=0; k<900; k++)
            {
                float a = k/900f*Tau;
                var at = c + new Vector2(Sin(a), Cos(a))*5;
                street.Step(car, 1/60f, new DriveObstacle(at.X, at.Y, .25f, .25f, 0));
                CrowdAttention.Capture(street, people);
                att.Observe(people, new Stimulus { OnFoot = true, Player = new Vector3(at.X, 1.6f + ground.Sample(at.X, at.Y).Height, at.Y) }, 1/60f);
                for (int j=0; j<n; j++) w[j] += att.Weight(j);
            }
            return w;
        }
        var w1 = RunSeed(9); var w2 = RunSeed(9); var w3 = RunSeed(10);
        bool identical = true, differs = false;
        for (int j=0; j<n; j++) { identical &= w1[j] == w2[j]; differs |= w1[j] != w3[j]; }
        Check(identical && differs, "Deterministic per seed", "same seed identical, another seed differs");

        {
            street.Reset(car);
            gait.Reset();
            var att = new CrowdAttention(n, walls, 4);
            Vector2 c = new Vector2(car.X, car.Z);
            for (int k=0; k<1200; k++)
            {
                float a = k/600f*Tau;
                var at = c + new Vector2(Sin(a), Cos(a))*4;
                street.Step(car, 1/60f, new DriveObstacle(at.X, at.Y, .25f, .25f, 0));
                CrowdAttention.Capture(street, people);
                att.Observe(people, new Stimulus { OnFoot = true, InCar = false, Horn = k % 300 == 0,
                    Player = new Vector3(at.X, 1.6f, at.Y) }, 1/60f);
                for (int j=0; j<n; j++)
                {
                    var r = street.Residents[j];
                    if (!r.Visible) continue;
                    pose.Solve(street, r);
                    gait.Apply(pose, street, j, 1/60f);
                    att.Apply(pose, j);
                }
            }
            long ours = 0;
            for (int k=0; k<600; k++)
            {
                long b0 = GC.GetAllocatedBytesForCurrentThread();
                CrowdAttention.Capture(street, people);
                att.Observe(people, new Stimulus { OnFoot = true, Player = new Vector3(c.X+1, 1.6f, c.Y+1) }, 1/60f);
                for (int j=0; j<n; j++) att.Apply(pose, j);
                ours += GC.GetAllocatedBytesForCurrentThread() - b0;
            }
            Check(ours == 0, "Zero steady allocations (Capture + Observe + Apply)", ours + " bytes over 600 steps");
        }
    }
}
