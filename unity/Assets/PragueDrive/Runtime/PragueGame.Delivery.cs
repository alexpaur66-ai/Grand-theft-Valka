using System.Collections.Generic;
using UnityEngine;

namespace PragueDrive
{
    // Odd job: deliveries. Walk to the Fotografie or café door, press
    // Backspace to take a parcel, drive it to the place the map pin shows,
    // stop inside the ring and get paid. Backspace anywhere else hands the
    // parcel back. Logic and prices live in Jobs/Delivery (design values).
    // This file starts itself and never edits PragueGame.cs.
    public sealed partial class PragueGame
    {
        /// <summary>Off-switch for the delivery odd job.</summary>
        public static bool DeliveryJobs = true;
        internal const KeyCode DeliveryKey = KeyCode.Backspace;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void BootDelivery()
        {
            if (!DeliveryJobs || ScriptedRun) return;
            new GameObject("Prague Drive deliveries").AddComponent<DeliveryRunner>();
        }

        // Waits for the game to finish loading, then follows the player.
        sealed class DeliveryRunner : MonoBehaviour
        {
            PragueGame game;
            DeliveryJob job;
            List<DistrictDirectory.Spot> pickups;
            List<DistrictDirectory.Spot> candidates;
            DrivePin scratchPin;
            readonly Dictionary<string, List<DistrictDirectory.Spot>> drops = new Dictionary<string, List<DistrictDirectory.Spot>>();
            int hinted = -1;
            GUIStyle style;

            void Update()
            {
                if (!DeliveryJobs) return;
                if (!game)
                {
                    game = FindFirstObjectByType<PragueGame>();
                    return;
                }
                if (job == null && !TryBuild()) return;
                if (game.State != Mode.Driving || game.lostFocus || game.pausedFromTitle ||
                    game.Indoors || game.OnTram || game.InTransit) return;

                float x = game.PlayerX, z = game.PlayerZ;
                float speed = game.OnFoot ? 0 : game.Car.Speed;
                int pay = job.Step(Time.deltaTime, x, z, speed);
                if (pay > 0)
                {
                    Say(job.LastBonus > 0
                        ? $"Delivered to {job.LastDrop}    +{pay} Kč  (quick, +{job.LastBonus})"
                        : $"Delivered to {job.LastDrop}    +{pay} Kč");
                    if (game.Pin.Active && game.Pin.Name == job.LastDrop) game.Pin.Clear();
                    return;
                }

                int near = game.OnFoot ? DeliveryJob.PickupAt(pickups, x, z) : -1;
                if (near != hinted)
                {
                    hinted = near;
                    if (near >= 0 && job.State == DeliveryJob.Mode.Idle)
                        Say("Backspace    Take a parcel from " + pickups[near].Name.Substring(pickups[near].Name.IndexOf('·') + 2));
                }
                if (!Pressed(DeliveryKey)) return;
                if (job.State == DeliveryJob.Mode.Carrying)
                {
                    if (job.HandBack())
                    {
                        if (game.Pin.Active && game.Pin.Name == job.Current.Drop.Name) game.Pin.Clear();
                        Say("Parcel handed back");
                    }
                    return;
                }
                if (!job.TryTake(pickups, x, z, DropsFor)) return;
                var p = job.Current;
                game.Pin.Set(p.Drop.X, p.Drop.Z, p.Drop.Name, false);
                game.UpdatePin();
                Say($"Parcel for {p.Drop.Name}    {p.Fare} Kč, +{p.Bonus} Kč within {Mathf.CeilToInt(p.Par / 10f) * 10} s");
            }

            IReadOnlyList<DistrictDirectory.Spot> DropsFor(DistrictDirectory.Spot pickup)
                => drops.TryGetValue(pickup.Name, out var list) ? list : new List<DistrictDirectory.Spot>();

            bool TryBuild()
            {
                if (game.State != Mode.Driving || game.Places == null || game.Map == null || game.ground == null ||
                    game.flats == null) return false;
                pickups = DeliveryBoard.Pickups(game.Places.Entrances);
                if (pickups.Count == 0) return false;
                var streets = Resources.Load<TextAsset>("Names/Streets");
                var places = Resources.Load<TextAsset>("Names/Places");
                if (!streets || !places)
                {
                    DeliveryJobs = false;
                    return false;
                }
                // A scratch directory and pin: the map screen's own are never touched.
                var scratch = new DistrictDirectory(game.Map, streets.text, places.text);
                candidates = DeliveryBoard.Candidates(scratch, game.Places.Entrances);
                scratchPin = new DrivePin(game.Map, game.ground);
                foreach (var shop in pickups)
                {
                    DistrictDirectory.Spot from = shop;
                    foreach (var e in game.Places.Entrances)
                        if (e.Door.Name == shop.Name) from = e.Road;
                    drops[shop.Name] = DeliveryBoard.Drops(candidates, shop, c => DeliveryBoard.Reachable(scratchPin, from, c));
                }
                job = new DeliveryJob((kc, why) => Wallet.Session.Earn(kc, why));
                return true;
            }

            void Say(string text) => game.Show(text);

            void OnGUI()
            {
                if (job == null || job.State != DeliveryJob.Mode.Carrying || game.HideHud || game.State != Mode.Driving) return;
                var p = job.Current;
                float left = p.Par - job.Elapsed;
                string clock = left > 0 ? $"{Mathf.CeilToInt(left)} s for the bonus" : "no bonus, no rush";
                float metres = DeliveryBoard.Dist(game.PlayerX, game.PlayerZ, p.Drop.X, p.Drop.Z);
                style ??= new GUIStyle(GUI.skin.label) { alignment = TextAnchor.UpperLeft, fontStyle = FontStyle.Bold };
                style.fontSize = Mathf.Max(12, Screen.height / 60);
                string line = $"Parcel → {p.Drop.Name}   {metres:F0} m   {clock}";
                var rect = new Rect(Screen.width * .02f, Screen.height * .02f, Screen.width * .6f, style.fontSize * 1.8f);
                style.normal.textColor = Color.black;
                GUI.Label(new Rect(rect.x + 1.5f, rect.y + 1.5f, rect.width, rect.height), line, style);
                style.normal.textColor = Color.white;
                GUI.Label(rect, line, style);
            }
        }
    }
}
