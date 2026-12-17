using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace PragueDrive
{
    // All movable parts share the car’s horizontal origin. The shell follows
    // the suspension, while each wheel and its caliper follow that contact.
    // The two doors ride on the shell and turn about their A-pillar hinges.
    sealed class GtView
    {
        readonly Transform root;
        readonly GtCabin cabin;
        readonly CrossoverCabin crossover;
        readonly SaloonCabin saloon;
        readonly MeshRenderer repeatLeft, repeatRight;
        readonly ExteriorDriver driver;
        readonly GtPaint paint;
        readonly Transform[] shell;
        readonly Transform[] wheel = new Transform[4], caliper = new Transform[4];
        readonly Mesh contact;
        readonly Vector3[] patch;
        readonly MeshRenderer brake, reverse, left, right, headlamps, enamel;
        readonly MaterialPropertyBlock tint = new MaterialPropertyBlock();
        // Index 0 is the left door, 1 the right. Absent in bakes before the doors.
        readonly Transform[] door = new Transform[2];
        readonly MeshRenderer[] doorPaint = new MeshRenderer[2];
        readonly float[] doorOpen = new float[2];
        readonly MaterialPropertyBlock doorTint = new MaterialPropertyBlock();
        readonly List<MeshRenderer> doorSkin = new List<MeshRenderer>(), doorGlass = new List<MeshRenderer>();
        Vector3 shellOffset;
        Quaternion shellLean = Quaternion.identity;
        static readonly int ColorKey = Shader.PropertyToID("_BaseColor");
        static readonly Vector3 Pivot = Vector3.up * .508f;

        public GtView(MeshLibrary library, Transform parent, VehicleBody model = VehicleBody.Gt)
        {
            bool cross = model == VehicleBody.Crossover, small = model == VehicleBody.Saloon;
            bool gt = model == VehicleBody.Gt;
            string pack = small ? "Car/Saloon" : cross ? "Car/Crossover" : "Car/Vltava";
            root = library.Load(pack, parent).transform;
            Transform Need(string name) => root.Find(name) ?? throw new InvalidOperationException("Missing " + pack + " part " + name);
            shell = !gt
                ? new[] { Need("body"), Need("stop"), Need("reverse"), Need("turnL"), Need("turnR"), Need("front") }
                : new[] { Need("body"), Need("brakes"), Need("reverse"), Need("signalL"), Need("signalR") };
            brake = shell[1].GetComponentInChildren<MeshRenderer>();
            reverse = shell[2].GetComponentInChildren<MeshRenderer>();
            left = shell[3].GetComponentInChildren<MeshRenderer>();
            right = shell[4].GetComponentInChildren<MeshRenderer>();
            var previousDriver = small ? null : Need(cross ? "driver/driver" : "body/Driver").GetComponent<MeshRenderer>();
            headlamps = Need(!gt ? "front/front" : "body/Headlamps").GetComponent<MeshRenderer>();
            string[] names = { "FL", "FR", "RL", "RR" };
            for (int i = 0; i < names.Length; i++)
            {
                wheel[i] = Need("wheel" + names[i]);
                if (gt) caliper[i] = Need("caliper" + names[i]);
            }
            contact = Need("shadow").GetComponentInChildren<MeshFilter>().sharedMesh;
            patch = contact.vertices;
            string finish = !gt ? "/Paint" : "/paint";
            enamel = Need("body" + finish).GetComponent<MeshRenderer>();
            if (small)
            {
                saloon = new SaloonCabin(library, shell[0]);
                paint = new GtPaint(enamel, saloon: true);
            }
            else if (cross)
            {
                crossover = new CrossoverCabin(root, shell[0]);
                repeatLeft = Need("doorL/Repeater").GetComponent<MeshRenderer>();
                repeatRight = Need("doorR/Repeater").GetComponent<MeshRenderer>();
                paint = new GtPaint(enamel);
            }
            else
            {
                cabin = new GtCabin(library, shell[0]);
                paint = new GtPaint(enamel, Need("body/Cockpit/fixed/paint").GetComponent<MeshRenderer>());
            }
            // Mount after the cockpit collects its body renderers, so the
            // occupant is hidden outright rather than drawn as a seat shadow.
            driver = new ExteriorDriver(library, shell[0], model, previousDriver);
            door[0] = root.Find("doorL");
            door[1] = root.Find("doorR");
            if (small ? door[0] == null || door[1] != null : (door[0] == null) != (door[1] == null))
                throw new InvalidOperationException("Unexpected door layout in " + pack);
            if (HasDoors)
            {
                // Sample light and reflection probes where the body enamel does,
                // at its bounds centre, so a shut door is lit like its frame.
                var anchor = new GameObject("Door probe anchor").transform;
                anchor.SetParent(enamel.transform, false);
                anchor.localPosition = enamel.GetComponent<MeshFilter>().sharedMesh.bounds.center;
                for (int i = 0; i < (small ? 1 : 2); i++)
                {
                    doorPaint[i] = Need((i == 0 ? "doorL" : "doorR") + finish).GetComponent<MeshRenderer>();
                    foreach (var part in door[i].GetComponentsInChildren<MeshRenderer>())
                    {
                        part.probeAnchor = anchor;
                        if (!gt)
                        {
                            if (part.name == "Glass") doorGlass.Add(part);
                            continue;
                        }
                        // Sorted like GtCabin sorts the body for the seat view.
                        (part.shadowCastingMode == ShadowCastingMode.Off ? doorGlass : doorSkin).Add(part);
                    }
                }
            }
            PlaceDoors();
            if (!gt)
            {
                SetPaint(small ? 0 : 1);
                SetActive(false);
            }
        }

        bool rainPrimed;

        public void SetActive(bool active)
        {
            if (!active) rainPrimed = false;
            root.gameObject.SetActive(active);
        }

        public bool HasDoors => door[0] != null;

        // Normalized opening, 0 shut and 1 at GtDoorSwing.MaxAngle. Each side is
        // independent and takes effect immediately, also on a parked car.
        public float DoorOpen(bool right) => doorOpen[right ? 1 : 0];

        public void SetDoor(bool right, float open)
        {
            if (door[right ? 1 : 0] == null) return;
            doorOpen[right ? 1 : 0] = GtDoorSwing.Clamp(open);
            PlaceDoors();
        }

        void PlaceDoors()
        {
            if (!HasDoors) return;
            if (saloon != null)
            {
                door[0].SetLocalPositionAndRotation(shellOffset + shellLean * SaloonCabin.Hinge,
                    shellLean * Quaternion.AngleAxis(DriveModel.Saloon.OpenDegrees * doorOpen[0], SaloonCabin.Axis));
                return;
            }
            for (int i = 0; i < 2; i++)
            {
                bool right = i == 1;
                var hinge = crossover != null
                    ? new Vector3(right ? DriveModel.CrossHingeX : -DriveModel.CrossHingeX, 0, DriveModel.CrossHingeZ)
                    : new Vector3(GtDoorSwing.SideX(right), 0, GtDoorSwing.HingeZ);
                door[i].SetLocalPositionAndRotation(shellOffset + shellLean * hinge,
                    shellLean * Quaternion.AngleAxis(GtDoorSwing.Yaw(right, doorOpen[i]), Vector3.up));
            }
        }

        // The doors carry their own enamel renderers. Copy the body's finish.
        void MatchDoorPaint()
        {
            if (!HasDoors) return;
            enamel.GetPropertyBlock(doorTint);
            foreach (var part in doorPaint) if (part != null) part.SetPropertyBlock(paint.Tinted ? doorTint : null);
        }

        public float WiperSpeed => crossover?.WiperSpeed ?? cabin?.WiperSpeed ?? 0;

        public void SetRain(float intensity, float driveTime, float speed)
        {
            // The inactive car keeps no crank running. Rebase its clock on selection.
            bool restart = !rainPrimed;
            rainPrimed = true;
            if (crossover != null) crossover.SetRain(intensity, driveTime, speed, restart);
            else if (saloon != null) saloon.AdvanceClock(driveTime, restart);
            else cabin.SetRain(intensity, driveTime, speed, restart);
        }

        public bool Gloves { get; private set; }
        public bool ToggleGloves() => Gloves = cabin.ToggleGloves();

        public int Paint => paint.Index;
        public void SetPaint(int index)
        {
            paint.Select(index);
            MatchDoorPaint();
        }

        public string CyclePaint()
        {
            string name = paint.Cycle();
            MatchDoorPaint();
            return name;
        }

        public void SetOccupied(bool value) => driver.SetOccupied(value);

        // The cockpit replaces the exterior in the seat view. Hide the door
        // panels with the rest of the body, keeping their shadows.
        public void SetSeat(bool active)
        {
            if (!driver.SetSeat(active)) return;
            if (crossover != null) crossover.SetSeat(active);
            else if (saloon != null) saloon.SetSeat(active);
            else cabin.SetSeat(active);
            foreach (var part in doorSkin) part.shadowCastingMode = active ? ShadowCastingMode.ShadowsOnly : ShadowCastingMode.On;
            foreach (var part in doorGlass) part.enabled = !active;
        }

        public bool UpdateMirror(Camera main, bool enabled) => crossover != null
            ? crossover.UpdateMirror(main, enabled, root) : cabin?.UpdateMirror(main, enabled, root) ?? !enabled;

        void Brightness(MeshRenderer part, float level)
        {
            // Lamp levels are linear multipliers. SetColor would convert from sRGB.
            tint.SetVector(ColorKey, new Vector4(level, level, level, 1));
            part.SetPropertyBlock(tint);
        }

        // Geometry follows the presented pose (Tools/RideInterpolation): shell,
        // doors, cockpit, mirrors and wheels. Lamps and instruments read the model.
        public void Place(DriveModel car, in RidePose pose, DistrictGround ground, bool headlight, bool blinkLeft, bool blinkRight)
        {
            PlaceGeometry(car, pose, ground);
            PlaceLamps(headlight, blinkLeft, blinkRight, car.Braking, car.Reversing);
            if (crossover != null)
                crossover.Place(new CabinReadings(car, pose.SteerAngle, headlight, blinkLeft, blinkRight));
            else if (saloon != null) saloon.Place(car, pose.SteerAngle, headlight);
            else cabin.Place(car, pose.SteerAngle, headlight, blinkLeft, blinkRight);
        }

        internal void PlaceReplay(DriveModel car, in LookBack.LookBackFrame replay, DistrictGround ground)
        {
            PlaceGeometry(car, replay.Pose, ground);
            var lamps = replay.Lamps;
            saloon?.ShowReplay(replay.Speed, replay.Pose.SteerAngle, On(LookBack.LookBackLamps.Headlights),
                On(LookBack.LookBackLamps.Brake));
            PlaceLamps(On(LookBack.LookBackLamps.Headlights), On(LookBack.LookBackLamps.Left), On(LookBack.LookBackLamps.Right),
                On(LookBack.LookBackLamps.Brake), On(LookBack.LookBackLamps.Reverse));

            bool On(LookBack.LookBackLamps flag) => (lamps & flag) != 0;
        }

        void PlaceGeometry(DriveModel car, in RidePose pose, DistrictGround ground)
        {
            float carX = (float)pose.X, carZ = (float)pose.Z;
            Quaternion yaw = Quaternion.Euler(0, pose.Yaw, 0);
            root.SetPositionAndRotation(new Vector3(carX, 0, carZ), yaw);
            Quaternion lean = Quaternion.Euler(pose.Pitch, 0, pose.Roll);
            Vector3 offset = Vector3.up * pose.BodyHeight + Pivot - lean * Pivot;
            foreach (var piece in shell) piece.SetLocalPositionAndRotation(offset, lean);
            shellOffset = offset;
            shellLean = lean;
            PlaceDoors();
            for (int i = 0; i < 4; i++)
            {
                Vector3 hub = new Vector3(car.Side(i), pose.WheelHeight(i), car.End(i));
                Quaternion steer = Quaternion.AngleAxis(pose.WheelSteerAngle(i), Vector3.up);
                wheel[i].SetLocalPositionAndRotation(hub, steer * Quaternion.AngleAxis(pose.WheelRollAngle(i), Vector3.right));
                if (caliper[i]) caliper[i].SetLocalPositionAndRotation(hub, steer);
            }
            float sin = Mathf.Sin(pose.Yaw * Mathf.Deg2Rad), cos = Mathf.Cos(pose.Yaw * Mathf.Deg2Rad);
            for (int i = 0; i < patch.Length; i++)
            {
                float x = carX + patch[i].x * cos + patch[i].z * sin;
                float z = carZ - patch[i].x * sin + patch[i].z * cos;
                patch[i].y = ground.Sample(x, z).Height + .019f;
            }
            contact.vertices = patch;
            contact.RecalculateBounds();
        }

        void PlaceLamps(bool headlight, bool blinkLeft, bool blinkRight, bool braking, bool reversing)
        {
            Brightness(brake, braking ? 4.65f : headlight ? 1.3f : .65f);
            Brightness(reverse, reversing ? 5.5f : .45f);
            float leftLevel = blinkLeft ? 6.5f : .4f, rightLevel = blinkRight ? 6.5f : .4f;
            Brightness(left, leftLevel);
            Brightness(right, rightLevel);
            Brightness(headlamps, headlight ? 1.9f : .42f);
            if (crossover != null)
            {
                Brightness(repeatLeft, leftLevel);
                Brightness(repeatRight, rightLevel);
            }
        }
    }
}
