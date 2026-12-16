using System;
using System.IO;
using System.Runtime.InteropServices;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace PragueDrive
{
    /// <summary>Animated pedestrians on the baked Smíchov pavements.</summary>
    internal sealed class StreetCrowd : IDisposable
    {
        sealed class Rig
        {
            readonly Transform body;
            readonly Transform[] joints = new Transform[Stride.Bind.Length];
            readonly SkinnedMeshRenderer renderer;
            static readonly Bounds WalkBounds = new Bounds(new Vector3(0,.94f,0), new Vector3(1.6f,2.2f,1.9f));

            internal Rig(Transform parent, Material cloth)
            {
                body = Child("Resident", parent);
                for (int i=0; i<joints.Length; i++) joints[i] = Child("Joint "+i, body);
                renderer = body.gameObject.AddComponent<SkinnedMeshRenderer>();
                renderer.rootBone = body;
                renderer.bones = joints;
                renderer.sharedMaterial = cloth;
                renderer.quality = SkinQuality.Bone2;
                renderer.shadowCastingMode = ShadowCastingMode.On;
                renderer.receiveShadows = true;
                renderer.updateWhenOffscreen = false;
            }

            internal void Hide() => renderer.enabled = false;

            internal void Present(Stride pose, Mesh clothing)
            {
                body.SetLocalPositionAndRotation(Vector(pose.Origin), Rotation(pose.Rotation));
                body.localScale = Vector(pose.Scale);
                for (int i=0; i<joints.Length; i++)
                {
                    var bone = pose.Joints[i];
                    joints[i].SetLocalPositionAndRotation(Vector(bone.Point), Rotation(bone.Rotation));
                }
                if (renderer.sharedMesh != clothing)
                {
                    renderer.sharedMesh = clothing;
                    renderer.localBounds = WalkBounds;
                }
                renderer.enabled = true;
            }
        }

        static Transform Child(string name, Transform parent)
        {
            var child = new GameObject(name).transform;
            child.SetParent(parent, false);
            return child;
        }

        static Vector3 Vector(System.Numerics.Vector3 p) => new Vector3(p.X,p.Y,p.Z);
        static Quaternion Rotation(System.Numerics.Quaternion q) => new Quaternion(q.X,q.Y,q.Z,q.W);

        readonly StreetLife street;
        internal DriveObstacle[] Boxes => street.Boxes;
        readonly Stride pose = new Stride();
        readonly Transform root;
        readonly Material cloth, contact;
        readonly Mesh[] wardrobe = new Mesh[24];
        readonly Rig[] rigs;
        int used;

        readonly Footprints patches;
        readonly Mesh shadows;
        readonly MeshRenderer groundRenderer;
        readonly Vector3[] positions;
        readonly Color32[] colors;
        bool disposed;

        internal StreetCrowd(MeshLibrary art, Transform parent, DistrictGround ground)
        {
            if (art == null) throw new ArgumentNullException(nameof(art));
            var routes = Resources.Load<TextAsset>("Crowd/Promenades");
            var residents = Resources.Load<TextAsset>("Crowd/Residents");
            var track = Resources.Load<TextAsset>("Transit/Track");
            var atlas = Resources.Load<Texture2D>("Crowd/Cloth");
            var surface = Resources.Load<Shader>("Shaders/PragueSurface");
            if (!routes || !residents || !track || !atlas || !surface) throw new FileNotFoundException("Missing crowd resources.");
            street = new StreetLife(routes.text, ground, track.text);
            rigs = new Rig[street.Residents.Length];
            patches = new Footprints(rigs.Length);
            positions = new Vector3[patches.Points.Length];
            colors = new Color32[positions.Length];
            root = Child("Pavements", parent);
            try
            {
                ReadClothing(residents.bytes);
                cloth = new Material(surface) { name = "Wool and leather" };
                cloth.SetTexture("_BaseMap", atlas);
                cloth.SetFloat("_Smoothness", .14f);
                cloth.SetFloat("_Cull", (int)CullMode.Off);

                contact = new Material(surface) { name = "Pavement contact" };
                contact.SetTexture("_BaseMap", Texture2D.whiteTexture);
                contact.SetFloat("_Mode", 2);
                contact.SetFloat("_Contact", 1);
                contact.SetFloat("_Cull", (int)CullMode.Off);
                contact.SetFloat("_SrcBlend", (int)BlendMode.SrcAlpha);
                contact.SetFloat("_DstBlend", (int)BlendMode.OneMinusSrcAlpha);
                contact.SetFloat("_ZWrite", 0);
                contact.SetOverrideTag("RenderType", "Transparent");
                contact.renderQueue = (int)RenderQueue.Transparent;
                shadows = new Mesh { name = "Footfall" };
                if (positions.Length > ushort.MaxValue) shadows.indexFormat = IndexFormat.UInt32;
                shadows.MarkDynamic();
                root.gameObject.AddComponent<MeshFilter>().sharedMesh = shadows;
                groundRenderer = root.gameObject.AddComponent<MeshRenderer>();
                groundRenderer.sharedMaterial = contact;
                groundRenderer.shadowCastingMode = ShadowCastingMode.Off;
                groundRenderer.receiveShadows = false;
            }
            catch
            {
                Dispose();
                throw;
            }
        }

        // MeshLibrary is for static batches. The same PD01 reader feeds this
        // upload path so a skinned mesh can receive bind poses and weights
        // before releasing its CPU data. Each pair of levels shares one rig.
        void ReadClothing(byte[] data)
        {
            var bind = new Matrix4x4[Stride.Bind.Length];
            for (int i=0; i<bind.Length; i++)
                bind[i] = Matrix4x4.Translate(-Vector(Stride.Bind[i]));
            int count = 0;
            MeshPack.Read(data, JsonUtility.FromJson<MeshPack.Manifest>, batch =>
            {
                if (count >= wardrobe.Length || batch.Info.part != "resident"+(count/2) ||
                    batch.Info.texture != "Crowd/Cloth" || !batch.Info.hasUV || !batch.Info.hasColor)
                    throw new InvalidDataException("Unexpected crowd mesh.");
                var uv = MemoryMarshal.Cast<float,Vector2>(batch.UVs).ToArray();
                var color = MemoryMarshal.Cast<byte,Color32>(batch.Colors).ToArray();
                var weights = new BoneWeight[uv.Length];
                for (int i=0; i<weights.Length; i++)
                {
                    int a = (int)uv[i].x, b = (int)uv[i].y;
                    if ((uint)a >= bind.Length || (uint)b >= bind.Length)
                        throw new InvalidDataException("Invalid crowd joint.");
                    uv[i].x -= a;
                    uv[i].y -= b;
                    float w = color[i].a/255f;
                    color[i].a = 255;
                    if (w > .5f) { (a,b) = (b,a); w = 1-w; }
                    weights[i] = new BoneWeight { boneIndex0 = a, boneIndex1 = b, weight0 = 1-w, weight1 = w };
                }
                var mesh = wardrobe[count++] = new Mesh { name = batch.Info.name };
                if (batch.Info.nv > ushort.MaxValue) mesh.indexFormat = IndexFormat.UInt32;
                mesh.vertices = MemoryMarshal.Cast<float,Vector3>(batch.Positions).ToArray();
                mesh.normals = MemoryMarshal.Cast<float,Vector3>(batch.Normals).ToArray();
                mesh.uv = uv;
                mesh.colors32 = color;
                mesh.triangles = batch.Indices.ToArray();
                mesh.bindposes = bind;
                mesh.boneWeights = weights;
                mesh.UploadMeshData(true);
            });
            if (count != wardrobe.Length) throw new InvalidDataException("Incomplete crowd wardrobe.");
        }

        internal void Reset(DriveModel car)
        {
            street.Reset(car);
            Draw();
        }

        internal void Step(DriveModel car, float dt, DriveObstacle walker = default)
        {
            street.Step(car, dt, walker);
            Draw();
        }

        void Draw()
        {
            patches.Clear();
            int n = 0;
            foreach (var person in street.Residents)
            {
                if (!person.Visible) continue;
                pose.Solve(street, person);
                patches.Add(pose, street, person);
                var rig = rigs[n] ??= new Rig(root, cloth);
                rig.Present(pose, wardrobe[person.Batch]);
                n++;
            }
            for (int i=n; i<used; i++) rigs[i].Hide();
            used = n;

            groundRenderer.enabled = patches.Count != 0;
            if (patches.Count == 0) return;
            for (int i=0; i<patches.Count; i++)
            {
                positions[i] = Vector(patches.Points[i]);
                colors[i] = new Color32(36,30,30,patches.Opacity[i]);
            }
            shadows.Clear();
            shadows.SetVertices(positions, 0, patches.Count);
            shadows.SetColors(colors, 0, patches.Count);
            shadows.SetIndices(patches.Indices, 0, patches.IndexCount, MeshTopology.Triangles, 0);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            Object.Destroy(root.gameObject);
            foreach (var mesh in wardrobe) if (mesh) Object.Destroy(mesh);
            if (shadows) Object.Destroy(shadows);
            if (cloth) Object.Destroy(cloth);
            if (contact) Object.Destroy(contact);
        }
    }
}
