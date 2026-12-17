using System;
using System.Globalization;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>Why a parking spot was accepted or refused. Ok is the only accepting value.</summary>
    public enum ParkVerdict : byte
    {
        Ok, NoRecord, Corrupt, WrongVersion, StaleVehicle, NotDriving,
        Moving, NotSettled, NoHandbrake, OutsideDistrict, OffRoad,
        OnRails, Occupied, ChangedRoads,
    }

    /// <summary>One remembered stop in district metres (+X east, +Z north, yaw clockwise from north).</summary>
    public readonly struct ParkedSpot
    {
        public readonly int Car;          // 0 Vltava GT, 1 crossover
        public readonly float X, Z, Yaw, Station;
        public readonly uint MapKey;      // revision of Route.csv when the spot was taken

        public ParkedSpot(int car, float x, float z, float yaw, float station, uint mapKey)
        {
            Car = car; X = x; Z = z; Yaw = yaw; Station = station; MapKey = mapKey;
        }
    }

    /// <summary>The live state the caller reads after DriveModel.Step.</summary>
    public readonly struct StopSample
    {
        public readonly bool Driving;     // in the driver's seat; not on foot, tram, replay or photo
        public readonly int Car;
        public readonly float Speed;      // DriveModel.BodySpeed, m/s
        public readonly float StillSeconds;
        public readonly bool Handbrake;

        public StopSample(bool driving, int car, float speed, float stillSeconds, bool handbrake)
        {
            Driving = driving; Car = car; Speed = speed; StillSeconds = stillSeconds; Handbrake = handbrake;
        }
    }

    /// <summary>What the caller measures at a pose with the district data loaded now.</summary>
    public readonly struct PlaceSample
    {
        public readonly float EdgeDistance;   // FreeDriveMap.EdgeDistance
        public readonly int WheelsOnRoad;     // hubs whose DistrictGround.Sample is Asphalt or Cobble
        public readonly float RailGap;        // ParkingMemory.RailGap
        public readonly float ObstacleGap;    // ParkingMemory.ObstacleGap
        public readonly float Station;        // FreeDriveMap.Closest(x, z).Station

        public PlaceSample(float edgeDistance, int wheelsOnRoad, float railGap, float obstacleGap, float station)
        {
            EdgeDistance = edgeDistance; WheelsOnRoad = wheelsOnRoad; RailGap = railGap;
            ObstacleGap = obstacleGap; Station = station;
        }
    }

    /// <summary>
    /// One optional remembered parking spot. Pure: no Unity calls, no file or
    /// PlayerPrefs access, no allocation in the per-frame checks. The caller
    /// stores the Encode string under Key and passes the read string to Decode.
    /// Tools/ParkingMemory/parking_memory.py mirrors every rule here.
    /// </summary>
    public static class ParkingMemory
    {
        public const string Key = "PragueDrive.ParkedCar.v1";
        public const string Prefix = "P1";
        public const int MaxLength = 96;
        public const int CarCount = 2;            // the saloon (model 5) needs record P2
        public const float West = -432, East = 336, North = 192, South = -2160;   // FreeDriveMap
        public const float DistrictInset = 10;    // FreeDriveMap.DrivingRecoveryInset
        public const float HalfWidth = .915f, HalfLength = 2.12f;                // DriveModel
        public const float Stopped = .05f;        // DriveModel.Stopped
        // Design values of this prototype, not measurements.
        public const float SettleSeconds = 1f, TramClearance = 1.4f, ObstacleClearance = .25f;
        public const float MaxStationShift = 3f, Reach = 9f, RailStep = .25f;

        static readonly float[] HalfWheelbase = { 1.24f, 1.18584f };
        static readonly float[] HalfTrack = { .766f, .712785f };

        public static uint Fnv1a(string text)
        {
            uint h = 0x811C9DC5;
            for (int i = 0; i < text.Length; ++i)
            {
                char c = text[i];
                if (c < 0x80) { h ^= c; h *= 0x01000193; continue; }
                foreach (byte b in System.Text.Encoding.UTF8.GetBytes(c.ToString())) { h ^= b; h *= 0x01000193; }
            }
            return h;
        }

        /// <summary>Revision of the road table. Line endings do not count.</summary>
        public static uint MapKey(string routeCsv) => Fnv1a(routeCsv.Replace("\r", ""));

        static string F(float value, int digits)
        {
            string text = ((double)value).ToString(digits == 2 ? "F2" : "F1", CultureInfo.InvariantCulture);
            return text == (digits == 2 ? "-0.00" : "-0.0") ? text.Substring(1) : text;
        }

        public static string Encode(in ParkedSpot s)
        {
            string body = string.Join(";", Prefix, s.Car.ToString(CultureInfo.InvariantCulture),
                F(s.X, 2), F(s.Z, 2), F(s.Yaw, 1), F(s.Station, 1), s.MapKey.ToString("x8"));
            return body + ";" + Fnv1a(body).ToString("x8");
        }

        static bool IsDigit(char c) => c >= '0' && c <= '9';
        static bool IsHex8(string f)
        {
            if (f.Length != 8) return false;
            foreach (char c in f) if (!IsDigit(c) && !(c >= 'a' && c <= 'f')) return false;
            return true;
        }

        // -?[0-9]{1,5}\.[0-9]{1,2}: no exponent, NaN, infinity, spaces or signs other than one minus.
        static bool Number(string f, out float value)
        {
            value = 0;
            int i = f.Length > 0 && f[0] == '-' ? 1 : 0, dot = f.IndexOf('.');
            if (dot - i < 1 || dot - i > 5 || f.Length - dot - 1 < 1 || f.Length - dot - 1 > 2) return false;
            for (int k = i; k < f.Length; ++k) if (k != dot && !IsDigit(f[k])) return false;
            value = (float)double.Parse(f, NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint,
                                        CultureInfo.InvariantCulture);
            return true;
        }

        public static ParkVerdict Decode(string text, out ParkedSpot spot)
        {
            spot = default;
            if (string.IsNullOrEmpty(text)) return ParkVerdict.NoRecord;
            if (text.Length > MaxLength) return ParkVerdict.Corrupt;
            foreach (char c in text) if (c >= 0x80) return ParkVerdict.Corrupt;
            string[] f = text.Split(';');
            if (f[0] != Prefix)
            {
                bool versioned = f[0].Length >= 2 && f[0].Length <= 4 && f[0][0] == 'P';
                for (int k = 1; versioned && k < f[0].Length; ++k) versioned = IsDigit(f[0][k]);
                return versioned ? ParkVerdict.WrongVersion : ParkVerdict.Corrupt;
            }
            if (f.Length != 8 || !IsHex8(f[6]) || !IsHex8(f[7])) return ParkVerdict.Corrupt;
            if (uint.Parse(f[7], NumberStyles.HexNumber, CultureInfo.InvariantCulture)
                != Fnv1a(string.Join(";", f, 0, 7))) return ParkVerdict.Corrupt;
            if (f[1].Length < 1 || f[1].Length > 2 || !IsDigit(f[1][0]) || (f[1].Length == 2 && !IsDigit(f[1][1])))
                return ParkVerdict.Corrupt;
            if (!Number(f[2], out float x) || !Number(f[3], out float z) ||
                !Number(f[4], out float yaw) || !Number(f[5], out float station)) return ParkVerdict.Corrupt;
            if (!(x >= West && x <= East && z >= South && z <= North && yaw >= -360 && yaw <= 360 &&
                  station >= 0 && station <= 10000)) return ParkVerdict.Corrupt;
            int car = int.Parse(f[1], CultureInfo.InvariantCulture);
            spot = new ParkedSpot(car, x, z, yaw, station,
                uint.Parse(f[6], NumberStyles.HexNumber, CultureInfo.InvariantCulture));
            return car >= CarCount ? ParkVerdict.StaleVehicle : ParkVerdict.Ok;
        }

        public static ParkVerdict CheckStop(in StopSample s)
        {
            if (!s.Driving) return ParkVerdict.NotDriving;
            if (!(s.Car >= 0 && s.Car < CarCount)) return ParkVerdict.StaleVehicle;
            if (!(Abs(s.Speed) <= Stopped)) return ParkVerdict.Moving;
            if (!(s.StillSeconds >= SettleSeconds)) return ParkVerdict.NotSettled;
            if (!s.Handbrake) return ParkVerdict.NoHandbrake;
            return ParkVerdict.Ok;
        }

        public static ParkVerdict CheckPlace(in PlaceSample p)
        {
            if (!(p.EdgeDistance >= DistrictInset)) return ParkVerdict.OutsideDistrict;
            if (p.WheelsOnRoad != 4) return ParkVerdict.OffRoad;
            if (!(p.RailGap >= TramClearance)) return ParkVerdict.OnRails;
            if (!(p.ObstacleGap >= ObstacleClearance)) return ParkVerdict.Occupied;
            return ParkVerdict.Ok;
        }

        /// <summary>availableCars: bit n set when car n can be driven this session.</summary>
        public static ParkVerdict CheckRestore(in ParkedSpot spot, uint currentMapKey, int availableCars, in PlaceSample p)
        {
            if (!(spot.Car >= 0 && spot.Car < CarCount) || ((availableCars >> spot.Car) & 1) == 0)
                return ParkVerdict.StaleVehicle;
            bool changed = spot.MapKey != currentMapKey;
            if (changed && !(Abs(p.Station - spot.Station) <= MaxStationShift)) return ParkVerdict.ChangedRoads;
            var verdict = CheckPlace(p);
            return verdict == ParkVerdict.OffRoad && changed ? ParkVerdict.ChangedRoads : verdict;
        }

        // ---- Geometry ----

        static void Axes(float yaw, out float rx, out float rz, out float fx, out float fz)
        {
            float r = yaw * (PI / 180f), s = Sin(r), c = Cos(r);
            rx = c; rz = -s; fx = s; fz = c;
        }

        /// <summary>Hub positions FL, FR, RL, RR for car 0 or 1.</summary>
        public static void Hubs(int car, float x, float z, float yaw, float[] hx, float[] hz)
        {
            Axes(yaw, out float rx, out float rz, out float fx, out float fz);
            float a = HalfWheelbase[car], t = HalfTrack[car];
            for (int i = 0; i < 4; ++i)
            {
                float l = i < 2 ? 1 : -1, r = (i & 1) == 0 ? -1 : 1;
                hx[i] = x + fx * a * l + rx * t * r;
                hz[i] = z + fz * a * l + rz * t * r;
            }
        }

        /// <summary>Separating-axis gap of two oriented boxes; negative when they overlap.</summary>
        public static float BoxGap(float ax, float az, float ahw, float ahl, float ayaw,
                                   float bx, float bz, float bhw, float bhl, float byaw)
        {
            Axes(ayaw, out float arx, out float arz, out float afx, out float afz);
            Axes(byaw, out float brx, out float brz, out float bfx, out float bfz);
            float dx = bx - ax, dz = bz - az, best = float.NegativeInfinity;
            for (int i = 0; i < 4; ++i)
            {
                float ux = i == 0 ? arx : i == 1 ? afx : i == 2 ? brx : bfx;
                float uz = i == 0 ? arz : i == 1 ? afz : i == 2 ? brz : bfz;
                float ra = ahw * Abs(arx * ux + arz * uz) + ahl * Abs(afx * ux + afz * uz);
                float rb = bhw * Abs(brx * ux + brz * uz) + bhl * Abs(bfx * ux + bfz * uz);
                best = Max(best, Abs(dx * ux + dz * uz) - ra - rb);
            }
            return best;
        }

        /// <summary>Obstacles as (x, z, halfWidth, halfLength, yaw) rows, like DriveObstacle.</summary>
        public static float ObstacleGap(float x, float z, float yaw, float[,] obstacles)
        {
            float gap = float.PositiveInfinity;
            for (int i = 0; i < obstacles.GetLength(0); ++i)
            {
                float ox = obstacles[i, 0], oz = obstacles[i, 1], hw = obstacles[i, 2], hl = obstacles[i, 3];
                if (Abs(ox - x) > Reach + hl + hw || Abs(oz - z) > Reach + hl + hw) continue;
                gap = Min(gap, BoxGap(x, z, HalfWidth, HalfLength, yaw, ox, oz, hw, hl, obstacles[i, 4]));
            }
            return gap;
        }

        /// <summary>The same test against DistrictGround.Obstacles.</summary>
        public static float ObstacleGap(float x, float z, float yaw, DriveObstacle[] obstacles)
        {
            float gap = float.PositiveInfinity;
            foreach (var o in obstacles)
            {
                if (o.HalfWidth <= 0 || o.HalfLength <= 0) continue;
                float hw = o.HalfWidth, hl = o.HalfLength;
                if (Abs(o.X - x) > Reach + hl + hw || Abs(o.Z - z) > Reach + hl + hw) continue;
                gap = Min(gap, BoxGap(x, z, HalfWidth, HalfLength, yaw, o.X, o.Z, hw, hl, Atan2(o.S, o.C) * (180f / PI)));
            }
            return gap;
        }

        static float PointBox(float px, float pz, float x, float z, float rx, float rz, float fx, float fz)
        {
            float dx = px - x, dz = pz - z;
            float u = Abs(dx * rx + dz * rz) - HalfWidth, v = Abs(dx * fx + dz * fz) - HalfLength;
            if (u <= 0 && v <= 0) return Max(u, v);
            float a = Max(u, 0), b = Max(v, 0);
            return Sqrt(a * a + b * b);
        }

        /// <summary>x,z columns of a Transit track table, as RailCrossings reads them. Null or bad rows give no track.</summary>
        public static (float[] x, float[] z) ParseTrack(string csv)
        {
            if (csv == null) return (Array.Empty<float>(), Array.Empty<float>());
            var lines = csv.Split('\n');
            var x = new float[lines.Length];
            var z = new float[lines.Length];
            int n = 0;
            for (int i = 1; i < lines.Length; ++i)
            {
                string line = lines[i].Trim();
                if (line.Length == 0) continue;
                var cell = line.Split(',');
                if (cell.Length < 2
                    || !float.TryParse(cell[0], NumberStyles.Float, CultureInfo.InvariantCulture, out x[n])
                    || !float.TryParse(cell[1], NumberStyles.Float, CultureInfo.InvariantCulture, out z[n])
                    || !float.IsFinite(x[n]) || !float.IsFinite(z[n]))
                    return (Array.Empty<float>(), Array.Empty<float>());
                ++n;
            }
            Array.Resize(ref x, n);
            Array.Resize(ref z, n);
            return (x, z);
        }

        /// <summary>Car box to the nearest track centreline, sampled every RailStep metres.</summary>
        public static float RailGap(float x, float z, float yaw, float[] tx, float[] tz)
        {
            Axes(yaw, out float rx, out float rz, out float fx, out float fz);
            float gap = float.PositiveInfinity, reach = Reach + HalfLength;
            for (int i = 0; i + 1 < tx.Length; ++i)
            {
                float ax = tx[i], az = tz[i], bx = tx[i + 1], bz = tz[i + 1];
                if (Min(ax, bx) > x + reach || Max(ax, bx) < x - reach ||
                    Min(az, bz) > z + reach || Max(az, bz) < z - reach) continue;
                float dx = bx - ax, dz = bz - az;
                int n = Math.Max(1, (int)Ceiling(Sqrt(dx * dx + dz * dz) / RailStep));
                for (int k = 0; k <= n; ++k)
                {
                    float t = k / (float)n;
                    gap = Min(gap, PointBox(ax + dx * t, az + dz * t, x, z, rx, rz, fx, fz));
                }
            }
            return gap;
        }
    }
}
