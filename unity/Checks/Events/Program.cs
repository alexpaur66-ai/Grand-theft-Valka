using System;
using System.Collections.Generic;
using System.IO;
using static System.MathF;

namespace PragueDrive
{
    // Little street events without Unity: the rules, the five scripts, the
    // placement on the production route and ground bake, and a two-hour
    // simulated drive through the director. Every number under test is a
    // game design value (StreetEventRules).
    static class P
    {
        static int fails;

        static void Check(bool ok, string what)
        {
            Console.WriteLine($"{(ok ? "PASS" : "FAIL")}  {what}");
            if (!ok) fails++;
        }

        static string Read(string name) => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, name));

        static readonly StreetEventKind[] Kinds = (StreetEventKind[])Enum.GetValues(typeof(StreetEventKind));

        static void Main()
        {
            var map = new FreeDriveMap(Read("Route.csv"));
            var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
            Rules();
            Scripts(map);
            Placement(map, ground);
            Drive(map, ground);
            Switches(map, ground);
            Console.WriteLine(fails == 0 ? "ALL PASS" : $"{fails} FAILED");
            Environment.Exit(fails);
        }

        static void Rules()
        {
            Check(StreetEventRules.OffAxis(0, 0, 0, 0, 10) < .01f && Abs(StreetEventRules.OffAxis(0, 0, 0, 10, 0) - 90) < .01f &&
                  Abs(StreetEventRules.OffAxis(0, 0, 350, 0, 10) - 10) < .01f && Abs(StreetEventRules.OffAxis(0, 0, 0, 0, -10) - 180) < .01f,
                  "off-axis angle: ahead 0, right 90, wraps at north, behind 180");
            Check(!StreetEventRules.Hidden(0, 0, 0, 60, 0, 100) && StreetEventRules.Hidden(0, 0, 0, 60, 0, -100) &&
                  StreetEventRules.Hidden(0, 0, 0, 60, 100, 20) && !StreetEventRules.Hidden(0, 0, 0, 60, 40, 100),
                  "a spot straight ahead is in sight; behind or well to the side is out of sight");
            Check(StreetEventRules.Hidden(0, 0, 0, 60, 0, StreetEventRules.FarClear + 1) &&
                  !StreetEventRules.Hidden(0, 0, 0, 60, 0, StreetEventRules.FarClear - 1),
                  "straight ahead counts as out of sight only from 170 m");
            Check(StreetEventRules.Vanishable(0, 0, 0, 60, 0, 130) && !StreetEventRules.Vanishable(0, 0, 0, 60, 0, 100) &&
                  StreetEventRules.Vanishable(0, 0, 0, 60, 0, -20),
                  "a finished event may vanish behind the camera or from 120 m, not in plain view");
            bool ok = true;
            foreach (var kind in Kinds)
                ok &= StreetEventRules.Duration(kind) > 20 && StreetEventRules.Duration(kind) < StreetEventRules.MaxAlive &&
                      StreetEventRules.Weight(kind) > 0 && StreetEventRules.Name(kind).Length > 0;
            Check(ok, "every kind runs between 20 s and the 90 s ceiling and has a name and a weight");
            Check(StreetEventRules.Cap == 1 && StreetEventRules.IntervalMin >= 120 && StreetEventRules.IntervalMax <= 360 &&
                  StreetEventRules.MinDistance > 30,
                  "design numbers: one active event, one every 2.5 to 5 minutes, at least 45 m away");
        }

        static StreetEvent Make(FreeDriveMap map, StreetEventKind kind, float side, float dir, int seed)
        {
            float station = 1000;
            var at = map.At(station);
            var spot = new StreetEventSpot(kind, station, side, 4.5f, 4.5f, dir, kind == StreetEventKind.Busker ? 3f : 1.5f, at.X, at.Z);
            return new StreetEvent(spot, map, seed);
        }

        // Scripts on a synthetic spot (4.5 m to the kerb, 4.5 m of pavement), both sides, both directions.
        static void Scripts(FreeDriveMap map)
        {
            var poses = new List<ActorPose>();
            foreach (var kind in Kinds)
            {
                bool ids = true, finite = true, startsClean = true, onTime = true;
                float roadSeconds = 0, maxRoadRun = 0, run = 0;
                int most = 0;
                for (int variant = 0; variant < 8; variant++)
                {
                    var ev = Make(map, kind, kind == StreetEventKind.VanUnloading || kind == StreetEventKind.ParkingSwap ? 1 : (variant & 1) == 0 ? 1 : -1,
                                  (variant & 2) == 0 ? 1 : -1, variant * 977 + 13);
                    onTime &= Abs(ev.Duration - StreetEventRules.Duration(kind)) < .001f;
                    run = 0;
                    float seconds = 0;
                    for (float t = 0; t <= ev.Duration + .001f; t += .25f)
                    {
                        ev.Fill(t, poses);
                        most = Math.Max(most, poses.Count);
                        var seen = new HashSet<int>();
                        bool vehicle = false;
                        foreach (var pose in poses)
                        {
                            ids &= pose.Id > 0 && seen.Add(pose.Id);
                            finite &= float.IsFinite(pose.X) && float.IsFinite(pose.Z) && float.IsFinite(pose.Yaw) && float.IsFinite(pose.Lift) &&
                                      float.IsFinite(pose.Phase) && float.IsFinite(pose.Travel) && Abs(pose.Lift) < 3 && pose.Link >= 0;
                            vehicle |= pose.IsVehicle;
                        }
                        if (vehicle) { seconds += .25f; run += .25f; maxRoadRun = Max(maxRoadRun, run); }
                        else run = 0;
                        if (t == 0) startsClean &= poses.Count > 0;
                    }
                    roadSeconds = Max(roadSeconds, seconds);
                }
                Check(ids && finite && startsClean && onTime && most >= 2,
                      $"{kind}: stable ids, finite poses, never more than {most} actors, script length matches the rules");
                Check(roadSeconds <= StreetEventRules.RoadLimit,
                      $"{kind}: a vehicle is in the carriageway for at most {roadSeconds:0.#} s (limit {StreetEventRules.RoadLimit:0} s)");
            }
            var van = Make(map, StreetEventKind.VanUnloading, 1, 1, 5);
            van.Fill(10, poses);
            Check(poses.Exists(p => p.Kind == ActorKind.Van && p.Hazard) && poses.Exists(p => p.Kind == ActorKind.Person && p.Pose == PersonPose.Carry) &&
                  poses.Exists(p => p.Kind == ActorKind.Parcel),
                  "van unloading, 10 s in: hazards flash and the courier carries a parcel");
            van.Fill(StreetEventRules.Duration(StreetEventKind.VanUnloading), poses);
            Check(!poses.Exists(p => p.IsVehicle) && poses.FindAll(p => p.Kind == ActorKind.Parcel).Count == 3,
                  "van unloading, at the end: the van has gone and three parcels are on the doorstep");
            var swap = Make(map, StreetEventKind.ParkingSwap, 1, 1, 6);
            swap.Fill(0, poses);
            float slotX = poses.Find(p => p.Id == 1).X, slotZ = poses.Find(p => p.Id == 1).Z;
            swap.Fill(StreetEventRules.Duration(StreetEventKind.ParkingSwap), poses);
            var rest = poses.Find(p => p.Id == 2);
            Check(poses.Count == 1 && Abs(rest.X - slotX) < .05f && Abs(rest.Z - slotZ) < .05f && rest.Signal == 0,
                  "parking swap: the first car's space ends up with the second car, indicator off");
            var bags = Make(map, StreetEventKind.DroppedBags, 1, 1, 7);
            bags.Fill(13, poses);
            Check(poses.Exists(p => p.Kind == ActorKind.Person && p.Pose == PersonPose.Bend) && poses.FindAll(p => p.Kind == ActorKind.Orange).Count == 3,
                  "dropped bags, 13 s in: the shopper bends over and oranges lie about");
            bags.Fill(StreetEventRules.Duration(StreetEventKind.DroppedBags), poses);
            Check(!poses.Exists(p => p.Kind == ActorKind.Orange) && poses.FindAll(p => p.Kind == ActorKind.Bag && p.Lift > .3f).Count == 2,
                  "dropped bags, at the end: every orange is picked up and both bags are in hand");
        }

        // Production route and ground: how many stations take each event, and what the picks look like.
        static void Placement(FreeDriveMap map, DistrictGround ground)
        {
            int kerbs = 0, stations = 0;
            var fits = new int[Kinds.Length];
            for (float s = StreetEventRules.EdgeMargin; s < map.Length - StreetEventRules.EdgeMargin; s += 4)
            {
                stations++;
                bool any = false;
                for (int side = 0; side < 2; side++)
                {
                    float sign = side == 0 ? 1 : -1;
                    if (!StreetEventSpots.TryKerb(map, ground, s, sign, out float kerb, out float depth)) continue;
                    any = true;
                    var at = map.At(s);
                    foreach (var kind in Kinds)
                    {
                        if ((kind == StreetEventKind.VanUnloading || kind == StreetEventKind.ParkingSwap) && sign < 0) continue;
                        if (!StreetEventSpots.Roomy(kind, kerb, depth) || !StreetEventSpots.Lane(kind, depth, out float lo, out float hi)) continue;
                        bool fit = false;
                        for (int lane = 0; lane < 3 && !fit; lane++)
                        {
                            var spot = new StreetEventSpot(kind, s, sign, kerb, depth, 1, lo + (hi - lo) * lane / 2, at.X, at.Z);
                            fit = StreetEventSpots.Validate(new StreetEvent(spot, map, 3), ground);
                        }
                        if (fit) fits[(int)kind]++;
                    }
                }
                if (any) kerbs++;
            }
            Console.WriteLine($"      {stations} stations every 4 m, {kerbs} with a measurable kerb");
            foreach (var kind in Kinds) Console.WriteLine($"      {kind}: {fits[(int)kind]} stations fit (right side for vehicles, both sides otherwise)");
            Check(kerbs > stations / 4, "the ground bake gives a measurable kerb at more than a quarter of the stations");
            bool each = true;
            foreach (var kind in Kinds) each &= fits[(int)kind] >= 3;
            Check(each, "each of the five events fits at three or more places on the route, played through on the ground bake");
        }

        // Two hours of game time at 10 Hz: the player drives from Anděl to the end of the route and back at 12 m/s
        // while the camera looks around. Every rule is checked at the moment it matters.
        static void Drive(FreeDriveMap map, DistrictGround ground)
        {
            var director = new StreetEventDirector(map, ground, 20261219);
            var rng = new Random(77);
            float station = 40, speed = 12, camOffset = 0, camTimer = 0, now = 0, lastEnd = -1;
            bool outbound = true, normalGap = true, hiddenOk = true, distanceOk = true, spacingOk = true, singleOk = true, cleanOk = true,
                 lengthOk = true, spotsOk = true;
            float shortestGap = float.MaxValue;
            var starts = new List<(float X, float Z)>();
            float startedAt = 0, spotX = 0, spotZ = 0;
            StreetEventKind kindNow = default;
            for (int step = 0; step < 72000; step++)
            {
                now += .1f;
                station += (outbound ? speed : -speed) * .1f;
                if (station > map.Length - 40) outbound = false;
                if (station < 40) outbound = true;
                camTimer -= .1f;
                if (camTimer <= 0) { camOffset = (float)(rng.NextDouble() * 360 - 180); camTimer = 4 + (float)rng.NextDouble() * 6; }
                var here = map.At(station, !outbound);
                float camYaw = here.Yaw + (rng.Next(3) == 0 ? camOffset : 0);
                var view = new EventView(here.X, here.Z, here.X, here.Z, camYaw, 50);
                bool wasActive = director.Current != null;
                var outcome = director.Step(.1f, true, view);
                if (outcome == StreetEventDirector.Outcome.Started)
                {
                    singleOk &= !wasActive;
                    var spot = director.Current.Spot;
                    float gap = Sqrt((spot.X - here.X) * (spot.X - here.X) + (spot.Z - here.Z) * (spot.Z - here.Z));
                    distanceOk &= gap >= StreetEventRules.MinDistance - .5f && gap <= StreetEventRules.MaxDistance + 6;
                    var at = map.At(spot.Station);
                    hiddenOk &= StreetEventRules.Hidden(here.X, here.Z, camYaw, 50, at.X, at.Z);
                    foreach (var other in starts.GetRange(Math.Max(0, starts.Count - StreetEventRules.SpacingMemory), Math.Min(starts.Count, StreetEventRules.SpacingMemory)))
                        spacingOk &= Sqrt((other.X - at.X) * (other.X - at.X) + (other.Z - at.Z) * (other.Z - at.Z)) >= StreetEventRules.MinSpacing - 1;
                    starts.Add((at.X, at.Z));
                    if (lastEnd >= 0) { shortestGap = Min(shortestGap, now - lastEnd); normalGap &= now - lastEnd >= StreetEventRules.IntervalMin - .2f; }
                    spotsOk &= director.Actors.Count > 0;
                    startedAt = now;
                    spotX = spot.X; spotZ = spot.Z;
                    kindNow = director.Current.Kind;
                }
                else if (outcome == StreetEventDirector.Outcome.Ended)
                {
                    lastEnd = now;
                    cleanOk &= director.Current == null && director.Actors.Count == 0;
                    float length = now - startedAt;
                    // An event the player drove away from may end early, once they are more than 350 m off.
                    bool left = Sqrt((spotX - here.X) * (spotX - here.X) + (spotZ - here.Z) * (spotZ - here.Z)) > StreetEventRules.GoneDistance;
                    lengthOk &= (left || length >= StreetEventRules.Duration(kindNow) - .2f) && length <= StreetEventRules.MaxAlive + .2f;
                }
                singleOk &= (director.Current != null) == (director.Actors.Count > 0);
            }
            Console.WriteLine($"      {director.Started} events in two hours; by kind: " + string.Join(", ", Array.ConvertAll(Kinds, k => $"{k} {director.ByKind[(int)k]}")));
            Check(director.Started >= 18 && director.Started <= 40, $"two hours of driving give {director.Started} events (between 18 and 40, one every 2.5 to 5 minutes plus the event itself)");
            bool all = true;
            foreach (var kind in Kinds) all &= director.ByKind[(int)kind] >= 1;
            Check(all, "every kind of event happens at least once");
            Check(singleOk, "never more than one event active, and no actors without an event");
            Check(hiddenOk, "every event starts out of sight of the camera (more than 50° off the heading, or 170 m or more away)");
            Check(distanceOk, "every event starts between 45 and 220 m from the player");
            Check(spacingOk, "every event starts at least 150 m from the previous four");
            Check(normalGap && shortestGap >= StreetEventRules.IntervalMin - .2f, $"the next event waits at least 150 s after the last one ended (shortest {shortestGap:0} s)");
            Check(lengthOk, "every event ends by itself: after its script (unless the player is 350 m away) and never later than 90 s");
            Check(cleanOk, "every event leaves nothing behind: no current event and no actors after it ends");
            Check(spotsOk, "an event has actors from its first frame");
        }

        static void Switches(FreeDriveMap map, DistrictGround ground)
        {
            // A place on the route where an event starts quickly.
            FreeDriveMap.Place at = map.At(1200);
            for (float station = 300; station < map.Length - 300; station += 60)
            {
                var probe = map.At(station);
                var look = new EventView(probe.X, probe.Z, probe.X, probe.Z, probe.Yaw, 50);
                var trial = new StreetEventDirector(map, ground, 5);
                for (int i = 0; i < 700 && trial.Current == null; i++) trial.Step(.1f, true, look);
                if (trial.Current == null) continue;
                at = probe;
                break;
            }
            var view = new EventView(at.X, at.Z, at.X, at.Z, at.Yaw, 50);
            var director = new StreetEventDirector(map, ground, 5) { Enabled = true };
            // Not live: the clock does not run.
            for (int i = 0; i < 3000; i++) director.Step(.1f, false, view);
            Check(director.Started == 0 && director.Countdown >= StreetEventRules.FirstDelay - .01f, "no event starts, and the clock stands still, while the game is not live");
            for (int i = 0; i < 2000 && director.Current == null; i++) director.Step(.1f, true, view);
            Check(director.Current != null && director.Started == 1, "events start once the game is live");
            var outcome = director.Step(.1f, false, view);
            Check(outcome == StreetEventDirector.Outcome.Ended && director.Current == null && director.Actors.Count == 0 &&
                  director.Countdown >= StreetEventRules.PauseDelay - .01f,
                  "going indoors or onto a tram ends the event at once and clears every actor");
            // A fresh director for the off switch: the first one now remembers the spot it just used.
            director = new StreetEventDirector(map, ground, 5);
            for (int i = 0; i < 2000 && director.Current == null; i++) director.Step(.1f, true, view);
            bool started = director.Current != null;
            director.Enabled = false;
            outcome = director.Step(.1f, true, view);
            Check(started && outcome == StreetEventDirector.Outcome.Ended && director.Actors.Count == 0, "the off switch ends the event in progress");
            int count = director.Started;
            for (int i = 0; i < 5000; i++) director.Step(.1f, true, view);
            Check(director.Started == count, "with the off switch off, no new event starts");
            director.Enabled = true;

            var far = new EventView(at.X + 400, at.Z, at.X + 400, at.Z, 0, 50);
            var lost = new StreetEventDirector(map, ground, 9);
            for (int i = 0; i < 5000; i++) lost.Step(.1f, true, far);
            Check(lost.Started == 0, "no event starts when the player is more than 80 m from the route");

            var chase = new StreetEventDirector(map, ground, 11);
            while (chase.Current == null) chase.Step(.1f, true, view);
            var gone = map.At(Math.Max(120, map.Closest(chase.Current.Spot.X, chase.Current.Spot.Z).Station + 900));
            var teleport = new EventView(gone.X, gone.Z, gone.X, gone.Z, 0, 50);
            var ended = chase.Step(.1f, true, teleport);
            Check(ended == StreetEventDirector.Outcome.Ended && chase.Actors.Count == 0, "an event the player left more than 350 m behind ends at once");
        }
    }
}
