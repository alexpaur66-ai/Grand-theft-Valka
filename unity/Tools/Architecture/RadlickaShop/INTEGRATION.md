# Integrating the Radlická hi-fi window

Base: main `64232c9`. Owner of the shared files: integration (Astra).

## 1. Apply the hook

[corner.diff](corner.diff) is a zero-context diff to `unity/Tools/Architecture/RadlickaCorner/corner.py` (an import after `from pathlib import Path`, and a guard round the shop-tile panel in `storefront()`). From the repository root:

```sh
git apply --unidiff-zero --check unity/Tools/Architecture/RadlickaShop/corner.diff
git apply --unidiff-zero unity/Tools/Architecture/RadlickaShop/corner.diff
git diff --check
```

`Smichov/buildings.py` already puts `unity/Tools/Architecture` on `sys.path`, so `from RadlickaShop import shop` resolves there and in `check_corner.py`. `shop.build()` returns 0 and draws nothing for every other bay, so the tile stays everywhere else. If the outline or pier split moves by more than 5 cm, `shop.matches()` fails and the old tile comes back instead of a misplaced scene.

## 2. Rebake and refresh

```sh
python3 unity/Tools/Smichov/buildings.py --mesh-only          # Houses.bytes
python3 unity/Tools/Architecture/RadlickaCorner/check_corner.py --json
```

With the hook applied in scratch on `64232c9`, the only change to `corner-anchors.json` was `triangles_added` 9,117 → 9,801 and `triangles_whole_building` 11,406 → 12,090; then all 11 RadlickaCorner tests and `Smichov/check_showcases.py` passed. Not run: the Houses rebake itself, the [Clearance](../RadlickaCorner/Clearance/README.md) replay against the installed pack, and the [evening survey](../../EveningRooms/README.md), which may pick up the new pane.

## 3. Check in the player

Walk south on the Radlická pavement from the corner, about 25 m. The bay is the fifth display window, just past the second entrance pair. Check the unlit display against the lit street at noon and the glass at night.
