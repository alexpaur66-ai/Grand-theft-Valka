"""Check that the former courtyard hook is present. This script only reads files."""
import argparse
from pathlib import Path

UNITY = Path(__file__).resolve().parents[3]
SOUND = Path("Assets/PragueDrive/Sound")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the source, metadata and mixer link")
    parser.parse_args()
    expected = {
        SOUND / "CourtCrockery.cs": "class CourtCrockery",
        SOUND / "CourtCrockery.cs.meta": "MonoImporter:",
        SOUND / "DriveSynth.cs": "crockery.MixInto(stereo, 2, frame.HillCourts",
        Path("Checks/Sound/Sound.csproj"): "/Sound/CourtCrockery.cs",
        Path("Checks/MixTransitions/MixTransitions.csproj"): "/Sound/CourtCrockery.cs",
    }
    missing = [str(path) for path, anchor in expected.items()
               if not (UNITY / path).is_file() or anchor not in (UNITY / path).read_text(encoding="utf-8")]
    if missing:
        print("Courtyard links missing in " + ", ".join(missing))
        return 1
    print("Courtyard source, Unity metadata and mixer links present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
