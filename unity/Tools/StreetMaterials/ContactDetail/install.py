"""Anchored installer for the asphalt contact detail (tasks 404–406). Not applied in this PR.

Every edit names an exact anchor that must occur exactly once in the file at
main a845ffa; if any count differs, nothing is written. Run from the
repository root:

    python3 -I unity/Tools/StreetMaterials/ContactDetail/install.py --dry-run
    python3 -I unity/Tools/StreetMaterials/ContactDetail/install.py
    python3 -B unity/Tools/metadata.py          # writes ContactDetail.png.meta (linear, repeat)

It writes Resources/Smichov/ContactDetail.png and edits three shared files:
PragueSurface.shader (finish 4 only), MeshLibrary.cs and metadata.py.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))

SHADER = 'unity/Assets/PragueDrive/Resources/Shaders/PragueSurface.shader'
LIBRARY = 'unity/Assets/PragueDrive/Packs/MeshLibrary.cs'
METADATA = 'unity/Tools/metadata.py'
TILE = 'unity/Assets/PragueDrive/Resources/Smichov/ContactDetail.png'

# 23 degrees: cos .9205, sin .3907 (contact.py ANGLE_DEG); tile 0.64 m.
FRAGMENT = """                        float detailRelief = 0;
                        if (_Finish == 4)
                        {
                            // Arm's-length chippings: an original 0.64 m tile turned
                            // 23 degrees against the 4.7 m asphalt. Both channels
                            // average 0.5, so the mip chain fades it out at range.
                            float2 duv = float2(.9205 * pos.x - .3907 * pos.z, .3907 * pos.x + .9205 * pos.z) / .64;
                            half2 grain = SAMPLE_TEXTURE2D(_ContactDetail, sampler_BaseMap, duv).rg;
                            paint.rgb *= 1 + .5 * (2 * grain.r - 1);
                            detailRelief = (grain.g - .5) * .001;
                        }
"""

EDITS = [
    (SHADER, '        [NoScaleOffset] _StreetMask("Ground occlusion, wear, wetness", 2D) = "white" {}\n',
     '        [NoScaleOffset] _StreetMask("Ground occlusion, wear, wetness", 2D) = "white" {}\n'
     '        [NoScaleOffset] _ContactDetail("Asphalt chippings at arm\'s length", 2D) = "grey" {}\n'),
    (SHADER, '        TEXTURE2D(_StreetMask);\n',
     '        TEXTURE2D(_StreetMask);\n        TEXTURE2D(_ContactDetail);\n'),
    (SHADER, '                        float3 perturbed = TextureRelief(pos, n, texel.a * relief);\n',
     FRAGMENT + '                        float3 perturbed = TextureRelief(pos, n, texel.a * relief + detailRelief);\n'),
    (LIBRARY, '        readonly Texture2D city, street;\n', '        readonly Texture2D city, street, grain;\n'),
    (LIBRARY, '            street = Resources.Load<Texture2D>("Shaders/StreetMask");\n',
     '            street = Resources.Load<Texture2D>("Shaders/StreetMask");\n'
     '            grain = Resources.Load<Texture2D>("Smichov/ContactDetail");\n'),
    (LIBRARY, '            if (street) mat.SetTexture("_StreetMask", street);\n',
     '            if (street) mat.SetTexture("_StreetMask", street);\n'
     '            if (grain) mat.SetTexture("_ContactDetail", grain);\n'),
    (METADATA, 'LINEAR = {"Shaders/StreetMask", VALLEY}\n',
     'LINEAR = {"Shaders/StreetMask", "Smichov/ContactDetail", VALLEY}\n'),
    (METADATA, '"Paint", "Rail", "Verge", "LeafBark", "LeafCanopy", "RoofTile", "FacadeLime")\n',
     '"Paint", "Rail", "Verge", "LeafBark", "LeafCanopy", "RoofTile", "FacadeLime", "ContactDetail")\n'),
]


def plan(root=ROOT):
    """Return ({path: new_text}, errors). Each anchor must occur exactly once."""
    texts, errors = {}, []
    for rel, old, new in EDITS:
        text = texts.get(rel)
        if text is None:
            text = (root / rel).read_text(encoding='utf-8')
        count = text.count(old)
        if count != 1:
            errors.append(f'{rel}: anchor found {count} times: {old.strip()[:70]}')
            continue
        texts[rel] = text.replace(old, new, 1)
    if (root / TILE).exists():
        errors.append(f'{TILE} already exists')
    return texts, errors


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--root', type=Path, default=ROOT)
    a = ap.parse_args(argv)
    texts, errors = plan(a.root)
    if errors:
        print('\n'.join(errors))
        return 1
    print(f'{len(EDITS)} anchors matched once each in {len(texts)} files')
    if a.dry_run:
        return 0
    import contact
    for rel, text in texts.items():
        with open(a.root / rel, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
    contact.main(['--tile', str(a.root / TILE)])
    print('installed; now run python3 -B unity/Tools/metadata.py')
    return 0


if __name__ == '__main__':
    sys.exit(main())
