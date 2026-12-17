"""Anchored installer for F9 residents (tasks 413-415). Dry run by default.

python3 -I unity/Tools/Replay/StreetLife/install.py [--apply] [--root <repo>]

Copies StreetLifeTape.cs and StreetLifeCapture.cs into
unity/Assets/PragueDrive/Replay/ and makes 12 text edits in StreetCrowd.cs and
PragueGame.Replay.cs. Every anchor must occur exactly once, files must use LF
and must not already contain the change; otherwise nothing is written.
After --apply run `python3 unity/Tools/metadata.py --write` for the two new
.cs.meta files. Written against main 73f4963.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MARK = "StreetLifeTape"

CROWD = "unity/Assets/PragueDrive/Crowd/StreetCrowd.cs"
GAME = "unity/Assets/PragueDrive/Runtime/PragueGame.Replay.cs"
COPIES = ["StreetLifeTape.cs", "StreetLifeCapture.cs"]
TARGET = "unity/Assets/PragueDrive/Replay"

RECORDED_PRESENT = '''            // Replay pose, recorded by LookBack.StreetLifeTape. Same transforms as Present.
            internal void Present(LookBack.ResidentFrame pose, Mesh clothing, Mesh frame, Mesh cover)
            {
                bool carry = Umbrellas.Visible(pose.Arm) && frame && cover;
                frameRenderer.enabled = canopyRenderer.enabled = carry;
                if (carry)
                {
                    umbrella.SetLocalPositionAndRotation(Vector(pose.UmbrellaWorld), Rotation(pose.UmbrellaWorldRotation));
                    canopy.localScale = Vector(Umbrellas.CanopyScale(pose.Open));
                    if (frameMesh.sharedMesh != frame) frameMesh.sharedMesh = frame;
                    if (canopyMesh.sharedMesh != cover) canopyMesh.sharedMesh = cover;
                }
                body.SetLocalPositionAndRotation(Vector(pose.Origin), Rotation(pose.Rotation));
                body.localScale = Vector(pose.Scale);
                for (int i=0; i<joints.Length; i++)
                    joints[i].SetLocalPositionAndRotation(Vector(pose.Points[i]), Rotation(pose.Rotations[i]));
                if (renderer.sharedMesh != clothing)
                {
                    renderer.sharedMesh = clothing;
                    renderer.localBounds = WalkBounds;
                }
                renderer.enabled = true;
            }

'''

REPLAY_METHODS = '''        /// <summary>Nearest residents recorded for F9 beside the fleet tape.</summary>
        internal readonly LookBack.StreetLifeTape ReplayTape;
        int replayUsed;

        // Live rigs keep their last live pose under a hidden root during replay;
        // recorded people use their own rigs, so exit shows the live crowd unchanged.
        internal void SetReplayHidden(bool hidden)
        {
            root.gameObject.SetActive(!hidden);
            replayRoot.gameObject.SetActive(hidden);
        }

        /// <summary>Draw recorded residents (null hides them). Never reads or steps the live crowd.</summary>
        internal void ShowReplay(LookBack.ResidentFrame[] recorded)
        {
            int n = 0;
            if (recorded != null)
                foreach (var person in recorded)
                {
                    if (!person.Visible || n >= replayRigs.Length || person.Batch >= wardrobe.Length ||
                        person.UmbrellaStyle >= frames.Length) continue;
                    var rig = replayRigs[n] ??= new Rig(replayRoot, cloth, fabric);
                    rig.Present(person, wardrobe[person.Batch], frames[person.UmbrellaStyle], canopies[person.UmbrellaStyle]);
                    n++;
                }
            for (int i=n; i<replayUsed; i++) replayRigs[i].Hide();
            replayUsed = n;
        }'''

EDITS = [
    (CROWD, "        readonly Rig[] rigs;\n",
     "        readonly Rig[] rigs;\n        readonly Rig[] replayRigs;\n        readonly Transform replayRoot;\n"),
    (CROWD, "        internal void SetReplayHidden(bool hidden) => root.gameObject.SetActive(!hidden);", REPLAY_METHODS),
    (CROWD, "            internal void Present(Stride pose, Mesh clothing, Mesh frame, Mesh cover)\n",
     RECORDED_PRESENT + "            internal void Present(Stride pose, Mesh clothing, Mesh frame, Mesh cover)\n"),
    (CROWD, "            rigs = new Rig[street.Residents.Length];\n",
     "            rigs = new Rig[street.Residents.Length];\n"
     "            ReplayTape = LookBack.StreetLifeCapture.Tape(street.Residents.Length);\n"
     "            replayRigs = new Rig[ReplayTape.Slots];\n"),
    (CROWD, '            root = Child("Pavements", parent);\n',
     '            root = Child("Pavements", parent);\n'
     '            replayRoot = Child("Pavements replay", parent);\n'
     '            replayRoot.gameObject.SetActive(false);\n'),
    (CROWD, "            Object.Destroy(root.gameObject);\n",
     "            Object.Destroy(root.gameObject);\n            if (replayRoot) Object.Destroy(replayRoot.gameObject);\n"),
    (CROWD, "            patches.Clear();\n", "            patches.Clear();\n            ReplayTape.BeginStage();\n"),
    (CROWD, "                attention.Apply(pose, i);\n",
     "                attention.Apply(pose, i);\n"
     "                LookBack.StreetLifeCapture.Stage(ReplayTape, i, person, pose,\n"
     "                    2*Umbrellas.Palette(person) + (person.Batch & 1));\n"),
    (GAME, "        readonly LookBackTape replayTape = new();\n",
     "        readonly LookBackTape replayTape = new();\n        ResidentFrame[] replayResidents;\n"),
    (GAME, "            streetTape?.Clear();\n", "            streetTape?.Clear();\n            crowd?.ReplayTape.Clear();\n"),
    (GAME, "            StreetMotionCapture.Record(streetTape, replayTape.Newest, vehicles, replayTape.Segment != segment);\n",
     "            StreetMotionCapture.Record(streetTape, replayTape.Newest, vehicles, replayTape.Segment != segment);\n"
     "            crowd?.ReplayTape.Commit(replayTape.Newest, replayTape.Segment != segment);\n"),
    (GAME, "            LookBackCamera.Shot(",
     "            if (crowd != null)\n"
     "            {\n"
     "                var people = crowd.ReplayTape;\n"
     "                if (replayResidents == null)\n"
     "                {\n"
     "                    replayResidents = new ResidentFrame[people.Slots];\n"
     "                    for (int i = 0; i < replayResidents.Length; i++) replayResidents[i] = new ResidentFrame(people.JointCount);\n"
     "                }\n"
     "                crowd.ShowReplay(people.TrySample(replay.TapeTime, replayResidents) ? replayResidents : null);\n"
     "            }\n"
     "            LookBackCamera.Shot("),
]


def plan(root):
    texts, problems = {}, []
    for path in {e[0] for e in EDITS}:
        with open(os.path.join(root, path), "rb") as f:
            raw = f.read()
        if b"\r\n" in raw:
            problems.append(f"{path}: CRLF line endings")
        text = raw.decode("utf-8")
        if MARK in text:
            problems.append(f"{path}: already installed")
        texts[path] = text
    for name in COPIES:
        if os.path.exists(os.path.join(root, TARGET, name)):
            problems.append(f"{TARGET}/{name}: already exists")
    for path, anchor, replacement in EDITS:
        n = texts[path].count(anchor)
        if n != 1:
            problems.append(f"{path}: anchor found {n} times: {anchor.strip()[:70]}")
            continue
        texts[path] = texts[path].replace(anchor, replacement, 1)
    return texts, problems


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--root", default=os.path.normpath(os.path.join(HERE, "../../../..")))
    args = ap.parse_args(argv)
    texts, problems = plan(args.root)
    if problems:
        for p in problems:
            print("refused:", p)
        return 1
    print(f"{len(EDITS)} anchors matched exactly once in {len(texts)} files; {len(COPIES)} new files")
    if not args.apply:
        print("dry run: nothing written (use --apply)")
        return 0
    for path, text in texts.items():
        with open(os.path.join(args.root, path), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    for name in COPIES:
        shutil.copyfile(os.path.join(HERE, name), os.path.join(args.root, TARGET, name))
    print("applied; now run: python3 unity/Tools/metadata.py --write")
    return 0


if __name__ == "__main__":
    sys.exit(main())
