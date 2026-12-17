using System;
using System.IO;
using System.Numerics;
using PragueDrive.LookBack;
using PragueDrive.Signals;
using UnityEngine;

namespace PragueDrive
{
    // Presentation dependencies of the extracted game loop. Physics and all
    // input dispatch run from the production sources listed in the project.
    public sealed partial class PragueGame
    {
        internal enum Mode { Loading, Ready, Driving, Photo, Map, Error, Replay }
        internal Mode State = Mode.Driving;
        readonly bool lostFocus;
        bool useController = true, pausedFromTitle, holdLensKeys, holdShutter, waitForRelease;
        bool walkingDrag, skipFrame, liveMirror, replayScrubHeld, Raining, HideHud, Lights;
        bool highReplay;
        float DriveTime, rain, messageLeft, fpsTime, SpeedFps, Trip;
        int fpsFrames;
        const int BreezeTime = 0;
        UnityEngine.Vector3 walkMouse;
        string message;
        internal string Notice => message;
        internal int Polls { get; private set; }
        internal bool Connected = true;
        WindowsXboxInput.State sample;
        readonly WindowsXboxInput controller;
        internal readonly WalkModel walk;
        internal readonly StreetVehicles vehicles;
        readonly StreetCrowd crowd;
        readonly CameraRig rig = new();
        readonly GtView vltava = new();
        GtView crossover = new();
        GtView gt => Car.IsCrossover ? crossover : vltava;
        bool crossoverUnavailable;
        readonly object art;
        readonly DrivePanel dashboard = new();
        readonly FlatView flats = new();
        readonly LookBackTape replayTape = new();
        readonly SkidView skids = new();
        readonly FramePacing frames = new();
        readonly TrafficView trafficView = new();
        readonly Camera lens = new(), cameraData = new();
        GtDoorMotion door;
        readonly StreetSeats seats;
        readonly RoadGuide Guide;
        internal readonly DistrictDirectory Places = new();
        readonly Junction junction = new();
        readonly PlayerJunction junctionPlayer;
        internal readonly PhotoMode photo = new();
        readonly SightLine sight;
        readonly DistrictGround ground;
        readonly FreeDriveMap Map;
        DriveSound sound = new();
        readonly RidePresentation Presentation;
        FramePacingStats FrameTimes;
        TurnSignals signals;
        bool LeftBlink => signals.Left;
        bool RightBlink => signals.Right;
        CarRadio Radio;
        FreeDriveMap.Place Street;
        readonly DrivePin Pin;
        LookBackPlayer replay;
        static readonly string[] Destinations = new string[6];
        const string BlockedBench = "Wait for a clear space in front of the bench";
        const string DoorBlocked = "Door blocked";
        internal readonly DriveModel Car = new();
        bool InPrintShop => false;
        bool ChoosingPrint => false;
        bool ChoosingWallPrint => false;
        bool InSeat => !OnFoot;
        bool Manoeuvring => !OnFoot && (Held(KeyCode.LeftShift) || Held(KeyCode.RightShift));
        const float SignalDaylight = 1;
        RidePose Ride => Presentation.Pose;
        PhotoWalk.Stop Picture => null;
        internal float PlayerX => OnTram ? PassengerTram.Frame.WorldX(visit.Eye.X, visit.Eye.Z) : OnFoot ? walk.X : Car.X;
        internal float PlayerZ => OnTram ? PassengerTram.Frame.WorldZ(visit.Eye.X, visit.Eye.Z) : OnFoot ? walk.Z : Car.Z;
        float PlayerYaw => OnTram ? PassengerTram.Frame.Yaw + visit.Yaw : OnFoot ? walk.Yaw : Car.Yaw;
        internal bool SearchActive => dashboard.SearchActive;
        internal bool TransferBusy => visit.Busy;
        internal string SeatView => visit.View;
        internal bool StopRequested => stopRequest.Requested;
        internal int DriveCameraChanges => rig.Changes;
        DriveChallenges Challenges => null;

        internal PragueGame(string assets)
        {
            string Read(string path) => File.ReadAllText(Path.Combine(assets, "Resources", path));
            ground = new DistrictGround(File.ReadAllBytes(Path.Combine(assets, "Resources/Smichov/Ground.bytes")));
            sight = new SightLine(ground.Obstacles);
            Map = new FreeDriveMap(Read("Smichov/Route.csv"));
            Guide = new RoadGuide(Map, Read("Names/Streets.txt"));
            Pin = new DrivePin(Map, ground);
            var track = Read("Transit/Track.csv");
            var returning = Read("Transit/ReturnTrack.csv");
            vehicles = new StreetVehicles(new StreetTram(track), ground, Read("Traffic/Lanes.csv"),
                new StreetTram(returning, returnService: true));
            crowd = new StreetCrowd(new StreetLife(Read("Crowd/Promenades.csv"), ground, track, returning));
            seats = new StreetSeats(Read("Smichov/Benches.csv"));
            walk = new WalkModel(ground, vehicles.Boxes, crowd.Boxes, walkSteps: Read("Smichov/WalkSteps.csv"));
            Car.SetEnvironment(ground.Sample);
            Car.SetObstacles(ground.Obstacles);
            Car.SetMovingObstacles(vehicles.Boxes);
            Street = Map.Starts[0];
            Car.Reset(Street.X, Street.Z, Street.Yaw);
            vehicles.MakeRoom(Car);
            crowd.Reset(Car);
            vehicles.Signals(junction.Controller, junction.Occupancy);
            junctionPlayer = new PlayerJunction(junction.Controller, junction.Occupancy);
            Presentation = new RidePresentation(Car);
            controller = new WindowsXboxInput(ReadPad);

            // A stationary recording lets the test check LB without changing the start.
            for (int i = 0; i < 180; i++)
                replayTape.Record(1f / 60, new LookBackFrame { Pose = Ride });
        }

        uint ReadPad(uint slot, out WindowsXboxInput.State state)
        {
            Polls++;
            state = sample;
            return Connected ? 0u : 1167u;
        }

        internal const int Hz = 60;
        internal void Tick(PadButtons buttons = default, short ly = 0, short rx = 0, short ry = 0,
            params KeyCode[] keys)
        {
            sample = new WindowsXboxInput.State {
                Buttons = (XboxDriveButtons)buttons, LeftY = ly, RightX = rx, RightY = ry
            };
            Time.unscaledDeltaTime = 1f / Hz;
            Time.realtimeSinceStartupAsDouble += Time.unscaledDeltaTime;
            Time.frameCount++;
            Input.Set(keys);
            int polls = Polls;
            Update();
            Require(Polls <= polls + 1, "Multiple XInput polls in one update");
        }

        internal void Require(bool condition, string label)
        {
            if (condition) return;
            throw new InvalidOperationException(
                $"{label} at frame {Time.frameCount}, {State}, ({PlayerX:F3}, {PlayerZ:F3}), HUD '{Notice}'");
        }

        // Render, audio, peripheral features and save boundaries.
        void ToggleController() => throw new InvalidOperationException("The fixture already opted in");
        void UpdateHorn() {}
        void Mix(float dt = 0) {}
        void Follow(float dt) {}
        void PlaceCar(bool left, bool right) {}
        void ChallengeExit() {}
        void UpdatePin() {}
        void ScoreChallenges(float dt) {}
        void RecordReplay(float dt) {}
        void ToggleSound() {}
        void ChangeWeather() {}
        void ToggleRain() => Raining = !Raining;
        void Travel(int _) => throw new InvalidOperationException("Unexpected scene reset");
        void Recover() => throw new InvalidOperationException("Unexpected reset from the recovery command");
        bool AcceptChallenge() => throw new InvalidOperationException("A reached drive challenge acceptance");
        void ChallengeVehicleChanged(bool isGt) {}
        void RememberPreferences() {}
        Hub Child(string _) => new();
        void Destroy(Hub child) {}
        Vector2 AttentionPlayer => default;

        void BeginReplay()
        {
            replay ??= new LookBackPlayer(replayTape);
            Require(replay.TryEnter(true, Ride) == LookBackRefusal.None, "Could not open buffered replay");
            State = Mode.Replay;
        }

        void EndReplay(bool interrupted = false, bool resumeAudio = true)
        {
            replay.Exit(interrupted);
            State = Mode.Driving;
            ResetControllerInput();
        }

        void DrawReplayFrame() {}
        void ReplayCamera() => highReplay = !highReplay;
        void SeekReplay(double seconds) => replay.Seek(seconds);

        sealed class Junction
        {
            internal readonly SignalController Controller = new(AndelJunction.Plan());
            internal readonly JunctionOccupancy Occupancy;

            internal Junction()
            {
                Occupancy = new JunctionOccupancy(Controller.Plan, 3);
                Controller.Clearance = Occupancy;
                Controller.Start();
            }

            internal void Tick(float seconds, bool pause, float daylight) => Controller.Step(seconds);
        }

        sealed class StreetCrowd
        {
            readonly StreetLife life;
            internal float Rain;
            internal StreetCrowd(StreetLife life) => this.life = life;
            internal DriveObstacle[] Boxes => life.Boxes;
            internal void Reset(DriveModel car) => life.Reset(car);
            internal void Step(DriveModel car, float dt, DriveObstacle walker, Vector2? passenger,
                Vector2 attention, Camera camera) => life.Step(car, dt, walker, passenger);
        }

        sealed class CameraRig
        {
            internal int Changes;
            internal string Name => "Chase";
            internal void Snap(RidePose pose) {}
            internal void CancelDrag() {}
            internal void Cycle(RidePose pose) => Changes++;
        }

        sealed class GtView
        {
            internal GtView() {}
            internal GtView(object art, object mount, bool crossover) {}
            internal bool HasDoors => true;
            internal void SetActive(bool value) {}
            internal void SetOccupied(bool value) {}
            internal void SetSeat(bool value) {}
            internal void SetDoor(bool side, float value) {}
            internal string CyclePaint() => "Paint";
            internal bool ToggleGloves() => true;
        }

        sealed class SkidView
        {
            internal void Break() {}
            internal void Step(DriveModel car, RidePose pose, float dt, float renderDt,
                float throttle, float brake, bool handbrake) {}
        }

        sealed class TrafficView { internal void Sync(float seconds) {} }
        sealed class Camera { internal bool renderPostProcessing; }
        sealed class Hub
        {
            internal object transform => this;
            internal void SetActive(bool value) {}
            internal T AddComponent<T>() where T : new() => new();
        }
        sealed class DriveSound { internal void BindCrossing(SignalController controller) {} }

        sealed class CarRadio
        {
            public static implicit operator bool(CarRadio radio) => radio != null;
            internal bool Powered;
            internal string Toggle() => "Radio";
            internal string Next() => "Next track";
        }

        sealed class FlatView
        {
            internal object Inside => null;
            internal WalkModel Person => null;
            internal bool ClosePrintInteraction() => false;
            internal bool CloseShopInspection() => false;
            internal bool CancelPrintChoice() => false;
            internal string Use(WalkModel walk, DriveModel car, DriveSound sound, bool choose) => "";
            internal string UseControllerPrint() => "";
            internal void NextWallPrint() {}
            internal string NextShopPhoto() => "";
            internal string Music(bool next) => "";
            internal string ChangeCeiling() => "";
            internal void Step(float seconds) {}
        }
    }

    sealed class DriveChallenges
    {
        internal static (float X, float Z)? ApproachFor(string name) => null;
        internal void Select(string name) {}
    }
}
