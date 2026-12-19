using System;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace PragueDrive
{
    // Taxi odd job bridge. The job itself lives in Jobs/Taxi; this file only
    // starts it and gives it the few private members of the game it needs, so
    // PragueGame.cs stays untouched. The taxi starts itself after the scene
    // loads, skips smoke and batch runs, and has an off switch
    // (TaxiDuty.Enabled).
    public sealed partial class PragueGame
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void StartTaxi()
        {
            if (SceneManager.GetActiveScene().name != "Prague" || Application.isBatchMode) return;
            if (Array.IndexOf(Environment.GetCommandLineArgs(), "--prague-smoke") >= 0) return;
            if (!FindFirstObjectByType<TaxiDuty>()) new GameObject("Taxi fares").AddComponent<TaxiDuty>();
        }

        // Live driving in a car, on the street, with every system built.
        internal bool TaxiReady => State == Mode.Driving && !OnFoot && !OnTram && !Indoors &&
                                   Map != null && Places != null && ground != null && flats != null;
        internal bool TaxiVisible => State != Mode.Loading && State != Mode.Error && State != Mode.Replay;
        internal DistrictGround TaxiGround => ground;
        internal void TaxiSay(string text) => Show(text);
        internal void TaxiPay(int crowns) => Wallet.Session.Earn(crowns, "Taxi fare");

        internal bool TaxiPin(float x, float z, string name)
        {
            if (!Pin.Set(x, z, name, true)) return false;
            UpdatePin();
            return true;
        }

        internal void TaxiClearPin(string name)
        {
            if (Pin.Active && Pin.Name == name) Pin.Clear();
        }
    }
}
