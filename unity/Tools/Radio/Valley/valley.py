"""Night on the Valley: an original chamber-piano and plucked-bass piece.

    python3 unity/Tools/Radio/Valley/valley.py --wav /tmp/valley.wav
    python3 unity/Tools/Radio/Valley/valley.py --loop-wav /tmp/valley-loop.wav

Composed and synthesized from scratch for Grand Theft Valka. No samples,
soundfonts, plugins, recordings or network access. Requires Python 3,
NumPy and SciPy. ffmpeg with the ebur128 filter is needed for the loudness
match and for the Ogg preview.

The score is in E-flat major at 75 bpm, 4/4, 32 bars (102.4 s):
A (bars 1-8) states the tune, A2 (9-16) varies it, B (17-24) develops the
opening figure in C minor over a walking bass, and A' (25-32) returns with a
borrowed minor turn and a Bb13 that leads straight back to bar 1.

Two cuts come from the same performance:
- radio: the 32 bars played once, then two closing bars on E-flat with a
  natural ring-out. Quiet at both ends, like the other Valka Radio tracks.
- loop: exactly the 32 bars, rendered circularly so that the tail of bar 32
  (string decay and room) sounds over bar 1. It repeats without a seam.
Nothing is written into the game. The output files go where you point them.
"""
import argparse
import hashlib
import re
import subprocess
from pathlib import Path

import numpy as np
from scipy import ndimage, signal
from scipy.io import wavfile

RATE = 48000
BPM = 75
BEAT = 60 / BPM
BAR = 4 * BEAT
BARS = 32
LOOP_FRAMES = round(BARS * BAR * RATE)          # 4,915,200
RADIO_BARS = BARS + 2
TAIL = 6.0                                      # seconds rendered past the end
TARGET_LUFS = -17.9                             # same as master-soundtrack.py
PEAK_CEILING = 10 ** (-1.6 / 20)                # leaves room for the Vorbis encode
PITCH = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def midi(note):
    octave = int(note[-1])
    return (octave + 1) * 12 + PITCH[note[0]] + note[1:-1].count('#') - note[1:-1].count('b')


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# Each row: chord, then melody tokens. note:beats, '-' is a rest.
# The opening figure climbs a third, then leaps to the ninth of the chord.
# B turns that leap into a rising sequence in C minor. A' brings the tune
# back, darkens it with A-flat minor and resolves into the next bar 1.
SCORE = """
EbM9     G4:1.5 Bb4:.5 F5:2
Cm11     Eb5 D5:.5 C5:.5 Bb4:2
AbM7     C5:1.5 Eb5:.5 G5 F5
Bb7sus   Eb5:3 -
Gm7      D5:1.5 F5:.5 Bb4:2
C7b9     Db5 C5:.5 Bb4:.5 E4:2
Fm9      Ab4 C5 G5:1.5 F5:.5
Bb13     G5:2 - F4

EbM9     G4:1.5 Bb4:.5 F5 G5
Cm11     Bb5:1.5 G5:.5 F5 Eb5
AbM7     C5 Eb5 G5:.5 F5:.5 Eb5
Db9      F5:1.5 Eb5:.5 Cb5:2
EbM7/G   Bb4:2 G4 Bb4
Gbo7     C5:1.5 A4:.5 Eb5:2
Fm9      Ab5 G5:.5 F5:.5 Eb5 C5
Bb7sus   F5:3 -

Cm9      G4 C5 D5:1.5 Eb5:.5
Cm9/Bb   D5 C5 G4:2
AbM9     Ab4 C5 Eb5:1.5 F5:.5
G7b9     Eb5 D5 B4:2
Cm9      C5 Eb5 G5:1.5 Ab5:.5
F13      G5 F5:.5 D5:.5 A4:2
Fm9      Ab4 C5:.5 Eb5:.5 G5:2
Bb7sus   F5:1.5 Eb5:.5 F5 -

EbM9     G4:1.5 Bb4:.5 F5:2
Cm11     Eb5 D5:.5 C5:.5 Bb4:2
AbM7     C5:1.5 Eb5:.5 G5 Ab5
Abm6     F5:1.5 Eb5:.5 Cb5:2
EbM7/Bb  G4 Bb4 Eb5:2
C7b9     Db5:1.5 C5:.5 G4:2
Fm9      Ab4 C5 Eb5 G5
Bb13     F5:2 -:2
"""
ENDING = """
EbM9     G4:1.5 Bb4:.5 Eb5:2
EbM9     ~:4
"""

# bass root and fifth / left-hand voicing, low to high
CHORDS = {
    'EbM9':    ('Eb2 Bb1', 'G3 Bb3 D4 F4'),
    'Cm11':    ('C2 G2',   'Eb3 Bb3 D4 F4'),
    'AbM7':    ('Ab1 Eb2', 'G3 C4 Eb4 G4'),
    'Bb7sus':  ('Bb1 F2',  'Ab3 C4 Eb4 F4'),
    'Gm7':     ('G1 D2',   'F3 Bb3 D4 F4'),
    'C7b9':    ('C2 G2',   'E3 Bb3 Db4 G4'),
    'Fm9':     ('F2 C2',   'Ab3 C4 Eb4 G4'),
    'Bb13':    ('Bb1 F2',  'Ab3 D4 G4'),
    'Db9':     ('Db2 Ab1', 'F3 Cb4 Eb4 Ab4'),
    'EbM7/G':  ('G1 D2',   'Eb3 Bb3 D4 G4'),
    'Gbo7':    ('Gb1 C2',  'Eb3 A3 C4 Gb4'),
    'Cm9':     ('C2 G2',   'Eb3 Bb3 D4 G4'),
    'Cm9/Bb':  ('Bb1 F2',  'Eb3 G3 C4 D4'),
    'AbM9':    ('Ab1 Eb2', 'C4 Eb4 G4 Bb4'),
    'G7b9':    ('G1 D2',   'F3 B3 D4 Ab4'),
    'F13':     ('F2 C2',   'Eb3 A3 D4 G4'),
    'Abm6':    ('Ab1 Eb2', 'Cb4 Eb4 F4 Ab4'),
    'EbM7/Bb': ('Bb1 F2',  'G3 D4 Eb4 G4'),
}


def parse(text):
    rows = [line.split() for line in text.splitlines() if line.strip()]
    return [(row[0], row[1:]) for row in rows]


ROWS = parse(SCORE)
ROWS_END = parse(ENDING)
assert len(ROWS) == BARS


def melody(rows, first_bar=0):
    events = []
    for index, (_, tokens) in enumerate(rows):
        beat = (first_bar + index) * 4
        for token in tokens:
            name, _, length = token.partition(':')
            length = float(length or 1)
            if name == '~':
                events[-1][1] += length
            elif name != '-':
                events.append([beat, beat + length, midi(name)])
            beat += length
        assert abs(beat - (first_bar + index + 1) * 4) < 1e-9, index
    return events


def section(bar):
    return 'A' if bar < 8 else 'A2' if bar < 16 else 'B' if bar < 24 else 'A3' if bar < 32 else 'end'


def arrange(radio):
    """Return note events (start beat, end beat, midi, velocity, voice)."""
    rows = ROWS + (ROWS_END if radio else [])
    rand = np.random.default_rng(1964)
    notes = []
    lead = melody(ROWS) + (melody(ROWS_END, BARS) if radio else [])
    # Phrase shape: louder toward the middle of B, settling into A'.
    shape = np.interp(np.arange(len(rows)), [0, 8, 16, 21, 24, 28, 31, 33], [.58, .62, .66, .8, .7, .62, .58, .5])
    for start, end, pitch in lead:
        bar = int(start // 4)
        velocity = shape[bar] + .06 * (pitch - 72) / 12 + rand.normal(0, .025)
        notes.append((start, end + .08, pitch, velocity, 'piano'))
    for bar, (name, _) in enumerate(rows):
        bass, voicing = CHORDS[name]
        root, fifth = (midi(n) for n in bass.split())
        hand = [midi(n) for n in voicing.split()]
        nxt = midi(CHORDS[rows[(bar + 1) % len(rows)][0]][0].split()[0])
        b0 = bar * 4
        part = section(bar)
        soft = shape[bar] * .82
        # Left hand: pedalled through the bar, released at the next chord.
        if part in ('A', 'A3'):
            for k, p in enumerate(hand):
                notes.append((b0 + .03 * k, b0 + 4, p, soft - .04 * k, 'piano'))
            for k, p in enumerate(hand[1:3]):
                notes.append((b0 + 2.5 + .03 * k, b0 + 4, p, soft - .12, 'piano'))
        elif part == 'A2':
            for k, i in enumerate([0, 1, 2, 3, 2, 1, 2, 3]):
                notes.append((b0 + .5 * k, b0 + 4, hand[min(i, len(hand) - 1)], soft - .1 + .03 * (k % 2 == 0), 'piano'))
        elif part == 'B':
            for k, i in enumerate([0, 2, 1, 3]):
                notes.append((b0 + k, b0 + 4, hand[min(i, len(hand) - 1)], soft - .06, 'piano'))
            notes.append((b0 + 1.5, b0 + 3, hand[-1] + 12, soft - .2, 'piano'))
        elif bar == BARS:
            for k, p in enumerate(hand):
                notes.append((b0 + .05 * k, b0 + 8, p, .5 - .04 * k, 'piano'))
        # Plucked bass.
        if part in ('A', 'A3'):
            line = [(0, 1.5, root), (2, 1, fifth)]
            if bar % 2 == 1:
                approach = nxt + (1 if nxt - root < 6 else -1)
                line.append((3, .9, approach if approach > 28 else nxt))
        elif part == 'A2':
            line = [(0, 1.5, root), (1.5, .5, root + 12), (2, 1, fifth), (3, .9, nxt - 1)]
        elif part == 'B':
            third = root + (5 if 'sus' in name else 3 if 'm' in name[1:3] else 4)
            line = [(0, .95, root), (1, .95, third), (2, .95, fifth), (3, .9, nxt + 1)]
        else:
            line = [(0, 3.5, root)] if bar == len(rows) - 2 else []
        for offset, length, p in line:
            while p > 52:
                p -= 12
            while p < 28:
                p += 12
            notes.append((b0 + offset, b0 + offset + length, p, soft + .12 + rand.normal(0, .03), 'bass'))
    return notes, rand


# ---- instruments -------------------------------------------------------

def _envelope(n, attack):
    env = np.ones(n)
    a = min(n, max(1, int(attack * RATE)))
    env[:a] = .5 - .5 * np.cos(np.pi * np.arange(a) / a)
    return env


def piano_note(pitch, velocity, held):
    """Struck string: stretched partials, two-stage decay, beating unisons."""
    f = hz(pitch)
    ring = min(held, 7.0)
    n = int((ring + .35) * RATE)
    t = np.arange(n) / RATE
    stretch = 1.1e-4 * (f / 261.6) ** .9
    sustain = float(np.clip(11 * (261.6 / f) ** .65, 1.6, 16))
    bright = 1800 + 6200 * velocity
    wave = np.zeros(n)
    for k in range(1, 15):
        fk = k * f * np.sqrt(1 + stretch * k * k)
        if fk > 9500:
            break
        amp = k ** -1.15 * np.exp(-fk / bright)
        if k in (8, 16):          # hammer strikes near 1/8 of the string
            amp *= .25
        tau = sustain / (1 + .09 * k ** 1.5)
        decay = .62 * np.exp(-t / (tau * .22)) + .38 * np.exp(-t / tau)
        phase = .4 * k
        if k <= 5:
            detune = 1 + 2.6e-4 * (1.3 - k * .12)
            tone = .5 * (np.sin(2 * np.pi * fk * t + phase) + np.sin(2 * np.pi * fk * detune * t + phase))
        else:
            tone = np.sin(2 * np.pi * fk * t + phase)
        wave += amp * decay * tone
    # Damper: fall away once the key or pedal lifts.
    off = int(ring * RATE)
    wave[off:] *= np.exp(-np.arange(n - off) / (.085 * RATE))
    return wave * _envelope(n, .0025) * velocity ** 1.7


def bass_note(pitch, velocity, held):
    """Plucked gut-strung double bass: finger pluck near the fingerboard end."""
    f = hz(pitch)
    n = int((held + .25) * RATE)
    t = np.arange(n) / RATE
    wave = np.zeros(n)
    for k in range(1, 22):
        fk = k * f * (1 + 4e-5 * k * k)
        if fk > 3200:
            break
        amp = abs(np.sin(k * np.pi * .22)) / k ** 1.25
        tau = 1.9 / (1 + .42 * (k - 1))
        wave += amp * np.exp(-t / tau) * np.sin(2 * np.pi * fk * t + .3 * k)
    off = int(held * RATE)
    wave[off:] *= np.exp(-np.arange(n - off) / (.05 * RATE))
    return wave * _envelope(n, .004) * velocity ** 1.4


def thump(rand, length, cutoff):
    burst = rand.normal(0, 1, int(length * RATE))
    burst *= np.exp(-np.arange(len(burst)) / (.006 * RATE))
    return signal.sosfilt(signal.butter(2, cutoff, fs=RATE, output='sos'), burst)


def room_ir(rand):
    # A small wooden recital room: early reflections, then a dark 1.8 s tail.
    t = np.arange(int(1.9 * RATE)) / RATE
    early = [[(11, .42), (23, -.3), (37, .24), (52, -.17), (71, .1)],
             [(15, .38), (27, .3), (43, -.22), (61, .16), (79, -.09)]]
    irs = []
    for channel in (0, 1):
        noise = rand.normal(0, 1, len(t))
        body = signal.sosfilt(signal.butter(2, [160, 5200], 'bandpass', fs=RATE, output='sos'), noise)
        dark = signal.sosfilt(signal.butter(2, [180, 1700], 'bandpass', fs=RATE, output='sos'), noise)
        ir = (.8 * body * np.exp(-5.2 * t) + .45 * dark * np.exp(-3.1 * t))
        ir *= np.clip((t - .02) / .03, 0, 1)
        ir *= .7 / np.linalg.norm(ir)
        for ms, gain in early[channel]:
            ir[int(ms * RATE / 1000)] += gain
        irs.append(ir)
    return irs


def perform(radio):
    notes, rand = arrange(radio)
    total = (RADIO_BARS if radio else BARS) * BAR + TAIL
    dry = {v: np.zeros((int(total * RATE), 2)) for v in ('piano', 'bass')}
    cache = {}
    for start, end, pitch, velocity, voice in notes:
        velocity = float(np.clip(velocity, .2, 1))
        when = start * BEAT + rand.normal(0, .006) + (-.008 if voice == 'piano' and pitch >= 64 else 0)
        when = max(0.0, when)
        held = (end - start) * BEAT
        key = (voice, pitch, round(velocity, 2), round(held, 3))
        if key not in cache:
            make = piano_note if voice == 'piano' else bass_note
            cache[key] = make(pitch, key[2], held)
        wave = cache[key]
        if voice == 'piano':
            wave = wave + np.pad(thump(rand, .02, 900 + 2500 * velocity) * .012 * velocity,
                                 (0, max(0, len(wave) - int(.02 * RATE))))[:len(wave)]
            pan = np.clip((pitch - 66) / 34, -.5, .5)
        else:
            wave = wave + np.pad(thump(rand, .03, 420) * .05 * velocity,
                                 (0, max(0, len(wave) - int(.03 * RATE))))[:len(wave)]
            pan = 0.0
        i = int(round(when * RATE))
        j = min(len(dry[voice]), i + len(wave))
        gains = np.array([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)])
        dry[voice][i:j] += wave[:j - i, None] * gains
    return dry, rand


def mix(dry, rand):
    piano = signal.sosfilt(signal.butter(2, 9500, fs=RATE, output='sos'), dry['piano'], axis=0)
    bass = signal.sosfilt(signal.butter(2, 2400, fs=RATE, output='sos'), dry['bass'], axis=0)
    # Bass body resonance around the open-string range.
    bass += .35 * signal.sosfilt(signal.butter(2, [70, 160], 'bandpass', fs=RATE, output='sos'), bass, axis=0)
    tape = piano * .9 + bass * 1.05
    send = piano * .3 + bass * .12
    ir = room_ir(rand)
    for c in (0, 1):
        arriving = send[:, c] * .58 + send[:, 1 - c] * .42
        tape[:, c] += signal.oaconvolve(arriving, ir[c])[:len(tape)]
    return signal.sosfilt(signal.butter(2, [30, 15500], 'bandpass', fs=RATE, output='sos'), tape, axis=0)


def loudness(tape):
    """Integrated loudness and true peak via ffmpeg ebur128, as the radio bake does."""
    result = subprocess.run([
        'ffmpeg', '-hide_banner', '-nostdin', '-f', 'f32le', '-ar', str(RATE), '-ac', '2', '-i', '-',
        '-af', 'ebur128=peak=true', '-f', 'null', '-'],
        input=np.ascontiguousarray(tape, dtype='<f4').tobytes(), capture_output=True, check=True)
    summary = result.stderr.decode(errors='replace').split('Summary:')[-1]
    return tuple(float(re.search(k + r':\s*(-?[\d.]+)', summary)[1]) for k in ('I', 'Peak'))


def true_peak(tape):
    up = signal.resample_poly(tape, 4, 1, axis=0)
    return float(np.max(np.abs(up)))


def limit(tape, wrap):
    """Smooth, look-ahead gain only where a peak would cross the ceiling."""
    peaks = np.max(np.abs(tape), axis=1)
    mode = 'wrap' if wrap else 'nearest'
    need = np.minimum(1, PEAK_CEILING / (ndimage.maximum_filter1d(peaks, 1201, mode=mode) + 1e-9))
    gain = ndimage.uniform_filter1d(ndimage.minimum_filter1d(need, 1201, mode=mode), 1201, mode=mode)
    return tape * gain[:, None]


def master(tape, wrap):
    level, _ = loudness(np.tile(tape, (2, 1)) if wrap else tape)
    tape = tape * 10 ** ((TARGET_LUFS - level) / 20)
    for _ in range(3):
        if true_peak(tape) <= PEAK_CEILING:
            break
        tape = limit(tape, wrap)
        level, _ = loudness(np.tile(tape, (2, 1)) if wrap else tape)
        tape = tape * 10 ** ((TARGET_LUFS - level) / 20)
    return tape


def render(cut='radio'):
    """Return float64 stereo at 48 kHz for 'radio' or 'loop'."""
    radio = cut == 'radio'
    dry, rand = perform(radio)
    tape = mix(dry, rand)
    if radio:
        end = int((RADIO_BARS * BAR + 3.2) * RATE)
        tape = tape[:end]
        fade = int(1.2 * RATE)
        tape[-fade:] *= (.5 + .5 * np.cos(np.pi * np.arange(fade) / fade))[:, None]
    else:
        body, tail = tape[:LOOP_FRAMES].copy(), tape[LOOP_FRAMES:]
        body[:len(tail)] += tail      # bar 32's ring and room fall onto bar 1
        tape = body
    tape -= tape.mean(axis=0)
    return master(tape, not radio)


def pcm16(tape, seed):
    rand = np.random.default_rng(seed)
    dither = rand.uniform(-.5, .5, tape.shape) + rand.uniform(-.5, .5, tape.shape)
    return np.clip(np.round(tape * 32767 + dither), -32768, 32767).astype('<i2')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--wav', type=Path, help='radio cut, 48 kHz 16-bit stereo WAV')
    parser.add_argument('--loop-wav', type=Path, help='seamless 32-bar loop, 48 kHz 16-bit stereo WAV')
    parser.add_argument('--ogg', type=Path, help='radio cut encoded like unity/Tools/Radio/bake.py')
    args = parser.parse_args()
    if not (args.wav or args.loop_wav or args.ogg):
        parser.error('give --wav, --loop-wav or --ogg')
    for cut, path in (('radio', args.wav or args.ogg), ('loop', args.loop_wav)):
        if not path:
            continue
        tape = render(cut)
        pcm = pcm16(tape, 1964 if cut == 'radio' else 1965)
        level, peak = loudness(pcm.astype(np.float32) / 32768)
        print(f'{cut}: {len(pcm)} frames · {len(pcm) / RATE:.3f} s · {level} LUFS · {peak} dBTP · '
              f'PCM SHA-256 {hashlib.sha256(pcm.tobytes()).hexdigest()}', flush=True)
        if cut == 'radio' and args.wav:
            wavfile.write(args.wav, RATE, pcm)
        if cut == 'radio' and args.ogg:
            subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', '-nostats', '-xerror', '-y',
                            '-f', 's16le', '-ar', '48000', '-ac', '2', '-i', 'pipe:0', '-bitexact',
                            '-map_metadata', '-1', '-c:a', 'libvorbis', '-q:a', '8', str(args.ogg)],
                           input=pcm.tobytes(), capture_output=True, check=True)
        if cut == 'loop':
            wavfile.write(args.loop_wav, RATE, pcm)


if __name__ == '__main__':
    main()
