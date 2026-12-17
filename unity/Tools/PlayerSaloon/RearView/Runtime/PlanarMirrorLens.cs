using System;
using System.Numerics;

namespace PragueDrive
{
    // A flat interior mirror's live-view lens, built from the driver's eye,
    // the glass centre and size, and an aim point. Same construction as
    // ReverseMirrorShape (the crossover) so CabinMirror can use either:
    // the camera sits at the eye reflected in the glass plane, looks at the
    // middle of the glass's projected outline and clips at the glass.
    // Pure maths in the body frame (metres, +X right, +Y up, +Z forward).
    // See Tools/PlayerSaloon/RearView (lens.py is the NumPy twin).
    sealed class PlanarMirrorLens
    {
        internal const int Columns = 12, Rows = 4;
        internal readonly Vector3 Eye, Centre, Normal, VirtualEye, Forward, Right, Up;
        internal readonly float GlassWidth, GlassHeight, TanX, TanY, HorizontalFov, VerticalFov, Near;
        internal readonly int Width, Height;
        internal readonly Vector4 CameraClipPlane;

        internal PlanarMirrorLens(Vector3 eye, Vector3 centre, Vector3 aim, float glassWidth, float glassHeight,
                                  int pixelWidth = 384, float margin = .02f)
        {
            Eye = eye;
            Centre = centre;
            GlassWidth = glassWidth;
            GlassHeight = glassHeight;
            Normal = Vector3.Normalize(Vector3.Normalize(eye - centre) + Vector3.Normalize(aim - centre));
            VirtualEye = eye - 2 * Vector3.Dot(eye - centre, Normal) * Normal;
            var f = Vector3.Normalize(centre - VirtualEye);
            for (int pass = 0; pass < 4; pass++)
            {
                Basis(f, out var r, out var u);
                Bounds(f, r, u, out float x0, out float x1, out float y0, out float y1);
                f = Vector3.Normalize(f + r * (x0 + x1) / 2 + u * (y0 + y1) / 2);
            }
            Forward = f;
            Basis(f, out Right, out Up);
            Bounds(Forward, Right, Up, out float a0, out float a1, out float b0, out float b1);
            float tx = Math.Max(Math.Abs(a0), Math.Abs(a1)), ty = Math.Max(Math.Abs(b0), Math.Abs(b1));
            Width = pixelWidth;
            Height = 2 * (int)Math.Round(pixelWidth * ty / tx / 2);
            TanX = tx * (1 + margin);
            TanY = TanX * Height / Width;
            HorizontalFov = (float)(2 * Math.Atan(TanX) * 180 / Math.PI);
            VerticalFov = (float)(2 * Math.Atan(TanY) * 180 / Math.PI);
            float nearest = float.MaxValue;
            for (int i = 0; i < 4; i++) nearest = Math.Min(nearest, Vector3.Dot(Corner(i) - VirtualEye, Forward));
            Near = nearest - .01f;
            // Leave 3 mm behind the silvering. Positive plane distance lies
            // behind the glass as seen from the driver (camera space looks down -Z).
            CameraClipPlane = new Vector4(Vector3.Dot(Normal, Right), Vector3.Dot(Normal, Up), -Vector3.Dot(Normal, Forward),
                                          Vector3.Dot(Normal, VirtualEye - Centre) + .003f);
        }

        static void Basis(Vector3 f, out Vector3 r, out Vector3 up)
        {
            r = Vector3.Normalize(Vector3.Cross(Vector3.UnitY, f));
            up = Vector3.Cross(f, r);
        }

        internal void Axes(out Vector3 n, out Vector3 u, out Vector3 v)
        {
            n = Normal;
            u = Vector3.Normalize(Vector3.Cross(Vector3.UnitY, n));
            v = Vector3.Cross(n, u);
        }

        internal Vector3 Corner(int i)
        {
            Axes(out _, out var u, out var v);
            return Centre + u * GlassWidth * ((i & 1) == 0 ? -.5f : .5f) + v * GlassHeight * (i < 2 ? -.5f : .5f);
        }

        Vector2 Plane(Vector3 p, Vector3 f, Vector3 r, Vector3 up)
        {
            var d = p - VirtualEye;
            float z = Vector3.Dot(d, f);
            return new Vector2(Vector3.Dot(d, r) / z, Vector3.Dot(d, up) / z);
        }

        void Bounds(Vector3 f, Vector3 r, Vector3 u, out float x0, out float x1, out float y0, out float y1)
        {
            x0 = y0 = float.MaxValue;
            x1 = y1 = float.MinValue;
            for (int i = 0; i < 4; i++)
            {
                var q = Plane(Corner(i), f, r, u);
                x0 = Math.Min(x0, q.X); x1 = Math.Max(x1, q.X);
                y0 = Math.Min(y0, q.Y); y1 = Math.Max(y1, q.Y);
            }
        }

        internal Vector2 Uv(Vector3 p)
        {
            var q = Plane(p, Forward, Right, Up);
            return new Vector2(.5f + .5f * q.X / TanX, .5f + .5f * q.Y / TanY);
        }

        // Glass grid with the projective image mapping (stays well under a
        // pixel under affine UV interpolation; see results.json).
        internal ReverseMirrorShape.Part Glass()
        {
            Axes(out var n, out var u, out var v);
            var part = new ReverseMirrorShape.Part();
            for (int j = 0; j <= Rows; j++)
                for (int i = 0; i <= Columns; i++)
                {
                    var p = Centre + u * GlassWidth * (i / (float)Columns - .5f) + v * GlassHeight * (j / (float)Rows - .5f);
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

        // A plain box case behind the glass, turned with it (halfWidth,
        // halfHeight, and the front/back depths measured from the glass
        // along -Normal).
        internal ReverseMirrorShape.Part Case(float halfWidth, float halfHeight, float front, float back)
        {
            Axes(out var n, out var u, out var v);
            var part = new ReverseMirrorShape.Part();
            Vector3 P(int sx, int sy, float depth) => Centre + u * halfWidth * sx + v * halfHeight * sy - n * depth;
            var c = new Vector3[8];
            for (int i = 0; i < 8; i++) c[i] = P((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? front : back);
            part.Quad(c[0], c[1], c[3], c[2], n);
            part.Quad(c[4], c[6], c[7], c[5], -n);
            part.Quad(c[0], c[4], c[5], c[1], -v);
            part.Quad(c[2], c[3], c[7], c[6], v);
            part.Quad(c[0], c[2], c[6], c[4], -u);
            part.Quad(c[1], c[5], c[7], c[3], u);
            return part;
        }
    }

    // The city saloon's interior mirror (PR #311 cabin, head 4001b7a):
    // same eye and glass size; the head is turned to look through the middle
    // of the back window and sits 20 mm further back than #311's so the
    // turned case clears the windscreen (11 mm).
    static class SaloonRearLens
    {
        internal static readonly Vector3 Eye = new Vector3(-.380f, 1.130f, -.020f);
        internal static readonly Vector3 Centre = new Vector3(0f, 1.270f, .347f);
        internal static readonly Vector3 Aim = new Vector3(0f, 1.230f, -1.180f);
        internal const float GlassWidth = .216f, GlassHeight = .052f;
        internal const float CaseHalfWidth = .115f, CaseHalfHeight = .032f, CaseFront = -.002f, CaseBack = .028f;
        internal static readonly PlanarMirrorLens Lens = new PlanarMirrorLens(Eye, Centre, Aim, GlassWidth, GlassHeight);
        internal static ReverseMirrorShape.Part Glass() => Lens.Glass();
        internal static ReverseMirrorShape.Part Housing() => Lens.Case(CaseHalfWidth, CaseHalfHeight, CaseFront, CaseBack);
    }
}
