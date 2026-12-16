using System;
using static System.MathF;

namespace PragueDrive
{
    // Clip each route segment to the visible north-up rectangle before drawing it.
    // Clamping both endpoints independently creates phantom lines along the border.
    internal static class MapStroke
    {
        internal static bool Clip(float width, float height, ref float x0, ref float y0,
                                  ref float x1, ref float y1)
        {
            if (!(width > 0 && height > 0)) return false;
            float dx = x1 - x0, dy = y1 - y0;
            if (!float.IsFinite(dx) || !float.IsFinite(dy) || (dx == 0 && dy == 0)) return false;
            float first = 0, last = 1;
            if (!Range(x0, dx, width, ref first, ref last) ||
                !Range(y0, dy, height, ref first, ref last)) return false;
            x1 = Math.Clamp(x0 + dx * last, 0, width);
            y1 = Math.Clamp(y0 + dy * last, 0, height);
            x0 = Math.Clamp(x0 + dx * first, 0, width);
            y0 = Math.Clamp(y0 + dy * first, 0, height);
            return true;
        }

        static bool Range(float start, float delta, float size, ref float first, ref float last)
        {
            if (delta == 0) return start >= 0 && start <= size;
            float a = -start / delta, b = (size - start) / delta;
            first = Max(first, Min(a, b));
            last = Min(last, Max(a, b));
            return first < last;
        }
    }
}
