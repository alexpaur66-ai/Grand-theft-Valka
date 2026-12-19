using System;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace PragueDrive
{
    // Packet N6: shared e-scooters. Walk up to one, press E to unlock it
    // (paid from the session wallet), ride on roads and pavements at up to
    // 20 km/h, press E to step off and leave it anywhere. A car that hits
    // the rider, or a crash into a wall at speed, throws the rider off: a
    // short topple of the view, then back on foot beside the scooter. No
    // police. See Checks/Scooter/README.md.
    //
    // PragueGame.cs is not edited. While riding, the player stays "on foot"
    // for the rest of the game: after PragueGame.Update has run, this moves
    // the walker to the scooter and places the camera, so traffic, the
    // crowd, signals, the guide and the minimap all follow the rider. If the
    // game takes the player elsewhere (car, flat, tram, bench, travel), the
    // scooter is left standing where it was.
    public sealed partial class PragueGame
    {
        /// <summary>Off-switch for the shared scooters. Default on.</summary>
        public static bool SharedScooters = true;

        const float ScooterDeck = .14f, ScooterEye = 1.65f, ScooterFallSeconds = 2.2f;
        ScooterFleet scooterFleet;
        ScooterView scooterView;
        bool scooterBroken;
        // Seconds since the rider came off, or -1.
        float scooterFall = -1;
        Vector3 scooterFallEye, scooterRideEye;
        float scooterFallYaw, scooterFallSide, scooterEyeY, scooterLean, scooterLookYaw, scooterLookPitch;
        Vector2 scooterSet;
        Vector3 scooterMouse;
        bool scooterDrag;
        ScooterEvent scooterLastEvent;
        internal string ScooterHint { get; private set; } = "";
        internal bool ScooterRiding => scooterFleet?.Ridden != null;
        internal string ScooterStatus => scooterFleet?.Ridden == null || scooterFleet.Fare == null ? "" :
            Mathf.RoundToInt(Mathf.Abs(scooterFleet.Model.Speed) * 3.6f) + " km/h    ·    " +
            scooterFleet.Fare.Minutes + " min    ·    " + Wallet.Format(scooterFleet.Fare.Total);

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void BootScooters()
        {
            if (!SharedScooters || SceneManager.GetActiveScene().name != "Prague" || Application.isBatchMode) return;
            if (Array.IndexOf(Environment.GetCommandLineArgs(), "--prague-smoke") >= 0) return;
            if (!FindFirstObjectByType<ScooterRunner>()) new GameObject("Shared scooters").AddComponent<ScooterRunner>();
        }

        // Nothing else in the game wants E here.
        bool ScooterFree => State == Mode.Driving && OnFoot && !InTransit && !Indoors && !seats.Active &&
                            !CanEnter && Interaction.Length == 0 && TakeParkedHint.Length == 0 && KioskHint.Length == 0 &&
                            Notice.Length == 0;

        Wallet ScooterWallet => flats?.Wallet ?? Wallet.Session;

        internal void StepScooter(float dt)
        {
            ScooterHint = "";
            if (!SharedScooters || scooterBroken || Progress < Steps || ground == null || walk == null ||
                vehicles == null || !lens) return;
            try
            {
                if (scooterFleet == null)
                {
                    scooterFleet = new ScooterFleet(ground.Sample, ground.Obstacles, vehicles.Boxes, ScooterDocks.All);
                    scooterView = new ScooterView(transform, Resources.Load<Shader>("Shaders/PragueSurface"), scooterFleet);
                }
                if (scooterFall >= 0) StepScooterFall(dt);
                else if (scooterFleet.Ridden != null) StepScooterRide(dt);
                else OfferScooter();
                scooterView.Sync(scooterFleet, scooterLean, scooterEyeY - ScooterEye - ScooterDeck);
            }
            catch (Exception error)
            {
                // A fault here must never stop the game. Leave the player on
                // foot where they are and switch the feature off.
                scooterBroken = true;
                scooterFall = -1;
                Debug.LogException(error);
            }
        }

        void OfferScooter()
        {
            if (!ScooterFree) return;
            var near = scooterFleet.Nearest(walk.X, walk.Z);
            if (near == null) return;
            if (Pressed(KeyCode.E))
            {
                Show(scooterFleet.Unlock(near, ScooterWallet));
                if (scooterFleet.Ridden == null) return;
                CancelWalkBack();
                CloseGt();
                scooterLookYaw = scooterLookPitch = scooterLean = 0;
                scooterDrag = false;
                scooterLastEvent = ScooterEvent.None;
                scooterEyeY = scooterFleet.Model.GroundY + ScooterDeck + ScooterEye;
                PlaceRider(0);
                return;
            }
            ScooterHint = (near.Lying ? "E    Stand up the scooter and ride" : "E    Unlock the scooter") +
                          "    /    " + ScooterFare.Price + "  (wallet " + ScooterWallet.Text + ")";
        }

        void StepScooterRide(float dt)
        {
            // Photo mode, the map and replays pause the ride and its clock.
            if (State == Mode.Photo || State == Mode.Map || State == Mode.Replay) return;
            // The game took the player somewhere else, or moved them (travel,
            // recovery): leave the scooter standing where it is.
            bool moved = OnFoot && (new Vector2(walk.X, walk.Z) - scooterSet).sqrMagnitude > 2.5f * 2.5f;
            if (State != Mode.Driving || !OnFoot || Indoors || InTransit || seats.Active || moved)
            {
                var left = scooterFleet.Park(ScooterWallet);
                Show("Scooter left    /    " + left.Text);
                return;
            }
            float throttle = Held(KeyCode.W) || Held(KeyCode.UpArrow) ? 1 : 0;
            float brake = Held(KeyCode.S) || Held(KeyCode.DownArrow) ? 1 : 0;
            float steer = (Held(KeyCode.D) || Held(KeyCode.RightArrow) ? 1 : 0) -
                          (Held(KeyCode.A) || Held(KeyCode.LeftArrow) ? 1 : 0);
            var happened = scooterFleet.Step(dt, throttle, brake, steer, ScooterWallet, out bool broke);
            if (happened == ScooterEvent.KnockedOff || happened == ScooterEvent.Crashed)
            {
                ThrowRider(happened);
                return;
            }
            if (broke)
            {
                StepOff("Wallet empty, ride ended");
                return;
            }
            if (happened == ScooterEvent.Blocked && scooterLastEvent != ScooterEvent.Blocked && Notice.Length == 0)
                Show("Too high for the scooter    /    Ride at a kerb with speed, or find a lowered one");
            scooterLastEvent = happened;
            if (Pressed(KeyCode.E) && Interaction.Length == 0 && TakeParkedHint.Length == 0 && KioskHint.Length == 0)
            {
                if (Mathf.Abs(scooterFleet.Model.Speed) > ScooterFleet.StepOffSpeed)
                    Show("Slow down to step off    /    S brakes");
                else
                {
                    StepOff("Scooter parked");
                    return;
                }
            }
            PlaceRider(dt);
        }

        // Leave the scooter standing and put the walker down beside it.
        void StepOff(string why)
        {
            var model = scooterFleet.Model;
            var scooter = scooterFleet.Ridden;
            var trip = scooterFleet.Park(ScooterWallet);
            var feet = scooterFleet.StandBeside(scooter, (x, z) => model.Free(x, z, .3f));
            walk.Arrive(Car, new System.Numerics.Vector2(feet.x, feet.z), model.Yaw);
            Show(why + "    /    " + trip.Text);
        }

        // Keep the walker on the scooter and put the eye above the deck. The
        // rider stands on the rear of the deck and leans into turns.
        void PlaceRider(float dt)
        {
            var m = scooterFleet.Model;
            walk.Arrive(Car, new System.Numerics.Vector2(m.X, m.Z), m.Yaw);
            scooterSet = new Vector2(m.X, m.Z);
            float target = m.GroundY + ScooterDeck + ScooterEye;
            scooterEyeY = dt > 0 ? Mathf.Lerp(scooterEyeY, target, 1 - Mathf.Exp(-16 * dt)) : target;
            if (Mathf.Abs(scooterEyeY - target) > .5f) scooterEyeY = target;
            float lean = Mathf.Clamp(-m.YawRate * Mathf.Abs(m.Speed) * .05f, -12, 12);
            scooterLean = dt > 0 ? Mathf.Lerp(scooterLean, lean, 1 - Mathf.Exp(-6 * dt)) : lean;
            LookAround(dt);
            float r = m.Yaw * Mathf.Deg2Rad;
            var eye = new Vector3(m.X - Mathf.Sin(r) * .12f, scooterEyeY, m.Z - Mathf.Cos(r) * .12f);
            scooterRideEye = eye;
            lens.transform.SetPositionAndRotation(eye,
                Quaternion.Euler(4 + scooterLookPitch, m.Yaw + scooterLookYaw, scooterLean));
            lens.fieldOfView = 67 + 5 * Mathf.Clamp01(Mathf.Abs(m.Speed) / ScooterModel.TopSpeed);
        }

        // Drag with a mouse button to look around; the view settles forward again.
        void LookAround(float dt)
        {
            bool drag = Input.GetMouseButton(0) || Input.GetMouseButton(1);
            var pointer = Input.mousePosition;
            if (drag && scooterDrag)
            {
                float scale = 255f / Mathf.Max(Screen.width, 320);
                scooterLookYaw = Mathf.Clamp(scooterLookYaw + (pointer.x - scooterMouse.x) * scale, -100, 100);
                scooterLookPitch = Mathf.Clamp(scooterLookPitch - (pointer.y - scooterMouse.y) * scale, -50, 60);
            }
            else if (dt > 0)
            {
                float settle = 1 - Mathf.Exp(-2.5f * dt);
                scooterLookYaw = Mathf.Lerp(scooterLookYaw, 0, settle);
                scooterLookPitch = Mathf.Lerp(scooterLookPitch, 0, settle);
            }
            scooterMouse = pointer;
            scooterDrag = drag;
        }

        void ThrowRider(ScooterEvent why)
        {
            var model = scooterFleet.Model;
            float impact = model.Impact;
            var scooter = scooterFleet.Ridden;
            var trip = scooterFleet.Fall(ScooterWallet);
            scooterFall = 0;
            scooterFallEye = scooterRideEye;
            scooterFallYaw = model.Yaw + scooterLookYaw;
            scooterFallSide = scooterLean >= 0 ? 1 : -1;
            scooterLean = 0;
            var feet = scooterFleet.StandBeside(scooter, (x, z) => model.Free(x, z, .3f));
            scooterSet = new Vector2(feet.x, feet.z);
            walk.Arrive(Car, new System.Numerics.Vector2(feet.x, feet.z), model.Yaw);
            Show((why == ScooterEvent.KnockedOff ? "Knocked off by a car" : "Thrown off the scooter") +
                 "    /    " + Mathf.RoundToInt(impact * 3.6f) + " km/h    /    " + trip.Text);
        }

        // A short topple of the view to the ground, a moment there, then the
        // walker stands up beside the scooter. The W2 ragdoll drives crowd
        // residents' rigs; the first-person player has no drawn body to fall.
        void StepScooterFall(float dt)
        {
            if (State == Mode.Photo || State == Mode.Map || State == Mode.Replay) return;
            bool moved = OnFoot && (new Vector2(walk.X, walk.Z) - scooterSet).sqrMagnitude > 2.5f * 2.5f;
            if (State != Mode.Driving || !OnFoot || Indoors || InTransit || seats.Active || moved)
            {
                scooterFall = -1;
                return;
            }
            scooterFall += dt;
            // Hold the walker where they fell until they get up.
            walk.Arrive(Car, new System.Numerics.Vector2(scooterSet.x, scooterSet.y), scooterFallYaw);
            if (scooterFall >= ScooterFallSeconds)
            {
                scooterFall = -1;
                return; // PragueGame's own walking view takes over next frame
            }
            float t = Mathf.Clamp01(scooterFall / .45f);
            float drop = t * t * (3 - 2 * t);
            float rise = Mathf.Clamp01((scooterFall - (ScooterFallSeconds - .6f)) / .6f);
            float down = drop * (1 - rise * rise * (3 - 2 * rise));
            float groundY = ground.Sample(scooterSet.x, scooterSet.y).Height;
            var standing = new Vector3(scooterSet.x, walk.EyeY, scooterSet.y);
            var lying = new Vector3(scooterSet.x, groundY + .32f, scooterSet.y);
            var eye = Vector3.Lerp(Vector3.Lerp(scooterFallEye, standing, rise), lying, down);
            lens.transform.SetPositionAndRotation(eye,
                Quaternion.Euler(Mathf.Lerp(0, 24, down), scooterFallYaw, scooterFallSide * Mathf.Lerp(0, 74, down)));
            lens.fieldOfView = 67;
        }

        internal void DisposeScooters()
        {
            scooterView?.Dispose();
            scooterView = null;
        }
    }
}
