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
        static readonly int RoofCount = Shader.PropertyToID("_ShowerRoofCount");
        static readonly int RoofCentres = Shader.PropertyToID("_ShowerRoofCentres");
        static readonly int RoofAxes = Shader.PropertyToID("_ShowerRoofAxes");
        readonly ShowerField field;
        readonly SightLine sight;
        readonly Vector4[] roofCentres = new Vector4[ShowerField.MaxVisibleRoofs];
        readonly Vector4[] roofAxes = new Vector4[ShowerField.MaxVisibleRoofs];
        readonly GameObject root;
        readonly MeshRenderer renderer;
        readonly Material material;
        readonly Mesh mesh;

        internal StreetShower(Transform parent, DistrictGround ground, SightLine sight)
        {
            var shader = Resources.Load<Shader>("Shaders/PragueShower");
            if (!shader || !shader.isSupported) throw new InvalidOperationException("Rain shader unavailable.");
            field = new ShowerField(ground.Sample);
            this.sight = sight;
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
        internal void Sync(Camera lens, DriveModel car, in RidePose pose, float seconds, float intensity,
                           Transform coach = null, float speed = 0, bool riding = false, float? replaySpeed = null)
        {
            float level = ShowerField.Level(intensity);
            if (!lens || level == 0)
            {
                renderer.enabled = false;
                return;
            }
            Vector3 eye = lens.transform.position;
            root.transform.position = eye;
            SetRoofs(eye);
            if (field.Centre(eye.x, eye.z))
            {
                int start = ShowerField.Drops * 4;
                mesh.SetVertexBufferData(field.Vertices, start, start, ShowerField.Impacts * 4, 0, Flags);
            }

            // Match GtView's shell pivot, including pitch and roll on hills.
            var pivot = new Vector3((float)pose.X, pose.BodyHeight + .508f, (float)pose.Z);
            var lean = Quaternion.Euler(pose.Pitch, pose.Yaw, pose.Roll);
            material.SetMatrix(Body, Matrix4x4.TRS(pivot, lean, Vector3.one).inverse);
            float carSpeed = replaySpeed ?? car.Speed;
            Vector3 travel = lean * Vector3.forward * carSpeed;
            material.SetVector(Travel, travel);
            material.SetVector(DropTravel, riding && coach ? coach.forward * speed : travel);
            if (coach) material.SetMatrix(Coach, coach.worldToLocalMatrix);
            material.SetVector(State, new Vector4(ShowerField.Clock(seconds), level, ShowerField.Span, coach ? 1 : 0));

            // The hubs follow yaw only. Read their separate suspension heights.
            var heading = Quaternion.Euler(0, pose.Yaw, 0);
            Vector3 forward = heading * Vector3.forward;
            Vector3 rear = pivot - forward * car.HalfWheelbase;
            Vector3 offset = heading * Vector3.right * car.HalfTrack;
            float behind = Vector3.Dot(pivot - eye, forward);
            Tyre(Left, rear - offset, pose.WheelHeight(2) - car.WheelRadius, carSpeed, behind);
            Tyre(Right, rear + offset, pose.WheelHeight(3) - car.WheelRadius, carSpeed, behind);
            renderer.enabled = true;
        }

        void Tyre(int key, Vector3 hub, float y, float speed, float behind)
        {
            float amount = field.SprayLevel(hub.x, y, hub.z, speed, behind);
            if (amount > 0) amount *= 1 - ShowerField.CoverAt(sight.Overhangs, hub.x, y, hub.z);
            material.SetVector(key, new Vector4(hub.x, y, hub.z, amount));
        }

        void SetRoofs(Vector3 eye)
        {
            int count = 0;
            foreach (var (roof, ceiling) in sight.Overhangs)
            {
                if (!ShowerField.NearEye(in roof, eye.x, eye.z)) continue;
                if (count == roofCentres.Length) break;
                roofCentres[count] = new Vector4(roof.X, ceiling, roof.Z, 0);
                roofAxes[count++] = new Vector4(roof.C, roof.S, roof.HalfWidth, roof.HalfLength);
            }
            material.SetFloat(RoofCount, count);
            if (count == 0) return;
            material.SetVectorArray(RoofCentres, roofCentres);
            material.SetVectorArray(RoofAxes, roofAxes);
        }

        public void Dispose()
        {
            UnityEngine.Object.Destroy(root);
            UnityEngine.Object.Destroy(mesh);
            UnityEngine.Object.Destroy(material);
        }
    }
}
