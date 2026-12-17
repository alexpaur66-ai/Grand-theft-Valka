#!/usr/bin/env python3
"""Install WindowLife (tasks 512–514) into a checkout. Dry run unless --apply.

Every anchor must occur exactly once in its file or nothing is written.
A second run and CRLF files are refused. Run from anywhere:

    python3 -I unity/Tools/Architecture/WindowLife/install.py            # dry run
    python3 -I unity/Tools/Architecture/WindowLife/install.py --apply
    python3 -I unity/Tools/Architecture/WindowLife/install.py --root /tmp/scratch --apply
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SNIPPET = (HERE / "window_life.hlsl").read_text(encoding="utf-8")
SHADER = "unity/Assets/PragueDrive/Resources/Shaders/PragueSurface.shader"
LIBRARY = "unity/Assets/PragueDrive/Packs/MeshLibrary.cs"
ROOM_TEST = "unity/Tools/EveningRooms/test_evening_rooms.py"
MARKER = "WindowLife"

# (file, anchor, replacement). The anchor text is kept in each replacement.
EDITS = [
    (SHADER,
     '        [HideInInspector] _PragueTramEnd("Reversed tram lamp atlas", Float) = 0\n',
     '        [HideInInspector] _PragueTramEnd("Reversed tram lamp atlas", Float) = 0\n'
     '        [HideInInspector] _WindowLife("Animated evening windows", Float) = 0\n'),
    (SHADER,
     '            float _Finish, _ProbePass, _PragueTramEnd;\n',
     '            float _Finish, _ProbePass, _PragueTramEnd, _WindowLife;\n'),
    (SHADER,
     '            // dpdx/dpdy and dcx/dcy are taken outside any per-pixel branch.\n',
     SNIPPET + '            // dpdx/dpdy and dcx/dcy are taken outside any per-pixel branch.\n'),
    (SHADER,
     '                bool screen = occupancy >= .40 && occupancy < .48;\n',
     '                bool screen = occupancy >= .40 && occupancy < .48;\n'
     '                half4 life = WindowLife(key, level, screen);\n'
     '                level = life.x;\n'),
    (SHADER,
     '                half3 room = surface * lamp * glow * level;\n',
     '                half3 room = surface * lamp * glow * level;\n'
     '                room *= WindowShadow(life, h, left, right, floorY);\n'),
    (SHADER,
     '                half fold = .72 + .28 * sin(c.x * 57.1);\n',
     '                half fold = .72 + .28 * sin(c.x * 57.1 + life.w);\n'),
    (SHADER,
     '                    half reach = .5 * width - (.10 + .22 * g2) * width;\n',
     '                    half reach = .5 * width - (.10 + .22 * g2) * width;\n'
     '                    reach -= life.y * width;\n'),
    (LIBRARY,
     '            var key = (item.texture, item.mode, item.smoothness, item.metallic, item.doubleSided, kind);\n',
     '            // Tools/Architecture/WindowLife: the Ženské domovy sashes get their own material.\n'
     '            bool life = kind == 10 && pack == "Smichov/Domovy";\n'
     '            var key = (item.texture, item.mode, item.smoothness, item.metallic, item.doubleSided, life ? -10 : kind);\n'),
    (LIBRARY,
     '            mat.SetFloat("_Finish", kind);\n',
     '            mat.SetFloat("_Finish", kind);\n'
     '            if (life) mat.SetFloat("_WindowLife", 1);\n'),
    (ROOM_TEST,
     '"_PragueRainGlass", "_PragueRainWipe", "_ProbePass", "_Finish", "_PragueTramEnd",\n',
     '"_PragueRainGlass", "_PragueRainWipe", "_ProbePass", "_Finish", "_PragueTramEnd", "_WindowLife",\n'),
    (ROOM_TEST,
     'source = ("#define real half\\nfloat3 _WorldSpaceCameraPos;\\n"\n',
     'source = ("#define real half\\nfloat3 _WorldSpaceCameraPos;\\nfloat _WindowLife, _ProbePass;\\n"\n'),
]


def plan(root):
    """Return {path: new text}. Raises SystemExit on any refusal."""
    texts = {}
    for rel, _, _ in EDITS:
        if rel in texts:
            continue
        path = root / rel
        if not path.is_file():
            raise SystemExit(f"missing {rel}")
        raw = path.read_bytes()
        if b"\r\n" in raw:
            raise SystemExit(f"refusing CRLF line endings in {rel}")
        text = raw.decode("utf-8")
        if MARKER in text:
            raise SystemExit(f"already installed: {rel} mentions {MARKER}")
        texts[rel] = text
    for rel, anchor, new in EDITS:
        count = texts[rel].count(anchor)
        if count != 1:
            raise SystemExit(f"anchor found {count} times in {rel}: {anchor.strip()[:70]}")
        texts[rel] = texts[rel].replace(anchor, new, 1)
    return texts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=HERE.parents[3])
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    texts = plan(args.root.resolve())
    for rel in texts:
        print(("write " if args.apply else "would write ") + rel)
    if args.apply:
        for rel, text in texts.items():
            (args.root / rel).write_bytes(text.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
