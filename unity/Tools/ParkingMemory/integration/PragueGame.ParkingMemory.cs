using UnityEngine;

namespace PragueDrive
{
    // One remembered parking spot (Tools/ParkingMemory, tasks 398–400).
    // Written only when the player gets out at a settled, legal stop; read once
    // at start. Editor, tests, batch and smoke runs never touch the record.
    public sealed partial class PragueGame
    {
        float parkedStill;
        bool parkingStorage;

        void TrackParkedStill(float dt) =>
            parkedStill = Car.BodySpeed <= ParkingMemory.Stopped ? parkedStill + dt : 0;

        PlaceSample SampleParking(int car, float x, float z, float yaw)
        {
            var hx = new float[4];
            var hz = new float[4];
            ParkingMemory.Hubs(car, x, z, yaw, hx, hz);
            int road = 0;
            for (int i = 0; i < 4; ++i)
            {
                var kind = ground.Sample(hx[i], hz[i]).Kind;
                if (kind == DriveSurfaceKind.Asphalt || kind == DriveSurfaceKind.Cobble) ++road;
            }
            return new PlaceSample(FreeDriveMap.EdgeDistance(x, z), road, ParkingRailGap(x, z, yaw),
                ParkingMemory.ObstacleGap(x, z, yaw, ground.Obstacles), Map.Closest(x, z).Station);
        }

        static (float[] x, float[] z)[] parkingTracks;

        static float ParkingRailGap(float x, float z, float yaw)
        {
            if (parkingTracks == null)
            {
                var names = new[] { "Transit/Track", "Transit/ReturnTrack", "Transit/RadlickaOpposite" };
                parkingTracks = new (float[], float[])[names.Length];
                for (int i = 0; i < names.Length; ++i)
                    parkingTracks[i] = ParkingMemory.ParseTrack(Resources.Load<TextAsset>(names[i])?.text);
            }
            float gap = float.PositiveInfinity;
            foreach (var (tx, tz) in parkingTracks) gap = Mathf.Min(gap, ParkingMemory.RailGap(x, z, yaw, tx, tz));
            return gap;
        }

        uint ParkingMapKey => ParkingMemory.MapKey(Data("Route").text);

        // Called on a successful exit, after PlaceCar. Getting out parks the car.
        void RememberParkedCar()
        {
            if (!parkingStorage) return;
            int car = Car.IsCrossover ? 1 : 0;
            if (ParkingMemory.CheckStop(new StopSample(true, car, Car.BodySpeed, parkedStill, true)) != ParkVerdict.Ok) return;
            var place = SampleParking(car, Car.X, Car.Z, Car.Yaw);
            if (ParkingMemory.CheckPlace(place) != ParkVerdict.Ok) return;
            try
            {
                PlayerPrefs.SetString(ParkingMemory.Key, ParkingMemory.Encode(
                    new ParkedSpot(car, Car.X, Car.Z, Car.Yaw, place.Station, ParkingMapKey)));
            }
            catch (PlayerPrefsException) { parkingStorage = false; }
        }

        // Called once while loading instead of ResetTo(Map.Starts[0]). False keeps the normal start.
        bool RestoreParkedCar()
        {
#if UNITY_STANDALONE && !UNITY_EDITOR && !UNITY_INCLUDE_TESTS
            if (Application.isBatchMode || System.Array.IndexOf(System.Environment.GetCommandLineArgs(), "--prague-smoke") >= 0)
                return false;
            string text;
            try { text = PlayerPrefs.GetString(ParkingMemory.Key); parkingStorage = true; }
            catch (PlayerPrefsException) { return false; }
            var verdict = ParkingMemory.Decode(text, out var spot);
            if (verdict == ParkVerdict.Ok)
                verdict = ParkingMemory.CheckRestore(spot, ParkingMapKey, crossoverUnavailable ? 1 : 3,
                    SampleParking(spot.Car, spot.X, spot.Z, spot.Yaw));
            if (verdict != ParkVerdict.Ok)
            {
                if (verdict != ParkVerdict.NoRecord) ForgetParkedCar();
                return false;
            }
            var street = Map.Closest(spot.X, spot.Z);
            ResetTo(new FreeDriveMap.Place(street.Station, spot.X, spot.Z, spot.Yaw, street.Name));
            if (spot.Car == 1 && !Car.IsCrossover && !SwitchVehicle(false))
            {
                ForgetParkedCar();
                return false;
            }
            Show("Parked on " + street.Name + "    /    " + (PadReady ? "A / Enter" : "Enter") + " to continue    /    R for Anděl");
            return true;
#else
            return false;
#endif
        }

        void ForgetParkedCar()
        {
            try { PlayerPrefs.DeleteKey(ParkingMemory.Key); }
            catch (PlayerPrefsException) { parkingStorage = false; }
        }
    }
}
