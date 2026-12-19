using System;

namespace PragueDrive
{
    // CPU dents for a car body mesh. A port of the deformation loop in
    // SoftMeshLight (JohannHotzel/soft-mesh, MIT, see THIRD-PARTY.md): every
    // vertex within a radius of the impact point is pushed along the impact
    // direction by an amount that falls off with a smoothstep.
    //
    // Differences from the original, all deliberate:
    //  * no UnityEngine types, so the maths runs in the dotnet checks;
    //  * synchronous and in place on preallocated arrays (no Task.Run, no
    //    per-hit allocation), which keeps a hit free of garbage and of
    //    thread races;
    //  * total travel of any vertex from its rest position is capped at
    //    MaxTravel and each hit pushes a vertex in less the closer it is to
    //    the cap, so repeated hits crumple the panel rather than driving
    //    spikes through the cabin;
    //  * normals are tilted analytically from the dent profile instead of
    //    calling RecalculateNormals, which would shade the seams of a
    //    mesh with split vertices differently from the rest of the car;
    //  * depth and radius scale with the impact, with a minimum impact.
    //
    // Positions and normals are interleaved x, y, z floats in the body's
    // local space. All numbers marked "design" are tuning values, not
    // measurements.
    public sealed class DentModel
    {
        /// <summary>Smallest normalised impact that dents (DriveModel.Impact is inward speed / 8 m/s, so 0.25 is 2 m/s). Design.</summary>
        public const float MinImpact = .25f;
        /// <summary>Largest distance any vertex may sit from its rest position, in metres. Design.</summary>
        public const float MaxTravel = .12f;
        /// <summary>Depth at the centre of one hit: MinDepth at MinImpact up to MaxDepth at full impact, in metres. Design.</summary>
        public const float MinDepth = .025f, MaxDepth = .09f;
        /// <summary>Radius of one hit in metres. Design. The floor keeps the slope shallow so a dent reads as a dent, not a spike.</summary>
        public const float MinRadius = .4f, MaxRadius = .8f;
        /// <summary>Largest slope one hit can add to the surface (smoothstep peak 1.5 over the radius).</summary>
        public const float MaxSlopePerHit = 1.5f * MaxDepth / MinRadius;

        readonly float[] rest, restNormals;

        /// <summary>Live positions (x, y, z per vertex). Upload these to the mesh after Apply.</summary>
        public readonly float[] Positions;
        /// <summary>Live normals, or null when the mesh had none.</summary>
        public readonly float[] Normals;
        public int VertexCount { get; }
        /// <summary>Hits that moved at least one vertex since the last Reset.</summary>
        public int Dents { get; private set; }

        public DentModel(float[] positions, float[] normals = null)
        {
            if (positions == null || positions.Length == 0 || positions.Length % 3 != 0)
                throw new ArgumentException("Positions must be x, y, z triples.", nameof(positions));
            if (normals != null && normals.Length != positions.Length)
                throw new ArgumentException("Normals must match positions.", nameof(normals));
            VertexCount = positions.Length / 3;
            rest = (float[])positions.Clone();
            Positions = (float[])positions.Clone();
            if (normals != null)
            {
                restNormals = (float[])normals.Clone();
                Normals = (float[])normals.Clone();
            }
        }

        /// <summary>Restore the rest shape. No allocation.</summary>
        public void Reset()
        {
            Array.Copy(rest, Positions, rest.Length);
            if (Normals != null) Array.Copy(restNormals, Normals, restNormals.Length);
            Dents = 0;
        }

        /// <summary>Largest distance of any vertex from rest, in metres.</summary>
        public float MaxDisplacement()
        {
            float best = 0;
            for (int i = 0; i < rest.Length; i += 3)
            {
                float x = Positions[i] - rest[i], y = Positions[i + 1] - rest[i + 1], z = Positions[i + 2] - rest[i + 2];
                best = Math.Max(best, (float)Math.Sqrt(x * x + y * y + z * z));
            }
            return best;
        }

        /// <summary>
        /// Dent the body around a point. The point and the push direction are in the body's local space; the
        /// direction points into the body. Impact is normalised (1 = a hard hit). Returns the vertices moved.
        /// Allocates nothing.
        /// </summary>
        public int Apply(float px, float py, float pz, float dx, float dy, float dz, float impact)
        {
            if (!(impact >= MinImpact) || float.IsInfinity(impact)) return 0;
            if (!Finite(px) || !Finite(py) || !Finite(pz) || !Finite(dx) || !Finite(dy) || !Finite(dz)) return 0;
            float len = (float)Math.Sqrt(dx * dx + dy * dy + dz * dz);
            if (len < 1e-6f) return 0;
            dx /= len; dy /= len; dz /= len;

            float t = Math.Min(1f, (impact - MinImpact) / (1f - MinImpact));
            float depth = MinDepth + (MaxDepth - MinDepth) * t;
            float radius = MinRadius + (MaxRadius - MinRadius) * t;
            float r2 = radius * radius;
            int moved = 0;
            for (int i = 0; i < Positions.Length; i += 3)
            {
                float vx = Positions[i] - px, vy = Positions[i + 1] - py, vz = Positions[i + 2] - pz;
                float d2 = vx * vx + vy * vy + vz * vz;
                if (d2 >= r2) continue;
                float dist = (float)Math.Sqrt(d2);
                float s = 1f - dist / radius;          // 1 at the centre, 0 at the edge
                float w = s * s * (3f - 2f * s);       // smoothstep, as in SoftMeshLight
                // A vertex that has already given way pushes in less each time, so repeated hits
                // crumple towards the cap smoothly instead of building a steep wall at its edge.
                float ox = Positions[i] - rest[i], oy = Positions[i + 1] - rest[i + 1], oz = Positions[i + 2] - rest[i + 2];
                float spent = (float)Math.Sqrt(ox * ox + oy * oy + oz * oz);
                float push = depth * w * Math.Max(0f, 1f - spent / MaxTravel);
                float x = Positions[i] + dx * push, y = Positions[i + 1] + dy * push, z = Positions[i + 2] + dz * push;

                // Hard cap on the distance from rest, as a safety net.
                float tx = x - rest[i], ty = y - rest[i + 1], tz = z - rest[i + 2];
                float travel = (float)Math.Sqrt(tx * tx + ty * ty + tz * tz);
                if (travel > MaxTravel)
                {
                    float k = MaxTravel / travel;
                    x = rest[i] + tx * k; y = rest[i + 1] + ty * k; z = rest[i + 2] + tz * k;
                }
                Positions[i] = x; Positions[i + 1] = y; Positions[i + 2] = z;
                moved++;

                if (Normals != null)
                {
                    // Heightfield normal of a dent of depth D*S(r): tilt towards the centre by |D*S'(r)|.
                    float along = vx * dx + vy * dy + vz * dz;
                    float rx = vx - along * dx, ry = vy - along * dy, rz = vz - along * dz;
                    float rl = (float)Math.Sqrt(rx * rx + ry * ry + rz * rz);
                    if (rl > 1e-4f)
                    {
                        float slope = depth * 6f * s * (1f - s) / radius;
                        float nx = Normals[i] - rx / rl * slope, ny = Normals[i + 1] - ry / rl * slope, nz = Normals[i + 2] - rz / rl * slope;
                        float nl = (float)Math.Sqrt(nx * nx + ny * ny + nz * nz);
                        if (nl > 1e-6f)
                        {
                            Normals[i] = nx / nl; Normals[i + 1] = ny / nl; Normals[i + 2] = nz / nl;
                        }
                    }
                }
            }
            if (moved > 0) Dents++;
            return moved;
        }

        static bool Finite(float v) => !float.IsNaN(v) && !float.IsInfinity(v);
    }
}
