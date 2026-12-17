using System;
using System.Globalization;
using System.Text;

namespace PragueDrive
{
    // Storage identifiers are permanent. A new drivable body needs its own
    // identifier, availability check and conversion in this one adapter.
    internal enum ParkingVehicle : byte { VltavaGt = 0, Crossover = 1, CitySaloon = 2 }

    [Flags]
    internal enum ParkingFleet : byte
    {
        Standard = 0, Crossover = 1, Saloon = 2, All = Crossover | Saloon
    }

    internal static class ParkingVehicles
    {
        internal static bool Supported(ParkingVehicle id, ParkingFleet available = ParkingFleet.All) => id switch
        {
            ParkingVehicle.VltavaGt => true,
            ParkingVehicle.Crossover => (available & ParkingFleet.Crossover) != 0,
            ParkingVehicle.CitySaloon => (available & ParkingFleet.Saloon) != 0,
            _ => false
        };

        internal static ParkingVehicle Current(DriveModel car) => car.Body switch
        {
            VehicleBody.Gt => ParkingVehicle.VltavaGt,
            VehicleBody.Crossover => ParkingVehicle.Crossover,
            VehicleBody.Saloon => ParkingVehicle.CitySaloon,
            _ => throw new ArgumentOutOfRangeException(nameof(car))
        };

        internal static VehicleBody Body(ParkingVehicle id) => id switch
        {
            ParkingVehicle.VltavaGt => VehicleBody.Gt,
            ParkingVehicle.Crossover => VehicleBody.Crossover,
            ParkingVehicle.CitySaloon => VehicleBody.Saloon,
            _ => throw new ArgumentOutOfRangeException(nameof(id))
        };

        internal static string Name(ParkingVehicle id) => id switch
        {
            ParkingVehicle.VltavaGt => "Vltava GT",
            ParkingVehicle.Crossover => "Crossover",
            ParkingVehicle.CitySaloon => "City Saloon",
            _ => ""
        };
    }

    internal enum ParkingResult
    {
        Ok, Missing, InvalidRecord, VehicleUnavailable, ChangedRoad, OffRoad, OnRails,
        Occupied, DoorBlocked, StorageUnavailable
    }

    internal readonly struct ParkingRecord
    {
        internal const string Key = "PragueDrive.RememberedParking.v1";
        const string Version = "P1";
        const int MaxLength = 96;
        static readonly CultureInfo Invariant = CultureInfo.InvariantCulture;

        internal readonly ParkingVehicle Vehicle;
        internal readonly float X, Z, Yaw, Station;
        internal readonly uint RouteKey;

        internal ParkingRecord(ParkingVehicle vehicle, float x, float z, float yaw, float station, uint routeKey)
        {
            Vehicle = vehicle;
            X = x;
            Z = z;
            Yaw = yaw;
            Station = station;
            RouteKey = routeKey;
        }

        internal static uint RouteVersion(string route) => Checksum(route.Replace("\r", ""));

        static uint Checksum(string text)
        {
            uint result = 2166136261;
            foreach (byte b in Encoding.UTF8.GetBytes(text)) result = unchecked((result ^ b) * 16777619);
            return result;
        }

        internal string Encode()
        {
            string body = FormattableString.Invariant($"{Version};{(byte)Vehicle};{X:F2};{Z:F2};{Yaw:F1};{Station:F1};{RouteKey:x8}");
            return body + ";" + Checksum(body).ToString("x8", Invariant);
        }

        internal static ParkingResult Decode(string value, out ParkingRecord record)
        {
            record = default;
            if (string.IsNullOrEmpty(value)) return ParkingResult.Missing;
            if (value.Length > MaxLength) return ParkingResult.InvalidRecord;
            foreach (char c in value)
                if (c < ' ' || c > '~') return ParkingResult.InvalidRecord;
            string[] fields = value.Split(';');
            if (fields.Length != 8 || fields[0] != Version || !Hex(fields[6], out uint route) ||
                !Hex(fields[7], out uint checksum) || checksum != Checksum(value.Substring(0, value.Length - 9)) ||
                fields[1].Length is < 1 or > 3 ||
                !byte.TryParse(fields[1], NumberStyles.None, Invariant, out byte vehicle) ||
                !Number(fields[2], out float x) || !Number(fields[3], out float z) ||
                !Number(fields[4], out float yaw) || !Number(fields[5], out float station) ||
                !(x >= FreeDriveMap.West && x <= FreeDriveMap.East && z >= FreeDriveMap.South && z <= FreeDriveMap.North &&
                  yaw >= -360 && yaw <= 360 && station >= 0 && station <= 10000)) return ParkingResult.InvalidRecord;
            var id = (ParkingVehicle)vehicle;
            if (!ParkingVehicles.Supported(id)) return ParkingResult.VehicleUnavailable;
            record = new ParkingRecord(id, x, z, yaw, station, route);
            return ParkingResult.Ok;
        }

        static bool Hex(string field, out uint value)
        {
            value = 0;
            if (field.Length != 8) return false;
            foreach (char c in field)
                if ((c < '0' || c > '9') && (c < 'a' || c > 'f')) return false;
            return uint.TryParse(field, NumberStyles.AllowHexSpecifier, Invariant, out value);
        }

        static bool Number(string field, out float value)
        {
            value = 0;
            int first = field.StartsWith("-", StringComparison.Ordinal) ? 1 : 0;
            int dot = field.IndexOf('.');
            if (dot - first < 1 || dot - first > 5 || field.Length - dot < 2 || field.Length - dot > 3) return false;
            for (int i = first; i < field.Length; ++i)
                if (i != dot && (field[i] < '0' || field[i] > '9')) return false;
            return float.TryParse(field, NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint, Invariant, out value);
        }
    }
}
