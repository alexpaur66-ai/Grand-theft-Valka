# CC0 materials shortlist (packet 16)

16 CC0 sets (ambientCG, Poly Haven) for plaster, asphalt, setts and roof tile, compared with the game's own `FacadeLime`, `Asphalt` and `Setts` (the game has no roof texture file; roofs are in the atlas, not looked at here). Sheet, metrics and a scratch atlas are in `/mnt/project-files/studio/cc0-materials/`, not in Git. Shared atlas untouched.

```sh
python3 -I unity/Tools/MaterialStudy/CC0/study.py fetch /tmp/cc0/dl            # about 35 MB
python3 -I unity/Tools/MaterialStudy/CC0/study.py sheet /tmp/cc0/dl /tmp/cc0/out
python3 -I -B -m unittest discover -s unity/Tools/MaterialStudy/CC0 -p 'test_*.py'
```

Size: 1K (1024 px) source, test-bake at 512 px per role, colour only. Estimate for an RTX 4060: four 1K sets with normals are about 4 x (1.4 MB BC7 colour + 1.4 MB BC5 normal) = about 11 MB with mips (arithmetic, not measured in Unity). On main, `Asphalt.png.meta` and `Setts.png.meta` have `textureCompression: 0` (uncompressed); `FacadeLime.png.meta` has 2. Compression of the surfaces matters at least as much as the pick.

## Picks (by eye on the sheet; metrics in `metrics.csv` are measured)

| Role | Pick | Why | Doubt |
| --- | --- | --- | --- |
| plaster | Plaster003 | visible trowel relief, light warm white like FacadeLime | real tile size not read from the ambientCG page; would be set by eye |
| asphalt | Asphalt031 | grey with fine grain, close to existing Asphalt, std 15.8 vs near-flat 3 to 4 on the dark ones | lighter than the existing road; needs a darker tint |
| setts | PavingStones119 | small granite-like setts, joint dirt | green-brown cast; existing Setts are grey-blue mixed, so tint or choose 046 (paler, seam score 1.71 = a visible wrap edge) |
| roof | RoofingTiles012A | clay red-brown, plausible for Prague | very flat (std 3.7), seam 1.57; needs a photo of Smíchov roofs, none checked |

Rejected: `clay_roof_tiles` (odd leaf-like pattern), `grey_roof_tiles_02` (seam 2.73), `asphalt_02` (two long cracks repeat as stripes), `plaster_grey_04` (brown-grey, too blotchy for a lime façade).

## What is unknown

- Real physical size per tile for the ambientCG sets (Poly Haven lists it in its API; not read here).
- How they look lit in Unity (normals, roughness, URP shader). Not compiled or run in Unity.
- Whether Prague setts and plaster actually look like these. The sheet is an appearance comparison only, not a match to a real street.
- "Seam" is wrap edge step over interior step; about 1 means seamless. Not a Unity measure.
