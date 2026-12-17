using System;
using System.IO;
using System.Text.Json;
using PragueDrive;
using UnityEngine;

static class ExteriorDriverFixture
{
    static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }

    internal static void Run(string resources, JsonSerializerOptions fields)
    {
        var library = new MeshLibrary(File.ReadAllBytes(Path.Combine(resources, "Car", "Drivers.bytes")), fields);
        foreach (bool crossover in new[] { false, true })
        {
            var car = new GameObject(crossover ? "Crossover" : "GT");
            var body = MeshLibrary.Child(car.transform, "body");
            var previous = MeshLibrary.Child(body, "legacy driver").gameObject.AddComponent<MeshRenderer>();
            var driver = new ExteriorDriver(library, body, crossover, previous);
            string key = crossover ? "crossover" : "gt";
            var selected = body.Find("Drivers/" + key);
            var other = body.Find("Drivers/" + (crossover ? "gt" : "crossover"));
            Require(selected.gameObject.activeInHierarchy && !other.gameObject.activeInHierarchy &&
                !previous.enabled, "Only the selected fitted figure should appear");
            var levels = selected.GetComponent<LODGroup>().Levels;
            Require(levels.Length == 2 && levels[0].screenRelativeTransitionHeight > 0 &&
                levels[1].screenRelativeTransitionHeight == 0 &&
                levels[0].renderers.Length == 1 && levels[1].renderers.Length == 1 &&
                levels[0].renderers[0].gameObject.name == "Driver near" &&
                levels[1].renderers[0].gameObject.name == "Driver far", "Incorrect fitted driver draw budget");

            Require(driver.SetSeat(true) && !selected.gameObject.activeInHierarchy, "The driver is visible in the cockpit");
            driver.SetOccupied(false);
            driver.SetSeat(false);
            Require(!selected.gameObject.activeInHierarchy, "The parked car has an occupant after stepping out");
            driver.SetSeat(true);
            driver.SetSeat(false);
            Require(!selected.gameObject.activeInHierarchy, "A camera change exposed the parked occupant");

            driver.SetOccupied(true);
            Require(selected.gameObject.activeInHierarchy, "Re-entering the car did not restore the occupant");
            driver.SetSeat(true);
            driver.SetSeat(false);
            Require(selected.gameObject.activeInHierarchy, "The exterior replay view hid the driver");
            driver.SetSeat(true);
            Require(!selected.gameObject.activeInHierarchy, "Returning to the cockpit left the driver visible");
            driver.SetSeat(false);
            car.SetActive(false);
            Require(!selected.gameObject.activeInHierarchy, "The unselected vehicle kept drawing its occupant");
            car.SetActive(true);
            Require(selected.gameObject.activeInHierarchy &&
                !other.gameObject.activeInHierarchy && !previous.enabled, "Restoring the car switched its figure");
        }

        Console.WriteLine("PASS  fitted GT and crossover drivers, exterior and seat visibility, parked and replay states, two LODs");
    }
}

namespace PragueDrive
{
    // Instantiate renderers by the parts in the actual installed driver pack.
    sealed class MeshLibrary
    {
        readonly byte[] pack;
        readonly JsonSerializerOptions fields;

        internal MeshLibrary(byte[] pack, JsonSerializerOptions fields)
        {
            this.pack = pack;
            this.fields = fields;
        }

        internal GameObject Load(string key, Transform parent)
        {
            if (key != "Car/Drivers") throw new InvalidDataException("Unexpected pack " + key);
            var root = Child(parent, "Drivers");
            MeshPack.Read(pack, json => JsonSerializer.Deserialize<MeshPack.Manifest>(json, fields), mesh =>
            {
                var part = root.Find(mesh.Info.part) ?? Child(root, mesh.Info.part);
                Child(part, mesh.Info.name).gameObject.AddComponent<MeshRenderer>();
            });
            return root.gameObject;
        }

        internal static Transform Child(Transform parent, string name)
        {
            var transform = new GameObject(name).transform;
            transform.SetParent(parent, false);
            return transform;
        }
    }
}
