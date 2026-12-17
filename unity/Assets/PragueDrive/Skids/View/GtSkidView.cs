using System;
using UnityEngine;
using UnityEngine.Rendering;

namespace PragueDrive
{
    sealed class GtSkidView : IDisposable
    {
        const MeshUpdateFlags UploadFlags = MeshUpdateFlags.DontRecalculateBounds | MeshUpdateFlags.DontValidateIndices;
        static readonly int Clock = Shader.PropertyToID("_SkidClock");
        static readonly int InverseLifetime = Shader.PropertyToID("_SkidInverseLifetime");
        static readonly int InverseClockPeriod = Shader.PropertyToID("_SkidInverseClockPeriod");

        readonly GtSkids skids;
        readonly Mesh mesh;
        readonly Material material;
        readonly MeshRenderer renderer;
        readonly GameObject root;

        internal GtSkidView(Transform parent, DistrictGround ground)
        {
            var shader = Resources.Load<Shader>("Shaders/PragueSkids");
            if (!shader) throw new InvalidOperationException("The Prague skid mark shader is missing.");
            skids = new GtSkids(ground.Sample);
            material = new Material(shader) { name = "Vltava GT tyre rubber" };
            material.SetFloat(InverseLifetime, 1f / GtSkids.Lifetime);
            material.SetFloat(InverseClockPeriod, 1f / GtSkids.ClockPeriod);

            mesh = new Mesh { name = "Vltava GT tyre marks" };
            mesh.MarkDynamic();
            mesh.SetVertexBufferParams(skids.Vertices.Length,
                new VertexAttributeDescriptor(VertexAttribute.Position, VertexAttributeFormat.Float32, 3),
                new VertexAttributeDescriptor(VertexAttribute.TexCoord0, VertexAttributeFormat.Float32, 4));

            // A second turn of the same indices makes a wrapped ring one
            // contiguous draw range. Vertex uploads still wrap at the real end.
            ushort[] indices = new ushort[2 * GtSkids.Limit * GtSkids.IndicesPerStrip];
            for (int i = 0; i < 2 * GtSkids.Limit; i++)
            {
                int start = (i % GtSkids.Limit) * GtSkids.VerticesPerStrip;
                for (int row = 0; row < GtSkids.Sections; row++)
                {
                    int v = start + 2 * row;
                    int k = i * GtSkids.IndicesPerStrip + 6 * row;
                    indices[k] = (ushort)v;
                    indices[k + 1] = (ushort)(v + 2);
                    indices[k + 2] = (ushort)(v + 1);
                    indices[k + 3] = (ushort)(v + 1);
                    indices[k + 4] = (ushort)(v + 2);
                    indices[k + 5] = (ushort)(v + 3);
                }
            }
            mesh.SetIndexBufferParams(indices.Length, IndexFormat.UInt16);
            mesh.SetIndexBufferData(indices, 0, 0, indices.Length, UploadFlags);
            mesh.subMeshCount = 1;
            SelectRange();

            root = new GameObject("GT tyre marks");
            // Mesh vertices already use the district's world coordinates.
            root.transform.SetParent(parent, true);
            root.AddComponent<MeshFilter>().sharedMesh = mesh;
            renderer = root.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = material;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            renderer.motionVectorGenerationMode = MotionVectorGenerationMode.ForceNoMotion;
            renderer.lightProbeUsage = LightProbeUsage.Off;
            renderer.reflectionProbeUsage = ReflectionProbeUsage.Off;
            renderer.enabled = false;
        }

        internal void Step(DriveModel car, in RidePose pose, float dt, float frameSeconds, float throttle, float brake, bool handbrake)
        {
            if (skids.Step(car, pose, dt, frameSeconds, throttle, brake, handbrake))
            {
                int start = skids.WriteStart;
                int count = Math.Min(skids.WriteCount, GtSkids.Limit - start);
                Upload(start, count);
                Upload(0, skids.WriteCount - count);
                SelectRange();
                renderer.enabled = skids.Count != 0;
            }
            if (skids.Count != 0) material.SetFloat(Clock, skids.Clock);
        }

        void Upload(int first, int count)
        {
            if (count == 0) return;
            int offset = first * GtSkids.VerticesPerStrip;
            mesh.SetVertexBufferData(skids.Vertices, offset, offset, count * GtSkids.VerticesPerStrip, 0, UploadFlags);
        }

        void SelectRange()
        {
            skids.Bounds(out var lo, out var hi);
            Bounds bounds = new Bounds();
            if (skids.Count != 0)
                bounds.SetMinMax(new Vector3(lo.X, lo.Y - .01f, lo.Z), new Vector3(hi.X, hi.Y + .01f, hi.Z));
            mesh.SetSubMesh(0, new SubMeshDescriptor(skids.First * GtSkids.IndicesPerStrip,
                skids.Count * GtSkids.IndicesPerStrip)
            {
                bounds = bounds,
                // Indices are absolute and can cover both ends of the buffer.
                firstVertex = 0,
                vertexCount = skids.Count == 0 ? 0 : skids.Vertices.Length
            }, UploadFlags);
            mesh.bounds = bounds;
        }

        internal void Break() => skids.Break();

        // The shader's cyclic age rejects a strip from the future. Strips
        // that have already expired from the ring cannot be recovered.
        internal void ShowEarlier(float age) =>
            material.SetFloat(Clock, Mathf.Repeat(skids.Clock - age, GtSkids.ClockPeriod));

        internal void Reset()
        {
            skids.Reset();
            SelectRange();
            renderer.enabled = false;
        }

        public void Dispose()
        {
            UnityEngine.Object.Destroy(root);
            UnityEngine.Object.Destroy(mesh);
            UnityEngine.Object.Destroy(material);
        }
    }
}
