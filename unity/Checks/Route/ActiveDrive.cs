using System;
using System.Collections.Generic;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;

sealed partial class RouteCheck
{
    const float KroupovaJunction = 2644.123f;

    // The first point on the branch and its junction come from Wayfinding
    // (© OpenStreetMap contributors, ODbL 1.0). Keep the destination pinned
    // throughout the detour so the map has to reroute as we turn off gold.
    void TakeKroupova(FreeDriveMap map)
    {
        var end = map.At(map.Length);
        var branch = new List<(float X, float Z)>();
        Check(new Wayfinding(map, district).TryRoute(-239.4f, -1865.2f, end.X, end.Z, branch, out _),
              "Missing Kroupova detour");
        path.RemoveAll(p => p.S > KroupovaJunction);
        foreach (var (x, z) in branch)
        {
            var p = new Vector2(x, z);
            float s = Length + Vector2.Distance(path[^1].Position, p);
            path.Add(new Point(s, p, district.Sample(x, z).Height, "Kroupova / K Závěrce"));
        }
    }

    // The largest separating-axis gap gives a lower bound on clearance.
    // This catches even contacts below the GT's impact threshold.
    static float Nearest(DriveObstacle gt, ReadOnlySpan<DriveObstacle> obstacles)
    {
        float nearest = float.PositiveInfinity;
        foreach (ref readonly var b in obstacles)
        {
            if (b.HalfWidth == 0) continue;
            float x = gt.X - b.X, z = gt.Z - b.Z;
            float range = 32 + b.HalfWidth + b.HalfLength;
            if (Abs(x) > range || Abs(z) > range) continue;
            float c = Abs(gt.C * b.C + gt.S * b.S), s = Abs(gt.S * b.C - gt.C * b.S);
            float gap = Max(
                Max(Abs(x * gt.C - z * gt.S) - gt.HalfWidth - b.HalfWidth * c - b.HalfLength * s,
                    Abs(x * gt.S + z * gt.C) - gt.HalfLength - b.HalfLength * c - b.HalfWidth * s),
                Max(Abs(x * b.C - z * b.S) - b.HalfWidth - gt.HalfWidth * c - gt.HalfLength * s,
                    Abs(x * b.S + z * b.C) - b.HalfLength - gt.HalfLength * c - gt.HalfWidth * s));
            nearest = Min(nearest, gap);
        }
        return nearest;
    }

    static float DriveToPin(DistrictGround district, bool wet, bool viaKroupova, int departureHold = 0)
    {
        const int hz = 30;
        const float dt = 1f / hz;
        const string destination = "Pod Děvínem / K Závěrce";
        string leg = $"{(viaKroupova ? "Kroupova" : "gold line")} ({(wet ? "rain" : "dry")}, {hz} Hz)";
        if (departureHold > 0) leg += $" after {departureHold} s at the start";
        static string Read(string name) => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, name));
        string streets = Read("Streets.txt"), track = Read("Track.csv");
        var map = new FreeDriveMap(Read("Route.csv"));
        var route = new RouteCheck(district, false, wet, viaKroupova ? map : null);
        var guide = new RoadGuide(map, streets);
        var places = new DistrictDirectory(map, streets, Read("Places.txt"));
        var pin = new DrivePin(map, district);
        var tram = new StreetTram(track);
        var vehicles = new StreetVehicles(tram, district, Read("Lanes.csv"));
        var crowd = new StreetLife(Read("Promenades.csv"), district, track);
        var car = NewCar();
        car.SetEnvironment(district.Sample);
        car.SetObstacles(district.Obstacles);
        car.SetMovingObstacles(vehicles.Boxes);
        var shared = vehicles.Boxes.AsSpan();

        // PragueGame.ResetTo, then choose the exact directory result as in DrivePanel.
        var start = map.Starts[0];
        car.Reset(start.X, start.Z, start.Yaw);
        vehicles.MakeRoom(car);
        crowd.Reset(car);
        guide.Update(car.X, car.Z, car.Yaw, car.Speed, map.Closest(car.X, car.Z));
        places.Find(destination);
        Check(places.Results.Count > 0 && places.Results[0].Name == destination, "Route end missing from search");
        var spot = places.Results[0];
        Check(pin.Set(spot.X, spot.Z, spot.Name, false), "Could not place destination pin");
        pin.Update(car.X, car.Z, false);
        Check(pin.Active && pin.Routed && pin.Metres > 3100, "Missing route from Anděl");

        // The GT stays within 2.5 m of this path and its corners extend another
        // 2.32 m. Keep the entire collision corridor with a metre to spare.
        var scenery = Array.FindAll(district.Obstacles, b =>
            route.Locate(new(b.X, b.Z)).offset <= 6 + b.HalfWidth + b.HalfLength);
        var origins = Array.ConvertAll(crowd.Residents, person => person.Position);
        for (int frame = 0; frame < departureHold * hz; frame++)
        {
            car.Wetness = ShowerField.Ramp(car.Wetness, wet, dt);
            vehicles.Step(car, dt);
            car.Step(dt, 0, 1, 0, true);
            crowd.Step(car, dt);
            var parked = new DriveObstacle(car.X, car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, car.Yaw);
            Check(car.Impact == 0 && Min(Nearest(parked, shared), Nearest(parked, crowd.Boxes)) > .001f,
                  $"{leg} contact during departure hold");
        }
        var walkers = new HashSet<int>();
        float solid = float.PositiveInfinity, rail = solid, traffic = solid, pedestrian = solid;
        float departure = tram.Station, tramProgress = 0, branchTraffic = float.PositiveInfinity;
        float trip = 0, remainder = 0, station = start.Station, firstDrop = 0;
        int dropped = 0;
        bool turned = false;
        XboxDriveInput keys = default;
        for (int frame = 0; frame < 480 * hz; frame++)
        {
            // W/S, A/D and Space only. Slow to about 15 km/h for the narrow detour.
            if (frame % (hz / 10) == 0)
            {
                float steer = route.Steer(new(car.X, car.Z), Forward(car.Yaw), car.Speed, car.HalfWheelbase);
                float target = route.Target(station);
                if (viaKroupova && station > 2600) target = Min(target, 4.15f);
                keys = Keys(steer, target - car.Speed, ref remainder, route.Length - station < 1.8f);
            }

            // PragueGame.Update while seated. The walking body is inactive throughout.
            car.Wetness = ShowerField.Ramp(car.Wetness, wet, dt);
            vehicles.Step(car, dt);
            car.Step(dt, keys.Throttle, keys.Brake, keys.Steer, keys.Handbrake);
            trip += Abs(car.Speed) * dt;
            crowd.Step(car, dt);
            if (FreeDriveMap.NeedsRecovery(car.X, car.Z, false) || !district.Contains(car.X, car.Z))
                throw new Exception($"{leg} required recovery at {car.X}, {car.Z}");
            guide.Update(car.X, car.Z, car.Yaw, car.Speed, map.Closest(car.X, car.Z));
            pin.Update(car.X, car.Z, false);

            var gt = new DriveObstacle(car.X, car.Z, DriveModel.HalfWidth, DriveModel.HalfLength, car.Yaw);
            solid = Min(solid, Nearest(gt, scenery));
            rail = Min(rail, Nearest(gt, shared[..tram.Boxes.Length]));
            float laneGap = Nearest(gt, shared[tram.Boxes.Length..]);
            traffic = Min(traffic, laneGap);
            if (station > KroupovaJunction) branchTraffic = Min(branchTraffic, laneGap);
            pedestrian = Min(pedestrian, Nearest(gt, crowd.Boxes));
            tramProgress = Max(tramProgress, Abs(tram.Station - departure));
            for (int i = 0; i < crowd.Residents.Length; ++i)
            {
                var person = crowd.Residents[i];
                if (person.DistanceSquared > 12 * 12) continue;
                if (!person.Visible) throw new Exception($"{leg} hid a nearby resident at {station:F1} m");
                if (Vector2.DistanceSquared(person.Position, origins[i]) > 1) walkers.Add(i);
            }

            var centre = new Vector2(car.X, car.Z);
            var (s, offset, _) = route.Locate(centre);
            float gap = Min(Min(solid, rail), Min(traffic, pedestrian));
            if (car.Impact != 0 || !(gap > .001f) || !float.IsFinite(car.BodySpeed) ||
                !OnStreet(car) || offset > 2.5f || s < station - .1f)
                throw new Exception($"{leg} at {s:F2} m on {guide.Street}, offset {offset:F2}, impact {car.Impact}, " +
                    $"minimum projected gaps (m) static {solid:F3}, tram {rail:F3}, traffic {traffic:F3}, residents {pedestrian:F3}");
            station = s;
            turned |= guide.Street == "Kroupova";

            if (!pin.Active || !float.IsFinite(pin.Metres) || (pin.Arrived && route.Length - s > 12))
                throw new Exception($"{leg} invalid pin at {s:F1} m");
            // Arrival intentionally clears the line. Before then it should follow the GT.
            if (!pin.Arrived && !pin.Routed)
            {
                if (dropped == 0) firstDrop = s;
                dropped++;
            }
            if (pin.Routed)
            {
                var from = pin.Line[0];
                if (Vector2.DistanceSquared(centre, new(from.X, from.Z)) > 3 * 3)
                    throw new Exception($"{leg} stale guidance at {s:F1} m");
            }
            if (route.Length - s > 2.5f || car.BodySpeed > .01f) continue;

            Check(pin.Arrived && pin.Metres <= 2.5f && trip > 3100 && car.Wetness == route.wetness,
                  $"{leg} failed to stop at the destination after {trip:F1} m");
            Check(dropped == 0, $"{leg} frames without guidance {dropped}, first at {firstDrop:F1} m");
            Check(turned == viaKroupova, $"{leg} Kroupova visited={turned}");
            int moving = 0;
            for (int i = 0; i < vehicles.Traffic.Count; ++i)
                if (vehicles.Traffic.Travel(i) > 30) moving++;
            Check(moving >= 6 && tramProgress > 100 && rail < 20 && traffic < 20 && walkers.Count > 0 && pedestrian < 12,
                  $"{leg} insufficient activity, {moving} cars, tram {tramProgress:F0} m, {walkers.Count} nearby walkers");
            Console.WriteLine($"PASS  Anděl → {destination} via {leg}, {trip:F1} m in {(frame + 1) * dt:F1} s, " +
                $"{moving} moving cars, {walkers.Count} nearby walkers, {dropped} frames without guidance, " +
                $"minimum projected gaps (m) static {solid:F2}, tram {rail:F2}, traffic {traffic:F2}, residents {pedestrian:F2}");
            if (viaKroupova) Console.WriteLine($"      Nearest traffic after the Kroupova junction: {branchTraffic:F2} m");
            return branchTraffic;
        }
        throw new Exception($"{leg} timed out at {station:F1} m, {pin.Metres:F1} m to pin");
    }
}
