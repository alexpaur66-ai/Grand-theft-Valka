using System;
using System.Collections.Generic;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // Original rain umbrellas for the Smíchov walkers. Everything here is plain
    // System.Numerics so the offline checks can build, pose and measure the
    // same geometry that StreetCrowd uploads. Units are metres. In the model
    // frame the grip centre is the origin and +Y runs up the shaft.
    internal static class Umbrellas
    {
        // A J-handle below the fist, a 16 mm shaft to the top notch and an
        // eight-panel dome 1.0 m across with 0.27 m depth at the ribs.
        internal const float Apex = .80f, Radius = .50f, Depth = .27f, Tip = .055f;
        internal const int Panels = 8;
        // Slim straight grip that fits the closed fist, and its length.
        internal const float Grip = .0095f, GripLow = -.06f, GripHigh = .075f;
        internal static readonly float Sphere = (Radius*Radius + Depth*Depth) / (2*Depth);

        // Rain ramps from 0 to 1 in about a second. Let people react over ten
        // seconds and keep them under cover for twenty after it stops.
        internal const float RiseSeconds = 10, FallSeconds = 20, Share = .55f;

        internal static float Advance(float wetness, float rain, float dt)
        {
            wetness = Clamp01(wetness);
            if (!(dt > 0) || float.IsInfinity(dt)) return wetness;
            float target = Clamp01(rain);
            return target > wetness ? Min(target, wetness + dt/RiseSeconds)
                                    : Max(target, wetness - dt/FallSeconds);
        }

        static float Clamp01(float v) => v > 0 ? Min(1, v) : 0;
        static float Smooth(float t)
        {
            t = Clamp01(t);
            return t*t*(3-2*t);
        }

        static uint Hash(StreetLife.Resident person, uint salt)
        {
            uint h = 2166136261u ^ salt;
            void Mix(uint v) { h = (h ^ v) * 16777619u; h ^= h >> 15; }
            Mix((uint)person.Style);
            Mix((uint)person.Role);
            Mix((uint)BitConverter.SingleToInt32Bits(person.Phase));
            Mix((uint)BitConverter.SingleToInt32Bits(person.Start.X));
            Mix((uint)BitConverter.SingleToInt32Bits(person.Start.Y));
            return h * 2654435761u;
        }

        static float Unit(StreetLife.Resident person, uint salt) => (Hash(person, salt) >> 8) / 16777216f;

        // Walkers and waiting people only. Speakers gesture with either hand,
        // the seated and the parcel customer already use both arms. The right
        // hand is the free one for every style: styles 1, 5 and 9 carry the
        // tote in the left hand, everyone else has both hands free.
        internal static bool Eligible(StreetLife.Resident person) =>
            (person.Role == 0 || person.Role == 1) && Unit(person, 0x9e37u) < Share;

        internal static int Palette(StreetLife.Resident person) =>
            (int)(Unit(person, 0x51edu) * Colours.Length) % Colours.Length;

        // Wetness at which this person starts to open the umbrella.
        internal static float Threshold(StreetLife.Resident person) => .05f + .75f*Unit(person, 0x7f4au);

        // 0 dry and hidden, 1 raised and open. Takes about 1.2 s of rising
        // wetness per person, and twice as long to close again.
        internal static float Deploy(StreetLife.Resident person, float wetness) =>
            wetness <= 0 || !Eligible(person) ? 0 : Smooth((wetness-Threshold(person))/.12f);

        // Arm progress along Stride's carry path: up to the front hold by 0.5,
        // over the head from 0.75. The canopy opens in front, away from the
        // face, between 0.52 and 0.72.
        internal static float Arm(float deploy) => Clamp01(deploy);
        internal static float Open(float deploy) => Smooth((deploy-.52f)/.2f);

        // Start moving the arm before showing the furled umbrella. At the
        // endpoints the hand still follows the stride beside the thigh.
        internal static bool Visible(float arm) => arm >= .125f;

        // Canopy scale about the apex while opening: furled along the shaft
        // when closed (6 cm radius, 0.51 m long) and the full dome when open.
        internal static Vector3 CanopyScale(float open) =>
            new Vector3(.12f+.88f*open, 1.9f-.9f*open, .12f+.88f*open);

        // Height of the dome below the apex at a given distance from the shaft.
        internal static float Drop(float r) => Sphere - Sqrt(Max(0, Sphere*Sphere - r*r));

        internal readonly struct Palette3
        {
            internal readonly uint Panel, Alternate, Hem, Handle;
            internal Palette3(uint panel, uint alternate, uint hem, uint handle)
            { Panel = panel; Alternate = alternate; Hem = hem; Handle = handle; }
        }

        // Original colourways in sRGB. Two use alternating panels.
        internal static readonly Palette3[] Colours =
        {
            new Palette3(0x23324a, 0x23324a, 0x161f2e, 0x4a2c1c), // navy, walnut crook
            new Palette3(0x27463a, 0x27463a, 0x182c24, 0x2b2622), // bottle green
            new Palette3(0x6e2430, 0x6e2430, 0x45161d, 0x4a2c1c), // burgundy
            new Palette3(0x2c2d30, 0x2c2d30, 0x1b1c1e, 0x1d1d1f), // charcoal
            new Palette3(0x8a6a2a, 0x2c2d30, 0x1b1c1e, 0x5a3a22), // ochre and black
            new Palette3(0x3b5f78, 0xb9b3a2, 0x2a3f4f, 0x2b2622), // slate and stone
        };

        internal sealed class Model
        {
            internal readonly List<Vector3> Positions = new List<Vector3>();
            internal readonly List<Vector3> Normals = new List<Vector3>();
            internal readonly List<uint> Colors = new List<uint>();
            internal readonly List<int> Indices = new List<int>();
            internal int Triangles => Indices.Count/3;

            internal int Vertex(Vector3 p, Vector3 n, uint rgb)
            {
                Positions.Add(p);
                Normals.Add(n.LengthSquared() > 1e-12f ? Vector3.Normalize(n) : Vector3.UnitY);
                Colors.Add(rgb);
                return Positions.Count-1;
            }

            internal void Triangle(int a, int b, int c) { Indices.Add(a); Indices.Add(b); Indices.Add(c); }

            // A tube along a polyline with per-ring radii, capped at both ends.
            internal void Tube(IReadOnlyList<Vector3> path, IReadOnlyList<float> radius, int sides, uint rgb)
            {
                int first = Positions.Count;
                for (int i=0; i<path.Count; i++)
                {
                    Vector3 t = Vector3.Normalize(path[Math.Min(i+1, path.Count-1)] - path[Math.Max(i-1, 0)]);
                    Vector3 side = Abs(t.Y) < .9f ? Vector3.UnitY : Vector3.UnitX;
                    Vector3 u = Vector3.Normalize(Vector3.Cross(t, side)), v = Vector3.Cross(t, u);
                    for (int k=0; k<sides; k++)
                    {
                        float a = 2*PI*k/sides;
                        Vector3 n = Cos(a)*u + Sin(a)*v;
                        Vertex(path[i] + radius[i]*n, n, rgb);
                    }
                }
                for (int i=0; i+1<path.Count; i++)
                    for (int k=0; k<sides; k++)
                    {
                        int a = first+i*sides+k, b = first+i*sides+(k+1)%sides;
                        int c = a+sides, d = b+sides;
                        Triangle(a, b, d);
                        Triangle(a, d, c);
                    }
                for (int end=0; end<2; end++)
                {
                    int ring = end == 0 ? 0 : path.Count-1;
                    Vector3 axis = Vector3.Normalize(end == 0 ? path[0]-path[1] : path[ring]-path[ring-1]);
                    int centre = Vertex(path[ring], axis, rgb);
                    for (int k=0; k<sides; k++)
                    {
                        int a = Vertex(Positions[first+ring*sides+k], axis, rgb);
                        int b = Vertex(Positions[first+ring*sides+(k+1)%sides], axis, rgb);
                        if (end == 0) Triangle(centre, b, a); else Triangle(centre, a, b);
                    }
                }
            }
        }

        static uint Shade(uint rgb, float k)
        {
            uint r = (uint)Math.Clamp(((rgb>>16)&255)*k, 0, 255);
            uint g = (uint)Math.Clamp(((rgb>>8)&255)*k, 0, 255);
            uint b = (uint)Math.Clamp((rgb&255)*k, 0, 255);
            return r<<16 | g<<8 | b;
        }

        // Rib point at fraction t of the radius and angle a, relative to the
        // apex. Rib ends turn down slightly at the hem.
        static Vector3 Rib(float t, float a)
        {
            float r = Radius*t;
            return new Vector3(r*Sin(a), -Drop(r), r*Cos(a));
        }

        // Fabric between two ribs is pulled taut. It sits slightly inside the
        // dome mid-panel and the hem rises in a shallow scallop.
        static Vector3 Panel(float t, float a0, float a1, float u)
        {
            Vector3 p = Vector3.Lerp(Rib(t, a0), Rib(t, a1), u);
            float bow = Sin(PI*u);
            p.Y += .014f*bow*t*t*t*t;
            return p;
        }

        // Rings from apex to hem and steps across each panel. Each panel adds
        // the top block of vertices and then the matching underside block.
        internal static (int Rings, int Across) Grid(bool near) => near ? (9, 5) : (2, 1);

        // The canopy with its apex at the origin, opening along -Y.
        internal static Model Canopy(int palette, bool near)
        {
            var c = Colours[palette];
            var m = new Model();
            var (rings, across) = Grid(near);
            float gap = .006f;
            for (int p=0; p<Panels; p++)
            {
                float a0 = 2*PI*p/Panels, a1 = 2*PI*(p+1)/Panels;
                uint top = (p & 1) == 0 ? c.Panel : c.Alternate;
                for (int side=0; side<2; side++)
                {
                    int first = m.Positions.Count;
                    for (int i=0; i<=rings; i++)
                    {
                        float t = near ? (float)i/rings : i == 0 ? 0 : i == 1 ? .55f : 1;
                        for (int j=0; j<=across; j++)
                        {
                            float u = (float)j/across;
                            Vector3 q = Panel(t, a0, a1, u);
                            // Surface normal from the panel's local tangents.
                            float tt = Math.Max(t, .02f);
                            Vector3 du = Panel(tt, a0, a1, Math.Min(1, u+.01f)) - Panel(tt, a0, a1, Math.Max(0, u-.01f));
                            Vector3 dt = Panel(Math.Min(1, tt+.01f), a0, a1, u) - Panel(tt-.01f, a0, a1, u);
                            Vector3 n = Vector3.Normalize(Vector3.Cross(dt, du));
                            if (n.Y < 0) n = -n;
                            uint rgb = t > .965f && near ? c.Hem : top;
                            if (side == 0) m.Vertex(q, n, rgb);
                            else m.Vertex(q - gap*n, -n, Shade(rgb, .55f));
                        }
                    }
                    int row = across+1;
                    for (int i=0; i<rings; i++)
                        for (int j=0; j<across; j++)
                        {
                            int a = first+i*row+j, b = a+1, d = a+row, e = d+1;
                            if (side == 0) { m.Triangle(a, d, e); m.Triangle(a, e, b); }
                            else { m.Triangle(a, e, d); m.Triangle(a, b, e); }
                        }
                }
            }
            uint steel = 0x3a3c40, cap = c.Hem;
            if (near)
            {
                // Ribs under the fabric, tip ferrules at the hem and the top notch.
                for (int p=0; p<Panels; p++)
                {
                    float a = 2*PI*p/Panels;
                    var path = new List<Vector3>();
                    var radius = new List<float>();
                    for (int i=1; i<=8; i++)
                    {
                        float t = .1f + .9f*i/8;
                        Vector3 q = Rib(t, a);
                        Vector3 n = Vector3.Normalize(new Vector3(q.X, q.Y + Sphere, q.Z));
                        path.Add(q - .011f*n);
                        radius.Add(.0028f);
                    }
                    m.Tube(path, radius, 4, steel);
                    Vector3 end = Rib(1, a), outward = Vector3.Normalize(new Vector3(Sin(a), -.25f, Cos(a)));
                    m.Tube(new[] { end - .004f*outward, end + .016f*outward }, new[] { .0042f, .0026f }, 6, Shade(c.Handle, 1.1f));
                }
                m.Tube(new[] { new Vector3(0, -.018f, 0), new Vector3(0, .006f, 0) }, new[] { .016f, .012f }, 10, cap);
                m.Tube(new[] { new Vector3(0, .006f, 0), new Vector3(0, Tip, 0) }, new[] { .0045f, .0025f }, 8, steel);
            }
            else
            {
                m.Tube(new[] { new Vector3(0, -.01f, 0), new Vector3(0, Tip, 0) }, new[] { .008f, .004f }, 4, steel);
            }
            return m;
        }

        // Shaft, runner and J-handle, with the grip centre at the origin.
        internal static Model Frame(int palette, bool near)
        {
            var c = Colours[palette];
            var m = new Model();
            uint steel = 0x55585d, wood = c.Handle;
            int sides = near ? 10 : 4;
            m.Tube(new[] { new Vector3(0, .055f, 0), new Vector3(0, Apex-.012f, 0) }, new[] { .0055f, .0055f }, near ? 8 : 4, steel);
            // The straight grip fills the fist, then turns into the crook.
            var path = new List<Vector3> { new Vector3(0, GripHigh, 0), new Vector3(0, GripLow, 0) };
            var radius = new List<float> { Grip, Grip };
            int bend = near ? 9 : 3;
            for (int i=1; i<=bend; i++)
            {
                float a = PI*i/bend;
                path.Add(new Vector3(.042f - .042f*Cos(a), GripLow - .042f*Sin(a), 0));
                radius.Add(Grip - .0015f*i/bend);
            }
            m.Tube(path, radius, sides, wood);
            if (near)
            {
                // Runner and its spring catch below the furled canopy.
                m.Tube(new[] { new Vector3(0, .50f, 0), new Vector3(0, .56f, 0) }, new[] { .0105f, .009f }, 10, Shade(c.Hem, 1.2f));
                m.Tube(new[] { new Vector3(0, .075f, 0), new Vector3(0, .085f, 0) }, new[] { .008f, .0065f }, 10, steel);
            }
            return m;
        }
    }
}
