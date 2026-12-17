using System;
using PragueDrive;

static partial class Program
{
    static void TramTractionChecks()
    {
        static (double Street, double Floor) Hold(int rate, bool returning, float speed, float effort, bool brake)
        {
            var motor = new TramMotor(rate, returning);
            double street = 0, floor = 0;
            for (int i = 0; i < rate; ++i)
            {
                float v = motor.Next(speed, effort, brake);
                if (i < rate / 2) continue;
                street += v * v;
                floor += motor.Floor * motor.Floor;
            }
            return (Math.Sqrt(street * 2 / rate), Math.Sqrt(floor * 2 / rate));
        }

        var pull = Hold(48000, false, 5, 1, false);
        var cruise = Hold(48000, false, 5, 0, false);
        var regen = Hold(48000, false, 5, -1, true);
        var shoe = Hold(48000, false, 1, -1, true);
        Check(pull.Street > .017 && pull.Street < .045 && pull.Floor < pull.Street &&
              cruise.Street < .30 * pull.Street && cruise.Street > .1 * pull.Street &&
              regen.Street > 2.5 * cruise.Street && regen.Street < .91 * pull.Street &&
              shoe.Street < .08 * pull.Street && Hold(48000, false, 0, 1, false).Street == 0,
              "Tram effort, floor filtering, quiet cruise or low-speed friction handoff");
        foreach (int rate in new[] { 16000, 44100, 96000, 192000 })
        {
            var other = Hold(rate, false, 5, 1, false);
            Check(Math.Abs(other.Street / pull.Street - 1) < .035 &&
                  Math.Abs(other.Floor / pull.Floor - 1) < .035, $"Traction level changed at {rate} Hz");
        }

        const int device = 48000;
        foreach (bool returning in new[] { false, true })
        {
            var rider = new TramCabinInput(5, 64, 0, 0, 0, -4, 0, 1, returning);
            DriveFrame Frame(float ownEffort, float neighborEffort, int road, int street, bool aboard)
            {
                var frame = QuietTramStreet;
                frame.Levels = frame.Levels.With(MixBus.Road, road).With(MixBus.Ambience, street);
                frame.TramCabin = aboard ? rider : default;
                frame.Tram = TramExterior.At(-4, 0, 1, 0, 5, 0, false, -4, 0,
                                             returning ? neighborEffort : ownEffort);
                frame.ReturnTram = TramExterior.At(4, 0, 1, 0, 5, 0, false, 4, 0,
                                                   returning ? ownEffort : neighborEffort);
                return frame;
            }
            double Difference(in DriveFrame a, in DriveFrame b)
            {
                // Cold-start both renderers identically; only the drive
                // effort differs. Wheels, rails and background subtract.
                var first = new DriveSynth(device, false);
                var second = new DriveSynth(device, false);
                Read(first, a, device / 100);
                Read(second, b, device / 100);
                return Rms(Read(first, a, device / 2), Read(second, b, device / 2));
            }
            double floor = Difference(Frame(1, 0, 100, 0, true), Frame(0, 0, 100, 0, true));
            double street = Difference(Frame(1, 0, 0, 100, false), Frame(0, 0, 0, 100, false));
            double otherCoach = Difference(Frame(0, 1, 100, 0, true), Frame(0, 0, 100, 0, true));
            double roadCut = Difference(Frame(1, 0, 0, 100, true), Frame(0, 0, 0, 100, true));
            Check(floor > .006 && floor < street &&
                  otherCoach == 0 && roadCut > .16 * street && roadCut < .24 * street,
                  $"Coach {returning} floor {floor:G4}, street {street:G4}, other coach bleed {otherCoach:G4}, Road cut {roadCut:G4}");
            Check(Difference(Frame(1, 0, 100, 0, false), Frame(0, 0, 100, 0, false)) == 0,
                  "Road fader controls traction heard from the pavement");

            var active = Frame(1, .7f, 100, 100, true);
            var whole = new DriveSynth(device, false);
            var split = new DriveSynth(device, false);
            var large = new float[1024];
            var small = new float[256];
            whole.Render(large, 2, active);
            split.Render(large, 2, active);
            whole.Render(large, 2, active);
            bool matched = true;
            for (int i = 0; i < 4; ++i)
            {
                split.Render(small, 2, active);
                matched &= large.AsSpan(i * small.Length, small.Length).SequenceEqual(small);
            }
            Check(matched, "Two moving trams and the cabin tap changed across callback boundaries");

            long before = GC.GetAllocatedBytesForCurrentThread();
            for (int i = 0; i < 240; ++i) split.Render(large, 2, active);
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            Check(bytes == 0, $"Two moving trams with a passenger allocated {bytes} bytes");
        }

        Console.WriteLine($"PASS  Traction at 5 m/s RMS pull {pull.Street:F4}, cruise {cruise.Street:F4}, " +
                          $"regen {regen.Street:F4}; both cabin faders and five sample rates");
    }
}
