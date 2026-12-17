import json, os, re, shutil, subprocess, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, HERE)
import solar, morning, install  # noqa: E402

ATMOS = os.path.join(ROOT, install.ATMOS)


class Solar(unittest.TestCase):
    def test_equinox_noon_elevation_is_colatitude(self):
        # 2026 March equinox; local solar noon at 14.40 E is ~11:02 UTC.
        best = max((solar.position(datetime(2026, 3, 20, 10, m, tzinfo=timezone.utc), 50.07, 14.40)
                    for m in range(0, 60)), key=lambda p: p["elevation"])
        best2 = max((solar.position(datetime(2026, 3, 20, 11, m, tzinfo=timezone.utc), 50.07, 14.40)
                     for m in range(0, 60)), key=lambda p: p["elevation"])
        top = max(best["elevation"], best2["elevation"])
        self.assertAlmostEqual(top, 90 - 50.07, delta=0.6)  # declination is within ±0.5° that day

    def test_solstice_declination(self):
        p = solar.position(datetime(2026, 6, 21, 12, tzinfo=timezone.utc), 50.07, 14.40)
        self.assertAlmostEqual(p["declination"], 23.44, delta=0.05)

    def test_morning_sun_is_east_and_low(self):
        p = morning.build()["sun"]
        self.assertTrue(75 < p["azimuth_deg"] < 95, p)
        self.assertTrue(5 < p["apparent_elevation_deg"] < 15, p)
        x, y, z = p["towards_sun_game_axes"]
        self.assertGreater(x, .9)   # +X is east
        self.assertGreater(y, 0)

    def test_unity_euler_matches_existing_convention(self):
        # Afternoon light Euler(31, 55) puts the sun at azimuth 235 (south-west).
        pitch, yaw = solar.unity_light_euler(235, 31)
        self.assertEqual((pitch, yaw), (31, 55))

    def test_preset_json_current(self):
        with open(os.path.join(HERE, "preset.json"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), json.dumps(morning.build(), indent=1, ensure_ascii=False) + "\n")


class Sites(unittest.TestCase):
    def test_every_preset_site_is_listed(self):
        cfg = json.load(open(os.path.join(HERE, "sites.json"), encoding="utf-8"))
        rx = re.compile(cfg["pattern"])
        found = {}
        assets = os.path.join(ROOT, "unity", "Assets")
        for d, _, files in os.walk(assets):
            for f in files:
                if f.endswith((".cs", ".shader", ".hlsl")):
                    p = os.path.join(d, f)
                    rel = os.path.relpath(p, ROOT).replace(os.sep, "/")
                    if rel == install.ATMOS:
                        continue
                    n = len(rx.findall(open(p, encoding="utf-8").read()))
                    if n:
                        found[rel] = n
        listed = {s["file"]: s["count"] for s in cfg["sites"]}
        self.assertEqual(found, listed)


class Installer(unittest.TestCase):
    def scratch(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        for rel in (install.ATMOS, install.GAME):
            os.makedirs(os.path.join(d, os.path.dirname(rel)), exist_ok=True)
            shutil.copy(os.path.join(ROOT, rel), os.path.join(d, rel))
        return d

    def test_dry_run_writes_nothing_and_apply_once(self):
        d = self.scratch()
        before = open(os.path.join(d, install.ATMOS), "rb").read()
        install.main(["--root", d])
        self.assertEqual(open(os.path.join(d, install.ATMOS), "rb").read(), before)
        install.main(["--root", d, "--apply"])
        after = open(os.path.join(d, install.ATMOS), encoding="utf-8").read()
        self.assertIn("Look.Morning", after)
        self.assertIn(morning.csharp_set(morning.build()), after)
        with self.assertRaises(SystemExit):
            install.main(["--root", d, "--apply"])

    def test_existing_presets_text_untouched(self):
        d = self.scratch()
        install.main(["--root", d, "--apply"])
        after = open(os.path.join(d, install.ATMOS), encoding="utf-8").read()
        orig = open(ATMOS, encoding="utf-8").read()
        for line in orig.splitlines():
            if "Set(Quaternion.Euler(" in line or line.strip().startswith("Rgb("):
                self.assertIn(line, after)

    def test_refuses_crlf(self):
        d = self.scratch()
        p = os.path.join(d, install.GAME)
        data = open(p, "rb").read().replace(b"\n", b"\r\n")
        open(p, "wb").write(data)
        with self.assertRaises(SystemExit):
            install.main(["--root", d])

    def test_refuses_missing_anchor(self):
        d = self.scratch()
        p = os.path.join(d, install.ATMOS)
        s = open(p, encoding="utf-8").read().replace("if (Current == Look.Afternoon) return;", "")
        open(p, "w", encoding="utf-8", newline="\n").write(s)
        with self.assertRaises(SystemExit):
            install.main(["--root", d])


DOTNET = shutil.which("dotnet") or ("/tmp/dn/sdk/dotnet" if os.path.exists("/tmp/dn/sdk/dotnet") else None)


@unittest.skipUnless(DOTNET, "dotnet not available")
class Compiled(unittest.TestCase):
    """Compile the real PragueAtmosphere.cs before and after install against a
    UnityEngine stub; the four existing presets must be bit-identical."""

    def run_check(self, assets):
        env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1")
        out = subprocess.run([DOTNET, "run", "-c", "Release", "-p:AssetsRoot=" + assets],
                             cwd=os.path.join(HERE, "Check"), capture_output=True, text=True, env=env, timeout=600)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        return [l for l in out.stdout.splitlines() if l.startswith(("look=", "cycle=", "dispose="))]

    def test_before_after(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        for rel in (install.ATMOS, "unity/Assets/PragueDrive/Atmosphere/LampField.cs",
                    "unity/Assets/PragueDrive/Packs/MeshPack.cs", install.GAME):
            os.makedirs(os.path.join(d, os.path.dirname(rel)), exist_ok=True)
            shutil.copy(os.path.join(ROOT, rel), os.path.join(d, rel))
        before = self.run_check(os.path.join(ROOT, "unity", "Assets"))
        install.main(["--root", d, "--apply"])
        after = self.run_check(os.path.join(d, "unity", "Assets"))
        old = [l for l in before if l.startswith("look=")]
        new = [l for l in after if l.startswith("look=")]
        self.assertEqual(len(old), 4)
        self.assertEqual(new[:4], old)                    # bit-identical existing presets
        self.assertTrue(new[4].startswith("look=Morning value=4 name=Clear_morning"))
        self.assertIn("weather=00000000(0)", new[4])      # shaders see dry daylight
        self.assertIn("euler=410b0a3d(8.69),c2c36b85(-97.71)", new[4])
        self.assertIn("cycle=Afternoon>Overcast>BlueHour>Night>Morning>Afternoon", after)
        self.assertIn("dispose=Afternoon weather=00000000(0)", after)


if __name__ == "__main__":
    unittest.main()
