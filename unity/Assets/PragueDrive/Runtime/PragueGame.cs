using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;
using PragueDrive.Signals;

namespace PragueDrive
{
    /// <summary>Single local player. The district is generated entirely from versioned resources.</summary>
    public sealed partial class PragueGame : MonoBehaviour
    {
        internal enum Mode { Loading, Ready, Driving, Photo, Map, Error, Replay }
        internal Mode State { get; private set; }
        internal DriveModel Car { get; } = new DriveModel();
        // Drawn pose of the player vehicle, one 240 Hz tick behind the wall
        // clock (Tools/RideInterpolation). Snap after every restored pose.
        RidePresentation ride;
        RidePresentation Presentation => ride ??= new RidePresentation(Car);
        internal RidePose Ride => Presentation.Pose;
        internal FreeDriveMap Map { get; private set; }
        internal DrivePin Pin { get; private set; }
        internal DistrictDirectory Places { get; private set; }
        internal FreeDriveMap.Place Street { get; private set; }
        internal PhotoWalk PhotoGuide { get; private set; }
        PhotoWalk.Stop Picture => OnFoot && !InTransit && !Indoors && !seats.Active
            ? PhotoGuide.At(new System.Numerics.Vector3(walk.X, walk.EyeY, walk.Z), Pin.Active ? Pin.Name : null)
            : null;
        internal int Progress { get; private set; }
        internal string Status { get; private set; }
        internal bool LeftBlink => signals.Left;
        internal bool RightBlink => signals.Right;
        internal bool Lights { get; private set; } = true;
        internal bool Muted { get; private set; }
        internal MixLevels Levels { get; private set; }
        internal bool HideHud { get; private set; }
        internal bool InSeat => !OnFoot && rig.Seat;
        internal bool OnFoot => walk != null && walk.Active;
        internal bool Exploring => State == Mode.Map && dashboard.Exploring;
        internal string SignalHint => Guide.Enabled ? junctionPlayer?.DriverHint : null;
        internal string GarageHint => HillGarage.DriveHint(Car,
            HillGarage.AtEntrance(Car.X, Car.Z) && walk.HasExit(Car));
        internal bool CanEnter => OnFoot && !InTransit && !Indoors && !seats.Active && walk.CanEnter;
        internal bool Indoors => flats?.Inside != null;
        internal bool InPrintShop => flats?.InShop == true;
        internal bool InCafe => flats?.InCafe == true;
        internal int Crowns => flats?.Wallet.Crowns ?? Wallet.Start;
        internal bool ChoosingWallPrint => flats?.ChoosingWallPrint == true;
        internal bool ChoosingPrint => flats?.ChoosingPrint == true;
        internal Texture2D InspectedPrint => flats?.InspectedPrint;
        internal CityContactSheet<Texture2D> DeskSheet => flats?.DeskSheet;
        internal Texture2D DeskProof => flats?.DeskProof;
        internal string AtHome => flats.Inside.Title;
        const string DoorBlocked = "Door blocked    /    Step towards the rear of the car";
        internal string Interaction
        {
            get
            {
                if (!OnFoot) return "";
                if (InTransit) return TramHint;
                if (seats.Active) return !seats.Resting ? "" : Notice == BlockedBench ? BlockedBench
                    : InteractKey + "    Stand up      /      " + (PadReady ? "Right stick or drag" : "Drag to look") +
                      "      /      " + PhotoKey + "    Photo";
                string prompt = flats.Prompt(walk, PadReady);
                if (prompt.Length > 0 || Indoors) return prompt;
                if (PlatformTram != null) return TramHint;
                if (!CanEnter)
                {
                    if (seats.Near(walk).Id != null) return InteractKey + "    Sit on the bench";
                    string crossing = junctionPlayer.FootHint(walk.X, walk.Z);
                    if (crossing.Length > 0) return crossing;
                    if (TramVisit.NearReturn(walk)) return TramHint;
                    string locker = flats.LockerPrompt(walk, PadReady);
                    if (locker.Length > 0) return locker;
                    var mark = Picture;
                    return mark != null ? PhotoKey + "    " + mark.Title + "     /     " +
                        (PadReady ? "Y / F" : "F") + "    Frame in photo mode" : "";
                }
                if (!gt.HasDoors || (Car.IsSaloon && !walk.TryGetGtDoor(out _, out _, out _)))
                    return EnterKey + "    Get in";
                if (!door.Held && Notice == DoorBlocked) return DoorBlocked;
                if (door.Held) return door.Open < .9f
                    ? InteractKey + "    Close door     /    Step back along the car to open wider"
                    : InteractKey + "    Close the door";
                return InteractKey + "    Open the door     /     " + EnterKey + "    Get in";
            }
        }
        internal CarRadio Receiver => InPrintShop || InCafe ? null : Indoors ? flats.Stereo : Radio;
        WalkModel Person => flats?.Person ?? walk;
        internal bool Manoeuvring => !OnFoot && (Held(KeyCode.LeftShift) || Held(KeyCode.RightShift));
        internal float CarDistance => OnTram ? Vector2.Distance(new Vector2(Car.X, Car.Z),
            new Vector2(PlayerX, PlayerZ)) : OnFoot ? walk.CarDistance : 0;
        internal float PlayerX => OnTram ? PassengerEye.x : OnFoot ? Person.X : Car.X;
        internal float PlayerZ => OnTram ? PassengerEye.z : OnFoot ? Person.Z : Car.Z;
        internal float PlayerYaw => OnTram ? PassengerTram.Frame.Yaw + visit.Yaw : OnFoot ? Person.Yaw : Car.Yaw;
        internal float SpeedFps { get; private set; }
        internal FramePacingStats FrameTimes { get; private set; }
        internal float Trip { get; private set; }
        internal float DriveTime { get; private set; }
        static readonly int BreezeTime = Shader.PropertyToID("_PragueBreezeTime");
        static readonly int CloudCoverage = Shader.PropertyToID("_CloudCoverage");
        internal string Notice => useController && controller.Status == XboxInputStatus.WaitingForNeutral
            ? "Release Xbox controls" : messageLeft > 0 ? message : "";
        internal const int Steps = 12;
        internal static readonly string[] Destinations = {
            "Anděl", "Radlická", "Křížová", "Na Konvářce", "Pod Děvínem", "K Závěrce"
        };

        Camera lens;
        Material sky;
        VolumeProfile film;
        PragueAtmosphere atmosphere;
        PresentLook present;
        QualityPreset quality;
        ShelterLight shelterLight;
        CoveredBay garageBay;
        StreetShower shower;
        float rain;
        internal bool Raining { get; private set; }
        internal bool RainUnavailable { get; private set; }
        internal PragueAtmosphere.Look LightPreset => atmosphere.Current;
        internal string Weather => Raining ? atmosphere.RainName : atmosphere.Name;
        UniversalAdditionalCameraData cameraData;
        MeshLibrary art;
        DistrictGround ground;
        SightLine sight;
        GtView vltava, crossover, saloon;
        GtView gt => Car.IsSaloon ? saloon : Car.IsCrossover ? crossover : vltava;
        bool crossoverUnavailable, saloonUnavailable;
        GtDoorMotion door;
        GtSkidView skids;
        internal RoadGuide Guide { get; private set; }
        StreetVehicles vehicles;
        AndelSignals junction;
        PlayerJunction junctionPlayer;
        float SignalDaylight => LightPreset switch
        {
            PragueAtmosphere.Look.Night => 0,
            PragueAtmosphere.Look.BlueHour => .26f,
            PragueAtmosphere.Look.Overcast => .73f,
            _ => 1
        };
        TrafficView trafficView;
        StreetCrowd crowd;
        WalkModel walk;
        StreetSeats seats;
        const string BlockedBench = "Wait for a clear space in front of the bench";
        FlatView flats;
        bool walkingDrag, waitForRelease;
        // A letter, space or arrow used in the atlas must be released before
        // it can act as a continuous driving, walking or camera command.
        static readonly KeyCode[] MapKeys = {
            KeyCode.W, KeyCode.A, KeyCode.S, KeyCode.D, KeyCode.G, KeyCode.B, KeyCode.Space,
            KeyCode.LeftArrow, KeyCode.RightArrow, KeyCode.UpArrow, KeyCode.DownArrow,
            KeyCode.LeftShift, KeyCode.RightShift, KeyCode.E, KeyCode.Q
        };
        readonly System.Collections.Generic.HashSet<KeyCode> heldInMap = new();
        bool Held(KeyCode key) => Input.GetKey(key) && !heldInMap.Contains(key);

        void CheckMapKeys()
        {
            bool capture = State == Mode.Map && (dashboard.Exploring || dashboard.Mixing);
            if (!capture && heldInMap.Count == 0) return;
            foreach (var key in MapKeys)
            {
                if (!Input.GetKey(key)) heldInMap.Remove(key);
                else if (capture) heldInMap.Add(key);
                else if (Input.GetKeyDown(key)) heldInMap.Remove(key);
            }
        }

        readonly WindowsXboxInput controller = new WindowsXboxInput();
        bool useController;
        internal string ControllerLabel => !useController ? "OFF" : controller.Status switch
        {
            XboxInputStatus.Unavailable => "UNAVAILABLE",
            XboxInputStatus.Connected => "READY",
            XboxInputStatus.WaitingForNeutral => "RELEASE INPUTS",
            _ => "SEARCHING"
        };
        Vector3 walkMouse;
        DriveSound sound;
        internal CarRadio Radio { get; private set; }
        DriveCamera rig;
        PhotoMode photo;
        bool holdLensKeys, holdShutter;
        bool liveMirror;
        DrivePanel dashboard;
        readonly FramePacing frames = new FramePacing();
        bool skipFrame;
        TurnSignals signals;
        bool pausedFromTitle, lostFocus;
        float messageLeft, fpsTime;
        int fpsFrames;
        string message;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Boot()
        {
            if (SceneManager.GetActiveScene().name == "Prague" && !FindFirstObjectByType<PragueGame>())
                new GameObject("Prague Drive").AddComponent<PragueGame>();
        }

        GameObject Child(string label)
        {
            var obj = new GameObject(label);
            obj.transform.SetParent(transform, false);
            return obj;
        }

        void SetScene()
        {
            var mount = Child("Street camera");
            mount.tag = "MainCamera";
            lens = mount.AddComponent<Camera>();
            lens.nearClipPlane = .08f;
            lens.farClipPlane = 780;
            lens.allowHDR = true;
            lens.allowMSAA = true;
            lens.clearFlags = CameraClearFlags.Skybox;
            mount.AddComponent<AudioListener>();
            cameraData = lens.GetUniversalAdditionalCameraData();
            cameraData.renderPostProcessing = true;
            cameraData.dithering = true;
            // All effects are applied to the game camera, before instrument graphics.
            var volume = Child("Late afternoon").AddComponent<Volume>();
            film = ScriptableObject.CreateInstance<VolumeProfile>();
            film.name = "Smíchov";
            volume.isGlobal = true;
            volume.sharedProfile = film;
            var bloom = film.Add<Bloom>();
            bloom.threshold.Override(.95f);
            bloom.intensity.Override(.19f);
            bloom.scatter.Override(.48f);
            var vignette = film.Add<Vignette>();
            vignette.intensity.Override(.17f);
            vignette.smoothness.Override(.42f);
            var grain = film.Add<FilmGrain>();
            grain.intensity.Override(.075f);
            grain.response.Override(.82f);

            var sun = Child("Afternoon sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.shadows = LightShadows.Soft;
            sun.shadowStrength = .9f;
            sun.color = new Color32(255, 223, 177, 255);
            sun.intensity = 1.45f;
            sun.transform.rotation = Quaternion.Euler(31, 55, 0);
            RenderSettings.sun = sun;
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color32(177, 201, 223, 255);
            RenderSettings.ambientEquatorColor = new Color32(184, 151, 124, 255);
            RenderSettings.ambientGroundColor = new Color32(104, 83, 69, 255);
            RenderSettings.ambientIntensity = 1;
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.ExponentialSquared;
            RenderSettings.fogColor = new Color32(231, 199, 157, 255);
            RenderSettings.fogDensity = .004f;
            var shader = Resources.Load<Shader>("Shaders/PragueSky");
            if (!shader) throw new InvalidOperationException("The Prague sky shader is missing.");
            var valley = Resources.Load<Texture2D>("Smichov/ValleyAtlas");
            if (!valley) throw new InvalidOperationException("The east bank sky texture is missing.");
            sky = new Material(shader);
            sky.SetTexture("_ValleyAtlas", valley);
            RenderSettings.skybox = sky;
            atmosphere = new PragueAtmosphere(sun);
            present = new PresentLook(film, atmosphere);
            quality = new QualityPreset();
        }

        static TextAsset Data(string id) => Resources.Load<TextAsset>("Smichov/" + id)
            ?? throw new InvalidOperationException("Missing Smíchov data file " + id);

        IEnumerator Start()
        {
            dashboard = new DrivePanel();
            Status = "Preparing the district";
            yield return null;
            while (Progress < Steps)
            {
                try
                {
                    switch (Progress)
                    {
                        case 0:
                            Shader.SetGlobalFloat(BreezeTime, 0);
                            SetScene();
                            art = new MeshLibrary { ObserveFixtures = atmosphere.Collect };
                            string route = Data("Route").text;
                            Map = new FreeDriveMap(route);
                            var streets = Resources.Load<TextAsset>("Names/Streets");
                            if (!streets) throw new InvalidOperationException("Missing street names.");
                            Guide = new RoadGuide(Map, streets.text);
                            var places = Resources.Load<TextAsset>("Names/Places");
                            if (!places) throw new InvalidOperationException("Missing district directory.");
                            Places = new DistrictDirectory(Map, streets.text, places.text);
                            InitChallenges(route);
                            Status = "Following the terrain";
                            break;
                        case 1:
                            ground = new DistrictGround(Data("Ground").bytes);
                            Pin = new DrivePin(Map, ground);
                            Car.SetEnvironment(ground.Sample);
                            Car.SetObstacles(ground.Obstacles);
                            Status = "Laying the tram tracks";
                            break;
                        case 2:
                            art.Load("Smichov/Street", transform);
                            art.Load("Smichov/Details", transform);
                            art.Load("Smichov/Tactile", transform);
                            Status = "Opening the shops at Anděl";
                            break;
                        case 3:
                            art.Load("Architecture/Andel", transform);
                            Status = "Building the neighbourhood";
                            break;
                        case 4:
                            art.Load("Smichov/Houses", transform);
                            art.Load("Smichov/Domovy", transform);
                            art.Load("Smichov/DomovyEdge", transform);
                            art.Load("Smichov/DomovyLife", transform);
                            art.Load("Smichov/RadlickaEdge", transform);
                            art.Load("Smichov/SouthCourt", transform);
                            Status = "Extending the skyline";
                            break;
                        case 5:
                            art.Load("Architecture/Distance", transform);
                            art.Load("Architecture/FarBand", transform);
                            Status = "Hanging the street signs";
                            break;
                        case 6:
                            art.Load("Smichov/Fixtures", transform);
                            art.Load("Smichov/Gardens", transform);
                            art.Load("Smichov/Konvarce", transform);
                            art.Load("Smichov/GardenWindow", transform);
                            art.Load("Smichov/SouthGardens", transform);
                            art.Load("Smichov/Terminal", transform);
                            Status = "Planting the hillside";
                            break;
                        case 7:
                            art.Load("Smichov/Foliage", transform);
                            art.Load("Smichov/Bank", transform);
                            Status = "Parking the cars";
                            break;
                        case 8:
                            art.Load("Fleet/Parked", transform);
                            var lanes = Resources.Load<TextAsset>("Traffic/Lanes");
                            if (!lanes) throw new InvalidOperationException("Missing passing-car data.");
                            vehicles = new StreetVehicles(new StreetTram(art, transform, ground), ground, lanes.text,
                                new StreetTram(art, transform, ground, returnService: true), StreetDensityTiers);
                            vehicles.Traffic.Reactions = true;
                            vehicles.Traffic.Density = DefaultCrowdDensity;
                            junction = new AndelSignals(transform, Resources.Load<Shader>("Shaders/PragueSurface"),
                                                            (x, z) => ground.Sample(x, z).Height);
                            vehicles.Signals(junction.Controller, junction.Occupancy);
                            platformDisplays = new PlatformDisplays(art, transform, ground, vehicles);
                            junctionPlayer = new PlayerJunction(junction.Controller, junction.Occupancy);
                            trafficView = new TrafficView(art, transform, ground, vehicles.Traffic);
                            SetUpTrafficHorns();
                            Car.SetMovingObstacles(vehicles.Boxes);
                            sight = new SightLine(ground.Obstacles, vehicles.Boxes, Data("Overhangs").text,
                                                  Data("CameraTops").text);
                            rig = new DriveCamera(lens, ground, sight);
                            RestoreFeel();
                            var covered = Resources.Load<TextAsset>("Smichov/CoveredLighting");
                            garageBay = CoveredBay.Read(covered ? covered.text : null);
                            shelterLight = new ShelterLight(garageBay);
                            flats = new FlatView(art, lens, transform);
                            flats.RegisterMap(Places);
                            PhotoGuide = new PhotoWalk(Data("PhotoStops").text);
                            foreach (var mark in PhotoGuide.Stops)
                                Places.AddWalkStop(mark.Name, "Photo", new System.Numerics.Vector2(mark.Eye.X, mark.Eye.Z), "foto");
                            photo = new PhotoMode(this, lens, ground, sight, flats.KeepPhoto, PhotoGuide, flats.NotePhoto);
                            SetUpPhotoHunt();
                            Status = "Opening the tram stop";
                            break;
                        case 9:
                            crowd = new StreetCrowd(art, transform, ground, sight, streetPeople: true) { Knockdowns = true, Density = DefaultCrowdDensity };
                            SetUpGrit();
                            walk = new WalkModel(ground, vehicles.Boxes, crowd.Boxes, Data("WalkSteps").text);
                            SetUpHillClimb();
                            seats = new StreetSeats(Data("Benches").text);
                            foreach (var stop in seats.Featured)
                                Places.AddWalkStop(stop.name, "Bench", stop.feet, "lavička");
                            Places.AddWalkStop(TramVisit.Stop, "Tram", TramVisit.Pin, "tramvaj");
                            Places.AddWalkStop(TramVisit.ReturnStop, "Tram", TramVisit.ReturnPin, "tramvaj");
                            Places.AddWalkStop(PlayerJunction.SouthStop, "Crossing", junctionPlayer.Pin, "tlačítko");
                            cabinTrack = new TramCabinTrack(Resources.Load<TextAsset>("Transit/Track").text);
                            returnCabinTrack = new TramCabinTrack(Resources.Load<TextAsset>("Transit/ReturnTrack").text);
                            Places.Find("");
                            Status = "Preparing the cars";
                            break;
                        case 10:
                            vltava = new GtView(art, transform);
                            RestorePreferences();
                            skids = new GtSkidView(transform, ground);
                            ResetTo(Map.Starts[0]);
                            LoadParkingMemory();
                            StartInPresentDayCar();
                            rig.Opening(Ride);
                            Status = "Anděl";
                            break;
                        case 11:
                            dashboard.LoadMap();
                            State = Mode.Ready;
                            break;
                    }
                    Progress++;
                }
                catch (Exception error)
                {
                    State = Mode.Error;
                    Status = error.Message;
                    Debug.LogException(error);
                }
                if (State == Mode.Error) yield break;
                yield return null;
            }
        }

        void ResetTo(FreeDriveMap.Place p)
        {
            EndReplay(interrupted: true, resumeAudio: false);
            ResetParkingStop();
            CancelWalkBack();
            Challenges.Invalidate(Car, teleported: true);
            flats.CancelPrintChoice();
            flats.Exit();
            CloseGt();
            seats.Reset();
            visit.Reset();
            stopRequest.Clear();
            if (sound) sound.ResetListener();
            hornEngaged = false;
            walk.Reset();
            walkingDrag = waitForRelease = false;
            gt.SetOccupied(true);
            Car.Reset(p.X, p.Z, p.Yaw);
            Presentation.Snap(Car);
            Guide.Reset();
            skids.Reset();
            junction.Reset();
            junctionPlayer.Reset();
            junction.Tick(0, false, SignalDaylight);
            vehicles.MakeRoom(Car);
            MakeRoomHillClimb();
            platformDisplays.Reset();
            trafficView.Sync(DriveTime);
            crowd.Rain = rain;
            crowd.Reset(Car);
            Street = Map.Closest(Car.X, Car.Z);
            Guide.Update(Car.X, Car.Z, Car.Yaw, Car.Speed, Street);
            Places.RetargetFlat(Pin, false);
            Pin.Update(Car.X, Car.Z, false);
            frames.Reset();
            FrameTimes = default;
            fpsFrames = 0;
            fpsTime = SpeedFps = 0;
            rig.Snap(Ride);
            signals = default;
            PlaceCar(false, false);
            RecordReplayReset();
        }

        // The windscreen follows the drawn car across roof edges, including
        // the first frame after a recovery or swap. Tyre grip stays on Car.
        void PlaceCar(bool left, bool right)
        {
            float glassRain = ShowerField.GlassRain(rain, sight.Overhangs, Ride);
            gt.SetRain(glassRain, DriveTime, Car.Speed);
            gt.Place(Car, Ride, ground, Lights, left, right);
        }

        internal void UpdatePin()
        {
            Challenges.Select(Pin.Active ? Pin.Name : null);
            bool? atEntrance = null;
            if (OnTram)
            {
                Pin.Update(PlayerX, PlayerZ, true, false);
                return;
            }
            if (OnFoot && Pin.Active && (Pin.Name == TramVisit.Stop || Pin.Name == TramVisit.ReturnStop))
                atEntrance = !Indoors && TramVisit.AtStop(walk, Pin.Name == TramVisit.ReturnStop);
            if (OnFoot && Pin.Active && Pin.Name == HillGarage.Name)
                atEntrance = !Indoors && HillGarage.AtEntrance(PlayerX, PlayerZ);
            if (OnFoot && Pin.Active && Places.TryEntrance(Pin.Name, out var flat))
                atEntrance = flats.AtLanding(walk, flat.Door);
            if (OnFoot && Pin.Active && !Indoors && !atEntrance.HasValue)
                atEntrance = seats.Reached(Pin.Name, walk);
            if (OnFoot && Pin.Active && PhotoGuide.Find(Pin.Name) is PhotoWalk.Stop mark)
                atEntrance = Picture == mark;
            Pin.Update(PlayerX, PlayerZ, OnFoot, atEntrance);
        }

        void Follow(float dt)
        {
            if (OnTram)
            {
                FollowPassenger();
                return;
            }
            if (OnFoot)
            {
                gt.SetSeat(false);
                var p = Person;
                var eye = WalkingEye;
                lens.transform.SetPositionAndRotation(new Vector3(eye.X, eye.Y, eye.Z),
                    Quaternion.Euler(p.Pitch, p.Yaw, 0));
                lens.fieldOfView = 67;
                return;
            }
            rig.Follow(Car, Ride, dt, Held(KeyCode.B));
            // A look back from the seat is an exterior view. Restore the
            // shell in the same frame as the camera and sound transition.
            gt.SetSeat(rig.Seat);
        }

        void CloseGt()
        {
            door = default;
            if (!gt.HasDoors) return;
            gt.SetDoor(false, 0);
            gt.SetDoor(true, 0);
        }

        void MoveDoor(float dt)
        {
            if (!door.Active) return;
            if (!OnFoot || Indoors || InTransit) { CloseGt(); return; }
            bool near = walk.TryGetGtDoor(out bool right, out float room, out _) && right == door.Right;
            door.Step(dt, near, near ? room : walk.GtClearance(door.Right));
            gt.SetDoor(door.Right, door.Open);
        }

        void ChangeSeat(bool movingKeyHeld)
        {
            if (OnFoot)
            {
                if (!walk.TryEnter())
                {
                    Show("Move closer to either door of the car");
                    return;
                }
                ResetParkingStop();
                CancelWalkBack();
                CloseGt();
                gt.SetOccupied(true);
                Presentation.Snap(Car); // nothing stepped the car while on foot
                rig.Snap(Ride);
                waitForRelease = movingKeyHeld;
                Show(CarName + "    /    " + rig.Name);
            }
            else
            {
                if (Car.BodySpeed > WalkModel.MaxExitSpeed)
                {
                    Show("Hold Space to stop before getting out");
                    return;
                }
                bool settled = parkingStill >= ParkingSafety.SettledSeconds && Car.BodySpeed <= DriveModel.Stopped;
                if (!walk.TryExit(Car))
                {
                    Show(Pin.Name == HillGarage.Name && HillGarage.AtEntrance(Car.X, Car.Z)
                        ? HillGarage.DoorRoom : "Doors blocked    /    Park in a clearer spot");
                    return;
                }
                ResetParkingStop();
                readyToRemember = settled;
                // Park resets the ride and contacts even while the suspension is settling.
                Presentation.Snap(Car);
                signals = default;
                gt.SetSeat(false);
                gt.SetOccupied(false);
                if (gt.HasDoors && walk.TryGetGtDoor(out bool right, out float room, out _))
                    door.StepOut(right, room);
                PlaceCar(false, false);
                ChallengeExit();
            }
            flats.CancelPrintChoice();
            ClearReplay();
            ResetControllerInput();
            Guide.Reset();
            Street = Map.Closest(PlayerX, PlayerZ);
            Guide.Update(PlayerX, PlayerZ, PlayerYaw, Car.Speed, Street, OnFoot);
            Places.RetargetFlat(Pin, OnFoot);
            if (OnFoot) Places.RetargetWalkStop(Pin);
            UpdatePin();
            skids.Break();
            walkingDrag = false;
            Follow(0);
            Mix();
        }

        internal string CarName => Car.IsSaloon ? "City Saloon" : Car.IsCrossover ? "Crossover" : "Vltava GT";

        // Lazy loading keeps the first startup small. A missing optional car
        // must still leave another valid choice and keep the current car intact.
        bool EnsureCar(VehicleBody requested)
        {
            if (requested == VehicleBody.Gt) return true;
            bool small = requested == VehicleBody.Saloon;
            if (small ? saloon != null : crossover != null) return true;
            if (small ? saloonUnavailable : crossoverUnavailable) return false;
            var mount = Child(small ? "City saloon" : "Crossover");
            try
            {
                var view = new GtView(art, mount.transform, requested);
                if (small) saloon = view;
                else crossover = view;
                return true;
            }
            catch (Exception error)
            {
                if (small) saloonUnavailable = true;
                else crossoverUnavailable = true;
                mount.SetActive(false);
                Destroy(mount);
                Debug.LogException(error);
                return false;
            }
        }

        static VehicleBody NextCar(VehicleBody current) => current == VehicleBody.Gt ? VehicleBody.Crossover
            : current == VehicleBody.Crossover ? VehicleBody.Saloon : VehicleBody.Gt;

        bool SwitchVehicle(bool movingKeyHeld, VehicleBody? requested = null)
        {
            if (Car.BodySpeed > WalkModel.MaxExitSpeed)
            {
                Show("Hold Space to stop before changing cars");
                return false;
            }
            var previous = gt;
            VehicleBody choice = requested ?? NextCar(Car.Body);
            if (choice == Car.Body) return false;
            string reason = null;
            if (!EnsureCar(choice)) reason = choice == VehicleBody.Saloon ? "Saloon unavailable" : "Crossover unavailable";
            else if (!Car.TrySwitchVehicle(choice)) reason = "Saloon needs more room";
            if (reason != null)
            {
                // A saved parking spot must restore exactly the requested car.
                // Free selection can skip a longer body blocked by a close wall.
                choice = NextCar(choice);
                if (requested.HasValue || choice == Car.Body || !EnsureCar(choice) || !Car.TrySwitchVehicle(choice))
                {
                    Show(reason);
                    return false;
                }
            }
            ResetParkingStop();
            ClearReplay();
            Presentation.Snap(Car); // new body and wheelbase
            CancelWalkBack();
            ChallengeVehicleChanged(Car.Body == VehicleBody.Gt);
            previous.SetSeat(false);
            previous.SetActive(false);
            CloseGt();
            gt.SetActive(true);
            gt.SetOccupied(true);
            signals = default;
            ResetControllerInput();
            waitForRelease = movingKeyHeld;
            skids.Break();
            rig.Snap(Ride);
            PlaceCar(false, false);
            Follow(0);
            Mix();
            Show(CarName + "    /    " + (reason ?? rig.Name));
            return true;
        }

        internal void Drive()
        {
            if (State == Mode.Map) ReturnWalk?.Inspect(walk);
            dashboard.CloseExplorer();
            ResetControllerInput();
            State = Mode.Driving;
            skipFrame = true;
            if (sound == null)
            {
                sound = Child("Vltava GT stereo").AddComponent<DriveSound>();
                sound.BindCrossing(junction.Controller);
                rig.Snap(Ride);
            }
            Follow(0);
            Mix();
        }

        internal void Travel(int destination)
        {
            ResetTo(Map.Starts[destination]);
            Drive();
            Show(Destinations[destination]);
        }

        internal void Recover()
        {
            ResetTo(Map.Recover(Car.X, Car.Z, Car.Yaw));
            Drive();
            Show("Back on " + Street.Name);
        }

        internal void ToggleMap()
        {
            dashboard.CloseExplorer();
            ParkingNotice = "";
            ResetControllerInput();
            if (State == Mode.Map)
            {
                if (pausedFromTitle) State = Mode.Ready;
                else Drive();
            }
            else if (State == Mode.Driving || State == Mode.Ready)
            {
                if (flats?.ClosePrintInteraction() == true) messageLeft = 0;
                pausedFromTitle = State == Mode.Ready;
                walkingDrag = false;
                rig.CancelDrag();
                skids.Break();
                FrameTimes = frames.Snapshot();
                State = Mode.Map;
            }
            Mix();
        }

        internal void ToggleController()
        {
            if (!WindowsXboxInput.Supported) return;
            useController = !useController;
            ResetControllerInput();
            Show(useController ? "Xbox controls on    /    Release sticks and triggers" : "Xbox controls off");
        }

        // Null keeps the editor, smoke runs and unavailable storage isolated.
        string savedPreferences;

        void RestorePreferences()
        {
#if UNITY_STANDALONE && !UNITY_EDITOR && !UNITY_INCLUDE_TESTS
            if (Application.isBatchMode || Array.IndexOf(Environment.GetCommandLineArgs(), "--prague-smoke") >= 0)
                return;
            try
            {
                PhotoGuide.Restore(PlayerPrefs.GetInt(PhotoWalk.Key, 0));
                var prefs = DrivePreferences.Decode(PlayerPrefs.GetString(DrivePreferences.Key), GtPaint.Count);
                Levels = prefs.Levels;
                Muted = prefs.Muted;
                vltava.SetPaint(prefs.Paint);
                if (prefs.Gloves) vltava.ToggleGloves();
                savedPreferences = prefs.Encode();
            }
            catch (PlayerPrefsException)
            {
                Debug.LogWarning("Could not read local preferences. Using defaults for this session.");
            }
#endif
        }

        void RememberPreferences()
        {
            if (savedPreferences == null) return;
            string value = new DrivePreferences(Levels, Muted, vltava.Paint, vltava.Gloves).Encode();
            if (value == savedPreferences) return;
            try
            {
                // Unity flushes on normal quit. Avoid a disk flush for every slider step.
                PlayerPrefs.SetString(DrivePreferences.Key, value);
                savedPreferences = value;
            }
            catch (PlayerPrefsException)
            {
                savedPreferences = null;
                Debug.LogWarning("Local preferences unavailable. Changes apply for this session.");
            }
        }

        internal void ToggleSound()
        {
            Muted = !Muted;
            RememberPreferences();
            Show(Muted ? "Sound off" : "Sound on");
            Mix();
        }

        internal void SetLevels(MixLevels levels)
        {
            Levels = levels;
            RememberPreferences();
            Mix();
        }

        internal void Quit()
        {
#if UNITY_EDITOR
            UnityEditor.EditorApplication.isPlaying = false;
#else
            Application.Quit();
#endif
        }

        void OnApplicationFocus(bool focus)
        {
            ResetControllerInput();
            dashboard?.CancelMapInput();
            lostFocus = !focus;
            if (!focus) PausePlay();
        }

        void OnApplicationPause(bool pause)
        {
            ResetControllerInput();
            dashboard?.CancelMapInput();
            if (pause) PausePlay();
        }

        void PausePlay()
        {
            EndReplay(interrupted: true, resumeAudio: false);
            if (State == Mode.Photo) LeavePhoto(true);
            else if (State == Mode.Driving) ToggleMap();
        }

        void LeavePhoto(bool pause)
        {
            ResetControllerInput();
            photo.End();
            gt.SetSeat(InSeat);
            // A lens adjustment or the shutter should never move the GT.
            holdLensKeys = Held(KeyCode.W) || Held(KeyCode.S);
            holdShutter = Held(KeyCode.Space);
            State = Mode.Driving;
            skipFrame = true;
            if (pause) ToggleMap();
            else Mix();
        }

        void Show(string text)
        {
            message = text;
            messageLeft = 2.45f;
        }

        // Semicolon (;): distant city bed, day birds, night dogs and sirens. On by default.
        internal bool CityAmbienceOn { get; private set; } = true;
        void ToggleCityAmbience()
        {
            CityAmbienceOn = !CityAmbienceOn;
            Show(CityAmbienceOn ? "City ambience on" : "City ambience off");
            Mix();
        }

        void Mix(float stepSeconds = 0)
        {
            if (!CanHorn) hornEngaged = false;
            if (!sound) return;
            bool paused = lostFocus || State != Mode.Driving;
            if (Radio) Radio.Mix(Muted || Indoors || OnTram, paused, OnFoot, CarDistance, Levels);
            if (flats.Stereo) flats.Stereo.Mix(Muted || !Indoors || InPrintShop || InCafe, paused, false, 0, Levels);
            sound.Cockpit = !OnFoot && rig.InteriorSound;
            sound.City = CityAmbienceOn;
            sound.Morning = LightPreset == PragueAtmosphere.Look.Morning && !Raining;
            // DriveSynth converts the master fader to linear gain with v^1.5.
            var p = Person;
            float rainCover = 0, roadCover = 0;
            if (rain > 0)
            {
                var listener = lens.transform.position;
                if (!Indoors) rainCover = ShowerField.CoverAt(sight.Overhangs, listener.x, listener.y, listener.z);
                if (!OnFoot) roadCover = ShowerField.WheelCover(sight.Overhangs, Car);
            }
            sound.Volume = Muted ? 0 : (Indoors ? .44f : .80f) * (Receiver ? Mathf.Pow(Receiver.DriveGain, 2f / 3f) : 1);
            flats.MixVent(sound.Volume, Levels, paused);
            flats.MixLocker(sound.Volume, Levels, paused, OnFoot && !Indoors && !InTransit);
            MixTrafficHorns(Indoors ? 0 : sound.Volume, Levels, paused);
            sound.UpdateDrive(Car, PlayerHorn, paused, vehicles.Tram,
                              lens.transform, vehicles.Traffic, stepSeconds,
                              OnTram ? new WalkListener(PlayerX, PlayerZ, 0, p.Distance, p.Surface) :
                              OnFoot ? new WalkListener(p.X, p.Z, p.Speed, p.Distance, p.Surface, flats.Surface) : default,
                              Levels, rain, InSeat ? gt.WiperSpeed : 0, LeftBlink || RightBlink, crowd,
                              gt.DoorOpen(false), gt.DoorOpen(true), Indoors, PassengerSound, rainCover, roadCover, garageBay,
                              sight, SignalDaylight,
                              returnTram: vehicles.ReturnTram, passengerTram: PassengerTram,
                              roomEnclosure: flats.RoomEnclosure);
        }

        internal static bool Pressed(KeyCode key)
        {
#if UNITY_STANDALONE_WIN && !UNITY_EDITOR
            if (PragueSmokeRun.KeyDown == key) return true;
#endif
            return Input.GetKeyDown(key);
        }

        void Update()
        {
            if (lostFocus || State == Mode.Loading || State == Mode.Error) return;
            CheckMapKeys();
            if (State != Mode.Photo && State != Mode.Replay && Input.GetKeyDown(KeyCode.F8)) ToggleController();
            XboxDriveInput pad = useController
                ? controller.Read(true, Application.isFocused, Time.realtimeSinceStartupAsDouble) : default;
            bool menu = pad.WasPressed(XboxDriveButtons.Pause) || Input.GetKeyDown(KeyCode.P) || Pressed(KeyCode.M);
            if (ReplayInput(pad, menu)) return;
            ReadKeyboardPedals(out bool go, out bool stop);
            float dt = Mathf.Min(.1f, Time.unscaledDeltaTime);
            var foot = ReadWalkInput(dt, go, stop, menu);
            // Let the walking translator see neutral while replay skips the first live step.
            if (State == Mode.Driving && replay != null && replay.LiveSeconds(1) == 0) return;
            UpdateHorn();
            StepWalkBack();
            if (State == Mode.Map && dashboard.ExploreKeys(this, menu,
                pad.WasPressed(XboxDriveButtons.Pause), pad.WasPressed(XboxDriveButtons.Accept),
                foot.Has(WalkCommand.WalkBack))) return;
            if (State == Mode.Map && dashboard.MixKeys(this)) return;
            if (State == Mode.Map && !dashboard.Mixing && WalkBackAvailable &&
                (Input.GetKeyDown(KeyCode.Home) || foot.Has(WalkCommand.WalkBack)))
            {
                ToggleWalkBack();
                return;
            }
            if (State == Mode.Photo)
            {
                if (menu) LeavePhoto(true);
                else if (Pressed(KeyCode.Escape) || Pressed(KeyCode.U) || foot.Has(WalkCommand.LeavePhoto)) LeavePhoto(false);
                else photo.Tick((Held(KeyCode.W) ? 1 : 0) - (Held(KeyCode.S) ? 1 : 0),
                                (Held(KeyCode.E) ? 1 : 0) - (Held(KeyCode.Q) ? 1 : 0), foot, PadReady);
                return;
            }
            if (State == Mode.Driving && (Pressed(KeyCode.Escape) || foot.Has(WalkCommand.Cancel)))
            {
                if (flats.CloseShopInspection() || flats.CloseDeskSheet())
                {
                    messageLeft = 0;
                    return;
                }
                if (flats.CancelPrintChoice())
                {
                    Show("Print choice cancelled");
                    return;
                }
            }
            if (menu || Input.GetKeyDown(KeyCode.Escape))
            {
                ToggleMap();
                return;
            }
            if (State != Mode.Map && Input.GetKeyDown(KeyCode.F2))
            {
                ToggleMap();
                dashboard.OpenMix(true);
                return;
            }
            if (State == Mode.Driving && !visit.Busy && (Pressed(KeyCode.U) || foot.Has(WalkCommand.Photo)))
            {
                if (flats.ClosePrintInteraction()) messageLeft = 0;
                CancelWalkBack();
                ResetControllerInput();
                photo.Begin(Ride, OnFoot, Picture, OnTram);
                gt.SetSeat(false);
                skids.Break();
                rig.CancelDrag();
                walkingDrag = false;
                State = Mode.Photo;
                Mix();
                return;
            }
            if (Input.GetKeyDown(KeyCode.V)) ToggleSound();
            if (Input.GetKeyDown(KeyCode.Y)) ChangeWeather();
            if (Input.GetKeyDown(KeyCode.F3)) ToggleRain();
            if (Input.GetKeyDown(KeyCode.Semicolon)) ToggleCityAmbience();
            if (Input.GetKeyDown(KeyCode.F6)) CycleTrafficTemper();
            if (Input.GetKeyDown(KeyCode.F7)) CycleStreetDensity();
            if (Input.GetKeyDown(KeyCode.F10)) ToggleGrit();
            FeelKeys();
            if (Input.GetKeyDown(KeyCode.F11) && flats != null) Show(flats.TogglePhotoJob());
            if (Input.GetKeyDown(KeyCode.K))
            {
                cameraData.renderPostProcessing = !cameraData.renderPostProcessing;
                Show(cameraData.renderPostProcessing ? "Cinematic lens" : "Clear lens");
            }
            if (Input.GetKeyDown(KeyCode.F4)) Show(present.Toggle());
            if (Input.GetKeyDown(KeyCode.F12)) Show("Picture quality: " + quality.Cycle());
            for (int i = 0; i < Destinations.Length; i++)
            {
                if (!Input.GetKeyDown((KeyCode)((int)KeyCode.Alpha1 + i))) continue;
                Travel(i);
                return;
            }
            // While the live scene is on foot, A and X belong to that
            // context. A still resumes, and X can still recover, from the map.
            if (State == Mode.Driving && OnFoot) pad = pad.PauseOnly();
            bool accept = Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter)
                || pad.WasPressed(XboxDriveButtons.Accept);
            bool recover = Pressed(KeyCode.X) || pad.WasPressed(XboxDriveButtons.Recover);
            bool changeSeat = Pressed(KeyCode.F) || foot.Has(WalkCommand.ChangeSeat);
            if (ParkingKeys(pad)) return;
            if (State == Mode.Ready && CanContinueParking && (recover || Pressed(KeyCode.R)))
            {
                Drive();
                return;
            }
            if (State == Mode.Ready && accept && CanContinueParking)
            {
                ContinueFromTitle();
                return;
            }
            if (State == Mode.Ready && (go || stop || accept || changeSeat))
            {
                Drive();
                pad = default;
                accept = false;
            }
            if (State == Mode.Map && accept) { Drive(); return; }
            if (State == Mode.Map && recover) { Recover(); return; }
            if (State != Mode.Driving) return;
            if (recover) { Recover(); return; }
            if (Input.GetKeyDown(KeyCode.R)) { Travel(0); return; }
            if (accept && AcceptChallenge()) return;
            if (Pressed(KeyCode.Tab)) HideHud = !HideHud;
            if (seats.Active && (foot.Has(WalkCommand.Rise) || changeSeat || Pressed(KeyCode.E) || Pressed(KeyCode.W) ||
                Pressed(KeyCode.S) || Pressed(KeyCode.A) || Pressed(KeyCode.D) ||
                Pressed(KeyCode.UpArrow) || Pressed(KeyCode.DownArrow)))
            {
                if (seats.Resting && !seats.Rise(walk)) Show(BlockedBench);
                return;
            }
            bool interact = Pressed(KeyCode.E) || foot.Has(WalkCommand.Interact);
            bool choosePrint = Indoors && foot.Has(WalkCommand.ChooseShopPrint);
            if (OnFoot && !Indoors && !seats.Active) TramInput(interact, Pressed(KeyCode.C) || foot.Has(WalkCommand.TramView));
            if (InTransit) changeSeat = false;
            if (OnFoot && !InTransit && (interact || choosePrint) && (Indoors || PlatformTram == null))
            {
                bool chooseShopPrint = Held(KeyCode.LeftShift) || Held(KeyCode.RightShift);
                string result = choosePrint ? flats.UseControllerPrint() : flats.Use(walk, Car, sound, chooseShopPrint);
                if (result.Length > 0)
                {
                    if (Indoors)
                    {
                        CancelWalkBack();
                        CloseGt();
                    }
                    walkingDrag = false;
                    if (ChoosingPrint) messageLeft = 0;
                    else Show(result);
                    Follow(0);
                    Mix();
                    return;
                }
                if (choosePrint) return;
                if (gt.HasDoors && walk.TryGetGtDoor(out bool right, out float room, out _))
                {
                    if (!door.Toggle(right, room)) Show(DoorBlocked);
                    else gt.SetDoor(!right, 0);
                }
                else if (seats.Sit(walk))
                {
                    CloseGt();
                    walkingDrag = false;
                    messageLeft = 0;
                }
                else if (junctionPlayer.Press(walk.X, walk.Z))
                {
                    Show(junctionPlayer.FootHint(walk.X, walk.Z));
                }
                else if (!seats.Active && !CanEnter && !TramVisit.NearReturn(walk) &&
                         flats.TryUseLocker(walk, chooseShopPrint, out string locker))
                    Show(locker);
            }
            if (Indoors && changeSeat) { Show("Return to the entrance and press " + InteractKey + " to leave"); return; }
            if (changeSeat) { ChangeSeat(go || stop); return; }
            if (!OnFoot && Pressed(KeyCode.F5) && SwitchVehicle(go || stop)) return;
            if (Indoors && (Pressed(KeyCode.T) || foot.Has(WalkCommand.Next)))
            {
                if (ChoosingWallPrint) flats.NextWallPrint();
                else if (InPrintShop)
                {
                    string next = flats.NextShopPhoto();
                    if (!ChoosingPrint) Show(next);
                }
                else if (InCafe) Show(flats.NextCafeItem());
                else Show(flats.Music(false));
            }
            else if (Indoors && !InPrintShop && !InCafe && (Pressed(KeyCode.N) || foot.Has(WalkCommand.Music))) Show(flats.Music(true));
            if (!OnFoot && Input.GetKeyDown(KeyCode.Z))
            {
                if (Car.BodySpeed <= WalkModel.MaxExitSpeed)
                {
                    Show(gt.CyclePaint());
                    ClearReplay();
                    if (Car.Body == VehicleBody.Gt) RememberPreferences();
                }
                else Show("Hold Space to stop before changing paint");
            }
            if (!OnFoot && Input.GetKeyDown(KeyCode.T))
            {
                if (!Radio) Radio = Child("Valka Radio").AddComponent<CarRadio>();
                Show(Radio.Toggle());
            }
            else if (!OnFoot && Input.GetKeyDown(KeyCode.N))
                Show(Radio && Radio.Powered ? Radio.Next() : "T    Switch on Valka Radio");
            if (Input.GetKeyDown(KeyCode.J))
            {
                Guide.Toggle();
                Show(Guide.Enabled ? "Route hints on" : "Route hints off");
            }
            if (!OnFoot && (Pressed(KeyCode.C) || pad.WasPressed(XboxDriveButtons.Camera)))
            {
                rig.Cycle(Ride);
                Show(rig.Name);
            }
            if (!OnFoot && Car.Body != VehicleBody.Gt && Input.GetKeyDown(KeyCode.O))
                Show("Gloves are available in the GT");
            else if (!OnFoot && Input.GetKeyDown(KeyCode.O))
            {
                Show(vltava.ToggleGloves() ? "Gloves on    /    Driver’s seat" : "Gloves off");
                RememberPreferences();
            }
            else if (!OnFoot && Car.IsSaloon && Input.GetKeyDown(KeyCode.I))
                Show("City Saloon    /    Hold B to look back");
            else if (!OnFoot && Input.GetKeyDown(KeyCode.I))
            {
                liveMirror = !liveMirror;
                Show(liveMirror ? "Live mirror on    /    Driver’s seat" : "Live mirror off");
            }
            if (Input.GetKeyDown(KeyCode.L))
            {
                if (Indoors) Show(flats.ChangeCeiling());
                else { Lights = !Lights; Show(Lights ? "Lights on" : "Lights off"); }
            }

            // Keep the real frame interval separate from the simulation cap.
            // On resume the previous frame belonged to the map or title.
            if (!skipFrame && frames.AddSeconds(Time.unscaledDeltaTime))
            {
                fpsTime += Time.unscaledDeltaTime;
                ++fpsFrames;
            }
            skipFrame = false;
            if (fpsTime >= .5f)
            {
                SpeedFps = fpsFrames / fpsTime;
                fpsFrames = 0;
                fpsTime = 0;
            }
            DriveTime += dt;
            rain = ShowerField.Ramp(rain, Raining, dt);
            Car.Wetness = rain > 0 ? ShowerField.RoadWetness(rain, ShowerField.WheelCover(sight.Overhangs, Car)) : 0;
            Shader.SetGlobalFloat(BreezeTime, DriveTime);
            messageLeft -= dt;
            AdvanceTram(dt);
            var body = OnTram ? default : walk.Body;
            // The clock is advanced only in active play, never on the map or in photo mode.
            if (!OnFoot) junctionPlayer.DriveAt(Car.X, Car.Z, Car.Yaw);
            else if (!Indoors && !InTransit && !seats.Active) junctionPlayer.WalkAt(walk.X, walk.Z);
            else junctionPlayer.Reset();
            junction.Tick(dt, false, SignalDaylight);
            TickGritLight();
            vehicles.Step(Car, dt, body);
            StepHillClimb(dt, body);
            SoundTrafficHorns();
            platformDisplays.Step(dt);
            if (OnTram) stopRequest.Update(PassengerTram.Doors);
            bool handbrake = false;
            float throttle = 0, brake = 0;
            if (OnFoot)
            {
                Walk(dt, foot);
                if (Indoors)
                {
                    flats.Step(dt);
                    string news = flats.TakeNews();
                    if (news.Length > 0) Show(news);
                }
            }
            else
            {
                var controls = pad.WithKeyboard(go, stop,
                    Held(KeyCode.A) || Held(KeyCode.LeftArrow),
                    Held(KeyCode.D) || Held(KeyCode.RightArrow),
                    !holdShutter && Held(KeyCode.Space));
                handbrake = controls.Handbrake;
                // Finish the walking key press before applying either pedal.
                waitForRelease &= controls.Throttle > 0 || controls.Brake > 0;
                throttle = waitForRelease ? 0 : controls.Throttle;
                brake = waitForRelease ? 0 : controls.Brake;
                Car.Step(dt, throttle, brake, controls.Steer, handbrake, Manoeuvring);
                Presentation.Advance(Car, dt);
                TrackParkingStop(dt);
                signals.Update(Car, dt, Input.GetKeyDown(KeyCode.Q), Input.GetKeyDown(KeyCode.E),
                               Input.GetKeyDown(KeyCode.H));
                Trip += Mathf.Abs(Car.Speed) * dt;
            }
            flats.StepLocker(OnFoot && !Indoors && !InTransit && !seats.Active ? walk : null, dt);
            ScoreChallenges(dt);
            trafficView.Sync(DriveTime);
            crowd.Rain = rain;
            crowd.Step(Car, dt, OnTram ? default : walk.Body,
                OnTram ? new System.Numerics.Vector2(PlayerX, PlayerZ) : (System.Numerics.Vector2?)null, AttentionPlayer, lens,
                captureReplay: !OnFoot);
            float hit = crowd.TakeStrike();
            if (hit > 0 && !OnFoot) Car.Strike(hit);
            MoveDoor(dt);
            if (FreeDriveMap.NeedsRecovery(PlayerX, PlayerZ, OnFoot) || !ground.Contains(PlayerX, PlayerZ))
            {
                Recover();
                Show("District edge   /   Returned to " + Street.Name);
                return;
            }
            Street = Map.Closest(PlayerX, PlayerZ);
            Guide.Update(PlayerX, PlayerZ, PlayerYaw, Car.Speed, Street, OnFoot);
            UpdatePin();
            skids.Step(Car, Ride, dt, Time.unscaledDeltaTime, throttle, brake, handbrake);
            PlaceCar(LeftBlink, RightBlink);
            Follow(dt);
            if (!OnFoot) RecordReplay(dt);
            Mix(dt);
        }

        internal void ChangeWeather()
        {
            atmosphere.Cycle();
            if (atmosphere.Current == PragueAtmosphere.Look.Afternoon
                || atmosphere.Current == PragueAtmosphere.Look.Morning) Raining = false;
            Show(Weather);
        }

        internal void ToggleRain()
        {
            // Keep the original dry session light. Do not wet the road or
            // change the sound if this optional shader cannot run.
            if (shower == null)
            {
                try { shower = new StreetShower(transform, ground, sight); }
                catch (InvalidOperationException)
                {
                    RainUnavailable = true;
                    Show("Rain unavailable    /    Keeping current weather");
                    return;
                }
            }
            RainUnavailable = false;
            Raining = !Raining;
            if (Raining && (atmosphere.Current == PragueAtmosphere.Look.Afternoon
                            || atmosphere.Current == PragueAtmosphere.Look.Morning))
                atmosphere.Apply(PragueAtmosphere.Look.Overcast);
            Show(Weather);
        }

        void LateUpdate()
        {
            if (lens) vehicles?.DrawPassengers(lens.transform.position, State == Mode.Photo);
            if (State == Mode.Replay)
            {
                ReplayLighting(replay.Frame);
                UpdateMirrors();
                return;
            }
            flats?.Sync();
            if (lens)
            {
                shelterLight?.Update(lens.transform.position);
                atmosphere?.UpdateLights(lens.transform.position, Ride, Lights);
            }
            if (sky && atmosphere != null) sky.SetFloat(CloudCoverage, atmosphere.Coverage(rain));
            var coach = PassengerTram;
            shower?.Sync(lens, Car, Ride, DriveTime, InPrintShop || InCafe ? 0 : rain, coach?.Saloon,
                         coach?.Speed ?? 0, coach != null);
            UpdateMirrors();
        }

        void UpdateMirrors()
        {
            bool capture = liveMirror && State == Mode.Driving && InSeat && !Car.IsSaloon;
            bool gtReady = vltava?.UpdateMirror(lens, capture && !Car.IsCrossover) ?? true;
            bool crossReady = crossover?.UpdateMirror(lens, capture && Car.IsCrossover) ?? true;
            if (capture && !(Car.IsCrossover ? crossReady : gtReady))
            {
                liveMirror = false;
                Show("Live mirror unavailable    /    Using street reflections");
            }
        }

        void OnGUI()
        {
            if (State == Mode.Photo) photo.Draw();
            else dashboard?.Draw(this);
            if (State == Mode.Driving && visit.Cover > 0) DrawTransfer();
        }

        void OnDisable()
        {
            vltava?.UpdateMirror(lens, false);
            crossover?.UpdateMirror(lens, false);
            EndReplay(interrupted: true, resumeAudio: false);
            CancelWalkBack();
            shelterLight?.Suspend();
            if (State == Mode.Photo) LeavePhoto(true);
            if (Indoors)
            {
                flats.Exit();
                if (lens) Follow(0);
            }
            FlatView.ClearWindow();
        }

        void OnDestroy()
        {
            Shader.SetGlobalFloat(BreezeTime, 0);
            shower?.Dispose();
            skids?.Dispose();
            shelterLight?.Dispose();
            present?.Dispose();
            quality?.Dispose();
            atmosphere?.Dispose();
            flats?.Dispose();
            crowd?.Dispose();
            grit?.Dispose();
            junction?.Dispose();
            trafficView?.Dispose();
            DisposeHillClimb();
            art?.Dispose();
            if (film)
            {
                foreach (var component in film.components)
                    if (component) Destroy(component);
                Destroy(film);
            }
            if (sky)
            {
                if (RenderSettings.skybox == sky) RenderSettings.skybox = null;
                Destroy(sky);
            }
        }
    }
}
