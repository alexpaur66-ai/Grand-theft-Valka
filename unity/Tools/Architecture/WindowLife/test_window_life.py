"""Tests for WindowLife (tasks 512–514). Run from the repository root:

    python3 -I -B -m unittest discover -s unity/Tools/Architecture/WindowLife -p 'test_*.py'
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
import install  # noqa: E402
import window_life as wl  # noqa: E402

SNIPPET = (HERE / "window_life.hlsl").read_text(encoding="utf-8")
GAME = ROOT / "unity/Assets/PragueDrive/Runtime/PragueGame.cs"
REPLAY = ROOT / "unity/Assets/PragueDrive/Runtime/PragueGame.Replay.cs"


def scratch():
    tmp = Path(tempfile.mkdtemp())
    for rel in {e[0] for e in install.EDITS}:
        (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp / rel)
    return tmp


class Installer(unittest.TestCase):
    def test_dry_run_writes_nothing_and_apply_once(self):
        tmp = scratch()
        try:
            before = {rel: (tmp / rel).read_bytes() for rel in {e[0] for e in install.EDITS}}
            install.main(["--root", str(tmp)])
            self.assertEqual(before, {rel: (tmp / rel).read_bytes() for rel in before})
            install.main(["--root", str(tmp), "--apply"])
            text = (tmp / install.SHADER).read_text(encoding="utf-8")
            self.assertEqual(text.count("WindowLife(key, level, screen)"), 1)
            self.assertEqual(text.count("half4 WindowLife("), 1)
            with self.assertRaises(SystemExit):
                install.main(["--root", str(tmp), "--apply"])
        finally:
            shutil.rmtree(tmp)

    def test_crlf_refused(self):
        tmp = scratch()
        try:
            p = tmp / install.LIBRARY
            p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
            with self.assertRaises(SystemExit):
                install.plan(tmp)
        finally:
            shutil.rmtree(tmp)

    def test_changes_stay_in_the_room_function_and_declarations(self):
        tmp = scratch()
        try:
            old = (tmp / install.SHADER).read_text(encoding="utf-8")
            install.main(["--root", str(tmp), "--apply"])
            new = (tmp / install.SHADER).read_text(encoding="utf-8")
            start, end = new.index("            // Windows in motion"), new.index("            // Approximate area lighting")
            outside = new[:start] + new[end:]
            # Outside the room code only the property and the material constant change.
            removed = set(old.splitlines()) - set(new.splitlines())
            added = [l for l in set(outside.splitlines()) - set(old.splitlines())]
            self.assertEqual(sorted(l.strip() for l in added),
                             ['[HideInInspector] _WindowLife("Animated evening windows", Float) = 0',
                              "float _Finish, _ProbePass, _PragueTramEnd, _WindowLife;"])
            self.assertEqual(sorted(l.strip() for l in removed),
                             ["float _Finish, _ProbePass, _PragueTramEnd;",
                              "half fold = .72 + .28 * sin(c.x * 57.1);"])
            # Same keywords, no texture reads, loops or derivatives in the new code.
            self.assertEqual(new.count("#pragma multi_compile"), old.count("#pragma multi_compile"))
            for banned in ("SAMPLE_TEXTURE", "for (", "while (", "ddx(", "ddy(", "discard", "_Time"):
                self.assertNotIn(banned, SNIPPET)
            # ApartmentRoom() still runs only after dusk: the call site is untouched.
            self.assertEqual(new.count("ApartmentRoom("), 2)
            lib = (tmp / install.LIBRARY).read_text(encoding="utf-8")
            self.assertIn('bool life = kind == 10 && pack == "Smichov/Domovy";', lib)
            self.assertEqual(lib.count('SetFloat("_WindowLife", 1)'), 1)
        finally:
            shutil.rmtree(tmp)

    def test_evening_rooms_tests_pass_after_install(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            # Copy what the EveningRooms tests read.
            for rel in ("unity/Tools/EveningRooms", "unity/Assets/PragueDrive/Resources/Shaders",
                        "unity/Assets/PragueDrive/Packs", "unity/Tools/Smichov/data"):
                shutil.copytree(ROOT / rel, tmp / rel)
            res = ROOT / "unity/Assets/PragueDrive/Resources"
            for p in res.rglob("*.bytes"):
                q = tmp / p.relative_to(ROOT)
                q.parent.mkdir(parents=True, exist_ok=True)
                q.symlink_to(p)
            (tmp / "unity/Assets/PragueDrive/Resources/Smichov/Route.csv").symlink_to(res / "Smichov/Route.csv")
            install.main(["--root", str(tmp), "--apply"])
            done = subprocess.run([sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s",
                                   "unity/Tools/EveningRooms", "-p", "test_*.py"],
                                  cwd=tmp, capture_output=True, text=True, timeout=600)
            self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        finally:
            shutil.rmtree(tmp)


class Mirror(unittest.TestCase):
    def test_hlsl_constants_match_the_mirror(self):
        for snippet in ("RoomHash(key ^ 0x5bd1e995u)", "uint pick = k & 15;", "120 + ((k >> 4) & 63)",
                        "((k >> 10) & 1023) / 1024.0", "20 + ((k >> 20) & 31)", "smoothstep(40, 40.3, s)",
                        "25 + ((k >> 20) & 31)", "smoothstep(30, 30.3, s)", "(s - 60) / 6",
                        "2.4 * u - 1.2", ".30 * smoothstep(50, 54, s)", "30 + ((k >> 20) & 31)",
                        ".9 * sin(.8 * t", "float a = (h.x - x) / .28;", "1 - .55 * exp(-a * a) * body",
                        "smoothstep(floorY + 1.55, floorY + 1.80, h.y)", "_PragueBreezeTime",
                        "if (_WindowLife < .5 || _ProbePass > .5) return life;"):
            self.assertIn(snippet, SNIPPET)

    def test_disabled_and_probe_are_identity(self):
        for key in range(0, 2 ** 32, 2 ** 32 // 997):
            for level in (0.0, .32, 1.0):
                self.assertEqual(wl.life(key, level, False, 77.0, enabled=False), (level, 0.0, 9.0, 0.0))
                self.assertEqual(wl.life(key, level, False, 77.0, probe=True), (level, 0.0, 9.0, 0.0))

    def test_deterministic_function_of_the_clock(self):
        rows = wl.panes()[:60]
        for r in rows:
            for t in (0.0, 12.5, 301.25):
                a = wl.life(r["p"]["key"], r["p"]["level"], r["p"]["screen"], t)
                self.assertEqual(a, wl.life(r["p"]["key"], r["p"]["level"], r["p"]["screen"], t))
        # Same clock, same image: replay and photo depend only on _PragueBreezeTime.
        r = next(r for r in rows if wl.behaviour(r["p"]["key"], r["p"]["level"], r["p"]["screen"]) != "none")
        self.assertTrue((wl.pane_mean(r, 41.0) == wl.pane_mean(r, 41.0)).all())

    def test_bounded_light(self):
        for key in range(0, 2 ** 32, 2 ** 32 // 4999):
            for level in (0.0, .32, 1.0):
                for t in (0, 33, 45, 62, 90, 170):
                    lv, close, walker, sway = wl.life(key, level, False, t)
                    self.assertTrue(0 <= lv <= 1 and 0 <= close <= .30 and abs(sway) <= .9)
                    self.assertTrue(walker == 9 or -1.2 <= walker <= 1.2)
                    if level > 0:
                        self.assertLessEqual(lv, level)

    def test_clock_sources_in_the_game(self):
        game, replay = GAME.read_text(encoding="utf-8"), REPLAY.read_text(encoding="utf-8")
        self.assertIn('Shader.PropertyToID("_PragueBreezeTime")', game)
        self.assertIn("Shader.SetGlobalFloat(BreezeTime, DriveTime);", game)
        self.assertIn("Shader.SetGlobalFloat(BreezeTime, frame.WorldTime);", replay)


class Results(unittest.TestCase):
    def test_committed_results(self):
        data = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
        self.assertEqual(data["disabled_equals_evening_rooms"]["max_abs_difference"], 0.0)
        self.assertLess(data["share_animated"], .2)
        self.assertGreater(data["panes_changed_at_once"]["min"], 0)
        self.assertTrue((HERE / "views.jpg").is_file())


if __name__ == "__main__":
    unittest.main()
