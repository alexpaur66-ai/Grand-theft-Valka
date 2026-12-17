using System;
using System.Collections.Generic;

// Task 227: drawable signal heads for the Anděl turn as plain vertex data, so
// the geometry, the facing and the lamp colours can be checked without Unity.
// SignalHeadView.cs turns it into two meshes: one opaque body mesh for every
// housing, backplate and visor, and one unlit lamp mesh whose vertex
// colours are rewritten when an aspect changes. Two draw calls for the whole
// junction. All shapes are original and procedural.
//
// Frame: metres, +X east, +Y up, +Z north (route frame). A head's local +Z is
// the direction its lamps face, rotated by FacesDeg clockwise from north.
namespace PragueDrive.Signals
{
    public enum LampKind { Red, Amber, Green, WalkStop, WalkGo, Request }

    /// <summary>Where one head is drawn. Y is metres above the pole foot.</summary>
    public readonly struct HeadPose
    {
        public readonly string Group;
        public readonly bool Walk;
        public readonly float X, Z, FacesDeg;
        public readonly float ArmOffset; // head frame +X from the retained pole
        /// <summary>Pole position and why: an existing fixture pole, or a new walk pole.</summary>
        public readonly string Source;
        public HeadPose(string group, bool walk, float x, float z, float faces, string source, float armOffset = 0)
        { Group = group; Walk = walk; X = x; Z = z; FacesDeg = faces; Source = source; ArmOffset = armOffset; }
    }

    public struct Lamp
    {
        public int Head, Group, First, Count, FigureFirst;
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
        public readonly List<Lamp> Lamps = new List<Lamp>(), RequestLamps = new List<Lamp>();
        public readonly HeadPose[] Poses;
        public readonly bool DrawVehiclePoles;

        static readonly byte[] Ink = { 26, 28, 30 }, Pale = { 64, 68, 70 }, Alloy = { 150, 154, 156 };
        static readonly byte[] ButtonAmber = { 227, 151, 27 }, ButtonPlate = { 183, 190, 188 };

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
                if (p.Walk)
                {
                    WalkHead(h, g, p);
                    if (p.Group == "WalkSouth") RequestButton(h, g, p);
                }
                else VehicleHead(h, g, p);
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

        /// <summary>A flat disk facing local +Z.</summary>
        void Disc(bool lamp, in Frame f, float cx, float cy, float z, float r, byte[] color)
        {
            const int n = 12;
            int centre = Vertex(lamp, f, cx, cy, z, 0, 0, 1, color);
            for (int i = 0; i < n; ++i)
            {
                float a = i * 2 * MathF.PI / n;
                Vertex(lamp, f, cx + r * MathF.Cos(a), cy + r * MathF.Sin(a), z, 0, 0, 1, color);
            }
            var idx = lamp ? LampIndices : BodyIndices;
            for (int i = 0; i < n; ++i)
            {
                idx.Add(centre); idx.Add(centre + 1 + i); idx.Add(centre + 1 + (i + 1) % n);
            }
        }

        /// <summary>A standing or striding pedestrian pictogram.</summary>
        void Figure(bool lamp, Frame f, float cx, float cy, float z, float s, bool striding, byte[] color)
        {
            void Bar(float x0, float y0, float x1, float y1, float w)
            {
                float dx = x1 - x0, dy = y1 - y0, l = MathF.Sqrt(dx * dx + dy * dy);
                float px = -dy / l * w, py = dx / l * w;
                Quad(lamp, f, color, 0, 0, 1, x0 - px, y0 - py, z, x0 + px, y0 + py, z, x1 + px, y1 + py, z, x1 - px, y1 - py, z);
            }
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
            var pole = new Frame(p.X, p.Z, p.FacesDeg);
            float y = VehicleHeight;
            if (DrawVehiclePoles) Pole(pole, y + .2f);
            if (p.ArmOffset != 0)
            {
                float half = p.ArmOffset / 2;
                Box(pole, Alloy, half, y - .18f, 0, MathF.Abs(half) + .06f, .037f, .042f);
                Box(pole, Alloy, half, y + .18f, 0, MathF.Abs(half) + .06f, .037f, .042f);
            }
            pole.World(p.ArmOffset, 0, 0, out float x, out _, out float z);
            var f = new Frame(x, z, p.FacesDeg);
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
                Disc(true, f, 0, cy, face + .004f, LensRadius, null);
                Lamps.Add(new Lamp { Head = h, Group = g, Kind = kinds[i], First = first, Count = LampVertices - first });
            }
        }

        void WalkHead(int h, int g, in HeadPose p)
        {
            var f = new Frame(p.X, p.Z, p.FacesDeg);
            float y = WalkHeight;
            Box(f, Alloy, 0, y, .014f, .066f, .065f, .051f); // mount on the baked pole
            Box(f, Ink, 0, y, .13f, .15f, .34f, .07f);
            float face = .202f;
            for (int i = 0; i < 2; ++i)
            {
                float cy = y + .165f - i * .33f;
                Visor(f, cy, face, .12f);
                int first = LampVertices;
                Disc(true, f, 0, cy, face + .004f, LensRadius * 1.15f, null);
                int figure = LampVertices;
                Figure(true, f, 0, cy, face + .007f, LensRadius * .9f, i == 1, null);
                Lamps.Add(new Lamp { Head = h, Group = g, Kind = i == 0 ? LampKind.WalkStop : LampKind.WalkGo,
                    First = first, Count = LampVertices - first, FigureFirst = figure });
            }
        }

        void RequestButton(int h, int g, in HeadPose p)
        {
            // The request is on the pavement side, opposite the signal face.
            // Original casing and symbol. OSM records only that it is operated by button.
            var f = new Frame(p.X, p.Z, p.FacesDeg + 180);
            Box(f, Alloy, 0, 1.135f, .044f, .072f, .061f, .052f);
            Box(f, ButtonAmber, 0, 1.135f, .096f, .101f, .135f, .050f);
            Box(f, ButtonPlate, 0, 1.166f, .150f, .070f, .085f, .007f);
            Figure(false, f, 0, 1.208f, .159f, .031f, true, Ink);
            Disc(false, f, 0, 1.133f, .160f, .035f, Alloy);
            Disc(false, f, 0, 1.133f, .168f, .027f, Ink);
            Disc(false, f, 0, 1.133f, .171f, .009f, ButtonPlate);
            Box(f, Ink, 0, 1.046f, .149f, .035f, .021f, .006f);
            int first = LampVertices;
            Disc(true, f, 0, 1.046f, .156f, .013f, null);
            RequestLamps.Add(new Lamp { Head = h, Group = g, Kind = LampKind.Request,
                First = first, Count = LampVertices - first });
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
                case LampKind.Amber: case LampKind.Request:
                    if (lit) { r = 255; g = 168; b = 20; } else { r = 46; g = 32; b = 10; } return;
                default:
                    if (lit) { r = 50; g = 255; b = 170; } else { r = 10; g = 38; b = 30; } return;
            }
        }

        /// <summary>Walk lenses have a dark field and a separately lit figure.</summary>
        public static void LampVertexColor(in Lamp lamp, int vertex, bool lit, out byte r, out byte g, out byte b)
        {
            if (lamp.FigureFirst > lamp.First && vertex < lamp.FigureFirst)
            {
                r = 21; g = 25; b = 27;
            }
            else LampColor(lamp.Kind, lit, out r, out g, out b);
        }

        /// <summary>Is this lamp lit now. Clearing walk lights flash green at 1 Hz on the
        /// controller clock, so the flash is the same at any frame rate.</summary>
        public static bool Lit(SignalController c, in Lamp lamp)
        {
            if (lamp.Kind == LampKind.Request)
                return c.Requested(lamp.Group) && c.Walk(lamp.Group) == WalkAspect.DontWalk;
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
