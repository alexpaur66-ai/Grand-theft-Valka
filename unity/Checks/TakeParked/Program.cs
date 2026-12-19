using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

// Packet 5: take any parked car. Production DriveModel, WalkModel,
// DistrictGround, MeshPack and the TakeParked logic are compiled unchanged.
// Unity-only parts (the runner, prompts, the drawn shell of a left car and
// the mesh rebuild) need the Windows player check.
static class TakeParkedCheck
{
    static string Data(string file) => Path.Combine(AppContext.BaseDirectory, file);
    static readonly List<string> Failures = new List<string>();
    const float Dt = 1f / 120;

    static void Expect(bool ok, string what)
    {
        Console.WriteLine((ok ? "  ok    " : "  FAIL  ") + what);
        if (!ok) Failures.Add(what);
    }

    static int Main()
    {
        CultureInfo.DefaultThreadCurrentCulture = CultureInfo.InvariantCulture;
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        var ground = new DistrictGround(File.ReadAllBytes(Data("Ground.bytes")));
        var json = JsonSerializer.Deserialize<float[][]>(File.ReadAllText(Data("fleet-collisions.json")));
        var fleet = new TakeParkedFleet(ground.Obstacles);

        Console.WriteLine("Recognising the parked cars");
        Expect(fleet.Parked.Count == json.Length, $"{fleet.Parked.Count} parked cars found in Ground.bytes, {json.Length} in fleet-collisions.json");
        int matched = json.Count(r => fleet.Parked.Any(s => Abs(s.Box.X - r[0]) < .002f && Abs(s.Box.Z - r[1]) < .002f));
        Expect(matched == json.Length, $"every fleet-collisions row is a recognised car ({matched}/{json.Length})");
        var counts = fleet.Parked.GroupBy(s => s.Style).ToDictionary(g => g.Key, g => g.Count());
        Console.WriteLine("        " + string.Join(", ", counts.OrderBy(k => k.Key).Select(k => $"{ParkedBodies.Name(k.Key)} {k.Value}")));
        Expect(counts.GetValueOrDefault(ParkedStyle.Hatch) == 33 && counts.GetValueOrDefault(ParkedStyle.Saloon) == 14 &&
               counts.GetValueOrDefault(ParkedStyle.Estate) == 10 && counts.GetValueOrDefault(ParkedStyle.Crossover) == 10 &&
               counts.GetValueOrDefault(ParkedStyle.Delivery) == 5, "body counts match Tools/Fleet/README.md (33/14/10/10/5)");

        Console.WriteLine("Splitting the shared parked-car mesh by car");
        CheckMask(fleet);

        Console.WriteLine("Every parked car can be taken where it stands");
        CheckAllFit(ground);

        Console.WriteLine("Walk index patch");
        Expect(WalkIndexPatch.Available, "WalkModel still keeps its private obstacle index in the shape the patch expects");

        Console.WriteLine("Taking three cars: flat street, hill, south court");
        Scenario(ground);

        Console.WriteLine();
        if (Failures.Count == 0) { Console.WriteLine("TakeParked: all checks passed."); return 0; }
        Console.WriteLine($"TakeParked: {Failures.Count} failed.");
        foreach (var f in Failures) Console.WriteLine("  " + f);
        return 1;
    }

    static void CheckMask(TakeParkedFleet fleet)
    {
        var cars = fleet.Parked.Select(s => s.Box).ToList();
        int triangles = 0, orphans = 0, doubles = 0;
        float overhang = 0;
        var owned = new int[cars.Count];
        MeshPack.Read(File.ReadAllBytes(Data("Parked.bytes")),
            text => JsonSerializer.Deserialize<MeshPack.Manifest>(text, new JsonSerializerOptions { IncludeFields = true }),
            g =>
            {
                var owners = ParkedMask.Owners(g.Positions, g.Indices, cars);
                for (int t = 0; t < owners.Length; t++)
                {
                    triangles++;
                    if (owners[t] < 0) { orphans++; continue; }
                    owned[owners[t]]++;
                    int a = 3 * g.Indices[3 * t], b = 3 * g.Indices[3 * t + 1], c = 3 * g.Indices[3 * t + 2];
                    float x = (g.Positions[a] + g.Positions[b] + g.Positions[c]) / 3;
                    float z = (g.Positions[a + 2] + g.Positions[b + 2] + g.Positions[c + 2]) / 3;
                    int inside = 0;
                    foreach (var box in cars)
                    {
                        float dx = x - box.X, dz = z - box.Z;
                        float across = Abs(dx * box.C - dz * box.S) - box.HalfWidth;
                        float along = Abs(dx * box.S + dz * box.C) - box.HalfLength;
                        if (across <= ParkedMask.Margin && along <= ParkedMask.Margin) inside++;
                    }
                    if (inside > 1) doubles++;
                    var own = cars[owners[t]];
                    float ox = x - own.X, oz = z - own.Z;
                    overhang = Max(overhang, Max(Abs(ox * own.C - oz * own.S) - own.HalfWidth,
                                                 Abs(ox * own.S + oz * own.C) - own.HalfLength));
                }
                // Hiding one car keeps every other triangle.
                var keep = new int[g.Indices.Length];
                int kept = ParkedMask.Keep(g.Indices, owners, o => o == 0, keep);
                int expected = 3 * owners.Count(o => o != 0);
                if (kept != expected) doubles += 1000000;
            });
        Console.WriteLine($"        {triangles} triangles, largest centroid overhang past the envelope (per axis) {overhang:F3} m, margin {ParkedMask.Margin} m");
        Expect(orphans == 0, $"every triangle belongs to a car ({orphans} without one)");
        Expect(doubles == 0, $"no triangle sits inside two grown envelopes ({doubles})");
        Expect(owned.All(n => n > 0), $"every car owns triangles (fewest {owned.Min()})");
    }

    static float Grade(DistrictGround ground, in DriveObstacle b)
    {
        float fx = b.S * 1.5f, fz = b.C * 1.5f;
        return Abs(ground.Sample(b.X + fx, b.Z + fz).Height - ground.Sample(b.X - fx, b.Z - fz).Height) / 3;
    }

    static void CheckAllFit(DistrictGround ground)
    {
        int blocked = 0, moved = 0, refused = 0;
        float worstDrift = 0;
        var fleet = new TakeParkedFleet((DriveObstacle[])ground.Obstacles.Clone());
        foreach (var slot in fleet.Parked.ToArray())
        {
            var local = new TakeParkedFleet((DriveObstacle[])ground.Obstacles.Clone());
            var mine = local.Parked[slot.Serial];
            local.Take(mine);
            var obstacles = local.Obstacles();
            var car = SpawnAt(ground, obstacles, mine, out bool switched);
            if (!switched) refused++;
            if (!TakeParkedFleet.Fits(car.ContactBox, obstacles)) blocked++;
            var start = new Vector2(car.X, car.Z);
            for (int i = 0; i < 120; i++) car.Step(Dt, 0, 0, 0, false);
            float drift = Vector2.Distance(start, new Vector2(car.X, car.Z));
            worstDrift = Max(worstDrift, drift);
            if (drift > .02f || car.TouchedObstacle) moved++;
        }
        Expect(refused == 0, $"the drivable body for every style switches in place ({refused} refused)");
        Expect(blocked == 0, $"no taken car overlaps a remaining obstacle ({blocked} of {fleet.Parked.Count})");
        Expect(moved == 0, $"no taken car is shoved or touches anything at rest (worst drift {worstDrift * 100:F2} cm over 1 s)");
    }

    static DriveModel SpawnAt(DistrictGround ground, DriveObstacle[] obstacles, TakeParkedFleet.Slot slot, out bool switched,
                              DriveModel car = null)
    {
        car ??= new DriveModel();
        car.SetEnvironment(ground.Sample);
        car.SetObstacles(obstacles);
        var b = slot.Box;
        car.Reset(b.X, b.Z, Atan2(b.S, b.C) * 180 / PI);
        switched = car.Body == slot.Body || car.TrySwitchVehicle(slot.Body);
        return car;
    }

    static void Scenario(DistrictGround ground)
    {
        var obstacles = (DriveObstacle[])ground.Obstacles.Clone();
        var fleet = new TakeParkedFleet(obstacles);
        var map = new FreeDriveMap(File.ReadAllText(Data("Route.csv")));
        var walk = new WalkModel(ground, null, null, File.ReadAllText(Data("WalkSteps.csv")));
        var car = new DriveModel();
        car.SetEnvironment(ground.Sample);
        car.SetObstacles(fleet.Obstacles());
        var start = map.Starts[0];
        car.Reset(start.X, start.Z, start.Yaw);
        for (int i = 0; i < 60; i++) car.Step(Dt, 0, 0, 0, false);

        // Flat: the street car (not the court or hill picks) with the least grade; hill: Na Konvářce (picks.csv
        // first row, 4.391, -1863.765); court: Ženské domovy bay SC01.
        var flat = fleet.Parked.Where(s => s.Serial < 62).OrderBy(s => Grade(ground, s.Box)).First();
        var hill = fleet.Parked.OrderBy(s => Abs(s.Box.X - 4.391f) + Abs(s.Box.Z + 1863.765f)).First();
        var court = fleet.Parked.OrderBy(s => Abs(s.Box.X + 55.587f) + Abs(s.Box.Z + 406.553f)).First();
        TakeParkedFleet.Slot previousLeft = null;
        foreach (var (label, slot) in new[] { ("flat", flat), ("hill", hill), ("court", court) })
        {
            var b = slot.Box;
            Console.WriteLine($"   {label}: parked {ParkedBodies.Name(slot.Style)} at {b.X:F1}, {b.Z:F1}, grade {Grade(ground, b) * 100:F1} %");
            // Walk up beside it. Try both sides and both ends.
            Vector2 centre = new Vector2(b.X, b.Z), right = new Vector2(b.C, -b.S), forward = new Vector2(b.S, b.C);
            Vector2 spot = default;
            foreach (var offset in new[] { right * (b.HalfWidth + .55f), -right * (b.HalfWidth + .55f),
                                           forward * (b.HalfLength + .55f), -forward * (b.HalfLength + .55f) })
            {
                spot = centre + offset;
                walk.Arrive(car, spot, 0);
                if (fleet.Nearest(walk.X, walk.Z) == slot) break;
            }
            Expect(fleet.Nearest(walk.X, walk.Z) == slot, $"{label}: the car is offered within {TakeParkedFleet.Reach} m");

            // Stepping away during the break-in cancels it.
            fleet.Begin(slot);
            fleet.Advance(1, slot);
            fleet.Advance(Dt, null);
            Expect(fleet.Target == null, $"{label}: walking away cancels the break-in");

            fleet.Begin(slot);
            TakeParkedFleet.Slot open = null;
            int ticks = 0;
            while (open == null && ticks < 1000) { open = fleet.Advance(Dt, fleet.Nearest(walk.X, walk.Z)); ticks++; }
            Expect(open == slot && Abs(ticks * Dt - TakeParkedFleet.BreakInSeconds) < .02f,
                   $"{label}: unlocks after {ticks * Dt:F2} s");

            // The game: leave the current car, clear the parked box, sit in.
            var leftBox = car.ContactBox;
            fleet.Take(slot);
            var left = fleet.Leave(leftBox, car.Body, 1, null);
            int removed = WalkIndexPatch.Remove(walk, b);
            WalkIndexPatch.Add(walk, leftBox);
            Expect(removed > 0, $"{label}: the parked box leaves the walking index ({removed} cells)");
            Expect(obstacles[slot.Index].HalfWidth == 0, $"{label}: the parked box is cleared from the ground obstacles");
            walk.Reset();
            SpawnAt(ground, fleet.Obstacles(), slot, out bool switched, car);
            Expect(switched && car.Body == slot.Body, $"{label}: drives as the {car.Body}");
            Expect(TakeParkedFleet.Fits(car.ContactBox, fleet.Obstacles()), $"{label}: no overlap with any remaining box, old or new");
            Expect(DriveObstacle.Overlap(car.ContactBox, in b, 0), $"{label}: sits on the old parked spot");
            Expect(!TakeParkedFleet.Fits(leftBox, fleet.Obstacles()) || leftBox.HalfWidth == 0, $"{label}: the car left behind is solid to driving");

            // Settle for two seconds with no input: nothing pushes it.
            var at = new Vector2(car.X, car.Z);
            for (int i = 0; i < 240; i++) car.Step(Dt, 0, 0, 0, false);
            Expect(Vector2.Distance(at, new Vector2(car.X, car.Z)) < .02f && !car.TouchedObstacle,
                   $"{label}: rests on its tyres without being pushed");

            // Return to the car still works: get out, walk along it, come back, get in.
            Expect(walk.TryExit(car), $"{label}: get out");
            var exit = new Vector2(walk.X, walk.Z);
            for (int i = 0; i < 120; i++) walk.Step(Dt, 1, 0, false, 0, 0);
            float away = Vector2.Distance(exit, new Vector2(walk.X, walk.Z));
            for (int i = 0; i < 120; i++) walk.Step(Dt, -1, 0, false, 0, 0);
            Expect(walk.CanEnter && walk.TryEnter(), $"{label}: walk {away:F1} m along the car and back, get in again");
            previousLeft = left;
        }

        // The last car left behind can be taken back without a break-in.
        var back = previousLeft;
        var bb = back.Box;
        Vector2 side = new Vector2(bb.X, bb.Z) + new Vector2(bb.C, -bb.S) * (bb.HalfWidth + .5f);
        walk.Arrive(car, side, 0);
        if (fleet.Nearest(walk.X, walk.Z) != back)
            walk.Arrive(car, new Vector2(bb.X, bb.Z) - new Vector2(bb.C, -bb.S) * (bb.HalfWidth + .5f), 0);
        Expect(fleet.Nearest(walk.X, walk.Z) == back && back.Left, "a car you left is offered back");
        // Its box stops the walker short of its centre.
        var probe = new Vector2(walk.X, walk.Z);
        var toward = Vector2.Normalize(new Vector2(bb.X, bb.Z) - probe);
        float yaw = Atan2(toward.X, toward.Y) * 180 / PI;
        walk.Arrive(car, probe, yaw);
        for (int i = 0; i < 240; i++) walk.Step(Dt, 1, 0, false, 0, 0);
        Expect(TakeParkedFleet.Gap(in bb, walk.X, walk.Z) > .1f, $"the left car is solid on foot (stopped {TakeParkedFleet.Gap(in bb, walk.X, walk.Z):F2} m from its side)");
        fleet.Take(back);
        Expect(fleet.Left.Count == 2 && !fleet.Left.Contains(back), "taking it back removes it from the left cars");
        walk.Reset();
    }
}
