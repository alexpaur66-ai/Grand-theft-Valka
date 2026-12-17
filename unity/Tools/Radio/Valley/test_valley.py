"""Checks for the Valley radio piece. Run from the repository root:

    python3 -m unittest discover -s unity/Tools/Radio/Valley -v

Renders both cuts once (about a minute on four cores) and needs ffmpeg with
libvorbis and ebur128.
"""
import hashlib
import json
import re
import resource
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import valley  # noqa: E402

RADIO_DIR = HERE.parents[2] / 'Assets/PragueDrive/Resources/Radio'
CUTS = {}
TIMES = {}


def cut(name):
    if name not in CUTS:
        began = time.process_time()
        tape = valley.render(name)
        TIMES[name] = time.process_time() - began
        CUTS[name] = valley.pcm16(tape, 1964 if name == 'radio' else 1965)
    return CUTS[name]


def as_float(pcm):
    return pcm.astype(np.float32) / 32768


def ebur128(path_or_pcm):
    if isinstance(path_or_pcm, Path):
        args, data = ['-i', str(path_or_pcm)], None
    else:
        args = ['-f', 's16le', '-ar', '48000', '-ac', '2', '-i', '-']
        data = path_or_pcm.tobytes()
    out = subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', *args, '-af', 'ebur128=peak=true',
                          '-f', 'null', '-'], input=data, capture_output=True, check=True)
    summary = out.stderr.decode(errors='replace').split('Summary:')[-1]
    return tuple(float(re.search(k + r':\s*(-?[\d.]+)', summary)[1]) for k in ('I', 'LRA', 'Peak'))


class Score(unittest.TestCase):
    def test_bars_add_up_and_chords_exist(self):
        for name, _ in valley.ROWS + valley.ROWS_END:
            self.assertIn(name, valley.CHORDS)
        self.assertEqual(len(valley.melody(valley.ROWS)), 107)

    def test_form_returns_and_develops(self):
        rows = valley.ROWS
        # A' opens with the same two bars as A.
        self.assertEqual(rows[24:26], rows[0:2])
        # B uses harmony the A section never touches.
        a_chords = {name for name, _ in rows[:16]}
        b_chords = {name for name, _ in rows[16:24]}
        self.assertGreaterEqual(len(b_chords - a_chords), 4)
        # The last bar of the loop is the dominant of bar 1.
        self.assertEqual(rows[-1][0], 'Bb13')
        self.assertEqual(rows[0][0], 'EbM9')

    def test_arrangement_is_seeded(self):
        a, _ = valley.arrange(False)
        b, _ = valley.arrange(False)
        self.assertEqual(a, b)


class Render(unittest.TestCase):
    def test_durations(self):
        self.assertEqual(len(cut('loop')), valley.LOOP_FRAMES)
        self.assertEqual(valley.LOOP_FRAMES, 4915200)          # 32 bars at 75 bpm = 102.4 s
        self.assertEqual(len(cut('radio')), 5376000)          # 34 bars + 3.2 s ring-out = 112 s

    def test_reproducible(self):
        first = hashlib.sha256(cut('loop').tobytes()).hexdigest()
        again = valley.pcm16(valley.render('loop'), 1965)
        self.assertEqual(first, hashlib.sha256(again.tobytes()).hexdigest())

    def test_loop_splice_is_seamless(self):
        x = as_float(cut('loop')).astype(np.float64)
        steps = np.abs(np.diff(x, axis=0)).max(axis=1)
        wrap = np.abs(x[0] - x[-1]).max()
        self.assertLess(wrap, np.percentile(steps, 99))
        # No fade at the join: bar 32 rests over a pedalled chord, which
        # still sounds in its last 50 ms.
        self.assertGreater(20 * np.log10(np.sqrt(np.mean(x[-2400:] ** 2))), -45)
        # Bar 1 still has the room tail of bar 32 under it.
        self.assertGreater(np.sqrt(np.mean(x[:200] ** 2)), 1e-3)

    def test_radio_cut_has_quiet_ends(self):
        pcm = cut('radio')
        self.assertLessEqual(int(np.abs(pcm[0]).max()), 64)
        self.assertLessEqual(int(np.abs(pcm[-1]).max()), 64)

    def test_headroom_and_level_match_the_album(self):
        for name in ('radio', 'loop'):
            pcm = cut(name)
            loud, _, peak = ebur128(np.tile(pcm, (2, 1)) if name == 'loop' else pcm)
            self.assertLess(abs(loud - valley.TARGET_LUFS), .5, name)
            self.assertLessEqual(peak, -1.0, name)
            self.assertLess(int(np.abs(pcm).max()), 32000, name)
        album = [ebur128(p)[0] for p in sorted(RADIO_DIR.glob('*.ogg'))]
        if album:
            self.assertLess(abs(ebur128(cut('radio'))[0] - np.mean(album)), .5)

    def test_stereo_and_mono(self):
        x = as_float(cut('radio')).astype(np.float64)
        left, right = np.sqrt(np.mean(x ** 2, axis=0))
        self.assertLess(abs(20 * np.log10(left / right)), 1.5)
        corr = np.corrcoef(x[:, 0], x[:, 1])[0, 1]
        self.assertGreater(corr, .3)
        mono = x.mean(axis=1)
        drop = 20 * np.log10(np.sqrt(np.mean(mono ** 2)) / np.sqrt(np.mean(x ** 2)))
        self.assertGreater(drop, -3)
        self.assertLess(np.abs(x.mean(axis=0)).max(), 1e-3)

    def test_import_recipe_decodes_to_exact_length(self):
        pcm = cut('radio')
        with tempfile.TemporaryDirectory() as work:
            ogg = Path(work) / 'valley.ogg'
            subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', '-nostats', '-xerror', '-y',
                            '-f', 's16le', '-ar', '48000', '-ac', '2', '-i', 'pipe:0', '-bitexact',
                            '-map_metadata', '-1', '-c:a', 'libvorbis', '-q:a', '8', str(ogg)],
                           input=pcm.tobytes(), capture_output=True, check=True)
            info = json.loads(subprocess.check_output([
                'ffprobe', '-v', 'error', '-show_entries', 'stream=codec_name,channels,sample_rate,duration_ts',
                '-of', 'json', str(ogg)]))['streams'][0]
            self.assertEqual(info, dict(codec_name='vorbis', channels=2, sample_rate='48000',
                                        duration_ts=len(pcm)))
            loud, _, peak = ebur128(ogg)
            self.assertLess(abs(loud - valley.TARGET_LUFS), .5)
            self.assertLessEqual(peak, -1.0)
            size = ogg.stat().st_size
            print(f'\n  Ogg q8: {size} bytes, {loud} LUFS, {peak} dBTP', file=sys.stderr)
            self.assertLess(size, 3_500_000)

    def test_track_five_matches_bake_and_clip(self):
        sys.path.insert(0, str(HERE.parent))
        import bake  # noqa: E402
        name, frames, digest = bake.VALLEY
        pcm = cut('radio')
        self.assertEqual(len(pcm), frames)
        # Library versions may change the last bits; the bake reports that case instead of failing.
        if hashlib.sha256(pcm.tobytes()).hexdigest() != digest:
            self.skipTest('this environment renders different PCM bits than the committed track five')
        clip = RADIO_DIR / (name + '.ogg')
        with tempfile.TemporaryDirectory() as work:
            ogg = Path(work) / clip.name
            bake.ffmpeg(['-f', 's16le', '-ar', '48000', '-ac', '2', '-i', 'pipe:0', '-bitexact', '-map_metadata',
                         '-1', '-c:a', 'libvorbis', '-q:a', '8', str(ogg)], pcm.tobytes())
            self.assertEqual(ogg.read_bytes(), clip.read_bytes(), 'committed track five is not the bake of this render')

    def test_render_budget(self):
        cut('radio')
        cut('loop')
        peak_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
        print(f"\n  CPU: radio {TIMES['radio']:.1f} s, loop {TIMES['loop']:.1f} s, peak RSS {peak_mb:.0f} MB",
              file=sys.stderr)
        self.assertLess(peak_mb, 2048)
        self.assertLess(TIMES['radio'] + TIMES['loop'], 300)


if __name__ == '__main__':
    unittest.main()
