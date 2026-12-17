namespace PragueDrive
{
    internal interface IParkingStore
    {
        bool TryRead(out string value);
        bool TryWrite(string value);
        bool TryForget();
    }

    // A single explicit bookmark, shared by the title and pause controls.
    // Bad data only suppresses Continue. Only Forget removes the record.
    internal sealed class ParkingMemory
    {
        readonly IParkingStore store;
        readonly ParkingSafety safety;
        ParkingRecord saved;
        string stored;

        internal bool Available { get; }
        internal bool HasRecord { get; private set; }
        internal bool CanContinue { get; private set; }
        internal string NearStreet { get; private set; }
        internal string VehicleName => CanContinue ? ParkingVehicles.Name(saved.Vehicle) : "";

        internal ParkingMemory(IParkingStore store, ParkingSafety safety, bool crossoverAvailable)
        {
            this.store = store;
            this.safety = safety;
            Available = store.TryRead(out string value);
            if (!Available) return;
            stored = value;
            HasRecord = !string.IsNullOrEmpty(value);
            if (ParkingRecord.Decode(value, out var record) == ParkingResult.Ok &&
                safety.Check(record, crossoverAvailable, default, out var place) == ParkingResult.Ok) Update(record, place);
        }

        internal ParkingResult Remember(DriveModel car, bool crossoverAvailable, in DriveObstacle player)
        {
            if (!Available) return ParkingResult.StorageUnavailable;
            string encoded = safety.Here(car).Encode();
            // Revalidate the actual stored precision, including the rounded
            // wheel position at a kerb and rotation of the door approach.
            var result = ParkingRecord.Decode(encoded, out var record);
            if (result != ParkingResult.Ok) return result;
            result = safety.Check(record, crossoverAvailable, in player, out var place);
            if (result != ParkingResult.Ok) return result;
            if (encoded != stored && !store.TryWrite(encoded)) return ParkingResult.StorageUnavailable;
            stored = encoded;
            Update(record, place);
            return ParkingResult.Ok;
        }

        internal ParkingResult CheckResume(bool crossoverAvailable, out ParkingVehicle id, out FreeDriveMap.Place place)
        {
            id = saved.Vehicle;
            place = default;
            if (!CanContinue) return ParkingResult.Missing;
            var result = safety.Check(saved, crossoverAvailable, default, out place);
            if (result != ParkingResult.Ok) CanContinue = false;
            return result;
        }

        internal bool Forget()
        {
            if (!HasRecord) return true;
            if (!store.TryForget()) return false;
            HasRecord = CanContinue = false;
            saved = default;
            stored = null;
            NearStreet = null;
            return true;
        }

        void Update(in ParkingRecord record, in FreeDriveMap.Place place)
        {
            saved = record;
            HasRecord = CanContinue = true;
            NearStreet = string.IsNullOrEmpty(place.Name) ? "Parked in Smíchov" : "Parked near " + place.Name;
        }
    }
}
