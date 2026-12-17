using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Numerics;
using System.Runtime.CompilerServices;
using PragueDrive;
using PragueDrive.LookBack;
using static System.Math;

// Drives the production crowd (StreetLife, Stride, PavementGait, Umbrellas) on the
// baked Smíchov data, records it with StreetLifeTape beside the production
// LookBackTape and StreetMotionTape, and checks playback against the live poses.
// CrowdAttention is left out (it needs the SightLine mesh); it only turns the head
// and upper body after solving, and the tape stores whatever pose is final.
static class Program
{
    static int failures;
    static string Data(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static string Here(string name) => Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../..", name));
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));

    static void Check(bool ok, string what)
    {
        Console.WriteLine((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    static StreetVehicles Fleet() => new StreetVehicles(new StreetTram(File.ReadAllText(Data("Track.csv"))), Ground,
        File.ReadAllText(Data("Lanes.csv")),
        new StreetTram(File.ReadAllText(Data("ReturnTrack.csv")), returnService: true));

    static StreetLife Street() => new StreetLife(File.ReadAllText(Data("Promenades.csv")), Ground,
        File.ReadAllText(Data("Track.csv")), File.ReadAllText(Data("ReturnTrack.csv")));

    // The crowd half of StreetCrowd.Step/Draw without Unity objects.
    sealed class Crowd
    {
        public readonly StreetLife Street = Program.Street();
        public readonly PavementGait Gait;
        public readonly Stride Pose = new Stride();
        public float Rain, Wetness;
        public Crowd() { Gait = new PavementGait(Street.Residents.Length); }
        public void Reset(DriveModel car) { Street.Reset(car); Gait.Reset(); Wetness = Rain; }

        // visit(i, person, pose, style) is the hook point the installer adds to StreetCrowd.Draw.
        public void Step(StreetLife.Vehicle car, float dt, StreetLifeTape tape, Action<int, Stride> truth = null)
        {
            Street.Step(car, dt);
            Wetness = Umbrellas.Advance(Wetness, Rain, dt);
            tape?.BeginStage();
            for (int i = 0; i < Street.Residents.Length; i++)
            {
                var person = Street.Residents[i];
                if (!person.Visible) { Gait.Forget(i); continue; }
                float umbrella = Umbrellas.Deploy(person, Wetness);
                Pose.Solve(Street, person, Umbrellas.Arm(umbrella), Umbrellas.Open(umbrella));
                Gait.Apply(Pose, Street, i, dt);
                int style = 2 * Umbrellas.Palette(person) + (person.Batch & 1);
                if (tape != null) StreetLifeCapture.Stage(tape, i, person, Pose, style);
                truth?.Invoke(i, Pose);
            }
        }

        public ulong Hash()
        {
            ulong h = 1469598103934665603;
            void Mix(float f) { h = (h ^ (uint)BitConverter.SingleToInt32Bits(f)) * 1099511628211; }
            foreach (var p in Street.Residents)
            {
                Mix(p.Position.X); Mix(p.Position.Y); Mix(p.Facing); Mix(p.Walk); Mix(p.Beat); Mix(p.DistanceSquared);
                Mix(p.Visible ? 1 : 0);
            }
            foreach (var b in Street.Boxes) { Mix(b.X); Mix(b.Z); Mix(b.HalfWidth); Mix(b.HalfLength); }
            Mix(Wetness);
            return h;
        }
    }

    // World-space joints of a live pose or a replayed frame.
    static void Joints(Stride pose, Vector3[] world)
    {
        for (int j = 0; j < pose.Joints.Length; j++) world[j] = pose.World(pose.Joints[j].Point);
        world[^1] = pose.UmbrellaWorld;
    }

    static void Joints(ResidentFrame f, Vector3[] world)
    {
        for (int j = 0; j < f.Points.Length; j++) world[j] = f.World(f.Points[j]);
        world[^1] = f.UmbrellaWorld;
    }

    static StreetLife.Vehicle Along(float station)
    {
        var p = Map.At(station);
        return new StreetLife.Vehicle(p.X, p.Z, p.Yaw, 9);
    }

    static int Main(string[] args)
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        var rows = new List<string> { "render_hz,tape_hz,rain,frames_compared,residents_seen,worst_joint_m,p99_joint_m,worst_umbrella_m,worst_exact_joint_m,worst_arm,identity_mismatches,cuts,bytes,capacity" };
        foreach (int render in new[] { 30, 60, 144 })
        foreach (float rain in new[] { 0f, 1f })
            rows.Add(Accuracy(render, 30, rain, 120));
        Behaviour();
        Seated();
        CarsAndTramsUnchanged();
        Views();
        File.WriteAllLines(Here("results.csv"), rows);
        foreach (var r in rows) Console.WriteLine(r);
        Console.WriteLine(failures == 0 ? "All street life replay checks passed" : $"{failures} failures");
        return failures == 0 ? 0 : 1;
    }

    struct Truth { public double Time; public int[] Ids; public Vector3[][] World; public float[] Arm; }

    // Drive along the route past Anděl and record. Every 10 s compare the tape with
    // the live pose of each recorded person on every drawn frame still in the window.
    static string Accuracy(int render, int tapeHz, float rain, double seconds)
    {
        var crowd = new Crowd { Rain = rain };
        var car = new DriveModel();
        var start = Map.Starts[0];
        car.Reset(start.X, start.Z, start.Yaw);
        crowd.Reset(car);
        var tape = StreetLifeCapture.Tape(crowd.Street.Residents.Length, 8, 12, tapeHz);
        int joints = Stride.Bind.Length + 1;
        var live = new Dictionary<int, Vector3[]>();
        var liveArm = new Dictionary<int, float>();
        var history = new Truth[10 * render + 2];
        for (int i = 0; i < history.Length; i++)
        {
            history[i].Ids = new int[tape.Slots];
            history[i].World = new Vector3[tape.Slots][];
            history[i].Arm = new float[tape.Slots];
            for (int s = 0; s < tape.Slots; s++) history[i].World[s] = new Vector3[joints];
        }
        var frames = new ResidentFrame[tape.Slots];
        for (int s = 0; s < frames.Length; s++) frames[s] = new ResidentFrame(Stride.Bind.Length);
        var world = new Vector3[joints];
        var errors = new List<double>();
        var seen = new HashSet<int>();
        double dt = 1.0 / render, time = 0, worst = 0, worstUmbrella = 0, worstExact = 0, worstArm = 0;
        int compared = 0, identity = 0, cuts = 0;
        ushort[] lastEpoch = new ushort[tape.Slots];
        float station = start.Station;
        for (int f = 0; f < seconds * render; f++)
        {
            station = (float)((station + 9 * dt) % Map.Length);
            live.Clear(); liveArm.Clear();
            crowd.Step(Along(station), (float)dt, tape, (i, pose) =>
            {
                var w = new Vector3[joints];
                Joints(pose, w);
                live[i] = w;
                liveArm[i] = pose.UmbrellaArm;
            });
            time += dt;
            tape.Commit(time);
            // Exact-time read back and the truth for later comparisons.
            Check0(tape.TrySample(time, frames), "newest frame readable");
            ref var now = ref history[f % history.Length];
            now.Time = time;
            for (int s = 0; s < tape.Slots; s++)
            {
                var fr = frames[s];
                now.Ids[s] = fr.Visible ? fr.Resident : -1;
                if (fr.Epoch != lastEpoch[s]) { cuts++; lastEpoch[s] = fr.Epoch; }
                if (!fr.Visible) continue;
                seen.Add(fr.Resident);
                if (!live.TryGetValue(fr.Resident, out var truth)) { identity++; now.Ids[s] = -1; continue; }
                Array.Copy(truth, now.World[s], joints);
                now.Arm[s] = liveArm[fr.Resident];
                // At the newest time the tape holds exactly this frame (only fixed-point error),
                // unless thinning replaced it, which is also this frame.
                Joints(fr, world);
                for (int j = 0; j < joints; j++) worstExact = Max(worstExact, Vector3.Distance(world[j], truth[j]));
            }
            if (f % (10 * render) != 10 * render - 1) continue;
            for (int k = Max(0, f - history.Length + 1); k <= f; ++k)
            {
                var t = history[k % history.Length];
                if (t.Time < time - 10) continue;
                if (!tape.TrySample(t.Time, frames)) { identity++; continue; }
                for (int s = 0; s < tape.Slots; s++)
                {
                    int want = t.Ids[s];
                    if (want < 0) continue;
                    var fr = frames[s];
                    if (!fr.Visible || fr.Resident != want) { identity++; continue; }
                    compared++;
                    Joints(fr, world);
                    double e = 0;
                    for (int j = 0; j < joints - 1; j++) e = Max(e, Vector3.Distance(world[j], t.World[s][j]));
                    errors.Add(e);
                    worst = Max(worst, e);
                    if (fr.Arm >= .125f) worstUmbrella = Max(worstUmbrella, Vector3.Distance(world[joints - 1], t.World[s][joints - 1]));
                    worstArm = Max(worstArm, Abs(fr.Arm - t.Arm[s]));
                }
            }
        }
        errors.Sort();
        double p99 = errors.Count == 0 ? double.NaN : errors[(int)(errors.Count * .99)];
        string tag = $"{render} Hz drawn, {tapeHz} Hz tape, rain {rain}";
        Check(identity == 0, $"{tag}: every recorded slot shows the same person as the live frame ({identity} mismatches, {compared} poses)");
        Check(worstExact < .002, $"{tag}: newest frame within fixed-point error ({worstExact * 1000:0.000} mm)");
        Check(tape.Saturated == 0, $"{tag}: no fixed-point value clamped ({tape.Saturated})");
        Check(seen.Count >= tape.Slots, $"{tag}: {seen.Count} different residents recorded on the drive");
        if (rain > 0) Check(worstArm < .02 && worstUmbrella < .25, $"{tag}: umbrella arm within {worstArm:0.000}, canopy grip within {worstUmbrella:0.000} m");
        return $"{render},{tapeHz},{rain},{compared},{seen.Count},{worst:0.000000},{p99:0.000000},{worstUmbrella:0.000000},{worstExact:0.000000},{worstArm:0.0000},{identity},{cuts},{tape.Bytes},{tape.Capacity}";
    }

    static void Check0(bool ok, string what) { if (!ok) Check(false, what); }

    static void Behaviour()
    {
        const int Hz = 60;
        var crowd = new Crowd { Rain = .6f };
        var twin = new Crowd { Rain = .6f };
        var car = new DriveModel();
        var start = Map.Starts[0];
        car.Reset(start.X, start.Z, start.Yaw);
        crowd.Reset(car); twin.Reset(car);
        var tape = StreetLifeCapture.Tape(crowd.Street.Residents.Length);
        var frames = New(tape); var again = New(tape); var other = New(tape);
        double time = 0;
        var parked = new StreetLife.Vehicle(start.X, start.Z, start.Yaw, 0);
        void Frame(StreetLife.Vehicle v, bool record = true, bool cut = false)
        {
            crowd.Step(v, 1f / Hz, record ? tape : null);
            twin.Step(v, 1f / Hz, null);
            time += 1.0 / Hz;
            if (record) tape.Commit(time, cut);
        }
        for (int f = 0; f < 20 * Hz; f++) Frame(parked);
        Check(tape.Newest - tape.Oldest > 11.9, $"parked at Anděl: window {tape.Newest - tape.Oldest:0.00} s, {tape.Count} samples");

        // Seated residents are recorded like walkers.
        tape.TrySample(tape.Newest, frames);
        int seated = 0, walking = 0;
        foreach (var fr in frames)
            if (fr.Visible) { if (crowd.Street.Residents[fr.Resident].Seated) seated++; else walking++; }
        Console.WriteLine($"info parked at Anděl: {walking} walking and {seated} seated residents in the eight slots");

        // Pause and seek: repeated and out-of-order samples give the same frame.
        bool same = true;
        var rng = new Random(413);
        for (int k = 0; k < 2000; k++)
        {
            double t = tape.Oldest + rng.NextDouble() * (tape.Newest - tape.Oldest);
            tape.TrySample(t, frames);
            tape.TrySample(tape.Oldest + rng.NextDouble() * (tape.Newest - tape.Oldest), other);
            tape.TrySample(t, again);
            for (int s = 0; s < frames.Length; s++) same &= Same(frames[s], again[s]);
        }
        Check(same, "pause and random seek: 2,000 seeks repeat bit-identically");

        // Reverse scrub at 240 Hz: within an epoch nobody steps further than a walker can.
        double worstStep = 0; int epochChanges = 0;
        var prev = New(tape); bool first = true;
        for (double t = tape.Newest; t >= tape.Oldest; t -= 1.0 / 240)
        {
            tape.TrySample(t, frames);
            if (!first)
                for (int s = 0; s < frames.Length; s++)
                {
                    if (!frames[s].Visible || !prev[s].Visible) continue;
                    if (frames[s].Epoch != prev[s].Epoch || frames[s].Resident != prev[s].Resident) { epochChanges++; continue; }
                    worstStep = Max(worstStep, Vector3.Distance(frames[s].Origin, prev[s].Origin));
                }
            Copy(frames, prev); first = false;
        }
        Check(worstStep < 6.0 / 240 * 8 + .25, $"reverse scrub: largest root step per 1/240 s within an epoch {worstStep:0.0000} m ({epochChanges} slot changes)");

        // Exit: replay never advances or changes the crowd. Compare with a twin never recorded or replayed.
        Check(crowd.Hash() == twin.Hash(), "after scrubbing, the live crowd equals an unrecorded twin (positions, gait, collision boxes)");
        for (int f = 0; f < 30 * Hz; f++) Frame(parked);
        Check(crowd.Hash() == twin.Hash(), "30 s later, still identical to the twin");

        // Reset: teleport to Na Konvářce with a marked cut. No slot blends across it.
        var hill = Map.Starts[Min(4, Map.Starts.Count - 1)];
        car.Reset(hill.X, hill.Z, hill.Yaw);
        crowd.Reset(car); twin.Reset(car);
        double resetAt = time;
        var up = new StreetLife.Vehicle(hill.X, hill.Z, hill.Yaw, 0);
        Frame(up, cut: true);
        for (int f = 0; f < 6 * Hz; f++) Frame(up);
        tape.TrySample(resetAt - 1.0 / Hz, frames);
        tape.TrySample(resetAt + 1.0 / Hz, again);
        bool noCarry = true;
        for (int s = 0; s < frames.Length; s++)
            if (frames[s].Visible && again[s].Visible) noCarry &= frames[s].Epoch != again[s].Epoch;
        double worstAcross = 0;
        tape.TrySample(resetAt - .2 - 1.0 / 960, prev);
        for (double t = resetAt - .2; t <= resetAt + .2; t += 1.0 / 960)
        {
            tape.TrySample(t, frames);
            for (int s = 0; s < frames.Length; s++)
                if (frames[s].Visible && prev[s].Visible && frames[s].Epoch == prev[s].Epoch)
                    worstAcross = Max(worstAcross, Vector3.Distance(frames[s].Origin, prev[s].Origin));
            Copy(frames, prev);
        }
        Check(noCarry, $"reset at {resetAt:0.00} s ({hill.Name}): every slot starts a new epoch");
        Check(worstAcross < .05, $"reset: no teleport is blended, largest step per 1/960 s {worstAcross:0.0000} m");

        // Weather: a dry tape then a shower. The recorded umbrella follows the live crowd.
        crowd.Rain = twin.Rain = 1;
        for (int f = 0; f < 12 * Hz; f++) Frame(up);
        tape.TrySample(tape.Newest, frames);
        int carrying = 0;
        foreach (var fr in frames) if (fr.Visible && fr.Arm >= .125f) carrying++;
        Console.WriteLine($"info {hill.Name} after 12 s of rain: {carrying} of the eight slots carry an umbrella");

        // Getting out (seat change) clears the tape; nothing before it can play.
        double cleared = time;
        tape.Clear();
        for (int f = 0; f < 10 * Hz; f++) Frame(up, record: false);
        for (int f = 0; f < 3 * Hz; f++) Frame(up);
        Check(!tape.TrySample(cleared - 1, frames), "getting out clears the tape");
        Check(tape.Oldest > cleared + 9.9, $"tape restarts {tape.Oldest - cleared:0.00} s after the clear");
        Check(crowd.Hash() == twin.Hash(), "after reset, weather and clear, the live crowd still equals the twin");

        // Warm allocation: staging, commit and sampling only (the crowd itself is production code).
        for (int f = 0; f < 15 * Hz; f++) Frame(up);
        long bytes = 0;
        for (int f = 0; f < 3000; f++)
        {
            crowd.Street.Step(up, 1f / Hz);
            long before = GC.GetAllocatedBytesForCurrentThread();
            tape.BeginStage();
            for (int i = 0; i < crowd.Street.Residents.Length; i++)
            {
                var person = crowd.Street.Residents[i];
                if (!person.Visible) continue;
                if ((i & 7) == 0) crowd.Pose.Solve(crowd.Street, person);
                StreetLifeCapture.Stage(tape, i, person, crowd.Pose, 0);
            }
            time += 1.0 / Hz;
            tape.Commit(time);
            tape.TrySample(time - (f % 600) / 60.0, frames);
            bytes += GC.GetAllocatedBytesForCurrentThread() - before;
        }
        Check(bytes == 0, $"3,000 warm stage+commit+sample frames allocate {bytes} B");
        Check(tape.Bytes < 1_200_000, $"working memory {tape.Bytes:N0} B: {tape.Slots} slots × {tape.Capacity} samples × {tape.SlotBytes} B + staging for {tape.Residents} residents");
    }

    // Park at every route start; count seated people the tape keeps and their pose error.
    static void Seated()
    {
        const int Hz = 30;
        int seated = 0; double worst = 0;
        var names = new List<string>();
        var probe = new Crowd();
        var spots = new List<(float X, float Z, string Name)>();
        foreach (var p in probe.Street.Residents)
            if (p.Seated) spots.Add((p.Start.X, p.Start.Y, $"seat at ({p.Start.X:0},{p.Start.Y:0})"));
        Console.WriteLine($"info {spots.Count} seated residents in the crowd table");
        foreach (var spot in spots)
        {
            var place = new FreeDriveMap.Place(0, spot.X + 6, spot.Z, 0, spot.Name);
            var crowd = new Crowd();
            var car = new DriveModel();
            car.Reset(place.X, place.Z, place.Yaw);
            crowd.Reset(car);
            var tape = StreetLifeCapture.Tape(crowd.Street.Residents.Length);
            var frames = New(tape);
            var v = new StreetLife.Vehicle(place.X, place.Z, place.Yaw, 0);
            var live = new Dictionary<int, Vector3[]>();
            int joints = Stride.Bind.Length + 1;
            int here = 0;
            for (int f = 0; f < 5 * Hz; f++)
            {
                live.Clear();
                crowd.Step(v, 1f / Hz, tape, (i, pose) => { var w = new Vector3[joints]; Joints(pose, w); live[i] = w; });
                tape.Commit((f + 1.0) / Hz);
                tape.TrySample((f + 1.0) / Hz, frames);
                var world = new Vector3[joints];
                foreach (var fr in frames)
                {
                    if (!fr.Visible || !crowd.Street.Residents[fr.Resident].Seated) continue;
                    here++;
                    Joints(fr, world);
                    for (int j = 0; j < joints - 1; j++) worst = Max(worst, Vector3.Distance(world[j], live[fr.Resident][j]));
                }
            }
            if (here > 0) names.Add(place.Name);
            seated += here;
        }
        Console.WriteLine($"info seated residents in the slots: {seated} slot-frames at {string.Join(", ", names)}");
        Check(seated > 0 && worst < .002, $"seated residents replay in their seated pose ({seated} slot-frames, worst joint {worst * 1000:0.000} mm)");
    }

    // The crowd tape is separate state: recording it beside the car and tram tapes
    // leaves their samples identical, bit for bit.
    static void CarsAndTramsUnchanged()
    {
        ulong Run(bool withCrowd)
        {
            const int Hz = 60;
            var v = Fleet();
            var gt = new DriveModel();
            var start = Map.Starts[0];
            gt.Reset(start.X, start.Z, start.Yaw);
            var look = new LookBackTape();
            var street = StreetMotionCapture.Tape(v);
            var crowd = withCrowd ? new Crowd() : null;
            StreetLifeTape tape = crowd == null ? null : StreetLifeCapture.Tape(crowd.Street.Residents.Length);
            if (crowd != null) crowd.Reset(gt);
            for (int f = 0; f < 40 * Hz; f++)
            {
                float throttle = f < 20 * Hz ? 1 : 0;
                gt.Step(1f / Hz, throttle, 1 - throttle, .1f, false);
                v.Step(gt, 1f / Hz);
                crowd?.Step(new StreetLife.Vehicle(gt.X, gt.Z, gt.Yaw, gt.Speed), 1f / Hz, tape);
                if (f == 25 * Hz) look.MarkCut();
                look.Record(f == 0 ? 0 : 1f / Hz, new LookBackFrame { Pose = new RidePose(), Speed = gt.Speed, WorldTime = f / (float)Hz });
                StreetMotionCapture.Record(street, look.Newest, v);
                tape?.Commit(look.Newest);
            }
            ulong h = 1469598103934665603;
            void Mix(ulong x) { h = (h ^ x) * 1099511628211; }
            var cars = new StreetCarPose[street.CarCount];
            var trams = new StreetTramPose[street.TramCount];
            for (double t = street.Oldest; t <= street.Newest; t += 1.0 / 97)
            {
                street.TrySample(t, cars, trams);
                foreach (var c in cars) { Mix((uint)BitConverter.SingleToInt32Bits(c.X)); Mix((uint)BitConverter.SingleToInt32Bits(c.Z)); Mix((uint)BitConverter.SingleToInt32Bits(c.Yaw)); Mix(c.Epoch); Mix(c.Visible ? 1u : 0); }
                foreach (var r in trams) { Mix((uint)BitConverter.SingleToInt32Bits(r.Station)); Mix((uint)BitConverter.SingleToInt32Bits(r.Doors)); Mix(r.Epoch); }
                if (look.TrySample(t, out var frame, out int seg)) { Mix((uint)BitConverter.SingleToInt32Bits(frame.Speed)); Mix((uint)seg); }
            }
            Mix((ulong)BitConverter.DoubleToInt64Bits(gt.X)); Mix((ulong)BitConverter.DoubleToInt64Bits(gt.Z));
            return h;
        }
        ulong without = Run(false), with = Run(true);
        Check(without == with, $"car, tram and LookBack samples identical with and without the crowd tape ({without:x16})");
    }

    // Paired views: live pose vs replayed pose for the eight slots, at a mid-window time.
    static void Views()
    {
        const int Hz = 60;
        var crowd = new Crowd { Rain = 1 };
        var car = new DriveModel();
        var start = Map.Starts[0];
        car.Reset(start.X, start.Z, start.Yaw);
        crowd.Reset(car);
        var tape = StreetLifeCapture.Tape(crowd.Street.Residents.Length);
        int joints = Stride.Bind.Length + 1;
        var history = new List<(double time, Dictionary<int, Vector3[]> poses)>();
        double time = 0;
        float station = start.Station;
        for (int f = 0; f < 10 * Hz; f++)
        {
            station += 9f / Hz;
            var poses = new Dictionary<int, Vector3[]>();
            crowd.Step(Along(station), 1f / Hz, tape, (i, pose) => { var w = new Vector3[joints]; Joints(pose, w); poses[i] = w; });
            time += 1.0 / Hz;
            tape.Commit(time);
            history.Add((time, poses));
        }
        // A drawn frame between two 30 Hz samples (odd index at 60 Hz).
        var pick = history[history.Count / 2 + 1];
        var frames = New(tape);
        tape.TrySample(pick.time, frames);
        var lines = new List<string> { "slot,resident,source,joint,x,y,z" };
        var world = new Vector3[joints];
        for (int s = 0; s < frames.Length; s++)
        {
            if (!frames[s].Visible || !pick.poses.TryGetValue(frames[s].Resident, out var live)) continue;
            Joints(frames[s], world);
            for (int j = 0; j < joints; j++)
            {
                lines.Add($"{s},{frames[s].Resident},live,{j},{live[j].X:0.0000},{live[j].Y:0.0000},{live[j].Z:0.0000}");
                lines.Add($"{s},{frames[s].Resident},replay,{j},{world[j].X:0.0000},{world[j].Y:0.0000},{world[j].Z:0.0000}");
            }
        }
        File.WriteAllLines(Here("views.csv"), lines);
        Console.WriteLine($"info views.csv: {lines.Count - 1} joints at tape time {pick.time:0.000} s");
    }

    static ResidentFrame[] New(StreetLifeTape tape)
    {
        var a = new ResidentFrame[tape.Slots];
        for (int i = 0; i < a.Length; i++) a[i] = new ResidentFrame(tape.JointCount);
        return a;
    }

    static void Copy(ResidentFrame[] from, ResidentFrame[] to)
    {
        for (int i = 0; i < from.Length; i++)
        {
            to[i].Visible = from[i].Visible; to[i].Resident = from[i].Resident; to[i].Epoch = from[i].Epoch;
            to[i].Origin = from[i].Origin;
        }
    }

    static bool Same(ResidentFrame a, ResidentFrame b)
    {
        if (a.Visible != b.Visible || a.Resident != b.Resident || a.Epoch != b.Epoch) return false;
        if (!a.Visible) return true;
        if (a.Origin != b.Origin || a.Rotation != b.Rotation || a.Scale != b.Scale || a.Arm != b.Arm || a.Open != b.Open
            || a.UmbrellaGrip != b.UmbrellaGrip || a.UmbrellaRotation != b.UmbrellaRotation || a.Batch != b.Batch) return false;
        for (int j = 0; j < a.Points.Length; j++)
            if (a.Points[j] != b.Points[j] || a.Rotations[j] != b.Rotations[j]) return false;
        return true;
    }
}
