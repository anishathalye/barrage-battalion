#!/usr/bin/env python3
"""Builds the expansion sound effects and music stems from the CC0 samples in assets/audio.

Requires numpy and ffmpeg. New sources are credited in assets/audio/CREDITS2.md;
samples shared with the base game are credited in assets/audio/CREDITS.md.

build_audio.py imports this module, merges the effects into App/Resources/audio.bin
and writes the music stems to App/Resources/<track>_music<n>.m4a. Run this file alone
to write one WAV per sound, the stems and a 20-second preview of each track to
build/audio_pack/, or to the folder given as the first argument.
"""
import os, re, sys, struct, subprocess, tempfile, wave
import numpy as np
from audio_dsp import (ROOT, SR, SAMPLES, USED, n_, T, noise, raw, rate, glide, filt, fade, cut, decay, gain,
                       sat, body, comp, mix, thump, room, verb, master, loudness, peak, note, perc)
import audio_music2

# family: (takes, seconds, loudness). A family with one take is a plain sound.
SPEC = {
    'shotgun': (4, 0.35, 0.28), 'grenade': (3, 0.3, 0.16), 'tesla': (4, 0.25, 0.16), 'sniper': (3, 0.9, 0.26),
    'shield': (4, 0.18, 0.11), 'shieldbreak': (2, 0.6, 0.2), 'spit': (3, 0.5, 0.15), 'charge': (2, 0.8, 0.2),
    'scream': (3, 1.2, 0.2), 'sabotage': (2, 0.6, 0.16), 'split': (3, 0.4, 0.18), 'heal': (2, 0.8, 0.15),
    'mechstep': (3, 0.3, 0.1), 'roar_dredger': (1, 2.5, 0.2), 'roar_hijacker': (1, 2.5, 0.2),
    'roar_bruiser': (1, 2.5, 0.2), 'flood': (1, 2.0, 0.2), 'hijack': (1, 1.0, 0.2), 'unlock': (1, 1.8, 0.18),
    'spikes': (2, 0.4, 0.18),
    # stingers match the loudness of the base game's win, lose and clear
    'desert_win': (1, 3.7, 0.164), 'desert_lose': (1, 3.6, 0.182), 'desert_clear': (1, 1.6, 0.18),
}
MUSIC = (0.073, 0.097, 0.093)
bank = {}


def family(name): return re.sub(r'\d+$', '', name)


def is_stem(name): return re.search(r'_music\d$', name) is not None


def target(name): return MUSIC[int(name[-1])] if is_stem(name) else SPEC[family(name)][2]


def fit(x, d):
    return np.pad(x[:n_(d)], (0, max(0, n_(d) - len(x))))


def onset(x, frac=0.02):
    """Index of the first sample that rises above frac of the peak."""
    return int(np.argmax(np.abs(x) > frac * peak(x)))


def save(name, x, lo=120, hi=0, drive=0.0, squeeze=0.0, k=0.0, hold=0.0, out=None, eq=(), clip=3.0, amt=0.0):
    """Filter, compress, shape the decay and master one effect into the bank."""
    _, d, lvl = SPEC[family(name)]
    x = np.asarray(x, float)
    x = fit(x[max(0, onset(x) - n_(0.0005)):], d)
    if amt: x = body(x, amt)
    x = filt(x, lo, hi, eq=eq)
    if squeeze: x = comp(x, -squeeze, 3.5, 0.05)
    if drive: x = sat(x, drive)
    if k: x = decay(x, k, hold)
    x = fade(x, out if out is not None else min(0.25, d * 0.2), 0.0008)
    y = master(x, lvl, clip=clip)
    bank[name] = fade(y, min(0.01, d * 0.1), 0)


def src(name):
    return raw(name if '/' in name else 'sfx2/' + name)


def S(name, d=None, r=1.0, lo=0, hi=0, start=0.0, out=None, k=0.0, amt=0.0, inn=0.001):
    """Load a sample, pitch it, lift its bass with body(), filter, trim and level it."""
    x = rate(src(name), r)
    if amt: x = body(x, amt)
    if lo or hi: x = filt(x, lo, hi)
    if d is not None or start: x = cut(x, d if d is not None else len(x) / SR, start, out, inn)
    if k: x = decay(x, k)
    return gain(x)


def H(name, d, r=1.0, amt=0.4, hi=0, k=0.0, start=0.0):
    """A bass-heavy recording with its weight moved up into the phone band."""
    return S(name, d, r, 130, hi, start, k=k, amt=amt)


def G(name, d, r0, r1, lo=0, hi=0, start=0.0, amt=0.0, out=None, inn=0.002):
    """A sample whose pitch glides from r0 to r1 over d seconds."""
    x = src(name)[n_(start):]
    need = n_(d * max(r0, r1)) + 16
    if len(x) < need: x = np.pad(x, (0, need - len(x)))
    x = glide(x, r0, r1, d)
    if amt: x = body(x, amt)
    if lo or hi: x = filt(x, lo, hi)
    return gain(fade(x, out if out is not None else min(0.3, d * 0.35), inn))


def shape(x, *pts):
    """Gain envelope through (seconds, gain) points."""
    t, g = zip(*pts)
    return x * np.interp(np.arange(len(x)) / SR, t, g)


def tail(x, d, amt=0.2, dec=1.0):
    return verb(fit(x, d), amt, dec)[:n_(d)]


def wobble(d, hz):
    """Smooth random modulation in [-1, 1]."""
    w = filt(noise(d), hi=hz)
    return w / (peak(w) or 1)


def ring(x, hz, amt=0.5):
    t = np.arange(len(x)) / SR
    return gain((1 - amt) * x + amt * x * np.sin(2 * np.pi * hz * t))


def stutter(x, step, pattern):
    """Rearrange slices of x: each entry of pattern picks a slice, repeats stutter, -1 mutes."""
    w = n_(step)
    out = np.zeros(w * len(pattern))
    for i, j in enumerate(pattern):
        if j >= 0: out[i * w:(i + 1) * w] = fade(fit(x[j * w:(j + 1) * w], step), 0.004, 0.002)
    return out


def chord(t, inst, notes, d, g=1.0, rel=0.2, att=0.0):
    return [(t, note(inst, n, d, rel, att), g) for n in notes]


def arp(t, inst, notes, step, d=0.4, g=1.0, rel=0.3):
    return [(t + i * step, note(inst, n, d, rel), g) for i, n in enumerate(notes)]


def hit(name, r=1.0, d=None): return body(perc(name, r, d), 0.4)


SOFT = [(3500, -3, 0.8)]
PRESENCE = [(300, -3, 0.7), (1100, 3, 0.9)]

# ------------------------------------------------------------------ weapons
for i, r in enumerate([0.9, 0.88, 0.92, 0.86]):
    d = 0.35
    shot = filt(rate(src(f'shotgun{i}'), r), 130, 8000, eq=[(240, 4, 0.6), (3500, -3, 0.7)])
    crack = gain(cut(shot, 0.12, out=0.06))
    # the dry recordings decay in milliseconds, so grow a blast tail from the shot itself
    blast = gain(room(crack, 0.45, 7 + i)[:n_(d)])
    x = mix(d, (0, crack, 1.0), (0, blast, 0.9), (0, H('bang', d, 0.95 + 0.04 * i, 0.4, hi=4500), 0.7),
            (0, H(f'rifle_tail{i % 3}', d, 0.85, 0.4, hi=3500), 0.4),
            (0, thump(0.16, 330 + 10 * i, 170, 25, 20), 0.4))
    save(f'shotgun{i}', x, lo=130, hi=7500, squeeze=16, drive=2.0, k=11, hold=0.02, clip=4, out=0.1)


def tube(d, f, seed):
    """Hollow resonance of a launch tube, excited by a burst of air."""
    t = T(d)
    g = np.random.default_rng(seed)
    ir = sum(a * np.sin(2 * np.pi * f * h * t) * np.exp(-t * (22 + 10 * j)) for j, (h, a) in enumerate([(1, 1), (2.02, 0.6), (3.1, 0.35), (4.3, 0.2)]))
    burst = fit(filt(g.standard_normal(n_(0.02)), 200, 4000) * np.exp(-T(0.02) * 150), d)
    return gain(ir * np.minimum(1, t / 0.001) + 0.5 * burst)


for i, r in enumerate([1.0, 0.93, 1.07]):
    d = 0.3
    x = mix(d, (0, H('bang', d, 1.5 * r, 0.4, hi=5000, k=16), 0.8), (0, S('sfx/pop', d, 0.55 * r, lo=180, hi=3000, k=14), 0.7),
            (0, S('plop', d, 0.7 * r, lo=180, hi=3000), 0.5), (0, tube(d, 310 * r, i), 0.6),
            (0, S('latch', 0.08, 1.1, lo=800, hi=6000), 0.3), (0.01, S('puff', 0.25, 0.7 * r, lo=500, hi=4000, k=12), 0.35),
            (0, thump(0.15, 420 * r, 180, 30, 22), 0.45))
    save(f'grenade{i}', x, lo=140, hi=7000, squeeze=10, drive=1.5, k=12, hold=0.02, out=0.08)

for i in range(4):
    d = 0.25
    t = T(d)
    # mains-hum arc: a falling, jittering buzz that gates the recorded discharge
    f = (260 + 35 * i) * (1 + 0.8 * np.exp(-t * 30)) * (1 + 0.08 * wobble(d, 60))
    ph = np.cumsum(f) / SR
    saw = 2 * (ph % 1) - 1
    buzz = gain(filt(saw * (0.7 + 0.3 * wobble(d, 40)), 250, 3500))
    arc = S('arc', d, 0.55 + 0.07 * i, lo=400, hi=6000, start=0.12 * i)
    arc = arc * (0.55 + 0.45 * np.sign(np.sin(2 * np.pi * ph)))
    x = mix(d, (0, S('ehit', d, 1.1 + 0.1 * i, lo=300, hi=7000), 0.8), (0, S('eground', d, 0.7 + 0.08 * i, lo=400, hi=7000), 0.6),
            (0, gain(arc), 0.8), (0, S('crackle', d, 0.6 + 0.1 * i, lo=500, hi=6500, start=0.05 * i), 0.5),
            (0, buzz, 0.35), (0, thump(0.1, 500, 200, 40, 30), 0.25))
    save(f'tesla{i}', x, lo=200, hi=7000, squeeze=14, drive=1.6, k=10, hold=0.04, eq=SOFT, clip=4, out=0.06)

for i, r in enumerate([0.82, 0.8, 0.84]):
    d = 0.9
    shot = filt(rate(src(f'rifle{i}'), r), 130, 9000, eq=[(250, 4, 0.6), (2500, 2, 0.8)])
    crack = gain(cut(shot, 0.1, out=0.05))
    supersonic = gain(decay(filt(noise(0.03), 2500, 9000), 160))
    far = H(f'rifle_tail{i}', d, 0.85, 0.5, hi=4000)
    x = mix(d, (0, crack, 1.0), (0, supersonic, 0.35), (0, gain(room(crack, 0.7, 11 + i)[:n_(d)]), 0.7),
            (0, far, 0.8), (0.16 + 0.03 * i, gain(filt(far, 200, 1800)), 0.3),
            (0, H('bang', d, 0.8 + 0.04 * i, 0.5, hi=3000), 0.7), (0, thump(0.3, 320, 160, 18, 11), 0.45))
    save(f'sniper{i}', tail(x, d, 0.18, 0.9), lo=120, hi=8500, squeeze=16, drive=2.0, k=4.5, hold=0.06, clip=4, out=0.3)

# ------------------------------------------------------------------ enemies
for i in range(4):
    d = 0.18
    # polycarbonate riot shield: a dull plastic knock with a little rim rattle
    x = mix(d, (0, H(f'block{i}', d, 1.05, 0.3, hi=5000), 0.9), (0, S(f'knock{i}', d, 1.2, lo=200, hi=5000), 0.9),
            (0, S('sheet1' if i % 2 else 'sheet2', d, 1.2 + 0.05 * i, lo=600, hi=5000, k=25), 0.3),
            (0, thump(0.08, 380 + 15 * i, 220, 40, 40), 0.25))
    save(f'shield{i}', x, lo=180, hi=5500, squeeze=10, k=22, hold=0.008, eq=SOFT, out=0.05)

for i, (c, cl, sh) in enumerate([('crunch1', 'fall1', 'sheet2'), ('crunch2', 'fall2', 'sheet1')]):
    d = 0.6
    x = mix(d, (0, H(f'block{i + 1}', 0.3, 0.85, 0.4), 0.7), (0, S(c, d, 0.95, lo=250, hi=8000), 1.3), (0.01, S('sfx/glass2', d, 0.75 + 0.05 * i, lo=300, hi=7000), 0.5),
            (0, S('break', d, 0.9 + 0.1 * i, lo=250, hi=7000), 0.6), (0, H(sh, 0.5, 0.85, 0.3), 0.6),
            (0.05, S(cl, 0.55, 1.0, lo=300, hi=6000), 0.5), (0.12, S(f'knock{i + 2}', 0.2, 1.2, lo=300), 0.35),
            (0.21, S(f'knock{i}', 0.2, 1.35, lo=300), 0.25), (0, thump(0.2, 320, 170, 20, 14), 0.4))
    save(f'shieldbreak{i}', x, lo=140, hi=8000, squeeze=14, drive=1.6, k=5, hold=0.1, clip=4, out=0.18)

for i in range(3):
    d = 0.5
    # a wet heave from the throat, then the hissing glob in flight
    x = mix(d, (0, S(f'spit{i}', 0.4, 0.9, lo=250, hi=7000), 1.0), (0, H(f'splat{i}', 0.3, 1.15, 0.3, hi=5000, k=10), 0.7),
            (0, G('burble', 0.25, 0.9 + 0.1 * i, 1.4, lo=200, hi=3500, start=0.1 * i), 0.6),
            (0.03, S('slime', 0.35, 1.1 + 0.1 * i, lo=250, hi=5000), 0.5),
            (0.04, shape(S('spray2', 0.45, 0.8 + 0.1 * i, lo=1200, hi=6000, start=0.05 * i), (0, 0.2), (0.06, 1), (0.45, 0)), 0.3))
    save(f'spit{i}', x, lo=160, hi=7000, squeeze=12, drive=1.4, k=5, hold=0.08, eq=SOFT, out=0.15)

for i, (v, r) in enumerate([('snarl1', 1.0), ('roar1', 1.2)]):
    d = 0.8
    steps = [(0.04 + j * (0.15 - 0.008 * j), H('sfx/stomp', 0.2, 1.15 + 0.05 * (j % 2), 0.6, hi=3000, k=14), 0.3 + 0.06 * j) for j in range(5)]
    rattle = [(0.07 + j * 0.14, S('mthud2' if j % 2 else 'sheet1', 0.12, 1.0 + 0.1 * i, lo=500, hi=5000, k=25), 0.15) for j in range(5)]
    rush = shape(G('rush', d, 0.8, 1.3, lo=250, hi=4000, start=0.2), (0, 0.3), (0.55, 1), (0.8, 0.3))
    x = mix(d, (0, G(v, d, r, r * 1.1, lo=150, hi=5000, amt=0.3, start=0.05), 1.3), (0, H('dogsnarl', d, 0.95 - 0.1 * i, 0.3, hi=4500), 0.6),
            (0, rush, 0.2), *steps, *rattle)
    save(f'charge{i}', shape(x, (0, 0.8), (0.2, 1), (0.8, 0.7)), lo=140, hi=6000, squeeze=8, out=0.25)

for i, (hi_v, r, r0, r1) in enumerate([('shriek1', 1.05, 1.2, 1.4), ('shriek3', 1.0, 1.4, 1.3), ('shriek3', 0.95, 1.3, 1.3)]):
    d = 1.2
    # a human scream pitched up and doubled by a lower growl and a creature shriek
    y = G(f'yell{i}', d, r0, r1, lo=300, hi=7000)
    low = G(f'yell{i}', d, 0.72, 0.78, lo=180, hi=3000, amt=0.3)
    high = S(hi_v, d, r, lo=500, hi=7000)
    rasp = S('shriek4', d, 0.8 + 0.08 * i, lo=800, hi=6000, start=0.1 * i)
    x = mix(d, (0, y, 1.2), (0, low, 0.35), (0, high, 0.5), (0.02, rasp, 0.3))
    x = sat(x, 1.5) * (0.9 + 0.1 * np.sin(2 * np.pi * (28 + 5 * i) * T(d)))
    x = shape(x, (0, 0.7), (0.08, 1), (0.8, 0.9), (1.2, 0.4))
    save(f'scream{i}', tail(x, d, 0.22, 1.0), lo=200, hi=7000, squeeze=8, eq=[(3200, -3, 0.8)], out=0.35)

def cutter(d, f0, f1):
    """Whine of a rotary cutter bogging down as it bites."""
    t = T(d)
    f = f0 * (f1 / f0) ** (t / d) * (1 + 0.06 * wobble(d, 30))
    ph = np.cumsum(f) / SR
    x = (2 * (ph % 1) - 1) + 0.5 * (2 * ((ph * 2.51) % 1) - 1) + 0.6 * noise(d)
    return gain(fade(filt(x * (0.75 + 0.25 * np.sin(2 * np.pi * ph / 9)), 300, 6000), 0.15, 0.01))


for i in range(2):
    d = 0.6
    # sparking cutter biting in while the gate's power winds down
    sparks = S('snap', d, 1.0, lo=800, hi=8000, start=0.8 * i)
    x = mix(d, (0, S('ehit', 0.2, 1.3, lo=500, hi=7000), 0.6), (0, cutter(d, 620 + 90 * i, 380), 0.55),
            (0, G('shutoff' if i else 'edown', d, 1.5, 0.8, lo=200, hi=5000, amt=0.3), 0.9),
            (0, S('arc', d, 0.7 + 0.1 * i, lo=600, hi=6000, start=0.2 * i) * (0.5 + 0.5 * wobble(d, 25)), 0.5),
            (0, sparks, 0.5), (0, G('whirr', d, 1.3, 0.6, lo=300, hi=4000), 0.4))
    save(f'sabotage{i}', x, lo=180, hi=7500, squeeze=12, drive=1.4, k=2.5, hold=0.2, eq=SOFT, out=0.15)

for i in range(3):
    d = 0.4
    # growths burst and the body tears in two: one pop, then a second, higher one
    x = mix(d, (0, H(f'splat{i}', 0.3, 0.95, 0.4, hi=5000, k=9), 1.0), (0, thump(0.15, 450, 190, 30, 20), 0.45),
            (0.02, S(f'crunch{i + 1}', 0.3, 1.2, lo=400, hi=6000, k=10), 0.45),
            (0.1 + 0.02 * i, H(f'splat{(i + 1) % 3}', 0.28, 1.35, 0.3, hi=6000, k=12), 0.8),
            (0.1 + 0.02 * i, thump(0.12, 600, 280, 35, 25), 0.35),
            (0, G('slime', d, 1.0, 1.6, lo=300, hi=5000), 0.5), (0.03, S('dogsnarl', 0.3, 1.4 + 0.1 * i, lo=400, hi=4000), 0.3))
    save(f'split{i}', x, lo=150, hi=7000, squeeze=12, drive=1.4, k=6, hold=0.15, eq=SOFT, out=0.12)

# ------------------------------------------------------------------ support
for i, seq in enumerate([(74, 78, 81, 86), (78, 81, 86, 90)]):
    d = 0.8
    ev = [(0, S('spray', 0.35, 1.0 + 0.1 * i, lo=1500, hi=7000, k=6) * 0.5, 0.35),
          (0, G('sweep', 0.6, 0.8 + 0.1 * i, 1.4, lo=400, hi=5000) * 0.5, 0.2)]
    ev += arp(0, 'harp', seq, 0.06, 0.3, 1.0, 0.3) + arp(0.08, 'glock', [n + 12 for n in seq[1:]], 0.07, 0.2, 0.35, 0.3)
    ev += chord(0.05, 'va_sus', (62, 66, 69) if i == 0 else (66, 69, 74), 0.35, 0.4, 0.3, 0.08)
    save(f'heal{i}', tail(mix(d, *ev), d, 0.25, 0.9), lo=180, hi=8000, k=3, hold=0.3, out=0.3)

for i in range(3):
    d = 0.3
    x = mix(d, (0, H(f'tread{i}', d, 0.8, 0.6, hi=4500), 1.0), (0, H(f'mthud{i + 1}', d, 0.75, 0.5, hi=3500, k=12), 0.8),
            (0, H('sfx/stomp', d, 1.2 + 0.05 * i, 0.6, hi=2500, k=12), 0.5),
            (0.005, S('sheet1' if i != 1 else 'sheet2', 0.25, 0.9 + 0.08 * i, lo=400, hi=5000, k=14), 0.45),
            (0.03, G('whirr', 0.15, 1.4, 1.0 + 0.1 * i, lo=600, hi=3500), 0.18),
            (0.06, S('spray2' if i % 2 else 'spray', 0.22, 1.0, lo=1500, hi=6000, k=12), 0.3),
            (0, thump(0.18, 300 + 10 * i, 170, 22, 16), 0.3))
    save(f'mechstep{i}', x, lo=140, hi=6000, squeeze=14, drive=1.3, k=10, hold=0.03, eq=PRESENCE, out=0.1)

# ------------------------------------------------------------------ bosses
d = 2.5
# Dredger: a gurgling amphibious bellow under churning chains and a diesel engine
gurgle = 0.8 + 0.2 * wobble(d, 14)
voice = mix(d, (0, H('beast3', d, 0.95, 0.6, hi=4500), 1.0), (0, H('troll3', d, 0.8, 0.5, hi=4500), 0.9), (0, H('troll1', 1.6, 0.85, 0.5, hi=4500), 1.0),
            (0.5, H('roar1', 1.4, 0.8, 0.5, hi=4000), 0.8),
            (0, H('growl1', d, 1.1, 0.6, hi=3500), 0.6))
x = mix(d, (0, voice * gurgle, 1.2), (0, S('bubbles', d, 0.9, lo=200, hi=3000), 0.25),
        (0, S('splash1', 1.2, 0.8, lo=250, hi=5000), 0.4),
        *[(0.05 + 0.55 * j, H('keys', 0.7, 0.7 + 0.05 * (j % 2), 0.3, hi=5000), 0.2) for j in range(4)], (0.1, S('chain', 1.2, 0.7, lo=500, hi=6000), 0.15),
        (0.9, S('chain', 1.2, 0.65, lo=500, hi=6000), 0.12), (0, G('engine', d, 0.9, 1.25, lo=150, hi=3000, amt=0.4), 0.2),
        (0, H('hatch', 1.0, 0.7, 0.3, hi=4000), 0.2), (1.3, H('hatchshut', 1.0, 0.7, 0.3, hi=4000), 0.2))
x = shape(x, (0, 0.6), (0.12, 1), (2.5, 1))
save('roar_dredger', tail(x, d, 0.25, 1.4), lo=130, hi=6500, squeeze=10, drive=1.5, k=1.2, hold=1.0, eq=PRESENCE, out=0.7)

# Hijacker: a lean, shrieking giant broadcast through a failing sign gantry
voice = mix(d, (0, G('beast5', d, 1.15, 1.0, lo=200, hi=6000, amt=0.3), 1.0), (0, G('yell2', 2.2, 0.85, 0.75, lo=250, hi=5000), 0.8),
            (0, S('alien', 1.6, 0.8, lo=600, hi=6000), 0.5), (0.5, S('snarl2', 2.0, 1.2, lo=250, hi=5000, start=0.8), 0.6))
pa = gain(sat(filt(ring(voice, 95, 0.6), 350, 3800), 4))  # overdriven loudspeaker
glitch = stutter(pa, 0.06, [0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 20, 21, 22, 23, 24,
                            25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36])
x = mix(d, (0, voice, 0.8), (0, glitch, 0.8), (0, H('troll4', d, 0.9, 0.5, hi=3000), 0.5),
        (0, fit(S('static', d, 0.9, lo=800, hi=6000), d) * (0.4 + 0.6 * (wobble(d, 12) > 0.2)), 0.2),
        (0, G('turbo', d, 0.6, 0.9, lo=300, hi=4000), 0.2), (0, S('ehit', 0.6, 0.9, lo=300, hi=6000), 0.5))
x = shape(x, (0, 0.7), (0.1, 1), (2.5, 1))
save('roar_hijacker', tail(x, d, 0.25, 1.4), lo=140, hi=7000, squeeze=10, drive=1.4, k=1.2, hold=1.0, eq=PRESENCE, out=0.7)

# Bruisers: two huge brutes, the second answering the first
one = mix(d, (0, H('troll5', 2.0, 0.78, 0.6, hi=4500, start=0.1), 1.0), (0, H('bear', 1.6, 0.75, 0.5, hi=4500), 0.8),
          (0, H('beast4', d, 1.05, 0.6, hi=4000), 0.8), (0, H('roar1', 1.4, 0.85, 0.6, hi=4000, start=0.08), 0.7))
two = mix(d, (0, H('snarl1', 1.5, 0.85, 0.5, hi=5000), 1.0), (0, H('roar2', 1.3, 0.9, 0.6, hi=4000), 0.7),
          (0, H('growl2', 2.0, 1.15, 0.6, hi=4000), 0.7), (0, H('snarl3', 2.0, 0.9, 0.5, hi=4500, start=0.2), 0.6))
x = mix(d, (0, one, 1.0), (0.45, two, 0.85), (0, H('brute2', 1.2, 0.8, 0.5, hi=4000), 0.5),
        (0, H('sfx/stomp', 0.6, 0.8, 0.7), 0.4))
x = shape(x, (0, 0.6), (0.1, 1), (2.5, 1))
save('roar_bruiser', tail(x, d, 0.25, 1.4), lo=130, hi=6000, squeeze=10, drive=1.6, k=1.2, hold=1.1, eq=PRESENCE, out=0.7)

d = 2.0
surge = shape(mix(d, (0, S('gush', d, 0.9, lo=200, hi=6000), 1.0), (0, S('flow', d, 0.85, lo=300, hi=7000), 0.7),
                  (0, H('rumble', d, 1.3, 0.8, hi=2000), 0.2)), (0, 0.3), (0.35, 1), (1.2, 0.8), (2.0, 0.3))
x = mix(d, (0, H('bigsplash', 1.8, 1.0, 0.2), 0.45), (0, S('wave2', d, 1.0, lo=200, hi=8000, start=0.15), 1.3),
        (0.15, S('wave1', 1.85, 1.0, lo=200, hi=8000, start=0.3), 1.0), (0, surge, 0.6),
        (0.5, S('splash1', 1.2, 0.9, lo=300, hi=7000), 0.4), (1.0, S('splash2', 0.8, 0.9, lo=300, hi=7000), 0.3))
save('flood', x, lo=130, hi=9000, squeeze=8, k=1.0, hold=0.9, out=0.6)

d = 1.0
# the gate's bright arpeggio is seized, stuttered and bent down into a sour chord
bright = mix(0.5, *arp(0, 'glock', (86, 90, 93, 98, 93, 90), 0.05, 0.2, 1.0, 0.2), *arp(0, 'harp', (74, 78, 81, 86), 0.05, 0.2, 1.0))
seized = stutter(bright, 0.04, [0, 1, 2, 2, 2, 3, 3, 3, 3, 4, 4])
bent = glide(np.pad(seized, (0, n_(0.3))), 1.0, 0.55, 0.6)
sour = glide(note('tbn_sus', 58, 1.0), 1.1, 0.7, 0.7) + glide(note('tbn_sus', 64, 1.0), 1.1, 0.7, 0.7)
x = mix(d, (0, S('ehit', 0.4, 1.0, lo=300, hi=7000), 0.7), (0, gain(fade(bent, 0.15)), 0.9),
        (0, S('term1', 0.35, 0.8, lo=500, hi=6000), 0.35), (0.2, S('term2', 0.3, 0.7, lo=500, hi=6000), 0.3),
        (0.05, S('glitch', 0.6, 0.9, lo=400, hi=6000), 0.4), (0.35, S('glitch2', 0.5, 0.8, lo=400, hi=6000), 0.35),
        (0.3, gain(fade(sour, 0.3, 0.01)), 0.8), (0.3, gain(note('tbn_stac', 52, 0.3, 0.2)), 0.7),
        (0.25, G('sweep', 0.75, 1.2, 0.7, lo=300, hi=5000), 0.4),
        (0, fit(S('static', d, 0.9, lo=800, hi=6000), d) * (wobble(d, 20) > 0.1), 0.2),
        (0.3, thump(0.25, 320, 170, 18, 12), 0.4))
save('hijack', tail(x, d, 0.15, 0.8), lo=150, hi=7500, squeeze=10, drive=1.4, k=2.5, hold=0.5, eq=SOFT, out=0.3)

# ------------------------------------------------------------------ threat level and hazards
d = 1.8
# a heavy bolt slides open, then low brass states a darker, rising D minor call
ev = [(0, S('lock', 0.3, 0.8, lo=250, hi=7000) * 0.5, 1.2), (0.08, H('mthud1', 0.4, 0.7, 0.5) * 0.5, 1.0),
      (0.08, H('sfx/metal_slam', 0.5, 0.8, 0.4) * 0.5, 0.8), (0.1, S('bong', 1.5, 0.75, lo=200, hi=4000) * 0.5, 0.4)]
ev += [(0.1, note('tbn_stac', 50, 0.15, 0.1), 1.0), (0.25, note('tbn_stac', 53, 0.15, 0.1), 1.0),
       (0.1, note('trumpet_stac', 62, 0.15, 0.1), 0.7), (0.25, note('trumpet_stac', 65, 0.15, 0.1), 0.7)]
ev += chord(0.4, 'tbn_sus', (50, 57, 62), 0.8, 0.8, 0.4) + chord(0.4, 'fhorn_sus', (57, 62), 0.8, 0.7, 0.4)
ev += chord(0.4, 'tpt_sus', (69, 74), 0.8, 0.7, 0.4) + chord(0.4, 'trumpet_stac', (69, 74), 0.2, 0.5, 0.1)
ev += chord(0.4, 'vn_trem_sus', (74, 77, 81), 0.8, 0.35, 0.4, 0.05) + chord(0.4, 'vc_sus', (50,), 0.8, 0.8, 0.4)
ev += [(0.1, hit('bigdrum1', 1.0, 0.6), 0.8), (0.4, audio_music2.timp(50, 1.3), 1.2), (0.4, hit('bigdrum2', 1.0, 1.0), 1.0),
       (0.4, perc('crash2', 1.0, 1.4), 0.4), (0.4, perc('gong2', 1.0, 1.4), 0.3)]
save('unlock', tail(mix(d, *ev), d, 0.3, 1.5), lo=120, out=0.6)

for i in range(2):
    d = 0.4
    # spring-loaded steel spikes snapping up in a quick ripple
    b = f'blade{i + 1}'
    x = mix(d, (0, S(f'draw{i + 1}', 0.35, 1.0, lo=400, hi=8000), 1.0), (0, S(b, 0.3, 0.9, lo=500, hi=8000), 0.8),
            (0.04, S(b, 0.3, 1.05, lo=500, hi=8000), 0.6), (0.08, S(b, 0.3, 1.2, lo=500, hi=8000), 0.45),
            (0, S('clash' if i else 'ring', d, 0.9, lo=600, hi=7000, k=8), 0.45),
            (0, S('spring', 0.3, 0.9 + 0.15 * i, lo=400, hi=6000), 0.4),
            (0, H(f'mthud{i + 1}', 0.25, 1.0, 0.4, k=14), 0.7), (0, thump(0.12, 380, 190, 30, 25), 0.35))
    save(f'spikes{i}', x, lo=150, hi=8500, squeeze=14, drive=1.5, k=8, hold=0.08, eq=SOFT, clip=4, out=0.12)

# ------------------------------------------------------------------ music
for name, x in audio_music2.stingers().items():
    save(name, x, hi=5000 if name.endswith('lose') else 0, out=0.8 if len(x) > n_(2) else 0.45)

for track in audio_music2.TRACKS:
    for i, s in enumerate(audio_music2.build(track, MUSIC)):
        bank[f'{track}_music{i}'] = s


# ------------------------------------------------------------------ output and checks
def check():
    bad = []
    want = {f if n == 1 else f'{f}{i}' for f, (n, _, _) in SPEC.items() for i in range(n)}
    want |= {f'{t}_music{i}' for t in audio_music2.TRACKS for i in range(3)}
    bad += [f'{n}: missing' for n in sorted(want - set(bank))] + [f'{n}: unexpected' for n in sorted(set(bank) - want)]
    if bad: return bad
    for name, x in bank.items():
        if not np.isfinite(x).all(): bad.append(f'{name}: NaN')
        if peak(x) >= 0.99: bad.append(f'{name}: clips')
        err = 20 * np.log10(loudness(x) / target(name))
        if abs(err) > 1.5: bad.append(f'{name}: {err:+.1f} dB off target')
        if is_stem(name): continue
        if len(x) != n_(SPEC[family(name)][1]): bad.append(f'{name}: wrong length')
        if onset(x, 0.01) > n_(0.002): bad.append(f'{name}: starts late')
        if peak(x[-n_(0.001):]) > 0.002: bad.append(f'{name}: does not end in silence')
    for track in audio_music2.TRACKS:
        stems = [bank[f'{track}_music{i}'] for i in range(3)]
        if len({len(s) for s in stems}) != 1: bad.append(f'{track}: stems differ in length')
        for i, s in enumerate(stems):
            if peak(s) > 0.89: bad.append(f'{track}_music{i}: peak above 0.89')
            # the loop point is a downbeat, so compare its step with the other downbeats
            bar = len(s) // audio_music2.BARS
            seam = abs(s[0] - s[-1])
            others = max(abs(s[j * bar] - s[j * bar - 1]) for j in range(1, audio_music2.BARS))
            if seam > max(others, np.percentile(np.abs(np.diff(s)), 99)): bad.append(f'{track}_music{i}: seam jump {seam:.4f}')
        if peak(0.6 * sum(stems)) >= 1.0: bad.append(f'{track}: sum clips at in-game gain')
        return bad


def pcm(x): return np.round(np.clip(x, -1, 1) * 32767).astype('<i2').tobytes()


def write_wav(path, x):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm(x))


def read_bank(path):
    b = open(path, 'rb').read()
    _, count = struct.unpack_from('<II', b, 4)
    o, out = 12, {}
    for _ in range(count):
        l, = struct.unpack_from('<I', b, o); o += 4
        name = b[o:o + l].decode(); o += l + (-l % 4)
        c, = struct.unpack_from('<I', b, o); o += 4
        out[name] = np.frombuffer(b, '<i2', c, o) / 32768; o += 2 * c + (-2 * c % 4)
    return out


def demo(track, base):
    """20 seconds of play at in-game balance: stems fade in while the fight grows."""
    d = 20.0
    g = np.random.default_rng(len(track))
    sounds = {**base, **bank}
    start = n_(audio_music2.BEAT * 4 * (0 if track == 'desert' else 4))
    t = T(d)
    gains = [np.full(len(t), 0.5) + 0.05 * (t > 12), 0.5 * np.clip((t - 5) / 2.5, 0, 1) + 0.05 * (t > 12),
             0.6 * np.clip((t - 11) / 2, 0, 1)]
    x = sum(bank[f'{track}_music{i}'][start:start + len(t)] * gains[i] for i in range(3))
    ev = []

    def play(at, fam, vol, jitter=0.08):
        takes = [sounds[fam]] if fam in sounds else [v for k, v in sounds.items() if family(k) == fam and k != fam]
        if takes: ev.append((at, rate(takes[g.integers(len(takes))], 1 + g.uniform(-jitter, jitter)), vol))

    at = 1.0
    while at < 18.5:
        crowd = min(1, at / 14)
        fam = 'rifle' if at < 6 else g.choice(['rifle', 'rifle', 'mini', 'shotgun', 'tesla', 'grenade'], p=[.3, .2, .2, .12, .12, .06])
        play(at, fam, {'rifle': 0.22, 'mini': 0.16, 'shotgun': 0.24, 'tesla': 0.25, 'grenade': 0.3}[fam] - 0.06 * crowd)
        if g.random() < 0.5: play(at + 0.05, 'shield' if g.random() < 0.25 else 'hit', 0.18, 0.15)
        if g.random() < 0.15: play(at + 0.08, 'kill', 0.3, 0.15)
        at += g.uniform(0.25, 0.45) if at < 6 else g.uniform(0.09, 0.2)
    for at, fam, vol in [(3.0, 'spit', 0.4), (4.2, 'sniper', 0.4), (6.5, 'shieldbreak', 0.45), (7.8, 'charge', 0.45),
                         (9.0, 'boom', 0.22), (9.6, 'scream', 0.4), (10.8, 'split', 0.4), (14.6, 'heal', 0.45),
                         (15.5, 'sniper', 0.4), (16.2, 'boom', 0.22), (17.3, 'sabotage', 0.4)]:
        play(at, fam, vol, 0.03)
    for j in range(6): play(7 + j * 0.6, 'mechstep', 0.35)
    if track == 'desert':
        play(2.0, 'spikes', 0.45); play(12.0, 'roar_hijacker', 0.7, 0); play(16.5, 'hijack', 0.5, 0)
    else:
        play(12.0, 'roar_dredger', 0.7, 0); play(16.4, 'flood', 0.5, 0)
    return fade(np.tanh(1.5 * (x + mix(d, *ev))), 1.2, 0.05)


def write_stem(name, path):
    """Encode one music stem as AAC. The app trims or pads it back to its exact length."""
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, 'stem.wav')
        write_wav(wav, bank[name])
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav, '-c:a', 'aac', '-b:a', '96k', '-movflags', '+faststart',
                        '-map_metadata', '-1', '-fflags', '+bitexact', path], check=True)


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'build', 'audio_pack')
    problems = check()
    if problems: sys.exit('\n'.join(problems))
    for sub in ('wav', 'm4a', 'demo'): os.makedirs(os.path.join(out, sub), exist_ok=True)
    for name, x in bank.items():
        write_wav(os.path.join(out, 'wav', name + '.wav'), x)
        if is_stem(name): write_stem(name, os.path.join(out, 'm4a', name + '.m4a'))
    shipped = os.path.join(ROOT, 'App', 'Resources', 'audio.bin')
    base = read_bank(shipped) if os.path.exists(shipped) else {}
    for track in audio_music2.TRACKS:
        write_wav(os.path.join(out, 'demo', f'{track}_demo.wav'), demo(track, base))
    for name, x in bank.items():
        print(f'{name:13} {len(x) / SR:5.2f}s peak {peak(x):.2f} loudness {loudness(x):.3f} (target {target(name):.3f})')
