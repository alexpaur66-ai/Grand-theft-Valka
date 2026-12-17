#if !SIGNAL_CHECK
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

// Task 227: the Unity side of the Anděl signal heads. Two meshes, two
// renderers, two draw calls for all heads: an opaque body mesh and an unlit
// lamp mesh. Lamp vertex colours are rewritten only when a lamp changes.
// Not compiled by unity/Checks/SignalCycles (SIGNAL_CHECK); no Unity editor
// or player has run this file yet.
namespace PragueDrive.Signals
{
    public sealed class SignalHeadView : IDisposable
    {
        readonly SignalHeadModel model;
        readonly Lamp[] outputs;
        readonly GameObject root;
        readonly Mesh body, lamps;
        readonly Material bodyMaterial, lampMaterial;
        readonly Color32[] colors;
        readonly bool[] lit;
        static readonly int BaseColor = Shader.PropertyToID("_BaseColor");
        float lastIntensity = -1;

        /// <param name="ground">Pavement height (m) at a pole foot; called once per head while building.</param>
        public SignalHeadView(SignalHeadModel model, Transform parent, Shader surface, Func<float, float, float> ground)
        {
            this.model = model ?? throw new ArgumentNullException(nameof(model));
            if (surface == null) throw new ArgumentNullException(nameof(surface));
            root = new GameObject("Anděl signals");
            root.transform.SetParent(parent, false);

            // Each pose sits on its own ground height: lift its vertices by that height.
            var footY = new float[model.Poses.Length];
            for (int h = 0; h < footY.Length; ++h) footY[h] = ground(model.Poses[h].X, model.Poses[h].Z);

            body = Build("Signal bodies", model.BodyPositions, model.BodyNormals, model.BodyIndices, footY, null);
            lamps = Build("Signal lamps", model.LampPositions, model.LampNormals, model.LampIndices, footY, model);
            lamps.MarkDynamic();
            colors = new Color32[model.LampVertices];
            var allLamps = new List<Lamp>(model.Lamps);
            allLamps.AddRange(model.RequestLamps);
            outputs = allLamps.ToArray();
            if (outputs.Length > 64) throw new InvalidOperationException("Too many replay signal lamps.");
            lit = new bool[outputs.Length];

            var bodyColors = new Color32[model.BodyVertices];
            for (int i = 0; i < bodyColors.Length; ++i)
                bodyColors[i] = new Color32(model.BodyColors[4 * i], model.BodyColors[4 * i + 1], model.BodyColors[4 * i + 2], 255);
            body.colors32 = bodyColors;

            bodyMaterial = new Material(surface) { name = "Signal housings" };
            bodyMaterial.SetTexture("_BaseMap", Texture2D.whiteTexture);
            bodyMaterial.SetFloat("_Smoothness", .38f);
            lampMaterial = new Material(surface) { name = "Signal lamps" };
            lampMaterial.SetTexture("_BaseMap", Texture2D.whiteTexture);
            lampMaterial.SetFloat("_Mode", 3);   // unlit finish of PragueSurface

            Renderer(body, bodyMaterial, ShadowCastingMode.On);
            Renderer(lamps, lampMaterial, ShadowCastingMode.Off);
            for (int k = 0; k < lit.Length; ++k) Paint(k, false);
            lamps.colors32 = colors;
        }

        Mesh Build(string name, System.Collections.Generic.List<float> p, System.Collections.Generic.List<float> n,
            System.Collections.Generic.List<int> idx, float[] footY, SignalHeadModel lampOwner)
        {
            int count = p.Count / 3;
            var v = new Vector3[count]; var nn = new Vector3[count];
            // Heads are emitted in pose order; find each vertex's head by position (nearest pose).
            for (int i = 0; i < count; ++i)
            {
                float x = p[3 * i], z = p[3 * i + 2];
                int best = 0; float bd = float.MaxValue;
                for (int h = 0; h < model.Poses.Length; ++h)
                {
                    float dx = model.Poses[h].X - x, dz = model.Poses[h].Z - z, d = dx * dx + dz * dz;
                    if (d < bd) { bd = d; best = h; }
                }
                v[i] = new Vector3(x, p[3 * i + 1] + footY[best], z);
                nn[i] = new Vector3(n[3 * i], n[3 * i + 1], n[3 * i + 2]);
            }
            var mesh = new Mesh { name = name, indexFormat = count > 65000 ? IndexFormat.UInt32 : IndexFormat.UInt16 };
            mesh.vertices = v; mesh.normals = nn;
            mesh.triangles = idx.ToArray();
            mesh.RecalculateBounds();
            return mesh;
        }

        void Renderer(Mesh mesh, Material material, ShadowCastingMode shadows)
        {
            var go = new GameObject(mesh.name);
            go.transform.SetParent(root.transform, false);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = material;
            r.shadowCastingMode = shadows;
            r.receiveShadows = shadows == ShadowCastingMode.On;
        }

        void Paint(int k, bool on)
        {
            var lamp = outputs[k];
            for (int i = lamp.First; i < lamp.First + lamp.Count; ++i)
            {
                SignalHeadModel.LampVertexColor(lamp, i, on, out var r, out var g, out var b);
                colors[i] = new Color32(r, g, b, 255);
            }
            lit[k] = on;
        }

        /// <summary>Call once per frame after stepping the controller. Uploads colours only
        /// when a lamp changed; the material tint only when daylight moved.</summary>
        public void Refresh(SignalController controller, float daylight)
        {
            ulong mask = 0;
            for (int k = 0; k < lit.Length; k++)
                if (SignalHeadModel.Lit(controller, outputs[k])) mask |= 1UL << k;
            Display(mask, daylight);
        }

        internal ulong Displayed { get; private set; }

        internal void Display(ulong mask, float daylight)
        {
            bool dirty = false;
            for (int k = 0; k < lit.Length; ++k)
            {
                bool on = (mask & (1UL << k)) != 0;
                if (on != lit[k]) { Paint(k, on); dirty = true; }
            }
            Displayed = mask;
            if (dirty) lamps.colors32 = colors;
            float intensity = SignalHeadModel.LampIntensity(daylight);
            if (Mathf.Abs(intensity - lastIntensity) > .01f)
            {
                lastIntensity = intensity;
                lampMaterial.SetVector(BaseColor, new Vector4(intensity, intensity, intensity, 1));
            }
        }

        public void Dispose()
        {
            if (root != null) UnityEngine.Object.Destroy(root);
            UnityEngine.Object.Destroy(body); UnityEngine.Object.Destroy(lamps);
            UnityEngine.Object.Destroy(bodyMaterial); UnityEngine.Object.Destroy(lampMaterial);
        }
    }

    /// <summary>The integrator's three calls: create once with the district, Tick every
    /// frame, Reset on a district reset. Traffic and tram adapters hang off
    /// <see cref="Controller"/> and <see cref="Occupancy"/>.</summary>
    public sealed class AndelSignals : IDisposable
    {
        public readonly SignalController Controller;
        public readonly JunctionOccupancy Occupancy;
        readonly SignalHeadView view;

        public AndelSignals(Transform parent, Shader surface, Func<float, float, float> ground, int occupancySlots = 32)
        {
            var plan = AndelJunction.Plan();
            Controller = new SignalController(plan);
            Occupancy = new JunctionOccupancy(plan, occupancySlots);
            Controller.Clearance = Occupancy;
            view = new SignalHeadView(new SignalHeadModel(plan, AndelJunction.HeadPoses()), parent, surface, ground);
            Controller.Start();
        }

        /// <param name="seconds">Unscaled frame time.</param>
        public void Tick(float seconds, bool paused, float daylight)
        {
            Controller.Paused = paused;
            Controller.Step(seconds);
            view.Refresh(Controller, daylight);
        }

        public void Reset()
        {
            Controller.Reset();
            Occupancy.Clear();
            Controller.Start();
        }

        internal ulong Displayed => view.Displayed;
        internal void Display(ulong lamps, float daylight) => view.Display(lamps, daylight);

        public void Dispose() => view.Dispose();
    }
}
#endif
