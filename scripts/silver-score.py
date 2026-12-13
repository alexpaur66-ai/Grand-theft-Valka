"""Silver on the Vltava — original jazz waltz for Grand Theft Valka.

Compose and record the score from scratch. No sample libraries, soundfonts,
plugins or network access. Requires Python, NumPy, SciPy and ffmpeg with
libmp3lame. Each chord row gives the bass, keyboard and low-to-high string
lines. Melody tokens are eighth notes, ':' gives duration and '-' is a rest.
The title loops over the first 48 s. The ending starts at 96 s. Valka Radio
plays all three movements as one piece.
"""
import argparse
import math
from pathlib import Path
import random
import subprocess

import numpy as np
from scipy import signal
from scipy.io import wavfile

# The signature reaches up a minor sixth, then falls by two steps. The
# upper voice comes to rest on D, over a different chord at each return.
SCORE = """
Dm9    A4 F5:3 E5 D5
BbM9   ~:2 - A4 C5 D5
Gm9    Bb4:2 A4 G4 A4 Bb4
A7b9   E5:2 C#5:2 - A4
Dm9    F5:3 E5 D5 C5
FM9/C  A4:2 G4 F4 E4 F4
Em7b5  G4:3 Bb4 D5 C#5
A7     A4:3 -:2 E4

Dm9    A4 F5:3 E5 D5
G13/B  ~:2 B4:2 A4 G4
CM9    E5:2 D5 C5 B4 A4
FM9    C5:3 A4 G4 F4
BbM9   D5:2 F5:2 E5 D5
Em7b5  C5 Bb4 G4:2 E4 G4
A7b9   A4:2 Bb4 C#5 E5:2
Dm6    D5:4 - A4

Gm9    Bb4 D5 G5:3 F5
C13    E5:2 D5 C5 Bb4 A4
FM9    C5 A5:3 G5 F5
BbM9   ~:2 D5:2 A4 Bb4
Em7b5  G4 Bb4 D5:3 C5
A7b9   Bb4:2 A4 G4 E4 C#4
Dm6    D4:4 - F4
A7sus  E4:2 A4:2 -:2

Gm9    - G4 Bb4 D5 F5 D5
C13    E5:2 C5 G4 E4:2
FM9    - A4 C5:2 E5 G5
BbM9   F5:2 D5 A4 Bb4 C5
Em7b5  D5 F5 E5 C5 Bb4 G4
A7b9   C#5:3 E5 G5 E5
Dm9    F5 D5 A4:2 C5 D5
D7b9   Eb5:2 D5 C5 A4 F#4

Gm9    G4 D5:3 C5 Bb4
Cm9    ~:2 Eb5 D5 C5 G4
F13    A4 C5 Eb5:2 G5 F5
BbM9   D5:4 - Bb4
EbM9   G5:3 F5 D5 C5
Am7b5  C5 Bb4 A4:2 G4 Eb4
D7b9   F#4 A4 C5:2 Eb5 D5
Gm6    Bb4:3 G4 - D5

Gm9    D5 Bb5:3 A5 G5
C13    ~:2 E5:2 C5 A4
FM9    C5 A5:3 G5 F5
BbM9   D5:2 C5 Bb4 A4 F4
Em7b5  G4 Bb4 D5:2 G5 F5
A7b9   E5 C#5 Bb4 G4 A4:2
Dm9    F4 E4 D4:3 -
A7sus  A4:3 -:3

Dm9    A4 F5:3 E5 D5
BbM9   ~:2 - A4 C5 D5
Gm9    Bb4:2 A4 G4 A4 Bb4
A7b9   E5:2 C#5:2 - A4
Dm9    F5:3 E5 D5 C5
FM9/C  A4:2 G4 F4 G4 A4
BbM9   D5:3 F5 E5 D5
Gm9    Bb4:2 A4 G4 D4 G4

Em7    B4 G5:3 F#5 E5
A13    C#5:2 B4 A4 E4 A4
D69    F#5:3 E5 D5:2
D69    ~:4 -:2
"""

CHORDS = {
    # root, fifth / keyboard / cello, viola, second and first violins
    'Dm9':   ('D2 A2',  'F3 A3 C4 E4',    'D3 A3 C4 E4'),
    'BbM9':  ('Bb1 F2', 'D3 A3 C4 F4',    'D3 A3 D4 F4'),
    'Gm9':   ('G2 D2',  'F3 A3 Bb3 D4',   'D3 G3 Bb3 F4'),
    'A7b9':  ('A1 E2',  'G3 Bb3 C#4 E4',  'E3 G3 C#4 E4'),
    'A7':    ('A1 E2',  'G3 A3 C#4 E4',   'E3 G3 C#4 E4'),
    'A7sus': ('A1 E2',  'G3 A3 D4 E4',    'E3 G3 D4 E4'),
    'A13':   ('A1 E2',  'G3 B3 C#4 F#4',  'E3 G3 C#4 F#4'),
    'FM9/C': ('C2 F2',  'E3 A3 C4 G4',    'E3 A3 C4 F4'),
    'FM9':   ('F2 C2',  'E3 A3 C4 G4',    'F3 A3 C4 E4'),
    'Em7b5': ('E2 Bb1', 'E3 G3 Bb3 D4',   'E3 G3 Bb3 D4'),
    'Em7':   ('E2 B1',  'E3 G3 B3 D4',    'E3 G3 B3 G4'),
    'G13/B': ('B1 G2',  'F3 A3 B3 E4',    'D3 G3 B3 F4'),
    'CM9':   ('C2 G2',  'E3 G3 B3 D4',    'E3 G3 B3 E4'),
    'Dm6':   ('D2 A2',  'F3 A3 B3 D4',    'D3 F3 B3 E4'),
    'C13':   ('C2 G2',  'E3 Bb3 D4 A4',   'E3 G3 Bb3 E4'),
    'D7b9':  ('D2 A2',  'F#3 A3 C4 Eb4',  'F#3 A3 C4 Eb4'),
    'Cm9':   ('C2 G2',  'Eb3 G3 Bb3 D4',  'Eb3 G3 Bb3 Eb4'),
    'F13':   ('F2 C2',  'Eb3 G3 A3 D4',   'F3 A3 C4 Eb4'),
    'EbM9':  ('Eb2 Bb1','G3 Bb3 D4 F4',   'Eb3 G3 D4 F4'),
    'Am7b5': ('A1 Eb2', 'G3 C4 Eb4 A4',   'Eb3 G3 C4 Eb4'),
    'Gm6':   ('G2 D2',  'E3 G3 Bb3 D4',   'D3 G3 Bb3 E4'),
    'D69':   ('D2 A2',  'F#3 A3 B3 E4',   'D3 F#3 B3 E4'),
}
BARS = [line.split() for line in SCORE.splitlines() if line.strip()]
assert len(BARS) == 60

RATE = 44100
TAU = np.pi * 2
PITCH = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def midi(note):
    return ((int(note[-1]) + 1) * 12 + PITCH[note[0]]
            + note.count('#') - note.count('b'))


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def chord(bar, section):
    return [midi(n) for n in CHORDS[BARS[bar][0]][section].split()]


def melody(first, last):
    events = []
    for bar in range(first, last):
        beat = bar * 3
        for word in BARS[bar][1:]:
            name, _, length = word.partition(':')
            beats = float(length or 1) * .5
            if name == '~':
                events[-1][1] += beats
            elif name != '-':
                events.append([beat, beat + beats, midi(name)])
            beat += beats
        assert beat == 3 * (bar + 1), bar
    return events


def beats(b):
    # The conductor leans into the middle of each four-bar phrase, then
    # slows at the cadence. The first two movements still end exactly on cue.
    seconds = b * 2 / 3 if b < 144 else 96 + (b - 144) * .7
    if b > 171:
        seconds += .014 * (b-171)**2  # broad ritardando at the final cadence
    return seconds + .081 * math.sin(b * TAU / 24) + .038 * math.sin(b * TAU / 12)


def smooth(t):
    x = np.clip(t, 0, 1)
    return x * x * (3 - 2 * x)


def filtered(wave, frequency, kind='lowpass', order=2):
    sos = signal.butter(order, frequency, btype=kind, fs=RATE, output='sos')
    return signal.sosfilt(sos, wave, axis=0)


class Orchestra:
    def __init__(self, part):
        self.part = part
        self.first = part * 24
        self.last = min(60, self.first + 24)
        self.duration = 28 if part == 2 else 48
        self.origin = 48 * part
        self.size = int(RATE * self.duration)
        self.stems = {}
        self.seed = 1927 + part
        self.r = random.Random(self.seed)
        self.gen = np.random.default_rng(self.seed)

    def air(self, t, low, high):
        return filtered(self.gen.normal(0, 1, len(t)), [low, high], 'bandpass')

    def clock(self, start, end, extra=0, scatter=.012):
        on = beats(start) + .079 + self.r.uniform(-scatter, scatter)
        length = max(.037, beats(end) - beats(start) + self.r.uniform(-scatter, scatter))
        t = np.arange(round((length + extra) * RATE)) / RATE
        return on - self.origin, length, t

    def place(self, stem, on, sound, level, pan):
        if stem not in self.stems:
            self.stems[stem] = np.zeros((self.size, 2), np.float32)
        start = max(0, round(on * RATE))
        end = min(start + len(sound), self.size)
        if end <= start:
            return
        angle = math.pi / 4 * (1 + pan)
        y = sound[:end - start] * level
        self.stems[stem][start:end, 0] += y * math.cos(angle)
        self.stems[stem][start:end, 1] += y * math.sin(angle)

    def bow(self, stem, voice, beat, end, note, previous, volume, pan):
        # A player bows at a point close to the bridge. The comb-filter
        # notches depend on that point. Each body has different resonances.
        cadence = end > 176 or 67 < end <= 72 or 139 < end <= 144
        on, length, t = self.clock(beat, end, extra=.64 if cadence else .29, scatter=.024)
        f = hz(note)
        harmonics = np.arange(1, int(10100 / f) + 1)
        pitches = harmonics * f * self.r.uniform(.958, 1.045)
        response = np.interp(
            pitches * [1.73, 1.24, 1., 1.][voice],
            [60, 170, 265, 342, 441, 518, 676, 863, 1196, 1420, 1940, 2450, 2890, 3800, 5350, 8250, 12000],
            [-10,-3, 3, -5, 4, 2, -3, -4, -1, -3, 1, 4, 3, -1, -7, -21, -28])
        point = self.r.uniform(.083, .151)
        strength = (10 ** (response / 20) * (1 - .86 * np.exp(-5 * np.sin(harmonics * np.pi * point)**2))
                    * self.gen.uniform(.81, 1.19, len(harmonics)) / harmonics ** 1.17)
        strength[0] *= 1.36
        strength /= np.linalg.norm(strength)
        # Repeated bow slips drive a band-limited cycle. The player's hand
        # adds independently drifting pitch, pressure and delayed vibrato.
        spectrum = np.zeros(2049, np.complex128)
        spectrum[harmonics] = strength * np.exp(1j * self.gen.uniform(-1.7, 1.7, len(harmonics)))
        table = np.fft.irfft(spectrum) * 1024
        r = self.r
        vib = r.uniform(4.65, 5.85)
        vibrato = np.sin(TAU * vib * t + .33 * np.sin(12*t) + r.uniform(-2, 2))
        detune = r.uniform(-6, 6) + r.uniform(11, 24) * vibrato * smooth(t / .23)
        detune += 3.8 * np.sin(t * r.uniform(4, 8)) + 1.8 * np.sin(t * 37 + r.random() * 5)
        scoop = -21 if previous is None else np.clip(previous - note, -3, 3) * r.uniform(14, 33)
        detune += scoop * np.exp(-t * r.uniform(19, 38))
        if stem == 'desks' and previous and abs(previous - note) >= 5 and pan < -.3:
            # One desk leans into the upper note while the others hold.
            detune += (previous - note) * 28 * (1 - smooth(t / .137))
        phase = np.cumsum((4096 * f / RATE) * np.exp2(detune / 1200)) + r.uniform(0, 4096)
        indices = phase.astype(np.int32)
        string = table[indices % 4096] + (phase - indices) * (table[(indices + 1) % 4096] - table[indices % 4096])
        bow = self.air(t, 1640, 6800)
        sound = string + bow * (.043 + .159 * np.exp(-t * 13))
        # Smooth overlapping changes of bow, with more room before the
        # release of long chords and a quicker attack in the melody.
        attack = min(.218, length * .31, .092 if stem == 'desks' else .17) * r.uniform(.63, 1.21)
        release = (.51 if cadence else min(.226, .11 + length * .043)) * r.uniform(.72, 1.16)
        bow_lift = min(.38, .28*length) if cadence else .061
        env = smooth(t / attack) * smooth((length + release - t) / (release + bow_lift))
        env *= .82 + .23 * np.sin(math.pi * np.minimum(1, t / length))
        env *= 1 + .048 * np.sin(38*t + .4) + .09 * np.sin((3.1 + r.random())*t + 3*r.random())
        self.place(stem, on, sound * env, volume * r.uniform(.81, 1.1), pan)

    def wind(self, stem, beat, end, note, previous, level, pan):
        on, length, t = self.clock(beat, end, .19)
        breath = self.air(t, 1400, 6200)
        tongue = self.r.uniform(.035, .068) * (1.36 if previous is None else 1)
        pressure = smooth(t / tongue) * (.79 + .18 * np.sin(np.pi * np.minimum(1,t/length)))
        pressure *= smooth((length+.063-t) / min(.164, length*.46))
        vibrato = np.sin(t * self.r.uniform(28, 35) + .37 * np.sin(9*t) + self.r.uniform(-3, 3))
        detune = vibrato * smooth(t / .21) * self.r.uniform(8, 24) + self.r.uniform(-4, 4)
        detune -= 27 * smooth((t-length+.08) / .16)
        port = -49 if previous is None else np.clip(previous - note, -3, 3) * 35
        p = np.cumsum(hz(note) * TAU / RATE * np.exp2((detune + port*np.exp(-t * 34)) / 1200))
        if stem == 'horn':
            opening = pressure**1.84 * (1.04 + .073*vibrato) * self.r.uniform(.81, 1.23)
            lip = .046*np.sin(2*p + .06) * pressure
            y = .62 * np.sin(p+lip) + (.39 + opening*.135) * np.sin(2*p + .06)
            y += opening * (.385*np.sin(3*p + .3) + .178*np.sin(4*p) + .131*np.sin(5*p)
                           + .081*np.sin(6*p) + .07*np.sin(7*p) + .037*np.sin(8*p))
            y += breath * (.022 + .16*np.exp(-34*t))
            y += self.air(t, hz(note)*.91, hz(note)*1.12) * .28
        else:
            y = .76*np.sin(p) + .16*np.sin(2*p) + .081*np.sin(3*p)
            y += .042*np.sin(4*p) + breath * (.091 + .131 * np.exp(-15*t))
            y += self.air(t, hz(note)*.89, hz(note)*1.13) * .28
        env = pressure * (1 + .04 * vibrato)
        self.place(stem, on, y * env, level, pan)

    def keys(self, stem, beat, end, note, level, pan):
        on, length, t = self.clock(beat, end, .41)
        base = hz(note) * self.r.uniform(.998, 1.002)
        p = TAU * base * t
        if stem == 'piano':
            # Bell-like tine above a warmer, close secondary pickup.
            strike = .53 * np.sin(p*3.007) * np.exp(-5.4*t)
            y = np.sin(p + strike) + .17 * np.sin(2.003*p) + .08 * np.sin(7.02*p) * np.exp(-13*t)
            y = np.tanh(.94*y) + .17 * np.sin(.997*p)
            y *= (.9 + .09 * np.sin(TAU * 4.81 * t)) * np.exp(-1.44*t)
        else:
            y = .85*np.sin(p) + .31*np.sin(4.007*p)*np.exp(-8*t) + .103*np.sin(9.92*p)*np.exp(-16*t)
            y *= (.9 + .14 * np.sin(TAU * 5.29 * t)) * np.exp(-1.21*t)
        y += self.air(t, 1150, 4210) * .24 * np.exp(-t * 94)
        y *= smooth(t / .0054) * smooth((length + .39 - t) / .42)
        self.place(stem, on, y, level * self.r.uniform(.91, 1.07), pan)

    def pluck(self, stem, beat, end, note, level, pan):
        on, length, t = self.clock(beat, end, .23, .008 if stem == 'bass' else .015)
        bass = stem == 'bass'
        tone = hz(note) * self.r.uniform(.998, 1.002)
        # A released string starts slightly sharp. The high modes decay
        # independently and the position of the pick suppresses every nth.
        phase = TAU * tone * t
        phase += (.24 if bass else .92) * (1 - np.exp(-20*t))
        phase += .067 * np.sin(t * 28) * smooth(t / .29)
        y = np.zeros(len(t))
        point = self.r.uniform(.127, .23)
        for k in range(1, 13):
            harmonic = phase * k * (1 + (k*k - 1) * .000031)
            drive = math.sin(math.pi * point * k) / (k ** (1.38 if bass else 1.14))
            drive *= 1.52 * self.r.uniform(.89, 1.09)
            if bass and k == 1:
                drive *= 1.22
            y += drive * np.sin(harmonic) * np.exp(-t * (.93 + .33*k + .046*k*k))
        if bass:
            y += self.air(t, 420, 3500) * .21*np.exp(-t * 57)
            y += np.sin(TAU*104*t) * .069*np.exp(-t*18)
        else:
            body = .172*np.sin(TAU*194*t)*np.exp(-13*t) + .12*np.sin(TAU*418*t)*np.exp(-29*t)
            y += body * self.r.uniform(.84, 1.17) + self.air(t, 610, 3910) * .276 * np.exp(-t * 78)
            y = 1.15 * np.tanh(.966*y) * (1 + .057*np.sin(TAU*4.21*(on+t)))
        y *= smooth(t / (.006 if bass else .0034)) * smooth((length + .212 - t) / .254)
        self.place(stem, on, y, level, pan)

    def drums(self, beat, what, level):
        # Quarter-note sweeps of the wire brushes share a drumhead with
        # shorter accented strokes. The cymbal has many inharmonic modes.
        r = self.r
        on, _, t = self.clock(beat, beat + dict(thump=.61, sweep=1.28, brush=.76, ride=2.89, swell=2.44)[what])
        pan = -.26
        if what == 'thump':
            p = TAU * 58 * t + 9 * (1 - np.exp(-48*t))
            y = np.sin(p) * np.exp(-11.2*t) + .36 * self.air(t, 730, 2750) * np.exp(-63*t)
            pan = .017
        elif what == 'swell':
            # A quiet brush on the edge of the cymbal. Let it flower
            # just before the first downbeat of the returning theme.
            y = self.air(t, 4200, 12000) + self.air(t, 1440, 4200) * .26
            y *= smooth(t / .84) ** 2 * np.exp(-np.maximum(0,t-.86) * 4.65)
            pan = .56
        elif what == 'ride':
            y = self.air(t, 4810, 14900) * np.exp(-6.3*t)
            for frequency in [619, 1031, 1421, 1543, 1936, 2125, 2456, 2733, 3356, 3784, 4208, 4605,
                              4817, 5075, 5336, 5517, 5970, 6548, 7273, 7488, 8736, 9807, 11684, 12510]:
                amp = min(1, frequency / 2960)
                detune = frequency * (1 + self.r.uniform(-.002, .002))
                y += .157 * amp * np.sin(TAU*detune*t) * np.exp(-t * r.uniform(1.7, 5))
            y += self.air(t, 3100, 9200) * np.exp(-2.2*t) * .48
            pan = .56
        else:
            wire = self.air(t, 1610, r.uniform(7800, 11900))
            skin = .39 * self.air(t, 186, 1680)
            if what == 'sweep':
                y = (.61*wire + skin) * (1 + .15 * np.sin(28*t + r.uniform(-3, 3)))
                y *= smooth(t / .126) * np.abs(np.sin(np.pi * t/t[-1])) ** r.uniform(.74, 1.31)
                pan = -.43
            else:
                y = (.76*wire + skin) * np.exp(-t * r.uniform(14, 23))
                y += .34 * np.sin(TAU*203*t + .46*np.sin(TAU * 204*t)) * np.exp(-26*t)
                y += .29 * np.sin(TAU*617*t) * np.exp(-74*t)
        env = smooth(t / .0027) * smooth((t[-1] - t) / .037)
        self.place('kit', on, y * env, level * r.uniform(.86, 1.12), pan)

    def desks(self, bar, volume, pan):
        # Four string lines, two players per part. Stagger changes of bow
        # and occasionally tie a common tone across bars.
        for voice, pitch in enumerate(chord(bar, 2)):
            previous = chord(bar - 1, 2)[voice] if bar > self.first else None
            if (previous == pitch and bar % 2) or (bar == 59):
                continue
            tied = bar % 2 == 0 and chord(bar + 1, 2)[voice] == pitch
            duration = 6 if tied else (2.12 if bar in (23, 47) else 2.92)
            level = volume * [.81, .78, .76, .93][voice]
            for player in (-1, 1):
                start = bar * 3 + (.34 if bar % 8 == 0 else .015)
                end = bar * 3 + duration + self.r.uniform(-.037, .025)
                self.bow('harmony', voice, start, end, pitch, previous, level, pan[voice] + .103*player)

    def rhythm(self, bar, energy):
        beat = bar * 3
        r = self.r
        root, fifth = chord(bar, 0)
        quiet = bar in (0, 1, 22, 23, 46, 47, 48, 49, 58, 59)
        carry = bar in (23, 47, 58, 59)
        walking = 24 <= bar < 40
        if bar != 59:
            self.pluck('bass', beat, beat + (2.04 if quiet else 1.31), root, .73*energy, .045)
        if not quiet:
            if walking or bar % 4 == 2:
                self.pluck('bass', beat+1.034, beat+1.82, fifth, .47*energy, .047)
                self.pluck('bass', beat+2, beat+2.67, root + 12, .39*energy, .044)
            else:
                self.pluck('bass', beat+1.57, beat+2.52, fifth, .52*energy, .044)
            if bar % 4 in (1, 3) or walking:
                below = -1 if r.random() < .61 else 1
                self.pluck('bass', beat+2.58, beat+2.95, chord(bar+1, 0)[0] + below, .39*energy, .04)

        if bar != 59:
            if quiet:
                strokes = [(0, 1.94)]
            elif bar % 4 == 0:
                strokes = [(0, 1.08), (1.58, .92)]
            elif bar % 4 == 1:
                strokes = [(.025, .57), (1, 1.37)]
            elif bar % 4 == 2:
                strokes = [(.53, .88), (2.06, .48)]
            else:
                strokes = [(.01, 1.7), (2.52, .31)]
            for when, duration in strokes:
                for i, note in enumerate(chord(bar, 1)):
                    on = beat + when + i * (.089 if quiet else .009)
                    self.keys('piano', on, on+duration, note, (.256 - .021*when) * energy, -.41 + i*.12)
        if carry:
            return

        # A soft, off-beat reply from the guitar during the horn verse.
        if 8 <= bar < 22 or 32 <= bar < 46 or 52 <= bar < 57:
            for i, note in enumerate(chord(bar, 1)[1:]):
                on = beat + (1.05 if bar % 2 else 1.56) + i * .023
                self.pluck('chord', on, on+.51, note, .15*energy, .446)

        if not quiet:
            self.drums(beat, 'thump', .38 * energy)
            self.drums(beat+.06, 'sweep', .058 * energy)
            self.drums(beat+1.04, 'brush', .192 * energy)
            self.drums(beat+1.084, 'sweep', .056 * energy)
            self.drums(beat+2, 'brush', .15 * energy)
            self.drums(beat+1.97, 'sweep', .048 * energy)
            if bar % 4 in (1, 3) or walking:
                self.drums(beat+2.57, 'brush', .087 * energy)
            if bar % 8 in (0, 4) or walking:
                self.drums(beat, 'ride', (.098 if bar % 8 == 0 else .06) * energy)
            if walking:
                self.drums(beat+1.55, 'ride', .042 * energy)
                self.drums(beat+2, 'ride', .052 * energy)
        if bar in (7, 15, 31, 39, 51, 57):
            self.drums(beat+1.66, 'swell', .111)

    def arrange(self):
        # Player dynamics for each 4-bar phrase. The first movement gathers
        # momentum toward the high, lyrical return. Radio then opens out
        # for the soloists. The little coda returns to an unhurried pulse.
        dynamics = [
            .81, .89, 1.01, 1.04, 1.19, .98,
            .94, 1.06, .94, 1.08, 1.2, 1.03,
            .77, .92, 1.08,
        ]
        strings = [
            .046, .078, .077, .105, .105, .1,
            .028, .048, .095, .111, .133, .092,
            .045, .101, .129,
        ]
        for bar in range(self.first, self.last):
            volume = dynamics[bar//4] * (1 + .067 * math.sin(.89 * bar))
            if bar in (22, 23, 46, 47):
                volume *= .74
            self.rhythm(bar, volume)
            self.desks(bar, strings[bar//4]*volume, [.39, .142, -.24, -.56])

        # Reprise the hook on different instruments. Use a little more
        # breath and bow pressure on the first long note after each leap.
        previous, off = None, -1
        for beat, end, pitch in melody(self.first, self.last):
            bar = int(beat // 3)
            if beat - off > .159:
                previous = None
            volume = dynamics[bar//4] * self.r.uniform(.911, 1.068)
            volume *= 1.09 if end - beat > .9 else .91
            volume *= 1.05 if beat % 3 == 0 else 1.
            delayed = .048 if beat % 1 else 0
            beat += delayed + .015 * math.sin(beat*.761)
            if beat % 3 < .05 or end - beat > 1:
                end += .023
            else:
                end += self.r.uniform(-.041, .034)
            if bar in (22, 23, 46, 47):
                volume *= .82

            if bar < 8 or 24 <= bar < 32 or 48 <= bar < 52:
                solo = 24 <= bar < 32
                self.pluck('guitar', beat+.012, end, pitch - 12, (.57 if solo else .45)*volume, .129)
                if not solo or end - beat > .85 or bar % 3 == 0:
                    level = .15 if solo else (.48 if bar >= 48 else .37)
                    self.keys('vibes', beat, end, pitch, level*volume, -.166)
            if 8 <= bar < 22 or 40 <= bar < 46 or 52 <= bar < 58:
                lead = 8 <= bar < 16
                self.wind('horn', beat, end-.053, pitch - 12,
                          previous-12 if previous else None, (.464 if lead else .217)*volume, .072)
                if lead and end - beat >= 1.4:
                    self.keys('vibes', beat, end, pitch, .129*volume, -.27)
            if 32 <= bar < 40 or 56 <= bar < 59:
                self.wind('flute', beat+.033, end, pitch, previous,
                          (.37 if bar < 40 else .134)*volume, -.125)
            if 16 <= bar < 24 or 40 <= bar < 48 or 52 <= bar < 59:
                for seat in [-.48, -.34, -.095, .11, .26]:
                    self.bow('desks', 3, beat-.024, end-.052, pitch, previous, .158*volume, seat)
            if bar in (23, 46, 47, 58):
                self.keys('vibes', beat, end+.11, pitch + (12 if pitch < 70 else 0), .26*volume, -.32)
            previous, off = pitch, end

        # Answer a held phrase with a short woodwind echo, or the original
        # interval heard again far away just before the last chord fades.
        answers = [
            (1, 1, 'E5 D5 C5 A4'), (7, 1.5, 'E5 C#5 A4'),
            (15, 1.5, 'A4 D5 E5'), (35, 1, 'F4 A4 C5 D5'),
            (47, 1.5, 'A4 C#5 E5'), (59, .25, 'A4 F#5 E5 D5')
        ]
        for bar, start, line in answers:
            if not self.first <= bar < self.last:
                continue
            previous = None
            for i, note in enumerate(line.split()):
                on = 3*bar + start + .5*i
                if bar < 16:
                    self.wind('flute', on, on+.44, midi(note), previous, .112, -.37)
                else:
                    self.keys('vibes', on, on+.77, midi(note), .171, .26)
                previous = midi(note)
        # Delicate, isolated mallet arpeggios lead the ear through the
        # cadences. They double the top of a chord, never the main theme.
        for bar in (3, 11, 19, 31, 39, 47, 51, 55, 57):
            if self.first <= bar < self.last:
                for i, note in enumerate(chord(bar, 1)):
                    on = 3*bar + 1.995 + .22*i
                    self.keys('vibes', on, on+.84, note + 12, .076, .48 - .21*i)
        return self.stems


def room_return(send):
    # A small dubbing hall with a wooden floor and an absorbent ceiling.
    # First reflections are asymmetric. Later arrivals cross between the
    # channels and lose their high-frequency content with each bounce.
    rand = np.random.default_rng(1972)
    t = np.arange(round(RATE*2.83)) / RATE
    early = [
        [(14, .44), (25, -.31), (39, .286), (58, -.21), (83, -.117)],
        [(19, .39), (29, .362), (47, -.245), (69, .197), (88, -.116)],
    ]
    wet = np.empty_like(send)
    for channel in (0,1):
        scatter = rand.normal(0, 1, len(t))
        body = filtered(scatter, [170, 4900], 'bandpass')
        tail = filtered(scatter, [200, 1900], 'bandpass')
        ir = (.85 * body*np.exp(-4.7*t) + .43 * tail*np.exp(-2.87*t)) * smooth((t-.023)/.041)
        ir *= .741 / np.linalg.norm(ir)
        for ms, strength in early[channel]:
            ir[int(ms * RATE / 1000)] += strength
        arriving = send[:,channel]*.54 + send[:,1-channel]*.46
        wet[:,channel] = signal.oaconvolve(arriving, ir)[:len(arriving)]
    return filtered(wet, [127, 9200], 'bandpass')


# Gain, room send and in-channel low-pass frequency at the desk.
MIX = {
    'bass':    (.591, .134, 2300),
    'kit':     (.843, .266, 13400),
    'piano':   (.783, .274, 9100),
    'chord':   (.824, .251, 6800),
    'harmony': (1.43, .468, 5890),
    'desks':   (1.55, .467, 5110),
    'guitar':  (.853, .336, 6610),
    'vibes':   (1.18, .384, 9200),
    'horn':    (.857, .374, 7430),
    'flute':   (1.08, .389, 9100),
}


def mix(stems):
    tape = np.zeros_like(stems['bass'])
    send = np.zeros_like(tape)
    for name, stem in stems.items():
        level, room, cutoff = MIX[name]
        y = filtered(stem, cutoff) * level
        tape += y
        send += y * room
    tape += room_return(send)
    tape = filtered(tape, [31, 15180], 'bandpass')
    return tape


def master(tape):
    # Broad stereo-linked compression following phrases, not individual
    # transients. The soft knee trims the strongest plucked notes only.
    block = RATE//50
    frames = tape.reshape((-1, block, 2))
    rms = np.sqrt(np.mean(frames**2, axis=(1,2)))
    db = 20 * np.log10(rms + 1e-8)
    db = signal.sosfiltfilt(signal.butter(1, .95, fs=50, output='sos'), np.maximum(-35, db))
    trim = -.187 * np.maximum(0, db + 16)
    # A gentle fader ride follows each group of eight bars.
    trim += np.interp(np.arange(len(db))/50,
        [0,4,8,15,20,27,34,41,46,49,56,60,67,75,82,89,95,98,104,111,118,123],
        [-2,-3,-1.7,-1.3,-1.4,-.78,.6,-.1,-3,-2,-1,-1.4,-2.1,-.28,.6,-.22,-3,-2.5,-1.2,-.4,.28,-4])
    levels = np.interp(np.arange(len(tape)), block * (np.arange(len(db))+.5), trim)
    tape *= 10 ** ((levels[:,None] - 7.12) / 20)
    tape = .82*np.tanh(tape/.82)
    # Radio, title loop and ending are all slices of the same recording.
    # Leave a short quiet window either side of the edit for MP3 padding.
    for a, b, fade_time in ((0, 48, .694), (48, 96, .866), (96,124,2.1)):
        fade = smooth(np.arange(int(RATE * fade_time))/RATE / fade_time)
        tape[b*RATE-len(fade):b*RATE] *= fade[::-1,None]
        fade = smooth(np.arange(int(RATE * .033))/RATE / .033)
        tape[a*RATE:a*RATE+len(fade)] *= fade[:,None]
    return tape


def write_wav(path, data):
    wavfile.write(path, RATE, np.round(data*32767).astype('<i2'))


def render(show=False):
    parts = []
    for part in range(3):
        if show:
            print('Recording movement', part+1, flush=True)
        orchestra = Orchestra(part)
        stems = orchestra.arrange()
        parts.append(mix(stems))
        del orchestra, stems
    return master(np.vstack(parts))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wav', type=Path, help='Also write an uncompressed stereo WAV')
    parser.add_argument('--output', type=Path, default=Path('src/assets/silver-on-the-vltava.mp3'))
    args = parser.parse_args()
    tape = render(show=True)
    if args.wav:
        write_wav(args.wav, tape)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    subprocess.run([
        'ffmpeg', '-v', 'error', '-y', '-f', 's16le', '-ar', str(RATE), '-ac', '2', '-i', '-',
        '-codec:a', 'libmp3lame', '-b:a', '192k',
        '-metadata', 'title=Silver on the Vltava', '-metadata', 'artist=Valka Radio',
        '-metadata', 'album=Grand Theft Valka · Prague Drive', '-metadata', 'date=2026',
        str(args.output),
    ], check=True, input=np.round(tape*32767).astype('<i2').tobytes())
    print('Wrote', args.output, flush=True)
