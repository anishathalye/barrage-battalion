"""Small modeling kit on top of Blender's bmesh. Coordinates are Y-up, -Z forward."""
import math, struct, random
import bpy  # noqa: F401  (initialises bmesh and mathutils)
import bmesh
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree


def hexc(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def shade(c, f):
    return tuple(max(0, min(1, v * f)) for v in c)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


class Mat:
    def __init__(self, color, rough=0.7, metal=0.0, emit=0.0, tint=0):
        self.c = hexc(color) if isinstance(color, str) else color
        self.rough, self.metal, self.emit, self.tint = rough, metal, emit, tint


def M(color, rough=0.7, metal=0.0, emit=0.0, tint=0):
    return Mat(color, rough, metal, emit, tint)


class Model:
    def __init__(self, name):
        self.name = name
        self.verts = []   # (pos, nrm, mat, part)
        self.tris = []
        self.pivots = [(0, 0, 0)] * 8
        self.part = 0
        self.stack = [Matrix.Identity(4)]

    # transforms -------------------------------------------------------
    def push(self, pos=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
        s = scale if isinstance(scale, (tuple, list)) else (scale,) * 3
        m = Matrix.Translation(pos) @ Euler([math.radians(a) for a in rot], 'YXZ').to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1))
        self.stack.append(self.stack[-1] @ m)
        return self

    def pop(self):
        self.stack.pop()

    def bone(self, i, pivot=None):
        self.part = i
        if pivot is not None:
            self.pivots[i] = tuple(pivot)
        return self

    # emit -------------------------------------------------------------
    def _emit(self, bm, mat, xf, smooth=40):
        bm.normal_update()
        full = self.stack[-1] @ xf
        nm = full.to_3x3().inverted_safe().transposed()
        flip = full.to_3x3().determinant() < 0
        cosl = math.cos(math.radians(smooth))
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.normal_update()
        cache = {}
        for f in bm.faces:
            fn = f.normal
            tri = []
            for v in f.verts:
                n = Vector((0, 0, 0))
                for g in v.link_faces:
                    if g.normal.dot(fn) >= cosl:
                        n += g.normal * (g.calc_area() + 1e-9)
                if n.length < 1e-12:
                    n = fn.copy()
                n.normalize()
                key = (v.index, round(n.x, 2), round(n.y, 2), round(n.z, 2))
                idx = cache.get(key)
                if idx is None:
                    idx = len(self.verts)
                    cache[key] = idx
                    self.verts.append([full @ v.co, (nm @ n).normalized(), mat, self.part, 1.0])
                tri.append(idx)
            if flip:
                tri.reverse()
            self.tris.append(tri)
        bm.free()

    def _xf(self, pos, rot, scale=(1, 1, 1)):
        return Matrix.Translation(pos) @ Euler([math.radians(a) for a in rot], 'YXZ').to_matrix().to_4x4() @ Matrix.Diagonal((*scale, 1))

    def _new(self):
        return bmesh.new()

    def _fin(self, bm, mat, xf, smooth=40):
        bm.verts.index_update()
        self._emit(bm, mat, xf, smooth)

    # primitives -------------------------------------------------------
    def box(self, mat, pos, size, bevel=0.0, rot=(0, 0, 0), seg=1, taper=None, smooth=50):
        bm = self._new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
            if taper and v.co.y > 0:
                v.co.x *= taper[0]; v.co.z *= taper[1]
        if bevel > 0:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(size) * 0.49), segments=seg, profile=0.5, affect='EDGES')
        self._fin(bm, mat, self._xf(pos, rot), smooth)

    def ball(self, mat, pos, r, rot=(0, 0, 0), seg=10, rings=6, cut=None):
        if not isinstance(r, (tuple, list)):
            r = (r, r, r)
        bm = self._new()
        bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-90), 3, 'X'))
        if cut is not None:
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.y < cut - 1e-4], context='VERTS')
        self._fin(bm, mat, self._xf(pos, rot, r), 80)

    def lathe(self, mat, pos, prof, rot=(0, 0, 0), seg=12, scale=(1, 1, 1), smooth=50, arc=360, cap=True):
        """prof: list of (radius, y) from bottom to top."""
        bm = self._new()
        full = arc >= 360
        n = seg if full else seg + 1
        rings = []
        for (r, y) in prof:
            ring = []
            for i in range(n):
                a = math.radians(arc) * i / seg
                ring.append(bm.verts.new((math.cos(a) * r, y, math.sin(a) * r)))
            rings.append(ring)
        for j in range(len(rings) - 1):
            for i in range(seg):
                k = (i + 1) % n
                bm.faces.new((rings[j][i], rings[j + 1][i], rings[j + 1][k], rings[j][k]))
        if cap and full:
            if prof[0][0] > 1e-5:
                bm.faces.new(rings[0])
            if prof[-1][0] > 1e-5:
                bm.faces.new(list(reversed(rings[-1])))
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        if full:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        self._fin(bm, mat, self._xf(pos, rot, scale), smooth)

    def cyl(self, mat, pos, r, h, r2=None, rot=(0, 0, 0), seg=10, bevel=0.0, scale=(1, 1, 1), smooth=50):
        r2 = r if r2 is None else r2
        if bevel > 0:
            prof = [(r - bevel, -h / 2), (r, -h / 2 + bevel), (r2, h / 2 - bevel), (max(0, r2 - bevel), h / 2)]
        else:
            prof = [(r, -h / 2), (r2, h / 2)]
        self.lathe(mat, pos, prof, rot, seg, scale, smooth)

    def limb(self, mat, a, b, r1, r2=None, seg=8, round_=True):
        """Tapered capsule between two points."""
        r2 = r1 if r2 is None else r2
        a, b = Vector(a), Vector(b)
        d = b - a
        L = d.length
        if round_:
            prof = [(0, -r1 * 0.9), (r1 * 0.7, -r1 * 0.6), (r1, 0), (r2, L), (r2 * 0.7, L + r2 * 0.6), (0, L + r2 * 0.9)]
        else:
            prof = [(r1, 0), (r2, L)]
        q = Vector((0, 1, 0)).rotation_difference(d.normalized())
        bm_xf = Matrix.Translation(a) @ q.to_matrix().to_4x4()
        self.push()
        self.stack[-1] = self.stack[-1] @ bm_xf
        self.lathe(mat, (0, 0, 0), prof, seg=seg, smooth=80)
        self.pop()

    def beam(self, mat, a, b, w, h=None, bevel=0.0):
        a, b = Vector(a), Vector(b)
        d = b - a
        q = Vector((0, 1, 0)).rotation_difference(d.normalized())
        self.push()
        self.stack[-1] = self.stack[-1] @ (Matrix.Translation((a + b) / 2) @ q.to_matrix().to_4x4())
        self.box(mat, (0, 0, 0), (w, d.length, h or w), bevel)
        self.pop()

    def torus(self, mat, pos, R, r, rot=(0, 0, 0), seg=14, sides=6, scale=(1, 1, 1), flat=1.0):
        bm = self._new()
        grid = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            row = []
            for j in range(sides):
                b = 2 * math.pi * j / sides
                rr = R + r * math.cos(b)
                row.append(bm.verts.new((math.cos(a) * rr, r * math.sin(b) * flat, math.sin(a) * rr)))
            grid.append(row)
        for i in range(seg):
            for j in range(sides):
                bm.faces.new((grid[i][j], grid[i][(j + 1) % sides], grid[(i + 1) % seg][(j + 1) % sides], grid[(i + 1) % seg][j]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        self._fin(bm, mat, self._xf(pos, rot, scale), 80)

    def prism(self, mat, pos, pts, depth, rot=(0, 0, 0), bevel=0.0):
        """Extrude a 2D outline (x, y) along z."""
        bm = self._new()
        f = [bm.verts.new((x, y, -depth / 2)) for x, y in pts]
        b = [bm.verts.new((x, y, depth / 2)) for x, y in pts]
        bm.faces.new(f); bm.faces.new(b)
        n = len(pts)
        for i in range(n):
            bm.faces.new((f[i], f[(i + 1) % n], b[(i + 1) % n], b[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bevel > 0:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, profile=0.5, affect='EDGES')
        self._fin(bm, mat, self._xf(pos, rot), 40)

    # ambient occlusion ------------------------------------------------
    def bake_ao(self, dist=1.0, rays=16, strength=0.8, ground=True):
        if not self.tris:
            return
        co = [v[0] for v in self.verts]
        tree = BVHTree.FromPolygons(co, self.tris)
        rnd = random.Random(3)
        dirs = []
        for i in range(rays):
            u = (i + 0.5) / rays
            a = i * 2.39996
            r = math.sqrt(u)
            dirs.append(Vector((r * math.cos(a), r * math.sin(a), math.sqrt(1 - u))))
        cache = {}
        for v in self.verts:
            p, n = v[0], v[1]
            key = (round(p.x, 3), round(p.y, 3), round(p.z, 3), round(n.x, 1), round(n.y, 1), round(n.z, 1))
            ao = cache.get(key)
            if ao is None:
                q = Vector((0, 0, 1)).rotation_difference(n)
                o = p + n * (dist * 0.02)
                occ = 0.0
                for d in dirs:
                    w = q @ d
                    hit = tree.ray_cast(o, w, dist)
                    if hit[0] is not None:
                        occ += 1 - hit[3] / dist
                    elif ground and w.y < -0.05:
                        t = -o.y / w.y
                        if 0 <= t < dist:
                            occ += 0.6 * (1 - t / dist)
                ao = 1 - strength * occ / rays
                cache[key] = ao
            v[4] = ao


def save(models, path):
    out = bytearray(b'BBM1')
    out += struct.pack('<I', len(models))
    for m in models:
        nb = m.name.encode()
        out += struct.pack('<I', len(nb)) + nb
        out += b'\0' * ((4 - len(nb) % 4) % 4)
        out += struct.pack('<II', len(m.verts), len(m.tris) * 3)
        for p in m.pivots:
            out += struct.pack('<3f', *p)
        for p, n, mat, part, ao in m.verts:
            c = [int(max(0, min(1, x)) * 255 + 0.5) for x in mat.c]
            out += struct.pack('<3f4b4B4B', p.x, p.y, p.z,
                               int(n.x * 127), int(n.y * 127), int(n.z * 127), 0,
                               c[0], c[1], c[2], int(mat.emit * 255),
                               int(mat.rough * 255), int(mat.metal * 255), part + (16 if mat.tint else 0), int(max(0, min(1, ao)) * 255))
        for t in m.tris:
            out += struct.pack('<3I', *t)
        print(f'{m.name:16s} {len(m.verts):6d} v {len(m.tris):6d} t')
    with open(path, 'wb') as f:
        f.write(out)
