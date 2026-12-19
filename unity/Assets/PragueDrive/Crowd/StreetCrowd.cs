using System;
using System.IO;
using System.Runtime.InteropServices;
using PragueDrive.LookBack;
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
            readonly Transform umbrella, canopy;
            readonly MeshFilter frameMesh, canopyMesh;
            readonly MeshRenderer frameRenderer, canopyRenderer;
            static readonly Bounds WalkBounds = new Bounds(new Vector3(0,.94f,0), new Vector3(1.6f,2.2f,1.9f));

            internal Rig(Transform parent, Material cloth, Material fabric)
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

                // The umbrella is a separate rigid pair under the pavement root,
                // so the body's non-uniform build never skews the canopy.
                umbrella = Child("Umbrella", parent);
                canopy = Child("Canopy", umbrella);
                canopy.localPosition = new Vector3(0, Umbrellas.Apex, 0);
                (frameMesh, frameRenderer) = Part(umbrella, fabric);
                (canopyMesh, canopyRenderer) = Part(canopy, fabric);
            }

            static (MeshFilter, MeshRenderer) Part(Transform node, Material material)
            {
                var filter = node.gameObject.AddComponent<MeshFilter>();
                var part = node.gameObject.AddComponent<MeshRenderer>();
                part.sharedMaterial = material;
                part.shadowCastingMode = ShadowCastingMode.On;
                part.receiveShadows = true;
                part.enabled = false;
                return (filter, part);
            }

            internal void Hide()
            {
                renderer.enabled = false;
                frameRenderer.enabled = canopyRenderer.enabled = false;
            }

            // Street people share the wardrobe but wear the worn material.
            internal void Wear(Material material)
            {
                if (renderer.sharedMaterial != material) renderer.sharedMaterial = material;
            }

            internal void Present(Stride pose, Mesh clothing, Mesh frame, Mesh cover)
            {
                PlaceUmbrella(Umbrellas.Visible(pose.UmbrellaArm), pose.UmbrellaWorld, pose.UmbrellaWorldRotation,
                    pose.UmbrellaOpen, frame, cover);
                PlaceBody(pose.Origin, pose.Rotation, pose.Scale, clothing);
                for (int i=0; i<joints.Length; i++)
                {
                    var bone = pose.Joints[i];
                    joints[i].SetLocalPositionAndRotation(Vector(bone.Point), Rotation(bone.Rotation));
                }
            }

            internal void Present(ResidentFrame pose, Mesh clothing, Mesh frame, Mesh cover)
            {
                PlaceUmbrella(pose.CarryUmbrella, pose.UmbrellaWorld, pose.UmbrellaWorldRotation, pose.Open, frame, cover);
                PlaceBody(pose.Origin, pose.Rotation, pose.Scale, clothing);
                for (int i=0; i<joints.Length; i++)
                    joints[i].SetLocalPositionAndRotation(Vector(pose.Points[i]), Rotation(pose.Rotations[i]));
            }

            void PlaceUmbrella(bool visible, System.Numerics.Vector3 position, System.Numerics.Quaternion rotation,
                               float open, Mesh frame, Mesh cover)
            {
                bool carry = visible && frame && cover;
                frameRenderer.enabled = canopyRenderer.enabled = carry;
                if (!carry) return;
                umbrella.SetLocalPositionAndRotation(Vector(position), Rotation(rotation));
                canopy.localScale = Vector(Umbrellas.CanopyScale(open));
                if (frameMesh.sharedMesh != frame) frameMesh.sharedMesh = frame;
                if (canopyMesh.sharedMesh != cover) canopyMesh.sharedMesh = cover;
            }

            void PlaceBody(System.Numerics.Vector3 position, System.Numerics.Quaternion rotation,
                           System.Numerics.Vector3 scale, Mesh clothing)
            {
                body.SetLocalPositionAndRotation(Vector(position), Rotation(rotation));
                body.localScale = Vector(scale);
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
        readonly DomovyWaiting waiting;
        readonly Vector3 waitingExit;
        internal DriveObstacle[] Boxes => street.Boxes;
        internal (float Level, float Pan, float Colour) Conversations(float x, float z, float rightX, float rightZ) =>
            street.Conversations(x, z, rightX, rightZ);
        readonly Stride pose = new Stride();
        readonly PavementGait gait;
        readonly RagdollCrowd ragdolls;
        readonly CrowdAttention attention;
        readonly CrowdAttention.Subject[] subjects;
        readonly Transform root;
        readonly Material cloth, contact, fabric, worn, belongings;
        // One static mesh per person sitting or sleeping rough, by resident index.
        readonly MeshRenderer[] props;
        readonly Mesh[] propMeshes;
        readonly Transform propRoot;
        readonly Mesh[] wardrobe = new Mesh[24];
        // Frame and canopy per colourway, detailed first then the far version.
        readonly Mesh[] frames = new Mesh[2*Umbrellas.Colours.Length];
        readonly Mesh[] canopies = new Mesh[2*Umbrellas.Colours.Length];

        /// <summary>Rain hook, 0 dry to 1 full shower. Set before Step. The
        /// crowd reacts over simulated seconds and holds still while paused.</summary>
        internal float Rain { get; set; }
        internal bool Knockdowns { get => street.Knockdowns; set => street.Knockdowns = value; }
        /// <summary>Knocked-down people fall and get up as active ragdolls.
        /// Off draws the rigid topple. On by default.</summary>
        internal bool Ragdolls { get => ragdolls.On; set => ragdolls.On = value; }
        // Two companion tiers, switched live: surveyed rows only, or about 27% or 55% more people.
        internal const int CompanionTiers = 2;
        internal int Density { get => street.Density; set => street.Density = value; }
        internal int Walkers => street.AwakeCount;
        /// <summary>People sleeping rough, begging and drifting around Anděl.
        /// Only a crowd built with streetPeople has them; off by default.</summary>
        internal bool StreetPeople { get => street.StreetPeople; set => street.StreetPeople = value; }
        internal int StreetPeopleCount => street.StreetPeopleCount;
        /// <summary>Fastest pedestrian hit since the last call, in m/s, or zero.</summary>
        internal float TakeStrike() => street.TakeStrike();
        /// <summary>Crowd's own lagged response to Rain, 0 to 1.</summary>
        internal float Wetness { get; private set; }
        readonly Rig[] rigs;
        int used;
        readonly StreetLifeTape replayTape;
        readonly ResidentFrame[] replayFrames;
        readonly Rig[] replayRigs;
        readonly Transform replayRoot;
        int replayUsed;
        double replayTime = double.NaN;

        [StructLayout(LayoutKind.Sequential)]
        struct ContactVertex
        {
            public Vector3 Position;
            public Color32 Color;
        }

        const MeshUpdateFlags UploadFlags = MeshUpdateFlags.DontRecalculateBounds | MeshUpdateFlags.DontValidateIndices;
        readonly Footprints patches;
        readonly Mesh shadows;
        readonly MeshRenderer groundRenderer;
        readonly ContactVertex[] contactVertices;
        bool disposed;

        internal void ClearReplay() => replayTape.Clear();

        internal void RecordReplay(double time, bool discontinuity) => replayTape.Commit(time, discontinuity);

        internal void SetReplayHidden(bool hidden)
        {
            replayTime = double.NaN;
            if (!hidden)
            {
                for (int i = 0; i < replayUsed; i++) replayRigs[i].Hide();
                replayUsed = 0;
            }
            root.gameObject.SetActive(!hidden);
            replayRoot.gameObject.SetActive(hidden);
        }

        internal void ShowReplay(double time)
        {
            if (time == replayTime) return;
            replayTime = time;
            int n = 0;
            if (replayTape.TrySample(time, replayFrames))
                foreach (var person in replayFrames)
                {
                    if (!person.Visible || person.Batch >= wardrobe.Length || !wardrobe[person.Batch]) continue;
                    int style = person.UmbrellaStyle;
                    replayRigs[n].Wear(person.Resident >= street.StreetPeopleStart ? worn : cloth);
                    replayRigs[n++].Present(person, wardrobe[person.Batch],
                        style < frames.Length ? frames[style] : null, style < canopies.Length ? canopies[style] : null);
                }
            for (int i = n; i < replayUsed; i++) replayRigs[i].Hide();
            replayUsed = n;
        }

        internal StreetCrowd(MeshLibrary art, Transform parent, DistrictGround ground, SightLine sight, bool streetPeople = false)
        {
            if (art == null) throw new ArgumentNullException(nameof(art));
            var routes = Resources.Load<TextAsset>("Crowd/Promenades");
            var residents = Resources.Load<TextAsset>("Crowd/Residents");
            var track = Resources.Load<TextAsset>("Transit/Track");
            var returnTrack = Resources.Load<TextAsset>("Transit/ReturnTrack");
            var atlas = Resources.Load<Texture2D>("Crowd/Cloth");
            var surface = Resources.Load<Shader>("Shaders/PragueSurface");
            if (!routes || !residents || !track || !returnTrack || !atlas || !surface) throw new FileNotFoundException("Missing crowd resources.");
            var stop = Resources.Load<TextAsset>("Crowd/DomovyStop");
            if (stop)
            {
                waiting = new DomovyWaiting(stop.text, routes.text, ground, track.text, returnTrack.text, CompanionTiers, streetPeople,
                                         new HillInflow(ground));
                var exit = waiting.HidePoint;
                waitingExit = new Vector3(exit.X, ground.Sample(exit.X, exit.Y).Height + 1.05f, exit.Y);
            }
            street = waiting?.Street ?? new StreetLife(routes.text, ground, track.text, returnTrack.text,
                companionTiers: CompanionTiers, streetPeople: streetPeople);
            gait = new PavementGait(street.Residents.Length);
            ragdolls = new RagdollCrowd(street.Residents.Length);
            attention = new CrowdAttention(street.Residents.Length, sight);
            subjects = new CrowdAttention.Subject[street.Residents.Length];
            rigs = new Rig[street.Residents.Length];
            replayTape = StreetLifeCapture.Tape(street.Residents.Length);
            replayFrames = new ResidentFrame[replayTape.Slots];
            replayRigs = new Rig[replayTape.Slots];
            for (int i = 0; i < replayFrames.Length; i++) replayFrames[i] = new ResidentFrame(replayTape.JointCount);
            patches = new Footprints(rigs.Length);
            contactVertices = new ContactVertex[patches.Points.Length];
            root = Child("Pavements", parent);
            replayRoot = Child("Pavements replay", parent);
            replayRoot.gameObject.SetActive(false);
            propRoot = Child("Street people's belongings", parent);
            props = new MeshRenderer[street.Residents.Length];
            propMeshes = new Mesh[street.Residents.Length];
            try
            {
                ReadClothing(residents.bytes);
                cloth = new Material(surface) { name = "Wool and leather" };
                cloth.SetTexture("_BaseMap", atlas);
                cloth.SetFloat("_Smoothness", .14f);
                cloth.SetFloat("_Cull", (int)CullMode.Off);

                // Same atlas, dulled and darkened for clothes worn day and night.
                worn = new Material(surface) { name = "Worn wool and leather" };
                worn.SetTexture("_BaseMap", atlas);
                worn.SetFloat("_Smoothness", .07f);
                worn.SetFloat("_Cull", (int)CullMode.Off);
                worn.SetColor("_BaseColor", new Color(.60f, .565f, .52f, 1));

                belongings = new Material(surface) { name = "Cardboard and bags" };
                belongings.SetTexture("_BaseMap", Texture2D.whiteTexture);
                belongings.SetFloat("_Smoothness", .12f);
                belongings.SetFloat("_Cull", (int)CullMode.Off);
                for (int i = street.StreetPeopleStart; i < street.Residents.Length; i++)
                {
                    var person = street.Residents[i];
                    if (!person.Anchored) continue;
                    var node = Child("Belongings " + i, propRoot);
                    var mesh = propMeshes[i] = Upload(StreetProps.Build(street, person), "Belongings " + i);
                    node.gameObject.AddComponent<MeshFilter>().sharedMesh = mesh;
                    var part = props[i] = node.gameObject.AddComponent<MeshRenderer>();
                    part.sharedMaterial = belongings;
                    part.shadowCastingMode = ShadowCastingMode.On;
                    part.receiveShadows = true;
                    part.enabled = false;
                }

                fabric = new Material(surface) { name = "Umbrella nylon" };
                fabric.SetTexture("_BaseMap", Texture2D.whiteTexture);
                fabric.SetFloat("_Smoothness", .32f);
                fabric.SetFloat("_Cull", (int)CullMode.Back);
                // Allocate these while loading the district. The first F9
                // press and every seek can reuse the same render-only rigs.
                for (int i = 0; i < replayRigs.Length; i++)
                {
                    replayRigs[i] = new Rig(replayRoot, cloth, fabric);
                    replayRigs[i].Hide();
                }
                for (int i=0; i<Umbrellas.Colours.Length; i++)
                    for (int level=0; level<2; level++)
                    {
                        frames[2*i+level] = Upload(Umbrellas.Frame(i, level == 0), "Umbrella frame "+i+" "+level);
                        canopies[2*i+level] = Upload(Umbrellas.Canopy(i, level == 0), "Umbrella canopy "+i+" "+level);
                    }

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
                shadows.MarkDynamic();
                shadows.SetVertexBufferParams(contactVertices.Length,
                    new VertexAttributeDescriptor(VertexAttribute.Position, VertexAttributeFormat.Float32, 3),
                    new VertexAttributeDescriptor(VertexAttribute.Color, VertexAttributeFormat.UNorm8, 4));
                // Every patch uses the same topology. Only its vertices and the
                // length of the active prefix change as residents walk past.
                if (contactVertices.Length <= ushort.MaxValue)
                {
                    var indices = Array.ConvertAll(patches.Indices, i => (ushort)i);
                    shadows.SetIndexBufferParams(indices.Length, IndexFormat.UInt16);
                    shadows.SetIndexBufferData(indices, 0, 0, indices.Length, UploadFlags);
                }
                else
                {
                    shadows.SetIndexBufferParams(patches.Indices.Length, IndexFormat.UInt32);
                    shadows.SetIndexBufferData(patches.Indices, 0, 0, patches.Indices.Length, UploadFlags);
                }
                shadows.subMeshCount = 1;
                root.gameObject.AddComponent<MeshFilter>().sharedMesh = shadows;
                groundRenderer = root.gameObject.AddComponent<MeshRenderer>();
                groundRenderer.sharedMaterial = contact;
                groundRenderer.shadowCastingMode = ShadowCastingMode.Off;
                groundRenderer.receiveShadows = false;
                groundRenderer.enabled = false;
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

        static Mesh Upload(Umbrellas.Model model, string name)
        {
            var mesh = new Mesh { name = name };
            var positions = new Vector3[model.Positions.Count];
            var normals = new Vector3[positions.Length];
            var colors = new Color32[positions.Length];
            for (int i=0; i<positions.Length; i++)
            {
                positions[i] = Vector(model.Positions[i]);
                normals[i] = Vector(model.Normals[i]);
                uint c = model.Colors[i];
                colors[i] = new Color32((byte)(c>>16), (byte)(c>>8), (byte)c, 255);
            }
            mesh.vertices = positions;
            mesh.normals = normals;
            mesh.colors32 = colors;
            mesh.uv = new Vector2[positions.Length];
            mesh.triangles = model.Indices.ToArray();
            mesh.RecalculateBounds();
            mesh.UploadMeshData(true);
            return mesh;
        }

        internal void Reset(DriveModel car)
        {
            street.Reset(car);
            waiting?.Reset(car);
            gait.Reset();
            ragdolls.Clear();
            attention.Reset();
            Wetness = Mathf.Clamp01(Rain);
            Draw(0, captureReplay: true);
        }

        internal void Step(DriveModel car, float dt, DriveObstacle walker = default,
                           System.Numerics.Vector2? passenger = null, in CrowdAttention.Stimulus player = default,
                           Camera viewer = null, bool captureReplay = false)
        {
            street.Step(car, dt, walker, passenger);
            if (waiting != null) waiting.Step(car, dt, walker, passenger, WaitingExitInView(viewer));
            Wetness = Umbrellas.Advance(Wetness, Rain, dt);
            CrowdAttention.Capture(street, subjects);
            attention.Observe(subjects, player, dt);
            Draw(dt, captureReplay);
        }

        bool WaitingExitInView(Camera viewer)
        {
            if (!viewer) return true;
            var view = viewer.transform;
            if ((waitingExit-view.position).sqrMagnitude > 145*145) return false;
            Vector3 centre = viewer.WorldToViewportPoint(waitingExit);
            // Keep a margin for the body, the umbrella and one frame of camera motion.
            const float radius = 2;
            if (centre.z <= -radius) return false;
            if (centre.z <= radius) return true;
            float width = viewer.WorldToViewportPoint(waitingExit + radius*view.right).x-centre.x;
            float height = viewer.WorldToViewportPoint(waitingExit + radius*view.up).y-centre.y;
            return centre.x >= -width && centre.x <= 1+width && centre.y >= -height && centre.y <= 1+height;
        }

        void Draw(float dt, bool captureReplay)
        {
            patches.Clear();
            if (captureReplay) replayTape.BeginStage();
            int n = 0;
            for (int i = street.StreetPeopleStart; i < street.Residents.Length; i++)
            {
                var person = street.Residents[i];
                var part = props[i];
                if (part) part.enabled = !person.Dormant && person.DistanceSquared <= 120*120;
            }
            for (int i=0; i<street.Residents.Length; i++)
            {
                var person = street.Residents[i];
                if (!person.Visible)
                {
                    gait.Forget(i);
                    ragdolls.Forget(i);
                    continue;
                }
                float umbrella = person.Knocked ? 0 : Umbrellas.Deploy(person, Wetness);
                pose.Solve(street, person, Umbrellas.Arm(umbrella), Umbrellas.Open(umbrella));
                // A knocked resident falls as a ragdoll and, after a get-up,
                // blends back into the walk. Apply also topples pose as before,
                // so the contact shadow and the replay keep the rigid fall.
                if (person.Knocked) gait.Forget(i);
                else
                {
                    gait.Apply(pose, street, i, dt);
                    attention.Apply(pose, i);
                }
                bool limp = ragdolls.Apply(i, person, pose, street.Ground, dt);
                // The mat stands in for a contact shadow under a sleeper.
                if (!person.Sleeping) patches.Add(pose, street, person);
                var rig = rigs[n] ??= new Rig(root, cloth, fabric);
                rig.Wear(person.Rough ? worn : cloth);
                int style = 2*Umbrellas.Palette(person) + (person.Batch & 1);
                if (captureReplay) StreetLifeCapture.Stage(replayTape, i, person, pose, style);
                if (limp) rig.Present(ragdolls.Frame, wardrobe[person.Batch], frames[style], canopies[style]);
                else rig.Present(pose, wardrobe[person.Batch], frames[style], canopies[style]);
                n++;
            }
            for (int i=n; i<used; i++) rigs[i].Hide();
            used = n;

            groundRenderer.enabled = patches.Count != 0;
            if (patches.Count == 0) return;
            Vector3 lo = Vector(patches.Points[0]), hi = lo;
            for (int i=0; i<patches.Count; i++)
            {
                Vector3 point = Vector(patches.Points[i]);
                contactVertices[i] = new ContactVertex
                {
                    Position = point,
                    Color = new Color32(36, 30, 30, patches.Opacity[i])
                };
                lo = Vector3.Min(lo, point);
                hi = Vector3.Max(hi, point);
            }
            Bounds bounds = new Bounds();
            bounds.SetMinMax(lo, hi);
            shadows.SetVertexBufferData(contactVertices, 0, 0, patches.Count, 0, UploadFlags);
            shadows.SetSubMesh(0, new SubMeshDescriptor(0, patches.IndexCount)
            {
                bounds = bounds,
                vertexCount = patches.Count
            }, UploadFlags);
            shadows.bounds = bounds;
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            Object.Destroy(root.gameObject);
            Object.Destroy(replayRoot.gameObject);
            if (propRoot) Object.Destroy(propRoot.gameObject);
            if (propMeshes != null) foreach (var mesh in propMeshes) if (mesh) Object.Destroy(mesh);
            if (worn) Object.Destroy(worn);
            if (belongings) Object.Destroy(belongings);
            foreach (var mesh in wardrobe) if (mesh) Object.Destroy(mesh);
            foreach (var mesh in frames) if (mesh) Object.Destroy(mesh);
            foreach (var mesh in canopies) if (mesh) Object.Destroy(mesh);
            if (fabric) Object.Destroy(fabric);
            if (shadows) Object.Destroy(shadows);
            if (cloth) Object.Destroy(cloth);
            if (contact) Object.Destroy(contact);
        }
    }
}
