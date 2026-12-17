# Player saloon art

The assembled bake installs the #308 coachwork, #311 cabin, and the fitted saloon driver. The detailed cabin replaces the traffic study's bulk seats and dashboard. The left front tweed card, existing handle, strap, winder, window and wing mirror all move with the door. The right front card keeps its fixed cabin trim.

Run from the repository root with the same Python, NumPy, Shapely and Pillow dependencies as the coachwork and cabin studies.

```sh
python3 -IB unity/Tools/PlayerSaloon/Assembled/install.py
python3 -B unity/Tools/metadata.py
python3 -IB unity/Tools/PlayerSaloon/Assembled/install.py --check
python3 -IB -m unittest discover -s unity/Tools/PlayerSaloon/Assembled -p 'test_*.py'
python3 -IB unity/Tools/Cabin/DriverPose/check_saloon_fit.py \
    --coachwork unity/Assets/PragueDrive/Resources/Car/Saloon.bytes \
    --cabin unity/Assets/PragueDrive/Resources/Car/SaloonCabin.bytes
python3 -IB unity/Tools/PlayerSaloon/Assembled/lens_view.py /tmp/saloon-lenses.png
```

`install.py --out DIRECTORY` writes all three packs there. The default is the installed Unity Car resource directory. The bake creates all three files before replacing any output. Adding the saloon preserves the original four GT and crossover driver batches.

## Mesh groups and transforms

The car frame follows [Coachwork contract v3](../Coachwork/contract.json). The cabin's [moving anchors](../Cabin/anchors.json) retain their original values.

| Resource and group | Local frame and contents |
|---|---|
| `Car/Saloon/body` | Suspended car frame. `Paint`, `Inserts` and `Glass`. |
| `Car/Saloon/doorL` | Hinge-relative `Paint`, `Trim`, `Mirror` and `Glass`. Place at (−0.810, 0.240, 0.800) and rotate +0…68° about (0, 0.99364, 0.11261) under the suspended body. |
| `Car/Saloon/wheelFL` · `wheelFR` · `wheelRL` · `wheelRR` | Each group has one renderer of the same name. Hubs at X ±0.680, Y 0.285, and front Z +1.210 or rear Z −1.210. |
| `Car/Saloon/front` · `stop` · `reverse` · `turnL` · `turnR` | Emissive lenses at their authored positions in the car frame. Each group has one renderer of the same name. |
| `Car/Saloon/shadow/contact` | Road-level contact grid. Uses the existing `Car/Contact` decal scaled to the saloon's track and wheelbase. |
| `Car/SaloonCabin/saloonCabin` | Fixed `Trim`, `Markings`, instrument lens `Glass`, centre and right `Mirror`. The wheel, three needles and three pedals use their own local frames from the cabin anchors. |
| `Car/Drivers/saloon` | Suspended-body `Driver near` and `Driver far` in the same render contract as the GT and crossover. |

Each car loads the shared driver pack and enables only its own group. The saloon pack has no legacy driver batch. The fixed seat eye remains (−0.380, 1.130, −0.020), with an 8° downward pitch and 68° vertical field of view. The instrument lens batch remains visible in that camera. Exterior window and lamp renderers remain independently addressable.

The two enamel meshes use white vertex color. Apply the linear `_BaseColor` multiplier with a vector property block on both `body/Paint` and `doorL/Paint`, including the default color.

| Finish | Original sRGB | Linear multiplier |
|---|---|---|
| Pine | `#3D5C49` | (0.04666509, 0.10702310, 0.06662594, 1) |
| Cream | `#E1DAC8` | (0.75294222, 0.70110189, 0.57758044, 1) |

## Fit verification

The mirror case and pane move together 62 mm aft of the study's position. The pull-handle cup moves rearward to clear the detailed dash during the first four degrees of opening. The upper and rear edges of the sash leave a narrow seal gap. The padded sweep stays inside the v3 envelope. The same walking and fallback points clear the car with the door shut or fully open as specified in the contract.

The fixed cabin lining and bench stop at the coachwork's four wheelhouses. The assembled test checks them against the actual tyres throughout front steering, bump and droop. This removes the pieces of cabin mesh that could show through the moving hubs.

The instrument lenses use vertex alpha 18/255. PragueSurface scales that to about 9.2% opacity face-on and at most 15.4% at grazing incidence. The exterior panes use alpha 82/255. The lens preview uses the same camera and cabin for both opacity values with an offline glass blend.
