using System;
using System.IO;
using UnityEngine;
using Object = UnityEngine.Object;

namespace PragueDrive
{
    // StreetTraffic owns motion, collision and the route clock. These
    // hierarchies only read it. One template per model shares meshes and
    // materials while each visible vehicle has its own draped contact mesh.
    internal sealed class TrafficView : IDisposable
    {
        readonly StreetTraffic traffic;
        readonly DistrictGround ground;
        readonly Transform root;
        readonly Rig[] rigs;
        bool disposed;

        // Model 3 is the crossover, whose baked finish is grey (7b8289). The
        // nth crossover on the road takes finish n % 4 below, as a multiplier
        // on that baked vertex colour so the dark roof and trim stay dark.
        // Design colours: grey, white, black, mid blue (see MotorPool README).
        const int CrossoverModel = 3;
        static readonly byte[] CrossoverBaked = { 0x7b, 0x82, 0x89 };
        static readonly byte[][] CrossoverFinishes =
        {
            null,
            new byte[] { 0xe4, 0xe6, 0xe3 },
            new byte[] { 0x22, 0x27, 0x2c },
            new byte[] { 0x34, 0x50, 0x6b }
        };

        internal static Vector4? CrossoverTint(int nth)
        {
            var finish = CrossoverFinishes[nth % CrossoverFinishes.Length];
            if (finish == null) return null;
            return new Vector4((float)finish[0] / CrossoverBaked[0], (float)finish[1] / CrossoverBaked[1],
                (float)finish[2] / CrossoverBaked[2], 1);
        }

        public TrafficView(MeshLibrary art, Transform parent, DistrictGround ground, StreetTraffic traffic)
        {
            if (art == null) throw new ArgumentNullException(nameof(art));
            this.ground = ground ?? throw new ArgumentNullException(nameof(ground));
            this.traffic = traffic ?? throw new ArgumentNullException(nameof(traffic));
            rigs = new Rig[traffic.Count];
            root = Child("Street traffic", parent);
            try
            {
                var templates = art.Load("Traffic/Motors", root);
                templates.SetActive(false);
                var contact = Require(templates.transform, "shadow");
                int hatches = 0, crossovers = 0;
                for (int i = 0; i < rigs.Length; i++)
                {
                    int model = traffic.Model(i);
                    var template = Require(templates.transform, "m" + model);
                    Transform trim = model == 0 && hatches++ % 2 == 1
                        ? Require(templates.transform, "hatchTrim") : null;
                    rigs[i] = new Rig(Child("Motor " + i, root), template, contact, model, trim,
                        model == CrossoverModel ? crossovers++ : -1);
                }
                Sync(0);
            }
            catch
            {
                Dispose();
                throw;
            }
        }

        static Transform Child(string name, Transform parent)
        {
            Transform child = new GameObject(name).transform;
            child.SetParent(parent, false);
            return child;
        }

        static Transform Require(Transform parent, string name) =>
            parent.Find(name) ?? throw new InvalidDataException("Missing road vehicle part " + name);

        public void Sync(float clockSeconds)
        {
            if (disposed) return;
            for (int i = 0; i < rigs.Length; i++)
            {
                DriveObstacle box = traffic.Boxes[i];
                if (box.HalfWidth <= 0 || box.HalfLength <= 0)
                {
                    rigs[i].Hide();
                    continue;
                }
                Draw(i, in box, traffic.Yaw(i), traffic.Travel(i), traffic.Steer(i),
                    traffic.Braking(i), traffic.Signal(i), clockSeconds);
            }
        }

        internal void ShowReplay(LookBack.StreetCarPose[] poses, float clockSeconds)
        {
            if (disposed) return;
            SetReplayHidden(false);
            for (int i = 0; i < rigs.Length; i++)
            {
                ref readonly var p = ref poses[i];
                if (!p.Visible || p.Model != traffic.Model(i))
                {
                    rigs[i].Hide();
                    continue;
                }
                var box = new DriveObstacle(p.X, p.Z, .90f, 2.15f, p.Yaw);
                Draw(i, in box, p.Yaw, p.Travel, p.Steer, p.Braking, p.Signal, clockSeconds);
            }
        }

        void Draw(int i, in DriveObstacle box, float yaw, float travel, float steer,
                  bool braking, int signal, float clockSeconds)
        {
            // Use the displayed world clock for the same independent
            // flasher phases in active driving and while scrubbing.
            bool on = Mathf.Repeat(clockSeconds + .137f*i, .76f) < .38f;
            rigs[i].Lights(braking, on ? signal : 0);
            rigs[i].Place(ground, in box, yaw, travel, steer);
        }

        internal void SetReplayHidden(bool hidden)
        {
            if (root.gameObject.activeSelf == hidden) root.gameObject.SetActive(!hidden);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            foreach (var rig in rigs) rig?.Release();
            if (root) Object.Destroy(root.gameObject);
        }

        sealed class Rig
        {
            // Half distances in metres. See Tools/MotorPool/bake.py.
            const float Track = .680f;
            static readonly float[] Axles = { 1.163f, 1.242680f, 1.220382f, 1.185840f, 1.294060f, StreetTraffic.CitySaloonHalfWheelbase };
            static readonly float[] Radii = { .291f, .295160f, .297168f, .323910f, .299040f, .285f };
            static readonly float[] Mirrors = { .898f, .826f, .847f, .924f, .992f, .915f };
            static readonly string[] Wheels = { "wheelFL", "wheelFR", "wheelRL", "wheelRR" };
            static readonly int ColorKey = Shader.PropertyToID("_BaseColor");

            readonly Transform root, body;
            readonly Transform[] wheels = new Transform[4];
            readonly float[] heights = new float[4];
            readonly MeshRenderer left, right, brake;
            readonly MaterialPropertyBlock lamp = new MaterialPropertyBlock();
            readonly float axle, radius, mirrorHeight, bumperHeight;
            readonly Mesh shadow;
            readonly Vector3[] patch;
            int lastSignal = -2;
            float lastBrake = -1;
            float previousX = float.NaN, previousZ, previousYaw, previousRoll, previousSteer;

            public Rig(Transform root, Transform template, Transform contact, int model, Transform trim, int crossover)
            {
                this.root = root;
                axle = Axles[model];
                radius = Radii[model];
                mirrorHeight = Mirrors[model];
                bumperHeight = model == StreetTraffic.CitySaloon ? .405f : .51f;
                body = Object.Instantiate(template, root, false);
                if (trim)
                {
                    // Swap existing filters. The second registration and
                    // colourway don't add another pair of active renderers.
                    foreach (Transform part in trim)
                        Require(body, part.name).GetComponent<MeshFilter>().sharedMesh =
                            part.GetComponent<MeshFilter>().sharedMesh;
                }
                if (crossover >= 0 && CrossoverTint(crossover) is Vector4 paint)
                {
                    // SetVector skips the sRGB conversion, like GtPaint.
                    var block = new MaterialPropertyBlock();
                    block.SetVector(ColorKey, paint);
                    Require(body, "Paint").GetComponent<MeshRenderer>().SetPropertyBlock(block);
                }
                for (int i = 0; i < wheels.Length; i++)
                    wheels[i] = Require(body, Wheels[i]);
                MeshRenderer Lens(string name) => Require(body, name).GetComponent<MeshRenderer>();
                left = Lens("turnL");
                right = Lens("turnR");
                brake = Lens("stop");
                SetLevel(Lens("front"), 1.15f);
                SetLevel(left, 1.7f);
                SetLevel(right, 1.7f);
                var filter = Object.Instantiate(contact, root, false).GetComponentInChildren<MeshFilter>(true);
                shadow = Object.Instantiate(filter.sharedMesh);
                shadow.MarkDynamic();
                filter.sharedMesh = shadow;
                patch = shadow.vertices;
                for (int i = 0; i < patch.Length; i++)
                {
                    patch[i].x *= Track;
                    patch[i].z *= axle;
                }
            }

            public void Hide()
            {
                if (root.gameObject.activeSelf) root.gameObject.SetActive(false);
            }

            void SetLevel(MeshRenderer lens, float level)
            {
                lamp.SetVector(ColorKey, new Vector4(level, level, level, 1));
                lens.SetPropertyBlock(lamp);
            }

            public void Lights(bool braking, int signal)
            {
                if (lastSignal != signal)
                {
                    left.enabled = signal < 0;
                    right.enabled = signal > 0;
                    lastSignal = signal;
                }
                float level = braking ? 2.7f : .28f;
                if (level == lastBrake) return;
                SetLevel(brake, level);
                lastBrake = level;
            }

            // Fit the road plane to four tyre contacts. The residual at
            // each corner becomes that wheel's suspension travel.
            void SamplePlane(DistrictGround ground, in DriveObstacle box, float cx, float cz,
                out float mean, out float across, out float along)
            {
                mean = 0;
                for (int i = 0; i < 4; i++)
                {
                    float x = (i & 1) == 0 ? -Track : Track;
                    float z = i < 2 ? axle : -axle;
                    heights[i] = ground.Sample(cx + x*box.C + z*box.S, cz - x*box.S + z*box.C).Height;
                    mean += heights[i] * .25f;
                }
                across = (heights[1] - heights[0] + heights[3] - heights[2]) / (4*Track);
                along = (heights[0] - heights[2] + heights[1] - heights[3]) / (4*axle);
            }

            public void Place(DistrictGround ground, in DriveObstacle box, float yaw, float metres, float steer)
            {
                if (!root.gameObject.activeSelf) root.gameObject.SetActive(true);
                if (box.X == previousX && box.Z == previousZ && yaw == previousYaw &&
                    metres == previousRoll && steer == previousSteer) return;
                previousX = box.X;
                previousZ = box.Z;
                previousYaw = yaw;
                previousRoll = metres;
                previousSteer = steer;

                // Keep the lane centre at the mirrors in roll and the
                // bumpers in pitch. Tilting about the floor instead would
                // swing the downhill mirror outside the collision box.
                SamplePlane(ground, in box, box.X, box.Z, out _, out float across, out float along);
                float normalY = 1f / MathF.Sqrt(1 + across*across + along*along);
                float side = mirrorHeight * across * normalY, ahead = bumperHeight * along * normalY;
                float cx = box.X + side*box.C + ahead*box.S;
                float cz = box.Z - side*box.S + ahead*box.C;
                SamplePlane(ground, in box, cx, cz, out float mean, out across, out along);
                var slope = Quaternion.FromToRotation(Vector3.up, new Vector3(-across,1,-along));
                root.SetPositionAndRotation(new Vector3(cx,mean,cz), Quaternion.Euler(0,yaw,0));
                body.localRotation = slope;

                var spin = Quaternion.AngleAxis((metres / radius * Mathf.Rad2Deg) % 360, Vector3.right);
                var front = Quaternion.AngleAxis(Mathf.Clamp(steer,-24,24), Vector3.up) * spin;
                for (int i = 0; i < 4; i++)
                {
                    float x = (i & 1) == 0 ? -Track : Track;
                    float z = i < 2 ? axle : -axle;
                    float travel = heights[i] - (mean + across*x + along*z);
                    wheels[i].SetLocalPositionAndRotation(new Vector3(x,radius + travel,z), i < 2 ? front : spin);
                }
                for (int i = 0; i < patch.Length; i++)
                {
                    float x = patch[i].x, z = patch[i].z;
                    float road = ground.Sample(cx + x*box.C + z*box.S, cz - x*box.S + z*box.C).Height;
                    patch[i].y = road - mean + .016f;
                }
                shadow.vertices = patch;
                shadow.RecalculateBounds();
            }

            public void Release() => Object.Destroy(shadow);
        }
    }
}
