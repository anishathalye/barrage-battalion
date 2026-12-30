"""Specialist zombies and elite mutation attachments.

Bones: 0 torso, 1 head, 2 arm on -X, 3 arm on +X, 4 leg on -X, 5 leg on +X.
The riot zombie carries its shield on bone 7, which follows the torso and can be hidden.
"""
import math, random
from contextlib import contextmanager
import numpy as np
from meshkit import Model, M, Sculpt, lerp, add, unit, sstep, bez, hexc, grid_tris, METAL, RUST, FABRIC, SKIN, LEATHER
from models_zombies import EYE, SOCKET, MOUTH, TOOTH, BLOOD, SHOE, cloth, flesh, Surface

NAIL = M('#4A3A30', 0.6)
STRAP = M('#3E302A', 0.8, tex=LEATHER, noise=0.1)
SIDES = ((-1, 4, 2), (1, 5, 3))


def steel(c='#7C828A', **kw):
    d = dict(rough=0.45, metal=0.4, tex=METAL, noise=0.06, grime=0.4)
    d.update(kw)
    return M(c, **d)


def painted(c, **kw):
    d = dict(rough=0.5, metal=0.15, tex=METAL, noise=0.1, grime=0.4)
    d.update(kw)
    return M(c, **d)


def rust(c='#8A4A2C', **kw):
    d = dict(rough=0.75, metal=0.25, tex=RUST, noise=0.18, grime=0.4)
    d.update(kw)
    return M(c, **d)


def V(*a):
    return np.array(a if len(a) > 1 else a[0], float)


# ------------------------------------------------------------------ helpers

def _rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def _rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])


@contextmanager
def limb_pose(m, bone, pivot, mode):
    """Author an arm in the middle of its swing; the shader's mean rotation is undone here."""
    m.bone(bone, pivot)
    if mode == 3:
        R = _rx(0.6)
    else:
        R = _rz(-0.1) @ _rx(0.0) if bone == 2 else _rz(0.1) @ _rx(0.1)
    p = V(pivot)
    X = np.eye(4)
    X[:3, :3] = R.T
    X[:3, 3] = p - R.T @ p
    with m.at(m=X):
        yield


def gem(m, mat, c, r, n=(0, 0, -1), seg=6, h=0.5, ry=1.0, up=(0, 1, 0)):
    """Cheap domed stud facing along n (eyes, rivets, sockets)."""
    c, n = V(c), unit(n)
    x = unit(np.cross(up, n))
    y = np.cross(n, x)
    a = np.arange(seg) * 2 * math.pi / seg
    ring = c + (np.cos(a)[:, None] * x + np.sin(a)[:, None] * y * ry) * r
    P = np.vstack([ring, c + n * r * h])
    m.emit(P, [(i, (i + 1) % seg, seg) for i in range(seg)], mat, 180, closed=False, out=n)


def eyes(m, r, x=0.38, y=0.05, z=-0.86, size=1.0):
    for s in (-1, 1):
        n = (s * 0.3, 0.1, -1)
        c = V(s * x * r, y * r, z * r)
        gem(m, SOCKET, c, 0.3 * r * size, n, 7, 0.35, 0.85)
        gem(m, EYE, c + unit(n) * 0.07 * r * size, 0.17 * r * size, n, 6, 0.6, 0.9)


def lod_eyes(m, c, w, h=0.035, mat=EYE):
    for s in (-1, 1):
        x, y, z = c[0] + s * w, c[1], c[2]
        m.quad(mat, [(x - h, y - h, z), (x + h, y - h, z), (x + h, y + h, z), (x - h, y + h, z)], out=(0, 0, -1))


def claw(m, skin, nail, wrist, d, up, r, length=1.0, side=1, spread=1.0):
    """Chunky three-fingered claw reaching from `wrist` along d."""
    d = unit(d)
    x = unit(np.cross(d, up))
    u = np.cross(x, d)
    w = V(wrist)
    L = r * length
    palm = w + d * L * 0.9
    m.tube(skin, [w - d * r * 0.4, palm, palm + d * L * 0.7], [(r * 0.85, r * 0.75), (r * 1.3, r * 0.75), (r * 1.25, r * 0.6)],
           seg=6, cap=None, cap1='flat', ref=x)
    for i in (-1, 0, 1):
        a = palm + d * L * 0.5 + x * i * r * 0.8
        b = a + d * L * 0.95 + x * i * r * 0.35 * spread + u * r * 0.25
        c = b + d * L * 0.75 - u * r * 0.8
        m.tube(skin, [a, b, c], [r * 0.44, r * 0.38, r * 0.1], seg=4, cap=None, cap1=None, mats=[skin, nail], ref=x, phase=0.5)
    t = palm - x * side * r * 1.0
    m.tube(skin, [t, t + d * L * 0.6 - x * side * r * 0.7 * spread - u * r * 0.3, t + d * L * 1.2 - x * side * r * 0.7 * spread - u * r * 0.6],
           [r * 0.44, r * 0.36, r * 0.1], seg=4, cap=None, mats=[skin, nail])


def fist(m, mat, c, d, r, up=(0, 1, 0), side=1, knuckle=None):
    """Blocky clenched fist centred at c, knuckles facing d."""
    d = unit(d)
    x = unit(np.cross(d, up))
    u = np.cross(x, d)
    c = V(c)
    m.tube(mat, [c - d * r * 0.9, c - d * r * 0.1, c + d * r * 0.7], [(r * 0.7, r * 0.65), (r * 1.05, r * 0.95), (r * 1.0, r * 0.85)],
           seg=8, cap=None, cap1='dome', ref=x, sq=3.0, phase=0.5)
    m.tube(knuckle or mat.dark(0.8), [c + d * r * 0.72 + u * r * 0.45 - x * r * 0.85, c + d * r * 0.85 + u * r * 0.5, c + d * r * 0.72 + u * r * 0.45 + x * r * 0.85],
           [r * 0.3, r * 0.36, r * 0.3], seg=4, cap='tip', ref=u)
    t = c - x * side * r * 0.95 - u * r * 0.2
    m.tube(mat, [t - d * r * 0.5, t + d * r * 0.5 - u * r * 0.3 + x * side * r * 0.3], [r * 0.36, r * 0.3], seg=5, cap=None, cap1='dome')


def plate(m, mat, pts, thick, bev=0.015, edge=None, back=True):
    """Bevelled plate from a 2D outline, front face toward -Z at z=-thick/2."""
    P = np.asarray(pts, float)
    c = P.mean(0)
    n = len(P)
    z0, z1 = -thick / 2, thick / 2

    def ring(k, z):
        d = P - c
        L = np.linalg.norm(d, axis=1, keepdims=True)
        q = c + d * np.maximum(L - k, 0) / L
        return np.column_stack([q, np.full(n, z)])
    rings = [ring(bev * 1.3, z0), ring(0, z0 + bev), ring(0, z1)] if bev > 0 else [ring(0, z0), ring(0, z1)]
    G = np.array(rings)
    T, row = grid_tris(len(G), n)
    W = np.vstack([G.reshape(-1, 3), [[c[0], c[1], z0]], [[c[0], c[1], z1]]])
    f0, f1 = len(W) - 2, len(W) - 1
    o = (len(G) - 1) * n
    # orientation of the outline
    area = sum(P[i, 0] * P[(i + 1) % n, 1] - P[(i + 1) % n, 0] * P[i, 1] for i in range(n))
    cap0 = [(f0, (i + 1) % n, i) for i in range(n)]
    cap1 = [(f1, o + i, o + (i + 1) % n) for i in range(n)] if back else []
    T = np.vstack([T, cap0] + ([cap1] if cap1 else []))
    em = edge or mat.dark(1.3)
    fm = [em if (r == 0 and bev > 0) else mat for r in row] + [mat] * (len(cap0) + len(cap1))
    if area < 0:
        T = T[:, ::-1]
    m.emit(W, T, mat, 35, closed=back, fmat=fm, weight=2.0)


def frame(c, n, up=(0, 1, 0), roll=0.0):
    """Matrix placing a plate (front toward -Z) at c, facing n."""
    n = unit(n)
    z = -n
    x = unit(np.cross(up, z))
    y = np.cross(z, x)
    if roll:
        a = math.radians(roll)
        x, y = x * math.cos(a) + y * math.sin(a), y * math.cos(a) - x * math.sin(a)
    X = np.eye(4)
    X[:3, 0], X[:3, 1], X[:3, 2], X[:3, 3] = x, y, z, c
    return X


def patch(m, S, mat, ts, arc, off=0.02, seg=6, thick=0.0, inner=None, jag=0.0, seed=0):
    """Curved panel lying on a lofted torso. arc may be a pair or one pair per row."""
    rnd = np.random.default_rng(seed)
    G, N = [], []
    j = rnd.uniform(-1, 1, seg + 1) * jag
    for i, t in enumerate(ts):
        a0, a1 = arc[i] if np.ndim(arc) == 2 else arc
        A = np.linspace(a0, a1, seg + 1)
        o = off[i] if np.ndim(off) else off
        tt = [t + (j[k] if i == 0 else 0) for k in range(seg + 1)]
        G.append([S.at(q, a, o) for q, a in zip(tt, A)])
        N.append([S.n(q, a) for q, a in zip(tt, A)])
    m.shell(mat, np.array(G), thick, out=np.array(N), inner=inner)


def belt(m, S, mat, t0, t1, off=0.015, seg=10, off1=None):
    m.tube(mat, [S.c(t0), S.c(t1)], [S.r(t0, off), S.r(t1, off if off1 is None else off1)], seg=seg, cap=None)


def dome(m, mat, c, r, axis=(0, 1, 0), seg=8, prof=((1.0, -0.2), (0.95, 0.25), (0.65, 0.75), (0, 1.0)), mats=None, ref=(1, 0, 0), smooth=70):
    """Open cap (pauldron, knee guard) whose pole points along axis."""
    c = V(c)
    with m.along(c, c + unit(axis), ref):
        m.lathe(mat, (0, 0, 0), prof, seg=seg, scale=r, smooth=smooth, cap=False, mats=mats)


def glowball(m, c, r, core, edge, emit=0.6, seg=10, rings=6, focus=(0, 0.3, -1), rot=(0, 0, 0), wob=0.0):
    """Emissive ellipsoid shaded from a hot core to a deeper rim."""
    mat = M(core, 0.35, emit=emit)
    th = np.linspace(-math.pi / 2, math.pi / 2, rings + 1)
    a = np.arange(seg) * 2 * math.pi / seg
    D = np.stack([np.cos(th)[:, None] * np.cos(a)[None], np.repeat(np.sin(th)[:, None], seg, 1), np.cos(th)[:, None] * np.sin(a)[None]], -1)
    k = 1 + wob * np.sin(a * 3 + th[:, None] * 2)
    P = D * V(r) * k[..., None]
    f = sstep(0.1, 1.0, D @ unit(focus))[..., None]
    C = np.array(hexc(edge)) * (1 - f) + np.array(hexc(core)) * f
    with m.at(c, rot):
        m.skin(mat, P[:, ::-1], True, None, None, col=C[:, ::-1])


def boot(m, mat, x, z, r, seg=6):
    m.tube(mat, [(x, r * 0.8, z), (x, r * 1.9, z)], [r * 0.95, r * 0.9], seg=seg, cap=None, cap1='flat')
    m.tube(mat, [(x, r * 0.8, z + r * 1.0), (x, r * 0.9, z), (x, r * 0.65, z - r * 1.3), (x, r * 0.55, z - r * 2.0)],
           [(r * 0.85, r * 0.8), (r, r * 0.9), (r * 1.1, r * 0.65), (r * 0.95, r * 0.52)], seg=seg, cap='dome', sq=3.0)


def leg(m, mat, H, K, A, r, seg=7, mats=None):
    m.tube(mat, [add(H, (0, r * 0.3, 0)), lerp(H, K, 0.5), K, lerp(K, A, 0.4), A],
           [r, r * 0.95, r * 0.78, r * 0.8, r * 0.68], seg=seg, cap='dome', cap1='flat', mats=mats)


def arm(m, mat, S, E, H, r, seg=7, mats=None, cap='dome', fore=0.9):
    m.tube(mat, [S, lerp(S, E, 0.5), E, lerp(E, H, 0.35), H], [r * 1.1, r, r * 0.78, r * fore, r * 0.65],
           seg=seg, cap=cap, cap1=None, mats=mats)


def skull(m, skin, r, wide=1.0, jaw=1.0, seg=9, mouth=True, teeth=True, nose=True, brow=0.16, eye=1.0):
    """Head centred at the origin facing -Z, with an angled brow and a heavy jaw."""
    def warp(R, C):
        P = R - C[:, None]
        y = C[:, 1:2] / r
        R = R.copy()
        R[..., 0] -= P[..., 0] * 0.16 * np.exp(-((y + 0.3) / 0.22) ** 2) * (np.abs(P[..., 0]) / r) * (P[..., 2] < 0)
        return R
    secs = [(-0.98, 0.45 * jaw, 0.45, -0.4), (-0.72, 0.72 * jaw, 0.72, -0.25), (-0.3, 0.84, 0.9, -0.08), (0.1, 0.95, 1.0, 0.0),
            (0.5, 0.92, 1.0, 0.05), (0.85, 0.6, 0.7, 0.08)]
    mk = m.mark()
    m.body(skin, [(y * r, a * r * wide, b * r, z * r) for y, a, b, z in secs], seg=seg, warp=warp, cap='flat', cap1='dome')
    m.stain((0, -0.75 * r, -0.8 * r), 0.55 * r, BLOOD, 0.6, mk)
    w = r * wide
    if brow:
        m.tube(skin.dark(0.82), [(-0.75 * w, 0.42 * r, -0.62 * r), (-0.35 * w, 0.3 * r, -0.95 * r), (0, 0.2 * r, -1.0 * r),
                                 (0.35 * w, 0.3 * r, -0.95 * r), (0.75 * w, 0.42 * r, -0.62 * r)],
               [brow * 0.7 * r, brow * r, brow * 0.8 * r, brow * r, brow * 0.7 * r], seg=4, cap='tip', ref=(0, 1, 0))
    eyes(m, r, 0.38 * wide, 0.04, -0.9, eye)
    if nose:
        m.spike(skin.dark(0.85), (0, -0.08 * r, -0.92 * r), (0, -0.25 * r, -1.18 * r), 0.14 * r, 4)
    if mouth:
        gem(m, MOUTH, (0, -0.56 * r, -0.9 * r), 0.4 * w, (0, -0.15, -1), 7, 0.3, 0.55)
        if teeth:
            for i in (-1, 0, 1):
                m.spike(TOOTH, (i * 0.18 * w, -0.4 * r, -0.97 * r), (i * 0.18 * w, -0.6 * r, -1.02 * r), 0.07 * r, 3)


def rag(m, mat, top, w, length, out, rnd, n=3, flare=0.05, cols=2, thick=0.0):
    """Hanging torn cloth panel."""
    top, out = V(top), unit(out)
    t = unit(np.cross((0, 1, 0), out))
    G = []
    ends = [length * rnd.uniform(0.6, 1.15) for _ in range(cols + 1)]
    for i in range(n + 1):
        f = i / n
        G.append([top + t * w * (k / cols - 0.5) * (1 + 0.15 * f) + out * flare * f * f - V(0, ends[k] * f, 0) for k in range(cols + 1)])
    m.shell(mat, np.array(G), thick, out=out)


class ShieldModel(Model):
    """Bakes occlusion for the body without the shield, so it stays lit once the shield breaks."""

    def bake_ao(self, dist=1.0, rays=16, strength=0.8, ground=True):
        allc = self.chunks
        super().bake_ao(dist, rays, strength, ground)
        keep = [(c, c.ao, c.C) for c in allc if c.part == 7]
        body = [c for c in allc if c.part != 7]
        for c, col in zip(body, self._raw):
            c.C = col
        self.chunks = body
        super().bake_ao(dist, rays, strength, ground)
        self.chunks = allc

    def seal(self):
        self._raw = [c.C.copy() for c in self.chunks if c.part != 7]
        return self


# ================================================================== riot

RIOT = dict(hip=0.6, lx=0.17, neck=(0, 1.17, -0.1), head=(0, 1.37, -0.17), sh=(0.33, 1.1, -0.06),
            el=(0.45, 0.88, -0.16), ha=(0.25, 1.0, -0.36), shield=(0, 0.8, -0.65))
RIOT_SPINE = [(0, 0.53, 0.02), (0, 0.66, 0.02), (0, 0.82, 0.0), (0, 0.98, -0.03), (0, 1.12, -0.06), (0, 1.2, -0.1)]
RIOT_RAD = [(0.2, 0.15), (0.26, 0.19), (0.27, 0.21), (0.31, 0.22), (0.32, 0.2), (0.16, 0.13)]


def riot_mats(lod=False):
    k = dict(noise=0) if lod else {}
    return dict(suit=cloth('#B83A2E', **k), pant=cloth('#4A3034', **k), skin=flesh('#CFA08A', **k),
                gear=painted('#454A52', rough=0.55, **k), gear2=painted('#6A6E76', rough=0.5, **k),
                face=painted('#A8A49C', rough=0.5, metal=0.25, **k), red=painted('#C8322A', **k),
                mark=M('#E8DCC0', 0.6), glass=M('#1C2228', 0.15, 0.3), glove=M('#2E2A2A', 0.7, tex=LEATHER), mitt=M('#6A4A3A', 0.7, tex=LEATHER))


def riot_pivot(s):
    # The pivot sits midway along the arm so the fist drifts less from the shield grip.
    S, H = V(RIOT['sh']), V(RIOT['ha'])
    p = S + (H - S) * V(0.0, 0.5, 0.5)
    return (s * p[0], p[1], p[2])


def sx(p, s):
    return (s * p[0], p[1], p[2])


def shield_pt(u, v, off=0.0):
    """Point on the curved shield face. u in -1..1 across, v in 0..1 up."""
    hw = 0.4 + 0.05 * math.sin(min(v * 1.6, 1) * math.pi / 2) - 0.07 * max(0, v - 0.85) / 0.15 - 0.05 * max(0, 0.1 - v) / 0.1
    x = u * hw
    y = -0.5 + v * 1.0
    z = 0.08 * u * u - off
    return (x, y, z)


SHIELD_ROT = (10, 0, 0)


def shield_grid(us, vs, off=0.0):
    return np.array([[shield_pt(u, v, off) for u in us] for v in vs])


def riot():
    m = ShieldModel('riot', scale=0.15)
    K = riot_mats()
    suit, pant, skin, gear, gear2 = K['suit'], K['pant'], K['skin'], K['gear'], K['gear2']
    hip = RIOT['hip']
    for s, b, _ in SIDES:
        x = s * RIOT['lx']
        m.bone(b, (x, hip, 0))
        H, Kn, A = (x, hip, 0), (x * 1.15, 0.35, -0.08), (x * 1.2, 0.12, 0.03)
        mk = m.mark()
        leg(m, pant, H, Kn, A, 0.135, 7)
        m.grime(0.4, '#2A201C', 0.5, mk)
        dome(m, gear2, add(Kn, (0, 0.01, -0.07)), (0.1, 0.08, 0.11), (0, 0.1, -1), 7, ((0.9, -0.6), (1, 0.0), (0.8, 0.6), (0, 1)), ref=(1, 0, 0))
        m.band(gear, [lerp(Kn, A, 0.25), lerp(Kn, A, 0.8)], [0.125, 0.105], (20, 160), seg=4, thick=0.0)
        boot(m, K['glove'], A[0], A[2], 0.1)

    m.bone(0, (0, hip, 0))
    S = Surface(m, RIOT_SPINE, RIOT_RAD)
    mk = m.mark()
    m.tube(suit, RIOT_SPINE, RIOT_RAD, seg=10, sub=2, mats=[pant, suit, suit, suit, suit], cap='flat', cap1='dome')
    m.stain(S.at(0.4, 0), 0.16, BLOOD, 0.6, mk, [suit])
    # armoured vest, front and back
    for arc in ((35, 145), (215, 325)):
        patch(m, S, gear, [0.36, 0.52, 0.68, 0.82], arc, 0.035, 5, 0.04)
    for t in (0.4, 0.5):
        patch(m, S, gear2, [t, t + 0.07], (50, 130), [0.06, 0.05], 5)
    # chest emblem and pouches
    with m.at(m=frame(S.at(0.7, 90, 0.05), S.n(0.7, 90))):
        plate(m, K['red'], [(-0.09, 0.07), (0.09, 0.07), (0.08, -0.02), (0, -0.09), (-0.08, -0.02)], 0.02, 0.008, back=False)
        m.quad(K['mark'], [(-0.05, 0.03, -0.014), (0.05, 0.03, -0.014), (0.05, 0.0, -0.014), (-0.05, 0.0, -0.014)], out=(0, 0, -1))
    patch(m, S, K['mark'], [0.6, 0.68], (235, 305), 0.05, 5)
    belt(m, S, STRAP, 0.24, 0.34, 0.025, 10)
    for a in (55, 125):
        with m.at(m=frame(S.at(0.29, a, 0.04), S.n(0.29, a))):
            m.box(STRAP.dark(1.4), (0, 0, 0), (0.1, 0.11, 0.06), 0.015, smooth=180)
    with m.at(m=frame(S.at(0.29, 90, 0.035), S.n(0.29, 90))):
        m.box(K['face'], (0, 0, 0), (0.09, 0.07, 0.03))
    # groin flap
    patch(m, S, gear, [0.02, 0.24], [(75, 105), (62, 118)], [0.07, 0.035], 2)
    # collar
    m.tube(gear2, [(0, 1.15, -0.07), (0, 1.25, -0.1)], [(0.2, 0.18), (0.17, 0.16)], seg=10, cap=None, fixed=(0, 1, 0))
    # shoulder pads ride on the torso and cover the arm roots
    for s in (-1, 1):
        m.ball(suit, sx(RIOT['sh'], s), (0.135, 0.14, 0.15), seg=7, rings=4)
        c = V(sx(RIOT['sh'], s)) + V(0.03 * s, 0.03, 0)
        ax = (s * 0.75, 1, 0)
        dome(m, gear, c, (0.19, 0.17, 0.2), ax, 8, ((0.7, -0.7), (1.04, -0.35), (1.05, -0.05), (0.92, 0.5), (0.55, 0.9), (0, 1.0)), [gear, K['red'], gear, gear, gear2], ref=(0, 0, 1), smooth=40)
        dome(m, gear2, c + V(0.08 * s, -0.12, 0), (0.16, 0.13, 0.14), (s, 0.4, 0), 7, ((0.7, -0.6), (1.0, -0.25), (0.9, 0.3), (0, 0.9)), ref=(0, 0, 1), smooth=40)

    # head in a riot helmet
    m.bone(1, RIOT['neck'])
    hr = 0.185
    m.tube(skin, [add(RIOT['neck'], (0, -0.06, 0.03)), add(RIOT['head'], (0, -0.05, 0.03))], [0.1, 0.09], seg=6, cap=None)
    with m.at(RIOT['head'], (16, 0, -6)):
        skull(m, skin, hr, 1.05, 1.2, eye=1.25)
        with m.at((0, 0.32 * hr, 0.08 * hr), (16, 0, 0)):
            R = hr * 1.2
            m.lathe(gear, (0, 0, 0), [(R * 1.08, -0.01), (R * 1.04, 0.03), (R * 0.98, R * 0.4), (R * 0.75, R * 0.78), (R * 0.38, R * 0.98), (0, R * 1.03)],
                    seg=10, smooth=70, cap=False, mats=[K['red'], gear, gear, gear, gear], scale=(1, 0.95, 1.06))
            # crest stripe
            m.tube(K['red'], [(0, R * 0.55, -R * 0.95), (0, R * 0.93, -R * 0.5), (0, R * 1.0, 0.0), (0, R * 0.9, R * 0.55), (0, R * 0.5, R * 1.0)],
                   [(0.035, 0.02)], seg=4, cap='tip', ref=(1, 0, 0), phase=0.5)
            # neck guard
            m.band(gear2, [(0, 0.0, 0), (0, -R * 0.75, 0.02)], [(R * 1.05, R * 1.1), (R * 1.12, R * 1.2)], (150, 390), seg=7, thick=0.0, fixed=(0, 1, 0))
            # raised visor
            m.band(K['glass'], [(0, R * 0.12, -0.01), (0, R * 0.5, -0.01)], [(R * 1.12, R * 1.2), (R * 1.0, R * 1.08)], (30, 150), seg=6, thick=0.0, fixed=(0, 1, 0))
            for s in (-1, 1):
                m.cyl(gear2, (s * R * 1.05, -0.01, 0), 0.05, 0.04, rot=(0, 0, 90), seg=6)

    # arms braced in front of the chest
    for s, _, b in SIDES:
        Sh, E, H = sx(RIOT['sh'], s), sx(RIOT['el'], s), sx(RIOT['ha'], s)
        with limb_pose(m, b, riot_pivot(s), 2):
            arm(m, suit, Sh, E, H, 0.1, 7, fore=1.0)
            m.tube(gear, [lerp(E, H, 0.2), lerp(E, H, 0.8)], [0.118, 0.1], seg=7, cap='flat')
            fist(m, K['mitt'], add(H, (-s * 0.03, 0.02, -0.04)), (-s * 0.6, 0.3, -1), 0.09, side=s, knuckle=K['face'])

    # shield
    m.bone(7, RIOT['shield'])
    with m.at(RIOT['shield'], SHIELD_ROT):
        us = np.linspace(-1, 1, 7)
        vs = [0, 0.1, 0.5, 0.85, 1.0]
        G = shield_grid(us, vs)
        out = np.dstack([-G[..., 0] * 0.8, np.zeros(G.shape[:2]), -np.ones(G.shape[:2])])
        mk = m.mark()
        m.shell(K['face'], G, 0.04, out=out, inner=gear)
        m.blotch('#8A5A40', 0.55, 1.6, 0.56, mk, [K['face']])
        m.gradient(0.3, 1.2, 0.75, 1.05, mk, [K['face']])
        # rim
        rim = [shield_pt(u, 0, 0.0) for u in us] + [shield_pt(1, v) for v in vs[1:]] + [shield_pt(u, 1) for u in us[::-1][1:]] + [shield_pt(-1, v) for v in vs[::-1][1:]]
        m.tube(gear, [add(p, (0, 0, 0.015)) for p in rim], 0.035, seg=4, cap=None, ref=(0, 0, 1), phase=0.5)
        # viewport
        m.shell(gear, shield_grid(np.linspace(-0.72, 0.72, 5), [0.72, 0.9], 0.008), 0, out=(0, 0, -1))
        m.shell(K['glass'], shield_grid(np.linspace(-0.62, 0.62, 5), [0.75, 0.87], 0.016), 0, out=(0, 0, -1))
        m.quad(M('#8FA0AE', 0.2, 0.3), [shield_pt(-0.45, 0.76, 0.024), shield_pt(-0.3, 0.76, 0.024), shield_pt(-0.15, 0.86, 0.024), shield_pt(-0.3, 0.86, 0.024)], out=(0, 0, -1))
        # chevrons
        cu = np.linspace(-0.85, 0.85, 7)
        mk = m.mark()
        for v0 in (0.3, 0.5):
            Gc = np.array([[shield_pt(u, v0 + 0.14 * abs(u) + dv, 0.01) for u in cu] for dv in (0, 0.11)])
            m.shell(K['red'], Gc, 0, out=(0, 0, -1))
        m.blotch('#7A3A30', 0.5, 2.0, 0.5, mk)
        m.gradient(0.5, 1.0, 0.8, 1.05, mk)
        m.shell(gear, shield_grid(us, [0.1, 0.2], 0.01), 0, out=(0, 0, -1))
        for u in (-0.8, 0.8):
            for v in (0.15, 0.93):
                gem(m, K['face'], shield_pt(u, v, 0.012), 0.025, seg=4)
        # cross brace on the back
        m.tube(gear2, [shield_pt(u, 0.45, -0.05) for u in (-0.9, 0, 0.9)], 0.025, seg=4, cap='flat', ref=(0, 1, 0))
    # vertical grips the fists slide along
    for s in (-1, 1):
        H = V(sx(RIOT['ha'], s)) + V(-s * 0.04, 0.02, -0.06)
        a, b = H + V(0, -0.13, 0), H + V(0, 0.13, 0)
        m.tube(STRAP, [V(a[0], a[1] - 0.03, -0.6), a, b, V(b[0], b[1] + 0.03, -0.55)], 0.025, seg=5, cap=None)
    return m.seal()


def riot_lod():
    m = ShieldModel('riot_lod', lod=True)
    K = riot_mats(True)
    hip = RIOT['hip']
    for s, b, _ in SIDES:
        x = s * RIOT['lx']
        m.bone(b, (x, hip, 0))
        m.tube(K['pant'], [(x, hip + 0.04, 0), (x * 1.15, 0.35, -0.08), (x * 1.2, 0.08, 0.03)], [0.135, 0.11, 0.09], seg=5, cap=None)
        m.box(K['glove'], (x * 1.2, 0.07, -0.03), (0.18, 0.14, 0.3), skip=('-y',))
    m.bone(0, (0, hip, 0))
    m.tube(K['suit'], [RIOT_SPINE[i] for i in (0, 1, 3, 5)], [(0.24, 0.17), (0.27, 0.2), (0.34, 0.25), (0.22, 0.16)], seg=7, cap=None, cap1='flat',
           mats=[K['pant'], K['gear'], K['gear']])
    for s in (-1, 1):
        dome(m, K['gear'], V(sx(RIOT['sh'], s)) + V(0.04 * s, 0.02, 0), (0.2, 0.18, 0.21), (s * 0.75, 1, 0), 6, ((1.0, -0.5), (1.0, 0.3), (0, 1.0)), [K['red'], K['gear']], ref=(0, 0, 1))
    m.bone(1, RIOT['neck'])
    with m.at(RIOT['head'], (16, 0, -6)):
        m.ball(K['skin'], (0, -0.04, -0.01), (0.18, 0.22, 0.18), seg=6, rings=4)
        m.lathe(K['gear'], (0, 0.05, 0.02), [(0.17, -0.04), (0.24, 0.0), (0.2, 0.13), (0, 0.24)], seg=6, smooth=70, cap=False, mats=[K['gear'], K['gear'], K['red']], rot=(16, 0, 0))
        lod_eyes(m, (0, 0.0, -0.185), 0.065, 0.03)
    for s, _, b in SIDES:
        Sh, E, H = sx(RIOT['sh'], s), sx(RIOT['el'], s), sx(RIOT['ha'], s)
        with limb_pose(m, b, riot_pivot(s), 2):
            m.tube(K['suit'], [add(Sh, (-s * 0.12, 0.02, 0)), E, add(H, (-s * 0.04, 0.02, -0.06))], [0.14, 0.11, 0.1], seg=5, cap=None, cap1='flat', mats=[K['suit'], K['gear']])
    m.bone(7, RIOT['shield'])
    with m.at(RIOT['shield'], SHIELD_ROT):
        us = [-1, -0.4, 0.4, 1]
        m.shell(K['face'].dark(0.9), shield_grid(us, [0, 0.5, 1.0]), 0.04, out=(0, 0, -1), inner=K['gear'])
        m.shell(K['glass'], shield_grid([-0.7, 0, 0.7], [0.73, 0.89], 0.02), 0, out=(0, 0, -1))
        for v0 in (0.3, 0.5):
            Gc = np.array([[shield_pt(u, v0 + 0.14 * abs(u) + dv, 0.02) for u in (-0.85, 0, 0.85)] for dv in (0, 0.11)])
            m.shell(K['red'], Gc, 0, out=(0, 0, -1))
        m.shell(K['gear'], shield_grid(us, [0.0, 0.2], 0.02), 0, out=(0, 0, -1))
    for s in (-1, 1):
        H = V(sx(RIOT['ha'], s)) + V(-s * 0.04, 0.02, -0.06)
        m.tube(STRAP, [H + V(0, 0, 0.03), V(H[0], H[1], -0.58)], 0.04, seg=3, cap=None)
    return m.seal()


# ================================================================== saboteur

def saboteur():
    m = Model('saboteur', scale=0.15)
    rnd = random.Random(5)
    jacket = cloth('#5C4A44'); hood = cloth('#7A1E24'); pant = cloth('#2E2A30'); skin = flesh('#C8A08C')
    canvas = cloth('#A08A62', noise=0.12)
    iron, dark, bright = steel('#6E747C'), steel('#3A3D42'), steel('#C4C8CC', rough=0.3, metal=0.6)
    tool = painted('#C8402A')
    gate = M('#35B6FF', 0.3, emit=0.7)
    spark = M('#FFB030', 0.3, emit=0.9)
    hot = M('#E8601A', 0.4, emit=0.6)
    hip = 0.62
    for s, b, _ in SIDES:
        x = s * 0.1
        m.bone(b, (x, hip, 0))
        H, Kn, A = (x, hip, 0), (x * 1.2, 0.37, -0.12), (x * 1.2, 0.12, 0.05)
        leg(m, pant, H, Kn, A, 0.088, 6)
        dome(m, dark, add(Kn, (0, 0, -0.05)), (0.065, 0.045, 0.075), (0, 0, -1), 6, ((1, -0.4), (0.8, 0.5), (0, 1)))
        boot(m, SHOE, A[0], A[2], 0.078)

    m.bone(0, (0, hip, 0))
    spine = [(0, 0.57, 0.03), (0, 0.68, 0.0), (0, 0.8, -0.05), (0, 0.92, -0.12), (0, 1.01, -0.19), (0, 1.05, -0.24)]
    rad = [(0.12, 0.1), (0.145, 0.11), (0.125, 0.1), (0.18, 0.125), (0.2, 0.12), (0.1, 0.09)]
    S = Surface(m, spine, rad)
    mk = m.mark()
    m.tube(jacket, spine, rad, seg=10, sub=2, mats=[pant, jacket, jacket, jacket, jacket], cap='flat', cap1='flat')
    m.stain(S.at(0.55, 110), 0.12, BLOOD, 0.6, mk, [jacket])
    m.tube(jacket.dark(0.75), [S.c(0.35), S.c(0.22)], [S.r(0.35, 0.01), S.r(0.22, 0.03)], seg=10, cap=None, jag=(1, 0.04, 4))
    belt(m, S, STRAP, 0.3, 0.38, 0.02)
    for a in (55, 125):
        with m.at(m=frame(S.at(0.33, a, 0.035), S.n(0.33, a))):
            m.box(canvas.dark(0.8), (0, 0, 0), (0.08, 0.09, 0.05))
    for s in (-1, 1):
        f = 62 if s > 0 else 118
        P = [(0.36, f), (0.5, f), (0.62, f), (0.8, f)]
        m.strap(STRAP, [S.at(t, a, 0.012) for t, a in P], 0.05, 0.024, normals=[S.n(t, a) for t, a in P])
    # cowl over the shoulders
    m.tube(hood, [S.c(1.0), S.c(0.88), S.c(0.72)], [S.r(1.0, 0.03), S.r(0.88, 0.05), S.r(0.72, 0.05)], seg=10, cap='flat', cap1=None, jag=(2, 0.05, 9))

    # backpack of stolen gate parts
    with m.at((0, 0.96, 0.12), (-24, 0, 0)):
        m.box(canvas, (0, 0, 0.04), (0.32, 0.36, 0.2), 0.04, taper=(1.08, 1.0), smooth=180)
        m.box(canvas.dark(0.75), (0, 0.15, 0.05), (0.36, 0.08, 0.24), 0.02, smooth=180)
        m.box(canvas.dark(0.85), (0, -0.06, 0.16), (0.2, 0.14, 0.06))
        for x in (-0.1, 0.1):
            m.box(STRAP, (x, 0.02, 0.05), (0.035, 0.38, 0.235))
        # gate post strapped diagonally, lamp above the shoulder
        a, b = V(0.14, -0.24, 0.22), V(-0.28, 0.62, 0.2)
        m.beam(iron, a, b, 0.075, 0.075)
        d = unit(b - a)
        m.beam(dark, b - d * 0.2, b - d * 0.14, 0.11, 0.11)
        m.beam(dark, a + d * 0.3, a + d * 0.36, 0.095, 0.095)
        m.beam(gate, b - d * 0.14, b - d * 0.03, 0.095, 0.095)
        m.beam(dark, b - d * 0.03, b + d * 0.01, 0.11, 0.11)
        # shard of gate glass
        with m.at((0.12, 0.3, 0.02), (0, -15, -18), 1.4):
            plate(m, gate, [(-0.07, -0.12), (0.07, -0.12), (0.08, 0.06), (0.02, 0.02), (-0.01, 0.13), (-0.07, 0.05)], 0.025, 0)
            m.box(dark, (0, -0.08, 0), (0.18, 0.05, 0.05))
        # cell canister
        m.cyl(iron, (0.18, -0.02, 0.06), 0.06, 0.24, seg=7)
        m.cyl(gate, (0.18, 0.0, 0.06), 0.066, 0.07, seg=7, cap=False)
        m.cyl(dark, (0.18, 0.11, 0.06), 0.035, 0.04, seg=6)
        m.box(STRAP, (0.17, -0.09, 0.06), (0.1, 0.04, 0.14))
        # cable
        m.tube(M('#2A2626', 0.6), bez((0.18, 0.12, 0.06), (0.3, 0.3, -0.05), (0.1, 0.12, -0.1), 4), 0.02, seg=4, cap=None)

    # hooded head with goggles
    neck, hc, hr = (0, 1.04, -0.22), (0, 1.2, -0.33), 0.16
    m.bone(1, neck)
    m.tube(skin, [add(neck, (0, -0.07, 0.06)), add(hc, (0, -0.06, 0.05))], [0.07, 0.06], seg=6, cap=None)
    with m.at(hc, (12, 0, 8)):
        skull(m, skin, hr, 0.95, 0.9, 8, brow=0.12, mouth=False, nose=False)
        # scarf mask
        m.body(cloth('#B0A088'), [(-1.1 * hr, 0.55 * hr, 0.6 * hr, -0.4 * hr), (-0.7 * hr, 0.82 * hr, 0.88 * hr, -0.28 * hr), (-0.2 * hr, 0.93 * hr, 1.1 * hr, -0.12 * hr)], seg=8, cap='flat', cap1='flat')
        # hood
        with m.at((0, 0.05 * hr, 0.12 * hr), (62, 0, 0)):
            m.lathe(hood, (0, 0, 0), [(hr * 1.12, -hr * 0.55), (hr * 1.22, -hr * 0.1), (hr * 1.1, hr * 0.5), (hr * 0.7, hr * 0.95), (hr * 0.3, hr * 1.2), (0, hr * 1.32)],
                    seg=10, smooth=80, cap=False, scale=(0.95, 1, 1.05))
        # goggles pushed up
        for s in (-1, 1):
            c = V(s * 0.4 * hr, 0.62 * hr, -0.88 * hr)
            n = unit((s * 0.3, 0.6, -1))
            m.rod(dark, c - n * 0.04, c + n * 0.02, 0.048, seg=7, cap=False)
            gem(m, M('#C87A30', 0.2, 0.4), c + n * 0.015, 0.048, n, 7, 0.3)

    # free arm
    Sh = (-0.2, 0.99, -0.18)
    with limb_pose(m, 2, Sh, 3):
        E, H = (-0.28, 0.76, -0.2), (-0.28, 0.68, -0.42)
        arm(m, skin, Sh, E, H, 0.064, 6, [jacket, jacket, skin, skin])
        m.tube(jacket, [lerp(Sh, E, 0.6), lerp(E, H, 0.12)], [0.074, 0.072], seg=6, cap=None, jag=(1, 0.04, 2))
        claw(m, skin, NAIL, H, np.subtract(H, E), (0, 1, 0), 0.058, length=1.1, side=-1)
    # cutter arm: a powered saw strapped to the forearm
    Sh = (0.2, 0.99, -0.18)
    with limb_pose(m, 3, Sh, 3):
        E, H = V(0.26, 0.78, -0.16), V(0.26, 0.72, -0.36)
        arm(m, jacket, Sh, E, H, 0.064, 6)
        d = unit(H - E)
        with m.along(E, H):
            m.box(tool, (0, 0.15, 0), (0.15, 0.25, 0.16), 0.025, smooth=180)
            m.box(dark, (0, 0.04, 0), (0.165, 0.05, 0.175))
            m.box(dark, (0, 0.2, 0.09), (0.08, 0.1, 0.04))
        # saw disc, canted so its face shows from the front and above
        c = H + d * 0.18
        m.beam(dark, H, c, 0.06, 0.07)
        n = unit((0.8, 0.55, -0.3))
        with m.along(c, c + n, d):
            R = 0.19
            k = 10
            pts = []
            for i in range(k):
                a = i * 2 * math.pi / k
                pts += [(math.cos(a) * R * 0.8, math.sin(a) * R * 0.8), (math.cos(a + 0.3) * R, math.sin(a + 0.3) * R)]
            m.prism(bright, (0, 0, 0), pts, 0.018, rot=(90, 0, 0), smooth=0)
            m.cyl(hot, (0, 0, 0), R * 0.55, 0.026, seg=8)
            m.cyl(dark, (0, 0, 0), 0.045, 0.06, seg=6)
            # guard over the rear half
            m.lathe(tool, (0, 0, 0), [(0.05, 0.04), (R * 1.08, 0.035), (R * 1.1, -0.035)], seg=6, arc=150, start=15, cap=False, smooth=60)
        # sparks thrown off the rim
        o = c + d * 0.16
        m.ball(spark, o - d * 0.02, 0.035, seg=5, rings=3)
        for i in range(6):
            a = i * 2.4
            q = unit(d + V(math.cos(a) * 0.45, math.sin(a) * 0.9 + 0.3, 0))
            L = rnd.uniform(0.13, 0.22)
            m.spike(spark if i % 2 else hot, o - d * 0.04, o + q * L, 0.026, 3)
    return m


# ================================================================== spitter

SPIT = dict(hip=0.52, lx=0.13, neck=(0, 0.98, -0.2), head=(0, 1.28, -0.29), sac=(0, 0.95, -0.44), sacr=(0.27, 0.2, 0.22),
            sh=(0.24, 0.93, -0.14), el=(0.35, 0.72, -0.2), ha=(0.33, 0.68, -0.45))
SPIT_SPINE = [(0, 0.46, 0.04), (0, 0.58, 0.05), (0, 0.72, 0.06), (0, 0.86, 0.02), (0, 0.97, -0.08), (0, 1.0, -0.2)]
SPIT_RAD = [(0.14, 0.11), (0.17, 0.13), (0.16, 0.14), (0.23, 0.2), (0.24, 0.19), (0.13, 0.11)]
VENOM, VENOM_D = '#86C83A', '#3A5A26'
VENOM_E = 0.5


def spit_mats(lod=False):
    k = dict(noise=0) if lod else {}
    return dict(shirt=cloth('#8A3428', **k), pant=cloth('#3E3430', **k), skin=flesh('#B49A90', **k),
                sore=flesh('#7A4E4A', **k), glow=M('#7CB034', 0.35, emit=VENOM_E), spine=M('#C8B898', 0.6, noise=0.12))


def spit_sac(m, seg=15, rings=7):
    """Three-lobed throat sac: each lobe glows in its middle and darkens into the creases."""
    c, r = V(SPIT['sac']), V(SPIT['sacr'])
    th = np.linspace(-math.pi / 2, math.pi / 2, rings + 1)[:, None]
    a = (np.arange(seg) * 2 * math.pi / seg - math.pi / 2 + math.pi / 3)[None]
    lobe = 0.5 + 0.5 * np.cos(3 * (a + math.pi / 2))
    k = 0.8 + 0.28 * lobe ** 0.7
    # pear shape, fuller at the bottom
    w = np.cos(th) * (1 - 0.18 * np.sin(th))
    D = np.stack([w * np.cos(a), np.repeat(np.sin(th), seg, 1), w * np.sin(a)], -1)
    P = c + D * r * np.stack([k + 0 * th, 1 + 0 * th * a, k + 0 * th], -1)
    f = np.clip(lobe * 1.2, 0, 1) * sstep(-1.1, 0.0, np.sin(th)) * sstep(1.3, 0.5, np.sin(th))
    f = (f * (0.55 + 0.45 * sstep(0.8, -0.3, np.sin(a))))[..., None]
    C = np.array(hexc(VENOM_D)) * (1 - f) + np.array(hexc(VENOM)) * f
    m.skin(M(VENOM, 0.3, emit=VENOM_E), P[:, ::-1], True, None, None, col=C[:, ::-1])


def spitter():
    m = Model('spitter', scale=0.15)
    rnd = random.Random(3)
    K = spit_mats()
    shirt, pant, skin = K['shirt'], K['pant'], K['skin']
    hip = SPIT['hip']
    for s, b, _ in SIDES:
        x = s * SPIT['lx']
        m.bone(b, (x, hip, 0.02))
        H, Kn, A = (x, hip, 0.02), (x * 1.35, 0.31, -0.14), (x * 1.35, 0.11, 0.05)
        mk = m.mark()
        leg(m, pant, H, Kn, A, 0.1, 6, [pant, pant, pant, skin])
        m.tube(pant, [lerp(Kn, A, 0.15), lerp(Kn, A, 0.5)], [0.09, 0.09], seg=6, cap=None, jag=(1, 0.05, b))
        m.grime(0.3, '#2A201C', 0.5, mk)
        boot(m, skin.dark(0.8), A[0], A[2], 0.08)

    m.bone(0, (0, hip, 0))
    S = Surface(m, SPIT_SPINE, SPIT_RAD)
    mk = m.mark()
    m.tube(shirt, SPIT_SPINE, SPIT_RAD, seg=10, sub=2, mats=[pant, shirt, shirt, shirt, skin], cap='flat', cap1=None)
    m.blotch('#5A2A20', 0.5, 1.2, 0.55, mk, [shirt])
    m.tube(shirt.dark(0.72), [S.c(0.4), S.c(0.18)], [S.r(0.4, 0.012), S.r(0.18, 0.04)], seg=10, cap=None, jag=(1, 0.07, 6))
    S.rip(skin, 0.5, 320, 0.08, 20, rnd)
    # hump with a ridge of bony knobs
    m.ball(skin, (0, 1.01, 0.07), (0.2, 0.18, 0.2), seg=9, rings=6, rot=(-20, 0, 0))
    m.tube(shirt.dark(0.8), [(0, 0.93, 0.03), (0, 1.0, 0.07)], [(0.25, 0.25), (0.215, 0.215)], seg=10, cap=None, jag=(1, 0.03, 8))
    m.stain((0, 1.12, 0.1), 0.22, '#8A6A64', 0.6, mk, [skin])
    for i, (y, z, L) in enumerate(((1.14, 0.0, 0.11), (1.15, 0.12, 0.15), (1.05, 0.23, 0.12))):
        d = unit((0, 1.0 - i * 0.35, 0.3 + i * 0.45))
        p = V(0, y, z)
        m.tube(K['spine'], [p - d * 0.06, p + d * 0.01, p + d * L * 0.55, p + d * L + V(0, 0, 0.04)], [0.075, 0.055, 0.033, 0.006], seg=5, cap=None, mats=[K['sore'], K['spine'], K['spine']])

    # throat sac seated in a fleshy collar
    c, r = V(SPIT['sac']), V(SPIT['sacr'])
    m.tube(skin, [(0, 0.92, -0.1), (0, 0.95, -0.26), (0, 0.95, -0.37)], [(0.17, 0.15), (0.22, 0.19), (0.24, 0.19)], seg=8, cap=None, mats=[skin, K['sore']])
    spit_sac(m)
    # neck stub under the chin
    m.tube(K['sore'], [c + V(0, 0.1, 0.07), V(0, 1.19, -0.28)], [(0.14, 0.12), (0.1, 0.09)], seg=7, cap=None)

    # head thrown back over the sac
    m.bone(1, SPIT['neck'])
    hr = 0.155
    m.tube(skin, [add(SPIT['neck'], (0, -0.06, 0.08)), add(SPIT['head'], (0, -0.05, 0.05))], [0.11, 0.09], seg=6, cap=None)
    with m.at(SPIT['head'], (24, 0, 5)):
        skull(m, skin, hr, 1.1, 1.25, mouth=False, nose=False, brow=0.18)
        # wide spitting mouth
        gem(m, MOUTH, (0, -0.5 * hr, -0.93 * hr), 0.62 * hr, (0, -0.1, -1), 8, 0.25, 0.5)
        gem(m, K['glow'], (0, -0.54 * hr, -1.03 * hr), 0.3 * hr, (0, -0.1, -1), 6, 0.4, 0.5)
        for i in (-1, 0, 1):
            m.spike(TOOTH, (i * 0.3 * hr, -0.28 * hr, -0.98 * hr), (i * 0.3 * hr, -0.5 * hr, -1.1 * hr), 0.09 * hr, 3)
        # jowls
        for s in (-1, 1):
            m.ball(skin, (s * 0.7 * hr, -0.45 * hr, -0.3 * hr), (0.4 * hr, 0.42 * hr, 0.5 * hr), seg=6, rings=4)

    for s, _, b in SIDES:
        Sh, E, H = sx(SPIT['sh'], s), sx(SPIT['el'], s), sx(SPIT['ha'], s)
        with limb_pose(m, b, Sh, 2):
            arm(m, skin, Sh, E, H, 0.07, 6, cap=None)
            m.tube(shirt, [Sh, lerp(Sh, E, 0.35), lerp(Sh, E, 0.7)], [0.09, 0.095, 0.085], seg=6, cap='dome', cap1=None, jag=(1, 0.05, b))
            claw(m, skin, NAIL, H, (0, -0.3, -1), (0, 1, 0), 0.062, length=1.1, side=s)
    return m


def spitter_lod():
    m = Model('spitter_lod', lod=True)
    K = spit_mats(True)
    hip = SPIT['hip']
    for s, b, _ in SIDES:
        x = s * SPIT['lx']
        m.bone(b, (x, hip, 0.02))
        m.tube(K['pant'], [(x, hip + 0.03, 0.02), (x * 1.35, 0.31, -0.14), (x * 1.35, 0.06, 0.05)], [0.105, 0.085, 0.065], seg=5, cap=None, mats=[K['pant'], K['skin']])
        m.box(K['skin'].dark(0.8), (x * 1.35, 0.055, 0.0), (0.14, 0.11, 0.23), skip=('-y',))
    m.bone(0, (0, hip, 0))
    m.tube(K['shirt'], [SPIT_SPINE[i] for i in (0, 2, 3, 4, 5)], [(0.18, 0.14), (0.17, 0.15), (0.24, 0.21), (0.25, 0.2), (0.15, 0.13)], seg=6, cap='flat', cap1=None,
           mats=[K['pant'], K['shirt'], K['shirt'], K['skin']])
    m.ball(K['skin'].dark(0.92), (0, 1.0, 0.06), (0.21, 0.18, 0.21), seg=6, rings=4)
    for y, z in ((1.15, 0.08), (1.05, 0.22)):
        m.spike(K['spine'], (0, y - 0.04, z), (0, y + 0.15, z + 0.09), 0.065, 3)
    spit_sac(m, 9, 5)
    m.bone(1, SPIT['neck'])
    with m.at(SPIT['head'], (24, 0, 5)):
        m.ball(K['skin'], (0, 0, 0), (0.175, 0.165, 0.165), seg=6, rings=4)
        lod_eyes(m, (0, 0.01, -0.16), 0.06, 0.028)
        m.quad(K['glow'], [(-0.06, -0.1, -0.13), (0.06, -0.1, -0.13), (0.06, -0.05, -0.165), (-0.06, -0.05, -0.165)], out=(0, 0, -1))
    m.tube(K['skin'], [add(SPIT['neck'], (0, -0.04, 0.06)), SPIT['head']], 0.1, seg=4, cap=None)
    for s, _, b in SIDES:
        Sh, E, H = sx(SPIT['sh'], s), sx(SPIT['el'], s), sx(SPIT['ha'], s)
        with limb_pose(m, b, Sh, 2):
            m.tube(K['shirt'], [add(Sh, (-s * 0.05, 0, 0)), E, add(H, (0, -0.03, -0.14))], [0.09, 0.068, 0.065], seg=5, cap=None, cap1='flat', mats=[K['shirt'], K['skin']])
    return m


# ================================================================== charger

CHG = dict(hip=0.58, lx=0.19, neck=(0, 1.08, -0.36), head=(0, 1.12, -0.6), sh=(0.43, 1.14, -0.14),
           el=(0.5, 0.84, -0.18), ha=(0.5, 0.62, -0.38), pad=(0.42, 1.21, -0.1))
CHG_ROT = (14, 0, 0)


def chg_mats(lod=False):
    k = dict(noise=0) if lod else dict(noise=0.07)
    return dict(skin=flesh('#C88A70', **k), pant=cloth('#3E2A2C', **k), iron=steel('#74787E', **k), dark=steel('#3A3C42', **k),
                red=painted('#A8302A', **k), horn=M('#EADCC0', 0.55), edge=steel('#A8ACB0', **k))


def chg_body(res=0.035):
    T = Sculpt(res, 0.1)
    T.ball((0, 0.64, 0.04), (0.27, 0.17, 0.2))
    T.ball((0, 0.82, -0.04), (0.28, 0.22, 0.23))
    T.ball((0, 1.06, -0.12), (0.4, 0.28, 0.3), rot=(-25, 0, 0))
    T.ball((0, 1.28, -0.04), (0.28, 0.2, 0.27))           # hump
    T.ball((0.36, 1.16, -0.12), 0.17, mirror=True)
    T.muscle((0.04, 1.0, -0.38), (0.34, 1.08, -0.3), 0.13, 0.1, k=0.05, mirror=True)
    T.limb((0, 1.12, -0.25), (0, 1.11, -0.5), 0.18, 0.15)
    return T


def chg_pad(m, K, s, lod):
    c = V(sx(CHG['pad'], s))
    ax = unit((s * 0.6, 1, -0.1))
    with m.along(c, c + ax, (0, 0, 1)):
        if lod:
            m.lathe(K['red'], (0, 0, 0), [(0.28, -0.14), (0.27, 0.02), (0, 0.22)], seg=6, smooth=40, cap=False, mats=[K['iron'], K['red']], scale=(1.1, 1, 0.95))
            m.spike(K['edge'], (0, 0.15, 0), (0, 0.42, 0), 0.075, 4)
            for a in (-1, 1):
                m.spike(K['edge'], (a * 0.18, 0.08, 0), (a * 0.32, 0.26, 0), 0.055, 3)
            return
        m.lathe(K['red'], (0, 0, 0), [(0.2, -0.2), (0.275, -0.12), (0.275, -0.04), (0.25, 0.07), (0.16, 0.16), (0, 0.19)], seg=8, smooth=30, cap=False,
                mats=[K['dark'], K['iron'], K['red'], K['red'], K['red']], scale=(1.1, 1, 0.95), phase=0.5)
        m.lathe(K['dark'], (0, 0, 0), [(0.15, 0.15), (0.15, 0.18), (0.09, 0.215), (0, 0.225)], seg=8, smooth=50, cap=False)
        m.spike(K['edge'], (0, 0.19, 0), (0, 0.42, 0), 0.07, 6)
        for a in (-1, 1):
            m.spike(K['edge'], (a * 0.18, 0.09, 0), (a * 0.32, 0.25, 0), 0.05, 5)
        for i in range(4):
            a = i * math.pi / 2
            d = V(math.cos(a), 0, math.sin(a))
            gem(m, K['edge'], d * V(0.28, 0, 0.242) + V(0, -0.08, 0), 0.028, d, 4, 0.8)


def chg_horn(s):
    return [V(s * 0.13, 0.08, 0.0), V(s * 0.29, 0.1, -0.02), V(s * 0.4, 0.18, -0.14), V(s * 0.4, 0.3, -0.32)]


def chg_spine(T, a, x, off):
    """Point on the back. `a` in degrees from straight up (0) toward the rear (90)."""
    q = math.radians(a)
    o = V(x, 1.05, -0.08)
    d = V(0, math.cos(q), math.sin(q))
    p = T.hit(o + d * 1.2, -d)
    return p + T.grad(p[None])[0] * off


def charger():
    m = Model('charger', scale=0.2)
    K = chg_mats()
    skin, pant = K['skin'], K['pant']
    hip = CHG['hip']
    for s, b, _ in SIDES:
        x = s * CHG['lx']
        m.bone(b, (x, hip, 0.02))
        H, Kn, A = (x, hip, 0.02), (x * 1.2, 0.34, -0.12), (x * 1.2, 0.14, 0.06)
        mk = m.mark()
        leg(m, pant, H, Kn, A, 0.16, 7, [pant, pant, skin, skin])
        m.tube(pant, [lerp(H, Kn, 0.7), lerp(Kn, A, 0.15)], [0.15, 0.145], seg=8, cap=None, jag=(1, 0.06, b))
        m.grime(0.35, '#2A201C', 0.5, mk)
        boot(m, K['dark'], A[0], A[2], 0.115)

    m.bone(0, (0, hip, 0))
    T = chg_body()
    mk = m.mark()
    m.sculpt(skin, T, 560, fmat=lambda C: [pant if c[1] < 0.74 else skin for c in C])
    m.blotch('#A0604C', 0.4, 1.3, 0.55, mk, [skin])
    m.gradient(0.7, 1.5, 0.82, 1.08, mk, [skin])
    # belt
    pts = []
    for i in range(13):
        a = i * 2 * math.pi / 12
        d = V(math.cos(a), 0, math.sin(a))
        pts.append(T.hit(V(0, 0.74, 0.02) + d, -d) + d * 0.01)
    m.tube(STRAP, pts, [(0.055, 0.035)], seg=4, cap=None, ref=(0, 1, 0), phase=0.5)
    p = T.hit((0, 0.74, -1), (0, 0, 1))
    m.box(K['iron'], p + V(0, 0, -0.015), (0.17, 0.14, 0.08), 0.015, smooth=180)
    # harness across the chest
    for s in (-1, 1):
        P = [T.hit((s * x, y, -1), (0, 0, 1)) for x, y in ((0.28, 1.2), (0.15, 1.05), (0.0, 0.93), (-0.14, 0.8))]
        N = T.grad(np.array(P))
        m.strap(STRAP, np.array(P) + N * (0.015 if s > 0 else 0.025), 0.075, 0.03, normals=N)
    # overlapping armour plates moulded to the spine
    for i, (a, w) in enumerate(((-25, 0.17), (5, 0.2), (35, 0.19), (65, 0.16), (95, 0.13))):
        G = np.array([[chg_spine(T, a + da, w * f * kw, o) for f in (-1, -0.5, 0, 0.5, 1)] for da, kw, o in ((-14, 0.8, 0.02), (2, 1.0, 0.035), (18, 0.9, 0.05))])
        m.shell(K['red'] if i % 2 == 0 else K['iron'], G, 0.07, out=G - V(0, 1.05, -0.08), inner=K['dark'])
        if i in (1, 3):
            p = chg_spine(T, a + 4, 0, 0.03)
            n = unit(p - V(0, 1.05, -0.08))
            m.spike(K['edge'], p, p + n * 0.17 + V(0, 0, 0.06), 0.065, 5)
    for s in (-1, 1):
        chg_pad(m, K, s, False)

    # low horned head with an iron brow plate
    m.bone(1, CHG['neck'])
    hr = 0.21
    m.tube(skin, [add(CHG['neck'], (0, 0, 0.05)), add(CHG['head'], (0, -0.02, 0.06))], [0.16, 0.15], seg=6, cap=None)
    with m.at(CHG['head'], CHG_ROT):
        skull(m, skin, hr, 1.15, 1.35, brow=0.2, nose=False, eye=1.15)
        for s in (-1, 1):
            m.tube(TOOTH, [(s * 0.32 * hr, -0.8 * hr, -0.8 * hr), (s * 0.4 * hr, -0.55 * hr, -1.08 * hr), (s * 0.42 * hr, -0.25 * hr, -1.12 * hr)], [0.035, 0.026, 0.005], seg=4, cap=None)
            m.tube(K['horn'], chg_horn(s), [0.09, 0.078, 0.05, 0.01], seg=6, cap=None, ref=(0, 1, 0))
        with m.at((0, 0.38 * hr, 0.02), (-6, 0, 0)):
            m.lathe(K['iron'], (0, 0, 0), [(hr * 1.2, -0.01), (hr * 1.18, 0.04), (hr * 0.95, hr * 0.55), (hr * 0.5, hr * 0.9), (0, hr * 0.97)], seg=8, smooth=35, cap=False,
                    mats=[K['red'], K['iron'], K['iron'], K['iron']], scale=(1.08, 1, 1.05))
            m.spike(K['edge'], (0, hr * 0.5, -hr * 0.6), (0, hr * 0.9, -hr * 1.5), 0.055, 5)

    for s, _, b in SIDES:
        Sh, E, H = V(sx(CHG['sh'], s)), V(sx(CHG['el'], s)), V(sx(CHG['ha'], s))
        with limb_pose(m, b, Sh, 3):
            mk = m.mark()
            m.tube(skin, [Sh, lerp(Sh, E, 0.5), E, lerp(E, H, 0.4), H], [0.13, 0.125, 0.1, 0.125, 0.1], seg=8, cap='dome', cap1=None)
            m.blotch('#A0604C', 0.4, 1.3, 0.55, mk)
            m.tube(K['iron'], [lerp(E, H, 0.25), lerp(E, H, 0.4), lerp(E, H, 0.85), lerp(E, H, 0.98)], [0.12, 0.145, 0.135, 0.11], seg=8, cap='flat',
                   mats=[K['red'], K['iron'], K['red']], smooth=50)
            d = unit(H - E)
            fist(m, skin.dark(0.9), H + d * 0.08, d, 0.125, up=(0, 0.6, -1), side=s, knuckle=K['dark'])
    return m


def charger_lod():
    m = Model('charger_lod', lod=True)
    K = chg_mats(True)
    hip = CHG['hip']
    for s, b, _ in SIDES:
        x = s * CHG['lx']
        m.bone(b, (x, hip, 0.02))
        m.tube(K['pant'], [(x, hip + 0.05, 0.02), (x * 1.2, 0.34, -0.12), (x * 1.2, 0.12, 0.06), (x * 1.2, 0.11, -0.16)], [0.17, 0.15, 0.12, 0.11], seg=4, cap=None, cap1='flat', mats=[K['pant'], K['skin'], K['dark']])
    m.bone(0, (0, hip, 0))
    m.tube(K['skin'], [(0, 0.55, 0.05), (0, 0.74, 0.0), (0, 1.05, -0.1), (0, 1.3, -0.08), (0, 1.45, -0.06)],
           [(0.25, 0.19), (0.3, 0.24), (0.45, 0.35), (0.34, 0.31), (0.18, 0.18)], seg=6, cap=None, cap1='flat', fixed=(0, 1, 0),
           mats=[K['pant'], K['skin'], K['skin'], K['skin']])
    m.quad(K['iron'], [(-0.08, 0.68, -0.21), (0.08, 0.68, -0.21), (0.08, 0.8, -0.26), (-0.08, 0.8, -0.26)], out=(0, 0, -1))
    # spine plates
    G = np.array([[(x, y - 0.05, z * 0.95) for x in (-0.14, 0.14)] for y, z in ((1.42, -0.3), (1.52, -0.06), (1.38, 0.2), (1.08, 0.28))])
    m.shell(K['red'], G, 0, out=G - V(0, 1.05, -0.08))
    m.spike(K['edge'], (0, 1.48, -0.04), (0, 1.7, 0.03), 0.075, 3)
    for s in (-1, 1):
        chg_pad(m, K, s, True)
    m.bone(1, CHG['neck'])
    with m.at(CHG['head'], CHG_ROT):
        m.ball(K['skin'], (0, -0.02, 0.03), (0.235, 0.22, 0.25), seg=6, rings=4)
        m.lathe(K['iron'], (0, 0.08, 0.02), [(0.27, 0), (0.21, 0.12), (0, 0.21)], seg=6, smooth=40, cap=False, rot=(-6, 0, 0))
        lod_eyes(m, (0, 0.01, -0.225), 0.09, 0.035)
        m.quad(MOUTH, [(-0.08, -0.14, -0.15), (0.08, -0.14, -0.15), (0.08, -0.08, -0.2), (-0.08, -0.08, -0.2)], out=(0, 0, -1))
        for s in (-1, 1):
            h = chg_horn(s)
            m.tube(K['horn'], [h[0], h[1] * 0.5 + h[2] * 0.5 + V(s * 0.03, 0, 0), h[3]], [0.095, 0.07, 0.01], seg=3, cap=None, ref=(0, 1, 0))
    for s, _, b in SIDES:
        Sh, E, H = V(sx(CHG['sh'], s)), V(sx(CHG['el'], s)), V(sx(CHG['ha'], s))
        with limb_pose(m, b, Sh, 3):
            d = unit(H - E)
            m.tube(K['skin'], [Sh, E, H - d * 0.02, H + d * 0.14], [0.15, 0.14, 0.14, 0.15], seg=4, cap=None, cap1='flat', mats=[K['skin'], K['iron'], K['skin']], phase=0.5)
    return m


# ================================================================== screamer

def screamer():
    m = Model('screamer', scale=0.15)
    rnd = random.Random(23)
    skin = flesh('#CDB09E', noise=0.08)
    robe = cloth('#A02438', noise=0.08); robe_d = robe.dark(0.65)
    hair = M('#D8D0C4', 0.8, tex=FABRIC, noise=0.1)
    howl = M('#E0402A', 0.4, emit=0.6)
    howl2 = M('#FF8A50', 0.4, emit=0.8)
    hip = 0.78
    for s, b, _ in SIDES:
        x = s * 0.09
        m.bone(b, (x, hip, 0))
        H, Kn, A = (x, hip, 0), (x * 1.15, 0.44, -0.08), (x * 1.2, 0.1, 0.03)
        m.tube(skin.dark(0.85), [H, Kn, lerp(Kn, A, 0.4), A], [0.075, 0.06, 0.062, 0.052], seg=6, cap=None)
        boot(m, SHOE, A[0], A[2], 0.068)
        # each half of the long skirt swings with its leg
        m.tube(robe, [(x * 0.8, hip + 0.04, 0.0), (x * 1.05, 0.62, -0.03), (x * 1.2, 0.38, -0.04)], [(0.085, 0.1), (0.115, 0.13), (0.14, 0.16)],
               seg=8, cap='flat', cap1=None, jag=(2, 0.08, b), fixed=(0, 1, 0), mats=[robe, robe.dark(0.85)])

    m.bone(0, (0, hip, 0))
    spine = [(0, 0.72, 0.02), (0, 0.84, 0.01), (0.0, 0.96, 0.0), (0, 1.08, -0.02), (0, 1.2, -0.04), (0, 1.26, -0.06)]
    rad = [(0.12, 0.09), (0.14, 0.105), (0.095, 0.078), (0.15, 0.112), (0.18, 0.108), (0.08, 0.07)]
    S = Surface(m, spine, rad)
    mk = m.mark()
    m.tube(skin, spine, rad, seg=10, sub=2, mats=[robe, robe, skin, skin, skin], cap='flat', cap1='flat')
    m.stain(S.at(0.45, 90), 0.1, '#8A6A64', 0.6, mk, [skin])
    # ribs
    for t in (0.58, 0.67):
        for s in (-1, 1):
            A = [90 - s * a for a in (8, 40, 75)]
            P = [S.at(t - 0.015 * k, a, 0.004) for k, a in enumerate(A)]
            m.tube(skin.dark(1.08), P, [0.014, 0.019, 0.01], seg=3, cap=None, ref=(0, 1, 0))
    # hip wrap over the skirt halves
    m.tube(robe, [(0, 0.93, 0.0), (0, 0.82, 0.0), (0, 0.7, -0.01)], [(0.12, 0.1), (0.18, 0.135), (0.22, 0.165)],
           seg=12, cap=None, jag=(2, 0.06, 5), fixed=(0, 1, 0))
    m.tube(STRAP, [(0, 0.89, 0.0), (0, 0.9, 0.0), (0, 0.96, 0.0), (0, 0.97, 0.0)], [(0.13, 0.105), (0.155, 0.13), (0.13, 0.11), (0.1, 0.08)], seg=10, cap=None, fixed=(0, 1, 0))
    for s in (-1, 1):
        m.ball(robe, (s * 0.18, 1.2, -0.04), (0.085, 0.085, 0.085), seg=6, rings=4)
    # shawl over the shoulders, open at the chest, trailing behind
    patch(m, S, robe, [0.5, 0.68, 0.84, 0.98], [(150, 390), (135, 405), (120, 420), (110, 430)], [0.05, 0.035, 0.03, 0.03], 10, jag=0.06, seed=3)
    rag(m, robe_d, (0, 1.14, 0.1), 0.32, 0.42, (0, 0, 1), rnd, 3, 0.2, 4, 0.02)
    for s in (-1, 1):
        rag(m, robe, (s * 0.13, 1.2, -0.15), 0.09, 0.3, (s * 0.3, 0, -1), rnd, 2, 0.03, 1)

    # head with an oversized gaping jaw
    neck, hc, hr = (0, 1.25, -0.06), (0, 1.52, -0.1), 0.155
    m.bone(1, neck)
    m.tube(skin, [add(neck, (0, -0.06, 0.02)), (0, 1.36, -0.05), add(hc, (0, -0.04, 0.05))], [0.07, 0.055, 0.07], seg=6, cap=None)
    with m.at(hc, (22, 0, 0)):
        r = hr
        # one continuous head, stretched downward into a long jaw
        secs = [(-2.15, 0.42, 0.45, -0.72), (-1.9, 0.64, 0.64, -0.6), (-1.4, 0.78, 0.8, -0.4), (-0.8, 0.82, 0.9, -0.25), (-0.25, 0.86, 0.95, -0.1),
                (0.15, 0.94, 1.02, 0.0), (0.55, 0.92, 1.02, 0.06), (0.9, 0.6, 0.7, 0.1)]
        mk = m.mark()
        m.body(skin, [(y * r, a * r, b * r, z * r) for y, a, b, z in secs], seg=10, cap='flat', cap1='dome')
        m.stain((0, -1.1 * r, -1.1 * r), 0.9 * r, '#7A4A44', 0.5, mk)
        m.tube(skin.dark(0.8), [(-0.7 * r, 0.52 * r, -0.7 * r), (-0.3 * r, 0.38 * r, -1.0 * r), (0.3 * r, 0.38 * r, -1.0 * r), (0.7 * r, 0.52 * r, -0.7 * r)],
               [0.1 * r, 0.15 * r, 0.15 * r, 0.1 * r], seg=4, cap='tip', ref=(0, 1, 0))
        eyes(m, r, 0.4, 0.12, -0.93, 1.15)
        m.spike(SOCKET, (0, -0.05 * r, -0.98 * r), (0, -0.2 * r, -1.14 * r), 0.11 * r, 3)
        # tall open mouth laid over the front of the jaw
        ys = np.array([q[0] for q in secs])

        def front(x, y, off=0.0):
            a, b, z = (np.interp(y, ys, [q[i] for q in secs]) for i in (1, 2, 3))
            return V(x, y, z - b * math.sqrt(max(0.05, 1 - (x / a) ** 2)) - off) * r

        def oval(w, h, off, n=12, cy=-1.08):
            return [(w * math.cos(i * 2 * math.pi / n), cy + h * math.sin(i * 2 * math.pi / n)) for i in range(n)]

        def fill(mat, w, h, off, n=12, cy=-1.08):
            O = oval(w, h, off, n, cy)
            P = [front(0, cy, off + 0.06)] + [front(x * 0.55, cy + (y - cy) * 0.55, off + 0.04) for x, y in O] + [front(x, y, off) for x, y in O]
            T = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
            for i in range(n):
                i0, i1 = 1 + i, 1 + (i + 1) % n
                T += [(i0, i0 + n, i1 + n), (i0, i1 + n, i1)]
            m.emit(P, T, mat, 180, closed=False, out=(0, 0, -1))
        fill(MOUTH, 0.6, 0.8, 0.05)
        fill(howl, 0.3, 0.46, 0.1, 8, -1.1)
        gem(m, howl2, front(0, -1.1, 0.17), 0.15 * r, (0, 0, -1), 6, 0.3, 1.6)
        O = oval(0.62, 0.82, 0)
        m.tube(skin.dark(0.85), [front(x, y, 0.04) for x, y in O + O[:1]], 0.1 * r, seg=4, cap=None, ref=(0, 0, 1))
        for x in (-0.3, -0.1, 0.1, 0.3):
            y = -1.08 + 0.78 * math.sqrt(1 - (x / 0.62) ** 2)
            m.spike(TOOTH, front(x, y, 0.08), front(x, y - 0.3, 0.16), 0.085 * r, 3)
        for x in (-0.22, 0, 0.22):
            y = -1.08 - 0.78 * math.sqrt(1 - (x / 0.62) ** 2)
            m.spike(TOOTH, front(x, y, 0.08), front(x, y + 0.28, 0.16), 0.085 * r, 3)
        # wild grey hair streaming back
        m.ball(hair, (0, 0.42 * r, 0.28 * r), (1.04 * r, 0.82 * r, 1.04 * r), seg=8, rings=6, cut=-0.1, rot=(25, 0, 0))
        m.band(hair.dark(0.9), [(0, 0.3 * r, 0.3 * r), (0, -0.5 * r, 0.65 * r), (0, -1.2 * r, 1.1 * r)], [(1.0 * r, 0.95 * r), (1.25 * r, 1.0 * r), (1.35 * r, 0.9 * r)],
               (170, 370), seg=8, thick=0.0, fixed=(0, 1, 0), jag=(2, 0.08, 4))
        for i in range(6):
            a = math.radians(-95 + i * 190 / 5)
            o = V(math.sin(a), 0, math.cos(a))
            p = o * 0.7 * r + V(0, 0.6 * r, 0.25 * r)
            L = rnd.uniform(1.3, 1.7) * r
            q = p + o * 0.5 * r + V(0, 0.0, 0.3 * r)
            e = p + o * 0.75 * r + V(0, -L, 1.0 * r)
            m.tube(hair, [p - o * 0.3 * r, q, e], [(0.36 * r, 0.22 * r), (0.34 * r, 0.2 * r), (0.04 * r, 0.04 * r)], seg=4, cap=None, ref=np.cross(o, (0, 1, 0)))

    # raised arms
    for s, _, b in SIDES:
        Sh = (s * 0.18, 1.2, -0.04)
        E, H = (s * 0.32, 1.32, -0.08), (s * 0.31, 1.58 + (0.02 if s > 0 else -0.02), -0.16)
        with limb_pose(m, b, Sh, 2):
            arm(m, skin, Sh, E, H, 0.056, 6, cap=None, fore=0.88)
            m.tube(robe, [Sh, lerp(Sh, E, 0.8)], [0.08, 0.082], seg=6, cap=None, cap1=None, jag=(1, 0.04, b))
            rag(m, robe_d, lerp(Sh, E, 0.6), 0.15, 0.24, (0, 0, -1), rnd, 2, 0.0, 2)
            claw(m, skin, NAIL, H, (-s * 0.1, 1, -0.25), (0, 0.2, 1), 0.056, length=1.1, side=s, spread=0.7)
    return m


# ================================================================== mutations

HOST_HIP = (0, 0.56, 0)
HOST_SPINE = [(0, 0.5, 0.02), (0, 0.62, 0.02), (-0.015, 0.74, 0.0), (-0.03, 0.86, -0.04), (-0.03, 0.96, -0.1), (-0.03, 1.01, -0.16)]
HOST_RAD = [(0.15, 0.11), (0.19, 0.135), (0.18, 0.13), (0.22, 0.15), (0.235, 0.145), (0.12, 0.1)]


def scrap(m, S, mat, rim, t0, t1, a0, a1, off=0.04, skew=0.0, seg=5):
    """Curved scrap plate hugging the torso, with a bright lower lip."""
    def row(t, o, k=0.0):
        return [S.at(t + skew * (i / seg - 0.5), a0 + k + (a1 - a0 - 2 * k) * i / seg, o) for i in range(seg + 1)]
    tm = (t0 + t1) / 2
    out = S.n(tm, (a0 + a1) / 2)
    G = np.array([row(t0 + 0.04, off + 0.008), row(tm, off), row(t1, off), row(t1 + 0.03, off - 0.06, 8)])
    for g in G[1:3]:
        g[0] -= S.n(tm, a0) * 0.05
        g[-1] -= S.n(tm, a1) * 0.05
    m.shell(mat, G, 0, out=out, smooth=60)
    m.shell(rim, np.array([row(t0 - 0.01, off - 0.05), row(t0, off + 0.02), row(t0 + 0.05, off + 0.016)]), 0, out=out, smooth=60)


def mut_armor():
    m = Model('mut_armor', scale=0.15)
    m.bone(0, HOST_HIP)
    S = Surface(m, HOST_SPINE, HOST_RAD)
    iron, rs, edge = steel('#9AA0A8', metal=0.3, noise=0.12), painted('#B0602E', noise=0.12), steel('#D0D4D8', rough=0.35, metal=0.3)
    dark = steel('#3A3C42')
    sign = painted('#E8B028')
    cx = -0.03
    # mismatched pauldrons capping the shoulders
    for s in (-1, 1):
        c = V(cx + s * 0.27, 1.02, -0.09)
        ax = unit((s * 0.6, 1, 0))
        big = s < 0
        k = 1.05 if big else 0.95
        top, low = (iron, sign) if big else (rs, iron)
        with m.along(c, c + ax, (0, 0, 1)):
            m.lathe(top, (0, 0, 0), [(0.17 * k, -0.07), (0.175 * k, -0.02), (0.14 * k, 0.07), (0, 0.12 * k)], seg=8, smooth=50, cap=False,
                    mats=[low, top, top], scale=(1.1, 1, 0.95))
            m.lathe(dark, (0, -0.07, 0.02), [(0.175 * k, -0.06), (0.15 * k, 0.04)], seg=8, smooth=50, cap=False, scale=(1.1, 1, 0.95))
            for a in ((-0.07, 0.07) if big else (0.0,)):
                m.spike(edge, (a, 0.07, 0), (a * 1.7, 0.27 * k, 0), 0.045, 4)
        # padded mount on the torso
        m.ball(STRAP, (cx + s * 0.22, 1.0, -0.09), (0.12, 0.1, 0.12), seg=6, rings=4)
    # chest and back plates
    scrap(m, S, rs, edge, 0.36, 0.78, 25, 155, 0.04, 0.04, 6)
    scrap(m, S, iron, edge, 0.38, 0.84, 205, 335, 0.04, -0.04, 6)
    # a bent road sign bolted to the chest
    with m.at(m=frame(S.at(0.57, 88, 0.06), S.n(0.57, 88) + V(0, 0.25, 0), roll=40)):
        plate(m, sign, [(-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1)], 0.05, 0, back=False)
        m.quad(M('#2A2624', 0.7), [(-0.022, -0.07, -0.03), (0.022, -0.07, -0.03), (0.022, 0.07, -0.03), (-0.022, 0.07, -0.03)], out=(0, 0, -1))
    for t, a in ((0.5, 50), (0.66, 130), (0.55, 240), (0.68, 300)):
        gem(m, dark, S.at(t, a, 0.045), 0.025, S.n(t, a), 4)
    # tall scrap guard rising behind the head
    base = S.at(0.74, 270, 0.0)
    with m.at(base + V(0, 0.16, 0.07), (10, 0, -5)):
        plate(m, iron, [(-0.2, -0.24), (0.2, -0.24), (0.3, 0.06), (0.24, 0.26), (0.08, 0.22), (-0.02, 0.3), (-0.26, 0.24), (-0.3, 0.04)], 0.04, 0.012, edge)
        for z, o in ((-0.026, -1), (0.026, 1)):
            m.quad(sign, [(-0.26, 0.08, z), (0.27, 0.08, z), (0.25, 0.17, z), (-0.26, 0.17, z)], out=(0, 0, o))
    # straps binding it on
    belt(m, S, STRAP, 0.29, 0.37, 0.045, 10)
    for s in (-1, 1):
        f, b = (55, 305) if s > 0 else (125, 235)
        P = [(0.72, f), (0.84, f), (0.9, (f + b) / 2), (0.84, b)]
        m.strap(STRAP, [S.at(t, a, 0.025) for t, a in P], 0.06, 0.04, normals=[S.n(t, a) for t, a in P])
    return m


def mut_split():
    m = Model('mut_split', scale=0.15)
    m.bone(0, HOST_HIP)
    S = Surface(m, HOST_SPINE, HOST_RAD)
    core, rim, e = '#F070D8', '#8A2A80', 0.6
    flesh_m = flesh('#B86A78', rough=0.55)
    vein = flesh('#6A3448', rough=0.55)
    # fleshy mound on the upper back
    base = S.at(0.68, 270, 0.0)
    n0 = unit(S.n(0.68, 270) + V(0, 0.5, 0))
    m.ball(flesh_m, base - n0 * 0.02, (0.23, 0.17, 0.2), seg=8, rings=6, rot=(40, 0, 0))
    # roots spreading over the back
    for t, a in ((0.5, 225), (0.5, 315), (0.82, 215), (0.82, 325)):
        m.tube(flesh_m, [base, S.at((t + 0.68) / 2, (a + 270) / 2, 0.03), S.at(t, a, -0.01)], [0.07, 0.045, 0.015], seg=4, cap=None)
    # twin growths splitting apart, tall enough to show over the shoulders
    for s in (-1, 1):
        root = base + V(s * 0.08, 0.0, 0.0)
        tip = root + V(s * 0.22, 0.3 if s > 0 else 0.25, 0.08)
        mid = V(lerp(root, tip, 0.5)) + V(s * 0.03, -0.02, 0.02)
        m.tube(flesh_m, [root - V(0, 0.08, 0.08), mid, tip], [0.11, 0.08, 0.09], seg=6, cap=None)
        r = 0.16 if s > 0 else 0.14
        c = tip + V(s * 0.03, 0.06, 0)
        glowball(m, c, (r, r * 1.1, r), core, rim, e, 8, 5, (s * 0.4, 0.7, -0.6))
        # cup of flesh holding the orb
        d = unit(c - mid)
        dome(m, vein, c, (r * 1.08, r * 1.18, r * 1.08), -d, 8, ((0.9, 0.1), (1.0, 0.2), (0.85, 0.55), (0.4, 0.95)))
        glowball(m, mid + V(s * 0.07, -0.05, 0.04), (0.075, 0.075, 0.075), core, rim, e, 6, 4, (s, 0.6, 0))
    glowball(m, base + n0 * 0.12 + V(0, -0.04, 0.02), (0.1, 0.1, 0.1), core, rim, e, 7, 4, (0, 0.6, 1))
    # glowing seam down the spine, sunk into a ridge of flesh
    path = ((0.64, 270), (0.54, 263), (0.45, 277), (0.34, 269))
    m.tube(vein, [S.at(t, a, 0.0) for t, a in path], [0.07, 0.055, 0.045, 0.01], seg=5, cap=None)
    m.tube(M(core, 0.4, emit=0.6), [S.at(t, a, o) for (t, a), o in zip(path, (0.06, 0.05, 0.04, 0.01))], [0.028, 0.026, 0.02, 0.005], seg=4, cap=None)
    return m


MODELS = [('riot', riot, (0.4, 8)), ('saboteur', saboteur, (0.4, 8)), ('spitter', spitter, (0.4, 8)),
          ('charger', charger, (0.5, 10)), ('screamer', screamer, (0.4, 8)),
          ('riot_lod', riot_lod, (0.4, 8)), ('spitter_lod', spitter_lod, (0.4, 8)), ('charger_lod', charger_lod, (0.4, 8)),
          ('mut_armor', mut_armor, (0.3, 8, False)), ('mut_split', mut_split, (0.3, 8, False))]
