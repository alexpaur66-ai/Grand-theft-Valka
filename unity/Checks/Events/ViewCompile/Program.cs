using System;
using System.Collections.Generic;
using System.IO;
using PragueDrive;
using UnityEngine;

// Plays every kind of event through the real view and runner-side code on the stub, and
// checks that the view destroys every object it makes.
internal static class Program
{
    static int Main()
    {
        var map = new FreeDriveMap(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Route.csv")));
        var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var world = new GameObject("World").transform;
        var view = new StreetEventView(world, ground, new Shader(), new MeshLibrary());
        int before = GameObject.Live();
        var rng = new Random(3);
        var seen = new HashSet<StreetEventKind>();
        var poses = new List<ActorPose>();
        int peak = 0, frames = 0;
        foreach (StreetEventKind kind in Enum.GetValues(typeof(StreetEventKind)))
        {
            bool done = false;
            for (float s = 400; s < 2900 && !done; s += 4)
            {
                for (int side = 0; side < 2 && !done; side++)
                {
                    float sign = side == 0 ? 1 : -1;
                    if ((kind == StreetEventKind.VanUnloading || kind == StreetEventKind.ParkingSwap) && sign < 0) continue;
                    if (!StreetEventSpots.TryKerb(map, ground, s, sign, out float kerb, out float depth)) continue;
                    if (!StreetEventSpots.Roomy(kind, kerb, depth) || !StreetEventSpots.Lane(kind, depth, out float lo, out float hi)) continue;
                    var at = map.At(s);
                    var spot = new StreetEventSpot(kind, s, sign, kerb, depth, 1, (lo + hi) / 2, at.X, at.Z);
                    var ev = new StreetEvent(spot, map, rng.Next());
                    if (!StreetEventSpots.Validate(ev, ground)) continue;
                    for (float t = 0; t <= ev.Duration; t += .1f)
                    {
                        ev.Fill(t, poses);
                        view.Sync(poses, t);
                        peak = Math.Max(peak, view.Count);
                        frames++;
                    }
                    view.Clear();
                    if (view.Count != 0 || GameObject.Live() != before)
                        throw new Exception($"{kind}: the view left {GameObject.Live() - before} objects behind after Clear");
                    seen.Add(kind);
                    done = true;
                }
            }
            if (!done) throw new Exception($"No place found to play {kind}");
        }
        view.Dispose();
        view.Dispose();
        int left = GameObject.Live() - 1; // the World object
        if (left != 0) throw new Exception($"Dispose left {left} objects behind");
        Console.WriteLine($"PASS the street-event view, runner and bridge compile against the UnityEngine stub; {seen.Count} kinds played for {frames} frames (peak {peak} actors), nothing left after Clear or Dispose.");
        return 0;
    }
}
