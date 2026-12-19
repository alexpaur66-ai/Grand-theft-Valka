using System;
using PragueDrive;

static partial class Program
{
    static DriveFrame CityFrame(float day, float rain = 0, bool morning = false, float closed = 0, bool on = true)
    {
        var f = new DriveFrame { Volume = .86f, Walk = new WalkFrame { Active = true } };
        float x = MorningSites.SparrowX[0] + 6, z = MorningSites.SparrowZ[0];
        f.SetDistrict(54, x, z, 1, 0);
        f.City = CityAmbienceListener.At(on, morning, day, rain, x, z, 1, 0, closed);
        return f;
    }

    static float[] CityOnly(DriveFrame frame, int rate, int seconds)
    {
        var off = frame;
        off.City = default;
        var a = Read(new DriveSynth(rate, false), frame, rate * seconds);
        var b = Read(new DriveSynth(rate, false), off, rate * seconds);
        for (int i = 0; i < a.Length; i++) a[i] -= b[i];
        return a;
    }

    static void CityAmbienceChecks()
    {
        const int rate = 48000;
        var day = CityOnly(CityFrame(1), rate, 30);
        var night = CityOnly(CityFrame(0), rate, 60);
        Check(Rms(CityOnly(CityFrame(1, on: false), rate, 2)) == 0, "Switched off, the layer is bit-identical to absent");
        Console.WriteLine("city day rms " + Rms(day) + " night " + Rms(night));
        Check(Rms(day) > .0015 && Rms(day) < .02, "Distant bed is audible but quiet (" + Rms(day).ToString("0.0000") + ")");
        Check(Rms(night) > .0015 && Rms(night) < .02, "Night bed is audible but quiet");
        Check(Rms(CityOnly(CityFrame(1), rate, 30)) == Rms(day), "Deterministic");
        var invalid = CityAmbienceListener.At(true, false, 1, 0, float.NaN, 0, 1, 0, 0);
        Check(!invalid.Present, "Invalid location is silent");
        var bird = CityFrame(1).City;
        Check(bird.Bird > .3f, "Day birds are heard beside a garden perch");
        Check(!CityFrame(1, morning: true).City.Bird.Equals(bird.Bird) && CityFrame(1, morning: true).City.Bird == 0, "Morning layer keeps its own birds");
        Check(CityFrame(1, rain: .5f).City.Bird == 0, "No birds in rain");
        Check(CityFrame(0).City.Bird == 0, "No day birds at night");
        // Dogs and siren raise the night mix above the bed alone: compare the
        // short-term peak spread of a minute of night against a minute of day.
        float peakNight = 0, peakDayLow = 0;
        for (int i = 0; i < night.Length; i++) peakNight = Math.Max(peakNight, Math.Abs(night[i]));
        var noBirds = CityOnly(CityFrame(.45f), rate, 60);
        for (int i = 0; i < noBirds.Length; i++) peakDayLow = Math.Max(peakDayLow, Math.Abs(noBirds[i]));
        Check(peakNight > 1.3f * peakDayLow, "Night adds dog and siren events above the bed (" + peakNight.ToString("0.000") + " vs " + peakDayLow.ToString("0.000") + ")");
        Check(Rms(CityOnly(CityFrame(1, closed: 1), rate, 10)) < .45 * Rms(CityOnly(CityFrame(1), rate, 10)), "Shut windows and doors muffle the layer");
        var cut = CityFrame(1);
        cut.Levels = cut.Levels.With(MixBus.Ambience, 0);
        Check(Rms(CityOnly(cut, rate, 3)) == 0, "Surroundings fader controls the layer");
        foreach (int device in new[] { 22050, 44100, 96000 })
            Check(Rms(CityOnly(CityFrame(1), device, 10)) > .0015, "Works at " + device + " Hz");
        Console.WriteLine("City ambience checks passed");
    }
}
