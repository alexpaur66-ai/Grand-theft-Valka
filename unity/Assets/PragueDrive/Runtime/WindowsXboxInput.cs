#if UNITY_STANDALONE_WIN && UNITY_64 && ENABLE_MONO && !UNITY_EDITOR && !UNITY_INCLUDE_TESTS
#define XBOX_WINDOWS_PLAYER
#endif

using System;
using System.Runtime.InteropServices;

namespace PragueDrive
{
    public enum XboxInputStatus { Off, Unavailable, Searching, WaitingForNeutral, Connected }

    [Flags]
    public enum XboxDriveButtons : ushort
    {
        // XINPUT_GAMEPAD.wButtons masks. Ignore controls outside this set.
        None = 0, DpadDown = 0x2, DpadLeft = 0x4, DpadRight = 0x8, Pause = 0x10, View = 0x20, LeftStick = 0x40,
        LeftShoulder = 0x100, RightShoulder = 0x200,
        Accept = 0x1000, Handbrake = 0x2000, Recover = 0x4000, Camera = 0x8000
    }

    public readonly struct XboxDriveInput
    {
        public readonly float Throttle, Brake, Steer;
        public readonly XboxDriveButtons Held, Pressed;

        internal XboxDriveInput(float throttle, float brake, float steer, XboxDriveButtons held, XboxDriveButtons pressed)
        {
            Throttle = throttle;
            Brake = brake;
            Steer = steer;
            Held = held;
            Pressed = pressed;
        }

        public bool Handbrake => (Held & XboxDriveButtons.Handbrake) != 0;
        public bool WasPressed(XboxDriveButtons button) => (Pressed & button) != 0;
        internal XboxDriveInput PauseOnly() =>
            new XboxDriveInput(0, 0, 0, Held & XboxDriveButtons.Pause, Pressed & XboxDriveButtons.Pause);

        public XboxDriveInput WithKeyboard(bool go, bool stop, bool left, bool right, bool handbrake)
        {
            // Either pedal key takes both pedals. W+S stays 1,1 and A+D cancels.
            return new XboxDriveInput(
                go ? 1f : stop ? 0f : Throttle,
                stop ? 1f : go ? 0f : Brake,
                left || right ? (right ? 1 : 0) - (left ? 1 : 0) : Steer,
                handbrake ? Held | XboxDriveButtons.Handbrake : Held, Pressed);
        }
    }

    /// <summary>Read one XInput slot per Update after explicit opt-in. Keyboard input is independent.</summary>
    public sealed class WindowsXboxInput
    {
        // XINPUT_STATE including the entire XINPUT_GAMEPAD payload. All fields are blittable.
        [StructLayout(LayoutKind.Sequential)]
        internal struct State
        {
            public uint Packet;
            public XboxDriveButtons Buttons;
            public byte LeftTrigger, RightTrigger;
            public short LeftX, LeftY, RightX, RightY;
        }

        [UnmanagedFunctionPointer(CallingConvention.Winapi)]
        internal delegate uint Poll(uint slot, out State state);

        const XboxDriveButtons Mapped = XboxDriveButtons.Accept | XboxDriveButtons.Handbrake |
            XboxDriveButtons.Recover | XboxDriveButtons.Camera | XboxDriveButtons.Pause |
            XboxDriveButtons.LeftShoulder | XboxDriveButtons.RightShoulder |
            XboxDriveButtons.DpadLeft | XboxDriveButtons.DpadRight;
        const XboxDriveButtons WalkButtons = XboxDriveButtons.DpadDown | XboxDriveButtons.View | XboxDriveButtons.LeftStick;
        static readonly SteeringProfile Steering = new SteeringProfile(.15f, 1f, 1.5f, 1f);
        static readonly PedalProfile Trigger = new PedalProfile(0f, 255f, .05f, 1f);

        readonly Poll sample;
        uint slot;
        double nextProbe;
        XboxDriveButtons previous;
        State raw;

        public XboxInputStatus Status { get; private set; }
        public WindowsXboxInput() { }
        internal WindowsXboxInput(Poll sample) => this.sample = sample;

        public void Reset()
        {
            Status = XboxInputStatus.Off;
            previous = XboxDriveButtons.None;
            raw = default;
            nextProbe = 0;
        }

        // Walking consumes the same poll as driving, after the neutral gate.
        internal void Raw(out ushort buttons, out short leftX, out short leftY, out short rightX, out short rightY)
        {
            var state = Status == XboxInputStatus.Connected ? raw : default;
            buttons = (ushort)state.Buttons;
            leftX = state.LeftX; leftY = state.LeftY;
            rightX = state.RightX; rightY = state.RightY;
        }

        static bool StickNeutral(short rawX, short rawY)
        {
            float x = rawX / (rawX < 0 ? 32768f : 32767f), y = rawY / (rawY < 0 ? 32768f : 32767f);
            return x*x + y*y <= .15f*.15f;
        }

        public XboxDriveInput Read(bool enabled, bool focused, double nowSeconds)
        {
            if (!enabled || !focused)
            {
                Reset();
                return default;
            }
            Poll poll = sample ?? SystemReader.GetState;
            if (poll == null)
            {
                Status = XboxInputStatus.Unavailable;
                raw = default;
                return default;
            }

            if (Status == XboxInputStatus.Searching && nowSeconds < nextProbe) return default;
            if (poll(slot, out State state) != 0)
            {
                // A failed read immediately drops all controls. Probe one missing slot every
                // quarter second, preferring the last connected slot on the first retry.
                if (Status == XboxInputStatus.Searching || Status == XboxInputStatus.Off) slot = (slot + 1) % 4;
                previous = XboxDriveButtons.None;
                raw = default;
                Status = XboxInputStatus.Searching;
                nextProbe = nowSeconds + .25;
                return default;
            }

            float steer = InputProfile.Steering(state.LeftX / (state.LeftX < 0 ? 32768f : 32767f), Steering);
            float brake = InputProfile.Pedal(state.LeftTrigger, Trigger);
            float throttle = InputProfile.Pedal(state.RightTrigger, Trigger);
            XboxDriveButtons held = state.Buttons & Mapped;
            if (Status != XboxInputStatus.Connected)
            {
                Status = (state.Buttons & (Mapped | WalkButtons)) == XboxDriveButtons.None &&
                    brake == 0f && throttle == 0f && StickNeutral(state.LeftX, state.LeftY) && StickNeutral(state.RightX, state.RightY)
                    ? XboxInputStatus.Connected : XboxInputStatus.WaitingForNeutral;
                return default;
            }

            raw = state;
            XboxDriveButtons pressed = held & ~previous;
            previous = held;
            return new XboxDriveInput(throttle, brake, steer, held, pressed);
        }

#if XBOX_WINDOWS_PLAYER
        public static bool Supported => true;

        static class SystemReader
        {
            [DllImport("kernel32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
            static extern IntPtr LoadLibraryExW(string filename, IntPtr file, uint flags);

            [DllImport("kernel32.dll", CharSet = CharSet.Ansi, ExactSpelling = true)]
            static extern IntPtr GetProcAddress(IntPtr module, string name);

            internal static readonly Poll GetState;

            // Explicit static constructor prevents early binding. Keep one reference to the
            // system module for the lifetime of the player so the delegate always remains valid.
            static SystemReader()
            {
                try
                {
                    if (UnityEngine.Application.isBatchMode ||
                        Array.IndexOf(Environment.GetCommandLineArgs(), "--prague-smoke") >= 0) return;

                    string folder = Environment.SystemDirectory;
                    if (!System.IO.Path.IsPathFullyQualified(folder)) return;
                    const uint SearchSystem32 = 0x800;
                    IntPtr module = LoadLibraryExW(System.IO.Path.Combine(folder, "xinput1_4.dll"), IntPtr.Zero, SearchSystem32);
                    if (module == IntPtr.Zero) return;
                    IntPtr entry = GetProcAddress(module, "XInputGetState");
                    if (entry != IntPtr.Zero) GetState = Marshal.GetDelegateForFunctionPointer<Poll>(entry);
                }
                catch (Exception)
                {
                    // Optional one-time binding failed. Remain unavailable without retries or path logs.
                    GetState = null;
                }
            }
        }
#else
        public static bool Supported => false;
        static class SystemReader { internal static Poll GetState => null; }
#endif
    }
}
