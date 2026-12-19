using System;
using System.Numerics;
using System.Threading;

namespace PragueDrive
{
    internal partial struct DriveFrame
    {
        public float Speed, Rpm, Throttle, Slip, Bump, Impact, Volume, Roll;
        public float Cobbles, Paving, Grass, Gravel;
        public float Hill, ValleyPan;
        public BusListener RestingBus;
        internal (float Level, float Pan) BendBird, GateBird;
        public uint DistrictEpoch;
        public (float Level, float Pan, float Colour) Murmur;
        public TramExterior Tram, ReturnTram;
        public uint TramExteriorEpoch;
        public TramCabinInput TramCabin;
        public uint TramCabinEpoch;
        public TramDoorListener TramDoors, ReturnTramDoors;
        public GtDoorListener GtDoors { get; set; }
        /// <summary>Whose doors GtDoors describes; picks the door voicing.</summary>
        public CarDoorBody DoorBody { get; set; }
        public CityClockListener Clock { get; set; }
        public HillCourtsListener HillCourts { get; set; }
        public WalkSignalListener WalkSignal { get; set; }
        // Dry Morning only; default (absent) in every other look.
        public MorningListener Morning { get; set; }
        // The city ambience layer; absent unless the game turns it on.
        public CityAmbienceListener City { get; set; }
        public uint Chime { get; set; }
        public uint Scene { get; set; }
        // Filled by the active vehicle or telemetry replay. A saloon with
        // zero RPM has a stopped motor and may still be rolling.
        public bool Saloon { get; set; }
        // Copy values into the mailbox. The traffic boxes change in place.
        public const int TrafficVoices = 11;
        public PassingCar Car0, Car1, Car2, Car3, Car4, Car5, Car6, Car7, Car8, Car9, Car10;
        public MixLevels Levels;
        public float Rain, WiperSpeed, RainCover, RainRoadCover;
        public RailFrame Rails;
        public SurfaceContact Travel;
        public WalkFrame Walk;
        public GarageFrame Garage;
        // 0 in the open, up to 1 deep inside a mapped passage (PassageField).
        public float Passage { get; set; }
        public int Gear, Tap, RelayClick;
        public bool Braking, Horn, Cockpit, Paused, IndicatorLit, Crossover;

        public static DriveFrame FromCar(DriveModel car, float volume, bool cockpit, bool horn, bool paused)
        {
            if (car == null) return new DriveFrame { Paused = true };
            return new DriveFrame {
                Speed = car.Speed, Rpm = car.Rpm, Throttle = car.Throttle,
                Slip = car.Slip, Bump = car.Bump, Impact = car.Impact,
                Gear = car.Gear, Braking = car.Braking, Roll = car.Roll,
                Volume = volume, Cockpit = cockpit, Horn = horn, Paused = paused,
                Crossover = car.IsCrossover, Saloon = car.IsSaloon,
                Cobbles = car.SurfaceWeight(DriveSurfaceKind.Cobble),
                Paving = car.SurfaceWeight(DriveSurfaceKind.Sidewalk),
                Grass = car.SurfaceWeight(DriveSurfaceKind.Grass),
                Gravel = car.SurfaceWeight(DriveSurfaceKind.Gravel),
                Travel = SurfaceContact.From(car)
            };
        }

        // The line rises from +10 m at Křížová through +24 m on the turn
        // to Na Konvářce and +56 m at Pod Děvínem. Treat the lower junction
        // as a broad source of road noise, softening the centre over 300 m.
        public void SetDistrict(float height, float x, float z, float rightX, float rightZ)
        {
            Hill = Unit((height - 15) / 45);
            float dx = 135 - x, dz = -1084 - z;
            ValleyPan = (dx * rightX + dz * rightZ) / MathF.Sqrt(300 * 300 + dx * dx + dz * dz);
            RestingBus = BusListener.At(x, z, rightX, rightZ);
            SetGardenBirds(x, z, rightX, rightZ);
        }

        // Perspective follows the active listener, including the rear view.
        public void SetTram(float dx, float dz, float rightX, float rightZ,
                            float speed, float bell, bool braking) =>
            Tram = TramExterior.At(dx, dz, rightX, rightZ, speed, bell, braking);

        public void Sanitize()
        {
            Hill = Unit(Hill);
            Murmur.Level = Unit(Murmur.Level);
            Murmur.Pan = Math.Clamp(Finite(Murmur.Pan), -1, 1);
            Murmur.Colour = Unit(Murmur.Colour);
            Rain = Unit(Rain);
            RainCover = Unit(RainCover);
            RainRoadCover = Unit(RainRoadCover);
            WiperSpeed = Cockpit && !Walk.Active && Rain >= .02f
                ? Math.Clamp(Finite(WiperSpeed), -1, 1) : 0;
            ValleyPan = Math.Min(1, Math.Max(-1, Finite(ValleyPan)));
            Walk.Motor = Unit(Walk.Motor);
            Walk.Pan = Math.Min(1, Math.Max(-1, Finite(Walk.Pan)));
            Walk.Force = Unit(Walk.Force);
            Speed = Math.Min(75, Math.Abs(Finite(Speed)));
            Rpm = Math.Max(540, Math.Min(7400, Finite(Rpm)));
            Throttle = Unit(Throttle);
            Slip = Unit(Slip);
            Roll = Math.Min(1, Math.Max(-1, Finite(Roll) / 5));
            Volume = Unit(Volume);
            Bump = Unit(Bump);
            Impact = Unit(Impact);
            Cobbles = Unit(Cobbles);
            Paving = Unit(Paving);
            Grass = Unit(Grass);
            Gravel = Unit(Gravel);
            float sum = Math.Max(1, Cobbles + Paving + Grass + Gravel);
            Cobbles /= sum;
            Paving /= sum;
            Grass /= sum;
            Gravel /= sum;
        }

        static float Unit(float value) => Math.Min(1, Math.Max(0, Finite(value)));
        static float Finite(float value) => float.IsNaN(value) || float.IsInfinity(value) ? 0 : value;
    }

    // One world-space coach, copied to the audio thread by value. The
    // listener-facing pan and distance never depend on the service direction.
    internal readonly struct TramExterior
    {
        public readonly bool Present;
        public readonly float X, Z, Level, Pan, Speed, Bell, Brake, Effort;

        TramExterior(float x, float z, float level, float pan, float speed, float bell, bool braking, float effort)
        {
            Present = true;
            X = x;
            Z = z;
            Level = level;
            Pan = pan;
            Speed = Math.Clamp(Finite(speed), 0, 18);
            Bell = Math.Clamp(Finite(bell), 0, 1);
            Brake = braking ? 1 : 0;
            Effort = Math.Clamp(Finite(effort), -1, 1);
        }

        public static TramExterior At(float dx, float dz, float rightX, float rightZ,
                                      float speed, float bell, bool braking, float x = 0, float z = 0, float effort = 0)
        {
            float distance = MathF.Sqrt(dx * dx + dz * dz);
            if (!(distance < float.PositiveInfinity) || x != Finite(x) || z != Finite(z)) return default;
            float level = Math.Clamp(1.08f - distance / 125, 0, 1) / MathF.Sqrt(1 + distance * distance / 84);
            float pan = Math.Clamp(Finite((dx * rightX + dz * rightZ) / Math.Max(3, distance)), -1, 1);
            return new TramExterior(x, z, level, pan, speed, bell, braking, effort);
        }

        static float Finite(float v) => float.IsNaN(v) || float.IsInfinity(v) ? 0 : v;
    }

    // One writer on the game thread, one reader on the audio thread. At all
    // times each owns a different slot. Neither waits for the other to finish.
    internal sealed class DriveMailbox
    {
        const int Fresh = 4;
        readonly DriveFrame[] frames = new DriveFrame[3];
        int writing, reading = 1, ready = 2, taps;
        bool lastHorn;
        bool? lastLamp;
        int relaySerial, relayClick;
        enum LocalSound { None, Bus, Garden, Court }
        LocalSound localSound;
        uint districtEpoch;
        int lastRequest, cabinChimes;
        uint tramCabinEpoch, tramExteriorEpoch;
        bool cabinAudible, cabinReturning, tramAudible;

        public void Publish(DriveFrame value, bool advancing = true)
        {
            // A callback may skip every frame while the sound is muted.
            bool audible = !value.Paused && value.Volume > 0 && !float.IsInfinity(value.Volume);
            if (value.Horn && !lastHorn && audible && !value.TramCabin.Active)
                taps = unchecked(taps + 1);
            lastHorn = value.Horn;
            value.Tap = taps;

            // One flasher serves both sides. Keep its latest stroke across
            // skipped updates, but prime silently on hotplug and zero steps.
            if (!lastLamp.HasValue || !advancing || !audible || value.Walk.Active || value.TramCabin.Active
                || value.Levels[MixBus.Engine] == 0 || value.Levels[MixBus.Master] == 0)
                relayClick = 0;
            else if (lastLamp != value.IndicatorLit)
                relayClick = unchecked(++relaySerial);
            lastLamp = value.IndicatorLit;
            value.RelayClick = relayClick;

            // Remember a recovery, pause or excursion out of earshot even
            // when the audio callback skips the entire intervening trip.
            LocalSound local = LocalSound.None;
            if (audible && value.Levels[MixBus.Ambience] > 0 && value.Levels[MixBus.Master] > 0)
            {
                if (value.RestingBus.Level > 0) local = LocalSound.Bus;
                else if (value.BendBird.Level > 0 || value.GateBird.Level > 0) local = LocalSound.Garden;
                else if (value.HillCourts.CourtLevel > 0) local = LocalSound.Court;
            }
            if (localSound != LocalSound.None && (!advancing || localSound != local))
                districtEpoch = unchecked(districtEpoch + 1);
            localSound = local;
            value.DistrictEpoch = districtEpoch;

            // A callback can miss an entire mute or pause transition.
            if (tramAudible && !audible) tramExteriorEpoch = unchecked(tramExteriorEpoch + 1);
            tramAudible = audible;
            value.TramExteriorEpoch = tramExteriorEpoch;

            // A missed boarding or pause still clears the old cabin voices.
            // Consume presses made while either of the cabin's faders is muted.
            bool riding = value.TramCabin.Active && audible;
            bool sameCoach = riding && cabinAudible && cabinReturning == value.TramCabin.Returning;
            if (!sameCoach && (riding || cabinAudible)) tramCabinEpoch = unchecked(tramCabinEpoch + 1);
            if (sameCoach && lastRequest != value.TramCabin.Chimes
                && value.Levels[MixBus.Road] > 0 && value.Levels[MixBus.Master] > 0)
                cabinChimes = unchecked(cabinChimes + 1);
            lastRequest = value.TramCabin.Chimes;
            cabinAudible = riding;
            cabinReturning = value.TramCabin.Returning;
            value.TramCabinEpoch = tramCabinEpoch;
            if (value.TramCabin.Active) value.TramCabin = value.TramCabin.WithChimes(cabinChimes);
            frames[writing] = value;
            writing = Interlocked.Exchange(ref ready, writing | Fresh) & ~Fresh;
        }

        public DriveFrame Read()
        {
            if ((Volatile.Read(ref ready) & Fresh) != 0)
                reading = Interlocked.Exchange(ref ready, reading) & ~Fresh;
            return frames[reading];
        }
    }

    // No Unity references or allocations on the audio thread. Time constants,
    // transients and delay lengths use real seconds at the current device rate.
    internal sealed partial class DriveSynth
    {
        const float Tau = (float)(Math.PI * 2);
        readonly DriveWaves bank = new DriveWaves();
        readonly int sampleRate, controlPeriod;
        readonly bool ignition;
        readonly float dt, oneShotRate, fast, mid, slow, attack, release, gateStep;
        readonly float[] reflections;
        readonly int bounceL, bounceR, bounceFar;
        int write, control, untilBird, hornHold, curbGuard, crashGuard, popGuard;
        long samples;
        double crank, distance, gearPhase, lowHornPhase, highHornPhase;
        float speed, rpm = 900, throttle, slip, braking, clutch = 1, clutchTarget = 1, cabin;
        float cobbles, paving, grass, gravel, horn, gate, lean;
        readonly float ambienceGain;
        float hill, valleyPan, rumble, wash, leaves;
        float flutter, idle, gust, cityPan, birdPan, lastBump, lastImpact;
        bool loaded, wasHorn, first = true, otherCurb, clearStreet;
        int gear, lastTap, lastRelayClick;
        DriveNoise noise = new DriveNoise(9048), accents = new DriveNoise(312);
        Shot starter, shift, overrun, bumpA, bumpB, impact, bird, relay;
        Conversation murmur;
        ParkedBus parkedBus;
        readonly TramVoice outwardTram, returnTram;
        readonly RailTyreSound railTyres;
        readonly SurfaceTravel travel;
        uint heardExteriorEpoch;
        readonly TramCabinSound tramCabin;
        TramCabinInput rider;
        uint heardCabinEpoch;
        MixRamp rideMix;
        bool rideWasMuted;
        readonly CarDoorSound gtDoors;
        readonly CityClockSound clock;
        readonly HillCourtsSound hillCourts;
        readonly CourtCrockery crockery;
        uint heardCourtEpoch;
        readonly WalkSignalSound walkSignal;
        readonly float[] details = new float[2048 * 2];
        readonly float[] garageDoors;
        readonly GarageRoom garage;
        readonly PassageRoom passage;
        uint lastChime, lastScene;
        uint heardDistrictEpoch;
        Filter exhaustHp, exhaustLp, pipe, head, intakeLp, breath, shaft;
        Filter squeal, rubber, brakes, air, roomHp, roomLp;
        Side left, right;
        MixRamp master, engine, roadMix, ambience, crossoverMix, saloonMix, saloonPower;
        CrossoverVoice crossover;
        SaloonEngineVoice saloon;

        public DriveSynth(int sampleRate, bool ignition = true)
        {
            this.ignition = ignition;
            this.sampleRate = sampleRate = Math.Min(192000, Math.Max(16000, sampleRate));
            outwardTram = new TramVoice(sampleRate, 615, 0x9E3779B9u, 1);
            returnTram = new TramVoice(sampleRate, 2479, 0x85EBCA6Bu, .97f, returning: true);
            railTyres = new RailTyreSound(sampleRate);
            travel = new SurfaceTravel(sampleRate);
            tramCabin = new TramCabinSound(sampleRate, TramCabinTrack.WayJoints, TramCabinTrack.ReturnWayJoints);
            gtDoors = new CarDoorSound(sampleRate);
            clock = new CityClockSound(sampleRate);
            hillCourts = new HillCourtsSound(sampleRate, includeCourt: false);
            crockery = new CourtCrockery(sampleRate);
            walkSignal = new WalkSignalSound(sampleRate);
            dt = 1f / sampleRate;
            ambienceGain = MathF.Sqrt(sampleRate / 48000f);
            oneShotRate = dt * DriveWaves.SampleRate;
            fast = Ease(.019f);
            mid = Ease(.037f);
            slow = Ease(.082f);
            attack = Ease(.007f);
            release = Ease(.033f);
            gateStep = dt / .026f;
            controlPeriod = sampleRate / 800;
            untilBird = sampleRate * 4;
            bounceL = (int)(sampleRate * .0193);
            bounceR = (int)(sampleRate * .0267);
            bounceFar = (int)(sampleRate * .0713);
            reflections = new float[bounceFar + 1];
            // Body and collector resonances stay fixed as the engine turns.
            exhaustHp.Tune(35, dt);
            pipe.Tune(113, dt, 1.15f);
            head.Tune(367, dt, 1.8f);
            breath.Tune(610, dt, 1.82f);
            roomHp.Tune(137, dt);
            roomLp.Tune(3870, dt);
            garage = new GarageRoom(sampleRate, dt);
            passage = new PassageRoom(sampleRate);
            garageDoors = new float[details.Length];
            left.Init(dt);
            right.Init(dt);
            crossover.Init(dt, ambienceGain);
            wetLeft.Init(dt);
            wetRight.Init(dt);
            bladeAir.Tune(2850, dt);
            rubberLip.Tune(435, dt, .91f);
            bladeWash.Tune(1580, dt, .72f);
            parkedBus.Init(dt);
        }

        float Ease(float tau) => (float)(1 - Math.Exp(-dt / tau));

        // Render into a bounded stereo block before the mix faders and limiter.
        // Unity may use a different block length or a mono/surround device.
        void DetailBlock(in DriveFrame frame, int frames, bool enabled)
        {
            var stereo = details.AsSpan(0, Math.Min(frames, details.Length / 2) * 2);
            stereo.Clear();
            if (frame.Scene != lastScene)
            {
                gtDoors.Reset();
                clock.Reset();
                hillCourts.Reset();
                crockery.Reset();
                walkSignal.Reset();
                lastScene = frame.Scene;
                lastChime = frame.Chime;
            }
            if (enabled && frame.Chime != lastChime) clock.Strike();
            lastChime = frame.Chime;
            float gain = enabled ? 1 : 0;
            gtDoors.MixInto(stereo, 2, frame.GtDoors, frame.DoorBody, gain * 1.65f, cabin, frame.Paused);
            if (garage.Active) stereo.CopyTo(garageDoors);
            // At the closest street this is still more than 900 m away.
            clock.MixInto(stereo, 2, frame.Clock, gain * 2, frame.Paused);
            hillCourts.MixInto(stereo, 2, frame.HillCourts, gain, frame.Paused);
            if (frame.DistrictEpoch != heardCourtEpoch)
            {
                crockery.Interrupt();
                heardCourtEpoch = frame.DistrictEpoch;
            }
            crockery.MixInto(stereo, 2, frame.HillCourts, gain, frame.Paused);
            walkSignal.MixInto(stereo, 2, frame.WalkSignal, gain, frame.Paused);
        }

        public void Render(float[] data, int channels, DriveFrame target)
        {
            if (channels <= 0 || data.Length % channels != 0)
            {
                Array.Clear(data, 0, data.Length);
                return;
            }
            if (data.Length == 0) return;
            bool riding = target.TramCabin.Active;
            bool useSaloon = target.Saloon && !target.Crossover && !riding;
            bool saloonRunning = useSaloon && target.Rpm > 0 && !float.IsInfinity(target.Rpm);
            if (riding)
            {
                // These are the parked GT's controls, not the passenger's.
                target.Speed = target.Throttle = target.Slip = target.Bump = target.Impact = target.Roll = 0;
                target.Rpm = 900;
                target.WiperSpeed = 0;
                target.Cockpit = target.Braking = target.Horn = false;
                target.Walk = default;
                target.Rails = default;
                target.Garage.Blocked = true;
            }
            target.Sanitize();
            SetLevels(target.Levels);
            blade.Set(target.WiperSpeed, sampleRate, gate == 0);
            bool freshShelter = gate == 0 || shower == 0 || target.Scene != lastScene;
            rainShelter.Set(target.RainCover, sampleRate, freshShelter);
            roadShelter.Set(target.RainRoadCover, sampleRate, freshShelter);
            garage.Follow(in target.Garage, target.Scene != lastScene || gate == 0);
            passage.Follow(target.Garage.Blocked ? 0 : target.Passage, target.Scene != lastScene || gate == 0);
            if (gate == 0 && target.Rain == 0)
            {
                shower = 0;
                ringing = 0;
            }
            bool muted = target.Paused || target.Volume <= 0;
            railTyres.Prepare(in target.Rails, MathF.Abs(target.Speed),
                ShowerField.RoadWetness(target.Rain, target.RainRoadCover), target.Crossover, muted);
            travel.Prepare(in target.Travel, in target.Rails, target.Speed,
                ShowerField.RoadWetness(target.Rain, target.RainRoadCover), muted);
            Footfalls(in target.Walk, muted);
            if (muted)
            {
                // A tap while paused must not queue a horn on resume.
                lastTap = target.Tap;
                wasHorn = false;
                hornHold = 0;
            }
            else
            {
                if (target.RelayClick == 0 || target.Walk.Active || riding) relay = default;
                else if (target.RelayClick != lastRelayClick)
                    relay.Play(target.IndicatorLit ? bank.RelayOn : bank.RelayOff, .092f, 1);
                clearStreet = target.Walk.Active || riding || target.Murmur.Level > 0
                    || railTyres.Active || outwardTram.SoundInStreet || returnTram.SoundInStreet;
                Begin(in target, !useSaloon || saloonRunning);
                Listen(in target);
            }
            lastRelayClick = target.RelayClick;
            bool localEnabled = !muted && target.Levels[MixBus.Master] > 0 && target.Levels[MixBus.Ambience] > 0;
            if (localEnabled && target.DistrictEpoch != heardDistrictEpoch)
            {
                ClearGardenBirds();
                ClearMorning();
                ClearCity();
                heardDistrictEpoch = target.DistrictEpoch;
            }
            if (!muted || target.RestingBus.Level == 0)
                parkedBus.Listen(this, target.RestingBus, target.DistrictEpoch, localEnabled);

            float level = muted ? 0 : target.Volume * MathF.Sqrt(target.Volume);
            bool resetTrams = target.Scene != lastScene || (!muted && target.TramExteriorEpoch != heardExteriorEpoch);
            if (resetTrams && (outwardTram.SoundInStreet || returnTram.SoundInStreet))
                Array.Clear(reflections, 0, reflections.Length);
            if (!muted) heardExteriorEpoch = target.TramExteriorEpoch;
            outwardTram.Prepare(this, target.Tram, target.TramDoors, muted, resetTrams);
            returnTram.Prepare(this, target.ReturnTram, target.ReturnTramDoors, muted, resetTrams);
            if (target.Scene != lastScene || (riding && !muted &&
                (rideWasMuted || target.TramCabinEpoch != heardCabinEpoch ||
                 (rider.Active && rider.Returning != target.TramCabin.Returning)))
                || (rider.Active && !riding && rideMix.Value == 0))
            {
                tramCabin.Reset();
                rider = default;
            }
            heardCabinEpoch = target.TramCabinEpoch;
            rideWasMuted = muted;
            if (riding && !muted) rider = target.TramCabin;
            rideMix.Set(riding && !muted ? 1 : 0, sampleRate, gate == 0);
            crossoverMix.Set(target.Crossover && !riding ? 1 : 0, sampleRate, gate == 0);
            if (!muted)
            {
                if (useSaloon)
                {
                    if (saloonMix.Value == 0 || gate == 0)
                    {
                        saloon = default;
                        saloon.Init(dt, ambienceGain);
                    }
                    saloonPower.Set(saloonRunning ? 1 : 0, sampleRate, gate == 0 || saloonMix.Value == 0);
                }
                saloonMix.Set(useSaloon ? 1 : 0, sampleRate, gate == 0);
            }
            if (rider.Active && (muted || !riding)) tramCabin.CancelPendingChime();
            bool hearCabin = rider.Active && tramCabin.Listen(data.Length / channels, rider, false,
                !muted && riding && target.Levels[MixBus.Road] > 0 && target.Levels[MixBus.Master] > 0);
            int detail = details.Length;
            for (int i = 0; i < data.Length; i += channels)
            {
                if (detail == details.Length)
                {
                    DetailBlock(in target, (data.Length - i) / channels, localEnabled);
                    detail = 0;
                }
                if (gate < level) gate = Math.Min(level, gate + gateStep);
                else gate = Math.Max(level, gate - gateStep);
                if (gate == 0)
                {
                    garage.Clear();
                    passage.Clear();
                    horn = 0;
                    relay = default;
                    SilenceTraffic();
                    murmur = default;
                    leftShoe = rightShoe = default;
                    if (clearStreet)
                    {
                        // The paused callback freezes time. Do not carry
                        // the last step's echo or bell into the next street.
                        clearStreet = false;
                        Array.Clear(reflections, 0, reflections.Length);
                    }
                    if (railTyres.Active) railTyres.Silence();
                    parkedBus.Reset();
                    outwardTram.Silence(target.TramDoors);
                    returnTram.Silence(target.ReturnTramDoors);
                    if (rider.Active)
                    {
                        tramCabin.Reset();
                        rider = default;
                    }
                    ClearGardenBirds();
                    ClearMorning();
                ClearCity();
                    Array.Clear(data, i, data.Length - i);
                    return;
                }
                engine.Next();
                roadMix.Next();
                ambience.Next();
                float aboard = rideMix.Next();
                bool reflect = garage.Active || passage.Active;
                float modern = crossoverMix.Next();
                float family = saloonMix.Next();
                // A swap during the pause fade can advance the crossover
                // ramp while the saloon role is held. Limit their sum to one.
                if (family > 0 && modern > 0) family = Math.Min(family, 1 - modern);
                float power = family > 0 ? saloonPower.Next() : 0;
                Sample(in target, aboard, modern, family, power, reflect, out float l, out float r,
                       out Vector2 motorSend, out Vector2 shoeSend);
                if (target.Rain > 0 || shower > 0) Rain(target.Rain, ref l, ref r);
                // Keep time, including one-shots, while the master is down.
                float output = master.Next();
                // Keep these sounds out of the street echo and cabin filters
                // so no call or motor carries across a district change.
                GardenBirds(in target, ref l, ref r);
                MixMorning(in target, ref l, ref r);
                MixCity(in target, ref l, ref r);
                if (parkedBus.Playing) parkedBus.Mix(this, output, ref l, ref r);
                float otherCoach = .44f * aboard * (1 - .55f * rider.Doors);
                outwardTram.MixDoors(rider.Returning ? Math.Max(cabin, otherCoach) : cabin, ambience.Value, ref l, ref r);
                returnTram.MixDoors(rider.Returning ? cabin : Math.Max(cabin, otherCoach), ambience.Value, ref l, ref r);
                if (hearCabin)
                {
                    float floor = (rider.Returning ? returnTram : outwardTram).CabinMotor;
                    tramCabin.Next(out float cl, out float cr, floor);
                    float gain = 1.4f * aboard * roadMix.Value;
                    l += cl * gain;
                    r += cr * gain;
                }
                if (passage.Active) passage.Mix(shoeSend, ambience.Value, ref l, ref r);
                if (garage.Active)
                    garage.Mix(motorSend, shoeSend, new Vector2(garageDoors[detail], garageDoors[detail + 1]),
                               cabin, engine.Value, ambience.Value, ref l, ref r);
                l += details[detail++] * ambience.Value;
                r += details[detail++] * ambience.Value;
                l = Limit(l * gate) * output;
                r = Limit(r * gate) * output;
                if (channels == 1) data[i] = .5f * (l + r);
                else
                {
                    data[i] = l;
                    data[i+1] = r;
                    // Output to the front pair on surround configurations.
                    for (int c = 2; c < channels; c++) data[i+c] = 0;
                }
            }
            outwardTram.EndBlock();
            returnTram.EndBlock();
        }

        void SetLevels(MixLevels levels)
        {
            float motor = levels.Gain(MixBus.Engine);
            float road = levels.Gain(MixBus.Road);
            float street = levels.Gain(MixBus.Ambience);
            bool silent = gate == 0;
            // At rest the shared room and cabin are frozen. Discard old
            // reflections if the player changed the balance while paused.
            if (silent && !first && (engine.Value != motor || roadMix.Value != road || ambience.Value != street))
            {
                Array.Clear(reflections, 0, reflections.Length);
                roomHp.Reset();
                roomLp.Reset();
                left.Window.Reset();
                right.Window.Reset();
                left.MasterHp.Reset();
                right.MasterHp.Reset();
            }
            master.Set(levels.Gain(MixBus.Master), sampleRate, silent);
            engine.Set(motor, sampleRate, silent);
            roadMix.Set(road, sampleRate, silent);
            ambience.Set(street, sampleRate, silent);
        }

        void Begin(in DriveFrame frame, bool engineRunning)
        {
            if (first)
            {
                first = false;
                gear = frame.Gear;
                rpm = frame.Rpm;
                speed = frame.Speed;
                hill = frame.Hill;
                valleyPan = frame.ValleyPan;
                cabin = frame.Cockpit ? 1 : 0;
                if (frame.Walk.Active || frame.TramCabin.Active)
                {
                    motorGain = frame.Walk.Motor;
                    motorPan = frame.Walk.Pan;
                }
                if (ignition && engineRunning && !frame.Walk.Active && !frame.TramCabin.Active && frame.Speed < .35f)
                {
                    starter.Play(bank.Starter, .099f, 1);
                    clutch = clutchTarget = 0;
                }
            }
            if (frame.Walk.Active || frame.TramCabin.Active)
            {
                gear = frame.Gear;
                loaded = wasHorn = false;
                hornHold = 0;
                lastTap = frame.Tap;
            }
            if (frame.Gear != gear)
            {
                shift.Play(bank.Shift, .115f, frame.Gear > gear ? 1.08f : .89f);
                clutchTarget = .37f;
                gear = frame.Gear;
            }
            if (frame.Throttle > .82f && frame.Rpm > 3000) loaded = true;
            if (loaded && frame.Throttle < .22f)
            {
                if (rpm > 2400 && popGuard <= 0)
                {
                    overrun.Play(bank.Overrun, .113f, 1 + .06f * accents.Next());
                    popGuard = sampleRate;
                }
                loaded = false;
            }
            if (frame.Bump > .23f && lastBump <= .23f && curbGuard <= 0)
            {
                float level = .195f * MathF.Sqrt(frame.Bump);
                if (otherCurb) bumpB.Play(bank.Curb, level, .89f);
                else bumpA.Play(bank.Curb, level, 1.05f);
                otherCurb = !otherCurb;
                curbGuard = sampleRate / 10;
            }
            if (frame.Impact > .08f && lastImpact <= .08f && crashGuard <= 0)
            {
                impact.Play(bank.Impact, .33f * MathF.Sqrt(frame.Impact), 1 + .09f * accents.Next());
                crashGuard = sampleRate / 4;
            }
            lastImpact = frame.Impact;
            lastBump = frame.Bump;
            if (frame.Tap != lastTap || (frame.Horn && !wasHorn))
                hornHold = sampleRate / 9;
            lastTap = frame.Tap;
            wasHorn = frame.Horn;
        }

        void Sample(in DriveFrame f, float aboard, float modern, float family, float power, bool reflect, out float l, out float r,
                    out Vector2 motorSend, out Vector2 shoeSend)
        {
            motorSend = shoeSend = default;
            rpm += fast * (f.Rpm - rpm);
            throttle += mid * (f.Throttle - throttle);
            speed += mid * (f.Speed - speed);
            slip += fast * (f.Slip - slip);
            lean += mid * (f.Roll - lean);
            braking += mid * ((f.Braking ? 1 : 0) - braking);
            cabin += mid * ((f.Cockpit ? 1 : 0) - cabin);
            hill += slow * (f.Hill - hill);
            valleyPan += slow * (f.ValleyPan - valleyPan);
            cobbles += slow * (f.Cobbles - cobbles);
            paving += slow * (f.Paving - paving);
            grass += slow * (f.Grass - grass);
            gravel += slow * (f.Gravel - gravel);
            clutchTarget = Math.Min(1, clutchTarget + 3.8f * dt);
            clutch += attack * (clutchTarget - clutch);
            if (curbGuard > 0) curbGuard--;
            if (crashGuard > 0) crashGuard--;
            if (popGuard > 0) popGuard--;

            float rev = Unit((rpm - 900) / 4900);
            float ratio = Unit(speed / 24);
            float load = throttle * clutch;
            float strain = Unit(slip + braking * .06f);
            float mesh = speed * (gear < 0 ? 110 : 28);
            if (--control <= 0)
            {
                control = controlPeriod;
                Tune(rev, ratio, load, strain, mesh);
                if (modern > 0) crossover.Tune(dt, rev, throttle, speed);
                if (power > 0) saloon.Tune(dt, rev, throttle);
            }
            samples++;
            float volume = MathF.Sqrt(ratio);
            float motor = Engine(rev, load, mesh, volume);
            float cranking = starter.PlayNext(oneShotRate);
            motor += cranking;
            float lever = shift.PlayNext(oneShotRate) * engine.Value;
            float originalMotor = motor, originalLever = lever;
            float chassis = 0, sealedCabin = modern * cabin;
            if (modern > 0)
            {
                // Keep the original voice advancing so switching back to it
                // also preserves the noise stream shared with the road.
                float alternate = crossover.Next(dt, rpm, rev, throttle, speed, gear, cabin, out chassis);
                alternate += cranking * (.39f - .14f * cabin);
                motor += modern * (alternate - motor);
                lever *= 1 - modern;
                chassis *= modern * roadMix.Value;
            }
            if (family > 0)
            {
                float rear = saloon.Next(dt, rpm, rev, throttle, speed, gear, braking, cabin, power, out float axle);
                rear += cranking * (.39f - .14f * cabin) * power;
                // Both alternatives crossfade against the same GT sample.
                motor += family * (rear - originalMotor);
                lever = originalLever * (1 - Unit(modern + family));
                chassis += family * axle * roadMix.Value;
            }
            float motorTarget = f.TramCabin.Active ? 0 : f.Walk.Active ? f.Walk.Motor : 1;
            motorGain += mid * (motorTarget - motorGain);
            motorPan += mid * (f.Walk.Pan - motorPan);
            if (reflect) motorSend = motor * motorGain * new Vector2(1 - motorPan, 1 + motorPan);
            motor *= motorGain * engine.Value;
            float bump = (bumpA.PlayNext(oneShotRate) + bumpB.PlayNext(oneShotRate)) * roadMix.Value;
            float collision = impact.PlayNext(oneShotRate) * roadMix.Value;
            float signal = Horn(f.Horn && !f.Paused) * engine.Value;

            distance += speed * DriveWaves.PerMetre * dt;
            if (distance >= bank.StoneL.Length) distance -= bank.StoneL.Length;
            float wind = air.Band(noise.Next()) * ratio * ratio * gust * .147f;
            float skid = squeal.Band(noise.Next()) * .39f + rubber.Band(noise.Next()) * strain * .77f;
            float brake = brakes.Band(noise.Next()) * .228f * braking * (1 - ratio);
            float tire = (brake + strain * skid) * volume * (1 - .93f * grass - .79f * gravel);
            float common = motor + collision + bump + signal + (wind + tire) * (1 - .44f * cabin) * roadMix.Value;
            if (modern > 0 || family > 0)
                common += chassis - (wind + tire) * .28f * sealedCabin * roadMix.Value;
            if (--untilBird <= 0)
            {
                birdPan = .72f * accents.Next();
                bird.Play(bank.Bird, .008f + .005f * hill, .98f + .11f * accents.Next());
                untilBird = (int)(sampleRate * (17 + 6 * accents.Next()));
            }
            float song = bird.PlayNext(oneShotRate) * (1 - .79f * cabin) * ambience.Value;
            float surface = volume * (1 - .24f * cabin) * roadMix.Value;
            if (modern > 0) surface *= 1 - .28f * sealedCabin;
            float lRoad = left.Roll(this, bank.StoneL, bank.TileL, surface, 1 - cityPan, out float lStreet);
            float rRoad = right.Roll(this, bank.StoneR, bank.TileR, surface, 1 + cityPan, out float rStreet);
            // A positive body roll in a right turn loads the left tires.
            float transfer = .31f * lean * volume;
            l = common + lRoad * (1 + transfer) + song * (1 - birdPan) + lever * .67f;
            r = common + rRoad * (1 - transfer) + song * (1 + birdPan) + lever;
            // Give distant sound a shared centre, independent of tyre load.
            float outside = ambienceGain * (1 - .46f * cabin) * ambience.Value * (1 - .32f * aboard);
            if (modern > 0) outside *= 1 - .42f * sealedCabin;
            l += outside * (lStreet + .24f * rStreet);
            r += outside * (rStreet + .24f * lStreet);
            l -= motor * motorPan;
            r += motor * motorPan;
            if (f.Murmur.Level > 0 || murmur.Level > 0)
                murmur.Mix(this, f.Murmur, ref l, ref r);
            if (leftShoe.Playing) leftShoe.Mix(this, ref l, ref r, reflect, ref shoeSend);
            if (rightShoe.Playing) rightShoe.Mix(this, ref l, ref r, reflect, ref shoeSend);
            if (railTyres.Active) railTyres.Mix(cabin, roadMix.Value, ref l, ref r);
            travel.Mix(roadMix.Value, cabin, sealedCabin, ref l, ref r);
            outwardTram.MixBody(this, aboard, !rider.Returning, ref l, ref r);
            returnTram.MixBody(this, aboard, rider.Returning, ref l, ref r);
            // Keep the mono street reflection send independent of direct traffic panning.
            float passLeft = 0, passRight = 0, passSend = 0;
            for (int i = 0; i < audible; i++)
                passSend += passingCars[active[i]].Mix(this, ref passLeft, ref passRight);

            // Unequal short reflections preserve a solid mono centre. A
            // low-pass in the feedback path damps the long stone-wall tail.
            float a = Tap(bounceL), b = Tap(bounceR), far = Tap(bounceFar);
            reflections[write] = roomLp.Low(roomHp.High((l + r) * .5f + passSend) + .27f * far);
            if (++write == reflections.Length) write = 0;
            float room = .226f * (1 - .62f * cabin) * (1 - .44f * hill);
            l += passLeft + room * (a + .31f * far);
            r += passRight + room * (b + .29f * far);
            l += cabin * (left.Window.Low(l) - l);
            r += cabin * (right.Window.Low(r) - r);
            // Remove asymmetry in the firing pulses before the master gain.
            l = left.MasterHp.High(l);
            r = right.MasterHp.High(r);

            // The flasher is just left of centre, inside the glass. Keep
            // it out of the street reflections and soften it in chase view.
            if (relay.Playing)
            {
                float tick = relay.PlayNext(oneShotRate) * engine.Value * (.39f + .61f * cabin);
                l += tick;
                r += tick * .89f;
            }
        }

        // A single, wordless conversation texture. One glottal pulse
        // excites two moving resonances and one fixed resonance. No words or recorded voices.
        struct Conversation
        {
            public float Level;
            float pan, phase, pitch, targetPitch, beat, jitter, breath;
            float low, high, nextLow, nextHigh;
            int remaining, duration, retune, syllables;
            DriveNoise noise, rhythm;
            Filter chest, throat, air, upper;

            // Derivative of a smooth opening followed by a shorter closure.
            // Opposite areas cancel DC. Leave the remainder at rest.
            static float Pulse(float phase)
            {
                if (phase >= .54f) return 0;
                bool opening = phase < .45f;
                float t = opening ? phase/.45f : (phase-.45f)/.09f;
                return (opening ? 4 : -20) * t * (1-t);
            }

            void Syllable(DriveSynth s, float colour)
            {
                if (--syllables <= 0)
                {
                    syllables = 3 + (int)(1.7f * (rhythm.Next()+1));
                    duration = remaining = (int)(s.sampleRate * (.24f + .11f * rhythm.Next()));
                    beat = 0;
                    return;
                }
                duration = remaining = (int)(s.sampleRate * (.168f + .068f * rhythm.Next()));
                beat = .74f + .21f * rhythm.Next();
                targetPitch = 102 + 88 * colour + 17 * rhythm.Next();
                float open = rhythm.Next();
                nextLow = 485 + 202 * open + 73 * colour;
                nextHigh = 1360 + 438 * rhythm.Next() + 284 * colour;
                breath = .039f + .033f * rhythm.Next();
                if (pitch == 0) { pitch = targetPitch; low = nextLow; high = nextHigh; }
            }

            public void Mix(DriveSynth s, (float Level, float Pan, float Colour) target, ref float l, ref float r)
            {
                if (Level == 0)
                {
                    noise = new DriveNoise(7819);
                    rhythm = new DriveNoise(931);
                    air.Tune(3200, s.dt, 1.65f);
                    upper.Tune(2650, s.dt, 7f);
                    syllables = 4;
                    pan = target.Pan;
                }
                Level += s.mid * (target.Level - Level);
                if (target.Level == 0 && Level < .00001f)
                {
                    this = default;
                    return;
                }
                if (target.Level > 0) pan += s.fast * (target.Pan - pan);
                if (--remaining <= 0) Syllable(s, target.Colour);
                if (beat == 0) return;
                if (--retune <= 0)
                {
                    retune = s.sampleRate / 125;
                    low += .24f * (nextLow - low);
                    high += .24f * (nextHigh - high);
                    chest.Tune(low, s.dt, 4.7f);
                    throat.Tune(high, s.dt, 5.2f);
                }
                float t = (float)remaining / duration;
                pitch += s.mid * (targetPitch + 14 * (t-.5f) - pitch);
                phase += s.dt * pitch * (1 + jitter);
                if (phase >= 1) { phase -= 1; jitter = .021f * noise.Next(); }
                float hiss = noise.Next() * s.ambienceGain;
                float source = .082f * Pulse(phase) + .061f * hiss;
                float sound = .24f * upper.Band(source) + chest.Band(source)
                    + .73f * throat.Band(source) + breath * t*t*t * air.Band(hiss);
                float shape = Math.Min(1, Math.Min((1-t)*6, t*2.7f));
                float gain = .091f * Level * beat * shape * (1 - .76f * s.cabin) * s.ambience.Value;
                l += gain * sound * (1 - pan);
                r += gain * sound * (1 + pan);
            }
        }

        // Each physical coach keeps its own wheel, bell and door state.
        sealed class TramVoice
        {
            readonly TramDoorSound doors;
            readonly float bellPitch;
            TramMotor motor;
            DriveNoise rolling;
            Shot bell;
            Filter railLow, railHigh;
            double wheel, shoe;
            float level, speed, pan, brake, lastBell, x, z;
            bool placed, hearDoors;
            TramExterior source;

            public bool SoundInStreet => level > .0001f && (speed > .0001f || bell.Playing);
            public float CabinMotor => source.Level > 0 || level >= .0001f ? motor.Floor : 0;

            public TramVoice(int rate, uint railSeed, uint doorSeed, float bellPitch, bool returning = false)
            {
                doors = new TramDoorSound(rate, doorSeed);
                this.bellPitch = bellPitch;
                motor = new TramMotor(rate, returning);
                rolling = new DriveNoise(railSeed);
                railLow.Tune(151, 1f / rate, 1.47f);
                railHigh.Tune(986, 1f / rate, 1.6f);
            }

            public void Prepare(DriveSynth synth, in TramExterior next, in TramDoorListener ears,
                                bool paused, bool reset)
            {
                float dx = next.X - x, dz = next.Z - z;
                if (reset || (placed && (!next.Present || dx * dx + dz * dz > 64)))
                {
                    // Reposition without carrying an old bell or a door cue.
                    Silence(ears);
                    lastBell = next.Bell;
                }
                placed = next.Present;
                x = next.X;
                z = next.Z;
                source = next;
                if (level < .0001f && next.Level > 0) speed = next.Speed;
                if (!paused && next.Level > 0 && next.Bell > .33f && lastBell <= .33f)
                    bell.Play(synth.bank.Bell, .182f, bellPitch);
                lastBell = next.Bell;
                if (placed || hearDoors || ears.Level > 0 || ears.Doors > 0)
                    hearDoors = doors.Listen(ears, 1, paused);
            }

            public void Silence(in TramDoorListener ears)
            {
                if (level > 0 || bell.Playing)
                {
                    bell = default;
                    level = speed = pan = brake = 0;
                    railLow.Reset();
                    railHigh.Reset();
                    motor.Reset();
                }
                if (placed || hearDoors || ears.Level > 0 || ears.Doors > 0)
                    doors.Silence(ears);
                hearDoors = false;
            }

            public void MixBody(DriveSynth s, float aboard, bool own, ref float l, ref float r)
            {
                float ring = bell.PlayNext(s.oneShotRate);
                level += s.mid * (source.Level - level);
                if (level < .0001f && source.Level == 0) return;
                speed += s.mid * (source.Speed - speed);
                pan += s.mid * (.73f * source.Pan - pan);
                brake += s.slow * (source.Brake - brake);
                float motion = Unit(speed / 12);
                float turn = s.Tone(ref wheel, speed / 2.15f);
                float traction = motor.Next(speed, source.Effort, source.Brake > 0);
                float rail = .31f * railLow.Band(rolling.Next()) + .105f * railHigh.Band(rolling.Next());
                float friction = s.Tone(ref shoe, 1393 + 11 * speed + 5 * turn);
                float body = rail * (1 + .17f * turn);
                body += .048f * brake * friction * (1 - motion);
                // The saloon adds close rolling and a filtered motor tap.
                // Keep some sound through the shell and the other coach distinct.
                float bodyGain = 1 - (own ? .78f : .38f) * aboard;
                float bellGain = 1 - (own ? .28f : .48f) * aboard;
                float voice = level * (ring * bellGain + (MathF.Sqrt(motion) * body + traction) * bodyGain)
                    * (1 - .46f * s.cabin) * s.ambience.Value;
                l += voice * (1 - pan);
                r += voice * (1 + pan);
            }

            public void MixDoors(float cabin, float ambience, ref float l, ref float r)
            {
                if (!hearDoors) return;
                hearDoors = doors.Next(cabin, out float dl, out float dr);
                l += dl * ambience;
                r += dr * ambience;
            }

            public void EndBlock()
            {
                if (hearDoors) doors.EndBlock();
            }
        }

        float Tap(int delay)
        {
            int read = write - delay;
            return reflections[read < 0 ? read + reflections.Length : read];
        }

        void Tune(float rev, float ratio, float load, float strain, float mesh)
        {
            double t = (double)samples / sampleRate;
            flutter = (float)(.009 * Math.Sin(t * 17) + .013 * Math.Sin(t * 6.7) + .005 * Math.Sin(t * 31));
            idle = (float)(1 + .41 * Math.Sin(t * 7.4) + .29 * Math.Sin(t * 19.2));
            gust = (float)(.91 + .12 * Math.Sin(t * 1.63) + .17 * Math.Sin(t * .78));
            // Slow swells of distant traffic give way to gusts in the trees.
            float swell = (float)(.5 + .28 * Math.Sin(t * .96) + .22 * Math.Sin(t * 1.43));
            float road = 1 - .78f * hill;
            float approach = (float)Math.Cos(t * .96);
            cityPan = .39f * valleyPan - .21f * approach;
            rumble = road * (.072f + .089f * swell);
            wash = road * (.009f + .023f * swell * swell);
            leaves = hill * (.003f + .010f * gust * gust * gust);
            exhaustLp.Tune(680 + 1130 * load + 560 * rev, dt);
            intakeLp.Tune(1430 + 1810 * load + 1120 * rev, dt);
            shaft.Tune(153 + mesh * 1.37f, dt, 15);
            air.Tune(306 + 103 * ratio, dt);
            squeal.Tune(790 + 285 * strain + 51 * (float)Math.Sin(t * 31), dt, 5.2f);
            rubber.Tune(1240 - 409 * strain + 70 * (float)Math.Sin(t * 48), dt, 23);
            brakes.Tune(1725 + 96 * (float)Math.Sin(t * 18), dt, 16);
            float roadHz = 142 + 22 * approach, breezeHz = 720 + 650 * hill * gust;
            left.Tune(ratio, dt, roadHz, breezeHz);
            right.Tune(ratio, dt, roadHz, breezeHz);
        }

        float Engine(float rev, float load, float mesh, float volume)
        {
            crank += dt * DriveWaves.PerFire * (rpm / 30) * (1 + flutter * (1 - .9f * rev));
            if (crank >= bank.Exhaust.Length) crank -= bank.Exhaust.Length;
            float outflow = exhaustHp.High(Loop(bank.Exhaust, crank));
            float valves = Loop(bank.Intake, crank);
            float exhaust = exhaustLp.Low(outflow + .41f * pipe.Band(outflow));
            // Intake pulses excite the air box at a fixed pitch. Turbulence
            // follows the pressure wave and rolls off with the valve sound.
            float flow = (.60f + 1.40f * Math.Abs(outflow)) * noise.Next() * ambienceGain;
            float induction = breath.Band(flow + .92f * load * valves);
            float top = intakeLp.Low(valves + .38f * head.Band(valves) + (.19f + .48f * load) * induction);
            float pulse = idle * (1 - Unit(rev * 4.2f)) * (1 - load);
            float push = .179f + .099f * rev + .155f * load + .03f * pulse;
            float pull = .082f + .089f * rev + .135f * load + .042f * pulse + .057f * cabin;
            float band = shaft.Band(noise.Next()) * (.066f + .08f * cabin);
            float whine = Tone(ref gearPhase, 89 + mesh) * (gear < 0 ? .022f : .0025f);
            return (exhaust * push + top * pull) * clutch * (1 - .11f * cabin)
                + overrun.PlayNext(oneShotRate) + volume * band + Unit(speed / 4) * whine;
        }

        // An even-firing gasoline four. The firing rate follows the model's
        // RPM. Intake grows with cylinder filling, while the tyre and final
        // drive tones follow road speed even with the throttle closed.
        struct CrossoverVoice
        {
            DriveNoise air, tread, firingNoise;
            Filter exhaust, collector, intake, mount, road;
            double firingPhase, axlePhase;
            float charge, shiftDip, takeUp, clearShift, grain, idleTrim;
            float firingEase, pressureOffset, nextPressure, edgeOffset, nextEdge;
            int lastGear;

            public void Init(float dt, float noiseScale)
            {
                air = new DriveNoise(38093);
                tread = new DriveNoise(15317);
                firingNoise = new DriveNoise(7441);
                grain = noiseScale;
                takeUp = 1 - MathF.Exp(-dt / .072f);
                clearShift = MathF.Exp(-dt / .065f);
                firingEase = 1 - MathF.Exp(-dt / .0017f);
                collector.Tune(263, dt, 1.05f);
                mount.Tune(112, dt, 1.08f);
                Tune(dt, 0, 0, 0);
            }

            public void Tune(float dt, float rev, float pedal, float speed)
            {
                exhaust.Tune(540 + 470 * rev + 680 * pedal, dt, .66f);
                intake.Tune(620 + 760 * rev + 570 * pedal, dt, .86f);
                road.Tune(375 + 18 * speed, dt, .87f);
            }

            public float Next(float dt, float rpm, float rev, float pedal, float speed, int gear,
                              float cabin, out float roadSound)
            {
                if (gear != lastGear && lastGear != 0) shiftDip = 1;
                lastGear = gear;
                shiftDip *= clearShift;
                float fill = pedal * (1 - .48f * shiftDip);
                charge += takeUp * (fill - charge);

                // Two firings per crank turn. Higher orders come up under load
                // as the pressure pulse sharpens. A four-pulse cycle allows
                // small cylinder-to-cylinder differences and mount vibration.
                float idling = (1 - Unit((rpm - 900) / 550)) * (1 - pedal);
                int previousFiring = (int)firingPhase;
                firingPhase += rpm / 30 * dt * (1 + .012f * idling * idleTrim);
                if (firingPhase >= 4)
                {
                    firingPhase -= 4;
                    idleTrim += .36f * (air.Next() - idleTrim);
                }
                if ((int)firingPhase != previousFiring)
                {
                    // Cylinder filling varies slightly per firing, most at
                    // part throttle. Keep the firing time tied to the RPM.
                    nextPressure = (.088f - .022f * fill) * firingNoise.Next();
                    nextEdge = (.14f - .038f * fill) * firingNoise.Next();
                }
                pressureOffset += firingEase * (nextPressure - pressureOffset);
                edgeOffset += firingEase * (nextEdge - edgeOffset);
                float cycle = (float)firingPhase * (.25f * Tau);
                float quarter = MathF.Sin(cycle);
                float half = 2 * quarter * MathF.Cos(cycle);
                float s = 2 * half * (1 - 2 * quarter * quarter), c = 1 - 2 * half * half;
                float square = s * s;
                float sin2 = 2 * s * c, sin3 = s * (3 - 4 * square);
                float sin4 = 2 * sin2 * (1 - 2 * square);
                float sin5 = s * (5 - square * (20 - 16 * square));
                float pressure = ((.038f + .018f * rev + .064f * fill) * s
                    + (.023f + .048f * fill) * sin2) * (1 + pressureOffset);
                pressure += ((.011f + (.035f + .032f * rev) * fill) * sin3
                    + (.005f + (.023f + .028f * rev) * fill) * sin4
                    + (.003f + (.012f + .021f * rev) * fill) * sin5) * (.93f + pressureOffset + edgeOffset);
                pressure *= 1 + .054f * quarter + .12f * idling * idleTrim;
                float flow = grain * air.Next() * (.70f + .30f * c);
                float pulse = (exhaust.Low(pressure) + .16f * collector.Band(pressure + .023f * flow))
                    * (1 - .24f * shiftDip);
                float relief = Math.Max(0, charge - pedal);
                float breath = intake.Band(flow + fill * (.28f * sin3 + .34f * sin5));
                float draw = breath * (.022f + charge * (.101f + .18f * rev) + .067f * relief + .027f * shiftDip);
                float structure = half * (.010f + .011f * fill) + .13f * mount.Band(pressure);

                // Quiet tread wash and a little final-drive mesh. They go
                // to the road bus with the same speed on and off throttle.
                axlePhase += dt * (62 + 10.2f * speed);
                axlePhase -= (int)axlePhase;
                float pace = Unit(speed / 24.5f);
                float mesh = MathF.Sin((float)axlePhase * Tau) * (gear < 0 ? .037f : .009f);
                roadSound = pace * (.10f * pace * road.Band(grain * tread.Next()) + mesh) * (1 - .39f * cabin);
                return pulse * (1 - .54f * cabin) + draw * (1 - .71f * cabin) + structure * (.46f + .54f * cabin);
            }
        }

        float Horn(bool held)
        {
            bool on = held || hornHold > 0;
            if (hornHold > 0) hornHold--;
            horn += on ? (1 - horn) * attack : -horn * release;
            if (horn < .00001f) return 0;
            float sag = 1 - .041f * (1 - horn) * (1 - horn);
            float l = Tone(ref lowHornPhase, 377 * sag);
            float h = Tone(ref highHornPhase, 448 * sag);
            return .103f * horn * (l * (1.66f - .71f * l * l) + h * (1.74f - .86f * h * h));
        }

        float Tone(ref double phase, float hz)
        {
            phase += dt * hz;
            phase -= (int)phase;
            return MathF.Sin((float)phase * Tau);
        }

        static float Loop(float[] wave, double position)
        {
            int i = (int)position;
            int j = i + 1 < wave.Length ? i + 1 : 0;
            return wave[i] + (wave[j] - wave[i]) * (float)(position - i);
        }

        // Linear through the normal range. Only large simultaneous
        // transients reach the shoulder, which asymptotes to -1.2 dBFS.
        static float Limit(float v)
        {
            float a = Math.Abs(v) - .56f;
            if (a <= 0) return v;
            return Math.Sign(v) * (.56f + .31f * a / (.31f + a));
        }

        static float Unit(float v) => Math.Max(0, Math.Min(1, v));

        struct Side
        {
            public Filter Window, MasterHp;
            Filter contact, tread, gravelRattle, town, breeze, distanceLp, dc;
            float stone;

            public void Init(float dt)
            {
                Window.Tune(1780, dt);
                MasterHp.Tune(22, dt);
                distanceLp.Tune(2620, dt);
                gravelRattle.Tune(2510, dt, 1.27f);
                dc.Tune(34, dt);
            }

            public void Tune(float ratio, float dt, float roadHz, float breezeHz)
            {
                town.Tune(roadHz, dt, 1.94f);
                breeze.Tune(breezeHz, dt, .86f);
                contact.Tune(91 + 89 * ratio, dt, .9f);
                tread.Tune(796 + 487 * ratio, dt, .83f);
            }

            public float Roll(DriveSynth s, float[] sets, float[] tiles, float volume, float pan, out float street)
            {
                float a = s.noise.Next(), b = s.noise.Next();
                float body = s.rumble * town.Band(a);
                float air = breeze.Band(b);
                street = distanceLp.Low((body + s.wash * air) * pan + s.leaves * air);
                float tire = contact.Band(s.noise.Next()) * (.175f + .081f * s.cobbles - .063f * s.grass);
                float hiss = tread.Band(s.noise.Next()) * (.039f + .041f * s.grass + .086f * s.gravel);
                float joints = .151f * Loop(sets, s.distance) * s.cobbles
                    + .112f * Loop(tiles, s.distance) * s.paving;
                if (s.noise.Next() > 1 - s.speed * s.dt * 31) stone = b;
                stone *= 1 - s.mid * 29;
                float grit = gravelRattle.Band(stone * a) * .47f * s.gravel;
                return dc.High(tire + hiss + grit + s.travel.Legacy * joints) * volume;
            }
        }

        struct Shot
        {
            float[] data;
            float level, ratio;
            double offset;

            public void Play(float[] wave, float gain, float pitch)
            {
                data = wave;
                level = gain;
                ratio = pitch;
                offset = 0;
            }

            public bool Playing => data != null && offset < data.Length;

            public float PlayNext(float step)
            {
                if (!Playing) return 0;
                float v = Loop(data, offset);
                offset += step * ratio;
                return v * level;
            }
        }

        // Trapezoidal state-variable filter. Frequency changes preserve the
        // two integrator memories, including rapid changes during gear shifts.
        struct Filter
        {
            float a1, a2, a3, damping, memory1, memory2;

            public void Tune(float hz, float dt, float q = .7071f)
            {
                float g = MathF.Tan(MathF.PI * Math.Min(.42f, hz * dt));
                damping = 1 / q;
                a1 = 1 / (1 + g * (g + damping));
                a2 = g * a1;
                a3 = g * a2;
            }

            public void Reset() => memory1 = memory2 = 0;

            void Tick(float v, out float low, out float band)
            {
                float v3 = v - memory2;
                float v1 = a1 * memory1 + a2 * v3;
                low = memory2 + a2 * memory1 + a3 * v3;
                memory1 = 2 * v1 - memory1;
                memory2 = 2 * low - memory2;
                band = v1 * damping;
            }

            public float Low(float value) { Tick(value, out float low, out _); return low; }
            public float Band(float value) { Tick(value, out _, out float band); return band; }
            public float High(float value) { Tick(value, out float low, out float band); return value - low - band; }
        }
    }
}
