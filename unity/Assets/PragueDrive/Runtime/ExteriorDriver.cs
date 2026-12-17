using System;
using UnityEngine;

namespace PragueDrive
{
    // The fitted meshes are static in the suspended body frame. One detail
    // level is drawn through the exterior glass when the seat is occupied.
    sealed class ExteriorDriver
    {
        readonly GameObject figure;
        bool occupied = true, seated;

        internal ExteriorDriver(MeshLibrary library, Transform body, VehicleBody model, MeshRenderer previous)
        {
            var figures = library.Load("Car/Drivers", body).transform;
            string key = model == VehicleBody.Crossover ? "crossover" : model == VehicleBody.Saloon ? "saloon" : "gt";
            var part = figures.Find(key) ?? throw new InvalidOperationException("Missing fitted driver for " + key);
            foreach (var name in new[] { "gt", "crossover", "saloon" })
                if (name != key) figures.Find(name)?.gameObject.SetActive(false);

            MeshRenderer Part(string name) => part.Find(name)?.GetComponent<MeshRenderer>()
                ?? throw new InvalidOperationException("Missing fitted driver part " + name + " for " + key);
            figure = part.gameObject;
            var detail = figure.AddComponent<LODGroup>();
            detail.SetLODs(new[] {
                new LOD(.18f, new Renderer[] { Part("Driver near") }),
                new LOD(0, new Renderer[] { Part("Driver far") })
            });
            detail.RecalculateBounds();
            if (previous != null) previous.enabled = false;
        }

        internal void SetOccupied(bool value)
        {
            if (occupied == value) return;
            occupied = value;
            Show();
        }

        internal bool SetSeat(bool active)
        {
            if (seated == active) return false;
            seated = active;
            Show();
            return true;
        }

        void Show()
        {
            bool visible = occupied && !seated;
            if (figure.activeSelf != visible) figure.SetActive(visible);
        }
    }
}
