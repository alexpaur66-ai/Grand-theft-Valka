"""Apply the CourtCrockery hook by anchored text edits (safer than line numbers).

Run from the repository root:
    python3 -I unity/Tools/Soundscape/CourtyardLayers/apply_hook.py          # apply
    python3 -I unity/Tools/Soundscape/CourtyardLayers/apply_hook.py --check  # verify anchors only
    python3 -I unity/Tools/Soundscape/CourtyardLayers/apply_hook.py --diff   # print git diff -U0 after applying
Each anchor must occur exactly once; otherwise nothing is written.
"""
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOUND = Path("unity/Assets/PragueDrive/Sound")
EDITS = [
    (SOUND / "DriveSynth.cs",
     "        readonly HillCourtsSound hillCourts;\n",
     "        readonly HillCourtsSound hillCourts;\n        readonly CourtCrockery courtCrockery;\n"),
    (SOUND / "DriveSynth.cs",
     "            hillCourts = new HillCourtsSound(sampleRate);\n",
     "            hillCourts = new HillCourtsSound(sampleRate) { CourtMuted = true };\n"
     "            courtCrockery = new CourtCrockery(sampleRate);\n"),
    (SOUND / "DriveSynth.cs",
     "                hillCourts.Reset();\n",
     "                hillCourts.Reset();\n                courtCrockery.Reset();\n"),
    (SOUND / "DriveSynth.cs",
     "            hillCourts.MixInto(stereo, 2, frame.HillCourts, gain, frame.Paused);\n",
     "            hillCourts.MixInto(stereo, 2, frame.HillCourts, gain, frame.Paused);\n"
     "            courtCrockery.MixInto(stereo, 2, frame.HillCourts, gain, frame.Paused);\n"),
    (SOUND / "HillCourtsSound.cs",
     "        public const float SettleSeconds = 2.5f;\n",
     "        public const float SettleSeconds = 2.5f;\n"
     "        /// <summary>Leave the court to CourtCrockery; the garden is unchanged.</summary>\n"
     "        public bool CourtMuted;\n"),
    (SOUND / "HillCourtsSound.cs",
     "                Schedule(Court, false);\n",
     "                if (!CourtMuted) Schedule(Court, false);\n"),
]
for proj in ("unity/Checks/Sound/Sound.csproj", "unity/Checks/MixTransitions/MixTransitions.csproj"):
    a = '    <Compile Include="../../Assets/PragueDrive/Sound/HillCourtsSound.cs" />\n'
    EDITS.append((Path(proj), a, a + '    <Compile Include="../../Assets/PragueDrive/Sound/CourtCrockery.cs" />\n'))


def main():
    texts = {}
    for path, old, _ in EDITS:
        texts.setdefault(path, path.read_text(encoding="utf-8"))
    bad = [(str(p), o.strip()) for p, o, _ in EDITS if texts[p].count(o) != 1]
    if bad:
        for p, o in bad:
            print(f"anchor not unique or missing in {p}: {o}")
        return 1
    if "--check" in sys.argv:
        print(f"{len(EDITS)} anchors found once each")
        return 0
    for path, old, new in EDITS:
        texts[path] = texts[path].replace(old, new, 1)
    for path, text in texts.items():
        path.write_text(text, encoding="utf-8")
    shutil.copyfile(HERE / "CourtCrockery.cs", SOUND / "CourtCrockery.cs")
    print(f"applied {len(EDITS)} edits and copied CourtCrockery.cs (create its .meta)")
    if "--diff" in sys.argv:
        files = sorted({str(p) for p, _, _ in EDITS})
        print(subprocess.run(["git", "diff", "-U0", "--", *files], capture_output=True, text=True).stdout, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
