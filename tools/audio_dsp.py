"""Sample loading, DSP helpers and a small orchestral sampler for build_audio.py.

Requires numpy and ffmpeg (to decode the FLAC sources in assets/audio).
"""
import glob, os, subprocess
from concurrent.futures import ThreadPoolExecutor
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'assets', 'audio')
SR = 32000
rng = np.random.default_rng(11)


# ------------------------------------------------------------------ sources
def _decode(path):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, '<i2') / 32768.0


_files = sorted(glob.glob(os.path.join(SRC, '**', '*.flac'), recursive=True))
with ThreadPoolExecutor(8) as _ex:
    SAMPLES = {os.path.relpath(f, SRC)[:-5]: x for f, x in zip(_files, _ex.map(_decode, _files))}
USED = set()


def raw(name):
    USED.add(name)
    return SAMPLES[name].copy()


# ------------------------------------------------------------------ basics
def n_(d): return int(round(d * SR))
def T(d): return np.arange(n_(d)) / SR
def noise(d): return rng.uniform(-1, 1, n_(d))
def rms(x): return float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0
def peak(x): return float(np.abs(x).max()) if len(x) else 0.0
def midi(n): return 440 * 2 ** ((n - 69) / 12)


def frames(x, win=0.01):
    w = n_(win)
    m = len(x) // w
    if m == 0: return np.array([rms(x)])
    return np.sqrt((x[:m * w].reshape(m, w) ** 2).mean(1))


def active_rms(x):
    """RMS over the 10 ms frames within 20 dB of the loudest frame."""
    e = frames(x)
    a = e[e > e.max() * 0.1]
    return float(np.sqrt((a ** 2).mean())) if len(a) else 0.0


def loudness(x):
    """Active RMS in the band phone speakers reproduce (above 150 Hz)."""
    return active_rms(filt(x, lo=150))


def fade(x, out=0.03, inn=0.001, curve=1.5):
    x = x.copy()
    a, b = min(len(x), n_(inn)), min(len(x), n_(out))
    if a > 0: x[:a] *= np.linspace(0, 1, a)
    if b > 0: x[-b:] *= np.linspace(1, 0, b) ** curve
    return x


def cut(x, d, start=0.0, out=None, inn=0.001):
    y = x[n_(start):n_(start) + n_(d)]
    return fade(y, out if out is not None else min(0.3, d * 0.35), inn)


def decay(x, k, hold=0.0):
    t = np.arange(len(x)) / SR
    return x * np.exp(-np.maximum(0, t - hold) * k)


def gain(x, level=0.2):
    """Normalize to a common active loudness so layer gains are comparable."""
    return x * (level / max(active_rms(x), 1e-9))


# ------------------------------------------------------------------ filters
def _shape(f, lo, hi, order, eq):
    f = f + 1e-3
    g = np.ones_like(f)
    if lo: g /= np.sqrt(1 + (lo / f) ** (2 * order))
    if hi: g /= np.sqrt(1 + (f / hi) ** (2 * order))
    for fc, db, oct_ in eq:
        g *= 10 ** (db / 20 * np.exp(-0.5 * (np.log2(f / fc) / oct_) ** 2))
    return g


def filt(x, lo=0, hi=0, order=3, eq=(), loop=False):
    """Zero-phase band filter with optional bell EQ [(Hz, dB, width in octaves)]."""
    if loop:
        N = len(x)
    else:
        N = 1 << int(np.ceil(np.log2(len(x) + 4096)))
    X = np.fft.rfft(x, N)
    return np.fft.irfft(X * _shape(np.fft.rfftfreq(N, 1 / SR), lo, hi, order, eq), N)[:len(x)]


def rate(x, r):
    """Resample by playback ratio r (r > 1 raises pitch)."""
    if abs(r - 1) < 1e-6: return x.copy()
    if r > 1.05: x = filt(x, hi=0.45 * SR / r, order=6)
    n = int((len(x) - 1) / r)
    p = np.arange(n) * r
    i = p.astype(int)
    f = p - i
    xp = np.pad(x, (1, 2))
    a, b, c, d = xp[i], xp[i + 1], xp[i + 2], xp[i + 3]
    return b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a)))


def glide(x, r0, r1, d):
    """Play x with a playback ratio gliding exponentially from r0 to r1."""
    n = n_(d)
    r = r0 * (r1 / r0) ** (np.arange(n) / n)
    p = np.cumsum(r) % (len(x) - 1)
    return np.interp(p, np.arange(len(x)), x)


def sat(x, drive):
    pk = peak(x) or 1
    return np.tanh(drive * x / pk) / np.tanh(drive) * pk


def body(x, amt=0.6, src=200, drive=5, loop=False):
    """Move low-end weight into the phone band: harmonics of the sub-bass."""
    low = filt(x, hi=src, loop=loop)
    pk = peak(low)
    if pk < 1e-6 or not amt: return x
    u = low / pk
    # envelope-following drive keeps the natural decay of the source
    w = n_(0.02)
    e = np.sqrt(np.convolve(np.pad(u ** 2, (w, w), mode='wrap' if loop else 'constant'), np.ones(2 * w + 1) / (2 * w + 1), 'valid')) + 1e-4
    v = u / (e * 2)
    h = (np.tanh(drive * v) + 0.5 * np.abs(np.tanh(drive * v))) * e
    h = filt(h, lo=170, hi=1600, loop=loop)
    ref = min(rms(low), 1.5 * rms(filt(x, lo=150, loop=loop)))
    return x + h * (amt * ref / max(rms(h), 1e-9))


def comp(x, thr_db=-18, ratio=3.0, rel=0.08, loop=False):
    """Feed-forward compressor on a 2 ms block envelope."""
    if loop:
        pad = n_(1.0)
        return comp(np.concatenate([x[-pad:], x, x[:pad]]), thr_db, ratio, rel)[pad:-pad]
    w = n_(0.002)
    m = -(-len(x) // w)
    xp = np.pad(x, (0, m * w - len(x)))
    e = np.sqrt((xp.reshape(m, w) ** 2).mean(1))
    pk = e.max() or 1
    lvl = 20 * np.log10(e / pk + 1e-9)
    gr = np.minimum(0, (thr_db - lvl) * (1 - 1 / ratio))
    k = np.exp(-0.002 / rel)
    out = np.empty(m); s = 0.0
    for i in range(m):
        s = gr[i] if gr[i] < s else gr[i] + (s - gr[i]) * k
        out[i] = s
    g = np.interp(np.arange(len(x)), np.arange(m) * w + w / 2, 10 ** (out / 20))
    return x * g


# ------------------------------------------------------------------ mixing
def mix(d, *parts):
    """parts: (offset seconds, signal[, gain])."""
    out = np.zeros(n_(d))
    for p in parts:
        at, x = p[0], p[1]
        g = p[2] if len(p) > 2 else 1.0
        i = n_(at)
        if i < 0: x, i = x[-i:], 0
        n = min(len(x), len(out) - i)
        if n > 0: out[i:i + n] += g * x[:n]
    return out


def sfx(name, d=None, r=1.0, lo=0, hi=0, start=0.0, out=None, k=0.0):
    """Load an effect sample, pitch it, filter it, trim it and level it."""
    x = rate(raw(name if '/' in name else 'sfx/' + name), r)
    if lo or hi: x = filt(x, lo, hi)
    if d is not None or start: x = cut(x, d if d is not None else len(x) / SR, start, out)
    if k: x = decay(x, k)
    return gain(x)


def thump(d, f0=320, f1=160, k=18, kenv=14):
    """Short synthesized punch that stays in the phone band."""
    t = T(d)
    f = f1 + (f0 - f1) * np.exp(-t * k)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)
    return gain(x * np.minimum(1, t / 0.002) * np.exp(-t * kenv))


# ------------------------------------------------------------------ reverb
_irs = {}


def impulse(dec, seed=3):
    if (dec, seed) not in _irs:
        g = np.random.default_rng(seed)
        n = n_(dec)
        t = np.arange(n) / SR
        w = g.standard_normal(n)
        lowb = filt(w, 180, 1200) * np.exp(-t * 6.9 / dec)
        highb = filt(w, 1200, 7000) * np.exp(-t * 6.9 / (dec * 0.55))
        ir = (lowb + 0.7 * highb) * np.minimum(1, t / 0.03)
        for ms, a in ((11, 0.5), (17, -0.4), (23, 0.35), (31, 0.3), (43, -0.25)):
            ir[n_(ms / 1000)] += a * 3
        ir = np.concatenate([np.zeros(n_(0.012)), ir])
        _irs[(dec, seed)] = ir / np.sqrt((ir ** 2).sum())
    return _irs[(dec, seed)]


def room(x, dec=0.3, seed=7):
    """Tight, full-band reflection tail grown from the recording itself."""
    key = ('room', dec, seed)
    if key not in _irs:
        g = np.random.default_rng(seed)
        t = T(dec)
        ir = filt(g.standard_normal(len(t)), 150, 5000, 2) * np.exp(-t * 6.9 / dec)
        _irs[key] = ir / np.sqrt((ir ** 2).sum())
    return convolve(x, _irs[key])


def convolve(x, ir):
    L = len(x) + len(ir) - 1
    N = 1 << int(np.ceil(np.log2(L)))
    return np.fft.irfft(np.fft.rfft(x, N) * np.fft.rfft(ir, N), N)[:L]


def verb(x, amt=0.25, dec=1.2):
    ir = impulse(dec)
    w = convolve(x, ir)
    return np.pad(x, (0, len(ir) - 1)) + amt * w


def wrap(x, n):
    out = np.zeros(n)
    for i in range(0, len(x), n):
        seg = x[i:i + n]
        out[:len(seg)] += seg
    return out


def loopverb(x, amt=0.25, dec=1.8, seed=3):
    """Reverb whose tail wraps around to the start of the loop."""
    return x + amt * wrap(convolve(x, impulse(dec, seed)), len(x))


# ------------------------------------------------------------------ mastering
def limit(x, ceil=0.95, rel=0.06, loop=False):
    """Look-ahead peak limiter."""
    w = 32
    if loop:
        pad = n_(0.5)
        return limit(np.concatenate([x[-pad:], x, x[:pad]]), ceil, rel)[pad:-pad]
    m = -(-len(x) // w)
    xp = np.pad(x, (0, m * w - len(x)))
    pk = np.abs(xp.reshape(m, w)).max(1)
    need = np.minimum(1, ceil / np.maximum(pk, 1e-9))
    need = np.minimum.reduce([np.roll(np.pad(need, 3, constant_values=1), s)[3:-3] for s in range(-3, 4)])
    k = np.exp(-(w / SR) / rel)
    g = np.empty(m); s = 1.0
    for i in range(m):
        s = min(need[i], need[i] + (s - need[i]) * k)
        g[i] = s
    g = np.convolve(np.pad(g, 2, mode='edge'), np.ones(5) / 5, 'valid')
    y = x * np.interp(np.arange(len(x)), np.arange(m) * w + w / 2, g)
    return np.clip(y, -ceil, ceil)


def softclip(x, ceil=0.95, knee=0.6):
    k = knee * ceil
    a = np.abs(x)
    over = k + (ceil - k) * np.tanh((a - k) / (ceil - k))
    return np.sign(x) * np.where(a > k, over, a)


def master(x, target, ceil=0.95, clip=0.0):
    """Scale x to the target loudness, limiting peaks as needed.

    clip (dB) lets a soft clipper shave the sharpest transients before the limiter."""
    x = x * (target / max(loudness(x), 1e-9))
    head = ceil * 10 ** (clip / 20)
    y = x
    for _ in range(20):
        y = x
        if peak(x) > ceil:
            y = limit(x, head, 0.04)
            if clip: y = softclip(y, ceil)
        err = target / max(loudness(y), 1e-9)
        if abs(err - 1) < 0.01: break
        x = x * min(max(err, 0.7), 1.5)
    return y


# ------------------------------------------------------------------ sampler
_inst = {}
_notes = {}


def _onset(x, frac, pre):
    e = frames(x, 0.005)
    i = int(np.argmax(e > e.max() * frac))
    return max(0, n_(i * 0.005 - pre))


def _detune(x, n, sus):
    """Fine tuning offset in semitones, measured from the strongest harmonic."""
    s = n_(0.4 if sus else 0.03)
    y = x[s:s + n_(1.2 if sus else 0.3)]
    N = 1 << 18
    S = np.abs(np.fft.rfft(y * np.hanning(len(y)), N))
    f0 = midi(n)
    best = (0, 0.0)
    for h in range(1, 5):
        fc = f0 * h
        if fc > 5000: break
        lo, hi = int(fc * 2 ** (-0.4 / 12) * N / SR), int(fc * 2 ** (0.4 / 12) * N / SR)
        j = lo + int(S[lo:hi].argmax())
        if S[j] > best[0]: best = (S[j], 12 * np.log2(j * SR / N / fc))
    return best[1]


def _level(x, level=0.1):
    """Normalize on the phone band, with a floor so bass-heavy notes stay sane."""
    return x * (level / max(loudness(x), 0.5 * active_rms(x), 1e-9))


def _even(x, amount=0.6):
    """Gently flatten slow swells inside a sustained sample."""
    w = 0.1
    e = frames(x, w)
    core = e[:max(1, len(e) - 3)]
    g = np.clip((np.median(core) / np.maximum(e, 1e-6)) ** amount, 0.6, 1.8)
    g[len(core):] = g[len(core) - 1]
    g = np.convolve(np.pad(g, 1, mode='edge'), np.ones(3) / 3, 'valid')
    return x * np.interp(np.arange(len(x)), (np.arange(len(e)) + 0.5) * n_(w), g)


def instrument(inst):
    if inst not in _inst:
        sus = inst.endswith('sus')
        short = inst.endswith(('spic', 'stac'))
        table = {}
        for name in SAMPLES:
            if not name.startswith(f'orch/{inst}/'): continue
            n = int(name.split('/')[-1])
            x = SAMPLES[name]
            det = _detune(x, n, sus)
            # trim attack latency so the perceived onset lands on the beat
            if sus: x = _even(fade(x[_onset(x, 0.45, 0.03):], 0.01, 0.015))
            elif short: x = fade(x[_onset(x, 0.5, 0.02):], 0.01, 0.008)
            else: x = fade(x[_onset(x, 0.2, 0.003):], 0.01, 0.001)
            table[n] = (name, x, det)
        _inst[inst] = table
    return _inst[inst]


def note(inst, n, d=None, rel=0.12, att=0.0):
    """Play MIDI note n from the nearest sample of inst, held for d seconds."""
    key = (inst, n, d, rel, att)
    if key in _notes: return _notes[key]
    table = instrument(inst)
    src = min(table, key=lambda s: (abs(s - n), -s))
    name, x, det = table[src]
    USED.add(name)
    r = 2 ** ((n - src - det) / 12)
    if d is not None:
        x = x[:n_((d + rel) * r) + 8]
    y = rate(x, r)
    if d is None:
        y = _level(y)
    else:
        y = y[:n_(d + rel)].copy()
        h = min(n_(d), len(y))
        held = y[:max(h, n_(0.05))]
        y *= 0.1 / max(loudness(held), 0.5 * active_rms(held), 1e-9)
        tail = len(y) - h
        if tail > 0: y[h:] *= np.linspace(1, 0, tail) ** 2
        else: y = fade(y, min(rel, len(y) / SR / 2), 0)
    if att: y = fade(y, 0, att)
    _notes[key] = y
    return y


_perc = {}


def perc(name, r=1.0, d=None):
    key = (name, r, d)
    if key not in _perc:
        x = raw('perc/' + name)
        if name != 'swell': x = x[_onset(x, 0.15, 0.003):]
        x = rate(x, r)
        if d is not None: x = cut(x, d, out=d * 0.5)
        _perc[key] = _level(x)
    return _perc[key]


def swell(d):
    """Cymbal swell that peaks after d seconds."""
    x = perc('swell')
    e = frames(x, 0.1)
    p = n_((e.argmax() + 0.5) * 0.1)
    y = x[max(0, p - n_(d)):p + n_(0.15)]
    y = np.pad(y, (max(0, n_(d) - p), 0))
    return fade(y, 0.15, d * 0.6)
