# Photograph Smíchov

Press **U** while driving or walking. The street freezes. Drag with either mouse button to orbit the GT, or look around from the same eye position on foot. Scroll to move closer or farther from the GT. On foot the wheel zooms the lens.

| Key | In photo mode |
| --- | --- |
| W / S | Lengthen / shorten the lens, 18–135 mm |
| Q / E | Tilt the horizon up to 30° either way |
| F | Frame a [photo walk](../PhotoWalk/README.md) subject when standing at its mark |
| R | Reset the composition |
| Tab | Hide or show controls |
| Space | Save one PNG in a desktop player |
| U / Esc | Restore your previous view and resume |
| M / P | Leave the camera and pause on the map |

The GT camera checks the baked street, obstacles and the frozen vehicle boxes. **Limited** means it moved in or up to keep a clear view. Decorative meshes and people can still obscure the shot. The lens extends again at up to 6 m/s as you move away from an obstacle. If no position is available, return to play and move before trying again.

## Find a photograph

Each press of Space saves one native-resolution game frame, including the selected lighting and lens effects. The map, dashboard and controls are absent. A small [OpenStreetMap credit](https://www.openstreetmap.org/copyright) remains. The Editor can preview the composition. Saving requires a Windows, macOS or Linux standalone player.

The folder is `Screenshots` under Unity's `Application.persistentDataPath`. On Windows with the default project settings, enter `%USERPROFILE%\AppData\LocalLow\Valka\Prague Drive\Screenshots` in File Explorer. The name uses the UTC date and time at the shutter press. A second image with the same timestamp gets a numeric suffix. The game adds no account, location or computer metadata and does not upload photos.

Allow space for the uncompressed frame and temporary encoder memory. The window must be at least 480 × 270, up to 12 million pixels and no more than 8192 pixels on either side. A large frame can briefly pause the controls during encoding.

## Verify before release

Run `dotnet run -c Release --project unity/Checks/Photo`. It checks contact against synthetic walls, slopes and the six mapped starts, then allocation behavior. The album check uses temporary byte samples to verify storage, UTC rollover and collision handling. Run the player checks below separately.

1. Enter from chase, seat and on foot. Verify the exterior GT appears in the orbit view. Confirm passing vehicles, tram, residents and drive time stop and engine sound pauses. Check both mouse buttons, full orbit near a wall, low close-ups at 3.2 m, horizon, zoom and reset.
2. Save with the strip visible and hidden. Check both PNGs in an image viewer for orientation, dimensions, color, the full credit and absence of controls. Hold Space to confirm just one file. Try a tiny window and a read-only folder.
3. From each view, leave with U and Esc. Check the exact previous lens, vehicle visibility, sound, instrument preference and motion resume. Change focus mid-shot and open the map with M or P. Check there is no delayed capture on resume.
