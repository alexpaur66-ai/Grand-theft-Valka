using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using PragueDrive;
using static System.MathF;

// Replays both tram services through the real StreetTram code and checks
// what the stop display says against the coach's own state.
static class Program
{
    static string FileName(string name) => Path.Combine(AppContext.BaseDirectory, name);
    static readonly string Track = File.ReadAllText(FileName("Track.csv"));
    static readonly string ReturnTrack = File.ReadAllText(FileName("ReturnTrack.csv"));
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(FileName("Ground.bytes")));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(FileName("Route.csv")));
    static int failures;

    static void Check(bool ok, string message)
    {
        if (!ok) { Console.WriteLine("FAIL  " + message); ++failures; }
    }

    static DriveModel Car(StreetTram tram, float x = 0, float z = 31, float yaw = 0)
    {
        var gt = new DriveModel();
        gt.SetEnvironment(Ground.Sample);
        gt.SetMovingObstacles(tram.Boxes);
        gt.Reset(x, z, yaw);
        return gt;
    }

    static DriveObstacle Walker(float x, float z) => new DriveObstacle(x, z, .28f, .28f, 0);
    // Anděl front-door landing and Nádražní front-door landing (TramVisit).
    static readonly DriveObstacle AndelWalker = Walker(-16.555f, -8.257f);
    static readonly DriveObstacle NadrazniWalker = Walker(58.150f, -110.462f);

    static (float x, float z, float yaw) Rail(string csv, int station)
    {
        var lines = csv.Split('\n');
        var a = lines[station + 1].Split(',');
        var b = lines[station + 2].Split(',');
        float x0 = float.Parse(a[0]), z0 = float.Parse(a[1]), x1 = float.Parse(b[0]), z1 = float.Parse(b[1]);
        return (x0, z0, Atan2(x1 - x0, z1 - z0) * 180 / PI);
    }

    // The display never shows a number for a coach that is not moving, and
    // its boarding prompt always matches the coach.
    static void Invariants(StreetTram tram, ArrivalBoard board, string where)
    {
        Check((board.State == BoardState.BoardNow) == tram.SafeBoarding, where + ": board now differs from SafeBoarding");
        if (board.State == BoardState.Due || board.State == BoardState.Arriving)
            Check(tram.Speed > 0 || tram.StopType != TramStop.None
                  // The return coach's turnaround at Anděl is scheduled, not a hold.
                  || tram.IsReturn && !tram.Aboard && tram.Station > 200, where + ": countdown for a standing coach");
    }

    // One full outbound cycle with the GT out of the way: Anděl dwell,
    // departure, terminus, respawn and the free run back in to Anděl.
    static List<(float t, BoardState s, string text)> Outbound(int hz, out float worst, out float worstLate, out int samples)
    {
        var tram = new StreetTram(Track);
        var gt = Car(tram);
        var board = new ArrivalBoard(tram, Track, "Nádražní");
        var log = new List<(float, BoardState, string)>();
        var predictions = new List<(float t, float eta)>();
        float dt = 1f / hz, t = 0, arrival = float.NaN;
        int lastRevision = -1, respawn = 0;
        float previous = tram.Station;
        for (int i = 0; i < hz * 400 && float.IsNaN(arrival); ++i)
        {
            tram.Step(gt, dt);
            board.Update(dt);
            t += dt;
            if (tram.Station < previous) ++respawn;
            previous = tram.Station;
            Invariants(tram, board, $"outbound {hz} Hz t={t:F2}");
            if (board.Revision != lastRevision) { log.Add((t, board.State, board.Status)); lastRevision = board.Revision; }
            if (respawn == 1 && !float.IsNaN(board.Estimate) && i % hz == 0) predictions.Add((t, board.Estimate));
            if (respawn == 1 && tram.StopType == TramStop.Andel) arrival = t;
        }
        Check(!float.IsNaN(arrival), $"outbound {hz} Hz: coach never returned to Anděl");
        worst = 0; worstLate = 0;
        foreach (var p in predictions)
        {
            float error = arrival - (p.t + p.eta);
            if (Abs(error) > Abs(worst)) worst = error;
            if (error > worstLate) worstLate = error;
        }
        samples = predictions.Count;
        return log;
    }

    static void RateIndependence()
    {
        var reference = Outbound(60, out float worst, out float late, out int n);
        Console.WriteLine($"PASS  outbound cycle at 60 Hz: {reference.Count} display changes; free-run estimate vs actual arrival over {n} one-second samples: worst {worst:+0.00;-0.00} s (positive = coach later than shown)");
        foreach (var (t, s, text) in reference) Console.WriteLine($"      {t,7:F2} s  {text}");
        foreach (int hz in new[] { 30, 144 })
        {
            var other = Outbound(hz, out float w, out _, out _);
            bool same = other.Count == reference.Count;
            float drift = 0;
            for (int i = 0; same && i < other.Count; ++i)
            {
                if (other[i].s != reference[i].s || other[i].text != reference[i].text)
                    Console.WriteLine($"      {hz} Hz #{i}: {other[i].t:F2} {other[i].text} vs {reference[i].t:F2} {reference[i].text}");
                same &= other[i].s == reference[i].s && other[i].text == reference[i].text;
                drift = Max(drift, Abs(other[i].t - reference[i].t));
            }
            Check(same, $"{hz} Hz changes the display sequence");
            Console.WriteLine($"PASS  {hz} Hz: same {other.Count} display texts, timing within {drift:F3} s of 60 Hz, worst estimate error {w:+0.00;-0.00} s");
        }
    }

    static void PauseAndAllocation()
    {
        var tram = new StreetTram(Track);
        var gt = Car(tram);
        var board = new ArrivalBoard(tram, Track, "Nádražní");
        for (int i = 0; i < 60 * 20; ++i) { tram.Step(gt, 1f / 60); board.Update(1f / 60); }
        var (state, text, eta, rev, station) = (board.State, board.Status, board.Estimate, board.Revision, tram.Station);
        for (int i = 0; i < 600; ++i) { tram.Step(gt, 0); board.Update(0); board.Update(float.NaN); board.Update(float.PositiveInfinity); }
        Check(board.State == state && ReferenceEquals(board.Status, text) && board.Revision == rev && tram.Station == station
              && (eta.Equals(board.Estimate)), "pause changed the display");
        // Warm, then measure a long steady stretch including a full cycle.
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 60 * 300; ++i) board.Update(1f / 60);
        long boardOnly = GC.GetAllocatedBytesForCurrentThread() - before;
        Check(boardOnly == 0, $"display allocated {boardOnly} B");
        var watch = System.Diagnostics.Stopwatch.StartNew();
        for (int i = 0; i < 10000; ++i) board.FreeRun(10, 0, 1);
        watch.Stop();
        Console.WriteLine($"PASS  pause: 600 zero/NaN/infinite frames left state, text, estimate and coach unchanged; 18,000 display updates allocated {boardOnly} B; worst-case free-run integral {watch.Elapsed.TotalMilliseconds / 10:F1} µs for 1,086 m (at most one per second of play)");
    }

    // The walker reaches the platform just after the doors close.
    static void MissedRide()
    {
        var tram = new StreetTram(Track);
        var gt = Car(tram);
        var board = new ArrivalBoard(tram, Track, "Nádražní");
        float t = 0, departed = float.NaN, onRequest = float.NaN;
        for (int i = 0; i < 60 * 120; ++i)
        {
            tram.Step(gt, 1f / 60, AndelWalker);
            board.Update(1f / 60);
            t += 1f / 60;
            Invariants(tram, board, "missed ride");
            if (float.IsNaN(departed) && board.State == BoardState.Departed) departed = t;
            if (!float.IsNaN(departed) && float.IsNaN(onRequest) && board.State == BoardState.OnRequest) onRequest = t;
        }
        Check(!float.IsNaN(departed) && !float.IsNaN(onRequest), "missed ride never showed departed then on request");
        var answer = tram.CanWait(gt, AndelWalker);
        Check(answer == TramWait.Moved || answer == TramWait.Arriving, $"display says on request but E would answer {answer}");
        Console.WriteLine($"PASS  missed ride at Anděl: departed at {departed:F2} s, 'on request' from {onRequest:F2} s; E then answers {answer}");
        // Pressing E (the covered move) brings the coach in, the display follows on the same frame.
        tram.RequestWait(gt, AndelWalker);
        float firstBoard = float.NaN; t = 0;
        for (int i = 0; i < 60 * 15 && float.IsNaN(firstBoard); ++i)
        {
            tram.Step(gt, 1f / 60, AndelWalker);
            board.Update(1f / 60);
            t += 1f / 60;
            Invariants(tram, board, "after request");
            if (board.State == BoardState.BoardNow) firstBoard = t;
        }
        Check(!float.IsNaN(firstBoard) && tram.Waiting, "requested coach never showed board now");
        Console.WriteLine($"PASS  E request: 'at stop' then 'board now' {firstBoard:F2} s after the covered move, held while the walker waits");
    }

    // A GT parked across the outbound rails between the south end and Anděl.
    static void Obstruction()
    {
        var tram = new StreetTram(Track);
        var gt = Car(tram);
        var board = new ArrivalBoard(tram, Track, "Nádražní");
        // Run to the terminus and respawn with the GT clear.
        float previous = tram.Station;
        for (int i = 0; i < 60 * 300; ++i)
        {
            tram.Step(gt, 1f / 60); board.Update(1f / 60);
            if (tram.Station < previous) break;
            previous = tram.Station;
        }
        int blockAt = 700;
        var (x, z, yaw) = Rail(Track, blockAt);
        gt.Reset(x, z, yaw + 90);
        float t = 0, stoppedFor = 0, delayedFor = 0, dueAfter = float.NaN;
        bool released = false;
        for (int i = 0; i < 60 * 240; ++i)
        {
            tram.Step(gt, 1f / 60); board.Update(1f / 60); t += 1f / 60;
            Invariants(tram, board, "obstruction");
            bool held = tram.Speed == 0 && tram.Station < blockAt && tram.Station > 20;
            if (held) stoppedFor += 1f / 60;
            if (held && board.State == BoardState.Delayed) delayedFor += 1f / 60;
            if (!released && stoppedFor > 20) { gt.Reset(0, 31); released = true; }
            if (released && float.IsNaN(dueAfter) && (board.State == BoardState.Due || board.State == BoardState.Arriving)) dueAfter = t;
        }
        Check(stoppedFor > 20, "parked GT did not hold the coach");
        // The first refresh after the coach stops may lag by up to a second.
        Check(delayedFor >= stoppedFor - 1.01f, $"delayed shown {delayedFor:F2} s of {stoppedFor:F2} s held");
        Check(!float.IsNaN(dueAfter), "countdown did not resume after the GT moved");
        Console.WriteLine($"PASS  GT across the rails at station {blockAt}: coach held {stoppedFor:F1} s, 'delayed' for {delayedFor:F1} s with no countdown; minutes again once it moved off");
    }

    // Both services at once, the return board at Nádražní, a full return ride
    // and the empty run back that the display counts down.
    static void BothServices()
    {
        var tram = new StreetTram(Track);
        var back = new StreetTram(ReturnTrack, returnService: true);
        tram.Other = back; back.Other = tram;
        var gt = Car(tram);
        var outBoard = new ArrivalBoard(tram, Track, "Nádražní");
        var backBoard = new ArrivalBoard(back, ReturnTrack, "Anděl");
        float dt = 1f / 60, t = 0;
        void Step(DriveObstacle walker)
        {
            tram.Step(gt, dt, walker); back.Step(gt, dt, walker);
            outBoard.Update(dt); backBoard.Update(dt); t += dt;
            Invariants(tram, outBoard, $"both/outbound t={t:F1}");
            Invariants(back, backBoard, $"both/return t={t:F1}");
        }
        // Return coach approaches Nádražní from its siding.
        var firstEta = float.NaN; float firstAt = 0, arrive = float.NaN;
        for (int i = 0; i < 60 * 60 && float.IsNaN(arrive); ++i)
        {
            Step(default);
            if (float.IsNaN(firstEta) && !float.IsNaN(backBoard.Estimate)) { firstEta = backBoard.Estimate; firstAt = t; }
            if (back.StopType != TramStop.None) arrive = t;
        }
        Check(!float.IsNaN(arrive), "return coach never reached Nádražní");
        Console.WriteLine($"PASS  return coach from its siding: first shown {firstEta:F1} s at t={firstAt:F2}, arrived at Nádražní at {arrive:F2} s (error {arrive - firstAt - firstEta:+0.00;-0.00} s); outbound display meanwhile '{outBoard.Status}'");
        // Board and ride to Anděl.
        for (int i = 0; i < 60 * 20 && !back.Aboard; ++i)
        {
            Step(NadrazniWalker);
            if (back.SafeBoarding) back.Board(gt, NadrazniWalker);
        }
        Check(back.Aboard, "could not board the return coach");
        Check(backBoard.State == BoardState.BoardNow || backBoard.State == BoardState.Departed, "board state at boarding");
        for (int i = 0; i < 60 * 400 && !(back.SafeAlighting && back.StopType == TramStop.FarEnd); ++i) { Step(default); Check(backBoard.State != BoardState.BoardNow, "board now while riding"); }
        Check(back.SafeAlighting && backBoard.State == BoardState.Departed, $"ride: alighting {back.SafeAlighting}, display {backBoard.Status}");
        back.Release(gt, 0);
        Step(default);
        float shown = backBoard.Estimate, at = t; arrive = float.NaN;
        BoardState shownState = backBoard.State;
        float worst = 0;
        var samples = new List<(float, float)>();
        for (int i = 0; i < 60 * 400 && float.IsNaN(arrive); ++i)
        {
            Step(default);
            if (!float.IsNaN(backBoard.Estimate) && i % 60 == 0) samples.Add((t, backBoard.Estimate));
            if (back.StopType != TramStop.None && back.Station < 30) arrive = t;
        }
        Check(!float.IsNaN(arrive), "empty run back never reached Nádražní");
        foreach (var (st, e) in samples) if (Abs(arrive - st - e) > Abs(worst)) worst = arrive - st - e;
        Console.WriteLine($"PASS  after the drop-off at Anděl: Nádražní display '{shownState}' {shown:F1} s, actual {arrive - at:F1} s; over {samples.Count} one-second samples of the empty run worst error {worst:+0.00;-0.00} s");
    }

    // The display hangs on the production stop pole between its collar
    // (top 1.92 m) and the flag (bottom 2.25 m): 0.56 x 0.20 x 0.09 m,
    // centred 2.085 m above the pole foot, face parallel to the flag.
    const float Width = .56f, Height = .20f, Depth = .09f, Centre = 2.085f, Eye = 1.60f, Glyph = .07f;

    static void Mount(string name, StreetTram tram, float px, float pz, float yaw, (float x, float z)[] landings)
    {
        var frame = tram.StopFrame(TramStop.Andel);
        float foot = Ground.Sample(px, pz).Height;
        float s = Sin(yaw * PI / 180), c = Cos(yaw * PI / 180);
        // Pole-local +X runs along the face, +Z is the face normal.
        float gapCoach = float.MaxValue, gapScenery = float.MaxValue;
        foreach (float u in new[] { -Width / 2, Width / 2 })
        foreach (float w in new[] { -Depth / 2, Depth / 2 })
        {
            float x = px + u * c + w * s, z = pz - u * s + w * c;
            float dx = x - frame.X, dz = z - frame.Z;
            float ys = Sin(frame.Yaw * PI / 180), yc = Cos(frame.Yaw * PI / 180);
            float lateral = Abs(dx * yc - dz * ys);
            gapCoach = Min(gapCoach, lateral - 1.27f);
            foreach (var b in Ground.Obstacles)
            {
                if (Abs(b.X - x) > 6 || Abs(b.Z - z) > 6) continue;
                float bx = (x - b.X) * b.C - (z - b.Z) * b.S, bz = (x - b.X) * b.S + (z - b.Z) * b.C;
                float ox = Max(0, Abs(bx) - b.HalfWidth), oz = Max(0, Abs(bz) - b.HalfLength);
                gapScenery = Min(gapScenery, Sqrt(ox * ox + oz * oz));
            }
        }
        {
            float dx = px - frame.X, dz = pz - frame.Z;
            float ys = Sin(frame.Yaw * PI / 180), yc = Cos(frame.Yaw * PI / 180);
            Console.WriteLine($"      {name} pole at ({px:F3}, {pz:F3}), foot y {foot:F3}, coach-local ({dx * yc - dz * ys:F3}, {dx * ys + dz * yc:F3}); display bottom {Centre - Height / 2:F3} m, top {Centre + Height / 2:F3} m above foot");
        }
        Console.WriteLine($"      display edge to the stopped coach side (half-width 1.27 m): {gapCoach:F2} m; to nearest static box: {(gapScenery == float.MaxValue ? "none within 6 m" : gapScenery.ToString("F2") + " m")}");
        foreach (var (lx, lz) in landings)
        {
            float ly = Ground.Sample(lx, lz).Height + Eye;
            float dx = px - lx, dz = pz - lz, dy = foot + Centre - ly;
            float d = Sqrt(dx * dx + dz * dz);
            float facing = Abs(dx * s + dz * c) / d;
            float incidence = Acos(Math.Clamp(facing, 0, 1)) * 180 / PI;
            float arc = Glyph / Sqrt(d * d + dy * dy) * 180 / PI * 60;
            Console.WriteLine($"      from landing ({lx:F3}, {lz:F3}) at eye 1.60 m: {d:F2} m, face {incidence:F0}° off-axis, look up {Atan2(dy, d) * 180 / PI:F0}°, 70 mm letters subtend {arc:F1}' ({arc * facing:F1}' foreshortened)");
        }
    }

    static void Placement()
    {
        var tram = new StreetTram(Track);
        var back = new StreetTram(ReturnTrack, returnService: true);
        Console.WriteLine("PASS  mounting (measured from the baked ground and obstacles; pole from fixtures.py placement)");
        // Anděl U1040Z1 tram-stop pole as placed by Tools/Smichov/fixtures.py on 5c8d8d5.
        float ax = -14.674923f, az = -8.270143f, ayaw = 443.13547f - 360;
        Mount("Anděl (production)", tram, ax, az, ayaw,
              new[] { (-27.277f, -9.551f), (-21.917f, -8.899f), (-16.555f, -8.257f) });
        // Nádražní has no placed pole. Mirror the Anděl pole's coach-local offset
        // beyond the front door onto the return coach's boarding stop (an inference).
        var fa = tram.StopFrame(TramStop.Andel);
        float ys = Sin(fa.Yaw * PI / 180), yc = Cos(fa.Yaw * PI / 180);
        float lx = (ax - fa.X) * yc - (az - fa.Z) * ys, lz = (ax - fa.X) * ys + (az - fa.Z) * yc;
        var fb = back.StopFrame(TramStop.Andel);
        float bx = fb.WorldX(lx, lz), bz = fb.WorldZ(lx, lz);
        float byaw = fb.Yaw + (ayaw - fa.Yaw);
        Console.WriteLine($"      Nádražní proposed pole yaw {(byaw % 360 + 360) % 360:F2}° (ArrivalBoards.cs uses 57.558, -108.691, 339.16°)");
        Check(Abs(bx - 57.558f) < .001f && Abs(bz + 108.691f) < .001f && Abs((byaw % 360 + 360) % 360 - 339.16f) < .01f, "ArrivalBoards.cs Nádražní constants are stale");
        Mount("Nádražní (proposed copy)", back, bx, bz, byaw,
              new[] { (61.948f, -120.572f), (60.049f, -115.517f), (58.150f, -110.462f) });
    }

    static void Main()
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        RateIndependence();
        PauseAndAllocation();
        MissedRide();
        Obstruction();
        BothServices();
        Placement();
        if (failures > 0) { Console.WriteLine($"{failures} failures"); Environment.Exit(1); }
        Console.WriteLine("ALL PASS");
    }
}
