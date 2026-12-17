using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using PragueDrive;
using static System.MathF;

// Offline replay for the rail tyre layer. Moves the production DriveModel
// pose across the shipped tram line, runs the production WheelRails and
// RailCrossings detector. Compares the tyre layer with its contribution to
// the full mixer, isolated by subtracting an identical render without rails.
//
//   dotnet run -c Release --project Replay           checks
//   dotnet run -c Release --project Replay -- --wav  also write out/*.wav
static class Program
{
    static int failures, checks;
    static readonly List<string> table = new List<string>();

    static void Check(bool ok, string what)
    {
        checks++;
        if (!ok) { failures++; Console.WriteLine("FAIL  " + what); }
        else Console.WriteLine("ok    " + what);
    }

    // Track.csv, X east, Z north.
    static float[] tx, tz;
    static void LoadTrack()
    {
        var lines = File.ReadAllLines(Path.Combine(AppContext.BaseDirectory, "Track.csv"));
        var xs = new List<float>(); var zs = new List<float>();
        for (int i = 1; i < lines.Length; i++)
        {
            if (lines[i].Trim().Length == 0) continue;
            var c = lines[i].Split(',');
            xs.Add(float.Parse(c[0], CultureInfo.InvariantCulture));
            zs.Add(float.Parse(c[1], CultureInfo.InvariantCulture));
        }
        tx = xs.ToArray(); tz = zs.ToArray();
    }

    // A site is a Track.csv data row (file line minus 2) with its tangent.
    struct Site { public string Name; public float X, Z, Dx, Dz; }
    static Site At(string name, int row)
    {
        float dx = tx[row + 1] - tx[row - 1], dz = tz[row + 1] - tz[row - 1], m = Sqrt(dx * dx + dz * dz);
        return new Site { Name = name, X = tx[row], Z = tz[row], Dx = dx / m, Dz = dz / m };
    }

    struct Run
    {
        public float[] After, Mixed;
        public int Pulses, Started, Shallow, Suppressed;
    }

    struct Options
    {
        public bool Crossover, Cockpit, Mixed;
        public float Wet;
        public int Fps, Rate;
        public int PauseFrom, PauseTo; // frames, -1 = none
        public int SubBlock;            // 0 = whole frame
    }

    // Constant heading and speed, from far side to far side. path(t) gives
    // position and heading in degrees for DriveModel.Reset.
    static Run Drive(Func<float, (float x, float z, float yaw)> path, float seconds, float speed, Options o)
    {
        var track = new RailCrossings(tx, tz);
        var wheels = new WheelRails(track);
        var car = new DriveModel();
        var p0 = path(0);
        car.Reset(p0.x, p0.z, p0.yaw);
        if (o.Crossover) Check2(car.TrySwitchVehicle() && car.IsCrossover, "switch to crossover");
        car.Reset(p0.x, p0.z, p0.yaw);
        var rails = wheels.Step(car, 0, false);
        var layer = new RailTyreSound(o.Rate);
        DriveSynth a = null, b = null;
        if (o.Mixed) { a = new DriveSynth(o.Rate, false); b = new DriveSynth(o.Rate, false); }
        int frames = (int)Ceiling(seconds * o.Fps);
        int total = (int)((long)frames * o.Rate / o.Fps);
        var after = new float[2 * total];
        var mixed = o.Mixed ? new float[2 * total] : null;
        float dt = 1f / o.Fps;
        int pulses = 0;
        for (int k = 0; k < frames; k++)
        {
            var p = path((k + 1) * dt);
            car.Reset(p.x, p.z, p.yaw);
            bool paused = k >= o.PauseFrom && k < o.PauseTo;
            rails = wheels.Step(car, dt, paused);
            pulses += paused ? 0 : track.PulseCount;
            var tf = new RailTyreFrame { Speed = speed, Volume = 1, Wet = o.Wet, Cockpit = o.Cockpit, Crossover = o.Crossover, Paused = paused };
            int s0 = (int)((long)k * o.Rate / o.Fps), s1 = (int)((long)(k + 1) * o.Rate / o.Fps);
            int n = s1 - s0;
            int step = o.SubBlock > 0 ? o.SubBlock : n;
            for (int at = 0; at < n; at += step)
            {
                int len = Math.Min(step, n - at);
                var block = Buffer(2 * len);
                Render(layer, block, 2, rails, tf);
                Array.Copy(block, 0, after, 2 * (s0 + at), 2 * len);
            }
            if (o.Mixed)
            {
                var f = new DriveFrame { Speed = speed, Volume = 1, Cockpit = o.Cockpit, Rain = o.Wet,
                                         Crossover = o.Crossover, Paused = paused, Rails = rails };
                var g = f; g.Rails = new RailFrame { Generation = rails.Generation };
                var x = new float[2 * n]; var y = new float[2 * n];
                a.Render(x, 2, f); b.Render(y, 2, g);
                for (int i = 0; i < 2 * n; i++) mixed[2 * s0 + i] = x[i] - y[i];
            }
        }
        return new Run { After = after, Mixed = mixed, Pulses = pulses, Started = layer.Started, Shallow = layer.Shallow, Suppressed = layer.Suppressed };
    }

    struct RailTyreFrame
    {
        public float Speed, Wet, Volume;
        public bool Cockpit, Crossover, Paused;
    }

    static void Render(RailTyreSound layer, float[] data, int channels, in RailFrame rails, in RailTyreFrame parameters)
    {
        layer.Prepare(rails, parameters.Speed, parameters.Wet, parameters.Crossover, parameters.Paused);
        for (int at = 0; at < data.Length && layer.Active; at += channels)
        {
            float left = 0, right = 0;
            layer.Mix(parameters.Cockpit ? 1 : 0, parameters.Volume, ref left, ref right);
            if (channels == 1) data[at] += .5f * (left + right);
            else
            {
                data[at] += left;
                data[at + 1] += right;
            }
        }
    }

    static readonly Dictionary<int, float[]> buffers = new Dictionary<int, float[]>();
    static float[] Buffer(int n)
    {
        if (!buffers.TryGetValue(n, out var b)) buffers[n] = b = new float[n];
        Array.Clear(b, 0, n);
        return b;
    }

    static void Check2(bool ok, string what) { if (!ok) throw new InvalidOperationException(what); }

    static Func<float, (float, float, float)> Across(Site s, float angleDeg, float speed, out float seconds)
    {
        float a = angleDeg * PI / 180;
        // Heading = track tangent rotated by the crossing angle.
        float hx = s.Dx * Cos(a) + s.Dz * Sin(a), hz = -s.Dx * Sin(a) + s.Dz * Cos(a);
        float reach = Max(9f, 2.8f / Sin(a));
        seconds = 2 * reach / speed;
        float yaw = Atan2(hx, hz) * 180 / PI;
        float x0 = s.X - hx * reach, z0 = s.Z - hz * reach;
        return t => (x0 + hx * speed * t, z0 + hz * speed * t, yaw);
    }

    // Along the track, centred so the left wheels run on the left rail,
    // with a sideways wobble. Uses the polyline itself, so bends follow.
    static Func<float, (float, float, float)> Along(int row, float speed, float offset, float wobble, float hz)
    {
        float[] cum = new float[tx.Length];
        for (int i = 1; i < tx.Length; i++) cum[i] = cum[i - 1] + Sqrt((tx[i] - tx[i - 1]) * (tx[i] - tx[i - 1]) + (tz[i] - tz[i - 1]) * (tz[i] - tz[i - 1]));
        float s0 = cum[row];
        return t =>
        {
            float s = s0 + speed * t;
            int i = row;
            while (i < tx.Length - 2 && cum[i + 1] < s) i++;
            float u = (s - cum[i]) / (cum[i + 1] - cum[i]);
            float dx = tx[i + 1] - tx[i], dz = tz[i + 1] - tz[i], m = Sqrt(dx * dx + dz * dz);
            dx /= m; dz /= m;
            float lat = offset + wobble * Sin(2 * PI * hz * t);
            // Right normal of (dx, dz) is (dz, -dx).
            float x = tx[i] + u * (tx[i + 1] - tx[i]) + lat * dz;
            float z = tz[i] + u * (tz[i + 1] - tz[i]) - lat * dx;
            return (x, z, Atan2(dx, dz) * 180 / PI);
        };
    }

    static float Peak(float[] d) { float p = 0; foreach (var v in d) p = Max(p, Abs(v)); return p; }
    static double Db(double v) => 20 * Math.Log10(Math.Max(v, 1e-9));
    static int First(float[] d, float level) { for (int i = 0; i < d.Length; i++) if (Abs(d[i]) >= level) return i / 2; return -1; }
    static int Last(float[] d, float level) { for (int i = d.Length - 1; i >= 0; i--) if (Abs(d[i]) >= level) return i / 2; return -1; }
    // Mean frequency estimate from first differences (narrowband approximation).
    static double Brightness(float[] d, int rate)
    {
        double e = 0, f = 0;
        for (int i = 2; i < d.Length; i += 2) { e += d[i] * d[i]; double q = d[i] - d[i - 2]; f += q * q; }
        if (e <= 0) return 0;
        return rate / Math.PI * Math.Asin(Math.Min(1, Math.Sqrt(f / e) / 2));
    }
    static (double l, double r) Energy(float[] d) { double l = 0, r = 0; for (int i = 0; i + 1 < d.Length; i += 2) { l += d[i] * d[i]; r += d[i + 1] * d[i + 1]; } return (l, r); }
    // Longest stretch above -60 dBFS without a 50 ms gap.
    static double Longest(float[] d, int rate)
    {
        int best = 0, start = -1, lastLoud = -rate;
        for (int i = 0; i < d.Length / 2; i++)
        {
            bool loud = Max(Abs(d[2 * i]), Abs(d[2 * i + 1])) > .001f;
            if (loud) { if (i - lastLoud > rate / 20) start = i; lastLoud = i; best = Math.Max(best, i - start); }
        }
        return (double)best / rate;
    }

    static void WriteWav(string path, float[] d, int rate)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        using var w = new BinaryWriter(File.Create(path));
        int bytes = d.Length * 2;
        w.Write("RIFF".ToCharArray()); w.Write(36 + bytes); w.Write("WAVEfmt ".ToCharArray());
        w.Write(16); w.Write((short)1); w.Write((short)2); w.Write(rate); w.Write(rate * 4); w.Write((short)4); w.Write((short)16);
        w.Write("data".ToCharArray()); w.Write(bytes);
        foreach (var v in d) w.Write((short)Math.Clamp((int)Math.Round(v * 32767), -32768, 32767));
    }

    static int Main(string[] args)
    {
        bool wav = Array.IndexOf(args, "--wav") >= 0;
        int outArg = Array.IndexOf(args, "--out");
        string outDir = outArg >= 0 ? Path.GetFullPath(args[outArg + 1]) :
            Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../out"));
        LoadTrack();
        // Track.csv line 1098 is the only row with andel=1. Line 151 is the
        // Radlická crossing that unity/Checks/Sound drives over.
        var andel = At("Anděl", 1096);
        var radlicka = At("Radlická", 149);
        var o = new Options { Fps = 60, Rate = 48000, PauseFrom = -1, PauseTo = -1 };

        Console.WriteLine("site      car        angle  km/h  pulses voices  mixed dBFS  after dBFS  after ms  after Hz");
        float maxPeak = 0;
        var t90 = new Dictionary<string, double>();
        foreach (var site in new[] { andel, radlicka })
        foreach (bool crossover in new[] { false, true })
        foreach (float angle in new[] { 90f, 45f, 20f, 10f })
        foreach (float kmh in new[] { 10f, 30f, 50f })
        {
            float v = kmh / 3.6f;
            var path = Across(site, angle, v, out float secs);
            var opt = o; opt.Crossover = crossover; opt.Mixed = angle == 90 || angle == 10;
            var r = Drive(path, secs, v, opt);
            maxPeak = Max(maxPeak, Peak(r.After));
            Check(r.Pulses == 8 && r.Started == 8, $"{site.Name} {(crossover ? "crossover" : "GT")} {angle}° {kmh} km/h: 8 contacts, 8 voices (got {r.Pulses}, {r.Started})");
            int f0 = First(r.After, .001f), f1 = Last(r.After, .001f);
            string mixed = r.Mixed == null ? "      -" : $"{Db(Peak(r.Mixed)),7:F1}";
            table.Add($"{site.Name,-9} {(crossover ? "crossover" : "GT"),-10} {angle,5}° {kmh,5} {r.Pulses,6} {r.Started,6}  {mixed,11} {Db(Peak(r.After)),11:F1} {1000.0 * (f1 - f0) / opt.Rate,9:F0} {Brightness(r.After, opt.Rate),9:F0}");
            if (kmh == 30 && !crossover) t90[$"{site.Name}{angle}"] = Peak(r.After);
            if (wav && kmh == 30 && site.Name == "Anděl" && !crossover && (angle == 90 || angle == 10))
            {
                WriteWav(Path.Combine(outDir, $"mixed-{angle}deg.wav"), r.Mixed, opt.Rate);
                WriteWav(Path.Combine(outDir, $"layer-{angle}deg.wav"), r.After, opt.Rate);
            }
        }
        foreach (var line in table) Console.WriteLine(line);
        Check(maxPeak < .5f, $"Peak of every crossing below -6 dBFS ({Db(maxPeak):F1} dBFS)");

        // Character: shallow crossings are longer and softer, wet ticks shorter, cabin darker.
        {
            var p90 = Across(andel, 90, 30 / 3.6f, out float s90);
            var p20 = Across(andel, 20, 30 / 3.6f, out float s20);
            var dry = Drive(p90, s90, 30 / 3.6f, o);
            var wetO = o; wetO.Wet = 1; var wet = Drive(p90, s90, 30 / 3.6f, wetO);
            var cabO = o; cabO.Cockpit = true; var cab = Drive(p90, s90, 30 / 3.6f, cabO);
            var shallow = Drive(p20, s20, 30 / 3.6f, o);
            double eDry = Energy(dry.After).l + Energy(dry.After).r, eCab = Energy(cab.After).l + Energy(cab.After).r;
            Check(Db(Math.Sqrt(eCab / eDry)) < -4 && Brightness(cab.After, 48000) < .8 * Brightness(dry.After, 48000),
                $"Cabin {Db(Math.Sqrt(eCab / eDry)):F1} dB, {Brightness(cab.After, 48000):F0} Hz vs {Brightness(dry.After, 48000):F0} Hz outside");
            Check(Brightness(wet.After, 48000) > Brightness(dry.After, 48000),
                $"Wet road brighter (splash): {Brightness(wet.After, 48000):F0} Hz vs {Brightness(dry.After, 48000):F0} Hz");
            Check(Peak(shallow.After) < Peak(dry.After), $"20° softer than 90° ({Db(Peak(shallow.After)):F1} vs {Db(Peak(dry.After)):F1} dBFS)");
            var slow = Drive(Across(andel, 90, 10 / 3.6f, out float s1), s1, 10 / 3.6f, o);
            var fast = Drive(Across(andel, 90, 50 / 3.6f, out float s2), s2, 50 / 3.6f, o);
            Check(Peak(fast.After) > Peak(slow.After) * 1.5f, $"50 km/h louder than 10 km/h ({Db(Peak(fast.After)):F1} vs {Db(Peak(slow.After)):F1} dBFS)");
        }

        // Refresh rates: preserve contacts and match the mix at each rate.
        {
            // Confirmation can cross the callback boundary at one rate but
            // stay inside the callback at another. Compare the attacks on
            // the same frames in both render paths.
            var path = Across(andel, 45, 30 / 3.6f, out float secs);
            foreach (bool crossover in new[] { false, true })
            foreach (int fps in new[] { 30, 60, 144 })
            {
                var refOpt = o; refOpt.Mixed = true; refOpt.Crossover = crossover;
                var refRun = Drive(path, secs, 30 / 3.6f, refOpt);
                var opt = o; opt.Fps = fps; opt.Crossover = crossover; opt.Mixed = true;
                var r = Drive(path, secs, 30 / 3.6f, opt);
                int f = First(r.After, .002f), fb = First(r.Mixed, .002f);
                Check(r.Started == 8 && Math.Abs(f - fb) <= 48,
                    $"{fps} Hz {(crossover ? "crossover" : "GT")}: 8 voices, layer attack {1000.0 * (f - fb) / 48000:+0.00;-0.00} ms from mixed attacks, which is {1000.0 * (fb - First(refRun.Mixed, .002f)) / 48000:+0.00;-0.00} ms from 60 Hz");
            }
        }

        // Device rates: same peak within 1 dB and same length within 3 %.
        {
            var path = Across(radlicka, 90, 30 / 3.6f, out float secs);
            var refR = Drive(path, secs, 30 / 3.6f, o);
            double refLen = (Last(refR.After, .001f) - First(refR.After, .001f)) / 48000.0;
            foreach (int rate in new[] { 44100, 96000 })
            {
                var opt = o; opt.Rate = rate;
                var r = Drive(path, secs, 30 / 3.6f, opt);
                double len = (Last(r.After, .001f) - First(r.After, .001f)) / (double)rate;
                Check(Math.Abs(Db(Peak(r.After)) - Db(Peak(refR.After))) < 1 && Math.Abs(len / refLen - 1) < .03,
                    $"{rate} Hz: peak {Db(Peak(r.After)) - Db(Peak(refR.After)):F2} dB, length {100 * (len / refLen - 1):F2} % vs 48 kHz");
            }
        }

        // Callback size: bit-identical output when a frame is split.
        {
            var path = Across(andel, 45, 30 / 3.6f, out float secs);
            var whole = Drive(path, secs, 30 / 3.6f, o).After;
            foreach (int sub in new[] { 1, 64, 333, 1024 })
            {
                var opt = o; opt.SubBlock = sub;
                var split = Drive(path, secs, 30 / 3.6f, opt).After;
                bool same = true;
                for (int i = 0; i < whole.Length; i++) same &= whole[i] == split[i];
                Check(same, $"Split callbacks of {sub} samples bit-identical");
            }
        }

        // Tracking along a rail: left wheels on the left rail, ±5 cm wobble.
        {
            float offset = -RailCrossings.HalfGauge + DriveModel.Track;
            var path = Along(1000, 10, offset, .05f, 1.5f);
            var opt = o; opt.Mixed = true;
            var r = Drive(path, 6, 10, opt);
            double lenAfter = Longest(r.After, 48000), lenMixed = Longest(r.Mixed, 48000);
            Console.WriteLine($"Tracking 6 s at 36 km/h, ±5 cm: {r.Pulses} production contacts; mixed layer longest run {lenMixed:F2} s, layer {r.Started} voices ({r.Suppressed} suppressed), longest run {lenAfter:F2} s");
            Check(r.Pulses > 8, "Wobble on the rail line does produce repeated contacts");
            Check(r.Started <= 4 * 2 * (int)Math.Ceiling(6 / RailTyreSound.ShallowRepeat) && lenAfter < .25,
                "Layer: at most one soft scrub per wheel and rail per 1.5 s, no run over 0.25 s");
            var straight = Drive(Along(1000, 10, 0, 0, 0), 6, 10, o);
            Check(straight.Pulses == 0 && Peak(straight.After) == 0, "Centred along the track: silent");
        }

        // Stopped on the rail, rocking ±2 cm: nothing.
        {
            float offset = -RailCrossings.HalfGauge + DriveModel.Track;
            var r = Drive(Along(1000, 0, offset, .02f, 1f), 4, 0, o);
            Check(r.Started == 0 && Peak(r.After) == 0, $"Stopped and rocking on a rail: silent ({r.Pulses} contacts)");
            var crawl = Drive(Across(andel, 90, .3f, out float sc), sc, .3f, o);
            Check(crawl.Started == 0 && Peak(crawl.After) == 0, $"Crawling over at 1 km/h: silent ({crawl.Pulses} contacts)");
        }

        // Pause: cut within 2 ms, no replay after resume.
        {
            var path = Across(andel, 90, 30 / 3.6f, out float secs);
            var full = Drive(path, secs, 30 / 3.6f, o);
            int first = First(full.After, .002f);
            int pauseFrame = first * 60 / 48000 + 1;
            var opt = o; opt.PauseFrom = pauseFrame; opt.PauseTo = pauseFrame + 30;
            var r = Drive(path, secs + .5f, 30 / 3.6f, opt);
            int cut = pauseFrame * 800 + 96;
            float after = 0;
            for (int i = 2 * cut; i < 2 * (opt.PauseTo * 800); i++) after = Max(after, Abs(r.After[i]));
            Check(after == 0, "Paused: exact silence from 2 ms after the pause frame");
            Check(r.Started < 8 + 1, $"No replayed contacts after resume ({r.Started} voices, {r.Pulses} contacts)");
        }

        // Duplicate frames: the same RailFrame twice starts one voice.
        {
            var layer = new RailTyreSound(48000);
            var frame = new RailFrame { Time = .02, Generation = 1 };
            frame.Outward.FrontLeftA = new RailFrame.Hit { Time = .015, Confirmed = .02, CrossSpeed = 4 };
            var tf = new RailTyreFrame { Speed = 8, Volume = 1 };
            var buf = new float[1600];
            Render(layer, buf, 2, frame, tf);
            Render(layer, buf, 2, frame, tf);
            Render(layer, buf, 2, frame, tf);
            Check(layer.Started == 1, "Same hit published three times: one voice");
            // Stereo: a left wheel only.
            var l = new RailTyreSound(48000);
            var b = new float[2 * 9600];
            Render(l, b, 2, frame, tf);
            var e = Energy(b);
            Check(Db(Math.Sqrt(e.l / e.r)) > 6, $"Left wheel {Db(Math.Sqrt(e.l / e.r)):F1} dB louder on the left");
            // Mono sums.
            var m = new RailTyreSound(48000); var mb = new float[9600];
            Render(m, mb, 1, frame, tf);
            bool mono = true;
            for (int i = 0; i < mb.Length; i++) mono &= Abs(mb[i] - .5f * (b[2 * i] + b[2 * i + 1])) < 1e-6f;
            Check(mono, "Mono output is the mean of left and right");
        }

        // Allocations: steady rendering allocates nothing.
        {
            var path = Across(andel, 45, 30 / 3.6f, out float secs);
            var track = new RailCrossings(tx, tz);
            var wheels = new WheelRails(track);
            var car = new DriveModel();
            var layer = new RailTyreSound(48000);
            var buf = new float[1600];
            var p = path(0); car.Reset(p.Item1, p.Item2, p.Item3); wheels.Step(car, 0, false);
            long before = 0; int voices = 0;
            for (int k = 0; k < (int)(secs * 60); k++)
            {
                if (k == 1) before = GC.GetAllocatedBytesForCurrentThread();
                p = path((k + 1) / 60f);
                car.Reset(p.Item1, p.Item2, p.Item3);
                var rails = wheels.Step(car, 1 / 60f, false);
                Render(layer, buf, 2, rails, new RailTyreFrame { Speed = 30 / 3.6f, Volume = 1 });
                voices = layer.Started;
            }
            long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
            Check(bytes == 0 && voices == 8, $"Detection and rendering: {bytes} bytes allocated, {voices} voices");
            var sw = System.Diagnostics.Stopwatch.StartNew();
            var big = new float[2 * 48000];
            var hits = new RailFrame { Time = 1, Generation = 1 };
            hits.Outward.FrontLeftA = hits.Outward.FrontRightA = hits.Outward.RearLeftA = hits.Outward.RearRightA =
                new RailFrame.Hit { Time = .999, Confirmed = 1, CrossSpeed = 14 };
            hits.Outward.FrontLeftB = hits.Outward.FrontRightB = hits.Outward.RearLeftB = hits.Outward.RearRightB =
                new RailFrame.Hit { Time = .9995, Confirmed = 1, CrossSpeed = 14 };
            var warm = new RailTyreSound(48000);
            Render(warm, big, 2, hits, new RailTyreFrame { Speed = 14, Volume = 1, Wet = 1 });
            Array.Clear(big, 0, big.Length);
            var cost = new RailTyreSound(48000);
            sw.Restart();
            Render(cost, big, 2, hits, new RailTyreFrame { Speed = 14, Volume = 1, Wet = 1 });
            sw.Stop();
            Console.WriteLine($"Cost with all 8 voices ringing: {sw.Elapsed.TotalMilliseconds:F2} ms per second of audio (one core, shared container)");
        }

        Console.WriteLine($"{checks - failures} of {checks} checks passed");
        return failures == 0 ? 0 : 1;
    }
}
