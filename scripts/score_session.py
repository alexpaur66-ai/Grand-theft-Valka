"""Shared tuning, filters and export for the two recorded Valka Radio scores."""
import argparse
from pathlib import Path
import subprocess

import numpy as np
from scipy import signal
from scipy.io import wavfile

RATE = 44100
TAU = np.pi * 2
PITCH = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def midi(note):
    return ((int(note[-1]) + 1) * 12 + PITCH[note[0]]
            + note.count('#') - note.count('b'))


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def smooth(t):
    x = np.clip(t, 0, 1)
    return x * x * (3 - 2 * x)


def filtered(wave, frequency, kind='lowpass', order=2):
    sections = signal.butter(order, frequency, btype=kind, fs=RATE, output='sos')
    return signal.sosfilt(sections, wave, axis=0)


def export(render, title, filename, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument('--wav', type=Path, help='Also write an uncompressed stereo WAV')
    parser.add_argument('--output', type=Path, default=Path('src/assets') / filename)
    args = parser.parse_args()
    tape = render(show=True)
    if not np.all(np.isfinite(tape)) or np.max(np.abs(tape)) > 1:
        raise ValueError('Invalid samples or clipping in the final mix')
    pcm = np.round(tape*32767).astype('<i2')
    if args.wav:
        args.wav.parent.mkdir(exist_ok=True, parents=True)
        wavfile.write(args.wav, RATE, pcm)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    subprocess.run([
        'ffmpeg', '-v', 'error', '-y', '-f', 's16le', '-ar', str(RATE), '-ac', '2', '-i', '-',
        '-codec:a', 'libmp3lame', '-b:a', '192k',
        '-metadata', 'title=' + title, '-metadata', 'artist=Valka Radio',
        '-metadata', 'album=Grand Theft Valka · Prague Drive', '-metadata', 'date=2026',
        str(args.output),
    ], check=True, input=pcm.tobytes())
    print('Wrote', args.output, flush=True)
