using System;
using System.Collections.Generic;
using System.IO;
using System.Text.RegularExpressions;

namespace PragueDrive
{
    // Optional read-only path from the game's own photo album to a print.
    // Only a file name the game itself returned from PhotoAlbum.Save during
    // this run may be opened; there is no picker, scan, write or delete.
    // The caller decodes the bytes and downsizes to WallPrintRack.MaxSide.
    internal static class WallPrintFiles
    {
        internal const long MaxBytes = 64L << 20;   // generous for a 12 MP PNG
        static readonly Regex Name = new Regex(@"^Prague-\d{8}-\d{6}-\d{3}Z(-\d{2})?\.png$",
                                                RegexOptions.CultureInvariant);
        static readonly byte[] Signature = { 137, 80, 78, 71, 13, 10, 26, 10 };

        internal enum Result { Ok, NotGameCreated, BadName, Missing, Link, TooLarge, NotPng, BadSize, Unreadable }

        internal static Result TryRead(string persistentDataPath, string name, ICollection<string> savedThisRun,
                                       out byte[] png, out int width, out int height)
        {
            png = null; width = height = 0;
            if (name == null || !Name.IsMatch(name)) return Result.BadName;
            if (savedThisRun == null || !savedThisRun.Contains(name)) return Result.NotGameCreated;
            if (string.IsNullOrEmpty(persistentDataPath) || !Path.IsPathRooted(persistentDataPath)) return Result.Missing;
            try
            {
                var folder = new DirectoryInfo(Path.Combine(persistentDataPath, PhotoAlbumFolder));
                if (!folder.Exists) return Result.Missing;
                if ((folder.Attributes & FileAttributes.ReparsePoint) != 0) return Result.Link;
                var file = new FileInfo(Path.Combine(folder.FullName, name));
                if (!string.Equals(file.DirectoryName, folder.FullName.TrimEnd(Path.DirectorySeparatorChar), StringComparison.Ordinal))
                    return Result.BadName;
                if (!file.Exists) return Result.Missing;
                if ((file.Attributes & FileAttributes.ReparsePoint) != 0) return Result.Link;
                if (file.Length > MaxBytes) return Result.TooLarge;
                if (file.Length < 33) return Result.NotPng;
                byte[] bytes;
                using (var s = new FileStream(file.FullName, FileMode.Open, FileAccess.Read, FileShare.Read))
                {
                    if (s.Length > MaxBytes) return Result.TooLarge;
                    bytes = new byte[s.Length];
                    int read = 0;
                    while (read < bytes.Length)
                    {
                        int n = s.Read(bytes, read, bytes.Length - read);
                        if (n <= 0) return Result.Unreadable;
                        read += n;
                    }
                }
                var r = Header(bytes, out width, out height);
                if (r != Result.Ok) { width = height = 0; return r; }
                png = bytes;
                return Result.Ok;
            }
            catch (UnauthorizedAccessException) { return Result.Unreadable; }
            catch (IOException) { return Result.Unreadable; }
        }

        // Same folder name as PhotoAlbum.Folder (kept local so this file
        // compiles on its own in the check project).
        internal const string PhotoAlbumFolder = "Screenshots";

        // PNG signature and IHDR, bounded like PhotoAlbum.Fits.
        internal static Result Header(byte[] b, out int width, out int height)
        {
            width = height = 0;
            if (b == null || b.Length < 33) return Result.NotPng;
            for (int i = 0; i < 8; i++) if (b[i] != Signature[i]) return Result.NotPng;
            if (Be(b, 8) != 13 || b[12] != 'I' || b[13] != 'H' || b[14] != 'D' || b[15] != 'R') return Result.NotPng;
            long w = (uint)Be(b, 16), h = (uint)Be(b, 20);
            if (w < 1 || h < 1 || w > 8192 || h > 8192 || w * h > 12000000) return Result.BadSize;
            width = (int)w; height = (int)h;
            return Result.Ok;
        }

        static int Be(byte[] b, int i) => b[i] << 24 | b[i + 1] << 16 | b[i + 2] << 8 | b[i + 3];

        // Size to downsample a valid album image to before it becomes a print.
        internal static (int w, int h) PrintSize(int width, int height)
        {
            double s = Math.Min(1.0, Math.Min(960.0 / width, 720.0 / height));
            if (height > width) s = Math.Min(1.0, Math.Min(720.0 / width, 960.0 / height));
            return (Math.Max(WallPrintRack<object>.MinSide, (int)Math.Round(width * s)),
                    Math.Max(WallPrintRack<object>.MinSide, (int)Math.Round(height * s)));
        }
    }
}
