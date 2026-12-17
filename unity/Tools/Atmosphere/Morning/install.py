"""Anchored installer for the Clear morning preset (tasks 440-442).

Dry run by default; --apply writes. Every anchor must match exactly once in
the target file, files must use LF line endings, and a second install is
refused. Run from the repository root:

    python3 unity/Tools/Atmosphere/Morning/install.py [--root DIR] [--apply]
"""
import argparse, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import morning  # noqa: E402

ATMOS = "unity/Assets/PragueDrive/Atmosphere/PragueAtmosphere.cs"
GAME = "unity/Assets/PragueDrive/Runtime/PragueGame.cs"
MARK = "Look.Morning"

def edits():
    preset = morning.build()
    throw = "            else throw new ArgumentOutOfRangeException(nameof(look));\n"
    return {
        ATMOS: [
            ("        // Also the _PragueWeather values used by the sky and street shaders.\n"
             "        internal enum Look { Afternoon, Overcast, BlueHour, Night }\n",
             "        // Also the _PragueWeather values used by the sky and street shaders,\n"
             "        // except Morning, which the shaders draw as dry daylight (0).\n"
             "        internal enum Look { Afternoon, Overcast, BlueHour, Night, Morning }\n"),
            ('            _ => "Late afternoon"\n',
             '            Look.Morning => "Clear morning",\n            _ => "Late afternoon"\n'),
            ("Apply(Current == Look.Night ? Look.Afternoon : Current + 1);",
             "Apply(Current == Look.Morning ? Look.Afternoon : Current + 1);"),
            (throw, morning.csharp_set(preset) + throw),
            ("Shader.SetGlobalFloat(Weather, (float)look);",
             "Shader.SetGlobalFloat(Weather, look == Look.Morning ? 0 : (float)look);"),
            ("if (Current == Look.Afternoon) return;",
             "if (Current == Look.Afternoon || Current == Look.Morning) return;"),
        ],
        GAME: [
            ("if (atmosphere.Current == PragueAtmosphere.Look.Afternoon) Raining = false;",
             "if (atmosphere.Current == PragueAtmosphere.Look.Afternoon\n"
             "                || atmosphere.Current == PragueAtmosphere.Look.Morning) Raining = false;"),
            ("if (Raining && atmosphere.Current == PragueAtmosphere.Look.Afternoon)",
             "if (Raining && (atmosphere.Current == PragueAtmosphere.Look.Afternoon\n"
             "                            || atmosphere.Current == PragueAtmosphere.Look.Morning))"),
        ],
    }

def plan(root):
    out = {}
    for rel, pairs in edits().items():
        path = os.path.join(root, rel)
        with open(path, "rb") as fh:
            raw = fh.read()
        if b"\r\n" in raw:
            raise SystemExit("refused: CRLF line endings in " + rel)
        text = raw.decode("utf-8")
        if MARK in text:
            raise SystemExit("refused: already installed (%s found in %s)" % (MARK, rel))
        for old, new in pairs:
            n = text.count(old)
            if n != 1:
                raise SystemExit("refused: anchor matched %d times in %s: %r" % (n, rel, old[:70]))
            text = text.replace(old, new)
        out[rel] = text
    return out

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    result = plan(a.root)
    for rel, text in result.items():
        if a.apply:
            with open(os.path.join(a.root, rel), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        print(("applied " if a.apply else "would edit ") + rel)
    return 0

if __name__ == "__main__":
    sys.exit(main())
