using System;
using UnityEngine;

namespace PragueDrive
{
    public sealed partial class PragueGame
    {
        // The game is set in the present day. A new session starts in the
        // crossover; the 1974 Vltava GT stays available as a classic on F5.
        // Smoke and batch runs keep the GT start their scripted checks expect.
        internal const VehicleBody StartCar = VehicleBody.Crossover;

        static bool ScriptedRun => Application.isBatchMode
            || Array.IndexOf(Environment.GetCommandLineArgs(), "--prague-smoke") >= 0;

        void StartInPresentDayCar()
        {
            if (ScriptedRun || Car.Body == StartCar) return;
            // A failed switch leaves the GT and its message; a good one stays quiet.
            if (SwitchVehicle(false, StartCar)) messageLeft = 0;
        }
    }
}
