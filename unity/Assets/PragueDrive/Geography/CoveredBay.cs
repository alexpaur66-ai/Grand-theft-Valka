using System;
using System.Globalization;
using static System.MathF;

namespace PragueDrive
{
    // The opt-in enclosed volume has two side walls and a back wall. The
    // overhang inventory also includes open arcades and does not describe them.
    internal readonly struct CoveredBay
    {
        internal readonly float X, Z, S, C;
        internal readonly float FrontHalfWidth, Depth, Ceiling;
        internal readonly float DoorHalfWidth, DoorHead, Floor, FloorSlope;
        internal readonly float BackLeft, BackRight, BackDepthLeft, BackDepthRight;

        internal bool Configured => Depth > 0;

        CoveredBay(float[] row)
        {
            X = row[0];
            Z = row[1];
            float yaw = row[2] * (PI / 180f);
            S = (float)Math.Sin(yaw);
            C = (float)Math.Cos(yaw);
            FrontHalfWidth = row[3];
            Depth = row[4];
            Ceiling = row[5];
            DoorHalfWidth = row[6];
            DoorHead = row[7];
            Floor = row[8];
            FloorSlope = row[9];
            BackLeft = row[10];
            BackRight = row[11];
            BackDepthLeft = row[12];
            BackDepthRight = row[13];
        }

        internal static CoveredBay Read(string text)
        {
            if (string.IsNullOrWhiteSpace(text)) return default;
            const string header = "x,z,yaw,frontHalfWidth,depth,ceiling,doorHalfWidth,doorHead,floorY,floorSlopeX,backLeft,backRight,backDepthLeft,backDepthRight";
            string[] lines = text.Trim().TrimStart('\ufeff').Split('\n');
            if (lines[0].Trim() != header || lines.Length > 2)
                throw new FormatException("CoveredLighting must describe a single enclosed cover.");
            if (lines.Length == 1) return default;
            string[] cells = lines[1].Trim().Split(',');
            if (cells.Length != 14) throw new FormatException("Expected 14 CoveredLighting coordinates.");
            float[] v = Array.ConvertAll(cells, cell => float.Parse(cell, CultureInfo.InvariantCulture));
            if (Array.Exists(v, value => float.IsNaN(value) || float.IsInfinity(value)) ||
                v[3] <= v[6] || v[6] <= 0 || v[4] <= 0 || v[11] <= v[10] ||
                v[5] <= v[7] || v[7] <= v[8] || v[12] <= 0 || v[13] <= 0 ||
                Max(v[12], v[13]) > v[4])
                throw new FormatException("Invalid CoveredLighting spans or heights.");
            return new CoveredBay(v);
        }

        internal float Across(float x, float z) => x * C - z * S;

        // The open end loses reflections to the street. Build up over the
        // first part of the bay, with a soft edge beside the concrete planes.
        internal float EnclosureAt(float x, float y, float z)
        {
            float dx = x - X, dz = z - Z;
            float depth = -(dx * S + dz * C);
            if (!(depth > 0 && depth < Depth) || y >= Ceiling) return 0;
            float u = Across(dx, dz);
            float floor = Floor + u * FloorSlope;
            if (y < floor) return 0;
            float t = depth / Depth;
            float left = -FrontHalfWidth + t * (BackLeft + FrontHalfWidth);
            float right = FrontHalfWidth + t * (BackRight - FrontHalfWidth);
            float across = (u - left) / (right - left);
            float back = BackDepthLeft + across * (BackDepthRight - BackDepthLeft);
            float wall = Min(Min(u - left, right - u), back - depth);
            return Smooth(depth / 1.65f) * Smooth(wall / .26f) * Smooth((Ceiling - y) / .18f);
        }

        static float Smooth(float v)
        {
            v = v > 0 ? Min(1, v) : 0;
            return v * v * (3 - 2 * v);
        }
    }
}
