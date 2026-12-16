using System;
using UnityEngine;
using UnityEngine.Rendering;
using V = System.Numerics.Vector3;

namespace PragueDrive
{
    // One transparent mesh of little domes on the outside of the windscreen.
    // The existing lens material samples the same street reflections as the
    // glass. After the first shower we change only vertex opacity.
    sealed class WindscreenWater : MonoBehaviour
    {
        const int Count = 1900, Ring = 8, Size = Ring + 1;
        struct Drop
        {
            public float Driver, Passenger, Start, End;
        }

        readonly Drop[] sites = new Drop[Count];
        readonly Color32[] colors = new Color32[Count * Size];
        readonly byte[] opacity = new byte[Count * Size];
        uint seed = 1974;
        Mesh mesh;

        float RandomUnit()
        {
            seed = unchecked(seed * 1664525u + 1013904223u);
            return (seed >> 8) * (1f / 16777216);
        }

        void Clear(ref Drop drop, float now)
        {
            float delay = RandomUnit();
            drop.Start = now + .12f + 2.6f * delay * delay;
            drop.End = drop.Start + 1.3f + 3.5f * RandomUnit();
        }

        static Vector3 Point(V p) => new Vector3(p.X, p.Y, p.Z);

        public void Build(Material glass, float time)
        {
            var vertices = new Vector3[colors.Length];
            var normals = new Vector3[colors.Length];
            var triangles = new int[Count * Ring * 3];
            var horizontal = V.UnitX;
            var up = WiperDrive.Up;
            var normal = WiperDrive.Out;
            float x = 0, s = 0;
            for (int i = 0; i < Count; ++i)
            {
                bool near = i % 5 == 4;
                // A smaller bead often settles beside a larger drop.
                if (near)
                {
                    x += (RandomUnit() - .5f) * .014f;
                    s += (RandomUnit() - .5f) * .022f;
                }
                else
                {
                    s = .086f + .66f * RandomUnit();
                    x = (2 * RandomUnit() - 1) * (.717f - s * .18f);
                }
                ref var site = ref sites[i];
                site.Driver = WiperDrive.Contact(true, x, s);
                site.Passenger = WiperDrive.Contact(false, x, s);
                Clear(ref site, time - RandomUnit() * 1.4f);
                var p = WiperDrive.Pane(x, s) + normal * .00035f;
                float r = RandomUnit();
                float radius = near ? .0008f : .00083f + .0021f * r * r;
                float lean = (RandomUnit() - .5f) * .7f;
                float tail = RandomUnit() < .08f ? 3.2f * RandomUnit() : 0;
                int first = i * Size;
                vertices[first] = Point(p + normal * (.44f * radius));
                normals[first] = Point(-normal);
                colors[first] = new Color32(82, 113, 127, 0);
                opacity[first] = 15;
                for (int j = 0; j < Ring; ++j)
                {
                    int k = first + 1 + j;
                    float a = j * (2 * MathF.PI / Ring);
                    float u = MathF.Cos(a), v = MathF.Sin(a);
                    float y = v + (v > 0 ? v * v * tail : 0);
                    var offset = horizontal * (u * (1 - .12f * v) + lean * y) + up * y;
                    vertices[k] = Point(p + radius * offset);
                    normals[k] = Point(V.Normalize(-normal * .74f + horizontal * u + up * v));
                    colors[k] = v < -.5f ? new Color32(229, 244, 250, 0) : new Color32(24, 33, 43, 0);
                    opacity[k] = (byte)(v < -.5f ? 98 : 72);
                    int t = (i * Ring + j) * 3;
                    triangles[t] = first;
                    triangles[t+1] = first + 1 + (j + 1) % Ring;
                    triangles[t+2] = k;
                }
            }

            mesh = new Mesh { name = "Rain on the GT windscreen" };
            mesh.MarkDynamic();
            mesh.vertices = vertices;
            mesh.normals = normals;
            mesh.colors32 = colors;
            mesh.triangles = triangles;
            gameObject.AddComponent<MeshFilter>().sharedMesh = mesh;
            var renderer = gameObject.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = glass;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
            renderer.receiveShadows = false;
        }

        public void Present(WiperDrive drive)
        {
            float low = drive.Low, high = drive.High;
            drive.Presented();
            float now = drive.Time;
            for (int i = 0; i < Count; ++i)
            {
                ref var site = ref sites[i];
                if (site.Driver >= low && site.Driver <= high ||
                    site.Passenger >= low && site.Passenger <= high || site.End < now)
                    Clear(ref site, now);
                float rise = Math.Clamp((now - site.Start) * 18, 0, 1);
                float fade = Math.Clamp((site.End - now) * 4, 0, 1);
                float level = rise * fade * drive.Rain;
                for (int k = i * Size; k < (i + 1) * Size; ++k)
                    colors[k].a = (byte)(opacity[k] * level);
            }
            mesh.colors32 = colors;
        }

        void OnDestroy()
        {
            if (mesh) Destroy(mesh);
        }
    }
}
