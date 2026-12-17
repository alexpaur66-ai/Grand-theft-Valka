using System;
using static PragueDrive.HillCourtsPlaces;

namespace PragueDrive
{
    internal static class HillCourtsAcoustics
    {
        public static float Enclosure(bool room, bool cockpit, float leftDoor, float rightDoor)
        {
            if (room) return 1;
            if (!cockpit) return 0;
            return 1 - .65f * Math.Clamp(Math.Max(leftDoor, rightDoor), 0, 1);
        }

        public static HillCourtsListener At(float x, float y, float z, float rightX, float rightZ,
                                            float indoor, float rain, float daylight, SightLine sight)
        {
            float garden = Opening(sight, x, y, z, GardenX, GardenY, GardenZ, GardenReach);
            float court = Opening(sight, x, y, z, CourtX, CourtY, CourtZ, CourtReach);
            return HillCourtsListener.At(x, z, rightX, rightZ, indoor, rain, daylight, garden, court);
        }

        static float Opening(SightLine sight, float x, float y, float z,
                             float sourceX, float sourceY, float sourceZ, float reach)
        {
            float dx = sourceX - x, dz = sourceZ - z;
            float d2 = dx * dx + dz * dz;
            if (sight == null || !(d2 > .01f && d2 < reach * reach)) return 1;
            // Give the source width, so a wall edge darkens it over a short
            // distance instead of switching the entire sound at once.
            float spread = .7f / MathF.Sqrt(d2);
            float u = dz * spread, v = -dx * spread;
            int open = 0;
            if (sight.SoundClear(x, y, z, sourceX - u, sourceY, sourceZ - v)) ++open;
            if (sight.SoundClear(x, y, z, sourceX, sourceY, sourceZ)) ++open;
            if (sight.SoundClear(x, y, z, sourceX + u, sourceY, sourceZ + v)) ++open;
            return open / 3f;
        }
    }
}
