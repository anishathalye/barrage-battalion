#!/usr/bin/env python3
"""Synthesizes every sound effect and music stem. Requires numpy.

Writes App/Resources/audio.bin: 'BBAS', u32 rate, u32 count, then per sound
u32 name length, name (padded to 4), u32 sample count, int16 samples (padded to 4).
Pass --wav DIR to also dump individual WAV files for auditioning.
"""
import os, sys, struct, wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 24000
rng = np.random.default_rng(7)
bank = {}


def T(d): return np.arange(int(d * SR)) / SR
def noise(d): return rng.uniform(-1, 1, int(d * SR))
def env(d, a=0.002, k=10.0):
    t = T(d)
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t * k)
def adsr(d, a=0.01, r=0.05):
    t = T(d)
    return np.clip(np.minimum(t / a, (d - t) / r), 0, 1)


def filt(x, lo=0, hi=SR / 2, tilt=0.0):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR) + 1e-3
    g = np.ones_like(f)
    if lo: g *= 1 / (1 + (lo / f) ** 4)
    if hi < SR / 2: g *= 1 / (1 + (f / hi) ** 4)
    if tilt: g *= (f / 500) ** tilt
    return np.fft.irfft(X * g, len(x))


def sweep(d, f0, f1, k=8.0, shape='sin'):
    t = T(d)
    f = f1 + (f0 - f1) * np.exp(-t * k)
    ph = 2 * np.pi * np.cumsum(f) / SR
    if shape == 'sin': return np.sin(ph)
    if shape == 'saw': return 2 * ((ph / (2 * np.pi)) % 1) - 1
    return np.sign(np.sin(ph))


def tone(d, f, shape='sin', det=0.0):
    t = T(d)
    if shape == 'sin': return np.sin(2 * np.pi * f * t)
    if shape == 'tri': return 2 * np.abs(2 * ((f * t) % 1) - 1) - 1
    out = np.zeros_like(t)
    for dd in ((-det, 0, det) if det else (0,)):
        ph = (f * (1 + dd) * t + rng.uniform()) % 1
        out += (2 * ph - 1) if shape == 'saw' else np.where(ph < 0.5, 1.0, -1.0)
    return out / (3 if det else 1)


def mix(d, *parts):
    out = np.zeros(int(d * SR))
    for at, p in parts:
        i = int(at * SR)
        n = min(len(p), len(out) - i)
        if n > 0: out[i:i + n] += p[:n]
    return out


def verb(x, amt=0.2, dec=0.4):
    n = int(dec * SR)
    ir = rng.uniform(-1, 1, n) * np.exp(-np.arange(n) / SR * 6 / dec)
    ir = filt(ir, 200, 4000)
    ir /= np.sqrt((ir ** 2).sum())
    L = len(x) + n
    w = np.fft.irfft(np.fft.rfft(x, L) * np.fft.rfft(ir, L), L)
    return np.pad(x, (0, n)) + w * amt


def save(name, x, gain=0.9, fade=True):
    x = np.asarray(x, float)
    if fade:
        n = min(len(x), int(0.01 * SR))
        x = x.copy(); x[-n:] *= np.linspace(1, 0, n)
    pk = np.abs(x).max() or 1
    bank[name] = x / pk * gain


def midi(n): return 440 * 2 ** ((n - 69) / 12)


def bell(d, f, k=8):
    t = T(d)
    return (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * k) + 0.2 * np.sin(2 * np.pi * f * 3.01 * t) * np.exp(-t * k * 2)) * env(d, 0.003, k)


def brass(d, f, bright=2500, a=0.03):
    x = tone(d, f, 'saw', 0.006)
    t = T(d)
    dark, lit = filt(x, 80, 600), filt(x, 80, bright)
    e = np.exp(-t * 5) * 0.7 + 0.3
    return (dark * (1 - e) + lit * e) * adsr(d, a, min(0.12, d / 3))


# ------------------------------------------------------------------ weapons
for i in range(3):
    d = 0.22
    crack = filt(noise(d), 900, 7000) * env(d, 0.0005, 60)
    body = filt(noise(d), 150, 1800 + i * 300) * env(d, 0.001, 24)
    thump = sweep(d, 260 + i * 20, 70, 40) * env(d, 0.001, 30)
    save(f'rifle{i}', np.tanh(2.5 * (crack * 0.9 + body * 1.6 + thump * 0.8)), 0.8)
for i in range(2):
    d = 0.1
    crack = filt(noise(d), 1200, 6000) * env(d, 0.0005, 80)
    body = filt(noise(d), 200, 2200) * env(d, 0.001, 45)
    thump = sweep(d, 220 + i * 30, 90, 50) * env(d, 0.001, 45)
    save(f'mini{i}', np.tanh(2.5 * (crack + body * 1.8 + thump)), 0.7)
d = 0.6
t = T(d)
wh = filt(noise(d), 400, 3500) * np.sin(np.pi * np.minimum(1, t / d)) ** 0.7 * np.exp(-t * 3)
save('rocket', wh * 1.5 + sweep(d, 200, 60, 15) * env(d, 0.002, 14) + filt(noise(d), 100, 1500) * env(d, 0.001, 20))


def boom(d, k, lo=900):
    t = T(d)
    n = noise(d)
    a = filt(n, 40, lo) * env(d, 0.004, k)
    b = filt(n, 500, 5000) * env(d, 0.001, k * 4)
    c = filt(noise(d), 30, 220) * env(d, 0.02, k * 0.7)
    s = sweep(d, 130, 35, 6) * env(d, 0.002, k * 1.2)
    cr = filt((rng.uniform(0, 1, len(t)) > 0.997) * rng.uniform(-1, 1, len(t)) * 8, 800, 5000) * env(d, 0.05, k)
    return np.tanh(3 * (a * 2.5 + b * 0.8 + c * 4 + s * 0.9 + cr * 0.5))


save('boom0', boom(0.9, 6)); save('boom1', boom(0.9, 6.5, 1200)); save('bigboom', verb(boom(2.0, 2.8, 1100), 0.25, 0.8))

# ------------------------------------------------------------------ impacts
for i in range(2):
    d = 0.12
    save(f'hit{i}', filt(noise(d), 300, 1500 + i * 500) * env(d, 0.001, 45) + sweep(d, 180, 90, 40) * env(d, 0.001, 40) * 0.5, 0.6)
for i in range(3):
    d = 0.25
    save(f'kill{i}', filt(noise(d), 200, 1400 + i * 300) * env(d, 0.002, 22) * 1.5 + sweep(d, 320 + i * 60, 80, 25) * env(d, 0.002, 20), 0.7)
for i in range(2):
    d = 0.18
    m = sum(tone(d, f * (1 + i * 0.13)) * env(d, 0.001, 30 + j * 8) for j, f in enumerate((620, 1130, 1870, 2740)))
    save(f'clang{i}', m * 0.4 + filt(noise(d), 1500, 7000) * env(d, 0.0005, 70), 0.6)
d = 0.12
save('thud', sweep(d, 160, 80, 40) * env(d, 0.002, 35) + filt(noise(d), 100, 800) * env(d, 0.001, 40), 0.7)

d = 0.8
clatter = mix(d, *[(rng.uniform(0, 0.35), sum(tone(0.3, f * rng.uniform(0.8, 1.3)) for f in (410, 733, 1290, 2210)) * env(0.3, 0.001, 18) * 0.3) for _ in range(7)])
save('drum', np.tanh(1.5 * (clatter + filt(noise(d), 200, 5000) * env(d, 0.001, 12) * 2 + sweep(d, 150, 50, 15) * env(d, 0.002, 10))))
d = 0.6
save('tires', mix(d, *[(j * 0.07, (sweep(0.25, 240 - j * 30, 70, 20) * env(0.25, 0.002, 16) + filt(noise(0.25), 300, 4000) * env(0.25, 0.001, 25))) for j in range(4)]))
save('crash', np.tanh(2 * (boom(0.8, 7, 1500) + clatter * 1.5)))

# ------------------------------------------------------------------ rewards
save('tick', bell(0.12, 880, 35) + tone(0.12, 1760, 'tri') * env(0.12, 0.001, 60) * 0.3, 0.6)
save('flip', verb(mix(0.6, *[(j * 0.05, bell(0.4, midi(n), 10)) for j, n in enumerate((72, 76, 79, 84))]), 0.3, 0.5))
save('gate', verb(mix(0.9, *[(j * 0.045, bell(0.6, midi(n), 7)) for j, n in enumerate((67, 72, 76, 79, 84, 88))],
                      (0, filt(noise(0.5), 2000, 8000) * adsr(0.5, 0.1, 0.35) * 0.25)), 0.3, 0.6))
d = 0.6
save('badgate', filt(sweep(d, 330, 110, 5, 'saw') + sweep(d, 349, 116, 5, 'saw'), 100, 1800) * env(d, 0.005, 5))
save('pop', sweep(0.08, 400, 900, 50) * env(0.08, 0.002, 45), 0.5)
d = 1.1
cock = mix(d, (0, filt(noise(0.05), 1500, 8000) * env(0.05, 0.001, 60)), (0.09, filt(noise(0.08), 800, 6000) * env(0.08, 0.001, 40) + tone(0.08, 900) * env(0.08, 0.001, 50)))
chord = mix(d, *[(0.12 + j * 0.06, brass(0.7, midi(n), 3500, 0.01) * env(0.7, 0.01, 3)) for j, n in enumerate((60, 67, 72, 76))])
save('powerup', verb(cock * 1.2 + chord + mix(d, (0.3, bell(0.7, midi(88), 5) * 0.5)), 0.25, 0.5))
save('dodge', filt(noise(0.4), 800, 5000) * adsr(0.4, 0.12, 0.25) * 0.6 + mix(0.4, (0.05, bell(0.3, midi(84), 12) * 0.5), (0.12, bell(0.28, midi(91), 12) * 0.5)))
d = 0.2
save('hurt', filt(sweep(d, 300, 120, 15, 'saw'), 100, 1500) * env(d, 0.003, 16) + filt(noise(d), 200, 1200) * env(d, 0.002, 20), 0.7)

# ------------------------------------------------------------------ boss
def growl(d, f0, f1, rough=30):
    t = T(d)
    f = f0 + (f1 - f0) * (t / d) + np.sin(2 * np.pi * 5 * t) * f0 * 0.04
    f = f * (1 + 0.25 * np.sin(np.pi * t / d))
    ph = np.cumsum(f) / SR
    src = (2 * (ph % 1) - 1) + 0.6 * (2 * ((ph * 0.5) % 1) - 1) + rng.uniform(-1, 1, len(t)) * 0.8
    src *= 0.6 + 0.4 * np.sin(2 * np.pi * rough * t)
    v = filt(src, 250, 700) * 1.5 + filt(src, 900, 1500) + filt(src, 60, 250) * 1.2 + filt(src, 2000, 3000) * 0.3
    return np.tanh(v * 3) * adsr(d, d * 0.15, d * 0.5)


save('roar', verb(growl(1.8, 70, 50), 0.3, 0.8))
save('groan0', growl(0.7, 110, 85, 22), 0.6); save('groan1', growl(0.6, 130, 100, 27), 0.6)
save('warn', mix(0.7, *[(j * 0.22, filt(tone(0.16, 660, 'sq') + tone(0.16, 880, 'sq'), 300, 3000) * adsr(0.16, 0.01, 0.05)) for j in range(3)]), 0.6)
d = 1.6
save('slam', verb(np.tanh(2 * (boom(d, 3.5, 600) + sweep(d, 90, 28, 5) * env(d, 0.002, 3))), 0.2, 0.6))
save('step', sweep(0.4, 80, 40, 12) * env(0.4, 0.005, 10) + filt(noise(0.4), 40, 300) * env(0.4, 0.005, 12) * 2, 0.7)

# ------------------------------------------------------------------ stingers and UI
fan = [(0, 67, 0.14), (0.15, 67, 0.14), (0.3, 67, 0.14), (0.45, 72, 0.5), (0.95, 70, 0.2), (1.15, 72, 0.2), (1.35, 76, 1.4)]
parts = [(a, brass(l, midi(n), 3500)) for a, n, l in fan]
parts += [(0.45, brass(0.5, midi(n)) * 0.6) for n in (60, 64)] + [(1.35, brass(1.4, midi(n)) * 0.6) for n in (48, 60, 64, 67, 72)]
parts += [(a, sweep(0.4, 140, 60, 10) * env(0.4, 0.003, 8)) for a in (0.45, 1.35)]
save('win', verb(mix(2.9, *parts), 0.3, 0.8))
parts = [(j * 0.35, brass(0.4 if j < 3 else 1.3, midi(n), 1500)) for j, n in enumerate((64, 63, 62, 57))]
parts += [(1.05, brass(1.3, midi(n), 1000) * 0.7) for n in (45, 52, 60)]
save('lose', verb(mix(2.5, *parts), 0.3, 0.8))
save('click', sweep(0.06, 1200, 700, 60) * env(0.06, 0.001, 60), 0.5)
save('start', verb(mix(1.0, (0, brass(0.15, midi(62))), (0.16, brass(0.15, midi(62))), (0.32, brass(0.6, midi(69))), (0.32, brass(0.6, midi(62)) * 0.7),
                       (0.32, sweep(0.5, 120, 50, 10) * env(0.5, 0.003, 7))), 0.25, 0.5))

# ------------------------------------------------------------------ music: three synced stems, 8 bars at 128 bpm
BPM = 128
B = 60 / BPM
LEN = 32 * B
N = int(round(LEN * SR))


def stem(): return np.zeros(N)
def put(buf, beat, x, g=1.0):
    i = int(beat * B * SR) % N
    x = x * g
    n = min(len(x), N - i)
    buf[i:i + n] += x[:n]
    if n < len(x): buf[:len(x) - n] += x[n:]


kick = np.tanh(2 * sweep(0.35, 150, 48, 28) * env(0.35, 0.002, 11))
snare = filt(noise(0.22), 900, 7000) * env(0.22, 0.001, 22) + sweep(0.22, 260, 180, 30) * env(0.22, 0.001, 25) * 0.6
hat = filt(noise(0.06), 6000, 11000) * env(0.06, 0.001, 70)
tom = lambda f: np.tanh(1.5 * sweep(0.5, f * 1.6, f, 15) * env(0.5, 0.003, 8)) + filt(noise(0.5), 100, 800) * env(0.5, 0.002, 20) * 0.5
crash = filt(noise(1.5), 3000, 10000) * env(1.5, 0.002, 3)

# Dm Bb C A / Dm Bb Gm A
prog = [(50, (0, 3, 7)), (46, (0, 4, 7)), (48, (0, 4, 7)), (45, (0, 4, 7)), (50, (0, 3, 7)), (46, (0, 4, 7)), (43, (0, 3, 7)), (45, (0, 4, 7))]
s0, s1, s2 = stem(), stem(), stem()
cache = {}
def C(key, fn):
    if key not in cache: cache[key] = fn()
    return cache[key]

for bar, (root, ch) in enumerate(prog):
    o = bar * 4
    # stem 0: taiko-like drums, bass pulse, pad
    for b, g in ((0, 1), (0.75, 0.5), (1.5, 0.8), (2, 1), (2.75, 0.5), (3.5, 0.7)):
        put(s0, o + b, C('t1', lambda: tom(70)), g * 0.8)
    put(s0, o + 3, C('t2', lambda: tom(110)), 0.5)
    if bar % 4 == 3:
        for j in range(4): put(s0, o + 3 + j * 0.25, C(('t', j), lambda: tom(130 - j * 15)), 0.6)
    for j in range(8):
        n = root - 12 + (12 if j in (3, 7) else 0)
        put(s0, o + j * 0.5, C(('b', n), lambda: filt(tone(B * 0.45, midi(n), 'saw', 0.004), 40, 700) * env(B * 0.45, 0.005, 9) * adsr(B * 0.45, 0.005, 0.03)), 0.7)
    for iv in ch:
        n = root + 12 + iv
        put(s0, o, C(('p', n), lambda: filt(tone(B * 4, midi(n), 'saw', 0.008), 150, 900) * adsr(B * 4, 0.3, 0.4)), 0.16)
    # stem 1: kit and string ostinato
    for b in (0, 1.5, 2, 3.5 if bar % 2 else 2.5): put(s1, o + b, kick, 0.9)
    for b in (1, 3): put(s1, o + b, snare, 0.8)
    for b in (1.75, 3.25, 3.75): put(s1, o + b, snare, 0.25)
    if bar % 4 == 3:
        for j in range(6): put(s1, o + 2.5 + j * 0.25, snare, 0.3 + j * 0.1)
    for j in range(16): put(s1, o + j * 0.25, hat, 0.35 if j % 2 == 0 else 0.18)
    pat = [0, 0, 2, 0, 1, 0, 2, 1, 0, 0, 2, 0, 3, 2, 1, 2]
    for j, p in enumerate(pat):
        n = root + 12 + (ch[p] if p < 3 else 12)
        put(s1, o + j * 0.25, C(('o', n), lambda: filt(tone(0.14, midi(n), 'saw', 0.007), 200, 3000) * env(0.14, 0.008, 18)), 0.3 if j % 4 == 0 else 0.2)
    # stem 2: brass
    if bar % 4 == 0: put(s2, o, crash, 0.3)
    for b, l in ((0, 0.7), (0.75, 0.5), (1.5, 1.2)):
        for iv in ch:
            n = root + 12 + iv
            put(s2, o + b, C(('c', n, l), lambda: brass(B * l, midi(n), 2200)), 0.22)

mel = [(0, 74, 1.5), (1.5, 77, 0.5), (2, 81, 2), (4, 82, 1.5), (5.5, 81, 0.5), (6, 77, 2), (8, 76, 1.5), (9.5, 79, 0.5), (10, 84, 1.5), (11.5, 82, 0.5),
       (12, 81, 3), (15, 73, 1), (16, 74, 1.5), (17.5, 77, 0.5), (18, 81, 1), (19, 86, 1), (20, 86, 1.5), (21.5, 84, 0.5), (22, 82, 2),
       (24, 79, 1), (25, 82, 1), (26, 86, 1.5), (27.5, 84, 0.5), (28, 85, 2), (30, 81, 2)]
for b, n, l in mel:
    put(s2, b, brass(B * l * 0.95, midi(n - 12), 3000, 0.04), 0.55)
    put(s2, b, brass(B * l * 0.95, midi(n), 3500, 0.04), 0.2)


def loopverb(x):
    w = verb(x, 0.25, 1.0)
    out = w[:N].copy(); out[:len(w) - N] += w[N:]
    return out


stems = [loopverb(s) for s in (s0, s1, s2)]
pk = np.abs(sum(stems)).max()
for i, s in enumerate(stems):
    bank[f'music{i}'] = np.tanh(s / pk * 1.3) * 0.95

# ------------------------------------------------------------------ output
out = bytearray(b'BBAS' + struct.pack('<II', SR, len(bank)))
for name, x in bank.items():
    nb = name.encode()
    out += struct.pack('<I', len(nb)) + nb + b'\0' * (-len(nb) % 4)
    pcm = (np.clip(x, -1, 1) * 32767).astype('<i2').tobytes()
    out += struct.pack('<I', len(x)) + pcm + b'\0' * (-len(pcm) % 4)
    assert np.isfinite(x).all(), name
open(os.path.join(ROOT, 'App', 'Resources', 'audio.bin'), 'wb').write(out)
if '--wav' in sys.argv:
    dd = sys.argv[sys.argv.index('--wav') + 1]
    os.makedirs(dd, exist_ok=True)
    for name, x in bank.items():
        with wave.open(os.path.join(dd, name + '.wav'), 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
print(len(bank), 'sounds', len(out) // 1024, 'KB')
for name, x in bank.items():
    print(f'{name:10} {len(x)/SR:5.2f}s rms {np.sqrt((x**2).mean()):.3f}')
