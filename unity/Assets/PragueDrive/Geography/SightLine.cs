using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>Shorten the orbit arm against the same walls and poles used for the car.</summary>
    public sealed class SightLine
    {
        const float Cell = 16;
        const float Padding = .22f;
        readonly Dictionary<(int, int), List<DriveObstacle>> cells = new Dictionary<(int, int), List<DriveObstacle>>();
        readonly DriveObstacle[] moving;
        static int Index(float p) => (int)Floor(p / Cell);

        readonly (DriveObstacle area, float height)[] roofs;

        public SightLine(DriveObstacle[] obstacles, DriveObstacle[] moving = null, string overhangs = null)
        {
            roofs = overhangs == null ? Array.Empty<(DriveObstacle, float)>() : ReadRoofs(overhangs);
            this.moving = moving ?? Array.Empty<DriveObstacle>();
            foreach (var b in obstacles)
            {
                float dx = Abs(b.C) * b.HalfWidth + Abs(b.S) * b.HalfLength + 2 * Padding;
                float dz = Abs(b.S) * b.HalfWidth + Abs(b.C) * b.HalfLength + 2 * Padding;
                for (int x = Index(b.X - dx); x <= Index(b.X + dx); ++x)
                for (int z = Index(b.Z - dz); z <= Index(b.Z + dz); ++z)
                {
                    if (!cells.TryGetValue((x, z), out var bins))
                        cells.Add((x, z), bins = new List<DriveObstacle>());
                    bins.Add(b);
                }
            }
        }

        static (DriveObstacle, float)[] ReadRoofs(string text)
        {
            using var input = new StringReader(text);
            if (input.ReadLine()?.TrimStart('\ufeff') != "x,z,halfWidth,halfLength,yaw,ceiling")
                throw new InvalidDataException("Expected camera overhangs.");
            var result = new List<(DriveObstacle, float)>();
            string line;
            var v = new float[6];
            while ((line = input.ReadLine()) != null)
            {
                var fields = line.Split(',');
                if (fields.Length != v.Length) throw new InvalidDataException("Expected six camera overhang fields.");
                for (int i = 0; i < fields.Length; ++i)
                    if (!float.TryParse(fields[i], NumberStyles.Float, CultureInfo.InvariantCulture, out v[i]) ||
                        !(Abs(v[i]) <= 10000))
                        throw new InvalidDataException("Invalid camera overhang coordinate.");
                if (v[2] <= 0 || v[3] <= 0)
                    throw new InvalidDataException("Invalid camera overhang.");
                result.Add((new DriveObstacle(v[0], v[1], v[2], v[3], v[4]), v[5]));
            }
            if (result.Count == 0) throw new InvalidDataException("Empty camera overhangs.");
            return result.ToArray();
        }

        // Maximum height of an upward orbit arm. Its highest point inside
        // each padded overhang is the exit, even with the GT under cover.
        public float CameraY(float x, float y, float z, float endX, float endY, float endZ)
        {
            float dx = endX - x, dz = endZ - z;
            foreach (var (b, height) in roofs)
            {
                float cap = height - Padding;
                if (endY <= cap) continue;
                float rx = x - b.X, rz = z - b.Z, near = 0, far = 1;
                float u = rx*b.C-rz*b.S, v = rx*b.S+rz*b.C;
                float du = dx*b.C-dz*b.S, dv = dx*b.S+dz*b.C;
                // Lower the lens as it approaches a canopy edge, preserving
                // the segment test for roofs between the GT and the lens.
                float outside = Max(Abs(u+du)-b.HalfWidth, Abs(v+dv)-b.HalfLength) - Padding;
                endY = Min(endY, cap + 3 * Max(0, outside));
                if (Slab(u, du, b.HalfWidth, ref near, ref far) &&
                    Slab(v, dv, b.HalfLength, ref near, ref far) && far > 0)
                    endY = Min(endY, y + (cap-y)/far);
            }
            return endY;
        }

        static bool Slab(float offset, float travel, float half, ref float near, ref float far)
        {
            half += Padding;
            if (Abs(travel) < .000001f) return Abs(offset) <= half;
            float a = (-half - offset) / travel, b = (half - offset) / travel;
            near = Max(near, Min(a, b));
            far = Min(far, Max(a, b));
            return far >= near;
        }

        static float Shorten(in DriveObstacle b, float x, float z, float dx, float dz, float visible)
        {
            float rx = x - b.X, rz = z - b.Z, near = 0, far = visible;
            return Slab(rx * b.C - rz * b.S, dx * b.C - dz * b.S, b.HalfWidth, ref near, ref far)
                && Slab(rx * b.S + rz * b.C, dx * b.S + dz * b.C, b.HalfLength, ref near, ref far)
                ? near : visible;
        }

        /// <summary>Returns the visible fraction of the segment, or 1 for an unobstructed view.</summary>
        public float Fraction(float x, float z, float endX, float endZ) =>
            Trace(x, z, endX, endZ, 0);

        // Traffic only needs to know if the ray reaches past a threshold.
        // The camera still needs the nearest hit, which can be in a later cell.
        internal bool ClearBeyond(float x, float z, float endX, float endZ, float fraction) =>
            Trace(x, z, endX, endZ, fraction) > fraction;

        float Trace(float x, float z, float endX, float endZ, float stopAt)
        {
            float visible = 1, dx = endX - x, dz = endZ - z;
            for (int gx = Index(Min(x, endX)); gx <= Index(Max(x, endX)); ++gx)
            for (int gz = Index(Min(z, endZ)); gz <= Index(Max(z, endZ)); ++gz)
            {
                if (!cells.TryGetValue((gx, gz), out var bins)) continue;
                foreach (var b in bins) visible = Shorten(b, x, z, dx, dz, visible);
                if (visible <= stopAt) return visible;
            }
            foreach (var b in moving)
            {
                // Disabled traffic slots use a default rectangle. Its basis
                // is zero, so testing it as a wall would block every ray.
                if (b.HalfWidth <= 0 || b.HalfLength <= 0) continue;
                visible = Shorten(b, x, z, dx, dz, visible);
            }
            return visible;
        }
    }
}
