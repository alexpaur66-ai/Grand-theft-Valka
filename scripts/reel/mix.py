"""Edit the two Valka Radio masters and the frame-synchronous sound effects.

All inputs are signed 16-bit, 48 kHz stereo. The masters are the WAV files
produced by ../master-soundtrack.py, without any MP3 generation loss.
"""
from argparse import ArgumentParser
from pathlib import Path
import runpy

import numpy as np
from scipy import ndimage, signal
from scipy.io import wavfile

RATE = 48000
SECONDS = 61
DURATION = SECONDS * RATE
PER_FRAME = RATE // 24


def read(path):
    rate, samples = wavfile.read(path)
    if rate != RATE or samples.dtype != np.int16 or samples.shape[1:] != (2,):
        raise ValueError(f'Expected stereo 48 kHz signed PCM16 at {path}')
    return samples.astype(np.float64) / 32768


def automation(time, levels):
    x, y = zip(*levels)
    return 10 ** (np.interp(time, x, y) / 20)


def ease(t):
    x = np.clip(t, 0, 1)
    return x * x * (3 - 2 * x)


def score(masters):
    silver = read(masters / '03-silver-on-the-vltava.wav')
    red = read(masters / '04-radlice-redline.wav')
    music = np.zeros((DURATION, 2))

    def region(wave, position, anchor, start, end, levels, fade_in=None, fade_out=None):
        low, high = round(start * RATE), round(end * RATE)
        source = low - round(position * RATE) + round(anchor * RATE)
        if source < 0 or source + high - low > len(wave):
            raise ValueError('The master is too short for this edit')
        time = np.arange(low, high) / RATE
        envelope = automation(time, levels)
        if fade_in:
            envelope *= ease((time - fade_in[0]) / (fade_in[1] - fade_in[0]))
        if fade_out:
            envelope *= 1 - ease((time - fade_out[0]) / (fade_out[1] - fade_out[0]))
        music[low:high] += wave[source:source + high - low] * envelope[:, None]

    # Keep the short pickups before the downbeats and the closing crash
    # across the cut to the slide projector. The waltz keeps its own tempo.
    region(silver, 0, 0, 0, 8.006, [(0, 1.19), (2.12, 1.54), (3.7, 1.36), (6.2, .81), (7.91, .62)],
           (0, .012), (7.887, 8.006))
    region(red, 8, .075, 7.925, 23.992, [(8, .1), (15.1, .24), (16, -.37), (22, 0)],
           None, (23.957, 23.992))
    region(red, 24, 56.073, 23.957, 47.993,
           [(24, .85), (27.41, .83), (32, .3), (39, -.27), (40, 0), (47.1, -.11)],
           (23.957, 23.992), (47.965, 47.993))
    region(red, 48, 92.05725, 47.965, 52.073, [(48, .08), (49.899, .19), (51, .04), (51.64, -.27)],
           (47.965, 47.993), (51.468, 52.073))
    region(silver, 52, 115, 51.825, 61,
           [(51.825, -5.3), (52.15, -4.78), (53.46, -4.23), (54.303, -4.732),
            (55.65, -4.51), (56.811, -3.72), (58.22, -1.63), (59.4, -1.3)],
           (51.825, 52.076), (60.79, 61))
    # Reverse a little of the band's own cymbal tail towards the first
    # downbeat. Filter the snare and the bass out of this transition.
    brush = red[round(8.058 * RATE):round((8.058 + 1.328) * RATE)]
    shimmer = signal.sosfilt(signal.butter(4, 6500, fs=RATE, btype='highpass', output='sos'),
                             brush, axis=0)
    offset = np.arange(len(brush)) / RATE
    gain = .362 * np.exp(-2.9 * offset) * ease(offset / .042) * ease((1.328 - offset) / .28)
    at = round((8.039 - 1.328) * RATE)
    music[at:at + len(shimmer)] += (shimmer * gain[:, None])[::-1]
    # Give the two slide changes a little space in the cadence.
    music *= automation(np.arange(DURATION) / RATE, [
        (0, 0), (51.2, 0), (51.79, -.4), (52.03, -1.12), (53.17, -.95),
        (54.04, -1.18), (54.5, -1.3), (56.13, -.85), (56.85, .22), (58, .42), (61, .42)
    ])[:, None]
    return music


def save(wave, path):
    if len(wave) != DURATION or not np.isfinite(wave).all() or np.max(abs(wave)) >= .999:
        raise ValueError('Invalid sample count or level')
    rng = np.random.default_rng(661)
    dither = rng.uniform(-.5, .5, wave.shape) + rng.uniform(-.5, .5, wave.shape)
    pcm = np.round(wave * 32767 + dither).astype('<i2')
    pcm[:12] = pcm[-64:] = 0
    wavfile.write(path, RATE, pcm)


def mix(music, effects):
    if effects.shape != music.shape:
        raise ValueError('The effects and music must have identical lengths')
    frame = np.arange(DURATION) / PER_FRAME
    # Lift distant street atmosphere under the quieter waltz, step back at
    # the cut to the bonnet and let the RS pass across the stereo field.
    sound = automation(frame, [
        (0, 5), (95, 5), (100, 1.8), (165, 1.4), (192, -2), (225, -4),
        (260, -2.4), (278, -2.6), (321, -3.2), (341, .8), (382, .4),
        (405, -2.7), (447, -1.4), (468, -.2), (504, .9), (563, 1.5),
        (577, 2.6), (658, 1.8), (711, 5), (737, 3.2), (744, -4.4),
        (777, -3), (795, -3.8), (824, -2.4), (862, -2), (893, 1.2),
        (911, -.7), (943, -.2), (966, .5), (1005, -.6), (1040, -.3),
        (1095, 1.6), (1105, -3.2), (1144, -2.6), (1164, -.7), (1198, -.8),
        (1216, -2), (1233, -.3), (1244, .3), (1251, -1.5), (1298, 2),
        (1349, 2.2), (1389, 1), (1420, 1.2), (1464, -15)])
    sound *= ease(frame / 16) * (1 - ease((frame - 1420) / 44))
    # Leave a little space for the oncoming tram, the starting signal and
    # the pass on the quay. Neither channel changes gain independently.
    bed = automation(frame, [
        (0, .6), (142, .2), (253, .1), (269, -1), (321, -.1), (354, 0),
        (575, .5), (629, .7), (702, .2), (742, -.9), (794, -.6), (830, .3),
        (938, 0), (975, -1.1), (1015, -.4), (1080, -.35), (1148, .2),
        (1236, .2), (1248, .1), (1355, .9), (1464, 1)])
    # Roll off subsonic energy without filtering the bass player.
    hp = signal.butter(2, 29, 'highpass', output='sos', fs=RATE)
    effects = signal.sosfilt(hp, effects, axis=0)
    tape = effects * sound[:, None] + music * bed[:, None]
    measure = runpy.run_path(str(Path(__file__).parents[1] / 'master-soundtrack.py'))['measure']
    loudness, _, _ = measure(tape)
    tape *= 10 ** ((-15.1 - loudness) / 20)
    # Smooth stereo-linked peak protection. Short lookahead without moving
    # a single frame relative to the film. Leave headroom for AAC overshoot.
    peaks = ndimage.maximum_filter1d(np.max(np.abs(tape), axis=1), 1681)
    safe = np.minimum(1, .817 / np.maximum(.01, peaks))
    gain = ndimage.uniform_filter1d(safe, 721)
    tape *= gain[:, None]
    print('Loudness, range, true peak', measure(tape), flush=True)
    print('Peak gain reduction %.2f dB' % (-20 * np.log10(np.min(gain))), flush=True)
    return tape


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('masters', type=Path)
    cli.add_argument('effects', type=Path)
    cli.add_argument('output', type=Path)
    cli.add_argument('--music', type=Path, help='Optional instrumental print')
    args = cli.parse_args()
    music = score(args.masters)
    if args.music:
        save(music, args.music)
    save(mix(music, read(args.effects)), args.output)
