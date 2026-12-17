"""Offline checks for RainGlass.hlsl through its float32 mirror.

    python3 -I -m unittest discover -s unity/Tools/RainGlass -p 'test_*.py'
"""
import math
import re
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rainglass as rg  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]


def drive(rain, rate, until, speed_drive=None):
    w = rg.Wiper()
    t, crossings = 0.0, []
    while t < until:
        t += 1 / rate
        w.presented()
        w.step(rain, t)
        # The cleared interval since the last frame, as WindscreenWater reads it.
        crossings.append((t, w.low, w.high))
    return w, t, crossings


class Geometry(unittest.TestCase):
    def test_constants_match_wiper_drive(self):
        src = (ROOT / 'unity/Assets/PragueDrive/Cabin/WiperDrive.cs').read_text()
        self.assertIn('Height = .082f', src)
        self.assertIn('Driver = -.107f, Passenger = .540f', src)
        self.assertIn('(driver ? 105 : 90)', src)
        self.assertIn('radius2 < .108f * .108f || radius2 > .572f * .572f', src)
        self.assertIn('return new Vector3(x, .801f + .507f * v - .008f * side * side,', src)
        self.assertIn('.985f - .671f * v - .080f * side * side * (1 - v));', src)
        self.assertAlmostEqual(rg.C['RG_LIMIT_DRIVER'], math.radians(105), places=6)
        self.assertAlmostEqual(rg.C['RG_LIMIT_PASSENGER'], math.radians(90), places=6)

    def test_constants_match_windscreen_water(self):
        src = (ROOT / 'unity/Assets/PragueDrive/Cabin/WindscreenWater.cs').read_text()
        self.assertIn('drop.Start = now + .12f + 2.6f * delay * delay;', src)
        self.assertIn('drop.End = drop.Start + 1.3f + 3.5f * RandomUnit();', src)

    def test_lens_grid_lies_on_pane(self):
        src = (ROOT / 'unity/Tools/Cabin/bake.py').read_text()
        self.assertIn("p = np.stack([u*(785-149*v), 793+507*v+8*(1-u*u), 905-591*v+80*(1-u*u)*(1-v)], axis=-1)", src)
        grid, _, _ = rg.bake_grid()
        off = rg.pane(grid)[2]
        self.assertLess(float(off.max()), 1e-5)

    def test_pane_round_trip(self):
        p, X, S = rg.pane_samples(.01)
        x, s, off = rg.pane(p)
        inside = off < 1
        self.assertGreater(inside.mean(), .9)
        self.assertLess(float(np.abs(s - S)[inside].max()), 2e-5)

    def test_gate_rejects_off_glass(self):
        p = rg.pane_point(np.array([0., .3]), np.array([.4, .2]))
        n = np.array([0, .797855, .60285])
        self.assertTrue(np.all(rg.pane(p + n * .0003)[2] <= rg.C['RG_GATE']))
        self.assertTrue(np.all(rg.pane(p + n * .02)[2] > rg.C['RG_GATE']))
        # A dial lens in the fascia, well below and behind the windscreen.
        dial = np.array([[-.36, .70, .60]])
        drop = rg.evaluate(dial, 1, 0, 5, 4, 2)[0]
        self.assertEqual(float(drop[0]), 0)


class Wipe(unittest.TestCase):
    def test_age_matches_stepped_wipers(self):
        rng = np.random.default_rng(7)
        x = rng.uniform(-.68, .68, 400)
        s = rng.uniform(.1, .8, 400)
        p = rg.pane_point(x, s)
        px, ps, _ = rg.pane(p)
        for rate in (10, 60, 144):
            w, now, frames = drive(.8, rate, 9.0)
            start, previous = w.uniforms()
            for pivot, limit in ((rg.C['RG_DRIVER'], rg.C['RG_LIMIT_DRIVER']),
                                 (rg.C['RG_PASSENGER'], rg.C['RG_LIMIT_PASSENGER'])):
                c = rg.contact(pivot, limit, px, ps)
                a = rg.age(c, now, start, previous, rg.Wiper.STROKE)
                checked = 0
                for ci, ai in zip(c, a):
                    if ci > 1:
                        self.assertEqual(ai, rg.C['RG_NEVER'])
                        continue
                    last = None
                    for t, b, e in frames:
                        if b <= ci <= e and b != e:
                            last = t
                    if last is None or now - last > 2 * rg.Wiper.STROKE + 3:
                        continue
                    # The analytic crossing precedes the frame that showed it.
                    self.assertGreaterEqual(ai + 1e-3, now - last, (rate, ci))
                    self.assertLessEqual(ai, now - last + 1 / rate + 2e-3, (rate, ci))
                    checked += 1
                self.assertGreater(checked, 20)

    def test_fresh_wipe_is_clear(self):
        p, X, S = rg.pane_samples(.004)
        w, now, _ = drive(1, 60, 6.0)
        start, previous = w.uniforms()
        drop, rim, run, film = rg.evaluate(p, 1, 0, now, start, previous)
        x, s, _ = rg.pane(p)
        a = np.minimum(rg.age(rg.contact(rg.C['RG_DRIVER'], rg.C['RG_LIMIT_DRIVER'], x, s), now, start, previous, 1.18),
                       rg.age(rg.contact(rg.C['RG_PASSENGER'], rg.C['RG_LIMIT_PASSENGER'], x, s), now, start, previous, 1.18))
        fresh = a < rg.C['RG_DELAY_MIN']
        self.assertGreater(fresh.sum(), 100)
        self.assertEqual(float(drop[fresh].max()), 0)
        self.assertEqual(float(run[fresh].max()), 0)
        self.assertGreater(float(film[fresh].min()), .7)

    def test_film_decays(self):
        p = rg.pane_point(np.array([.2]), np.array([.4]))
        values = []
        for k in range(1, 5):
            values.append(float(rg.evaluate(p, 1, 0, 10 + .5 * k, 10 - 1.18 / 2 - 2, -1000)[3][0]))
        self.assertTrue(all(b < a for a, b in zip(values, values[1:])), values)


class Droplets(unittest.TestCase):
    def test_deterministic(self):
        p, _, _ = rg.pane_samples(.003)
        a = rg.evaluate(p, .7, 12, 20.5, 19.3, 16.0)
        b = rg.evaluate(p, .7, 12, 20.5, 19.3, 16.0)
        for u, v in zip(a, b):
            self.assertTrue(np.array_equal(u, v))

    def test_hash_is_uniform(self):
        cx, cy = np.meshgrid(np.arange(-60, 60), np.arange(0, 70))
        for salt in (0, 1.5, 2.5, 3.5, 413):
            h = rg.hash2(cx, cy, salt).ravel()
            counts = np.histogram(h, bins=10, range=(0, 1))[0]
            expected = h.size / 10
            chi2 = float(((counts - expected) ** 2 / expected).sum())
            self.assertLess(chi2, 40, (salt, counts))
        self.assertLess(abs(np.corrcoef(rg.hash2(cx, cy, 0).ravel(), rg.hash2(cx, cy, 1.5).ravel())[0, 1]), .1)

    def test_drop_stays_inside_cell(self):
        r = rg.C['RG_RADIUS_MIN'] + rg.C['RG_RADIUS_RANGE']
        half = .5 * (1 - 2 * (r / rg.C['RG_CELL'] + .02))
        self.assertLess(half * rg.C['RG_CELL'] + r, .5 * rg.C['RG_CELL'] + 1e-9)

    def test_cover_close_to_current_mesh(self):
        report = rg.check()
        self.assertGreater(report['drop_cover_at_rain_0.8'], .5 * report['mesh_cover_upper_bound'])
        self.assertLess(report['drop_cover_at_rain_0.8'], 1.5 * report['mesh_cover_upper_bound'])

    def test_drops_creep_up_at_speed(self):
        # Unswept glass by the driver's pillar: age is capped, so creep is a pure shift along S.
        step = .0005
        X, S = np.meshgrid(np.arange(-.62, -.56, step), np.arange(.55, .75, step))
        p = rg.pane_point(X, S)
        still = rg.evaluate(p, 1, 0, 30, -1000, -1000)[0]
        fast = rg.evaluate(p, 1, 12, 30, -1000, -1000)[0]
        self.assertGreater(int((still > .05).sum()), 50)
        self.assertFalse(np.array_equal(still, fast))
        shift = rg.C['RG_CREEP_RATE'] * (12 - rg.C['RG_CREEP_START']) * 8
        k = int(round(shift / step))
        # The fast picture is the still picture moved up the rake by `shift`.
        matched = np.abs(fast[k:] - still[:-k])
        self.assertLess(float(matched.mean()), .01)
        self.assertGreater(float(np.abs(fast - still).mean()), 3 * float(matched.mean()))

    def test_runoff_only_when_slow(self):
        p, _, _ = rg.pane_samples(.002)
        slow = rg.evaluate(p, 1, 0, 30, -1000, -1000)[2]
        fast = rg.evaluate(p, 1, 5, 30, -1000, -1000)[2]
        self.assertGreater(float((slow > 0).mean()), 0)
        self.assertEqual(float(fast.max()), 0)


class Controls(unittest.TestCase):
    def test_dry_is_bit_identical(self):
        p, _, _ = rg.pane_samples(.01)
        rng = np.random.default_rng(3)
        window = rng.random(p.shape).astype(np.float32)
        alpha = rng.random(p.shape[:-1]).astype(np.float32)
        env = rng.random(p.shape).astype(np.float32)
        for night_env in (env, env * np.float32(.02)):
            w, a = rg.apply(window, alpha, night_env, p, 0, speed=20, now=50, start=49, previous=46)
            self.assertIs(w, window)
            self.assertIs(a, alpha)
        self.assertIn('if (_PragueRainGlass.x <= 0) return;', rg.HLSL.read_text())

    def test_night_wet_stays_bounded(self):
        p, _, _ = rg.pane_samples(.004)
        env = np.full(p.shape, .02, np.float32)
        window = np.full(p.shape, .01, np.float32)
        alpha = np.full(p.shape[:-1], .1, np.float32)
        w, a = rg.apply(window, alpha, env, p, 1, speed=0, now=30, start=29.5, previous=26)
        self.assertLessEqual(float(w.max()), .52)
        self.assertLessEqual(float(a.max()), .45)

    def test_budget(self):
        b = rg.budget()
        self.assertEqual(b['texture_samples'], 0)
        self.assertEqual(b['keywords'], 0)
        self.assertEqual(b['loops'], 0)
        self.assertEqual(b['derivatives'], 0)
        self.assertLessEqual(b['hashes'], 5)
        self.assertLessEqual(b['uniform_vectors'], 2)
        text = re.sub(r'//.*', '', rg.HLSL.read_text())
        # Per pixel: two atan2 and two acos (one per blade), one sin, one exp.
        evaluate = text[text.index('RainGlassSample RainGlassEvaluate'):text.index('void RainGlassApply')]
        self.assertEqual(len(re.findall(r'RainGlassContact\(', evaluate)), 2)
        self.assertEqual(len(re.findall(r'RainGlassAge\(', evaluate)), 2)
        self.assertEqual(len(re.findall(r'\bsin\(', evaluate)), 1)
        self.assertEqual(len(re.findall(r'\bexp\(', evaluate)), 1)


if __name__ == '__main__':
    unittest.main()
