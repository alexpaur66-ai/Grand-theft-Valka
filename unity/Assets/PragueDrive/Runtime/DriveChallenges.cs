using System;
using System.Numerics;

namespace PragueDrive
{
    // The map pin opts the player in. This coordinator never moves the GT.
    internal sealed class DriveChallenges
    {
        internal const string HillName = "Hill run · Anděl to Kesnerka";
        const float StartApproach = 12;

        readonly ParkingAttempt[] parking;
        string selection;
        internal HillRun Hill { get; }
        internal PaceLine Pace { get; }
        internal ParkingAttempt Parking { get; private set; }
        internal bool Available { get; private set; } = true;
        internal bool HillSelected => selection == HillName;
        internal bool HillDriving => HillSelected &&
            (Hill.State == HillRunState.Armed || Hill.State == HillRunState.Running);
        internal bool ShowParking => Parking != null && Parking.Stage != ParkingStage.Ready;

        internal DriveChallenges(string route)
        {
            Hill = new HillRun(new HillRunCourse(route));
            Pace = new PaceLine(Hill.Course);
            parking = Array.ConvertAll(ParkingPlaces.All, place => new ParkingAttempt(place));
        }

        internal void Register(DistrictDirectory directory)
        {
            foreach (var attempt in parking)
            {
                var place = attempt.Place;
                directory.AddSearchPoint(place.Name, "Parking", new Vector2(place.X, place.Z), "park challenge");
            }
            var (x, z) = Hill.Course.At(Hill.Course.Start - StartApproach);
            directory.AddSearchPoint(HillName, "Hill run", new Vector2(x, z), "hill run");
        }

        internal static (float X, float Z)? ApproachFor(string name)
            => name == ParkingPlaces.Find("domovy-sc03").Name
                ? (DistrictDirectory.SouthCourtGate.X, DistrictDirectory.SouthCourtGate.Y) : null;

        internal void Select(string name)
        {
            if (name == selection) return;
            if (HillSelected)
            {
                Hill.Cancel();
                Hill.Dismiss();
                Pace.Observe(Hill, 0);
            }
            Parking?.Reset();
            Parking = Array.Find(parking, attempt => attempt.Place.Name == name);
            selection = name;
        }

        internal void SetVehicle(bool isGt)
        {
            if (isGt == Available) return;
            if (HillDriving)
            {
                Hill.Cancel(changedCar: true);
                Pace.Observe(Hill, 0);
            }
            Parking?.Reset();
            Available = isGt;
        }

        internal bool CanArm(DriveModel car, bool onFoot)
            => Available && HillSelected && !HillDriving &&
               Hill.CanArm(ArmSample(car, onFoot)) == HillRunRefusal.None;

        internal HillRunRefusal Arm(DriveModel car, bool onFoot)
        {
            if (!Available || onFoot) return HillRunRefusal.NotInCar;
            if (!HillSelected) return HillRunRefusal.NotAtStart;
            var result = Hill.Arm(ArmSample(car, onFoot));
            if (result == HillRunRefusal.None) Pace.Observe(Hill, 0);
            return result;
        }

        internal bool RetryParking(DriveModel car)
        {
            if (!Available || Parking?.Stage != ParkingStage.Departed || car.BodySpeed >= ParkingAttempt.StillSpeed)
                return false;
            Parking.Reset();
            return true;
        }

        static HillRunSample ArmSample(DriveModel car, bool onFoot)
        {
            var sample = HillRunSample.Of(car, 0, inCar: !onFoot);
            sample.Speed = car.BodySpeed;
            return sample;
        }

        // Reset or successful exit can happen between physics frames. Neither should earn a split
        // or contribute any time, and the exact reason remains in the hill card until retry.
        internal void Invalidate(DriveModel car, bool teleported)
        {
            if (HillDriving)
            {
                var sample = HillRunSample.Of(car, 0, inCar: teleported);
                sample.Teleported = teleported;
                Hill.Update(sample);
                Pace.Observe(Hill, 0);
            }
            if (teleported || Parking?.Stage == ParkingStage.Holding || Parking?.Stage == ParkingStage.Approaching)
                Parking?.Reset();
        }

        // True only on the frame a new personal best is set.
        internal bool Step(DriveModel car, float seconds, bool onFoot, bool paused = false)
        {
            if (!Available || paused || !(seconds > 0)) return false;
            if (HillDriving)
            {
                var sample = HillRunSample.Of(car, seconds, inCar: !onFoot);
                sample.Teleported = car.RestoredSafePose;
                Hill.Update(sample);
                Pace.Observe(Hill, seconds);
                return Hill.State == HillRunState.Finished && Hill.NewBest;
            }
            var park = Parking;
            if (park == null || onFoot) return false;
            float best = park.Best;
            park.Update(seconds, car.X, car.Z, car.Yaw, car.BodySpeed, ParkingContact(car, park.Place));
            return park.Best > best;
        }

        // The court approach crosses a shared paved apron. Only the roadside bays use
        // a wheel leaving the carriageway as evidence of mounting the kerb.
        internal static bool ParkingContact(DriveModel car, ParkingPlace place) => car.TouchedObstacle || car.Impact > .01f ||
            !place.EitherDirection && car.SurfaceWeight(DriveSurfaceKind.Asphalt) + car.SurfaceWeight(DriveSurfaceKind.Cobble) < 1;

        internal void RestoreParking(string id, int best)
            => Array.Find(parking, attempt => attempt.Place.Id == id)?.RestoreBest(best);
    }
}
