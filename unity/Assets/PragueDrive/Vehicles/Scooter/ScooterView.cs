using System;
using System.Collections.Generic;
using UnityEngine;

namespace PragueDrive
{
    /// <summary>
    /// Draws the shared scooters. One mesh built in code (deck, two small
    /// wheels, stem, bar, grips, a lamp and a coloured stem panel) is shared
    /// by every scooter. The livery is a made-up two-tone with no name or
    /// logo, so it stands for no real operator.
    /// </summary>
    sealed class ScooterView : IDisposable
    {
        // Fictional fleet livery (design): plum body, warm white panel.
        static readonly Color32 Body = new Color32(92, 52, 118, 255);
        static readonly Color32 Panel = new Color32(236, 228, 214, 255);
        static readonly Color32 Rubber = new Color32(28, 28, 30, 255);
        static readonly Color32 Metal = new Color32(120, 122, 126, 255);
        static readonly Color32 Grip = new Color32(40, 40, 42, 255);
        static readonly Color32 Lamp = new Color32(250, 246, 220, 255);
        static readonly Color32 Tail = new Color32(170, 20, 20, 255);

        readonly GameObject root;
        readonly Mesh mesh;
        readonly Material material;
        readonly List<Transform> bodies = new List<Transform>();

        internal ScooterView(Transform parent, Shader surface, ScooterFleet fleet)
        {
            if (!surface) throw new ArgumentNullException(nameof(surface));
            root = new GameObject("Shared scooters");
            root.transform.SetParent(parent, false);
            mesh = Build();
            material = new Material(surface) { name = "Shared scooter" };
            material.SetTexture("_BaseMap", Texture2D.whiteTexture);
            material.SetColor("_BaseColor", Color.white);
            material.SetFloat("_Smoothness", .35f);
            foreach (var s in fleet.Scooters)
            {
                var go = new GameObject("Scooter " + s.Id);
                go.transform.SetParent(root.transform, false);
                go.AddComponent<MeshFilter>().sharedMesh = mesh;
                var r = go.AddComponent<MeshRenderer>();
                r.sharedMaterial = material;
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
                bodies.Add(go.transform);
            }
        }

        /// <summary>Place every scooter. The ridden one leans into the turn by lean degrees.</summary>
        internal void Sync(ScooterFleet fleet, float lean, float riddenY)
        {
            for (int i = 0; i < bodies.Count && i < fleet.Scooters.Count; i++)
            {
                var s = fleet.Scooters[i];
                bool ridden = s == fleet.Ridden;
                float roll = ridden ? lean : s.Lying ? -78 : -5; // a kickstand on the left
                float y = ridden ? riddenY : s.GroundY + (s.Lying ? .05f : 0);
                bodies[i].SetPositionAndRotation(new Vector3(s.X, y, s.Z), Quaternion.Euler(0, s.Yaw, roll));
            }
        }

        public void Dispose()
        {
            if (root) UnityEngine.Object.Destroy(root);
            if (mesh) UnityEngine.Object.Destroy(mesh);
            if (material) UnityEngine.Object.Destroy(material);
        }

        // Local axes: +Z forward, +X right, +Y up, origin on the ground
        // midway between the wheels. Sizes are design, close to a common
        // stand-up scooter (0.9 m wheelbase, 0.2 m wheels, bar at 1.1 m).
        static Mesh Build()
        {
            var b = new Builder();
            b.Box(new Vector3(0, .1f, -.03f), new Vector3(.17f, .055f, .74f), Body);           // deck
            b.Box(new Vector3(0, .128f, -.05f), new Vector3(.15f, .004f, .6f), Rubber);         // grip tape
            b.Box(new Vector3(0, .17f, -.47f), new Vector3(.07f, .02f, .18f), Body);            // rear guard
            b.Box(new Vector3(0, .165f, -.555f), new Vector3(.05f, .025f, .01f), Tail);         // tail lamp
            b.Wheel(new Vector3(0, .1f, -.45f), .1f, .05f, Rubber, Metal);
            b.Wheel(new Vector3(0, .1f, .45f), .1f, .05f, Rubber, Metal);
            b.Rod(new Vector3(0, .1f, .45f), new Vector3(0, .2f, .38f), .035f, Metal);          // fork
            b.Rod(new Vector3(0, .2f, .38f), new Vector3(0, 1.08f, .3f), .045f, Body);          // stem
            b.Rod(new Vector3(0, .55f, .343f), new Vector3(0, .95f, .31f), .052f, Panel);       // stem panel
            b.Box(new Vector3(0, 1.08f, .3f), new Vector3(.54f, .03f, .03f), Metal);            // bar
            b.Box(new Vector3(-.23f, 1.08f, .3f), new Vector3(.1f, .04f, .04f), Grip);
            b.Box(new Vector3(.23f, 1.08f, .3f), new Vector3(.1f, .04f, .04f), Grip);
            b.Box(new Vector3(0, .98f, .335f), new Vector3(.06f, .05f, .03f), Lamp);            // head lamp
            b.Rod(new Vector3(-.07f, .07f, -.2f), new Vector3(-.17f, .005f, -.24f), .02f, Metal); // kickstand
            return b.Mesh("Shared scooter");
        }

        sealed class Builder
        {
            readonly List<Vector3> v = new List<Vector3>();
            readonly List<Vector3> n = new List<Vector3>();
            readonly List<Color32> c = new List<Color32>();
            readonly List<int> t = new List<int>();

            // Winds the face so its front looks away from the inside point.
            void Quad(Vector3 a, Vector3 b, Vector3 d, Vector3 e, Color32 colour, Vector3 inside)
            {
                var normal = Vector3.Cross(d - a, e - b);
                if (Vector3.Dot(normal, (a + b + d + e) * .25f - inside) < 0)
                {
                    (b, e) = (e, b);
                    normal = -normal;
                }
                normal = normal.normalized;
                int i = v.Count;
                v.Add(a); v.Add(b); v.Add(d); v.Add(e);
                for (int k = 0; k < 4; k++) { n.Add(normal); c.Add(colour); }
                t.Add(i); t.Add(i + 1); t.Add(i + 2);
                t.Add(i); t.Add(i + 2); t.Add(i + 3);
            }

            // A box from its centre and full size.
            internal void Box(Vector3 centre, Vector3 size, Color32 colour) =>
                Frame(centre, Vector3.right * size.x * .5f, Vector3.up * size.y * .5f, Vector3.forward * size.z * .5f, colour);

            void Frame(Vector3 o, Vector3 x, Vector3 y, Vector3 z, Color32 colour)
            {
                Quad(o - x - y + z, o - x + y + z, o + x + y + z, o + x - y + z, colour, o); // front
                Quad(o + x - y - z, o + x + y - z, o - x + y - z, o - x - y - z, colour, o); // back
                Quad(o + x - y + z, o + x + y + z, o + x + y - z, o + x - y - z, colour, o); // right
                Quad(o - x - y - z, o - x + y - z, o - x + y + z, o - x - y + z, colour, o); // left
                Quad(o - x + y + z, o - x + y - z, o + x + y - z, o + x + y + z, colour, o); // top
                Quad(o - x - y - z, o - x - y + z, o + x - y + z, o + x - y - z, colour, o); // bottom
            }

            // A square bar of this thickness from a to b, in the YZ plane.
            internal void Rod(Vector3 a, Vector3 b, float thickness, Color32 colour)
            {
                var axis = b - a;
                var along = axis * .5f;
                var side = Vector3.right * thickness * .5f;
                var up = Vector3.Cross(axis.normalized, Vector3.right).normalized * thickness * .5f;
                if (Mathf.Abs(axis.x) > .01f)
                {
                    side = Vector3.Cross(Vector3.up, axis).normalized * thickness * .5f;
                    up = Vector3.Cross(axis, side).normalized * thickness * .5f;
                }
                Frame((a + b) * .5f, side, up, along, colour);
            }

            // A twelve-sided tyre around the X axis with a grey hub on each face.
            internal void Wheel(Vector3 centre, float radius, float width, Color32 tyre, Color32 hub)
            {
                const int sides = 12;
                float h = width * .5f;
                for (int k = 0; k < sides; k++)
                {
                    float a0 = k * Mathf.PI * 2 / sides, a1 = (k + 1) * Mathf.PI * 2 / sides;
                    var p0 = new Vector3(0, Mathf.Cos(a0) * radius, Mathf.Sin(a0) * radius);
                    var p1 = new Vector3(0, Mathf.Cos(a1) * radius, Mathf.Sin(a1) * radius);
                    var l = Vector3.left * h;
                    Quad(centre + p0 + l, centre + p1 + l, centre + p1 - l, centre + p0 - l, tyre, centre);
                    Quad(centre + l, centre + l, centre + p1 * .55f + l, centre + p0 * .55f + l, hub, centre);
                    Quad(centre - l, centre - l, centre + p0 * .55f - l, centre + p1 * .55f - l, hub, centre);
                    Quad(centre + p0 * .55f + l, centre + p1 * .55f + l, centre + p1 + l, centre + p0 + l, tyre, centre);
                    Quad(centre + p1 * .55f - l, centre + p0 * .55f - l, centre + p0 - l, centre + p1 - l, tyre, centre);
                }
            }

            internal Mesh Mesh(string name)
            {
                var mesh = new Mesh { name = name };
                mesh.SetVertices(v);
                mesh.SetNormals(n);
                mesh.SetColors(c);
                mesh.SetUVs(0, new Vector2[v.Count]);
                mesh.SetTriangles(t, 0);
                mesh.RecalculateBounds();
                mesh.UploadMeshData(true);
                return mesh;
            }
        }
    }
}
