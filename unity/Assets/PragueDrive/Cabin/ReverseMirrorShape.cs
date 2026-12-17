using System;
using System.Collections.Generic;
using System.Numerics;

namespace PragueDrive
{
    // The crossover's interior rear-view mirror: geometry and the matching
    // planar-reflection lens, in the suspended body frame (metres, +X right,
    // +Y up, +Z forward). Pure maths so the .NET check and the Python audit
    // read the same numbers as the game. See Tools/Cabin/ReverseView.
    static class ReverseMirrorShape
    {
        // The design eye shared with the crossover's seat camera.
        internal static readonly Vector3 Eye = new Vector3(-.37065f, 1.1982f, .24705f);
        // Glass centre. The crossover's eye is only 0.15 m behind the top of
        // the windscreen, so the mirror hangs from a button on the glass
        // rather than from the roof, where it would sit above the seat view.
        internal static readonly Vector3 Centre = new Vector3(-.170f, 1.255f, .548f);
        // Aim just left of the middle of the rear window, clearing the
        // bench without losing the road and a passing car's front lamps.
        internal static readonly Vector3 Aim = new Vector3(-.080f, 1.20f, -1.58f);
        // Button fitted to the inside of the baked windscreen at its rake.
        internal static readonly Vector3 Mount = new Vector3(-.170f, 1.3096f, .555f);
        internal const float MountPitch = 33.9f;
        internal const float GlassWidth = .192f, GlassHeight = .048f;
        internal const float Rim = .008f, Depth = .012f, Inset = .002f;
        internal const float StemRadius = .006f;
        internal const int Columns = 12, Rows = 4;
        // Image size of the live view. Same width as the GT mirror.
        internal const int Width = 384;
        internal const float Margin = .02f;

        internal static readonly Vector3 Normal =
            Vector3.Normalize(Vector3.Normalize(Eye - Centre) + Vector3.Normalize(Aim - Centre));
        internal static readonly Vector3 VirtualEye =
            Eye - 2 * Vector3.Dot(Eye - Centre, Normal) * Normal;
        internal static readonly Vector3 LensForward = FitForward();
        static readonly Vector2 Tangents = FitFrustum();
        internal static readonly float HorizontalFov = (float)(2 * Math.Atan(Tangents.X) * 180 / Math.PI);
        // Keep the render dimensions even and map against their exact aspect.
        internal static readonly int Height = 2 * (int)Math.Round(Width * Tangents.Y / Tangents.X / 2);
        static readonly float TanY = Tangents.X * Height / Width;
        internal static readonly float VerticalFov = (float)(2 * Math.Atan(TanY) * 180 / Math.PI);
        internal static readonly float Near = FitNear();
        internal static readonly Vector4 CameraClipPlane = ClipPlane();

        // Horizontal glass axis (towards the driver's right as seen in the glass)
        // and the vertical axis, both in the glass plane.
        internal static void Axes(out Vector3 n, out Vector3 u, out Vector3 v)
        {
            n = Normal;
            u = Vector3.Normalize(Vector3.Cross(Vector3.UnitY, n));
            v = Vector3.Cross(n, u);
        }

        // The lens looks at the middle of the glass's projected outline rather
        // than its centre, so the oblique glass fills a symmetric frustum.
        static Vector3 FitForward()
        {
            var f = Vector3.Normalize(Centre - VirtualEye);
            for (int pass = 0; pass < 4; pass++)
            {
                Basis(f, out var r, out var up);
                float x0 = float.MaxValue, x1 = float.MinValue, y0 = float.MaxValue, y1 = float.MinValue;
                foreach (var c in GlassCorners())
                {
                    var q = Plane(c, f, r, up);
                    x0 = Math.Min(x0, q.X); x1 = Math.Max(x1, q.X);
                    y0 = Math.Min(y0, q.Y); y1 = Math.Max(y1, q.Y);
                }
                f = Vector3.Normalize(f + r * (x0 + x1) / 2 + up * (y0 + y1) / 2);
            }
            return f;
        }

        static void Basis(Vector3 f, out Vector3 r, out Vector3 up)
        {
            r = Vector3.Normalize(Vector3.Cross(Vector3.UnitY, f));
            up = Vector3.Cross(f, r);
        }

        // Unity's LookRotation(forward, up) basis: right = up x forward.
        internal static void LensBasis(out Vector3 f, out Vector3 r, out Vector3 up)
        {
            f = LensForward;
            Basis(f, out r, out up);
        }

        static Vector2 Plane(Vector3 p, Vector3 f, Vector3 r, Vector3 up)
        {
            var d = p - VirtualEye;
            float z = Vector3.Dot(d, f);
            return new Vector2(Vector3.Dot(d, r) / z, Vector3.Dot(d, up) / z);
        }

        static IEnumerable<Vector3> GlassCorners()
        {
            Axes(out _, out var u, out var v);
            for (int i = 0; i < 4; i++)
                yield return Centre + u * GlassWidth * ((i & 1) == 0 ? -.5f : .5f)
                                    + v * GlassHeight * (i < 2 ? -.5f : .5f);
        }

        // Half tangents that hold every glass corner with a small margin.
        static Vector2 FitFrustum()
        {
            LensBasis(out var f, out var r, out var up);
            float tanX = 0, tanY = 0;
            foreach (var c in GlassCorners())
            {
                var q = Plane(c, f, r, up);
                tanX = Math.Max(tanX, Math.Abs(q.X));
                tanY = Math.Max(tanY, Math.Abs(q.Y));
            }
            return (1 + Margin) * new Vector2(tanX, tanY);
        }

        static float FitNear()
        {
            var f = LensForward;
            float nearest = float.MaxValue;
            foreach (var c in GlassCorners()) nearest = Math.Min(nearest, Vector3.Dot(c - VirtualEye, f));
            return nearest - .01f;
        }

        static Vector4 ClipPlane()
        {
            LensBasis(out var f, out var r, out var up);
            // Leave 3 mm behind the silvering to tolerate raster precision.
            // For any point in camera space, a positive plane distance lies
            // behind the glass as viewed from the actual driver.
            return new Vector4(Vector3.Dot(Normal, r), Vector3.Dot(Normal, up), -Vector3.Dot(Normal, f),
                               Vector3.Dot(Normal, VirtualEye - Centre) + .003f);
        }

        internal static Vector2 Uv(Vector3 p)
        {
            LensBasis(out var f, out var r, out var up);
            var q = Plane(p, f, r, up);
            return new Vector2(.5f + .5f * q.X / Tangents.X, .5f + .5f * q.Y / TanY);
        }

        internal sealed class Part
        {
            public readonly List<Vector3> Positions = new List<Vector3>();
            public readonly List<Vector3> Normals = new List<Vector3>();
            public readonly List<Vector2> Uvs = new List<Vector2>();
            public readonly List<int> Indices = new List<int>();

            internal void Quad(Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 n)
            {
                int i = Positions.Count;
                Positions.AddRange(new[] { a, b, c, d });
                for (int k = 0; k < 4; k++) Normals.Add(n);
                Triangle(i, i + 1, i + 2, n);
                Triangle(i, i + 2, i + 3, n);
            }

            // Wound clockwise seen from the side the normal points to, as
            // Unity expects (in its left-handed frame, Cross(b-a, c-a) faces
            // the viewer). Degenerate triangles are skipped.
            internal void Triangle(int a, int b, int c, Vector3 n)
            {
                var g = Vector3.Cross(Positions[b] - Positions[a], Positions[c] - Positions[a]);
                if (g.LengthSquared() < 1e-14f) return;
                if (Vector3.Dot(g, n) > 0) Indices.AddRange(new[] { a, b, c });
                else Indices.AddRange(new[] { a, c, b });
            }
        }

        // The glass is a grid so the projective image mapping stays within a
        // fraction of a pixel under the rasteriser's affine UV interpolation.
        internal static Part Glass()
        {
            Axes(out var n, out var u, out var v);
            var part = new Part();
            var front = Centre;
            for (int j = 0; j <= Rows; j++)
                for (int i = 0; i <= Columns; i++)
                {
                    var p = front + u * GlassWidth * (i / (float)Columns - .5f)
                                  + v * GlassHeight * (j / (float)Rows - .5f);
                    part.Positions.Add(p);
                    part.Normals.Add(n);
                    part.Uvs.Add(Uv(p));
                }
            for (int j = 0; j < Rows; j++)
                for (int i = 0; i < Columns; i++)
                {
                    int a = j * (Columns + 1) + i, b = a + 1, c = a + Columns + 1, d = c + 1;
                    part.Triangle(a, c, d, n);
                    part.Triangle(a, d, b, n);
                }
            return part;
        }

        // Housing: an eight-sided tray round the glass, connected to a small
        // mounting plate on the windscreen.
        internal static Part Housing()
        {
            Axes(out var n, out var u, out var v);
            var part = new Part();
            float hw = GlassWidth / 2 + Rim, hh = GlassHeight / 2 + Rim, c = .013f;
            var outline = new[]
            {
                new Vector2(-hw, -hh + c), new Vector2(-hw + c, -hh), new Vector2(hw - c, -hh), new Vector2(hw, -hh + c),
                new Vector2(hw, hh - c), new Vector2(hw - c, hh), new Vector2(-hw + c, hh), new Vector2(-hw, hh - c),
            };
            float gw = GlassWidth / 2, gh = GlassHeight / 2;
            var inner = new[]
            {
                new Vector2(-gw, -gh), new Vector2(-gw, -gh), new Vector2(gw, -gh), new Vector2(gw, -gh),
                new Vector2(gw, gh), new Vector2(gw, gh), new Vector2(-gw, gh), new Vector2(-gw, gh),
            };
            Vector3 At(Vector2 q, float back) => Centre + u * q.X + v * q.Y - n * back;
            // Bezel face, just proud of the glass.
            for (int i = 0; i < 8; i++)
            {
                int k = (i + 1) % 8;
                part.Quad(At(inner[i], -Inset), At(outline[i], -Inset), At(outline[k], -Inset), At(inner[k], -Inset), n);
            }
            // Glass recess walls.
            for (int i = 0; i < 8; i += 2)
            {
                int k = (i + 2) % 8;
                var mid = (inner[i] + inner[k]) / 2;
                var inward = -Vector3.Normalize(u * mid.X + v * mid.Y);
                part.Quad(At(inner[i], 0), At(inner[i], -Inset), At(inner[k], -Inset), At(inner[k], 0), inward);
            }
            // Outer sides, slightly tapered towards the back.
            for (int i = 0; i < 8; i++)
            {
                int k = (i + 1) % 8;
                var a = outline[i]; var b = outline[k];
                var side = Vector3.Normalize(u * (a.Y - b.Y) * -1 + v * (a.X - b.X));
                side = Vector3.Dot(side, u * (a.X + b.X) + v * (a.Y + b.Y)) < 0 ? -side : side;
                part.Quad(At(a * .92f, Depth), At(b * .92f, Depth), At(b, -Inset), At(a, -Inset), side);
            }
            // Back panel.
            var back = At(Vector2.Zero, Depth);
            for (int i = 0; i < 8; i++)
            {
                int k = (i + 1) % 8;
                part.Quad(back, At(outline[k] * .92f, Depth), At(outline[i] * .92f, Depth), back, -n);
            }
            // Stem: hexagonal prism from the back panel into the mount plate.
            float pitch = MountPitch * (float)Math.PI / 180;
            var along = new Vector3(0, -(float)Math.Sin(pitch), (float)Math.Cos(pitch));
            var down = Vector3.Cross(Vector3.UnitX, along);
            var top = Mount + down * .007f;
            var axis = Vector3.Normalize(top - back);
            var s1 = Vector3.Normalize(Vector3.Cross(axis, Vector3.UnitX));
            var s2 = Vector3.Cross(axis, s1);
            for (int i = 0; i < 6; i++)
            {
                double a0 = i * Math.PI / 3, a1 = (i + 1) * Math.PI / 3;
                var r0 = (float)Math.Cos(a0) * s1 + (float)Math.Sin(a0) * s2;
                var r1 = (float)Math.Cos(a1) * s1 + (float)Math.Sin(a1) * s2;
                part.Quad(back + r0 * StemRadius, top + r0 * StemRadius, top + r1 * StemRadius, back + r1 * StemRadius,
                          Vector3.Normalize(r0 + r1));
            }
            // Mount plate on the glass, 8 mm thick, 46 x 26 mm.
            Vector3 P(float x, float z, float y) => Mount + Vector3.UnitX * x + along * z + down * y;
            float px = .023f, pz = .013f, py = .008f;
            part.Quad(P(-px, -pz, py), P(px, -pz, py), P(px, pz, py), P(-px, pz, py), down);
            part.Quad(P(-px, -pz, 0), P(-px, -pz, py), P(-px, pz, py), P(-px, pz, 0), -Vector3.UnitX);
            part.Quad(P(px, pz, 0), P(px, pz, py), P(px, -pz, py), P(px, -pz, 0), Vector3.UnitX);
            part.Quad(P(-px, pz, 0), P(-px, pz, py), P(px, pz, py), P(px, pz, 0), along);
            part.Quad(P(px, -pz, 0), P(px, -pz, py), P(-px, -pz, py), P(-px, -pz, 0), -along);
            return part;
        }
    }
}
