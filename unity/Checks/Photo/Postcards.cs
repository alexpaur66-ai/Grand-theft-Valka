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
        Check(album.Total == 0 && album.Saved == 0 && album.Stops.Length == 8, "New photo collection");
        Check(!album.Add(null) && album.Find(null) == null, "Ordinary snapshot");
        foreach (var stop in album.Stops)
        {
            var eye = stop.Eye;
            Check(ground.Contains(eye.X, eye.Z) && album.At(eye, null) == stop, stop.Title);
            Check(album.Find(stop.Name) == stop && !album.Collected(stop), stop.Name);
            Check(Math.Abs(ground.Sample(eye.X, eye.Z).Height + 1.65f - eye.Y) < .01f, "Walk eye height");
            Check(!stop.Contains(eye + Vector3.UnitY) && !stop.Contains(eye + (stop.Radius + .1f) * Vector3.UnitZ),
                "Outside or upstairs");
            foreach (float aspect in new[] { 4f/3, 16f/9, 21f/9 })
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
        Check(album.Total == 8 && copy.Total == 8 && copy.Saved == album.Saved, "Saved collection did not reload");
        copy.Restore(-1);
        Check(copy.Total == 0 && copy.Saved == 0, "Damaged preferences");
        Console.WriteLine("PASS  Eight photo walks, real eye heights, three aspect ratios, manual framing, save and restore");
    }
}
