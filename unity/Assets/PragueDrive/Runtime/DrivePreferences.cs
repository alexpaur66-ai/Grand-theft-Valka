using System.Globalization;

namespace PragueDrive
{
    // One local record. Version 1 uses the MixBus order and the four GT finishes.
    internal readonly struct DrivePreferences
    {
        public const string Key = "PragueDrive.FreeRoam.v1";
        public readonly MixLevels Levels;
        public readonly bool Muted, Gloves;
        public readonly int Paint;

        public DrivePreferences(MixLevels levels, bool muted, int paint, bool gloves)
        {
            Levels = levels;
            Muted = muted;
            Paint = paint;
            Gloves = gloves;
        }

        public string Encode() => string.Join(",", new[] {
            Levels[MixBus.Master], Levels[MixBus.Engine], Levels[MixBus.Road],
            Levels[MixBus.Ambience], Levels[MixBus.Radio], Muted ? 1 : 0, Paint, Gloves ? 1 : 0
        });

        // Reject the whole record before applying any channels or indexing the paint table.
        public static DrivePreferences Decode(string text, int paintCount)
        {
            if (string.IsNullOrEmpty(text) || text.Length > 25) return default;
            string[] fields = text.Split(',');
            if (fields.Length != 8) return default;
            var values = new int[8];
            for (int i = 0; i < fields.Length; i++)
                if (!int.TryParse(fields[i], NumberStyles.None, CultureInfo.InvariantCulture, out values[i])
                    || values[i] > 100) return default;
            if (values[5] > 1 || values[6] >= paintCount || values[7] > 1) return default;
            var levels = default(MixLevels);
            for (int i = 0; i < 5; i++) levels = levels.With((MixBus)i, values[i]);
            return new DrivePreferences(levels, values[5] == 1, values[6], values[7] == 1);
        }
    }
}
