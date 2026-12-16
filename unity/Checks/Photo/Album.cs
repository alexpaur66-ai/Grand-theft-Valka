using System;
using System.IO;
using PragueDrive;

internal static class Album
{
    internal static void Check()
    {
        if (!PhotoAlbum.Fits(3840, 2160) || !PhotoAlbum.Fits(5120, 2160) || PhotoAlbum.Fits(0, 0) ||
            PhotoAlbum.Fits(7680, 4320) || PhotoAlbum.Fits(int.MaxValue, int.MaxValue))
            throw new Exception("Photo size limits");

        var utc = new DateTime(2028, 2, 29, 23, 59, 59, 999, DateTimeKind.Utc);
        string root = Directory.CreateTempSubdirectory("prague-album-").FullName;
        try
        {
            // Stand-in encoder bytes. Storage must not append metadata or replace an existing photo.
            string a = PhotoAlbum.Save(root, utc, new byte[] { 1 });
            string b = PhotoAlbum.Save(root, utc, new byte[] { 2 });
            string c = PhotoAlbum.Save(root, utc.AddMilliseconds(1), new byte[] { 3 });
            string folder = Path.Combine(root, "Screenshots");
            if (a != "Prague-20280229-235959-999Z.png" || b != "Prague-20280229-235959-999Z-01.png" ||
                c != "Prague-20280301-000000-000Z.png" || Directory.GetFiles(folder).Length != 3 ||
                !File.ReadAllBytes(Path.Combine(folder, a)).AsSpan().SequenceEqual(new byte[] { 1 }) ||
                !File.ReadAllBytes(Path.Combine(folder, b)).AsSpan().SequenceEqual(new byte[] { 2 }))
                throw new Exception("Album name, rollover or collision");
            try { PhotoAlbum.Save("", utc, new byte[] { 1 }); throw new Exception("Accepted missing root"); }
            catch (IOException) { }
            try { PhotoAlbum.Save(root, utc, Array.Empty<byte>()); throw new Exception("Accepted empty frame"); }
            catch (InvalidDataException) { }
        }
        finally { Directory.Delete(root, true); }
        Console.WriteLine("PASS  local photo folder, bounds, UTC day rollover, collisions and original bytes");
    }
}
