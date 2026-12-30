"""Boss meshes. Built facing -Z; the detachable weapon arm (bone 3) is on model -X.
Bones: 0 torso, 1 head, 2 arm on +X, 3 weapon arm on -X, 4 leg on -X, 5 leg on +X."""
import math, random
import numpy as np
from meshkit import (Model, M, Sculpt, hexc, shade, mix, lerp, add, bez, sag, unit, spline, fbm, sstep, vnoise,
                     octo, sect, aim, NONE, CONCRETE, METAL, RUST, FABRIC, WOOD, SKIN, LEATHER, CAMO)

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

MODELS = [('foreman', foreman, (1.8, 12))]
