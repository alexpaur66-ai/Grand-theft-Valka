using System;
using System.Collections.Generic;
using UnityEngine;
using Object = UnityEngine.Object;

namespace PragueDrive
{
    // Draws the actors of the running street event. People, dogs and props
    // are plain primitives in the project's surface shader (no clips, no skinned
    // meshes), the cars are the street-traffic bodies from Traffic/Motors. Poses
    // come from StreetEvent; this class only follows them and owns what it
    // creates. Clear() or Dispose() destroys every object and material.
    // Not compiled or run in Unity from the cloud.
    internal sealed class StreetEventView : IDisposable
    {
        readonly Transform root;
        readonly DistrictGround ground;
        readonly Shader surface;
        readonly Transform templates;
        readonly Dictionary<int, Actor> live = new Dictionary<int, Actor>();
        readonly HashSet<int> seen = new HashSet<int>();
        readonly List<int> gone = new List<int>();
        readonly Dictionary<Color, Material> cloth = new Dictionary<Color, Material>();
        bool disposed;

        internal StreetEventView(Transform parent, DistrictGround ground, Shader surface, MeshLibrary art)
        {
            this.ground = ground ?? throw new ArgumentNullException(nameof(ground));
            this.surface = surface ?? throw new ArgumentNullException(nameof(surface));
            root = new GameObject("Street events").transform;
            root.SetParent(parent, false);
            if (art == null) return;
            try
            {
                var library = art.Load("Traffic/Motors", root);
                library.SetActive(false);
                templates = library.transform;
            }
            catch (Exception e)
            {
                Debug.LogWarning("Street events: no car bodies, vehicle events draw nothing: " + e.Message);
            }
        }

        internal int Count => live.Count;

        internal void Sync(List<ActorPose> poses, float clock)
        {
            if (disposed) return;
            seen.Clear();
            foreach (var pose in poses)
            {
                if (!live.TryGetValue(pose.Id, out var actor) || actor.Kind != pose.Kind)
                {
                    actor?.Dispose();
                    actor = Create(pose);
                    live[pose.Id] = actor;
                }
                seen.Add(pose.Id);
                float y = ground.Sample(pose.X, pose.Z).Height;
                actor.Apply(in pose, y, clock);
            }
            gone.Clear();
            foreach (var pair in live)
                if (!seen.Contains(pair.Key)) gone.Add(pair.Key);
            foreach (int id in gone)
            {
                live[id].Dispose();
                live.Remove(id);
            }
            foreach (var pair in live)
                if (pair.Value is DogActor dog) dog.Tether(live.TryGetValue(dog.Link, out var lead) ? lead as PersonActor : null);
        }

        // Remove every actor but keep the view for the next event.
        internal void Clear()
        {
            foreach (var actor in live.Values) actor.Dispose();
            live.Clear();
        }

        public void Dispose()
        {
            if (disposed) return;
            Clear();
            disposed = true;
            foreach (var material in cloth.Values) if (material) Object.Destroy(material);
            cloth.Clear();
            if (root) Object.Destroy(root.gameObject);
        }

        Actor Create(in ActorPose pose)
        {
            switch (pose.Kind)
            {
                case ActorKind.Person: return new PersonActor(this, pose);
                case ActorKind.Dog: return new DogActor(this, pose);
                case ActorKind.Van:
                case ActorKind.Car:
                    return templates ? CarActor.TryCreate(this, templates, pose) ?? new Actor(this, pose.Kind) : new Actor(this, pose.Kind);
                default: return new PropActor(this, pose);
            }
        }

        Material Cloth(Color colour, float smoothness = .12f)
        {
            if (cloth.TryGetValue(colour, out var material) && material) return material;
            material = new Material(surface) { name = "Street event cloth" };
            material.SetTexture("_BaseMap", Texture2D.whiteTexture);
            material.SetColor("_BaseColor", colour.linear);
            material.SetFloat("_Smoothness", smoothness);
            cloth[colour] = material;
            return material;
        }

        static readonly Color[] Shirts =
        {
            new Color(.72f, .22f, .20f), new Color(.20f, .35f, .62f), new Color(.82f, .70f, .22f),
            new Color(.28f, .52f, .34f), new Color(.82f, .82f, .80f), new Color(.45f, .27f, .50f),
        };
        static readonly Color[] Trousers =
        {
            new Color(.16f, .17f, .21f), new Color(.30f, .27f, .22f), new Color(.20f, .26f, .38f),
        };
        static readonly Color[] Skins =
        {
            new Color(.76f, .58f, .46f), new Color(.60f, .43f, .33f), new Color(.86f, .70f, .58f),
        };
        static readonly Color[] Coats =
        {
            new Color(.55f, .38f, .22f), new Color(.14f, .14f, .15f), new Color(.80f, .78f, .72f), new Color(.30f, .22f, .15f),
        };
        static readonly Color[] Paper = { new Color(.62f, .48f, .32f), new Color(.80f, .78f, .72f), new Color(.24f, .38f, .55f) };
        static readonly Color Cardboard = new Color(.55f, .42f, .27f);

        // Everything that draws is a Transform tree under the actor's own root.
        class Actor : IDisposable
        {
            internal readonly ActorKind Kind;
            protected readonly StreetEventView View;
            protected readonly GameObject Root;

            internal Actor(StreetEventView view, ActorKind kind)
            {
                View = view;
                Kind = kind;
                Root = new GameObject("Event " + kind);
                Root.transform.SetParent(view.root, false);
            }

            internal virtual void Apply(in ActorPose pose, float groundY, float clock) { }

            protected Transform Part(PrimitiveType shape, Material material, Transform parent, Vector3 at, Vector3 scale)
            {
                var part = GameObject.CreatePrimitive(shape);
                var collider = part.GetComponent<Collider>();
                if (collider) Object.Destroy(collider);
                var renderer = part.GetComponent<Renderer>();
                renderer.sharedMaterial = material;
                part.transform.SetParent(parent, false);
                part.transform.localPosition = at;
                part.transform.localScale = scale;
                return part.transform;
            }

            protected Transform Pivot(string name, Transform parent, Vector3 at)
            {
                var pivot = new GameObject(name).transform;
                pivot.SetParent(parent, false);
                pivot.localPosition = at;
                return pivot;
            }

            public virtual void Dispose()
            {
                if (Root) Object.Destroy(Root);
            }
        }

        sealed class PersonActor : Actor
        {
            readonly Transform hips, legL, legR, armL, armR;

            internal PersonActor(StreetEventView view, in ActorPose pose) : base(view, ActorKind.Person)
            {
                int seed = pose.Style;
                var shirt = view.Cloth(Shirts[seed % Shirts.Length]);
                var trousers = view.Cloth(Trousers[seed % Trousers.Length]);
                var skin = view.Cloth(Skins[seed % Skins.Length]);
                var coat = view.Cloth(Coats[seed % Coats.Length]);
                var root = Root.transform;
                legL = Pivot("Leg L", root, new Vector3(-.10f, .88f, 0));
                legR = Pivot("Leg R", root, new Vector3(.10f, .88f, 0));
                Part(PrimitiveType.Capsule, trousers, legL, new Vector3(0, -.43f, 0), new Vector3(.16f, .43f, .16f));
                Part(PrimitiveType.Capsule, trousers, legR, new Vector3(0, -.43f, 0), new Vector3(.16f, .43f, .16f));
                hips = Pivot("Hips", root, new Vector3(0, .88f, 0));
                Part(PrimitiveType.Capsule, shirt, hips, new Vector3(0, .30f, 0), new Vector3(.36f, .30f, .22f));
                Part(PrimitiveType.Sphere, skin, hips, new Vector3(0, .72f, 0), new Vector3(.21f, .24f, .21f));
                Part(PrimitiveType.Cube, coat, hips, new Vector3(0, .88f, 0), new Vector3(.23f, .06f, .23f)); // cap
                armL = Pivot("Arm L", hips, new Vector3(-.22f, .52f, 0));
                armR = Pivot("Arm R", hips, new Vector3(.22f, .52f, 0));
                Part(PrimitiveType.Cube, shirt, armL, new Vector3(0, -.25f, 0), new Vector3(.09f, .5f, .09f));
                Part(PrimitiveType.Cube, shirt, armR, new Vector3(0, -.25f, 0), new Vector3(.09f, .5f, .09f));
            }

            // Where a lead is held.
            internal Vector3 Hand => armR.position - armR.up * .5f;

            internal override void Apply(in ActorPose pose, float groundY, float clock)
            {
                Root.transform.SetPositionAndRotation(new Vector3(pose.X, groundY, pose.Z), Quaternion.Euler(0, pose.Yaw, 0));
                float swing = Mathf.Sin(pose.Phase);
                bool moving = pose.Pose == PersonPose.Walk || pose.Pose == PersonPose.Carry;
                legL.localRotation = Quaternion.Euler(moving ? 28 * swing : 0, 0, 0);
                legR.localRotation = Quaternion.Euler(moving ? -28 * swing : 0, 0, 0);
                float lean = pose.Pose == PersonPose.Bend ? 62 : 0;
                hips.localRotation = Quaternion.Euler(lean, 0, 0);
                switch (pose.Pose)
                {
                    case PersonPose.Carry:
                        armL.localRotation = Quaternion.Euler(-75, 0, 8);
                        armR.localRotation = Quaternion.Euler(-75, 0, -8);
                        break;
                    case PersonPose.Play:
                        armL.localRotation = Quaternion.Euler(-45, 0, 12);
                        armR.localRotation = Quaternion.Euler(-60 + 22 * Mathf.Sin(pose.Phase), 0, -8);
                        break;
                    case PersonPose.Bend:
                        armL.localRotation = Quaternion.Euler(-20, 0, 0);
                        armR.localRotation = Quaternion.Euler(-20, 0, 0);
                        break;
                    default:
                        armL.localRotation = Quaternion.Euler(moving ? -22 * swing : 0, 0, 0);
                        armR.localRotation = Quaternion.Euler(moving ? 22 * swing : 0, 0, 0);
                        break;
                }
            }
        }

        sealed class DogActor : Actor
        {
            readonly Transform body, head, tail, lead;
            readonly Transform[] legs = new Transform[4];
            internal int Link { get; private set; }

            internal DogActor(StreetEventView view, in ActorPose pose) : base(view, ActorKind.Dog)
            {
                var fur = view.Cloth(new[] { new Color(.55f, .38f, .22f), new Color(.14f, .14f, .15f), new Color(.80f, .78f, .72f), new Color(.40f, .30f, .20f) }[pose.Style % 4], .05f);
                var strap = view.Cloth(new Color(.7f, .1f, .1f));
                var root = Root.transform;
                body = Part(PrimitiveType.Capsule, fur, root, new Vector3(0, .38f, 0), new Vector3(.20f, .28f, .20f));
                body.localRotation = Quaternion.Euler(90, 0, 0);
                head = Part(PrimitiveType.Sphere, fur, root, new Vector3(0, .50f, .36f), new Vector3(.17f, .16f, .20f));
                Part(PrimitiveType.Cube, strap, root, new Vector3(0, .46f, .22f), new Vector3(.17f, .05f, .05f));
                tail = Part(PrimitiveType.Cube, fur, root, new Vector3(0, .50f, -.34f), new Vector3(.04f, .04f, .22f));
                tail.localRotation = Quaternion.Euler(-35, 0, 0);
                for (int i = 0; i < 4; i++)
                {
                    var pivot = Pivot("Leg " + i, root, new Vector3((i & 1) == 0 ? -.07f : .07f, .30f, i < 2 ? .22f : -.22f));
                    Part(PrimitiveType.Cube, fur, pivot, new Vector3(0, -.14f, 0), new Vector3(.06f, .28f, .06f));
                    legs[i] = pivot;
                }
                lead = Part(PrimitiveType.Cube, strap, root, Vector3.zero, new Vector3(.012f, .012f, 1));
                lead.SetParent(View.root, false);
                lead.gameObject.SetActive(false);
                Link = pose.Link;
            }

            internal override void Apply(in ActorPose pose, float groundY, float clock)
            {
                Link = pose.Link;
                Root.transform.SetPositionAndRotation(new Vector3(pose.X, groundY, pose.Z), Quaternion.Euler(0, pose.Yaw, 0));
                bool moving = pose.Pose == PersonPose.Walk;
                float swing = moving ? 30 * Mathf.Sin(pose.Phase) : 0;
                legs[0].localRotation = legs[3].localRotation = Quaternion.Euler(swing, 0, 0);
                legs[1].localRotation = legs[2].localRotation = Quaternion.Euler(-swing, 0, 0);
                head.localPosition = new Vector3(0, pose.Tilt > 1 ? .34f : .50f, .36f);
                tail.localRotation = Quaternion.Euler(-35 + 20 * Mathf.Sin(clock * 9), 0, 0);
            }

            // A thin line from the walker's hand to the dog's collar.
            internal void Tether(PersonActor person)
            {
                if (!lead) return;
                if (person == null) { lead.gameObject.SetActive(false); return; }
                Vector3 from = person.Hand, to = head.position - Root.transform.forward * .1f;
                Vector3 span = to - from;
                float length = span.magnitude;
                if (length < .05f) { lead.gameObject.SetActive(false); return; }
                lead.gameObject.SetActive(true);
                lead.position = (from + to) * .5f;
                lead.rotation = Quaternion.LookRotation(span / length);
                lead.localScale = new Vector3(.012f, .012f, length);
            }

            public override void Dispose()
            {
                if (lead) Object.Destroy(lead.gameObject);
                base.Dispose();
            }
        }

        sealed class PropActor : Actor
        {
            readonly Transform shape;

            internal PropActor(StreetEventView view, in ActorPose pose) : base(view, pose.Kind)
            {
                var root = Root.transform;
                switch (pose.Kind)
                {
                    case ActorKind.Bag:
                        shape = Part(PrimitiveType.Cube, view.Cloth(Paper[pose.Style % Paper.Length]), root, new Vector3(0, .17f, 0), new Vector3(.26f, .34f, .16f));
                        break;
                    case ActorKind.Parcel:
                        shape = Part(PrimitiveType.Cube, view.Cloth(Cardboard), root, new Vector3(0, .17f, 0), new Vector3(.46f, .34f, .36f));
                        break;
                    case ActorKind.Orange:
                        shape = Part(PrimitiveType.Sphere, view.Cloth(new Color(.92f, .50f, .10f), .3f), root, new Vector3(0, .04f, 0), new Vector3(.08f, .08f, .08f));
                        break;
                    case ActorKind.Guitar:
                        shape = Pivot("Guitar", root, new Vector3(0, 0, 0));
                        var wood = view.Cloth(new Color(.58f, .34f, .16f), .35f);
                        Part(PrimitiveType.Cube, wood, shape, new Vector3(0, 0, .12f), new Vector3(.32f, .38f, .08f));
                        Part(PrimitiveType.Cube, view.Cloth(new Color(.25f, .16f, .10f)), shape, new Vector3(0, 0, .5f), new Vector3(.05f, .5f, .04f));
                        break;
                    default: // Hat
                        shape = Part(PrimitiveType.Cylinder, view.Cloth(new Color(.12f, .12f, .14f)), root, new Vector3(0, .01f, 0), new Vector3(.40f, .01f, .40f));
                        break;
                }
            }

            internal override void Apply(in ActorPose pose, float groundY, float clock)
            {
                Root.transform.SetPositionAndRotation(new Vector3(pose.X, groundY + pose.Lift, pose.Z),
                    Quaternion.Euler(0, pose.Yaw, 0) * Quaternion.Euler(0, 0, pose.Tilt));
                if (pose.Kind == ActorKind.Guitar)
                    shape.localRotation = Quaternion.Euler(pose.Tilt > 30 ? 0 : -50, 0, 0);
            }
        }

        // A street-traffic body at a standstill or in a slow move. The wheel
        // and lamp parts are named as TrafficView expects (see its Rig); the
        // half-wheelbase and tyre radius per model are copied from there.
        sealed class CarActor : Actor
        {
            static readonly float[] Axles = { 1.163f, 1.242680f, 1.220382f, 1.185840f, 1.294060f };
            static readonly float[] Radii = { .291f, .295160f, .297168f, .323910f, .299040f };
            const float Track = .680f;
            static readonly string[] WheelNames = { "wheelFL", "wheelFR", "wheelRL", "wheelRR" };
            static readonly int ColorKey = Shader.PropertyToID("_BaseColor");

            readonly Transform body;
            readonly Transform[] wheels = new Transform[4];
            readonly float[] heights = new float[4];
            readonly MeshRenderer left, right;
            readonly MaterialPropertyBlock lamp = new MaterialPropertyBlock();
            readonly float axle, radius;

            CarActor(StreetEventView view, Transform template, int model, ActorKind kind) : base(view, kind)
            {
                axle = Axles[model];
                radius = Radii[model];
                body = Object.Instantiate(template, Root.transform, false);
                body.gameObject.SetActive(true);
                for (int i = 0; i < 4; i++) wheels[i] = body.Find(WheelNames[i]);
                left = body.Find("turnL")?.GetComponent<MeshRenderer>();
                right = body.Find("turnR")?.GetComponent<MeshRenderer>();
                SetLevel(left, 1.7f);
                SetLevel(right, 1.7f);
            }

            internal static Actor TryCreate(StreetEventView view, Transform templates, in ActorPose pose)
            {
                int model = Mathf.Clamp(pose.Style, 0, Axles.Length - 1);
                var template = templates.Find("m" + model);
                if (!template) return null;
                var car = new CarActor(view, template, model, pose.Kind);
                foreach (var wheel in car.wheels) if (!wheel) { car.Dispose(); return null; }
                return car;
            }

            void SetLevel(MeshRenderer lens, float level)
            {
                if (!lens) return;
                lamp.SetVector(ColorKey, new Vector4(level, level, level, 1));
                lens.SetPropertyBlock(lamp);
            }

            internal override void Apply(in ActorPose pose, float groundY, float clock)
            {
                float yaw = pose.Yaw * Mathf.Deg2Rad, sin = Mathf.Sin(yaw), cos = Mathf.Cos(yaw);
                float mean = 0;
                for (int i = 0; i < 4; i++)
                {
                    float x = (i & 1) == 0 ? -Track : Track, z = i < 2 ? axle : -axle;
                    heights[i] = View.ground.Sample(pose.X + x * cos + z * sin, pose.Z - x * sin + z * cos).Height;
                    mean += heights[i] * .25f;
                }
                float across = (heights[1] - heights[0] + heights[3] - heights[2]) / (4 * Track);
                float along = (heights[0] - heights[2] + heights[1] - heights[3]) / (4 * axle);
                Root.transform.SetPositionAndRotation(new Vector3(pose.X, mean, pose.Z), Quaternion.Euler(0, pose.Yaw, 0));
                body.localRotation = Quaternion.FromToRotation(Vector3.up, new Vector3(-across, 1, -along));
                var spin = Quaternion.AngleAxis((pose.Travel / radius * Mathf.Rad2Deg) % 360, Vector3.right);
                var front = Quaternion.AngleAxis(Mathf.Clamp(pose.Steer, -24, 24), Vector3.up) * spin;
                for (int i = 0; i < 4; i++)
                {
                    float x = (i & 1) == 0 ? -Track : Track, z = i < 2 ? axle : -axle;
                    float travel = heights[i] - (mean + across * x + along * z);
                    wheels[i].SetLocalPositionAndRotation(new Vector3(x, radius + travel, z), i < 2 ? front : spin);
                }
                bool on = Mathf.Repeat(clock, .76f) < .38f;
                if (left) left.enabled = on && (pose.Hazard || pose.Signal < 0);
                if (right) right.enabled = on && (pose.Hazard || pose.Signal > 0);
            }
        }
    }
}
