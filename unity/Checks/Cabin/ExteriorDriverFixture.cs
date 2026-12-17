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
        foreach (VehicleBody model in Enum.GetValues<VehicleBody>())
        {
            var car = new GameObject(model.ToString());
            var body = MeshLibrary.Child(car.transform, "body");
            var previous = model == VehicleBody.Saloon ? null
                : MeshLibrary.Child(body, "legacy driver").gameObject.AddComponent<MeshRenderer>();
            var driver = new ExteriorDriver(library, body, model, previous);
            string key = model.ToString().ToLowerInvariant();
            var selected = body.Find("Drivers/" + key);
            void CheckSelection()
            {
                foreach (string name in new[] { "gt", "crossover", "saloon" })
                    Require(body.Find("Drivers/" + name).gameObject.activeInHierarchy == (key == name),
                        $"Wrong fitted driver {name} for {key}");
                Require(previous?.enabled != true, "Old occupant still visible");
            }
            CheckSelection();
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
            CheckSelection();
        }

        CheckSaloon(resources, fields);
        Console.WriteLine("PASS  fitted GT, crossover and saloon drivers, exterior and seat visibility, parked and replay states, two LODs");
    }

    static void CheckSaloon(string resources, JsonSerializerOptions fields)
    {
        var library = new MeshLibrary(File.ReadAllBytes(Path.Combine(resources, "Car", "SaloonCabin.bytes")), fields);
        var body = new GameObject("Test saloon").transform;
        var glass = MeshLibrary.Child(body, "Glass").gameObject.AddComponent<MeshRenderer>();
        var cabin = new SaloonCabin(library, body);
        var root = body.Find("SaloonCabin/saloonCabin");
        var wheel = root.Find("wheel");
        var speed = root.Find("needleSpeed");
        var markings = root.Find("Markings").GetComponent<MeshRenderer>();
        var tint = Shader.PropertyToID("_BaseColor");
        Require((wheel.localPosition - new Vector3(-.380f, .820f, .480f)).sqrMagnitude < 1e-8f &&
            (speed.localPosition - new Vector3(-.335f, .860f, .740f)).sqrMagnitude < 1e-8f, "Wrong saloon wheel or speed pivot");
        Require(markings.Block.GetVector(tint).x == .75f, "An unlit dial started bright");
        cabin.SetSeat(true);
        Require(!glass.enabled, "Exterior glass veiled the saloon cockpit");
        cabin.SetSeat(false);
        Require(glass.enabled, "Cockpit left the car without window glass");
        var car = new DriveModel();
        Require(car.TrySwitchVehicle(VehicleBody.Saloon), "Could not select the saloon");
        cabin.AdvanceClock(17, true);
        cabin.Place(car, 0, true);
        Require(markings.Block.GetVector(tint).x > 1 && cabin.State.Heat == 0 && cabin.State.Used == 0,
            "Headlamps, cabin restart or paused instruments");
        for (int i = 1; i <= 120; i++)
        {
            car.Step(.05f, 1, 0, 0, false);
            cabin.AdvanceClock(17 + i * .05f, false);
            cabin.Place(car, 5, true);
        }
        var state = cabin.State;
        Require(state.Heat > 0 && state.Used > 0 && state.Gear == car.Gear &&
            wheel.localRotation.Twist == -85 && root.Find("pedalThrottle").localRotation.Pitch < 0,
            "Live engine, tiller or gas pedal disconnected");
        cabin.ShowReplay(-25, -12, false, true);
        Require(speed.localRotation.Twist == -15 && wheel.localRotation.Twist == 204 &&
            root.Find("pedalBrake").localRotation.Pitch == -18 && root.Find("pedalThrottle").localRotation.Pitch == 0 &&
            markings.Block.GetVector(tint).x == .75f && cabin.State.Equals(state), "Reverse replay affected the live saloon");
        Require(SaloonCabin.Instruments.SpeedAngle(200) == -120 &&
            SaloonCabin.Instruments.SpeedAngle(0) == 120, "Speedometer sweep exceeded dial stops");
        state.Step(.05f, state.Gear + 1, 1, 4100);
        Require(state.Shift > .7f, "Saloon clutch missed gear change");
        state.Step(.25f, state.Gear, 1, 4100);
        Require(state.Shift == 0, "Saloon clutch stayed down");
        Console.WriteLine("PASS  saloon pivots, dials, pedals, cabin glass, backlight and replay isolation");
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
            if (key != "Car/Drivers" && key != "Car/SaloonCabin") throw new InvalidDataException("Unexpected pack " + key);
            var root = Child(parent, key.Substring(4));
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
