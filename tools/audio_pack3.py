#!/usr/bin/env python3
"""Builds the second expansion's sound effects, stingers and music stems from the CC0 samples in assets/audio.

Requires numpy and ffmpeg. New sources are credited in assets/audio/CREDITS3.md;
shared orchestral samples are credited in CREDITS.md and CREDITS2.md.

build_audio.py can import this module the same way it imports audio_pack: merge the
effects into App/Resources/audio.bin and write the stems with write_stem(). Run this
file alone to write audio_pack3.bin (effects and stingers, same 'BBAS' layout), one WAV
per sound, the stems and a 20-second preview of each track to build/audio_pack3/, or
to the folder given as the first argument.
"""
import os, sys, struct
from contextlib import contextmanager
import numpy as np
import audio_dsp
from audio_dsp import (ROOT, SR, n_, T, noise, raw, rate, glide, filt, fade, decay, gain, sat, body,
                       mix, thump, room, loudness, peak, note, perc)
import audio_pack
from audio_pack import MUSIC, family, is_stem, fit, onset, shape, tail, wobble, ring, chord, arp, hit, tube, \
    pcm, write_wav, read_bank, SOFT, PRESENCE
import audio_music3

# family: (takes, seconds, loudness). A family with one take is a plain sound.
SPEC = {
    'flamer': (4, 0.4, 0.14), 'disc': (3, 0.35, 0.16), 'seeker': (3, 0.4, 0.15), 'ricochet': (3, 0.25, 0.1),
    'corrode': (2, 0.5, 0.12), 'leap': (2, 0.5, 0.16), 'burrow': (2, 0.8, 0.16), 'mend': (2, 0.7, 0.13),
    'hatch': (2, 0.6, 0.16), 'roll': (2, 0.8, 0.15), 'flare': (2, 0.9, 0.16), 'blastdoor': (2, 1.0, 0.2),
    'vent': (2, 1.0, 0.17), 'mine': (2, 0.3, 0.12), 'drone': (2, 0.4, 0.1), 'repair': (2, 0.5, 0.13),
    'roar_patientzero': (1, 3.0, 0.22), 'roar_plowman': (1, 2.5, 0.2), 'roar_warden': (1, 2.5, 0.2),
    'roar_broodmother': (1, 2.5, 0.2), 'blackout': (1, 1.5, 0.2), 'avalanche': (1, 2.0, 0.2),
    'enrage': (1, 1.5, 0.2), 'stagger': (1, 0.8, 0.2), 'feat': (1, 2.2, 0.18), 'gamble': (1, 0.8, 0.16),
    'alarm': (1, 1.0, 0.16),
}
for _t in ('frost', 'city', 'dam'):
    SPEC.update({f'{_t}_win': (1, 3.7, 0.164), f'{_t}_lose': (1, 3.6, 0.182), f'{_t}_clear': (1, 1.6, 0.18)})
bank = {}
_rng = audio_dsp.rng
audio_dsp.rng = np.random.default_rng(303)  # the same noise whatever was built before this module


def target(name): return MUSIC[int(name[-1])] if is_stem(name) else SPEC[family(name)][2]


@contextmanager
def _own():
    """Point audio_pack's mastering and encoding helpers at this pack."""
    keep = audio_pack.SPEC, audio_pack.bank
    audio_pack.SPEC, audio_pack.bank = SPEC, bank
    try: yield
    finally: audio_pack.SPEC, audio_pack.bank = keep


def save(name, x, **kw):
    with _own(): audio_pack.save(name, x, **kw)


def write_stem(name, path):
    with _own(): audio_pack.write_stem(name, path)


def src(name): return raw('sfx3/' + name)
def S(name, *a, **kw): return audio_pack.S('sfx3/' + name, *a, **kw)
def H(name, *a, **kw): return audio_pack.H('sfx3/' + name, *a, **kw)
def G(name, *a, **kw): return audio_pack.G('sfx3/' + name, *a, **kw)


def L(name, d, r=1.0, lo=0, hi=0, start=0.0, amt=0.0, out=None, inn=0.003):
    """A texture played for d seconds, looped with crossfades when the sample is shorter."""
    x = src(name)[n_(start):]
    need = n_(d * r) + 16
    if len(x) < need:
        w = min(n_(0.08), len(x) // 4)
        ramp = np.linspace(0, 1, w)
        y = x.copy()
        while len(y) < need:
            y = np.concatenate([y[:-w], y[-w:] * np.sqrt(1 - ramp) + x[:w] * np.sqrt(ramp), x[w:]])
        x = y
    x = rate(x[:need], r)[:n_(d)]
    if amt: x = body(x, amt)
    if lo or hi: x = filt(x, lo, hi)
    return gain(fade(fit(x, d), out if out is not None else min(0.3, d * 0.35), inn))


def bend(x, r0, r1, d):
    """Glide any signal from playback ratio r0 to r1."""
    need = n_(d * max(r0, r1)) + 16
    return glide(np.pad(x, (0, max(0, need - len(x)))), r0, r1, d)


def tone(d, f0, f1=None, harm=(1.0,), vib=0.0, hz=6.0):
    """A synthesized tone gliding from f0 to f1 Hz."""
    t = T(d)
    f = f0 * ((f1 or f0) / f0) ** (t / d) * (1 + vib * np.sin(2 * np.pi * hz * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    return gain(fade(sum(a * np.sin(ph * (j + 1)) for j, a in enumerate(harm)), min(0.02, d / 4), 0.002))


def buzz(d, f0, f1=None, hi=4000, lo=150, detune=0.006):
    """Two detuned sawtooth oscillators through a low-pass filter."""
    t = T(d)
    f = f0 * ((f1 or f0) / f0) ** (t / d)
    x = 0
    for det in (-detune, detune):
        ph = 2 * np.pi * np.cumsum(f * (1 + det)) / SR
        x = x + sum(np.sin(ph * h) / h for h in range(1, int(min(40, 10000 / max(f0, f1 or f0))) + 1))
    return gain(fade(filt(x, lo, hi), min(0.03, d / 4), 0.003))


def flutter(d, hz, depth):
    return 1 - depth * (0.5 + 0.5 * wobble(d, hz))


def flame(d, start=0.0, r=1.0):
    """Turbulent roar of burning fuel: a recorded bed under flickering filtered noise."""
    t = T(d)
    low = filt(noise(d), 180, 900) * flutter(d, 22, 0.8)
    mid = filt(noise(d), 700, 3500) * flutter(d, 35, 0.6)
    bed = L('burn3', d, 1.2 * r, 150, 4000, start, amt=0.5) + 0.7 * L('burn2', d, 0.85 * r, 250, 6000, start)
    return gain(0.7 * gain(low) + 0.3 * gain(mid) + 1.2 * gain(bed) * (1 + 0.1 * np.sin(2 * np.pi * 9 * t)))


def crackle(d, density, seed, lo=1500, hi=7000):
    """Scattered pops of sparks or embers."""
    g = np.random.default_rng(seed)
    x = np.zeros(n_(d))
    idx = g.integers(0, len(x), int(density * d))
    x[idx] = g.uniform(-1, 1, len(idx)) * g.uniform(0.2, 1, len(idx)) ** 2
    k = np.exp(-np.arange(n_(0.006)) / n_(0.0012)) * g.standard_normal(n_(0.006))
    return gain(filt(np.convolve(x, k)[:len(x)], lo, hi))


def spin(d, f0, f1, chop):
    """Whine of a spinning saw disc, chopped by its teeth."""
    t = T(d)
    f = f0 * (f1 / f0) ** (t / d)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = sum(a * np.sin(ph * h) for h, a in ((1, 1), (2, 0.6), (2.76, 0.45), (3.9, 0.3), (5.4, 0.15)))
    x = x + 0.8 * filt(noise(d), 1500, 6000)
    return gain(x * (0.6 + 0.4 * np.sin(2 * np.pi * chop * t)))


# ------------------------------------------------------------------ weapons
for i, (f, w) in enumerate([('fire3', 'fwoosh2'), ('fire4', 'fwoosh1'), ('fire7', 'fwoosh2'), ('fire5', 'fwoosh1')]):
    d = 0.4
    # a soft-edged burst, so that repeated bursts run together into one roar
    x = mix(d, (0, flame(d, 0.35 * i, 0.95 + 0.04 * i), 1.0), (0, H(f, d, 1.1, 0.5, hi=5000, start=0.05), 1.0),
            (0, S(w, d, 0.8 + 0.05 * i, lo=400, hi=5000, start=0.15 + 0.08 * i), 0.35),
            (0, H('rush', d, 1.3, 0.5, hi=3000, start=0.1 * i), 0.4), (0, L('jet', d, 0.8, 200, 2500, 0.4 * i), 0.3),
            (0, crackle(d, 80, 10 + i), 0.35))
    save(f'flamer{i}', shape(x, (0, 0.5), (0.05, 1), (0.25, 0.9), (0.4, 0.5)), lo=140, hi=6500, squeeze=12,
         drive=1.4, eq=SOFT, out=0.16)

for i, r in enumerate([1.0, 0.94, 1.06]):
    d = 0.35
    # the launcher clacks, the blade spins up and leaves with a falling whine
    x = mix(d, (0, S('clip', 0.12, 0.9 * r, lo=500, hi=7000), 0.6), (0, H('hammer2', 0.15, 1.3 * r, 0.3, hi=5000, k=25), 0.5),
            (0, thump(0.1, 450 * r, 200, 35, 28), 0.4),
            (0, shape(spin(d, 1150 * r, 780 * r, 55 + 8 * i), (0, 0.3), (0.04, 1), (0.35, 0.2)), 0.8),
            (0, G('buzz', d, 1.3 * r, 0.9, lo=400, hi=6000), 0.3), (0, G('whirr', d, 1.6, 1.2, lo=500, hi=6000, start=0.3 * i), 0.7),
            (0.01, S('swish2', 0.3, 1.1 * r, lo=400, hi=7000), 0.6),
            (0, S(f'clash{i + 1}', 0.3, 0.6 * r, lo=800, hi=7000, k=12), 0.35))
    save(f'disc{i}', x, lo=160, hi=7500, squeeze=10, drive=1.3, k=5, hold=0.12, eq=SOFT, out=0.1)

for i, r in enumerate([1.0, 1.07, 0.94]):
    d = 0.4
    # a small pop out of the tube, then the motor catches and the missile streaks away
    jet = shape(G('thrust', d, 1.5 * r, 1.0, lo=500, hi=7000, start=0.4 * i), (0, 0.2), (0.05, 1), (0.4, 0.3))
    x = mix(d, (0, H('pop', 0.15, 1.6 * r, 0.3, hi=5000, k=25, start=0.03), 0.6), (0, tube(0.15, 620 * r, 20 + i), 0.4),
            (0, thump(0.08, 600 * r, 250, 40, 35), 0.3), (0.01, jet, 0.8),
            (0.01, G('jet', d, 1.8 * r, 1.3, lo=400, hi=6000, start=0.2 * i), 0.6),
            (0.01, G('rocket', d, 2.2 * r, 1.6, lo=250, hi=5000, start=0.1, amt=0.4), 0.8),
            (0.02, shape(tone(0.35, 1500 * r, 2600 * r, (1, 0.3)), (0, 0.2), (0.08, 1), (0.35, 0)), 0.1))
    save(f'seeker{i}', x, lo=180, hi=7500, squeeze=10, drive=1.3, k=4, hold=0.14, eq=SOFT, out=0.12)

for i, r in enumerate([1.0, 1.12, 0.9]):
    d = 0.25
    whine = decay(tone(d, 3200 * r, 1300 * r, (1, 0.25), 0.03, 60), 7)
    x = mix(d, (0, S(f'clash{i + 1}', d, 0.75 * r, lo=700, hi=7000, k=10), 0.8),
            (0, S(f'ding{i + 1}', d, 1.1 * r, lo=600, hi=7000, k=8), 0.8),
            (0, S('clang', 0.2, 1.3 * r, lo=500, hi=6000, k=20), 0.5),
            (0.005, whine, 0.5), (0, decay(spin(d, 1400 * r, 1000, 70), 14), 0.25))
    save(f'ricochet{i}', x, lo=300, hi=7000, squeeze=10, k=9, hold=0.04, eq=SOFT, out=0.08)

for i in range(2):
    d = 0.5
    # acid eats in: a spitting sizzle over boiling bubbles
    sizzle = filt(noise(d), 2500, 8000) * flutter(d, 50, 0.9)
    x = mix(d, (0, S(f'bubble{1 + 2 * i}', 0.3, 1.3, lo=300, hi=5000), 0.5), (0, gain(sizzle), 0.4),
            (0, crackle(d, 220, 30 + i, 1200, 7000), 0.7), (0, L('boil', d, 1.1 + 0.15 * i, 300, 6000, 0.4 * i), 1.4),
            (0, L('fry', d, 1.2 + 0.2 * i, 500, 6000, 0.3 * i), 0.6),
            (0, S('air2', d, 0.9 + 0.1 * i, lo=1500, hi=7000), 0.2),
            (0.05, G('bubbles', 0.4, 1.6, 2.2, lo=500, hi=5000, start=0.5 * i), 0.6))
    save(f'corrode{i}', x, lo=250, hi=7500, squeeze=6, k=3, hold=0.2, eq=[(4000, -3, 0.8)], out=0.18)

# ------------------------------------------------------------------ enemies
for i, (frog, yap) in enumerate([('frog1', 'yap3'), ('frog2', 'roar6')]):
    d = 0.5
    # a croaking snarl as the legs push off, and the rush of the pounce
    x = mix(d, (0, G(frog, 0.45, 1.1, 1.45, lo=200, hi=5000, amt=0.3, start=0.1 * i), 1.0),
               (0.02, G(yap, 0.4, 1.0, 1.2, lo=300, hi=6000, start=0.1 * i), 0.8 + 0.4 * i),
            (0, thump(0.15, 260, 520, 12, 14), 0.35), (0, H('mud1', 0.25, 1.0 + 0.1 * i, 0.3, hi=4000), 0.4),
            (0.06, S('swish2', 0.4, 0.8 + 0.1 * i, lo=300, hi=5000), 0.6),
            (0.05, shape(G('rocket', 0.45, 1.4, 2.0, lo=250, hi=4000, start=0.1, amt=0.4), (0, 0), (0.2, 1), (0.45, 0)), 0.5))
    save(f'leap{i}', x, lo=150, hi=6500, squeeze=10, drive=1.3, k=3, hold=0.25, eq=SOFT, out=0.15)

for i in range(2):
    d = 0.8
    # the road cracks open, earth bursts upward and rubble rains down
    x = mix(d, (0, H('rock1', 0.6, 0.75 + 0.1 * i, 0.4, hi=6000), 0.9), (0, H('rubble4', 0.5, 0.7 + 0.08 * i, 0.4, hi=5000), 0.6),
            (0, thump(0.25, 300, 160, 18, 12), 0.5), (0, H('cave', d, 1.1 + 0.1 * i, 0.4, hi=5000, start=0.8 * i), 0.9),
            (0.02, S('scrape1', 0.6, 0.9 + 0.1 * i, lo=250, hi=5000, start=0.2 * i), 0.5),
            (0.05, S('crunch1', 0.6, 0.7 + 0.1 * i, lo=250, hi=5000), 0.6),
            (0.15, S('rubble1', 0.65, 0.85 + 0.1 * i, lo=250, hi=6000, start=0.1), 0.6),
            (0.3, S('rubble3', 0.5, 0.9 + 0.1 * i, lo=300, hi=6000), 0.5),
            (0.08, H('grunt1' if i == 0 else 'roar7', 0.5, 0.85, 0.4, hi=4000), 0.7),
            (0, L('erupt', d, 1.3, 150, 1500, 0.8 * i, amt=0.5), 0.35))
    save(f'burrow{i}', x, lo=140, hi=6500, squeeze=10, drive=1.2, k=2.5, hold=0.3, eq=PRESENCE, out=0.25)

for i, seq in enumerate([(62, 65, 68, 71), (65, 68, 71, 74)]):
    d = 0.7
    # a sickly pulse: gurgling IV fluid, a rising shimmer and a wavering diminished chord
    pad = mix(0.8, *chord(0, 'bowvibe_sus', seq[:3], 0.6))
    pad = gain(fade(bend(pad, 0.94, 1.06, d), 0.3, 0.03)) * (0.75 + 0.25 * np.sin(2 * np.pi * 11 * T(d)))
    ev = [(0, thump(0.2, 240, 170, 15, 14), 0.25), (0, pad, 0.7),
          (0, G(f'field{1 + i}', d, 0.8, 1.15, lo=250, hi=5000), 0.4),
          (0, G('bubbles', 0.6, 1.0 + 0.15 * i, 1.5, lo=300, hi=4000, start=0.3 + 0.6 * i), 0.35),
          (0.02, S('bubble2', 0.25, 1.3 + 0.2 * i, lo=300, hi=4000), 0.3)]
    ev += arp(0, 'glass', [n + 12 for n in seq], 0.07, 0.3, 2.0, 0.3)
    save(f'mend{i}', tail(mix(d, *ev), d, 0.25, 0.8), lo=160, hi=6500, k=3, hold=0.3, eq=SOFT, out=0.25)

for i in range(2):
    d = 0.6
    # a shell cracks, wet flesh tears and small creatures spill out shrieking
    x = mix(d, (0, H(f'shell{1 + i}', 0.3, 0.9, 0.4, hi=6000), 0.9), (0, thump(0.12, 500, 220, 35, 28), 0.3),
            (0, H(f'goo{1 + i}', 0.45, 0.9, 0.3, hi=6000), 0.8),
            (0.02, S('crunch2' if i else 'crunch1', 0.4, 0.9, lo=300, hi=5000), 0.5),
            (0.05, S(f'goo{3 + i}', 0.45, 1.0, lo=300, hi=6000), 0.5),
            (0.1, S('tiny3', 0.45, 1.0 + 0.12 * i, lo=400, hi=6000), 0.8),
            (0.16, S('yap2' if i else 'hurt', 0.4, 1.5, lo=400, hi=6000), 0.7),
            (0.27, S('bug1', 0.33, 1.25 - 0.1 * i, lo=500, hi=6000), 0.4))
    save(f'hatch{i}', x, lo=150, hi=6500, squeeze=10, k=3, hold=0.3, eq=SOFT, out=0.18)

# ------------------------------------------------------------------ hazards
for i in range(2):
    d = 0.8
    t = T(d)
    # a giant tire thunders closer; its chains slap the road once per turn of the tread
    step = 0.16 - 0.02 * i
    turn = 0.6 + 0.4 * np.cos(2 * np.pi * t / step)
    rumble = L('rolling', d, 0.75 + 0.08 * i, 150, 3000, amt=0.5) + 0.8 * L('quake', d, 1.2, 130, 2000, 0.8 * i)
    ev = [(0, gain(rumble) * turn, 1.0), (0, L('chains', d, 0.7 + 0.06 * i, 600, 5000, 0.5 * i) * turn, 0.3),
          (0, L('cave', d, 1.2, 250, 3000, 0.8 * i), 0.3)]
    for j in range(5):
        at = j * step
        ev += [(at, H('dull1', 0.15, 0.85 + 0.08 * i, 0.4, k=20), 0.5), (at, thump(0.14, 280 + 10 * i, 170, 25, 20), 0.3),
               (at, S('chain1', 0.2, 0.6 + 0.05 * (j % 3), lo=600, hi=6000, start=0.1), 0.3),
               (at + 0.03, H('snow0' if j % 2 else 'snow2', 0.2, 0.8, 0.3, hi=5000), 0.35)]
    save(f'roll{i}', shape(mix(d, *ev), (0, 0.6), (0.5, 1), (0.8, 0.7)), lo=140, hi=6500, squeeze=6,
         eq=PRESENCE, out=0.22)

for i in range(2):
    d = 0.9
    # the striker scrapes, the flare catches with a pop and burns in a spitting hiss
    burn = L('air1', d, 0.8 + 0.1 * i, 800, 7000) * flutter(d, 40, 0.7) + 0.8 * L('burn2', d, 1.0, 500, 6000, 0.6 * i)
    x = mix(d, (0, S('ignite', 0.6, 1.0 + 0.1 * i, lo=400, hi=7000, start=0.3), 0.5), (0, S('match', 0.2, 0.9, lo=500, hi=7000), 0.5),
            (0.06, H('pop', 0.3, 1.2 + 0.1 * i, 0.3, hi=5000, k=14), 0.4), (0.06, thump(0.15, 500, 200, 30, 20), 0.25),
            (0.06, H('fire2', 0.6, 1.1, 0.4, hi=6000), 0.6),
            (0.06, shape(gain(burn), (0, 0.3), (0.1, 1), (0.9, 0.6)), 0.9), (0.08, crackle(0.8, 150, 40 + i), 0.4),
            (0.06, S('fizz' if i else 'fizz2', 0.8, 1.0, lo=500, hi=7000), 0.7))
    save(f'flare{i}', x, lo=150, hi=7500, squeeze=8, k=1.5, hold=0.45, eq=[(3500, -4, 0.9)], out=0.3)

for i in range(2):
    d = 1.0
    # tonnes of steel hit the frame and the locking bolts shoot home
    hitx = mix(0.5, (0, H('slam', 0.5, 0.7 + 0.06 * i, 0.5), 1.0), (0, H('big2' if i else 'big1', 0.5, 0.75, 0.5), 0.9),
               (0, H(f'dull{1 + 2 * i}', 0.5, 0.75, 0.5), 0.8))
    x = mix(d, (0, hitx, 1.0), (0, gain(room(hitx, 0.8, 21 + i)[:n_(d)]), 0.6),
            (0, H('cin1', d, 0.9 + 0.08 * i, 0.5, hi=5000), 0.9), (0, H('cannon', d, 0.8, 0.5, hi=4500), 0.6),
            (0, S('dull2', 0.8, 0.7 + 0.05 * i, lo=300, hi=6000), 0.5), (0, S('big3', 0.6, 0.7, lo=400, hi=6000), 0.4),
            (0, thump(0.4, 300, 160, 14, 8), 0.6), (0, S('ding2', d, 0.6 + 0.05 * i, lo=200, hi=3500), 0.3),
            (0.3, H('lock', 0.25, 0.7, 0.4), 0.5), (0.38, H('hammer2', 0.3, 0.8 + 0.1 * i, 0.4), 0.45),
            (0.4, S('air2', 0.5, 0.8, lo=1200, hi=6000, k=6), 0.2))
    save(f'blastdoor{i}', tail(x, d, 0.2, 1.0), lo=130, hi=7000, squeeze=14, drive=1.8, k=3.5, hold=0.15,
         eq=PRESENCE, clip=4, out=0.3)

for i in range(2):
    d = 1.0
    # the grate rattles and a column of fire roars up through it
    column = shape(flame(d, 0.7 * i, 0.85) + 0.6 * L('jet', d, 0.9 + 0.1 * i, 200, 5000, 0.8 * i), (0, 0.5), (0.1, 1), (0.6, 0.85),
        (1, 0.3))
    x = mix(d, (0, H('fire4' if i else 'fire7', d, 0.9, 0.5, hi=6000), 1.3), (0, H('fire3', d, 1.0, 0.5, hi=5000), 0.8),
            (0, gain(column), 0.6), (0, H('rush', 0.9, 1.1 + 0.1 * i, 0.6, hi=4000), 0.7),
            (0, H('boom', d, 1.0 + 0.1 * i, 0.4, hi=4000), 0.5),
            (0, S('sheet' if i else 'big4', 0.4, 1.0, lo=500, hi=5000, k=10), 0.2),
            (0.05, S('fwoosh1' if i else 'fwoosh2', 0.9, 0.9, lo=500, hi=6000), 0.3), (0, crackle(d, 80, 50 + i), 0.2))
    save(f'vent{i}', x, lo=140, hi=7000, squeeze=8, drive=1.3, k=2.5, hold=0.4, eq=SOFT, out=0.3)

# ------------------------------------------------------------------ support
for i, f in enumerate([1760, 1976]):
    d = 0.3
    # the mine is set down, its switch clicks and two rising beeps arm it
    x = mix(d, (0, H('thud', 0.12, 1.4, 0.3, hi=4000, k=30), 0.5), (0, S('switch' if i else 'clip2', 0.1, 1.0, lo=600, hi=7000), 0.7),
            (0.02, S('lock', 0.1, 1.2, lo=600, hi=6000), 0.4),
            (0.08, tone(0.06, f, harm=(1, 0.2, 0.15)), 0.7), (0.18, tone(0.1, f * 1.335, harm=(1, 0.2, 0.15)), 0.75),
            (0.08, S('beep1', 0.06, 0.8, lo=800, hi=6000), 0.15))
    save(f'mine{i}', x, lo=200, hi=7000, squeeze=6, eq=SOFT, out=0.03)

for i in range(2):
    d = 0.4
    t = T(d)
    # a light three-round burst from a hovering gun, over the hum of its rotors
    rotors = sum(buzz(d, f * (1 + 0.04 * i), hi=2500, lo=200) for f in (210, 223, 236)) * (0.8 + 0.2 * np.sin(2 * np.pi * 31 * t))
    ev = [(0, shape(gain(rotors), (0, 0.4), (0.05, 1), (0.4, 0.3)), 0.18)]
    for j in range(3):
        shot = S(f'gun{1 + (i + j) % 3}', 0.1, 1.25 + 0.05 * j, lo=300, hi=7000)
        ev += [(j * 0.085, shot, 1.0), (j * 0.085, gain(room(shot, 0.2, 30 + j)[:n_(0.2)]), 0.6),
               (j * 0.085, decay(gain(filt(noise(0.12), 300, 6000)), 35), 0.7),
               (j * 0.085, H('bang', 0.12, 1.4 + 0.05 * i, 0.3, hi=5000, k=25, start=0.03), 0.35),
               (j * 0.085, thump(0.08, 420, 200, 45, 40), 0.3)]
    save(f'drone{i}', mix(d, *ev), lo=200, hi=7000, squeeze=14, drive=1.6, eq=SOFT, clip=4, out=0.1)

for i in range(2):
    d = 0.5
    # a pneumatic rivet gun hammers a short run, vents its air and ends on a bright tick
    ev = [(0, L('gears', 0.35, 0.8 + 0.1 * i, 500, 5000), 0.25)]
    n = 6 - i
    for j in range(n):
        at = j * (0.045 + 0.008 * i)
        ev += [(at, H('hammer2' if j % 2 else 'big4', 0.08, 1.3 + 0.04 * (j % 3), 0.3, hi=6500, k=45), 1.0),
               (at, decay(gain(filt(noise(0.05), 800, 5000)), 80), 0.4), (at, thump(0.05, 600, 300, 50, 50), 0.2)]
    end = n * (0.045 + 0.008 * i)
    ev += [(end, S('air2', 0.2, 1.1, lo=1500, hi=7000, k=12), 0.4), (end + 0.02, note('glock', 86 + 2 * i, 0.1, 0.1), 1.6),
           (end + 0.07, note('glock', 93, 0.08, 0.08), 1.4)]
    save(f'repair{i}', mix(d, *ev), lo=180, hi=7500, squeeze=10, drive=1.2, eq=SOFT, out=0.08)

# ------------------------------------------------------------------ bosses
d = 3.0
# Patient Zero: restraints snap and a human scream tears open into a chorus of voices,
# carried by the pulse of the core in its chest
t = T(d)
voice = mix(d, (0, G('yell2', d, 0.85, 0.72, lo=180, hi=6000, amt=0.4), 1.0),
               (0, G('yell1', d, 0.7, 0.62, lo=150, hi=4500, amt=0.5), 0.6),
            (0.05, G('scream', 2.2, 0.85, 0.75, lo=400, hi=6000), 0.55), (0, H('troll4', 2.8, 0.85, 0.5, hi=4000), 0.8),
            (0.6, H('snarl3', 2.4, 0.85, 0.5, hi=4500), 0.5), (0, H('roar1', 1.5, 0.75, 0.5, hi=4000), 0.8))
eerie = gain(ring(voice, 73.4, 0.5))
choir = mix(d, *chord(0, 'choir_sus', (50, 57, 62, 63, 69), 2.6, 1.0, 0.4, 0.3))
core = buzz(d, 146.8, 110, hi=1800) * (0.6 + 0.4 * np.sin(2 * np.pi * 5 * t))
x = mix(d, (0, voice, 1.2), (0, eerie, 0.25), (0, gain(choir), 0.35), (0.1, G('chant', 2.9, 0.75, 0.7, lo=300, hi=5000), 0.3),
        (0, core, 0.2), (0, H('cin3', 2.0, 1.0, 0.5, hi=4000), 0.4),
        (0, S('cuff2', 0.4, 0.7, lo=500, hi=6000), 0.5), (0.02, S('chain3', 0.9, 0.8, lo=500, hi=6000), 0.3),
        (0, S('zap', 1.2, 0.8, lo=500, hi=6000), 0.25), (0.4, L('static', 2.4, 0.9, 1000, 6000) * (wobble(2.4, 10) > 0.3), 0.1),
        (0, S('gscrape', 2.5, 0.8, lo=400, hi=5000), 0.12))
x = shape(x, (0, 0.7), (0.15, 1), (3.0, 1))
save('roar_patientzero', tail(x, d, 0.3, 1.8), lo=130, hi=7000, squeeze=10, drive=1.4, k=1.0, hold=1.5, eq=PRESENCE, out=0.9)

d = 2.5
# Plowman: a massive bellow over a revving diesel, ice cracking and a steel blade grinding
voice = mix(d, (0, H('troll5', 2.0, 0.75, 0.6, hi=4500), 1.0), (0, H('snarl4', 1.9, 0.78, 0.6, hi=4500), 0.9),
            (0.7, H('troll3', 1.6, 0.78, 0.6, hi=4500), 0.9), (0, H('ork2', 2.2, 0.7, 0.5, hi=4000), 0.5),
            (0, H('roar4', 1.2, 0.9, 0.6, hi=4000), 0.6), (0.9, H('snarl7', 1.6, 0.8, 0.5, hi=4000), 0.6))
x = mix(d, (0, voice, 1.2), (0, G('engine', d, 0.8, 1.3, lo=150, hi=3000, amt=0.5), 0.35),
        (0, S('ice', 0.8, 0.7, lo=500, hi=7000), 0.35), (0, H('snap', 0.5, 0.7, 0.4), 0.4),
        (0.2, S('grit', 1.3, 0.75, lo=400, hi=5500), 0.3), (0.8, S('scrape3', 1.5, 0.75, lo=400, hi=5000), 0.25),
        (0, H('dull2', 1.0, 0.7, 0.5), 0.35), (0, L('burn2', d, 0.7, 300, 4000), 0.15))
x = shape(x, (0, 0.6), (0.12, 1), (2.5, 1))
save('roar_plowman', tail(x, d, 0.25, 1.4), lo=130, hi=6500, squeeze=10, drive=1.6, k=1.2, hold=1.0, eq=PRESENCE, out=0.7)

# Warden: a barked command through a riot helmet, with the belly furnace roaring behind it
voice = mix(d, (0, G('yell4', 1.3, 0.75, 0.68, lo=180, hi=5000, amt=0.4), 1.0),
               (0.6, G('yell6', 1.9, 0.75, 0.68, lo=180, hi=5000, amt=0.4), 0.9),
            (0, H('ghoul2', 2.5, 0.82, 0.5, hi=4500), 0.6), (0, H('troll1', 1.2, 0.85, 0.6, hi=4500), 1.0),
            (0.3, H('snarl8', 2.0, 0.8, 0.5, hi=4000), 0.5))
helmet = gain(mix(d, (0, voice, 1.0), (0.004, voice, 0.7), (0.0085, voice, 0.5)))  # hollow metal resonance
x = mix(d, (0, helmet, 1.2), (0, H('fire4', 1.8, 0.85, 0.5, hi=5000), 0.4), (0, flame(d, 0, 0.8), 0.35),
        (0, H('big4', 1.0, 0.7, 0.5), 0.45), (0, S('open', 0.6, 0.75, lo=400, hi=6000), 0.35),
        (0.3, S('air1', 1.8, 0.8, lo=1000, hi=6000), 0.2), (1.2, H('rattle', 0.6, 0.75, 0.3), 0.25),
        (0, crackle(d, 50, 60), 0.15))
x = shape(x, (0, 0.6), (0.12, 1), (2.5, 1))
save('roar_warden', tail(x, d, 0.25, 1.4), lo=130, hi=6500, squeeze=10, drive=1.6, k=1.2, hold=1.0, eq=PRESENCE, out=0.7)

# Broodmother: a shrill insect queen over a wet, swollen throat and the chittering of her brood
t = T(d)
voice = mix(d, (0, G('scream', 2.2, 1.0, 0.85, lo=400, hi=6500), 0.8),
               (0, G('roar6', 1.0, 0.9, 0.8, lo=300, hi=6500, start=0.08), 1.0),
            (0.7, G('roar6', 1.2, 0.8, 0.7, lo=300, hi=6500, start=0.08), 0.8),
            (0, G('screech1', 1.2, 1.1, 1.0, lo=300, hi=6000), 0.6), (0.8, G('screech3', 1.3, 1.05, 0.9, lo=300, hi=6000), 0.6),
            (0, G('insect', 2.0, 0.7, 0.6, lo=500, hi=6500), 0.5), (0.9, G('insect2', 1.0, 0.7, 0.6, lo=500, hi=6500), 0.4),
            (0, H('ghoul', 2.4, 0.8, 0.5, hi=3500), 0.6), (0, H('burble', 1.1, 0.75, 0.4, hi=4000), 0.5))
voice = voice * (0.8 + 0.2 * np.sin(2 * np.pi * 38 * t))
g = np.random.default_rng(70)
brood = [(float(at), S(('bug1', 'bug3', 'chitter', 'bug4')[j % 4], 0.3, float(g.uniform(0.8, 1.4)), lo=600, hi=6500), 0.3)
         for j, at in enumerate(np.sort(g.uniform(0, 2.1, 22)))]
x = mix(d, (0, voice, 1.2), *brood, (0, L('bubbles', d, 0.9, 200, 3000), 0.25),
           (0, S('chew', 0.7, 0.8, lo=400, hi=6000, start=0.15), 0.35),
        (0, H('goo1', 0.7, 0.75, 0.3), 0.4), (1.0, S('goo3', 0.7, 0.75, lo=300, hi=5000), 0.3))
x = shape(x, (0, 0.6), (0.12, 1), (2.5, 1))
save('roar_broodmother', tail(x, d, 0.25, 1.4), lo=140, hi=7000, squeeze=10, drive=1.3, k=1.2, hold=1.1, eq=PRESENCE, out=0.7)

# ------------------------------------------------------------------ boss moves
d = 1.5
t = T(d)
# a breaker trips, the lights flicker and the whole grid winds down into the dark
flicker = np.interp(t, [0, .08, .09, .16, .17, .27, .28, .33, .34, .5, 1.5], [1, 1, .1, .1, 1, 1, .1, .1, .9, .8, .5])
grid_hum = buzz(d, 360, 90, hi=3500) + 0.5 * tone(d, 720, 180, (1, 0.5, 0.3))
x = mix(d, (0, H('big4', 0.4, 0.9, 0.4, k=8), 0.6), (0, H('dull3', 0.4, 0.9, 0.4, k=8), 0.4), (0, thump(0.2, 320, 160, 20, 16), 0.3),
        (0, S('spark', 0.25, 0.8, lo=600, hi=7000), 0.5), (0.17, S('spark', 0.25, 0.7, lo=600, hi=7000), 0.4),
        (0.34, S('zap', 0.8, 0.8, lo=500, hi=6000), 0.4),
        (0, gain(grid_hum) * flicker, 1.0), (0, G('hum', d, 1.6, 0.7, lo=150, hi=4000, amt=0.4) * flicker, 0.5),
        (0.3, G('down', 1.2, 0.8, 0.6, lo=150, hi=5000, amt=0.4), 0.7), (0.3, G('faller', 1.2, 0.8, 0.6, lo=200, hi=4000), 0.4),
        (0, L('buzzer', 0.5, 0.6, 200, 3000) * flicker[:n_(0.5)], 0.45))
save('blackout', tail(x, d, 0.25, 1.2), lo=130, hi=7000, squeeze=6, drive=1.3, k=1.5, hold=0.6, eq=PRESENCE, out=0.5)

d = 2.0
# the snowpack cracks and a wall of snow thunders down the slope
surge = shape(mix(d, (0, L('rumble', d, 2.5, 130, 2000), 1.0), (0, L('quake', d, 1.0, 130, 3000), 0.8),
                  (0, L('burn2', d, 0.8, 250, 6000), 0.25)), (0, 0.3), (0.6, 1), (1.3, 0.85), (2.0, 0.3))
g = np.random.default_rng(80)
chunks = [(float(at), H(('snow0', 'snow2', 'crunch1')[j % 3], 0.4, float(g.uniform(0.6, 1.0)), 0.3, hi=6000), 0.25)
          for j, at in enumerate(np.sort(g.uniform(0.1, 1.6, 12)))]
x = mix(d, (0, H('snap', 0.5, 0.75, 0.4), 0.5), (0.05, S('ice', 0.7, 0.75, lo=500, hi=7000), 0.3),
        (0, G('rush', d, 0.8, 0.6, lo=130, amt=0.4), 0.6), (0, surge, 1.0), *chunks)
save('avalanche', x, lo=130, hi=8000, squeeze=6, k=1.0, hold=1.0, out=0.6)

d = 1.5
# fury boils over: a rising, ragged roar on top of a clashing brass blast
voice = mix(d, (0, G('snarl7', d, 0.8, 1.05, lo=150, hi=5500, amt=0.5), 1.0),
               (0, G('yell4', 1.1, 0.75, 0.95, lo=200, hi=5500, amt=0.3), 0.8),
            (0, G('snarl5', d, 0.85, 1.1, lo=150, hi=5000, amt=0.5, start=0.1), 0.7),
            (0.3, G('roar5', 1.0, 0.8, 1.0, lo=150, hi=4000, amt=0.5), 0.7),
            (0.2, G('snarl6', 1.3, 0.9, 1.1, lo=150, hi=4500, amt=0.5, start=1.0), 0.5))
blast = mix(d, *chord(0, 'buzz_sus', (45, 50, 51), 1.2, 1.0, 0.3))
x = mix(d, (0, gain(sat(voice, 2.5)), 1.2), (0, gain(sat(blast, 2)), 0.4), (0, H('braam', d, 1.1, 0.5, hi=4000), 0.4),
        (0, G('riser', 1.0, 1.0, 1.2, lo=400, hi=6000), 0.3), (0, H('cin3', 1.2, 1.1, 0.5, hi=4000), 0.5),
        (0, flame(d, 0.3, 1.1), 0.25), (0, thump(0.3, 320, 160, 16, 10), 0.4))
save('enrage', tail(shape(x, (0, 0.7), (0.3, 1), (1.5, 0.9)), d, 0.22, 1.2), lo=130, hi=7000, squeeze=10, drive=1.6,
     k=1.5, hold=0.8, eq=PRESENCE, out=0.45)

d = 0.8
# a crushing blow lands, armor cracks and the giant reels with a pained groan
x = mix(d, (0, H('thwack', 0.4, 0.75, 0.5), 0.9), (0, H('big1', 0.5, 0.85, 0.4, hi=6000), 0.7),
           (0, H('cin1', d, 1.1, 0.5, hi=5000, k=5), 0.6),
        (0, S('rock1', 0.5, 0.9, lo=400, hi=6000), 0.5), (0, S('big3', 0.6, 0.85, lo=400, hi=6000), 0.4),
        (0, thump(0.3, 340, 160, 18, 10), 0.6), (0.05, G('ork4', 0.75, 0.85, 0.7, lo=180, hi=4500, amt=0.4), 0.9),
        (0.08, G('hurt', 0.6, 0.85, 0.75, lo=180, hi=4000, amt=0.3), 1.1),
        (0.1, G('roar3', 0.7, 1.0, 0.85, lo=150, hi=4000, amt=0.4), 0.8),
        (0.02, decay(tone(0.7, 2600, 2400, (1, 0.2)), 5), 0.08))
save('stagger', tail(x, d, 0.18, 0.9), lo=130, hi=7000, squeeze=12, drive=1.4, k=3, hold=0.3, eq=PRESENCE, clip=4, out=0.25)

# ------------------------------------------------------------------ rewards and warnings
d = 2.2
# a latch springs open and a bright D major fanfare climbs to a ringing chord
ev = [(0, S('lock', 0.25, 1.0, lo=300, hi=7000) * 0.5, 0.8), (0, S('spring', 0.3, 1.1, lo=400, hi=6000) * 0.5, 0.4)]
for at, n in ((0.05, 62), (0.17, 66), (0.29, 69)):
    ev += [(at, note('trumpet_stac', n, 0.12, 0.1), 1.0), (at, note('tpt_sus', n, 0.11, 0.08), 0.6),
           (at, note('tbn_stac', n - 12, 0.12, 0.1), 0.8)]
ev += [(0.41, note('tpt_sus', 74, 0.22, 0.1), 1.0), (0.41, note('trumpet_stac', 74, 0.2, 0.1), 0.7)]
ev += chord(0.41, 'tbn_sus', (55, 59, 62), 0.22, 0.7, 0.1) + [(0.41, hit('bigdrum1', 1.0, 0.5), 0.7)]
ev += chord(0.65, 'tpt_sus', (69, 74, 78), 0.9, 0.8, 0.5) + chord(0.65, 'trumpet_stac', (74, 78), 0.3, 0.6, 0.1)
ev += chord(0.65, 'tbn_sus', (50, 57, 62), 0.9, 0.8, 0.5) + chord(0.65, 'fhorn_sus', (57, 62), 0.9, 0.7, 0.5)
ev += chord(0.65, 'vn_sus', (78, 81, 86), 0.9, 0.4, 0.5, 0.05) + chord(0.65, 'choir_sus', (62, 66, 69), 0.9, 0.4, 0.5, 0.05)
ev += arp(0.65, 'glass', (74, 78, 81, 86), 0.06, 0.5, 0.6, 0.6) + arp(0.7, 'glock', (86, 90, 93), 0.07, 0.4, 0.25, 0.5)
ev += chord(0.65, 'chime', (74, 81), 1.0, 0.4, 0.6)
ev += [(0.05, hit('bigdrum1', 1.1, 0.4), 0.6), (0.65, audio_music3.timp(50, 1.5), 1.2), (0.65, hit('bigdrum2', 1.0, 1.0), 1.0),
       (0.65, perc('crash2', 1.0, 1.5), 0.4), (0.6, audio_music3.k('chimes_up'), 0.4),
       (0.65, S('sparkle', 1.0, 1.0, lo=1500, hi=9000) * 0.5, 0.3)]
save('feat', tail(mix(d, *ev), d, 0.3, 1.6), lo=120, hi=9000, eq=[(4000, -3, 1.0)], out=0.7)

d = 0.8
# dice tumble while a wheel of notes slows down and stops on an open, unresolved chord
ev = [(0, S('dice', 0.5, 1.0, lo=300, hi=7000) * 0.5, 1.0), (0.05, S('dice', 0.45, 1.15, lo=300, hi=7000, start=0.1) * 0.5, 0.5)]
at = 0.0
for j, n in enumerate((74, 76, 78, 81, 78, 76, 79, 81)):
    ev += [(at, note('marimba', n, 0.1, 0.1), 1.3), (at, audio_music3.pluck(n, 0.1), 0.7)]
    at += 0.035 + 0.006 * j
ev += chord(at, 'harp', (62, 69, 76), 0.3, 1.4, 0.3) + chord(at, 'glock', (86, 93), 0.2, 0.6, 0.3)
ev += [(at, audio_music3.pluck(n, 0.3), 0.8) for n in (74, 79, 81)]
ev += [(at, S('sparkle', 0.4, 1.0, lo=1500, hi=8000) * 0.5, 0.3), (at, thump(0.15, 400, 220, 25, 18), 0.15)]
save('gamble', tail(mix(d, *ev), d, 0.2, 0.8), lo=160, hi=9000, out=0.2)

d = 1.0
# two urgent klaxon blasts, each a harsh minor second, doubled by low brass
ev = []
for j in range(2):
    at = j * 0.45
    blast = buzz(0.36, 440, 466, hi=3500, lo=250) + 0.7 * buzz(0.36, 466, 494, hi=3500, lo=250)
    ev += [(at, shape(gain(sat(blast, 2)), (0, 0.8), (0.03, 1), (0.3, 0.9), (0.36, 0)), 0.5),
           (at, S('alarm1', 0.36, 1.0, lo=400, hi=6000, out=0.06), 1.0), (at, L('buzzer', 0.36, 1.0, 250, 4000, out=0.06), 0.6)]
    ev += chord(at, 'tbn_stac', (57, 58), 0.3, 0.8, 0.1)
save('alarm', tail(mix(d, *ev), d, 0.15, 0.7), lo=150, hi=7000, squeeze=6, out=0.2)

# ------------------------------------------------------------------ music
for name, x in audio_music3.stingers().items():
    save(name, x, hi=5000 if name.endswith('lose') else 0, out=0.8 if len(x) > n_(2) else 0.45)

for track in audio_music3.TRACKS:
    for i, s in enumerate(audio_music3.build(track, MUSIC)):
        bank[f'{track}_music{i}'] = s
audio_dsp.rng = _rng


# ------------------------------------------------------------------ output and checks
def check():
    bad = []
    want = {f if n == 1 else f'{f}{i}' for f, (n, _, _) in SPEC.items() for i in range(n)}
    want |= {f'{t}_music{i}' for t in audio_music3.TRACKS for i in range(3)}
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
    for track in audio_music3.TRACKS:
        stems = [bank[f'{track}_music{i}'] for i in range(3)]
        if len({len(s) for s in stems}) != 1: bad.append(f'{track}: stems differ in length')
        for i, s in enumerate(stems):
            if peak(s) > 0.89: bad.append(f'{track}_music{i}: peak above 0.89')
            # the loop point is a downbeat, so compare its step with the other downbeats
            bar = len(s) // audio_music3.BARS
            seam = abs(s[0] - s[-1])
            others = max(abs(s[j * bar] - s[j * bar - 1]) for j in range(1, audio_music3.BARS))
            if seam > max(others, np.percentile(np.abs(np.diff(s)), 99)): bad.append(f'{track}_music{i}: seam jump {seam:.4f}')
        if peak(0.6 * sum(stems)) >= 1.0: bad.append(f'{track}: sum clips at in-game gain')
    return bad


def write_bank(path):
    """Write the effects and stingers in the 'BBAS' layout of App/Resources/audio.bin."""
    sounds = {k: v for k, v in bank.items() if not is_stem(k)}
    out = bytearray(b'BBAS' + struct.pack('<II', SR, len(sounds)))
    for name, x in sounds.items():
        nb, data = name.encode(), pcm(x)
        out += struct.pack('<I', len(nb)) + nb + b'\0' * (-len(nb) % 4)
        out += struct.pack('<I', len(x)) + data + b'\0' * (-len(data) % 4)
    with open(path, 'wb') as fh: fh.write(out)


CUES = {
    'frost': [(2.0, 'roll', 0.5), (6.8, 'roll', 0.5), (12.0, 'roar_plowman', 0.7), (16.2, 'avalanche', 0.55)],
    'city': [(2.0, 'flare', 0.5), (7.0, 'alarm', 0.45), (10.4, 'flare', 0.45), (12.0, 'blackout', 0.6),
             (14.0, 'enrage', 0.55), (16.8, 'stagger', 0.55)],
    'dam': [(2.0, 'vent', 0.5), (6.8, 'blastdoor', 0.5), (12.0, 'roar_warden', 0.7), (16.0, 'vent', 0.45),
            (17.0, 'enrage', 0.55)],
    'boss': [(1.5, 'alarm', 0.45), (6.5, 'stagger', 0.55), (11.5, 'roar_patientzero', 0.7), (15.5, 'hatch', 0.45),
             (16.8, 'enrage', 0.55)],
}


def demo(track, base):
    """20 seconds of play at in-game balance: stems fade in while the fight grows."""
    d = 20.0
    g = np.random.default_rng(len(track) + 3)
    sounds = {**base, **bank}
    start = n_(audio_music3.BEAT * 4 * (20 if track == 'boss' else 4))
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
        fam = 'rifle' if at < 6 else g.choice(['rifle', 'mini', 'disc', 'seeker'], p=[.4, .25, .2, .15])
        play(at, fam, {'rifle': 0.22, 'mini': 0.16, 'disc': 0.3, 'seeker': 0.3}[fam] - 0.06 * crowd)
        if fam == 'disc' and g.random() < 0.6: play(at + 0.2, 'ricochet', 0.3, 0.1)
        if g.random() < 0.5: play(at + 0.05, 'hit', 0.18, 0.15)
        if g.random() < 0.15: play(at + 0.08, 'kill', 0.3, 0.15)
        at += g.uniform(0.25, 0.45) if at < 6 else g.uniform(0.09, 0.2)
    for j in range(10): play(8.0 + j * 0.2, 'flamer', 0.3, 0.04)
    for j in range(4): play(13.5 + j * 0.7, 'drone', 0.3)
    for at, fam, vol in [(3.2, 'leap', 0.45), (4.4, 'mine', 0.4), (5.4, 'burrow', 0.45), (7.8, 'corrode', 0.35),
                         (9.2, 'boom', 0.22), (9.8, 'hatch', 0.45), (10.8, 'mend', 0.4), (15.0, 'repair', 0.45),
                         (15.8, 'boom', 0.22), (18.2, 'leap', 0.4)]:
        play(at, fam, vol, 0.03)
    for at, fam, vol in CUES[track]: play(at, fam, vol, 0)
    return fade(np.tanh(1.5 * (x + mix(d, *ev))), 1.2, 0.05)


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'build', 'audio_pack3')
    problems = check()
    if problems: sys.exit('\n'.join(problems))
    for sub in ('wav', 'm4a', 'demo'): os.makedirs(os.path.join(out, sub), exist_ok=True)
    write_bank(os.path.join(out, 'audio_pack3.bin'))
    for name, x in bank.items():
        write_wav(os.path.join(out, 'wav', name + '.wav'), x)
        if is_stem(name): write_stem(name, os.path.join(out, 'm4a', name + '.m4a'))
    shipped = os.path.join(ROOT, 'App', 'Resources', 'audio.bin')
    base = read_bank(shipped) if os.path.exists(shipped) else {}
    for track in audio_music3.TRACKS:
        write_wav(os.path.join(out, 'demo', f'{track}_demo.wav'), demo(track, base))
    for name, x in bank.items():
        print(f'{name:17} {len(x) / SR:5.2f}s peak {peak(x):.2f} loudness {loudness(x):.3f} (target {target(name):.3f})')
