using System;
using UnityEngine;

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
        readonly GameObject glass;

        public CrossoverCabin(Transform root, Transform body)
        {
            Transform Mount(string part, Vector3 origin)
            {
                var child = root.Find(part) ?? throw new InvalidOperationException("Missing crossover part " + part);
                child.SetParent(body, false);
                child.localPosition = origin;
                return child;
            }
            Mount("cabin", Vector3.zero);
            Mount("driver", Vector3.zero);
            glass = body.Find("Glass").gameObject;
            wheel = Mount("cabinWheel", new Vector3(-.37065f, .833f, .599f));
            tach = Mount("cabinTach", new Vector3(-.44965f, .948f, .837f));
            speed = Mount("cabinSpeed", new Vector3(-.29165f, .948f, .837f));
        }

        public void SetSeat(bool active)
        {
            if (glass.activeSelf == active) glass.SetActive(!active);
        }

        public void Place(in CabinReadings readings)
        {
            wheel.localRotation = Column * Quaternion.AngleAxis(readings.Wheel, Vector3.forward);
            tach.localRotation = Dials * Quaternion.AngleAxis(readings.Tach, Vector3.forward);
            speed.localRotation = Dials * Quaternion.AngleAxis(readings.Speed, Vector3.forward);
        }
    }
}
