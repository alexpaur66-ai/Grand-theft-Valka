using System;
using System.Collections.Generic;
using static System.MathF;

namespace PragueDrive
{
    // Where an event may be placed, without Unity. Spots lie beside the
    // Anděl to Pod Děvínem route, on the baked ground: the kerb and the
    // pavement are measured from the ground bake, and the whole script is
    // played once on that ground before an event is accepted, so every actor
    // stands on pavement (or, for the vehicles, on asphalt or cobbles) and
    // clear of every baked obstacle for its whole run.
    internal static class StreetEventSpots
    {
        internal const float StepSample = .25f, KerbReach = 12f;
        internal const float PersonHalf = .3f, VehicleHalfWidth = .95f, VehicleHalfLength = 2.4f, VanHalfLength = 2.6f;
        // Vehicles are only checked near the spot; further along they are driving off.
        internal const float VehicleCheckRadius = 16f;

        static bool Road(DriveSurfaceKind kind) => kind == DriveSurfaceKind.Asphalt || kind == DriveSurfaceKind.Cobble;

        // Measure the kerb and the pavement depth at a route station on one side.
        internal static bool TryKerb(FreeDriveMap map, DistrictGround ground, float station, float side,
                                     out float kerb, out float depth)
        {
            kerb = depth = 0;
            var p = map.At(station);
            float r = p.Yaw * (PI / 180), rx = Cos(r) * side, rz = -Sin(r) * side;
            bool wasRoad = false;
            float start = -1;
            for (float v = 0; v <= KerbReach; v += StepSample)
            {
                if (!ground.TrySample(p.X + rx * v, p.Z + rz * v, out var surface)) return false;
                if (start < 0)
                {
                    if (surface.Kind == DriveSurfaceKind.Sidewalk)
                    {
                        if (!wasRoad) return false;
                        start = v;
                        kerb = v - StepSample / 2;
                    }
                    else wasRoad = Road(surface.Kind);
                }
                else if (surface.Kind == DriveSurfaceKind.Sidewalk) depth = v - start + StepSample;
                else break;
            }
            return start >= 0;
        }

        // Every pose of a script must stand where its kind of actor may stand.
        internal static bool Validate(StreetEvent ev, DistrictGround ground)
        {
            var near = new List<DriveObstacle>();
            foreach (var wall in ground.Obstacles)
                if (Abs(wall.X - ev.Spot.X) < 60 + wall.HalfLength + wall.HalfWidth &&
                    Abs(wall.Z - ev.Spot.Z) < 60 + wall.HalfLength + wall.HalfWidth) near.Add(wall);
            var poses = new List<ActorPose>();
            for (float t = 0; t <= ev.Duration + .001f; t += .5f)
            {
                ev.Fill(t, poses);
                foreach (var pose in poses)
                    if (!Stands(ev, ground, near, pose)) return false;
            }
            return true;
        }

        internal static bool Stands(StreetEvent ev, DistrictGround ground, List<DriveObstacle> near, in ActorPose pose)
        {
            if (pose.IsVehicle)
            {
                float dx = pose.X - ev.Spot.X, dz = pose.Z - ev.Spot.Z;
                if (dx * dx + dz * dz > VehicleCheckRadius * VehicleCheckRadius) return true;
                float half = pose.Kind == ActorKind.Van ? VanHalfLength : VehicleHalfLength;
                var box = new DriveObstacle(pose.X, pose.Z, VehicleHalfWidth, half, pose.Yaw);
                for (int i = 0; i < 4; i++)
                {
                    float x = (i & 1) == 0 ? -VehicleHalfWidth : VehicleHalfWidth, z = i < 2 ? -half : half;
                    float s = Sin(pose.Yaw * (PI / 180)), c = Cos(pose.Yaw * (PI / 180));
                    if (!ground.TrySample(pose.X + x * c + z * s, pose.Z - x * s + z * c, out var surface) ||
                        !Road(surface.Kind)) return false;
                }
                foreach (var wall in near)
                    if (DriveObstacle.Overlap(box, wall, .15f)) return false;
                return true;
            }
            if (!ground.TrySample(pose.X, pose.Z, out var ground1)) return false;
            bool allowed = ground1.Kind == DriveSurfaceKind.Sidewalk || (ev.UsesRoad && Road(ground1.Kind));
            if (!allowed) return false;
            var person = new DriveObstacle(pose.X, pose.Z, PersonHalf, PersonHalf, 0);
            foreach (var wall in near)
                if (DriveObstacle.Overlap(person, wall, 0)) return false;
            return true;
        }

        // Pick a kind-specific spot at a random distance along the route from
        // the player, on either side. Spots must be out of sight, a safe
        // distance away, and clear of the last few events.
        internal static bool TryPick(StreetEventKind kind, FreeDriveMap map, DistrictGround ground, in EventView view,
                                     IReadOnlyList<(float X, float Z)> recent, Random rng, out StreetEvent picked)
        {
            picked = null;
            var here = map.Closest(view.PlayerX, view.PlayerZ);
            if (here.Gap > StreetEventRules.RouteReach) return false;
            for (int i = 0; i < StreetEventRules.Tries; i++)
            {
                float reach = StreetEventRules.MinDistance + (float)rng.NextDouble() *
                              (StreetEventRules.MaxDistance - StreetEventRules.MinDistance);
                float station = here.Station + (rng.Next(2) == 0 ? reach : -reach);
                if (station < StreetEventRules.EdgeMargin || station > map.Length - StreetEventRules.EdgeMargin) continue;
                var at = map.At(station);
                float ex = at.X - view.PlayerX, ez = at.Z - view.PlayerZ, gap = Sqrt(ex * ex + ez * ez);
                if (gap < StreetEventRules.MinDistance || gap > StreetEventRules.MaxDistance) continue;
                if (!StreetEventRules.Hidden(view.CamX, view.CamZ, view.CamYaw, view.HalfView, at.X, at.Z)) continue;
                if (Crowded(recent, at.X, at.Z)) continue;
                bool vehicles = kind == StreetEventKind.VanUnloading || kind == StreetEventKind.ParkingSwap;
                float side = vehicles || rng.Next(2) == 0 ? 1 : -1;
                if (!TryKerb(map, ground, station, side, out float kerb, out float depth)) continue;
                if (!Roomy(kind, kerb, depth)) continue;
                if (!Lane(kind, depth, out float lo, out float hi)) continue;
                float r = at.Yaw * (PI / 180);
                // Wide pavements are rare, so a crowd gets a few lanes and directions per station.
                int variants = kind == StreetEventKind.Busker ? 6 : 1;
                for (int v = 0; v < variants; v++)
                {
                    float lane = lo + (float)rng.NextDouble() * (hi - lo);
                    var spot = new StreetEventSpot(kind, station, side, kerb, depth, rng.Next(2) == 0 ? 1 : -1, lane,
                        at.X + Cos(r) * side * kerb, at.Z - Sin(r) * side * kerb);
                    var ev = new StreetEvent(spot, map, rng.Next());
                    if (!Validate(ev, ground)) continue;
                    picked = ev;
                    return true;
                }
            }
            return false;
        }

        // Which road widths and pavement depths take an event. The vehicles need
        // a road at least 3 m from the route line to the kerb and not a boulevard.
        internal static bool Roomy(StreetEventKind kind, float kerb, float depth)
        {
            if (kind == StreetEventKind.ParkingSwap) return kerb >= 3f && kerb <= 9f;
            if (kind == StreetEventKind.VanUnloading && (kerb < 2.4f || kerb > 9f)) return false;
            return Lane(kind, depth, out _, out _);
        }

        // The range of lane values (metres beyond the kerb) an event can use on a pavement of this depth.
        internal static bool Lane(StreetEventKind kind, float depth, out float lo, out float hi)
        {
            lo = hi = 0;
            if (kind == StreetEventKind.ParkingSwap) return true;
            switch (kind)
            {
                case StreetEventKind.Busker: lo = 2.5f; break;
                case StreetEventKind.DroppedBags: lo = .9f; break;
                case StreetEventKind.VanUnloading: lo = .8f; break;
                default: lo = .6f; break;
            }
            hi = depth - (kind == StreetEventKind.DroppedBags ? .9f : .6f);
            return hi >= lo;
        }

        static bool Crowded(IReadOnlyList<(float X, float Z)> recent, float x, float z)
        {
            foreach (var spot in recent)
            {
                float dx = spot.X - x, dz = spot.Z - z;
                if (dx * dx + dz * dz < StreetEventRules.MinSpacing * StreetEventRules.MinSpacing) return true;
            }
            return false;
        }
    }
}
