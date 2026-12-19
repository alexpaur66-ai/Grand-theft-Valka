// Bench conversation check (tasks 506–508). Loads the shipped Promenades.csv
// and the same table with rows.csv appended, then steps both with the real
// StreetLife and solves poses with the real Stride. Build against an installed
// scratch tree with -p:PD=<scratch>/unity/Assets/PragueDrive to exercise the
// Stride.cs hook; without it the default build only checks BenchConversation
// itself against the unpatched Stride.
using System;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;
using static System.MathF;

internal static class Program
{
    static readonly string Root = AppContext.BaseDirectory;
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Root+"Ground.bytes"));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Root+"Route.csv"));
    static readonly string Track = File.ReadAllText(Root+"Track.csv");
    static readonly string[] Table = File.ReadAllLines(Root+"Promenades.csv").Where(l => l.Length > 0).ToArray();
    static readonly string[] Extra = File.ReadAllLines(Root+"rows.csv").Skip(1).Where(l => l.Length > 0).ToArray();
    // Since #361 the pair ships at the end of Promenades.csv. Appending rows.csv
    // again would put a second, identical pair on the same spot, and the walker
    // yielding between the twins changed resident 222 at 60 and 144 Hz. So the
    // baseline is the table without the pair, and "merged" is the table with it once.
    static readonly bool Installed = Table.Length >= Extra.Length && Table.Skip(Table.Length - Extra.Length).SequenceEqual(Extra);
    static readonly string[] Shipped = Installed ? Table.Take(Table.Length - Extra.Length).ToArray() : Table;
    const int Listener = 209;
    static int failures;

    static void Check(bool ok, string message)
    {
        Console.WriteLine((ok ? "PASS  " : "FAIL  ") + message);
        if (!ok) failures++;
    }

    static DriveObstacle Walker(Vector2 p) => new DriveObstacle(p.X, p.Y, .28f, .28f, 0);

    static StreetLife Street(bool merged) =>
        new StreetLife(string.Join("\n", merged ? Shipped.Concat(Extra) : Shipped), Ground, Track);

    static DriveModel Car()
    {
        var car = new DriveModel();
        var s = Map.Starts[0];
        car.Reset(s.X, s.Z, s.Yaw);
        return car;
    }

    static void Main()
    {
        var baseline = Street(false);
        var street = Street(true);
        int n = baseline.RouteCount;
        Check(street.RouteCount == n + 2 && street.Residents[Listener].Seated
              && street.Residents[n].Partner == street.Residents[n+1],
              $"{n} residents without the pair, pair {(Installed ? "already in Promenades.csv" : "appended")} at {n}–{n+1}, listener {Listener} is seated");

        // 1. Shipped residents keep their trajectories, bit for bit: the GT parked
        //    at Anděl, an observer on foot by the bench, and a walk past the group.
        foreach (int hz in new[] { 10, 60, 144 })
        {
            var observers = new Func<int, Vector2>[]
            {
                f => new Vector2(-121f, -383f),
                f => Vector2.Lerp(new Vector2(-133.07f, -369f), new Vector2(-124f, -398f), Math.Min(1, f/(30f*hz))),
            };
            foreach (var at in observers)
            {
                var car = Car();
                baseline.Reset(car); street.Reset(car);
                float dt = 1f/hz; int diffs = 0, frames = 120*hz, overlap = 0;
                for (int f = 0; f < frames; f++)
                {
                    var w = Walker(at(f));
                    baseline.Step(car, dt, w); street.Step(car, dt, w);
                    for (int i = 0; i < n; i++)
                    {
                        var a = baseline.Residents[i]; var b = street.Residents[i];
                        if (a.Position != b.Position || a.Facing != b.Facing || a.Walk != b.Walk ||
                            a.Beat != b.Beat || a.Visible != b.Visible || a.Yielding != b.Yielding) diffs++;
                    }
                    for (int k = n; k < n+2; k++)
                    {
                        var r = street.Residents[k];
                        float gap = Max(Abs(r.Position.X-w.X), Abs(r.Position.Y-w.Z)) - .28f - .23f;
                        if (r.Visible && gap < -.13f) overlap++;
                    }
                }
                Check(diffs == 0 && overlap == 0,
                    $"{hz} Hz, 120 s, observer path {(at == observers[0] ? "beside the bench" : "walking past the group")}: " +
                    $"{diffs} differing shipped-resident states, {overlap} pair overlaps with the player square");
            }
        }

        // 2. Head and knees: the listener follows the speaker, every other seated
        //    resident gets exactly nothing from BenchConversation.
        {
            var car = Car();
            street.Reset(car);
            var listener = street.Residents[Listener];
            var stride = new Stride();
            var observer = Walker(new Vector2(-121f, -383f));
            float dt = 1f/60; int frames = 60*60, toward = 0, active = 0, others = 0;
            float maxLook = 0, minWeight = 1, maxWeight = 0;
            var watch = System.Diagnostics.Stopwatch.StartNew();
            long before = GC.GetAllocatedBytesForCurrentThread();
            for (int f = 0; f < frames; f++)
            {
                street.Step(car, dt, observer);
                float yaw = BenchConversation.Look(street, listener, street.Clock, out float w);
                maxLook = Max(maxLook, Abs(yaw));
                if (w > 0) { active++; minWeight = Min(minWeight, w); maxWeight = Max(maxWeight, w); }
                var p = street.Residents[n]; var q = street.Residents[n+1];
                var speaker = p.SpeakingTurn(street.Clock) >= q.SpeakingTurn(street.Clock) ? p : q;
                var d = speaker.Position - listener.Position;
                float want = Atan2(d.X, d.Y) - listener.Facing; want = Atan2(Sin(want), Cos(want));
                if (Abs(Math.Clamp(want, -BenchConversation.MaxLook, BenchConversation.MaxLook) - yaw) < 1e-5f) toward++;
                foreach (var r in street.Residents)
                    if (r.Seated && r != listener &&
                        (BenchConversation.KneeYaw(street, r, street.Clock) != 0 ||
                         BenchConversation.Blend(street, r, street.Clock, .123f) != .123f)) others++;
                stride.Solve(street, listener);
            }
            watch.Stop();
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            Check(toward == frames && maxLook <= BenchConversation.MaxLook,
                $"60 s at 60 Hz: head target on the current speaker in {toward}/{frames} frames, |yaw| ≤ {maxLook:F3} rad");
            Check(active > 0 && others == 0,
                $"listener blend weight {minWeight:F2}–{maxWeight:F2} over {active} frames; other seated residents changed in {others} calls");
            Check(bytes == 0, $"{bytes} B allocated over {frames} steps with Look, Blend, KneeYaw and Stride.Solve");
            Console.WriteLine($"INFO  {watch.Elapsed.TotalMilliseconds*1000/frames:F1} µs per frame for step + Look + 2 seated scans + Solve (noisy container)");

            var t = System.Diagnostics.Stopwatch.StartNew();
            float sink = 0;
            for (int i = 0; i < 100000; i++)
                sink += BenchConversation.Blend(street, listener, street.Clock, 0) + BenchConversation.KneeYaw(street, listener, street.Clock);
            t.Stop();
            Console.WriteLine($"INFO  {t.Elapsed.TotalMilliseconds*1000/100000:F2} µs per listener per frame for Blend + KneeYaw (two scans of {street.RouteCount} rows; noisy container) {(sink == 12345 ? "" : "")}");
            // Knees loop and stay in bounds.
            float kmin = float.MaxValue, kmax = float.MinValue;
            for (int f = 0; f < 600; f++)
            {
                float k = BenchConversation.KneeYaw(street, listener, street.Clock + f*.05f);
                kmin = Min(kmin, k); kmax = Max(kmax, k);
            }
            Check(kmax - kmin > .01f && Max(Abs(kmin), Abs(kmax)) <= .6f*.6f + 1e-6f,
                $"knee yaw loop {kmin:F3}..{kmax:F3} rad over 30 s");
        }

        // 3. Photo freeze / pause / F9: the pose is a function of the crowd state
        //    and the clock only, so zero steps and recomputation repeat exactly.
        {
            var car = Car();
            street.Reset(car);
            var listener = street.Residents[Listener];
            var w = Walker(new Vector2(-121f, -383f));
            for (int f = 0; f < 600; f++) street.Step(car, 1f/60, w);
            var a = new Stride(); var b = new Stride();
            a.Solve(street, listener);
            for (int f = 0; f < 120; f++) street.Step(car, 0, w);   // paused
            b.Solve(street, listener);
            bool same = a.Joints.Zip(b.Joints).All(t => t.First.Point == t.Second.Point && t.First.Rotation == t.Second.Rotation);
            Check(same, "paused for 2 s: listener pose identical (photo freeze)");
            // Replay: rebuild, step the same history and compare.
            var again = Street(true); var car2 = Car(); again.Reset(car2);
            for (int f = 0; f < 600; f++) again.Step(car2, 1f/60, w);
            var c = new Stride(); c.Solve(again, again.Residents[Listener]);
            bool rep = a.Joints.Zip(c.Joints).All(t => t.First.Point == t.Second.Point && t.First.Rotation == t.Second.Rotation);
            Check(rep, "same history from reset: listener pose identical (F9 rebuild)");
        }

        // 4. Culling: beyond 120 m the pair is not visible and the listener is untouched.
        {
            var car = Car();
            street.Reset(car);
            var far = Walker(new Vector2(-126.5f, -385.6f) + new Vector2(0, 160));
            for (int f = 0; f < 60; f++) street.Step(car, 1f/60, far);
            BenchConversation.Look(street, street.Residents[Listener], street.Clock, out float w);
            Check(!street.Residents[n].Visible && w == 0, "observer 160 m away: pair culled, listener blend weight 0");
        }

        // 5. Rain: conversation partners keep their hands for gestures (Stride sets
        //    UmbrellaArm 0 for Conversation != 0), so the pair does not open umbrellas.
        {
            var stride = new Stride();
            stride.Solve(street, street.Residents[n], 1, 1);
            Check(stride.UmbrellaArm == 0, $"rain: pair umbrella arm {stride.UmbrellaArm} (talking residents stay uncovered, as shipped pairs)");
        }

        Console.WriteLine(failures == 0 ? "All bench conversation checks passed" : $"{failures} failures");
        Environment.Exit(failures == 0 ? 0 : 1);
    }
}
