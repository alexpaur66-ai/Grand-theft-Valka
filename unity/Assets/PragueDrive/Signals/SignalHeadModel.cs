using System;
using System.Collections.Generic;

// Task 227: drawable signal heads for the Anděl turn as plain vertex data, so
// the geometry, the facing and the lamp colours can be checked without Unity.
// SignalHeadView.cs turns it into two meshes: one opaque body mesh for every
// pole, housing, backplate and visor, and one unlit lamp mesh whose vertex
// colours are rewritten when an aspect changes. Two draw calls for the whole
// junction. All shapes are original and procedural.
//
// Frame: metres, +X east, +Y up, +Z north (route frame). A head's local +Z is
// the direction its lamps face, rotated by FacesDeg clockwise from north.
namespace PragueDrive.Signals
{
    public enum LampKind { Red, Amber, Green, WalkStop, WalkGo }

    /// <summary>Where one head is drawn. Y is metres above the pole foot.</summary>
    public readonly struct HeadPose
    {
        public readonly string Group;
        public readonly bool Walk;
        public readonly float X, Z, FacesDeg;
        /// <summary>Pole position and why: an existing fixture pole, or a new walk pole.</summary>
        public readonly string Source;
        public HeadPose(string group, bool walk, float x, float z, float faces, string source)
        { Group = group; Walk = walk; X = x; Z = z; FacesDeg = faces; Source = source; }
    }

    public struct Lamp
    {
        public int Head, Group, First, Count;
        public LampKind Kind;
    }

    public sealed class SignalHeadModel
    {
        // Sizes: a common 200 mm three-lamp vehicle head and a two-lamp walk head.
        // Dimensions are design choices, not survey.
        public const float VehicleHeight = 3.06f, WalkHeight = 2.45f, LampPitch = .30f;
        public const float LensRadius = .10f, PoleRadius = .06f;

        public readonly List<float> BodyPositions = new List<float>(), LampPositions = new List<float>();
        public readonly List<float> BodyNormals = new List<float>(), LampNormals = new List<float>();
        public readonly List<byte> BodyColors = new List<byte>();
        public readonly List<int> BodyIndices = new List<int>(), LampIndices = new List<int>();
        public readonly List<Lamp> Lamps = new List<Lamp>();
        public readonly HeadPose[] Poses;
        public readonly bool DrawVehiclePoles;

        static readonly byte[] Ink = { 26, 28, 30 }, Pale = { 64, 68, 70 }, Alloy = { 150, 154, 156 };

        /// <param name="drawVehiclePoles">False when the existing fixture poles carry the
        /// vehicle heads (the default plan: the four fixture poles stay, only their static
        /// lamp bodies go).</param>
        public SignalHeadModel(SignalPlan plan, HeadPose[] poses, bool drawVehiclePoles = false)
        {
            Poses = poses; DrawVehiclePoles = drawVehiclePoles;
            for (int h = 0; h < poses.Length; ++h)
            {
                var p = poses[h];
                int g = plan.Index(p.Group);
                if (g < 0 || plan.IsWalk[g] != p.Walk) throw new ArgumentException("Pose for unknown group " + p.Group);
                if (p.Walk) WalkHead(h, g, p); else VehicleHead(h, g, p);
            }
        }

        public int BodyVertices => BodyPositions.Count / 3;
        public int LampVertices => LampPositions.Count / 3;
        public int Triangles => (BodyIndices.Count + LampIndices.Count) / 3;

        // ---- shapes ----------------------------------------------------------

        struct Frame
        {
            public float X, Z, S, C;
            public Frame(float x, float z, float facesDeg)
            {
                X = x; Z = z;
                float r = facesDeg * MathF.PI / 180;
                S = MathF.Sin(r); C = MathF.Cos(r);
            }
            // local (+X right when looking at the lamps from the front is -X here; +Z towards the viewer)
            public void World(float lx, float ly, float lz, out float x, out float y, out float z)
            { x = X + lx * C + lz * S; y = ly; z = Z - lx * S + lz * C; }
            public void Dir(float lx, float ly, float lz, out float x, out float y, out float z)
            { x = lx * C + lz * S; y = ly; z = -lx * S + lz * C; }
        }

        static void Add(List<float> list, float a, float b, float c) { list.Add(a); list.Add(b); list.Add(c); }

        int Vertex(bool lamp, in Frame f, float lx, float ly, float lz, float nx, float ny, float nz, byte[] color)
        {
            var pos = lamp ? LampPositions : BodyPositions;
            var nor = lamp ? LampNormals : BodyNormals;
            f.World(lx, ly, lz, out var x, out var y, out var z);
            f.Dir(nx, ny, nz, out var a, out var b, out var c);
            Add(pos, x, y, z); Add(nor, a, b, c);
            if (!lamp) { BodyColors.Add(color[0]); BodyColors.Add(color[1]); BodyColors.Add(color[2]); BodyColors.Add(255); }
            return pos.Count / 3 - 1;
        }

        void Quad(bool lamp, in Frame f, byte[] color, float nx, float ny, float nz,
            float ax, float ay, float az, float bx, float by, float bz,
            float cx, float cy, float cz, float dx, float dy, float dz)
        {
            // Keep Unity's front face (Cross(b - a, c - a) along the normal) whatever
            // order the corners were listed in.
            float ux = bx - ax, uy = by - ay, uz = bz - az, vx = cx - ax, vy = cy - ay, vz = cz - az;
            float facing = (uy * vz - uz * vy) * nx + (uz * vx - ux * vz) * ny + (ux * vy - uy * vx) * nz;
            if (facing < 0)
            {
                (bx, dx) = (dx, bx); (by, dy) = (dy, by); (bz, dz) = (dz, bz);
            }
            int i = Vertex(lamp, f, ax, ay, az, nx, ny, nz, color);
            Vertex(lamp, f, bx, by, bz, nx, ny, nz, color);
            Vertex(lamp, f, cx, cy, cz, nx, ny, nz, color);
            Vertex(lamp, f, dx, dy, dz, nx, ny, nz, color);
            var idx = lamp ? LampIndices : BodyIndices;
            // Unity front faces: Cross(b - a, c - a) points along the normal (checked).
            idx.Add(i); idx.Add(i + 1); idx.Add(i + 2);
            idx.Add(i); idx.Add(i + 2); idx.Add(i + 3);
        }

        void Box(in Frame f, byte[] c, float cx, float cy, float cz, float hx, float hy, float hz)
        {
            float x0 = cx - hx, x1 = cx + hx, y0 = cy - hy, y1 = cy + hy, z0 = cz - hz, z1 = cz + hz;
            Quad(false, f, c, 0, 0, 1, x0, y0, z1, x0, y1, z1, x1, y1, z1, x1, y0, z1);   // front
            Quad(false, f, c, 0, 0, -1, x1, y0, z0, x1, y1, z0, x0, y1, z0, x0, y0, z0);  // back
            Quad(false, f, c, 1, 0, 0, x1, y0, z1, x1, y1, z1, x1, y1, z0, x1, y0, z0);   // +x
            Quad(false, f, c, -1, 0, 0, x0, y0, z0, x0, y1, z0, x0, y1, z1, x0, y0, z1);  // -x
            Quad(false, f, c, 0, 1, 0, x0, y1, z1, x0, y1, z0, x1, y1, z0, x1, y1, z1);   // top
            Quad(false, f, c, 0, -1, 0, x0, y0, z0, x0, y0, z1, x1, y0, z1, x1, y0, z0);  // bottom
        }

        void Pole(in Frame f, float height)
        {
            const int n = 8;
            for (int i = 0; i < n; ++i)
            {
                float a0 = i * 2 * MathF.PI / n, a1 = (i + 1) * 2 * MathF.PI / n, am = (a0 + a1) / 2;
                float x0 = PoleRadius * MathF.Cos(a0), z0 = PoleRadius * MathF.Sin(a0) - .12f;
                float x1 = PoleRadius * MathF.Cos(a1), z1 = PoleRadius * MathF.Sin(a1) - .12f;
                Quad(false, f, Alloy, MathF.Cos(am), 0, MathF.Sin(am), x1, 0, z1, x1, height, z1, x0, height, z0, x0, 0, z0);
            }
        }

        /// <summary>A hood over the upper half of a lens, open below, both faces drawn.</summary>
        void Visor(in Frame f, float cy, float z, float depth)
        {
            const int n = 6;
            float r = LensRadius + .025f;
            for (int i = 0; i < n; ++i)
            {
                float a0 = i * MathF.PI / n, a1 = (i + 1) * MathF.PI / n, am = (a0 + a1) / 2;
                float x0 = r * MathF.Cos(a0), y0 = cy + r * MathF.Sin(a0), x1 = r * MathF.Cos(a1), y1 = cy + r * MathF.Sin(a1);
                // Deeper at the top, as most hoods are.
                float d0 = depth * (.45f + .55f * MathF.Sin(a0)), d1 = depth * (.45f + .55f * MathF.Sin(a1));
                float nx = MathF.Cos(am), ny = MathF.Sin(am);
                Quad(false, f, Ink, nx, ny, 0, x1, y1, z, x1, y1, z + d1, x0, y0, z + d0, x0, y0, z);
                Quad(false, f, Ink, -nx, -ny, 0, x0, y0, z, x0, y0, z + d0, x1, y1, z + d1, x1, y1, z);
            }
        }

        /// <summary>A flat 12-sided lens facing local +Z. Returns its first vertex.</summary>
        int Lens(in Frame f, float cx, float cy, float z, float r)
        {
            const int n = 12;
            int centre = Vertex(true, f, cx, cy, z, 0, 0, 1, null);
            for (int i = 0; i < n; ++i)
            {
                float a = i * 2 * MathF.PI / n;
                Vertex(true, f, cx + r * MathF.Cos(a), cy + r * MathF.Sin(a), z, 0, 0, 1, null);
            }
            for (int i = 0; i < n; ++i)
            {
                LampIndices.Add(centre); LampIndices.Add(centre + 1 + i); LampIndices.Add(centre + 1 + (i + 1) % n);
            }
            return centre;
        }

        /// <summary>A simple figure in the lens: standing (stop) or striding (go). Lamp quads.</summary>
        void Figure(Frame f, float cx, float cy, float z, bool striding)
        {
            void Bar(float x0, float y0, float x1, float y1, float w)
            {
                float dx = x1 - x0, dy = y1 - y0, l = MathF.Sqrt(dx * dx + dy * dy);
                float px = -dy / l * w, py = dx / l * w;
                Quad(true, f, null, 0, 0, 1, x0 - px, y0 - py, z, x0 + px, y0 + py, z, x1 + px, y1 + py, z, x1 - px, y1 - py, z);
            }
            float s = LensRadius * .9f;
            Bar(cx - .07f * s, cy + .80f * s, cx + .07f * s, cy + .80f * s, .07f * s);           // head
            Bar(cx, cy + .62f * s, cx, cy - .05f * s, .10f * s);                                 // body
            if (striding)
            {
                Bar(cx, cy - .05f * s, cx - .32f * s, cy - .75f * s, .07f * s);
                Bar(cx, cy - .05f * s, cx + .30f * s, cy - .75f * s, .07f * s);
                Bar(cx, cy + .50f * s, cx - .30f * s, cy + .10f * s, .06f * s);
                Bar(cx, cy + .50f * s, cx + .32f * s, cy + .18f * s, .06f * s);
            }
            else
            {
                Bar(cx - .05f * s, cy - .05f * s, cx - .06f * s, cy - .75f * s, .07f * s);
                Bar(cx + .05f * s, cy - .05f * s, cx + .06f * s, cy - .75f * s, .07f * s);
                Bar(cx - .12f * s, cy + .52f * s, cx - .14f * s, cy + .02f * s, .05f * s);
                Bar(cx + .12f * s, cy + .52f * s, cx + .14f * s, cy + .02f * s, .05f * s);
            }
        }

        void VehicleHead(int h, int g, in HeadPose p)
        {
            var f = new Frame(p.X, p.Z, p.FacesDeg);
            float y = VehicleHeight;
            if (DrawVehiclePoles) Pole(f, y + .2f);
            Box(f, Pale, 0, y, .03f, .25f, .60f, .02f);          // backplate with a pale border
            Box(f, Ink, 0, y, .055f, .225f, .575f, .008f);
            Box(f, Ink, 0, y, .13f, .165f, .52f, .07f);          // housing
            float face = .202f;
            var kinds = new[] { LampKind.Red, LampKind.Amber, LampKind.Green };
            for (int i = 0; i < 3; ++i)
            {
                float cy = y + LampPitch - i * LampPitch;
                Visor(f, cy, face, .19f);
                int first = LampVertices;
                Lens(f, 0, cy, face + .004f, LensRadius);
                Lamps.Add(new Lamp { Head = h, Group = g, Kind = kinds[i], First = first, Count = LampVertices - first });
            }
        }

        void WalkHead(int h, int g, in HeadPose p)
        {
            var f = new Frame(p.X, p.Z, p.FacesDeg);
            float y = WalkHeight;
            Pole(f, y + .25f);
            Box(f, Ink, 0, y, .13f, .15f, .34f, .07f);
            float face = .202f;
            for (int i = 0; i < 2; ++i)
            {
                float cy = y + .165f - i * .33f;
                Visor(f, cy, face, .12f);
                int first = LampVertices;
                Lens(f, 0, cy, face + .004f, LensRadius * 1.15f);
                Figure(f, 0, cy, face + .007f, striding: i == 1);
                Lamps.Add(new Lamp { Head = h, Group = g, Kind = i == 0 ? LampKind.WalkStop : LampKind.WalkGo, First = first, Count = LampVertices - first });
            }
        }

        // ---- lamp colours ----------------------------------------------------

        /// <summary>Lit and dark lens colours (sRGB bytes). The green is the bluish
        /// signal green; the exact tints are design choices.</summary>
        public static void LampColor(LampKind kind, bool lit, out byte r, out byte g, out byte b)
        {
            switch (kind)
            {
                case LampKind.Red: case LampKind.WalkStop:
                    if (lit) { r = 255; g = 46; b = 28; } else { r = 48; g = 16; b = 12; } return;
                case LampKind.Amber:
                    if (lit) { r = 255; g = 168; b = 20; } else { r = 46; g = 32; b = 10; } return;
                default:
                    if (lit) { r = 50; g = 255; b = 170; } else { r = 10; g = 38; b = 30; } return;
            }
        }

        /// <summary>Is this lamp lit now. Clearing walk lights flash green at 1 Hz on the
        /// controller clock, so the flash is the same at any frame rate.</summary>
        public static bool Lit(SignalController c, in Lamp lamp)
        {
            if (lamp.Kind == LampKind.WalkStop || lamp.Kind == LampKind.WalkGo)
            {
                var w = c.Walk(lamp.Group);
                if (lamp.Kind == LampKind.WalkStop) return w == WalkAspect.DontWalk;
                return w == WalkAspect.Walk || (w == WalkAspect.Clearing && c.Clock % 1.0 < .5);
            }
            var a = c.Vehicle(lamp.Group);
            switch (lamp.Kind)
            {
                case LampKind.Red: return a == Aspect.Red || a == Aspect.RedAmber;
                case LampKind.Amber: return a == Aspect.Amber || a == Aspect.RedAmber;
                default: return a == Aspect.Green;
            }
        }

        /// <summary>Brightness multiplier for the unlit lamp material: strong enough to read
        /// against a sunlit street, dimmer at night so the lens does not bloom into a blob.
        /// <paramref name="daylight"/> runs 0 (night) to 1 (full day). Values are design choices.</summary>
        public static float LampIntensity(float daylight)
        {
            float d = Math.Clamp(daylight, 0, 1);
            return 1.25f + (3.2f - 1.25f) * d;
        }
    }
}
