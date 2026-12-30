"""Modeling kit on top of Blender's bmesh and NumPy. Coordinates are Y-up, -Z forward.

Every primitive becomes a small triangle chunk. Chunks are transformed, given
normals and per-vertex colour, and concatenated when the model is finished.
"""
import math, struct
from contextlib import contextmanager
import numpy as np
import bpy  # noqa: F401  (initialises bmesh and mathutils)
import bmesh
from mathutils import Euler
from mathutils.bvhtree import BVHTree

# Surface ids for the renderer's triplanar detail textures, stored in nrm.w.
NONE, CONCRETE, METAL, RUST, FABRIC, WOOD, SKIN, CAMO = range(8)
LEATHER = SKIN


def hexc(h):
    if not isinstance(h, str):
        return tuple(h)
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def shade(c, f):
    return tuple(max(0, min(1, v * f)) for v in hexc(c))


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(hexc(a), hexc(b)))


class Mat:
    """Surface description.

    tex    detail texture id (NONE..CAMO)
    noise  amplitude of low-frequency colour mottling
    wear   strength of lighter, chipped colour on bevels and convex edges
    wear_c colour of the wear (defaults to a lighter base colour)
    grime  strength of darkening in occluded creases
    grad   (bottom, top) brightness multiplier across each part's height
    """

    def __init__(self, color, rough=0.7, metal=0.0, emit=0.0, tint=0, tex=NONE,
                 noise=0.0, wear=0.0, wear_c=None, grime=0.0, grad=None, freq=1.0):
        self.c = hexc(color)
        self.rough, self.metal, self.emit, self.tint, self.tex = rough, metal, emit, tint, tex
        self.noise, self.wear, self.grime, self.grad, self.freq = noise, wear, grime, grad, freq
        self.wear_c = hexc(wear_c) if wear_c is not None else mix(self.c, (0.92, 0.92, 0.9), 0.55)

    def but(self, color=None, **kw):
        m = Mat.__new__(Mat)
        m.__dict__.update(self.__dict__)
        if color is not None:
            m.c = hexc(color)
            if 'wear_c' not in kw:
                m.wear_c = mix(m.c, (0.92, 0.92, 0.9), 0.55)
        if 'wear_c' in kw:
            kw['wear_c'] = hexc(kw['wear_c'])
        m.__dict__.update(kw)
        return m

    def dark(self, f, **kw):
        return self.but(shade(self.c, f), **kw)


def M(color, rough=0.7, metal=0.0, emit=0.0, tint=0, tex=NONE, **kw):
    return Mat(color, rough, metal, emit, tint, tex, **kw)


# ------------------------------------------------------------------ noise

_rng = np.random.default_rng(7)
_PERM = np.concatenate([_rng.permutation(256)] * 2)
_VAL = _rng.random(256)


def vnoise(p):
    """Value noise in [0, 1] for an (n, 3) array."""
    p = np.asarray(p, float) + 100.37
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)
    i &= 255

    def h(dx, dy, dz):
        return _VAL[_PERM[_PERM[_PERM[i[:, 0] + dx] + i[:, 1] + dy] + i[:, 2] + dz]]
    x, y, z = f[:, 0], f[:, 1], f[:, 2]
    a = h(0, 0, 0) * (1 - x) + h(1, 0, 0) * x
    b = h(0, 1, 0) * (1 - x) + h(1, 1, 0) * x
    c = h(0, 0, 1) * (1 - x) + h(1, 0, 1) * x
    d = h(0, 1, 1) * (1 - x) + h(1, 1, 1) * x
    return (a * (1 - y) + b * y) * (1 - z) + (c * (1 - y) + d * y) * z


def fbm(p):
    p = np.asarray(p, float)
    return (vnoise(p) * 0.6 + vnoise(p * 2.13 + 7.1) * 0.28 + vnoise(p * 4.7 + 3.3) * 0.12)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ geometry helpers

def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def add(*vs):
    return tuple(sum(c) for c in zip(*vs))


def spline(pts, sub):
    """Catmull-Rom resample of an (n, k) array, `sub` steps per span."""
    P = np.asarray(pts, float)
    if sub <= 1 or len(P) < 3:
        return P
    E = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    t = (np.arange(sub) / sub)[:, None]
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = E[i:i + 4]
        out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1:])
    return np.vstack(out)


def bez(a, c, b, n=6):
    a, c, b = map(np.asarray, (a, c, b))
    return [tuple((1 - t) ** 2 * a + 2 * (1 - t) * t * c + t * t * b) for t in np.linspace(0, 1, n)]


def sag(a, b, drop, n=8):
    """Points along a hanging line from a to b."""
    return [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - drop * 4 * t * (1 - t), a[2] + (b[2] - a[2]) * t)
            for t in np.linspace(0, 1, n)]


def grid_tris(R, S, wrap=True):
    """Triangles for an R x S vertex grid. Winding faces outward when rings run
    counter-clockwise seen from the direction the rings advance."""
    cols = S if wrap else S - 1
    r, s = np.meshgrid(np.arange(R - 1), np.arange(cols), indexing='ij')
    a = (r * S + s).ravel()
    b = (r * S + (s + 1) % S).ravel()
    c, d = b + S, a + S
    return np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]), np.concatenate([r.ravel(), r.ravel()])


def face_normals(V, T):
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    a = np.linalg.norm(n, axis=1)
    return n / np.maximum(a, 1e-20)[:, None], a * 0.5


def vert_normals(V, T):
    fn, fa = face_normals(V, T)
    N = np.zeros_like(V)
    for k in range(3):
        np.add.at(N, T[:, k], fn * fa[:, None])
    return unit(N)


def signed_volume(V, T):
    c = V.mean(0)
    a, b, d = V[T[:, 0]] - c, V[T[:, 1]] - c, V[T[:, 2]] - c
    return np.einsum('ij,ij->i', a, np.cross(b, d)).sum() / 6


def weld(V, T, eps=1e-5):
    key = np.round(V / eps).astype(np.int64)
    _, idx, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    T2 = inv[T]
    ok = (T2[:, 0] != T2[:, 1]) & (T2[:, 1] != T2[:, 2]) & (T2[:, 0] != T2[:, 2])
    return V[idx], T2[ok], idx, ok


def subdivide(V, F, levels=1):
    """Catmull-Clark subdivision of a polygon mesh (F: list of index tuples). Returns (V, quads)."""
    V = [np.asarray(v, float) for v in V]
    F = [tuple(f) for f in F]
    for _ in range(levels):
        fp = [sum(V[i] for i in f) / len(f) for f in F]
        edges, vf, ve = {}, [[] for _ in V], [[] for _ in V]
        for fi, f in enumerate(F):
            for k, i in enumerate(f):
                j = f[(k + 1) % len(f)]
                edges.setdefault((min(i, j), max(i, j)), []).append(fi)
                vf[i].append(fi)
        nv = list(V)
        eidx, bnd = {}, [[] for _ in V]
        for (i, j), fs in edges.items():
            ve[i].append((i, j)); ve[j].append((i, j))
            mid = (V[i] + V[j]) / 2
            if len(fs) == 2:
                mid = (V[i] + V[j] + fp[fs[0]] + fp[fs[1]]) / 4
            else:
                bnd[i].append(j); bnd[j].append(i)
            eidx[(i, j)] = len(nv)
            nv.append(mid)
        for i in range(len(V)):
            if not vf[i]:
                continue
            if bnd[i]:
                if len(bnd[i]) == 2:
                    nv[i] = V[i] * 0.75 + (V[bnd[i][0]] + V[bnd[i][1]]) * 0.125
                continue
            n = len(vf[i])
            f_ = sum(fp[k] for k in vf[i]) / n
            r_ = sum((V[a] + V[b]) / 2 for a, b in ve[i]) / len(ve[i])
            nv[i] = (f_ + 2 * r_ + (n - 3) * V[i]) / n
        base = len(nv)
        nv += fp
        NF = []
        for fi, f in enumerate(F):
            m = len(f)
            for k in range(m):
                a, b, c = f[k - 1], f[k], f[(k + 1) % m]
                NF.append((b, eidx[(min(b, c), max(b, c))], base + fi, eidx[(min(a, b), max(a, b))]))
        V, F = nv, NF
    return np.array(V), F


def relax(V, T, iters=2, amt=0.5):
    """Taubin smoothing that keeps volume."""
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    E = np.unique(np.sort(E, 1), axis=0)
    cnt = np.bincount(E.ravel(), minlength=len(V))[:, None].astype(float)
    V = V.copy()
    for _ in range(iters):
        for w in (amt, -amt * 1.04):
            S = np.zeros_like(V)
            np.add.at(S, E[:, 0], V[E[:, 1]]); np.add.at(S, E[:, 1], V[E[:, 0]])
            V += (S / np.maximum(cnt, 1) - V) * w * (cnt > 0)
    return V


def decimate(V, T, target):
    """Collapse-decimate with Blender's modifier."""
    if len(T) <= target:
        return V, T
    me = bpy.data.meshes.new('tmp')
    me.from_pydata(V.tolist(), [], T.tolist())
    ob = bpy.data.objects.new('tmp', me)
    bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new('d', 'DECIMATE')
    md.ratio = target / len(T)
    md.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg).to_mesh()
    ev.calc_loop_triangles()
    V2 = np.empty(len(ev.vertices) * 3, np.float32); ev.vertices.foreach_get('co', V2)
    T2 = np.empty(len(ev.loop_triangles) * 3, np.int32); ev.loop_triangles.foreach_get('vertices', T2)
    ob.evaluated_get(dg).to_mesh_clear()
    bpy.data.objects.remove(ob); bpy.data.meshes.remove(me)
    return V2.reshape(-1, 3).astype(float), T2.reshape(-1, 3).astype(np.int64)


def tris_of(F):
    out = []
    for f in F:
        for k in range(1, len(f) - 1):
            out.append((f[0], f[k], f[k + 1]))
    return np.array(out, np.int64).reshape(-1, 3)


def rotm(rot):
    return np.array(Euler([math.radians(a) for a in rot], 'YXZ').to_matrix())


def xform(pos=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    s = scale if isinstance(scale, (tuple, list, np.ndarray)) else (scale,) * 3
    m = np.eye(4)
    m[:3, :3] = rotm(rot) * np.asarray(s, float)[None, :]
    m[:3, 3] = pos
    return m


def aim(a, b, ref=(1, 0, 0)):
    """Matrix whose +Y runs from a toward b, origin at a. +X stays near `ref`."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    y = unit(b - a)
    r = np.asarray(ref, float)
    if abs(r @ y) > 0.95:
        r = np.array([0, 0, 1.]) if abs(y[2]) < 0.95 else np.array([0, 1., 0])
    x = unit(r - y * (r @ y))
    z = np.cross(x, y)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, y, z, a
    return m


# ------------------------------------------------------------------ SDF sculpting

class Sculpt:
    """Smooth union of ellipsoids, capsules and boxes, meshed with surface nets."""

    def __init__(self, res=0.1, k=0.2):
        self.res, self.k = res, k
        self.ops = []

    def _add(self, fn, lo, hi, k, sub):
        self.ops.append((fn, np.asarray(lo, float), np.asarray(hi, float), self.k if k is None else k, sub))
        return self

    def ball(self, c, r, k=None, rot=None, sub=False, mirror=False):
        if mirror:
            self.ball((-c[0], c[1], c[2]), r, k, None if rot is None else (rot[0], -rot[1], -rot[2]), sub)
        c = np.asarray(c, float)
        r = np.asarray(r if isinstance(r, (tuple, list)) else (r, r, r), float)
        R = rotm(rot) if rot is not None else np.eye(3)
        mn = r.min()

        def fn(P):
            q = (P - c) @ R
            k0 = np.linalg.norm(q / r, axis=1)
            k1 = np.linalg.norm(q / (r * r), axis=1)
            return k0 * (k0 - 1) / np.maximum(k1, 1e-9) + (k1 < 1e-9) * -mn
        e = r.max()
        return self._add(fn, c - e, c + e, k, sub)

    def limb(self, a, b, r1, r2=None, k=None, sub=False, mirror=False):
        if mirror:
            self.limb((-a[0], a[1], a[2]), (-b[0], b[1], b[2]), r1, r2, k, sub)
        r2 = r1 if r2 is None else r2
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = b - a
        L2 = max(d @ d, 1e-12)

        def fn(P):
            t = np.clip((P - a) @ d / L2, 0, 1)
            return np.linalg.norm(P - a - t[:, None] * d, axis=1) - (r1 + (r2 - r1) * t)
        e = max(r1, r2)
        return self._add(fn, np.minimum(a, b) - e, np.maximum(a, b) + e, k, sub)

    def muscle(self, a, b, w, t=None, k=None, ref=(0, 0, 1), sub=False, mirror=False):
        """Ellipsoid stretched from a to b with half-width w and half-thickness t (along ref)."""
        if mirror:
            self.muscle((-a[0], a[1], a[2]), (-b[0], b[1], b[2]), w, t, k, (-ref[0], ref[1], ref[2]), sub)
        a, b = np.asarray(a, float), np.asarray(b, float)
        y = unit(b - a)
        z = np.asarray(ref, float); z = unit(z - y * (z @ y))
        x = np.cross(y, z)
        R = np.stack([x, y, z], 1)
        c = (a + b) / 2
        r = np.array([w, np.linalg.norm(b - a) / 2, t or w])
        mn = r.min()

        def fn(P):
            q = (P - c) @ R
            k0 = np.linalg.norm(q / r, axis=1)
            k1 = np.linalg.norm(q / (r * r), axis=1)
            return k0 * (k0 - 1) / np.maximum(k1, 1e-9) + (k1 < 1e-9) * -mn
        e = r.max()
        return self._add(fn, c - e, c + e, k, sub)

    def box(self, c, half, rnd=0.05, k=None, rot=None, sub=False):
        c, h = np.asarray(c, float), np.asarray(half, float)
        R = rotm(rot) if rot is not None else np.eye(3)

        def fn(P):
            q = np.abs((P - c) @ R) - (h - rnd)
            return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - rnd
        e = np.linalg.norm(h)
        return self._add(fn, c - e, c + e, k, sub)

    def cut(self, n, d, k=0.0):
        """Remove everything where dot(p, n) > d."""
        n = unit(n)
        return self._add(lambda P: d - P @ n, [-1e9] * 3, [1e9] * 3, k, True)

    def dist(self, P):
        D = np.full(len(P), 1e3)
        for fn, lo, hi, k, sub in self.ops:
            pad = k + self.res * 2
            m = np.all((P > lo - pad) & (P < hi + pad), axis=1)
            if not m.any():
                continue
            a, b = D[m], fn(P[m])
            if sub:
                b = -b
                if k > 0:
                    h = np.clip(0.5 - 0.5 * (b - a) / k, 0, 1)
                    D[m] = b * (1 - h) + a * h + k * h * (1 - h)
                else:
                    D[m] = np.maximum(a, b)
            elif k > 0:
                h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
                D[m] = b * (1 - h) + a * h - k * h * (1 - h)
            else:
                D[m] = np.minimum(a, b)
        return D

    def grad(self, P):
        e = self.res * 0.5
        g = np.stack([self.dist(P + o) - self.dist(P - o) for o in np.eye(3) * e], 1)
        return unit(g)

    def project(self, P, off=0.0, iters=4):
        P = np.array(P, float)
        for _ in range(iters):
            P = P - self.grad(P) * (self.dist(P) - off)[:, None]
        return P

    def hit(self, o, d, maxd=20.0):
        """First surface point along a ray."""
        o, d = np.asarray(o, float), unit(d)
        t = 0.0
        for _ in range(200):
            s = self.dist((o + d * t)[None])[0]
            if s < self.res * 0.05:
                break
            t += max(s * 0.8, self.res * 0.05)
            if t > maxd:
                break
        return o + d * t

    def mesh(self, target=None, offset=0.0):
        adds = [o for o in self.ops if not o[4]]
        pad = self.res * 3 + offset + max(o[3] for o in adds) * 0.3
        lo = np.min([o[1] for o in adds], 0) - pad
        hi = np.max([o[2] for o in adds], 0) + pad
        n = np.ceil((hi - lo) / self.res).astype(int) + 1
        ax = [lo[i] + np.arange(n[i]) * self.res for i in range(3)]
        G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
        D = (self.dist(G) - offset).reshape(n)
        ins = D < 0
        nx, ny, nz = n
        corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
        C = [D[i:nx - 1 + i, j:ny - 1 + j, k:nz - 1 + k] for i, j, k in corners]
        cnt = sum((c < 0).astype(np.int8) for c in C)
        act = np.argwhere((cnt > 0) & (cnt < 8))
        cid = -np.ones(cnt.shape, np.int64)
        cid[tuple(act.T)] = np.arange(len(act))
        cv = np.stack([c[tuple(act.T)] for c in C], 1)
        acc = np.zeros((len(act), 3)); num = np.zeros(len(act))
        for i in range(8):
            for bit in (1, 2, 4):
                j = i | bit
                if j == i:
                    continue
                a, b = cv[:, i], cv[:, j]
                m = (a < 0) != (b < 0)
                t = a[m] / (a[m] - b[m])
                ci, cj = np.array(corners[i]), np.array(corners[j])
                acc[m] += ci + (cj - ci) * t[:, None]
                num[m] += 1
        V = lo + (act + acc / num[:, None]) * self.res
        Q = []
        for axis in range(3):
            u, v = (axis + 1) % 3, (axis + 2) % 3
            s0 = [slice(None)] * 3; s1 = [slice(None)] * 3
            s0[axis] = slice(0, -1); s1[axis] = slice(1, None)
            A, B = ins[tuple(s0)], ins[tuple(s1)]
            E = np.argwhere(A != B)
            E = E[(E[:, u] > 0) & (E[:, v] > 0) & (E[:, u] < n[u] - 1) & (E[:, v] < n[v] - 1)]
            flip = ~A[tuple(E.T)]

            def cell(du, dv):
                e = E.copy(); e[:, u] -= du; e[:, v] -= dv
                return cid[tuple(e.T)]
            q = np.stack([cell(1, 1), cell(0, 1), cell(0, 0), cell(1, 0)], 1)
            q[flip] = q[flip][:, ::-1]
            Q.append(q)
        Q = np.vstack(Q)
        T = np.vstack([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])
        if signed_volume(V, T) < 0:
            T = T[:, ::-1]
        V = relax(V, T, 2, 0.5)
        V = self.project(V, offset, 2)
        if target:
            V, T = decimate(V, T, target)
        return V, T


# ------------------------------------------------------------------ model

class Chunk:
    __slots__ = ('V', 'N', 'T', 'C', 'mat', 'part', 'ao')


class Model:
    def __init__(self, name, scale=1.0, lod=False):
        self.name = name
        self.chunks = []
        self.pivots = [(0, 0, 0)] * 8
        self.part = 0
        self.stack = [np.eye(4)]
        self.scale = scale          # world size of one noise cell
        self.lod = lod
        self.ntri = 0

    # transforms -------------------------------------------------------
    def push(self, pos=(0, 0, 0), rot=(0, 0, 0), scale=1.0, m=None):
        self.stack.append(self.stack[-1] @ (xform(pos, rot, scale) if m is None else m))
        return self

    def pop(self):
        self.stack.pop()

    @contextmanager
    def at(self, pos=(0, 0, 0), rot=(0, 0, 0), scale=1.0, m=None):
        self.push(pos, rot, scale, m)
        try:
            yield self
        finally:
            self.pop()

    def along(self, a, b, ref=(1, 0, 0)):
        return self.at(m=aim(a, b, ref))

    def mirror(self, s):
        return self.at(scale=(s, 1, 1))

    def world(self, p):
        return tuple((self.stack[-1] @ np.array([*p, 1.0]))[:3])

    def bone(self, i, pivot=None):
        self.part = i
        if pivot is not None:
            self.pivots[i] = tuple(float(x) for x in pivot)
        return self

    def mark(self):
        return len(self.chunks)

    # emit -------------------------------------------------------------
    def emit(self, V, T, mat, smooth=45, xf=None, closed=True, N=None, col=None, fmat=None, weight=1.0, out=None):
        """Add triangles. `fmat` optionally gives a Mat per triangle; `col` a colour per input vertex.
        `out` is a direction open surfaces should face."""
        V = np.asarray(V, float).reshape(-1, 3)
        T = np.asarray(T, np.int64).reshape(-1, 3)
        if not len(T):
            return
        full = self.stack[-1] if xf is None else self.stack[-1] @ xf
        A = full[:3, :3]
        if closed and signed_volume(V, T) < 0:
            T = T[:, ::-1]
        elif out is not None:
            fn, fa = face_normals(V, T)
            o = np.asarray(out, float)
            if o.ndim == 2:
                o = o[T].mean(1)
            if ((fn * o).sum(1) * fa).sum() < 0:
                T = T[:, ::-1]
        if np.linalg.det(A) < 0:
            T = T[:, ::-1]
        W = V @ A.T + full[:3, 3]
        fn, fa = face_normals(W, T)
        keep = fa > 1e-12
        if not keep.all():
            T, fn, fa = T[keep], fn[keep], fa[keep]
            if fmat is not None:
                fmat = [f for f, k in zip(fmat, keep) if k]
            if not len(T):
                return
        if N is not None:
            nm = np.linalg.inv(A).T
            CN = unit(np.asarray(N, float) @ nm.T)[T.reshape(-1)]
        else:
            CN = self._corner_normals(len(W), T, fn, fa, smooth, weight)

        # group faces by material
        if fmat is None:
            groups = [(mat, np.arange(len(T)))]
        else:
            g = {}
            for i, f in enumerate(fmat):
                g.setdefault(id(f), (f, []))[1].append(i)
            groups = [(f, np.array(ix)) for f, ix in g.values()]

        wear = None
        if any(f.wear > 0 for f, _ in groups):
            wear = self._wear(len(W), T, fn, fa)

        lo, hi = W[:, 1].min(), W[:, 1].max()
        for f, ix in groups:
            t = T[ix]
            cn = CN.reshape(-1, 3, 3)[ix].reshape(-1, 3)
            vi = t.reshape(-1)
            key = np.column_stack([vi, np.round(cn * 40).astype(np.int64)])
            wf = None
            if wear is not None and f.wear > 0:
                wf = wear[0][ix]
                key = np.column_stack([key, np.repeat(wf > 0, 3)])
            _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
            ch = Chunk()
            src = vi[first]
            ch.V, ch.N, ch.T = W[src], cn[first], inv.ravel().reshape(-1, 3)
            ch.mat, ch.part = f, self.part
            ch.ao = np.ones(len(src))
            ch.C = np.tile(np.array(f.c, float), (len(src), 1)) if col is None else np.asarray(col, float)[src].copy()
            self._paint(ch, f, lo, hi)
            if wf is not None:
                w = np.maximum(np.repeat(wf, 3)[first], wear[1][src])
                nz = 0.45 + 0.9 * vnoise(ch.V / self.scale * 3.1)
                w = np.clip(w * f.wear * nz, 0, 1)[:, None]
                ch.C = ch.C * (1 - w) + np.array(f.wear_c) * w
            self.chunks.append(ch)
        self.ntri += len(T)

    @staticmethod
    def _corner_normals(nv, T, fn, fa, smooth, weight):
        w = fa ** weight
        if smooth <= 0:
            return np.repeat(fn, 3, 0)
        vi = T.reshape(-1)
        fi = np.repeat(np.arange(len(T)), 3)
        if smooth >= 180:
            N = np.zeros((nv, 3))
            np.add.at(N, vi, (fn * w[:, None])[fi])
            return unit(N)[vi]
        cosl = math.cos(math.radians(smooth))
        order = np.argsort(vi, kind='stable')
        sv = vi[order]
        cnt = np.bincount(vi, minlength=nv)
        start = np.cumsum(cnt) - cnt
        acc = np.zeros((len(vi), 3))
        fw = fn * w[:, None]
        for k in range(cnt.max()):
            has = cnt[vi] > k
            c = np.nonzero(has)[0]
            o = fi[order[start[vi[c]] + k]]
            me = fi[c]
            ok = (fn[me] * fn[o]).sum(1) >= cosl
            acc[c[ok]] += fw[o[ok]]
        return unit(acc)

    @staticmethod
    def _wear(nv, T, fn, fa):
        """Per-face bevel mask and per-vertex convexity."""
        vi = T.reshape(-1)
        mx = np.zeros(nv)
        np.maximum.at(mx, vi, np.repeat(fa, 3))
        N = np.zeros((nv, 3))
        np.add.at(N, vi, np.repeat(fn * fa[:, None], 3, 0))
        N = unit(N)
        dev = 1 - (N[T] * fn[:, None]).sum(2).max(1)
        small = fa < mx[T].max(1) * 0.25
        face = (small & (dev > 0.04)).astype(float)
        return face, np.zeros(nv)

    def _paint(self, ch, f, lo, hi):
        if f.emit >= 0.5:
            return
        if f.noise:
            n = fbm(ch.V / self.scale * f.freq) - 0.5
            ch.C *= (1 + n * 2.4 * f.noise)[:, None]
        if f.grad:
            t = (ch.V[:, 1] - lo) / max(hi - lo, 1e-6)
            ch.C *= (f.grad[0] + (f.grad[1] - f.grad[0]) * t)[:, None]

    def paint(self, fn, since=0, mats=None):
        """Recolour chunks added since `since`. fn(V, N, C) -> C."""
        for ch in self.chunks[since:]:
            if ch.mat.emit >= 0.5 or (mats is not None and ch.mat not in mats):
                continue
            ch.C = fn(ch.V, ch.N, ch.C)

    def stain(self, center, r, color, amt=0.8, since=0, mats=None, rough=0.5):
        c, colr = np.asarray(self.world(center)), np.array(hexc(color))

        def fn(V, N, C):
            d = np.linalg.norm(V - c, axis=1) / r + (fbm(V / r * 1.7) - 0.5) * rough * 2
            w = (sstep(1.0, 0.45, d) * amt)[:, None]
            return C * (1 - w) + colr * w
        self.paint(fn, since, mats)

    def blotch(self, color, amt=0.6, freq=1.0, thresh=0.55, since=0, mats=None):
        colr = np.array(hexc(color))

        def fn(V, N, C):
            w = (sstep(thresh, thresh + 0.12, fbm(V / self.scale * freq + 31.7)) * amt)[:, None]
            return C * (1 - w) + colr * w
        self.paint(fn, since, mats)

    def gradient(self, y0, y1, f0, f1, since=0, mats=None):
        def fn(V, N, C):
            t = np.clip((V[:, 1] - y0) / (y1 - y0), 0, 1)
            return C * (f0 + (f1 - f0) * t)[:, None]
        self.paint(fn, since, mats)

    def grime(self, height, color='#3A3028', amt=0.6, since=0, mats=None):
        colr = np.array(hexc(color))

        def fn(V, N, C):
            n = fbm(V / self.scale * 1.3 + 5.5)
            w = (sstep(height, 0, V[:, 1] + (n - 0.5) * height * 0.8) * amt)[:, None]
            return C * (1 - w) + colr * w
        self.paint(fn, since, mats)

    def deform(self, fn, since=0):
        for ch in self.chunks[since:]:
            ch.V = fn(ch.V.copy())

    def _xf(self, pos, rot, scale=(1, 1, 1)):
        return xform(pos, rot, scale)

    def _fin(self, bm, mat, xf, smooth=40):
        self._bm(bm, mat, xf, smooth, closed=False)

    def _bm(self, bm, mat, xf, smooth=40, **kw):
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
        bm.verts.index_update()
        V = np.array([v.co[:] for v in bm.verts])
        T = np.array([[v.index for v in f.verts] for f in bm.faces])
        bm.free()
        self.emit(V, T, mat, smooth, xf, **kw)

    # hard-surface primitives -------------------------------------------
    def box(self, mat, pos, size, bevel=0.0, rot=(0, 0, 0), seg=1, taper=None, smooth=None, shift=None, skip=None):
        """Box, optionally chamfered. taper scales the top (x, z); shift offsets the top (x, z)."""
        h = np.asarray(size, float) / 2
        if self.lod:
            bevel = 0
        b = min(bevel, h.min() * 0.9)
        if b <= 0:
            V = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float) * h
            Q = {'-x': (0, 1, 3, 2), '+x': (4, 6, 7, 5), '-y': (0, 4, 5, 1), '+y': (2, 3, 7, 6), '-z': (0, 2, 6, 4), '+z': (1, 5, 7, 3)}
            T = tris_of([q for k, q in Q.items() if not skip or k not in skip])
            closed = not skip
        else:
            V, T = self._rbox(h, b, seg)
            closed = True
        if taper or shift:
            t = (V[:, 1] + h[1]) / (2 * h[1])
            if taper:
                V[:, 0] *= 1 + (taper[0] - 1) * t
                V[:, 2] *= 1 + (taper[1] - 1) * t
            if shift:
                V[:, 0] += shift[0] * t
                V[:, 2] += shift[1] * t
        self.emit(V, T, mat, (50 if seg == 1 else 60) if smooth is None else smooth, xform(pos, rot), closed=closed, weight=2.0)

    _rcache = {}

    @classmethod
    def _rbox(cls, h, b, seg):
        """Rounded box: a cube grid whose outer rows are pushed onto a sphere-swept inner box."""
        key = (tuple(np.round(h, 5)), round(b, 5), seg)
        if key in cls._rcache:
            V, T = cls._rcache[key]
            return V.copy(), T
        inner = h - b
        if seg == 1:
            # 44-triangle chamfered box: three vertices per corner
            V, F, idx = [], [], {}
            for a in range(3):
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        for sz in (-1, 1):
                            sg = np.array([sx, sy, sz], float)
                            v = sg * inner; v[a] = sg[a] * h[a]
                            idx[(a, sx, sy, sz)] = len(V); V.append(v)
            for a in range(3):
                u, v = (a + 1) % 3, (a + 2) % 3
                for sa in (-1, 1):
                    def I(ax, su, sv):
                        c = [0, 0, 0]; c[a], c[u], c[v] = sa, su, sv
                        return idx[(ax, *c)]
                    fs = [[I(a, -1, -1), I(a, 1, -1), I(a, 1, 1), I(a, -1, 1)]]
                    for su in (-1, 1):
                        e = [I(a, su, -1), I(u, su, -1), I(u, su, 1), I(a, su, 1)]
                        fs.append(e if su > 0 else e[::-1])
                    if a == 0:
                        for su in (-1, 1):
                            for sv in (-1, 1):
                                e = [I(a, su, sv), I(u, su, sv), I(v, su, sv)]
                                fs.append(e if su * sv > 0 else e[::-1])
                    F += fs if sa > 0 else [f[::-1] for f in fs]
            V, T = np.array(V), tris_of(F)
            cls._rcache[key] = (V, T)
            return V.copy(), T
        # offsets in [-1, 1] for the bevel rows
        steps = [math.tan(math.radians(45 * (1 - i / seg))) for i in range(seg + 1)]
        coords = []
        for a in range(3):
            neg = [(-1, s) for s in steps]
            pos = [(1, s) for s in reversed(steps)]
            coords.append(neg + pos)
        n = len(coords[0])
        idx, V, T = {}, [], []

        def vid(i, j, k):
            kk = (i, j, k)
            if kk not in idx:
                base = np.array([coords[a][q][0] * inner[a] for a, q in enumerate(kk)])
                d = np.array([coords[a][q][0] * coords[a][q][1] for a, q in enumerate(kk)])
                idx[kk] = len(V)
                V.append(base + unit(d) * b)
            return idx[kk]
        for a in range(3):
            u, v = (a + 1) % 3, (a + 2) % 3
            for side in (0, n - 1):
                for i in range(n - 1):
                    for j in range(n - 1):
                        q = []
                        for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                            c = [0, 0, 0]; c[a] = side; c[u] = i + di; c[v] = j + dj
                            q.append(vid(*c))
                        if side == 0:
                            q.reverse()
                        T += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
        V, T = np.array(V), np.array(T)
        cls._rcache[key] = (V, T)
        return V.copy(), T

    def soft(self, mat, pos, size, r=None, rot=(0, 0, 0), seg=2, **kw):
        """Softly rounded box."""
        self.box(mat, pos, size, r if r is not None else min(size) * 0.3, rot, seg, smooth=70, **kw)

    def quad(self, mat, pts, out=None):
        V = np.asarray(pts, float)
        self.emit(V, tris_of([range(len(V))]), mat, 0, closed=False, out=out)

    def prism(self, mat, pos, pts, depth, rot=(0, 0, 0), bevel=0.0, smooth=40, seg=1, taper=1.0):
        """Extrude a 2D outline (x, y) along z."""
        bm = bmesh.new()
        f = [bm.verts.new((x, y, -depth / 2)) for x, y in pts]
        b = [bm.verts.new((x * taper, y * taper, depth / 2)) for x, y in pts]
        bm.faces.new(f); bm.faces.new(b)
        n = len(pts)
        for i in range(n):
            bm.faces.new((f[i], f[(i + 1) % n], b[(i + 1) % n], b[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bevel > 0 and not self.lod:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=seg, profile=0.5, affect='EDGES', clamp_overlap=True)
        self._bm(bm, mat, xform(pos, rot), smooth, weight=2.0)

    def side(self, mat, x, pts, width, bevel=0.0, **kw):
        """Extrude a side profile given as (z, y) points across x."""
        self.prism(mat, (x, 0, 0), [(-z, y) for z, y in pts], width, rot=(0, 90, 0), bevel=bevel, **kw)

    def slab(self, mat, y, pts, height, bevel=0.0, **kw):
        """Extrude a top-down outline given as (x, z) points upward around y."""
        self.prism(mat, (0, y, 0), [(px, -pz) for px, pz in pts], height, rot=(-90, 0, 0), bevel=bevel, **kw)

    def hull(self, mat, rings, smooth=30, pos=(0, 0, 0), rot=(0, 0, 0), cap=True, fmat=None):
        """Skin a list of equal-length point rings with straight edges (faceted armour)."""
        R = np.asarray(rings, float)
        nr, ns, _ = R.shape
        V = R.reshape(-1, 3)
        T, row = grid_tris(nr, ns)
        if cap:
            c0 = [(0, i + 1, i) for i in range(1, ns - 1)]
            o = (nr - 1) * ns
            c1 = [(o, o + i, o + i + 1) for i in range(1, ns - 1)]
            T = np.vstack([T, c0, c1])
            row = np.concatenate([row, [0] * len(c0), [nr - 2] * len(c1)])
        fm = None if fmat is None else [fmat[min(r, len(fmat) - 1)] for r in row]
        self.emit(V, T, mat, smooth, xform(pos, rot), closed=cap, fmat=fm, weight=1.5)

    def beam(self, mat, a, b, w, h=None, bevel=0.0, ref=(1, 0, 0)):
        L = np.linalg.norm(np.subtract(b, a))
        with self.along(a, b, ref):
            self.box(mat, (0, L / 2, 0), (w, L, h or w), bevel)

    # round primitives ---------------------------------------------------
    def lathe(self, mat, pos, prof, rot=(0, 0, 0), seg=12, scale=(1, 1, 1), smooth=50, arc=360, cap=True, start=0,
              mats=None, phase=0.0, weight=1.0, disp=None):
        """prof: list of (radius, y) from bottom to top. `mats` gives one material per profile span."""
        full = arc >= 360
        n = seg if full else seg + 1
        a = math.radians(start) + (np.arange(n) + phase) * math.radians(arc) / seg
        P = np.asarray(prof, float)
        V = np.stack([np.cos(a)[None] * P[:, :1], np.repeat(P[:, 1:], n, 1), np.sin(a)[None] * P[:, :1]], -1)
        if disp is not None:
            V = disp(V, a)
        V = V.reshape(-1, 3)
        T, row = grid_tris(len(P), n, full)
        T = T[:, ::-1]  # angle runs from +x to +z, clockwise seen from +y
        closed = full and cap
        if full and cap:
            extra, er = [], []
            Vl = [V]
            k = len(V)
            for ri, flip in ((0, False), (len(P) - 1, True)):
                if P[ri, 0] > 1e-6:
                    Vl.append(V[ri * n:(ri + 1) * n].mean(0, keepdims=True))
                    for i in range(n):
                        i0, i1 = ri * n + i, ri * n + (i + 1) % n
                        extra.append((k, i1, i0) if flip else (k, i0, i1))
                        er.append(min(ri, len(P) - 2))
                    k += 1
            V = np.vstack(Vl)
            if extra:
                T = np.vstack([T, extra]); row = np.concatenate([row, er])
        elif full and np.allclose(P[0], P[-1]):
            closed = True
        fm = None if mats is None else [mats[min(r, len(mats) - 1)] for r in row]
        V2, T2, _, ok = weld(V, T)
        if fm is not None:
            fm = [f for f, k in zip(fm, ok) if k]
        self.emit(V2, T2, mat, smooth, xform(pos, rot, scale), closed=closed, fmat=fm, weight=weight)

    def cyl(self, mat, pos, r, h, r2=None, rot=(0, 0, 0), seg=10, bevel=0.0, scale=(1, 1, 1), smooth=50, cap=True, phase=0.0):
        r2 = r if r2 is None else r2
        if bevel > 0 and not self.lod:
            b = min(bevel, h * 0.45, r * 0.9)
            prof = [(r - b, -h / 2), (r, -h / 2 + b), (r2, h / 2 - b), (max(0, r2 - b), h / 2)]
        else:
            prof = [(r, -h / 2), (r2, h / 2)]
        self.lathe(mat, pos, prof, rot, seg, scale, smooth, cap=cap, phase=phase, weight=1.5 if bevel else 1.0)

    def rod(self, mat, a, b, r1, r2=None, seg=8, cap=True, bevel=0.0):
        L = float(np.linalg.norm(np.subtract(b, a)))
        with self.along(a, b):
            self.cyl(mat, (0, L / 2, 0), r1, L, r2, seg=seg, cap=cap, bevel=bevel)

    def piston(self, outer, inner, a, b, r, seg=8, split=0.55):
        self.rod(outer, a, lerp(a, b, split), r, seg=seg, bevel=r * 0.2)
        self.rod(inner, lerp(a, b, split - 0.05), b, r * 0.55, seg=max(5, seg - 2))

    def ball(self, mat, pos, r, rot=(0, 0, 0), seg=10, rings=6, cut=None, disp=None):
        if not isinstance(r, (tuple, list)):
            r = (r, r, r)
        prof = []
        for j in range(rings + 1):
            t = -math.pi / 2 + math.pi * j / rings
            y = math.sin(t)
            if cut is not None and y < cut - 1e-4:
                continue
            prof.append((max(0.0, math.cos(t)) if 0 < j < rings else 0.0, y))
        self.lathe(mat, pos, prof, rot, seg, r, 180, cap=cut is None, disp=disp)

    def limb(self, mat, a, b, r1, r2=None, seg=8, round_=True):
        """Tapered capsule between two points."""
        r2 = r1 if r2 is None else r2
        L = float(np.linalg.norm(np.subtract(b, a)))
        if round_:
            prof = [(0, -r1 * 0.9), (r1 * 0.72, -r1 * 0.6), (r1, 0), (r2, L), (r2 * 0.72, L + r2 * 0.6), (0, L + r2 * 0.9)]
        else:
            prof = [(r1, 0), (r2, L)]
        with self.along(a, b):
            self.lathe(mat, (0, 0, 0), prof, seg=seg, smooth=80)

    def torus(self, mat, pos, R, r, rot=(0, 0, 0), seg=14, sides=6, scale=(1, 1, 1), flat=1.0, arc=360, start=0):
        full = arc >= 360
        n = seg + 1
        a = math.radians(start) + np.arange(n) * math.radians(arc) / seg
        b = np.arange(sides) * 2 * math.pi / sides + (math.pi / 4 if sides == 4 else 0)
        rr = R + r * np.cos(b)
        V = np.stack([np.cos(a)[:, None] * rr[None], np.repeat((r * np.sin(b) * flat)[None], n, 0), np.sin(a)[:, None] * rr[None]], -1).reshape(-1, 3)
        T, _ = grid_tris(n, sides)
        V, T, _, _ = weld(V, T)
        self.emit(V, T, mat, 180, xform(pos, rot, scale), closed=full)

    # organic primitives -------------------------------------------------
    def rings(self, pts, radii, seg=10, sub=1, ref=(1, 0, 0), sq=2.0, arc=(0, 360), phase=0.0, twist=0.0, fixed=False):
        """Cross-section rings along a path. Returns (R, S, 3) points and (R, 3) centres.

        radii: per point, a number or (rx, ry). rx lies along `ref`, ry across it.
        sq: superellipse exponent (2 round, 4 boxy). fixed: keep every ring in the plane
        perpendicular to the overall direction (good for torsos)."""
        P = np.asarray(pts, float)
        rad = np.array([(r, r) if np.isscalar(r) else r for r in (radii if not np.isscalar(radii) else [radii] * len(P))], float)
        if len(rad) == 1:
            rad = np.repeat(rad, len(P), 0)
        D = spline(np.hstack([P, rad]), sub)
        C, rad = D[:, :3], np.maximum(D[:, 3:], 0)
        Tg = unit(np.gradient(C, axis=0))
        if fixed:
            Tg = np.repeat(unit(C[-1] - C[0])[None] if fixed is True else unit(fixed)[None], len(C), 0)
        full = arc[1] - arc[0] >= 360
        S = seg if full else seg + 1
        ang = math.radians(arc[0]) + (np.arange(S) + phase) * math.radians(arc[1] - arc[0]) / seg
        ca, sa = np.cos(ang), np.sin(ang)
        e = 2.0 / sq
        cx, cy = np.sign(ca) * np.abs(ca) ** e, np.sign(sa) * np.abs(sa) ** e
        x = np.asarray(ref, float)
        if abs(unit(x) @ Tg[0]) > 0.95:
            x = np.array([0, 0, -1.]) if abs(Tg[0][2]) < 0.9 else np.array([0, 1., 0])
        out = np.zeros((len(C), S, 3))
        for i in range(len(C)):
            t = Tg[i]
            x = unit(x - t * (x @ t))
            y = np.cross(t, x)
            u, v = cx, cy
            if twist:
                w = math.radians(twist) * i / max(1, len(C) - 1)
                u, v = cx * math.cos(w) - cy * math.sin(w), cx * math.sin(w) + cy * math.cos(w)
            out[i] = C[i] + (u * rad[i, 0])[:, None] * x + (v * rad[i, 1])[:, None] * y
        return out, C

    def skin(self, mat, R, wrap=True, cap0='flat', cap1='flat', mats=None, smooth=180, fmat=None, col=None, out=None):
        """Skin a (R, S, 3) ring grid. Caps: 'flat', 'round', 'dome' or None.
        mats: one material per span. fmat(centers (n,3), row, colidx) -> list of Mat."""
        R = np.asarray(R, float)
        nr, ns, _ = R.shape
        C = R.mean(1)
        rows = list(R)
        span = list(range(nr - 1))
        cols = None if col is None else list(np.asarray(col, float).reshape(nr, ns, 3))

        def capring(i, j, kind):
            c = C[i]
            d = unit(C[i] - C[j])
            rr = np.linalg.norm(R[i] - c, axis=1).mean()
            k = {'round': ((0.72, 0.55), (0.0, 0.85)), 'dome': ((0.8, 0.25), (0.0, 0.4)), 'tip': ((0.0, 1.0),)}[kind]
            return [c + (R[i] - c) * s + d * rr * h for s, h in k]
        pre = capring(0, 1, cap0)[::-1] if wrap and cap0 in ('round', 'dome', 'tip') else []
        post = capring(nr - 1, nr - 2, cap1) if wrap and cap1 in ('round', 'dome', 'tip') else []
        rows = pre + rows + post
        span = [0] * len(pre) + span + [nr - 2] * len(post)
        if cols is not None:
            cols = [cols[0]] * len(pre) + cols + [cols[-1]] * len(post)
        G = np.array(rows)
        V = G.reshape(-1, 3)
        T, row = grid_tris(len(G), ns, wrap)
        ncol = ns if wrap else ns - 1
        ci = np.tile(np.arange(ncol), 2 * (len(G) - 1))
        sp = np.array(span)[row]
        CV = None if cols is None else np.array(cols).reshape(-1, 3)
        closed = wrap and cap0 is not None and cap1 is not None
        if wrap:
            for kind, ri, first in ((cap0, 0, True), (cap1, len(G) - 1, False)):
                if kind == 'flat':
                    k = len(V)
                    V = np.vstack([V, G[ri].mean(0)])
                    if CV is not None:
                        CV = np.vstack([CV, np.array(cols)[ri].mean(0)])
                    i0 = ri * ns + np.arange(ns); i1 = ri * ns + (np.arange(ns) + 1) % ns
                    ct = np.stack([np.full(ns, k), i1, i0] if first else [np.full(ns, k), i0, i1], 1)
                    T = np.vstack([T, ct])
                    sp = np.concatenate([sp, [0 if first else nr - 2] * ns])
                    ci = np.concatenate([ci, np.arange(ns)])
        fm = None
        if fmat is not None:
            fm = fmat(V[T].mean(1), sp, ci)
        elif mats is not None:
            fm = [mats[min(s, len(mats) - 1)] for s in sp]
        V2, T2, idx, ok = weld(V, T)
        if fm is not None:
            fm = [f for f, k in zip(fm, ok) if k]
        if CV is not None:
            CV = CV[idx]
        if out is not None and np.ndim(out) == 3:
            out = np.asarray(out).reshape(-1, 3)[idx]
        self.emit(V2, T2, mat, smooth, closed=closed, fmat=fm, col=CV, out=out)

    def tube(self, mat, pts, radii, seg=10, sub=1, cap='round', cap0=None, cap1='same', ref=(1, 0, 0), sq=2.0,
             mats=None, smooth=180, jag=None, warp=None, **kw):
        """Lofted tube along a path with varying elliptical cross-section.
        jag=(ring, amplitude, seed) roughens one ring along the path for torn cloth."""
        if mats is not None and sub > 1:
            mats = [m for m in mats for _ in range(sub)]
        R, C = self.rings(pts, radii, seg, sub, ref, sq, **kw)
        if warp is not None:
            R = warp(R, C)
        if jag is not None:
            ri, amp, seed = jag
            ri %= len(R)
            d = unit(C[min(ri + 1, len(C) - 1)] - C[max(ri - 1, 0)])
            if ri == 0:
                d = -d
            rnd = np.random.default_rng(seed)
            off = np.array([(amp if i % 2 == 0 else -amp * 0.3) * rnd.uniform(0.5, 1.2) for i in range(R.shape[1])])
            R[ri] += off[:, None] * d
        self.skin(mat, R, True, cap if cap0 is None else cap0, cap if cap1 == 'same' else cap1, mats, smooth)
        return R

    def body(self, mat, secs, seg=12, sub=1, sq=2.0, cap='dome', **kw):
        """Upright loft from horizontal sections (y, rx, rz[, z[, x]])."""
        pts, rad = [], []
        for s in secs:
            y, rx, rz = s[:3]
            z = s[3] if len(s) > 3 else 0
            x = s[4] if len(s) > 4 else 0
            pts.append((x, y, z)); rad.append((rx, rz))
        return self.tube(mat, pts, rad, seg, sub, cap, sq=sq, fixed=(0, 1, 0), **kw)

    def shell(self, mat, R, thick=0.0, out=None, wrap=False, smooth=180, col=None, inner=None):
        """Surface patch from a grid, optionally given thickness. `out` points outward."""
        R = np.asarray(R, float)
        nr, ns, _ = R.shape
        V = R.reshape(-1, 3)
        T, _ = grid_tris(nr, ns, wrap)
        N = vert_normals(V, T)
        o = np.asarray(out if out is not None else (0, 0, -1), float)
        if o.ndim == 1 and o.shape == (3,):
            o = np.tile(o, (len(V), 1))
        o = o.reshape(-1, 3)
        if (N * o).sum() < 0:
            T, N = T[:, ::-1], -N
        CV = None if col is None else np.asarray(col, float).reshape(-1, 3)
        if thick <= 0:
            self.emit(V, T, mat, smooth, closed=False, col=CV)
            return
        n = len(V)
        B = V - N * thick
        rim = []

        def edge(ix):
            for a, b in zip(ix[:-1], ix[1:]):
                rim.extend([(b, a, a + n), (b, a + n, b + n)])
        g = np.arange(n).reshape(nr, ns)
        if wrap:
            edge(list(g[0]) + [g[0, 0]]); edge((list(g[-1]) + [g[-1, 0]])[::-1])
        else:
            loop = list(g[0]) + list(g[1:, -1]) + list(g[-1, -2::-1]) + list(g[-2::-1, 0])
            edge(loop)
        rim = np.array(rim)
        if (T[0, 0], T[0, 1]) != (0, 1):
            rim = rim[:, ::-1]
        TT = np.vstack([T, T[:, ::-1] + n, rim])
        fm = None if inner is None else [mat] * len(T) + [inner] * len(T) + [mat] * len(rim)
        self.emit(np.vstack([V, B]), TT, mat, 60, closed=True, fmat=fm, col=None if CV is None else np.vstack([CV, CV]))

    def band(self, mat, pts, radii, arc, seg=8, thick=0.02, **kw):
        """Partial tube with thickness, e.g. a pauldron, visor or open vest. Angle 0 is +ref."""
        jag = kw.pop('jag', None)
        R, C = self.rings(pts, radii, seg, arc=arc, **kw)
        if jag is not None:
            ri, amp, seed = jag
            ri %= len(R)
            d = unit(C[min(ri + 1, len(C) - 1)] - C[max(ri - 1, 0)]) * (-1 if ri == 0 else 1)
            rnd = np.random.default_rng(seed)
            R[ri] += np.array([(amp if i % 2 else -0.2 * amp) * rnd.uniform(0.5, 1.2) for i in range(R.shape[1])])[:, None] * d
        self.shell(mat, R, thick, out=R - C[:, None])
        return R

    def cage(self, mat, V, F, levels=1, smooth=180):
        """Subdivision-surface solid from a coarse control cage."""
        V, F = subdivide(V, F, levels)
        self.emit(V, tris_of(F), mat, smooth)

    def blob(self, mat, pos, size, rot=(0, 0, 0), levels=2, taper=(1, 1)):
        """Subdivided box: a soft pillow or muscle mass."""
        h = np.asarray(size, float) / 2 * (1.18 if levels else 1)
        V = []
        for x in (-1, 1):
            for y in (-1, 1):
                for z in (-1, 1):
                    sx, sz = (taper if y > 0 else (1, 1))
                    V.append((x * h[0] * sx, y * h[1], z * h[2] * sz))
        F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        with self.at(pos, rot):
            self.cage(mat, V, F, levels)

    def sculpt(self, mat, s, target=None, offset=0.0, fmat=None, mesh=None):
        V, T = mesh if mesh is not None else s.mesh(target, offset)
        N = s.grad(V)
        fm = None if fmat is None else fmat(V[T].mean(1))
        self.emit(V, T, mat, 180, N=N, fmat=fm)
        return V, T

    def drape(self, mat, s, grid, thick=0.03, off=0.04, col=None, inner=None):
        """Project a grid of points onto a sculpt and skin it as a garment or plate."""
        G = np.asarray(grid, float)
        P = s.project(G.reshape(-1, 3), off + thick, 6)
        N = s.grad(P)
        self.shell(mat, P.reshape(G.shape), thick, out=N, col=col, inner=inner)
        return P.reshape(G.shape)

    def strap(self, mat, pts, w, t=0.02, ref=(0, 0, -1), sub=1, normals=None):
        """Flat strap along a path; `ref` (or per-point normals) is the outward direction."""
        P = spline(pts, sub)
        Nn = np.tile(unit(ref), (len(P), 1)) if normals is None else unit(spline(normals, sub))
        Tg = unit(np.gradient(P, axis=0))
        S = unit(np.cross(Tg, Nn))
        Nn = unit(np.cross(S, Tg))
        R = np.stack([P + S * w / 2 + Nn * t / 2, P - S * w / 2 + Nn * t / 2, P - S * w / 2 - Nn * t / 2, P + S * w / 2 - Nn * t / 2], 1)
        self.hull(mat, R, smooth=50)

    def chain(self, mat, pts, link=0.2, r=None, seg=6, sides=3):
        P = np.asarray(pts, float)
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        n = max(1, int(d[-1] / (link * 0.72)))
        r = r or link * 0.13
        for i in range(n):
            s = (i + 0.5) / n * d[-1]
            k = min(np.searchsorted(d, s, 'right') - 1, len(P) - 2)
            c = P[k] + (P[k + 1] - P[k]) * (s - d[k]) / (d[k + 1] - d[k])
            with self.along(c, c + (P[k + 1] - P[k]), (0, 0, 1) if abs(unit(P[k + 1] - P[k])[2]) < 0.9 else (1, 0, 0)):
                self.torus(mat, (0, 0, 0), link * 0.36, r, rot=(90, 90 * (i % 2), 0), seg=seg, sides=sides, scale=(0.75, 1, 1.35))

    def stripes(self, mat, pos, w, h, n=4, rot=(0, 0, 0), slant=0.6, fill=0.5):
        """Diagonal hazard stripes on a w x h rectangle facing +Z."""
        pitch = (w + h * slant) / n
        with self.at(pos, rot):
            for i in range(n):
                x0 = -w / 2 - h * slant + i * pitch
                poly = [(x0, -h / 2), (x0 + pitch * fill, -h / 2), (x0 + pitch * fill + h * slant, h / 2), (x0 + h * slant, h / 2)]
                for lim, sg in ((-w / 2, 1), (w / 2, -1)):
                    res = []
                    for k in range(len(poly)):
                        a, b = poly[k], poly[(k + 1) % len(poly)]
                        ia, ib = (a[0] - lim) * sg >= 0, (b[0] - lim) * sg >= 0
                        if ia:
                            res.append(a)
                        if ia != ib:
                            t = (lim - a[0]) / (b[0] - a[0])
                            res.append((lim, a[1] + (b[1] - a[1]) * t))
                    poly = res
                if len(poly) >= 3:
                    self.quad(mat, [(x, y, 0) for x, y in poly], out=(0, 0, 1))

    def rivets(self, mat, pts, r, normal=(0, 0, -1)):
        n = unit(normal)
        for p in pts:
            p = np.asarray(p, float)
            with self.along(p, p + n):
                self.lathe(mat, (0, 0, 0), [(r, -r * 0.2), (r * 0.6, r * 0.6), (0, r * 0.7)], seg=5, smooth=60, cap=False)

    def spike(self, mat, a, b, r, seg=5):
        self.rod(mat, a, b, r, 0.0, seg=seg)

    # finishing ----------------------------------------------------------
    def arrays(self):
        V = np.vstack([c.V for c in self.chunks])
        off = np.cumsum([0] + [len(c.V) for c in self.chunks])
        T = np.vstack([c.T + o for c, o in zip(self.chunks, off)])
        return V, T, off

    def bake_ao(self, dist=1.0, rays=16, strength=0.8, ground=True):
        if not self.chunks:
            return
        V, T, off = self.arrays()
        N = np.vstack([c.N for c in self.chunks])
        tree = BVHTree.FromPolygons(V.tolist(), T.tolist())
        cast = tree.ray_cast
        i = np.arange(rays)
        u = (i + 0.5) / rays
        a = i * 2.39996
        r = np.sqrt(u) * 0.95
        D = np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - r * r)], 1)
        key = np.column_stack([np.round(V / (dist * 0.01)), np.round(N * 6)]).astype(np.int64)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        P, Nn = V[first], N[first]
        ref = np.where(np.abs(Nn[:, 1:2]) < 0.9, [[0, 1., 0]], [[1., 0, 0]])
        tx = unit(np.cross(ref, Nn)); ty = np.cross(Nn, tx)
        W = D[None, :, :1] * tx[:, None] + D[None, :, 1:2] * ty[:, None] + D[None, :, 2:] * Nn[:, None]
        O = P + Nn * (dist * 0.02)
        occ = np.zeros(W.shape[:2])
        if ground:
            wy = W[:, :, 1]
            with np.errstate(divide='ignore', invalid='ignore'):
                t = -O[:, 1:2] / wy
            g = (wy < -0.05) & (t >= 0) & (t < dist)
            occ[g] = 0.6 * (1 - t[g] / dist)
        occl = occ.tolist()
        for k, (o, ws) in enumerate(zip(O.tolist(), W.tolist())):
            row = occl[k]
            for j, w in enumerate(ws):
                h = cast(o, w, dist)[3]
                if h is not None:
                    row[j] = 1 - h / dist
        ao = 1 - strength * np.array(occl).mean(1)
        ao = ao[inv.ravel()]
        for c, o0, o1 in zip(self.chunks, off[:-1], off[1:]):
            c.ao = ao[o0:o1]
            if c.mat.grime:
                # dirt settles in occluded creases
                c.C = c.C * (1 - c.mat.grime * np.clip((1 - c.ao) * 2.2, 0, 1) * 0.5)[:, None]


VDT = np.dtype([('p', '<f4', 3), ('n', 'i1', 4), ('c', 'u1', 4), ('m', 'u1', 4)])


def save(models, path):
    out = bytearray(b'BBM1')
    out += struct.pack('<I', len(models))
    for m in models:
        V, T, _ = m.arrays()
        v = np.zeros(len(V), VDT)
        v['p'] = V
        o = 0
        for c in m.chunks:
            s = v[o:o + len(c.V)]
            f = c.mat
            s['n'][:, :3] = np.round(unit(c.N) * 127)
            s['n'][:, 3] = f.tex
            s['c'][:, :3] = np.round(np.clip(c.C, 0, 1) * 255)
            s['c'][:, 3] = int(f.emit * 255)
            s['m'][:, 0] = int(f.rough * 255)
            s['m'][:, 1] = int(f.metal * 255)
            s['m'][:, 2] = c.part + (16 if f.tint else 0)
            s['m'][:, 3] = np.round(np.clip(c.ao, 0, 1) * 255)
            o += len(c.V)
        nb = m.name.encode()
        out += struct.pack('<I', len(nb)) + nb
        out += b'\0' * ((4 - len(nb) % 4) % 4)
        out += struct.pack('<II', len(v), T.size)
        for p in m.pivots:
            out += struct.pack('<3f', *p)
        out += v.tobytes() + T.astype('<u4').tobytes()
        print(f'{m.name:20s} {len(v):6d} v {len(T):6d} t')
    with open(path, 'wb') as f:
        f.write(out)
    print(f'{len(out) / 1e6:.2f} MB')


def octo(y, hx, z0, z1, c=0.2, x=0.0, c1=None):
    """Horizontal chamfered rectangle ring spanning x±hx and z0..z1, for Model.hull."""
    c1 = c if c1 is None else c1
    return [(x + hx - c, y, z0), (x + hx, y, z0 + c), (x + hx, y, z1 - c1), (x + hx - c1, y, z1),
            (x - hx + c1, y, z1), (x - hx, y, z1 - c1), (x - hx, y, z0 + c), (x - hx + c, y, z0)]


def sect(z, hx, y0, y1, c=0.2, x=0.0, top=1.0):
    """Vertical chamfered section at depth z, for hulls that run along z."""
    t = hx * top
    return [(x - hx + c, y0, z), (x + hx - c, y0, z), (x + hx, y0 + c, z), (x + t, y1 - c, z),
            (x + t - c, y1, z), (x - t + c, y1, z), (x - t, y1 - c, z), (x - hx, y0 + c, z)]
