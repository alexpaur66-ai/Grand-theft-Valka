using System;
using PragueDrive;

static partial class Program
{
    static void RelayChecks()
    {
        // Subtract an otherwise identical idle to isolate the dash relay.
        static (double on, double off) Listen(int hz, bool cockpit, MixLevels levels = default)
        {
            var sound = new DriveSynth(hz, false);
            var idle = new DriveSynth(hz, false);
            var mailbox = new DriveMailbox();
            var frame = new DriveFrame { Rpm = 900, Volume = .8f, Cockpit = cockpit, Levels = levels };
            float[] Difference(bool lit, int samples)
            {
                frame.IndicatorLit = lit;
                mailbox.Publish(frame);
                mailbox.Publish(frame); // A second game update before the callback.
                var data = Read(sound, mailbox.Read(), samples);
                frame.IndicatorLit = false;
                var baseline = Read(idle, frame, samples);
                for (int i = 0; i < data.Length; i++) data[i] -= baseline[i];
                return data;
            }

            Check(Rms(Difference(false, hz / 5)) == 0, "Idle changed without indicators");
            var on = Difference(true, hz / 20);
            Check(Rms(Difference(true, hz / 2)) == 0, "Held lamps retriggered the relay");
            var off = Difference(false, hz / 20);
            Check(Rms(Difference(false, hz / 2)) == 0, "Relay continued after cancellation");
            if (levels[MixBus.Engine] > 0 && levels[MixBus.Master] > 0)
                Check(Tone(on, hz, 2657) > 2 * Tone(off, hz, 2657)
                    && Tone(off, hz, 621) > Tone(on, hz, 621), "Expected bright closure and duller release");
            return (Rms(on), Rms(off));
        }

        foreach (int hz in new[] { 22050, 44100, 48000, 96000 })
        {
            var seat = Listen(hz, true);
            var chase = Listen(hz, false);
            Check(seat.on > .003 && seat.off > .002 && seat.on < .015 && seat.off < .015, "Relay level");
            Check(chase.on > .001 && chase.off > .001 && chase.on < .6 * seat.on && chase.off < .6 * seat.off,
                "Relay should be quieter outside the GT");
        }
        var full = Listen(48000, true);
        foreach (var bus in new[] { MixBus.Engine, MixBus.Master })
        {
            var levels = new MixLevels().With(bus, 50);
            var soft = Listen(48000, true, levels);
            Check(Math.Abs(soft.on / full.on - levels.Gain(bus)) < .001, "Relay attenuation on " + bus);
            Check(Listen(48000, true, levels.With(bus, 0)) == (0, 0), "Relay bypassed " + bus);
        }

        // Even if callbacks stop entirely, no old stroke should survive
        // reconfiguration, travel, pause, mute or leaving the GT.
        var box = new DriveMailbox();
        var ready = new DriveFrame { Volume = .8f, Rpm = 900, IndicatorLit = true };
        box.Publish(ready);
        Check(box.Read().RelayClick == 0, "Hotplug replayed a lit lamp");
        void Interrupt(DriveFrame silent, bool advancing = true)
        {
            silent.IndicatorLit = false;
            box.Publish(silent, advancing);
            ready.IndicatorLit = false;
            box.Publish(ready);
            Check(box.Read().RelayClick == 0, "Stale relay on resume");
            ready.IndicatorLit = true;
            box.Publish(ready);
            Check(box.Read().RelayClick != 0, "Next flash missing after resume");
        }
        Interrupt(ready, false);
        var pause = ready;
        pause.Paused = true;
        Interrupt(pause);
        Interrupt(default);
        var foot = ready;
        foot.Walk.Active = true;
        Interrupt(foot);

        var synth = new DriveSynth(48000, false);
        var block = new float[2 * 257];
        synth.Render(block, 2, box.Read());
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 100; i++)
        {
            ready.IndicatorLit = !ready.IndicatorLit;
            box.Publish(ready);
            synth.Render(block, 2, box.Read());
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == before, "Relay allocated during playback");
        Console.WriteLine($"Flasher relay   seat RMS {full.on:F4} / {full.off:F4}   views, resets, mix and allocations passed");
    }

    static float[] RelayDemo()
    {
        // Four flashes from the seat, then the same sequence in chase view.
        const int hz = 48000, fps = 100;
        var signals = new TurnSignals();
        int onsets = 0;
        var car = new DriveModel();
        car.Reset(0, 0);
        var mailbox = new DriveMailbox();
        var synth = new DriveSynth(hz, false);
        var block = new float[2 * hz / fps];
        var data = new float[2 * hz * 8];
        for (int i = 0; i < 8 * fps; i++)
        {
            car.Step(1f / fps, 0, 0, 0, false);
            var frame = DriveFrame.FromCar(car, .8f, i < 4 * fps, false, i >= 8 * fps - 10);
            int phase = i % (4 * fps);
            bool lit = signals.Left || signals.Right;
            bool toggle = phase == fps / 2 || phase == 34 * fps / 10;
            signals.Update(car, 1f / fps, false, false, toggle);
            frame.IndicatorLit = signals.Left || signals.Right;
            if (!lit && frame.IndicatorLit) onsets++;
            mailbox.Publish(frame);
            synth.Render(block, 2, mailbox.Read());
            Array.Copy(block, 0, data, i * block.Length, block.Length);
        }
        Check(onsets == 8, "Hazards should flash four times in each view");
        return data;
    }
}
