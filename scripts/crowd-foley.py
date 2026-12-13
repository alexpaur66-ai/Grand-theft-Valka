"""Synthesize a terrace murmur and four race-day reactions for Prague Drive.

    python scripts/crowd-foley.py

Requires NumPy, SciPy and ffmpeg with libmp3lame. Every voice starts from a
jittered pulse train and filtered noise. No speech, recordings or external
samples are inputs. The mono recordings get their placement from the game.
"""
import argparse
from pathlib import Path
import subprocess

import numpy as np
from scipy import signal
from scipy.io import wavfile

RATE = 24000
RNG = np.random.default_rng(4709)
uniform = RNG.uniform
VOWELS = {
    'a': (748, 1206, 2540), 'e': (534, 1823, 2426), 'i': (313, 2217, 2785),
    'o': (497, 906, 2454), 'u': (336, 840, 2284), 'ə': (558, 1380, 2426),
    'y': (391, 1891, 2341), 'm': (283, 1409, 2374), 'x': (826, 1385, 2777),
}


def filtered(data, edges):
    sections = signal.butter(2, edges, 'bandpass', output='sos', fs=RATE)
    return signal.sosfilt(sections, data)


def normalize(data):
    return data / (np.sqrt(np.mean(data**2)) + 1e-8)


def mouth(vowel, scale):
    # Five resonances, scaled for each speaker and varying with lip shape.
    shape = np.zeros(round(RATE * .017))
    t = np.arange(len(shape)) / RATE
    resonances = zip([*VOWELS[vowel], 3470, 4370], [131, 149, 182, 251, 307],
                     [.843, .411, .189, .099, .082])
    for frequency, width, weight in resonances:
        frequency *= scale * uniform(.935, 1.117)
        width *= uniform(.73, 1.37)
        shape += weight * np.exp(-np.pi * width * t) * np.sin(2 * np.pi * frequency * t)
    return normalize(np.minimum(t * 730, 1) * shape)


def scatter(dry, delay, bright=False):
    # Nearby walls, then a short diffuse tail. The live street echo sits
    # on top of these early reflections and changes with listener position.
    t = np.arange(round(RATE * .891)) / RATE
    taps = filtered(RNG.normal(size=len(t)), [270, 5200 if bright else 3500])
    taps *= np.clip((t - delay) / .021, 0, 1) * np.exp(-t * 17.5)
    taps *= .764 / np.linalg.norm(taps)
    for time in [.016, .024, .043, .058, .079, .103]:
        taps[round((delay + time * uniform(.85, 1.26)) * RATE)] += .27 * RNG.choice([-1, 1])
    return signal.oaconvolve(dry, taps)[:len(dry)]


def glottis(frequency, irregularity, airy):
    cycles = np.cumsum(frequency / RATE)
    index = np.where(np.diff(np.floor(cycles)) > 0)[0]
    index += np.round(irregularity * RATE / frequency[index] * RNG.normal(size=len(index))).astype(int)
    index = np.clip(index, 0, len(frequency) - 1)
    source = RNG.normal(0, airy, len(frequency))
    source[index] += RNG.normal(1, .201, len(index))
    return source


def utterance(duration, pitch, formants, shout=None):
    n = round(RATE * duration)
    t = np.arange(n) / RATE
    x = t / duration
    if shout:
        sequence, start, peak, tail = shout
        curve = np.interp(x, [0, .128, .24, .48, .75, .92, 1],
                          [start, peak * .94, peak, peak * 1.01, tail * 1.09, tail, tail * .91])
        curve += .026 * np.sin(2 * np.pi * t * uniform(6, 14))
        curve += .041 * np.interp(x, np.linspace(0, 1, 21), RNG.normal(size=21))
        envelope = np.clip(x / .081, 0, 1) * np.clip((1 - x) / .216, 0, 1)
        envelope *= .876 + .14 * np.sin(2 * np.pi * t * uniform(6, 12))
        times = np.linspace(0, 1, len(sequence))
    else:
        # Uneven, overlapping syllables. No words or dialogue.
        count = max(3, round(duration * uniform(4.8, 7.1)))
        sequence = RNG.choice(list('aaeiooəəəyuym'), size=count)
        times = np.cumsum(RNG.lognormal(0, .34, count))
        times = (times - times[0]) / (times[-1] - times[0])
        contour = np.linspace(1.02, uniform(.712, 1.21), count) + RNG.normal(0, .135, size=count)
        contour += uniform(.015, .222) * np.sin(np.pi * np.arange(count) / (count - 1))
        curve = np.interp(x, times, contour) + .021 * np.sin(2 * np.pi * t * uniform(4, 11))
        envelope = np.zeros_like(t)
        for i, center in enumerate(times):
            a = (times[max(0, i - 1)] + center) * .5
            b = (times[min(count - 1, i + 1)] + center) * .5
            level = uniform(.141, 1.17) * (.68 if i in (0, count - 1) else 1)
            attack = np.clip((x - a + uniform(-.009, .026)) / .021, 0, 1)
            envelope += level * np.minimum(attack, np.clip((b - x + .004) / .035, 0, 1))
    source = glottis(pitch * curve, .046 if shout else .024, .047 if shout else .021)
    mixed = np.zeros_like(t)
    for vowel in sorted(set(sequence)):
        weights = np.interp(x, times, [float(letter == vowel) for letter in sequence])
        mixed += weights * signal.fftconvolve(source, formants[vowel])[:n]
    mixed = normalize(mixed)
    breath = filtered(RNG.normal(size=n), [850, 4100])
    mixed += breath * (.48 if shout else np.maximum(0, .85 - envelope) * .73)
    edge = np.minimum(1, np.minimum(60 * t, (duration - t) * 60))
    return edge * (mixed * envelope + (.128 if shout else .207) * breath)


def terrace():
    tape = np.zeros(16 * RATE)
    for role in range(17):
        high = role % 3 == 0
        pitch = uniform(156, 212) if high else uniform(99, 148)
        scale = uniform(1.042, 1.148) if high else uniform(.883, 1.042)
        level = uniform(.62, 1.21)
        formants = {k: mouth(k, scale) for k in VOWELS}
        at = uniform(0, 1.41)
        while at < 15:
            duration = uniform(.564, 2.94)
            phrase = utterance(duration, pitch * uniform(.86, 1.2), formants)
            index = round(at * RATE)
            target = tape[index:index + len(phrase)]
            target += level * uniform(.52, 1.24) * phrase[:len(target)]
            at += duration + uniform(.62, 2.04)
    tape = filtered(tape, [216, 2710])
    wet = tape + .523 * scatter(tape, .003)
    # Blend the last four seconds into the beginning for a seamless loop.
    tape = wet[:12 * RATE]
    fade = .5 - .5 * np.cos(np.linspace(0, np.pi, 4 * RATE))
    tape[:4 * RATE] = wet[12 * RATE:] * (1 - fade) + tape[:4 * RATE] * fade
    return normalize(tape)


def clap():
    t = np.arange(round(RATE * .182)) / RATE
    air = RNG.normal(size=len(t))
    tone = uniform(729, 1361)
    shape = filtered(air, [tone * .61, 2.27 * tone]) + .23 * filtered(air, [.45 * tone, 3.91 * tone])
    envelope = np.exp(-t * uniform(76, 141)) + .63 * np.exp(-abs(t - uniform(.003, .01)) * 148)
    envelope += .28 * np.exp(-abs(t - uniform(.012, .021)) * 119)
    return shape * envelope * np.minimum(1, 1100 * t)


def race(take, applause_only=False):
    tape = np.zeros(round(2.89 * RATE))
    calls = [('ieaa', .91, 1.15, .94), ('oouu', .79, 1.23, .95), ('eoaa', .86, 1.24, .91),
             ('xaaa', 1.07, 1.03, .89), ('aeiy', 1.08, 1.17, 1.18), ('iuuu', .79, 1.25, 1.2)]
    for i in range(3 + take % 2):
        high = i % 3 == 0
        scale = uniform(1.075, 1.21) if high else uniform(.881, 1.072)
        pitch = uniform(379, 489) if high else uniform(170, 356)
        formants = {k: mouth(k, scale) for k in VOWELS}
        index = round((uniform(.17, .782) if i == 0 else uniform(.048, .302)) * RATE)
        call = calls[RNG.integers(len(calls))]
        phrase = utterance(uniform(.32, .988), pitch, formants, call)
        tape[index:index + len(phrase)] += uniform(.14, .64) * phrase
    claps = np.zeros_like(tape)
    for _ in range(2 + take % 2):
        interval = uniform(.156, .302)
        at = uniform(.043, .34)
        while at < 2.4:
            sound = clap()
            index = round(at * RATE)
            claps[index:index + len(sound)] += uniform(.295, 1.02) * sound * min(1, (2.4 - at) * 2.51)
            at += interval * uniform(.77, 1.28)
    y = claps if applause_only else tape + 1.12 * claps
    return normalize(filtered(.87 * y + .648 * scatter(y, .005, True), [195, 4520]))


def render():
    # src/sound/audience.js loops 0.5–12.5, then selects 3 s takes from 13.
    tape = np.zeros(28 * RATE)
    tape[:13 * RATE] = np.pad(terrace(), RATE // 2, mode='wrap')
    fade = np.linspace(0, 1, RATE // 4)
    tape[:len(fade)] *= fade
    tape[13 * RATE - len(fade):13 * RATE] *= fade[::-1]
    takes = [race(i, i == 6) for i in range(7)]
    for i, take in enumerate([0, 2, 4, 5, 6]):
        index = (13 + i * 3) * RATE
        tape[index:index + len(takes[take])] = takes[take]
    return np.round(.72 * np.tanh(tape * .221) * 32767).astype('<i2')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wav', type=Path)
    parser.add_argument('--output', type=Path, default=Path('src/assets/prague-crowd.mp3'))
    args = parser.parse_args()
    pcm = render()
    if args.wav:
        args.wav.parent.mkdir(exist_ok=True, parents=True)
        wavfile.write(args.wav, RATE, pcm)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    subprocess.run([
        'ffmpeg', '-v', 'error', '-y', '-f', 's16le', '-ar', str(RATE), '-ac', '1', '-i', '-',
        '-codec:a', 'libmp3lame', '-b:a', '80k', '-metadata', 'title=Terraces and race day',
        '-metadata', 'artist=Grand Theft Valka', str(args.output),
    ], input=pcm.tobytes(), check=True)
    print('Wrote', args.output)
