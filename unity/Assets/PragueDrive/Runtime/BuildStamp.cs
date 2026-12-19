using UnityEngine;

namespace PragueDrive
{
    // Commit and date of the build, written by DesktopBuild.Build into
    // Resources/BuildStamp.txt (ignored by Git). Editor runs show "dev build".
    public static class BuildStamp
    {
        public const string Resource = "BuildStamp";
        static string label;

        public static string Label
        {
            get
            {
                if (label != null) return label;
                var text = Resources.Load<TextAsset>(Resource);
                string line = text != null ? text.text.Trim() : "";
                return label = line.Length > 0 ? line : "dev build";
            }
        }
    }
}
