using System;

// Task 227: where the live heads at the Anděl turn are drawn.
//
// The vehicle heads share four retained fixture poles. The walk heads use
// the six pavement posts added by the same fixtures bake. OSM establishes
// crossing endpoints and traffic direction. These are fitted pole positions.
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

        /// <summary>Fitted positions of the near and far poles for each crossing.
        /// The fixture bake and SignalCycles check use these same footprints.</summary>
        public static readonly (float x, float z)[] WalkPoles =
        {
            (-221.061f, -6.632f), (-200.979f, -4.105f),
            (-196.313f, -38.166f), (-212.209f, -39.903f),
            (-190.239f, -9.490f), (-189.356f, -30.866f),
        };

        public static HeadPose[] HeadPoses()
        {
            var poses = new HeadPose[Heads.Length + 2 * Crossings.Length];
            int k = 0;
            foreach (var h in Heads)
            {
                var pole = Array.Find(FixturePoles, p => p.group == h.Id);
                // Short side mounts hold these two housings clear of the wire
                // supports seen from the mapped road and rail approaches.
                float arm = h.Id == "PlzenskaWestbound" ? .95f : h.Id == "RadlickaNorthbound" ? .45f : 0;
                poses[k++] = new HeadPose(h.Id, false, pole.x, pole.z, h.FacesDeg,
                    $"fixture pole for OSM node {h.OsmNode}", arm);
            }
            int walkPole = 0;
            foreach (var c in Crossings)
            {
                var p = c.Points;
                for (int end = 0; end < 2; ++end)
                {
                    var pole = WalkPoles[walkPole++];
                    float farX = end == 0 ? p[^2] : p[0], farZ = end == 0 ? p[^1] : p[1];
                    float faces = MathF.Atan2(farX - pole.x, farZ - pole.z) * 180 / MathF.PI;
                    if (faces < 0) faces += 360;
                    poses[k++] = new HeadPose(c.Id, true, pole.x, pole.z, faces,
                        $"fixture pole by OSM crossing node {c.Nodes[end == 0 ? 0 : c.Nodes.Length - 1]}");
                }
            }
            return poses;
        }
    }
}
