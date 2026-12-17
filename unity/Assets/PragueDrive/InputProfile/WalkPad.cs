using System;

namespace PragueDrive
{
    /// <summary>Where the player is this frame. The game decides; WalkPad only reads it.</summary>
    public enum WalkPadContext : byte { Off, InCar, OnFoot, Indoors, Seated, OnTram, Photo, Map }

    /// <summary>XINPUT_GAMEPAD.wButtons masks for walking and contextual commands.</summary>
    [Flags]
    public enum PadButtons : ushort
    {
        None = 0, DPadUp = 0x1, DPadDown = 0x2, DPadLeft = 0x4, DPadRight = 0x8,
        Menu = 0x10, View = 0x20, LeftStick = 0x40, RightStick = 0x80,
        LeftShoulder = 0x100, RightShoulder = 0x200, A = 0x1000, B = 0x2000, X = 0x4000, Y = 0x8000
    }

    /// <summary>The buttons and sticks from one raw controller reading.</summary>
    public readonly struct WalkPadSample
    {
        public readonly PadButtons Buttons;
        public readonly short LeftX, LeftY, RightX, RightY;

        public WalkPadSample(PadButtons buttons, short leftX, short leftY, short rightX, short rightY)
        {
            Buttons = buttons;
            LeftX = leftX; LeftY = leftY; RightX = rightX; RightY = rightY;
        }
    }

    /// <summary>
    /// Game actions dispatched alongside the corresponding keyboard commands.
    /// </summary>
    [Flags]
    public enum WalkCommand : ushort
    {
        None = 0, Interact = 1, ChooseShopPrint = 2, ChangeSeat = 4, Cancel = 8, Next = 16,
        Music = 32, Photo = 64, TramView = 128, Rise = 256, Shutter = 512, LeavePhoto = 1024, WalkBack = 2048,
        FramePhoto = 4096, ResetPhoto = 8192
    }

    /// <summary>Keyboard and mouse state the game already reads. Keys win per axis.</summary>
    public readonly struct WalkKeys
    {
        public readonly int Forward, Strafe;
        public readonly bool Sprint, ForwardHeld, StrafeHeld;
        public WalkKeys(int forward, int strafe, bool sprint, bool forwardHeld = false, bool strafeHeld = false)
        {
            Forward = forward;
            Strafe = strafe;
            Sprint = sprint;
            ForwardHeld = forwardHeld || forward != 0;
            StrafeHeld = strafeHeld || strafe != 0;
        }

        // The caller already applies its zoom release latch and both
        // keyboard layouts. Opposite held keys deliberately cancel an axis.
        internal static WalkKeys FromDigital(bool go, bool stop, bool left, bool right, bool sprint) =>
            new WalkKeys((go ? 1 : 0) - (stop ? 1 : 0), (right ? 1 : 0) - (left ? 1 : 0),
                sprint, go || stop, left || right);
    }

    /// <summary>Everything the game needs from the pad for one frame.</summary>
    public readonly struct WalkPadFrame
    {
        /// <summary>WalkModel.Step axes, -1..1, and its sprint flag.</summary>
        public readonly float Forward, Right;
        public readonly bool Sprint;
        /// <summary>Degrees for this frame, Unity Euler convention (positive pitch looks down).</summary>
        public readonly float Yaw, Pitch;
        /// <summary>PhotoMode.Tick arguments, -1..1.</summary>
        public readonly float Zoom, Roll;
        public readonly WalkCommand Commands;

        internal WalkPadFrame(float forward, float right, bool sprint, float yaw, float pitch,
            float zoom, float roll, WalkCommand commands)
        {
            Forward = forward; Right = right; Sprint = sprint; Yaw = yaw; Pitch = pitch;
            Zoom = zoom; Roll = roll; Commands = commands;
        }

        public bool Has(WalkCommand command) => (Commands & command) != 0;
    }

    /// <summary>
    /// Translates raw XInput readings into the on-foot vocabulary of PragueGame. Pure C#, no
    /// allocations per step, no device access: the existing WindowsXboxInput reader stays the
    /// only thing that touches the controller. Driving controls are never produced here.
    /// </summary>
    public sealed class WalkPad
    {
        public const float StickDeadZone = .15f;   // radial, same 15 % as the drive adapter
        public const float LookYawRate = 160f;     // degrees per second at full tilt
        public const float LookPitchRate = 110f;
        public const float LookCurve = 2f;
        public const float SprintRelease = .25f;   // sprint ends when the stick falls below this
        public const float RiseTilt = .5f;         // stick push that leaves a bench
        public const float MaxStep = .1f;          // PragueGame clamps dt to the same 0.1 s

        WalkPadContext context;
        PadButtons previous, latched;
        bool sampledWhileOff;
        bool moveLatched, lookLatched, sprinting, riseArmed = true;

        public WalkPadContext Context => context;
        public bool Sprinting => sprinting;

        /// <summary>Forget everything. Call on opt-out, focus loss and disconnect.</summary>
        public void Reset()
        {
            context = WalkPadContext.Off;
            previous = latched = PadButtons.None;
            sampledWhileOff = false;
            moveLatched = lookLatched = sprinting = false;
            riseArmed = true;
        }

        /// <summary>
        /// One frame. <paramref name="connected"/> is WindowsXboxInput.Status == Connected.
        /// <paramref name="pausePressed"/> is the drive adapter's Pause edge: the menu wins the frame.
        /// </summary>
        public WalkPadFrame Step(WalkPadContext now, bool connected, in WalkPadSample s, float seconds,
            in WalkKeys keys, bool pausePressed = false)
        {
            float dt = seconds > 0 && seconds < float.PositiveInfinity ? Math.Min(MaxStep, seconds) : 0f;
            if (!connected)
            {
                Reset();
                return Keyboard(keys);
            }

            PadButtons held = s.Buttons;
            if (now == WalkPadContext.Off)
            {
                // A transfer suppresses commands but still samples button releases.
                Reset();
                previous = held;
                sampledWhileOff = true;
                return Keyboard(keys);
            }
            float mx = Axis(s.LeftX), my = Axis(s.LeftY), lx = Axis(s.RightX), ly = Axis(s.RightY);
            float moveMag = Radial(ref mx, ref my, 1f);
            float lookMag = Radial(ref lx, ref ly, LookCurve);

            // A context change (getting out, sitting, boarding, map, photo) latches every control
            // that is still held. Each one stays dead until it returns to rest on its own.
            if (now != context)
            {
                latched = sampledWhileOff ? held & previous : held;
                sampledWhileOff = false;
                moveLatched = moveMag > 0;
                lookLatched = lookMag > 0;
                sprinting = false;
                riseArmed = moveMag < RiseTilt;
                context = now;
            }
            latched &= held;
            if (moveMag == 0) moveLatched = false;
            if (lookMag == 0) lookLatched = false;
            PadButtons live = held & ~latched;
            PadButtons pressed = live & ~previous;
            previous = held;

            if (pausePressed)
            {
                // The map opens this frame. Hold everything else until released.
                latched = held;
                moveLatched = moveMag > 0;
                lookLatched = lookMag > 0;
                sprinting = false;
                return Keyboard(keys);
            }
            if (moveLatched) { mx = my = 0; moveMag = 0; }
            if (lookLatched) { lx = ly = 0; }

            float forward = 0, right = 0, yaw = 0, pitch = 0, zoom = 0, roll = 0;
            WalkCommand c = WalkCommand.None;
            bool look = false, move = false;
            switch (now)
            {
                case WalkPadContext.InCar:
                    // Driving stays with WindowsXboxInput. Only two free buttons are used here.
                    if ((pressed & PadButtons.View) != 0) c = WalkCommand.Photo;
                    else if ((pressed & PadButtons.DPadDown) != 0) c = WalkCommand.ChangeSeat;
                    break;
                case WalkPadContext.OnFoot:
                case WalkPadContext.Indoors:
                    move = look = true;
                    if ((pressed & PadButtons.B) != 0) c = WalkCommand.Cancel;
                    else if ((pressed & PadButtons.View) != 0) c = WalkCommand.Photo;
                    else if ((pressed & PadButtons.Y) != 0) c = WalkCommand.ChangeSeat;
                    else if (now == WalkPadContext.Indoors && (pressed & PadButtons.X) != 0) c = WalkCommand.ChooseShopPrint;
                    else if ((pressed & PadButtons.A) != 0) c = WalkCommand.Interact;
                    else if (now == WalkPadContext.Indoors && (pressed & PadButtons.RightShoulder) != 0) c = WalkCommand.Next;
                    else if (now == WalkPadContext.Indoors && (pressed & PadButtons.LeftShoulder) != 0) c = WalkCommand.Music;
                    if ((pressed & PadButtons.LeftStick) != 0) sprinting = !sprinting && moveMag > SprintRelease;
                    break;
                case WalkPadContext.Seated:
                    look = true;
                    if (moveMag < RiseTilt * .5f) riseArmed = true;
                    if ((pressed & PadButtons.View) != 0) c = WalkCommand.Photo;
                    else if ((pressed & (PadButtons.A | PadButtons.B | PadButtons.Y)) != 0 ||
                        (riseArmed && moveMag >= RiseTilt))
                    {
                        c |= WalkCommand.Rise;
                        riseArmed = false;
                    }
                    break;
                case WalkPadContext.OnTram:
                    look = true;
                    if ((pressed & PadButtons.View) != 0) c = WalkCommand.Photo;
                    else if ((pressed & PadButtons.A) != 0) c = WalkCommand.Interact;
                    else if ((pressed & PadButtons.RightShoulder) != 0) c = WalkCommand.TramView;
                    break;
                case WalkPadContext.Photo:
                    look = true;
                    zoom = my;
                    roll = ((live & PadButtons.RightShoulder) != 0 ? 1 : 0) - ((live & PadButtons.LeftShoulder) != 0 ? 1 : 0);
                    if ((pressed & (PadButtons.B | PadButtons.View)) != 0) c = WalkCommand.LeavePhoto;
                    else if ((pressed & PadButtons.X) != 0) c = WalkCommand.ResetPhoto;
                    else if ((pressed & PadButtons.Y) != 0) c = WalkCommand.FramePhoto;
                    else if ((pressed & PadButtons.A) != 0) c = WalkCommand.Shutter;
                    break;
                case WalkPadContext.Map:
                    if ((pressed & PadButtons.Y) != 0) c |= WalkCommand.WalkBack;
                    break;
            }

            if (move)
            {
                forward = my;
                right = mx;
                if (moveMag < SprintRelease) sprinting = false;
            }
            else sprinting = false;
            if (look)
            {
                yaw = lx * LookYawRate * dt;
                pitch = -ly * LookPitchRate * dt;
            }

            // Keyboard keeps priority per axis, as WithKeyboard does for driving.
            if (keys.ForwardHeld) forward = Math.Sign(keys.Forward);
            if (keys.StrafeHeld) right = Math.Sign(keys.Strafe);
            bool sprint = keys.Sprint || (move && sprinting);
            return new WalkPadFrame(forward, right, sprint, yaw, pitch, zoom, roll, c);
        }

        static WalkPadFrame Keyboard(in WalkKeys keys) =>
            new WalkPadFrame(Math.Sign(keys.Forward), Math.Sign(keys.Strafe), keys.Sprint, 0, 0, 0, 0, WalkCommand.None);

        static float Axis(short raw) => raw / (raw < 0 ? 32768f : 32767f);

        /// <summary>Radial dead zone, rescaled to 0..1 and shaped. Drift inside 15 % is exactly zero.</summary>
        static float Radial(ref float x, ref float y, float curve)
        {
            float m = MathF.Sqrt(x * x + y * y);
            if (!(m > StickDeadZone))
            {
                x = y = 0;
                return 0;
            }
            float t = Math.Min(1f, (m - StickDeadZone) / (1f - StickDeadZone));
            if (curve != 1f) t = MathF.Pow(t, curve);
            float k = t / m;
            x *= k;
            y *= k;
            return t;
        }
    }
}
