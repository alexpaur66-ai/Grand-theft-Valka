using System;
using System.Collections.Generic;
using System.Numerics;
using PragueDrive;
using B = PragueDrive.PadButtons;
using C = PragueDrive.WalkCommand;
using X = PragueDrive.WalkPadContext;

// Replays faked XInput readings through WalkPad and the game's own WalkModel and DriveModel.
static class Program
{
    static int passed;
    static readonly List<string> failures = new List<string>();
    static readonly int[] Rates = { 10, 30, 60, 144, 240 };

    static void Check(bool ok, string name)
    {
        if (ok) ++passed;
        else failures.Add(name);
    }

    static WalkPadSample S(B b = B.None, float lx = 0, float ly = 0, float rx = 0, float ry = 0) =>
        new WalkPadSample(b, Q(lx), Q(ly), Q(rx), Q(ry));
    static short Q(float v) => (short)Math.Clamp(MathF.Round(v * (v < 0 ? 32768f : 32767f)), -32768, 32767);
    static readonly WalkKeys NoKeys = default;
    static DriveSurface Flat(float x, float z) => new DriveSurface(0);

    // Press a button for one frame from rest in a given context and return its commands.
    static C Tap(X context, B button)
    {
        var pad = new WalkPad();
        pad.Step(context, true, S(), 1 / 60f, NoKeys);
        var f = pad.Step(context, true, S(button), 1 / 60f, NoKeys);
        pad.Step(context, true, S(), 1 / 60f, NoKeys);
        return f.Commands;
    }

    static void Chart()
    {
        var expected = new (X ctx, B button, C cmd)[]
        {
            (X.InCar, B.DPadDown, C.ChangeSeat), (X.InCar, B.View, C.Photo),
            (X.InCar, B.A, C.None), (X.InCar, B.B, C.None), (X.InCar, B.X, C.None), (X.InCar, B.Y, C.None),
            (X.InCar, B.Menu, C.None), (X.InCar, B.LeftShoulder, C.None),
            (X.OnFoot, B.A, C.Interact), (X.OnFoot, B.Y, C.ChangeSeat), (X.OnFoot, B.B, C.Cancel),
            (X.OnFoot, B.View, C.Photo), (X.OnFoot, B.X, C.None), (X.OnFoot, B.RightShoulder, C.None),
            (X.OnFoot, B.DPadDown, C.None), (X.OnFoot, B.Menu, C.None),
            (X.Indoors, B.A, C.Interact), (X.Indoors, B.X, C.ChooseShopPrint), (X.Indoors, B.RightShoulder, C.Next),
            (X.Indoors, B.LeftShoulder, C.Music), (X.Indoors, B.Y, C.ChangeSeat), (X.Indoors, B.B, C.Cancel),
            (X.Seated, B.A, C.Rise), (X.Seated, B.B, C.Rise), (X.Seated, B.Y, C.Rise), (X.Seated, B.X, C.None),
            (X.Seated, B.View, C.Photo),
            (X.OnTram, B.A, C.Interact), (X.OnTram, B.RightShoulder, C.TramView), (X.OnTram, B.View, C.Photo),
            (X.OnTram, B.Y, C.None), (X.OnTram, B.B, C.None),
            (X.Photo, B.A, C.Shutter), (X.Photo, B.B, C.LeavePhoto), (X.Photo, B.View, C.LeavePhoto),
            (X.Photo, B.Y, C.FramePhoto), (X.Photo, B.X, C.ResetPhoto),
            (X.Map, B.Y, C.WalkBack), (X.Map, B.A, C.None), (X.Map, B.B, C.None),
            (X.Photo, B.A | B.B, C.LeavePhoto), (X.OnFoot, B.A | B.Y, C.ChangeSeat),
            (X.OnTram, B.A | B.RightShoulder, C.Interact), (X.Off, B.LeftShoulder | B.A, C.None),
        };
        int ok = 0;
        foreach (var e in expected)
        {
            var got = Tap(e.ctx, e.button);
            if (got == e.cmd) ++ok;
            else failures.Add($"chart {e.ctx} {e.button}: {got} != {e.cmd}");
        }
        passed += ok;
        Console.WriteLine($"chart        {ok}/{expected.Length} context/button pairs as documented");
    }

    // Get out with D-pad down, walk 6 m on the stick, turn round, walk back and get in with Y.
    static void OutAndBack()
    {
        foreach (int hz in Rates)
        {
            float dt = 1f / hz;
            var gt = new DriveModel();
            gt.Reset(0, 0, 0);
            var walk = new WalkModel(Flat, Array.Empty<DriveObstacle>());
            var pad = new WalkPad();
            bool onFoot = false, gotOut = false, gotIn = false, crept = false;
            double pressY = 0;
            float turned = 0;
            Vector2 exitAt = default;
            float far = 0;
            double t = 0;
            for (int frame = 0; frame < hz * 20 && !gotIn; ++frame, t += dt)
            {
                // Script by time so every rate sees the same device. Stick pushed forward while
                // still in the car (must not walk on exit), released, then walk, turn, return.
                B b = B.None; float ly = 0, rx = 0;
                if (t < .30) ly = 1;
                if (t >= .10 && t < .15) b |= B.DPadDown;
                if (t >= .60 && t < 4.6) ly = 1;
                if (t >= 4.6 && turned < 180)
                {
                    // Closed loop, as a player would: ease the stick off on the last frame.
                    float want = Math.Min(1f, (180 - turned) / (WalkPad.LookYawRate * dt));
                    rx = WalkPad.StickDeadZone + (1 - WalkPad.StickDeadZone) * MathF.Sqrt(want) + 1e-4f;
                }
                if (t >= 7.0 && t < 15) ly = 1;
                if (pressY > 0) { b |= B.Y; pressY -= dt; }
                var ctx = onFoot ? X.OnFoot : X.InCar;
                var f = pad.Step(ctx, true, S(b, 0, ly, rx), dt, NoKeys);
                if (f.Has(C.ChangeSeat) && !onFoot)
                {
                    gotOut = walk.TryExit(gt);
                    onFoot = gotOut;
                    exitAt = new Vector2(walk.X, walk.Z);
                    continue;
                }
                if (f.Has(C.ChangeSeat) && onFoot) { gotIn = walk.TryEnter(); continue; }
                if (!onFoot) continue;
                Vector2 before = new Vector2(walk.X, walk.Z);
                walk.Step(dt, f.Forward, f.Right, f.Sprint, f.Yaw, f.Pitch);
                turned += f.Yaw;
                if (t < .55 && Vector2.Distance(before, new Vector2(walk.X, walk.Z)) > 1e-5f) crept = true;
                far = Math.Max(far, Vector2.Distance(exitAt, new Vector2(walk.X, walk.Z)));
                if (t >= 7.0 && walk.CanEnter && pressY <= 0) pressY = .05; // Y once the door is in reach
            }
            Check(gotOut, $"{hz} Hz got out");
            Check(!crept, $"{hz} Hz no walk from a stick held through the exit");
            Check(far > 5.5f, $"{hz} Hz walked away ({far:F2} m)");
            Check(gotIn, $"{hz} Hz got back in");
            Console.WriteLine($"out & back   {hz,3} Hz  out {gotOut}  furthest {far:F2} m  back in {gotIn}");
        }
    }

    static void AnalogWalk()
    {
        float Speed(float tilt, bool l3)
        {
            var walk = new WalkModel(Flat, Array.Empty<DriveObstacle>());
            var gt = new DriveModel(); gt.Reset(0, 0, 0); walk.TryExit(gt);
            var pad = new WalkPad();
            pad.Step(X.OnFoot, true, S(), 1 / 60f, NoKeys);
            for (int i = 0; i < 60; ++i)
            {
                var f = pad.Step(X.OnFoot, true, S(l3 && i == 5 ? B.LeftStick : B.None, 0, tilt), 1 / 60f, NoKeys);
                walk.Step(1 / 60f, f.Forward, f.Right, f.Sprint, 0, 0);
            }
            return walk.Speed;
        }
        float half = Speed(.575f, false), full = Speed(1, false), sprint = Speed(1, true), drift = Speed(.14f, false);
        Check(Math.Abs(full - 1.68f) < .02f, "full tilt walks at 1.68 m/s");
        Check(Math.Abs(half - .84f) < .03f, "half travel past the dead zone walks at half speed");
        Check(Math.Abs(sprint - 4.6f) < .05f, "L3 sprints at 4.6 m/s");
        Check(drift == 0, "14 % stick drift does not walk");
        Console.WriteLine($"analog       0.575 tilt {half:F3} m/s, full {full:F3}, L3 sprint {sprint:F3}, 0.14 drift {drift:F3}");

        var pad2 = new WalkPad();
        pad2.Step(X.OnFoot, true, S(B.None, 0, 1), 1 / 60f, NoKeys);
        pad2.Step(X.OnFoot, true, S(B.None, 0, 0), 1 / 60f, NoKeys);
        pad2.Step(X.OnFoot, true, S(B.None, 0, 1), 1 / 60f, NoKeys);
        pad2.Step(X.OnFoot, true, S(B.LeftStick, 0, 1), 1 / 60f, NoKeys);
        bool on = pad2.Step(X.OnFoot, true, S(B.None, 0, 1), 1 / 60f, NoKeys).Sprint;
        bool afterRelease = pad2.Step(X.OnFoot, true, S(B.None, 0, .1f), 1 / 60f, NoKeys).Sprint;
        bool again = pad2.Step(X.OnFoot, true, S(B.None, 0, 1), 1 / 60f, NoKeys).Sprint;
        bool l3Idle = pad2.Step(X.OnFoot, true, S(B.LeftStick), 1 / 60f, NoKeys).Sprint;
        Check(on && !afterRelease && !again, "sprint ends when the stick comes back");
        Check(!l3Idle, "L3 with the stick at rest does not arm sprint");
    }

    static void Look()
    {
        var sums = new List<(int, float, float)>();
        foreach (int hz in Rates)
        {
            var pad = new WalkPad();
            pad.Step(X.OnFoot, true, S(), 0, NoKeys); // enter the context at rest
            float yaw = 0, pitch = 0;
            int frames = hz; // exactly one second
            for (int i = 0; i < frames; ++i)
            {
                var f = pad.Step(X.OnFoot, true, S(B.None, 0, 0, 1, .5f), 1f / hz, NoKeys);
                yaw += f.Yaw; pitch += f.Pitch;
            }
            sums.Add((hz, yaw, pitch));
        }
        bool rateFree = true;
        foreach (var (hz, yaw, pitch) in sums)
        {
            rateFree &= Math.Abs(yaw - sums[2].Item2) < .01f && Math.Abs(pitch - sums[2].Item3) < .01f;
            Console.WriteLine($"look         {hz,3} Hz  1 s full right + half up: yaw {yaw:F3} deg, pitch {pitch:F3} deg");
        }
        Check(rateFree, "look per second identical at 10-240 Hz");
        Check(sums[2].Item2 > 140 && sums[2].Item2 <= 160.01f, "full right is about 160 deg/s");
        Check(sums[2].Item3 < 0, "stick up looks up (negative pitch)");
        var p = new WalkPad();
        p.Step(X.OnFoot, true, S(), 0, NoKeys);
        var slow = p.Step(X.OnFoot, true, S(B.None, 0, 0, 1), .5f, NoKeys);
        Check(Math.Abs(slow.Yaw - 16f) < .01f, "a 0.5 s hitch is capped at the game's 0.1 s");
        var q = new WalkPad();
        float creep = 0;
        for (int i = 0; i < 10000; ++i)
            creep += Math.Abs(q.Step(X.OnFoot, true, S(B.None, .1f, -.1f, .14f, .03f), 1 / 60f, NoKeys).Yaw);
        Check(creep == 0, "resting drift inside 15 % never turns the view");
    }

    static void Keyboard()
    {
        var pad = new WalkPad();
        pad.Step(X.OnFoot, true, S(), 1 / 60f, NoKeys);
        var f = pad.Step(X.OnFoot, true, S(B.None, -1, .5f), 1 / 60f, new WalkKeys(1, 0, false));
        Check(f.Forward == 1 && f.Right < 0, "W overrides the stick's forward, stick keeps strafe");
        f = pad.Step(X.OnFoot, true, S(B.None, -1, .5f), 1 / 60f, new WalkKeys(0, 1, true));
        Check(f.Right == 1 && f.Forward > 0 && f.Sprint, "D overrides strafe, Shift sprints");
        f = pad.Step(X.OnFoot, true, S(B.None, -1, .5f), 1 / 60f,
            WalkKeys.FromDigital(go: true, stop: true, left: true, right: true, sprint: false));
        Check(f.Forward == 0 && f.Right == 0, "opposing keyboard inputs cancel both axes over a held stick");
        f = pad.Step(X.OnFoot, true, S(B.None, 0, .5f), 1 / 60f,
            WalkKeys.FromDigital(go: false, stop: true, left: false, right: false, sprint: false));
        Check(f.Forward == -1, "the normalized keyboard back command overrides forward stick travel");
        f = pad.Step(X.OnFoot, false, S(B.A, 1, 1, 1, 1), 1 / 60f, new WalkKeys(-1, 0, false));
        Check(f.Forward == -1 && f.Right == 0 && f.Yaw == 0 && f.Commands == C.None, "disconnected: keyboard only");
        f = pad.Step(X.Off, true, S(B.A, 1, 1), 1 / 60f, new WalkKeys(1, 1, true));
        Check(f.Forward == 1 && f.Right == 1 && f.Sprint && f.Commands == C.None, "opted out: keyboard only");
    }

    static void Latches()
    {
        // A held through getting out must not interact; a fresh press must.
        var pad = new WalkPad();
        pad.Step(X.InCar, true, S(B.A), 1 / 60f, NoKeys);
        var f = pad.Step(X.OnFoot, true, S(B.A), 1 / 60f, NoKeys);
        var g = pad.Step(X.OnFoot, true, S(B.A), 1 / 60f, NoKeys);
        pad.Step(X.OnFoot, true, S(), 1 / 60f, NoKeys);
        var h = pad.Step(X.OnFoot, true, S(B.A), 1 / 60f, NoKeys);
        Check(!f.Has(C.Interact) && !g.Has(C.Interact) && h.Has(C.Interact), "A held through a seat change is latched");

        // Y gets in; the same Y must not also do anything in the car (no camera here; see HOOKS).
        pad = new WalkPad();
        pad.Step(X.OnFoot, true, S(), 1 / 60f, NoKeys);
        f = pad.Step(X.OnFoot, true, S(B.Y), 1 / 60f, NoKeys);
        g = pad.Step(X.InCar, true, S(B.Y | B.DPadDown), 1 / 60f, NoKeys);
        Check(f.Has(C.ChangeSeat) && g.Commands == C.None, "held Y and D-pad latch into the car");

        // Look stick held through boarding stays dead until centred.
        pad = new WalkPad();
        pad.Step(X.OnFoot, true, S(B.None, 0, 0, 1), 1 / 60f, NoKeys);
        f = pad.Step(X.OnTram, true, S(B.None, 0, 0, 1), 1 / 60f, NoKeys);
        pad.Step(X.OnTram, true, S(), 1 / 60f, NoKeys);
        g = pad.Step(X.OnTram, true, S(B.None, 0, 0, 1), 1 / 60f, NoKeys);
        Check(f.Yaw == 0 && g.Yaw > 0, "look latch through boarding");

        // Pause wins the frame, then held buttons stay dead.
        pad = new WalkPad();
        pad.Step(X.OnFoot, true, S(), 1 / 60f, NoKeys);
        f = pad.Step(X.OnFoot, true, S(B.Menu | B.A, 0, 1), 1 / 60f, NoKeys, pausePressed: true);
        g = pad.Step(X.Map, true, S(B.A | B.Y, 0, 1), 1 / 60f, NoKeys);
        var back = pad.Step(X.OnFoot, true, S(B.A, 0, 1), 1 / 60f, NoKeys);
        Check(f.Commands == C.None && f.Forward == 0, "pause frame produces nothing");
        Check(!g.Has(C.WalkBack) && back.Commands == C.None && back.Forward == 0, "held controls stay latched across the map");

        // Transfers suppress input through the fade. A held button must wait
        // for release, while a button seen neutral may be pressed at the cut.
        pad = new WalkPad();
        var suppressed = pad.Step(X.Off, true, S(B.A), 1 / 60f, NoKeys);
        f = pad.Step(X.OnTram, true, S(B.A), 1 / 60f, NoKeys);
        Check(suppressed.Commands == C.None && !f.Has(C.Interact), "held A across the fade stays latched");
        pad.Step(X.Off, true, S(B.A), 1 / 60f, NoKeys);
        pad.Step(X.Off, true, S(), 1 / 60f, NoKeys);
        g = pad.Step(X.OnTram, true, S(B.A), 1 / 60f, NoKeys);
        Check(g.Has(C.Interact), "fresh A after a sampled neutral during the fade is accepted");
        pad.Step(X.Off, true, S(), 1 / 60f, NoKeys);
        pad.Reset();
        f = pad.Step(X.Map, true, S(B.Y), 1 / 60f, NoKeys);
        Check(!f.Has(C.WalkBack), "a mode reset discards neutral sampled during a fade");
        pad.Step(X.Off, true, S(), 1 / 60f, NoKeys);
        pad.Step(X.Off, false, S(), 1 / 60f, NoKeys);
        f = pad.Step(X.InCar, true, S(B.DPadDown), 1 / 60f, NoKeys);
        Check(!f.Has(C.ChangeSeat), "a disconnect discards neutral sampled during a fade");

        // Focus loss and disconnect: reset; on reconnect a held button is latched.
        pad = new WalkPad();
        pad.Step(X.OnFoot, true, S(), 1 / 60f, NoKeys);
        pad.Step(X.OnFoot, false, S(), 1 / 60f, NoKeys);
        Check(pad.Context == X.Off, "focus loss resets");
        f = pad.Step(X.OnFoot, true, S(B.A, 0, 1), 1 / 60f, NoKeys);
        g = pad.Step(X.OnFoot, true, S(B.A, 0, 1), 1 / 60f, NoKeys);
        pad.Step(X.OnFoot, true, S(), 1 / 60f, NoKeys);
        h = pad.Step(X.OnFoot, true, S(B.A, 0, 1), 1 / 60f, NoKeys);
        Check(f.Commands == C.None && f.Forward == 0 && g.Forward == 0 && h.Has(C.Interact) && h.Forward > 0,
            "reconnect with held controls waits for neutral");

        // Bench: pushing the stick rises once; holding it does not rise again after sitting back down.
        pad = new WalkPad();
        pad.Step(X.Seated, true, S(), 1 / 60f, NoKeys);
        f = pad.Step(X.Seated, true, S(B.None, 0, .9f), 1 / 60f, NoKeys);
        g = pad.Step(X.Seated, true, S(B.None, 0, .9f), 1 / 60f, NoKeys);
        Check(f.Has(C.Rise) && !g.Has(C.Rise), "stick rise fires once");
        pad = new WalkPad();
        pad.Step(X.OnFoot, true, S(B.None, 0, .9f), 1 / 60f, NoKeys);
        f = pad.Step(X.Seated, true, S(B.None, 0, .9f), 1 / 60f, NoKeys);
        Check(!f.Has(C.Rise), "walking onto a bench with the stick held does not rise at once");

        // Photo: zoom and roll.
        pad = new WalkPad();
        pad.Step(X.Photo, true, S(), 1 / 60f, NoKeys);
        f = pad.Step(X.Photo, true, S(B.RightShoulder, 0, -1, 1, 1), 1 / 60f, NoKeys);
        Check(f.Zoom == -1 && f.Roll == 1 && f.Forward == 0 && f.Yaw > 0 && f.Pitch < 0, "photo aim, zoom and roll");
    }

    static void Taps()
    {
        // A 50 ms tap at a random phase, 1,000 times per rate.
        var rng = new Random(326);
        foreach (int hz in Rates)
        {
            int seen = 0;
            for (int n = 0; n < 1000; ++n)
            {
                double phase = rng.NextDouble() / hz, t = -phase;
                var pad = new WalkPad();
                bool hit = false;
                for (int i = 0; i < hz; ++i, t += 1.0 / hz)
                {
                    bool down = t >= .2 && t < .25;
                    hit |= pad.Step(X.OnFoot, true, S(down ? B.A : B.None), 1f / hz, NoKeys).Has(C.Interact);
                }
                if (hit) ++seen;
            }
            Console.WriteLine($"taps         {hz,3} Hz  50 ms tap seen {seen}/1000");
            if (hz >= 30) Check(seen == 1000, $"{hz} Hz sees every 50 ms tap");
        }
    }

    static void Allocations()
    {
        var pad = new WalkPad();
        var samples = new[] { S(), S(B.A, .5f, .5f, .3f), S(B.Y | B.LeftStick, 1, 0, -1, 1), S(B.View) };
        var contexts = new[] { X.OnFoot, X.Indoors, X.InCar, X.Seated, X.OnTram, X.Photo, X.Map };
        for (int i = 0; i < 1000; ++i) pad.Step(contexts[i % 7], true, samples[i % 4], 1 / 60f, NoKeys);
        var sw = new System.Diagnostics.Stopwatch();
        long before = GC.GetAllocatedBytesForCurrentThread();
        sw.Start();
        for (int i = 0; i < 1_000_000; ++i)
            pad.Step(contexts[(i >> 6) % 7], (i & 1023) != 0, samples[i & 3], 1 / 60f, NoKeys, (i % 997) == 0);
        sw.Stop();
        long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
        Check(bytes == 0, "zero allocations over 1,000,000 steps");
        Console.WriteLine($"cost         1,000,000 steps {bytes} B allocated, {sw.Elapsed.TotalMilliseconds * 1000 / 1e6:F3} us/step");
    }

    static void Adapter()
    {
        var state = new WindowsXboxInput.State();
        bool connected = true;
        int polls = 0;
        var reader = new WindowsXboxInput((uint slot, out WindowsXboxInput.State v) => {
            polls++;
            v = state;
            return connected ? 0u : 1167u;
        });
        reader.Read(true, true, 0);
        state.Buttons = (XboxDriveButtons)(ushort)(B.View | B.DPadDown | B.A | B.Menu);
        state.LeftY = 20000; state.RightX = -15000;
        var drive = reader.Read(true, true, .016);
        reader.Raw(out ushort buttons, out short lx, out short ly, out short rx, out short ry);
        Check(buttons == (ushort)(B.View | B.DPadDown | B.A | B.Menu) && ly == 20000 && rx == -15000 && lx == 0,
            "adapter exposes the full reading");
        Check(polls == 2, "walking and driving read the device only once per update");
        var paused = drive.PauseOnly();
        Check(paused.WasPressed(XboxDriveButtons.Pause) && !paused.WasPressed(XboxDriveButtons.Accept) &&
              paused.Throttle == 0 && paused.Steer == 0, "PauseOnly keeps only the menu edge");
        reader.Read(false, true, .032);
        reader.Raw(out buttons, out lx, out ly, out rx, out ry);
        Check(buttons == 0 && ly == 0 && rx == 0, "opt-out clears the raw reading");
        reader.Read(true, true, .048);
        reader.Raw(out buttons, out lx, out ly, out rx, out ry);
        Check(reader.Status == XboxInputStatus.WaitingForNeutral && buttons == 0 && ly == 0 && rx == 0,
            "reconnecting requires both sticks and context buttons to return to rest");
        state = new WindowsXboxInput.State { RightY = 18000 };
        reader.Read(true, true, .064);
        Check(reader.Status == XboxInputStatus.WaitingForNeutral, "right stick alone blocks reconnection");
        state = default;
        reader.Read(true, true, .08);
        Check(reader.Status == XboxInputStatus.Connected, "centred sticks enable the pending connection");
        state.Buttons = XboxDriveButtons.View;
        reader.Read(true, true, .096);
        connected = false;
        reader.Read(true, true, .112);
        reader.Raw(out buttons, out lx, out ly, out rx, out ry);
        Check(reader.Status == XboxInputStatus.Searching && buttons == 0, "disconnect invalidates the same raw poll");
        Console.WriteLine("adapter      one poll, raw and pause-only views, neutral latch and disconnect");
    }

    static int Main()
    {
        Chart();
        OutAndBack();
        AnalogWalk();
        Look();
        Keyboard();
        Latches();
        Taps();
        Allocations();
        Adapter();
        foreach (var f in failures) Console.WriteLine("FAIL  " + f);
        Console.WriteLine(failures.Count == 0 ? $"PASS  {passed} checks" : $"FAILED {failures.Count}, passed {passed}");
        return failures.Count == 0 ? 0 : 1;
    }
}
