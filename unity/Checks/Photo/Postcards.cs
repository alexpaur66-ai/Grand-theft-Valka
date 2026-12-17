using System;
using System.IO;
using System.Numerics;
using PragueDrive;

internal static partial class Program
{
    static void Postcards()
    {
        string data = File.ReadAllText(Root + "PhotoStops.csv");
        var album = new PhotoWalk(data);
        var ground = new DistrictGround(File.ReadAllBytes(Root + "Ground.bytes"));
        Check(album.Total == 0 && album.Saved == 0 && album.Stops.Length == 12, "New photo collection");
        Check(!album.Add(null) && album.Find(null) == null, "Ordinary snapshot");
        foreach (var stop in album.Stops)
        {
            var eye = stop.Eye;
            Check(ground.Contains(eye.X, eye.Z) && album.At(eye, null) == stop, stop.Title);
            Check(album.Find(stop.Name) == stop && !album.Collected(stop), stop.Name);
            Check(Math.Abs(ground.Sample(eye.X, eye.Z).Height + 1.65f - eye.Y) < .01f, "Walk eye height");
            Check(!stop.Contains(eye + Vector3.UnitY) && !stop.Contains(eye + (stop.Radius + .1f) * Vector3.UnitZ),
                "Outside or upstairs");
            foreach (float aspect in new[] { 9f/16, 4f/3, 16f/9, 21f/9 })
            foreach (var offset in new[] { Vector3.Zero, Vector3.UnitZ * stop.Radius * .9f })
            {
                var shifted = eye + offset;
                var (yaw, pitch, focal) = stop.Compose(shifted, aspect);
                Check(focal >= PhotoCamera.MinFocal && focal <= stop.Focal, "Lens outside guide range");
                if (aspect >= 16f/9) Check(Math.Abs(focal - stop.Focal) < .001f, "Unexpected zoom");
                var rotation = Quaternion.CreateFromYawPitchRoll(yaw * MathF.PI / 180, pitch * MathF.PI / 180, 0);
                var forward = Vector3.Transform(Vector3.UnitZ, rotation);
                Check(Vector3.Dot(forward, Vector3.Normalize(stop.Subject - shifted)) > .99999f, "Subject drift");
                Check(stop.Framed(shifted, yaw + 360, pitch, focal, aspect), "Well aimed shot");
                Check(!stop.Framed(shifted, yaw + stop.Tolerance + .02f, pitch, focal, aspect)
                    && !stop.Framed(shifted, yaw, pitch, focal * .5f, aspect)
                    && !stop.Framed(shifted, yaw, pitch, float.NaN, aspect), "Unrelated shot counted");
            }
            Check(album.Add(stop) && !album.Add(stop), "Duplicate progress at " + stop.Title);
        }
        var copy = new PhotoWalk(data);
        copy.Restore(album.Saved);
        Check(album.Total == 12 && copy.Total == 12 && copy.Saved == 0xfff, "Saved collection did not reload");
        copy.Restore(-1);
        Check(copy.Total == 0 && copy.Saved == 0, "Damaged preferences");
        copy.Restore(1 << 12);
        Check(copy.Total == 0 && copy.Saved == 0, "Unknown album bit");
        LegacyCollections(copy, data);
        Console.WriteLine("PASS  Twelve photo walks, real eye heights, four aspect ratios, framing and save migration");
    }

    static void LegacyCollections(PhotoWalk album, string data)
    {
        Check(PhotoWalk.Key == "PragueDrive.PhotoWalk.v1", "Keep reading existing local collections");
        var oldTitles = new[]
        {
            "Anděl glass", "Anděl shops", "Domovy entrance", "Domovy court",
            "Na Knížecí roofs", "Na Knížecí lights", "Vyšehrad spires", "Pankrác skyline"
        };
        for (int bit = 0; bit < oldTitles.Length; bit++)
            Check(album.Stops[bit].Bit == 1 << bit && album.Stops[bit].Title == oldTitles[bit],
                "A saved mark changed identity at index " + bit);
        for (int mask = 0; mask <= 0xff; mask++)
        {
            album.Restore(mask);
            Check(album.Saved == mask && album.Total == BitOperations.PopCount((uint)mask),
                "Old collection did not restore: " + mask);
            for (int bit = 0; bit < album.Stops.Length; bit++)
                Check(album.Collected(album.Stops[bit]) == ((mask & (1 << bit)) != 0),
                    "Old collection credited the wrong mark at index " + bit);
        }
        Check(album.Add(album.Stops[11]), "Collect an uphill mark after upgrading");
        var restarted = new PhotoWalk(data);
        restarted.Restore(album.Saved);
        Check(restarted.Saved == (0xff | (1 << 11)) && restarted.Total == 9,
            "Keep both old and new marks after a restart");
    }
}
