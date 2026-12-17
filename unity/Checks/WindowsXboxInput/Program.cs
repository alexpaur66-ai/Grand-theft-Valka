using System;
using System.Runtime.InteropServices;
using PragueDrive;
using State = PragueDrive.WindowsXboxInput.State;
using Buttons = PragueDrive.XboxDriveButtons;
using Status = PragueDrive.XboxInputStatus;

static class Program
{
    // Simulate XInputGetState. A failed call can leave a stale output buffer.
    sealed class Source
    {
        internal readonly State[] Values = new State[4];
        internal readonly bool[] Connected = { true, false, false, false };
        internal int Calls;
        internal uint Last;
        internal readonly WindowsXboxInput Pad;
        internal Source() => Pad = new WindowsXboxInput(Sample);

        uint Sample(uint slot, out State value)
        {
            ++Calls;
            Last = slot;
            value = Values[slot];
            return Connected[slot] ? 0u : 1167u;
        }

        internal XboxDriveInput Read(double time = 0) => Pad.Read(true, true, time);
    }

    static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }

    static void Neutral(XboxDriveInput value)
    {
        Check(value.Throttle == 0 && value.Brake == 0 && value.Steer == 0 &&
              value.Held == Buttons.None && value.Pressed == Buttons.None, "Expected neutral controls");
    }

    static void LayoutAndOptIn()
    {
        Check(Marshal.SizeOf<State>() == 16 &&
              Marshal.OffsetOf<State>(nameof(State.Buttons)).ToInt32() == 4 &&
              Marshal.OffsetOf<State>(nameof(State.LeftTrigger)).ToInt32() == 6 &&
              Marshal.OffsetOf<State>(nameof(State.RightTrigger)).ToInt32() == 7 &&
              Marshal.OffsetOf<State>(nameof(State.LeftX)).ToInt32() == 8, "XINPUT_STATE layout");
        Check(!WindowsXboxInput.Supported, "Tests must exclude the native reader");
        var off = new WindowsXboxInput();
        Neutral(off.Read(true, true, 0));
        Check(off.Status == Status.Unavailable, "No reader");
        var src = new Source();
        Neutral(src.Pad.Read(false, true, 0));
        Neutral(src.Pad.Read(true, false, 0));
        Check(src.Calls == 0 && src.Pad.Status == Status.Off, "Opt-out and focus must prevent every probe");
        Neutral(src.Read());
        Check(src.Calls == 1 && src.Pad.Status == Status.Connected, "First focused opt-in");
    }

    static void Hotplug()
    {
        var src = new Source();
        src.Connected[0] = false;
        for (int i = 0; i < 1000; ++i) Neutral(src.Read(i / 1000d));
        Check(src.Calls == 4 && src.Last == 3 && src.Pad.Status == Status.Searching, "Bounded search");
        src.Connected[2] = true;
        src.Values[2].RightTrigger = 180;
        Neutral(src.Read(1));
        Neutral(src.Read(1.25));
        Neutral(src.Read(1.5));
        Check(src.Last == 2 && src.Pad.Status == Status.WaitingForNeutral, "Do not accept held input");
        src.Values[2] = default;
        Neutral(src.Read(1.51));
        src.Connected[0] = true;
        src.Values[0].Buttons = Buttons.Pause;
        src.Values[2].RightTrigger = 255;
        var live = src.Read(1.52);
        Check(src.Last == 2 && live.Throttle == 1 && live.Held == Buttons.None, "Selected slot stays active");
        src.Connected[2] = false;
        Neutral(src.Read(1.53));
        src.Connected[2] = true;
        Neutral(src.Read(1.8));
        Check(src.Last == 2 && src.Pad.Status == Status.WaitingForNeutral, "Lost input disarms the same slot");
        src.Values[2] = default;
        Neutral(src.Read(1.81));
        src.Values[2].LeftTrigger = 255;
        Check(src.Read(1.82).Brake == 1, "Fresh press after reconnect");
    }

    static void FocusAndReset()
    {
        var src = new Source();
        Neutral(src.Read());
        src.Values[0].Buttons = Buttons.Accept;
        Check(src.Read().WasPressed(Buttons.Accept), "Fresh A");
        Neutral(src.Pad.Read(true, false, 0));
        Neutral(src.Read());
        src.Values[0] = new State { LeftX = -18300 };
        Neutral(src.Read());
        src.Values[0] = new State { LeftTrigger = 25 };
        Neutral(src.Read());
        src.Values[0] = new State { RightTrigger = 21 };
        Neutral(src.Read());
        src.Values[0] = new State { LeftX = -4200, RightTrigger = 12, LeftTrigger = 12 };
        Neutral(src.Read());
        Check(src.Pad.Status == Status.Connected, "Dead zone noise permits rearming");
        src.Values[0].Buttons = Buttons.Accept;
        Check(src.Read().WasPressed(Buttons.Accept), "Fresh A after focus");
        src.Pad.Reset();
        Neutral(src.Read());
        Neutral(src.Pad.Read(false, true, 0));
        Neutral(src.Read());
        Check(src.Pad.Status == Status.WaitingForNeutral, "Opt-out and reset clear edges");
    }

    static void Analogue()
    {
        var src = new Source();
        Neutral(src.Read());
        src.Values[0] = new State { LeftX = -4915, RightTrigger = 12, LeftTrigger = 12 };
        Neutral(src.Read());
        src.Values[0] = new State { LeftX = -16384, RightTrigger = 190, LeftTrigger = 70 };
        var half = src.Read();
        Check(half.Steer < -.25f && half.Steer > -.3f && half.Brake > .2f && half.Brake < .3f &&
              half.Throttle > .7f && half.Throttle < .8f, "Independent analogue readings");
        src.Values[0] = new State { LeftX = short.MinValue, RightTrigger = 255, LeftTrigger = 255 };
        var full = src.Read();
        Check(full.Steer == -1 && full.Throttle == 1 && full.Brake == 1, "Both triggers, full left");
        src.Values[0].LeftX = short.MaxValue;
        Check(src.Read().Steer == 1, "Full right");
    }

    static void Commands()
    {
        var src = new Source();
        Neutral(src.Read());
        var controls = new[] { Buttons.Accept, Buttons.Handbrake, Buttons.Recover, Buttons.Camera, Buttons.Pause,
            Buttons.LeftShoulder, Buttons.RightShoulder, Buttons.DpadLeft, Buttons.DpadRight };
        ushort[] masks = { 0x1000, 0x2000, 0x4000, 0x8000, 0x0010, 0x0100, 0x0200, 0x0004, 0x0008 };
        for (int i = 0; i < masks.Length; ++i)
        {
            src.Values[0].Buttons = (Buttons)masks[i];
            var press = src.Read();
            Check(press.Held == controls[i] && press.Pressed == controls[i], "Mapped edge");
            var hold = src.Read();
            Check(hold.Held == controls[i] && hold.Pressed == Buttons.None, "No repeat");
            src.Values[0].Buttons = (Buttons)0x0ce3;
            Neutral(src.Read());
        }
        src.Values[0].Buttons = Buttons.Handbrake;
        Check(src.Read().Handbrake, "B handbrake");
        src.Values[0].Buttons |= Buttons.Pause;
        var chord = src.Read();
        Check(chord.Pressed == Buttons.Pause && chord.Handbrake, "Independent buttons");
    }

    static void Keyboard()
    {
        var src = new Source();
        Neutral(src.Read());
        src.Values[0] = new State { LeftX = 12700, LeftTrigger = 110, RightTrigger = 95, Buttons = Buttons.Camera };
        foreach (var sample in new[] { default(XboxDriveInput), src.Read() })
        for (int mask = 0; mask < 32; ++mask)
        {
            bool go = (mask & 1) != 0, stop = (mask & 2) != 0;
            bool left = (mask & 4) != 0, right = (mask & 8) != 0, hand = (mask & 16) != 0;
            var mix = sample.WithKeyboard(go, stop, left, right, hand);
            Check(mix.Steer == (left || right ? Convert.ToInt32(right) - Convert.ToInt32(left) : sample.Steer) &&
                  mix.Throttle == (go || stop ? Convert.ToInt32(go) : sample.Throttle) &&
                  mix.Brake == (go || stop ? Convert.ToInt32(stop) : sample.Brake) &&
                  mix.Handbrake == hand && mix.Pressed == sample.Pressed, "Keyboard combination");
        }
        src.Values[0].Buttons = Buttons.Handbrake;
        Check(src.Read().WithKeyboard(true, false, false, false, false).Handbrake, "B works with W");
    }

    static DriveModel Drive(State value, int frames)
    {
        var src = new Source();
        Neutral(src.Read());
        src.Values[0] = value;
        var car = new DriveModel();
        for (int i = 0; i < frames; ++i)
        {
            var input = src.Read(i / 60d);
            car.Step(1f / 60, input.Throttle, input.Brake, input.Steer, input.Handbrake);
        }
        return car;
    }

    static void CarResponse()
    {
        var partial = Drive(new State { RightTrigger = 150, LeftX = 16384 }, 20);
        var full = Drive(new State { RightTrigger = 255, LeftX = 32767 }, 20);
        var left = Drive(new State { RightTrigger = 150, LeftX = -16384 }, 20);
        Check(partial.Speed > 0 && partial.Speed < full.Speed && left.Yaw < 0 &&
              partial.Yaw > 0 && partial.SteerAngle < full.SteerAngle, "Proportional acceleration and steering");
        var both = Drive(new State { RightTrigger = 255, LeftTrigger = 255 }, 60);
        Check(both.Braking && !both.Reversing && both.Speed == 0, "Brake takes priority over throttle");
        var parked = Drive(new State { LeftTrigger = 170, Buttons = Buttons.Handbrake }, 60);
        Check(parked.Braking && !parked.Reversing && parked.Speed == 0, "Handbrake prevents reverse");
        var reverse = Drive(new State { LeftTrigger = 170 }, 60);
        Check(reverse.Reversing && reverse.Speed < 0, "Sustained LT selects reverse");
    }

    static void SteadyState()
    {
        var src = new Source();
        Neutral(src.Read());
        src.Values[0] = new State { LeftX = 11000, RightTrigger = 153 };
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 10000; ++i)
            Check(src.Read(i / 60d).WithKeyboard(false, false, false, true, false).Throttle > .5f, "Held RT");
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "No per-frame .NET shim allocations");
        Check(src.Calls == 10001, "Exactly one poll per connected update");
    }

    static void Main()
    {
        Action[] tests = { LayoutAndOptIn, Hotplug, FocusAndReset, Analogue, Commands, Keyboard, CarResponse, SteadyState };
        foreach (var test in tests)
        {
            test();
            Console.WriteLine($"PASS {test.Method.Name}");
        }
        Console.WriteLine($"{tests.Length} checks passed with simulated XInput data.");
    }
}
