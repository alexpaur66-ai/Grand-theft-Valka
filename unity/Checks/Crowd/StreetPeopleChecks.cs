using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// People sleeping rough, begging and drifting around Anděl: where they are
// placed, the live switch, their poses, giving way, and that switching them
// off leaves the rest of the crowd exactly as before.
internal static class StreetPeopleChecks
{
    static void Check(bool valid, string message)
    {
        if (!valid) throw new InvalidDataException(message);
    }

    static StreetLife Build(string routes, DistrictGround ground, string track, string returnTrack, bool people) =>
        new StreetLife(routes, ground, track, returnTrack, companionTiers: 2, streetPeople: people) { Density = 2 };

    static IEnumerable<StreetLife.Resident> People(StreetLife street) =>
        street.Residents.Skip(street.StreetPeopleStart);

    static readonly string[] Names = { "", "", "", "", "", "", "sitter", "sleeper", "drifter", "loiterer" };

    internal static void Run(string routes, DistrictGround ground, string track, string returnTrack, FreeDriveMap map,
                             bool dump = false)
    {
        var street = Build(routes, ground, track, returnTrack, true);
        var again = Build(routes, ground, track, returnTrack, true);
        var plain = Build(routes, ground, track, returnTrack, false);
        plain.StreetPeople = true;
        Check(plain.StreetPeopleCount == 0 && !plain.StreetPeople, "A crowd without street people switched them on");
        Check(street.StreetPeopleStart == plain.Residents.Length, "Street people moved an earlier row");
        Check(street.Residents.Take(plain.Residents.Length).Select(r => (r.Start, r.End, r.Style, r.Role))
              .SequenceEqual(plain.Residents.Select(r => (r.Start, r.End, r.Style, r.Role))), "Earlier rows changed");
        Check(People(street).Select(r => (r.Start, r.End, r.Style, r.Role, r.Size, r.Build, r.Pace, r.Phase))
              .SequenceEqual(People(again).Select(r => (r.Start, r.End, r.Style, r.Role, r.Size, r.Build, r.Pace, r.Phase))),
              "Street people are not deterministic");

        var people = People(street).ToArray();
        int[] roles = new int[10];
        foreach (var p in people) roles[p.Role]++;
        if (dump)
            foreach (var p in people)
                Console.WriteLine($"      {Names[p.Role],-8} style {p.Style,2} at {p.Start.X,7:F1} {p.Start.Y,7:F1}" +
                                  (p.Walker ? $" to {p.End.X,7:F1} {p.End.Y,7:F1} at {p.Pace:F2} m/s" : ""));
        Check(people.Length >= 12 && people.Length <= 20, $"Expected 12 to 20 street people, found {people.Length}");
        for (int role = 6; role <= 9; role++) Check(roles[role] >= 2, $"Too few {Names[role]}s: {roles[role]}");

        // Placement: within the Anděl radius, on the pavement, off the tram,
        // clear of district boxes and of every walking line.
        foreach (var p in people)
        {
            Check(Vector2.Distance(p.Start, StreetLife.AndelCentre) <= StreetLife.StreetPeopleRadius, $"{Names[p.Role]} outside Anděl");
            Check(!p.Tote || p.Walker, "A tote on someone sitting or lying");
            if (p.Anchored)
            {
                Check(street.FootprintClear(p.Contact, 0, Wall(ground, p)), $"{Names[p.Role]} at {p.Start} off the pavement or in a box");
                var box = p.Contact;
                foreach (var r in plain.Residents)
                {
                    float gap = r.Walker ? Gap(box, r.Start, r.End) : Gap(box, r.Start, r.Start);
                    Check(gap >= .9f, $"{Names[p.Role]} at {p.Start} within {gap:F2} m of a walking line");
                }
            }
            else
            {
                for (int i = 0; i <= 40; i++)
                {
                    Vector2 q = Vector2.Lerp(p.Start, p.End, i/40f);
                    Check(ground.Sample(q.X, q.Y).Kind == DriveSurfaceKind.Sidewalk, $"{Names[p.Role]} line off the pavement at {q}");
                    foreach (var rail in street.Track) Check(Vector2.Distance(rail, q) >= 2.6f, $"{Names[p.Role]} line by the tram at {q}");
                }
            }
        }
        foreach (var p in people)
        foreach (var q in people)
            if (p != q && p.Anchored && q.Anchored)
                Check(!DriveObstacle.Overlap(p.Contact, q.Contact, .5f), "Two street people share a place");

        // Belongings lie on the ground inside the person's own place.
        int props = 0, triangles = 0;
        foreach (var p in people.Where(p => p.Anchored))
        {
            var model = StreetProps.Build(street, p);
            Check(model.Triangles > 40, $"{Names[p.Role]} at {p.Start} has no belongings");
            props++;
            triangles += model.Triangles;
            foreach (var v in model.Positions)
            {
                Check(float.IsFinite(v.X) && float.IsFinite(v.Y) && float.IsFinite(v.Z), "Belongings are not finite");
                Check(Inside(p.Contact, new Vector2(v.X, v.Z), .02f), $"{Names[p.Role]} at {p.Start} has belongings outside their place at {v}, " +
                      $"{Vector2.Dot(new Vector2(v.X, v.Z) - p.Start, new Vector2(Sin(p.Heading), Cos(p.Heading))):F2} ahead, " +
                      $"{Vector2.Dot(new Vector2(v.X, v.Z) - p.Start, new Vector2(Cos(p.Heading), -Sin(p.Heading))):F2} right, vertex {model.Positions.IndexOf(v)} of {model.Positions.Count}");
                Check(v.Y >= ground.Sample(v.X, v.Z).Height - .01f, $"Belongings sink below the pavement at {v}");
            }
        }

        // Switch: off keeps them dormant and undrawn; on wakes all of them.
        var car = new DriveModel();
        var start = map.Starts[0];
        car.Reset(start.X, start.Z, start.Yaw);
        street.Reset(car);
        Check(street.StreetPeopleAwake == 0 && people.All(p => p.Dormant && !p.Visible), "Street people awake while switched off");
        Check(Enumerable.Range(street.StreetPeopleStart, people.Length).All(i => street.Boxes[i].HalfWidth == 0), "A dormant box blocks");
        street.StreetPeople = true;
        street.Step(car, 1f/30);
        Check(street.StreetPeopleAwake == people.Length && people.All(p => !p.Dormant), "Street people did not wake");
        Check(people.Count(p => p.Visible) >= people.Length*2/3, "Most street people should be in view from Anděl");
        street.StreetPeople = false;
        street.Step(car, 1f/30);
        Check(people.All(p => p.Dormant && !p.Visible) && street.StreetPeopleAwake == 0, "Street people stayed after switching off");

        // Switched off, the crowd is bit for bit the crowd without them,
        // with a car sweeping past each start to stir up give-way.
        var off = Build(routes, ground, track, returnTrack, true);
        string drift = Compare(plain, off, map, false);
        Check(drift == null, drift ?? "");

        // Switched on: poses over a minute, and nobody else steps on them.
        street.StreetPeople = true;
        var pose = new Stride();
        float lowestFoot = float.MaxValue, lowestHip = float.MaxValue, lowestSleeper = float.MaxValue, kneeRise = float.MaxValue;
        float worstOutside = 0, deepestNod = 0, standing = 0, moving = 0;
        int samples = 0, trespass = 0;
        car.Reset(StreetLife.AndelCentre.X, StreetLife.AndelCentre.Y + 400, 0);
        street.Reset(car);
        var observerBox = default(DriveObstacle);
        for (int frame = 0; frame < 60*30; frame++)
        {
            // An invisible pedestrian observer keeps everyone within range.
            street.Step(car, 1f/30, observerBox, StreetLife.AndelCentre);
            if (frame % 5 != 0) continue;
            foreach (var p in people)
            {
                if (!p.Visible) continue;
                pose.Solve(street, p);
                foreach (var joint in pose.Joints)
                {
                    var w = pose.World(joint.Point);
                    Check(float.IsFinite(w.X) && float.IsFinite(w.Y) && float.IsFinite(w.Z), $"{Names[p.Role]} pose is not finite");
                }
                float ground0 = ground.Sample(p.Position.X, p.Position.Y).Height;
                if (p.Sleeping)
                {
                    var box = p.Contact;
                    foreach (var joint in pose.Joints)
                    {
                        var w = pose.World(joint.Point);
                        lowestSleeper = Min(lowestSleeper, w.Y - ground0 - p.SeatHeight);
                        Vector2 d = new Vector2(w.X - box.X, w.Z - box.Z);
                        worstOutside = Max(worstOutside, Max(Abs(d.X*box.C - d.Y*box.S) - box.HalfWidth,
                                                             Abs(d.X*box.S + d.Y*box.C) - box.HalfLength));
                    }
                }
                else
                {
                    for (int side = 0; side < 2; side++)
                    {
                        var ankle = pose.World(pose.Joints[11+6*side].Point);
                        var hip = pose.World(pose.Joints[9+6*side].Point);
                        var knee = pose.World(pose.Joints[10+6*side].Point);
                        float under = ground.Sample(ankle.X, ankle.Z).Height;
                        lowestFoot = Min(lowestFoot, ankle.Y - under);
                        lowestHip = Min(lowestHip, hip.Y - ground0);
                        if (p.Role == 6) kneeRise = Min(kneeRise, knee.Y - hip.Y);
                    }
                }
                if (p.Walker)
                {
                    deepestNod = Max(deepestNod, p.Nod);
                    if (p.Walk < .1f) standing++;
                    else moving++;
                }
                samples++;
            }
            foreach (var r in street.Residents.Take(street.StreetPeopleStart))
            {
                if (!r.Visible || r.Seated) continue;
                foreach (var p in people)
                    if (p.Anchored && p.Visible && Inside(p.Contact, r.Position, -.05f)) trespass++;
            }
        }
        if (dump)
            foreach (var p in people.Where(p => p.Anchored).GroupBy(p => p.Role).Select(g => g.First()))
            {
                pose.Solve(street, p);
                float g0 = ground.Sample(p.Position.X, p.Position.Y).Height;
                var fwd = new Vector3(Sin(p.Facing), 0, Cos(p.Facing));
                string[] names = { "spine","head","lid","jaw","pelvis","bag","lShoulder","lElbow","lWrist","lHip","lKnee","lAnkle",
                                   "rShoulder","rElbow","rWrist","rHip","rKnee","rAnkle","lHand","rHand" };
                Console.WriteLine($"      {Names[p.Role]} joints (up, forward, right of position):");
                var right = new Vector3(fwd.Z, 0, -fwd.X);
                for (int j = 0; j < pose.Joints.Length; j++)
                {
                    var w = pose.World(pose.Joints[j].Point) - new Vector3(p.Position.X, g0, p.Position.Y);
                    Console.WriteLine($"        {names[j],-10} {w.Y,6:F2} {Vector3.Dot(w, fwd),6:F2} {Vector3.Dot(w, right),6:F2}");
                }
            }
        if (dump)
            Console.WriteLine($"      lowest ankle {lowestFoot:F3} m, hip {lowestHip:F3} m, sitter knees {kneeRise:F3} m above hips, " +
                              $"sleeper {lowestSleeper:F3} m above the bag and {worstOutside:F3} m outside the box");
        Check(lowestFoot > .05f, $"A street person's ankle is {lowestFoot:F3} m above the ground");
        Check(lowestHip > .12f, $"A hip sinks to {lowestHip:F3} m");
        Check(kneeRise > .15f, $"Sitter knees only {kneeRise:F3} m above the hips");
        Check(lowestSleeper >= Stride.ReclineClearance - .001f, $"A sleeper sinks to {lowestSleeper:F3} m");
        Check(worstOutside < .25f, $"A sleeper reaches {worstOutside:F3} m outside their place");
        Check(deepestNod > .9f, "No drifter nodded off in a minute");
        Check(standing > .3f*(standing+moving) && moving > .15f*(standing+moving),
              $"Drifters should mostly stand and sometimes walk: {standing} still, {moving} moving");
        Check(trespass == 0, $"Walkers stepped into a street person's place {trespass} times");

        // Moving street people step aside from an oncoming car like anyone.
        int yielded = 0, walkers = 0;
        foreach (var p in people.Where(p => p.Walker))
        {
            walkers++;
            street.Reset(car);
            for (int i = 0; i < 30; i++) street.Step(car, 1f/30, default, p.Position);
            Vector2 at = p.Position, along = Vector2.Normalize(p.End - p.Start);
            Vector2 from = at - along*9;
            bool gave = false;
            for (int i = 0; i < 45 && !gave; i++)
            {
                Vector2 c = from + along*(4f*i/30);
                var v = new StreetLife.Vehicle(c.X, c.Y, Atan2(along.X, along.Y)*180/PI, 4);
                street.Step(v, 1f/30, default, at);
                gave |= p.Yielding;
            }
            if (gave) yielded++;
        }
        Check(yielded == walkers, $"Only {yielded} of {walkers} street walkers gave way to a car");

        Console.WriteLine($"PASS  {people.Length} street people round Anděl ({roles[6]} sitting, {roles[7]} sleeping, {roles[8]} drifting, " +
                          $"{roles[9]} loitering); off is bit-identical, on-switch, poses over 60 s, {yielded} give way; " +
                          $"{props} sets of belongings, {triangles} triangles");
    }

    static int Wall(DistrictGround ground, StreetLife.Resident p)
    {
        // The wall behind a seated or sleeping person is the nearest thin box.
        int best = -1;
        float bestD = 1.2f;
        for (int i = 0; i < ground.Obstacles.Length; i++)
        {
            var o = ground.Obstacles[i];
            if (o.HalfWidth > .3f || o.HalfLength < 1.6f) continue;
            Vector2 d = p.Start - new Vector2(o.X, o.Z);
            float across = Abs(d.X*o.C - d.Y*o.S) - o.HalfWidth, along = Abs(d.X*o.S + d.Y*o.C) - o.HalfLength;
            if (along < 0 && across < bestD) { bestD = across; best = i; }
        }
        return best;
    }

    static bool Inside(in DriveObstacle box, Vector2 p, float pad)
    {
        Vector2 d = p - new Vector2(box.X, box.Z);
        return Abs(d.X*box.C - d.Y*box.S) < box.HalfWidth + pad && Abs(d.X*box.S + d.Y*box.C) < box.HalfLength + pad;
    }

    static float Gap(in DriveObstacle box, Vector2 a, Vector2 b)
    {
        float best = float.MaxValue;
        int n = Math.Max(1, (int)Ceiling(Vector2.Distance(a, b)/.1f));
        for (int i = 0; i <= n; i++)
        {
            Vector2 d = Vector2.Lerp(a, b, i/(float)n) - new Vector2(box.X, box.Z);
            float x = Max(0, Abs(d.X*box.C - d.Y*box.S) - box.HalfWidth), z = Max(0, Abs(d.X*box.S + d.Y*box.C) - box.HalfLength);
            best = Min(best, Sqrt(x*x + z*z));
        }
        return best;
    }

    static string Compare(StreetLife a, StreetLife b, FreeDriveMap map, bool _)
    {
        var car = new DriveModel();
        foreach (var place in map.Starts)
        {
            car.Reset(place.X, place.Z, place.Yaw);
            a.Reset(car);
            b.Reset(car);
            for (int frame = 0; frame < 20*30; frame++)
            {
                float t = frame/30f;
                var v = new StreetLife.Vehicle(place.X + Sin(place.Yaw*PI/180)*(6*t-30), place.Z + Cos(place.Yaw*PI/180)*(6*t-30),
                    place.Yaw, 6);
                a.Step(v, 1f/30);
                b.Step(v, 1f/30);
                for (int i = 0; i < a.Residents.Length; i++)
                {
                    var p = a.Residents[i];
                    var q = b.Residents[i];
                    if (p.Position != q.Position || p.Facing != q.Facing || p.Walk != q.Walk || p.Beat != q.Beat ||
                        p.Visible != q.Visible || p.Yielding != q.Yielding || a.Boxes[i].X != b.Boxes[i].X)
                        return $"Resident {i} differs with street people switched off at {t:F2} s from {place.Name}";
                }
                if (a.AwakeCount != b.AwakeCount) return "Awake count differs with street people switched off";
            }
        }
        return null;
    }
}
