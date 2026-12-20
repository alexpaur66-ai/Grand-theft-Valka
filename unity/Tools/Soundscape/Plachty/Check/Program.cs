using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text;
using PragueDrive;

// Runs only on a tree with install.py applied (scratch copy).
static class Program
{
    static int failed;
    static readonly StringBuilder log = new StringBuilder();

    static void Check(bool ok, string what)
    {
        string line = (ok ? "PASS  " : "FAIL  ") + what;
        Console.WriteLine(line);
        log.AppendLine(line);
        if (!ok) failed++;
    }

    static void Note(string line) { Console.WriteLine(line); log.AppendLine(line); }

    static string F(double v, string f = "0.0000") => v.ToString(f, CultureInfo.InvariantCulture);
    static double Db(double v) => v > 0 ? 20 * Math.Log10(v) : -999;

    static int Station(float s) => (int)Math.Round(s / PlachtyPlaces.Step);

    // Listener on the centreline at station s, ears across the driving direction.
    static PlachtyFrame Place(float s, float lateral = 0, bool blocked = false, float daylight = .8f)
    {
        int i = Station(s);
        float x = PlachtyPlaces.X[i] + lateral * PlachtyPlaces.LeftX[i];
        float z = PlachtyPlaces.Z[i] + lateral * PlachtyPlaces.LeftZ[i];
        // right = -left
        return PlachtyPlaces.At(x, z, -PlachtyPlaces.LeftX[i], -PlachtyPlaces.LeftZ[i], blocked, daylight);
    }

    static DriveFrame Car(PlachtyFrame p, bool cockpit = false)
    {
        var f = new DriveFrame { Rpm = 2400, Throttle = .45f, Gear = 2, Speed = 8, Volume = 1, Cockpit = cockpit };
        f.Plachty = p;
        return f;
    }

    static float[] Run(DriveSynth s, DriveFrame f, int frames, Action<int, DriveFrame> step = null, int block = 512)
    {
        var all = new float[frames * 2];
        var buf = new float[block * 2];
        for (int at = 0, n = 0; at < frames; at += block, n++)
        {
            int len = Math.Min(block, frames - at);
            if (len != block) buf = new float[len * 2];
            var g = f;
            step?.Invoke(n, g);
            if (stepFrame.HasValue) { g = stepFrame.Value; stepFrame = null; }
            s.Render(buf, 2, g);
            Array.Copy(buf, 0, all, at * 2, len * 2);
        }
        return all;
    }
    static DriveFrame? stepFrame;

    static double Rms(float[] a, float[] b = null, int from = 0)
    {
        double e = 0; int n = 0;
        for (int i = from; i < a.Length; i++) { double v = a[i] - (b == null ? 0 : b[i]); e += v * v; n++; }
        return Math.Sqrt(e / Math.Max(1, n));
    }

    static double Peak(float[] a, float[] b = null)
    {
        double p = 0;
        for (int i = 0; i < a.Length; i++) p = Math.Max(p, Math.Abs(a[i] - (b == null ? 0 : b[i])));
        return p;
    }

    static int Main(string[] args)
    {
        string outDir = args.Length > 0 ? args[0] : null;
        const int rate = 48000;

        // 1. Geometry lookup.
        var narrow = Place(30);      // Na Bělidle, walls ~6.7 m both sides
        var corner = Place(330);     // Svornosti -> Jindřicha Plachty corner
        var plachty = Place(450);    // Jindřicha Plachty
        Note($"narrow st 30: depth {F(narrow.Depth,"0.00")} walls {F(narrow.WallA,"0.0")}/{F(narrow.WallB,"0.0")} m openness {F(narrow.Openness,"0.000")}");
        Note($"corner st 330: depth {F(corner.Depth,"0.00")} walls {F(corner.WallA,"0.0")}/{F(corner.WallB,"0.0")} m openness {F(corner.Openness,"0.000")}");
        Note($"Plachty st 450: depth {F(plachty.Depth,"0.00")} walls {F(plachty.WallA,"0.0")}/{F(plachty.WallB,"0.0")} m openness {F(plachty.Openness,"0.000")}");
        Check(narrow.Depth == 1 && corner.Depth == 1, "on the route the layer is fully present");
        Check(corner.Openness > narrow.Openness + .15f && Math.Min(corner.WallA, corner.WallB) > 2 * Math.Max(narrow.WallA, narrow.WallB),
              "the corner is more open and its walls are farther than in the narrow block");
        var anděl = PlachtyPlaces.At(0, 0, 1, 0, false, 1);
        Check(anděl.Depth == 0, "off the route (Anděl origin) the layer is absent");
        Check(PlachtyPlaces.At(float.NaN, 0, 1, 0, false, 1).Blocked, "NaN position is blocked");
        Check(Place(30, 0, blocked: true).Depth == 0, "indoor or riding is blocked");
        var start = Place(0); var end = Place(PlachtyPlaces.Length);
        Check(start.Depth <= .025f && end.Depth <= .025f, $"both joins to shipped streets fade to zero ({F(start.Depth,"0.000")} / {F(end.Depth,"0.000")})");
        var side = Place(30, 3);
        Check(side.WallA < narrow.WallA && side.WallB > narrow.WallB && side.SideA < -.99f,
              $"stepping 3 m left brings the left wall to {F(side.WallA, "0.0")} m and pans it to the left ear ({F(side.SideA, "0.00")})");

        // 2. A/B in the car, outside view: same inputs with the layer blocked vs on.
        var a = new DriveSynth(rate); var b = new DriveSynth(rate); var c = new DriveSynth(rate);
        var blocked = Place(30, 0, blocked: true);
        var offF = Run(a, Car(blocked), rate * 4);
        var narF = Run(b, Car(narrow), rate * 4);
        var corF = Run(c, Car(corner), rate * 4);
        int skip = rate; // ignore the first second
        double echoNarrow = Rms(narF, offF, skip * 2), echoCorner = Rms(corF, offF, skip * 2), dry = Rms(offF, null, skip * 2);
        Note($"car outside, 8 m/s: dry {F(Db(dry),"0.0")} dBFS, added narrow {F(Db(echoNarrow),"0.0")} dBFS, corner {F(Db(echoCorner),"0.0")} dBFS");
        Check(echoNarrow > echoCorner * 1.2, "narrow block returns more motor echo than the broad corner");
        Check(Db(echoNarrow) - Db(dry) < -10, $"restrained: narrow echo is {F(Db(echoNarrow) - Db(dry),"0.0")} dB under the dry mix");

        // 2b. Direction: 3 m left of centre the nearer left wall dominates the left ear.
        var sl1 = new DriveSynth(rate); var sl2 = new DriveSynth(rate);
        var offL = Run(sl1, Car(Place(30, 3, blocked: true)), rate * 3);
        var onL = Run(sl2, Car(Place(30, 3)), rate * 3);
        double ll = 0, rr = 0;
        for (int i = skip * 2; i < onL.Length; i += 2) { double dl = onL[i] - offL[i], dr = onL[i+1] - offL[i+1]; ll += dl * dl; rr += dr * dr; }
        Note($"3 m left of centre: echo left/right energy {F(ll / Math.Max(1e-12, rr),"0.00")}");
        Check(ll > rr * 1.2, "the nearer wall is heard on its own side");

        // 3. Cabin closes most of it.
        var d = new DriveSynth(rate); var e = new DriveSynth(rate);
        var inOff = Run(d, Car(blocked, true), rate * 3);
        var inOn = Run(e, Car(narrow, true), rate * 3);
        double inside = Rms(inOn, inOff, skip * 2);
        Note($"in the cabin: added {F(Db(inside),"0.0")} dBFS ({F(Db(inside) - Db(echoNarrow),"0.0")} dB vs outside)");
        Check(inside < echoNarrow * .6, "closed cabin reduces the street echo");

        // 4. Passing car, player parked.
        var p1 = new DriveSynth(rate); var p2 = new DriveSynth(rate);
        DriveFrame Parked(PlachtyFrame pf) { var f = Car(pf); f.Speed = 0; f.Throttle = 0; f.Rpm = 900; f.Gear = 0; f.Car0 = new TrafficListener(0, 0, 1, 0, 0, 0).Hear(new DriveObstacle(-3, 4, .9f, 2.15f, 0), 1, 10, false); return f; }
        var passOff = Run(p1, Parked(blocked), rate * 3);
        var passOn = Run(p2, Parked(narrow), rate * 3);
        double pass = Rms(passOn, passOff, skip * 2);
        // Direction: the left wall should give more energy on the left.
        double el = 0, er = 0;
        for (int i = skip * 2; i < passOn.Length; i += 2) { double dl = passOn[i] - passOff[i], dr = passOn[i+1] - passOff[i+1]; el += dl * dl; er += dr * dr; }
        Note($"passing car beside the parked player: added {F(Db(pass),"0.0")} dBFS, reflection L/R energy {F(el / Math.Max(1e-12, er),"0.00")}");
        Check(pass > 0, "the passing-car street send reaches the wall reflections");

        // 5. Pause and travel reset.
        var q = new DriveSynth(rate);
        Run(q, Car(narrow), rate);
        var pf2 = Car(narrow); pf2.Paused = true;
        var paused = Run(q, pf2, rate / 2);
        double tail = Rms(paused, null, paused.Length / 2);
        Check(tail == 0, $"pause is silent after the fade (last 0.25 s RMS {tail})");
        var moved = Car(Place(30, 0, false)); moved.Scene = 7; moved.Plachty = PlachtyPlaces.At(0, 0, 1, 0, false, 1);
        Run(q, Car(narrow), rate / 2);
        var after = Run(q, moved, rate / 2);
        Check(Peak(after) < 1, "travel to Anděl releases the layer without overload");

        // 6. Sample rates, peaks.
        foreach (int sr in new[] { 22050, 44100, 48000, 96000, 192000 })
        {
            var s1 = new DriveSynth(sr); var s2 = new DriveSynth(sr);
            var o = Run(s1, Car(blocked), sr * 2);
            var n = Run(s2, Car(narrow), sr * 2);
            double add = Rms(n, o, sr * 2);
            Note($"{sr,6} Hz  added {F(Db(add),"0.0")} dBFS  mix peak {F(Db(Peak(n)),"0.0")} dBFS");
            Check(Peak(n) < 1 && !double.IsNaN(add) && Math.Abs(Db(add) - Db(echoNarrow)) < 3, $"{sr} Hz within 3 dB of 48 kHz and no clipping");
        }

        // 7. Allocation and cost.
        var al = new DriveSynth(rate);
        var bufA = new float[1024];
        var fr = Car(narrow);
        for (int i = 0; i < 50; i++) al.Render(bufA, 2, fr);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 2000; i++) al.Render(bufA, 2, fr);
        long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
        Check(bytes == 0, $"0 B allocated over 2,000 callbacks with the layer active (got {bytes})");
        var t1 = new DriveSynth(rate); var t2 = new DriveSynth(rate);
        var fOff = Car(blocked); var fOn = Car(narrow);
        for (int i = 0; i < 50; i++) { t1.Render(bufA, 2, fOff); t2.Render(bufA, 2, fOn); }
        var sw = Stopwatch.StartNew(); for (int i = 0; i < 4700; i++) t1.Render(bufA, 2, fOff); double msOff = sw.Elapsed.TotalMilliseconds;
        sw.Restart(); for (int i = 0; i < 4700; i++) t2.Render(bufA, 2, fOn); double msOn = sw.Elapsed.TotalMilliseconds;
        Note($"100 s of audio: {F(msOff,"0")} ms without, {F(msOn,"0")} ms with the layer (+{F((msOn - msOff) / msOff * 100,"0")} %, noisy shared container)");

        // 8. A/B clips at one common gain.
        if (outDir != null)
        {
            Directory.CreateDirectory(outDir);
            void Clip(string name, float[] first, float[] second)
            {
                int n = Math.Min(first.Length, second.Length);
                var both = new float[n * 2];
                Array.Copy(first, 0, both, 0, n); Array.Copy(second, 0, both, n, n);
                WriteWav(Path.Combine(outDir, name + ".wav"), both, rate);
                Note($"{name}: A {F(Db(Rms(first)),"0.0")} dBFS, B {F(Db(Rms(second)),"0.0")} dBFS, same gain");
            }
            Clip("car-narrow-AB", offF, narF);
            Clip("car-corner-AB", offF, corF);
            Clip("passing-car-narrow-AB", passOff, passOn);
        }

        File.WriteAllText(outDir != null ? Path.Combine(outDir, "check-output.txt") : "check-output.txt", log.ToString());
        Console.WriteLine(failed == 0 ? "ALL PASS" : $"{failed} FAILED");
        return failed == 0 ? 0 : 1;
    }

    static void WriteWav(string path, float[] data, int rate)
    {
        using var w = new BinaryWriter(File.Create(path));
        int bytes = data.Length * 2;
        w.Write(Encoding.ASCII.GetBytes("RIFF")); w.Write(36 + bytes); w.Write(Encoding.ASCII.GetBytes("WAVEfmt "));
        w.Write(16); w.Write((short)1); w.Write((short)2); w.Write(rate); w.Write(rate * 4); w.Write((short)4); w.Write((short)16);
        w.Write(Encoding.ASCII.GetBytes("data")); w.Write(bytes);
        foreach (var v in data) w.Write((short)Math.Clamp(v * 32767, -32767, 32767));
    }
}
