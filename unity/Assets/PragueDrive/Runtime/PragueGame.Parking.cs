using System;
using UnityEngine;

namespace PragueDrive
{
    public sealed partial class PragueGame
    {
        ParkingMemory parkingMemory;
        ParkingFleet AvailableFleet => (crossoverUnavailable ? ParkingFleet.Standard : ParkingFleet.Crossover) |
            (saloonUnavailable ? ParkingFleet.Standard : ParkingFleet.Saloon);
        float parkingStill;
        bool readyToRemember;

        internal bool HasRememberedParking => parkingMemory?.HasRecord == true;
        internal bool CanContinueParking => parkingMemory?.CanContinue == true;
        internal string ParkingStreet => parkingMemory?.NearStreet ?? "";
        internal string ParkingVehicleName => parkingMemory?.VehicleName ?? "";
        internal string ParkingNotice { get; private set; } = "";
        internal bool ParkingActionAvailable => State == Mode.Map && !pausedFromTitle && !dashboard.Exploring && !dashboard.Mixing &&
            parkingMemory?.Available == true && WalkBackAvailable &&
            walk.AtParkedVehicle(Car) && walk.CarDistance < 5;

        void LoadParkingMemory()
        {
#if UNITY_STANDALONE && !UNITY_EDITOR && !UNITY_INCLUDE_TESTS
            if (Application.isBatchMode || Array.IndexOf(Environment.GetCommandLineArgs(), "--prague-smoke") >= 0) return;
            ConfigureParking(new LocalParkingStore(), Data("Route").text,
                Resources.Load<TextAsset>("Transit/Track")?.text,
                Resources.Load<TextAsset>("Transit/ReturnTrack")?.text,
                Resources.Load<TextAsset>("Transit/RadlickaOpposite")?.text);
#endif
        }

        void ConfigureParking(IParkingStore store, string route, string outbound, string inbound, string opposite)
        {
            var checks = new ParkingSafety(ground, Map, walk, vehicles.Boxes, crowd.Boxes, route, outbound, inbound, opposite);
            parkingMemory = new ParkingMemory(store, checks, AvailableFleet);
        }

        void TrackParkingStop(float dt) => parkingStill = !Car.RestoredSafePose && Car.BodySpeed <= DriveModel.Stopped
            ? Math.Min(parkingStill + dt, ParkingSafety.SettledSeconds) : 0;

        void ResetParkingStop()
        {
            parkingStill = 0;
            readyToRemember = false;
            ParkingNotice = "";
        }

        internal void RememberParking()
        {
            if (!ParkingActionAvailable) return;
            if (!readyToRemember)
            {
                ParkingNotice = "Stop for one second before getting out.";
                return;
            }
            var result = parkingMemory.Remember(Car, AvailableFleet, walk.Body);
            ParkingNotice = result switch
            {
                ParkingResult.Ok => "Parking remembered for the next launch.",
                ParkingResult.OnRails => "Park farther from the tram tracks.",
                ParkingResult.OffRoad => "Park with all four wheels on the road.",
                ParkingResult.DoorBlocked => "Leave room to get out at a door.",
                ParkingResult.Occupied => "Try parking with more space around the car.",
                _ => "Could not remember this parking spot."
            };
        }

        internal void ForgetParking()
        {
            if (!HasRememberedParking || State != Mode.Ready &&
                (State != Mode.Map || dashboard.Exploring || dashboard.Mixing)) return;
            ParkingNotice = parkingMemory.Forget() ? "Remembered parking cleared." : "Could not clear remembered parking.";
        }

        internal void ContinueFromTitle()
        {
            if (State != Mode.Ready) return;
            if (!CanContinueParking) { Drive(); return; }
            var original = ParkingVehicles.Current(Car);
            var result = parkingMemory.CheckResume(AvailableFleet, out var vehicle, out var place);
            if (result == ParkingResult.Ok && original != vehicle && !SwitchVehicle(false, ParkingVehicles.Body(vehicle)))
                result = ParkingResult.VehicleUnavailable;
            if (result == ParkingResult.Ok)
            {
                ResetTo(place);
                // ResetTo refreshes the traffic and residents. Never expose
                // a placement they cannot leave clear after that refresh.
                result = parkingMemory.CheckResume(AvailableFleet, out _, out _);
                if (result != ParkingResult.Ok)
                {
                    if (ParkingVehicles.Current(Car) != original) SwitchVehicle(false, ParkingVehicles.Body(original));
                    ResetTo(Map.Starts[0]);
                }
            }
            ReadKeyboardPedals(out bool go, out bool stop);
            waitForRelease = go || stop;
            Drive();
            if (result == ParkingResult.Occupied || result == ParkingResult.DoorBlocked)
                Show("Saved parking is blocked. Starting at Anděl.");
            else if (result != ParkingResult.Ok) Show("Saved parking unavailable. Starting at Anděl.");
        }

        bool ParkingKeys(XboxDriveInput pad)
        {
            if (State != Mode.Ready && (State != Mode.Map || dashboard.Exploring || dashboard.Mixing)) return false;
            if (HasRememberedParking && (Pressed(KeyCode.Delete) || pad.WasPressed(XboxDriveButtons.LeftShoulder)))
            {
                ForgetParking();
                return true;
            }
            if (ParkingActionAvailable && (Pressed(KeyCode.T) || pad.WasPressed(XboxDriveButtons.RightShoulder)))
            {
                RememberParking();
                return true;
            }
            return false;
        }

#if UNITY_STANDALONE && !UNITY_EDITOR && !UNITY_INCLUDE_TESTS
        sealed class LocalParkingStore : IParkingStore
        {
            public bool TryRead(out string value)
            {
                try { value = PlayerPrefs.GetString(ParkingRecord.Key); return true; }
                catch (PlayerPrefsException) { value = ""; return false; }
            }

            public bool TryWrite(string value)
            {
                try { PlayerPrefs.SetString(ParkingRecord.Key, value); return true; }
                catch (PlayerPrefsException) { return false; }
            }

            public bool TryForget()
            {
                try { PlayerPrefs.DeleteKey(ParkingRecord.Key); return true; }
                catch (PlayerPrefsException) { return false; }
            }
        }
#endif
    }
}
