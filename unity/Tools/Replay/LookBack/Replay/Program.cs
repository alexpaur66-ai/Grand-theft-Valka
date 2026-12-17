using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Numerics;
using PragueDrive;
using PragueDrive.LookBack;
using PragueDrive.Traced;
using static System.MathF;

// Production DriveModel and RidePresentation, with RideInterpolation's traced copy
// stepping beside it for per-tick truth. The tape only ever sees what the car
// view drew: RidePresentation.Pose once per rendered frame.
sealed class Rig : ICar
{
    public readonly DriveModel Car = new();
    public readonly TracedModel Copy = new();
    public RidePresentation View;
    public readonly List<RidePose> Ticks = new(1 << 16); // index k = tick k since the last reset
    public double TickBase;                              // tape time of tick 0
    public float Rain, Wet;

    public Rig() { Copy.AfterTick = () => Ticks.Add(Of(Copy)); }

    public static RidePose Of(TracedModel c) => new RidePose
    {
        X = c.X, Z = c.Z, Yaw = c.Yaw, BodyHeight = c.BodyHeight, Pitch = c.Pitch, Roll = c.Roll,
        SteerAngle = c.SteerAngle, SteerFL = c.WheelSteerAngle(0), SteerFR = c.WheelSteerAngle(1),
        Height0 = c.WheelHeight(0), Height1 = c.WheelHeight(1), Height2 = c.WheelHeight(2), Height3 = c.WheelHeight(3),
        Spin0 = c.WheelRollAngle(0), Spin1 = c.WheelRollAngle(1), Spin2 = c.WheelRollAngle(2), Spin3 = c.WheelRollAngle(3),
        Body = c.Body,
    };

    public float X => Car.X; public float Z => Car.Z; public float Yaw => Car.Yaw; public float Speed => Car.Speed;
    public float Kph => Car.Kph; public float BodyHeight => Car.BodyHeight; public float Pitch => Car.Pitch;
    public float Roll => Car.Roll; public float SteerAngle => Car.SteerAngle; public float Bump => Car.Bump;
    public float Impact => Car.Impact;
    public float Wetness { set { Car.Wetness = value; Copy.Wetness = value; Wet = value; } }
    public float WheelHeight(int i) => Car.WheelHeight(i);
    public void SetEnvironment(Func<float, float, DriveSurface> g) { Car.SetEnvironment(g); Copy.SetEnvironment(g); }
    public void SetObstacles(DriveObstacle[] o) { Car.SetObstacles(o); Copy.SetObstacles(o); }
    public void Reset(float x, float z, float yaw) { Car.Reset(x, z, yaw); Copy.Reset(x, z, yaw); Restart(0); }
    public void Restart(double tapeTime) { Ticks.Clear(); Ticks.Add(Of(Copy)); TickBase = tapeTime; if (View == null) View = new RidePresentation(Car); else View.Snap(Car); }
    public void Step(float s, float g, float b, float st, bool h)
    {
        Car.Step(s, g, b, st, h); Copy.Step(s, g, b, st, h);
        View.Advance(Car, s);
    }
    public bool Switch(double tapeTime, VehicleBody next = VehicleBody.Crossover)
    {
        bool a = Car.TrySwitchVehicle(next), b = Copy.TrySwitchVehicle(next);
        if (a != b) throw new InvalidOperationException("switch diverged");
        if (a) Restart(tapeTime);
        return a;
    }

    public LookBackFrame Frame() => new LookBackFrame { Pose = View.Pose, Rain = Rain, Wetness = Wet, Speed = Car.Speed, Impact = Car.TouchedObstacle };

    // What the view should have drawn at tape time t: one tick behind, between real ticks.
    public bool Truth(double t, out RidePose pose)
    {
        double k = (t - TickBase) * 240 - 1;
        pose = default;
        if (k < 0 || k > Ticks.Count - 1) return false;
        int i = (int)Math.Floor(k);
        if (i >= Ticks.Count - 1) { pose = Ticks[^1]; return true; }
        pose = RidePose.Lerp(Ticks[i], Ticks[i + 1], (float)(k - i));
        // Ticks are ≤ 1/240 s apart, so the short-way spin lerp is exact enough here.
        return true;
    }

    public long Fingerprint()
    {
        unchecked
        {
            long h = 17;
            void Add(float v) => h = h * 31 + BitConverter.SingleToInt32Bits(v);
            var p = RidePose.Of(Car);
            h = h * 31 + BitConverter.DoubleToInt64Bits(p.X); h = h * 31 + BitConverter.DoubleToInt64Bits(p.Z);
            Add(p.Yaw); Add(p.BodyHeight); Add(p.Pitch); Add(p.Roll); Add(p.SteerAngle);
            for (int i = 0; i < 4; ++i) { Add(Car.WheelHeight(i)); Add(Car.WheelRollAngle(i)); }
            Add(Car.Speed); Add(Car.Rpm); Add(Car.Gear); Add(Car.Impact); Add(Car.Bump); Add(Car.Wetness);
            Add(View.Fraction); Add(View.Pose.Spin0); h = h * 31 + BitConverter.DoubleToInt64Bits(View.Pose.X);
            return h;
        }
    }
}

static class Program
{
    static int failures, checks;
    static void Check(bool ok, string what) { checks++; if (!ok) { failures++; Console.WriteLine("FAIL  " + what); } }
    static string Data(string f) => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, f));

    static double Dist(in RidePose a, in RidePose b) => Math.Sqrt((a.X - b.X) * (a.X - b.X) + (a.Z - b.Z) * (a.Z - b.Z) + (a.BodyHeight - b.BodyHeight) * (a.BodyHeight - b.BodyHeight));
    static double Ang(float a, float b) => Math.Abs(Math.IEEERemainder(a - b, 360));
    static double AngErr(in RidePose a, in RidePose b) => Math.Max(Math.Max(Ang(a.Yaw, b.Yaw), Ang(a.Pitch, b.Pitch)), Math.Max(Ang(a.Roll, b.Roll), Math.Max(Ang(a.SteerFL, b.SteerFL), Ang(a.SteerFR, b.SteerFR))));
    static double SpinErr(in RidePose a, in RidePose b) => Math.Max(Math.Max(Ang(a.Spin0, b.Spin0), Ang(a.Spin1, b.Spin1)), Math.Max(Ang(a.Spin2, b.Spin2), Ang(a.Spin3, b.Spin3)));
    static double HubErr(in RidePose a, in RidePose b) => Math.Max(Math.Max(Math.Abs(a.Height0 - b.Height0), Math.Abs(a.Height1 - b.Height1)), Math.Max(Math.Abs(a.Height2 - b.Height2), Math.Abs(a.Height3 - b.Height3)));

    static void VisualReplay(DistrictGround ground, SightLine baked, Rig car)
    {
        var tape = new LookBackTape { MaxGapSeconds = 1.1f };
        var frame = car.Frame();
        frame.WorldTime = 17;
        frame.Weather = 1;
        frame.Platforms = 0x61;
        frame.Signals = 0x12352;
        frame.Lamps = LookBackLamps.Headlights | LookBackLamps.Left;
        tape.Record(0, frame);
        var later = frame;
        later.WorldTime += 1;
        later.Weather = 2;
        later.Platforms = 0x45;
        later.Signals = 0x20882;
        later.Lamps = LookBackLamps.Right | LookBackLamps.Brake;
        later.Rain = .5f;
        Check(tape.Record(1, later), "Recorded weather change was rejected");
        Check(tape.TrySample(.75, out var between, out _) && between.WorldTime == 17.75f &&
            between.Rain == .375f && between.Weather == frame.Weather && between.Lamps == frame.Lamps &&
            between.Signals == frame.Signals && between.Platforms == frame.Platforms, "Replay displayed a future discrete signal, lamp or weather state");
        Check(tape.TrySample(1, out var exact, out _) && exact.Weather == later.Weather &&
            exact.Signals == later.Signals && exact.Platforms == later.Platforms && exact.Lamps == later.Lamps, "Visual flags lagged their recorded frame");

        // The seek and pause use replay time. Following a vehicle change the
        // new session must build its own clip.
        for (int i = 0; i < 240; ++i) tape.Record(1f / 60, later);
        var player = new LookBackPlayer(tape) { Loop = false };
        Check(player.TryEnter(true, later.Pose) == LookBackRefusal.None, "Visual test tape is not ready");
        player.Seek(player.Length);
        Check(player.TapeTime == tape.Newest && player.Frame.Weather == later.Weather, "End seek missed its last frame");
        player.Paused = true;
        double hold = player.TapeTime;
        Check(player.Step(60) && player.TapeTime == hold, "Pause changed the pictured frame");
        player.Exit();
        Check(player.LiveSeconds(.06f) == 0 && player.LiveSeconds(.06f) == .06f, "Replay advanced the first restored frame");
        var recovered = later;
        recovered.Pose.X += 200;
        tape.MarkCut();
        Check(tape.Record(0, recovered) && player.TryEnter(true, recovered.Pose) == LookBackRefusal.None,
            "Same-car reset lost the current recording");
        player.Seek(player.Length - .001);
        Check(player.Frame.Pose.X == later.Pose.X, "Reset blended in from another location");
        player.Seek(player.Length);
        Check(player.Cut && player.Frame.Pose.X == recovered.Pose.X, "Replay end missed the reset pose");
        player.Exit();
        tape.Clear();
        Check(player.TryEnter(true, later.Pose) == LookBackRefusal.TooShort, "Cleared vehicle session reused its earlier tape");

        // A fixed wall cuts the view short. A live traffic box occupying the
        // desired lens position must not change either historical camera.
        var view = car.Frame();
        view.Pose.Yaw = 0;
        float x = (float)view.Pose.X, z = (float)view.Pose.Z;
        tape.Record(0, view);
        var wall = new DriveObstacle(x, z - 3.4f, 8, .2f, 0);
        var moving = new[] { new DriveObstacle(x, z - 1.35f, 2, .8f, 0) };
        var scene = new SightLine(new[] { wall }, moving);
        foreach (bool high in new[] { false, true })
        {
            LookBackCamera.Shot(tape, 0, view, high, ground, scene, out var eye, out var aim);
            moving[0] = default;
            LookBackCamera.Shot(tape, 0, view, high, ground, scene, out var again, out var target);
            Check(eye == again && aim == target, "Current traffic changed the historical camera");
            Check(eye.Z > wall.Z + wall.HalfLength && eye.Z < z - 2 && eye.Y > view.Pose.BodyHeight + 1.2f,
                "Replay camera clipped into a wall or the player car");
            moving[0] = new DriveObstacle(x, z - 1.35f, 2, .8f, 0);
            LookBackCamera.Shot(tape, 0, view, high, ground, baked, out eye, out aim);
            Check(float.IsFinite(eye.X + eye.Y + eye.Z + aim.X + aim.Y + aim.Z), "District camera produced non-finite points");
        }
        Console.WriteLine("Visual history: exact end seek, paused frame, independent lights and weather, both cameras clip to static walls");
    }

    // One frame of the gold-line driver (StreetFeel's pure pursuit).
    static void Drive(Rig car, RouteDriver route, float dt, float capKph = 48.6f)
    {
        var centre = new Vector2(car.X, car.Z);
        var (s, _, _, _) = route.Locate(centre);
        float speed = car.Speed, cap = capKph / 3.6f;
        float steer = route.Steer(centre, RouteDriver.Forward(car.Yaw), speed);
        float desired = route.Target(s, cap);
        float force = 2.5f * (desired - speed) + .32f + .054f * speed + .0011f * speed * speed;
        float traction = 5.79f * (1f - .66f * speed * speed / (24.5f * 24.5f));
        car.Step(dt, Math.Clamp(force / traction, 0, 1), Math.Clamp(-force / 9.6f, 0, 1), steer, false);
    }

    static int Main(string[] args)
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        var d = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var route = new RouteDriver(Data("Route.csv"), d, false);
        var sight = new SightLine(d.Obstacles, overhangs: Data("Overhangs.csv"), lowWalls: Data("CameraTops.csv"));
        bool Free(double x, double z)
        {
            foreach (var o in d.Obstacles)
            {
                double dx = x - o.X, dz = z - o.Z;
                double u = Math.Abs(dx * o.C - dz * o.S), v = Math.Abs(dx * o.S + dz * o.C);
                if (u < o.HalfWidth + .6 && v < o.HalfLength + .6) return false;
            }
            return d.Contains((float)x, (float)z);
        }

        // 1. Fidelity on the real gold line, wet from 20 s, at several display rates.
        Console.WriteLine("Gold line from Anděl, 48.6 km/h cap, rain from 38 s; 12 s tape at 144 Hz design rate; replay of the last 10 s against per-tick truth");
        Console.WriteLine("  rate        | slots / clip frames | at frames: pos / ang / spin | between frames: pos / hub / ang / spin | DriveRecorder body pos | rain start→end | trackside");
        foreach (double hz in new[] { 30, 59.94, 60, 144, 240, -1 })
        {
            var rng = new Random(305);
            var tape = new LookBackTape(12, 144);
            var recorder = new DriveRecorder(12, 144);
            var car = (Rig)route.Spawn(() => new Rig(), d.Sample, d.Obstacles, 0);
            double t = 0; float shower = 0;
            var frames = new List<(double t, RidePose pose)>();
            int n = 0; double t0 = double.NaN;
            while (t < 45)
            {
                float dt = hz > 0 ? (float)(1 / hz) : (float)(.004 + rng.NextDouble() * .04);
                shower = ShowerField.Ramp(shower, t > 38, dt);
                car.Wetness = ShowerField.RoadWetness(shower, ShowerField.WheelCover(sight.Overhangs, car.Car));
                car.Rain = shower;
                Drive(car, route, dt);
                t += dt; n++;
                if (double.IsNaN(t0)) t0 = t;
                Check(tape.Record(dt, car.Frame()), "record refused");
                var p = car.View.Pose;
                recorder.Record(dt, new DriveSample((float)p.X, p.BodyHeight, (float)p.Z, p.Yaw, p.Pitch, p.Roll, p.SteerAngle, p.Spin0, car.Speed / car.Car.WheelRadius * 180 / PI));
                frames.Add((t - t0, p));
            }
            car.TickBase = -t0; // tape time of the reset
            t -= t0;
            string tag = hz > 0 ? $"{hz,7:0.##} Hz" : "4–44 ms rnd";
            Check(Math.Abs(tape.Newest - t) < 1e-6 && tape.Duration > 11.99, $"{tag} tape covers {tape.Duration:F2} s");
            double atPos = 0, atAng = 0, atSpin = 0, bPos = 0, bHub = 0, bAng = 0, bSpin = 0, rPos = 0;
            int kept = 0;
            foreach (var (ft, fp) in frames)
            {
                if (ft < t - 10) continue;
                tape.TrySample(ft, out var f, out _);
                atPos = Math.Max(atPos, Dist(f.Pose, fp)); atAng = Math.Max(atAng, AngErr(f.Pose, fp)); atSpin = Math.Max(atSpin, SpinErr(f.Pose, fp));
                kept++;
            }
            for (int i = 0; i < 4000; ++i)
            {
                double s = t - 10 + rng.NextDouble() * 10;
                if (!tape.TrySample(s, out var f, out _) || !car.Truth(s, out var truth)) continue;
                bPos = Math.Max(bPos, Dist(f.Pose, truth)); bHub = Math.Max(bHub, HubErr(f.Pose, truth));
                bAng = Math.Max(bAng, AngErr(f.Pose, truth)); bSpin = Math.Max(bSpin, SpinErr(f.Pose, truth));
                if (recorder.TryGet(t - s, out var r)) rPos = Math.Max(rPos, Math.Sqrt((r.X - truth.X) * (r.X - truth.X) + (r.Z - truth.Z) * (r.Z - truth.Z) + (r.Y - truth.BodyHeight) * (r.Y - truth.BodyHeight)));
            }
            tape.TrySample(t - 10, out var first, out _); tape.TrySample(t, out var last, out _);
            bool side = LookBackCamera.Trackside(tape, t - 10, t, Free, out double cx, out double cz);
            Console.WriteLine($"  {tag} | {tape.Count,5} of {kept,4} | {atPos * 1000,5:F2} mm {atAng,5:F3}° {atSpin,5:F2}° | {bPos * 1000,6:F2} mm {bHub * 1000,5:F2} mm {bAng,5:F3}° {bSpin,5:F2}° | {rPos * 1000,6:F2} mm | {first.Rain:F2}→{last.Rain:F2} | {(side ? $"({cx:F1}, {cz:F1})" : "none, chase")}");
            bool thinned = hz > 144 || hz < 0; // frames closer than 1/180 s are thinned by design
            Check(thinned || (atPos < 1e-6 && atAng < 1e-3 && atSpin < .01), $"{tag} replay differs from the drawn pose at recorded frames");
            double posLimit = hz > 0 && hz < 50 ? .03 : .01;
            Check(bPos < posLimit && bHub < .01 && bAng < 1 && bSpin < 6, $"{tag} replay strays from the per-tick truth between frames");
            Check(first.Rain < last.Rain, $"{tag} replay does not keep the recorded rain");
        }

        // A stopped body swap with identical coordinates never interpolates
        // between bodies. The two older bool flags were equal on GT and saloon.
        {
            var rig = new Rig();
            rig.SetEnvironment((_, _) => new DriveSurface(0));
            rig.SetObstacles(Array.Empty<DriveObstacle>());
            rig.Reset(0, 0, 0);
            var tape = new LookBackTape();
            tape.Record(0, rig.Frame());
            foreach (var model in new[] { VehicleBody.Saloon, VehicleBody.Gt, VehicleBody.Crossover, VehicleBody.Saloon })
            {
                var previous = rig.Car.Body;
                int before = tape.Segment;
                tape.Record(.05f, rig.Frame());
                double instant = tape.Newest;
                Check(rig.Switch(instant, model) && tape.Record(0, rig.Frame()), "stationary swap rejected");
                Check(tape.Segment == before + 1 &&
                      tape.TrySample(instant - .0001, out var a, out _) && a.Pose.Body == previous &&
                      tape.TrySample(instant, out var b, out _) && b.Pose.Body == model,
                      $"same-time cut smeared {previous} into {model}");
            }
            Console.WriteLine("PASS four same-time vehicle cuts with identical poses");
        }

        // 2. Fast wheels at a low frame rate against the unwrapped tick trace.
        foreach (var model in Enum.GetValues<VehicleBody>())
        {
            var car = new Rig(); car.SetEnvironment((_, _) => new DriveSurface(0)); car.SetObstacles(Array.Empty<DriveObstacle>()); car.Reset(0, 0, 0);
            var tape = new LookBackTape(12, 144);
            const float dt = 1f / 20;
            double t = -dt;
            if (model != VehicleBody.Gt) Check(car.Switch(0, model), "wheel test selection");
            car.TickBase = -dt;
            // The rear-engined four needs a longer approach to exceed 80 km/h.
            for (int i = 0; i < 480; ++i) { car.Step(dt, 1, 0, 0, false); t += dt; tape.Record(dt, car.Frame()); }
            int ours = 0, naive = 0, samples = 0;
            var rng = new Random(7);
            double worst = 0;
            for (int i = 0; i < 2000; ++i)
            {
                double s = t - 10 + rng.NextDouble() * 10;
                if (!tape.TrySample(s, out var f, out _) || !car.Truth(s, out var truth)) continue;
                samples++;
                double e = SpinErr(f.Pose, truth); worst = Math.Max(worst, e);
                if (e > 30) ours++;
                // The short-way lerp between the two recorded neighbours, for comparison.
                double a = Math.Floor(s / dt) * dt, b = a + dt;
                if (tape.TrySample(a, out var fa, out _) && tape.TrySample(b, out var fb, out _))
                    if (SpinErr(RidePose.Lerp(fa.Pose, fb.Pose, (float)((s - a) / dt)), truth) > 30) naive++;
            }
            Console.WriteLine($"{model} straight at {car.Kph:F0} km/h drawn at 20 Hz: wheel roll more than 30° off truth in {ours} of {samples} replay samples (worst {worst:F1}°); short-way lerp {naive} of {samples}");
            // Check actual rotation per frame. The saloon tops out around 71 km/h
            // but its smaller tyre still turns more than half a revolution.
            double turns = car.Speed * dt / (2 * PI * car.Car.WheelRadius);
            Check(turns > .5 && car.Kph > (model == VehicleBody.Saloon ? 70 : 80) &&
                samples > 1990 && ours == 0 && naive > samples / 4, "fast wheel roll is not unwrapped");
        }

        // 3. Freeze and exact return: the same drive with and without a 30 s replay in the middle.
        {
            Rig Make() => (Rig)route.Spawn(() => new Rig(), d.Sample, d.Obstacles, 0);
            var a = Make(); var b = Make();
            var tape = new LookBackTape(12, 144);
            var player = new LookBackPlayer(tape, 10);
            const float dt = 1f / 60;
            for (int i = 0; i < 60 * 30; ++i) { Drive(a, route, dt); tape.Record(dt, a.Frame()); Drive(b, route, dt); }
            long before = a.Fingerprint(); var shown = a.View.Pose;
            Check(player.TryEnter(true, shown) == LookBackRefusal.None, "replay refused after 30 s of driving");
            int frames = 0, cuts = 0, maxRun = 0, run = 0; double worstJump = 0, prevX = double.NaN, prevZ = 0;
            int playedAt = 0;
            for (int i = 0; i < 60 * 30; ++i)
            {
                float live = player.LiveSeconds(dt);
                Check(live == 0, "live time advanced during the replay");
                if (live > 0) { Drive(a, route, live); tape.Record(live, a.Frame()); }
                if (i == 120) player.Seek(4.0);
                if (i == 300) player.NextRate();       // ½×
                if (i == 420) player.NextRate();       // ¼×
                if (i == 600) player.Paused = true;
                if (i == 660) { player.Paused = false; player.NextRate(); } // back to 1×
                if (i == 700) player.Loop = false;
                player.Step(dt); frames++;
                if (player.Paused && i > 700) playedAt++;
                LookBackCamera.Chase(tape, player.TapeTime, out double cx, out _, out double cz, out _);
                if (player.Cut) { cuts++; run = 0; }
                else if (!double.IsNaN(prevX)) { worstJump = Math.Max(worstJump, Math.Sqrt((cx - prevX) * (cx - prevX) + (cz - prevZ) * (cz - prevZ))); maxRun = Math.Max(maxRun, ++run); }
                prevX = cx; prevZ = cz;
            }
            Check(player.Paused && Math.Abs(player.Position - player.Length) < 1e-9, "replay without loop should hold on the last frame");
            Check(a.Fingerprint() == before, "the car changed while the replay played");
            player.Exit();
            Check(Pair(player.LivePose, a.View.Pose), "exit does not return the live pose that was on screen");
            float firstLive = player.LiveSeconds(dt);
            Check(firstLive == 0 && player.LiveSeconds(dt) == dt, "first live frame after the replay should be a zero step");
            for (int i = 0; i < 60 * 20; ++i) { Drive(a, route, dt); Drive(b, route, dt); }
            Console.WriteLine($"Freeze: 30 s of replay at 60 Hz (seek, ½×, ¼×, pause, loop off), " +
                $"20 s of driving afterwards identical to a drive without replay: {a.Fingerprint() == b.Fingerprint()}; chase camera largest step {worstJump * 100:F1} cm/frame, {cuts} cuts");
            Check(a.Fingerprint() == b.Fingerprint(), "driving after the replay differs from driving without it");
            Check(worstJump < .5, $"chase camera jumps {worstJump:F2} m in a frame without a cut");
        }

        // 4. Same picture at any display rate, seek and loop.
        {
            var car = (Rig)route.Spawn(() => new Rig(), d.Sample, d.Obstacles, 0);
            var tape = new LookBackTape(12, 144);
            for (int i = 0; i < 144 * 25; ++i) { Drive(car, route, 1f / 144); tape.Record(1f / 144, car.Frame()); }
            var reference = new LookBackPlayer(tape, 10);
            reference.TryEnter(true, car.View.Pose);
            double worst = 0; int wraps = 0;
            foreach (double hz in new[] { 30, 59.94, 144, 240 })
            {
                var p = new LookBackPlayer(tape, 10);
                p.TryEnter(true, car.View.Pose);
                int steps = (int)Math.Round(25 * hz);
                for (int i = 0; i < steps; ++i)
                {
                    p.Step((float)(1 / hz));
                    if (p.Cut && i > 0) wraps++;
                    reference.Seek(p.Position);
                    worst = Math.Max(worst, Dist(p.Frame.Pose, reference.Frame.Pose));
                }
            }
            // ¼× takes four times as long: count frames to the first wrap at 60 Hz.
            var slow = new LookBackPlayer(tape, 10); slow.TryEnter(true, car.View.Pose); slow.NextRate(); slow.NextRate();
            slow.Step(1f / 60); // shows the entry cut
            int toWrap = 1; while (toWrap < 100000) { slow.Step(1f / 60); toWrap++; if (slow.Cut) break; }
            Console.WriteLine($"Rate independence: 30/59.94/144/240 Hz playback vs seek, worst {worst * 1000:F3} mm; {wraps} loop wraps; ¼× wraps after {toWrap / 60.0:F2} s for a {slow.Length:F2} s clip");
            Check(worst < 1e-6 && wraps >= 8, "playback depends on the display rate");
            Check(Math.Abs(toWrap / 60.0 - 4 * slow.Length) < .05, "¼× does not take four times as long");
        }

        // 5. Respawn, crash, body change and interrupted playback on flat test ground.
        {
            var wall = new[] { new DriveObstacle(-3, 40, 3, 41) };
            var car = new Rig(); car.SetEnvironment((_, _) => new DriveSurface(0)); car.SetObstacles(wall); car.Reset(0, 28, 0);
            var tape = new LookBackTape(12, 144);
            const float dt = 1f / 60;
            double t = 0;
            int impacts = 0;
            void Run(int frames, float gas, float brake)
            {
                for (int i = 0; i < frames; ++i) { car.Step(dt, gas, brake, 0, false); t += dt; var f = car.Frame(); if (f.Impact) impacts++; tape.Record(dt, f); }
            }
            Run(180, .6f, 0);                                      // into the wall
            int segCrash = tape.Segment;
            for (int i = 0; i < 600 && car.Car.BodySpeed > DriveModel.Stopped; ++i) Run(1, 0, 1);
            Run(60, 0, 0);
            // Respawn 140 m away, with the hook's cut.
            car.Car.Reset(140, 0, 90); car.Copy.Reset(140, 0, 90); car.Restart(t); tape.MarkCut();
            Run(60, .3f, 0);
            for (int i = 0; i < 600 && car.Car.BodySpeed > DriveModel.Stopped; ++i) Run(1, 0, 1); // held brake reverses at rest
            int segRespawn = tape.Segment;
            // Body change without telling the tape: the body flag cuts by itself.
            Check(car.Car.BodySpeed <= DriveModel.Stopped && car.Switch(t), "could not change body");
            Run(120, .4f, 0);
            int segSwap = tape.Segment;
            // A teleport the hook forgot to mark: the travel guard cuts.
            car.Car.Reset(-200, 50, 0); car.Copy.Reset(-200, 50, 0); car.Restart(t);
            Run(45, .3f, 0);
            Console.WriteLine($"Events: {impacts} impact frames, segments crash {segCrash} → respawn {segRespawn} → swap {segSwap} → unmarked teleport {tape.Segment}");
            Check(impacts > 0 && segCrash == 0, "the crash should be recorded without a cut");
            Check(segRespawn == segCrash + 1 && segSwap == segRespawn + 1 && tape.Segment == segSwap + 1, "respawn, body change and teleport should each start one segment");

            var player = new LookBackPlayer(tape, 12);
            player.TryEnter(true, car.View.Pose);
            int segCuts = 0, blended = 0, crossFrames = 0, gtFrames = 0, impactShown = 0; double prevX = double.NaN, prevZ = 0; bool prevCross = false;
            for (int i = 0; i < 12 * 240; ++i)
            {
                player.Step(1f / 240);
                if (player.Cut && i > 0 && player.Position > 0) segCuts++;
                var p = player.Frame.Pose;
                if (p.Crossover) crossFrames++; else gtFrames++;
                if (player.Frame.Impact) impactShown++;
                if (!player.Cut && !double.IsNaN(prevX))
                {
                    double step = Math.Sqrt((p.X - prevX) * (p.X - prevX) + (p.Z - prevZ) * (p.Z - prevZ));
                    if (step > .5 || p.Crossover != prevCross) blended++;
                }
                prevX = p.X; prevZ = p.Z; prevCross = p.Crossover;
                if (player.Position >= player.Length - 1e-9) break;
            }
            Console.WriteLine($"  replayed 12 s at 240 Hz: {segCuts} camera cuts, {blended} frames blended across a cut, GT {gtFrames} / crossover {crossFrames} frames, impact shown on {impactShown}");
            Check(blended == 0 && segCuts >= 2 && crossFrames > 0 && gtFrames > 0, "events are blended or missing in playback");

            // Interruptions.
            Check(tape.Record(dt, car.Frame()) && !player.Step(dt) && player.LastExit == LookBackExit.TapeChanged && !player.Playing, "recording during playback should end it");
            Check(player.TryEnter(true, car.View.Pose) == LookBackRefusal.None, "re-entry");
            Check(player.TryEnter(true, car.View.Pose) == LookBackRefusal.AlreadyPlaying, "double entry");
            player.Exit(interrupted: true);
            Check(player.LastExit == LookBackExit.Interrupted && Pair(player.LivePose, car.View.Pose), "interrupted exit should restore the live pose");
            Check(player.TryEnter(false, car.View.Pose) == LookBackRefusal.NotDriving, "entry on foot or in a menu");
            var empty = new LookBackPlayer(new LookBackTape(12, 144), 10);
            Check(empty.TryEnter(true, car.View.Pose) == LookBackRefusal.TooShort, "entry with less than 2 s of tape");
            var bad = car.Frame(); bad.Rain = float.NaN;
            int v = tape.Version;
            Check(!tape.Record(dt, bad) && !tape.Record(-1, car.Frame()) && !tape.Record(float.PositiveInfinity, car.Frame()) && tape.Version == v, "invalid input must change nothing");
        }

        // 6. Allocations and memory.
        {
            var car = (Rig)route.Spawn(() => new Rig(), d.Sample, d.Obstacles, 0);
            long beforeTape = GC.GetAllocatedBytesForCurrentThread();
            var tape = new LookBackTape(12, 144);
            long tapeBytes = GC.GetAllocatedBytesForCurrentThread() - beforeTape;
            var player = new LookBackPlayer(tape, 10);
            var frame = car.Frame();
            for (int i = 0; i < 200_000; ++i) { frame.Pose.X += .001; tape.Record(1f / 144, frame); }
            player.TryEnter(true, frame.Pose);
            for (int i = 0; i < 200_000; ++i) { player.Step(1f / 144); LookBackCamera.Chase(tape, tape.Newest - 5, out _, out _, out _, out _); }
            long start = GC.GetAllocatedBytesForCurrentThread();
            double sink = 0;
            for (int i = 0; i < 1_000_000; ++i)
            {
                player.Step(1f / 144);
                LookBackCamera.Chase(tape, tape.Newest - (i % 1000) * .01, out double x, out _, out _, out _);
                tape.TrySample(tape.Newest - (i % 997) * .01, out var f, out _);
                sink += x + f.Pose.X;
            }
            player.Exit();
            for (int i = 0; i < 1_000_000; ++i) { frame.Pose.X += .001; tape.Record(1f / 144, frame); }
            long used = GC.GetAllocatedBytesForCurrentThread() - start;
            var sw = System.Diagnostics.Stopwatch.StartNew();
            for (int i = 0; i < 1_000_000; ++i) { frame.Pose.X += .001; tape.Record(1f / 144, frame); }
            double recordNs = sw.Elapsed.TotalMilliseconds * 1e6 / 1_000_000;
            player.TryEnter(true, frame.Pose);
            sw.Restart();
            for (int i = 0; i < 1_000_000; ++i) { player.Step(1f / 144); LookBackCamera.Chase(tape, tape.Newest - 3, out double x, out _, out _, out _); sink += x; }
            double playNs = sw.Elapsed.TotalMilliseconds * 1e6 / 1_000_000;
            Console.WriteLine($"Cost: tape {tape.Capacity} slots, {tapeBytes / 1024.0:F0} KiB allocated once; 3 million record/step/camera/sample calls allocated {used} B; " +
                $"record {recordNs:F0} ns, playback step + chase camera {playNs:F0} ns on this container ({(sink != 0 ? "ok" : "")})");
            Check(used == 0, "steady calls allocate");
            Check(tapeBytes < 1 << 20, "tape larger than 1 MiB");
        }

        VisualReplay(d, sight, (Rig)route.Spawn(() => new Rig(), d.Sample, d.Obstacles, 0));
        Console.WriteLine(failures == 0 ? $"All {checks} checks passed." : $"{failures} of {checks} checks FAILED.");
        return failures == 0 ? 0 : 1;
    }

    static bool Pair(in RidePose a, in RidePose b) =>
        a.X == b.X && a.Z == b.Z && a.Yaw == b.Yaw && a.BodyHeight == b.BodyHeight && a.Pitch == b.Pitch && a.Roll == b.Roll &&
        a.SteerFL == b.SteerFL && a.SteerFR == b.SteerFR && a.Height0 == b.Height0 && a.Height3 == b.Height3 &&
        a.Spin0 == b.Spin0 && a.Spin3 == b.Spin3 && a.Body == b.Body;
}
