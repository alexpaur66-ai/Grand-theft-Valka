using System;
using UnityEngine;

namespace PragueDrive
{
    public sealed partial class PragueGame
    {
        const string HillBestKey = "PragueDrive.HillRun.AndelKesnerka.v1";
        const string HillPaceKey = "PragueDrive.HillRun.AndelKesnerka.Pace.v1";
        const string ParkingBestPrefix = "PragueDrive.Parking.v1.";
        bool challengeStorage;
        internal DriveChallenges Challenges { get; private set; }

        void InitChallenges(string route)
        {
            Challenges = new DriveChallenges(route);
            Challenges.Register(Places);
#if UNITY_STANDALONE && !UNITY_EDITOR && !UNITY_INCLUDE_TESTS
            if (Application.isBatchMode || Array.IndexOf(Environment.GetCommandLineArgs(), "--prague-smoke") >= 0)
                return;
            try
            {
                Challenges.Hill.ImportBest(PlayerPrefs.GetString(HillBestKey));
                Challenges.Pace.Import(PlayerPrefs.GetString(HillPaceKey), Challenges.Hill);
                foreach (var place in ParkingPlaces.All)
                    Challenges.RestoreParking(place.Id, PlayerPrefs.GetInt(ParkingBestPrefix + place.Id));
                challengeStorage = true;
            }
            catch (PlayerPrefsException)
            {
                Debug.LogWarning("Challenge records are available for this session.");
            }
#endif
        }

        void ScoreChallenges(float seconds)
        {
            if (!Challenges.Step(Car, seconds, OnFoot) || !challengeStorage) return;
            try
            {
                if (Challenges.HillSelected)
                {
                    PlayerPrefs.SetString(HillBestKey, Challenges.Hill.ExportBest());
                    PlayerPrefs.SetString(HillPaceKey, Challenges.Pace.Export());
                }
                else
                {
                    var park = Challenges.Parking;
                    PlayerPrefs.SetInt(ParkingBestPrefix + park.Place.Id, (int)park.Best);
                }
                PlayerPrefs.Save();
            }
            catch (PlayerPrefsException)
            {
                challengeStorage = false;
                Show("Personal best kept for this session");
            }
        }

        internal void ClearDestination()
        {
            CancelWalkBack();
            Pin.Clear();
            Challenges?.Select(null);
        }

        // A vehicle switch invalidates the current attempt without moving the pin or erasing bests.
        internal void ChallengeVehicleChanged(bool isGt) => Challenges?.SetVehicle(isGt);

        void ChallengeExit()
        {
            bool running = Challenges.HillSelected && Challenges.Hill.State == HillRunState.Running;
            Challenges.Invalidate(Car, teleported: false);
            Show(running ? "Hill run ended    /    You left the GT" : "On foot    /    Shift to run    /    Drag to look");
        }

        bool AcceptChallenge()
        {
            if (Challenges.HillSelected && !Challenges.HillDriving)
            {
                if (!Challenges.Available)
                    Show("Switch to the Vltava GT to arm the run");
                else
                {
                    var refusal = Challenges.Arm(Car, OnFoot);
                    if (refusal != HillRunRefusal.None)
                        Show(refusal switch
                        {
                            HillRunRefusal.NotInCar => "Return to the GT to arm the run",
                            HillRunRefusal.Moving => "Stop the GT before arming",
                            _ => "Stop before the Anděl start line"
                        });
                }
                return true;
            }
            return !OnFoot && Challenges.RetryParking(Car);
        }
    }
}
