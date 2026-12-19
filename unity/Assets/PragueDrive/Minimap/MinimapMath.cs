using System;

namespace PragueDrive
{
    /// <summary>
    /// World, map and pixel maths for the corner minimap. No Unity types, so a console check compiles this file.
    /// World: metres, +X east, +Z north, yaw in degrees (0 = north, 90 = east, clockwise from above).
    /// Map space: metres from the player, +x to the right of the map, +y up the map.
    /// The view yaw is the world direction that points up the map: the player's yaw for a heading-up map, 0 for north-up.
    /// Pixel space: origin top-left of the square, +y down.
    /// </summary>
    public static class MinimapMath
    {
        const float Degrees = MathF.PI / 180f;

        /// <summary>The yaw whose direction points up the map.</summary>
        public static float ViewYaw(bool headingUp, float playerYaw) => headingUp ? playerYaw : 0f;

        public static void WorldToMap(float worldX, float worldZ, float centreX, float centreZ, float viewYaw,
                                      out float mapX, out float mapY)
        {
            float dx = worldX - centreX, dz = worldZ - centreZ;
            float s = MathF.Sin(viewYaw * Degrees), c = MathF.Cos(viewYaw * Degrees);
            // Forward on the map is (sin yaw, cos yaw) in (east, north); right is (cos yaw, -sin yaw).
            mapX = dx * c - dz * s;
            mapY = dx * s + dz * c;
        }

        public static void MapToWorld(float mapX, float mapY, float centreX, float centreZ, float viewYaw,
                                      out float worldX, out float worldZ)
        {
            float s = MathF.Sin(viewYaw * Degrees), c = MathF.Cos(viewYaw * Degrees);
            worldX = centreX + mapX * c + mapY * s;
            worldZ = centreZ - mapX * s + mapY * c;
        }

        /// <summary>Map metres to pixels of a square that shows halfExtent metres each side of its centre.</summary>
        public static void MapToPixel(float mapX, float mapY, float halfExtent, float sizePixels,
                                      out float pixelX, out float pixelY)
        {
            float perMetre = sizePixels / (2f * halfExtent);
            pixelX = sizePixels * .5f + mapX * perMetre;
            pixelY = sizePixels * .5f - mapY * perMetre;
        }

        public static void PixelToMap(float pixelX, float pixelY, float halfExtent, float sizePixels,
                                      out float mapX, out float mapY)
        {
            float metresPerPixel = 2f * halfExtent / sizePixels;
            mapX = (pixelX - sizePixels * .5f) * metresPerPixel;
            mapY = (sizePixels * .5f - pixelY) * metresPerPixel;
        }

        public static bool Inside(float mapX, float mapY, float halfExtent) =>
            MathF.Abs(mapX) <= halfExtent && MathF.Abs(mapY) <= halfExtent;

        /// <summary>
        /// Keeps a map point on the square. A point already inside (less the inset) is returned as it is and the
        /// result is false. A point outside slides in along the line to the centre, so it sits on the edge at its
        /// bearing, and the result is true. The inset leaves room for the marker's own size.
        /// </summary>
        public static bool ClampToEdge(float mapX, float mapY, float halfExtent, float inset,
                                       out float clampedX, out float clampedY)
        {
            float limit = halfExtent - inset;
            if (!(limit > 0)) throw new ArgumentOutOfRangeException(nameof(inset));
            float ax = MathF.Abs(mapX), ay = MathF.Abs(mapY);
            if (ax <= limit && ay <= limit) { clampedX = mapX; clampedY = mapY; return false; }
            float k = MathF.Min(limit / ax, limit / ay);
            clampedX = mapX * k;
            clampedY = mapY * k;
            return true;
        }

        /// <summary>Bearing from the map centre to a map point in degrees, 0 = up the map, clockwise.</summary>
        public static float Bearing(float mapX, float mapY) => MathF.Atan2(mapX, mapY) / Degrees;

        /// <summary>
        /// Takes label rectangles in order of priority and accepts each one that lies inside the square and overlaps
        /// no accepted rectangle and no reserved one. Rectangles are centre x, centre y, width, height in pixels.
        /// </summary>
        public static int AcceptLabels(float[] centreX, float[] centreY, float[] width, float[] height, int count,
                                       float sizePixels, float margin, float reservedHalf, bool[] accepted)
        {
            int kept = 0;
            for (int i = 0; i < count; i++)
            {
                accepted[i] = false;
                float hw = width[i] * .5f, hh = height[i] * .5f;
                if (centreX[i] - hw < margin || centreX[i] + hw > sizePixels - margin ||
                    centreY[i] - hh < margin || centreY[i] + hh > sizePixels - margin) continue;
                float mid = sizePixels * .5f;
                if (Overlap(centreX[i], centreY[i], hw, hh, mid, mid, reservedHalf, reservedHalf)) continue;
                bool clash = false;
                for (int j = 0; j < i && !clash; j++)
                    clash = accepted[j] && Overlap(centreX[i], centreY[i], hw, hh, centreX[j], centreY[j],
                                                   width[j] * .5f, height[j] * .5f);
                if (clash) continue;
                accepted[i] = true;
                kept++;
            }
            return kept;
        }

        static bool Overlap(float ax, float ay, float ahw, float ahh, float bx, float by, float bhw, float bhh) =>
            MathF.Abs(ax - bx) < ahw + bhw && MathF.Abs(ay - by) < ahh + bhh;
    }
}
