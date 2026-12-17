using System;
using System.Globalization;
using System.IO;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    internal sealed class ParkingSafety
    {
        internal const float SettledSeconds = 1;
        const float RailClearance = 1.4f, ObstacleClearance = .25f, RouteTolerance = 3;
        readonly DistrictGround ground;
        readonly FreeDriveMap map;
        readonly WalkModel walk;
        readonly DriveObstacle[] traffic, residents;
        readonly Vector2[][] rails;
        readonly DriveModel probe = new DriveModel();

        internal uint RouteKey { get; }

        internal ParkingSafety(DistrictGround ground, FreeDriveMap map, WalkModel walk,
                               DriveObstacle[] traffic, DriveObstacle[] residents,
                               string route, string outbound, string inbound, string opposite)
        {
            this.ground = ground;
            this.map = map;
            this.walk = walk;
            this.traffic = traffic;
            this.residents = residents;
            RouteKey = ParkingRecord.RouteVersion(route);
            rails = new[] { ReadTrack(outbound), ReadTrack(inbound), ReadTrack(opposite) };
            probe.SetEnvironment(ground.Sample);
        }

        internal ParkingRecord Here(DriveModel car) => new ParkingRecord(ParkingVehicles.Current(car),
            car.X, car.Z, car.Yaw, map.Closest(car.X, car.Z).Station, RouteKey);

        internal ParkingResult Check(in ParkingRecord record, ParkingFleet available, in DriveObstacle player,
                                     out FreeDriveMap.Place place)
        {
            place = default;
            if (!ParkingVehicles.Supported(record.Vehicle, available)) return ParkingResult.VehicleUnavailable;
            if (!float.IsFinite(record.X) || !float.IsFinite(record.Z) || !float.IsFinite(record.Yaw) ||
                FreeDriveMap.EdgeDistance(record.X, record.Z) < FreeDriveMap.DrivingRecoveryInset ||
                !ground.TrySample(record.X, record.Z, out _)) return ParkingResult.OffRoad;
            if (Array.Exists(rails, line => line.Length < 2)) return ParkingResult.ChangedRoad;
            var street = map.Closest(record.X, record.Z);
            bool revised = RouteKey != record.RouteKey;
            if (revised && Abs(street.Station - record.Station) > RouteTolerance) return ParkingResult.ChangedRoad;

            if (ParkingVehicles.Current(probe) != record.Vehicle && !probe.TrySwitchVehicle(ParkingVehicles.Body(record.Vehicle)))
                return ParkingResult.VehicleUnavailable;
            probe.Reset(record.X, record.Z, record.Yaw);
            var box = probe.ContactBox;
            var centre = new Vector2(box.X, box.Z);
            var right = new Vector2(box.C, -box.S);
            var forward = new Vector2(box.S, box.C);
            for (int i = 0; i < 4; i++)
            {
                var wheel = centre + right * probe.Side(i) + forward * probe.End(i);
                if (!ground.TrySample(wheel.X, wheel.Y, out var surface) ||
                    surface.Kind != DriveSurfaceKind.Asphalt && surface.Kind != DriveSurfaceKind.Cobble)
                    return revised ? ParkingResult.ChangedRoad : ParkingResult.OffRoad;
            }

            foreach (var line in rails)
                if (TouchesRails(in box, line)) return ParkingResult.OnRails;
            if (Occupied(in box, ground.Obstacles) || Occupied(in box, traffic) || Occupied(in box, residents) ||
                DriveObstacle.Overlap(in box, in player, 0)) return ParkingResult.Occupied;
            if (!walk.HasParkingExit(probe)) return ParkingResult.DoorBlocked;

            place = new FreeDriveMap.Place(street.Station, record.X, record.Z, probe.Yaw, street.Name);
            return ParkingResult.Ok;
        }

        static bool Occupied(in DriveObstacle box, DriveObstacle[] obstacles)
        {
            foreach (var other in obstacles)
            {
                float reach = box.HalfWidth + box.HalfLength + other.HalfWidth + other.HalfLength + ObstacleClearance;
                if (Abs(box.X - other.X) > reach || Abs(box.Z - other.Z) > reach) continue;
                if (DriveObstacle.Overlap(in box, in other, ObstacleClearance)) return true;
            }
            return false;
        }

        static Vector2[] ReadTrack(string data)
        {
            if (string.IsNullOrEmpty(data)) return Array.Empty<Vector2>();
            using var reader = new StringReader(data);
            string header = reader.ReadLine()?.TrimStart('\ufeff');
            if (header != "x,z,wire,limit,andel" && header != "x,z") return Array.Empty<Vector2>();
            var points = new System.Collections.Generic.List<Vector2>();
            while (reader.ReadLine() is string line)
            {
                if (string.IsNullOrWhiteSpace(line)) continue;
                var cells = line.Split(',');
                if (cells.Length < 2 || !TrackValue(cells[0], out float x) || !TrackValue(cells[1], out float z))
                    return Array.Empty<Vector2>();
                points.Add(new Vector2(x, z));
            }
            return points.ToArray();
        }

        static bool TrackValue(string cell, out float value) =>
            float.TryParse(cell, NumberStyles.Float, CultureInfo.InvariantCulture, out value) && Abs(value) < 3000;

        // Exact segment-to-rectangle distance. A sampled rail can miss a
        // grazing segment between samples when the car is close to a bend.
        internal static bool TouchesRails(in DriveObstacle box, ReadOnlySpan<Vector2> line)
        {
            var centre = new Vector2(box.X, box.Z);
            var right = new Vector2(box.C, -box.S);
            var forward = new Vector2(box.S, box.C);
            var half = new Vector2(box.HalfWidth, box.HalfLength);
            float reach = half.X + half.Y + RailClearance;
            for (int i = 1; i < line.Length; ++i)
            {
                var a = line[i - 1] - centre;
                var b = line[i] - centre;
                if (Min(a.X, b.X) > reach || Max(a.X, b.X) < -reach ||
                    Min(a.Y, b.Y) > reach || Max(a.Y, b.Y) < -reach) continue;
                a = new Vector2(Vector2.Dot(a, right), Vector2.Dot(a, forward));
                b = new Vector2(Vector2.Dot(b, right), Vector2.Dot(b, forward));
                if (CloseToCar(a, b, half)) return true;
            }
            return false;
        }

        static bool CloseToCar(Vector2 a, Vector2 b, Vector2 half)
        {
            const float gap = RailClearance * RailClearance;
            var leg = b - a;
            float first = 0, last = 1;
            if (Clip(a.X, leg.X, half.X, ref first, ref last) && Clip(a.Y, leg.Y, half.Y, ref first, ref last)) return true;
            if (Vector2.Max(Vector2.Abs(a) - half, Vector2.Zero).LengthSquared() < gap ||
                Vector2.Max(Vector2.Abs(b) - half, Vector2.Zero).LengthSquared() < gap) return true;
            float length = leg.LengthSquared();
            if (length == 0) return false;
            for (int x = -1; x <= 1; x += 2)
            for (int z = -1; z <= 1; z += 2)
            {
                var corner = new Vector2(x * half.X, z * half.Y);
                float t = Math.Clamp(Vector2.Dot(corner - a, leg) / length, 0, 1);
                if (Vector2.DistanceSquared(corner, a + leg * t) < gap) return true;
            }
            return false;
        }

        static bool Clip(float start, float change, float half, ref float first, ref float last)
        {
            if (change == 0) return Abs(start) <= half;
            float a = (-half - start) / change, b = (half - start) / change;
            first = Max(first, Min(a, b));
            last = Min(last, Max(a, b));
            return first <= last;
        }
    }
}
