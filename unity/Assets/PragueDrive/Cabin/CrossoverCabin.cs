using System;
using UnityEngine;
using UnityEngine.Rendering;

namespace PragueDrive
{
    // Unlike the GT the crossover uses the same interior from the street
    // and from behind the wheel. See Tools/PlayerCar/cockpit.py.
    sealed class CrossoverCabin
    {
        internal static readonly Vector3 Eye = new Vector3(-.37065f, 1.1982f, .24705f);
        static readonly Quaternion Column = Quaternion.Euler(34, 0, 0);
        static readonly Quaternion Dials = Quaternion.Euler(24, 0, 0);
        readonly Transform wheel, tach, speed;
        readonly GameObject lampL, lampR, lampBrake, lampLights;
        readonly GameObject[] gears = new GameObject[5];
        readonly MeshRenderer scale;
        readonly MaterialPropertyBlock scaleLight = new MaterialPropertyBlock();
        bool? panelLit;
        int shownGear = -1;
        static readonly int PanelColor = Shader.PropertyToID("_BaseColor");
        const float UnlitScale = .70f;
        static readonly int GlassInput = Shader.PropertyToID("_PragueRainGlass");
        static readonly int WipeInput = Shader.PropertyToID("_PragueRainWipe");
        readonly MeshRenderer glass;
        readonly CrossoverRearMirror mirror;
        readonly MeshRenderer wetScreen;
        readonly Transform spindleL, bladeL, spindleR, bladeR;
        readonly WiperDrive wipers = new WiperDrive();
        MaterialPropertyBlock rainBlock;
        float displayedSweep = -1;
        bool seated;

        public CrossoverCabin(Transform root, Transform body)
        {
            Transform Mount(string part, Vector3 origin)
            {
                var child = root.Find(part) ?? throw new InvalidOperationException("Missing crossover part " + part);
                child.SetParent(body, false);
                child.localPosition = origin;
                return child;
            }
            Transform MountWiper(string part)
            {
                var mount = Mount(part, Vector3.zero);
                mount.GetComponentInChildren<MeshRenderer>().shadowCastingMode = ShadowCastingMode.Off;
                return mount;
            }
            var saloon = Mount("cabin", Vector3.zero);
            Mount("driver", Vector3.zero);
            glass = body.Find("Glass").GetComponent<MeshRenderer>();
            mirror = CrossoverRearMirror.Attach(saloon, glass);
            wheel = Mount("cabinWheel", new Vector3(-.37065f, .833f, .599f));
            tach = Mount("cabinTach", new Vector3(-.44965f, .948f, .837f));
            speed = Mount("cabinSpeed", new Vector3(-.29165f, .948f, .837f));
            scale = Mount("clusterScale", Vector3.zero).GetComponentInChildren<MeshRenderer>();
            scale.shadowCastingMode = ShadowCastingMode.Off;
            GameObject Lamp(string part)
            {
                var lamp = Mount(part, Vector3.zero).gameObject;
                lamp.GetComponentInChildren<MeshRenderer>().shadowCastingMode = ShadowCastingMode.Off;
                lamp.SetActive(false);
                return lamp;
            }
            lampL = Lamp("telltaleL");
            lampR = Lamp("telltaleR");
            lampBrake = Lamp("telltaleBrake");
            lampLights = Lamp("telltaleLights");
            for (int i = 0; i < gears.Length; i++) gears[i] = Lamp(i == 0 ? "gearR" : "gear" + i);
            spindleL = MountWiper("spindleL");
            bladeL = MountWiper("bladeL");
            spindleR = MountWiper("spindleR");
            bladeR = MountWiper("bladeR");
            wetScreen = Mount("wetScreen", Vector3.zero).Find("Glass").GetComponent<MeshRenderer>();
            wetScreen.enabled = false;
            PlaceWipers();
        }

        public void SetSeat(bool active)
        {
            if (seated == active) return;
            seated = active;
            glass.enabled = !active;
            PresentRain();
        }

        public bool UpdateMirror(Camera main, bool enabled, Transform vehicle) =>
            mirror ? mirror.UpdateView(main, enabled && seated, vehicle) : !enabled;

        public float WiperSpeed => wipers.SignedSpeed;

        public void SetRain(float intensity, float driveTime, float speed, bool restart)
        {
            wipers.Step(intensity, driveTime, speed, restart);
            PlaceWipers();
            PresentRain();
        }

        void PlaceWipers()
        {
            if (displayedSweep == wipers.Sweep) return;
            displayedSweep = wipers.Sweep;
            SetArm(spindleL, bladeL, true, displayedSweep);
            SetArm(spindleR, bladeR, false, displayedSweep);
        }

        static void SetArm(Transform spindle, Transform blade, bool driver, float sweep)
        {
            CrossoverWipers.Pose(driver, sweep, out var pivot, out var shaft, out var hinge, out var lip);
            spindle.SetLocalPositionAndRotation(new Vector3(pivot.X, pivot.Y, pivot.Z),
                new Quaternion(shaft.X, shaft.Y, shaft.Z, shaft.W));
            blade.SetLocalPositionAndRotation(new Vector3(hinge.X, hinge.Y, hinge.Z),
                new Quaternion(lip.X, lip.Y, lip.Z, lip.W));
        }

        void PresentRain()
        {
            if (!seated || wipers.Rain < .02f)
            {
                if (wetScreen.enabled)
                {
                    wetScreen.enabled = false;
                    wetScreen.SetPropertyBlock(null);
                }
                return;
            }
            rainBlock ??= new MaterialPropertyBlock();
            rainBlock.SetVector(GlassInput, new Vector4(wipers.Rain, wipers.AirSpeed, wipers.Time, wipers.Creep));
            rainBlock.SetVector(WipeInput, new Vector4(wipers.StrokeStart, wipers.PreviousStroke, WiperDrive.Stroke, 1));
            wetScreen.SetPropertyBlock(rainBlock);
            if (!wetScreen.enabled) wetScreen.enabled = true;
        }

        public void Place(in CabinReadings readings)
        {
            wheel.localRotation = Column * Quaternion.AngleAxis(readings.Wheel, Vector3.forward);
            tach.localRotation = Dials * Quaternion.AngleAxis(readings.Tach, Vector3.forward);
            speed.localRotation = Dials * Quaternion.AngleAxis(readings.CrossoverSpeed, Vector3.forward);
            Show(lampL, readings.Left);
            Show(lampR, readings.Right);
            Show(lampBrake, readings.Brake);
            Show(lampLights, readings.Lights);
            if (panelLit != readings.Lights)
            {
                panelLit = readings.Lights;
                float level = readings.Lights ? 1f : UnlitScale;
                scaleLight.SetVector(PanelColor, new Vector4(level, level, level, 1));
                scale.SetPropertyBlock(scaleLight);
            }
            int gear = Math.Clamp(readings.Gear, 0, gears.Length - 1);
            if (gear != shownGear)
            {
                if (shownGear >= 0) gears[shownGear].SetActive(false);
                gears[gear].SetActive(true);
                shownGear = gear;
            }
        }

        static void Show(GameObject lamp, bool on)
        {
            if (lamp.activeSelf != on) lamp.SetActive(on);
        }
    }
}
