using System.Collections.Generic;
using System.Numerics;

namespace PragueDrive
{
    /// <summary>
    /// Stand-in for the paving the street bake has not produced yet. Only compiled into
    /// the PREBAKE variant: points within HalfWidth of a new centreline read as asphalt.
    /// The production variant leaves Wayfinding's ground test untouched.
    /// </summary>
    static class PreBake
    {
        public const float HalfWidth = 2.75f; // design value, inside the 2.5 m snap plus margin
        public static readonly List<(Vector2 a, Vector2 b)> Segments = new();

        public static DriveSurfaceKind Kind(DistrictGround ground, float x, float z)
        {
            var p = new Vector2(x, z);
            foreach (var (a, b) in Segments)
            {
                var d = b - a;
                float t = System.MathF.Max(0, System.MathF.Min(1, Vector2.Dot(p - a, d) / d.LengthSquared()));
                if (Vector2.DistanceSquared(p, a + t * d) <= HalfWidth * HalfWidth) return DriveSurfaceKind.Asphalt;
            }
            return ground.Sample(x, z).Kind;
        }
    }
}
