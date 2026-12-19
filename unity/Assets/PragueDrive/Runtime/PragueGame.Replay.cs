using PragueDrive.LookBack;
using UnityEngine;

namespace PragueDrive
{
    public sealed partial class PragueGame
    {
        readonly LookBackTape replayTape = new();
        StreetMotionTape streetTape;
        StreetCarPose[] replayCars;
        StreetTramPose[] replayTrams;
        LookBackPlayer replay;
        (Vector3 position, Quaternion rotation, float fieldOfView) liveLens;
        PragueAtmosphere.Look liveLook;
        ulong liveSignals;
        bool highReplay, replayScrubHeld;

        internal LookBackPlayer Replay => replay;
        internal bool HighReplay => highReplay;
        internal bool ReplayPad => useController && controller.Status == XboxInputStatus.Connected;

        void ClearReplay()
        {
            replayTape.Clear();
            streetTape?.Clear();
            crowd?.ClearReplay();
        }

        void RecordReplayReset()
        {
            if (replayTape.Count == 0) return;
            replayTape.MarkCut();
            RecordReplay(0);
        }

        void RecordReplay(float seconds)
        {
            int segment = replayTape.Segment;
            if (Car.RestoredSafePose) replayTape.MarkCut();
            var flags = LookBackLamps.None;
            if (Lights) flags |= LookBackLamps.Headlights;
            if (LeftBlink) flags |= LookBackLamps.Left;
            if (RightBlink) flags |= LookBackLamps.Right;
            if (Car.Braking) flags |= LookBackLamps.Brake;
            if (Car.Reversing) flags |= LookBackLamps.Reverse;
            bool recorded = replayTape.Record(seconds, new LookBackFrame {
                Pose = Ride, Speed = Car.Speed, Rain = rain, Wetness = Car.Wetness,
                WorldTime = DriveTime, Weather = (byte)LightPreset, Signals = junction.Displayed,
                Platforms = platformDisplays.Live, Lamps = flags, Impact = Car.TouchedObstacle
            });
            if (!recorded) return;
            bool cut = replayTape.Segment != segment;
            crowd?.RecordReplay(replayTape.Newest, cut);
            if (vehicles == null) return;
            if (streetTape == null)
            {
                streetTape = StreetMotionCapture.Tape(vehicles, replayTape.WindowSeconds);
                replayCars = new StreetCarPose[streetTape.CarCount];
                replayTrams = new StreetTramPose[streetTape.TramCount];
            }
            StreetMotionCapture.Record(streetTape, replayTape.Newest, vehicles, cut);
        }

        bool ReplayInput(XboxDriveInput pad, bool menu)
        {
            bool toggle = Pressed(KeyCode.F9) || pad.WasPressed(XboxDriveButtons.LeftShoulder);
            bool escape = Pressed(KeyCode.Escape);
            if (State != Mode.Replay)
            {
                if (State != Mode.Driving || OnFoot || InTransit || menu || escape || !toggle) return false;
                BeginReplay();
                return true;
            }

            bool mixer = Pressed(KeyCode.F2);
            if (toggle || escape || pad.WasPressed(XboxDriveButtons.Handbrake) || menu || mixer)
            {
                EndReplay(resumeAudio: !menu && !mixer);
                if (menu || mixer) ToggleMap();
                if (mixer) dashboard.OpenMix(true);
                return true;
            }
            if (Pressed(KeyCode.Space) || pad.WasPressed(XboxDriveButtons.Accept)) ReplayPause();
            if (Pressed(KeyCode.Tab) || pad.WasPressed(XboxDriveButtons.RightShoulder)) replay.NextRate();
            if (Pressed(KeyCode.C) || pad.WasPressed(XboxDriveButtons.Camera)) ReplayCamera();
            if (Pressed(KeyCode.L)) replay.Loop = !replay.Loop;
            bool earlier = Pressed(KeyCode.LeftArrow) || pad.WasPressed(XboxDriveButtons.DpadLeft);
            bool later = Pressed(KeyCode.RightArrow) || pad.WasPressed(XboxDriveButtons.DpadRight);
            if (earlier != later) SeekReplay(replay.Position + (later ? 1 : -1));
            if (replayScrubHeld && !Input.GetMouseButton(0)) replayScrubHeld = false;
            if (!replay.Step(earlier || later || replayScrubHeld ? 0 : Time.unscaledDeltaTime)) EndReplay(interrupted: true);
            else DrawReplayFrame();
            return true;
        }

        void BeginReplay()
        {
            replay ??= new LookBackPlayer(replayTape) { Loop = false };
            if (replay.TryEnter(true, Ride) != LookBackRefusal.None)
            {
                Show("Drive a little longer to start a replay");
                return;
            }
            liveLens = (lens.transform.position, lens.transform.rotation, lens.fieldOfView);
            liveLook = LightPreset;
            liveSignals = junction.Displayed;
            highReplay = false;
            replayScrubHeld = false;
            rig.CancelDrag();
            SetReplayActors(true);
            gt.SetSeat(false);
            State = Mode.Replay;
            Mix();
            DrawReplayFrame();
        }

        void SetReplayActors(bool hidden)
        {
            crowd.SetReplayHidden(hidden);
            SetHillClimbReplayHidden(hidden);
            if (hidden) return;
            platformDisplays.Show(platformDisplays.Live);
            trafficView.SetReplayHidden(false);
            trafficView.Sync(DriveTime);
            vehicles.Tram.PlaceLive();
            vehicles.ReturnTram?.PlaceLive();
        }

        void DrawReplayFrame()
        {
            var frame = replay.Frame;
            var look = (PragueAtmosphere.Look)frame.Weather;
            if (LightPreset != look) atmosphere.Apply(look);
            junction.Display(frame.Signals, SignalDaylight);
            platformDisplays.Show(frame.Platforms);
            Shader.SetGlobalFloat(BreezeTime, frame.WorldTime);
            skids.ShowEarlier(DriveTime - frame.WorldTime);
            gt.PlaceReplay(Car, frame, ground);
            if (streetTape != null && streetTape.TrySample(replay.TapeTime, replayCars, replayTrams))
            {
                trafficView.ShowReplay(replayCars, frame.WorldTime);
                vehicles.Tram.PlaceReplay(replayTrams[0]);
                if (replayTrams.Length > 1) vehicles.ReturnTram?.PlaceReplay(replayTrams[1]);
            }
            else
            {
                trafficView.SetReplayHidden(true);
                vehicles.SetReplayHidden(true);
            }
            crowd.ShowReplay(replay.TapeTime);
            LookBackCamera.Shot(replayTape, replay.TapeTime, frame, highReplay, ground, sight, out var eye, out var aim);
            var position = new Vector3(eye.X, eye.Y, eye.Z);
            var target = new Vector3(aim.X, aim.Y, aim.Z);
            lens.transform.SetPositionAndRotation(position, Quaternion.LookRotation(target - position, Vector3.up));
            lens.fieldOfView = highReplay ? 55 : 57;
        }

        internal void ReplayPause()
        {
            if (replay.Paused && replay.Position >= replay.Length) replay.Seek(0);
            replay.Paused = !replay.Paused;
        }

        internal void ReplayCamera() => highReplay = !highReplay;
        internal void SeekReplay(double seconds) => replay.Seek(seconds);
        internal void ScrubReplay(double seconds, bool held)
        {
            SeekReplay(seconds);
            replayScrubHeld = held;
        }

        internal void EndReplay(bool interrupted = false, bool resumeAudio = true)
        {
            if (State != Mode.Replay) return;
            replay.Exit(interrupted);
            replayScrubHeld = false;
            State = Mode.Driving;
            if (LightPreset != liveLook) atmosphere.Apply(liveLook);
            junction.Display(liveSignals, SignalDaylight);
            Shader.SetGlobalFloat(BreezeTime, DriveTime);
            skids.ShowEarlier(0);
            SetReplayActors(false);
            gt.SetSeat(rig.Seat);
            PlaceCar(LeftBlink, RightBlink);
            lens.transform.SetPositionAndRotation(liveLens.position, liveLens.rotation);
            lens.fieldOfView = liveLens.fieldOfView;
            ResetControllerInput();
            rig.CancelDrag();
            skipFrame = true;
            foreach (var key in MapKeys)
                if (Input.GetKey(key)) heldInMap.Add(key);
            if (resumeAudio) Mix();
        }

        void ReplayLighting(in LookBackFrame frame)
        {
            if (lens)
            {
                shelterLight?.Update(lens.transform.position);
                atmosphere.UpdateLights(lens.transform.position, frame.Pose,
                    (frame.Lamps & LookBackLamps.Headlights) != 0);
            }
            if (sky) sky.SetFloat(CloudCoverage, atmosphere.Coverage(frame.Rain));
            shower?.Sync(lens, Car, frame.Pose, frame.WorldTime, frame.Rain, replaySpeed: frame.Speed);
        }
    }
}
