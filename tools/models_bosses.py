"""Boss meshes. Built facing -Z; the detachable weapon arm (bone 3) is on model -X.
Bones: 0 torso, 1 head, 2 arm on +X, 3 weapon arm on -X, 4 leg on -X, 5 leg on +X."""
import math, random
import numpy as np
from meshkit import (Model, M, Sculpt, hexc, add, bez, sag, unit, spline, sstep, octo, METAL, RUST,
                     FABRIC, WOOD, SKIN, LEATHER)

FRONT = (0, 180, 0)   # turns a +Z-facing decal toward -Z


def paint(c, **kw):
    d = dict(rough=0.45, metal=0.25, tex=METAL, noise=0.08, wear=0.55, grime=0.5)
    d.update(kw)
    return M(c, **d)


def steel(c='#5A6068', **kw):
    d = dict(rough=0.4, metal=0.65, tex=METAL, noise=0.08, wear=0.4, grime=0.5)
    d.update(kw)
    return M(c, **d)


def hazard(m, base, dark, pos, w, h, n=5, rot=FRONT, depth=0.04):
    """Hazard-striped plate; the striped face looks along local +Z."""
    with m.at(pos, rot):
        m.box(base, (0, 0, 0), (w, h, depth))
        m.stripes(dark, (0, 0, depth / 2 + 0.006), w, h, n)


def joint(m, mat, hub, pos, r, w, seg=14):
    """Hinge drum around the X axis with hub caps."""
    m.cyl(mat, pos, r, w, rot=(0, 0, 90), seg=seg, bevel=r * 0.15)
    for s in (-1, 1):
        m.cyl(hub, add(pos, (s * w / 2, 0, 0)), r * 0.55, r * 0.2, rot=(0, 0, 90), seg=seg - 4, bevel=r * 0.05)


def hose(m, mat, a, c, b, r=0.07, seg=6, n=7):
    m.tube(mat, bez(a, c, b, n), r, seg=seg, cap='flat')


# ====================================================================== Foreman

def foreman():
    m = Model('foreman', scale=0.9)
    OR = paint('#E8701A')
    OR_D = paint('#B04E14')
    GM = steel('#4A4F57', metal=0.5)
    GM_D = steel('#30343A', metal=0.4)
    GM_L = steel('#8C939C', rough=0.3, metal=0.75)
    CHROME = M('#C4CAD2', 0.2, 0.9, tex=METAL)
    YEL = paint('#F0B820', wear=0.3)
    BLK = M('#1E1F22', 0.6, tex=METAL)
    RUB = M('#26272A', 0.8, tex=LEATHER)
    RU = M('#7A4630', 0.85, 0.2, tex=RUST, noise=0.2, grime=0.5)
    HOT = M('#FF7A1E', 0.3, emit=1.0)
    RED = M('#FF3020', 0.3, emit=1.0)
    LAMP = M('#FFE8B0', 0.3, emit=1.0)

    hip = 2.1
    # ---------------------------------------------------------------- legs
    for s, b in ((-1, 4), (1, 5)):
        x = 1.3
        m.bone(b, (s * x, hip, 0))
        with m.mirror(s):
            joint(m, GM_D, OR_D, (x, hip, 0), 0.5, 0.9)
            knee = (x + 0.1, 1.35, -0.45)
            ank = (x + 0.1, 0.62, 0.0)
            m.beam(GM, (x, hip, 0), knee, 0.7, 0.75, 0.08)
            joint(m, GM_D, OR, knee, 0.42, 1.05)
            # knee guard
            with m.at(add(knee, (0, 0.08, -0.42)), (-15, 0, 0)):
                m.prism(OR, (0, 0, 0), [(-0.5, 0.35), (0.5, 0.35), (0.58, -0.1), (0.3, -0.45), (-0.3, -0.45), (-0.58, -0.1)], 0.22, bevel=0.06)
                hazard(m, YEL, BLK, (0, 0.05, -0.115), 0.7, 0.22, 4)
            # shin
            m.hull(GM, [octo(0.45, 0.5, -0.5, 0.5, 0.15, x + 0.1), octo(0.8, 0.5, -0.55, 0.5, 0.15, x + 0.1),
                        octo(1.35, 0.42, -0.8, -0.05, 0.12, x + 0.1)])
            m.box(OR, (x + 0.58, 0.95, -0.15), (0.14, 0.75, 0.8), 0.05, rot=(-25, 0, 0))
            m.piston(GM_L, CHROME, (x + 0.1, 2.0, 0.35), (x + 0.1, 0.45, 0.5), 0.14)
            m.piston(GM_L, CHROME, (x + 0.35, 2.0, 0.25), (x + 0.4, 0.45, 0.4), 0.09, seg=6)
            # foot
            fx = x + 0.1
            m.hull(GM_D, [octo(0.0, 0.72, -1.05, 0.85, 0.2, fx), octo(0.22, 0.72, -1.05, 0.85, 0.2, fx),
                          octo(0.5, 0.52, -0.6, 0.6, 0.18, fx)])
            for k in (-1, 0, 1):
                m.box(OR if k == 0 else GM, (fx + k * 0.46, 0.2, -1.15), (0.4, 0.36, 0.6), 0.06, taper=(0.85, 0.6), shift=(0, 0.1))
            m.box(GM, (fx, 0.18, 1.0), (0.7, 0.32, 0.45), 0.06, taper=(0.8, 0.6))
            m.box(OR_D, (fx, 0.42, -0.72), (0.9, 0.12, 0.5), 0.04, rot=(-35, 0, 0))

    # ---------------------------------------------------------------- torso
    m.bone(0, (0, hip, 0))
    # pelvis
    m.hull(GM_D, [octo(1.65, 0.7, -0.6, 0.6, 0.2), octo(2.0, 1.0, -0.85, 0.85, 0.25), octo(2.55, 1.05, -0.9, 0.9, 0.25)])
    m.cyl(GM, (0, hip, 0), 0.36, 2.2, rot=(0, 0, 90), seg=12)
    m.prism(OR_D, (0, 2.05, -0.92), [(-0.6, 0.4), (0.6, 0.4), (0.4, -0.45), (-0.4, -0.45)], 0.2, bevel=0.05)
    hazard(m, YEL, BLK, (0, 2.2, -1.03), 0.8, 0.24, 4)
    # waist slew ring
    m.cyl(GM_L, (0, 2.65, 0), 0.95, 0.25, seg=18, bevel=0.05)
    m.cyl(RUB, (0, 2.85, 0), 0.8, 0.25, seg=16)
    for s in (-1, 1):
        m.piston(GM_L, CHROME, (s * 0.7, 2.2, -0.6), (s * 0.95, 3.0, -1.0), 0.12)
        m.piston(GM_L, CHROME, (s * 0.7, 2.2, 0.6), (s * 1.0, 3.2, 0.9), 0.12)

    # main hull: broad, hunched forward, with a high back
    m.hull(GM, [octo(2.9, 1.25, -0.9, 1.0, 0.3), octo(3.4, 1.75, -1.15, 1.45, 0.4),
                octo(4.7, 1.85, -1.0, 1.6, 0.45), octo(5.4, 1.55, -0.5, 1.5, 0.45), octo(5.75, 1.1, 0.0, 1.25, 0.35)])
    # lower chest plate under the cab, with a furnace grille
    m.hull(OR, [octo(2.85, 1.1, -1.5, -0.6, 0.25), octo(3.1, 1.45, -1.8, -0.5, 0.3), octo(3.8, 1.5, -1.85, -0.5, 0.3)])
    m.box(GM_D, (0, 3.43, -1.83), (1.5, 0.56, 0.12), 0.03)
    m.box(HOT, (0, 3.43, -1.88), (1.3, 0.4, 0.05))
    for i in range(7):
        m.box(GM_D, (-0.6 + i * 0.2, 3.43, -1.92), (0.08, 0.46, 0.06))
    for s in (-1, 1):
        hazard(m, YEL, BLK, (s * 0.98, 3.43, -1.84), 0.3, 0.56, 2)
    # shoulder yoke armour flanking the cab
    for s in (-1, 1):
        with m.mirror(s):
            m.hull(OR, [octo(3.5, 0.42, -1.35, 1.2, 0.15, 1.6), octo(3.9, 0.5, -1.6, 1.5, 0.2, 1.62),
                        octo(4.9, 0.5, -1.45, 1.55, 0.2, 1.62), octo(5.45, 0.4, -0.8, 1.3, 0.18, 1.5)])
            # floodlight on the cheek
            m.cyl(GM_D, (1.62, 4.45, -1.55), 0.3, 0.3, rot=(90, 0, 0), seg=12, bevel=0.05)
            m.cyl(LAMP, (1.62, 4.45, -1.71), 0.22, 0.04, rot=(90, 0, 0), seg=12)
            for k in (-0.1, 0.1):
                m.box(GM_D, (1.62 + k, 4.45, -1.75), (0.04, 0.5, 0.04))
            hazard(m, YEL, BLK, (1.62, 3.98, -1.6), 0.55, 0.2, 3)
            # top hatch and rivets
            m.box(OR_D, (1.5, 5.47, 0.3), (0.5, 0.1, 1.3), 0.04)
            m.rivets(GM_L, [(1.62 + dx, y, -1.53 + (y - 4.0) * 0.15) for dx in (-0.25, 0.25) for y in (4.82,)], 0.05)
            m.rivets(GM_L, [(1.3 + 0.4 * i, 5.46, -0.5) for i in range(2)], 0.05, (0, 1, 0))
            # side vents behind the arm
            m.box(GM_D, (2.12, 4.4, 1.05), (0.08, 0.8, 0.5))
            for i in range(4):
                m.box(GM_L, (2.16, 4.12 + i * 0.19, 1.05), (0.06, 0.06, 0.44))
    # hunched back armour
    m.hull(OR_D, [octo(4.6, 1.5, 0.9, 1.75, 0.3), octo(5.3, 1.45, -0.55, 1.75, 0.35), octo(5.85, 1.05, -0.05, 1.4, 0.3)])
    m.hull(OR, [octo(5.3, 1.2, -0.75, 0.2, 0.25), octo(5.95, 0.85, -0.2, 1.2, 0.25)])
    for i in range(4):
        m.box(GM_D, (0, 5.97, 0.25 + i * 0.2), (1.1, 0.06, 0.09))
    # rear engine and counterweight
    m.box(GM_D, (0, 3.9, 1.75), (2.6, 1.3, 0.7), 0.12)
    hazard(m, YEL, BLK, (0, 3.55, 2.11), 2.2, 0.3, 9, rot=(0, 0, 0))
    for s in (-1, 1):
        m.cyl(RU, (s * 0.7, 4.15, 2.1), 0.32, 0.12, rot=(90, 0, 0), seg=12)
        m.cyl(HOT, (s * 0.7, 4.15, 2.16), 0.2, 0.04, rot=(90, 0, 0), seg=10)
    # fuel drums on the back
    for s in (-1, 1):
        m.cyl(paint('#A8322A'), (s * 1.25, 5.0, 1.85), 0.38, 1.2, seg=12, bevel=0.08)
        for y in (4.7, 5.3):
            m.cyl(GM_D, (s * 1.25, y, 1.85), 0.41, 0.1, seg=12)
    # smokestacks, the tallest points of the silhouette
    for s, top in ((-1, 7.0), (1, 6.6)):
        x, z = s * 0.62, 0.95
        m.cyl(GM_D, (x, 5.9, z), 0.36, 0.4, r2=0.3, seg=12, bevel=0.05)
        m.lathe(RU, (x, 0, z), [(0.24, 6.0), (0.24, top - 0.35), (0.3, top - 0.2), (0.3, top), (0.22, top), (0.2, top - 0.3)],
                seg=12, mats=[RU, GM_D, GM_D, GM_D, BLK])
        m.cyl(HOT, (x, top - 0.15, z), 0.21, 0.04, seg=10)
        m.cyl(GM_L, (x, 6.25, z), 0.28, 0.3, seg=12, bevel=0.04)
        for i in range(6):
            a = i * math.pi / 3
            m.box(BLK, (x + math.cos(a) * 0.275, 6.25, z + math.sin(a) * 0.275), (0.04, 0.18, 0.1), rot=(0, -math.degrees(a), 0))
    # warning beacon on the hump
    m.cyl(GM_D, (0, 6.02, 0.2), 0.2, 0.15, seg=10)
    m.ball(HOT, (0, 6.1, 0.2), (0.17, 0.2, 0.17), seg=10, rings=6, cut=0)
    # cab socket
    m.box(GM_D, (0, 4.5, -0.95), (2.3, 1.7, 0.5), 0.1)

    # stump left behind when the drill arm breaks off
    m.cyl(GM_D, (-2.15, 4.3, 0), 0.62, 0.3, rot=(0, 0, 90), seg=14, bevel=0.05)
    m.cyl(GM, (-2.45, 4.3, 0), 0.45, 0.5, r2=0.4, rot=(0, 0, 90), seg=10)
    m.cyl(HOT, (-2.71, 4.3, 0), 0.3, 0.04, rot=(0, 0, 90), seg=10)
    rnd = random.Random(5)
    for i in range(7):
        a = i * 2 * math.pi / 7
        p = (-2.65, 4.3 + math.cos(a) * 0.38, math.sin(a) * 0.38)
        m.spike(RU if i % 2 else GM_L, p, add(p, (-rnd.uniform(0.2, 0.4), math.cos(a) * 0.12, math.sin(a) * 0.12)), 0.1, 4)
    for i, c in enumerate(('#C03020', '#D0A020', '#26272A')):
        hose(m, M(c, 0.7, tex=LEATHER), (-2.7, 4.25, -0.1 + i * 0.1), (-3.0, 4.2, -0.2 + i * 0.2), (-2.9 - i * 0.05, 3.75 + i * 0.12, -0.25 + i * 0.25), 0.04, 5, 5)
    m.cyl(GM_D, (2.15, 4.3, 0), 0.62, 0.3, rot=(0, 0, 90), seg=14, bevel=0.05)

    # ---------------------------------------------------------------- cab with operator
    m.bone(1, (0, 3.9, -1.1))
    with m.at((0, 3.8, -1.35)):
        # floor tub
        m.hull(OR, [octo(0.0, 0.85, -0.75, 0.5, 0.25), octo(0.25, 1.05, -1.0, 0.55, 0.3), octo(0.6, 1.05, -1.05, 0.55, 0.3)])
        m.hull(GM_D, [octo(0.58, 1.08, -1.08, 0.56, 0.3), octo(0.68, 1.08, -1.08, 0.56, 0.3)])
        hazard(m, YEL, BLK, (0, 0.42, -1.04), 1.4, 0.22, 6)
        # dark interior with a furnace glow behind the operator
        m.box(BLK, (0, 1.15, 0.42), (2.0, 1.1, 0.2))
        m.box(M('#FF5A1A', 0.5, emit=0.55), (0, 1.2, 0.31), (1.5, 0.75, 0.03))
        m.box(BLK, (0, 0.69, -0.2), (1.8, 0.03, 1.3))
        for s in (-1, 1):
            with m.mirror(s):
                m.side(OR_D, 0.98, [(0.55, 0.6), (0.55, 1.75), (0.1, 1.75), (-0.2, 0.95), (-0.75, 0.8), (-0.75, 0.6)], 0.14, bevel=0.03)
                # roll cage
                m.tube(GM_L, [(0.8, 0.65, -0.95), (0.86, 1.3, -0.85), (0.8, 1.72, -0.4), (0.85, 1.75, 0.4)], 0.07, seg=6, sub=2, cap='flat')
        m.rod(GM_L, (-0.82, 1.72, -0.4), (0.82, 1.72, -0.4), 0.07, seg=6)
        # short armoured brow, kept back so the operator shows from above
        m.hull(OR, [octo(1.72, 1.1, -0.5, 0.6, 0.25), octo(1.9, 1.0, -0.35, 0.55, 0.25)])
        for s in (-1, 1):
            m.box(GM_D, (s * 0.5, 1.98, -0.2), (0.36, 0.2, 0.2), 0.03)
            m.box(RED, (s * 0.5, 1.98, -0.31), (0.28, 0.12, 0.03))
        # console and levers
        m.box(GM, (0, 0.8, -0.75), (1.2, 0.25, 0.3), 0.04, taper=(1, 0.6))
        for i in range(4):
            m.box(RED if i % 2 else HOT, (-0.36 + i * 0.24, 0.93, -0.75), (0.12, 0.03, 0.1))
        for s in (-1, 1):
            m.rod(GM_L, (s * 0.35, 0.7, -0.5), (s * 0.38, 1.0, -0.55), 0.03, seg=5)
            m.ball(RED.but(emit=0.3), (s * 0.38, 1.02, -0.55), 0.06, seg=6, rings=4)
        # seat
        m.box(M('#5A3A30', 0.8, tex=LEATHER), (0, 1.15, 0.2), (0.95, 1.0, 0.15), 0.05)
        m.box(RUB, (0, 0.75, -0.05), (0.8, 0.15, 0.6))
        # infected operator
        skin = M('#C9A08A', 0.7, tex=SKIN, noise=0.12)
        shirt = M('#C8322A', 0.85, tex=FABRIC, noise=0.1)
        with m.at((0, 0.62, -0.05), scale=1.25):
            m.body(shirt, [(0, 0.24, 0.16), (0.25, 0.27, 0.18, -0.03), (0.42, 0.3, 0.17, -0.08), (0.5, 0.14, 0.12, -0.1)], seg=10)
            m.box(YEL, (0, 0.28, -0.215), (0.4, 0.06, 0.03))
            m.tube(skin, [(0, 0.45, -0.1), (0, 0.6, -0.16)], 0.09, seg=6, cap=None)
            with m.at((0.02, 0.7, -0.2), (12, 0, 12)):
                m.ball(skin, (0, 0, 0), (0.19, 0.21, 0.2), seg=12, rings=8)
                m.ball(skin, (0, -0.15, -0.06), (0.13, 0.09, 0.13), seg=8, rings=6)
                m.box(M('#2A0E0C', 0.9), (0, -0.12, -0.185), (0.14, 0.07, 0.04))
                for s in (-1, 1):
                    m.ball(M('#2A1A18', 0.9), (s * 0.08, 0.01, -0.165), 0.055, seg=6, rings=4)
                    m.ball(M('#FFE040', 0.3, emit=1.0), (s * 0.08, 0.01, -0.205), 0.032, seg=6, rings=4)
                m.lathe(YEL, (0, 0.07, 0), [(0.27, 0), (0.27, 0.03), (0.21, 0.04), (0.2, 0.13), (0.13, 0.22), (0, 0.25)], seg=12, smooth=60)
            for s in (-1, 1):
                m.tube(shirt, [(s * 0.27, 0.4, -0.08), (s * 0.36, 0.25, -0.2), (s * 0.3, 0.3, -0.38)], [0.09, 0.08, 0.06], seg=6,
                       mats=[shirt, skin])
                m.ball(skin, (s * 0.3, 0.31, -0.4), 0.07, seg=6, rings=4)

    # ---------------------------------------------------------------- drill arm (-X)
    S = (-2.1, 4.3, 0.0)
    m.bone(3, S)
    sh = (-2.75, 4.3, 0.0)
    m.cyl(GM, (-2.5, 4.3, 0), 0.6, 0.8, rot=(0, 0, 90), seg=14)
    m.ball(GM_D, sh, 0.72, seg=14, rings=10)
    # heavy pauldron
    with m.at((-2.8, 4.55, 0), (0, 0, 18)):
        m.hull(OR, [octo(-0.35, 0.75, -1.0, 1.0, 0.3), octo(0.25, 0.8, -1.05, 1.05, 0.3), octo(0.7, 0.5, -0.7, 0.7, 0.25)])
        hazard(m, YEL, BLK, (0, -0.05, -1.04), 0.95, 0.4, 4)
        m.box(GM_D, (0, 0.72, 0), (0.5, 0.12, 1.0), 0.04)
        for k in (-1, 1):
            m.spike(GM_L, (-0.1, 0.7, k * 0.3), (-0.25, 1.25, k * 0.35), 0.16, 6)
    E = (-2.95, 3.25, -0.55)
    m.beam(GM, sh, E, 0.75, 0.8, 0.1)
    m.piston(GM_L, CHROME, (-3.0, 4.3, 0.6), (-3.05, 3.2, 0.05), 0.15)
    m.piston(GM_L, CHROME, (-2.9, 4.4, -0.7), (-2.95, 3.5, -1.05), 0.13)
    joint(m, GM_D, YEL, E, 0.55, 1.25)
    # drill, built along local +Y
    tip = DRILL_TIP
    base = (-2.95, 3.05, -0.8)
    L = float(np.linalg.norm(np.subtract(tip, base)))
    with m.along(base, tip):
        # motor housing
        m.lathe(OR, (0, 0, 0), [(0.5, -0.5), (0.85, -0.3), (0.95, 0.0), (0.95, 0.75), (0.85, 0.9)], seg=16, smooth=40, weight=1.5)
        m.lathe(YEL, (0, 0, 0), [(0.97, 0.2), (0.97, 0.55)], seg=16, cap=False)
        for i in range(10):
            with m.at(rot=(0, i * 36, 0)):
                m.box(BLK, (0.975, 0.375, 0), (0.03, 0.36, 0.16), rot=(35, 0, 0))
        for i in range(4):
            with m.at(rot=(0, i * 90 + 45, 0)):
                m.box(GM_D, (0.95, 0.3, 0), (0.22, 1.0, 0.3), 0.05)
                m.box(HOT, (1.065, 0.4, 0), (0.03, 0.4, 0.12))
        m.lathe(GM_D, (0, 0, 0), [(0.85, 0.88), (1.05, 0.95), (1.05, 1.15), (0.9, 1.22)], seg=16, smooth=40)
        m.torus(HOT, (0, 1.22, 0), 0.9, 0.05, seg=16, sides=4)
        # conical bit with helical flutes
        y0 = 1.2
        BL = L - y0
        R0 = 0.88

        def rad(t):
            return R0 * (1 - t) ** 0.85 + 0.02
        prof = [(rad(t), y0 + BL * t) for t in np.linspace(0, 0.97, 9)] + [(0, L)]
        BIT = steel('#9AA0A8', rough=0.32, metal=0.7, noise=0.1)
        mk = m.mark()
        m.lathe(BIT, (0, 0, 0), prof, seg=16, smooth=60)
        FL = steel('#C8CCD2', rough=0.28, metal=0.7, wear=0)
        for f in range(3):
            rings = []
            for t in np.linspace(0, 0.93, 22):
                a = f * 2 * math.pi / 3 + t * 2 * math.pi * 1.6
                r = rad(t)
                y = y0 + BL * t
                hgt = 0.3 * (1 - t) + 0.04
                wdt = 0.2 * (1 - t) + 0.04
                d = np.array([math.cos(a), 0, math.sin(a)])
                c = np.array([0, y, 0])
                rings.append([c + d * r * 0.9 - [0, wdt, 0], c + d * (r + hgt) - [0, wdt * 0.5, 0],
                              c + d * (r + hgt * 0.9) - [0, wdt * 0.2, 0], c + d * r * 0.9 + [0, wdt, 0]])
            m.hull(FL, rings, smooth=50)
            # cutter teeth
            for t in np.linspace(0.05, 0.6, 6):
                a = f * 2 * math.pi / 3 + t * 2 * math.pi * 1.6
                r = rad(t) + 0.3 * (1 - t)
                d = np.array([math.cos(a), 0, math.sin(a)])
                p = d * r + [0, y0 + BL * t - 0.08, 0]
                m.spike(GM_D, p - d * 0.08, p + d * 0.16 + [0, 0.1, 0], 0.09 * (1.2 - t), 4)
    # heat glow toward the tip
    tp = np.array(tip)
    m.paint(lambda V, N, C: C + (np.array(hexc('#C8642A')) - C) * (sstep(0.9, 0.2, np.linalg.norm(V - tp, axis=1)) * 0.6)[:, None], mk)
    with m.along(base, tip):
        m.lathe(HOT, (0, 0, 0), [(0.2, L - 0.42), (0.12, L - 0.2), (0, L + 0.01)], seg=10, smooth=60)
    hose(m, RUB, (-2.6, 4.9, 0.6), (-3.6, 4.6, 1.3), (-3.3, 3.3, -0.3), 0.1)
    hose(m, RUB, (-2.4, 4.8, 0.7), (-3.0, 4.3, 1.5), (-2.8, 3.3, -0.2), 0.08)

    # ---------------------------------------------------------------- claw arm (+X)
    S = (2.1, 4.3, 0.0)
    m.bone(2, S)
    sh = (2.7, 4.3, 0.0)
    m.cyl(GM, (2.4, 4.3, 0), 0.5, 0.7, rot=(0, 0, 90), seg=14)
    m.ball(GM_D, sh, 0.62, seg=14, rings=10)
    with m.at((2.75, 4.6, 0), (0, 0, -20)):
        m.hull(OR, [octo(-0.2, 0.62, -0.85, 0.85, 0.25), octo(0.2, 0.66, -0.9, 0.9, 0.25), octo(0.55, 0.4, -0.55, 0.55, 0.2)])
        hazard(m, YEL, BLK, (0, 0.0, -0.89), 0.75, 0.3, 3)
    E = (3.0, 3.1, -0.3)
    W = (3.0, 2.2, -1.5)
    for dx in (-0.25, 0.25):
        m.beam(GM, add(sh, (dx, 0, 0)), add(E, (dx, 0, 0)), 0.22, 0.6, 0.05)
    m.piston(GM_L, CHROME, add(sh, (0, 0, -0.5)), add(E, (0, 0.1, -0.45)), 0.14)
    joint(m, GM_D, OR, E, 0.45, 1.0)
    L = float(np.linalg.norm(np.subtract(W, E)))
    with m.along(E, W):
        m.hull(OR, [octo(0.1, 0.36, -0.36, 0.36, 0.12), octo(0.5, 0.5, -0.5, 0.5, 0.18), octo(L - 0.1, 0.55, -0.55, 0.55, 0.2)])
        m.hull(GM_D, [octo(L - 0.15, 0.6, -0.6, 0.6, 0.2), octo(L + 0.15, 0.6, -0.6, 0.6, 0.2), octo(L + 0.35, 0.4, -0.4, 0.4, 0.15)])
        m.box(GM_D, (0.53, L * 0.6, 0), (0.08, 0.7, 0.4))
        for i in range(3):
            m.box(HOT, (0.575, L * 0.6 - 0.22 + i * 0.22, 0), (0.03, 0.1, 0.28))
        m.cyl(HOT, (0, L + 0.36, 0), 0.22, 0.06, seg=10)
        # three-fingered grapple
        for i in range(3):
            with m.at((0, L + 0.2, 0), (0, i * 120 + 30, 0)):
                m.cyl(GM_L, (0.5, 0.05, 0), 0.22, 0.66, rot=(90, 0, 0), seg=8)
                m.prism(GM, (0, 0, 0), [(0.4, -0.1), (0.75, -0.05), (1.15, 0.6), (1.1, 1.3), (0.55, 1.85), (0.75, 1.25), (0.72, 0.75), (0.4, 0.3)],
                        0.5, bevel=0.05)
                m.prism(OR, (0, 0, 0), [(0.72, 0.0), (1.2, 0.6), (1.16, 1.2), (0.98, 1.15), (0.98, 0.68), (0.62, 0.2)], 0.58, bevel=0.04)
                m.piston(GM_L, CHROME, (0.4, -0.6, 0), (0.9, 0.4, 0), 0.1, seg=6)
    hose(m, RUB, (2.6, 4.7, 0.6), (3.5, 4.2, 1.2), (3.1, 3.1, 0.1), 0.09)

    m.grime(1.6, '#4A3A2C', 0.55)
    m.blotch('#6E4030', 0.45, 1.6, 0.6, mats=[OR, OR_D])
    return m


DRILL_TIP = (-2.95, 0.75, -3.3)

# ====================================================================== Wrecker

def cast(s, O, D, maxd=8.0):
    """March many rays onto a sculpt surface."""
    O, D = np.asarray(O, float), unit(np.asarray(D, float))
    t = np.zeros(len(O))
    for _ in range(120):
        d = s.dist(O + D * t[:, None])
        t = np.minimum(t + np.clip(d * 0.8, 0, s.res * 2.5), maxd)
    return O + D * t[:, None]


def scar(m, s, mat, stitch, pts, w=0.07, n=10):
    """Raised stitched scar lying on a sculpt."""
    P = s.project(spline(pts, max(2, n // (len(pts) - 1))), 0.0, 6)
    N = s.grad(P)
    T = unit(np.gradient(P, axis=0))
    S = unit(np.cross(T, N))
    k = np.sin(np.linspace(0.15, math.pi - 0.15, len(P)))[:, None] ** 0.6
    G = np.stack([P - S * w * k - N * 0.01, P + N * w * 0.6 * k, P + S * w * k - N * 0.01], 1)
    m.shell(mat, G, 0, out=np.repeat(N, 3, 0))
    for i in range(1, len(P) - 1, 2):
        a, b = P[i] - S[i] * w * 1.8, P[i] + S[i] * w * 1.8
        m.strap(stitch, [a - N[i] * 0.02, P[i] + N[i] * w * 0.75, b - N[i] * 0.02], w * 0.5, w * 0.4, ref=N[i])


def truss(m, mat, a, b, w0, w1, n=4, chord=0.16, lace=0.09):
    """Tapered four-chord lattice boom."""
    L = float(np.linalg.norm(np.subtract(b, a)))
    C = [(-1, -1), (1, -1), (1, 1), (-1, 1)]

    def P(i, t):
        w = w0 + (w1 - w0) * t
        return (C[i % 4][0] * w, L * t, C[i % 4][1] * w)
    with m.along(a, b):
        for i in range(4):
            m.beam(mat, P(i, 0), P(i, 1), chord)
            for k in range(n):
                t0, t1 = k / n, (k + 1) / n
                j = (i + k) % 2
                m.beam(mat, P(i + j, t0), P(i + 1 - j, t1), lace)
                m.beam(mat, P(i, t1), P(i + 1, t1), lace)


def wrecker():
    m = Model('wrecker', scale=0.9)
    rnd = random.Random(21)
    skin = M('#A9B48C', 0.6, tex=SKIN, noise=0.1, grime=0.9)
    scar_m = M('#B86A68', 0.6, tex=SKIN)
    stitch = M('#2A2422', 0.8)
    vest = M('#7A3FB0', 0.8, tex=FABRIC, noise=0.1, grime=0.5)
    vest_d = vest.dark(0.65)
    refl = M('#F0E6B0', 0.3, 0.3, tex=FABRIC)
    jeans = M('#3A3F52', 0.9, tex=FABRIC, noise=0.12, grime=0.5)
    hat = paint('#F5BC1E', rough=0.35, metal=0.1, wear=0.4)
    yel = paint('#D9A21B', metal=0.35)
    yel_d = paint('#A87A14', metal=0.35)
    iron = steel('#4A4E55', metal=0.6)
    iron_d = steel('#34373C', metal=0.55)
    iron_l = steel('#8C939C', rough=0.3, metal=0.75)
    chrome = M('#C4CAD2', 0.2, 0.9, tex=METAL)
    rust = M('#7A4630', 0.85, 0.2, tex=RUST, noise=0.2, grime=0.5)
    chainm = steel('#6A6C70', metal=0.7, tex=RUST, wear=0)
    blk = M('#1E1F22', 0.6, tex=METAL)
    rub = M('#26272A', 0.8, tex=LEATHER)
    boot = M('#3B3029', 0.7, tex=LEATHER, noise=0.12, grime=0.5)
    leather = M('#4A3424', 0.75, tex=LEATHER, noise=0.1, grime=0.4)
    glove = M('#7A5A3A', 0.8, tex=LEATHER, noise=0.12, grime=0.8)
    glove_d = glove.dark(0.75)
    glow = M('#FFB020', 0.3, emit=1.0)
    hip = 2.3

    # ---------------------------------------------------------------- legs
    for s, b in ((-1, 4), (1, 5)):
        m.bone(b, (s * 0.85, hip, 0))
        with m.mirror(s):
            x = 0.85
            H, K, A = (x, hip, 0), (x * 1.12, 1.35, -0.18), (x * 1.17, 0.55, 0.0)
            L = Sculpt(0.07, 0.18)
            L.limb(H, K, 0.68, 0.55)
            L.muscle((x + 0.05, 2.5, -0.25), (K[0] + 0.05, 1.4, -0.4), 0.5, 0.45, k=0.15)
            L.muscle((x + 0.4, 2.4, 0.0), (K[0] + 0.35, 1.4, -0.15), 0.4, 0.35, ref=(1, 0, 0), k=0.15)
            L.ball(add(K, (0, 0, -0.35)), (0.32, 0.32, 0.28), k=0.12)
            L.limb(K, A, 0.53, 0.48)
            L.muscle(add(K, (0, -0.05, 0.25)), add(A, (0, 0.1, 0.3)), 0.45, 0.4, k=0.15)
            mk = m.mark()
            m.sculpt(jeans, L, 900)
            m.blotch('#55596A', 0.5, 1.5, 0.55, mk)
            # torn knee
            if s > 0:
                p = L.hit((K[0], K[1] + 0.05, -3), (0, 0, 1))
                V = [p + [0, 0, -0.04]]
                for i in range(12):
                    a = i * math.pi / 6
                    r = rnd.uniform(0.6, 1.1) if i % 2 else 1.0
                    V.append(L.hit(p + [math.cos(a) * 0.3 * r, math.sin(a) * 0.2 * r, -2], (0, 0, 1)) + [0, 0, -0.03])
                m.emit(V, [(0, 1 + i, 1 + (i + 1) % 12) for i in range(12)], skin, 180, closed=False, out=(0, 0, -1))
            else:
                # steel knee guard
                p = L.hit((K[0], K[1], -3), (0, 0, 1))
                m.soft(yel, p + [0, 0, 0.08], (0.7, 0.65, 0.32), 0.1, seg=2)
                m.rivets(iron_l, [p + [dx, dy, -0.08] for dx in (-0.22, 0.22) for dy in (-0.2, 0.2)], 0.05)
                m.torus(leather, add(K, (0, 0, 0.05)), 0.6, 0.07, seg=14, sides=4, flat=1.6)
            # frayed cuff
            m.tube(jeans.dark(0.85), [(A[0], 0.95, -0.06), (A[0], 0.62, 0.0)], [0.56, 0.6], seg=14, cap=None, jag=(1, 0.12, b))
            # work boot
            fx = A[0]
            m.tube(boot, [(fx, 0.8, 0.0), (fx, 0.35, 0.0)], [0.46, 0.5], seg=12, cap=None)
            m.tube(boot, [(fx, 0.36, 0.45), (fx, 0.4, 0.0), (fx, 0.33, -0.55), (fx, 0.3, -0.9)],
                   [(0.46, 0.3), (0.54, 0.36), (0.57, 0.28), (0.5, 0.24)], seg=12, cap='dome', sq=2.8)
            m.tube(iron, [(fx, 0.32, -0.7), (fx, 0.31, -0.95), (fx, 0.27, -1.12)], [(0.6, 0.3), (0.55, 0.27), (0.4, 0.2)], seg=12, cap='dome', sq=2.8)
            m.hull(rub, [octo(0.0, 0.6, -1.25, 0.65, 0.25, fx), octo(0.14, 0.6, -1.25, 0.65, 0.25, fx)])
            m.torus(leather, (fx, 0.62, -0.02), 0.5, 0.05, seg=12, sides=4, flat=1.8)
            m.box(yel, (fx + 0.52, 0.62, -0.02), (0.06, 0.2, 0.22))

    # ---------------------------------------------------------------- torso
    m.bone(0, (0, hip, 0))
    T = Sculpt(0.08, 0.35)
    T.ball((0, 2.5, 0), (1.45, 0.78, 1.0))
    T.ball((0, 3.5, -0.2), (1.6, 1.35, 1.2))
    T.ball((0, 4.55, 0.05), (2.0, 1.25, 1.3))
    T.ball((0, 5.25, 0.35), (1.45, 0.8, 1.0))
    T.ball((0.7, 2.45, 0.6), (0.7, 0.6, 0.5), mirror=True)
    # lats, traps
    T.muscle((1.7, 4.9, 0.3), (1.2, 3.4, 0.3), 0.6, 0.5, ref=(1, 0, 0), mirror=True)
    T.muscle((0.3, 5.9, 0.0), (1.9, 5.2, 0.05), 0.5, 0.45, ref=(0, 1, 0), k=0.25, mirror=True)
    T.limb((0, 5.2, -0.2), (0, 5.9, -0.6), 0.6, 0.5, k=0.2)
    # pecs and abs
    T.muscle((0.1, 4.75, -1.05), (1.65, 4.95, -0.75), 0.55, 0.42, k=0.12, mirror=True)
    for i in range(3):
        y = 4.05 - i * 0.42
        z = -1.3 - (0.08 if i == 1 else 0.0) + (0.1 if i == 2 else 0)
        T.ball((0.36, y, z), (0.34, 0.22, 0.22), k=0.1, mirror=True)
    T.muscle((1.2, 4.0, -0.75), (0.9, 3.0, -0.9), 0.35, 0.3, k=0.15, mirror=True)
    # spine groove and shoulder blades
    T.ball((0.9, 5.0, 1.15), (0.6, 0.6, 0.3), k=0.2, mirror=True)
    T.limb((0, 3.4, 1.2), (0, 5.4, 1.45), 0.12, k=0.15, sub=True)
    core = Sculpt(T.res, T.k)
    core.ops = list(T.ops)
    T.ball((1.85, 4.9, 0), 0.72, k=0.25)
    T.ball((-1.7, 4.9, 0), 0.7, k=0.25)
    mk = m.mark()
    m.sculpt(skin, T, 3800, fmat=lambda C: [jeans if c[1] < 2.85 else skin for c in C])
    m.blotch('#8A8F6A', 0.45, 1.4, 0.55, mk, [skin])
    m.blotch('#9C8A86', 0.35, 2.0, 0.62, mk, [skin])

    def ring(y, angs, off=0.0, cz=0.0):
        """Surface points around the torso; angle 0 is +X, 90 is the front (-Z)."""
        a = np.radians(angs)
        D = np.stack([np.cos(a), np.zeros_like(a), -np.sin(a)], 1)
        C = np.stack([np.zeros_like(a), np.broadcast_to(y, a.shape), np.full_like(a, cz)], 1)
        P = cast(core, C + D * 3.2, -D)
        return P + core.grad(P) * off

    def front(x, y, off=0.0, back=False):
        sg = 1 if back else -1
        p = core.hit((x, y, sg * 4), (0, 0, -sg))
        return p + core.grad(p[None])[0] * off

    # open hi-vis vest, torn at the hem
    for s in (-1, 1):
        na, nr = 14, 12
        G = []
        hem = np.array([rnd.uniform(-0.25, 0.1) if i % 2 else rnd.uniform(0.05, 0.25) for i in range(na)])
        for r in range(nr):
            v = r / (nr - 1)
            u = np.linspace(0, 1, na)
            a0 = 62 - 22 * sstep(0.4, 1.0, v)       # front edge opens toward the collar
            a1 = -90
            ang = a0 + (a1 - a0) * u
            ytop = 5.6 - 1.1 * np.exp(-((ang - 0) / 25) ** 2)
            y = (3.15 + hem) * (1 - v) + ytop * v
            G.append(ring(y, ang if s > 0 else 180 - ang, 0.12, 0.05))
        G = np.array(G)
        # relax the cloth so it bridges creases
        for _ in range(3):
            G[1:-1, 1:-1] = (G[1:-1, 1:-1] * 2 + G[:-2, 1:-1] + G[2:, 1:-1] + G[1:-1, :-2] + G[1:-1, 2:]) / 6
            F = G.reshape(-1, 3)
            d = core.dist(F)
            G = (F + core.grad(F) * np.maximum(0.12 - d, 0)[:, None]).reshape(G.shape)
        N = core.grad(G.reshape(-1, 3)).reshape(G.shape)
        m.shell(vest, G, 0.06, out=N, inner=vest_d)
        for r in (2, 6):
            mid = (G[r] + G[r + 1]) / 2
            m.shell(refl, np.array([G[r] * 0.8 + G[r + 1] * 0.2, mid, G[r] * 0.2 + G[r + 1] * 0.8]) + N[r] * 0.025, 0, out=N[r:r + 1].repeat(3, 0))
        # vertical reflective strip
        c = 2
        m.shell(refl, np.stack([G[3:, c] * 0.7 + G[3:, c + 1] * 0.3, G[3:, c] * 0.2 + G[3:, c + 1] * 0.8], 1) + N[3:, c:c + 2] * 0.025, 0, out=N[3:, c:c + 2])

    # belt, buckle, pouches
    ang = np.linspace(0, 360, 25)
    B = np.array([ring(2.72, ang, 0.1), ring(3.02, ang, 0.1)])
    m.shell(leather, B, 0.1, out=core.grad(B.reshape(-1, 3)), wrap=False)
    p = front(0, 2.87, 0.15)
    m.box(yel, p, (0.7, 0.5, 0.18), 0.06)
    m.box(iron_d, p + [0, 0, -0.09], (0.4, 0.24, 0.05))
    pouch = M('#6B4A2E', 0.8, tex=LEATHER, noise=0.1, grime=0.5)
    for a in (40, 140, 200, 330):
        p = ring(2.75, [a], 0.25)[0]
        with m.at(p, (0, a - 90, 0)):
            m.soft(pouch, (0, -0.1, 0), (0.5, 0.6, 0.3), 0.08, seg=1)
            m.box(leather, (0, 0.1, -0.04), (0.54, 0.25, 0.3), 0.04)
            m.box(yel, (0, 0.02, -0.2), (0.1, 0.1, 0.04))
    # hammer hanging at the hip
    p = ring(2.8, [165], 0.25)[0]
    m.rod(M('#8A6A48', 0.8, tex=WOOD), p + [0, 0.3, 0], p + [0, -0.8, 0.05], 0.06, seg=6)
    m.box(iron, p + [0, 0.35, 0], (0.18, 0.2, 0.5), 0.03)

    # scars
    scar(m, T, scar_m, stitch, [front(0.2, 5.15), front(0.6, 4.85), front(1.05, 4.5)], 0.07)
    scar(m, T, scar_m, stitch, [front(-0.75, 4.2), front(-0.4, 3.85), front(-0.3, 3.4)], 0.06)
    scar(m, T, scar_m, stitch, [front(0.3, 3.3), front(0.7, 3.6)], 0.05, 6)

    # chain slung across the chest
    # rays fan around a tilted axis through the chest
    ctr = np.array([0.0, 4.3, 0.0])
    up = unit([1.2, 1.3, 0])
    th = np.linspace(-math.pi * 0.95, math.pi * 0.95, 48)
    D = np.sin(th)[:, None] * np.array([0, 0, -1.]) + np.cos(th)[:, None] * up
    P = cast(core, ctr + D * 3.5, -D)
    P = P + core.grad(P) * 0.17
    P[1:-1] = (P[:-2] + P[1:-1] * 2 + P[2:]) / 4
    m.chain(chainm, P, link=0.46, r=0.07, seg=8, sides=3)
    # hanging loop of chain at the hip
    a, b = ring(2.85, [60], 0.14)[0], ring(2.85, [10], 0.14)[0]
    m.chain(chainm, sag(a, b, 0.7, 10), link=0.34, r=0.055)

    # shoulder socket left behind when the crane arm breaks off
    m.cyl(iron_d, (-2.0, 4.9, 0), 0.85, 0.35, rot=(0, 0, 90), seg=16, bevel=0.06)
    m.cyl(iron, (-2.3, 4.9, 0), 0.55, 0.5, r2=0.5, rot=(0, 0, 90), seg=12)
    m.cyl(glow, (-2.56, 4.9, 0), 0.32, 0.04, rot=(0, 0, 90), seg=10)
    m.rivets(iron_l, [(-2.18, 4.9 + math.cos(i * 0.785) * 0.72, math.sin(i * 0.785) * 0.72) for i in range(8)], 0.07, (-1, 0, 0))
    for i in range(6):
        a = i * math.pi / 3
        p = (-2.5, 4.9 + math.cos(a) * 0.45, math.sin(a) * 0.45)
        m.spike(rust if i % 2 else iron_l, p, add(p, (-rnd.uniform(0.2, 0.4), math.cos(a) * 0.12, math.sin(a) * 0.12)), 0.1, 4)
    # anchor straps bolted into the chest
    for dz in (-1, 1):
        P = [front(-1.75, 5.0, 0.16, dz > 0), front(-1.4, 4.9, 0.16, dz > 0), front(-1.05, 4.75, 0.14, dz > 0)]
        m.strap(iron, P, 0.3, 0.08, ref=(0, 0, dz), sub=2)
        m.rivets(iron_l, [q + [0, 0, dz * 0.04] for q in P], 0.07, (0, 0, dz))
    m.stain((-1.8, 4.9, 0), 1.0, '#8A5A50', 0.6, mk, [skin])

    # ---------------------------------------------------------------- head
    m.bone(1, (0, 5.6, -0.5))
    hc = np.array([0, 6.05, -0.75])
    Hd = Sculpt(0.045, 0.12)
    Hd.ball(hc, (0.68, 0.7, 0.7))
    Hd.box(hc + [0, -0.5, -0.28], (0.55, 0.27, 0.45), 0.2, k=0.15)          # jaw
    Hd.ball(hc + [0, -0.68, -0.62], (0.3, 0.18, 0.2), k=0.1)               # chin
    for s in (-1, 1):
        Hd.limb(hc + [s * 0.1, 0.16, -0.68], hc + [s * 0.5, 0.27, -0.52], 0.13, 0.12, k=0.08)   # brow
        Hd.ball(hc + [s * 0.42, -0.15, -0.5], (0.18, 0.14, 0.16), k=0.1)   # cheek
        Hd.ball(hc + [s * 0.7, -0.05, 0.05], (0.1, 0.2, 0.14), k=0.06)     # ear
    Hd.limb(hc + [0, 0.1, -0.7], hc + [0, -0.14, -0.86], 0.1, 0.15, k=0.08)  # nose
    for s in (-1, 1):
        Hd.ball(hc + [s * 0.27, 0.04, -0.7], (0.16, 0.12, 0.16), k=0.05, sub=True)
    Hd.box(hc + [0, -0.4, -0.75], (0.34, 0.1, 0.2), 0.06, k=0.04, sub=True)
    mk = m.mark()
    m.sculpt(skin, Hd, 1600)
    m.stain(hc + [0, -0.6, -0.5], 0.6, '#6E6A5A', 0.5, mk)
    mouth = M('#2A1210', 0.9)
    tooth = M('#E8DCC0', 0.5)
    with m.at(hc):
        m.box(mouth, (0, -0.4, -0.56), (0.7, 0.22, 0.1))
        for s in (-1, 1):
            m.ball(mouth, (s * 0.27, 0.04, -0.56), (0.17, 0.13, 0.08), seg=8, rings=5)
            m.ball(M('#FF4A1A', 0.3, emit=1.0), (s * 0.27, 0.04, -0.63), (0.11, 0.08, 0.07), seg=8, rings=5)
            m.tube(tooth, [(s * 0.27, -0.52, -0.68), (s * 0.29, -0.38, -0.74), (s * 0.28, -0.24, -0.76)], [0.07, 0.05, 0.015], seg=6, cap='flat', cap1='tip')
        for i in range(5):
            x = -0.18 + i * 0.09
            m.box(tooth, (x, -0.34 if i % 2 else -0.46, -0.68), (0.07, 0.09, 0.06))
        # hard hat
        with m.at((0, 0.32, 0), (6, 0, 0)):
            m.lathe(hat, (0, 0, 0), [(0.75, -0.02), (1.0, -0.05), (1.02, 0.02), (0.82, 0.08), (0.8, 0.35), (0.62, 0.65), (0.3, 0.8), (0, 0.84)],
                    seg=20, scale=(1, 1, 1.12), smooth=60)
            ridge = [(0, 0.1, -0.93), (0, 0.37, -0.9), (0, 0.67, -0.7), (0, 0.82, -0.34), (0, 0.85, 0), (0, 0.82, 0.34), (0, 0.67, 0.7), (0, 0.37, 0.9), (0, 0.1, 0.93)]
            m.strap(hat.dark(0.9), ridge, 0.2, 0.08, normals=[unit((0, p[1], p[2])) for p in ridge], sub=2)
            m.lathe(refl, (0, 0, 0), [(0.828, 0.14), (0.818, 0.26)], seg=20, scale=(1, 1, 1.12), cap=False)
            m.cyl(iron, (0, 0.4, -0.88), 0.2, 0.22, rot=(90, 0, 0), seg=12, bevel=0.03)
            m.cyl(M('#FFF2C0', 0.2, emit=1.0), (0, 0.4, -1.0), 0.15, 0.04, rot=(90, 0, 0), seg=12)
    scar(m, Hd, scar_m, stitch, [Hd.hit(hc + [x, y, -3], (0, 0, 1)) for x, y in ((0.55, 0.0), (0.5, -0.25), (0.42, -0.5))], 0.035, 6)

    # ---------------------------------------------------------------- flesh arm (+X)
    S, E, W = np.array([2.15, 4.9, 0]), np.array([2.75, 3.6, -0.3]), np.array([2.7, 2.6, -0.95])
    m.bone(2, S)
    A = Sculpt(0.06, 0.2)
    A.ball(S + [0.05, 0.05, 0], (0.85, 0.85, 0.88))
    for dz in (-0.45, 0, 0.45):     # deltoid heads
        A.muscle(S + [0.1, 0.7, dz], S + [0.75, -0.75, dz * 0.4 - 0.1], 0.38, 0.4, ref=(1, 0, 0), k=0.12)
    A.limb(S, E, 0.62, 0.52)
    A.muscle(S + [0.2, -0.5, -0.45], E + [0, 0.05, -0.35], 0.45, 0.45, k=0.12)      # biceps
    A.muscle(S + [0.3, -0.3, 0.45], E + [0.05, 0.0, 0.35], 0.45, 0.42, k=0.12)      # triceps
    A.ball(E + [0, -0.1, 0.3], 0.32, k=0.12)
    A.limb(E, W, 0.55, 0.5)
    A.muscle(E + [0.2, 0.2, -0.2], W + [0.2, 0.1, -0.1], 0.48, 0.45, ref=(1, 0, 0), k=0.12)
    A.muscle(E + [-0.25, 0.0, 0.1], W + [-0.15, 0.1, 0.0], 0.45, 0.42, ref=(1, 0, 0), k=0.12)
    mk = m.mark()
    m.sculpt(skin, A, 2000)
    m.blotch('#8A8F6A', 0.45, 1.4, 0.55, mk)
    scar(m, A, scar_m, stitch, [A.hit(S + [x, y, -3], (0, 0, 1)) for x, y in ((-0.1, 0.45), (0.25, 0.1), (0.45, -0.35))], 0.06, 8)
    scar(m, A, scar_m, stitch, [A.hit(E + [3, y, z], (-1, 0, 0)) for y, z in ((0.9, -0.2), (0.5, 0.0), (0.15, 0.05))], 0.05, 6)
    # chain wrapped around the forearm
    d = unit(W - E)
    u = unit(np.cross(d, [1, 0, 0])); v = np.cross(d, u)
    ts = np.linspace(0, 1, 30)
    ang = ts * 2 * math.pi * 1.25
    D = np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * v
    C = E + (W - E) * (0.25 + 0.55 * ts)[:, None]
    P = cast(A, C + D * 1.6, -D)
    m.chain(chainm, P + A.grad(P) * 0.07, link=0.38, r=0.065, seg=6, sides=3)
    # shackle
    with m.along(E + (W - E) * 0.92, W + d):
        m.lathe(iron, (0, 0, 0), [(0.55, -0.2), (0.68, -0.18), (0.7, 0.18), (0.55, 0.2)], seg=14, smooth=40)
        for i in range(6):
            with m.at(rot=(0, i * 60, 0)):
                m.spike(iron_l, (0.65, 0, 0), (0.85, 0, 0), 0.1, 5)
    m.chain(chainm, [W + [0.4, 0.1, 0.45], W + [0.5, -0.5, 0.6], W + [0.5, -1.1, 0.65]], link=0.3, r=0.05)
    # gloved fist
    F = Sculpt(0.05, 0.08)
    fc = W + d * 0.5
    Y = unit(np.array([-0.8, 0, 0]) + unit(np.cross([1., 0, 0], d)) * 0.6)   # palm side
    Y = unit(Y - d * (Y @ d))
    X = np.cross(d, Y)
    if X[2] < 0:
        X = -X                                                              # thumb (-X) forward
    F.limb(W, fc, 0.5, 0.55, k=0.1)
    F.ball(fc, (0.62, 0.55, 0.58), k=0.12)
    F.limb(fc + d * 0.3 - X * 0.42 - Y * 0.1, fc + d * 0.3 + X * 0.42 - Y * 0.1, 0.38, k=0.1)
    for i in range(4):
        o = X * (-0.45 + i * 0.3)
        k0 = fc + o + d * 0.45 - Y * 0.3
        k1 = fc + o + d * 0.62 + Y * 0.15
        k2 = fc + o + d * 0.35 + Y * 0.48
        F.limb(k0, k1, 0.17, 0.17, k=0.03)
        F.limb(k1, k2, 0.17, 0.15, k=0.03)
    F.limb(fc - X * 0.5 + Y * 0.2, fc - X * 0.5 + d * 0.2 + Y * 0.55, 0.2, 0.18, k=0.06)
    F.limb(fc - X * 0.5 + d * 0.2 + Y * 0.55, fc - X * 0.1 + d * 0.25 + Y * 0.65, 0.18, 0.15, k=0.04)
    mk = m.mark()
    m.sculpt(glove, F, 1400, fmat=lambda C: [glove_d if ((q - fc) @ d) > 0.38 else glove for q in C])
    with m.along(fc + d * 0.62 - Y * 0.05, fc + d * 1.6 - Y * 0.05):
        m.box(iron, (0, 0.12, 0), (1.25, 0.14, 0.3), 0.04)
        for i in range(4):
            m.spike(iron_l, (-0.45 + i * 0.3, 0.15, 0), (-0.45 + i * 0.3, 0.42, 0), 0.09, 4)

    # ---------------------------------------------------------------- crane arm (-X)
    S = (-2.15, 4.9, 0)
    m.bone(3, S)
    m.ball(iron_d, S, 0.88, seg=16, rings=10)
    m.cyl(iron, (-2.1, 4.9, 0), 0.95, 0.3, rot=(0, 0, 90), seg=16, bevel=0.06)
    m.cyl(iron, (-2.75, 4.9, 0), 0.62, 0.7, rot=(0, 0, 90), seg=16, bevel=0.08)
    # armoured shoulder housing
    with m.at((-2.5, 5.5, 0), (0, 0, 15)):
        m.hull(yel, [octo(-0.35, 0.8, -0.9, 0.9, 0.25), octo(0.15, 0.82, -0.92, 0.92, 0.25), octo(0.4, 0.6, -0.7, 0.7, 0.2)])
        hazard(m, yel, blk, (0, -0.1, -0.925), 1.1, 0.4, 5)
        hazard(m, yel, blk, (0, -0.1, 0.925), 1.1, 0.4, 5, rot=(0, 0, 0))
        hazard(m, yel, blk, (-0.825, -0.1, 0), 1.3, 0.4, 5, rot=(0, -90, 0))
        m.box(iron_d, (0, 0.45, 0.1), (0.7, 0.14, 0.9), 0.04)
        m.cyl(iron_d, (0.1, 0.58, -0.3), 0.18, 0.14, seg=10)
        m.lathe(glow, (0.1, 0.64, -0.3), [(0.14, 0), (0.13, 0.15), (0, 0.24)], seg=10, smooth=70)
        # exhaust stack
        m.rod(iron_d, (-0.2, 0.4, 0.4), (-0.2, 1.1, 0.45), 0.11, seg=8)
        m.rod(iron, (-0.2, 1.05, 0.45), (-0.2, 1.15, 0.46), 0.14, seg=8)
        m.rivets(iron_l, [(x, 0.41, z) for x in (-0.45, 0.45) for z in (-0.5, 0.5)], 0.06, (0, 1, 0))
    # winch drum on the back
    m.cyl(iron, (-2.6, 5.0, 1.05), 0.32, 0.8, rot=(0, 0, 90), seg=12)
    for dx in (-0.42, 0.42):
        m.cyl(yel_d, (-2.6 + dx, 5.0, 1.05), 0.45, 0.08, rot=(0, 0, 90), seg=12)
    for i in range(5):
        m.torus(chainm, (-2.88 + i * 0.14, 5.0, 1.05), 0.33, 0.06, rot=(0, 0, 90), seg=10, sides=3)

    E = (-2.9, 3.75, -0.4)
    H = (-2.9, 2.75, -1.6)
    truss(m, yel, (-2.75, 4.9, 0), E, 0.36, 0.3, 3)
    m.piston(iron, chrome, (-2.8, 5.0, -0.75), (-2.9, 3.95, -0.95), 0.14)
    m.piston(iron, chrome, (-2.8, 4.9, 0.7), (-2.9, 3.8, 0.15), 0.13)
    joint(m, iron, yel_d, E, 0.52, 1.1, 16)
    m.cyl(iron_d, add(E, (0, 0.05, -0.5)), 0.26, 0.2, rot=(90, 0, 0), seg=12, bevel=0.03)
    m.cyl(glow, add(E, (0, 0.05, -0.61)), 0.19, 0.05, rot=(90, 0, 0), seg=12)
    # telescoping boom
    L = float(np.linalg.norm(np.subtract(H, E)))
    with m.along(E, H):
        m.hull(yel, [octo(0.0, 0.4, -0.42, 0.42, 0.1), octo(L * 0.65, 0.34, -0.36, 0.36, 0.1)])
        m.hull(yel_d, [octo(L * 0.6, 0.26, -0.28, 0.28, 0.08), octo(L, 0.24, -0.26, 0.26, 0.08)])
        m.hull(iron_d, [octo(L * 0.6, 0.38, -0.4, 0.4, 0.1), octo(L * 0.68, 0.38, -0.4, 0.4, 0.1)])
        for sx, ry in ((1, 90), (-1, -90)):
            hazard(m, yel, blk, (sx * 0.375, L * 0.4, 0), 0.5, 0.45, 3, rot=(0, ry, 90))
        m.piston(iron, chrome, (0, 0.1, 0.52), (0, L * 0.9, 0.36), 0.12)
        m.box(iron_d, (0, L * 0.9, 0.3), (0.3, 0.2, 0.2))
    # sheave head
    for dx in (-0.3, 0.3):
        m.side(yel, H[0] + dx, [(H[2] + 0.4, H[1] + 0.4), (H[2] - 0.2, H[1] + 0.45), (H[2] - 0.45, H[1]), (H[2] - 0.2, H[1] - 0.4), (H[2] + 0.3, H[1] - 0.3)], 0.1, bevel=0.03)
    m.cyl(iron_d, H, 0.36, 0.4, rot=(0, 0, 90), seg=14)
    m.cyl(iron_l, H, 0.12, 0.8, rot=(0, 0, 90), seg=8)
    hose(m, rub, (-2.7, 5.2, 1.3), (-3.3, 4.6, 1.2), (-2.9, 3.9, 0.1), 0.06)
    hose(m, rub, (-2.4, 5.3, 0.8), (-2.2, 4.4, 1.0), (-2.6, 3.8, 0.0), 0.08)
    hose(m, rub, (-3.2, 4.9, 0.3), (-3.6, 4.4, 0.3), (-3.4, 3.8, -0.3), 0.07)

    # wrecking ball
    c = np.array([H[0], 1.2, H[2]])
    R = 0.95
    m.chain(chainm, [add(H, (0, -0.3, 0)), c + [0, R + 0.15, 0]], link=0.36, r=0.07, seg=8, sides=4)
    ballm = steel('#3C3F45', rough=0.45, metal=0.7, noise=0.15, wear=0)
    mk = m.mark()
    m.ball(ballm, c, R, seg=20, rings=12)
    m.blotch('#6E4030', 0.6, 2.5, 0.55, mk)
    m.lathe(yel, c, [(R - 0.02, -0.2), (R + 0.04, -0.16), (R + 0.04, 0.16), (R - 0.02, 0.2)], seg=20, smooth=40, cap=False)
    for i in range(12):
        with m.at(c, (0, i * 30, 0)):
            m.box(blk, (R + 0.045, 0, 0), (0.03, 0.3, 0.16), rot=(35, 0, 0))
    m.lathe(yel_d, c, [(0.45, R - 0.15), (0.4, R + 0.05), (0.25, R + 0.15)], seg=12, smooth=40)
    m.torus(iron, c + [0, R + 0.25, 0], 0.18, 0.07, rot=(90, 0, 0), seg=10, sides=5)
    for i in range(10):
        a = i * 2 * math.pi / 5 + (i // 5) * 0.6
        el = 0.6 if i < 5 else -0.6
        n = np.array([math.cos(a) * math.cos(el), math.sin(el), math.sin(a) * math.cos(el)])
        with m.along(c + n * (R - 0.05), c + n * 2):
            m.lathe(iron_l, (0, 0, 0), [(0.2, 0), (0.2, 0.1), (0.13, 0.12), (0, 0.3)], seg=6, smooth=30, cap=False)

    m.grime(1.4, '#4A3A2C', 0.5)
    m.blotch('#6E4030', 0.4, 1.6, 0.62, mats=[yel, yel_d])
    return m


MODELS = [('wrecker', wrecker, (1.8, 12)), ('foreman', foreman, (1.8, 12))]
