using System;

namespace PragueDrive
{
    /// <summary>
    /// North-up 2D camera for browsing the free-drive map. World metres: +X east, +Z north.
    /// Screen pixels: +X right, +Y down, origin top-left. It only changes the view; it never steers or moves the GT.
    /// Invalid input (NaN, infinity, non-positive sizes or factors) is ignored and reported by a false return.
    /// </summary>
    public sealed class MapCamera
    {
        public const float DefaultMaxPixelsPerMetre = 8f;

        readonly float west, east, south, north;
        float width, height, scale, centreX, centreZ, maxScale = DefaultMaxPixelsPerMetre;
        bool fitted = true, dragging;
        float dragX, dragY;

        public MapCamera(float west, float east, float south, float north)
        {
            if (!Finite(west) || !Finite(east) || !Finite(south) || !Finite(north) || east <= west || north <= south)
                throw new ArgumentException("Map bounds must be finite with east > west and north > south.");
            this.west = west; this.east = east; this.south = south; this.north = north;
            centreX = (west + east) * .5f;
            centreZ = (south + north) * .5f;
        }

        /// <summary>Camera over the FreeDriveMap bounds.</summary>
        public static MapCamera ForFreeDriveMap() =>
            new MapCamera(FreeDriveMap.West, FreeDriveMap.East, FreeDriveMap.South, FreeDriveMap.North);

        public float ViewportWidth => width;
        public float ViewportHeight => height;
        public bool HasViewport => width > 0 && height > 0;
        public float PixelsPerMetre => scale;
        public float CentreX => centreX;
        public float CentreZ => centreZ;
        public bool IsFitted => fitted;
        public bool IsDragging => dragging;
        public float MaxPixelsPerMetre => maxScale;
        /// <summary>Smallest scale: the whole map just fits. Zero until a viewport is set.</summary>
        public float MinPixelsPerMetre => HasViewport ? FitScale() : 0;
        public float VisibleWest => centreX - width * .5f / scale;
        public float VisibleEast => centreX + width * .5f / scale;
        public float VisibleSouth => centreZ - height * .5f / scale;
        public float VisibleNorth => centreZ + height * .5f / scale;

        /// <summary>Sets the pixel size of the map area. While fitted the map is refitted, otherwise the centre is kept.</summary>
        public bool SetViewport(float pixelWidth, float pixelHeight)
        {
            if (!Finite(pixelWidth) || !Finite(pixelHeight) || pixelWidth < 1 || pixelHeight < 1) return false;
            width = pixelWidth; height = pixelHeight;
            if (fitted || scale <= 0) Fit(); else Apply(scale, centreX, centreZ);
            return true;
        }

        public bool SetMaxPixelsPerMetre(float value)
        {
            if (!Finite(value) || value <= 0) return false;
            maxScale = value;
            if (HasViewport) Apply(scale, centreX, centreZ);
            return true;
        }

        /// <summary>Shows the whole map, centred. Also the reset.</summary>
        public void Fit()
        {
            dragging = false;
            if (!HasViewport) return;
            fitted = true;
            centreX = (west + east) * .5f;
            centreZ = (south + north) * .5f;
            scale = FitScale();
        }

        public void Reset() => Fit();

        /// <summary>Multiplies the scale by factor, keeping the world point under the pointer still where the clamp allows.</summary>
        public bool ZoomAt(float factor, float pixelX, float pixelY)
        {
            if (!HasViewport || !Finite(factor) || factor <= 0 || !Finite(pixelX) || !Finite(pixelY)) return false;
            float wx = centreX + (pixelX - width * .5f) / scale;
            float wz = centreZ - (pixelY - height * .5f) / scale;
            float s = Clamp(scale * factor, FitScale(), maxScale);
            Apply(s, wx - (pixelX - width * .5f) / s, wz + (pixelY - height * .5f) / s);
            return true;
        }

        /// <summary>Wheel steps: each step zooms by 1.25 (negative steps zoom out).</summary>
        public bool ZoomStepsAt(float steps, float pixelX, float pixelY)
        {
            if (!Finite(steps) || Math.Abs(steps) > 64) return false;
            return ZoomAt(MathF.Pow(1.25f, steps), pixelX, pixelY);
        }

        public bool BeginDrag(float pixelX, float pixelY)
        {
            if (!HasViewport || !Finite(pixelX) || !Finite(pixelY)) return false;
            dragging = true; dragX = pixelX; dragY = pixelY;
            return true;
        }

        /// <summary>Moves the map with the pointer: the world point grabbed at BeginDrag stays under it.</summary>
        public bool DragTo(float pixelX, float pixelY)
        {
            if (!dragging || !Finite(pixelX) || !Finite(pixelY)) return false;
            bool ok = PanByPixels(pixelX - dragX, pixelY - dragY);
            dragX = pixelX; dragY = pixelY;
            return ok;
        }

        public void EndDrag() => dragging = false;

        /// <summary>Pointer moved by (dx, dy) pixels: the map follows it, so the centre moves west and, for a downward drag, north.</summary>
        public bool PanByPixels(float dx, float dy)
        {
            if (!HasViewport || !Finite(dx) || !Finite(dy)) return false;
            Apply(scale, centreX - dx / scale, centreZ + dy / scale);
            return true;
        }

        public bool CenterOn(float x, float z)
        {
            if (!HasViewport || !Finite(x) || !Finite(z)) return false;
            Apply(scale, x, z);
            return true;
        }

        /// <summary>Centres on the player. A positive pixelsPerMetre also sets that scale (clamped); 0 keeps the current one.</summary>
        public bool CenterOnPlayer(float x, float z, float pixelsPerMetre = 0)
        {
            if (!HasViewport || !Finite(x) || !Finite(z) || !Finite(pixelsPerMetre) || pixelsPerMetre < 0) return false;
            Apply(pixelsPerMetre > 0 ? Clamp(pixelsPerMetre, FitScale(), maxScale) : scale, x, z);
            return true;
        }

        public bool WorldToScreen(float x, float z, out float pixelX, out float pixelY)
        {
            pixelX = pixelY = 0;
            if (!HasViewport || !Finite(x) || !Finite(z)) return false;
            pixelX = width * .5f + (x - centreX) * scale;
            pixelY = height * .5f - (z - centreZ) * scale;
            return true;
        }

        public bool ScreenToWorld(float pixelX, float pixelY, out float x, out float z)
        {
            x = z = 0;
            if (!HasViewport || !Finite(pixelX) || !Finite(pixelY)) return false;
            x = centreX + (pixelX - width * .5f) / scale;
            z = centreZ - (pixelY - height * .5f) / scale;
            return true;
        }

        float FitScale() => MathF.Min(width / (east - west), height / (north - south));

        // Clamp so the view stays over the map. An axis that is wider than the map is centred on it.
        void Apply(float s, float cx, float cz)
        {
            scale = Clamp(s, FitScale(), Math.Max(maxScale, FitScale()));
            centreX = ClampAxis(cx, west, east, width / scale);
            centreZ = ClampAxis(cz, south, north, height / scale);
            fitted = scale <= FitScale() * 1.000001f;
        }

        static float ClampAxis(float c, float lo, float hi, float span)
        {
            if (span >= hi - lo) return (lo + hi) * .5f;
            return Clamp(c, lo + span * .5f, hi - span * .5f);
        }

        static float Clamp(float v, float lo, float hi) => v < lo ? lo : v > hi ? hi : v;
        static bool Finite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
    }
}
