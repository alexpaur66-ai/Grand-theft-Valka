using System;
using System.Collections.Generic;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>One 48 m cell of grit: one vertex stream and four submeshes.</summary>
    internal sealed class GritMesh
    {
        internal readonly List<Vector3> Positions = new List<Vector3>(), Normals = new List<Vector3>();
        internal readonly List<Vector2> UV = new List<Vector2>();
        internal readonly List<uint> Colors = new List<uint>();   // r | g << 8 | b << 16 | a << 24, sRGB
        internal readonly List<int>[] Indices = { new List<int>(), new List<int>(), new List<int>(), new List<int>() };
        internal Vector3 Min = new Vector3(float.MaxValue), Max = new Vector3(float.MinValue);
        internal int CellX, CellZ;

        internal int Triangles { get { int n = 0; foreach (var i in Indices) n += i.Count / 3; return n; } }

        internal int Vertex(Vector3 p, Vector3 n, Vector2 uv, uint color)
        {
            Positions.Add(p); Normals.Add(n); UV.Add(uv); Colors.Add(color);
            Min = Vector3.Min(Min, p); Max = Vector3.Max(Max, p);
            return Positions.Count - 1;
        }

        // Wind a triangle so the front faces the way the vertex normals say.
        internal void Triangle(int sub, int a, int b, int c)
        {
            var cross = Vector3.Cross(Positions[b] - Positions[a], Positions[c] - Positions[a]);
            if (Vector3.Dot(cross, Normals[a] + Normals[b] + Normals[c]) >= 0) Indices[sub].AddRange(new[] { a, b, c });
            else Indices[sub].AddRange(new[] { a, c, b });
        }
    }

    /// <summary>
    /// Turns the placements into meshes: flat decals that follow the ground, tiny low-poly
    /// litter, bins and dumped items with vertex colours, and wall quads. Pure arithmetic,
    /// so the check can inspect it without a renderer.
    /// </summary>
    internal static class GritGeometry
    {
        internal const float ChunkSize = 48f;
        // Submesh order. Ground decals and wall pieces use different atlases and blending.
        internal const int Decals = 0, Solids = 1, WallHard = 2, WallSoft = 3;

        static float Hash(float x, float z, int s)
        {
            unchecked
            {
                uint h = (uint)((int)(x * 97.31f) * 374761393 + (int)(z * 83.17f) * 668265263 + s * 1442695041);
                h = (h ^ (h >> 13)) * 1274126177u;
                return ((h ^ (h >> 16)) & 0xFFFFFF) / 16777216f;
            }
        }

        internal static uint Pack(float r, float g, float b, float a = 1f)
        {
            uint Q(float v) => (uint)Math.Max(0, Math.Min(255, (int)(v * 255f + .5f)));
            return Q(r) | Q(g) << 8 | Q(b) << 16 | Q(a) << 24;
        }

        internal static GritMesh[] Build(StreetGrit grit, DistrictGround ground)
        {
            var cells = new SortedDictionary<long, GritMesh>();
            GritMesh Cell(Vector3 p)
            {
                int cx = (int)Floor(p.X / ChunkSize), cz = (int)Floor(p.Z / ChunkSize);
                long key = ((long)cx << 32) | (uint)(cz + 100000);
                if (!cells.TryGetValue(key, out var mesh)) cells.Add(key, mesh = new GritMesh { CellX = cx, CellZ = cz });
                return mesh;
            }
            foreach (var p in grit.Ground) Piece(Cell(p.Position), p, ground);
            foreach (var p in grit.Bins) Piece(Cell(p.Position), p, ground);
            foreach (var p in grit.Walls) Wall(Cell(p.Position), p);
            var result = new GritMesh[cells.Count];
            cells.Values.CopyTo(result, 0);
            return result;
        }

        static void Piece(GritMesh m, GritPiece p, DistrictGround ground)
        {
            if (StreetGrit.IsDecal(p.Kind)) Decal(m, p, ground);
            else Solid(m, p);
        }

        // ---------- Flat decals ----------
        static void Decal(GritMesh m, GritPiece p, DistrictGround ground)
        {
            GritAtlas.Rect(p.Kind, p.Variant, out float u0, out float v0, out float u1, out float v1);
            float w = p.Size.X, l = p.Size.Y;
            int nx = Math.Min(3, (int)Ceiling(w / 1f)), nz = Math.Min(3, (int)Ceiling(l / 1f));
            float sn = Sin(p.Yaw), cs = Cos(p.Yaw);
            // Slight height steps between decals so overlapping stains do not fight.
            float lift = StreetGrit.GroundLift + .0012f * (int)(Hash(p.Position.X, p.Position.Z, 3) * 4);
            float tone = .8f + .25f * Hash(p.Position.X, p.Position.Z, 4);
            float alpha = p.Kind == GritKind.Flyer || p.Kind == GritKind.Gum || p.Kind == GritKind.Butts ? 1f : .75f + .25f * Hash(p.Position.X, p.Position.Z, 5);
            uint color = Pack(tone, tone, tone, alpha);
            var index = new int[(nx + 1) * (nz + 1)];
            for (int i = 0; i <= nx; i++)
                for (int j = 0; j <= nz; j++)
                {
                    float fu = i / (float)nx, fv = j / (float)nz;
                    float u = (fu - .5f) * w, v = (fv - .5f) * l;
                    float x = p.Position.X + u * cs + v * sn, z = p.Position.Z - u * sn + v * cs;
                    float y = ground.Contains(x, z) ? ground.Sample(x, z).Height : p.Position.Y;
                    // A decal never dips below the ground at its centre.
                    index[i * (nz + 1) + j] = m.Vertex(new Vector3(x, y + lift, z), Vector3.UnitY,
                        new Vector2(u0 + (u1 - u0) * fu, v0 + (v1 - v0) * fv), color);
                }
            for (int i = 0; i < nx; i++)
                for (int j = 0; j < nz; j++)
                {
                    int a = index[i * (nz + 1) + j], b = index[(i + 1) * (nz + 1) + j], c = index[(i + 1) * (nz + 1) + j + 1], d = index[i * (nz + 1) + j + 1];
                    m.Triangle(Decals, a, b, c);
                    m.Triangle(Decals, a, c, d);
                }
        }

        // ---------- Wall quads ----------
        static void Wall(GritMesh m, GritPiece p)
        {
            GritAtlas.Rect(p.Kind, p.Variant, out float u0, out float v0, out float u1, out float v1);
            var right = new Vector3(Cos(p.Yaw), 0, -Sin(p.Yaw)) * (p.Size.X * .5f);
            var up = new Vector3(0, p.Size.Y * .5f, 0);
            float tone = .85f + .2f * Hash(p.Position.X, p.Position.Z, 6);
            uint color = Pack(tone, tone, tone, StreetGrit.IsSoftWall(p.Kind) ? .9f : 1f);
            int sub = StreetGrit.IsSoftWall(p.Kind) ? WallSoft : WallHard;
            int a = m.Vertex(p.Position - right - up, p.Normal, new Vector2(u0, v0), color);
            int b = m.Vertex(p.Position + right - up, p.Normal, new Vector2(u1, v0), color);
            int c = m.Vertex(p.Position + right + up, p.Normal, new Vector2(u1, v1), color);
            int d = m.Vertex(p.Position - right + up, p.Normal, new Vector2(u0, v1), color);
            m.Triangle(sub, a, b, c);
            m.Triangle(sub, a, c, d);
        }

        // ---------- Solid primitives ----------
        static Vector3 Forward(float yaw) => new Vector3(Sin(yaw), 0, Cos(yaw));
        static Vector3 Right(float yaw) => new Vector3(Cos(yaw), 0, -Sin(yaw));

        static void Box(GritMesh m, Vector3 centre, Vector3 ex, Vector3 ey, Vector3 ez, uint color)
        {
            // ex, ey, ez are half-extent vectors.
            var axes = new[] { ex, ey, ez };
            for (int axis = 0; axis < 3; axis++)
                for (int sign = -1; sign <= 1; sign += 2)
                {
                    var n = axes[axis] * sign;
                    var normal = Vector3.Normalize(n);
                    var u = axes[(axis + 1) % 3]; var v = axes[(axis + 2) % 3];
                    var c = centre + n;
                    int i0 = m.Vertex(c - u - v, normal, Vector2.Zero, color), i1 = m.Vertex(c + u - v, normal, Vector2.Zero, color);
                    int i2 = m.Vertex(c + u + v, normal, Vector2.Zero, color), i3 = m.Vertex(c - u + v, normal, Vector2.Zero, color);
                    m.Triangle(Solids, i0, i1, i2);
                    m.Triangle(Solids, i0, i2, i3);
                }
        }

        // A tube or cone along an axis from -length/2 to +length/2, with end caps.
        static void Tube(GritMesh m, Vector3 centre, Vector3 axis, float r0, float r1, float length, int sides, uint color, bool caps = true)
        {
            axis = Vector3.Normalize(axis);
            var side = Math.Abs(axis.Y) > .9f ? Vector3.UnitX : Vector3.UnitY;
            var a = Vector3.Normalize(Vector3.Cross(axis, side)); var b = Vector3.Cross(axis, a);
            var lo = new int[sides]; var hi = new int[sides];
            for (int i = 0; i < sides; i++)
            {
                float t = i / (float)sides * 2 * PI;
                var radial = a * Cos(t) + b * Sin(t);
                var normal = Vector3.Normalize(radial * length - axis * (r1 - r0));
                lo[i] = m.Vertex(centre - axis * (length * .5f) + radial * r0, normal, Vector2.Zero, color);
                hi[i] = m.Vertex(centre + axis * (length * .5f) + radial * r1, normal, Vector2.Zero, color);
            }
            for (int i = 0; i < sides; i++)
            {
                int j = (i + 1) % sides;
                m.Triangle(Solids, lo[i], lo[j], hi[j]);
                m.Triangle(Solids, lo[i], hi[j], hi[i]);
            }
            if (!caps) return;
            for (int end = 0; end < 2; end++)
            {
                var n = end == 0 ? -axis : axis;
                var c = centre + n * (length * .5f);
                int ci = m.Vertex(c, n, Vector2.Zero, color);
                var ring = new int[sides];
                for (int i = 0; i < sides; i++)
                {
                    float t = i / (float)sides * 2 * PI;
                    ring[i] = m.Vertex(c + (a * Cos(t) + b * Sin(t)) * (end == 0 ? r0 : r1), n, Vector2.Zero, color);
                }
                for (int i = 0; i < sides; i++) m.Triangle(Solids, ci, ring[i], ring[(i + 1) % sides]);
            }
        }

        // A lumpy ellipsoid: crumpled paper or a bag of rubbish.
        static void Blob(GritMesh m, Vector3 centre, Vector3 radii, float yaw, int rings, int segments, float lumpiness, int seed, uint color)
        {
            var right = Right(yaw); var fwd = Forward(yaw);
            var grid = new int[rings + 1, segments];
            var pts = new Vector3[rings + 1, segments];
            for (int r = 0; r <= rings; r++)
                for (int s = 0; s < segments; s++)
                {
                    float phi = r / (float)rings * PI, th = s / (float)segments * 2 * PI;
                    float lump = 1 + lumpiness * (Hash(r * 7 + seed, s * 3 + seed, seed) - .5f) * 2;
                    if (r == 0 || r == rings) lump = 1;
                    var local = new Vector3(Sin(phi) * Cos(th) * radii.X, Cos(phi) * radii.Y, Sin(phi) * Sin(th) * radii.Z) * lump;
                    pts[r, s] = centre + right * local.X + Vector3.UnitY * local.Y + fwd * local.Z;
                }
            for (int r = 0; r <= rings; r++)
                for (int s = 0; s < segments; s++)
                {
                    var n = Vector3.Normalize(pts[r, s] - centre + Vector3.UnitY * 1e-3f);
                    grid[r, s] = m.Vertex(pts[r, s], n, Vector2.Zero, color);
                }
            for (int r = 0; r < rings; r++)
                for (int s = 0; s < segments; s++)
                {
                    int s2 = (s + 1) % segments;
                    m.Triangle(Solids, grid[r, s], grid[r + 1, s], grid[r + 1, s2]);
                    m.Triangle(Solids, grid[r, s], grid[r + 1, s2], grid[r, s2]);
                }
        }

        static readonly float[][] CanColours = { new[] { .72f, .09f, .09f }, new[] { .70f, .72f, .75f }, new[] { .10f, .25f, .65f }, new[] { .10f, .50f, .25f } };
        static readonly float[][] CupColours = { new[] { .92f, .92f, .90f }, new[] { .55f, .38f, .22f }, new[] { .85f, .20f, .18f }, new[] { .20f, .30f, .60f } };
        static readonly float[][] BoxColours = { new[] { .92f, .90f, .84f }, new[] { .62f, .45f, .28f }, new[] { .80f, .78f, .70f }, new[] { .78f, .25f, .20f } };
        static readonly float[][] PaperColours = { new[] { .90f, .88f, .80f }, new[] { .62f, .62f, .60f }, new[] { .93f, .86f, .55f }, new[] { .90f, .70f, .72f } };
        static readonly float[][] BagColours = { new[] { .86f, .86f, .84f }, new[] { .18f, .32f, .68f }, new[] { .05f, .05f, .06f }, new[] { .78f, .76f, .52f } };
        static readonly float[][] BottleColours = { new[] { .10f, .38f, .17f }, new[] { .70f, .82f, .82f }, new[] { .30f, .16f, .06f }, new[] { .20f, .32f, .62f } };

        static uint Tone(float[] c, float x, float z, int s, float spread = .12f)
        {
            float k = 1 - spread + 2 * spread * Hash(x, z, s);
            return Pack(c[0] * k, c[1] * k, c[2] * k);
        }

        static void Solid(GritMesh m, GritPiece p)
        {
            var pos = p.Position;
            float x = pos.X, z = pos.Z;
            var fwd = Forward(p.Yaw); var right = Right(p.Yaw);
            switch (p.Kind)
            {
                case GritKind.Can:
                {
                    float squash = p.Variant == 3 ? .6f : 1f;
                    var color = Tone(CanColours[p.Variant % 4], x, z, 1);
                    Tube(m, pos + Vector3.UnitY * (.033f * squash), fwd, .033f * squash, .033f * squash, .12f, 8, color);
                    break;
                }
                case GritKind.Cup:
                {
                    var color = Tone(CupColours[p.Variant % 4], x, z, 2);
                    if (p.Variant % 2 == 1)
                        Tube(m, pos + Vector3.UnitY * .055f, Vector3.UnitY, .028f, .04f, .11f, 8, color);
                    else
                        Tube(m, pos + Vector3.UnitY * .04f, Vector3.Normalize(fwd + Vector3.UnitY * .08f), .028f, .04f, .11f, 8, color);
                    break;
                }
                case GritKind.TakeawayBox:
                {
                    var color = Tone(BoxColours[p.Variant % 4], x, z, 3);
                    float w = p.Size.X * .5f, l = p.Size.Y * .5f;
                    Box(m, pos + Vector3.UnitY * .02f, right * w, Vector3.UnitY * .02f, fwd * l, color);
                    // The lid, hinged open and tipped back.
                    var lid = Vector3.Normalize(fwd * .8f + Vector3.UnitY * .6f);
                    Box(m, pos + fwd * (l + .04f) + Vector3.UnitY * .06f, right * w, lid * .008f, Vector3.Cross(lid, right) * (l * .9f), color);
                    break;
                }
                case GritKind.Paper:
                    Blob(m, pos + Vector3.UnitY * (p.Size.X * .28f), new Vector3(p.Size.X * .5f, p.Size.X * .3f, p.Size.Y * .5f), p.Yaw, 3, 6, .3f,
                         (int)(x * 13 + z * 7), Tone(PaperColours[p.Variant % 4], x, z, 4, .08f));
                    break;
                case GritKind.Bag:
                {
                    bool heaped = pos.Y > p.Base + .2f;
                    float ry = p.Size.X * (heaped ? .34f : .22f);
                    var c = pos + (heaped ? Vector3.Zero : Vector3.UnitY * (ry * .7f));
                    Blob(m, c, new Vector3(p.Size.X * .5f, ry, p.Size.Y * .5f), p.Yaw, 4, 8, .22f, (int)(x * 11 + z * 5),
                         Tone(BagColours[p.Variant % 4], x, z, 5, .06f));
                    break;
                }
                case GritKind.Bottle:
                {
                    var color = Tone(BottleColours[p.Variant % 4], x, z, 6);
                    var axis = fwd;
                    Tube(m, pos + Vector3.UnitY * .035f - axis * .03f, axis, .035f, .035f, .16f, 8, color);
                    Tube(m, pos + Vector3.UnitY * .035f + axis * .095f, axis, .035f, .013f, .06f, 8, color);
                    Tube(m, pos + Vector3.UnitY * .035f + axis * .13f, axis, .015f, .015f, .02f, 6, Pack(.9f, .9f, .9f));
                    break;
                }
                case GritKind.Mattress:
                {
                    uint cloth = p.Variant == 0 ? Pack(.78f, .76f, .70f) : Pack(.45f, .52f, .64f);
                    uint stripe = p.Variant == 0 ? Pack(.55f, .52f, .45f) : Pack(.30f, .34f, .45f);
                    float w = p.Size.X * .5f, l = p.Size.Y * .5f;
                    Box(m, pos + Vector3.UnitY * .09f, right * w, Vector3.UnitY * .09f, fwd * l, cloth);
                    for (int i = -2; i <= 2; i++)
                        Box(m, pos + Vector3.UnitY * .182f + fwd * (i * l * .38f), right * (w * .98f), Vector3.UnitY * .004f, fwd * .02f, stripe);
                    break;
                }
                case GritKind.CardboardBox:
                {
                    float height = p.Variant == 0 ? .03f : .12f + .14f * Hash(x, z, 7);
                    var color = Tone(BoxColours[1], x, z, 8, .1f);
                    Box(m, pos + Vector3.UnitY * height, right * (p.Size.X * .5f), Vector3.UnitY * height, fwd * (p.Size.Y * .5f), color);
                    if (p.Variant == 1)
                        Box(m, pos + Vector3.UnitY * (height * 2 + .002f), right * (p.Size.X * .06f), Vector3.UnitY * .002f, fwd * (p.Size.Y * .5f), Pack(.82f, .72f, .5f));
                    break;
                }
                case GritKind.Bin:
                    Bin(m, p);
                    break;
            }
        }

        static void Bin(GritMesh m, GritPiece p)
        {
            var pos = p.Position; float r = p.Size.X, h = p.Size.Y;
            var right = Right(p.Yaw); var fwd = Forward(p.Yaw);
            if (p.Variant == 0)
            {
                // A round street bin: dark green steel, a band and a rimmed lid.
                Tube(m, pos + Vector3.UnitY * (h * .5f - .03f), Vector3.UnitY, r, r, h - .06f, 12, Pack(.13f, .20f, .16f));
                Tube(m, pos + Vector3.UnitY * (h * .55f), Vector3.UnitY, r + .008f, r + .008f, .06f, 12, Pack(.45f, .47f, .46f), false);
                Tube(m, pos + Vector3.UnitY * (h - .03f), Vector3.UnitY, r + .02f, r + .02f, .06f, 12, Pack(.10f, .15f, .12f));
            }
            else if (p.Variant == 1)
            {
                Box(m, pos + Vector3.UnitY * (h * .5f), right * (r * .95f), Vector3.UnitY * (h * .5f - .03f), fwd * (r * .95f), Pack(.10f, .27f, .15f));
                Box(m, pos + Vector3.UnitY * (h - .03f), right * (r * 1.02f), Vector3.UnitY * .03f, fwd * (r * 1.02f), Pack(.07f, .17f, .10f));
                Box(m, pos + Vector3.UnitY * (h * .2f), right * (r * 1.0f), Vector3.UnitY * .03f, fwd * (r * 1.0f), Pack(.3f, .3f, .3f));
            }
            else
            {
                // A grey wheelie bin: tapered body, flat hinged lid, two wheels.
                Tube(m, pos + Vector3.UnitY * (h * .5f - .03f), Vector3.UnitY, r * .8f, r, h - .06f, 8, Pack(.30f, .33f, .34f));
                Box(m, pos + Vector3.UnitY * (h - .02f) - fwd * .02f, right * (r * 1.04f), Vector3.UnitY * .03f, fwd * (r * 1.1f), Pack(.18f, .20f, .20f));
                Box(m, pos + right * (r * .85f) + Vector3.UnitY * .08f - fwd * (r * .5f), right * .02f, Vector3.UnitY * .08f, fwd * .08f, Pack(.05f, .05f, .05f));
                Box(m, pos - right * (r * .85f) + Vector3.UnitY * .08f - fwd * (r * .5f), right * .02f, Vector3.UnitY * .08f, fwd * .08f, Pack(.05f, .05f, .05f));
            }
        }
    }
}
