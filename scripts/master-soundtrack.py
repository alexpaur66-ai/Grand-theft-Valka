"""Render the four original Valka Radio tracks as a stereo album.

    python scripts/master-soundtrack.py --output /tmp/prague-drive

The output directory gets masters/ (48 kHz WAV) and soundtrack/ (256 kb/s
MP3). Existing files with the same track names are replaced. No game files
are written. Requires Python, Playwright, Chromium, NumPy, SciPy and ffmpeg
with libmp3lame. The two live scores use the actual game instruments. The
two recorded scores are synthesized afresh to avoid transcoding an MP3.
"""
import argparse
from pathlib import Path
import re
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy import ndimage, signal
from scipy.io import wavfile

SCRIPTS = Path(__file__).resolve().parent
RATE = 48000
TRACKS = [
    ('blue-hour', 'Blue Hour on Kampa'),
    ('last-tram', 'Last Tram Home'),
    ('silver', 'Silver on the Vltava'),
    ('radlice', 'Radlice Redline'),
]


def measure(tape):
    result = subprocess.run([
        'ffmpeg', '-hide_banner', '-f', 'f32le', '-ar', str(RATE), '-ac', '2', '-i', '-',
        '-af', 'ebur128=peak=true', '-f', 'null', '-',
    ], input=tape.astype('<f4').tobytes(), capture_output=True, check=True)
    summary = result.stderr.decode().split('Summary:')[-1]
    return tuple(float(re.search(k + r':\s*(-?[\d.]+)', summary)[1]) for k in ('I', 'LRA', 'Peak'))


def dashboard(song, room, chromium):
    with TemporaryDirectory() as work:
        path = Path(work) / (song + '.wav')
        command = [sys.executable, str(SCRIPTS / 'audio-check.py'), '--song', song, '--output', str(path)]
        if chromium:
            command.extend(['--chromium', chromium])
        subprocess.run(command, check=True)
        rate, pcm = wavfile.read(path)
        if rate != RATE or pcm.dtype != np.int16:
            raise ValueError('Unexpected radio recording format')
    tape = pcm.astype(np.float32) / 32768
    # Open out the upper mids and stereo return for headphones. Borrow the
    # funk band's room, with slightly shorter reflections at the album rate.
    air = signal.butter(2, 1350, 'highpass', fs=RATE, output='sos')
    tape += .118 * signal.sosfilt(air, tape, axis=0)
    side = .116 * (tape[:, 0] - tape[:, 1])
    tape[:, 0] += side
    tape[:, 1] -= side
    tape += .183 * room(tape)
    rolloff = signal.butter(1, 26, 'highpass', fs=RATE, output='sos')
    tape = signal.sosfilt(rolloff, tape, axis=0)
    tape *= np.interp(np.arange(len(tape)) / RATE,
                      [0, 6, 15, 22, 31, 42, 56, 67, 76, 81],
                      [.934, 1.018, 1.05, .929, .921, 1.09, .934, 1.077, .937, .78])[:, None]
    tape[-12100:] *= np.linspace(1, 0, 12100)[:, None]
    return tape


def studio(session):
    tape = session['render'](show=True)
    if not np.all(np.isfinite(tape)) or np.max(np.abs(tape)) > 1:
        raise ValueError('Invalid samples in studio master')
    pcm = np.round(tape * 32767).astype('<i2')
    return signal.resample_poly(pcm.astype(np.float32) / 32768, RATE, session['RATE'], axis=0)


def release(output, index, title, tape):
    # Match integrated loudness, preserving the original dynamics of each
    # arrangement. Only trim peaks that would leave too little codec headroom.
    tape *= 10 ** ((-17.9 - measure(tape)[0]) / 20)
    peaks = np.max(np.abs(tape), axis=1)
    if np.max(peaks) > .788:
        limits = np.minimum(1, .788 / (ndimage.maximum_filter1d(peaks, 2027) + 1e-8))
        tape *= ndimage.uniform_filter1d(limits, 541)[:, None]
    loudness, span, peak = measure(tape)
    print(f'{title} · {len(tape)/RATE:.3f} s · {loudness} LUFS · {span} LU LRA · {peak} dBTP', flush=True)
    if abs(loudness + 17.9) > .5 or peak > -1 or not np.all(np.isfinite(tape)):
        raise ValueError('Check loudness and peak headroom for ' + title)
    filename = f'{index:02d}-' + title.lower().replace(' ', '-')
    master = output / 'masters' / (filename + '.wav')
    mp3 = output / 'soundtrack' / (filename + '.mp3')
    rng = np.random.default_rng(1900 + index)
    dither = rng.uniform(-.5, .5, tape.shape) + rng.uniform(-.5, .5, tape.shape)
    wavfile.write(master, RATE, np.round(tape * 32767 + dither).astype('<i2'))
    subprocess.run([
        'ffmpeg', '-v', 'error', '-y', '-i', str(master), '-codec:a', 'libmp3lame', '-b:a', '256k',
        '-metadata', 'title=' + title, '-metadata', 'artist=Valka Radio',
        '-metadata', 'album=Grand Theft Valka · Prague Drive', '-metadata', f'track={index}/{len(TRACKS)}',
        '-metadata', 'genre=Soundtrack', '-metadata', 'date=2026', str(mp3),
    ], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    for folder in ('masters', 'soundtrack'):
        (args.output / folder).mkdir(exist_ok=True, parents=True)
    sessions = {name: runpy.run_path(str(SCRIPTS / f'{name}-score.py')) for name in ('silver', 'radlice')}
    for index, (name, title) in enumerate(TRACKS, 1):
        if name in sessions:
            tape = studio(sessions[name])
        else:
            tape = dashboard(name, sessions['radlice']['space'], args.chromium)
        release(args.output, index, title, tape)
        del tape


if __name__ == '__main__':
    main()
