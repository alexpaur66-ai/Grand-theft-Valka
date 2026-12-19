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
        bool walkingDrag, skipFrame, liveMirror, Raining, HideHud, Lights;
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
        readonly StopFixture platformDisplays;
        readonly CameraRig rig = new();
        readonly GtView vltava = new();
        GtView crossover = new(), saloon = new();
        bool crossoverUnavailable, saloonUnavailable;
        readonly object art;
        readonly DrivePanel dashboard = new();
        readonly FlatView flats = new();
        readonly SkidView skids = new();
        readonly FramePacing frames = new();
        readonly TrafficView trafficView = new();
        readonly Camera lens = new(), cameraData = new();
        readonly PragueAtmosphere atmosphere = new();
        readonly ReplaySky sky;
        readonly ReplayShelterLight shelterLight;
        readonly ReplayShower shower;
        const int CloudCoverage = 1;
        PragueAtmosphere.Look LightPreset => atmosphere.Current;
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
        static readonly string[] Destinations = new string[6];
        const string BlockedBench = "Wait for a clear space in front of the bench";
        const string DoorBlocked = "Door blocked";
        internal readonly DriveModel Car = new();
        readonly FixturePresent present = new();
        void SoundTrafficHorns() { }
        void CycleTrafficTemper() { }
        sealed class FixturePresent { internal string Toggle() => ""; }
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
        internal bool ProbeLockerPriority { set => flats.ProbeLocker = value; }
        internal int LockerOpens => flats.LockerOpens;
        internal bool TransferBusy => visit.Busy;
        internal string SeatView => visit.View;
        internal bool StopRequested => stopRequest.Requested;
        internal int DriveCameraChanges => rig.Changes;
        readonly DriveChallenges Challenges;
        bool resetExpected;
        int resets;

        internal PragueGame(string assets, IParkingStore parking = null, bool title = false)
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
            platformDisplays = new StopFixture(vehicles);
            crowd = new StreetCrowd(new DomovyWaiting(Read("Crowd/DomovyStop.csv"), Read("Crowd/Promenades.csv"),
                ground, track, returning), sight);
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
            Challenges = new DriveChallenges(() =>
            {
                Require(resetExpected, "Unexpected district reset");
                resets++;
            });
            if (parking != null)
                ConfigureParking(parking, Read("Smichov/Route.csv"), track, returning, Read("Transit/RadlickaOpposite.csv"));
            if (title) State = Mode.Ready;
        }

        internal void PlaceForParking(float x, float z, float yaw, VehicleBody body)
        {
            resetExpected = true;
            try
            {
                ResetTo(new FreeDriveMap.Place(0, x, z, yaw, "Parking fixture"));
                if (Car.Body != body) Require(SwitchVehicle(false, body), "Fixture could not switch cars");
            }
            finally { resetExpected = false; }
        }

        internal void ContinueParkingWithReset(PadButtons buttons = default, params KeyCode[] keys)
        {
            int before = resets;
            resetExpected = true;
            try { Tick(buttons, keys: keys); }
            finally { resetExpected = false; }
            Require(resets == before + 1, "Continue did not perform exactly one validated reset");
        }

        internal string RecordAtOpening(string route) => new ParkingRecord(ParkingVehicles.Current(Car),
            Car.X, Car.Z, Car.Yaw, Map.Closest(Car.X, Car.Z).Station, ParkingRecord.RouteVersion(route)).Encode();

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

        internal double ReplayNewest => replayTape.Newest;
        internal (float Clock, float SaloonTravel, float Andel, float Return) LiveStreet =>
            (DriveTime, vehicles.Traffic.Travel(6), vehicles.Tram.Station, vehicles.ReturnTram.Station);
        internal (StreetCarPose Saloon, StreetTramPose Andel, StreetTramPose Return) ReplayStreet =>
            (trafficView.Saloon, vehicles.Tram.ReplayPose(), vehicles.ReturnTram.ReplayPose());
        internal bool StreetShowingReplay => trafficView.ShowingReplay;
        internal bool LiveCrowdVisible => !crowd.Replaying;
        internal int LiveCrowdState => crowd.State();
        internal byte DisplayedWeather => (byte)LightPreset;
        internal (int Count, int Umbrellas, int Poses) PresentedResidents => crowd.Presented;
        internal (byte Live, byte Displayed) PlatformScreens => (platformDisplays.Live, platformDisplays.Displayed);

        internal void RequireCurrentCapture()
        {
            Require(replayTape.TrySample(replayTape.Newest, out var current, out _) &&
                current.Platforms == platformDisplays.Live && platformDisplays.Displayed == platformDisplays.Live,
                "Platform screens did not follow live tram service");
            Require(streetTape != null && streetTape.Newest == replayTape.Newest &&
                streetTape.TrySample(replayTape.Newest, replayCars, replayTrams), "Player and actor capture clocks differ");
            Require(crowd.Tape.Newest == replayTape.Newest && crowd.MatchesLive(replayTape.Newest),
                "Newest resident capture differs from the live crowd");
            var lane = vehicles.Traffic;
            var saloon = replayCars[6];
            Require(lane.Model(6) == 5 && saloon.Model == 5 && saloon.Travel == lane.Travel(6) &&
                saloon.X == lane.Boxes[6].X && saloon.Z == lane.Boxes[6].Z,
                "Newest history did not capture the live saloon slot");
            Require(replayTrams.Length == 2 && replayTrams[0].Present && replayTrams[1].Present &&
                replayTrams[0].Station == vehicles.Tram.Station && replayTrams[1].Station == vehicles.ReturnTram.Station,
                "Newest history did not capture both live tram services");
        }

        internal void RequirePresentedHistory()
        {
            Require(platformDisplays.Displayed == replay.Frame.Platforms, "Platform information did not follow replay");
            Require(trafficView.ShowingReplay && streetTape.TrySample(replay.TapeTime, replayCars, replayTrams) &&
                trafficView.Saloon.Equals(replayCars[6]) && vehicles.Tram.ReplayPose().Equals(replayTrams[0]) &&
                vehicles.ReturnTram.ReplayPose().Equals(replayTrams[1]),
                "Street view received the wrong lane or service frame for the replay clock");
            Require(crowd.Replaying && crowd.Sample(replay.TapeTime) == crowd.Presented,
                "The recorded resident poses were not shown at the replay time");
        }

        internal void RequireFreshHistory(double previousEnd, int frames)
        {
            Require(previousEnd > 0 && replayTape.Count == frames && streetTape.Count == frames && crowd.Tape.Count == frames &&
                replayTape.Newest == 0 && streetTape.Newest == 0 && crowd.Tape.Newest == 0 && crowd.Sample(previousEnd).Count == 0 &&
                !replayTape.TrySample(previousEnd, out _, out _) && !streetTape.TrySample(previousEnd, replayCars, replayTrams),
                "Old player or actor frame survived a clear");
            if (frames == 1)
            {
                RequireCurrentCapture();
                Require(replayTape.TrySample(0, out var frame, out _) && frame.Pose.Body == Car.Body &&
                    frame.WorldTime == DriveTime, "The first frame after clear reused the old ride or clock");
            }
        }

        internal void RequireResetCut(KeyCode command)
        {
            double last = replayTape.Newest;
            int segment = replayTape.Segment;
            int count = resets;
            const double Before = .001;
            var earlierCrowd = crowd.Sample(last - Before);
            Require(earlierCrowd.Count > 0 && last > Before && replayTape.TrySample(last, out _, out _) &&
                streetTape.TrySample(last, replayCars, replayTrams), "Pre-reset capture is missing");
            ushort carEpoch = replayCars[6].Epoch, andelEpoch = replayTrams[0].Epoch, returnEpoch = replayTrams[1].Epoch;
            resetExpected = true;
            Tick(keys: new[] { command });
            resetExpected = false;
            Require(resets == count + 1 && replayTape.Segment == segment + 1 && replayTape.Newest == last,
                $"{command} failed to record a same-clock reset cut");
            Require(replayTape.TrySample(last - Before, out _, out int oldSegment) && oldSegment == segment &&
                streetTape.TrySample(last - Before, replayCars, replayTrams) && replayCars[6].Epoch == carEpoch &&
                replayTrams[0].Epoch == andelEpoch && replayTrams[1].Epoch == returnEpoch &&
                crowd.Sample(last - Before) == earlierCrowd,
                $"{command} lost the pre-reset side of the cut");
            RequireCurrentCapture();
            Require(replayCars[6].Epoch != carEpoch && replayTrams[0].Epoch != andelEpoch && replayTrams[1].Epoch != returnEpoch &&
                replayTape.TrySample(last, out var frame, out int newSegment) && newSegment == segment + 1 &&
                frame.Pose.X == Car.X && frame.Pose.Z == Car.Z,
                $"{command} displayed a stale pose or mixed actor epochs at the cut");
        }

        // Render, audio, peripheral features and save boundaries.
        void ToggleController() => throw new InvalidOperationException("The fixture already opted in");
        void Mix(float dt = 0) {}
        void Follow(float dt) {}
        void PlaceCar(bool left, bool right) {}
        void ChallengeExit() {}
        void UpdatePin() {}
        void ScoreChallenges(float dt) {}
        void ToggleSound() {}
        void ChangeWeather() {}
        void ToggleRain()
        {
            Raining = !Raining;
            if (Raining && LightPreset == PragueAtmosphere.Look.Afternoon)
                atmosphere.Apply(PragueAtmosphere.Look.Overcast);
        }
        bool AcceptChallenge() => throw new InvalidOperationException("A reached drive challenge acceptance");
        void ChallengeVehicleChanged(bool isGt) {}
        void RememberPreferences() {}
        Hub Child(string _) => new();
        void Destroy(Hub child) {}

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
            internal ulong Displayed { get; private set; }
            internal void Display(ulong signals, float daylight) => Displayed = signals;
            internal void Reset() => Controller.Reset();
        }

        sealed class StopFixture
        {
            readonly PlatformBoard andel, nadrazni;
            internal StopFixture(StreetVehicles vehicles)
            {
                andel = new PlatformBoard(vehicles.Tram);
                nadrazni = new PlatformBoard(vehicles.ReturnTram);
                Reset();
            }
            internal byte Live => PlatformSites.Capture(andel.Screen, nadrazni.Screen);
            internal byte Displayed { get; private set; }
            internal void Show(byte screens) => Displayed = screens;
            internal void Step(float dt) { andel.Step(dt); nadrazni.Step(dt); Show(Live); }
            internal void Reset() { andel.Reset(); nadrazni.Reset(); Show(Live); }
        }

        sealed class StreetCrowd
        {
            readonly StreetLife life;
            readonly DomovyWaiting waiting;
            readonly PavementGait gait;
            readonly CrowdAttention attention;
            readonly CrowdAttention.Subject[] subjects;
            readonly Stride pose = new();
            readonly ResidentFrame[] frames;
            internal readonly StreetLifeTape Tape;
            internal float Rain;
            internal float TakeStrike() => 0;
            float wetness;
            internal bool Replaying { get; private set; }
            internal (int Count, int Umbrellas, int Poses) Presented { get; private set; }

            internal StreetCrowd(DomovyWaiting waiting, SightLine sight)
            {
                this.waiting = waiting;
                life = waiting.Street;
                gait = new PavementGait(life.Residents.Length);
                attention = new CrowdAttention(life.Residents.Length, sight);
                subjects = new CrowdAttention.Subject[life.Residents.Length];
                Tape = StreetLifeCapture.Tape(life.Residents.Length);
                frames = new ResidentFrame[Tape.Slots];
                for (int i = 0; i < frames.Length; i++) frames[i] = new ResidentFrame(Tape.JointCount);
            }

            internal void SetReplayHidden(bool hidden)
            {
                Replaying = hidden;
                if (!hidden) Presented = default;
            }

            internal void ClearReplay() => Tape.Clear();
            internal void RecordReplay(double time, bool cut) => Tape.Commit(time, cut);
            internal void ShowReplay(double time) => Presented = Sample(time);
            internal DriveObstacle[] Boxes => life.Boxes;
            internal void Reset(DriveModel car)
            {
                life.Reset(car);
                waiting.Reset(car);
                gait.Reset();
                attention.Reset();
                wetness = Rain;
                Draw(0, true);
            }

            internal void Step(DriveModel car, float dt, DriveObstacle walker, Vector2? passenger,
                in CrowdAttention.Stimulus player, Camera camera, bool captureReplay)
            {
                life.Step(car, dt, walker, passenger);
                waiting.Step(car, dt, walker, passenger);
                wetness = Umbrellas.Advance(wetness, Rain, dt);
                CrowdAttention.Capture(life, subjects);
                attention.Observe(subjects, player, dt);
                Draw(dt, captureReplay);
            }

            void Draw(float dt, bool capture)
            {
                if (capture) Tape.BeginStage();
                for (int i = 0; i < life.Residents.Length; i++)
                {
                    var p = life.Residents[i];
                    if (!p.Visible) { gait.Forget(i); continue; }
                    float umbrella = Umbrellas.Deploy(p, wetness);
                    pose.Solve(life, p, Umbrellas.Arm(umbrella), Umbrellas.Open(umbrella));
                    gait.Apply(pose, life, i, dt);
                    attention.Apply(pose, i);
                    if (capture) StreetLifeCapture.Stage(Tape, i, p, pose, Style(p));
                }
            }

            static int Style(StreetLife.Resident p) => 2 * Umbrellas.Palette(p) + (p.Batch & 1);

            internal bool MatchesLive(double time)
            {
                if (!Tape.TrySample(time, frames)) return false;
                int matching = 0, visible = 0;
                foreach (var p in life.Residents) if (p.Visible) ++visible;
                foreach (var frame in frames)
                {
                    if (!frame.Visible) continue;
                    var p = life.Residents[frame.Resident];
                    ++matching;
                    if (!p.Visible || frame.Batch != p.Batch || frame.UmbrellaStyle != Style(p) ||
                        frame.CarryUmbrella != Umbrellas.Visible(Umbrellas.Arm(Umbrellas.Deploy(p, wetness)))) return false;
                }
                return matching == visible;
            }

            internal (int Count, int Umbrellas, int Poses) Sample(double time)
            {
                if (!Tape.TrySample(time, frames)) return default;
                int count = 0, umbrellas = 0;
                var hash = new HashCode();
                foreach (var f in frames)
                {
                    if (!f.Visible) continue;
                    ++count;
                    if (f.CarryUmbrella) ++umbrellas;
                    hash.Add(f.Resident); hash.Add(f.Epoch); hash.Add(f.Batch); hash.Add(f.UmbrellaStyle);
                    hash.Add(f.Origin); hash.Add(f.Scale); hash.Add(f.Rotation); hash.Add(f.UmbrellaWorld); hash.Add(f.Open);
                    for (int j = 0; j < f.Points.Length; j++) { hash.Add(f.Points[j]); hash.Add(f.Rotations[j]); }
                }
                return (count, umbrellas, hash.ToHashCode());
            }

            internal int State()
            {
                var state = new HashCode();
                state.Add(wetness); state.Add(life.Clock);
                foreach (var p in life.Residents)
                {
                    state.Add(p.Position); state.Add(p.Facing); state.Add(p.Walk); state.Add(p.Beat); state.Add(p.Visible);
                }
                foreach (var b in Boxes)
                {
                    state.Add(b.X); state.Add(b.Z); state.Add(b.HalfLength); state.Add(b.HalfWidth);
                }
                return state.ToHashCode();
            }
        }

        sealed class CameraRig
        {
            internal int Changes;
            internal bool Seat => false;
            internal string Name => "Chase";
            internal void Snap(RidePose pose) {}
            internal void CancelDrag() {}
            internal void Cycle(RidePose pose) => Changes++;
        }

        sealed class GtView
        {
            internal GtView() {}
            internal GtView(object art, object mount, VehicleBody model) {}
            internal bool HasDoors => true;
            internal void SetActive(bool value) {}
            internal void SetOccupied(bool value) {}
            internal void SetSeat(bool value) {}
            internal void SetDoor(bool side, float value) {}
            internal string CyclePaint() => "Paint";
            internal bool ToggleGloves() => true;
            internal bool UpdateMirror(Camera camera, bool live) => false;
            internal void PlaceReplay(DriveModel car, in LookBackFrame frame, DistrictGround ground) {}
        }

        sealed class SkidView
        {
            internal void Break() {}
            internal void Reset() {}
            internal void ShowEarlier(float seconds) {}
            internal void Step(DriveModel car, RidePose pose, float dt, float renderDt,
                float throttle, float brake, bool handbrake) {}
        }

        sealed class TrafficView
        {
            internal bool ShowingReplay { get; private set; }
            internal StreetCarPose Saloon { get; private set; }
            internal void Sync(float seconds) => ShowingReplay = false;
            internal void SetReplayHidden(bool hidden) => ShowingReplay = false;
            internal void ShowReplay(StreetCarPose[] poses, float seconds)
            {
                ShowingReplay = true;
                Saloon = Array.Find(poses, pose => pose.Model == 5);
            }
        }

        sealed class Camera
        {
            internal bool renderPostProcessing;
            internal float fieldOfView;
            internal readonly ReplayLens transform = new();
            public static implicit operator bool(Camera camera) => camera != null;
        }
        sealed class Hub
        {
            internal object transform => this;
            internal void SetActive(bool value) {}
            internal T AddComponent<T>() where T : new() => new();
        }
        sealed class DriveSound
        {
            public static implicit operator bool(DriveSound sound) => sound != null;
            internal void BindCrossing(SignalController controller) {}
            internal void ResetListener() {}
        }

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
            internal bool CloseDeskSheet() => false;
            internal WalkModel Person => null;
            internal bool ClosePrintInteraction() => false;
            internal bool CloseShopInspection() => false;
            internal bool CancelPrintChoice() => false;
            internal bool ProbeLocker;
            internal int LockerOpens;
            internal bool TryUseLocker(WalkModel street, bool replace, out string message)
            {
                message = "";
                if (!ProbeLocker) return false;
                LockerOpens++;
                message = "Locker probe used";
                return true;
            }
            internal void StepLocker(WalkModel street, float seconds) {}
            internal void Exit() {}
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
        readonly Action onReset;
        internal DriveChallenges(Action onReset) => this.onReset = onReset;
        internal static (float X, float Z)? ApproachFor(string name) => null;
        internal void Select(string name) {}
        internal void Invalidate(DriveModel car, bool teleported) => onReset();
    }
}
