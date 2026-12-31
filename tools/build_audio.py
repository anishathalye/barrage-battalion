#!/usr/bin/env python3
"""Builds every sound effect and music stem from the CC0 samples in assets/audio.

Requires numpy and ffmpeg. Sources are credited in assets/audio/CREDITS.md, CREDITS2.md and CREDITS3.md.

Writes App/Resources/audio.bin: 'BBAS', u32 rate, u32 count, then per sound
u32 name length, name (padded to 4), u32 sample count, int16 samples (padded to 4).
The region music from audio_pack.py and audio_pack3.py goes to App/Resources/<track>_music<n>.m4a.
Run with any Python that has numpy. Pass --wav DIR to also dump individual WAV files for auditioning.
"""
import os, re, sys, struct, wave
import numpy as np
from audio_dsp import (ROOT, SR, SAMPLES, USED, n_, T, noise, raw, rate, glide, filt, fade, cut, decay, gain,
                       sat, body, comp, mix, sfx, thump, room, verb, master, loudness, peak, note, perc, swell)
import audio_music
import audio_pack
import audio_pack3

# Active RMS above 150 Hz. Existing sounds keep the loudness of the earlier
# synthesized bank (averaged per variant family); new sounds sit beside their peers.
LEVEL = {
    'rifle': 0.303, 'mini': 0.289, 'rocket': 0.151, 'boom': 0.265, 'bigboom': 0.197, 'hit': 0.104,
    'kill': 0.197, 'clang': 0.106, 'thud': 0.164, 'drum': 0.323, 'tires': 0.156, 'crash': 0.434,
    'tick': 0.163, 'flip': 0.224, 'gate': 0.224, 'badgate': 0.212, 'pop': 0.162, 'powerup': 0.172,
    'dodge': 0.191, 'hurt': 0.164, 'roar': 0.200, 'groan': 0.234, 'warn': 0.314, 'slam': 0.191,
    'step': 0.08,  # old value 0.046; that sound was nearly all sub-bass
    'win': 0.164, 'lose': 0.182, 'click': 0.165, 'start': 0.188,
    'attach': 0.17, 'perk': 0.17, 'reinforce': 0.18, 'sacrifice': 0.18, 'shatter': 0.15,
    'detonate': 0.24, 'zap': 0.13, 'cannon': 0.26, 'whistle': 0.14, 'clear': 0.18,
}
MUSIC = (0.073, 0.097, 0.093)
bank = {}


def family(name): return re.sub(r'\d+$', '', name)


def save(name, x, lo=120, hi=0, drive=0.0, squeeze=0.0, k=0.0, hold=0.0, out=None, eq=(), clip=3.0):
    """Filter, compress, shape the decay and master one effect into the bank.

    squeeze is the compressor threshold in dB below the peak (0 = off); k is a decay
    rate applied after compression so percussive sounds keep a clean tail."""
    x = filt(np.asarray(x, float), lo, hi, eq=eq)
    if squeeze: x = comp(x, -squeeze, 3.5, 0.05)
    if drive: x = sat(x, drive)
    if k: x = decay(x, k, hold)
    d = len(x) / SR
    x = fade(x, out if out is not None else min(0.25, d * 0.2), 0.0008)
    y = master(x, LEVEL[family(name)], clip=clip)
    bank[name] = fade(y, min(0.01, d * 0.1), 0)


def heavy(name, d, r=1.0, amt=0.4, hi=0, k=0.0, start=0.0):
    """A bass-heavy recording with its weight moved up into the phone band."""
    x = body(rate(raw(name if '/' in name else 'sfx/' + name), r), amt)
    x = cut(filt(x, 130, hi), d, start)
    return gain(decay(x, k) if k else x)


def fx(name, d=None, **kw):
    """An effect sample leveled to match orchestral notes."""
    return sfx(name, d, **kw) * 0.5


def score(d, events, amt=0.25, dec=1.3):
    """events: (time, signal, gain). Returns a fixed-length mix with reverb."""
    x = verb(mix(d, *events), amt, dec)[:n_(d)]
    return fade(x, min(0.6, d * 0.3), 0.002)


def chord(t, inst, notes, d, g=1.0, rel=0.2, att=0.0):
    return [(t, note(inst, n, d, rel, att), g) for n in notes]


def arp(t, inst, notes, step, d=0.4, g=1.0, rel=0.3):
    return [(t + i * step, note(inst, n, d, rel), g) for i, n in enumerate(notes)]


def line(t, inst, seq, g=1.0, rel=0.12):
    """seq: (midi or None, seconds)."""
    ev = []
    for n, d in seq:
        if n is not None: ev.append((t, note(inst, n, d * 0.92, rel), g))
        t += d
    return ev


def hit(name, r=1.0, d=None): return body(perc(name, r, d), 0.4)


TIMP_D = 1.21  # timpani1 rings near 121 Hz; this tunes it to D3


# ------------------------------------------------------------------ weapons
SOFT = [(3500, -3, 0.8)]  # tame the harsh band on sounds that repeat constantly
PRESENCE = [(300, -3, 0.7), (1100, 3, 0.9)]


def gunshot(s, d, r, hi, dec, tail, f0, th):
    """A recorded shot extended by a short reflection of itself."""
    x = filt(rate(raw('sfx/' + s), r), 140, hi, eq=[(260, 3, 0.6), (3500, -3, 0.7)])
    x = gain(cut(x, 0.08, out=0.04))
    return mix(d, (0, x), (0, gain(room(x, dec)[:n_(d)]), tail), (0, thump(0.1, f0, 190, 35, 30), th))


for i, (s, r) in enumerate([('ak0', 1.0), ('ak1', 0.96), ('ak2', 1.04), ('ar0', 1.0), ('ar1', 0.95)]):
    x = gunshot(s, 0.2, r, 7000, 0.3, 0.7, 360 + 10 * i, 0.35)
    save(f'rifle{i}', x, lo=140, hi=7500, squeeze=16, drive=2.0, k=20, hold=0.01, clip=4, out=0.06)
for i, (s, r) in enumerate([('m45_0', 1.05), ('m45_1', 1.0), ('m45_2', 1.1), ('ppsh0', 1.0)]):
    x = gunshot(s, 0.1, r, 5000 if s == 'ppsh0' else 5500, 0.2, 0.8, 340 + 15 * i, 0.3)
    save(f'mini{i}', x, lo=160, hi=6500, squeeze=16, drive=2.0, k=30, hold=0.008, clip=4, out=0.03)

d = 0.65
x = mix(d, (0, heavy('sfx2/rush', d, 1.0, 0.4)), (0, heavy('bang2', 0.3, 1.3, 0.3, k=12), 0.6),
        (0.02, sfx('air', d, 0.6, lo=500, hi=4500, k=4), 0.3),
        (0, thump(0.2, 300, 170, 15, 14), 0.3))
save('rocket', x, lo=130, hi=7000, squeeze=8, k=3, hold=0.1, out=0.2)

for i, (c, g) in enumerate([('cannon1', 'shotgun0'), ('cannon2', 'shotgun1'), ('cannon4', 'shotgun0')]):
    d = 1.1
    crack = gain(filt(rate(raw('sfx/' + g), 0.75 + 0.04 * i), 150, 6000)[:n_(0.3)])
    x = mix(d, (0, fade(crack, 0.15), 1.0), (0, heavy(c, d, 0.85, 0.4)),
            (0, heavy('sea_cannon', d, 1.0 + 0.06 * i, 1.0, hi=3000), 0.4),
            (0, thump(0.35, 300, 160, 14, 9), 0.35))
    eq = [(300, -4, 0.7), (1500, 5, 1.0)] if c == 'cannon2' else [(300, -2, 0.7)]
    save(f'cannon{i}', verb(x, 0.15, 0.8)[:n_(d)], lo=120, hi=7000, squeeze=14, drive=1.8, k=3.5, hold=0.08, eq=eq, out=0.35)

# ------------------------------------------------------------------ explosions
for i, (b, r) in enumerate([('bang1', 0.9), ('bang4', 0.88), ('bang7', 0.92), ('bang9', 0.86)]):
    d = 0.85
    x = mix(d, (0, heavy(b, d, r, 0.3)), (0, heavy('sfx2/blast1', d, 1.0 + 0.05 * i, 0.4), 0.6),
            (0, thump(0.3, 280, 160, 12, 10), 0.25))
    save(f'boom{i}', x, lo=130, hi=5500, squeeze=12, drive=1.8, k=4.5, hold=0.1, eq=PRESENCE + SOFT, out=0.3)

d = 2.8
x = mix(d, (0, heavy('chunky', d, 1.0, 0.4)), (0, heavy('sfx2/blast2', 2.2, 0.7, 0.6), 0.5),
        (0, heavy('bang1', 1.0, 0.8, 0.3), 0.8), (0.15, sfx('rubble', 1.2, 0.8, lo=250, hi=5000), 0.2),
        (0, thump(0.6, 260, 160, 8, 5), 0.3))
save('bigboom', verb(x, 0.2, 1.4)[:n_(d)], lo=120, hi=7000, squeeze=8, drive=1.5, k=1.6, hold=0.25, eq=PRESENCE, out=0.8)

for i, (f, e, b) in enumerate([('fire1', 'spark', 'bang2'), ('fire3', 'lightning', 'bang4'), ('fire1', 'sfx2/ehit', 'bang9')]):
    d = 1.3
    x = mix(d, (0, heavy(b, 1.0, 0.9, 0.3, k=3), 0.8), (0, heavy(f, d, 1.0 + 0.08 * i, 0.4)),
            (0, sfx(e, d, 1.0, lo=400, hi=7000, k=2), 0.6),
            (0.01, sfx('taser', 0.5, 0.5 + 0.05 * i, lo=600, hi=6000, k=6), 0.25),
            (0, thump(0.3, 300, 160, 12, 9), 0.25))
    save(f'detonate{i}', x, lo=130, hi=8000, squeeze=12, drive=1.6, k=2.8, hold=0.12, eq=PRESENCE, out=0.4)

for i, (s, st, r) in enumerate([('zap', 0, 0.6), ('zap2', 0, 0.6), ('taser', 0.1, 0.5), ('spark', 0.3, 0.9)]):
    d = 0.18
    t = T(d)
    buzz = np.sign(np.sin(2 * np.pi * np.cumsum((900 + 80 * i) * np.exp(-t * 12) + 240) / SR))
    buzz = gain(filt(buzz * (0.6 + 0.4 * np.sin(2 * np.pi * (60 + 8 * i) * t)), 300, 3000))
    x = mix(d, (0, sfx(s, d, r, lo=400, hi=5000, start=st), 0.8),
            (0, sfx('spark', d, 1.0 + 0.1 * i, lo=300, hi=5000, start=0.08 * i), 0.8), (0, buzz, 0.4))
    save(f'zap{i}', x, lo=250, hi=5500, squeeze=14, drive=1.5, k=14, hold=0.02, eq=SOFT, clip=4, out=0.05)

# incoming mortar: a falling, breathy whistle over recorded rushing air
# (the source library has no recorded mortar whistle)
d = 1.4
t = T(d)
u = t / d
f = 2200 * (750 / 2200) ** (u ** 1.2) * (1 + 0.005 * np.sin(2 * np.pi * 8 * t))
ph = 2 * np.pi * np.cumsum(f) / SR
flutter = filt(noise(d), hi=30)
flutter /= peak(flutter)
breath = filt(noise(d), hi=90)
breath /= peak(breath)
tone = (np.sin(ph) + 0.15 * np.sin(2 * ph)) * (0.85 + 0.15 * flutter) + 0.8 * breath * np.sin(ph)
air = raw('sfx/air')[:n_(1.6)]
rush = gain(filt(glide(np.concatenate([air, air[::-1]]), 0.8, 0.35, d), 400, 4500))
approach = (0.3 + 0.7 * u ** 1.5) * np.minimum(1, t / 0.2)
save('whistle', (gain(tone) + 0.5 * rush) * approach, lo=300, hi=6000, out=0.06)

# ------------------------------------------------------------------ impacts
for i, s in enumerate(['punch2', 'punch4', 'punch5', 'meat']):
    d = 0.12
    x = mix(d, (0, heavy(s, d, 1.15, 0.5, hi=4000)), (0, thump(0.08, 340, 190, 40, 40), 0.25))
    save(f'hit{i}', x, lo=160, hi=4500, squeeze=8, k=24, hold=0.005, eq=PRESENCE + SOFT, out=0.04)
for i, (p, sp, y) in enumerate([('punch1', 'splat3', 'yell8'), ('punch3', 'splat2', 'yell9'), ('punch5', 'splat3', 'yell7'), ('meat', 'splat2', 'yell10')]):
    d = 0.25
    x = mix(d, (0, heavy(p, d, 1.0, 0.4, k=10)), (0, sfx(sp, d, 0.95 + 0.05 * i, lo=250, hi=3500, start=0.02, k=12), 0.5),
            (0.01, sfx(y, d, 1.0, lo=200, hi=3000, out=0.12), 0.35))
    save(f'kill{i}', x, lo=150, hi=4500, squeeze=14, drive=1.5, k=10, hold=0.03, eq=SOFT, out=0.08)
for i, (s, r) in enumerate([('metal4', 1.15), ('metal3', 1.1), ('metal1', 1.1), ('metal_hit', 1.0)]):
    d = 0.18
    save(f'clang{i}', sfx(s, d, r, lo=350, hi=5000), lo=300, hi=5500, k=18, eq=SOFT, out=0.06)
save('thud', mix(0.13, (0, heavy('thud', 0.13, 0.8, 0.4)), (0, thump(0.1, 300, 180, 35, 30), 0.5)),
     lo=150, hi=2000, squeeze=12, k=22, hold=0.01)

d = 0.8
x = mix(d, (0, heavy('metal_slam', 0.6, 0.9, 0.4)), (0, heavy('metal5', 0.7, 0.85, 0.3), 0.8),
        (0.03, sfx('metal_fall', 0.7, 0.9, lo=250, hi=6000), 0.6), (0.12, sfx('metal7', 0.6, 1.0, lo=250), 0.4),
        (0, thump(0.25, 280, 160, 15, 10), 0.35))
save('drum', x, lo=130, hi=7000, squeeze=16, drive=2.0, k=4, hold=0.12, clip=4)
d = 0.6
x = mix(d, *[(j * 0.08, heavy(s, 0.3, 0.95 - j * 0.06, 0.4, k=10), 1 - j * 0.12) for j, s in enumerate(['thud', 'thud3', 'thud2', 'boot'])],
        (0, sfx('air', 0.5, 0.6, lo=800, hi=5000, k=7), 0.25), (0, thump(0.25, 300, 170, 18, 14), 0.4))
save('tires', x, lo=140, hi=6000, squeeze=12, k=3, hold=0.15)
d = 0.8
x = mix(d, (0, heavy('crash', 0.7, 0.85, 0.4)), (0, heavy('sea_hit', d, 1.0, 0.5), 0.9),
        (0, heavy('slam', 0.5, 0.9, 0.4), 0.8), (0.02, sfx('metal_fall', 0.7, 0.8, lo=250, hi=6000), 0.6),
        (0, heavy('bang7', d, 0.85, 0.4), 0.7))
save('crash', x, lo=150, hi=6500, squeeze=22, drive=4.0, k=3, hold=0.2, clip=6)

for i, (a, b, r) in enumerate([('glass', 'ice', 0.9), ('ice2', 'glass2', 0.85), ('glass', 'glass3', 0.78)]):
    d = 0.7
    x = mix(d, (0, sfx(a, d, r, lo=300, hi=9000, start=0.0 if i < 2 else 0.05)), (0, sfx(b, d, 0.7, lo=300, hi=8000), 0.6),
            (0, heavy('rubble', 0.4, 1.1, 0.2, k=8), 0.5))
    save(f'shatter{i}', x, lo=250, hi=9000, squeeze=14, k=4.5, hold=0.05, eq=[(6000, -3, 0.8)], out=0.25)

# ------------------------------------------------------------------ rewards and UI
save('tick', decay(note('marimba', 81, 0.08, 0.05), 25), lo=200, out=0.04)  # A5, 880 Hz
save('pop', sfx('pop', 0.09, 0.8, lo=250, hi=5000, k=20), lo=250, out=0.03)
save('click', sfx('click', 0.07, 1.0, lo=300, hi=6000), lo=300, squeeze=14, drive=1.5, k=25, hold=0.01, clip=4, out=0.02)

save('flip', score(1.1, arp(0, 'glock', (81, 86, 90, 93), 0.05, 0.15, 0.8, 0.25) + arp(0, 'harp', (69, 74, 78, 81), 0.05, 0.2, 1.2, 0.25)
                   + arp(0.05, 'violin_spic', (74, 78, 81), 0.06, 0.15, 0.6), 0.25, 0.8), k=3, hold=0.25, out=0.4)
save('gate', score(1.5, arp(0, 'harp', (62, 66, 69, 74, 78, 81), 0.045, 0.3, 1.0, 0.3) + arp(0.05, 'glock', (81, 86, 90, 93), 0.07, 0.2, 0.6, 0.3)
                   + chord(0.1, 'violin_sus', (74, 78, 81), 0.3, 0.45, 0.3, 0.08) + [(0.05, perc('chimes', 1.0, 0.8), 0.2)], 0.25, 1.0),
     k=3, hold=0.35, out=0.5)
d = 0.65
fall = glide(note('trombone_sus', 58, 1.0), 1.0, 0.6, d)
fall2 = glide(note('trombone_sus', 64, 1.0), 1.0, 0.6, d)
x = mix(d, (0, fall + fall2), (0, note('trombone_stac', 52, 0.3, 0.2), 1.0), (0, fx('buzz', d, r=0.7, lo=200, hi=2500, k=5), 0.5))
save('badgate', x, lo=150, hi=4000, k=4, hold=0.08, out=0.2)

save('powerup', score(1.6, [(0, fx('cock', 0.4, lo=300, hi=8000), 1.2)]
                      + arp(0.1, 'trumpet_stac', (62, 69, 74), 0.08, 0.15, 1.0, 0.15)
                      + chord(0.34, 'trumpet_sus', (74, 78), 0.4, 0.8, 0.3) + chord(0.34, 'horn_sus', (57, 62), 0.4, 0.8, 0.3)
                      + arp(0.38, 'glock', (86, 90, 93), 0.06, 0.3, 0.5) + [(0.34, hit('timpani1', TIMP_D, 0.8), 0.8)], 0.25, 1.1),
     k=2.5, hold=0.6, out=0.5)
save('dodge', mix(0.45, (0, fx('swosh', 0.45, r=1.2, lo=300, hi=6000), 1.0), (0, fx('air', 0.4, r=0.6, lo=800, hi=5000, k=6), 0.4),
                  (0.06, note('glock', 86, 0.1, 0.25), 0.5), (0.13, note('glock', 93, 0.1, 0.22), 0.5)), lo=200, out=0.12)
save('hurt', mix(0.24, (0, sfx('sfx2/grunt', 0.24, 1.0, lo=200, hi=5000, out=0.08)), (0, heavy('punch1', 0.15, 1.0, 0.4, k=18), 0.6)), lo=160, hi=5000)

save('attach', score(0.6, [(0, fx('clip', 0.25, r=0.9, lo=250, hi=8000), 1.0), (0.08, fx('cock', 0.4, r=1.05, lo=250, hi=8000), 1.2),
                           (0.28, heavy('metal3', 0.2, 0.8, 0.3, k=15) * 0.5, 0.7)] + arp(0.3, 'marimba', (74, 81), 0.06, 0.1, 0.6, 0.15), 0.12, 0.5),
     lo=150, out=0.15)
save('perk', score(1.2, arp(0, 'harp', (62, 69, 74, 78), 0.06, 0.3, 1.0) + arp(0.12, 'glock', (86, 90, 93, 98), 0.06, 0.25, 0.6)
                   + chord(0.15, 'viola_sus', (62, 66, 69), 0.35, 0.5, 0.35, 0.1) + [(0.1, perc('chimes', 1.1, 0.7), 0.2)], 0.28, 1.1),
     k=2.5, hold=0.45, out=0.4)
d = 1.8
rise = cut(raw('sfx/dark'), 0.3)[::-1]
x = score(d, [(0, gain(fade(rise, 0.02, 0.2), 0.1), 0.8), (0.28, heavy('drain', 1.5, 0.9, 0.4, k=1.5) * 0.5, 0.8),
              (0.28, fx('splat3', 0.4, r=0.7, lo=200, hi=3000, k=6), 0.5), (0.28, hit('gong', 0.8, 1.5), 0.8),
              (0.28, hit('taiko1', 0.85, 0.9), 1.2)]
          + chord(0.28, 'trombone_sus', (50, 56, 57), 0.8, 0.8, 0.5) + chord(0.2, 'cello_sus', (44, 50), 0.9, 0.8, 0.5, 0.1)
          + chord(0.3, 'violin_sus', (74, 75), 0.6, 0.25, 0.6, 0.2), 0.35, 1.6)
save('sacrifice', x, lo=130, hi=6000, out=0.6)

# ------------------------------------------------------------------ boss and zombies
d = 2.6
x = mix(d, (0, heavy('roar', 2.3, 1.2, 1.0, start=0.1)), (0.0, heavy('growl', 1.8, 0.7, 0.0, hi=4000), 0.7),
        (0, heavy('growl2', 1.3, 0.75, 0.4), 0.6), (0.05, heavy('sfx2/engine', 2.0, 0.8, 0.4, hi=4000), 0.4))
x = x * np.minimum(1, T(d) / 0.1)
save('roar', verb(x, 0.25, 1.4)[:n_(d)], lo=130, hi=6000, squeeze=10, drive=1.5, k=1.2, hold=0.9, eq=PRESENCE, out=0.7)
for i, (z, d, r) in enumerate([(4, 0.74, 0.95), (12, 0.7, 0.92), (20, 0.85, 0.95), (21, 0.85, 0.9), (23, 0.75, 0.95)]):
    save(f'groan{i}', heavy(f'zombie{z}', d, r, 0.3, hi=5000), lo=140, hi=5000, squeeze=14, drive=1.4, out=0.2)

# three warning blasts on a recorded buzzer doubled by brass
pulse = mix(0.17, (0, fx('buzz', 0.17, r=1.3, lo=300, hi=4000, out=0.03)),
            (0, note('trumpet_stac', 81, 0.13, 0.04), 1.0), (0, note('trumpet_stac', 75, 0.13, 0.04), 0.8))
save('warn', mix(0.7, *[(j * 0.22, pulse) for j in range(3)]), lo=250, hi=5000, squeeze=16, drive=2.5, clip=4, out=0.05)

d = 2.2
x = mix(d, (0, heavy('stomp', 0.8, 0.8, 0.8)), (0, heavy('slam', 0.6, 0.8, 0.5), 0.9), (0, heavy('sfx2/hatchshut', 1.2, 0.7, 0.5), 0.6),
        (0, heavy('chunky', d, 0.9, 0.5, hi=3000), 0.7), (0.08, sfx('rubble2', 1.1, 0.8, lo=250, hi=5000), 0.35),
        (0, thump(0.6, 260, 160, 8, 5), 0.35))
save('slam', verb(x, 0.2, 1.3)[:n_(d)], lo=120, hi=6500, squeeze=10, drive=1.6, k=1.8, hold=0.2, eq=PRESENCE, out=0.7)
d = 0.42
x = mix(d, (0, heavy('stomp', d, 1.0, 0.8)), (0, heavy('metal_slam', 0.35, 0.8, 0.4), 0.6),
        (0.02, sfx('metal7', 0.3, 0.8, lo=300, hi=3000), 0.4), (0, thump(0.25, 280, 170, 15, 12), 0.3))
save('step', x, lo=140, hi=4000, k=8, hold=0.03, eq=PRESENCE, out=0.12)

# ------------------------------------------------------------------ orchestral stingers
def fanfare(t, seq, g=1.0):
    ev = []
    for n, d in seq:
        if d < 0.25: ev.append((t, note('trumpet_stac', n, d, 0.1), g))
        else: ev += [(t, note('trumpet_sus', n, d * 0.95, 0.25), g), (t, note('trumpet_stac', n, 0.2, 0.1), g * 0.5)]
        t += d
    return ev


def roll(t, d, g=0.6):
    x = cut(perc('snare_roll'), d, 0.3, 0.03)
    return (t, x * np.linspace(0.3, 1, len(x)), g)


def timp_roll(t, d, g=0.8):
    x = cut(hit('timpani_roll'), d, 0.3, 0.05)
    return (t, x * np.linspace(0.3, 1, len(x)), g)


ev = fanfare(0, [(69, 0.14), (69, 0.14), (69, 0.14), (74, 0.45), (72, 0.2), (74, 0.2), (78, 1.3)])
ev += fanfare(0.42, [(66, 0.45), (67, 0.2), (70, 0.2), (74, 1.3)], 0.7)
ev += chord(0.42, 'trombone_sus', (50, 57, 62), 0.4, 0.6) + chord(0.87, 'trombone_stac', (48, 55, 60), 0.2, 0.7) + chord(1.07, 'trombone_stac', (46, 53, 58), 0.2, 0.7)
ev += chord(1.27, 'trombone_sus', (50, 57, 62), 1.25, 0.7, 0.4) + chord(1.27, 'horn_sus', (54, 57, 62), 1.25, 0.6, 0.4)
ev += chord(1.27, 'violin_sus', (74, 78, 81, 86), 1.25, 0.4, 0.4, 0.05) + chord(1.27, 'cello_sus', (50,), 1.25, 0.7, 0.4)
ev += [(0.42, hit('timpani1', TIMP_D), 1.0), timp_roll(0.8, 0.47), (1.27, hit('timpani1', TIMP_D), 1.2), (1.27, hit('bassdrum', 1.0, 1.2), 0.8),
       (1.27, perc('cymbal', 1.0, 2.2), 0.5)] + arp(1.3, 'glock', (86, 90, 93, 98), 0.07, 0.5, 0.4)
save('win', score(3.7, ev, 0.3, 1.8), out=0.9)

ev = line(0, 'trombone_sus', [(65, 0.4), (64, 0.4), (63, 0.4), (62, 1.2)], 1.0, 0.4)
ev += line(0, 'horn_sus', [(62, 0.4), (61, 0.4), (60, 0.4), (57, 1.2)], 0.8, 0.4)
ev += chord(1.2, 'cello_sus', (50, 57), 1.2, 0.9, 0.5, 0.1) + chord(1.2, 'viola_sus', (62, 65), 1.2, 0.6, 0.5, 0.15)
ev += [(1.2, hit('timpani1', TIMP_D), 1.0), (1.2, hit('gong', 1.0, 2.0), 0.5), (0, hit('taiko1', 0.9), 0.6)]
save('lose', score(3.3, ev, 0.3, 1.8), hi=5000, out=0.9)

ev = [roll(0, 0.32, 0.5)] + fanfare(0, [(62, 0.16), (62, 0.16), (69, 0.6)]) + fanfare(0.32, [(74, 0.6)], 0.7)
ev += chord(0.32, 'trombone_sus', (50, 57, 62), 0.6, 0.7, 0.3) + chord(0.32, 'cello_spic', (50, 57), 0.4, 0.8)
ev += [(0.32, hit('taiko1'), 1.2), (0.32, hit('timpani1', TIMP_D, 1.0), 0.8), (0.32, perc('snare1'), 0.6)]
save('start', score(1.5, ev, 0.28, 1.3), out=0.5)

ev = fanfare(0, [(69, 0.12), (74, 0.12), (76, 0.12), (78, 0.6)]) + fanfare(0.36, [(74, 0.6)], 0.7)
ev += chord(0.36, 'horn_sus', (54, 57, 62), 0.6, 0.7, 0.3) + chord(0.36, 'trombone_stac', (50, 57), 0.4, 0.8)
ev += arp(0.36, 'glock', (86, 90, 93), 0.06, 0.4, 0.5) + [(0.36, hit('timpani1', TIMP_D, 1.0), 1.0), (0.36, perc('cymbal_short', 1.0, 1.0), 0.4),
                                                        (0, perc('snare2'), 0.5), (0.24, perc('snare1'), 0.5)]
save('clear', score(1.5, ev, 0.28, 1.3), out=0.45)

# heroic call: rising fourths and fifths over a snare roll
ev = [roll(0, 0.5, 0.6), (0, swell(0.5), 0.3)] + fanfare(0.1, [(62, 0.2), (69, 0.2), (74, 0.45), (73, 0.15), (74, 0.15), (81, 0.8)])
ev += line(0.5, 'horn_sus', [(57, 0.45), (57, 0.3), (62, 0.8)], 0.9, 0.3)
ev += chord(0.5, 'trombone_sus', (46, 53, 58), 0.7, 0.7) + chord(1.25, 'trombone_sus', (50, 57, 62), 0.8, 0.8, 0.35)
ev += chord(0.5, 'cello_sus', (46,), 0.7, 0.8) + chord(1.25, 'cello_sus', (50,), 0.8, 0.8, 0.35)
ev += chord(1.25, 'violin_sus', (74, 81), 0.8, 0.5, 0.35, 0.05)
ev += [(0.5, hit('taiko1'), 1.2), (0.95, hit('taiko2'), 0.8), (1.1, hit('taiko1'), 0.9), (1.25, hit('timpani1', TIMP_D), 1.2),
       (1.25, hit('bassdrum', 1.0, 1.0), 0.8), (1.25, perc('cymbal', 1.0, 1.4), 0.45)]
save('reinforce', score(2.7, ev, 0.3, 1.6), out=0.6)

# ------------------------------------------------------------------ music
for i, s in enumerate(audio_music.build(MUSIC)):
    bank[f'music{i}'] = s


# ------------------------------------------------------------------ output and checks
def check():
    bad = []
    for name, x in bank.items():
        if not np.isfinite(x).all(): bad.append(f'{name}: NaN')
        if peak(x) >= 0.99: bad.append(f'{name}: clips')
        tgt = MUSIC[int(name[-1])] if name.startswith('music') else LEVEL[family(name)]
        err = 20 * np.log10(loudness(x) / tgt)
        if abs(err) > 1.5: bad.append(f'{name}: {err:+.1f} dB off target')
    stems = [bank[f'music{i}'] for i in range(3)]
    if len({len(s) for s in stems}) != 1: bad.append('music stems differ in length')
    for i, s in enumerate(stems):
        # the loop point is a downbeat, so compare its step with the other downbeats
        bar = len(s) // audio_music.BARS
        seam = abs(s[0] - s[-1])
        others = max(abs(s[j * bar] - s[j * bar - 1]) for j in range(1, audio_music.BARS))
        if seam > max(others, np.percentile(np.abs(np.diff(s)), 99)): bad.append(f'music{i}: seam jump {seam:.4f}')
    if peak(0.6 * sum(stems)) >= 1.0: bad.append('music sum clips at in-game gain')
    if sum(2 * len(x) for x in bank.values()) > 12e6: bad.append('audio bank exceeds 12 MB')
    unused = sorted(set(SAMPLES) - USED)
    if unused: print('unused samples:', ' '.join(unused))
    return bad


shipped = {**bank, **{k: v for k, v in audio_pack.bank.items() if not audio_pack.is_stem(k)},
           **{k: v for k, v in audio_pack3.bank.items() if not audio_pack3.is_stem(k)}}
out = bytearray(b'BBAS' + struct.pack('<II', SR, len(shipped)))
for name, x in shipped.items():
    nb = name.encode()
    out += struct.pack('<I', len(nb)) + nb + b'\0' * (-len(nb) % 4)
    pcm = np.round(np.clip(x, -1, 1) * 32767).astype('<i2').tobytes()
    out += struct.pack('<I', len(x)) + pcm + b'\0' * (-len(pcm) % 4)
problems = check() + audio_pack.check() + audio_pack3.check()
if problems:
    sys.exit('\n'.join(problems))
with open(os.path.join(ROOT, 'App', 'Resources', 'audio.bin'), 'wb') as fh:
    fh.write(out)
for name in audio_pack.bank:
    if audio_pack.is_stem(name): audio_pack.write_stem(name, os.path.join(ROOT, 'App', 'Resources', name + '.m4a'))
for name in audio_pack3.bank:
    if audio_pack3.is_stem(name): audio_pack3.write_stem(name, os.path.join(ROOT, 'App', 'Resources', name + '.m4a'))
if '--wav' in sys.argv:
    dd = sys.argv[sys.argv.index('--wav') + 1]
    os.makedirs(dd, exist_ok=True)
    for name, x in {**bank, **audio_pack.bank, **audio_pack3.bank}.items():
        with wave.open(os.path.join(dd, name + '.wav'), 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes(np.round(np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
print(len(shipped), 'sounds', len(out) // 1024, 'KB')
for name, x in bank.items():
    tgt = MUSIC[int(name[-1])] if name.startswith('music') else LEVEL[family(name)]
    print(f'{name:10} {len(x) / SR:5.2f}s peak {peak(x):.2f} loudness {loudness(x):.3f} (target {tgt:.3f})')
