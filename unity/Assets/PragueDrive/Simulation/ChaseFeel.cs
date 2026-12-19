namespace PragueDrive
{
    /// <summary>
    /// A chase-camera preset: offsets from the built-in chase and high-chase
    /// views, so Standard (all zero) is the camera exactly as built. The
    /// camera cycles them with F12. Values are design choices for feel.
    /// </summary>
    public readonly struct ChaseFeel
    {
        public readonly string Name, Note;
        public readonly float Follow;        // 1/s: how fast the camera swings behind the car
        public readonly float Distance;      // metres added to the trailing distance
        public readonly float SpeedPullBack; // metres added per full speed (90 km/h)
        public readonly float Lift;          // metres added to the camera height
        public readonly float Fov;           // degrees added to the field of view
        public readonly float FovSpeed;      // degrees added per full speed
        public readonly float FovKick;       // degrees added at full throttle, subtracted on braking
        public readonly float SlipFollow;    // 0..1: share of a slide's direction the camera adopts
        public readonly float SteerLead;     // degrees the camera looks into a turn at full lock

        ChaseFeel(string name, string note, float follow, float distance, float pullBack, float lift,
                  float fov, float fovSpeed, float fovKick, float slipFollow, float steerLead)
        {
            Name = name; Note = note;
            Follow = follow; Distance = distance; SpeedPullBack = pullBack; Lift = lift;
            Fov = fov; FovSpeed = fovSpeed; FovKick = fovKick; SlipFollow = slipFollow; SteerLead = steerLead;
        }

        // Matches the original constants: follow 10, FOV 57 + 4.5 at speed.
        public const float BaseFollow = 10f;

        public static readonly ChaseFeel Standard = new ChaseFeel("Standard", "as built",
            BaseFollow, 0, 0, 0, 0, 0, 0, 0, 0);

        // Close and low, FOV opens at speed and kicks on the throttle, the
        // camera trails a little in bends and reads the slide.
        public static readonly ChaseFeel Action = new ChaseFeel("Action", "close, wide at speed, reads slides",
            7.5f, -.55f, .9f, -.35f, 3f, 11f, 4.5f, .55f, 7f);

        // Slow, floaty and cinematic: long lag, further back, little FOV change.
        public static readonly ChaseFeel Cinematic = new ChaseFeel("Cinematic", "loose lag, further back",
            4.5f, .9f, .6f, .25f, -4f, 5f, 1.5f, .8f, 4f);

        // Locked behind the car: almost no lag, steady view.
        public static readonly ChaseFeel Locked = new ChaseFeel("Locked", "stiff, steady, little lag",
            22f, -.25f, 0f, -.1f, 2f, 3f, 0f, 0f, 0f);

        public static readonly ChaseFeel[] All = { Standard, Action, Cinematic, Locked };

        public static ChaseFeel Next(ChaseFeel current)
        {
            for (int i = 0; i < All.Length; ++i)
                if (All[i].Name == current.Name) return All[(i + 1) % All.Length];
            return Standard;
        }

        public static ChaseFeel At(int index) => index >= 0 && index < All.Length ? All[index] : Standard;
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
