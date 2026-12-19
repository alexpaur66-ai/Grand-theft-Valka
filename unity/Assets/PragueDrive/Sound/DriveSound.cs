using System;
using PragueDrive.Signals;
using UnityEngine;

namespace PragueDrive
{
    /// <summary>
    /// Attach to a dedicated child of the player. Drive it once per frame,
    /// including when paused. Requires one active AudioListener in the scene.
    /// </summary>
    [RequireComponent(typeof(AudioSource))]
    [DisallowMultipleComponent]
    public sealed class DriveSound : MonoBehaviour
    {
        [Range(0, 1)] public float Volume = .8f;
        public bool Cockpit;
        // PragueGame sets this while the dry Morning look is active.
        public bool Morning;
        // City ambience layer (; (semicolon) in the game); default off here.
        public bool City;
        CityClockScore clock;
        SignalController junction;
        int walkSouth = -1;
        WalkCueTracker walkCue;

        internal void BindCrossing(SignalController controller)
        {
            junction = controller;
            walkSouth = controller?.Plan.Index("WalkSouth") ?? -1;
            walkCue.Reset();
        }
        uint scene;

        internal void ResetListener()
        {
            clock = default;
            walkCue.Reset();
            scene = unchecked(scene + 1);
        }

        // Negative values select the model's tire contact automatically.
        // Explicit weights override the four automatically sampled tires.
        public float Cobbles = -1, Paving = -1, Grass = -1, Gravel = -1;
        public void SetSurfaceMix(float cobbles, float paving, float grass = 0, float gravel = 0)
        {
            Cobbles = cobbles;
            Paving = paving;
            Grass = grass;
            Gravel = gravel;
        }

        sealed class Stream
        {
            public readonly DriveMailbox Mailbox = new DriveMailbox();
            public readonly DriveSynth Synth;
            public Stream(int rate, bool ignition) { Synth = new DriveSynth(rate, ignition); }
        }

        volatile Stream playback;
        AudioSource source;
        AudioClip silence;
        bool started;
        WheelRails rails;
        WalkAcoustics footsteps;

        void OnEnable()
        {
            var outward = Resources.Load<TextAsset>("Transit/Track");
            var returning = Resources.Load<TextAsset>("Transit/ReturnTrack");
            var radlicka = Resources.Load<TextAsset>("Transit/RadlickaOpposite");
            rails = new WheelRails(new RailCrossings(outward.text), new RailCrossings(returning.text),
                                   new RailCrossings(radlicka.text));
            source = GetComponent<AudioSource>();
            AudioSettings.OnAudioConfigurationChanged += Configure;
            Configure(false);
        }

        void Configure(bool deviceWasChanged)
        {
            // Generated clips can be discarded by Unity on a device reset.
            // Recreate both the silent carrier and the sample-rate-specific DSP.
            Release();
            int rate = AudioSettings.outputSampleRate;
            if (rate <= 0) return;
            rails.Step(null, 0, true);
            footsteps = default;
            playback = new Stream(rate, !started);
            silence = AudioClip.Create("GT stereo carrier", 4096, 2, rate, false);
            source.playOnAwake = false;
            source.spatialBlend = 0;
            source.dopplerLevel = 0;
            source.priority = 16;
            source.clip = silence;
            source.loop = true;
            source.Play();
        }

        void OnDisable()
        {
            AudioSettings.OnAudioConfigurationChanged -= Configure;
            Release();
        }

        void Release()
        {
            playback = null;
            if (source && source.clip == silence)
            {
                source.Stop();
                source.clip = null;
            }
            if (silence) Destroy(silence);
            silence = null;
        }

        // Supply the simulation dt after Car.Step. Publish a zero-step frame
        // on travel, recovery or resume to prime wheel positions silently.
        internal void UpdateDrive(DriveModel car, bool hornHeld, bool paused, StreetTram tram,
                                  Transform listener, StreetTraffic traffic = null, float stepSeconds = 0,
                                  WalkListener walk = default, MixLevels levels = default, float rain = 0,
                                  float wiperSpeed = 0, bool indicatorLit = false, StreetCrowd crowd = null,
                                  float leftDoor = 0, float rightDoor = 0, bool indoor = false,
                                  TramCabinInput tramCabin = default, float rainCover = 0, float roadCover = 0,
                                  CoveredBay bay = default, SightLine sight = null, float daylight = 1,
                                  StreetTram returnTram = null, StreetTram passengerTram = null,
                                  float roomEnclosure = 1)
        {
            var stream = playback;
            if (stream == null) return;
            bool riding = tramCabin.Active;
            var frame = DriveFrame.FromCar(car, Volume, Cockpit && !riding, hornHeld && !riding, paused);
            frame.Levels = levels;
            frame.Rain = rain;
            frame.RainCover = rainCover;
            frame.RainRoadCover = roadCover;
            frame.WiperSpeed = wiperSpeed;
            frame.IndicatorLit = indicatorLit;
            frame.Rails = rails.Step(walk.Active || riding ? null : car, stepSeconds, frame.Paused || Volume <= 0);
            Vector3 at = listener.position, right = listener.right;
            frame.Garage.Blocked = indoor || riding;
            if (!frame.Garage.Blocked)
            {
                float enclosed = bay.EnclosureAt(at.x, at.y, at.z);
                if (enclosed > 0)
                {
                    frame.Garage.Listener = enclosed;
                    frame.Garage.Across = bay.Across(right.x, right.z);
                    if (car != null)
                    {
                        float heading = car.Yaw * Mathf.Deg2Rad;
                        frame.Garage.Motor = bay.EnclosureAt(car.X + .9f * Mathf.Sin(heading), car.BodyHeight + .57f,
                                                           car.Z + .9f * Mathf.Cos(heading));
                        frame.Garage.Doors = bay.EnclosureAt(car.X, car.BodyHeight + .86f, car.Z);
                    }
                }
            }
            // On foot or in a car, an enclosed passage adds a stone tail to the shoes.
            frame.Passage = frame.Garage.Blocked ? 0 : PragueGame.PassageDepthAt(at.x, at.z);
            var coach = (passengerTram ?? tram).Boxes[0];
            bool returning = returnTram != null && returnTram != tram && passengerTram == returnTram;
            frame.TramCabin = tramCabin.At(coach.S, coach.C, right.x, right.z, returning);
            TrafficListener ears = default;
            if (walk.Active && !riding && car != null)
            {
                at.x = walk.X;
                at.z = walk.Z;
                ears = footsteps.Update(ref frame, car, walk, right.x, right.z, stepSeconds);
            }
            else footsteps.Stop();
            frame.SetDistrict(walk.Active || riding || car == null ? at.y : car.BodyHeight, at.x, at.z, right.x, right.z);
            frame.Scene = scene;
            frame.Clock = CityClockListener.At(CityClockListener.VysehradX, CityClockListener.VysehradY,
                CityClockListener.VysehradZ, at.x, at.y, at.z, right.x, right.z, indoor || Cockpit || riding ? 1 : 0);
            frame.Chime = clock.Step(paused ? 0 : stepSeconds, frame.Clock.Delay);
            // PragueGame advances the junction before publishing the audio frame.
            // Read its live lamp even while the ambience fader is down.
            walkCue.Update(WalkCueTracker.From(junction, walkSouth), stepSeconds, paused);
            float closed = HillCourtsAcoustics.Enclosure(indoor || riding, Cockpit, leftDoor, rightDoor);
            if (indoor && !riding) closed *= roomEnclosure;
            frame.WalkSignal = WalkSignalListener.At(walkCue, at.x, at.z, right.x, right.z, closed);
            frame.Morning = MorningListener.At(Morning, rain, at.x, at.z, right.x, right.z, closed);
            frame.City = CityAmbienceListener.At(City, Morning, daylight, rain, at.x, at.z, right.x, right.z, closed);
            if (!paused && Volume > 0 && levels[MixBus.Ambience] > 0 && levels[MixBus.Master] > 0)
            {
                frame.HillCourts = HillCourtsAcoustics.At(at.x, at.y, at.z, right.x, right.z, closed, rain, daylight, sight);
            }
            if (car != null)
            {
                // The saloon packet sets CarDoorBody.Saloon here once it is drivable.
                frame.DoorBody = car.IsCrossover ? CarDoorBody.Crossover : CarDoorBody.Gt;
                frame.GtDoors = CarDoorListener.At(frame.DoorBody, leftDoor, rightDoor, car.X, car.Z, car.Yaw,
                    at.x, at.z, right.x, right.z);
            }
            if (crowd != null && !paused && Volume > 0)
                frame.Murmur = crowd.Conversations(at.x, at.z, right.x, right.z);
            void HearTram(StreetTram source, out TramExterior exterior, out TramDoorListener doors)
            {
                var body = source.Boxes[0];
                exterior = TramExterior.At(source.X - at.x, source.Z - at.z, right.x, right.z,
                                           source.Speed, source.Bell, source.Braking, source.X, source.Z, source.DriveEffort);
                doors = TramDoorListener.At(source.Doors, source.X, source.Z, body.S, body.C,
                                             at.x, at.z, right.x, right.z);
            }
            HearTram(tram, out frame.Tram, out frame.TramDoors);
            if (returnTram != null && returnTram != tram)
                HearTram(returnTram, out frame.ReturnTram, out frame.ReturnTramDoors);
            if (traffic != null && car != null)
            {
                if (riding) ears = new TrafficListener(at.x, at.z, right.x, right.z,
                    Mathf.Atan2(coach.S, coach.C) * Mathf.Rad2Deg, tramCabin.Speed);
                else if (!walk.Active) ears = new TrafficListener(at.x, at.z, right.x, right.z, car.Yaw, car.Speed);
                // Each surveyed lane keeps its voice; with followers it follows
                // whichever car on that lane is nearest the listener.
                PassingCar Hear(int lane)
                {
                    if (lane >= traffic.BaseCount) return default;
                    int i = traffic.FollowerTiers > 0 ? traffic.Voice(lane, at.x, at.z) : lane;
                    return ears.Hear(traffic.Boxes[i], traffic.SoundModel(i), traffic.Speed(i), traffic.Braking(i));
                }

                // Stable lane identities, even while a car is offstage.
                frame.Car0 = Hear(0);
                frame.Car1 = Hear(1);
                frame.Car2 = Hear(2);
                frame.Car3 = Hear(3);
                frame.Car4 = Hear(4);
                frame.Car5 = Hear(5);
                frame.Car6 = Hear(6);
                frame.Car7 = Hear(7);
                frame.Car8 = Hear(8);
                frame.Car9 = Hear(9);
                frame.Car10 = Hear(10);
            }
            if (Cobbles >= 0 || Paving >= 0 || Grass >= 0 || Gravel >= 0)
            {
                frame.Cobbles = Cobbles;
                frame.Paving = Paving;
                frame.Grass = Grass;
                frame.Gravel = Gravel;
            }
            stream.Mailbox.Publish(frame, stepSeconds > 0);
            if (!paused && car != null) started = true;
        }

        void OnAudioFilterRead(float[] data, int channels)
        {
            // This callback runs off the main thread. Never access the
            // model, Unity objects, Time or AudioSettings from here.
            var stream = playback;
            if (stream == null) Array.Clear(data, 0, data.Length);
            else stream.Synth.Render(data, channels, stream.Mailbox.Read());
        }
    }
}
