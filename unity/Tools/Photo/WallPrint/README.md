# Wall print: hang a print-shop postcard at home (tasks 269–271)

Lets the player take a print made at the Anděl print shop ([#213](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/213)) and hang it in the existing picture frame of either flat. Nothing here is wired into the game: the shared runtime, packs, shaders and `Flats/` are unchanged. [HOOKS.md](HOOKS.md) has the integration snippets.

## Where the prints go

The two slots are the existing interactive photo mounts. [slots.py](slots.py) reads the exact `print` batch vertices from `Resources/Flats/Hill.bytes` and `City.bytes`, the `use,print` row of each plan, and recomputes the same quad from the Flats generator as a cross-check. Output: [slots.json](slots.json).

| Slot id | Flat | Mount (m) | Centre above floor | Generator drift |
| --- | --- | --- | --- | --- |
| `hill.sofa` | Na Konvářce garden flat, print over the sofa | 0.984 × 0.656 (3:2) | 1.694 m | 0.08 mm |
| `city.hall` | Anděl photographer’s flat, print in the hall | 0.984 × 0.656 (3:2) | 1.584 m | < 0.01 mm |

Both mounts face into the room (`drawn_normal_dot` 1.0). The frame and mount are fixed and landscape. A print keeps its own aspect inside the mount: a 16:9 shot shows 0.984 × 0.554 m, a portrait 405 × 720 print shows 0.369 × 0.656 m, centred, with the mount paper either side. Nothing is cropped or stretched. The same `_BaseMap_ST` convention as `FlatView.FramePhoto` is used.

## Behaviour ([Runtime/WallPrintRack.cs](Runtime/WallPrintRack.cs))

- Pure C#, generic over the caller's texture handle, no Unity types, files, network or saves.
- The print shop offers each print it hangs (`Offer`), with its pixel size and origin (`ShopPrint` or `ShopSample`). Null handles, unknown origin, sides outside 16–960 px or more than 960 × 720 pixels are refused. At most four offers, like the shop desk.
- At a frame, an explicit **E** starts a choice (`Begin(slotId)`); **T** steps through the offers newest first and then "leave the frame’s own linocut"; **E** confirms; walking away cancels. Only the two slot ids above are accepted.
- One print may hang in both flats. Handles are never created or destroyed here: `release` is called exactly once when the rack drops a handle it neither offers nor shows. The memory bound is six 960 × 720 RGBA32 textures with mips (about 22 MB), checked by `BytesHeld`.
- Prints last for the drive, like the existing frame. There is no save.

## Optional album path ([Runtime/WallPrintFiles.cs](Runtime/WallPrintFiles.cs))

Not needed for the shop flow, which uses textures already in memory. If the integrator later wants a print from a saved photo, `TryRead` opens only a name that `PhotoAlbum.Save` returned during this run, matching the album pattern, directly inside `Screenshots`, not a link, at most 64 MiB, with a PNG signature and IHDR within `PhotoAlbum.Fits` bounds (≤ 8192 px a side, ≤ 12 MP). It opens read-only and never writes, moves or removes a file. There is no file picker. Missing, invalid, oversized, foreign and linked files return a reason code. `PrintSize` gives the downscale target (≤ 960 × 720 landscape, ≤ 720 × 960 portrait).

## Checks

```sh
python3 -B unity/Tools/Photo/WallPrint/slots.py --check
dotnet run -c Release --project unity/Tools/Photo/WallPrint/Checks
```

The .NET check (109 checks) covers the slot table against `slots.json`, aspect and centring for landscape, portrait, square and extreme prints, the choose / cancel / confirm / take-down flow, both flats, capacity, single release, the memory bound, file refusals against a temporary album written by the real `PhotoAlbum.Save` (album bytes hashed before and after), and zero allocations for the per-frame queries. No Unity editor or player ran.
