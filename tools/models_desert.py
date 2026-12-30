"""Desert highway region: roadside terrain, canyon walls, mesas, horizon ridges,
a rock arch, roadside props, wreck lane dividers and road hazards.

Scenery colours are kept desaturated because the renderer boosts saturation.
"""
import math, random
import numpy as np
from meshkit import (Model, M, Sculpt, hexc, octo, fbm, sstep, unit, grid_tris,
                     face_normals, vert_normals, weld, decimate, CONCRETE, METAL, RUST, FABRIC, WOOD, SANDSTONE)
from meshkit import SAND as SAND_TEX
from models_props import jersey, painted, steel
from models_env import sandbag


def rgb(c):
    return np.array(hexc(c), float)


# ------------------------------------------------------------------ palette

SAND = '#A3927C'
SAND_L = '#AE9F8A'
SAND_D = '#96866F'
GRAVEL = '#7C746A'
ROCK = ['#94796A', '#9C8674', '#8A7466', '#A3907E', '#9A806C', '#8C7A6E', '#A39482']
TALUS = '#9A8974'
CAP = '#A59684'

STONE = M('#9A8572', 0.95, tex=SANDSTONE)
GROUND = M(SAND, 1.0, tex=SAND_TEX)
FAR = M('#9A8572', 1.0)

CONC = M('#A39C90', 0.9, tex=CONCRETE, noise=0.08, grime=0.4)
CONC_D = M('#827C72', 0.9, tex=CONCRETE, noise=0.08, grime=0.4)
TIMBER = M('#8E7C68', 0.9, tex=WOOD, noise=0.12, grime=0.4)
TIMBER_D = M('#6E6052', 0.9, tex=WOOD, noise=0.12, grime=0.4)
IRON = M('#6E6A64', 0.6, 0.4, tex=METAL, noise=0.08, grime=0.4)
IRON_D = M('#3E3C3A', 0.65, 0.3, tex=METAL, noise=0.08)
CHROME = M('#A8A49C', 0.4, 0.6, tex=METAL)
RUSTY = M('#7A5E4C', 0.85, 0.2, tex=RUST, noise=0.15, grime=0.4)
TYRE = M('#2E2C2B', 0.9, noise=0.1)
GLASS = M('#3A4246', 0.25, 0.4)
VOID = M('#1E1C1B', 0.95)
CREAM = M('#CFC6B4', 0.6, tex=METAL, noise=0.05)


def body_paint(c, **kw):
    d = dict(rough=0.6, metal=0.2, tex=METAL, noise=0.08, wear=0.35, grime=0.45)
    d.update(kw)
    return M(c, **d)


# ------------------------------------------------------------------ helpers

def grid(m, G, C, mat=STONE, out=(0, 1, 0), smooth=40, wrap=False, N=None, ao=None):
    """Open surface from an (R, S, 3) grid with per-vertex colours C."""
    G = np.asarray(G, float)
    R, S, _ = G.shape
    V = G.reshape(-1, 3)
    C = np.broadcast_to(np.asarray(C, float), G.shape).reshape(-1, 3)
    T, _ = grid_tris(R, S, wrap)
    o = np.asarray(out, float)
    o = np.broadcast_to(o, G.shape).reshape(-1, 3)
    fn, fa = face_normals(V, T)
    if ((fn * o[T].mean(1)).sum(1) * fa).sum() < 0:
        T = T[:, ::-1]
    k = m.mark()
    m.emit(V, T, mat, smooth, closed=False, col=C, N=None if N is None else np.asarray(N, float).reshape(-1, 3))
    if ao is not None:
        A = np.broadcast_to(np.asarray(ao, float), (R, S)).reshape(-1)
        set_ao(m, k, V, A)


def set_ao(m, k, V, A):
    """Copy per-vertex occlusion onto chunks emitted from V."""
    key = {tuple(p): a for p, a in zip(np.round(V, 4), A)}
    for ch in m.chunks[k:]:
        ch.ao = np.array([key.get(tuple(p), 1.0) for p in np.round(ch.V, 4)])


def fan(m, ring, center, c_ring, c_center, mat=STONE, out=(0, 1, 0), smooth=0):
    ring = np.asarray(ring, float)
    n = len(ring)
    V = np.vstack([ring, center])
    C = np.vstack([np.broadcast_to(np.asarray(c_ring, float), (n, 3)), c_center])
    T = [(i, (i + 1) % n, n) for i in range(n)]
    m.emit(V, T, mat, smooth, closed=False, col=C, out=out)


def rect(m, mat, c, w, h, face='+z'):
    """Single quad centred at c facing an axis. w runs along the horizontal axis of the face."""
    x, y, z = c
    a, b = w / 2, h / 2
    if face[1] == 'z':
        P = [(x - a, y - b, z), (x + a, y - b, z), (x + a, y + b, z), (x - a, y + b, z)]
    elif face[1] == 'x':
        P = [(x, y - b, z - a), (x, y - b, z + a), (x, y + b, z + a), (x, y + b, z - a)]
    else:
        P = [(x - a, y, z - b), (x + a, y, z - b), (x + a, y, z + b), (x - a, y, z + b)]
    o = [0, 0, 0]
    o['xyz'.index(face[1])] = 1 if face[0] == '+' else -1
    m.quad(mat, P, o)


def side_face(s):
    return '+x' if s > 0 else '-x'


def dust(m, h=0.6, amt=0.5, top=0.25, since=0, mats=None):
    """Sand blown against the lower body and settled on upward faces."""
    d = rgb(SAND_D)

    def fn(V, N, C):
        n = fbm(V / m.scale * 1.3 + 5.5)
        w = sstep(h, 0, V[:, 1] + (n - 0.5) * h * 0.8) * amt
        w = np.maximum(w, sstep(0.6, 0.95, N[:, 1]) * top * (0.5 + n))[:, None]
        return C * (1 - w) + d * w
    m.paint(fn, since, mats)


def weather(m, mats, rust=0.55, freq=1.4, since=0, bleach=0.2):
    """Rust patches and sun bleaching on painted panels."""
    m.blotch('#7A5A46', rust, freq, 0.54, since, mats)
    m.blotch('#B8AE9E', bleach, freq * 0.7, 0.5, since, mats)


def settle(m, center=True, floor=True):
    """Centre the footprint on the origin and rest it on y = 0."""
    V, _, _ = m.arrays()
    lo, hi = V.min(0), V.max(0)
    off = np.array([(lo[0] + hi[0]) / 2 if center else 0, lo[1] if floor else 0, (lo[2] + hi[2]) / 2 if center else 0])
    m.deform(lambda P: P - off)
    return m


def fit(m, w=None, h=None, l=None):
    """Shrink uniformly if any limit is exceeded."""
    V, _, _ = m.arrays()
    e = np.ptp(V, 0)
    k = min([1.0] + [lim / e[i] for i, lim in ((0, w), (1, h), (2, l)) if lim])
    if k < 1:
        m.deform(lambda P: P * k)
    return m


def boulder(m, pos, size, seed, n=7, layers=2, yaw=0.0, mat=STONE, tone=1.0, sink=0.15, lean=(0, 0), smooth=25):
    """Blocky stratified rock. size = (rx, height, rz)."""
    r = np.random.default_rng(seed)
    rx, h, rz = size
    a = (np.arange(n) + r.uniform(-0.25, 0.25, n)) * 2 * math.pi / n + yaw
    rad = r.uniform(0.78, 1.12, n)
    tilt = r.uniform(-0.12, 0.12, 2)
    ca, sa = np.cos(a), np.sin(a)
    cuts = np.concatenate([[0], np.sort(r.uniform(0.25, 0.8, layers - 1)), [1.0]])
    pal = r.integers(0, len(ROCK), layers)

    def ring(t, k, jit=0.0):
        rr = rad * k * (1 + r.uniform(-jit, jit, n))
        x, z = ca * rr * rx, sa * rr * rz
        y = -sink * h + t * h * (1 + sink) + (x * tilt[0] + z * tilt[1]) * t
        return np.stack([pos[0] + x + lean[0] * t, pos[1] + y, pos[2] + z + lean[1] * t], 1)
    k = 1.0
    prev = ring(0, k)
    var = r.uniform(0.9, 1.08, n)[:, None]
    for i in range(layers):
        t0, t1 = cuts[i], cuts[i + 1]
        k1 = k * r.uniform(0.86, 0.97)
        top = ring(t1, k1, 0.06)
        c = rgb(ROCK[pal[i]]) * tone
        C = np.stack([c * var * (0.72 if i == 0 else 0.85), c * var * 1.05])
        o = np.stack([prev, top]) - [pos[0], 0, pos[2]]
        o[..., 1] = 0
        grid(m, [prev, top], C, mat, o, smooth, True)
        if i < layers - 1:
            k = k1 * r.uniform(0.8, 0.9)
            nxt = ring(t1 + 0.03, k, 0.04)
            grid(m, [top, nxt], np.stack([rgb(CAP) * tone * var, rgb(CAP) * tone * 0.85 * var]), mat, (0, 1, 0), smooth, True)
            prev = nxt
        else:
            prev = top
    ctr = prev.mean(0) + [0, h * 0.06, 0]
    inner = ctr + (prev - ctr) * 0.72 + [0, h * 0.07, 0]
    cc = rgb(CAP) * tone
    grid(m, [prev, inner], np.stack([cc * var * 1.04, cc * var]), mat, (0, 1, 0), smooth, True)
    fan(m, inner, ctr + [0, h * 0.03, 0], cc * var, cc * 0.95, mat)


def pebble(m, pos, s, r, mat=STONE):
    a = r.uniform(0, 6.28)
    n = 5
    ang = a + np.arange(n) * 2 * math.pi / n
    rr = np.array([r.uniform(0.7, 1.2) for _ in range(n)]) * s
    base = np.stack([pos[0] + np.cos(ang) * rr, np.full(n, pos[1] - 0.05 * s - 0.03), pos[2] + np.sin(ang) * rr], 1)
    top = np.stack([pos[0] + np.cos(ang + 0.3) * rr * 0.6, np.full(n, pos[1] + s * r.uniform(0.45, 0.7)), pos[2] + np.sin(ang + 0.3) * rr * 0.6], 1)
    c = rgb(r.choice(ROCK))
    o = np.stack([base, top]) - pos
    o[..., 1] = 0.3 * s
    grid(m, [base, top], np.stack([np.tile(c * 0.7, (n, 1)), np.tile(c * 1.05, (n, 1))]), mat, o, 0, True)
    fan(m, top, top.mean(0) + [0, s * 0.12, 0], rgb(CAP), rgb(CAP), mat)


def shrub(m, pos, s, r, n=7):
    """Dry scrub: a low mound with spiky tufts."""
    c = rgb(r.choice(['#6E6C56', '#7A735C', '#66684F', '#807660']))
    V, T, C = [], [], []
    for i in range(n):
        a = i * 2.4 + r.uniform(0, 0.5)
        d = np.array([math.cos(a), 0, math.sin(a)])
        t = np.array([-d[2], 0, d[0]])
        up = r.uniform(0.5, 1.0)
        tip = np.asarray(pos) + (d * r.uniform(0.5, 1.0) + [0, up, 0]) * s
        b = np.asarray(pos) + d * 0.15 * s - [0, 0.05, 0]
        k = len(V)
        w = 0.28 * s
        V += [b + t * w, b - t * w, b - d * w, tip]
        T += [(k, k + 1, k + 3), (k + 1, k + 2, k + 3), (k + 2, k, k + 3)]
        C += [c * 0.6] * 3 + [c * 1.2]
    V, T = np.array(V), np.array(T)
    # orient each spike outward from its own axis
    for i in range(0, len(V), 4):
        ctr = V[i:i + 4].mean(0)
        for j in range(3):
            tri = T[i // 4 * 3 + j]
            fn = np.cross(V[tri[1]] - V[tri[0]], V[tri[2]] - V[tri[0]])
            if fn @ (V[tri].mean(0) - ctr) < 0:
                T[i // 4 * 3 + j] = tri[::-1]
    m.emit(V, T, M('#6E6C56', 0.95), 0, closed=False, col=C)


def banded(m, V, T, levels, cols, mat=STONE, N=None, shade_fn=None, smooth=50, tilt=(0, 0)):
    """Split a triangle mesh along horizontal planes so each bed gets a crisp colour."""
    V, T = np.asarray(V, float), np.asarray(T, np.int64)
    if N is None:
        N = vert_normals(V, T)
    h = V[:, 1] + V[:, 0] * tilt[0] + V[:, 2] * tilt[1]
    edges = [-1e9] + list(levels) + [1e9]
    for b in range(len(edges) - 1):
        lo, hi = edges[b], edges[b + 1]
        H = h[T]
        sel = (H.max(1) > lo) & (H.min(1) < hi)
        if not sel.any():
            continue
        Ts = T[sel]
        full = (h[Ts].min(1) >= lo) & (h[Ts].max(1) <= hi)
        outV, outN, outT = [V], [N], [Ts[full]]
        nv = len(V)
        extraV, extraN, extraT = [], [], []
        for tri in Ts[~full]:
            P = [(V[i], N[i], h[i]) for i in tri]
            for lim, sg in ((lo, 1), (hi, -1)):
                Q = []
                for i in range(len(P)):
                    a, c = P[i], P[(i + 1) % len(P)]
                    ia, ic = (a[2] - lim) * sg >= 0, (c[2] - lim) * sg >= 0
                    if ia:
                        Q.append(a)
                    if ia != ic:
                        t = (lim - a[2]) / (c[2] - a[2])
                        Q.append((a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t, lim))
                P = Q
            if len(P) < 3:
                continue
            k = nv + len(extraV)
            extraV += [p[0] for p in P]; extraN += [p[1] for p in P]
            extraT += [(k, k + i, k + i + 1) for i in range(1, len(P) - 1)]
        if extraV:
            outV.append(np.array(extraV)); outN.append(np.array(extraN)); outT.append(np.array(extraT))
        W, NN, TT = np.vstack(outV), unit(np.vstack(outN)), np.vstack(outT)
        used, inv = np.unique(TT, return_inverse=True)
        W, NN, TT = W[used], NN[used], inv.reshape(-1, 3)
        W2, TT2, idx, _ = weld(W, TT, 1e-3)
        NN = NN[idx]
        hh = W2[:, 1] + W2[:, 0] * tilt[0] + W2[:, 2] * tilt[1]
        l0 = max(lo, hh.min()) if lo < -1e8 else lo
        l1 = min(hi, hh.max()) if hi > 1e8 else hi
        f = np.clip((hh - l0) / max(l1 - l0, 1e-6), 0, 1)[:, None]
        C = rgb(cols[b % len(cols)]) * (0.94 + 0.08 * f)
        if shade_fn:
            C = shade_fn(W2, NN, C)
        m.emit(W2, TT2, mat, smooth, closed=False, N=NN, col=C)


def cap_dust(amt=0.6, var=0.08, f=0.15):
    def fn(V, N, C):
        w = (sstep(0.55, 0.9, N[:, 1]) * amt)[:, None]
        C = C * (1 - w) + rgb(CAP) * w
        return C * (1 + (fbm(V * f) - 0.5) * 2.4 * var)[:, None]
    return fn


# ====================================================================== road

SEG = 20.0


def pnoise(x, z, f=0.15, seed=0.0):
    """Noise that repeats every SEG metres along z."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    a = z.ravel() / SEG * 2 * math.pi
    R = SEG / (2 * math.pi) * f
    P = np.stack([x.ravel() * f + seed * 17.3, np.cos(a) * R + seed * 5.1, np.sin(a) * R], 1)
    return fbm(P).reshape(x.shape)


def ground_h(x, z):
    ax = np.abs(x)
    n = pnoise(x, z, 0.2, 1) - 0.5
    n2 = pnoise(x, z, 0.5, 2) - 0.5
    lip = 0.04 * sstep(5.6, 5.95, ax) * (1 - sstep(6.2, 7.0, ax))
    base = -0.04 + 0.04 * sstep(5.6, 6.0, ax)
    near = (n2 * 0.05) * sstep(7, 9, ax)
    w = sstep(14, 32, ax)
    far = w * np.maximum(1.0 + n * 5.0 + 0.5 * np.sin(ax * 0.2 + np.sin(z / SEG * 2 * math.pi) * 1.3), -0.3)
    far = far * (1 - 0.7 * sstep(60, 100, ax))
    return base + lip + near + far


def road():
    """20 m of desert roadside spanning z in [-20, 0]. The road shader covers |x| < 5.6."""
    m = Model('desert_road', scale=3.0)
    xs = np.array([5.5, 5.62, 5.8, 6.05, 6.4, 6.8, 7.3, 7.9, 8.6, 9.4, 10.4, 11.6, 13, 14.6, 16.5, 19, 22, 26, 31, 37, 45, 56, 70, 90, 180, 450])
    nz = 16
    zs = np.linspace(0, -SEG, nz + 1)
    r = random.Random(21)
    for s in (-1, 1):
        X, Z = np.meshgrid(xs * s, zs)
        Y = ground_h(X, Z)
        Y[:, 0] = -0.04
        e = 0.3
        dx = (ground_h(X + e, Z) - ground_h(X - e, Z)) / (2 * e)
        dz = (ground_h(X, Z + e) - ground_h(X, Z - e)) / (2 * e)
        N = unit(np.stack([-dx, np.ones_like(X), -dz], -1))
        N[:, 0] = (0, 1, 0)
        ax = np.abs(X)
        n1 = pnoise(X, Z, 0.3, 3)
        n2 = pnoise(X, Z, 0.8, 4)
        n3 = pnoise(X, Z, 0.14, 5)
        t = sstep(0.3, 0.7, n1)[..., None]
        C = rgb(SAND_D) * (1 - t) + rgb(SAND_L) * t
        C = C * (0.96 + 0.08 * n2)[..., None]
        p = (sstep(0.5, 0.6, n3) * sstep(10, 16, ax) * 0.55)[..., None]
        C = C * (1 - p) + rgb('#8C7C6C') * p
        # gravel verge blending out of the asphalt into the sand
        g = (1 - sstep(6.2, 8.6, ax + (n2 - 0.5) * 1.8))[..., None]
        C = C * (1 - g) + rgb(GRAVEL) * (0.94 + 0.12 * n2)[..., None] * g
        d = (1 - sstep(5.6, 6.3, ax))[..., None] * 0.75
        C = C * (1 - d) + rgb('#4A4846') * d
        C[-1], Y[-1], N[-1] = C[0], Y[0], N[0]
        grid(m, np.stack([X, Y, Z], -1), C, GROUND, N=N)

        def at(x, z):
            return (s * x, float(ground_h(np.array(s * x), np.array(z))), z)
        for z in (-5, -15):
            px, _, pz = at(6.4, z)
            m.box(M('#B8B2A6', 0.6), (px, 0.5, pz), (0.13, 1.1, 0.11), skip=('-y',))
            m.box(IRON_D, (px, 0.86, pz), (0.14, 0.24, 0.12), skip=('-y', '+y'))
            rect(m, M('#C2AE88', 0.3, emit=0.12), (px, 0.86, pz + 0.065), 0.09, 0.14)
        for i in range(8):
            pebble(m, at(r.uniform(6.0, 7.3), -1.2 - i * 2.5 + r.uniform(-0.6, 0.6)), r.uniform(0.12, 0.2), r)
        for i in range(7):
            shrub(m, at(r.uniform(12, 24), -1.5 - i * 2.8 + r.uniform(-0.5, 0.5)), r.uniform(0.5, 0.8), r, 6)
        for i, (x, z, sz) in enumerate(((15, -4, 1.1), (16.2, -5.3, 0.6), (21, -13, 1.5), (13.5, -16.5, 0.7))):
            z = z if s > 0 else -SEG - z
            boulder(m, at(x, z), (sz, sz * 0.75, sz * 0.85), 100 + i + 10 * s, n=6, layers=1, sink=0.3)
    m.emit([(-5.5, -0.04, 0), (5.5, -0.04, 0), (5.5, -0.04, -SEG), (-5.5, -0.04, -SEG)], [(0, 1, 2), (0, 2, 3)],
           M('#3A3938', 1.0), 0, closed=False, out=(0, 1, 0))
    return m


# ====================================================================== canyon walls

WALL_L = 40.0
WALL_BACK = 18.0
# Cross-section shared by both ends of every wall: foot (x, y), head (x, y), colour.
STRATA = [
    ((-3.4, -1.0), (-1.4, 1.6), '#9C8C78'),
    ((-1.4, 1.6), (0.3, 4.4), '#95846F'),
    ((0.3, 4.4), (0.7, 9.0), '#92786A'),
    ((1.3, 9.6), (1.9, 13.6), '#9A8472'),
    ((1.9, 13.6), (2.1, 15.0), '#A08E7C'),
    ((2.8, 15.8), (3.2, 19.2), '#937A6A'),
    ((3.2, 19.2), (3.5, 21.4), '#9E8A78'),
]


def wall(k):
    """40 m canyon wall for the +X side. The face looks toward -X; z spans [-20, 20]."""
    m = Model(f'desert_wall{k}', scale=6)
    r = np.random.default_rng(300 + k)
    nz = 40
    z = np.linspace(-WALL_L / 2, WALL_L / 2, nz + 1)
    z[3:-3] += r.uniform(-0.2, 0.2, nz - 5)
    u = (z + WALL_L / 2) / WALL_L
    env = sstep(0.05, 0.25, u) * sstep(0.95, 0.75, u)

    def bump(c, w):
        return np.exp(-((u - c) / w) ** 2)

    def blk(c, w, e=0.06):
        return sstep(c - w - e, c - w + e, u) * sstep(c + w + e, c + w - e, u)
    # broad facets: piecewise-constant offsets
    cuts = np.sort(r.uniform(0.1, 0.9, 7))
    fid = np.searchsorted(cuts, u)
    facet = np.convolve(np.pad(r.uniform(-0.7, 0.7, 8)[fid], 1, mode='edge'), [0.25, 0.5, 0.25], 'valid')
    tone = r.uniform(0.93, 1.06, 8)[fid]
    if k == 0:      # one tall crowned buttress
        dh = 6.0 * blk(0.46, 0.16, 0.07) + 1.8 * bump(0.42, 0.1) + 2.5 * blk(0.74, 0.08, 0.06)
        dx = -1.5 * blk(0.46, 0.13) + 1.8 * bump(0.7, 0.08)
        tal = 0.8 * bump(0.7, 0.12)
    elif k == 1:    # eroded saddle over a deep alcove
        dh = -5.0 * bump(0.5, 0.16) + 3.0 * blk(0.24, 0.06, 0.06) + 4.0 * blk(0.77, 0.06, 0.06)
        dx = 3.4 * bump(0.5, 0.15) - 1.0 * blk(0.25, 0.06, 0.07) - 1.0 * blk(0.76, 0.06, 0.07)
        tal = 2.0 * bump(0.5, 0.16)
    else:           # long rising ramp
        dh = 7.0 * sstep(0.15, 0.75, u) * sstep(0.92, 0.8, u) + 1.2 * blk(0.3, 0.06, 0.05) + 1.3 * blk(0.72, 0.07, 0.05)
        dx = 1.2 * blk(0.27, 0.08, 0.06) - 1.4 * blk(0.5, 0.08, 0.06) + 1.6 * blk(0.75, 0.08, 0.06)
        tal = 1.0 * bump(0.3, 0.1) + 1.0 * bump(0.72, 0.1)
    dh = np.clip((dh + r.uniform(-0.6, 0.6, 8)[fid]) * env, -6, 7.0)
    wav = (np.sin(u * 9 + k) * 0.5 + np.sin(u * 23 + k * 2) * 0.25) * env
    dx = (dx + facet) * env
    tal = tal * env
    tone = (1 + (tone - 1) * env)[:, None]
    # a shared shallow cleft at each end hides the join
    cleft = 1.0 * (1 - sstep(0.0, 0.07, np.minimum(u, 1 - u)))

    def P(x, y, ex=0.0):
        w = np.clip((y - 8.0) / 13.4, 0, 1)
        tw = max(0.0, 1 - abs(y - 4.4) / 5)
        yy = y + dh * w + tal * tw + wav * sstep(2, 9, y)
        depth = 0.3 + 0.7 * sstep(-1.0, 5.0, y)
        xx = x + (dx + cleft + ex) * depth - tal * 0.4 * (1 - sstep(0, 4.4, y))
        return np.stack([xx, yy, z], 1)

    cav = np.clip(1 - np.maximum(dx, 0) * 0.05 - cleft * 0.12, 0.78, 1)
    rows = []
    prev = None
    for i, ((x0, y0), (x1, y1), colr) in enumerate(STRATA):
        c = rgb(colr)
        ex = r.uniform(-0.2, 0.2, 8)[fid] * env if i > 1 else 0.0
        joined = prev is not None and (x0, y0) == STRATA[i - 1][1]
        a = prev if joined else P(x0, y0, ex)
        if prev is not None and not joined:
            lc = c * 0.5 + rgb(CAP) * 0.5
            grid(m, [prev, a], np.stack([lc * tone, lc * 0.88 * tone]), STONE, (-1, 1, 0), 60,
                 ao=np.stack([cav, cav * 0.92]))
        if not joined:
            rows.append(a)
        b = P(x1, y1, ex)
        if i < 2:
            mid = (a + b) / 2 - [0.15, -0.1, 0]
            C = np.stack([(rgb(SAND) if i == 0 else c) * tone, c * tone, c * 0.95 * tone])
            A = np.stack([cav, cav, cav * (0.85 if i == 1 else 1)])
            grid(m, [a, mid, b], C, STONE, (-1, 0.5, 0), 180, ao=A)
            rows += [mid, b]
        else:
            mid = (a + b) / 2
            mid[:, 0] -= 0.12 + r.uniform(0, 0.15, 8)[fid] * env
            C = np.stack([c * 0.93 * tone, c * tone, c * 1.03 * tone])
            A = np.stack([cav * 0.9, cav, cav])
            grid(m, [a, mid, b], C, STONE, (-1, 0.1, 0), 55, ao=A)
            rows += [mid, b]
        prev = b
    top = prev
    lip = top + [0.9, 0.5, 0]
    t1 = top.copy(); t1[:, 0] = top[:, 0] + 6; t1[:, 1] += 0.8
    t2 = top.copy(); t2[:, 0] = WALL_BACK - 4; t2[:, 1] = top[:, 1] - 0.5
    t3 = top.copy(); t3[:, 0] = WALL_BACK; t3[:, 1] = -1.0
    cc = rgb(CAP) * 0.97
    grid(m, [top, lip, t1, t2], np.stack([cc * 1.04 * tone, cc * tone, cc * 0.95 * tone, cc * 0.93 * tone]), STONE, (0, 1, 0), 60)
    t25 = t2 + (t3 - t2) * 0.6
    t25[:, 0] -= 1.5 * env * (0.5 + 0.5 * np.sin(u * 20))
    grid(m, [t2, t25], np.stack([rgb(ROCK[0]) * tone, rgb(ROCK[2]) * 0.95 * tone]), STONE, (1, 0.3, 0), 60)
    grid(m, [t25, t3], np.stack([rgb(TALUS) * tone, rgb(SAND) * tone]), STONE, (1, 0.3, 0), 60)
    # end caps, hidden when sections join
    prof = [rw[0] for rw in rows[::2]]
    if not np.allclose(prof[-1], top[0]):
        prof.append(top[0])
    bx = lambda y: WALL_BACK - 4 * (y + 1) / (t2[0, 1] + 1)
    for zz, sg in ((-WALL_L / 2, -1), (WALL_L / 2, 1)):
        for p, q in zip(prof[:-1], prof[1:]):
            yq = min(q[1], t2[0, 1])
            if yq <= p[1] + 1e-3:
                continue
            Q = [(p[0], p[1], zz), (q[0], yq, zz), (bx(yq), yq, zz), (bx(p[1]), p[1], zz)]
            c = rgb(STRATA[min(6, int(max(0, p[1]) / 3.2))][2]) * 0.92
            m.emit(Q, [(0, 1, 2), (0, 2, 3)], STONE, 0, closed=False, col=[c] * 4, out=(0, 0, sg))
        yb = t2[0, 1]
        Q = [(top[0, 0], yb, zz), (top[0, 0], top[0, 1], zz), (lip[0, 0], lip[0, 1], zz), (t1[0, 0], t1[0, 1], zz), (t2[0, 0], yb, zz)]
        m.emit(Q, [(0, 1, 2), (0, 2, 3), (0, 3, 4)], STONE, 0, closed=False, col=[cc * 0.92] * 5, out=(0, 0, sg))

    rr = random.Random(50 + k)
    for i, j in enumerate((9, 12, 19, 26, 30)):
        p = rows[2][j + rr.randrange(-1, 2)]
        s = rr.uniform(0.9, 1.6)
        boulder(m, (p[0] + 0.3, p[1] - 0.4, p[2]), (s, s * 0.9, s * 1.2), 400 + k * 10 + i, n=6, layers=1, sink=0.8)
    return m


# ====================================================================== mesas

def butte(m, c, rx, rz, h, seed, n=24, prof=None, sq=2.6, mat=FAR, tone=1.0, rough=0.14, y0=0.0, ribs=7):
    """Eroded rock mass on a talus skirt. prof: (t, r, colour index) rings, bottom to top; the index
    colours the span above each ring and -1 is talus. Cost is n * (2 * (len(prof) - 1) + 1)."""
    r = np.random.default_rng(seed)
    a = (np.arange(n) + r.uniform(-0.12, 0.12, n)) * 2 * math.pi / n
    ca, sa = np.cos(a), np.sin(a)
    e = 2 / sq
    ux, uz = np.sign(ca) * np.abs(ca) ** e, np.sign(sa) * np.abs(sa) ** e
    ph = r.uniform(0, 6.28, 5)
    shape = 1 + rough * (np.sin(a * 2 + ph[0]) * 0.6 + np.sin(a * 3 + ph[1]) * 0.45 + np.sin(a * 5 + ph[2]) * 0.25)
    # broad vertical gullies
    gully = np.sin(a * ribs + ph[3] + 0.8 * np.sin(a * 2 + ph[4]))
    wob = 0.025 * np.sin(a + ph[1]) + 0.015 * np.sin(a * 3 + ph[0])
    var = (1 + 0.045 * gully)[:, None]
    prof = list(prof)
    G = []
    for i, (t, k, ci) in enumerate(prof):
        below = prof[i - 1][2] if i else ci
        talus = ci < 0 and below < 0
        amp = 0.25 if talus else 0.5 if (ci < 0 or below < 0) else 1.0
        rr = k * (shape + gully * rough * 0.28 * amp)
        tt = t + wob * min(1.0, t * 3) * (1.3 - t)
        G.append(np.stack([c[0] + ux * rr * rx, y0 + tt * h, c[1] + uz * rr * rz], 1))
    G = np.array(G)
    # normals from the whole surface, shared across beds of the same kind
    R = len(G)
    V = G.reshape(-1, 3)
    T, row = grid_tris(R, n, True)
    fn, fa = face_normals(V, T)
    o = V[T].mean(1) - [c[0], 0, c[1]]
    o[:, 1] = 0.01
    if ((fn * o).sum(1) * fa).sum() < 0:
        T, fn = T[:, ::-1], -fn
    kind = np.array([p[2] < 0 for p in prof[:-1]])
    for tal in (True, False):
        sel = kind[row] == tal
        if not sel.any():
            continue
        Ts, rs = T[sel], row[sel]
        N = np.zeros_like(V)
        for q in range(3):
            np.add.at(N, Ts[:, q], fn[sel] * fa[sel, None])
        N = unit(N)
        C = np.zeros_like(V)
        for i in range(R):
            spans = [j for j in (i - 1, i) if 0 <= j < R - 1 and kind[j] == tal]
            if not spans:
                continue
            col = np.mean([rgb(TALUS if tal else ROCK[prof[j][2]]) for j in spans], 0) * tone
            if tal:
                w = 1 - min(1.0, prof[i][0] / 0.3) if y0 <= 0 else 0.0
                col = col * 0.95 * (1 - w) + rgb(SAND) * tone * w
                col = col * (0.92 if i + 1 < R and not kind[min(i, R - 2)] else 1.0)
            else:
                col = col * (0.93 + 0.1 * prof[i][0])
            C[i * n:(i + 1) * n] = col * var
        used, inv = np.unique(Ts, return_inverse=True)
        m.emit(V[used], inv.reshape(-1, 3), mat, 180, closed=False, col=C[used], N=N[used])
    fan(m, G[-1], G[-1].mean(0), rgb(CAP) * tone * (0.5 + 0.5 * var), rgb(CAP) * tone * 0.97, mat, smooth=180)


def skirt(t, k0, k1=1.0, steps=3):
    """Concave talus rings from (0, k0) up to just below (t, k1)."""
    out = []
    for i in range(steps):
        u = i / steps
        out.append((t * u, k1 + (k0 - k1) * (1 - u) ** 1.7, -1))
    return out


def mesa(k):
    m = Model(f'desert_mesa{k}', scale=20)
    if k == 0:      # broad table mountain
        butte(m, (0, 0), 60, 34, 60, 1, n=32, rough=0.16, ribs=8, prof=skirt(.36, 1.6) + [
            (.36, 1.0, 0), (.68, .96, 1), (.8, .93, 4), (.85, .9, 4), (.97, .88, 4), (1, .85, 4)])
        butte(m, (52, 10), 22, 18, 34, 2, n=14, ribs=4, prof=skirt(.45, 1.6, steps=2) + [(.45, 1.0, 0), (.95, .95, 0), (1, .9, 0)])
    elif k == 1:    # tall butte with a companion tower
        butte(m, (-10, 0), 24, 20, 102, 3, n=28, rough=0.16, ribs=7, prof=skirt(.32, 2.1) + [
            (.32, 1.0, 2), (.6, .93, 1), (.7, .9, 0), (.75, .85, 0), (.97, .8, 0), (1, .74, 0)])
        butte(m, (22, 6), 11, 11, 66, 4, n=18, sq=2.3, ribs=4, prof=skirt(.4, 2.1, steps=2) + [
            (.4, 1.0, 2), (.75, .92, 0), (.96, .82, 0), (1, .72, 0)])
    elif k == 2:    # twin towers on a shared plinth
        butte(m, (0, 0), 50, 30, 34, 5, n=32, sq=2.4, rough=0.12, ribs=8, prof=skirt(.55, 1.6) + [
            (.55, 1.0, 2), (.8, .98, 0), (.95, .96, 0), (1, .92, 0)])
        for i, (x, h, w) in enumerate(((-18, 86, 14), (18, 68, 12))):
            butte(m, (x, 0), w, w * 0.9, h - 30, 6 + i, n=14, sq=2.3, y0=30, rough=0.14, ribs=4, prof=[
                (0, 1.3, -1), (.2, 1.0, 0), (.6, .94, 1), (.95, .87, 1), (1, .78, 1)])
    else:           # terraced mesa
        butte(m, (0, 0), 52, 34, 44, 8, n=30, sq=2.5, ribs=7, prof=skirt(.3, 1.5, 1.05, 2) + [
            (.3, 1.05, 5), (.52, 1.03, -1), (.7, .84, 1), (.96, .82, 1), (1, .78, 1)])
        butte(m, (-12, -4), 22, 15, 28, 9, n=18, y0=42, ribs=5, prof=[(0, 1.25, -1), (.3, 1.0, 0), (.7, .97, 1), (.95, .95, 1), (1, .88, 1)])
        butte(m, (18, 4), 10, 9, 16, 10, n=14, y0=42, ribs=4, prof=[(0, 1.3, -1), (.35, 1.0, 4), (.93, .95, 4), (1, .86, 4)])
    m.deform(lambda V: np.where(V[:, 1:2] < 0.01, V - [0, 3, 0], V))
    return m


# ====================================================================== horizon ridges

def hill(k):
    """400 x 140 m horizon ridge of merged tablelands on a long skirt."""
    m = Model(f'desert_hill{k}')
    r = np.random.default_rng(70 + k)
    masses = [(-110, 5, 50, 30, 34), (-35, -5, 65, 34, 62), (50, 8, 55, 30, 44), (120, -4, 45, 26, 28)] if k == 0 else \
        [(-120, -6, 45, 28, 30), (-60, 6, 50, 30, 48), (20, -4, 70, 34, 54), (105, 4, 40, 28, 68)]
    N, K = 44, 7
    x = np.linspace(-200, 200, N + 1)
    zz = np.linspace(-70, 70, K + 1)
    X, Z = np.meshgrid(x, zz)
    X[1:-1, 1:-1] += r.uniform(-1.5, 1.5, (K - 1, N - 1))
    Z[1:-1, 1:-1] += r.uniform(-3, 3, (K - 1, N - 1))
    H = np.zeros_like(X)
    for cx, cz, rx, rz, h in masses:
        d = np.sqrt(((X - cx) / (rx * 1.5)) ** 2 + ((Z - cz) / (rz * 1.7)) ** 2)
        # talus skirt, steep cliff, flat table
        f = 0.4 * sstep(1.0, 0.55, d) + 0.6 * sstep(0.72, 0.42, d)
        H = np.maximum(H, h * f)
    edge = sstep(200, 150, np.abs(X)) * sstep(70, 45, np.abs(Z))
    H = H * edge
    Y = -4 + 4 * edge + H
    G = np.stack([X, Y, Z], -1)
    t = sstep(8, 22, H)[..., None]
    rock = rgb(ROCK[0 if k == 0 else 5]) * (0.9 + 0.15 * sstep(20, 60, H))[..., None]
    C = rgb(SAND) * (1 - t) + rock * t
    C = C * r.uniform(0.95, 1.05, H.shape)[..., None]
    grid(m, G, C, FAR, (0, 1, 0), 180)
    V, _, _ = m.arrays()
    sx = min(1, 200 / np.abs(V[:, 0]).max()); sz = min(1, 70 / np.abs(V[:, 2]).max())
    if sx < 1 or sz < 1:
        m.deform(lambda P: P * [sx, 1, sz])
    return m


# ====================================================================== arch

def arch():
    """Natural sandstone arch spanning the road. The opening clears |x| < 8 up to about 24 m."""
    m = Model('desert_arch', scale=5)
    s = Sculpt(res=0.8, k=4.0)
    # a heavy buttress on +X and a slimmer, leaning leg on -X
    s.box((16.5, 14, 0.5), (7.0, 18, 5.5), rnd=3.5, rot=(0, 0, 4))
    s.box((23, 9, 2), (5, 12, 5), rnd=3, k=3.5, rot=(0, 15, 0))
    s.limb((23.5, 17, 1.5), (19, 29, 0.5), 4.0, 3.5, k=4)
    path = [(-15.5, -2, 6.2), (-14.8, 8, 5.2), (-14.2, 16, 4.8), (-13.4, 22, 4.8), (-11.5, 26.5, 4.7),
            (-8, 29.3, 4.6), (-3, 30.8, 4.5), (4, 31.2, 4.7), (12, 31, 5.2)]
    for (x0, y0, r0), (x1, y1, r1) in zip(path, path[1:]):
        s.limb((x0, y0, 0), (x1, y1, 0.2), r0, r1, k=2.0)
    s.box((14, 32.5, 0.5), (8, 4, 4.8), rnd=3.2, k=4, rot=(0, 0, -4))
    s.ball((18, 0, 0), (11, 7, 10), k=3)
    s.ball((-17, 0, 0), (9, 6, 9), k=3)
    s.box((-21.5, 4, -2), (3.8, 6, 3.8), rnd=2.5, k=3, rot=(0, 20, 0))
    base = s.dist

    def opening(P):
        """One continuous superelliptic tunnel through the rock, negative inside."""
        ax, ay, y0 = 10.0, 11.5, 15.0
        x, y = np.abs(P[:, 0]), np.maximum(P[:, 1] - y0, 0)
        q = (x / ax) ** 2.8 + (y / ay) ** 2.8
        return (q ** (1 / 2.8) - 1) * 10.0

    def dist(P):
        d = base(P)
        o = opening(P)
        n = fbm(P * [0.07, 0.06, 0.07]) - 0.5
        y = P[:, 1] + P[:, 0] * 0.04
        ledge = 0.12 * np.sin(y * 2 * math.pi / 7.0)
        d = d + n * 1.6 + ledge * sstep(2, 8, P[:, 1])
        o = o - 0.35 * np.sin(P[:, 2] * 0.25 + P[:, 1] * 0.15) - n * 0.5
        k = 2.5
        h = np.clip(0.5 - 0.5 * (-o - d) / k, 0, 1)
        return np.maximum(-o * (1 - h) + d * h + k * h * (1 - h), -3.0 - P[:, 1])
    s.dist = dist
    V, T = s.mesh(None)
    # drop buried faces before decimating so the budget goes to visible rock
    T = T[V[T][:, :, 1].max(1) > -1.2]
    used, inv = np.unique(T, return_inverse=True)
    V, T = decimate(V[used], inv.reshape(-1, 3), 1950)
    V[:, 1] = np.maximum(V[:, 1], -1.5)
    e = np.eye(3) * 1.0
    G = unit(np.stack([dist(V + q) - dist(V - q) for q in e], 1))
    N = unit(G * 0.6 + vert_normals(V, T) * 0.4)
    lv = [7, 17, 27]
    cols = [TALUS, ROCK[0], ROCK[4], ROCK[5]]
    dust_fn = cap_dust(0.7, 0.06, 0.12)

    def sh(V, N, C):
        C = dust_fn(V, N, C)
        w = sstep(3, -0.5, V[:, 1])[:, None] * 0.8
        return C * (1 - w) + rgb(SAND) * w
    banded(m, V, T, lv, cols, STONE, N, sh, tilt=(0.02, 0))
    for i, (x, z, sz) in enumerate(((-13, 8.5, 1.8), (-16, 9.5, 1.1), (14, 9, 2.0), (12.5, -8.5, 1.6), (-15, -8.8, 1.9))):
        boulder(m, (x, 0, z), (sz, sz * 0.9, sz), 60 + i, n=7, layers=2, sink=0.6)
    return m


# ====================================================================== vehicle kit

GLINT = M('#6A7478', 0.2, 0.4)

def body_sec(z, w, y0, y1, c=0.12, tuck=0.05, crown=0.03, x=0.0):
    """Twelve-point cross-section of a vehicle body at depth z."""
    h = y1 - y0
    R = [(w * 0.8, y0), (w, y0 + min(c, h * 0.3)), (w, y0 + h * 0.6), (w - tuck * 0.4, y1 - c * 0.6),
         (w - tuck - c * 0.6, y1), (w * 0.4, y1 + crown)]
    return [(x + px, py, z) for px, py in R] + [(x - px, py, z) for px, py in R[::-1]]


def loft(m, mat, secs, smooth=40, **kw):
    """secs: (z, half width, y0, y1)."""
    m.hull(mat, [body_sec(*s, **kw) for s in secs], smooth)


def wheel(m, x, y, z, r, w=0.26, seg=12, rim=CHROME, flat=1.0, bare=False, tyre=TYRE):
    """Tyre and rim; the outer face points away from x = 0."""
    s = 1 if x > 0 else -1
    with m.at((x, y, z), (0, 0, -90 * s), (flat, 1, 1)):
        h = w / 2
        if bare:
            m.lathe(rim, (0, 0, 0), [(r * 0.8, -h), (r, -h * 0.8), (r, h * 0.8), (r * 0.75, h * 0.8), (r * 0.5, h * 0.3), (0, h * 0.4)],
                    seg=seg, smooth=40, cap=False)
            return
        m.lathe(tyre, (0, 0, 0), [(r * 0.62, -h), (r, -h * 0.75), (r, h * 0.7), (r * 0.88, h), (r * 0.6, h), (r * 0.42, h * 0.75), (0, h * 0.95)],
                seg=seg, smooth=50, cap=False, mats=[tyre, tyre, tyre, tyre, rim, rim])


def arch_well(m, x, y, z, r):
    """Dark wheel-arch recess on the body side."""
    s = 1 if x > 0 else -1
    pts = [(x, y + math.sin(a) * r, z + math.cos(a) * r) for a in np.linspace(-0.25, math.pi + 0.25, 8)]
    m.quad(VOID, pts, (s, 0, 0))


def dent(m, c, r, push, since=0):
    c, push = np.asarray(c, float), np.asarray(push, float)

    def fn(V):
        w = sstep(1.0, 0.0, np.linalg.norm(V - c, axis=1))
        return V + w[:, None] * push
    m.deform(fn, since)


def scorch(m, c, r, amt=0.8, since=0):
    m.stain(c, r, '#2C2927', amt, since)


def cabin(m, paint, glass, y0, y1, w0, w1, zb, zt, pillars=(0.5,), broken=(), post=0.07):
    """Greenhouse between belt y0 and roof y1. zb, zt: (front z, rear z) at bottom and top."""
    m.hull(glass, [octo(y0 - 0.03, w0 - 0.02, zb[0] + 0.02, zb[1] - 0.02, 0.1), octo(y1, w1 - 0.02, zt[0] + 0.02, zt[1] - 0.02, 0.1)], smooth=20)
    m.hull(paint, [octo(y1 - 0.02, w1 + 0.02, zt[0] - 0.03, zt[1] + 0.03, 0.12), octo(y1 + 0.06, w1 - 0.03, zt[0] + 0.04, zt[1] - 0.04, 0.14),
                   octo(y1 + 0.09, w1 - 0.15, zt[0] + 0.15, zt[1] - 0.15, 0.14)], smooth=50)
    for s in (-1, 1):
        for f, t in [(0.0, post * 1.3)] + [(p, post) for p in pillars] + [(1.0, post * 2.0)]:
            a = (s * (w0 - 0.03), y0 - 0.02, zb[0] + 0.05 + (zb[1] - zb[0] - 0.1) * f)
            b = (s * (w1 - 0.03), y1 + 0.01, zt[0] + 0.05 + (zt[1] - zt[0] - 0.1) * f)
            m.beam(paint, a, b, post, t)
        for side, f0, f1 in broken:
            if side != s:
                continue

            def P(t, v):
                za = zb[0] + (zt[0] - zb[0]) * v; zc = zb[1] + (zt[1] - zb[1]) * v
                return (s * (w0 + (w1 - w0) * v - 0.012), y0 + (y1 - y0) * v, za + (zc - za) * t)
            m.quad(VOID, [P(f0, 0.08), P(f1, 0.08), P(f1, 0.9), P(f0, 0.9)], (s, 0.3, 0))


# ====================================================================== roadside props

def ribbed(m, mat, pts, radii, ribs=8, sub=2):
    """Cactus stem with fluted ribs and a domed tip."""
    R, C = m.rings(pts, radii, ribs * 2, sub, ref=(0, 0, 1))
    k = np.where(np.arange(ribs * 2) % 2 == 0, 1.0, 0.8)[None, :, None]
    R = C[:, None] + (R - C[:, None]) * k
    d = unit(C[-1] - C[-2])
    rr = radii[-1]
    tipr = [C[-1] + (R[-1] - C[-1]) * s + d * rr * h for s, h in ((0.85, 0.45), (0.5, 0.8))]
    G = np.concatenate([R, tipr])
    base = np.array(mat.c)
    col = np.where((np.arange(ribs * 2) % 2 == 0)[:, None], base * 1.12, base * 0.72)
    t = np.linspace(0, 1, len(G))[:, None, None]
    COL = col[None] * (0.78 + 0.3 * t)
    m.skin(mat, G, True, 'flat', 'tip', col=COL, smooth=180)


def cactus():
    m = Model('desert_cactus', scale=0.5)
    g = M('#757A6A', 0.85, noise=0.06)
    ribbed(m, g, [(0, -0.1, 0), (0, 0.8, 0), (0.03, 1.8, 0.02), (0.02, 2.7, 0), (0, 3.05, 0)], [0.24, 0.27, 0.28, 0.26, 0.23], 8, 1)
    ribbed(m, g, [(0.05, 1.25, 0), (0.5, 1.3, 0.02), (0.72, 1.55, 0.03), (0.74, 2.0, 0.03), (0.72, 2.35, 0.03)], [0.17, 0.18, 0.19, 0.19, 0.17], 6, 2)
    ribbed(m, g, [(-0.05, 1.6, 0), (-0.45, 1.65, -0.05), (-0.64, 1.88, -0.06), (-0.65, 2.2, -0.06)], [0.16, 0.17, 0.18, 0.16], 6, 2)
    ribbed(m, g, [(0, 0.95, 0.05), (-0.2, 1.0, 0.4), (-0.28, 1.2, 0.55), (-0.28, 1.45, 0.56)], [0.13, 0.14, 0.14, 0.13], 6, 1)
    # pale blossoms on the crown
    fl = M('#D6CCB4', 0.7)
    for a in (0.3, 2.4, 4.4):
        m.ball(fl, (math.cos(a) * 0.1, 3.25, math.sin(a) * 0.1), (0.06, 0.05, 0.06), seg=5, rings=3)
    m.grime(0.6, '#7A6A54', 0.6)
    ribbed(m, g.but('#7E806E'), [(0.42, -0.05, 0.36), (0.42, 0.15, 0.36), (0.42, 0.28, 0.36)], [0.2, 0.25, 0.22], 7, 1)
    boulder(m, (-0.38, 0, 0.12), (0.28, 0.25, 0.24), 5, n=6, layers=1, sink=0.3)
    boulder(m, (0.22, 0, -0.32), (0.2, 0.16, 0.18), 6, n=5, layers=1, sink=0.3)
    m.deform(lambda V: np.column_stack([V[:, 0], np.maximum(V[:, 1], -0.05), V[:, 2]]))
    return settle(m, floor=False)


def rocks():
    m = Model('desert_rocks', scale=1.0)
    boulder(m, (0, 0, -0.1), (0.95, 1.6, 0.8), 11, n=11, layers=3, lean=(0.12, 0), sink=0.2)
    boulder(m, (0.85, 0, 0.3), (0.62, 0.9, 0.55), 12, n=10, layers=2, yaw=0.5, tone=0.94, lean=(0.1, 0.05))
    boulder(m, (-0.85, 0, 0.25), (0.58, 0.7, 0.5), 13, n=10, layers=2, yaw=1.0, tone=1.05, lean=(-0.08, 0))
    boulder(m, (0.2, 0, 0.72), (0.42, 0.4, 0.34), 14, n=8, layers=2, sink=0.3)
    boulder(m, (-0.45, 0, -0.75), (0.52, 0.55, 0.42), 15, n=9, layers=2, tone=0.92)
    boulder(m, (0.75, 0, -0.55), (0.4, 0.45, 0.36), 16, n=8, layers=1, tone=1.03)
    boulder(m, (0.12, 1.5, -0.1), (0.42, 0.32, 0.36), 17, n=8, layers=1, tone=1.05, sink=0.5)
    m.blotch('#7C6C5E', 0.35, 2.2, 0.52)
    r = random.Random(3)
    shrub(m, (-0.45, 0, 0.95), 0.38, r, 8)
    shrub(m, (0.2, 0, -1.1), 0.34, r, 7)
    m.deform(lambda V: np.column_stack([V[:, 0], np.maximum(V[:, 1], -0.08), V[:, 2]]))
    return settle(m, floor=False)


def shield(w, h):
    return [(0, -h), (w * 0.6, -h * 0.7), (w * 0.95, -h * 0.15), (w, h * 0.5), (w * 0.85, h), (w * 0.4, h * 0.85), (0, h),
            (-w * 0.4, h * 0.85), (-w * 0.85, h), (-w, h * 0.5), (-w * 0.95, -h * 0.15), (-w * 0.6, -h * 0.7)]


def digit(m, mat, d, x, y, z, s):
    """Seven-segment style numeral facing +Z."""
    segs = {'0': 'abcdef', '1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc', '5': 'afgcd', '6': 'afgedc', '7': 'abc', '8': 'abcdefg', '9': 'abcdfg'}[d]
    w, h, t = s * 0.5, s, s * 0.16
    L = {'a': (0, h / 2, w, t), 'g': (0, 0, w, t), 'd': (0, -h / 2, w, t), 'f': (-w / 2, h / 4, t, h / 2), 'b': (w / 2, h / 4, t, h / 2),
         'e': (-w / 2, -h / 4, t, h / 2), 'c': (w / 2, -h / 4, t, h / 2)}
    for q in segs:
        dx, dy, sw, sh = L[q]
        rect(m, mat, (x + dx, y + dy, z), sw + (t if sw > sh else 0), sh)


def sign():
    """Weathered highway marker on timber posts. The face looks toward +Z."""
    m = Model('desert_sign', scale=0.5)
    panel = M('#66786C', 0.7, 0.1, tex=METAL, noise=0.08, wear=0.4)
    ink = M('#D8D2C4', 0.6)
    back = M('#7E7A72', 0.7, 0.3, tex=METAL, noise=0.12)
    with m.at(rot=(0, 0, -2.5)):
        for x in (-0.75, 0.75):
            m.box(TIMBER, (x, 1.65, -0.14), (0.26, 3.5, 0.24), 0.03)
            m.box(TIMBER_D, (x, 3.42, -0.14), (0.3, 0.07, 0.28))
        for y in (2.25, 3.05):
            m.box(TIMBER_D, (0, y, -0.01), (2.1, 0.16, 0.08))
        m.beam(TIMBER_D, (-0.75, 0.45, -0.14), (0.75, 1.3, -0.14), 0.16, 0.1, ref=(0.5, -0.85, 0))
        # main board
        cy = 2.65
        m.box(back, (0, cy, 0.05), (2.3, 1.3, 0.05), 0.015)
        m.box(TIMBER_D, (0, cy + 0.68, 0.05), (2.4, 0.08, 0.14))
        m.box(TIMBER_D, (0, cy, 0.0), (2.1, 0.12, 0.06))
        mk = m.mark()
        rect(m, ink, (0, cy, 0.08), 2.2, 1.2)
        # subdivided face so weathering shows
        G = np.array([[(x, y, 0.086) for x in np.linspace(-1.05, 1.05, 7)] for y in np.linspace(cy - 0.55, cy + 0.55, 4)])
        grid(m, G, np.array(panel.c), panel, (0, 0, 1), 0)
        weather(m, [panel], 0.5, 1.2, mk, 0.3)
        z = 0.094
        # route shield
        fan(m, [(-0.62 + x, cy + 0.02 + y, z) for x, y in shield(0.32, 0.36)], (-0.62, cy, z), ink.c, ink.c, ink, (0, 0, 1))
        m.quad(M('#7E6A64', 0.7), [(-0.62 - 0.27, cy + 0.2, z + 0.006), (-0.62 + 0.27, cy + 0.2, z + 0.006), (-0.62 + 0.25, cy + 0.32, z + 0.006), (-0.62 - 0.25, cy + 0.32, z + 0.006)], (0, 0, 1))
        dk = M('#4A4A46', 0.7)
        digit(m, dk, '4', -0.72, cy - 0.02, z + 0.006, 0.24)
        digit(m, dk, '0', -0.52, cy - 0.02, z + 0.006, 0.24)
        # lettering blocks
        r = random.Random(8)
        for y, n in ((cy + 0.25, 5), (cy - 0.02, 4)):
            x = -0.15
            for _ in range(n):
                w = r.uniform(0.1, 0.15)
                rect(m, ink, (x + w / 2, y, z), w, 0.16)
                x += w + 0.05
        rect(m, ink, (0.2, cy - 0.3, z), 0.7, 0.07)
        m.prism(ink, (0.8, cy - 0.22, z), [(0, 0.2), (0.15, 0.03), (0.05, 0.03), (0.05, -0.18), (-0.05, -0.18), (-0.05, 0.03), (-0.15, 0.03)], 0.01)
        # rust streaks and a bent corner patch
        for x, l in ((-0.95, 0.3), (0.45, 0.22), (0.95, 0.4)):
            m.quad(M('#7E6656', 0.9), [(x - 0.04, cy + 0.55, z + 0.012), (x + 0.04, cy + 0.55, z + 0.012), (x + 0.01, cy + 0.55 - l, z + 0.012)], (0, 0, 1))
        # hanging plank below
        with m.at((0, 1.65, 0.0), (0, 0, 3)):
            m.box(M('#B3A58C', 0.8, tex=WOOD, noise=0.1), (0, 0, 0), (1.9, 0.4, 0.05), 0.01)
            digit(m, dk, '1', -0.4, 0, 0.03, 0.2)
            digit(m, dk, '2', -0.22, 0, 0.03, 0.2)
            m.prism(dk, (0.3, 0, 0.03), [(0.25, 0), (0.08, 0.12), (0.08, 0.04), (-0.2, 0.04), (-0.2, -0.04), (0.08, -0.04), (0.08, -0.12)], 0.01)
    for x in (-0.75, 0.75):
        m.hull(CONC_D, [octo(-0.05, 0.26, -0.4, 0.12, 0.08, x), octo(0.14, 0.24, -0.38, 0.1, 0.08, x), octo(0.2, 0.18, -0.32, 0.04, 0.06, x)])
    boulder(m, (1.05, 0, 0.05), (0.24, 0.22, 0.22), 3, n=6, layers=1, sink=0.2)
    shrub(m, (-1.05, 0, 0.0), 0.36, random.Random(1), 7)
    dust(m, 0.5, 0.5, 0.1)
    return m


def pump():
    """Old fuel pump on a concrete island. The dial faces +Z and -Z."""
    m = Model('desert_pump', scale=0.4)
    paint = body_paint('#8A746C', rough=0.6)
    cream = body_paint('#C4BBA8', rough=0.55)
    # flared footing bedded into the sand
    pad = M('#8E867A', 0.95, tex=CONCRETE, noise=0.06)
    m.hull(pad, [octo(-0.08, 0.9, -0.6, 0.6, 0.3), octo(0.03, 0.85, -0.55, 0.55, 0.28), octo(0.14, 0.78, -0.48, 0.48, 0.25),
                 octo(0.2, 0.72, -0.42, 0.42, 0.22)], smooth=70)
    m.blotch('#7A7268', 0.4, 3.0, 0.5)
    dust(m, 0.16, 0.8, 0.0)
    for x in (-0.58, 0.58):
        m.cyl(IRON, (x, 0.5, 0), 0.06, 0.64, seg=8, cap=False)
        m.ball(IRON, (x, 0.82, 0), 0.06, seg=8, rings=4, cut=0)
    mk = m.mark()
    m.hull(IRON_D, [octo(0.19, 0.36, -0.26, 0.26, 0.06), octo(0.3, 0.34, -0.24, 0.24, 0.06)])
    m.hull(paint, [octo(0.28, 0.32, -0.22, 0.22, 0.07), octo(0.7, 0.32, -0.22, 0.22, 0.07), octo(1.15, 0.31, -0.21, 0.21, 0.07)])
    m.hull(cream, [octo(1.15, 0.33, -0.23, 0.23, 0.08), octo(1.68, 0.33, -0.23, 0.23, 0.08), octo(1.78, 0.28, -0.19, 0.19, 0.1),
                   octo(1.84, 0.18, -0.12, 0.12, 0.08)], smooth=50)
    m.hull(CHROME, [octo(1.13, 0.34, -0.24, 0.24, 0.08), octo(1.18, 0.34, -0.24, 0.24, 0.08)])
    weather(m, [paint, cream], 0.55, 2.0, mk)
    for f in (1, -1):
        with m.at(rot=(0, 0 if f > 0 else 180, 0)):
            rect(m, IRON_D, (0, 1.43, 0.235), 0.46, 0.38)
            rect(m, M('#D9D2C0', 0.4), (0, 1.43, 0.24), 0.4, 0.32)
            for i, y in enumerate((1.51, 1.42, 1.33)):
                rect(m, IRON_D, (0.04, y, 0.245), 0.22, 0.05)
                rect(m, paint.dark(0.8), (-0.13, y, 0.245), 0.06, 0.05)
            rect(m, cream, (0, 0.72, 0.226), 0.12, 0.7)
            m.cyl(cream, (0, 0.75, 0.23), 0.13, 0.02, rot=(90, 0, 0), seg=10)
            m.cyl(paint.dark(0.85), (0, 0.75, 0.243), 0.08, 0.01, rot=(90, 0, 0), seg=8)
    # globe
    m.cyl(CHROME, (0, 1.88, 0), 0.09, 0.1, seg=8)
    m.lathe(cream, (0, 2.14, 0), [(0, -0.2), (0.14, -0.18), (0.22, -0.1), (0.24, -0.05), (0.24, 0.05), (0.22, 0.1), (0.14, 0.18), (0, 0.2)], rot=(90, 0, 0), seg=12,
            mats=[paint, cream, cream, paint, cream, cream, paint], smooth=70)
    # hose and nozzle
    m.box(IRON_D, (0.35, 1.0, 0.08), (0.1, 0.32, 0.16))
    m.box(CHROME, (0.43, 1.05, 0.08), (0.1, 0.26, 0.1), rot=(0, 0, -15))
    m.tube(TYRE, [(0.28, 1.4, -0.1), (0.46, 1.25, -0.12), (0.5, 0.6, -0.12), (0.48, 0.3, -0.02), (0.46, 0.6, 0.08), (0.45, 0.96, 0.08)], 0.045, seg=6, sub=2, cap='flat')
    dust(m, 0.6, 0.45, 0.25)
    return m


def bus():
    """Abandoned short bus, about 5.6 m long, nose toward -Z."""
    m = Model('desert_bus', scale=0.7)
    paint = body_paint('#9C8662', rough=0.65)
    roof = body_paint('#8F8A80', rough=0.7)
    W = 1.08
    mk = m.mark()
    m.box(IRON_D, (0, 0.45, 0.1), (1.5, 0.25, 5.0), skip=('+y',))
    # body
    loft(m, paint, [(-1.75, W, 0.5, 2.55), (-1.6, W, 0.45, 2.62), (-0.5, W, 0.45, 2.62), (0.6, W, 0.45, 2.62), (1.7, W, 0.45, 2.62),
                    (2.6, W, 0.48, 2.6), (2.72, W - 0.06, 0.55, 2.52)], c=0.3, tuck=0.06, crown=0.08, smooth=40)
    # hood
    loft(m, paint, [(-2.75, 0.62, 0.55, 1.2), (-2.6, 0.72, 0.5, 1.35), (-1.7, 0.8, 0.5, 1.5)], c=0.18, crown=0.05)
    for s in (-1, 1):
        loft(m, paint, [(-2.7, 0.2, 0.6, 0.95), (-2.5, 0.24, 0.55, 1.15), (-1.75, 0.24, 0.55, 1.2)], c=0.1, x=s * 0.82)
    weather(m, [paint], 0.5, 0.9, mk, 0.3)
    m.paint(lambda V, N, C: np.where((V[:, 1:2] > 2.4) & (V[:, 2:3] > -1.8), np.array(roof.c) * 0.85 + C * 0.15, C), mk)
    m.stain((0.3, 2.7, 1.6), 1.1, '#6E5444', 0.7, mk)
    m.stain((-0.4, 2.7, -0.8), 0.8, '#6E5444', 0.6, mk)
    # windows
    for s in (-1, 1):
        x = s * (W - 0.005)
        f = side_face(s)
        for i in range(5):
            z = -1.15 + i * 0.78
            if s > 0 and i == 0:
                rect(m, IRON_D, (x + 0.012, 1.4, z), 0.7, 1.7, f)
                rect(m, GLASS, (x + 0.018, 1.75, z - 0.16), 0.26, 0.8, f)
                rect(m, GLASS, (x + 0.018, 1.75, z + 0.16), 0.26, 0.8, f)
                continue
            rect(m, IRON_D, (x + s * 0.012, 1.95, z), 0.68, 0.66, f)
            gone = i == 3 and s < 0
            rect(m, VOID if gone else GLASS, (x + s * 0.018, 1.95, z), 0.6, 0.58, f)
            if not gone:
                rect(m, GLINT, (x + s * 0.021, 2.12, z), 0.6, 0.16, f)
            rect(m, IRON_D, (x + s * 0.024, 2.0, z), 0.6, 0.04, f)
        for y in (1.3,):
            m.box(IRON_D, (s * (W + 0.005), y, 0.85 if s > 0 else 0.5), (0.03, 0.06, 3.4 if s > 0 else 4.1), skip=('-x' if s > 0 else '+x',))
        arch_well(m, s * (W + 0.008), 0.5, 1.5, 0.55)
        wheel(m, s * 0.98, 0.45, 1.5, 0.45, 0.3, seg=10, rim=IRON)
        wheel(m, s * 0.95, 0.4 if s < 0 else 0.45, -2.2, 0.45, 0.28, seg=10, rim=IRON, flat=0.88 if s < 0 else 1)
        # mirror
        m.beam(IRON_D, (s * 0.98, 1.8, -1.68), (s * 1.2, 1.8, -1.85), 0.06)
        m.box(IRON_D, (s * 1.2, 1.85, -1.85), (0.08, 0.3, 0.16))
        m.cyl(M('#C8C2B4', 0.3), (s * 0.82, 0.85, -2.71), 0.12, 0.04, rot=(90, 0, 0), seg=8)
        rect(m, M('#7A4E46', 0.5), (s * 0.8, 1.0, 2.73), 0.16, 0.16)
        rect(m, M('#9A8466', 0.5), (s * 0.7, 2.42, 2.73), 0.14, 0.12)
        rect(m, M('#9A8466', 0.5), (s * 0.7, 2.42, -1.76), 0.14, 0.12, '-z')
    # windscreen and rear
    for s in (-1, 1):
        rect(m, GLASS, (s * 0.47, 1.95, -1.76), 0.86, 0.7, '-z')
        rect(m, GLINT, (s * 0.68, 2.12, 2.736), 0.5, 0.16)
        rect(m, GLASS, (s * 0.68, 1.95, 2.73), 0.5, 0.6)
    rect(m, IRON_D, (0, 1.5, 2.728), 0.78, 1.6)
    rect(m, paint.dark(0.92), (0, 1.5, 2.734), 0.72, 1.54)
    rect(m, GLASS, (0, 1.95, 2.74), 0.56, 0.5)
    rect(m, IRON_D, (0, 2.42, -1.76), 0.9, 0.16, '-z')
    rect(m, IRON_D, (0, 0.9, -2.76), 0.8, 0.4, '-z')
    for y in (0.83, 0.97):
        rect(m, CHROME, (0, y, -2.766), 0.74, 0.03, '-z')
    m.box(IRON_D, (0, 0.52, -2.8), (2.0, 0.2, 0.14))
    m.box(IRON_D, (0, 0.58, 2.76), (2.1, 0.2, 0.14), rot=(0, 0, 2))
    for z in (-0.6, 1.3):
        m.box(IRON_D, (0, 2.7, z), (0.8, 0.06, 0.8), skip=('-y',))
        m.box(roof.dark(1.1), (0, 2.76, z), (0.64, 0.08, 0.64), skip=('-y',))
    for z in (-1.3, 0.35, 2.2):
        m.box(roof.dark(0.8), (0, 2.7, z), (1.2, 0.04, 0.08), skip=('-y',))
    for s in (-1, 1):
        m.box(IRON_D, (s * 1.0, 2.36, 0.5), (0.06, 0.06, 4.2), skip=('-y',))
    dust(m, 1.0, 0.5, 0.1)
    # settle onto the flat tyre
    m.deform(lambda V: V + np.column_stack([np.zeros(len(V)), -0.06 * sstep(0, -2.5, V[:, 2]) * sstep(0.5, -1, V[:, 0]) * (V[:, 1] > 0.5), np.zeros(len(V))]))
    return settle(m, floor=False)


# ====================================================================== lane dividers

HAZ = painted('#D9A22A', wear=0.2)
HAZ_K = M('#242428', 0.6, tex=METAL)
HAZ_R = painted('#C8402E', wear=0.2)
HAZ_W = painted('#E2DED4', wear=0.1)


def bumper(m, mat, z, f, w, y0, y1, d=0.14, wrap=0.3):
    """Chunky wraparound bumper. z is the body end, f the outward direction along z."""
    def sec(x, back, k=1.0):
        o, i_ = z + f * (d - back), z - f * (0.25 + back)
        a, b = y0 + (1 - k) * 0.1, y1 - (1 - k) * 0.1
        return [(x, a, i_), (x, a, o - f * 0.04), (x, a + 0.05, o), (x, b - 0.05, o), (x, b, o - f * 0.04), (x, b, i_)]
    m.hull(mat, [sec(-w, wrap, 0.6), sec(-w + 0.05, 0.1, 0.9), sec(-w + 0.18, 0.0), sec(-0.3, -0.01), sec(0.3, -0.01),
                 sec(w - 0.18, 0.0), sec(w - 0.05, 0.1, 0.9), sec(w, wrap, 0.6)], smooth=40)


def fender_well(m, paint, x, y, z, r):
    """Shaded wheel arch with a rolled lip."""
    s = 1 if x > 0 else -1
    A = np.linspace(-0.2, math.pi + 0.2, 13)

    def ring(k, dx):
        # follow the body's tumblehome above the shoulder line
        return np.array([(x + s * (dx - 0.3 * max(0.0, y + math.sin(a) * r * k - 0.68)), y + math.sin(a) * r * k, z + math.cos(a) * r * k) for a in A])
    well = M('#6A625A', 0.95, noise=0.1)
    inner, mid, outer = rgb('#5E5750'), rgb('#6A625A'), rgb('#7A7268')
    fan(m, ring(0.55, 0.006), (x + s * 0.006, y, z), mid, inner, well, (s, 0, 0))
    G = np.array([ring(0.55, 0.006), ring(1.0, 0.006)])
    grid(m, G, np.stack([np.tile(mid, (13, 1)), np.tile(outer, (13, 1))]), well, (s, 0, 0), 0)
    G = np.array([ring(0.97, 0.004), ring(1.02, 0.025), ring(1.08, -0.01)])
    grid(m, G, np.array(paint.c) * 0.9, paint, (s, 0, 0), 60)


def wreck_car():
    """Crashed sedan used as a lane divider. Nose toward -Z."""
    m = Model('wreck_car', scale=0.6)
    paint = body_paint('#7C8A8C', rough=0.55, metal=0.3)
    trim = M('#8C8880', 0.55, 0.3, tex=METAL, noise=0.08, grime=0.3)
    tyre = M('#4A4643', 0.9, noise=0.1)
    W = 0.88
    mk = m.mark()
    m.box(M('#56504A', 0.95), (0, 0.34, 0), (1.4, 0.2, 4.0), skip=('+y',))
    loft(m, paint, [(-2.25, 0.74, 0.36, 0.72), (-2.1, 0.84, 0.28, 0.84), (-1.8, W, 0.26, 0.9), (-1.4, W, 0.26, 0.95), (-1.0, W, 0.26, 0.98),
                    (-0.4, W, 0.26, 1.0), (0.3, W, 0.26, 1.0), (1.0, W, 0.26, 1.0), (1.5, W, 0.26, 1.0), (2.1, 0.87, 0.28, 1.0), (2.22, 0.82, 0.34, 0.94)],
         c=0.14, crown=0.0)
    cabin(m, paint, GLINT, 0.98, 1.46, 0.8, 0.66, (-1.0, 1.4), (-0.4, 0.92), (0.48,), broken=[(1, 0.08, 0.45), (-1, 0.52, 0.92)])
    for s in (-1, 1):
        for z in (-1.4, 1.4):
            fender_well(m, paint, s * W, 0.36, z, 0.4)
    # caved roof corner, fading out above the belt line
    def cave(V):
        w = sstep(1.0, 0.0, np.linalg.norm(V - [0.5, 1.5, 0.7], axis=1)) * sstep(1.05, 1.4, V[:, 1])
        return V + w[:, None] * np.array([-0.05, -0.16, 0])
    m.deform(cave, mk)
    # popped hood over a recessed engine bay
    bay = M('#4E4844', 0.95)
    m.hull(bay, [[(x, 0.7, z) for x, z in ((-0.64, -1.95), (0.64, -1.95), (0.68, -1.05), (-0.68, -1.05))],
                 [(-0.64, 0.885, -1.95), (0.64, 0.885, -1.95), (0.68, 0.99, -1.05), (-0.68, 0.99, -1.05)]])
    m.box(IRON, (0, 0.95, -1.5), (0.6, 0.12, 0.5), 0.03)
    m.box(RUSTY, (0.45, 0.96, -1.4), (0.2, 0.08, 0.28))
    m.cyl(IRON_D, (0, 1.02, -1.5), 0.16, 0.04, seg=10)
    with m.at((0.03, 1.0, -1.02), (9, 0, -2)):
        loft(m, paint, [(-1.05, 0.66, 0, 0.05), (-0.55, 0.72, 0.06, 0.12), (0, 0.74, -0.04, 0.05)], c=0.02, tuck=0, crown=0.02)
    # front end, crumpled together with the nose
    for s in (-1, 1):
        m.box(M('#B8B4A8', 0.3) if s > 0 else M('#3A3633', 0.9), (s * 0.52, 0.62, -2.25), (0.3, 0.12, 0.08))
    m.box(IRON_D, (0, 0.62, -2.24), (0.62, 0.12, 0.08))
    for y in (0.595, 0.645):
        m.box(trim, (0, y, -2.28), (0.58, 0.02, 0.03))
    bumper(m, trim, -2.2, -1, 0.88, 0.26, 0.55)
    for s in (-1, 1):
        m.box(IRON_D, (s * 0.4, 0.42, -2.34), (0.1, 0.28, 0.08))
    dent(m, (-0.7, 0.8, -2.2), 1.1, (0.08, -0.06, 0.2), mk)
    weather(m, [paint], 0.6, 1.3, mk, 0.25)
    scorch(m, (-0.3, 1.0, -1.6), 1.3, 0.55, mk)
    scorch(m, (0.6, 1.4, 0.8), 0.8, 0.6, mk)
    seam = M('#3E4446', 0.8)
    for s in (-1, 1):
        f = side_face(s)
        wheel(m, s * 0.86, 0.36, 1.4, 0.36, 0.24, seg=14, tyre=tyre)
        if s < 0:
            # blown tyre on a rusty rim, with a strut and spring showing above it
            x = -(W + 0.04)
            m.beam(IRON, (x, 0.4, -1.4), (x, 0.75, -1.38), 0.05, 0.08)
            m.tube(CHROME, [(x + 0.03 * math.cos(t), 0.58 + 0.14 * t / 18, -1.39 + 0.1 * math.sin(t)) for t in np.linspace(0, 18, 19)], 0.022, seg=4)
            wheel(m, s * 0.86, 0.3, -1.4, 0.36, 0.24, seg=14, rim=RUSTY, flat=0.84, tyre=tyre)
        else:
            wheel(m, s * 0.86, 0.32, -1.4, 0.36, 0.24, seg=14, flat=0.9, tyre=tyre)
        for z in (-0.9, 0.2, 0.9):
            rect(m, seam, (s * (W + 0.006), 0.66, z), 0.025, 0.48, f)
        rect(m, CHROME, (s * (W + 0.01), 0.62, 0.0), 1.8, 0.04, f)
        rect(m, IRON_D, (s * (W + 0.012), 0.84, 0.02), 0.16, 0.04, f)
        rect(m, IRON_D, (s * (W + 0.012), 0.84, 0.74), 0.16, 0.04, f)
        m.box(paint, (s * 0.88, 1.06, -0.85), (0.18, 0.1, 0.1))
        # tail lamps
        m.box(M('#8E3E34', 0.4), (s * 0.55, 0.76, 2.22), (0.38, 0.14, 0.05))
    rect(m, CREAM, (0, 0.7, 2.228), 0.4, 0.14)
    bumper(m, trim, 2.2, 1, 0.9, 0.26, 0.58)
    m.cyl(IRON, (0.5, 0.26, 2.2), 0.05, 0.3, rot=(90, 0, 0), seg=8)
    # hazard chevrons on the boot lid so the obstacle reads from above
    rect(m, HAZ, (0, 1.005, 1.82), 1.3, 0.4, '+y')
    m.stripes(HAZ_K, (0, 1.01, 1.82), 1.3, 0.4, 5, rot=(-90, 0, 0))
    dust(m, 0.6, 0.4, 0.12)
    return fit(settle(m), 1.98, 2.2, 8)


def wreck_truck():
    """Burnt-out tanker truck used as a lane divider. Nose toward -Z."""
    m = Model('wreck_truck', scale=0.8)
    paint = body_paint('#8C6A5C', rough=0.6, metal=0.25)
    tank = body_paint('#8E8A80', rough=0.6, metal=0.3)
    mk = m.mark()
    # chassis
    for s in (-1, 1):
        m.box(IRON_D, (s * 0.45, 0.62, 0.1), (0.14, 0.22, 7.0))
    m.box(VOID, (0, 0.6, 1.0), (1.3, 0.2, 4.6), skip=('+y',))
    # hood and cab
    loft(m, paint, [(-3.65, 0.62, 0.7, 1.3), (-3.5, 0.7, 0.65, 1.42), (-2.6, 0.74, 0.65, 1.5)], c=0.16, crown=0.04)
    for s in (-1, 1):
        loft(m, paint, [(-3.55, 0.2, 0.85, 1.0), (-3.3, 0.24, 0.95, 1.18), (-2.8, 0.24, 0.95, 1.18), (-2.55, 0.24, 0.7, 1.1)], c=0.08, x=s * 0.74)
    loft(m, paint, [(-2.7, 0.92, 0.7, 1.5), (-1.5, 0.92, 0.7, 1.5)], c=0.1, crown=0.0)
    cabin(m, paint, GLASS, 1.48, 2.02, 0.88, 0.8, (-2.68, -1.52), (-2.45, -1.55), (), broken=[(-1, 0.15, 0.85)], post=0.09)
    m.box(paint, (0, 1.75, -1.53), (1.6, 0.55, 0.06))
    dent(m, (0.6, 1.3, -3.6), 1.0, (-0.1, -0.12, 0.22), mk)
    # tank
    tk = m.mark()
    zs = [-1.25, -1.15, -0.95, 0.0, 1.0, 2.0, 3.1, 3.3, 3.4]
    rs = [0.3, 0.75, 1.0, 1.0, 1.0, 1.0, 1.0, 0.75, 0.3]
    m.tube(tank, [(0, 1.42, z) for z in zs], [(0.94 * r, 0.66 * r) for r in rs], seg=16, cap='flat', smooth=60)
    dent(m, (-0.95, 1.5, 1.1), 0.9, (0.12, 0, 0), tk)
    for z in (-0.6, 0.4, 1.7, 2.6):
        m.tube(IRON, [(0, 1.42, z - 0.04), (0, 1.42, z + 0.04)], [(0.955, 0.675)] * 2, seg=16, cap='flat')
    for z in (-0.5, 1.2, 2.8):
        m.box(IRON_D, (0, 0.8, z), (1.3, 0.2, 0.2))
    weather(m, [paint, tank], 0.6, 1.0, mk, 0.2)
    scorch(m, (0.3, 1.4, -3.0), 1.8, 0.85, mk)
    scorch(m, (-0.6, 1.8, 1.0), 1.5, 0.6, mk)
    # top walkway and hatches
    m.box(IRON, (0, 2.08, 1.0), (0.4, 0.05, 3.6))
    for z in (-0.2, 1.0, 2.1):
        m.cyl(IRON_D, (0, 2.12, z), 0.22, 0.1, seg=10)
    # hazard band across the tank crown
    for i in range(8):
        x0 = -0.72 + i * 0.18
        P = [(x, 1.42 + 0.68 * math.sqrt(1 - (x / 0.96) ** 2), z) for x, z in ((x0, 2.86), (x0 + 0.18, 2.86), (x0 + 0.18, 3.1), (x0, 3.1))]
        m.quad(HAZ if i % 2 else HAZ_K, P, (0, 1, 0))
    # equipment box between cab and tank
    m.box(IRON, (0, 1.05, -1.3), (1.5, 0.6, 0.4))
    # wheels and running gear
    for s in (-1, 1):
        wheel(m, s * 0.82, 0.48, -3.05, 0.48, 0.3, rim=IRON, flat=0.92 if s > 0 else 1)
        for z in (1.9, 2.95):
            wheel(m, s * 0.82, 0.48, z, 0.48, 0.32, rim=IRON)
        m.box(IRON_D, (s * 0.8, 1.0, 2.42), (0.36, 0.05, 2.2))
        m.box(TYRE, (s * 0.8, 0.5, 3.52), (0.34, 0.6, 0.03))
        m.cyl(CHROME, (s * 0.75, 0.62, -0.6), 0.22, 1.0, rot=(90, 0, 0), seg=10)
        m.cyl(IRON, (s * 0.8, 1.4, -1.42), 0.07, 1.5, seg=6)
        m.box(IRON_D, (s * 0.93, 0.55, -2.0), (0.1, 0.06, 0.6))
        rect(m, VOID, (s * 0.926, 1.1, -1.75), 0.03, 0.7, side_face(s))
        rect(m, CHROME, (s * 0.928, 1.35, -1.9), 0.16, 0.04, side_face(s))
        m.box(M('#B8B4A8', 0.3) if s < 0 else VOID, (s * 0.74, 0.95, -3.57 + (0.15 if s > 0 else 0)), (0.24, 0.14, 0.05))
        m.box(M('#8E3E34', 0.4), (s * 0.7, 0.95, 3.62), (0.2, 0.1, 0.04))
    rect(m, VOID, (0, 1.02, -3.66), 0.8, 0.46, '-z')
    for x in (-0.3, -0.15, 0, 0.15, 0.3):
        rect(m, CHROME, (x, 1.02, -3.668), 0.04, 0.42, '-z')
    m.box(IRON, (0, 0.6, -3.68), (1.9, 0.26, 0.18), 0.04, rot=(0, 4, -3))
    # rear ladder and hazard bar
    for x in (-0.22, 0.22):
        m.box(IRON, (x, 1.45, 3.45), (0.05, 1.3, 0.05))
    for y in (1.0, 1.3, 1.6, 1.9):
        m.box(IRON, (0, y, 3.45), (0.44, 0.04, 0.04))
    m.box(IRON_D, (0, 0.75, 3.55), (1.9, 0.5, 0.1))
    m.box(HAZ, (0, 0.72, 3.62), (1.9, 0.34, 0.08))
    m.stripes(HAZ_K, (0, 0.72, 3.665), 1.9, 0.34, 7)
    m.stripes(HAZ_K, (0, 0.895, 3.62), 1.9, 0.08, 7, rot=(-90, 0, 0))
    # warning diamond on the tank sides
    for s in (-1, 1):
        with m.at((s * 0.955, 1.42, 2.15), (0, 90 * s, 0)):
            m.quad(HAZ, [(0, -0.2, 0), (0.2, 0, 0), (0, 0.2, 0), (-0.2, 0, 0)], (0, 0, 1))
            m.quad(HAZ_K, [(0, -0.1, 0.006), (0.1, 0, 0.006), (0, 0.1, 0.006), (-0.1, 0, 0.006)], (0, 0, 1))
    dust(m, 0.9, 0.4, 0.12)
    return fit(settle(m), 1.98, 2.18, 7.95)


# ====================================================================== hazards

def thorn(m, base, tip, r, mat, tipmat, n=4):
    """Faceted spike with a contrasting point."""
    base, tip = np.asarray(base, float), np.asarray(tip, float)
    d = unit(tip - base)
    a = unit(np.cross(d, [0.3, 0.1, 1]))
    b = np.cross(d, a)
    ang = np.arange(n) * 2 * math.pi / n + math.pi / 4
    ring = np.cos(ang)[:, None] * a + np.sin(ang)[:, None] * b
    mid = base + (tip - base) * 0.5
    V = np.vstack([base + ring * r, mid + ring * r * 0.55, tip])
    T1, T2 = [], []
    for i in range(n):
        j = (i + 1) % n
        T1 += [(i, j, n + j), (i, n + j, n + i)]
        T2 += [(n + i, n + j, 2 * n)]
    T = np.array(T1 + T2)
    fn, _ = face_normals(V, T)
    o = V[T].mean(1) - base
    o -= (o @ d)[:, None] * d
    flip = (fn * o).sum(1) < 0
    T[flip] = T[flip][:, ::-1]
    m.emit(V, T, mat, 0, closed=False, fmat=[mat] * len(T1) + [tipmat] * len(T2))


def tooth(m, base, tip, w, h, mat, tipmat):
    """Deep diamond-section spike with a bright ridge, for forward-facing teeth."""
    base, tip = np.asarray(base, float), np.asarray(tip, float)
    d = unit(tip - base)
    a = np.array([1.0, 0, 0])
    b = unit(np.cross(a, d))
    if b[1] < 0:
        b = -b
    ring = np.array([a * w, b * h, -a * w, -b * h * 0.8])
    mid = base + (tip - base) * 0.55
    V = np.vstack([base + ring, mid + ring * 0.55, tip])
    T, F = [], []
    for i in range(4):
        j = (i + 1) % 4
        side = mat if i < 2 else mat.dark(0.6)
        T += [(i, j, 4 + j), (i, 4 + j, 4 + i), (4 + i, 4 + j, 8)]
        F += [side, side, tipmat if i < 2 else tipmat.dark(0.75)]
    T = np.array(T)
    fn, _ = face_normals(V, T)
    o = V[T].mean(1) - base
    o -= (o @ d)[:, None] * d
    flip = (fn * o).sum(1) < 0
    T[flip] = T[flip][:, ::-1]
    m.emit(V, T, mat, 0, closed=False, fmat=F)


def spikes():
    """Spike strip across one lane."""
    m = Model('spikes', scale=0.4)
    frame = steel('#3A3C40', metal=0.5)
    blade = M('#5C626A', 0.4, 0.6, tex=METAL)
    point = M('#F2EEE6', 0.3, 0.4)
    red = M('#E0402E', 0.4, emit=0.35)
    # base plate with ramped edges
    prof = [(-0.5, 0), (0.5, 0), (0.5, 0.03), (0.34, 0.1), (-0.34, 0.1), (-0.5, 0.03)]
    m.side(frame, 0, prof, 2.36)
    # hazard ramps front and back
    for f in (1, -1):
        ang = math.degrees(math.atan2(0.07, 0.16))
        with m.at((0, 0.068, f * 0.422), (0, 0 if f > 0 else 180, 0)):
            with m.at(rot=(-(90 - ang), 0, 0)):
                rect(m, HAZ, (0, 0, 0.004), 2.1, 0.17)
                m.stripes(HAZ_K, (0, 0, 0.01), 2.1, 0.17, 9, slant=1.0)
    # cross rails
    for z in (-0.17, 0.15):
        m.box(HAZ_R, (0, 0.115, z), (2.12, 0.04, 0.26), skip=('-y',))
    # two staggered rows of spikes leaning toward the oncoming squad
    for row, z in enumerate((0.15, -0.17)):
        n = 7 if row == 0 else 6
        for i in range(n):
            x = (i - (n - 1) / 2) * 0.31
            h = 0.46 if row == 0 else 0.52
            thorn(m, (x, 0.12, z), (x, h, z + 0.16), 0.13, blade, point, n=4)
    # end housings with lamps
    for s in (-1, 1):
        m.hull(frame, [octo(0, 0.12, -0.52, 0.52, 0.05, s * 1.18), octo(0.16, 0.12, -0.52, 0.52, 0.05, s * 1.18), octo(0.22, 0.08, -0.45, 0.45, 0.04, s * 1.18)])
        m.box(HAZ, (s * 1.18, 0.225, 0), (0.12, 0.02, 0.7), skip=('-y',))
        m.cyl(red, (s * 1.18, 0.27, 0.25), 0.07, 0.08, seg=8)
        m.cyl(red, (s * 1.18, 0.27, -0.25), 0.07, 0.08, seg=8)
    return settle(m)


def barricade():
    """Roadblock across one lane. The spiked face looks toward +Z."""
    m = Model('barricade', scale=0.5)
    conc = M('#A29C92', 0.9, tex=CONCRETE, noise=0.1, grime=0.5)
    frame = steel('#4A4C50')
    blade = M('#8E949A', 0.35, 0.7, tex=METAL)
    lamp = M('#FF4A30', 0.3, emit=0.9)
    # concrete footing
    j = jersey(0.7, 0.75)
    for prof in ([j[0], j[1], j[2], j[3], j[8], j[9]], [j[8], j[3], j[4], j[5], j[6], j[7]]):
        m.hull(conc, [[(x, y, z * k) for z, y in prof] for x, k in ((-1.25, 0.85), (-1.21, 1), (0, 1), (1.21, 1), (1.25, 0.85))])
    m.grime(0.4, '#5A5046', 0.5)
    # steel uprights
    for x in (-1.05, 0, 1.05):
        m.box(frame, (x, 0.95, -0.03), (0.12, 1.5, 0.1), 0.02)
        m.beam(frame, (x, 0.85, -0.05), (x, 0.02, -0.62), 0.08, 0.08)
        m.box(frame, (x, 0.03, -0.6), (0.24, 0.06, 0.24), skip=('-y',))
    # two striped boards
    for y, h in ((1.42, 0.36), (0.98, 0.26)):
        m.box(HAZ_W, (0, y, 0.06), (2.6, h, 0.08), 0.015)
        for f in (1, -1):
            with m.at((0, y, 0.06 + f * 0.05), (0, 0 if f > 0 else 180, 0)):
                for q in (1, -1):
                    with m.at(scale=(q, 1, 1)):
                        m.stripes(HAZ_R, (-0.65, 0, 0), 1.28, h - 0.03, 4, slant=0.8)
    m.stripes(HAZ_R, (0, 1.606, 0.06), 2.56, 0.07, 12, rot=(-90, 0, 0))
    # stop board in the middle
    oc = [(math.cos(a) * 0.34, math.sin(a) * 0.34) for a in np.arange(8) * math.pi / 4 + math.pi / 8]
    m.hull(HAZ_W, [[(x, 1.22 + y, z) for x, y in oc] for z in (0.11, 0.15)])
    m.quad(HAZ_R, [(x * 0.86, 1.22 + y * 0.86, 0.156) for x, y in oc], (0, 0, 1))
    rect(m, HAZ_W, (0, 1.22, 0.162), 0.4, 0.11)
    # forward spikes along the footing
    m.box(frame, (0, 0.4, 0.22), (2.4, 0.26, 0.24))
    point = M('#F2EEE6', 0.3, 0.4)
    for i in range(6):
        x = -1.0 + i * 0.4
        tooth(m, (x, 0.38, 0.3), (x, 0.74, 0.92), 0.16, 0.2, blade.dark(0.75), point)
    # warning lamps
    for x in (-1.05, 1.05):
        m.box(frame, (x, 1.72, -0.05), (0.2, 0.08, 0.2))
        m.cyl(lamp, (x, 1.86, -0.05), 0.11, 0.2, r2=0.09, seg=10, bevel=0.03)
    # sandbags bracing the ends
    bag = M('#A89A78', 0.95, tex=FABRIC, noise=0.1, grime=0.5)
    for s in (-1, 1):
        sandbag(m, bag, (s * 0.55, 0.13, -0.45), (0.6, 0.28, 0.4), s * 8, seg=6)
    return settle(m)


MODELS = [('desert_road', road, None)]
MODELS += [(f'desert_wall{k}', lambda k=k: wall(k), None) for k in range(3)]
MODELS += [(f'desert_mesa{k}', lambda k=k: mesa(k), None) for k in range(4)]
MODELS += [(f'desert_hill{k}', lambda k=k: hill(k), None) for k in range(2)]
MODELS += [('desert_arch', arch, (5.0, 10, True, 0.5))]
MODELS += [('desert_cactus', cactus, (0.6, 10, True, 0.6)), ('desert_rocks', rocks, (0.8, 10, True, 0.7)),
           ('desert_sign', sign, (0.5, 10, True, 0.6)), ('desert_pump', pump, (0.4, 10, True, 0.6)),
           ('desert_bus', bus, (0.8, 10, True, 0.7)), ('wreck_truck', wreck_truck, (0.8, 10, True, 0.7)),
           ('wreck_car', wreck_car, (0.5, 10, True, 0.45)), ('spikes', spikes, (0.3, 8, True, 0.5)),
           ('barricade', barricade, (0.5, 10, True, 0.6))]
