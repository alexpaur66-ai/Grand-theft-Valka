using System;
using UnityEngine;

namespace PragueDrive
{
    // Fixed trim and moving instruments sit in the same suspended shell in
    // chase and cockpit views. Coordinates match PlayerSaloon/Cabin/anchors.json.
    sealed class SaloonCabin
    {
        internal static readonly Vector3 Eye = new Vector3(-.380f, 1.130f, -.020f);
        internal static readonly Vector3 Hinge = new Vector3(DriveModel.Saloon.HingeX, DriveModel.Saloon.HingeY, DriveModel.Saloon.HingeZ);
        internal static readonly Vector3 Axis = new Vector3(0, DriveModel.Saloon.AxisY, DriveModel.Saloon.AxisZ).normalized;
        static readonly Quaternion Column = Quaternion.Euler(22, 0, 0);
        static readonly Quaternion Dials = Quaternion.Euler(20, 0, 0);
        static readonly int ColorKey = Shader.PropertyToID("_BaseColor");
        readonly Transform wheel, speed, fuel, temp, clutch, brake, throttle;
        readonly MeshRenderer windows, markings;
        readonly MaterialPropertyBlock light = new MaterialPropertyBlock();
        bool? illuminated;
        float previousClock, dt;
        internal Instruments State { get; private set; }

        public SaloonCabin(MeshLibrary library, Transform body)
        {
            windows = body.Find("Glass").GetComponent<MeshRenderer>();
            var root = library.Load("Car/SaloonCabin", body).transform.Find("saloonCabin")
                ?? throw new InvalidOperationException("Missing saloon interior");
            Transform Pivot(string name, float x, float y, float z)
            {
                var part = root.Find(name) ?? throw new InvalidOperationException("Missing saloon part " + name);
                part.localPosition = new Vector3(x, y, z);
                return part;
            }
            wheel = Pivot("wheel", -.380f, .820f, .480f);
            speed = Pivot("needleSpeed", -.335f, .860f, .740f);
            fuel = Pivot("needleFuel", -.452f, .860f, .740f);
            temp = Pivot("needleTemp", -.452f, .860f, .740f);
            clutch = Pivot("pedalClutch", -.505f, .62f, .83f);
            brake = Pivot("pedalBrake", -.395f, .62f, .83f);
            throttle = Pivot("pedalThrottle", -.275f, .61f, .86f);
            markings = root.Find("Markings").GetComponent<MeshRenderer>();
            Present(0, 0, false, false, 0, 0);
        }

        internal void SetSeat(bool active) => windows.enabled = !active;

        internal void AdvanceClock(float driveTime, bool restart)
        {
            dt = restart ? 0 : Math.Clamp(driveTime - previousClock, 0, .25f);
            previousClock = driveTime;
        }

        // The fuel and coolant instruments are cosmetic. No fuel is required
        // to continue a drive. Only time spent in this car advances them.
        internal struct Instruments
        {
            internal float Heat, Used, Shift;
            internal int Gear;
            internal float FuelAngle => 145 - 70 * (.82f - Used);
            internal float TemperatureAngle => -145 + 70 * Heat;
            internal static float SpeedAngle(float kph) => 120 - 1.5f * Math.Min(160, Math.Abs(kph));
            internal static float SteeringAngle(float steer) => -17 * steer;
            internal void Step(float seconds, int gear, float gas, float rpm)
            {
                if (Gear != 0 && Gear != gear) Shift = 1;
                Gear = gear;
                if (seconds <= 0) return;
                Shift = Math.Max(0, Shift - seconds / .23f);
                float load = Math.Clamp((rpm - 900) / 4400, 0, 1);
                Heat += (.50f + .085f * load - Heat) * (1 - MathF.Exp(-seconds / 65));
                Used = Math.Min(.73f, Used + seconds * (.75f + gas * (4 + 10 * load)) / (42 * 3600));
            }
        }

        internal void Place(DriveModel car, float steer, bool headlights)
        {
            var cluster = State;
            cluster.Step(dt, car.Gear, car.Throttle, car.Rpm);
            State = cluster;
            Present(car.Kph, steer, headlights, car.Braking, car.Throttle, cluster.Shift);
        }

        // Rewinding the camera must leave the live gauges and gearbox alone.
        internal void ShowReplay(float speedMps, float steer, bool headlights, bool braking) =>
            Present(speedMps * 3.6f, steer, headlights, braking, 0, 0);

        void Present(float kph, float steer, bool headlights, bool braking, float gas, float shifting)
        {
            wheel.localRotation = Column * Quaternion.AngleAxis(Instruments.SteeringAngle(steer), Vector3.forward);
            speed.localRotation = Dials * Quaternion.AngleAxis(Instruments.SpeedAngle(kph), Vector3.forward);
            fuel.localRotation = Dials * Quaternion.AngleAxis(State.FuelAngle, Vector3.forward);
            temp.localRotation = Dials * Quaternion.AngleAxis(State.TemperatureAngle, Vector3.forward);
            clutch.localRotation = Quaternion.Euler(-18 * shifting, 0, 0);
            brake.localRotation = Quaternion.Euler(braking ? -18 : 0, 0, 0);
            throttle.localRotation = Quaternion.Euler(-18 * gas, 0, 0);
            if (illuminated == headlights) return;
            illuminated = headlights;
            light.SetVector(ColorKey, headlights ? new Vector4(1.24f, .98f, .69f, 1)
                : new Vector4(.75f, .75f, .75f, 1));
            markings.SetPropertyBlock(light);
        }
    }
}
