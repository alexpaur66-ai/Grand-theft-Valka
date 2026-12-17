using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;
using PragueDrive.Traced;
using static System.MathF;

// The production GT and a traced copy step side by side with identical
// inputs. The copy reports every 240 Hz tick, which gives the ideal pose one
// tick behind the wall clock. RidePresentation sees only the production model.
sealed class Pair : ICar
{
    public readonly DriveModel Car = new();
    public readonly TracedModel Copy = new();
    public RidePresentation View;
    public readonly List<RidePose> Ticks = new(1 << 16); // truth, one entry per tick since the last snap
    public int Mismatches, FractionMismatches;

    public Pair() { Copy.AfterTick = () => Ticks.Add(Of(Copy)); }

    public static RidePose Of(TracedModel c) => new RidePose
    {
        X = c.X, Z = c.Z, Yaw = c.Yaw, BodyHeight = c.BodyHeight, Pitch = c.Pitch, Roll = c.Roll,
        SteerAngle = c.SteerAngle, SteerFL = c.WheelSteerAngle(0), SteerFR = c.WheelSteerAngle(1),
        Height0 = c.WheelHeight(0), Height1 = c.WheelHeight(1), Height2 = c.WheelHeight(2), Height3 = c.WheelHeight(3),
        Spin0 = c.WheelRollAngle(0), Spin1 = c.WheelRollAngle(1), Spin2 = c.WheelRollAngle(2), Spin3 = c.WheelRollAngle(3),
        Crossover = c.IsCrossover,
    };

    // Change body in both models, as PragueGame.SwitchVehicle does. snap:
    // false leaves out the hook to test the presentation's own guard.
    public bool Switch(bool snap = true)
    {
        bool a = Car.TrySwitchVehicle(), b = Copy.TrySwitchVehicle();
        if (a != b) Mismatches++;
        if (!a) return false;
        Ticks.Clear(); Ticks.Add(Of(Copy));
        if (snap) View.Snap(Car);
        return true;
    }

    // Park both models, as a successful WalkModel.TryExit does.
    public void Park(bool snap = true)
    {
        Car.Park(); Copy.Park();
        Ticks.Clear(); Ticks.Add(Of(Copy));
        if (snap) View.Snap(Car);
    }

    // The ideal drawn pose: one tick behind the wall clock, between real ticks.
    public RidePose Ideal()
    {
        float u = (float)Math.Clamp(Copy.PendingTicks, 0, 1);
        if (Ticks.Count < 2) return Ticks[^1];
        return RidePose.Lerp(Ticks[^2], Ticks[^1], u);
    }

    public float X => Car.X; public float Z => Car.Z; public float Yaw => Car.Yaw; public float Speed => Car.Speed;
    public float Kph => Car.Kph; public float BodyHeight => Car.BodyHeight; public float Pitch => Car.Pitch;
    public float Roll => Car.Roll; public float SteerAngle => Car.SteerAngle; public float Bump => Car.Bump;
    public float Impact => Car.Impact;
    public float Wetness { set { Car.Wetness = value; Copy.Wetness = value; } }
    public float WheelHeight(int i) => Car.WheelHeight(i);
    public void SetEnvironment(Func<float, float, DriveSurface> g) { Car.SetEnvironment(g); Copy.SetEnvironment(g); }
    public void SetObstacles(DriveObstacle[] o) { Car.SetObstacles(o); Copy.SetObstacles(o); }
    public void Reset(float x, float z, float yaw)
    {
        Car.Reset(x, z, yaw); Copy.Reset(x, z, yaw);
        Ticks.Clear(); Ticks.Add(Of(Copy));
        if (View == null) View = new RidePresentation(Car); else View.Snap(Car);
    }
    public void Step(float s, float g, float b, float st, bool h) => Step(s, g, b, st, h, false);
    public void Step(float s, float g, float b, float st, bool h, bool manoeuvre)
    {
        Car.Step(s, g, b, st, h, manoeuvre); Copy.Step(s, g, b, st, h, manoeuvre);
        View.Advance(Car, s);
        if (!Same(RidePose.Of(Car), Of(Copy)) || Car.Impact != Copy.Impact || Car.Speed != Copy.Speed ||
            Car.Bump != Copy.Bump || Car.Braking != Copy.Braking || Car.Surface != Copy.Surface ||
            Car.Gear != Copy.Gear || Car.Rpm != Copy.Rpm || Car.Throttle != Copy.Throttle || Car.Slip != Copy.Slip ||
            Car.TouchedObstacle != Copy.TouchedObstacle || Car.RestoredSafePose != Copy.RestoredSafePose) Mismatches++;
        if (View.Fraction != (float)Math.Clamp(Copy.PendingTicks, 0, 1)) FractionMismatches++;
    }

    public static bool Same(in RidePose a, in RidePose b) =>
        a.X == b.X && a.Z == b.Z && a.Yaw == b.Yaw && a.BodyHeight == b.BodyHeight && a.Pitch == b.Pitch && a.Roll == b.Roll &&
        a.SteerFL == b.SteerFL && a.SteerFR == b.SteerFR && a.Height0 == b.Height0 && a.Height1 == b.Height1 && a.Height2 == b.Height2 &&
        a.Height3 == b.Height3 && a.Spin0 == b.Spin0 && a.Spin1 == b.Spin1 && a.Spin2 == b.Spin2 && a.Spin3 == b.Spin3 && a.SteerAngle == b.SteerAngle && a.Crossover == b.Crossover;
}

static partial class RideCheck
{
    static int failures;
    static void Check(bool ok, string what) { if (!ok) { failures++; Console.WriteLine("FAIL  " + what); } }
    static string Data(string f) => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, f));

    static readonly float CrossEnd, CrossSide;
    static RideCheck()
    {
        var c = new DriveModel(); c.Reset(0, 0, 0); c.TrySwitchVehicle();
        CrossEnd = c.HalfWheelbase; CrossSide = c.HalfTrack;
    }

    static FeelTrace.Frame Frame(RidePose p, float t, float s = 0)
    {
        float tilt = Sin(p.Pitch * PI / 180), lean = Sin(p.Roll * PI / 180);
        float end = p.Crossover ? CrossEnd : DriveModel.Axle, side = p.Crossover ? CrossSide : DriveModel.Track;
        float C(int i) => p.BodyHeight - tilt * (i < 2 ? end : -end) + lean * ((i & 1) == 0 ? -side : side);
        return new FeelTrace.Frame { T = t, S = s, X = (float)p.X, Z = (float)p.Z, Heave = p.BodyHeight, Pitch = p.Pitch, Roll = p.Roll, Yaw = p.Yaw,
            Steer = p.SteerAngle, C0 = C(0), C1 = C(1), C2 = C(2), C3 = C(3) };
    }

    sealed class Error
    {
        public double Position, Height, Angle; public int Frames;
        public void Add(in RidePose a, in RidePose b)
        {
            Frames++;
            Position = Math.Max(Position, Math.Sqrt((a.X - b.X) * (a.X - b.X) + (a.Z - b.Z) * (a.Z - b.Z)));
            Height = Math.Max(Height, Math.Max(Math.Abs(a.BodyHeight - b.BodyHeight),
                Math.Max(Math.Max(Math.Abs(a.Height0 - b.Height0), Math.Abs(a.Height1 - b.Height1)), Math.Max(Math.Abs(a.Height2 - b.Height2), Math.Abs(a.Height3 - b.Height3)))));
            double d(float x, float y) => Math.Abs(Math.IEEERemainder(x - y, 360));
            Angle = Math.Max(Angle, Math.Max(d(a.Yaw, b.Yaw), Math.Max(Math.Abs(a.Pitch - b.Pitch), Math.Abs(a.Roll - b.Roll))));
            Angle = Math.Max(Angle, Math.Abs(a.SteerAngle - b.SteerAngle));
            for (int i = 0; i < 4; i++)
            {
                Angle = Math.Max(Angle, d(a.WheelSteerAngle(i), b.WheelSteerAngle(i)));
                Angle = Math.Max(Angle, d(a.WheelRollAngle(i), b.WheelRollAngle(i)));
            }
        }
        public override string ToString() => $"max error vs ideal {Position * 1000:F2} mm position, {Height * 1000:F2} mm height, {Angle:F3}° angle";
    }

    sealed class Run
    {
        public FeelTrace Raw = new(), Shown = new(), Tick = new(), Exact = new();
        public Error Error = new();
        public bool Arrived; public int Impacts; public float Seconds;
        public double Lag, LagRaw, LagRawMax; public int LagFrames;
        public float Backwards; public long Hash = 17; public int Snaps, GuardSnaps;
        public float FinalX, FinalZ, FinalYaw, FinalSpeed;
    }

    // Mirrors Checks/StreetFeel Drive.Run's driver, with any frame clock.
    static Run Drive(RouteDriver route, DistrictGround d, Func<int, float> frame, int frames, float capKph, bool present = true, bool crossover = false, SightLine rain = null)
    {
        var run = new Run();
        var pair = (Pair)route.Spawn(() => new Pair(), d.Sample, d.Obstacles, 0);
        if (crossover) Check(pair.Switch(), "could not switch to the crossover at the start");
        double wall = 0, simTime = 0;
        float shower = 0;
        float cap = capKph / 3.6f, impact = 0, lastS = -1;
        for (int n = 0; n < frames; ++n)
        {
            var centre = new Vector2(pair.X, pair.Z);
            var (s, _, _, _) = route.Locate(centre);
            if (pair.Impact > impact + .01f) run.Impacts++;
            impact = pair.Impact;
            float remaining = route.Length - s;
            if (remaining < 2.5f && pair.Kph < .1f) { run.Arrived = true; run.Seconds = (float)wall; break; }
            float speed = pair.Speed;
            float steer = route.Steer(centre, RouteDriver.Forward(pair.Yaw), speed);
            float desired = route.Target(s, cap);
            float force = 2.5f * (desired - speed) + .32f + .054f * speed + .0011f * speed * speed;
            float traction = 5.79f * (1f - .66f * speed * speed / (24.5f * 24.5f));
            float gas = Math.Clamp(force / traction, 0, 1), brake = Math.Clamp(-force / 9.6f, 0, 1);
            float dt = frame(n);
            if (rain != null)
            {
                shower = ShowerField.Ramp(shower, true, dt);
                pair.Wetness = ShowerField.RoadWetness(shower, ShowerField.WheelCover(rain.Overhangs, pair.Car));
            }
            if (present) pair.Step(dt, gas, brake, steer, remaining < 1.8f);
            else pair.Car.Step(dt, gas, brake, steer, remaining < 1.8f);
            wall += dt;
            simTime = (pair.Ticks.Count - 1) / 240.0;
            if (!present) continue;
            var shown = pair.View.Pose;
            float at = route.Locate(new Vector2(pair.X, pair.Z)).s; // for the 4 m jolt grouping, as in StreetFeel
            run.Raw.Add(Frame(RidePose.Of(pair.Car), (float)wall, at));
            run.Shown.Add(Frame(shown, (float)wall, at));
            // The reference sees every physics tick. Compare at the same
            // display instants, including the single-tick presentation delay.
            run.Exact.Add(Frame(pair.Ideal(), (float)wall, at));
            run.Tick.Add(Frame(RidePose.Of(pair.Car), (float)simTime, at));
            if (pair.View.Snapped) run.Snaps++; else run.Error.Add(shown, pair.Ideal());
            float f = (float)Math.Clamp(pair.Copy.PendingTicks, 0, 1);
            run.Lag += 1; run.LagRaw += f; run.LagRawMax = Math.Max(run.LagRawMax, f); run.LagFrames++;
            if (pair.Speed > .5f)
            {
                float sp = route.Locate(new Vector2((float)shown.X, (float)shown.Z)).s;
                if (lastS >= 0) run.Backwards = Max(run.Backwards, lastS - sp);
                lastS = sp;
            }
            else lastS = -1;
            unchecked { run.Hash = run.Hash * 31 + BitConverter.DoubleToInt64Bits(shown.X) ^ BitConverter.SingleToInt32Bits(shown.Pitch); }
        }
        run.GuardSnaps = pair.View.GuardSnaps;
        run.FinalX = pair.X; run.FinalZ = pair.Z; run.FinalYaw = pair.Yaw; run.FinalSpeed = pair.Speed;
        Check(pair.Mismatches == 0, $"traced copy diverged from DriveModel on {pair.Mismatches} frames");
        Check(pair.FractionMismatches == 0, $"tick accumulator mirror diverged on {pair.FractionMismatches} frames");
        return run;
    }

    static Pair Flat(float x, float z, float yaw, DriveObstacle[] obstacles = null, bool crossover = false)
    {
        var p = new Pair();
        p.SetEnvironment((_, _) => new DriveSurface(0));
        p.SetObstacles(obstacles ?? Array.Empty<DriveObstacle>());
        p.Reset(x, z, yaw);
        if (crossover) p.Switch();
        return p;
    }

    static string Name(bool crossover) => crossover ? "Crossover" : "GT";

    static int Main(string[] args)
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        var d = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var route = new RouteDriver(Data("Route.csv"), d, false);

        Console.WriteLine("Gold line outbound, 49 km/h cap. Jolts and peak vertical on the #195/#200 60 Hz display clock; latency in 240 Hz ticks behind the wall clock");
        Console.WriteLine("  rate | latest tick (raw)           | presented (interpolated)     | tick clock        | ideal error | mean lag raw → presented");
        foreach (bool cross in new[] { false, true })
        foreach (double hz in new[] { 30, 59.94, 60, 75, 90, 119.88, 120, 143.856, 144, 165, 200, 240 })
        {
            float frameDt = (float)(1 / hz);
            var r = Drive(route, d, _ => frameDt, (int)(900 * hz), 48.6f, crossover: cross);
            List<FeelTrace.Sample> a = r.Raw.Resample(), b = r.Shown.Resample(), c = r.Tick.Resample();
            float pa = a.Max(p => Abs(p.Vertical)), pb = b.Max(p => Abs(p.Vertical)), pc = c.Max(p => Abs(p.Vertical));
            int ja = Jolts.Find(a, "").Count, jb = Jolts.Find(b, "").Count, jc = Jolts.Find(c, "").Count;
            Console.WriteLine($"  {Name(cross),-9} {hz,7:0.###} Hz | {pa,5:F1} m/s², {ja,3} jolts      | {pb,5:F1} m/s², {jb,3} jolts       | {pc,4:F1} m/s², {jc,2} jolts | {r.Error.Position * 1000:F2} mm {r.Error.Angle:F3}° | " +
                $"{r.LagRaw / r.LagFrames:F2} (max {r.LagRawMax:F2}) → {r.Lag / r.LagFrames:F2} ticks");
            string tag = $"{Name(cross)} {hz:0.###} Hz";
            var ideal = r.Exact.Resample();
            float referencePeak = ideal.Max(s => Abs(s.Vertical));
            int je = Jolts.Find(ideal, "").Count;
            Check(r.Arrived, $"{tag} did not arrive");
            // Latest-tick timestamps lag the wall clock by a variable fraction.
            // Keep the tick jolt guard, but compare peak acceleration to the
            // all-tick reference at the exact presentation phase. A 4 ms phase
            // offset can hide the centre of a narrow suspension impulse.
            bool Stable(int count, float peak) =>
                count <= jc && count <= je && peak < Max(4f, 1.25f * referencePeak);
            Check(Stable(jb, pb), $"{tag} presented pose still judders ({jb} jolts vs {jc} tick and {je} exact, {pb:F2} vs {referencePeak:F2} m/s²)");
            if (hz == 144 || hz == 200)
            {
                Console.WriteLine($"  {tag} phase-matched peak {referencePeak:F3} m/s², presented {pb:F3} m/s²");
                Check(!Stable(ja, pa), $"{tag} the unfiltered control should still show judder");
            }
            Check(r.Snaps == 0 && r.GuardSnaps == 0 && r.Error.Position < .002 && r.Error.Height < .002 && r.Error.Angle < .5, $"{tag} presented pose strays from the ideal: {r.Error}, {r.Snaps} snaps");
            Check(r.Backwards < .001f, $"{tag} presented car moves backwards by {r.Backwards * 1000:F1} mm");
        }

        // Irregular frames: seeded 3–45 ms frames, zero-length frames and two stalls.
        var rng = new Random(1977);
        var dts = new float[900 * 120];
        for (int i = 0; i < dts.Length; ++i)
            dts[i] = i % 997 == 500 ? .4f : i % 613 == 300 ? 0f : (float)(.003 + rng.NextDouble() * .042);
        var irregular = Drive(route, d, n => dts[n], dts.Length, 48.6f);
        var irregular2 = Drive(route, d, n => dts[n], dts.Length, 48.6f);
        {
            var b = irregular.Shown.Resample(30); var a = irregular.Raw.Resample(30);
            Console.WriteLine($"Irregular 3–45 ms frames with stalls (30 Hz clock): latest tick {a.Max(p => Abs(p.Vertical)):F1} m/s², {Jolts.Find(a, "").Count} jolts; " +
                $"presented {b.Max(p => Abs(p.Vertical)):F1} m/s², {Jolts.Find(b, "").Count} jolts; {irregular.Error} on {irregular.Error.Frames} blended frames, {irregular.Snaps} unblended; backwards {irregular.Backwards * 1000:F2} mm");
            Check(irregular.Arrived, "irregular frames did not arrive");
            Check(Jolts.Find(b, "").Count <= Jolts.Find(a, "").Count && irregular.Backwards < .001f, "irregular frames add jolts or step back");
            Check(irregular.Hash == irregular2.Hash, "presentation is not deterministic on a replayed frame sequence");
        }

        // Physics and contacts unchanged: the same drive with and without presentation.
        {
            var with = Drive(route, d, _ => 1f / 144, 900 * 144, 48.6f);
            var without = Drive(route, d, _ => 1f / 144, 900 * 144, 48.6f, present: false);
            bool same = with.FinalX == without.FinalX && with.FinalZ == without.FinalZ && with.FinalYaw == without.FinalYaw && with.FinalSpeed == without.FinalSpeed;
            Console.WriteLine($"Physics with and without presentation at 144 Hz: final pose identical {same}, impacts {with.Impacts} vs {without.Impacts}");
            Check(same && with.Impacts == without.Impacts, "presentation changed the simulation");
        }

        var wet = new SightLine(d.Obstacles, overhangs: Data("Overhangs.csv"));
        foreach (bool cross in new[] { false, true })
        {
            var shown = Drive(route, d, _ => 1f / 144, 900 * 144, 48.6f, crossover: cross, rain: wet);
            var raw = Drive(route, d, _ => 1f / 144, 900 * 144, 48.6f, present: false, crossover: cross, rain: wet);
            bool same = shown.FinalX == raw.FinalX && shown.FinalZ == raw.FinalZ && shown.FinalYaw == raw.FinalYaw &&
                        shown.FinalSpeed == raw.FinalSpeed && shown.Impacts == raw.Impacts;
            Console.WriteLine($"{Name(cross)} wet route at 144 Hz: identical physics {same}, {shown.Impacts} impacts, {shown.Error}");
            Check(same && shown.Arrived && raw.Arrived && shown.GuardSnaps == 0 && shown.Error.Position < .002 &&
                  shown.Error.Height < .002 && shown.Error.Angle < .5, $"{Name(cross)} wet route");
            WetReplay(cross);
        }

        // Recovery: a reset mid-drive draws the new pose at once.
        {
            var p = Flat(0, 0, 0);
            for (int i = 0; i < 144; ++i) p.Step(1f / 144, 1, 0, .3f, false);
            p.Reset(50, -20, 90);
            bool exact = Pair.Same(p.View.Pose, RidePose.Of(p.Car));
            p.Step(1f / 144, 1, 0, 0, false);
            double jump = Math.Sqrt(Math.Pow(p.View.Pose.X - 50, 2) + Math.Pow(p.View.Pose.Z + 20, 2));
            Console.WriteLine($"Recovery: snapped exactly {exact}, first frame after moves {jump * 1000:F2} mm");
            Check(exact && jump < .01, "recovery blends across the teleport");
        }

        // Pause holds the pose; resume continues from it.
        {
            var p = Flat(0, 0, 0);
            for (int i = 0; i < 300; ++i) p.Step(1f / 144, 1, 0, .2f, false);
            var held = p.View.Pose;
            for (int i = 0; i < 200; ++i) p.View.Advance(p.Car, 0); // paused frames pass zero seconds
            bool still = Pair.Same(held, p.View.Pose);
            float v = p.Speed;
            p.Step(1f / 144, 1, 0, .2f, false);
            double move = Math.Sqrt(Math.Pow(p.View.Pose.X - held.X, 2) + Math.Pow(p.View.Pose.Z - held.Z, 2));
            Console.WriteLine($"Pause: pose held {still}; first resumed frame moves {move * 1000:F1} mm at {v * 3.6f:F1} km/h (one frame is {v / 144 * 1000:F1} mm)");
            Check(still && move < 1.5 * v / 144, "pause or resume jumps");
        }

        foreach (bool cross in new[] { false, true })
        {
        // Reverse: brake to engage reverse, then back up with a full lock.
        {
            var p = Flat(0, 0, 0, crossover: cross);
            var err = new Error(); float back = 0; double lastAlong = double.MaxValue;
            for (int i = 0; i < 144 * 5; ++i)
            {
                p.Step(1f / 144, 0, 1, i > 144 ? 1 : 0, false);
                err.Add(p.View.Pose, p.Ideal());
                double along = p.View.Pose.Z;
                if (p.Speed < -.3f && i < 144 * 2) { back = Max(back, (float)(along - lastAlong)); }
                lastAlong = along;
            }
            Console.WriteLine($"{Name(cross)} reverse at 144 Hz: speed {p.Kph:F1} km/h, gear {p.Car.Gear}, {err}, forward slip while reversing straight {back * 1000:F2} mm");
            Check(p.Car.Reversing && err.Position < .002 && err.Angle < .2 && back < .001f, $"{Name(cross)} reverse presentation");
        }

        // Angle wrapping: yaw across ±180° and wheel spin across 360°.
        {
            var a = new RidePose { Yaw = 179f, Spin0 = 355f }; var b = new RidePose { Yaw = -179f, Spin0 = 5f };
            var m = RidePose.Lerp(a, b, .5f);
            bool lerpOk = Abs(Abs(m.Yaw) - 180f) < 1e-3f && Abs((float)Math.IEEERemainder(m.Spin0, 360)) < 1e-3f;
            var p = Flat(0, 0, 170, crossover: cross);
            var err = new Error(); bool crossed = false;
            for (int i = 0; i < 144 * 4; ++i)
            {
                p.Step(1f / 165, 1, 0, 1, false);
                err.Add(p.View.Pose, p.Ideal());
                crossed |= p.Yaw < -90;
            }
            Console.WriteLine($"{Name(cross)} wrapping: midpoint 179°→−179° = {m.Yaw:F1}°, spin 355°→5° = {m.Spin0:F1}°; full-lock circle crossed ±180° {crossed}, {err}");
            Check(lerpOk && crossed && err.Angle < .2, $"{Name(cross)} angle wrapping");
        }

        // Impacts: drive into a wall. Contact frames draw the resolved pose unblended.
        {
            var wall = new DriveObstacle(-5, 20, 5, 21);
            var p = Flat(0, 0, 0, new[] { wall }, cross);
            int contacts = 0, snapped = 0, beyond = 0;
            float frontLimit = 20 - DriveModel.HalfLength;
            for (int i = 0; i < 144 * 6; ++i)
            {
                p.Step(1f / 144, 1, 0, 0, false);
                if (p.Car.TouchedObstacle) { contacts++; if (p.View.Snapped && Pair.Same(p.View.Pose, RidePose.Of(p.Car))) snapped++; }
                if (p.View.Pose.Z > Math.Max(p.Car.Z, frontLimit) + 1e-4) beyond++;
            }
            Console.WriteLine($"{Name(cross)} impact at {p.Kph:F1} km/h now: {contacts} contact frames, {snapped} drawn unblended; frames drawn past the resolved pose {beyond}");
            Check(contacts > 0 && snapped == contacts && beyond == 0, $"{Name(cross)} impact presentation");
        }

        }

        // Switching bodies at a stop (F5): the hook snaps; nothing blends across.
        foreach (bool toCross in new[] { true, false })
        {
            var p = Flat(0, 0, 20, crossover: !toCross);
            for (int i = 0; i < 144 * 2; ++i) p.Step(1f / 144, 1, 0, .4f, false);
            for (int i = 0; i < 144 * 6 && p.Car.BodySpeed > DriveModel.Stopped; ++i) p.Step(1f / 144, 0, 1, 0, true);
            bool switched = p.Switch();
            bool exact = switched && Pair.Same(p.View.Pose, RidePose.Of(p.Car)) && p.View.Pose.Crossover == toCross;
            var err = new Error(); double first = -1;
            for (int i = 0; i < 144 * 3; ++i)
            {
                p.Step(1f / 144, 1, 0, .3f, false);
                if (first < 0) first = Math.Sqrt(Math.Pow(p.View.Pose.X - p.Car.X, 2) + Math.Pow(p.View.Pose.Z - p.Car.Z, 2));
                if (!p.View.Snapped) err.Add(p.View.Pose, p.Ideal());
            }
            Console.WriteLine($"Switch to {Name(toCross)}: snapped exactly {exact}, first frame {first * 1000:F2} mm from the model, then {err}, guard snaps {p.View.GuardSnaps}");
            Check(exact && err.Position < .002 && err.Angle < .2 && p.View.GuardSnaps == 0 && p.Mismatches == 0, $"switch to {Name(toCross)}");
        }

        // A missed Snap: body change or teleport is caught on the next ticked frame.
        {
            var p = Flat(0, 0, 0);
            for (int i = 0; i < 144; ++i) p.Step(1f / 144, 0, 1, 0, true);
            p.Switch(snap: false);
            p.Step(1f / 144, 0, 1, 0, true);
            bool bodyGuard = p.View.GuardSnaps == 1 && Pair.Same(p.View.Pose, RidePose.Of(p.Car));
            for (int i = 0; i < 144; ++i) p.Step(1f / 144, 1, 0, 0, false);
            p.Car.Reset(120, 40, -60); p.Copy.Reset(120, 40, -60); p.Ticks.Clear(); p.Ticks.Add(Pair.Of(p.Copy)); // no View.Snap
            p.Step(1f / 144, 0, 0, 0, false);
            bool teleportGuard = p.View.GuardSnaps == 2 && Pair.Same(p.View.Pose, RidePose.Of(p.Car));
            Console.WriteLine($"Missed Snap guard: body change caught {bodyGuard}, 140 m teleport caught {teleportGuard}");
            Check(bodyGuard && teleportGuard, "missed-snap guard");
        }

        // Getting out while the suspension still settles (review finding on #212).
        // TryExit parks the car: Park resets heave, pitch, roll and contacts. On
        // foot nothing calls Advance, so without a Snap the old pose stays drawn.
        foreach (bool cross in new[] { false, true })
        {
            var p = Flat(0, 0, 0, crossover: cross);
            while (p.Kph < 40) p.Step(1f / 144, 1, 0, 0, false);
            int n = 0;
            while (p.Car.BodySpeed > DriveModel.Stopped && n++ < 144 * 6) p.Step(1f / 144, 0, 1, 0, false);
            var before = p.View.Pose;
            p.Park(snap: false);
            var parked = RidePose.Of(p.Car);
            float stalePitch = Abs(before.Pitch - parked.Pitch), staleHeight = Abs(before.BodyHeight - parked.BodyHeight);
            p.View.Snap(p.Car);
            bool exact = Pair.Same(p.View.Pose, parked);
            Console.WriteLine($"{Name(cross)} exit while settling: without Snap the parked car stays drawn {stalePitch:F2}° pitch and {staleHeight * 1000:F1} mm height off; with Snap exact {exact}");
            Check(exact && (stalePitch > .01f || staleHeight > .0005f), $"{Name(cross)} exit snap (test must reproduce a settling pose)");
        }

        // Steering: rim and front wheels from one pose. Slalom at 144 Hz.
        foreach (bool cross in new[] { false, true })
        {
            var p = Flat(0, 0, 0, crossover: cross);
            float rim = 0; var err = new Error();
            for (int i = 0; i < 144 * 8; ++i)
            {
                float turn = Sin(i / 144f * 2.4f) > 0 ? 1 : -1;
                p.Step(1f / 144, .6f, 0, turn, false);
                var gauges = new CabinReadings(p.Car, p.View.Pose.SteerAngle, true, true, false);
                Check(gauges.Wheel == -12 * p.View.Pose.SteerAngle && gauges.Lights && gauges.Left && !gauges.Right &&
                      gauges.Brake == p.Car.Braking, $"{Name(cross)} rim or lamp diverged");
                rim = Max(rim, 12f * Abs(p.Car.SteerAngle - p.View.Pose.SteerAngle));
                err.Add(p.View.Pose, p.Ideal());
            }
            Console.WriteLine($"{Name(cross)} slalom at 144 Hz: steering rim from the model would lead the drawn wheels by up to {rim:F1}°; presented {err}");
            Check(err.Angle < .5 && err.Position < .002, $"{Name(cross)} slalom");
        }

        // Rest: a parked car draws exactly its pose.
        {
            var p = Flat(0, 0, 30);
            for (int i = 0; i < 144 * 3; ++i) p.Step(1f / 144, 0, 1, 0, true);
            var first = p.View.Pose; double drift = 0;
            for (int i = 0; i < 144 * 2; ++i) { p.Step(1f / 144, 0, 1, 0, true); drift = Math.Max(drift, Math.Abs(p.View.Pose.X - first.X) + Math.Abs(p.View.Pose.BodyHeight - first.BodyHeight)); }
            Console.WriteLine($"Rest: drift over 2 s {drift * 1000:F4} mm");
            Check(drift < 1e-4, "presented pose drifts at rest");
        }

        // Cost and allocations of Advance on the real model.
        {
            var p = Flat(0, 0, 0);
            var view = new RidePresentation(p.Car);
            // Use the same hot loop through the runtime's startup and tiering
            // interval. A 1,000-frame warm-up still left one-off allocations
            // in the first 20,000 calls. Measure every call after warm-up.
            for (int i = 0; i < 100_000; ++i) view.Advance(p.Car, 1f / 144);
            var sw = new Stopwatch();
            long before = GC.GetAllocatedBytesForCurrentThread();
            sw.Start();
            const int N = 2_000_000;
            for (int i = 0; i < N; ++i) view.Advance(p.Car, 1f / 144);
            sw.Stop();
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            Console.WriteLine($"Cost: {sw.Elapsed.TotalMilliseconds * 1e6 / N:F0} ns per Advance on this machine (.NET 8, not Unity/IL2CPP), {bytes} bytes allocated over {N:N0} calls");
            Check(bytes == 0, "Advance allocates");
        }

        Console.WriteLine(failures == 0 ? "PASS  RideInterpolation" : $"{failures} failures");
        return failures == 0 ? 0 : 1;
    }
}
