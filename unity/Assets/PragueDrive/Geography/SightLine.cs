using System;
using System.Collections.Generic;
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
        internal ReadOnlySpan<(DriveObstacle area, float height)> Overhangs => roofs;

        // The extra heights apply only to matching static PG01 boxes.
        // Match the footprint rather than relying on obstacle array order.
        readonly Dictionary<(float, float, float, float, float, float), float> tops;
        static (float, float, float, float, float, float) Key(in DriveObstacle b) =>
            (b.X, b.Z, b.HalfWidth, b.HalfLength, b.S, b.C);

        public SightLine(DriveObstacle[] obstacles, DriveObstacle[] moving = null, string overhangs = null, string lowWalls = null)
        {
            roofs = overhangs == null ? Array.Empty<(DriveObstacle, float)>() : DistrictGround.ReadRegions(overhangs, "ceiling");
            if (lowWalls != null)
            {
                tops = new Dictionary<(float, float, float, float, float, float), float>();
                foreach (var (box, top) in DistrictGround.ReadRegions(lowWalls, "top"))
                    tops.Add(Key(box), top);
            }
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

        static bool Slab(float offset, float travel, float half, ref float near, ref float far, float padding = Padding)
        {
            half += padding;
            if (Abs(travel) < .000001f) return Abs(offset) <= half;
            float a = (-half - offset) / travel, b = (half - offset) / travel;
            near = Max(near, Min(a, b));
            far = Min(far, Max(a, b));
            return far >= near;
        }

        static float Shorten(in DriveObstacle b, float x, float z, float dx, float dz, float visible, float padding = Padding)
        {
            float rx = x - b.X, rz = z - b.Z, near = 0, far = visible;
            return Slab(rx * b.C - rz * b.S, dx * b.C - dz * b.S, b.HalfWidth, ref near, ref far, padding)
                && Slab(rx * b.S + rz * b.C, dx * b.S + dz * b.C, b.HalfLength, ref near, ref far, padding)
                ? near : visible;
        }

        /// <summary>Returns the visible fraction of the segment, or 1 for an unobstructed view.</summary>
        public float Fraction(float x, float z, float endX, float endZ) =>
            Trace(x, z, endX, endZ, 0);

        // The full requested rise is a lower bound on the slope as the
        // horizontal arm shortens. Keep ordinary 2D contact on low angles.
        public float CameraFraction(float x, float y, float z, float endX, float endY, float endZ) =>
            Trace(x, z, endX, endZ, 0, y, endY - y);

        internal float CameraFractionStatic(float x, float y, float z, float endX, float endY, float endZ) =>
            Trace(x, z, endX, endZ, 0, y, endY - y, includeMoving: false);

        // Traffic only needs to know if the ray reaches past a threshold.
        // The camera still needs the nearest hit, which can be in a later cell.
        internal bool ClearBeyond(float x, float z, float endX, float endZ, float fraction) =>
            Trace(x, z, endX, endZ, fraction) > fraction;

        // Only fixed walls obstruct these local sound sources. A fence can
        // transmit a line above its top, including when the player is uphill.
        internal bool SoundClear(float x, float y, float z, float endX, float endY, float endZ)
        {
            float dx = endX - x, dz = endZ - z, rise = endY - y;
            for (int gx = Index(Min(x, endX)); gx <= Index(Max(x, endX)); ++gx)
            for (int gz = Index(Min(z, endZ)); gz <= Index(Max(z, endZ)); ++gz)
            {
                if (!cells.TryGetValue((gx, gz), out var bins)) continue;
                foreach (var b in bins)
                {
                    float top = float.PositiveInfinity;
                    if (tops != null && tops.TryGetValue(Key(b), out float measured))
                    {
                        if (b.HalfLength < .65f) continue;
                        top = measured;
                    }
                    else if (b.HalfLength < 2.6f || b.HalfWidth > .18f) continue;

                    float rx = x - b.X, rz = z - b.Z, near = 0, far = 1;
                    if (Slab(rx * b.C - rz * b.S, dx * b.C - dz * b.S, b.HalfWidth, ref near, ref far, 0)
                        && Slab(rx * b.S + rz * b.C, dx * b.S + dz * b.C, b.HalfLength, ref near, ref far, 0)
                        && y + (rise < 0 ? far : near) * rise <= top)
                        return false;
                }
            }
            return true;
        }

        // The eye ray clears a resident's own bench. A small margin keeps the
        // line from clipping a wall without applying the camera's body clearance.
        internal bool ClearForAttention(float x, float z, float endX, float endZ, bool seated) =>
            Trace(x, z, endX, endZ, .999f, padding: .035f, ownBench: seated) >= .999f;

        float Trace(float x, float z, float endX, float endZ, float stopAt, float y = 0, float rise = 0,
                    float padding = Padding, bool ownBench = false, bool includeMoving = true)
        {
            float visible = 1, dx = endX - x, dz = endZ - z;
            for (int gx = Index(Min(x, endX)); gx <= Index(Max(x, endX)); ++gx)
            for (int gz = Index(Min(z, endZ)); gz <= Index(Max(z, endZ)); ++gz)
            {
                if (!cells.TryGetValue((gx, gz), out var bins)) continue;
                foreach (var b in bins)
                {
                    // Role 4 in Promenades is anchored at the matching bench centre.
                    if (ownBench && Abs(x - b.X) <= .001f && Abs(z - b.Z) <= .001f &&
                        b.HalfWidth >= .78f && b.HalfWidth <= .95f &&
                        b.HalfLength >= .22f && b.HalfLength <= .34f) continue;
                    float near = Shorten(b, x, z, dx, dz, visible, padding);
                    if (near >= visible) continue;
                    // On a rising arm the lowest point is its first contact
                    // with the padded footprint. Leave all moving boxes solid.
                    if (rise > 0 && tops != null && tops.TryGetValue(Key(b), out float top))
                    {
                        float cap = CameraY(x, y, z, endX, y + rise, endZ);
                        if (cap > y && y + (cap-y) * near > top + Padding) continue;
                    }
                    visible = near;
                }
                if (visible <= stopAt) return visible;
            }
            if (!includeMoving) return visible;
            foreach (var b in moving)
            {
                // Disabled traffic slots use a default rectangle. Its basis
                // is zero, so testing it as a wall would block every ray.
                if (b.HalfWidth <= 0 || b.HalfLength <= 0) continue;
                visible = Shorten(b, x, z, dx, dz, visible, padding);
            }
            return visible;
        }
    }
}
