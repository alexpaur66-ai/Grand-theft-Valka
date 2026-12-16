using System;
using UnityEngine;

namespace PragueDrive
{
    // All movable parts share the car’s horizontal origin. The shell follows
    // the suspension, while each wheel and its caliper follow that contact.
    sealed class GtView
    {
        readonly Transform root;
        readonly GtCabin cabin;
        readonly GtPaint paint;
        readonly Transform[] shell;
        readonly Transform[] wheel = new Transform[4], caliper = new Transform[4];
        readonly Mesh contact;
        readonly Vector3[] patch;
        readonly MeshRenderer brake, reverse, left, right, headlamps, driver;
        readonly MaterialPropertyBlock tint = new MaterialPropertyBlock();
        static readonly int ColorKey = Shader.PropertyToID("_BaseColor");
        static readonly Vector3 Pivot = Vector3.up * .508f;

        public GtView(MeshLibrary library, Transform parent)
        {
            root = library.Load("Car/Vltava", parent).transform;
            Transform Need(string name) => root.Find(name) ?? throw new InvalidOperationException("Missing GT part " + name);
            shell = new[] { Need("body"), Need("brakes"), Need("reverse"), Need("signalL"), Need("signalR") };
            brake = shell[1].GetComponentInChildren<MeshRenderer>();
            reverse = shell[2].GetComponentInChildren<MeshRenderer>();
            left = shell[3].GetComponentInChildren<MeshRenderer>();
            right = shell[4].GetComponentInChildren<MeshRenderer>();
            driver = Need("body/Driver").GetComponent<MeshRenderer>();
            headlamps = Need("body/Headlamps").GetComponent<MeshRenderer>();
            string[] names = { "FL", "FR", "RL", "RR" };
            for (int i = 0; i < names.Length; i++)
            {
                wheel[i] = Need("wheel" + names[i]);
                caliper[i] = Need("caliper" + names[i]);
            }
            contact = Need("shadow").GetComponentInChildren<MeshFilter>().sharedMesh;
            patch = contact.vertices;
            cabin = new GtCabin(library, shell[0]);
            paint = new GtPaint(Need("body/paint").GetComponent<MeshRenderer>(),
                                Need("body/Cockpit/fixed/paint").GetComponent<MeshRenderer>());
        }

        public float WiperSpeed => cabin.WiperSpeed;

        public void SetRain(float intensity, float driveTime) => cabin.SetRain(intensity, driveTime);

        public bool Gloves { get; private set; }
        public bool ToggleGloves() => Gloves = cabin.ToggleGloves();

        public int Paint => paint.Index;
        public void SetPaint(int index) => paint.Select(index);

        public string CyclePaint() => paint.Cycle();

        public void SetOccupied(bool occupied) => driver.enabled = occupied;

        public void SetSeat(bool active) => cabin.SetSeat(active);

        public bool UpdateMirror(Camera main, bool enabled) => cabin.UpdateMirror(main, enabled);

        void Brightness(MeshRenderer part, float level)
        {
            // Lamp levels are linear multipliers. SetColor would convert from sRGB.
            tint.SetVector(ColorKey, new Vector4(level, level, level, 1));
            part.SetPropertyBlock(tint);
        }

        public void Place(DriveModel car, DistrictGround ground, bool headlight, bool blinkLeft, bool blinkRight)
        {
            Quaternion yaw = Quaternion.Euler(0, car.Yaw, 0);
            root.SetPositionAndRotation(new Vector3(car.X, 0, car.Z), yaw);
            Quaternion lean = Quaternion.Euler(car.Pitch, 0, car.Roll);
            Vector3 offset = Vector3.up * car.BodyHeight + Pivot - lean * Pivot;
            foreach (var piece in shell) piece.SetLocalPositionAndRotation(offset, lean);
            for (int i = 0; i < 4; i++)
            {
                Vector3 hub = new Vector3((i & 1) == 0 ? -DriveModel.Track : DriveModel.Track,
                                          car.WheelHeight(i), i < 2 ? DriveModel.Axle : -DriveModel.Axle);
                Quaternion steer = Quaternion.AngleAxis(car.WheelSteerAngle(i), Vector3.up);
                wheel[i].SetLocalPositionAndRotation(hub, steer * Quaternion.AngleAxis(car.WheelRollAngle(i), Vector3.right));
                caliper[i].SetLocalPositionAndRotation(hub, steer);
            }
            float sin = Mathf.Sin(car.Yaw * Mathf.Deg2Rad), cos = Mathf.Cos(car.Yaw * Mathf.Deg2Rad);
            for (int i = 0; i < patch.Length; i++)
            {
                float x = car.X + patch[i].x * cos + patch[i].z * sin;
                float z = car.Z - patch[i].x * sin + patch[i].z * cos;
                patch[i].y = ground.Sample(x, z).Height + .019f;
            }
            contact.vertices = patch;
            contact.RecalculateBounds();
            Brightness(brake, car.Braking ? 4.65f : headlight ? 1.3f : .65f);
            Brightness(reverse, car.Reversing ? 5.5f : .45f);
            Brightness(left, blinkLeft ? 6.5f : .4f);
            Brightness(right, blinkRight ? 6.5f : .4f);
            Brightness(headlamps, headlight ? 1.9f : .42f);
            cabin.Place(car, headlight, blinkLeft, blinkRight);
        }
    }
}
