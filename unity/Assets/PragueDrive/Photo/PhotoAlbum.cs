using System;
using System.Globalization;
using System.IO;

namespace PragueDrive
{
    /// <summary>Write one finished frame. Only the file name is returned to the UI.</summary>
    internal static class PhotoAlbum
    {
        internal const string Folder = "Screenshots";

        // Bound the GPU readback and PNG encoder's working memory. Includes 4K and ultrawide.
        internal static bool Fits(int width, int height) =>
            width >= 480 && height >= 270 && width <= 8192 && height <= 8192 && (long)width * height <= 12000000;

        internal static string Save(string persistentDataPath, DateTime utc, byte[] png)
        {
            if (string.IsNullOrEmpty(persistentDataPath) || !Path.IsPathRooted(persistentDataPath))
                throw new IOException("Missing application data directory.");
            if (png == null || png.Length == 0) throw new InvalidDataException("Empty frame.");
            if (utc.Kind != DateTimeKind.Utc) throw new ArgumentException("Expected a UTC date.");

            var folder = Directory.CreateDirectory(Path.Combine(persistentDataPath, Folder));
            if ((folder.Attributes & FileAttributes.ReparsePoint) != 0)
                throw new IOException("Screenshots folder is a link.");
            string stamp = utc.ToString("yyyyMMdd-HHmmss-fff'Z'", CultureInfo.InvariantCulture);
            for (int i = 0; i < 100; i++)
            {
                string suffix = i == 0 ? "" : "-" + i.ToString("00", CultureInfo.InvariantCulture);
                string name = "Prague-" + stamp + suffix + ".png";
                string path = Path.Combine(folder.FullName, name);
                FileStream file;
                try { file = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None); }
                catch (IOException) when (File.Exists(path)) { continue; }
                try
                {
                    using (file) file.Write(png, 0, png.Length);
                    return name;
                }
                catch
                {
                    // CreateNew succeeded, so only this request's incomplete frame is removed.
                    File.Delete(path);
                    throw;
                }
            }
            throw new IOException("No free photo name.");
        }
    }
}
