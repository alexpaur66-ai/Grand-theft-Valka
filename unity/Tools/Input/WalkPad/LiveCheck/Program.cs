using System;
using System.Linq;
using System.Numerics;
using PragueDrive;
using UnityEngine;
using static PragueDrive.PadButtons;
using static PragueDrive.PragueGame;
using Key = UnityEngine.KeyCode;

static class Program
{
    static int Main(string[] args)
    {
        try
        {
            ParkingSessions.Check(args[0]);
            new RoundTrip(ParkingSessions.RestoreAtAndel(args[0])).Play();
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine($"FAIL LiveCheck: {error.Message}");
            return 1;
        }
    }

    sealed class RoundTrip
    {
        readonly PragueGame game;
        Vector2 Position => new(game.walk.X, game.walk.Z);
        (float X, float Z, float Yaw) CarPose => (game.Car.X, game.Car.Z, game.Car.Yaw);

        internal RoundTrip(PragueGame game) => this.game = game;

        internal void Play()
        {
            var parked = CarPose;
            Idle(3 * Hz);
            ControllerReplay();
            Tap(View);
            game.Require(game.State == Mode.Photo && !game.OnFoot, "View did not open the car orbit");
            PhotoAim(false);
            Tap(B);
            double beforeExit = game.ReplayNewest;
            game.Tick(DPadDown, ly: short.MaxValue);
            game.Require(game.OnFoot, "D-pad Down did not leave the stopped GT after replay");
            game.RequireFreshHistory(beforeExit, 0);
            var door = Position;
            for (int i = 0; i < 45; i++) game.Tick(ly: short.MaxValue);
            game.Require(Position == door, "The stick held across the car exit moved the walker");
            game.Tick();
            Tap(LeftShoulder);
            game.Require(game.State == Mode.Driving, "LB opened replay on foot");
            game.RequireFreshHistory(beforeExit, 0);
            Tap(A | X); // The fixture throws if either driving command is reached.

            KeyboardAndPhoto();
            game.Tick(Menu | Y);
            game.Tick(Y);
            game.Require(game.State == Mode.Map && game.ReturnWalk == null,
                "Held Y reached walk-back when Menu opened the map");
            game.Tick();
            game.Tick(keys: new[] { Key.Tab });
            game.Tick();
            game.Tick(keys: new[] { Key.Slash });
            game.Tick();
            game.Require(game.SearchActive, "Map search did not open");
            Tap(Y);
            game.Require(game.ReturnWalk == null, "Y started walk-back during map search");
            game.Tick(keys: new[] { Key.Escape });
            game.Tick();
            Tap(Menu);
            game.Require(game.State == Mode.Driving && game.OnFoot, "Map resume left the walking context");

            WalkTo(-29.409f, -9.120f);
            WalkTo(TramVisit.Pin, stop: true);
            game.Require(TramVisit.AtStop(game.walk), "The Anděl walk missed the platform");
            game.ProbeLockerPriority = true;
            Ride(game.vehicles.Tram);
            game.Require(CarPose == parked, "The outward ride moved the parked GT");

            // Use the north crossing beyond the standing trams.
            WalkTo(51.9f, -118.7f);
            WalkTo(49.7f, -106.2f);
            WalkTo(56.8f, -103.7f);
            WalkTo(TramVisit.ReturnPin, stop: true);
            game.Require(TramVisit.AtStop(game.walk, returning: true), "The return walk missed Nádražní's opposite platform");
            Ride(game.vehicles.ReturnTram);
            game.Require(game.LockerOpens == 0, "A platform or tram action reached the locker");
            game.ProbeLockerPriority = false;
            Console.WriteLine("PASS A held across the seat fade stays suppressed and a fresh A works after neutral");

            Tap(Menu);
            Tap(Y);
            game.Require(game.ReturnWalk != null, "Map Y did not request a route to the parked GT");
            Wait(() => game.ReturnWalk?.Route.Result == FootRouteResult.Found, 3, "Walk-back did not find a door");
            var route = game.ReturnWalk.Route;
            var waypoints = Enumerable.Range(1, route.Count - 1).Select(i => route[i]).ToArray();
            Tap(Menu);
            for (int i = 0; i < waypoints.Length; i++)
                WalkTo(waypoints[i], stop: i == waypoints.Length - 1);
            game.Require(game.walk.CanEnter, "The guide missed the parked door");
            game.ProbeLockerPriority = true;
            Tap(A);
            game.Require(game.LockerOpens == 0, "A parked-car door action reached the locker");
            game.ProbeLockerPriority = false;
            game.Tick(Y);
            game.Require(!game.OnFoot && CarPose == parked, "Y did not re-enter the original parked GT");
            game.RequireFreshHistory(beforeExit, 0);
            game.Tick();
            game.RequireFreshHistory(beforeExit, 1);
            Console.WriteLine($"PASS Anděl to Nádražní and back to the parked GT at {Hz} Hz "
                + $"({Time.frameCount / (float)Hz:F1} simulation seconds, {game.Polls} injected polls)");
            VehicleSwitch();
            ResidentWeatherReplay();
            PlatformReplay();
            SceneCuts();
            DriveSaloon();
        }

        void ControllerReplay()
        {
            game.RequireCurrentCapture();
            var live = game.LiveStreet;
            var crowd = game.LiveCrowdState;
            double newest = game.ReplayNewest;
            Tap(LeftShoulder);
            game.Require(game.State == Mode.Replay && game.Replay.Length >= 2 && game.StreetShowingReplay,
                "LB did not open the recorded player and street history");
            Tap(A);
            game.RequirePresentedHistory();
            var earlier = game.ReplayStreet;
            var people = game.PresentedResidents;
            game.Require(people.Count > 8, "The replay lost the wider Anděl crowd");
            double paused = game.Replay.TapeTime;
            Idle(5);
            game.Require(game.Replay.Paused && game.Replay.TapeTime == paused && game.ReplayStreet.Equals(earlier) &&
                game.PresentedResidents == people,
                "A did not hold the actor and player replay frame");
            Tap(Y);
            game.Require(game.HighReplay && game.Replay.TapeTime == paused && game.PresentedResidents == people,
                "The high replay view changed the paused resident poses");
            Tap(Y);
            Tap(DPadRight);
            game.RequirePresentedHistory();
            var later = game.ReplayStreet;
            game.Require(game.Replay.TapeTime > paused && game.PresentedResidents.Poses != people.Poses && later.Saloon.Model == 5 &&
                later.Saloon.Travel > earlier.Saloon.Travel && later.Andel.Present && later.Return.Present &&
                later.Andel.Station > earlier.Andel.Station, "Right scrub did not move the saloon and tram history");
            Tap(DPadLeft);
            game.RequirePresentedHistory();
            game.Require(game.Replay.TapeTime <= paused && game.ReplayStreet.Saloon.Travel <= earlier.Saloon.Travel,
                "Left scrub did not return to the earlier actor states");
            Tap(LeftShoulder);
            game.Require(game.State == Mode.Driving && !game.StreetShowingReplay && !game.ReplayStreet.Andel.Present &&
                !game.ReplayStreet.Return.Present && game.LiveStreet == live && game.ReplayNewest == newest &&
                game.LiveCrowdVisible && game.LiveCrowdState == crowd && game.PresentedResidents.Count == 0,
                "Replay seek or exit left a stale view or advanced the city");
            Console.WriteLine($"PASS controller replay scrubs {people.Count} residents, the saloon and both services, then restores the city");
        }

        void ResidentWeatherReplay()
        {
            Idle(3 * Hz);
            game.Tick(keys: new[] { Key.F3 });
            Idle(7 * Hz);
            game.RequireCurrentCapture();
            int livePeople = game.LiveCrowdState;
            byte liveLook = game.DisplayedWeather, livePanels = game.PlatformScreens.Live;
            game.Tick(keys: new[] { Key.F9 });
            Tap(A);
            game.ScrubReplay(0, false);
            game.Tick();
            game.RequirePresentedHistory();
            var dry = game.PresentedResidents;
            game.Require(dry.Count > 8 && dry.Umbrellas == 0 && game.Replay.Frame.Rain < .01f &&
                game.DisplayedWeather == game.Replay.Frame.Weather && game.DisplayedWeather != liveLook,
                "The start of the weather replay reused live rain or resident accessories");

            game.ScrubReplay(game.Replay.Length, false);
            game.Tick();
            game.RequirePresentedHistory();
            var wet = game.PresentedResidents;
            game.Require(wet.Umbrellas > 0 && game.Replay.Frame.Rain > .8f && wet.Poses != dry.Poses,
                "The end of the weather replay did not show the recorded umbrellas");
            game.ScrubReplay(0, false);
            game.Tick();
            game.Require(game.PresentedResidents == dry && game.LiveCrowdState == livePeople,
                "Seeking through rain changed live dynamics or returned different resident poses");
            game.Tick(keys: new[] { Key.F9 });
            game.Require(game.LiveCrowdVisible && game.LiveCrowdState == livePeople && game.PresentedResidents.Count == 0 &&
                game.DisplayedWeather == liveLook && game.PlatformScreens == (livePanels, livePanels),
                "Replay exit left the live crowd, weather or platform screens behind");
            Console.WriteLine($"PASS keyboard replay restores live weather and both panels after backward seek from {wet.Umbrellas} umbrellas");
        }

        void PlatformReplay()
        {
            byte before = game.PlatformScreens.Live;
            Wait(() => game.PlatformScreens.Live != before, 95, "No platform screen transition during active service");
            byte live = game.PlatformScreens.Live;
            Tap(LeftShoulder);
            Tap(A);
            game.SeekReplay(game.Replay.Length - .25);
            game.Tick();
            game.RequirePresentedHistory();
            game.Require(game.Replay.Frame.Platforms == before && game.PlatformScreens == (live, before),
                "Backward seek did not restore both recorded platform screens before the change");
            game.SeekReplay(game.Replay.Length);
            game.Tick();
            game.RequirePresentedHistory();
            game.Require(game.PlatformScreens == (live, live), "Forward seek missed the newer platform state");
            game.SeekReplay(game.Replay.Length - .25);
            game.Tick();
            Tap(LeftShoulder);
            game.Require(game.PlatformScreens == (live, live), "Closing the older frame did not restore live platform screens");
            Console.WriteLine($"PASS both platform screens seek across a live service transition ({before:X2} → {live:X2})");
        }

        void PhotoAim(bool walking)
        {
            foreach (short axis in new short[] { 20000, -20000 })
            {
                game.Tick(rx: axis, ry: axis);
                var controls = game.photo.Controls;
                game.Require(axis * controls.MouseY > 0, "Stick up must look up in both photo views");
                game.Require(axis * controls.MouseX * (walking ? -1 : 1) > 0, "Photo yaw reversed");
            }
            game.Tick();
            game.Require(game.photo.Controls.MouseX == 0 && game.photo.Controls.MouseY == 0,
                "Camera kept moving with a neutral stick");
        }

        void KeyboardAndPhoto()
        {
            Wait(() => MathF.Abs(YawDelta(60)) < .05f, 3, "Right stick could not turn the walker",
                () => game.Tick(rx: LookStick(YawDelta(60))));
            float walked = game.walk.Distance;
            for (int i = 0; i < 20; i++) game.Tick(keys: new[] { Key.UpArrow });
            game.Require(game.walk.Distance > walked + .2f, "Up arrow failed with the pad connected");
            Idle();
            var forward = Position;
            for (int i = 0; i < 20; i++) game.Tick(ly: short.MaxValue, keys: new[] { Key.DownArrow });
            var heading = new Vector2(MathF.Sin(MathF.PI / 3), .5f);
            game.Require(Vector2.Dot(Position - forward, heading) < -.1f, "Down arrow lost priority to the stick");
            Idle();
            var still = Position;
            for (int i = 0; i < 20; i++) game.Tick(ly: short.MaxValue, keys: new[] { Key.W, Key.S });
            game.Require(Position == still, "Opposing W/S allowed the stick to move the walker");

            game.Tick(View, keys: new[] { Key.W });
            game.Tick(keys: new[] { Key.W });
            game.Require(game.State == Mode.Photo, "View did not enter photo mode");
            PhotoAim(true);
            game.Tick(RightShoulder, ly: 18000, rx: 20000, ry: 10000, keys: new[] { Key.Q });
            var photo = game.photo.Controls;
            game.Require(photo.MouseX != 0 && photo.MouseY != 0 && photo.FocalChange > 0 && photo.RollChange == 0,
                "Photo aim, zoom or combined roll missed the lens");
            Tap(A);
            game.Require(game.photo.Notice == "Saving requires a desktop build", "A missed the photo shutter guard");
            game.Tick(LeftShoulder);
            game.Require(game.State == Mode.Photo && game.photo.Controls.RollChange < 0, "LB missed photo roll");
            game.Tick(B, keys: new[] { Key.W });
            game.Require(game.State == Mode.Driving, "B did not leave photo mode");
            still = Position;
            for (int i = 0; i < 15; i++) game.Tick(keys: new[] { Key.W });
            game.Require(Position == still, "Held W moved the walker after leaving photo mode");
            for (int i = 0; i < 12; i++) game.Tick(keys: new[] { Key.W, Key.UpArrow });
            game.Require(Vector2.Distance(Position, still) > .05f, "The lens release guard suppressed the Up arrow");
            Idle();
            still = Position;
            game.Connected = false;
            for (int i = 0; i < 15; i++) game.Tick(keys: new[] { Key.S });
            game.Require(Vector2.Dot(Position - still, heading) < -.05f, "Keyboard fallback failed after disconnect");
            game.Connected = true;
            for (int i = 0; i < 20; i++) game.Tick(View);
            game.Require(game.State == Mode.Driving && !game.PadReady, "Held View escaped the reconnect guard");
            Idle();
            game.Require(game.PadReady, "The pad did not reconnect at neutral");
            Console.WriteLine("PASS replay context, mixed keyboard and stick, lens release guard and disconnect");
        }

        void Ride(StreetTram tram)
        {
            Tap(A);
            Wait(() => game.OnTram || (!game.TransferBusy && tram.SafeBoarding), 20, "Tram doors did not open");
            if (!game.OnTram) Tap(A);
            Wait(() => game.OnTram && !game.TransferBusy, 3, "A did not board");
            game.Require(game.vehicles.PassengerTram == tram && game.SeatView == "Right window", "A boarded the wrong coach");
            Tap(Y);
            game.Require(game.OnTram, "Y left the onboard context");
            Wait(() => tram.RideFraction > .12f, 24, "The coach did not leave the platform");
            Tap(RightShoulder);
            Wait(() => !game.TransferBusy, 2, "RB did not complete the seat change");
            game.Require(game.SeatView == "Left window", "RB did not change the view");
            if (!tram.IsReturn)
            {
                game.Tick();
                Tap(RightShoulder);
                Wait(() => !game.TransferBusy, 2, "RB did not finish the second seat change", () => game.Tick(A));
                game.Tick(A);
                game.Require(!game.StopRequested, "A held across the seat fade requested a stop");
                game.Tick();
            }
            // The return ride samples neutral during the fade and presses A
            // on the first active frame. The outward ride first releases A.
            Tap(A);
            game.Require(game.StopRequested, "Fresh A after the seat fade missed the stop request");
            Tap(View);
            game.Require(game.State == Mode.Photo, "View did not open tram photo mode");
            var station = tram.Station;
            Idle();
            game.Require(tram.Station == station && game.vehicles.PassengerTram == tram, "The coach advanced in photo mode");
            Tap(Menu);
            game.Require(game.State == Mode.Map && tram.Station == station, "Menu did not pause from the tram photo");
            Tap(Y);
            game.Require(game.ReturnWalk == null && game.OnTram, "Map Y exposed walk-back while onboard");
            Tap(Menu);
            Wait(() => tram.StopType == TramStop.FarEnd && tram.SafeAlighting, 50, "The coach did not reach a safe terminus dwell");
            Tap(A);
            Wait(() => !game.OnTram && !game.TransferBusy, 3, "A did not finish stepping off");
            game.Require(game.OnFoot && game.vehicles.PassengerTram == null, "The passenger did not return to the pavement");
            game.Tick(); // Let the new walking context see centred sticks.
            string destination = tram.IsReturn ? TramVisit.ReturnDestination : TramVisit.Destination;
            Console.WriteLine($"PASS controller ride to {destination}");
        }

        void VehicleSwitch()
        {
            var parked = CarPose;
            int cameraChanges = game.DriveCameraChanges;
            Idle(2 * Hz);
            double beforePaint = game.ReplayNewest;
            game.Tick(keys: new[] { Key.Z });
            game.RequireFreshHistory(beforePaint, 1);
            Tap(LeftShoulder);
            game.Require(game.State == Mode.Driving && !game.StreetShowingReplay,
                "LB reopened a stale replay immediately after the paint change");
            Idle(2 * Hz);
            double beforeSwitch = game.ReplayNewest;
            game.Tick(Y, keys: new[] { Key.F5 });
            game.Require(game.Car.IsCrossover && CarPose == parked, "F5 did not switch to the parked crossover");
            game.RequireFreshHistory(beforeSwitch, 0);
            game.Tick(Y | DPadDown | View);
            game.Require(game.State == Mode.Driving && !game.OnFoot && game.DriveCameraChanges == cameraChanges,
                "A held button leaked into the crossover after switching");
            game.RequireFreshHistory(beforeSwitch, 1);
            game.Tick();
            Tap(Y);
            game.Require(game.DriveCameraChanges == cameraChanges + 1, "The crossover lost fresh inputs after neutral");
            Console.WriteLine("PASS paint and vehicle changes discard both histories and preserve the input guard");
        }

        void DriveSaloon()
        {
            Idle(2 * Hz);
            var parked = CarPose;
            double end = game.ReplayNewest;
            int changes = game.DriveCameraChanges;
            game.Tick(Y, keys: new[] { Key.F5, Key.W });
            game.Require(game.Car.IsSaloon && CarPose == parked && !game.OnFoot,
                "F5 did not select the stopped saloon");
            game.RequireFreshHistory(end, 0);
            for (int i = 0; i < Hz; ++i) game.Tick(Y | DPadDown, keys: new[] { Key.W });
            game.Require(!game.OnFoot && CarPose == parked && changes == game.DriveCameraChanges,
                "A held pedal or camera control reached the saloon");
            game.Tick();
            double beforePaint = game.ReplayNewest;
            game.Tick(keys: new[] { Key.Z });
            game.RequireFreshHistory(beforePaint, 1);
            game.Tick();
            Tap(DPadDown);
            game.Require(game.OnFoot && game.CanEnter && game.walk.TryGetGtDoor(out bool right, out _, out _) && !right,
                "Saloon exit did not reach its fitted driver door");
            Tap(Y);
            game.Require(!game.OnFoot && CarPose == parked && game.Car.IsSaloon, "Re-entry moved the parked saloon");
            for (int i = 0; i < 2 * Hz; ++i) game.Tick(keys: new[] { Key.W });
            game.Require(game.Car.Kph > 5 && CarPose != parked, "Fresh throttle did not drive the saloon");
            game.Tick(keys: new[] { Key.F5 });
            game.Require(game.Car.IsSaloon, "F5 changed cars during a drive");
            var stoppedAt = CarPose;
            Tap(Menu);
            Idle();
            game.Require(game.State == Mode.Map && CarPose == stoppedAt, "Map pause moved the saloon");
            Tap(Menu);
            Wait(() => game.Car.BodySpeed <= .01f, 8, "The saloon failed to stop",
                () => game.Tick(keys: new[] { Key.Space }));
            game.Tick();
            double beforeBack = game.ReplayNewest;
            var final = CarPose;
            game.Tick(keys: new[] { Key.F5 });
            game.Require(game.Car.Body == VehicleBody.Gt && CarPose == final, "F5 did not close the three-car cycle");
            game.RequireFreshHistory(beforeBack, 0);
            Console.WriteLine("PASS saloon paint, driver door, held inputs, throttle, moving refusal, pause and return to the GT");
        }

        void SceneCuts()
        {
            Idle(2 * Hz);
            game.RequireResetCut(Key.Alpha3);
            Idle(30);
            game.RequireResetCut(Key.X);
            Console.WriteLine("PASS travel and recovery record same-time cuts with both sides and no stale actor frames");
        }

        void Tap(PadButtons buttons)
        {
            game.Tick(buttons);
            game.Tick();
        }

        void Idle(int frames = 35)
        {
            for (int i = 0; i < frames; i++) game.Tick();
        }

        void Wait(Func<bool> ready, int seconds, string label, Action tick = null)
        {
            for (int i = 0; i < seconds * Hz && !ready(); i++)
                if (tick == null) game.Tick(); else tick();
            game.Require(ready(), label);
        }

        float YawDelta(float target) => MathF.IEEERemainder(target - game.walk.Yaw, 360);

        // Invert the stick dead zone and look curve to steer a fixed-clock walk.
        static short LookStick(float degrees)
        {
            if (MathF.Abs(degrees) < .02f) return 0;
            float response = MathF.Min(1, MathF.Abs(degrees) * Hz / WalkPad.LookYawRate);
            float travel = WalkPad.StickDeadZone + (1 - WalkPad.StickDeadZone) * MathF.Sqrt(response);
            return (short)(MathF.Sign(degrees) * travel * short.MaxValue);
        }

        void WalkTo(float x, float z) => WalkTo(new Vector2(x, z));

        void WalkTo(Vector2 target, bool stop = false)
        {
            for (int i = 0; i < 70 * Hz; i++)
            {
                var delta = target - Position;
                float distance = delta.Length();
                if (distance < .14f)
                {
                    if (stop) Idle(15);
                    return;
                }

                float turn = YawDelta(MathF.Atan2(delta.X, delta.Y) * 180 / MathF.PI);
                float pace = MathF.Min(1, distance * 2.4f);
                float travel = WalkPad.StickDeadZone + (1 - WalkPad.StickDeadZone) * pace;
                short move = MathF.Abs(turn) > 28 ? (short)0 : (short)(travel * short.MaxValue);
                game.Tick(ly: move, rx: LookStick(turn));
            }
            game.Require(false, $"Walking input could not reach {target}");
        }
    }
}
