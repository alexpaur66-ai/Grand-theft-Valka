using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace PragueDrive
{
    // The cockpit remains part of GtView's suspended body, including both mirrors.
    sealed class GtCabin
    {
        internal static readonly Vector3 Eye = new Vector3(-.361f, 1.085f, -.090f);
        static readonly Vector3 Pivot = Vector3.up * .508f;
        static readonly Quaternion Column = Quaternion.Euler(23f, 0, 0);
        static readonly Quaternion Fascia = Quaternion.Euler(15f, 0, 0);

        readonly GameObject cabin;
        readonly Transform wheel, tach, speed, oil;
        readonly GameObject left, right, brake, lights;
        readonly GameObject[] gears = new GameObject[5];
        readonly List<MeshRenderer> outside = new List<MeshRenderer>();
        readonly List<MeshRenderer> windows = new List<MeshRenderer>();
        readonly MeshLibrary meshes;
        readonly Transform spindleL, bladeL, spindleR, bladeR;
        readonly WiperDrive wipers = new WiperDrive();
        static readonly int GlassInput = Shader.PropertyToID("_PragueRainGlass");
        static readonly int WipeInput = Shader.PropertyToID("_PragueRainWipe");
        readonly bool meshDrops = Array.IndexOf(Environment.GetCommandLineArgs(), "--prague-mesh-drops") >= 0;
        MeshRenderer lensGlass;
        MaterialPropertyBlock rainBlock;
        bool rainApplied;
        WindscreenWater water;
        float displayedSweep = -1;
        DrivingGloves gloves;
        CabinMirror mirror;
        CabinReadings last;
        int gear = -1;

        public GtCabin(MeshLibrary library, Transform body)
        {
            meshes = library;
            // The exterior still casts shadows from the driver's seat.
            // Walking hides the separate driver without hiding the seats.
            foreach (var renderer in body.GetComponentsInChildren<MeshRenderer>())
            {
                if (renderer.name == "Headlamps") continue;
                if (renderer.shadowCastingMode == ShadowCastingMode.Off) windows.Add(renderer);
                else outside.Add(renderer);
            }
            cabin = library.Load("Cabin/Cockpit", body, (_, renderer) =>
                renderer.shadowCastingMode = ShadowCastingMode.Off);
            Transform Need(string part) => cabin.transform.Find(part)
                ?? throw new InvalidOperationException("Missing GT cockpit part " + part);
            spindleL = Need("spindleL");
            bladeL = Need("bladeL");
            spindleR = Need("spindleR");
            bladeR = Need("bladeR");
            wheel = Need("wheel");
            tach = Need("tach");
            speed = Need("speed");
            oil = Need("oil");
            wheel.localPosition = new Vector3(-.361f, .799f, .338f);
            // Match the instrument frames in Tools/Cabin/bake.py. Needles
            // rotate 8 mm toward the driver from their reference planes.
            var pair = new Vector3(-.361f, .792f, .503f) - Column * Vector3.forward * .008f;
            tach.localPosition = pair - Vector3.right * .095f;
            speed.localPosition = pair + Vector3.right * .095f;
            oil.localPosition = new Vector3(0, .701f, .606f) + Fascia * new Vector3(-.044f, .026f, -.011f);
            lights = Need("lights").gameObject;
            brake = Need("brake").gameObject;
            left = Need("left").gameObject;
            right = Need("right").gameObject;
            for (int i = 0; i < gears.Length; i++)
            {
                gears[i] = Need("gear" + i).gameObject;
                gears[i].SetActive(false);
            }
            cabin.SetActive(false);
        }

        // Called from PragueGame.LateUpdate after all vehicle poses have settled.
        public bool UpdateMirror(Camera main, bool enabled, Transform vehicle)
        {
            bool active = enabled && cabin.activeInHierarchy && !Application.isBatchMode;
            if (active && !mirror) mirror = cabin.AddComponent<CabinMirror>();
            if (mirror) mirror.UpdateGlass(main, active, vehicle);
            return !mirror || !mirror.Failed;
        }

        public float WiperSpeed => wipers.SignedSpeed;

        public void SetRain(float intensity, float driveTime, float speed, bool restart)
        {
            wipers.Step(intensity, driveTime, speed, restart);
            if (cabin.activeSelf) Wipe();
        }

        static void SetArm(Transform spindle, Transform blade, WiperDrive.Arm arm)
        {
            var a = arm.Spindle;
            var b = arm.Blade;
            var p = arm.Pivot;
            var h = arm.Hinge;
            spindle.SetLocalPositionAndRotation(new Vector3(p.X, p.Y, p.Z), new Quaternion(a.X, a.Y, a.Z, a.W));
            blade.SetLocalPositionAndRotation(new Vector3(h.X, h.Y, h.Z), new Quaternion(b.X, b.Y, b.Z, b.W));
        }

        void Wipe()
        {
            if (displayedSweep != wipers.Sweep)
            {
                displayedSweep = wipers.Sweep;
                SetArm(spindleL, bladeL, new WiperDrive.Arm(true, displayedSweep));
                SetArm(spindleR, bladeR, new WiperDrive.Arm(false, displayedSweep));
            }
            if (wipers.Rain < .02f)
            {
                if (water && water.gameObject.activeSelf) water.gameObject.SetActive(false);
                ClearPane();
                return;
            }
            if (!lensGlass) lensGlass = cabin.transform.Find("fixed/lens").GetComponent<MeshRenderer>();
            if (!meshDrops)
            {
                // Only this renderer gets the wet-pane inputs. Other windows,
                // including traffic, never evaluate the two wiper arcs.
                rainBlock ??= new MaterialPropertyBlock();
                rainBlock.SetVector(GlassInput, new Vector4(wipers.Rain, wipers.AirSpeed, wipers.Time, wipers.Creep));
                rainBlock.SetVector(WipeInput, new Vector4(wipers.StrokeStart, wipers.PreviousStroke, WiperDrive.Stroke, 0));
                lensGlass.SetPropertyBlock(rainBlock);
                rainApplied = true;
                wipers.Presented();
                return;
            }
            if (!water)
            {
                var drops = new GameObject("Windscreen water");
                drops.transform.SetParent(cabin.transform, false);
                water = drops.AddComponent<WindscreenWater>();
                water.Build(lensGlass.sharedMaterial, wipers.Time);
            }
            if (!water.gameObject.activeSelf) water.gameObject.SetActive(true);
            water.Present(wipers);
        }

        void ClearPane()
        {
            if (!rainApplied) return;
            lensGlass.SetPropertyBlock(null);
            rainApplied = false;
        }

        public bool ToggleGloves()
        {
            if (gloves == null) gloves = new DrivingGloves(meshes, wheel, Column);
            return gloves.Toggle(last.Wheel);
        }

        public void SetSeat(bool active)
        {
            if (active == cabin.activeSelf) return;
            foreach (var renderer in outside)
                renderer.shadowCastingMode = active ? ShadowCastingMode.ShadowsOnly : ShadowCastingMode.On;
            foreach (var renderer in windows) renderer.enabled = !active;
            if (active)
            {
                Apply();
                Wipe();
            }
            else ClearPane();
            cabin.SetActive(active);
        }

        public void Place(DriveModel car, float steerAngle, bool headlight, bool blinkLeft, bool blinkRight)
        {
            // The view can change after Place, even on a stationary frame.
            last = new CabinReadings(car, steerAngle, headlight, blinkLeft, blinkRight);
            gloves?.Step(last.Wheel);
            if (cabin.activeSelf) Apply();
        }

        void Apply()
        {
            wheel.localRotation = Column * Quaternion.AngleAxis(last.Wheel, Vector3.forward);
            gloves?.Present();
            speed.localRotation = Column * Quaternion.AngleAxis(last.Speed, Vector3.forward);
            tach.localRotation = Column * Quaternion.AngleAxis(last.Tach, Vector3.forward);
            oil.localRotation = Fascia * Quaternion.AngleAxis(last.Oil, Vector3.forward);
            if (gear != last.Gear)
            {
                if (gear >= 0) gears[gear].SetActive(false);
                gear = last.Gear;
                gears[gear].SetActive(true);
            }
            if (left.activeSelf != last.Left) left.SetActive(last.Left);
            if (right.activeSelf != last.Right) right.SetActive(last.Right);
            if (brake.activeSelf != last.Brake) brake.SetActive(last.Brake);
            if (lights.activeSelf != last.Lights) lights.SetActive(last.Lights);
        }

        // The seat camera uses the same presented pose as the shell and cockpit.
        public static void Aim(Camera camera, in RidePose pose, CabinLook look = default)
        {
            var rotation = Quaternion.Euler(pose.Pitch, pose.Yaw, pose.Roll);
            var centre = new Vector3((float)pose.X, pose.BodyHeight, (float)pose.Z) + Pivot;
            var eye = pose.Crossover ? CrossoverCabin.Eye : pose.Body == VehicleBody.Saloon ? SaloonCabin.Eye : Eye;
            camera.transform.SetPositionAndRotation(centre + rotation * (eye - Pivot),
                                                     rotation * Quaternion.Euler((pose.Crossover ? 13f : 8f) + look.Pitch, look.Yaw, 0));
            camera.fieldOfView = CabinLook.FieldOfView;
        }
    }
}
