using System;

// Task 227: where the live heads at the Anděl turn are drawn.
//
// Vehicle heads: the four poles the street fixtures already draw for these
// four mapped signal nodes (Tools/Smichov/data/fixture-collisions.json, the
// 0.085 m signal pole boxes nearest each node). Reusing the poles means no
// second pole beside the first. The fixtures also draw a static three-lamp
// body on each pole; those four bodies overlap the live heads and must be
// left out of the fixtures pack before the live heads are shown (an
// integrator bake). Two static bodies (Radlická southbound and northbound)
// also face downstream of their mapped traffic direction; the live heads face
// the drivers using the OSM direction=forward tags.
//
// Walk heads: one new short pole at each end of each signalled crossing line,
// 1 m back from the mapped end node along the line, facing across the road.
// Positions are design choices from the mapped crossing lines.
namespace PragueDrive.Signals
{
    public static partial class AndelJunction
    {
        /// <summary>Existing fixture pole positions (x, z) for the four vehicle heads.</summary>
        public static readonly (string group, float x, float z, float fixtureYaw)[] FixturePoles =
        {
            ("RadlickaSouthbound", -218.640f, -0.454f, 173.525f),
            ("PlzenskaWestbound", -183.481f, -9.020f, 91.521f),
            ("PlzenskaEastbound", -228.618f, -33.583f, -96.414f),
            ("RadlickaNorthbound", -195.612f, -42.431f, -8.149f),
        };

        public const float WalkPoleSetback = 1f;

        public static HeadPose[] HeadPoses()
        {
            var poses = new HeadPose[Heads.Length + 2 * Crossings.Length];
            int k = 0;
            foreach (var h in Heads)
            {
                var pole = Array.Find(FixturePoles, p => p.group == h.Id);
                poses[k++] = new HeadPose(h.Id, false, pole.x, pole.z, h.FacesDeg,
                    $"fixture pole for OSM node {h.OsmNode}");
            }
            foreach (var c in Crossings)
            {
                var p = c.Points; int n = p.Length;
                for (int end = 0; end < 2; ++end)
                {
                    // End node, and the next node inwards along the line.
                    float ex = end == 0 ? p[0] : p[n - 2], ez = end == 0 ? p[1] : p[n - 1];
                    float ix = end == 0 ? p[2] : p[n - 4], iz = end == 0 ? p[3] : p[n - 3];
                    float dx = ex - ix, dz = ez - iz, l = MathF.Sqrt(dx * dx + dz * dz);
                    dx /= l; dz /= l;
                    // Face across the road, towards the far end of the crossing.
                    float fx = (end == 0 ? p[n - 2] : p[0]) - ex, fz = (end == 0 ? p[n - 1] : p[1]) - ez;
                    float faces = MathF.Atan2(fx, fz) * 180 / MathF.PI;
                    if (faces < 0) faces += 360;
                    poses[k++] = new HeadPose(c.Id, true, ex + dx * WalkPoleSetback, ez + dz * WalkPoleSetback, faces,
                        $"new walk pole, {(end == 0 ? "first" : "last")} node {c.Nodes[end == 0 ? 0 : c.Nodes.Length - 1]}");
                }
            }
            return poses;
        }
    }
}
