"""Second set of boss meshes. Built facing -Z; the detachable weapon arm (bone 3) is on model -X.
Bones: 0 torso, 1 head, 2 arm on +X, 3 weapon arm on -X, 4 leg on -X, 5 leg on +X.
All three use the standard boss rig (mode 4)."""
import math, random
import numpy as np
from meshkit import (Model, M, Sculpt, hexc, unit, spline, sstep, fbm, octo, lerp,
                     METAL, RUST, FABRIC, SKIN, LEATHER, CONCRETE)
from models_bosses import paint, steel, hazard, joint, hose, cast, scar

EYE = M('#FFD23A', 0.3, emit=1.0)
MOUTH = M('#26100E', 0.9)
TOOTH = M('#EDE2C4', 0.45)
RUB = M('#26282C', 0.75, tex=LEATHER)
BLK = M('#1C1D20', 0.6, tex=METAL)
CHROME = M('#C8CED6', 0.2, 0.9, tex=METAL)
RUSTM = M('#8A4A2C', 0.85, 0.2, tex=RUST, noise=0.2, grime=0.5)


def V3(*a):
    return np.array(a, float)


def frame(o, y, z):
    """Matrix at `o` with +Y along `y` and +Z as close to `z` as possible."""
    y = unit(y)
    z = np.asarray(z, float)
    z = unit(z - y * (z @ y))
    x = np.cross(y, z)
    F = np.eye(4)
    F[:3, 0], F[:3, 1], F[:3, 2], F[:3, 3] = x, y, z, o
    return F


def copy_sculpt(s):
    c = Sculpt(s.res, s.k)
    c.ops = list(s.ops)
    return c


def garment(s, grow, keep, k=0.05):
    """Solid layer `grow` thick over sculpt `s`, trimmed to where keep(P) < 0."""
    g = Sculpt(s.res, s.k)
    for fn, lo, hi, kk, sub in s.ops:
        if not sub:
            g._add(lambda P, fn=fn: fn(P) - grow, lo - grow, hi + grow, kk, False)
    g._add(lambda P: -keep(P), [-1e9] * 3, [1e9] * 3, k, True)
    return g


class Surf:
    """Queries on a sculpt surface, for fitting clothes and armour."""

    def __init__(self, s, reach=3.5):
        self.s, self.reach = s, reach

    def ring(self, y, angs, off=0.0, c=(0, 0)):
        """Points around a vertical axis; angle 0 is +X, 90 is the front (-Z)."""
        a = np.radians(np.asarray(angs, float))
        D = np.stack([np.cos(a), np.zeros_like(a), -np.sin(a)], 1)
        C = np.stack([np.full_like(a, c[0]), np.broadcast_to(y, a.shape), np.full_like(a, c[1])], 1)
        P = cast(self.s, C + D * self.reach, -D)
        return P + self.s.grad(P) * off

    def at(self, x, y, off=0.0, back=False):
        sg = 1 if back else -1
        p = self.s.hit((x, y, sg * 5), (0, 0, -sg), 10.0)
        if abs(p[2]) > 4.9 or self.s.dist(p[None])[0] > 0.1:
            p = self.s.project(np.array([[x, y, sg * 0.5]]), 0, 12)[0]
        return p + self.s.grad(p[None])[0] * off

    def n(self, p):
        return self.s.grad(np.asarray(p, float)[None])[0]

    def loop(self, ctr, up, off=0.0, n=36, span=1.0):
        """Path around the body in the plane through `ctr` spanned by `up` and Z."""
        ctr, up = np.asarray(ctr, float), unit(up)
        th = np.linspace(-math.pi * span, math.pi * span, n)
        D = np.sin(th)[:, None] * np.array([0, 0, -1.]) + np.cos(th)[:, None] * up
        P = cast(self.s, ctr + D * self.reach, -D)
        P = P + self.s.grad(P) * off
        P[1:-1] = (P[:-2] + P[1:-1] * 2 + P[2:]) / 4
        return P, self.s.grad(P)

    def belt(self, m, mat, y0, y1, off=0.1, thick=0.12, n=24, c=(0, 0)):
        ang = np.linspace(0, 360, n + 1)
        B = np.array([self.clear(self.ring(y, ang, off, c), off) for y in (y0, (y0 + y1) / 2, y1)])
        m.shell(mat, B, thick, out=self.s.grad(B.reshape(-1, 3)), wrap=False)
        return B

    def clear(self, P, off):
        """Push points out until they stand `off` above the surface."""
        P = np.array(P, float)
        for _ in range(3):
            d = self.s.dist(P)
            P = P + self.s.grad(P) * np.maximum(off - d, 0)[:, None]
        return P

    def ribbon(self, m, mat, P, w, off, taper=0.0, skirt=0.08):
        """Band lying on the surface along P, with its edges tucked into the body."""
        P = self.clear(P, 0.0)
        N = self.s.grad(P)
        T = unit(np.gradient(P, axis=0))
        S = unit(np.cross(T, N))
        k = np.ones(len(P))
        if taper:
            t = np.linspace(0, 1, len(P))
            k = 0.15 + 0.85 * np.sin(np.pi * t) ** taper
        E = [self.s.project(P + S * (w / 2 * k * sg)[:, None], 0.0, 5) for sg in (-1, 0, 1)]
        G = [self.clear(e, off) for e in E]
        # lift each section to the highest point under it
        for i in range(len(P)):
            lift = max(max(off - self.s.dist(np.array([lerp(G[a][i], G[a + 1][i], 0.5)]))[0] for a in (0, 1)), 0)
            for g in G:
                g[i] = g[i] + N[i] * lift
        # bridge over creases
        for _ in range(2):
            for i in range(3):
                g = G[i].copy()
                g[1:-1] = (G[i][:-2] + G[i][1:-1] * 2 + G[i][2:]) / 4
                G[i] = self.clear(g, off)
        n0, n2 = self.s.grad(E[0]), self.s.grad(E[2])
        rows = [E[0] - n0 * skirt - S * 0.02, G[0], G[1], G[2], E[2] - n2 * skirt + S * 0.02]
        out = np.stack([n0 - S, n0, N, n2, n2 + S], 1)
        m.shell(mat, np.stack(rows, 1), 0, out=out, smooth=60)
        return G[1], N

    def strap(self, m, mat, ctr, up, w, off=0.08, n=40, span=1.0):
        ctr, up = np.asarray(ctr, float), unit(up)
        th = np.linspace(-math.pi * span, math.pi * span, n)
        D = np.sin(th)[:, None] * np.array([0, 0, -1.]) + np.cos(th)[:, None] * up
        return self.ribbon(m, mat, cast(self.s, ctr + D * self.reach, -D), w, off)


def tint(m, since, color, fn, mats=None):
    """Blend toward `color` by fn(V, N) in [0, 1]."""
    col = np.array(hexc(color))

    def f(V, N, C):
        w = np.clip(fn(V, N), 0, 1)[:, None]
        return C * (1 - w) + col * w
    m.paint(f, since, mats)


def wrap_path(s, a, b, t0, t1, turns, off=0.05, n=24, reach=1.6, phase=0.0):
    """Helix lying on a limb sculpt between a and b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = unit(b - a)
    u = unit(np.cross(d, [1, 0, 0])); v = np.cross(d, u)
    ts = np.linspace(0, 1, n)
    ang = phase + ts * 2 * math.pi * turns
    D = np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * v
    C = a + (b - a) * (t0 + (t1 - t0) * ts)[:, None]
    P = cast(s, C + D * reach, -D)
    return P + s.grad(P) * off, s.grad(P)


def cable(m, mat, pts, r=0.06, seg=5, sub=2):
    m.tube(mat, pts, r, seg=seg, sub=sub, cap='flat')


def stump(m, c, d, r, dark, mid, light, glow, seed=3, wires=('#C03020', '#D0A020', '#26272A')):
    """Torn mechanical socket left on the torso when the weapon arm breaks off.
    Built along `d` from `c`; keep it inside the arm's shoulder ball."""
    rnd = random.Random(seed)
    F = frame(c, d, (0, 1, 0))
    with m.at(m=F):
        m.lathe(dark, (0, 0, 0), [(r * 0.9, -r * 1.3), (r * 1.2, -r * 0.5), (r * 1.22, -r * 0.12), (r * 1.12, 0), (r * 0.8, r * 0.05)], seg=18, smooth=60)
        m.lathe(mid, (0, 0, 0), [(r * 0.78, 0), (r * 0.74, r * 0.5), (r * 0.62, r * 0.52), (r * 0.55, r * 0.3)], seg=12, smooth=40,
                mats=[mid, light, dark])
        m.cyl(glow, (0, r * 0.4, 0), r * 0.56, r * 0.1, seg=12)
        m.cyl(light, (0, r * 0.5, 0), r * 0.16, r * 0.4, seg=6)
        for i in range(8):
            a = i * math.pi / 4
            m.rivets(light, [(math.cos(a) * r * 0.98, r * 0.02, math.sin(a) * r * 0.98)], r * 0.09, (0, 1, 0))
        for i in range(7):
            a = i * 2 * math.pi / 7 + 0.3
            p = V3(math.cos(a) * r * 0.7, r * 0.45, math.sin(a) * r * 0.7)
            o = V3(math.cos(a), 0, math.sin(a))
            m.spike(RUSTM if i % 2 else light, p, p + o * r * 0.18 + V3(0, r * rnd.uniform(0.25, 0.5), 0), r * 0.15, 4)
    tip = (F @ np.array([0, r * 0.45, 0, 1]))[:3]
    dd = unit(d)
    for i, col in enumerate(wires):
        k = (i - 1) * r * 0.3
        a = tip + V3(0, -r * 0.2, k)
        b = tip + dd * r * 0.35 + V3(0, -r * (1.0 + 0.25 * i), k * 1.8 - r * 0.2)
        hose(m, M(col, 0.6, tex=LEATHER), a, tip + dd * r * (0.9 + 0.2 * i) + V3(0, -r * 0.3, k * 2.2), b, r * 0.07, 5, 6)
        m.ball(glow, b, r * 0.1, seg=6, rings=4)


def fist(m, mat, W, d, s, palm, tris=700, fmat=None):
    """Clenched fist beyond wrist W along d. `s` scales a fist about 1.2 m across."""
    W, d = np.asarray(W, float), unit(d)
    Y = np.asarray(palm, float)
    Y = unit(Y - d * (Y @ d))
    X = np.cross(d, Y)
    if X[2] < 0:
        X = -X
    fc = W + d * 0.5 * s
    P = lambda x, y, z: fc + (X * x + Y * y + d * z) * s
    F = Sculpt(0.05 * s, 0.08 * s)
    F.limb(W - d * 0.1 * s, fc, 0.46 * s, 0.52 * s, k=0.1 * s)
    F.ball(fc, tuple(np.array([0.6, 0.55, 0.56]) * s), k=0.12 * s)
    F.limb(P(-0.42, -0.1, 0.3), P(0.42, -0.1, 0.3), 0.36 * s, k=0.1 * s)
    for i in range(4):
        o = -0.45 + i * 0.3
        F.limb(P(o, -0.3, 0.45), P(o, 0.15, 0.62), 0.17 * s, 0.17 * s, k=0.03 * s)
        F.limb(P(o, 0.15, 0.62), P(o, 0.48, 0.35), 0.17 * s, 0.15 * s, k=0.03 * s)
    F.limb(P(-0.5, 0.2, 0), P(-0.5, 0.55, 0.2), 0.2 * s, 0.18 * s, k=0.06 * s)
    F.limb(P(-0.5, 0.55, 0.2), P(-0.1, 0.65, 0.25), 0.18 * s, 0.15 * s, k=0.04 * s)
    m.sculpt(mat, F, tris, fmat=None if fmat is None else (lambda C: [fmat((q - fc) @ d / s) for q in C]))
    return P


def claw(m, mat, nail, W, d, s, palm, n=3, spread=0.42, length=1.0, curl=0.5, web=None):
    """Open clawed hand. Fingers fan across the palm and curl toward it."""
    W, d = np.asarray(W, float), unit(d)
    Y = np.asarray(palm, float)
    Y = unit(Y - d * (Y @ d))
    X = np.cross(d, Y)
    if X[2] < 0:
        X = -X
    pc = W + d * 0.35 * s
    with m.at(m=frame(pc, d, Y)):
        m.ball(mat, (0, 0, 0), (0.5 * s, 0.48 * s, 0.32 * s), seg=10, rings=7)
    mids = []
    for i in range(n):
        o = (i - (n - 1) / 2) / max(1, (n - 1) / 2)
        k0 = pc + X * o * 0.3 * s + d * 0.25 * s
        fd = unit(d + X * o * spread)
        L = length * s * (1 - 0.12 * abs(o))
        k1 = k0 + fd * L * 0.5
        k2 = k1 + unit(fd + Y * curl) * L * 0.4
        k3 = k2 + unit(fd * 0.5 + Y * (curl + 0.6)) * L * 0.4
        m.tube(mat, [k0, k1, k2], [0.17 * s, 0.14 * s, 0.1 * s], seg=7, sub=2, cap='round')
        m.tube(nail, [k2, lerp(k2, k3, 0.5) - Y * 0.03 * s, k3], [0.1 * s, 0.065 * s, 0.01 * s], seg=6, cap='flat', cap1='tip')
        mids.append((k0, k1))
    if web is not None:
        for (a0, a1), (b0, b1) in zip(mids[:-1], mids[1:]):
            mid = (a1 + b1) / 2 - d * 0.18 * s
            m.shell(web, np.array([[a0, (a0 + b0) / 2, b0], [a1, mid, b1]]), 0.03 * s, out=-Y)
    t0 = pc - X * 0.35 * s + Y * 0.1 * s
    t1 = t0 + unit(-X + d * 0.8 + Y * 0.4) * 0.45 * s
    t2 = t1 + unit(d + Y * 0.8) * 0.35 * s
    m.tube(mat, [t0, t1, t2], [0.17 * s, 0.13 * s, 0.1 * s], seg=7, sub=2)
    m.spike(nail, t2, t2 + unit(d * 0.5 + Y) * 0.3 * s, 0.1 * s, 6)
    return pc


def brute_arm(S, E, W, k=1.0, side=1, res=0.07):
    """Muscled upper arm and forearm."""
    S, E, W = (np.asarray(p, float) for p in (S, E, W))
    o = lambda x, y, z: V3(x * side, y, z) * k
    A = Sculpt(res, 0.2 * k)
    A.ball(S, tuple(np.array([0.82, 0.82, 0.85]) * k))
    for dz in (-0.42, 0, 0.42):
        A.muscle(S + o(0.1, 0.68, dz), S + o(0.72, -0.72, dz * 0.4 - 0.1), 0.37 * k, 0.4 * k, ref=(1, 0, 0), k=0.12 * k)
    A.limb(S, E, 0.6 * k, 0.5 * k)
    A.muscle(S + o(0.2, -0.5, -0.45), E + o(0, 0.05, -0.35), 0.44 * k, 0.44 * k, k=0.12 * k)
    A.muscle(S + o(0.3, -0.3, 0.45), E + o(0.05, 0.0, 0.35), 0.44 * k, 0.42 * k, k=0.12 * k)
    A.ball(E + o(0, -0.1, 0.3), 0.3 * k, k=0.12 * k)
    A.limb(E, W, 0.54 * k, 0.47 * k)
    A.muscle(E + o(0.2, 0.2, -0.2), W + o(0.2, 0.1, -0.1), 0.47 * k, 0.44 * k, ref=(1, 0, 0), k=0.12 * k)
    A.muscle(E + o(-0.25, 0.0, 0.1), W + o(-0.15, 0.1, 0.0), 0.44 * k, 0.42 * k, ref=(1, 0, 0), k=0.12 * k)
    return A


def cuff(m, mat, a, b, r, w, seg=12, lip=None):
    """Band around the axis through a toward b."""
    with m.along(a, b):
        m.lathe(mat, (0, 0, 0), [(r * 0.85, -w / 2), (r, -w / 2 + w * 0.12), (r, w / 2 - w * 0.12), (r * 0.85, w / 2)], seg=seg, smooth=40)
        if lip is not None:
            m.lathe(lip, (0, 0, 0), [(r * 1.01, -w * 0.15), (r * 1.05, 0), (r * 1.01, w * 0.15)], seg=seg, cap=False, smooth=60)


def lamp(m, housing, glow, p, n, r, seg=10):
    """Round lamp seated at p and facing n."""
    with m.along(p, np.asarray(p) + unit(n)):
        m.lathe(housing, (0, 0, 0), [(r * 1.2, -r * 0.6), (r * 1.25, r * 0.2), (r * 1.1, r * 0.35), (r * 0.9, r * 0.3)], seg=seg, smooth=40)
        m.lathe(glow, (0, 0, 0), [(r * 0.95, r * 0.3), (r * 0.7, r * 0.5), (0, r * 0.6)], seg=seg, cap=False, smooth=80)


def girder(m, mat, a, b, w, h, n=5, chord=0.12, lace=0.07, ref=(0, 1, 0), lace_mat=None):
    """Rectangular lattice girder. `w` spans `ref`, `h` the other axis."""
    lace_mat = lace_mat or mat
    L = float(np.linalg.norm(np.subtract(b, a)))
    C = [(-w, -h), (w, -h), (w, h), (-w, h)]
    P = lambda i, t: (C[i % 4][0], L * t, C[i % 4][1])
    with m.along(a, b, ref):
        for i in range(4):
            m.beam(mat, P(i, 0), P(i, 1), chord)
            for k in range(n):
                j = (i + k) % 2
                m.beam(lace_mat, P(i + j, k / n), P(i + 1 - j, (k + 1) / n), lace)
            for t in (0, 1):
                m.beam(mat, P(i, t), P(i + 1, t), chord * 0.9)


def rescale(m, since, c, k, to=None):
    """Scale the geometry built since `since` about `c` and move it to `to`."""
    c = np.asarray(c, float)
    to = c if to is None else np.asarray(to, float)
    m.deform(lambda V: (V - c) * k + to, since)


def advance(m, dz):
    """Shift the whole model, pivots included, toward the camera."""
    m.deform(lambda V: V - [0, 0, dz])
    m.pivots = [(x, y, z - dz) for x, y, z in m.pivots]


def ground_clamp(m):
    m.deform(lambda V: np.column_stack([V[:, 0], np.maximum(V[:, 1], 0), V[:, 2]]))


# ====================================================================== Dredger

def bucket(m, body, lip, inside, tooth, w=1.0, L=0.62, D=0.5, teeth=3):
    """Dredge bucket. The chain runs along +Y, the scoop opens toward +Y and bulges toward +X."""
    # side profile (out, along)
    prof = [(0.08, -L * 0.5), (D * 0.45, -L * 0.4), (D * 0.8, -L * 0.1), (D * 0.97, L * 0.22), (D, L * 0.5)]
    G = []
    for i, (o, y) in enumerate(prof):
        t = i / (len(prof) - 1)
        hw = w / 2 * (0.78 + 0.22 * t)
        G.append([(0.0, y, -hw), (o * 0.8, y, -hw), (o, y, -hw * 0.65), (o, y, hw * 0.65), (o * 0.8, y, hw), (0.0, y, hw)])
    G = np.array(G)
    out = G * [1, 0, 1]
    out[..., 1] -= 0.15
    m.shell(body, G, 0.07, out=out, inner=inside)
    m.box(inside, (0.02, 0, 0), (0.08, L, w * 0.8))
    m.box(lip, (D - 0.03, L * 0.5 - 0.03, 0), (0.14, 0.14, w * 0.75))
    for k in range(teeth):
        z = (k - (teeth - 1) / 2) * w * 0.26
        m.box(tooth, (D - 0.03, L * 0.5 + 0.1, z), (0.1, 0.16, 0.18), taper=(0.5, 0.6))


def barnacles(m, mat, s, pts, r=0.1, seed=1):
    rnd = random.Random(seed)
    for p in pts:
        p = s.project(np.asarray(p, float)[None], 0, 6)[0]
        n = s.grad(p[None])[0]
        k = r * rnd.uniform(0.7, 1.3)
        with m.along(p, p + n):
            m.lathe(mat, (0, 0, 0), [(k * 1.1, -k * 0.6), (k, 0), (k * 0.6, k * 0.55), (k * 0.35, k * 0.4)], seg=6, smooth=40)


# ====================================================================== Dredger

def dredger():
    m = Model('dredger', scale=0.9)
    skin = M('#3F8C80', 0.38, tex=SKIN, noise=0.12, grime=0.8)
    fin = M('#D9683A', 0.5, tex=SKIN, noise=0.12, grime=0.5)
    fin_d = M('#2F5F66', 0.45, tex=SKIN, noise=0.1)
    nail = M('#E6DCC0', 0.4)
    hullr = paint('#C23A2A', rough=0.5, metal=0.2, wear=0.6, wear_c='#8A5A40')
    cream = paint('#E2D6B8', rough=0.5, metal=0.15, wear=0.6, wear_c='#8A5A40')
    brass = steel('#C8963A', rough=0.32, metal=0.75, wear=0.4)
    iron = steel('#555C62', metal=0.55)
    iron_d = steel('#35393E', metal=0.5)
    iron_l = steel('#9AA2A8', rough=0.3, metal=0.7)
    bkt = paint('#E08A2A', rough=0.5, metal=0.25, wear=0.6, wear_c='#8A5A40')
    mud = M('#5A4A3A', 0.9, tex=CONCRETE)
    barn = M('#CFC8B4', 0.8, tex=CONCRETE, noise=0.1)
    glow = M('#FF9A2A', 0.3, emit=1.0)
    aqua = M('#5CF0D0', 0.3, emit=0.9)
    rope = M('#B89A68', 0.9, tex=FABRIC, noise=0.1)

    def amphib(since, front_k=1.0):
        # pale belly on forward and downward faces, dark mottled back
        tint(m, since, '#D8C890', lambda V, N: sstep(0.15, 0.75, -N[:, 2] * front_k - N[:, 1] * 0.5 + (fbm(V * 1.3) - 0.5) * 0.5) * 0.9, [skin])
        tint(m, since, '#24505E', lambda V, N: sstep(0.1, 0.8, N[:, 2] + N[:, 1] * 0.6) * 0.7, [skin])
        m.blotch('#1F3E4A', 0.55, 2.2, 0.6, since, [skin])

    hip = 2.1
    # ---------------------------------------------------------------- legs
    for s, b in ((-1, 4), (1, 5)):
        m.bone(b, (s * 1.05, hip, 0.1))
        with m.mirror(s):
            H, K, A = V3(1.05, hip, 0.1), V3(1.45, 1.3, -0.35), V3(1.4, 0.45, 0.05)
            L = Sculpt(0.08, 0.2)
            L.limb(H, K, 0.78, 0.6)
            L.muscle(H + [0.2, 0.3, -0.2], K + [0.1, 0.0, -0.2], 0.6, 0.55, k=0.15)
            L.ball(K + [0, 0, -0.3], (0.36, 0.34, 0.3), k=0.12)
            L.limb(K, A, 0.55, 0.45)
            L.muscle(K + [0, 0, 0.3], A + [0, 0.1, 0.35], 0.48, 0.45, k=0.15)
            L.ball(A + [0.05, -0.2, -0.25], (0.62, 0.3, 0.75), k=0.15)
            toes = []
            for k in (-1, 0, 1):
                t0 = A + [0.05 + k * 0.3, -0.22, -0.6]
                t1 = A + [0.1 + k * 0.62, -0.3, -1.35 + abs(k) * 0.2]
                L.limb(t0, t1, 0.24, 0.16, k=0.08)
                toes.append((t0, t1))
            L.cut((0, -1, 0), 0.0)
            mk = m.mark()
            m.sculpt(skin, L, 600)
            amphib(mk, 0.6)
            for t0, t1 in toes:
                dd = unit(t1 - t0)
                m.tube(nail, [t1, t1 + dd * 0.2 + [0, 0.0, 0], t1 + dd * 0.38 + [0, -0.12, 0]], [0.14, 0.1, 0.02], seg=6, cap='flat', cap1='tip')
            for (a0, a1), (b0, b1) in zip(toes[:-1], toes[1:]):
                m.shell(fin, np.array([[a0, (a0 + b0) / 2, b0], [a1 - [0, 0.05, 0], (a1 + b1) / 2 + [0, -0.08, 0.3], b1 - [0, 0.05, 0]]]), 0.05, out=(0, 1, 0))
            # bolted shackle on the ankle
            c = lerp(K, A, 0.55)
            cuff(m, iron, c, A, 0.66, 0.36, 12, lip=brass)
            if s < 0:
                # riveted hull plate strapped over the knee
                with m.at(K + [0.05, 0.1, -0.55], (15, -10, 0)):
                    m.prism(hullr, (0, 0, 0), [(-0.45, 0.4), (0.45, 0.45), (0.55, -0.1), (0.2, -0.5), (-0.25, -0.48), (-0.55, -0.1)], 0.2, bevel=0.05)
                    m.rivets(iron_l, [(-0.32, 0.28, -0.1), (0.32, 0.3, -0.1), (0, -0.35, -0.1)], 0.07)
                cuff(m, rope, K + [0, 0.05, 0], A, 0.66, 0.14, 12)
            else:
                barnacles(m, barn, L, [K + [0.6, 0.3, -0.2], K + [0.55, 0.5, 0.1], K + [0.65, 0.1, 0.15], K + [0.5, 0.65, -0.25]], 0.12, 4)

    # ---------------------------------------------------------------- torso
    m.bone(0, (0, hip, 0))
    T = Sculpt(0.09, 0.35)
    T.ball((0, 2.3, 0.1), (1.6, 0.85, 1.2))
    T.ball((0, 3.2, -0.3), (1.85, 1.35, 1.45))          # gut
    T.ball((0, 4.3, 0.0), (2.05, 1.25, 1.45))
    T.ball((0, 5.15, 0.55), (1.7, 1.0, 1.25))           # hump
    T.muscle((0.4, 5.6, 0.1), (1.9, 4.9, 0.0), 0.6, 0.5, ref=(0, 1, 0), k=0.25, mirror=True)
    T.muscle((0.15, 4.35, -1.25), (1.6, 4.55, -0.9), 0.55, 0.42, k=0.14, mirror=True)
    T.limb((0, 4.8, -0.4), (0, 5.3, -0.9), 0.85, 0.75, k=0.25)
    # stubby tail
    T.limb((0, 2.4, 1.0), (0, 1.7, 1.9), 0.6, 0.35, k=0.25)
    T.limb((0, 1.7, 1.9), (0.2, 1.35, 2.4), 0.35, 0.15, k=0.15)
    core = copy_sculpt(T)
    T.ball((1.9, 4.55, 0), 0.8, k=0.25)
    T.ball((-1.8, 4.6, 0), 0.8, k=0.3)
    mk = m.mark()
    m.sculpt(skin, T, 1900)
    amphib(mk)
    S = Surf(core, 4.0)
    # belly folds
    for i, y in enumerate((2.75, 3.15, 3.55)):
        w = 34 - abs(i - 1) * 6
        P = S.ring(y + 0.0, np.linspace(90 - w, 90 + w, 9), 0.0, (0, -0.2))
        P[:, 1] -= 0.12 * np.sin(np.linspace(0, math.pi, 9))
        m.tube(M('#B0A070', 0.5, tex=SKIN), P, [0.03, 0.07, 0.09, 0.1, 0.1, 0.1, 0.09, 0.07, 0.03], seg=5, cap='flat')

    # heavy harness belt with a brass porthole buckle
    S.belt(m, iron_d, 2.35, 2.75, 0.2, 0.28, 28)
    p = S.at(0, 2.55, 0.24)
    m.torus(brass, p, 0.36, 0.1, rot=(90, 0, 0), seg=14, sides=6)
    m.cyl(iron_d, p + [0, 0, 0.05], 0.36, 0.12, rot=(90, 0, 0), seg=12)
    m.cyl(aqua, p + [0, 0, -0.02], 0.26, 0.05, rot=(90, 0, 0), seg=12)
    m.box(brass, p + [0, 0, -0.06], (0.6, 0.06, 0.05))
    m.box(brass, p + [0, 0, -0.06], (0.06, 0.6, 0.05))
    for a in (50, 130, 10, 170):
        q = S.ring(2.55, [a], 0.22)[0]
        m.box(brass, q, (0.3, 0.46, 0.14), 0.04, rot=(0, a - 90, 0))

    # hull plating fused over the weapon side of the chest
    def plate(P):
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        edge = x + 0.75 + 0.25 * (y - 4.3) + 0.06 * np.sin(y * 9)
        return np.maximum.reduce([edge, 3.35 + 0.2 * np.maximum(z, 0) - y, y - 5.35, z - 1.0])
    PG = garment(T, 0.14, plate, 0.04)
    m.sculpt(hullr, PG, 700)
    m.sculpt(cream, garment(T, 0.18, lambda P: np.maximum(plate(P) + 0.03, np.abs(P[:, 1] - 4.5) - 0.12), 0.0), 240)
    PS = Surf(PG, 4.0)
    # flesh grown over the plate's front edge
    ys = np.linspace(3.5, 5.1, 7)
    lip = [S.at(-0.75 - 0.25 * (y - 4.3) - 0.06 * math.sin(y * 9), y, 0.06) for y in ys]
    mk2 = m.mark()
    m.tube(skin, lip, [0.08, 0.18, 0.15, 0.2, 0.16, 0.17, 0.08], seg=7, sub=2)
    amphib(mk2)
    for y in (3.7, 4.1, 4.9):
        for a in (128, 150, 172, 194):
            q = PS.ring(y, [a], 0.0, (0, 0.1))[0]
            if plate(q[None])[0] < -0.12:
                m.rivets(iron_l, [q], 0.09, PS.n(q))
    m.stain((-1.6, 4.3, -0.6), 1.6, '#7A6A58', 0.5, mk, [skin])

    # gill slits on the free flank
    for i in range(3):
        y = 3.75 - i * 0.3
        P = S.ring(y, np.linspace(18, 48, 6), 0.0, (0, 0))
        m.tube(M('#7A2A2A', 0.5), P, [0.03, 0.08, 0.09, 0.09, 0.08, 0.03], seg=5, cap='flat')
    barnacles(m, barn, T, [(1.3, 5.6, -0.3), (1.5, 5.5, 0.1), (1.1, 5.8, 0.2), (1.6, 5.3, -0.5), (-1.2, 3.0, -1.3), (-1.4, 3.15, -1.1)], 0.14, 2)

    # dorsal fin along the spine, behind the head
    base = [core.hit((0, 9, z), (0, -1, 0)) for z in (0.0, 0.45, 0.9, 1.3)] + [core.hit((0, 5.2, 5), (0, 0, -1))]
    hts = [0.85, 1.28, 1.28, 1.0, 0.65]
    dirs = [unit(V3(0, 1, 0.15 + 0.3 * i)) for i in range(5)]
    tips = [b + d * h for b, d, h in zip(base, dirs, hts)]
    for b, t in zip(base, tips):
        m.tube(fin_d, [b - [0, 0.2, 0], lerp(b, t, 0.5), t + (t - b) * 0.12], [0.13, 0.09, 0.02], seg=6, cap='flat', cap1='tip')
    rows = [[], [], []]
    for i in range(4):
        for f in (0, 0.5):
            b = base[i] + (base[i + 1] - base[i]) * f - [0, 0.15, 0]
            t = tips[i] + (tips[i + 1] - tips[i]) * f
            if f:
                t = b + (t - b) * 0.78
            rows[0].append(b); rows[1].append(lerp(b, t, 0.5)); rows[2].append(t)
    rows[0].append(base[4] - [0, 0.15, 0]); rows[1].append(lerp(base[4], tips[4], 0.5)); rows[2].append(tips[4])
    mk3 = m.mark()
    m.shell(fin, np.array(rows), 0.06, out=(1, 0, 0))
    m.gradient(5.6, 7.5, 0.7, 1.25, mk3)

    # dredge pump on the back with a discharge pipe over the free shoulder
    pc = V3(0.75, 4.4, 1.6)
    m.box(iron_d, pc + [-0.5, -0.1, -0.3], (2.7, 1.6, 1.1), 0.12)
    m.cyl(hullr, pc + [0, 0, 0.35], 0.78, 0.6, rot=(90, 0, 0), seg=16, bevel=0.1)
    m.cyl(brass, pc + [0, 0, 0.68], 0.4, 0.14, rot=(90, 0, 0), seg=12, bevel=0.04)
    m.cyl(glow, pc + [0, 0, 0.76], 0.2, 0.05, rot=(90, 0, 0), seg=10)
    m.rivets(iron_l, [pc + [math.cos(i * 0.785) * 0.6, math.sin(i * 0.785) * 0.6, 0.65] for i in range(8)], 0.07, (0, 0, 1))
    pipe = [pc + [0.3, 0.5, 0.35], V3(1.35, 5.7, 1.9), V3(1.7, 6.6, 1.4), V3(1.9, 6.85, 0.6), V3(1.95, 6.75, 0.0)]
    m.tube(cream, pipe, 0.3, seg=10, sub=2, cap='flat')
    sp = spline(pipe, 2)
    for i in (2, 5):
        cuff(m, hullr, sp[i], sp[i + 1], 0.37, 0.18, 10)
    nd = unit(sp[-1] - sp[-2])
    with m.along(sp[-1] - nd * 0.1, sp[-1] + nd):
        m.lathe(hullr, (0, 0, 0), [(0.32, 0), (0.46, 0.35), (0.5, 0.5), (0.4, 0.5), (0.3, 0.2)], seg=12, smooth=40, mats=[hullr, brass, brass, iron_d])
        m.cyl(aqua, (0, 0.36, 0), 0.36, 0.05, seg=12)
    m.beam(iron_d, (1.3, 5.0, 1.2), (1.8, 6.7, 1.0), 0.22, 0.22)
    # air tank clamped to the pump frame
    m.tube(brass, [(-0.95, 3.85, 2.0), (-0.95, 4.9, 2.0)], 0.38, seg=10, cap='dome')
    for y in (4.05, 4.7):
        cuff(m, iron_d, (-0.95, y, 2.0), (-0.95, y + 1, 2.0), 0.42, 0.16, 10)
        m.box(iron_d, (-0.95, y, 1.7), (0.5, 0.16, 0.6))
    hose(m, RUB, (-0.95, 5.1, 2.0), (-0.8, 5.8, 2.2), pc + [-0.3, 0.5, 0.3], 0.13, 6)

    # stump
    SH = V3(-2.25, 4.6, 0)
    stump(m, SH + [0.0, 0, 0], (-1, -0.1, -0.35), 0.7, iron_d, iron, iron_l, glow)

    # ---------------------------------------------------------------- head
    m.bone(1, (0, 5.15, -0.8))
    hc = V3(0, 5.55, -1.25)
    Hd = Sculpt(0.05, 0.14)
    Hd.ball(hc + [0, 0.1, 0.15], (0.95, 0.62, 0.85))
    Hd.ball(hc + [0, 0.05, -0.45], (0.85, 0.36, 0.6))          # snout
    Hd.ball(hc + [0, -0.62, -0.4], (0.92, 0.3, 0.72))          # underbite jaw
    Hd.ball(hc + [0, -0.35, 0.25], (0.85, 0.5, 0.6))
    Hd.limb(hc + [0, -0.2, 0.4], hc + [0, -0.5, 0.7], 0.6, 0.55)
    for s in (-1, 1):
        Hd.ball(hc + [s * 0.52, 0.5, -0.3], (0.34, 0.32, 0.34), k=0.12)     # eye mounds
        Hd.limb(hc + [s * 0.25, 0.62, -0.55], hc + [s * 0.75, 0.78, -0.35], 0.1, 0.12, k=0.08)
        Hd.ball(hc + [s * 0.85, -0.25, 0.0], (0.25, 0.35, 0.4), k=0.15)
    Hd.ball(hc + [0, -0.33, -0.75], (0.82, 0.2, 0.6), k=0.05, sub=True)     # mouth
    for s in (-1, 1):
        Hd.ball(hc + [s * 0.55, 0.52, -0.6], (0.22, 0.2, 0.18), k=0.05, sub=True)
    mk = m.mark()
    m.sculpt(skin, Hd, 1200)
    tint(m, mk, '#D8C890', lambda V, N: sstep(hc[1] - 0.45, hc[1] - 0.7, V[:, 1]) * 0.9)
    tint(m, mk, '#24505E', lambda V, N: sstep(0.3, 0.9, N[:, 1]) * 0.6)
    m.blotch('#1F3E4A', 0.5, 2.5, 0.6, mk)
    with m.at(hc):
        m.ball(MOUTH, (0, -0.33, -0.42), (0.8, 0.24, 0.5), seg=12, rings=6)
        m.ball(M('#FF7A2A', 0.4, emit=0.6), (0, -0.36, -0.62), (0.4, 0.1, 0.36), seg=8, rings=5)
        for i in range(9):
            a = math.radians(-72 + i * 18)
            ca, sa = math.cos(a), math.sin(a)
            ln = 0.2 + 0.1 * ((i * 7) % 3) / 2
            up = V3(sa * 0.72, -0.17, -0.45 - ca * 0.5)
            m.spike(TOOTH, up + [0, 0.06, 0], up + [0, -ln, -0.03], 0.1, 6)
            if i < 8:
                a2 = a + math.radians(9)
                lo = V3(math.sin(a2) * 0.78, -0.5, -0.42 - math.cos(a2) * 0.6)
                big = 1.7 if i in (1, 6) else 1.0
                m.spike(TOOTH, lo - [0, 0.06, 0], lo + [0, ln * big, -0.04], 0.1 * (1.3 if big > 1 else 1), 6)
        for s in (-1, 1):
            m.ball(MOUTH, (s * 0.55, 0.52, -0.5), (0.23, 0.21, 0.14), seg=10, rings=6)
            m.ball(EYE, (s * 0.56, 0.53, -0.6), (0.19, 0.18, 0.13), seg=10, rings=6)
            m.box(MOUTH, (s * 0.57, 0.53, -0.73), (0.06, 0.24, 0.03))
            m.ball(MOUTH, (s * 0.18, 0.2, -0.98), (0.07, 0.05, 0.05), seg=6, rings=4)
            # gill frills fanning from the cheeks
            root = V3(s * 0.9, -0.1, 0.2)
            ends = [root + V3(s * 0.75, 0.75, 0.35), root + V3(s * 0.95, 0.25, 0.4), root + V3(s * 0.85, -0.25, 0.4), root + V3(s * 0.55, -0.65, 0.35)]
            for e in ends:
                m.tube(fin_d, [root - [s * 0.15, 0, 0], lerp(root, e, 0.5), e], [0.1, 0.07, 0.02], seg=5, cap='flat', cap1='tip')
            r0, r1 = [], []
            for i in range(4):
                r0.append(root - [s * 0.1, 0, 0] + [0, 0.25 - i * 0.17, 0]); r1.append(root + (ends[i] - root) * 0.92)
                if i < 3:
                    r0.append(root - [s * 0.1, 0, 0] + [0, 0.17 - i * 0.17, 0]); r1.append(root + ((ends[i] + ends[i + 1]) / 2 - root) * 0.68)
            m.shell(fin, np.array([r0, r1]), 0.05, out=(0, 0, -1))
        # bolted brow plate on the machine side
        with m.at((-0.2, 0.66, 0.15), (10, 0, 14)):
            m.lathe(hullr, (0, -0.55, 0), [(0.78, 0.3), (0.62, 0.52), (0.35, 0.66), (0, 0.7)], seg=12, scale=(1, 1, 1.05), smooth=60)
            m.lathe(brass, (0, -0.55, 0), [(0.8, 0.26), (0.82, 0.34), (0.76, 0.38)], seg=12, scale=(1, 1, 1.05), cap=False)
        # lure stalk with a glowing bulb
        stalk = [V3(0.1, 0.6, 0.0), V3(0.1, 1.15, -0.15), V3(0.05, 1.4, -0.6), V3(0.0, 1.25, -1.0)]
        m.tube(fin_d, stalk, [0.12, 0.08, 0.06, 0.05], seg=6, sub=3, cap='flat')
        m.ball(aqua, (0.0, 1.12, -1.02), 0.17, seg=10, rings=7)

    # ---------------------------------------------------------------- free arm (+X)
    S2, E, W = V3(2.2, 4.55, 0), V3(2.95, 3.3, -0.25), V3(2.95, 2.35, -0.95)
    m.bone(2, S2)
    A = brute_arm(S2, E, W, 1.0)
    mk = m.mark()
    m.sculpt(skin, A, 1100)
    amphib(mk, 0.5)
    d = unit(W - E)
    claw(m, skin.but('#3A7C74'), nail, W, d, 1.15, (-0.8, 0, 0.5), 3, 0.45, 0.95, 0.5, web=fin)
    cuff(m, iron, E + (W - E) * 0.8, W + d, 0.64, 0.4, 12, lip=brass)
    # forearm fin
    fb = [E + [0.35, 0.2, 0.3], lerp(E, W, 0.35) + V3(0.5, 0, 0.3), lerp(E, W, 0.65) + V3(0.45, 0, 0.25)]
    ft = [fb[0] + [0.45, 0.35, 0.6], fb[1] + [0.5, 0.1, 0.55], fb[2] + [0.3, -0.1, 0.35]]
    for a, b in zip(fb, ft):
        m.spike(fin_d, a, b, 0.09, 5)
    m.shell(fin, np.array([fb, [lerp(a, b, 0.9) for a, b in zip(fb, ft)]]), 0.05, out=(0.5, 0, -1))
    barnacles(m, barn, A, [S2 + [0.3, 0.8, -0.2], S2 + [0.55, 0.65, 0.1], S2 + [0.1, 0.85, 0.25], S2 + [0.7, 0.45, -0.3], S2 + [0.5, 0.6, -0.45]], 0.15, 6)

    # ---------------------------------------------------------------- bucket-chain arm (-X)
    m.bone(3, SH)
    m.ball(iron_d, SH, 0.98, seg=14, rings=9)
    m.cyl(iron, SH + [0.05, 0, 0], 1.05, 0.34, rot=(0, 0, 90), seg=16, bevel=0.06)
    # drive housing over the shoulder
    with m.at(SH + [-0.4, 0.75, 0.1], (0, 0, 14), 0.9):
        m.hull(hullr, [octo(-0.4, 0.85, -0.95, 0.95, 0.25), octo(0.15, 0.88, -0.98, 0.98, 0.25), octo(0.45, 0.62, -0.72, 0.72, 0.2)])
        m.hull(cream, [octo(-0.2, 0.885, -0.985, 0.985, 0.26), octo(0.0, 0.9, -1.0, 1.0, 0.26)], cap=False)
        m.box(iron_d, (0, 0.5, 0.1), (0.8, 0.16, 1.0), 0.04)
        for i in range(4):
            m.box(glow, (-0.27 + i * 0.18, 0.585, 0.1), (0.08, 0.03, 0.7))
        lamp(m, iron_d, glow, (0.1, -0.1, -0.98), (0, 0.2, -1), 0.2)
        m.rivets(iron_l, [(x, 0.46, z) for x in (-0.5, 0.5) for z in (-0.55, 0.55)], 0.07, (0, 1, 0))
    top, bot = V3(-3.0, 3.8, -0.55), V3(-3.0, 1.6, -1.05)
    m.limb(iron, SH, top, 0.75, 0.6, seg=12)
    L = float(np.linalg.norm(bot - top))
    R = 0.46
    # ladder frame: +Y runs down the ladder, the loop lies in local XY, tumbler axles along Z
    with m.at(m=frame(top, bot - top, (-0.55, 0.25, -1))):
        # ladder girder
        for z in (-0.3, 0.3):
            m.prism(cream, (0, 0, z), [(-0.3, -0.3), (0.3, -0.3), (0.36, L * 0.5), (0.28, L + 0.25), (-0.28, L + 0.25), (-0.36, L * 0.5)], 0.1, bevel=0.03)
        m.box(iron_d, (0, L / 2, 0), (0.4, L, 0.5))
        for i in range(4):
            y = 0.75 + i * (L - 1.5) / 3
            m.box(hullr, (0, y, 0.36), (0.5, 0.22, 0.05))
            m.box(hullr, (0, y, -0.36), (0.5, 0.22, 0.05))
        # tumblers
        for y in (0, L):
            m.cyl(iron, (0, y, 0), R * 0.95, 0.75, rot=(90, 0, 0), seg=6, smooth=0)
            m.cyl(brass, (0, y, 0), 0.26, 1.45, rot=(90, 0, 0), seg=10, bevel=0.04)
            m.cyl(glow, (0, y, 0.73), 0.14, 0.04, rot=(90, 0, 0), seg=8)
        # chain loop
        per = 2 * L + 2 * math.pi * R

        def onloop(sv):
            sv %= per
            if sv < L:
                return V3(R, sv, 0), V3(0, 1, 0)
            sv -= L
            if sv < math.pi * R:
                a = sv / R
                return V3(R * math.cos(a), L + R * math.sin(a), 0), V3(-math.sin(a), math.cos(a), 0)
            sv -= math.pi * R
            if sv < L:
                return V3(-R, L - sv, 0), V3(0, -1, 0)
            a = math.pi + (sv - L) / R
            return V3(R * math.cos(a), R * math.sin(a), 0), V3(-math.sin(a), math.cos(a), 0)
        nl = 28
        for z in (-0.38, 0.38):
            pts = [onloop(per * i / nl)[0] + [0, 0, z] for i in range(nl + 1)]
            m.tube(iron_d, pts, [(0.07, 0.09)], seg=4, cap=None, ref=(0, 0, 1), smooth=40)
        nb = 9
        for i in range(nb):
            p, t = onloop(per * (i + 0.3) / nb)
            with m.at(m=frame(p, t, (0, 0, 1))):
                bucket(m, bkt if i % 3 else hullr, iron_l, mud, cream, 1.2, 0.62, 0.52)
        # hoist yoke tying the ladder to the shoulder
        m.box(iron, (0, 0.0, -0.0), (0.5, 0.5, 1.3), 0.06)

    m.grime(1.5, '#4A4430', 0.55)
    m.blotch('#7A4A30', 0.5, 1.8, 0.58, mats=[hullr, bkt, cream])
    ground_clamp(m)
    return m


# ====================================================================== Hijacker

GLYPHS = {
    '-': ['.....', '.....', '.....', '#####', '.....', '.....', '.....'],
    'x': ['.....', '#...#', '.#.#.', '..#..', '.#.#.', '#...#', '.....'],
    '0': ['.###.', '#...#', '#..##', '#.#.#', '##..#', '#...#', '.###.'],
    'z': ['...##', '..##.', '.##..', '#####', '..##.', '.##..', '##...'],
}


def led_text(m, mat, text, cx, cy, z, px, gap=1, dead=()):
    """Dot-matrix lettering on a panel facing -Z, reading left to right for a viewer in front."""
    cols = len(text) * (5 + gap) - gap
    k = 0
    for gi, ch in enumerate(text):
        for r, row in enumerate(GLYPHS[ch]):
            for c, v in enumerate(row):
                if v != '#':
                    continue
                k += 1
                if k in dead:
                    continue
                i = gi * (5 + gap) + c
                x = cx - (i - (cols - 1) / 2) * px
                y = cy + (3 - r) * px
                h = px * 0.4
                m.quad(mat, [(x - h, y - h, z), (x + h, y - h, z), (x + h, y + h, z), (x - h, y + h, z)], out=(0, 0, -1))


def insulator(m, mat, core, a, b, r, n=4, seg=8):
    L = float(np.linalg.norm(np.subtract(b, a)))
    prof = [(r * 0.45, 0)]
    for i in range(n):
        y = L * (i + 0.5) / n
        prof += [(r * 0.45, y - L / n * 0.3), (r, y - L / n * 0.1), (r * 0.45, y + L / n * 0.25)]
    prof.append((r * 0.45, L))
    with m.along(a, b):
        m.lathe(mat, (0, 0, 0), prof, seg=seg, smooth=60)
        m.cyl(core, (0, L, 0), r * 0.5, r * 0.4, seg=6)


def hijacker():
    m = Model('hijacker', scale=0.9)
    skin = M('#B7A9B8', 0.6, tex=SKIN, noise=0.1, grime=0.9)
    coat = M('#B8322C', 0.8, tex=FABRIC, noise=0.1, grime=0.5)
    refl = M('#E8E4D0', 0.3, 0.3, tex=FABRIC)
    pants = M('#3C4048', 0.9, tex=FABRIC, noise=0.12, grime=0.5)
    boot = M('#2E2A28', 0.6, tex=LEATHER, noise=0.1, grime=0.5)
    glove = M('#D89A2A', 0.55, tex=LEATHER, noise=0.1, grime=0.6)
    leather = M('#4A3424', 0.75, tex=LEATHER, noise=0.1)
    galv = steel('#9AA4AE', rough=0.42, metal=0.55, wear=0)
    galv_d = steel('#6A737D', rough=0.45, metal=0.55, wear=0)
    iron_d = steel('#34373C', metal=0.5)
    iron_l = steel('#A8B0B8', rough=0.3, metal=0.7)
    green = paint('#2E7A52', rough=0.45, metal=0.1, wear=0.4)
    white = M('#D8DAD4', 0.6)
    led = M('#FF4A30', 0.3, emit=0.5)
    dish = paint('#B8BEC4', rough=0.55, metal=0.2, wear=0.3)
    yel = paint('#E8B020', wear=0.4)
    copper = steel('#C8743A', rough=0.3, metal=0.8, wear=0)
    ceramic = M('#E6E0D2', 0.25, 0.0)
    cab_r = M('#C83A2A', 0.55, tex=LEATHER)
    cab_y = M('#E0A820', 0.55, tex=LEATHER)
    cab_k = RUB
    volt = M('#7FE8FF', 0.3, emit=0.9)
    red = M('#FF3B30', 0.3, emit=0.85)
    amber = M('#FFB020', 0.3, emit=0.55)

    def pallor(since):
        m.blotch('#8E8296', 0.5, 1.6, 0.55, since, [skin])
        m.blotch('#A88A8A', 0.35, 2.4, 0.62, since, [skin])

    hip = 3.0
    # ---------------------------------------------------------------- legs
    for s, b in ((-1, 4), (1, 5)):
        m.bone(b, (s * 0.55, hip, 0))
        with m.mirror(s):
            H, K, A = V3(0.55, hip, 0), V3(0.85, 1.7, -0.3), V3(0.95, 0.5, 0.1)
            L = Sculpt(0.06, 0.14)
            L.limb(H, K, 0.46, 0.32)
            L.muscle(H + [0.05, 0.1, -0.15], K + [0.03, 0.1, -0.15], 0.36, 0.34, k=0.12)
            L.ball(K + [0, 0, -0.15], 0.26, k=0.1)
            L.limb(K, A, 0.31, 0.25)
            L.muscle(K + [0, -0.1, 0.15], lerp(K, A, 0.8) + V3(0, 0, 0.15), 0.3, 0.3, k=0.12)
            mk = m.mark()
            m.sculpt(pants, L, 520)
            m.blotch('#565A62', 0.5, 1.8, 0.55, mk)
            # reflective bands and knee pad
            for t in (0.45, 0.62):
                c = lerp(K, A, t)
                cuff(m, refl, c, A, 0.39 - t * 0.1, 0.12, 10)
            m.soft(iron_d, K + [0, 0, -0.36], (0.46, 0.55, 0.22), 0.08, seg=1)
            m.box(yel, K + [0, 0, -0.48], (0.26, 0.3, 0.05))
            # cargo pocket
            q = L.hit(lerp(H, K, 0.5) + V3(2, 0, 0), (-1, 0, 0))
            m.box(pants.dark(0.8), q, (0.16, 0.5, 0.45), 0.04, rot=(0, 0, 12))
            fx = A[0]
            m.tube(boot, [(fx, 0.85, 0.05), (fx, 0.3, 0.1)], [0.3, 0.33], seg=10, cap=None)
            m.tube(boot, [(fx, 0.3, 0.45), (fx, 0.32, 0.1), (fx, 0.26, -0.4), (fx, 0.22, -0.75)],
                   [(0.3, 0.24), (0.36, 0.28), (0.38, 0.21), (0.33, 0.17)], seg=10, cap='dome', sq=2.8)
            m.hull(RUB, [octo(0.0, 0.4, -0.95, 0.6, 0.18, fx), octo(0.12, 0.4, -0.95, 0.6, 0.18, fx)])
            m.tube(iron_d, [(fx, 0.24, -0.6), (fx, 0.22, -0.8), (fx, 0.2, -0.9)], [(0.39, 0.22), (0.35, 0.19), (0.25, 0.14)], seg=10, cap='dome', sq=2.8)

    # ---------------------------------------------------------------- torso
    m.bone(0, (0, hip, 0))
    T = Sculpt(0.07, 0.25)
    T.ball((0, 3.1, 0.05), (0.95, 0.55, 0.65))
    T.ball((0, 3.75, -0.1), (0.92, 0.75, 0.68))
    T.ball((0, 4.6, -0.2), (1.42, 0.92, 0.92))
    T.ball((0, 5.15, 0.1), (1.15, 0.5, 0.7))
    T.muscle((1.15, 4.9, 0.1), (0.7, 3.8, 0.1), 0.4, 0.35, ref=(1, 0, 0), mirror=True)
    T.muscle((0.2, 5.6, -0.1), (1.4, 5.15, -0.1), 0.32, 0.3, ref=(0, 1, 0), k=0.2, mirror=True)
    T.limb((0, 5.0, -0.3), (0, 5.45, -0.8), 0.5, 0.42, k=0.2)
    T.muscle((0.1, 4.75, -0.95), (1.15, 4.9, -0.68), 0.4, 0.3, k=0.12, mirror=True)
    for i in range(3):
        T.ball((0.26, 4.2 - i * 0.3, -0.9 + i * 0.08), (0.24, 0.15, 0.15), k=0.09, mirror=True)
        T.limb((0.55, 4.35 - i * 0.22, -0.85 + i * 0.05), (1.05 - i * 0.08, 4.2 - i * 0.22, -0.45), 0.08, k=0.08, mirror=True)
    core = copy_sculpt(T)
    T.ball((1.4, 4.95, -0.1), 0.48, k=0.2)
    T.ball((-1.35, 4.95, -0.1), 0.52, k=0.2)
    mk = m.mark()
    m.sculpt(skin, T, 1500, fmat=lambda C: [pants if c[1] < 3.3 else skin for c in C])
    pallor(mk)
    S = Surf(core, 3.0)

    # torn lineman's jacket, open at the front
    def jacket(P):
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        ang = np.arctan2(P[:, 0], z)
        hem = 3.6 + 0.1 * np.sin(ang * 7) + 0.06 * np.sin(ang * 13 + 1)
        opening = np.maximum(x - (0.55 + 0.25 * sstep(4.6, 5.6, y)), z + 0.25)
        collar = 0.62 - np.hypot(x, z + 0.45)
        return np.maximum.reduce([hem - y, -opening, np.where(y > 5.0, collar, -1.0), x - 1.75])
    J = garment(T, 0.1, jacket, 0.04)
    mk2 = m.mark()
    m.sculpt(coat, J, 1300)
    m.blotch('#7A2420', 0.4, 1.8, 0.6, mk2)
    m.sculpt(refl, garment(T, 0.13, lambda P: np.maximum(jacket(P) + 0.03, np.abs(P[:, 1] - 4.05) - 0.08), 0.0), 360)

    S.belt(m, leather, 3.2, 3.45, 0.1, 0.14, 20)
    p = S.at(0, 3.32, 0.12)
    m.box(iron_l, p, (0.4, 0.32, 0.12), 0.04)
    for a in (35, 145):
        q = S.ring(3.3, [a], 0.18)[0]
        with m.at(q, (0, a - 90, 0)):
            m.box(leather, (0, -0.12, 0), (0.4, 0.5, 0.22), 0.05)
            m.rod(cab_y, (-0.08, 0.0, -0.05), (-0.1, 0.4, -0.05), 0.05, seg=5)
            m.rod(iron_l, (0.08, 0.0, -0.05), (0.1, 0.45, -0.05), 0.035, seg=5)

    # junction box grafted into the sternum, wired up to the gantry
    p = S.at(0, 4.2, 0.05)
    with m.at(p, (14, 0, 0), 1.3):
        m.box(iron_d, (0, 0, 0.05), (0.72, 0.8, 0.46), 0.06)
        m.box(BLK, (0, 0, -0.18), (0.56, 0.62, 0.06))
        m.prism(volt, (0, 0, -0.23), [(0.1, 0.28), (-0.17, -0.04), (0.0, -0.04), (-0.1, -0.28), (0.17, 0.06), (0.0, 0.06)], 0.05)
        m.rivets(iron_l, [(x, y, -0.18) for x in (-0.31, 0.31) for y in (-0.35, 0.35)], 0.04)
    m.stain(p, 1.0, '#6A5A70', 0.6, mk, [skin])

    # gantry harness: back frame strapped to the torso
    gz = 1.2
    m.box(iron_d, (0, 4.5, 0.8), (2.1, 1.7, 0.8), 0.1)
    m.box(galv_d, (0, 4.3, 1.3), (1.1, 1.0, 0.4), 0.06)       # control cabinet
    hazard(m, yel, BLK, (0, 4.05, 1.51), 0.9, 0.22, 4, rot=(0, 0, 0))
    for i in range(3):
        m.box(red if i == 0 else amber, (-0.3 + i * 0.3, 4.5, 1.51), (0.16, 0.16, 0.04))
    gy = 6.85
    for s in (-1, 1):
        # steel yoke hooking over the traps
        yk, yn = Surf(J, 2.5).strap(m, galv_d, (s * 1.0, 4.9, -0.15), (0, 1, 0), 0.3, 0.14, 16, 0.55)
        with m.along(yk[-2] - yn[-2] * 0.05, yk[-2] + yn[-2]):
            m.box(yel, (0, 0.07, 0), (0.4, 0.1, 0.3), 0.03)
        # uprights
        girder(m, galv, (s * 0.6, 3.9, gz), (s * 0.75, gy - 0.25, gz), 0.17, 0.17, 4, 0.15, 0.1, ref=(1, 0, 0), lace_mat=galv_d)
        m.beam(galv_d, (s * 0.6, 5.2, gz), (s * 1.8, gy - 0.3, gz), 0.14)

    # cross truss, reaching further to +X so the raised weapon arm clears it
    x0, x1 = -2.1, 3.5
    girder(m, galv, (x0, gy, gz), (x1, gy, gz), 0.28, 0.24, 6, 0.18, 0.12, ref=(0, 1, 0), lace_mat=galv_d)
    # sheared end on -X
    for dy, dz in ((0.28, -0.24), (-0.28, 0.24), (0.28, 0.24)):
        m.beam(RUSTM, (x0, gy + dy, gz + dz), (x0 - 0.3, gy + dy - 0.12, gz + dz), 0.12)
    m.box(galv_d, (x1, gy, gz), (0.12, 0.75, 0.66))

    # LED message sign above the head, tilted up toward the camera
    with m.at((0.1, 6.92, gz - 0.4), (14, 0, 0)):
        W_, H_ = 2.9, 1.0
        m.box(iron_d, (0, 0, 0), (W_, H_, 0.3), 0.06)
        m.box(M('#121214', 0.5), (0, 0, -0.15), (W_ - 0.2, H_ - 0.2, 0.04))
        for sy in (-1, 1):
            m.box(yel, (0, sy * (H_ / 2 - 0.05), -0.16), (W_ - 0.1, 0.07, 0.04))
        led_text(m, led, '-x0', -0.3, 0, -0.185, 0.105, dead=(9, 22))
        led_text(m, amber, 'z', 0.98, 0, -0.185, 0.105)
        m.box(galv_d, (0.62, 0, -0.18), (0.05, H_ - 0.3, 0.03))
        for i in range(4):
            m.box(galv_d, (-0.9 + i * 0.6, 0, 0.17), (0.08, H_ - 0.2, 0.06))
        for sx in (-1, 1):
            m.box(galv_d, (sx * 1.0, 0, 0.3), (0.14, 0.6, 0.4))
    # beacon
    m.cyl(iron_d, (-1.8, gy + 0.36, gz), 0.15, 0.14, seg=8)
    m.lathe(amber, (-1.8, gy + 0.42, gz), [(0.14, 0), (0.13, 0.14), (0, 0.22)], seg=8, smooth=70)

    # green guide sign hanging askew on the +X end
    with m.at((2.6, 6.7, gz - 0.38), (10, 0, -9), 0.85):
        m.box(green, (0, 0, 0), (1.7, 1.25, 0.08), 0.03)
        for sy in (-1, 1):
            m.box(white, (0, sy * 0.54, -0.05), (1.56, 0.06, 0.02))
            m.box(white, (sy * 0.76, 0, -0.05), (0.06, 1.1, 0.02))
        m.prism(white, (0.35, 0, -0.05), [(-0.1, 0.4), (0.1, 0.4), (0.1, -0.05), (0.28, -0.05), (0, -0.4), (-0.28, -0.05), (-0.1, -0.05)], 0.03)
        for i, w in enumerate((0.6, 0.45, 0.55)):
            m.box(white, (-0.3, 0.28 - i * 0.26, -0.05), (w, 0.12, 0.02))
        for r in (35, -35):
            m.box(cab_r, (0, 0, -0.08), (1.5, 0.12, 0.02), rot=(0, 0, r))
        m.box(galv_d, (0, 0.2, 0.25), (0.14, 0.6, 0.5))
    # traffic signal dangling under the truss end
    sx = 3.3
    m.rod(iron_d, (sx, gy - 0.2, gz + 0.1), (sx, gy - 0.8, gz + 0.1), 0.09, seg=6)
    with m.at((sx, gy - 1.2, gz + 0.1), (8, 0, 6)):
        m.box(yel, (0, 0, 0), (0.42, 1.05, 0.34), 0.05)
        for i, c in enumerate((red, M('#5A4020', 0.4), M('#204030', 0.4))):
            m.cyl(c, (0, 0.32 - i * 0.32, -0.18), 0.12, 0.05, rot=(90, 0, 0), seg=8)
            m.box(BLK, (0, 0.46 - i * 0.32, -0.26), (0.3, 0.03, 0.18))

    # cables from the gantry into sockets on the back frame
    for s in (-1, 1):
        for k, cm in enumerate((cab_r,)):
            a = V3(s * (0.35 + 0.3 * k), 5.35, 0.8 + 0.2 * k)
            m.cyl(galv_d, a, 0.13, 0.2, seg=8)
            cable(m, cm, [a, a + [s * 0.1, 0.45, 0.05], (s * (0.9 + 0.5 * k), 6.1, gz - 0.1), (s * (1.0 + 0.7 * k), gy - 0.25, gz)], 0.08, 6)
        cable(m, cab_y, [(s * 0.4, 4.8, 1.35), (s * 0.5, 5.6, 1.55), (s * 0.3, gy - 0.2, gz + 0.2)], 0.07)
    cable(m, volt, [(0.0, 4.8, 1.4), (0.1, 5.6, 1.5), (0.0, gy - 0.2, gz + 0.2)], 0.045, 4)
    cable(m, cab_k, [(-0.5, 3.9, 1.1), (-0.9, 3.4, 1.0), S.ring(3.35, [220], 0.05)[0]], 0.08)
    cable(m, cab_r, [(0.5, 3.9, 1.1), (0.9, 3.4, 1.0), S.ring(3.35, [320], 0.05)[0]], 0.08)

    SH = V3(-1.75, 4.95, -0.1)
    stump(m, SH + [0.0, 0, 0], (-1, -0.1, -0.35), 0.52, iron_d, galv_d, iron_l, volt, 5)

    # ---------------------------------------------------------------- head
    m.bone(1, (0, 5.3, -0.7))
    hc = V3(0, 5.7, -0.95)
    Hd = Sculpt(0.04, 0.1)
    Hd.ball(hc + [0, 0.08, 0.05], (0.46, 0.52, 0.52))
    Hd.box(hc + [0, -0.42, -0.18], (0.32, 0.26, 0.32), 0.14, k=0.12)
    Hd.limb(hc + [0, -0.25, 0.1], hc + [0, -0.6, 0.5], 0.34, 0.36)
    for s in (-1, 1):
        Hd.limb(hc + [s * 0.08, 0.14, -0.47], hc + [s * 0.36, 0.2, -0.36], 0.09, 0.08, k=0.06)
        Hd.ball(hc + [s * 0.3, -0.1, -0.33], (0.13, 0.1, 0.13), k=0.08)
        Hd.ball(hc + [s * 0.36, -0.3, -0.25], 0.12, k=0.08, sub=True)       # hollow cheeks
        Hd.ball(hc + [s * 0.19, 0.03, -0.48], (0.12, 0.09, 0.12), k=0.04, sub=True)
    Hd.limb(hc + [0, 0.08, -0.48], hc + [0, -0.12, -0.58], 0.06, 0.08, k=0.06)
    Hd.box(hc + [0, -0.4, -0.5], (0.22, 0.13, 0.16), 0.05, k=0.03, sub=True)
    mk = m.mark()
    m.sculpt(skin, Hd, 1000)
    pallor(mk)
    with m.at(hc):
        m.box(MOUTH, (0, -0.4, -0.36), (0.46, 0.28, 0.08))
        m.box(M('#FF5030', 0.4, emit=0.7), (0, -0.42, -0.41), (0.2, 0.1, 0.03))
        for i in range(6):
            x = -0.17 + i * 0.068
            m.box(TOOTH, (x, -0.31, -0.45), (0.05, 0.08, 0.04))
            m.box(TOOTH, (x, -0.5, -0.45), (0.05, 0.07, 0.04))
        for s in (-1, 1):
            m.ball(MOUTH, (s * 0.19, 0.03, -0.4), (0.13, 0.1, 0.06), seg=8, rings=5)
        m.ball(EYE, (0.19, 0.03, -0.46), (0.1, 0.075, 0.06), seg=8, rings=5)
        # cybernetic eyepiece
        lamp(m, iron_d, red, (-0.2, 0.04, -0.46), (-0.1, 0.15, -1), 0.14)
        # headset band with jacks
        arc = [(math.cos(a) * 0.51, 0.08 + math.sin(a) * 0.57, 0.05) for a in np.linspace(0, math.pi, 9)]
        m.strap(iron_d, arc, 0.2, 0.08, normals=[unit((p[0], p[1] - 0.08, 0)) for p in arc])
        for s in (-1, 1):
            m.cyl(galv_d, (s * 0.5, 0.0, 0.05), 0.2, 0.16, rot=(0, 0, 90), seg=10, bevel=0.03)
            m.cyl(volt, (s * 0.59, 0.0, 0.05), 0.1, 0.04, rot=(0, 0, 90), seg=8)
            cable(m, cab_k, [(s * 0.52, -0.1, 0.15), (s * 0.5, -0.45, 0.4), (s * 0.2, -0.6, 0.6)], 0.05)
        for i in range(3):
            m.cyl(copper, (-0.2 + i * 0.2, 0.5, 0.35), 0.05, 0.2, rot=(50, 0, 0), seg=6)
    rescale(m, mk, hc, 1.28, (0, 5.68, -1.1))

    # ---------------------------------------------------------------- free arm (+X)
    S2, E, W = V3(1.7, 4.95, -0.1), V3(2.35, 3.75, -0.2), V3(2.45, 2.75, -0.85)
    m.bone(2, S2)
    A = Sculpt(0.055, 0.14)
    A.ball(S2, 0.5)
    A.muscle(S2 + [0.1, 0.4, 0], lerp(S2, E, 0.5) + V3(0.15, 0, 0), 0.36, 0.36, ref=(1, 0, 0))
    A.limb(S2, E, 0.36, 0.28)
    A.muscle(lerp(S2, E, 0.3) + V3(0, 0, -0.2), E + [0, 0.1, -0.15], 0.25, 0.25, k=0.1)
    A.ball(E + [0, 0, 0.1], 0.26, k=0.1)
    A.limb(E, W, 0.3, 0.24)
    A.muscle(E, lerp(E, W, 0.7), 0.32, 0.3, k=0.1)
    mk = m.mark()
    m.sculpt(skin, A, 900)
    pallor(mk)
    d = unit(W - E)
    # torn sleeve
    m.tube(coat, [S2 + [-0.05, 0.25, 0], lerp(S2, E, 0.2), lerp(S2, E, 0.55)], [0.45, 0.56, 0.46], seg=12, cap0='dome', cap1=None, jag=(2, 0.14, 3))
    cuff(m, refl, lerp(S2, E, 0.35), E, 0.54, 0.1, 12)
    P, _ = wrap_path(A, E, W, 0.05, 0.7, 2.0, 0.05, 22, 1.0)
    m.tube(cab_k, P, 0.055, seg=5, cap='flat')
    with m.along(E + (W - E) * 0.7, W + d):
        m.lathe(glove, (0, 0, 0), [(0.4, 0), (0.36, 0.1), (0.3, 0.45)], seg=10, smooth=60)
    claw(m, glove, copper, W, d, 0.8, (-0.8, 0, 0.5), 4, 0.4, 1.15, 0.45)

    # ---------------------------------------------------------------- antenna arm (-X)
    m.bone(3, SH)
    m.ball(iron_d, SH, 0.74, seg=14, rings=9)
    m.cyl(galv_d, SH + [0.05, 0, 0], 0.8, 0.26, rot=(0, 0, 90), seg=14, bevel=0.05)
    with m.at(SH + [-0.2, 0.08, 0], (0, 0, 30)):
        m.lathe(yel, (0, 0, 0), [(0.74, -0.05), (0.78, 0.05), (0.7, 0.35), (0.48, 0.6), (0, 0.72)], seg=14, smooth=50)
        m.lathe(BLK, (0, 0, 0), [(0.79, 0.06), (0.765, 0.18)], seg=14, cap=False)
        insulator(m, ceramic, copper, (-0.1, 0.6, 0.1), (-0.15, 1.1, 0.12), 0.15, 3)
        m.ball(volt, (-0.155, 1.2, 0.12), 0.11, seg=8, rings=5)
    E3 = V3(-3.0, 4.05, -0.3)
    # upper arm: a twisted bundle of heavy cables around a strut
    a3 = SH + [-0.3, -0.1, 0]
    m.rod(iron_d, a3, E3, 0.18, seg=8)
    ax = unit(E3 - a3)
    u = unit(np.cross(ax, [0, 0, 1])); v = np.cross(ax, u)
    for i, cm in enumerate((cab_k, cab_r, cab_k, cab_y, cab_k)):
        pts = []
        for t in np.linspace(0, 1, 9):
            an = i * 2 * math.pi / 5 + t * 3.0
            rr = 0.3 + 0.1 * math.sin(t * math.pi)
            pts.append(a3 + (E3 - a3) * t + (u * math.cos(an) + v * math.sin(an)) * rr)
        m.tube(cm, pts, 0.12, seg=6, cap='flat')
    for t in (0.35, 0.7):
        cuff(m, galv, a3 + (E3 - a3) * t, E3, 0.56, 0.14, 10)
    joint(m, iron_d, yel, E3, 0.45, 1.0, 12)

    # forearm mast, built along +Y toward the ground
    tipd = unit(V3(0.0, -1, -0.12))
    with m.at(m=frame(E3, tipd, (0, 0.3, -1))), m.at(scale=(1.15, 0.92, 1.15)):
        # transmitter housing
        m.hull(paint('#C8CCD0', rough=0.45, metal=0.3, wear=0.4), [octo(0.2, 0.5, -0.45, 0.45, 0.15), octo(0.5, 0.62, -0.55, 0.55, 0.18), octo(1.2, 0.62, -0.55, 0.55, 0.18), octo(1.45, 0.42, -0.4, 0.4, 0.12)])
        m.box(BLK, (0, 0.85, 0.56), (0.8, 0.55, 0.05))
        for i in range(5):
            hgt = (0.15, 0.3, 0.45, 0.25, 0.38)[i]
            m.box(volt if i < 3 else led, (-0.28 + i * 0.14, 1.07 - hgt / 2, 0.59), (0.09, hgt, 0.03))
        for sx in (-1, 1):
            m.box(yel, (sx * 0.63, 0.85, 0), (0.06, 0.6, 0.6))
            for k in range(3):
                m.box(BLK, (sx * 0.665, 0.67 + k * 0.18, 0), (0.03, 0.07, 0.45))
        # mast with a glowing core between heavy rails
        m.rod(volt, (0, 1.4, 0), (0, 2.7, 0), 0.16, seg=8)
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            o = V3(math.cos(a), 0, math.sin(a))
            m.beam(yel, o * 0.42 + [0, 1.35, 0], o * 0.36 + [0, 2.65, 0], 0.2, 0.2)
        for y in (1.75, 2.25):
            m.cyl(galv_d, (0, y, 0), 0.46, 0.12, seg=8, smooth=30)
        # cross elements of a directional antenna
        for i, (y, w) in enumerate(((1.75, 0.72), (2.25, 0.62))):
            m.rod(iron_l, (-w, y, 0), (w, y, 0), 0.12, seg=6)
            for sx in (-1, 1):
                m.ball(red if i == 0 else copper, (sx * w, y, 0), 0.15, seg=8, rings=5)
        # coil emitter
        m.lathe(iron_d, (0, 0, 0), [(0.45, 2.55), (0.58, 2.65), (0.58, 2.82), (0.36, 2.92)], seg=12, smooth=40)
        for k in range(3):
            m.torus(copper, (0, 3.0 + k * 0.17, 0), 0.36 - k * 0.05, 0.09, seg=10, sides=4)
        m.rod(iron_d, (0, 2.85, 0), (0, 3.5, 0), 0.2, 0.12, seg=8)
        m.ball(volt, (0, 3.6, 0), 0.3, seg=10, rings=7)
        # prongs cradling the spark
        for k in range(3):
            with m.at(rot=(0, k * 120 + 30, 0)):
                m.tube(iron_l, [(0.48, 2.75, 0), (0.7, 3.2, 0), (0.58, 3.65, 0), (0.3, 3.95, 0)], [0.13, 0.11, 0.08, 0.03], seg=6, sub=2, cap='flat', cap1='tip', ref=(0, 0, 1))
        # dish on the outer side
        with m.at(m=frame((-0.25, 0.85, 0.45), (-0.2, -0.45, 1.0), (0, 1, 0))), m.at(scale=0.9):
            m.rod(iron_d, (0, -0.2, 0), (0, 0.3, 0), 0.16, seg=6)
            m.lathe(dish, (0, 0, 0), [(0.0, 0.2), (0.32, 0.26), (0.58, 0.46), (0.62, 0.56), (0.54, 0.58), (0.28, 0.42), (0.0, 0.37)], seg=14, smooth=60,
                    mats=[galv_d, galv_d, yel, yel, dish, dish])
            m.rod(iron_d, (0, 0.35, 0), (0, 0.8, 0), 0.05, seg=5)
            m.ball(red, (0, 0.82, 0), 0.09, seg=6, rings=4)

    m.grime(1.3, '#5A4A3A', 0.5)
    m.blotch('#7A4A30', 0.35, 2.0, 0.62, mats=[galv, galv_d])
    advance(m, 0.4)
    ground_clamp(m)
    return m


# ====================================================================== Bruiser

def bruiser():
    m = Model('bruiser', scale=0.65)
    skin = M('#C98A6A', 0.6, tex=SKIN, noise=0.1, grime=0.9)
    scar_m = M('#9A5048', 0.6, tex=SKIN)
    stitch = M('#2A2422', 0.8)
    ink = M('#3E3A4A', 0.6, tex=SKIN)
    trunks = M('#2F4A8A', 0.75, tex=FABRIC, noise=0.1, grime=0.5)
    trim = M('#F0E8D8', 0.7, tex=FABRIC)
    mask = M('#C8282A', 0.55, tex=LEATHER, noise=0.08, grime=0.4)
    leather = M('#3E2C22', 0.7, tex=LEATHER, noise=0.1, grime=0.4)
    wrap = M('#E4DCC8', 0.9, tex=FABRIC, noise=0.1, grime=0.6)
    gold = steel('#E0A830', rough=0.3, metal=0.8, wear=0.3)
    redp = paint('#C42A24', rough=0.4, metal=0.3, wear=0.6)
    red_d = paint('#8A1E1C', rough=0.45, metal=0.3, wear=0.5)
    iron = steel('#5A5E66', metal=0.6)
    iron_d = steel('#34363C', metal=0.55)
    iron_l = steel('#A0A6AE', rough=0.3, metal=0.75)
    glow = M('#FF8A1E', 0.3, emit=0.85)
    boot = M('#E8E0D0', 0.6, tex=LEATHER, noise=0.08, grime=0.5)

    def flesh(since):
        m.blotch('#B07058', 0.45, 1.5, 0.55, since, [skin])

    hip = 1.6
    # ---------------------------------------------------------------- legs
    for s, b in ((-1, 4), (1, 5)):
        m.bone(b, (s * 0.6, hip, 0))
        with m.mirror(s):
            H, K, A = V3(0.6, hip, 0), V3(0.78, 0.98, -0.15), V3(0.82, 0.4, 0.02)
            L = Sculpt(0.055, 0.13)
            L.limb(H, K, 0.5, 0.38)
            L.muscle(H + [0.05, 0.15, -0.15], K + [0.03, 0.05, -0.2], 0.38, 0.34, k=0.1)
            L.limb(K, A, 0.36, 0.3)
            L.muscle(K + [0, 0, 0.18], A + [0, 0.05, 0.2], 0.32, 0.3, k=0.1)
            mk = m.mark()
            m.sculpt(skin, L, 400, fmat=lambda C: [trunks if c[1] > 1.3 else skin for c in C])
            flesh(mk)
            cuff(m, trim, lerp(H, K, 0.5), K, 0.5, 0.08, 12)
            # knee pad
            m.soft(leather, K + [0, 0, -0.28], (0.5, 0.42, 0.26), 0.09, seg=1)
            m.box(mask, K + [0, 0, -0.41], (0.28, 0.24, 0.05))
            cuff(m, leather, K, A, 0.4, 0.2, 10)
            fx = A[0]
            m.tube(boot, [(fx, 0.78, -0.04), (fx, 0.5, 0.0), (fx, 0.25, 0.02)], [0.37, 0.35, 0.36], seg=10, cap='flat')
            m.tube(mask, [(fx, 0.82, -0.05), (fx, 0.7, -0.03)], [0.4, 0.4], seg=10, cap='flat')
            m.tube(boot, [(fx, 0.26, 0.35), (fx, 0.28, 0.0), (fx, 0.23, -0.4), (fx, 0.2, -0.65)],
                   [(0.33, 0.22), (0.39, 0.26), (0.41, 0.2), (0.36, 0.17)], seg=10, cap='dome', sq=2.8)
            m.tube(mask, [(fx, 0.22, -0.5), (fx, 0.21, -0.68), (fx, 0.18, -0.8)], [(0.43, 0.22), (0.39, 0.2), (0.28, 0.14)], seg=10, cap='dome', sq=2.8)
            m.hull(RUB, [octo(0.0, 0.43, -0.9, 0.5, 0.18, fx), octo(0.1, 0.43, -0.9, 0.5, 0.18, fx)])
            for i in range(3):
                m.box(leather, (fx, 0.45 + i * 0.09, -0.36 - i * 0.015), (0.24, 0.035, 0.05), rot=(0, 0, 15 if i % 2 else -15))

    # ---------------------------------------------------------------- torso
    m.bone(0, (0, hip, 0))
    T = Sculpt(0.06, 0.25)
    T.ball((0, 1.75, 0), (1.0, 0.55, 0.72))
    T.ball((0, 2.4, -0.15), (1.1, 0.9, 0.85))
    T.ball((0, 3.15, 0.0), (1.4, 0.88, 0.92))
    T.ball((0, 3.65, 0.25), (1.05, 0.55, 0.7))
    T.muscle((1.2, 3.4, 0.2), (0.85, 2.35, 0.2), 0.42, 0.36, ref=(1, 0, 0), mirror=True)
    T.muscle((0.2, 4.1, 0.0), (1.3, 3.6, 0.05), 0.38, 0.34, ref=(0, 1, 0), k=0.18, mirror=True)
    T.limb((0, 3.6, -0.15), (0, 4.05, -0.4), 0.45, 0.38, k=0.15)
    T.muscle((0.08, 3.3, -0.78), (1.15, 3.42, -0.55), 0.4, 0.3, k=0.09, mirror=True)
    for i in range(3):
        T.ball((0.26, 2.85 - i * 0.3, -0.95 - (0.05 if i == 1 else 0) + (0.06 if i == 2 else 0)), (0.25, 0.16, 0.16), k=0.07, mirror=True)
    T.muscle((0.85, 2.8, -0.55), (0.65, 2.1, -0.62), 0.25, 0.22, k=0.1, mirror=True)
    T.ball((0.62, 3.45, 0.8), (0.42, 0.42, 0.22), k=0.15, mirror=True)
    T.limb((0, 2.4, 0.85), (0, 3.75, 1.02), 0.09, k=0.1, sub=True)
    core = copy_sculpt(T)
    T.ball((1.25, 3.4, 0), 0.52, k=0.18)
    T.ball((-1.15, 3.4, 0), 0.5, k=0.2)
    mk = m.mark()
    m.sculpt(skin, T, 1700, fmat=lambda C: [trunks if c[1] < 2.0 else skin for c in C])
    flesh(mk)
    S = Surf(core, 2.6)

    # champion belt
    S.belt(m, leather, 1.88, 2.2, 0.08, 0.1, 22)
    p = S.at(0, 2.05, 0.1)
    with m.at(p, (-5, 0, 0)):
        m.prism(gold, (0, 0, 0), [(-0.5, 0.12), (-0.3, 0.3), (0.3, 0.3), (0.5, 0.12), (0.5, -0.12), (0.3, -0.3), (-0.3, -0.3), (-0.5, -0.12)], 0.12, bevel=0.03)
        m.cyl(redp, (0, 0, -0.07), 0.2, 0.05, rot=(90, 0, 0), seg=12)
        star = [((0.15 if i % 2 == 0 else 0.065) * math.sin(i * math.pi / 5), (0.15 if i % 2 == 0 else 0.065) * math.cos(i * math.pi / 5)) for i in range(10)]
        m.prism(gold, (0, 0, -0.11), star, 0.04)
    for a in (50, 130):
        q = S.ring(2.04, [a], 0.1)[0]
        with m.at(q, (0, a - 90, 0)):
            m.box(gold, (0, 0, 0), (0.3, 0.26, 0.08), 0.03)

    # leather bandolier anchoring the gauntlet
    P, N = S.strap(m, leather, (0, 2.95, 0.0), (-1.0, 1.15, 0), 0.3, 0.12, 48)
    for i in range(1, 48, 3):
        m.rivets(gold, [P[i]], 0.055, N[i])
    q = P[36]
    with m.along(q - N[36] * 0.08, q + N[36]):
        m.cyl(iron_d, (0, 0.05, 0), 0.26, 0.1, seg=12, bevel=0.03)
        m.cyl(gold, (0, 0.11, 0), 0.18, 0.06, seg=12, bevel=0.02)
    # inked chevrons on the free side of the chest
    for i in range(3):
        y = 3.62 - i * 0.2
        pts = [S.at(0.45 + 0.08 * i, y + 0.05), S.at(0.72 + 0.05 * i, y - 0.06), S.at(1.0, y + 0.02)]
        S.ribbon(m, ink, spline(pts, 3), 0.1, 0.025, 0.6, 0.04)
    scar(m, core, scar_m, stitch, [S.at(-0.55, 2.65), S.at(-0.3, 2.45)], 0.045, 6)

    SH = V3(-1.45, 3.4, 0)
    stump(m, SH + [0.0, 0, 0], (-1, -0.1, -0.35), 0.5, iron_d, iron, iron_l, glow, 7)

    # ---------------------------------------------------------------- head
    m.bone(1, (0, 3.9, -0.35))
    hc = V3(0, 4.3, -0.55)
    Hd = Sculpt(0.035, 0.09)
    Hd.ball(hc, (0.5, 0.52, 0.52))
    Hd.box(hc + [0, -0.38, -0.2], (0.42, 0.2, 0.34), 0.15, k=0.11)
    Hd.ball(hc + [0, -0.52, -0.45], (0.22, 0.13, 0.15), k=0.08)
    Hd.limb(hc + [0, -0.2, 0.1], hc + [0, -0.5, 0.25], 0.36, 0.36)
    for s in (-1, 1):
        Hd.limb(hc + [s * 0.08, 0.12, -0.5], hc + [s * 0.37, 0.2, -0.38], 0.1, 0.09, k=0.06)
        Hd.ball(hc + [s * 0.31, -0.11, -0.37], (0.13, 0.1, 0.12), k=0.08)
    Hd.limb(hc + [0, 0.08, -0.52], hc + [0, -0.1, -0.62], 0.08, 0.11, k=0.06)
    for s in (-1, 1):
        Hd.ball(hc + [s * 0.2, 0.03, -0.52], (0.12, 0.09, 0.12), k=0.04, sub=True)
    Hd.box(hc + [0, -0.3, -0.56], (0.25, 0.08, 0.15), 0.04, k=0.03, sub=True)

    def maskf(C):
        q = C - hc
        bare = (q[:, 2] < -0.15) & (q[:, 1] < -0.17) & (np.abs(q[:, 0]) < 0.36)
        return [skin if b else mask for b in bare]
    mk = m.mark()
    m.sculpt(mask, Hd, 850, fmat=maskf)
    HS = Surf(Hd, 1.5)
    with m.at(hc):
        m.box(MOUTH, (0, -0.3, -0.42), (0.52, 0.18, 0.08))
        for i in range(6):
            m.box(TOOTH, (-0.19 + i * 0.076, -0.27, -0.5), (0.065, 0.07, 0.05))
            m.box(TOOTH, (-0.19 + i * 0.076, -0.345, -0.5), (0.065, 0.06, 0.05))
        for s in (-1, 1):
            m.ball(MOUTH, (s * 0.2, 0.03, -0.42), (0.13, 0.1, 0.06), seg=8, rings=5)
            m.ball(EYE, (s * 0.2, 0.03, -0.47), (0.085, 0.06, 0.05), seg=8, rings=5)
    # flame trim around the eyes and a crest
    for s in (-1, 1):
        th = np.linspace(0, 2 * math.pi, 17)
        inner = np.array([HS.at(s * 0.2 + math.cos(a) * 0.13, hc[1] + 0.03 + math.sin(a) * 0.1, 0.025) for a in th])
        outer = []
        for a in th:
            ox = math.cos(a) * s
            ext = 1.0 + 0.5 * max(0, ox) * (0.6 + 0.4 * math.sin(a * 5)) + 0.3 * max(0, math.sin(a))
            outer.append(HS.at(s * 0.2 + math.cos(a) * 0.13 * (1.35 * ext if ox > 0 else 1.3), hc[1] + 0.03 + math.sin(a) * 0.1 * 1.5 + 0.06 * max(0, ox), 0.02))
        m.shell(trim, np.array([inner, outer]), 0, out=(0, 0, -1))
    P, N = HS.loop(hc, (0, 1, 0), 0.03, 20, 0.42)
    m.strap(gold, P, 0.14, 0.05, normals=N)
    # mohawk crest of stiff bristles
    for i in range(7):
        a = math.radians(-35 + i * 22)
        d = V3(0, math.cos(a), math.sin(a))
        b = hc + d * 0.46
        h = 0.28 - abs(i - 2.5) * 0.03
        m.tube(M('#F2C230', 0.6, tex=FABRIC), [b, b + d * h * 0.6 + [0, 0, 0.04], b + d * h + [0, 0, 0.1]], [(0.08, 0.14), (0.06, 0.11), (0.01, 0.02)], seg=6, cap='flat', cap1='tip')
    # laces at the back
    for i in range(3):
        q = HS.at(0, hc[1] - 0.05 - i * 0.12, 0.02, back=True)
        m.box(trim, q, (0.2, 0.03, 0.04), rot=(0, 0, 20 if i % 2 else -20))
    rescale(m, mk, hc, 1.1, hc + [0, -0.02, -0.05])

    # ---------------------------------------------------------------- free arm (+X)
    S2, E, W = V3(1.45, 3.4, 0), V3(1.75, 2.5, -0.2), V3(1.7, 1.85, -0.65)
    m.bone(2, S2)
    A = brute_arm(S2, E, W, 0.68, 1, 0.05)
    mk = m.mark()
    m.sculpt(skin, A, 900)
    flesh(mk)
    d = unit(W - E)
    for i in range(4):
        t = 0.45 + i * 0.14
        cuff(m, wrap if i % 2 else wrap.dark(0.9), E + (W - E) * t, W + d, 0.43 - i * 0.015, 0.13, 10)
    fist(m, wrap, W, d, 0.68, (-0.8, 0, 0.6), 500, fmat=lambda z: mask if z < 0.2 else wrap)
    cuff(m, leather, lerp(S2, E, 0.62), E, 0.47, 0.16, 12, lip=gold)
    cuff(m, ink, lerp(S2, E, 0.82), E + (E - S2), 0.43, 0.07, 12)

    # ---------------------------------------------------------------- gauntlet arm (-X)
    m.bone(3, SH)
    m.ball(iron_d, SH, 0.7, seg=12, rings=8)
    m.cyl(iron, SH + [0.05, 0, 0], 0.75, 0.24, rot=(0, 0, 90), seg=14, bevel=0.05)
    # layered pauldron
    with m.at(SH + [-0.2, 0.08, 0], (0, 0, 30), 0.92):
        for i, (r, y) in enumerate(((0.78, 0.0), (0.74, -0.25))):
            m.lathe(redp if i == 0 else red_d, (0, y, 0), [(r, -0.15), (r * 1.02, -0.05), (r * 0.9, r * 0.4), (r * 0.6, r * 0.72), (0, r * 0.85)] if i == 0 else
                    [(r * 1.05, -0.2), (r * 1.05, -0.1), (r * 0.95, 0.15)], seg=16, scale=(0.95, 1, 1.05), smooth=50)
        m.lathe(gold, (0, 0, 0), [(0.8, -0.17), (0.83, -0.12), (0.82, -0.05)], seg=16, scale=(0.95, 1, 1.05), cap=False)
        for z in (-0.3, 0.3):
            m.cyl(gold, (-0.15, 0.56, z), 0.17, 0.14, seg=8)
            m.spike(iron_l, (-0.15, 0.6, z), (-0.22, 1.0, z * 1.15), 0.13, 6)
    E3, W3 = V3(-1.62, 2.75, -0.2), V3(-1.62, 1.9, -0.55)
    m.limb(red_d, SH, E3, 0.55, 0.45, seg=10)
    joint(m, iron_d, gold, E3, 0.45, 1.0, 12)

    d3 = unit(W3 - E3)
    # gauntlet frame: +Y down the forearm, +Z faces outward-front (back of the hand)
    with m.at(m=frame(E3, d3, (-0.75, 0.2, -0.65))), m.at(scale=0.88):
        m.hull(redp, [octo(-0.05, 0.45, -0.42, 0.45, 0.14), octo(0.35, 0.55, -0.5, 0.55, 0.18), octo(0.95, 0.6, -0.52, 0.6, 0.2), octo(1.15, 0.55, -0.48, 0.55, 0.18)], smooth=35)
        m.hull(gold, [octo(0.95, 0.63, -0.55, 0.63, 0.21), octo(1.07, 0.63, -0.55, 0.63, 0.21)])
        m.hull(iron_d, [octo(0.3, 0.57, -0.52, 0.57, 0.19), octo(0.4, 0.58, -0.53, 0.58, 0.19)])
        # vents
        m.box(iron_d, (0, 0.67, 0.57), (0.62, 0.46, 0.1))
        for i in range(3):
            m.box(glow, (0, 0.53 + i * 0.14, 0.625), (0.46, 0.07, 0.03))
        # side pistons driving the fist
        for sx in (-1, 1):
            m.piston(iron_d, CHROME, (sx * 0.66, 0.3, 0.0), (sx * 0.72, 1.4, 0.0), 0.11, 8)
            m.box(iron, (sx * 0.56, 0.32, 0), (0.3, 0.24, 0.34))
            m.box(iron, (sx * 0.64, 1.4, 0), (0.3, 0.2, 0.34))
        # fist block
        m.cyl(iron_d, (0, 1.2, 0), 0.4, 0.2, seg=10)
        m.hull(iron, [octo(1.25, 0.62, -0.45, 0.5, 0.15), octo(1.4, 0.72, -0.52, 0.58, 0.18), octo(1.85, 0.72, -0.52, 0.58, 0.18), octo(1.95, 0.64, -0.45, 0.5, 0.15)], smooth=35)
        m.hull(redp, [octo(1.35, 0.6, 0.4, 0.66, 0.1), octo(1.8, 0.62, 0.4, 0.68, 0.1)])
        m.prism(gold, (0, 1.57, 0.69), [(0, 0.18), (0.3, 0), (0, -0.18), (-0.3, 0)], 0.06)
        # four armoured fingers
        for i in range(4):
            x = -0.54 + i * 0.36
            m.box(iron_l, (x, 2.05, 0.3), (0.32, 0.36, 0.55), 0.07)
            m.box(iron, (x, 2.08, -0.2), (0.31, 0.32, 0.5))
            m.box(iron_d, (x, 1.85, -0.52), (0.3, 0.36, 0.26))
            m.spike(gold, (x, 2.2, 0.35), (x, 2.5, 0.4), 0.12, 4)
        m.box(gold, (0, 1.95, 0.6), (1.4, 0.16, 0.14), 0.04)
        # thumb
        m.box(iron, (0.78, 1.55, -0.2), (0.3, 0.55, 0.4), 0.08, rot=(0, 0, -10))
        m.box(iron_l, (0.6, 1.8, -0.62), (0.6, 0.28, 0.28), 0.07)

    m.grime(1.0, '#4A3A2C', 0.45)
    advance(m, 0.4)
    ground_clamp(m)
    return m


MODELS = [('dredger', dredger, (1.8, 12)), ('hijacker', hijacker, (1.6, 12)), ('bruiser', bruiser, (1.3, 12))]
