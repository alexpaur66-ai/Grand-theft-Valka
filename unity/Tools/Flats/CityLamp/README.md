# Bedside lamp in the Anděl flat (tasks 362–364)

A brass swing-arm wall lamp with a linen cone shade over the right-hand pillow of the bed in the photographer's flat, and a rocker switch on the bedroom face of the partition, beside the opening from the living room. Press **E** at the switch to turn it on or off. The design is original and fictional, like the rest of the flat.

Nothing outside this folder changes in this PR. [HOOKS.md](HOOKS.md) has the integration: a 9,430-byte pack `Flats/CityLamp.bytes`, one small runtime class and a zero-context diff for `FlatView.cs`, the room shader, the pack catalogue and the PhotoLoop check.

## Files

| File | What it does |
| --- | --- |
| [lamp.py](lamp.py) | Geometry (964 triangles, 1,094 vertices) in the City flat's local frame from [layout.py](../layout.py), and the pack writer. Each vertex borrows the baked light transfer of the nearest plaster vertex of the wall it hangs on in the committed `City.bytes` (max distance 0.055 m), so daylight, pendants and ambient match the wall behind it. Shade and pilot dot use a new material kind 17 that glows with this switch only. |
| [light.py](light.py) | The shader's lamp term in NumPy, a traced reference with Embree against the real room geometry, and the on/off contrast table. Results in [light_report.json](light_report.json). |
| [checks.py](checks.py) | Reach, input ownership and clearances from the committed `CityPlan.csv`. Results in [report.json](report.json). |
| [Runtime/CityLamp.cs](Runtime/CityLamp.cs) | Switch state, the "who owns E" rule and the two shader vectors. System.Numerics only, no allocation. |
| [check/](check/) | .NET 8 console check of the runtime class against the real floor plans. |
| [hooks.diff](hooks.diff) | Zero-context integration diff against main `9be6478`. |

## Why this placement

- **Lamp.** The bedroom has one pendant and nothing local. The sconce plate is on the back wall (local z 8.75) at x −1.93, y 1.44. The shade bottom is 1.36 m above the floor, 0.319 m above the headboard top and 0.297 m out from the wall. It has no floor footprint, so walker walls and contacts are unchanged.
- **Switch.** A first try on the back wall between the bed and the radio console was out of reach: the closest standing point was 0.82 m away in plan, and the radio's E point was nearer from every standing point. On the partition at x −1.32, 0.116 m from its open end, the closest standing point is 0.27 m away. Height 1.14 m and rocker size copy the existing door switches in [shell.py](../shell.py).
- **Light.** Rebaking `City.bytes` would be a shared bake, and Blender isn't available here. The lamp is a per-pixel shader term with the same diffuse falloff as the baked reading lamp (0.85 m), the same warm colour and gain (1.58), a cone for the shade openings (56.9° below the bulb, 37.8° above), 22% through the fabric (an estimate, not measured), a soft end between 2.9 and 3.6 m, and a plane at the partition that keeps it in the bedroom. It casts no shadows. It adds 0.03 of warm fill to the whole room, as the reading lamp adds 0.043.

## Results

All from the commands below, on main `9be6478`.

**Reach and E ownership** (2 cm grid, walker as a 0.28 m half-width square, tested as an inscribed and a circumscribed disc because its turn is not modelled):

| | Inscribed | Circumscribed |
| --- | --- | --- |
| Area where E switches the lamp | 2.23 m² | 1.77 m² |
| Closest standing point to the switch | 0.27 m | 0.39 m |
| Shoulder to switch (shoulder 1.40 m up, an estimate) | 0.375 m | 0.469 m |
| Area within 1.43 m but behind the partition, refused | 1.26 m² | 0.99 m² |
| Radio, door, reading lamp areas | unchanged | unchanged |
| Picture frame area | 2.79 → 2.56 m² | 2.23 → 2.04 m² |

The frame loses only positions on the bedroom side that are nearer the switch. The rule is "nearest action in reach wins", so the E prompt never names a farther object.

**Runtime check** (`check/`): owns E at the closest bedroom point, refuses through the partition, leaves the frame and radio their E, refuses at the foot of the bed and in the garden flat. State starts off, stays on after leaving and coming back, and the shader vector is zero outside the Anděl flat. 100,000 calls of `Owns` and `Light` allocate 0 bytes.

**Light vs traced reference** (19,594 bedroom vertices): mean absolute error 0.025, 0.040 within 2.5 m of the bulb, 99th percentile 0.30. 2,753 vertices (14%) are too bright by more than 0.05 because the shader casts no shadows. The largest are on the radio and the console's legs under its top (up to 0.6 where the trace gives 0). The living room gets 0 from the shader. The trace gives at most 0.007 there through the opening.

**On/off contrast** (luminance ratio, ceiling pendants off, using the committed bake for daylight):

| Probe | Lamp term | Afternoon | Overcast | Blue hour | Night |
| --- | --- | --- | --- | --- | --- |
| Back wall below the sconce | 0.388 | 2.16× | 2.62× | 6.15× | 15.4× |
| Right pillow | 0.414 | 2.09× | 2.50× | 5.78× | 14.3× |
| Console top | 0.348 | 3.20× | 4.04× | 10.7× | 27.8× |

The back of the bedroom gets very little window light in the existing bake (the window channel is 1–2 of 255 there), so the lamp reads strongly even in the afternoon. The ratios are before the shader's `Expose` tone curve, so the on-screen difference is smaller.

**Seated reader** (estimate, not measured: head as a 0.10 m sphere over the pillow, crown 0.85 m above the mattress, 0.25 m in front of the headboard): 0.194 m clear of the shade rim in plan.

## Reproduce

```sh
python3 -B -m unittest discover -s unity/Tools/Flats/CityLamp
python3 -B unity/Tools/Flats/CityLamp/checks.py
python3 -B unity/Tools/Flats/CityLamp/lamp.py --pack /tmp/citylamp     # writes CityLamp.bytes
dotnet run -c Release --project unity/Tools/Flats/CityLamp/check
# Optional traced reference (Embree outside the repo):
pip install --target /tmp/pylib embreex trimesh
PYTHONPATH=/tmp/pylib python3 -B unity/Tools/Flats/CityLamp/light.py --report
```

The tests need NumPy only. The pack is byte-identical between runs. `light.py` takes about 4 s.

## Limits

- Not run in Unity or on Windows. The HLSL term is transcribed from `light.py`; a test compares its constants, but the shader was not compiled here. `FlatView.cs` with the diff compiles and passes in the PhotoLoop check (Unity shims).
- No shadows from the lamp, see above. A later Blender rebake could add a fifth channel instead.
- No switch sound. The click could reuse an existing UI or door sound; not chosen here.
- No controller mapping change: the switch uses the existing E interaction.
- The photo mode view and the offline Vulkan gallery checks were not run.
