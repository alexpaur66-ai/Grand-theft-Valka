using System;
using UnityEngine;
using UnityEngine.Rendering;

namespace PragueDrive
{
    sealed class StreetShower : IDisposable
    {
        const MeshUpdateFlags Flags = MeshUpdateFlags.DontRecalculateBounds | MeshUpdateFlags.DontValidateIndices;
        static readonly int State = Shader.PropertyToID("_ShowerState");
        static readonly int Body = Shader.PropertyToID("_ShowerBody");
        static readonly int Travel = Shader.PropertyToID("_ShowerTravel");
        static readonly int DropTravel = Shader.PropertyToID("_ShowerDropTravel");
        static readonly int Coach = Shader.PropertyToID("_ShowerCoach");
        static readonly int Left = Shader.PropertyToID("_ShowerLeft");
        static readonly int Right = Shader.PropertyToID("_ShowerRight");
        readonly ShowerField field;
        readonly GameObject root;
        readonly MeshRenderer renderer;
        readonly Material material;
        readonly Mesh mesh;

        internal StreetShower(Transform parent, DistrictGround ground)
        {
            var shader = Resources.Load<Shader>("Shaders/PragueShower");
            if (!shader || !shader.isSupported) throw new InvalidOperationException("Rain shader unavailable.");
            field = new ShowerField(ground.Sample);
            material = new Material(shader) { name = "Smíchov rain" };
            mesh = new Mesh { name = "Rain and spray" };
            mesh.MarkDynamic();
            mesh.SetVertexBufferParams(field.Vertices.Length,
                new VertexAttributeDescriptor(VertexAttribute.Position, VertexAttributeFormat.Float32, 3),
                new VertexAttributeDescriptor(VertexAttribute.TexCoord0, VertexAttributeFormat.Float32, 4),
                new VertexAttributeDescriptor(VertexAttribute.TexCoord1, VertexAttributeFormat.Float32, 2));
            mesh.SetVertexBufferData(field.Vertices, 0, 0, field.Vertices.Length, 0, Flags);
            var indices = new ushort[ShowerField.Quads * 6];
            for (int i = 0; i < ShowerField.Quads; ++i)
            {
                int k = 6 * i, v = 4 * i;
                indices[k] = (ushort)v;
                indices[k + 1] = (ushort)(v + 1);
                indices[k + 2] = (ushort)(v + 2);
                indices[k + 3] = (ushort)(v + 1);
                indices[k + 4] = (ushort)(v + 3);
                indices[k + 5] = (ushort)(v + 2);
            }
            mesh.SetIndices(indices, MeshTopology.Triangles, 0, false);
            mesh.bounds = new Bounds(Vector3.zero, Vector3.one * (ShowerField.Span + 2));

            root = new GameObject("Street shower");
            root.transform.SetParent(parent, true);
            root.AddComponent<MeshFilter>().sharedMesh = mesh;
            renderer = root.AddComponent<MeshRenderer>();
            renderer.enabled = false;
            renderer.sharedMaterial = material;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            renderer.motionVectorGenerationMode = MotionVectorGenerationMode.ForceNoMotion;
            renderer.lightProbeUsage = LightProbeUsage.Off;
            renderer.reflectionProbeUsage = ReflectionProbeUsage.Off;
        }

        // The lens moves the culling bounds only. The shader uses each
        // rendering camera's eye, including the optional centre mirror.
        internal void Sync(Camera lens, DriveModel car, float seconds, float intensity,
                           Transform coach = null, float speed = 0, bool riding = false)
        {
            float level = ShowerField.Level(intensity);
            if (!lens || level == 0)
            {
                renderer.enabled = false;
                return;
            }
            Vector3 eye = lens.transform.position;
            root.transform.position = eye;
            if (field.Centre(eye.x, eye.z))
            {
                int start = ShowerField.Drops * 4;
                mesh.SetVertexBufferData(field.Vertices, start, start, ShowerField.Impacts * 4, 0, Flags);
            }

            // Match GtView's shell pivot, including pitch and roll on hills.
            var pivot = new Vector3(car.X, car.BodyHeight + .508f, car.Z);
            var lean = Quaternion.Euler(car.Pitch, car.Yaw, car.Roll);
            material.SetMatrix(Body, Matrix4x4.TRS(pivot, lean, Vector3.one).inverse);
            Vector3 travel = lean * Vector3.forward * car.Speed;
            material.SetVector(Travel, travel);
            material.SetVector(DropTravel, riding && coach ? coach.forward * speed : travel);
            if (coach) material.SetMatrix(Coach, coach.worldToLocalMatrix);
            material.SetVector(State, new Vector4(ShowerField.Clock(seconds), level, ShowerField.Span, coach ? 1 : 0));

            // The hubs follow yaw only. Read their separate suspension heights.
            var heading = Quaternion.Euler(0, car.Yaw, 0);
            Vector3 forward = heading * Vector3.forward;
            Vector3 rear = pivot - forward * DriveModel.Axle;
            Vector3 offset = heading * Vector3.right * DriveModel.Track;
            float behind = Vector3.Dot(pivot - eye, forward);
            Tyre(Left, rear - offset, car.WheelHeight(2), car.Speed, behind);
            Tyre(Right, rear + offset, car.WheelHeight(3), car.Speed, behind);
            renderer.enabled = true;
        }

        void Tyre(int key, Vector3 hub, float height, float speed, float behind)
        {
            float y = height - DriveModel.TyreRadius;
            float amount = field.SprayLevel(hub.x, y, hub.z, speed, behind);
            material.SetVector(key, new Vector4(hub.x, y, hub.z, amount));
        }

        public void Dispose()
        {
            UnityEngine.Object.Destroy(root);
            UnityEngine.Object.Destroy(mesh);
            UnityEngine.Object.Destroy(material);
        }
    }
}
