namespace PragueDrive
{
    /// <summary>
    /// A driving-feel preset: plain multipliers on the existing model, so the
    /// Standard preset (every value 1, damping 0) leaves DriveModel bit for bit
    /// as it was. Every number is a design value chosen for feel, not a
    /// measurement of a real car. The player cycles the presets in game (F11).
    /// </summary>
    public readonly struct DriveFeel
    {
        public readonly string Name, Note;
        public readonly float Pull;          // engine pull, all gears
        public readonly float Brake;         // pedal braking, per unit grip
        public readonly float SteerRate;     // how fast the wheel turns to the key
        public readonly float Lock;          // available steering lock
        public readonly float Grip;          // both axles
        public readonly float RearGrip;      // extra on the rear axle, below 1 oversteers
        public readonly float Stiffness;     // tyre response to slip angle
        public readonly float YawInertia;    // below 1 turns in faster, above 1 feels heavier
        public readonly float YawDamping;    // 1/s, settles a spin so the car straightens (0 = none)
        public readonly float HandbrakeSlide; // 1 = as before; more releases the rear axle further
        public readonly float Body;          // pitch and roll of the body under load

        DriveFeel(string name, string note, float pull, float brake, float steerRate, float steerLock,
                  float grip, float rearGrip, float stiffness, float yawInertia, float yawDamping,
                  float handbrake, float body)
        {
            Name = name; Note = note;
            Pull = pull; Brake = brake; SteerRate = steerRate; Lock = steerLock;
            Grip = grip; RearGrip = rearGrip; Stiffness = stiffness; YawInertia = yawInertia;
            YawDamping = yawDamping; HandbrakeSlide = handbrake; Body = body;
        }

        public static readonly DriveFeel Standard = new DriveFeel("Standard", "as built",
            1f, 1f, 1f, 1f, 1f, 1f, 1f, 1f, 0f, 1f, 1f);

        // Street-racer forgiving: quick off the line, strong brakes, a car that
        // turns in at once and settles itself, a handbrake that throws the tail
        // out and lets go again.
        public static readonly DriveFeel Arcade = new DriveFeel("Arcade", "quick, grippy, forgiving",
            1.28f, 1.12f, 1.45f, 1.0f, 1.18f, 1f, 1.12f, .84f, .55f, 1.22f, 1.25f);

        // Weight on the nose: slower to pull, slower to turn in, long brake
        // dive, body rolls over in bends.
        public static readonly DriveFeel Heavy = new DriveFeel("Heavy", "weighty, planted, slow to turn in",
            .84f, .92f, .72f, .96f, .96f, 1f, .92f, 1.3f, 0f, .95f, 1.4f);

        // Tail-happy: the rear axle lets go early and the handbrake holds a slide.
        public static readonly DriveFeel Drift = new DriveFeel("Drift", "loose tail, long slides",
            1.2f, 1f, 1.35f, 1.08f, 1f, .78f, 1f, .92f, .15f, 1.5f, 1.2f);

        public static readonly DriveFeel[] All = { Standard, Arcade, Heavy, Drift };

        public static DriveFeel Next(DriveFeel current)
        {
            for (int i = 0; i < All.Length; ++i)
                if (All[i].Name == current.Name) return All[(i + 1) % All.Length];
            return Standard;
        }

        public static DriveFeel At(int index) => index >= 0 && index < All.Length ? All[index] : Standard;
        public int Index
        {
            get
            {
                for (int i = 0; i < All.Length; ++i)
                    if (All[i].Name == Name) return i;
                return 0;
            }
        }
    }
}
