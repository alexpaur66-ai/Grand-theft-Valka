using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// Offline measurement of foot slide, kerb/grade contact and knee reach for
// the game's pedestrian rig (Crowd/Stride.cs) on the real Smíchov ground,
// comparing the current pose with three versions of the FootPlant post-pass.
internal static class Program
{
    static readonly string Root = AppContext.BaseDirectory;
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Root+"Ground.bytes"));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Root+"Route.csv"));
    static readonly DriveModel Car = new DriveModel();

    static void Check(bool valid, string message)
    {
        if (!valid) throw new InvalidDataException(message);
    }

    sealed class Stats
    {
        internal readonly List<float> Slide = new List<float>();     // per stance, m
        internal readonly List<float> FlatGap = new List<float>();   // planted, |gap| m
        internal readonly List<float> UnevenGap = new List<float>(); // planted on kerb or grade
        internal int YieldSlides, Planted, Uneven, Sink, Float, Swing, Scuff, Frames, Straight;
        internal float MinKnee = 9, BoneError, DropSum, DropMax;

        static float P(List<float> v, float q)
        {
            if (v.Count == 0) return float.NaN;
            var s = v.OrderBy(x => x).ToArray();
            return s[Math.Min(s.Length-1, (int)(q*s.Length))];
        }

        internal string Row(string label) => string.Format(CultureInfo.InvariantCulture,
            "{0,-22} stances {1,5}  slide mean {2,5:0.0} p95 {3,5:0.0} max {4,5:0.0} cm | planted |gap| p95 flat {5,4:0.0} uneven {6,4:0.0} cm ({7:0.0}% uneven), sink>1cm {8:0.00}%, float>2cm {9:0.00}% | swing scuff {10:0.00}% | straight knee {11:0.00}%, min knee {12:0.00} m, drop mean {13:0.0} max {14:0.0} cm, bone err {15:0.0000} | slides>5cm while yielding/blending {16}/{17}",
            label, Slide.Count, 100*(Slide.Count>0 ? Slide.Average() : 0), 100*P(Slide,.95f), 100*(Slide.Count>0 ? Slide.Max() : 0),
            100*P(FlatGap,.95f), 100*P(UnevenGap,.95f), 100f*Uneven/Math.Max(1,Planted),
            100f*Sink/Math.Max(1,Planted), 100f*Float/Math.Max(1,Planted), 100f*Scuff/Math.Max(1,Swing),
            100f*Straight/Math.Max(1,2*Frames), MinKnee, 100*DropSum/Math.Max(1,Frames), 100*DropMax, BoneError, YieldSlides, Slide.Count(x => x > .05f));

        internal float SlideP95 => P(Slide, .95f);
        internal float UnevenP95 => P(UnevenGap, .95f);
        internal float SinkRate => (float)Sink/Math.Max(1, Planted);
        internal float StraightRate => (float)Straight/Math.Max(1, 2*Frames);
    }

    sealed class Track
    {
        internal readonly FootPlant.Memory Memory = new FootPlant.Memory();
        internal readonly bool[] WasPlanted = new bool[2], Yielded = new bool[2];
        internal readonly Vector3[] Heel = new Vector3[2], Toe = new Vector3[2];
        internal readonly float[] Slide = new float[2];
    }

    // Run the district from each of the six starts and collect metrics per
    // mesh band: detail mesh within 20 m, far mesh beyond.
    static (Stats Detail, Stats Far, ulong Hash) Run(FootPlant.Mode mode, float hz, float seconds, int pauseEvery = 0)
    {
        var street = new StreetLife(File.ReadAllText(Root+"Promenades.csv"), Ground, File.ReadAllText(Root+"Track.csv"));
        var pose = new Stride();
        var plant = new FootPlant();
        var detail = new Stats();
        var far = new Stats();
        ulong hash = 1469598103934665603;
        float dt = 1/hz;
        foreach (var start in Map.Starts)
        {
            Car.Reset(start.X, start.Z, start.Yaw);
            street.Reset(Car);
            var tracks = street.Residents.ToDictionary(r => r, r => new Track());
            int frames = (int)Round(seconds*hz);
            for (int f=0; f<frames; f++)
            {
                bool paused = pauseEvery > 0 && f % pauseEvery == pauseEvery-1;
                float step = paused ? 0 : dt;
                street.Step(Car, step);
                foreach (var person in street.Residents)
                {
                    if (person.Role != 0 || !person.Visible) continue;
                    var t = tracks[person];
                    pose.Solve(street, person);
                    var joints = plant.Apply(pose, Ground, t.Memory, mode, step);
                    var stats = person.DistanceSquared <= 20*20 ? detail : far;
                    Measure(pose, joints, plant.Drop, t, stats, person.Yielding || person.Walk < .99f);
                    foreach (var j in joints)
                    {
                        hash = (hash ^ (ulong)BitConverter.SingleToInt32Bits(j.Point.X)) * 1099511628211;
                        hash = (hash ^ (ulong)BitConverter.SingleToInt32Bits(j.Point.Y)) * 1099511628211;
                    }
                }
            }
        }
        return (detail, far, hash);
    }

    static void Measure(Stride pose, Stride.Joint[] joints, float drop, Track t, Stats s, bool yielding)
    {
        s.Frames++;
        s.DropSum += drop;
        s.DropMax = Max(s.DropMax, drop);
        for (int k=0; k<2; k++)
        {
            int hip = 9+6*k;
            float thigh = Vector3.Distance(joints[hip].Point, joints[hip+1].Point);
            float shin = Vector3.Distance(joints[hip+1].Point, joints[hip+2].Point);
            s.BoneError = Max(s.BoneError, Max(Abs(thigh-FootPlant.Leg), Abs(shin-FootPlant.Leg)));
            if (Vector3.Distance(joints[hip].Point, joints[hip+2].Point) >= 2*FootPlant.Leg-.0025f) s.Straight++;
            var knee = pose.World(joints[hip+1].Point);
            s.MinKnee = Min(s.MinKnee, knee.Y - Ground.Sample(knee.X, knee.Z).Height);

            var (h, o) = FootPlant.Sole2(joints[hip+2]);
            Vector3 wh = pose.World(h), wt = pose.World(o);
            float gh = Ground.Sample(wh.X, wh.Z).Height, gt = Ground.Sample(wt.X, wt.Z).Height;
            float gap = Min(wh.Y-gh, wt.Y-gt);
            bool planted = FootPlant.Planted(pose, k);
            if (planted)
            {
                s.Planted++;
                bool uneven = Abs(gh-gt) > .03f || Abs(Min(gh, gt) - pose.Origin.Y) > .03f;
                (uneven ? s.UnevenGap : s.FlatGap).Add(Abs(gap));
                if (uneven) s.Uneven++;
                if (gap < -.01f) s.Sink++;
                if (gap > .02f) s.Float++;
            }
            else if (pose.Contact(k) < .5f)
            {
                s.Swing++;
                if (gap < -.01f) s.Scuff++;
            }
            RecordStance(t, s, k, wh, wt, planted, yielding);
        }
    }

    static void RecordStance(Track track, Stats stats, int foot, Vector3 heel, Vector3 toe, bool planted, bool yielding)
    {
        if (planted)
        {
            track.Yielded[foot] |= yielding;
            if (track.WasPlanted[foot])
            {
                // Track the lower end of the sole between frames.
                var d = toe.Y < heel.Y ? toe-track.Toe[foot] : heel-track.Heel[foot];
                track.Slide[foot] += Sqrt(d.X*d.X + d.Z*d.Z);
            }
        }
        else if (track.WasPlanted[foot])
        {
            float slide = track.Slide[foot];
            stats.Slide.Add(slide);
            if (slide > .05f && track.Yielded[foot]) stats.YieldSlides++;
            track.Slide[foot] = 0;
            track.Yielded[foot] = false;
        }
        track.WasPlanted[foot] = planted;
        track.Heel[foot] = heel;
        track.Toe[foot] = toe;
    }

    static void YieldingDuringStance()
    {
        var track = new Track();
        var stats = new Stats();
        var moved = new Vector3(.06f, 0, 0);
        RecordStance(track, stats, 0, default, default, true, false);
        RecordStance(track, stats, 0, moved, moved, true, true);
        RecordStance(track, stats, 1, default, default, true, false);
        RecordStance(track, stats, 0, moved, moved, false, false);
        Check(stats.YieldSlides == 1, "Lost yielding before the left foot lifted");
        RecordStance(track, stats, 1, moved, moved, true, false);
        RecordStance(track, stats, 1, moved, moved, false, true);
        Check(stats.Slide.Count == 2 && stats.YieldSlides == 1, "Counted yielding after the right foot lifted");
    }

    static void Main(string[] args)
    {
        float seconds = args.Length > 0 ? float.Parse(args[0], CultureInfo.InvariantCulture) : 10;
        var results = new Dictionary<(FootPlant.Mode, float), (Stats Detail, Stats Far, ulong Hash)>();
        foreach (float hz in new[] { 10f, 60f, 144f })
        {
            Console.WriteLine($"--- {hz} Hz, {seconds} s from each of {Map.Starts.Count} starts");
            foreach (var mode in new[] { FootPlant.Mode.None, FootPlant.Mode.Lock, FootPlant.Mode.Ground, FootPlant.Mode.Both })
            {
                var r = Run(mode, hz, seconds);
                results[(mode, hz)] = r;
                Console.WriteLine(r.Detail.Row($"{mode} detail <20 m"));
                Console.WriteLine(r.Far.Row($"{mode} far >20 m"));
            }
        }

        // Acceptance checks on the combined pass against the current pose.
        foreach (float hz in new[] { 10f, 60f, 144f })
        {
            var none = results[(FootPlant.Mode.None, hz)];
            var both = results[(FootPlant.Mode.Both, hz)];
            foreach (var (a, b, band) in new[] { (none.Detail, both.Detail, "detail"), (none.Far, both.Far, "far") })
            {
                Check(b.BoneError < 1e-3f, $"{hz} Hz {band}: bone length changed");
                Check(b.SlideP95 <= a.SlideP95 + 1e-4f, $"{hz} Hz {band}: slide got worse");
                Check(b.SinkRate <= a.SinkRate + 1e-4f, $"{hz} Hz {band}: more sinking");
                Check(b.StraightRate <= a.StraightRate + .005f, $"{hz} Hz {band}: more straight knees");
            }
        }
        Check(results[(FootPlant.Mode.None, 60f)].Hash == Run(FootPlant.Mode.None, 60, seconds).Hash, "None is not reproducible");
        Check(results[(FootPlant.Mode.Both, 60f)].Hash == Run(FootPlant.Mode.Both, 60, seconds).Hash, "Both is not reproducible");
        Identity();
        Pause();
        YieldingDuringStance();
        Cost();
        Console.WriteLine("PASS  bones intact, slide and sinking no worse than now, knees bent, reproducible, None is bit-identical, pause holds");
    }

    // Time and allocation of Apply alone, after warm-up, on 60 Hz poses.
    static void Cost()
    {
        var street = new StreetLife(File.ReadAllText(Root+"Promenades.csv"), Ground, File.ReadAllText(Root+"Track.csv"));
        var pose = new Stride();
        var plant = new FootPlant();
        Car.Reset(Map.Starts[0].X, Map.Starts[0].Z, Map.Starts[0].Yaw);
        street.Reset(Car);
        var people = street.Residents.Where(p => p.Role == 0).ToArray();
        var memory = people.ToDictionary(p => p, p => new FootPlant.Memory());
        long calls = 0, ticks = 0, bytes = 0;
        var clock = new System.Diagnostics.Stopwatch();
        for (int f=0; f<600; f++)
        {
            street.Step(Car, 1f/60);
            foreach (var p in people)
            {
                if (!p.Visible) continue;
                pose.Solve(street, p);
                var m = memory[p];
                long before = GC.GetAllocatedBytesForCurrentThread();
                clock.Restart();
                plant.Apply(pose, Ground, m, FootPlant.Mode.Both, 1f/60);
                clock.Stop();
                if (f >= 60) { bytes += GC.GetAllocatedBytesForCurrentThread()-before; ticks += clock.ElapsedTicks; calls++; }
            }
        }
        double us = 1e6*ticks/System.Diagnostics.Stopwatch.Frequency/calls;
        Console.WriteLine($"COST  Both: {us:0.00} µs per resident pose over {calls} calls, {bytes} bytes allocated");
        Check(bytes == 0, "Apply allocates");
    }

    // Mode.None must return the pose bit for bit.
    static void Identity()
    {
        var street = new StreetLife(File.ReadAllText(Root+"Promenades.csv"), Ground, File.ReadAllText(Root+"Track.csv"));
        var pose = new Stride();
        var plant = new FootPlant();
        Car.Reset(Map.Starts[0].X, Map.Starts[0].Z, Map.Starts[0].Yaw);
        street.Reset(Car);
        for (int f=0; f<60; f++)
        {
            street.Step(Car, 1f/60);
            foreach (var p in street.Residents.Where(p => p.Role == 0 && p.Visible))
            {
                pose.Solve(street, p);
                var j = plant.Apply(pose, Ground, new FootPlant.Memory(), FootPlant.Mode.None, 1f/60);
                for (int i=0; i<j.Length; i++)
                    Check(j[i].Point == pose.Joints[i].Point && j[i].Rotation == pose.Joints[i].Rotation, "None changed a joint");
            }
        }
    }

    // With dt = 0 the corrected pose must not change between frames.
    static void Pause()
    {
        var street = new StreetLife(File.ReadAllText(Root+"Promenades.csv"), Ground, File.ReadAllText(Root+"Track.csv"));
        var pose = new Stride();
        var plant = new FootPlant();
        Car.Reset(Map.Starts[1].X, Map.Starts[1].Z, Map.Starts[1].Yaw);
        street.Reset(Car);
        var people = street.Residents.Where(p => p.Role == 0).ToArray();
        var memory = people.ToDictionary(p => p, p => new FootPlant.Memory());
        for (int f=0; f<90; f++)
        {
            street.Step(Car, 1f/60);
            foreach (var p in people.Where(p => p.Visible)) { pose.Solve(street, p); plant.Apply(pose, Ground, memory[p], FootPlant.Mode.Both, 1f/60); }
        }
        var before = new Dictionary<StreetLife.Resident, Vector3[]>();
        for (int f=0; f<3; f++)
        {
            street.Step(Car, 0);
            foreach (var p in people.Where(p => p.Visible))
            {
                pose.Solve(street, p);
                var pts = plant.Apply(pose, Ground, memory[p], FootPlant.Mode.Both, 0).Select(j => pose.World(j.Point)).ToArray();
                if (before.TryGetValue(p, out var old))
                    for (int i=0; i<pts.Length; i++) Check(pts[i] == old[i], "Pose moved while paused");
                before[p] = pts;
            }
        }
    }
}
