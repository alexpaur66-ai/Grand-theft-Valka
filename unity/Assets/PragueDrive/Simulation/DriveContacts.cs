using System;
using System.Collections.Generic;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>A static rectangle in the horizontal XZ plane, measured in metres.</summary>
    public readonly struct DriveObstacle
    {
        public readonly float X, Z, HalfWidth, HalfLength;
        internal readonly float S, C;

        public DriveObstacle(float minX, float minZ, float maxX, float maxZ)
            : this((minX + maxX) * .5f, (minZ + maxZ) * .5f,
                   (maxX - minX) * .5f, (maxZ - minZ) * .5f, 0f) { }

        /// <summary>Yaw is clockwise from positive Z. Width is along local X.</summary>
        public DriveObstacle(float centerX, float centerZ, float halfWidth, float halfLength, float yawDegrees)
        {
            X = centerX;
            Z = centerZ;
            HalfWidth = Abs(halfWidth);
            HalfLength = Abs(halfLength);
            float radians = yawDegrees * (PI / 180f);
            S = Sin(radians);
            C = Cos(radians);
        }

        // Separating axes of two oriented boxes. A default entry in a
        // pooled resident or vehicle buffer occupies no space.
        internal static bool Overlap(in DriveObstacle a, in DriveObstacle b, float gap)
        {
            if (a.HalfWidth == 0 || b.HalfWidth == 0) return false;
            float x = a.X-b.X, z = a.Z-b.Z;
            float c = Abs(a.C*b.C + a.S*b.S), s = Abs(a.C*b.S - a.S*b.C);
            return Abs(x*a.C - z*a.S) < a.HalfWidth + b.HalfWidth*c + b.HalfLength*s + gap
                && Abs(x*a.S + z*a.C) < a.HalfLength + b.HalfLength*c + b.HalfWidth*s + gap
                && Abs(x*b.C - z*b.S) < b.HalfWidth + a.HalfWidth*c + a.HalfLength*s + gap
                && Abs(x*b.S + z*b.C) < b.HalfLength + a.HalfLength*c + a.HalfWidth*s + gap;
        }
    }

    public sealed partial class DriveModel
    {
        // Shared by walking, vehicle yielding and tram clearance. Re-evaluate
        // after a stopped body change so the longer saloon keeps its bumpers.
        internal DriveObstacle ContactBox => new DriveObstacle(X, Z, HalfWidth, ContactHalfLength, Yaw);

        const float CellSize = 12f;
        const float Clearance = 2.34f; // Covers every half diagonal, including the saloon.
        readonly Dictionary<long, List<DriveObstacle>> cells = new Dictionary<long, List<DriveObstacle>>();

        static int Cell(float p) => (int)Floor(p / CellSize);
        // Mix the low bits so a long diagonal avenue does not hash every cell to x ^ x.
        static long Key(int x, int z) => ((long)x << 32) | unchecked((uint)z * 0x9e3779b9u);

        /// <summary>Build a static spatial index once after loading the street. Pass null to clear.</summary>
        public void SetObstacles(DriveObstacle[] obstacles)
        {
            cells.Clear();
            if (obstacles == null) return;
            foreach (var b in obstacles)
            {
                if (b.HalfWidth <= 0f || b.HalfLength <= 0f) continue;
                // Inflate rectangles once so each tick queries just the cell at the car origin.
                float dx = Clearance + Abs(b.C) * b.HalfWidth + Abs(b.S) * b.HalfLength;
                float dz = Clearance + Abs(b.S) * b.HalfWidth + Abs(b.C) * b.HalfLength;
                for (int x = Cell(b.X - dx); x <= Cell(b.X + dx); ++x)
                for (int z = Cell(b.Z - dz); z <= Cell(b.Z + dz); ++z)
                {
                    long key = Key(x, z);
                    if (!cells.TryGetValue(key, out var boxes))
                        cells[key] = boxes = new List<DriveObstacle>();
                    boxes.Add(b);
                }
            }
        }

        // Moving traffic owns this small buffer and updates it in place. The
        // large district index remains immutable while the tram is in motion.
        DriveObstacle[] moving = Array.Empty<DriveObstacle>();

        public void SetMovingObstacles(DriveObstacle[] obstacles)
        {
            moving = obstacles ?? Array.Empty<DriveObstacle>();
        }

        // Selection must leave parked cars still, even between close
        // bumpers. Check both indexes before changing any model state.
        bool Fits(float length)
        {
            var candidate = new DriveObstacle(X, Z, HalfWidth, length, Yaw);
            if (sample == null &&
                (Abs(X) + Abs(candidate.C) * HalfWidth + Abs(candidate.S) * length > WallX ||
                 Abs(Z) + Abs(candidate.S) * HalfWidth + Abs(candidate.C) * length > WallZ)) return false;
            if (cells.TryGetValue(Key(Cell(X), Cell(Z)), out var local))
                foreach (var b in local)
                    if (DriveObstacle.Overlap(candidate, b, 0)) return false;
            foreach (var b in moving)
                if (b.HalfLength > 0 && DriveObstacle.Overlap(candidate, b, 0)) return false;
            return true;
        }

        bool ResolveContacts(float s, float c, ref float vx, ref float vz)
        {
            float limitX = WallX - Abs(c) * HalfWidth - Abs(s) * ContactHalfLength;
            float limitZ = WallZ - Abs(s) * HalfWidth - Abs(c) * ContactHalfLength;
            for (int pass = 0; pass < 5; ++pass)
            {
                bool touched = false;
                if (sample == null)
                {
                    if (Abs(X) > limitX)
                    {
                        Separate(-Sign(X), 0f, Abs(X) - limitX, ref vx, ref vz);
                        touched = true;
                    }
                    if (Abs(Z) > limitZ)
                    {
                        Separate(0f, -Sign(Z), Abs(Z) - limitZ, ref vx, ref vz);
                        touched = true;
                    }
                }
                if (cells.TryGetValue(Key(Cell(X), Cell(Z)), out var local))
                {
                    for (int i = 0; i < local.Count; i++)
                    {
                        var b = local[i];
                        if (!Contact(in b, s, c, out float nx, out float nz, out float depth)) continue;
                        Separate(nx, nz, depth, ref vx, ref vz);
                        touched = true;
                    }
                }
                foreach (var b in moving)
                {
                    if (b.HalfWidth <= 0 || b.HalfLength <= 0) continue;
                    if (!Contact(in b, s, c, out float nx, out float nz, out float depth)) continue;
                    Separate(nx, nz, depth, ref vx, ref vz);
                    touched = true;
                }
                if (!touched) return true;
            }
            return false;
        }

        // Four separating axes. A corner's AABB alone would stop a GT near posts
        // or a kerbside vehicle even when the real footprints are still separate.
        bool Contact(in DriveObstacle b, float s, float c, out float nx, out float nz, out float depth)
        {
            float dx = X - b.X, dz = Z - b.Z;
            float a = Abs(c * b.C + s * b.S), d = Abs(s * b.C - c * b.S);
            depth = float.MaxValue;
            nx = nz = 0f;
            return Axis(dx, dz, b.C, -b.S, b.HalfWidth + HalfWidth * a + ContactHalfLength * d, ref nx, ref nz, ref depth)
                && Axis(dx, dz, b.S,  b.C, b.HalfLength + HalfWidth * d + ContactHalfLength * a, ref nx, ref nz, ref depth)
                && Axis(dx, dz, c, -s, HalfWidth + b.HalfWidth * a + b.HalfLength * d, ref nx, ref nz, ref depth)
                && Axis(dx, dz, s,  c, ContactHalfLength + b.HalfWidth * d + b.HalfLength * a, ref nx, ref nz, ref depth);
        }

        static bool Axis(float dx, float dz, float x, float z, float reach,
                         ref float nx, ref float nz, ref float depth)
        {
            float along = dx * x + dz * z;
            float overlap = reach - Abs(along);
            if (overlap <= 0) return false;
            if (overlap < depth)
            {
                depth = overlap;
                nx = along < 0f ? -x : x;
                nz = along < 0f ? -z : z;
            }
            return true;
        }

        void Separate(float nx, float nz, float depth, ref float vx, ref float vz)
        {
            TouchedObstacle = true;
            // Keep at least one float unit of clearance several kilometres from origin.
            float margin = .00002f + Max(Abs(X), Abs(Z)) * 1.5e-7f;
            worldX += nx * (depth + margin);
            worldZ += nz * (depth + margin);
            float inward = -(vx * nx + vz * nz);
            if (inward <= 0f) return;
            vx += inward * nx;
            vz += inward * nz;
            float scrub = Max(0f, 1f - .042f * inward);
            vx *= scrub;
            vz *= scrub;
            yawRate *= scrub;
            if (inward > .1f) Impact = Max(Impact, Min(1f, inward / 8f));
        }
    }
}
