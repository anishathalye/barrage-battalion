"""Meshes for the mastery roster, road hazards and the frost, city and dam regions.
Writes App/Resources/models_mastery.bin. A delivered models_pack3.bin overrides any name here.
Run with Blender's Python. Arguments select name prefixes; OUT overrides the output path."""
import math, os, random, sys, time, traceback
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from meshkit import (Model, M, Sculpt, hexc, unit, add, fbm, sstep, octo, save, spline,
                     CONCRETE, RUST, FABRIC, SKIN, WOOD, LEATHER)
import models_weapons2 as W2
import models_enemies2 as E2
import models_units2 as U2
import models_bosses2 as B2
from models_bosses import paint, steel, hazard, joint, hose, FRONT
from models_zombies import cloth, flesh, Surface
from models_desert import grid, fan, rect
from models_env import sandbag

SIDES = E2.SIDES

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'App', 'Resources', 'models_mastery.bin')


def V(*a):
    return np.array(a, float)


def rgb(c):
    return np.array(hexc(c))


def glow(c, e=0.8):
    return M(c, 0.3, emit=e)


def conc(c='#8E8C86', **kw):
    d = dict(rough=0.9, tex=CONCRETE, noise=0.1, grime=0.4)
    d.update(kw)
    return M(c, **d)


def wood(c='#7A5A3C', **kw):
    d = dict(rough=0.85, tex=WOOD, noise=0.12, grime=0.3)
    d.update(kw)
    return M(c, **d)


SNOW = M('#D8E2EE', 0.8, noise=0.04)
ICE = M('#8CC8EC', 0.15, 0.2, emit=0.08, noise=0.08)
IRON = steel('#4A4E56')
IRON_D = steel('#2C2E34')
IRON_L = steel('#A8AEB6', rough=0.3, metal=0.75)
YEL = paint('#E8A81C')
BLK = M('#1E1F22', 0.7)


def snowcap(m, amt=0.85, since=0, col='#E6EEF6'):
    B2.tint(m, since, col, lambda P, N: sstep(0.45, 0.8, N[:, 1]) * amt)


def gear(r, teeth, depth=0.22, skew=0.0):
    pts = []
    for i in range(teeth):
        a = 2 * math.pi * i / teeth
        d = 2 * math.pi / teeth
        for k, rr in ((0, r * (1 - depth)), (0.55 + skew, r), (0.7 + skew, r * (1 - depth) * 1.04)):
            pts.append((math.cos(a + d * k) * rr, math.sin(a + d * k) * rr))
    return pts


# ====================================================================== weapons

def w_flamer(m, reach=0.56, back=0.2, fancy=False):
    turn, loft, blk = W2.turn, W2.loft, W2.blk
    red, red_d = W2.paint('#D23A24', clean=fancy), W2.paint('#8A2014', clean=fancy)
    hot = glow('#FF8A2A', 0.9)
    y = 0.06
    if m.lod:
        W2.slab(m, W2.IRON, [(-back, 0.045, -0.08, 0.08), (0.3, 0.05, -0.02, 0.1)])
        turn(m, red, [(0.1, 0.08), (0.1, 0.34)], -0.07, seg=6)
        turn(m, W2.STEEL, [(0.035, 0.3), (0.035, reach - 0.1), (0.07, reach)], y, seg=6)
        return
    n = 12 if fancy else 8
    loft(m, W2.IRON, [(-0.1, 0.05, -0.03, 0.1), (-0.06, 0.065, -0.04, 0.13), (0.3, 0.06, 0.0, 0.12), (0.34, 0.045, 0.02, 0.1)])
    for s in (-1, 1):
        turn(m, red, [(0.0, 0.07), (0.05, 0.08), (0.07, 0.11), (0.07, 0.2), (0.07, 0.23), (0.07, 0.31), (0.05, 0.34), (0.0, 0.35)], -0.07, s * 0.065, seg=n,
             mats=[red_d, red, red, W2.BORE, red, red, red_d])
    W2.pipe(m, W2.STEEL, 0.33, reach - 0.1, 0.03, y, seg=n, cap=False)
    for i in range(3):
        f = 0.35 + i * (reach - 0.5) / 3
        W2.pipe(m, W2.IRON, f, f + 0.025, 0.055, y, seg=n)
    turn(m, W2.BRASS, [(0.035, reach - 0.12), (0.04, reach - 0.08), (0.07, reach), (0.052, reach), (0.03, reach - 0.05)], y, seg=n, mats=[W2.BRASS, W2.BRASS, W2.BRASS, hot])
    turn(m, hot, [(0.035, reach - 0.05), (0.0, reach - 0.045)], y, seg=8)
    blk(m, red, -0.04, 0.26, 0.12, 0.15, 0.07)
    m.tube(W2.RUBBER, [(0.1, -0.1, -0.3), (0.13, -0.06, -0.38), (0.08, 0.02, -0.42), (0.03, 0.05, -0.4)], 0.018, seg=5, cap=None)
    W2.grip(m, W2.RUBBER, 0.0, -0.03)
    W2.stock(m, W2.IRON, -0.1, back, 0.08, -0.03, 0.045, min(0.08, back * 0.3))


def saw(m, mat, c, r, t, teeth=12, spin=0):
    with m.at(c, (0, spin, 0)):
        m.slab(mat, 0, gear(r, teeth, 0.22, 0.1), t)


def w_disc(m, reach=0.54, back=0.2, fancy=False):
    loft, blk = W2.loft, W2.blk
    teal, teal_d = W2.paint('#1EA894', clean=fancy), W2.paint('#126258', clean=fancy)
    blade = M('#D0D8E0', 0.25, 0.7)
    g = glow('#40F0D0', 0.7)
    if m.lod:
        W2.slab(m, teal, [(-back, 0.05, -0.08, 0.08), (0.1, 0.1, -0.03, 0.08), (reach - 0.1, 0.12, -0.01, 0.06), (reach, 0.05, 0.0, 0.05)])
        m.cyl(blade, (0, 0.11, -0.18), 0.17, 0.05, seg=8)
        return
    e = reach - 0.12
    loft(m, teal, [(-0.1, 0.05, -0.04, 0.08), (-0.05, 0.08, -0.05, 0.09), (e - 0.1, 0.11, -0.04, 0.09), (e, 0.14, -0.02, 0.07)])
    for s in (-1, 1):
        loft(m, teal_d, [(e - 0.02, 0.03, -0.015, 0.065), (reach, 0.018, 0.005, 0.045)], x=s * 0.11)
        blk(m, g, 0.0, e - 0.12, 0.02, 0.045, 0.012, x=s * 0.1)
    loft(m, W2.BORE, [(e - 0.01, 0.08, 0.01, 0.04), (e + 0.02, 0.08, 0.01, 0.04)])
    for i in range(3):
        saw(m, blade if i % 2 == 0 else W2.STEEL, (0, 0.105 + i * 0.03, -0.17), 0.17, 0.018, 14 if fancy else 10, i * 11)
    m.cyl(W2.IRON, (0, 0.14, -0.17), 0.05, 0.11, seg=8)
    m.cyl(g, (0, 0.2, -0.17), 0.032, 0.015, seg=8)
    W2.grip(m, W2.RUBBER, 0.0, -0.04)
    blk(m, W2.RUBBER, 0.2, 0.26, -0.13, -0.04, 0.06)
    W2.stock(m, teal_d, -0.1, back, 0.07, -0.03, 0.045, min(0.08, back * 0.3))


def w_seeker(m, reach=0.5, back=0.36, fancy=False):
    turn, loft, blk = W2.turn, W2.loft, W2.blk
    body, body_d = W2.paint('#D8DCE2', clean=fancy), W2.paint('#5A6474', clean=fancy)
    red = W2.paint('#D8304A', clean=fancy)
    tip = glow('#FF4A6A', 0.8)
    e = reach - 0.09
    cells = [(x, y) for x in (-0.075, 0.075) for y in (0.0, 0.14)]
    if m.lod:
        W2.slab(m, body, [(-back, 0.14, -0.07, 0.21), (e, 0.14, -0.07, 0.21), (reach, 0.1, -0.03, 0.17)], [body, red])
        return
    loft(m, body, [(-back, 0.13, -0.06, 0.2), (-back + 0.04, 0.155, -0.08, 0.22), (e - 0.12, 0.155, -0.08, 0.22), (e - 0.06, 0.155, -0.08, 0.22), (e, 0.145, -0.07, 0.21)],
         c=0.03, mats=[body_d, body, red, body_d])
    loft(m, body_d, [(-back + 0.12, 0.162, -0.087, 0.227), (-back + 0.17, 0.162, -0.087, 0.227)], c=0.03)
    for x, y in cells:
        turn(m, W2.BORE, [(0.058, e - 0.01), (0.058, e + 0.01)], y, x, seg=10)
        turn(m, tip, [(0.04, e), (0.03, e + 0.05), (0.0, reach)], y, x, seg=8)
    loft(m, body_d, [(0.0, 0.045, 0.21, 0.29), (0.18, 0.045, 0.21, 0.29)])
    turn(m, tip, [(0.03, 0.18), (0.03, 0.195)], 0.25, seg=8)
    W2.grip(m, W2.RUBBER, 0.0, -0.07)
    blk(m, W2.RUBBER, 0.2, 0.26, -0.18, -0.07, 0.06)


W2.HOLDS.update(
    flamer=(w_flamer, (0.26, 0.88, -0.3), 0.56, 0.2, (0, -0.1, -0.02), (-0.01, -0.17, 0.2), (0.325, 0.8, -0.06), (-0.16, 0.75, -0.3), True),
    disc=(w_disc, (0.25, 0.88, -0.29), 0.54, 0.2, (0, -0.1, -0.02), (-0.01, -0.1, 0.22), (0.325, 0.8, -0.06), (-0.14, 0.79, -0.3), True),
    seeker=(w_seeker, (0.33, 1.12, -0.26), 0.5, 0.36, (0, -0.14, -0.03), (-0.01, -0.14, 0.22), (0.36, 0.86, -0.05), (-0.15, 0.9, -0.33), False),
)
ICONS = {'flamer': (0.66, 0.34, 2.0), 'disc': (0.62, 0.34, 2.0), 'seeker': (0.6, 0.4, 1.9)}


def disc_proj():
    m = Model('disc_proj', scale=0.1)
    g = glow('#50F0D8', 0.9)
    saw(m, M('#D0D8E0', 0.25, 0.7), (0, 0, 0), 0.35, 0.04, 14)
    m.cyl(IRON, (0, 0, 0), 0.21, 0.06, seg=12)
    m.cyl(g, (0, 0, 0), 0.11, 0.08, seg=8)
    for i in range(3):
        a = i * 2.094
        m.box(g, (math.cos(a) * 0.17, 0, math.sin(a) * 0.17), (0.1, 0.07, 0.04), rot=(0, -math.degrees(a), 0))
    return m


# ====================================================================== enemies

def biped(name, lod, skin, pants, top, hip=0.85, lx=0.14, lean=0.2, bulk=1.0, reach=0.45, head=1.0, eyes=None, feet=None, hands=None):
    """Shared humanoid frame. Returns the model and its joints so callers can dress it."""
    m = Model(name + ('_lod' if lod else ''), lod=lod)
    seg = 5 if lod else 8
    sh_y = hip + 0.55 * bulk
    J = dict(hip=hip, sh=sh_y, lean=lean, bulk=bulk)
    spine = [(0, hip - 0.06, 0.02), (0, hip + 0.1, 0.0), (0, hip + 0.3 * bulk, -lean * 0.3), (0, hip + 0.48 * bulk, -lean * 0.7), (0, sh_y + 0.06, -lean)]
    rad = [(0.17 * bulk, 0.13 * bulk), (0.19 * bulk, 0.14 * bulk), (0.18 * bulk, 0.14 * bulk), (0.25 * bulk, 0.17 * bulk), (0.15 * bulk, 0.12 * bulk)]
    J['S'] = Surface(m, spine, rad)
    J['spine'] = spine
    for s, b, _ in SIDES:
        x = s * lx * bulk
        m.bone(b, (x, hip, 0))
        H, K, A = (x, hip, 0), (x * 1.15, hip * 0.52, -0.08), (x * 1.2, 0.1, 0.03)
        if lod:
            m.tube(pants, [H, K, A], [0.1 * bulk, 0.08 * bulk, 0.065 * bulk], seg=5, cap=None)
            m.box(feet or skin.dark(0.7), (A[0], 0.05, -0.04), (0.13 * bulk, 0.1, 0.24), skip=('-y',))
        else:
            E2.leg(m, pants, H, K, A, 0.1 * bulk, mats=[pants, pants, pants, skin] if feet is None else None)
            E2.boot(m, feet or skin.dark(0.75), A[0], 0.03, 0.075 * bulk)
    m.bone(0, (0, hip, 0))
    m.tube(top, spine, rad, seg=seg + (1 if lod else 2), cap='flat', cap1='flat', mats=[pants, top, top, top])
    neck = (0, sh_y + 0.05, -lean - 0.03)
    hc = V(0, sh_y + 0.22 * head, -lean - 0.1)
    J['neck'], J['head'] = neck, hc
    m.bone(1, neck)
    m.tube(skin, [add(neck, (0, -0.05, 0.03)), tuple(hc)], 0.08 * bulk, seg=5, cap=None)
    eye = eyes or glow('#FFE060', 0.9)
    with m.at(tuple(hc), scale=head):
        if lod:
            m.ball(skin, (0, 0, 0), (0.16, 0.18, 0.17), seg=6, rings=4)
            m.quad(eye, [(-0.1, -0.01, -0.17), (0.1, -0.01, -0.17), (0.1, 0.05, -0.16), (-0.1, 0.05, -0.16)], out=(0, 0, -1))
        else:
            E2.skull(m, skin, 0.18)
            for s in (-1, 1):
                E2.gem(m, eye, (s * 0.068, 0.01, -0.175), 0.035)
    for s, _, b in SIDES:
        S = (s * 0.25 * bulk, sh_y - 0.04, -lean * 0.8)
        E = (s * 0.36 * bulk, sh_y - 0.3, -lean * 0.8 - reach * 0.35)
        H = (s * 0.32 * bulk, sh_y - 0.42 + reach * 0.3, -lean * 0.8 - reach)
        J[('S', s)], J[('E', s)], J[('H', s)], J[('b', s)] = V(*S), V(*E), V(*H), b
        with E2.limb_pose(m, b, S, 3 if name in ('leaper', 'burrower') else 2):
            if lod:
                m.tube(top, [S, E, H], [0.08 * bulk, 0.065 * bulk, 0.06 * bulk], seg=5, cap=None, cap1='flat', mats=[top, skin])
            else:
                E2.arm(m, top, S, E, H, 0.075 * bulk, mats=[top, top, skin, skin])
                (hands or (lambda m, H, s: E2.claw(m, skin, E2.NAIL, H, (0, -0.3, -1), (0, 1, 0), 0.06 * bulk, side=s)))(m, H, s)
    return m, J


def on_arm(m, J, s, name):
    return E2.limb_pose(m, J[('b', s)], tuple(J[('S', s)]), 3 if name in ('leaper', 'burrower') else 2)


def leaper(lod=False):
    skin = flesh('#B8605A')
    pants = cloth('#3A3048')
    bone = M('#EADCC0', 0.5, noise=0.06)
    m, J = biped('leaper', lod, skin, pants, skin, hip=0.8, lean=0.32, bulk=0.95, reach=0.6, head=0.95, eyes=glow('#FF5030', 1.0))
    m.bone(0)
    # exposed spine and long dorsal quills
    for i in range(4 if not lod else 3):
        p = J['S'].at(0.25 + i * 0.2, 270, 0.0)
        m.spike(bone, p, p + V(0, 0.22 + i * 0.05, 0.22), 0.05, 4)
    if not lod:
        for i in range(3):
            E2.belt(m, J['S'], bone.dark(0.85), 0.5 + i * 0.1, 0.53 + i * 0.1, 0.012)
    # oversized haunches
    for s, b, _ in SIDES:
        m.bone(b)
        m.ball(skin.dark(0.9), (s * 0.17, 0.66, 0.0), (0.13, 0.24, 0.17), seg=5 if lod else 8, rings=3 if lod else 5)
        m.spike(bone, (s * 0.16, 0.42, -0.12), (s * 0.17, 0.5, -0.3), 0.04, 4)
    for s in (-1, 1):
        with on_arm(m, J, s, 'leaper'):
            H = J[('H', s)]
            for k in (-1, 1):
                m.spike(bone, H + V(k * 0.03, 0, 0), H + V(k * 0.06, -0.12, -0.36), 0.03, 4)
    m.bone(1)
    m.spike(bone, J['head'] + V(0, 0.12, 0.05), J['head'] + V(0, 0.3, 0.28), 0.06, 4)
    return m


def burrower(lod=False):
    hide = flesh('#7A6450')
    shell = M('#4E4034', 0.6, tex=LEATHER, noise=0.12, wear=0.3)
    nail = M('#D8C8A0', 0.45)
    m, J = biped('burrower', lod, hide, hide.dark(0.8), hide, hip=0.62, lx=0.17, lean=0.4, bulk=1.35, reach=0.5, head=1.05,
                 eyes=glow('#FFB040', 1.0), feet=hide.dark(0.7), hands=lambda m, H, s: None)
    m.bone(0)
    for i in range(4):
        t = 0.2 + i * 0.22
        c = J['S'].c(t)
        E2.dome(m, shell if i % 2 else shell.dark(1.2), c + V(0, 0.05, 0.08), (0.42 - i * 0.02, 0.3, 0.36), axis=(0, 1, 0.5), seg=6 if lod else 10)
        if not lod:
            m.spike(nail, c + V(0, 0.3, 0.2), c + V(0, 0.5, 0.38), 0.06, 4)
    for s in (-1, 1):
        with on_arm(m, J, s, 'burrower'):
            S, E, H = J[('S', s)], J[('E', s)], J[('H', s)]
            E2.dome(m, shell, S + V(s * 0.04, 0.04, 0), (0.2, 0.16, 0.2), axis=(s * 0.6, 1, 0), seg=6 if lod else 8)
            m.tube(shell, [E, H], [0.12, 0.16], seg=5 if lod else 8, cap='flat', cap1='dome')
            for k in (-1, 0, 1):
                m.spike(nail, H + V(k * 0.08, 0, -0.08), H + V(k * 0.13, -0.2, -0.45), 0.05, 4)
    m.bone(1)
    E2.dome(m, YEL, J['head'] + V(0, 0.06, 0.02), (0.23, 0.2, 0.25), axis=(0, 1, -0.2), seg=6 if lod else 10)
    m.cyl(YEL, tuple(J['head'] + V(0, 0.05, -0.02)), 0.27, 0.03, seg=6 if lod else 10)
    m.ball(glow('#FFF0B0', 1.0), tuple(J['head'] + V(0, 0.15, -0.22)), 0.07, seg=6, rings=4)
    return m


def mender(lod=False):
    skin = flesh('#A8B89A')
    coat = cloth('#D8DCD0')
    scrub = cloth('#3E8A78')
    g = glow('#60FF90', 0.9)
    m, J = biped('mender', lod, skin, scrub, coat, hip=0.9, lean=0.12, bulk=1.0, reach=0.4, eyes=g, feet=cloth('#2A2C30'))
    m.bone(0)
    # coat tails
    m.tube(coat.dark(0.9), [(0, 1.0, 0.0), (0, 0.55, 0.05)], [(0.2, 0.15), (0.27, 0.22)], seg=6 if lod else 10, cap=None)
    # glowing serum tank on the back
    m.cyl(g, (0, 1.4, 0.3), 0.15, 0.5, seg=6 if lod else 10)
    for y in (1.13, 1.67):
        m.cyl(IRON, (0, y, 0.3), 0.17, 0.07, seg=6 if lod else 10)
    m.rod(IRON_L, (0.2, 1.3, 0.3), (0.28, 2.25, 0.3), 0.02, seg=4)
    m.rod(IRON_L, (0.12, 2.22, 0.3), (0.44, 2.22, 0.3), 0.02, seg=4)
    m.ball(g, (0.42, 2.08, 0.3), (0.08, 0.12, 0.06), seg=5 if lod else 8, rings=3 if lod else 5)
    if not lod:
        hose(m, g, (0.1, 1.6, 0.25), (0.4, 1.9, 0.0), (0.22, 1.45, -0.12), 0.025)
        hose(m, g, (-0.1, 1.6, 0.25), (-0.4, 1.9, 0.0), (-0.22, 1.45, -0.12), 0.025)
        m.box(g, (0, 1.3, -0.24), (0.16, 0.05, 0.03)); m.box(g, (0, 1.3, -0.24), (0.05, 0.16, 0.03))
    m.bone(1)
    E2.dome(m, scrub, J['head'] + V(0, 0.06, 0.01), (0.19, 0.16, 0.2), seg=6 if lod else 10)
    m.cyl(IRON_L, tuple(J['head'] + V(0, 0.14, -0.18)), 0.06, 0.02, rot=(90, 0, 0), seg=8)
    return m


def carrier(lod=False):
    skin = flesh('#9A8A9E')
    pants = cloth('#4A4038')
    m, J = biped('carrier', lod, skin, pants, skin, hip=0.75, lx=0.17, lean=0.3, bulk=1.5, reach=0.4, head=1.1, eyes=glow('#FFC040', 1.0))
    m.bone(0)
    # cage of small zombies on the back
    c = V(0, 1.75, 0.35)
    small = flesh('#7E9A6A')
    for i, (x, z) in enumerate(((-0.22, 0.0), (0.22, 0.05), (0.0, 0.2))):
        q = c + V(x, -0.1 + 0.08 * i, z - 0.05)
        m.ball(small, tuple(q), (0.16, 0.24, 0.16), seg=5 if lod else 7, rings=3 if lod else 4)
        m.ball(small.dark(1.1), tuple(q + V(0, 0.3, -0.03)), 0.13, seg=5 if lod else 7, rings=3 if lod else 4)
        if not lod:
            E2.lod_eyes(m, tuple(q + V(0, 0.32, -0.165)), 0.05, 0.022)
            m.rod(small, tuple(q + V(0.1, 0.1, 0)), tuple(q + V(0.25 * (i - 1), 0.6, -0.3)), 0.04, seg=4)
    m.box(wood('#5A4030'), tuple(c + V(0, -0.4, 0)), (1.0, 0.08, 0.8))
    for y in (-0.4, 0.5):
        for e in (-1, 1):
            m.box(IRON, tuple(c + V(0, y, e * 0.4)), (1.04, 0.07, 0.07))
            m.box(IRON, tuple(c + V(e * 0.5, y, 0)), (0.07, 0.07, 0.84))
    bars = (-0.5, 0, 0.5) if lod else (-0.5, -0.17, 0.17, 0.5)
    for x in bars:
        for e in (-0.4, 0.4):
            m.box(IRON, tuple(c + V(x, 0.05, e)), (0.05, 0.9, 0.05))
    for e in (-0.5, 0.5):
        m.box(IRON, tuple(c + V(e, 0.05, 0)), (0.05, 0.9, 0.05))
    m.ball(skin, (0, 1.05, -0.22), (0.34, 0.3, 0.28), seg=6 if lod else 10, rings=4 if lod else 6)
    if not lod:
        E2.belt(m, J['S'], cloth('#3A2C22'), 0.3, 0.4, 0.03)
    return m


# ====================================================================== supports

def hero_engineer():
    m = Model('hero_engineer', scale=0.15)
    hip, sh, neck = 0.88, 1.4, 1.52
    ORA = paint('#F08A1C', rough=0.45, metal=0.1, wear=0.3)
    ORA_D = paint('#B05A10', rough=0.5, metal=0.1)
    HARD = paint('#F4C020', rough=0.35, metal=0.05, wear=0.2)
    REF = M('#E8EEF0', 0.3, 0.3, emit=0.15)
    G = glow('#FFB040', 0.7)
    U2.hero_legs(m, hip, 0.13, 1.15, U2.UNI_D, ORA_D, U2.WEB, pouch=U2.VEST)
    m.bone(0, (0, hip, 0))
    m.body(U2.UNI, [(0.8, 0.17, 0.125), (0.9, 0.215, 0.145), (1.1, 0.21, 0.15), (1.38, 0.255, 0.155), (1.47, 0.19, 0.13), (1.52, 0.11, 0.1)], seg=12, sq=2.2, cap1=None)
    m.body(ORA, [(1.02, 0.23, 0.17), (1.2, 0.255, 0.19), (1.38, 0.26, 0.185), (1.45, 0.18, 0.15)], seg=12, cap='flat', cap1=None, sq=2.8)
    for y in (1.1, 1.24):
        m.body(REF, [(y, 0.262, 0.198), (y + 0.04, 0.262, 0.198)], seg=12, cap=None, sq=2.8)
    m.body(U2.WEB, [(0.93, 0.235, 0.17), (1.0, 0.235, 0.17)], seg=12, cap=None, sq=2.2)
    for i in (-1, 0, 1):
        m.soft(ORA_D, (i * 0.13, 0.96, -0.19), (0.1, 0.12, 0.07), 0.02, seg=1)
    # generator pack with a wrench and stacked mines
    m.soft(IRON, (0, 1.25, 0.32), (0.5, 0.56, 0.3), 0.05, seg=2)
    m.box(ORA, (0, 1.3, 0.48), (0.42, 0.36, 0.04), 0.015)
    m.stripes(BLK, (0, 1.08, 0.475), 0.42, 0.08, 5)
    for i in range(3):
        m.cyl(IRON_D, (0, 1.56 + i * 0.07, 0.32), 0.17, 0.05, seg=12, bevel=0.015)
    m.cyl(G, (0, 1.74, 0.32), 0.05, 0.03, seg=8)
    for s in (-1, 1):
        m.cyl(IRON_L, (s * 0.3, 1.25, 0.32), 0.07, 0.4, seg=10)
        m.cyl(G, (s * 0.3, 1.25, 0.32), 0.075, 0.12, seg=10, cap=False)
    with m.at((0, 1.3, 0.52), (0, 0, 40)):
        m.box(IRON_L, (0, 0, 0), (0.06, 0.4, 0.03))
        for e in (-1, 1):
            m.box(IRON_L, (0, e * 0.2, 0), (0.14, 0.08, 0.035))
    m.rod(IRON_D, (-0.2, 1.5, 0.25), (-0.24, 2.0, 0.25), 0.015, seg=5)
    m.ball(G, (-0.24, 2.02, 0.25), 0.04, seg=8, rings=4)
    m.bone(1, (0, neck, 0))
    m.tube(U2.SKIN_B, [(0, 1.5, 0), (0, 1.64, -0.01)], 0.075, seg=8, cap=None)
    with m.at((0, 1.72, -0.02), scale=1.05):
        U2.face(m, M('#7A4E34', 0.6, tex=SKIN), M('#1E1814', 0.7), mask=U2.WEB)
        R = 0.2
        m.lathe(HARD, (0, 0, 0), [(R * 0.95, 0.03), (R * 1.3, 0.03), (R * 1.3, 0.06), (R * 1.05, 0.08), (R, 0.15), (R * 0.8, 0.23), (R * 0.45, 0.28), (0, 0.29)], seg=12, smooth=60, scale=(1, 1, 1.1))
        m.box(ORA_D, (0, 0.27, 0), (0.05, 0.05, 0.3), 0.015)
        m.box(G, (0, -0.01, -0.165), (0.22, 0.06, 0.04), 0.01)
        m.cyl(glow('#FFF0C0', 0.9), (0, 0.14, -0.22), 0.04, 0.04, rot=(90, 0, 0), seg=8)
    m.bone(2, (-0.26, sh, 0)); m.bone(3, (0.26, sh, 0)); m.bone(6, (0, sh, 0))
    gx, gy, g0 = 0.14, 1.25, -0.3
    for s, E, H in ((-1, (-0.16, 1.1, -0.3), (gx - 0.04, gy - 0.1, g0 - 0.2)), (1, (0.33, 1.15, -0.06), (gx, gy - 0.12, g0 + 0.03))):
        S = (s * 0.26, sh, 0)
        U2.hero_arm(m, S, E, H, 1.05, U2.UNI, U2.UNI_D, glove=ORA_D, cuff=REF)
        m.ball(ORA, add(S, (s * 0.03, 0.01, 0)), (0.12, 0.1, 0.13), rot=(0, 0, -s * 25), seg=10, rings=6, cut=-0.01)
    with m.at((gx, gy, g0)):
        m.box(ORA, (0, 0, -0.15), (0.13, 0.15, 0.5), 0.025)
        m.box(IRON_D, (0, 0.1, -0.12), (0.06, 0.06, 0.3))
        m.cyl(IRON, (0, -0.1, -0.15), 0.09, 0.1, rot=(0, 0, 90), seg=10)
        U2.zcyl(m, IRON_L, 0, 0, -0.4, -0.62, 0.035)
        U2.muzzle(m, IRON, (0, 0, -0.72), 0.055, 0.12, inner=G)
    m.grime(0.4, '#4A4038', 0.3)
    return m


def veh_drone():
    """Hovers 2.2 m up; bone 1 is the sensor turret and bone 6 the gun."""
    m = Model('veh_drone', scale=0.15)
    y = 2.2
    body = paint('#3C6FD8', rough=0.4)
    white = paint('#E4E8EE', rough=0.4, metal=0.1)
    G = glow('#60D8FF', 0.9)
    m.bone(0, (0, y, 0))
    m.soft(body, (0, y, 0), (0.6, 0.3, 0.8), 0.1, seg=2)
    m.soft(white, (0, y + 0.15, 0.05), (0.42, 0.12, 0.55), 0.05, seg=1)
    m.box(G, (0, y + 0.215, 0.05), (0.1, 0.02, 0.4))
    for sx in (-1, 1):
        for sz in (-1, 1):
            c = V(sx * 0.62, y + 0.08, sz * 0.55)
            m.beam(IRON_D, (sx * 0.2, y, sz * 0.2), tuple(c), 0.08)
            m.torus(white, tuple(c), 0.3, 0.045, seg=14, sides=5)
            m.cyl(IRON, tuple(c), 0.07, 0.14, seg=8)
            m.cyl(M('#8A94A4', 0.5, 0.3), tuple(c + V(0, 0.02, 0)), 0.26, 0.01, seg=12)
            m.ball(glow('#FF4040' if sz > 0 else '#40FF80', 1.0), tuple(c + V(sx * 0.3, 0, 0)), 0.04, seg=6, rings=4)
        m.beam(IRON_D, (sx * 0.22, y - 0.4, -0.3), (sx * 0.22, y - 0.4, 0.3), 0.04)
        m.beam(IRON_D, (sx * 0.18, y - 0.1, 0), (sx * 0.22, y - 0.4, 0), 0.04)
    m.bone(1, (0, y - 0.2, 0))
    m.ball(IRON_D, (0, y - 0.25, -0.15), 0.16, seg=10, rings=6)
    m.ball(G, (0, y - 0.25, -0.29), 0.08, seg=8, rings=4)
    m.bone(6, (0, y - 0.3, -0.2))
    U2.zcyl(m, IRON, 0, y - 0.36, -0.1, -0.75, 0.04)
    U2.muzzle(m, IRON_D, (0, y - 0.36, -0.85), 0.06, 0.12)
    return m


# ====================================================================== bosses

class Brute:
    """Shared sculpted boss body, about 7 m tall, facing -Z."""

    def __init__(self, name, skin, legs, chest, hip=2.6, w=1.0, boots=None, glove=None, sleeve=None, k=1.0):
        self.m = m = Model(name, scale=0.9)
        self.hip, self.w, self.skin = hip, w, skin
        self.shy = shy = hip + 2.5 * k
        boots = boots or M('#2E2A28', 0.7, tex=LEATHER, grime=0.5)
        for s, b in ((-1, 4), (1, 5)):
            m.bone(b, (s * 0.95 * w, hip, 0))
            with m.mirror(s):
                H, K, A = V(0.95 * w, hip, 0), V(1.15 * w, hip * 0.58, -0.2), V(1.2 * w, 0.6, 0.05)
                L = Sculpt(0.09, 0.2)
                L.limb(H, K, 0.75, 0.58); L.limb(K, A, 0.56, 0.46)
                L.muscle(H + [0.05, 0.2, -0.25], K + [0, 0.1, -0.3], 0.55, 0.5)
                m.sculpt(legs, L, 500)
                m.soft(boots.dark(1.3), tuple(K + [0, 0, -0.5]), (0.8, 0.7, 0.4), 0.12, seg=1)
                fx = A[0]
                m.tube(boots, [(fx, 1.2, 0.0), (fx, 0.7, 0.03), (fx, 0.35, 0.05)], [0.58, 0.55, 0.56], seg=12, cap='flat')
                m.tube(boots, [(fx, 0.4, 0.5), (fx, 0.42, 0.0), (fx, 0.35, -0.6), (fx, 0.3, -1.0)], [(0.5, 0.34), (0.6, 0.4), (0.62, 0.32), (0.55, 0.26)], seg=12, cap='dome', sq=2.8)
                m.hull(BLK, [octo(0.0, 0.66, -1.35, 0.75, 0.25, fx), octo(0.15, 0.66, -1.35, 0.75, 0.25, fx)])
        m.bone(0, (0, hip, 0))
        T = Sculpt(0.1, 0.35)
        T.ball((0, hip + 0.2, 0), (1.5 * w, 0.85, 1.1))
        T.ball((0, hip + 1.1 * k, -0.2), (1.6 * w, 1.3, 1.3))
        T.ball((0, shy - 0.3, 0.0), (2.05 * w, 1.3, 1.4))
        T.ball((0, shy + 0.45, 0.35), (1.55 * w, 0.8, 1.05))
        T.muscle((0.3, shy + 1.0, 0.0), (1.9 * w, shy + 0.3, 0.05), 0.55, 0.5, ref=(0, 1, 0), mirror=True)
        T.limb((0, shy + 0.3, -0.2), (0, shy + 0.9, -0.6), 0.65, 0.55)
        T.muscle((0.15, shy - 0.4, -1.15), (1.6 * w, shy - 0.2, -0.8), 0.6, 0.45, k=0.15, mirror=True)
        self.core = B2.copy_sculpt(T)
        T.ball((1.85 * w, shy, 0), 0.78)
        m.sculpt(chest, T, 2200, fmat=lambda C: [legs if c[1] < hip + 0.5 else chest for c in C])
        self.S = B2.Surf(self.core, 3.8)
        self.SH2, self.SH3 = V(2.15 * w, shy, 0), V(-2.15 * w, shy, 0)
        self.hc = V(0, shy + 1.25, -0.85)
        # free arm
        m.bone(2, tuple(self.SH2))
        E, Wr = V(2.6, shy - 1.6, -0.1), V(2.7, shy - 2.9, -0.9)
        self.E2, self.W2 = E, Wr
        m.sculpt(sleeve or skin, B2.brute_arm(self.SH2, E, Wr, 1.3, 1, 0.1), 1100)
        self.glove = glove or skin

    def head(self, mat=None, eye='#FF4020', jaw=1.0):
        m, hc = self.m, self.hc
        mat = mat or self.skin
        m.bone(1, (0, self.shy + 0.7, -0.55))
        Hd = Sculpt(0.05, 0.13)
        Hd.ball(hc, (0.75, 0.78, 0.78))
        Hd.box(hc + [0, -0.57, -0.3], (0.62 * jaw, 0.3, 0.5), 0.22, k=0.16)
        Hd.limb(hc + [0, -0.3, 0.15], hc + [0, -0.75, 0.35], 0.55, 0.55)
        for s in (-1, 1):
            Hd.limb(hc + [s * 0.12, 0.2, -0.75], hc + [s * 0.56, 0.32, -0.56], 0.16, 0.14, k=0.09)
        for s in (-1, 1):
            Hd.ball(hc + [s * 0.3, 0.04, -0.78], (0.18, 0.13, 0.18), k=0.06, sub=True)
        Hd.box(hc + [0, -0.47, -0.84], (0.38, 0.13, 0.3), 0.06, k=0.05, sub=True)
        m.sculpt(mat, Hd, 1300)
        for s in (-1, 1):
            m.ball(glow(eye, 1.0), tuple(hc + [s * 0.3, 0.04, -0.66]), 0.11, seg=8, rings=5)
        m.box(M('#2A0C0C', 0.8), tuple(hc + [0, -0.47, -0.62]), (0.7, 0.24, 0.1))
        for i in range(6):
            x = -0.3 + i * 0.12
            m.spike(M('#E8DCC0', 0.5), tuple(hc + [x, -0.34, -0.74]), tuple(hc + [x, -0.5, -0.76]), 0.05, 4)
            m.spike(M('#E8DCC0', 0.5), tuple(hc + [x, -0.6, -0.74]), tuple(hc + [x, -0.47, -0.76]), 0.05, 4)

    def weapon_arm(self, g):
        m = self.m
        m.bone(0)
        B2.stump(m, self.SH3 + [0.1, 0, 0], (-1, -0.1, -0.35), 0.7, IRON_D, IRON, IRON_L, g, 5)
        m.bone(3, tuple(self.SH3))
        m.ball(IRON_D, tuple(self.SH3 + [-0.1, 0, 0]), 0.95, seg=14, rings=8)

    def done(self, k=1.0):
        m = self.m
        m.grime(1.4, '#3A3430', 0.35)
        if k != 1.0:
            m.deform(lambda P: P * k)
            m.pivots = [tuple(np.array(p) * k) for p in m.pivots]
        B2.advance(m, 0.5)
        B2.ground_clamp(m)
        return m


def plowman():
    skin = flesh('#8AA0B4', grime=0.6)
    parka = cloth('#D8641C', grime=0.5)
    pants = cloth('#3A4454')
    fur = M('#D8CCB4', 0.95, tex=FABRIC, noise=0.2)
    g = glow('#60C8FF', 1.0)
    B = Brute('plowman', skin, pants, parka, w=1.05, glove=M('#3A2E28', 0.7, tex=LEATHER), sleeve=parka)
    m, S = B.m, B.S
    B2.fist(m, B.glove, B.W2, (0.05, -1, -0.6), 1.3, (-1, 0, 0), 600)
    B2.cuff(m, fur, B.W2 + [0, 0.3, 0.18], B.W2, 0.72, 0.4)
    E2.dome(m, YEL, tuple(B.SH2 + [0.2, 0.4, 0]), (1.2, 0.8, 1.2), axis=(0.5, 1, 0), seg=12)
    m.bone(0)
    S.belt(m, M('#3A2E28', 0.7, tex=LEATHER), B.hip + 0.4, B.hip + 0.85, 0.12, 0.14)
    S.belt(m, M('#E8EEF0', 0.3, 0.3, emit=0.2), B.hip + 1.3, B.hip + 1.55, 0.08, 0.1)
    S.belt(m, fur, B.shy + 0.55, B.shy + 1.0, 0.25, 0.3)
    # engine block and exhaust stacks on the back
    m.box(YEL, (0, B.shy - 0.2, 1.6), (2.6, 2.4, 1.3), 0.2)
    hazard(m, YEL, BLK, (0, B.shy - 0.6, 2.27), 2.2, 0.5, 6, rot=(0, 0, 0))
    for s in (-1, 1):
        m.cyl(IRON, (s * 0.9, B.shy + 1.6, 1.7), 0.28, 2.2, seg=10)
        m.cyl(IRON_D, (s * 0.9, B.shy + 2.7, 1.7), 0.36, 0.2, seg=10)
        B2.lamp(m, IRON_D, glow('#FFB030', 1.0), (s * 1.3, B.shy + 1.25, 0.6), (0, 0.3, -1), 0.3)
    p = S.at(0, B.shy - 0.5, 0.1)
    B2.lamp(m, IRON_D, g, p, (0, 0, -1), 0.5, 14)
    B.head(eye='#60C8FF')
    hc = B.hc
    E2.dome(m, cloth('#2E3A4A'), tuple(hc + [0, 0.3, 0.05]), (0.85, 0.8, 0.88), seg=12)
    m.torus(fur, tuple(hc + [0, 0.32, 0.05]), 0.8, 0.16, seg=14, sides=6)
    m.ball(fur, tuple(hc + [0, 1.15, 0.05]), 0.25, seg=8, rings=5)
    B.weapon_arm(g)
    sh = B.SH3
    E2.dome(m, YEL, tuple(sh + [-0.2, 0.4, 0]), (1.3, 0.9, 1.3), axis=(-0.5, 1, 0), seg=12)
    el, wr = sh + [-0.8, -1.7, -0.3], sh + [-0.8, -3.2, -1.2]
    m.beam(IRON, tuple(sh), tuple(el), 0.8)
    m.rod(IRON_L, tuple(sh + [-0.5, 0, 0.3]), tuple(el + [-0.5, 0, 0.3]), 0.16, seg=8)
    joint(m, IRON_D, YEL, tuple(el), 0.6, 1.1)
    m.beam(YEL.dark(0.8), tuple(el), tuple(wr), 0.9)
    # curved plow blade
    with m.at(tuple(wr + [0, -0.6, -0.6]), (0, 15, 0)):
        prof = [(0.3, -1.0), (0.0, -0.5), (-0.1, 0.1), (0.0, 0.7), (0.35, 1.1)]
        G = np.array([[(x, y, -z + 0.12 * x * x) for z, y in prof] for x in np.linspace(-1.9, 1.9, 9)])
        m.shell(YEL, G, 0.15, out=(0, 0, -1), inner=IRON)
        m.box(IRON_L, (0, -1.0, -0.25), (3.8, 0.25, 0.3), 0.05)
        for i in range(5):
            x = -1.4 + i * 0.7
            m.box(BLK, (x, 0.1, 0.02 + 0.12 * x * x - 0.05), (0.3, 1.1, 0.1), rot=(0, -x * 13, 25))
        m.box(IRON_D, (0, 0, 0.5), (1.2, 1.0, 0.9), 0.1)
    snowcap(m, 0.6)
    return B.done(0.98)


def warden():
    skin = flesh('#8A7068', grime=0.8)
    armor = paint('#3A3E48', rough=0.5, wear=0.6)
    red = paint('#9A2420', rough=0.45)
    g = glow('#FF7A1A', 1.0)
    B = Brute('warden', skin, cloth('#2A2C32'), armor, w=1.0, sleeve=armor, glove=IRON_D)
    m, S = B.m, B.S
    B2.fist(m, IRON, B.W2, (0.05, -1, -0.6), 1.35, (-1, 0, 0), 600)
    B2.cuff(m, red, B.W2 + [0, 0.5, 0.3], B.W2, 0.75, 0.7, lip=g)
    E2.dome(m, red, tuple(B.SH2 + [0.2, 0.4, 0]), (1.3, 0.9, 1.3), axis=(0.5, 1, 0), seg=12)
    for i in range(3):
        a = B.SH2 + [0.5 + i * 0.1, 1.0 - i * 0.3, -0.6 + i * 0.6]
        m.spike(IRON_L, tuple(a), tuple(a + [0.6, 0.8, 0]), 0.18, 5)
    m.bone(0)
    S.belt(m, IRON_D, B.hip + 0.4, B.hip + 0.9, 0.12, 0.14)
    # furnace grate in the chest
    p = S.at(0, B.shy - 0.6, 0.05)
    with m.at(tuple(p)):
        m.cyl(IRON_D, (0, 0, 0), 0.95, 0.5, rot=(90, 0, 0), seg=16, bevel=0.1)
        m.cyl(g, (0, 0, -0.26), 0.72, 0.05, rot=(90, 0, 0), seg=16)
        for i in range(-2, 3):
            m.box(IRON_D, (i * 0.28, 0, -0.32), (0.1, 1.5 - abs(i) * 0.25, 0.1))
    for s in (-1, 1):
        m.lathe(red, (s * 0.85, B.shy - 1.6, 1.7), [(0.5, 0), (0.7, 0.3), (0.7, 2.6), (0.5, 3.0), (0.2, 3.2)], seg=12)
        m.cyl(YEL, (s * 0.85, B.shy, 1.7), 0.72, 0.4, seg=12, cap=False)
        m.cyl(g, (s * 0.85, B.shy + 1.75, 1.7), 0.15, 0.4, seg=8)
        hose(m, BLK, (s * 0.85, B.shy + 1.5, 1.6), (s * 1.8, B.shy + 2.2, 0.6), (s * 1.6, B.shy + 0.4, -0.2), 0.14)
    B.head(eye='#FF8A20')
    hc = B.hc
    E2.dome(m, armor, tuple(hc + [0, 0.15, 0.05]), (0.95, 1.0, 1.0), seg=14, prof=((1.05, -0.5), (1.0, 0.2), (0.8, 0.7), (0, 1.0)))
    m.box(g, tuple(hc + [0, 0.08, -0.93]), (1.1, 0.16, 0.12))
    m.box(red, tuple(hc + [0, 1.1, 0.1]), (0.2, 0.5, 1.5), 0.06)
    for i in range(-2, 3):
        m.box(IRON_L, tuple(hc + [i * 0.2, -0.5, -0.95]), (0.08, 0.6, 0.1))
    B.weapon_arm(g)
    sh = B.SH3
    E2.dome(m, red, tuple(sh + [-0.2, 0.4, 0]), (1.35, 0.95, 1.35), axis=(-0.5, 1, 0), seg=12)
    el = sh + [-0.8, -1.8, -0.3]
    m.beam(IRON, tuple(sh), tuple(el), 0.9)
    joint(m, IRON_D, red, tuple(el), 0.65, 1.2)
    with m.at(m=B2.frame(el, (0, -0.55, -1), (0, 1, 0))):
        m.lathe(IRON, (0, 0, 0), [(0.6, -0.4), (0.8, 0), (0.8, 1.6), (0.55, 2.0), (0.5, 2.8), (0.85, 3.5), (0.7, 3.5), (0.4, 3.0)], seg=14,
                mats=[IRON_D, red, IRON, IRON, IRON_D, IRON_D, g])
        m.cyl(g, (0, 3.05, 0), 0.45, 0.1, seg=12)
        for i in range(4):
            m.cyl(g if i % 2 else IRON_D, (0, 2.1 + i * 0.2, 0), 0.62, 0.1, seg=12)
        m.cyl(red, (0, 0.8, 0.95), 0.4, 1.6, seg=10, bevel=0.1)
    return B.done(1.02)


def broodmother():
    skin = flesh('#8A7A96', grime=0.6)
    chit = M('#4A3458', 0.4, tex=LEATHER, noise=0.15, wear=0.4)
    bone = M('#E0D4B8', 0.5)
    g = glow('#E8F040', 1.0)
    B = Brute('broodmother', skin, chit, skin, hip=2.5, w=1.05, boots=chit, sleeve=skin)
    m, S = B.m, B.S
    B2.claw(m, skin, bone, B.W2, (0.05, -1, -0.7), 1.3, (-1, 0, 0))
    E2.dome(m, chit, tuple(B.SH2 + [0.2, 0.4, 0]), (1.2, 0.9, 1.2), axis=(0.5, 1, 0), seg=12)
    m.spike(bone, tuple(B.SH2 + [0.5, 0.9, 0]), tuple(B.SH2 + [1.2, 2.2, 0.3]), 0.25, 6)
    m.bone(0)
    # swollen abdomen studded with eggs
    A = Sculpt(0.12, 0.4)
    A.ball((0, B.shy + 0.2, 2.0), (2.0, 1.9, 1.9)); A.ball((0, B.shy - 1.4, 2.4), (1.5, 1.4, 1.4))
    m.sculpt(flesh('#A88AA0'), A, 1200)
    r = random.Random(9)
    for i in range(16):
        a, e = r.uniform(0, 6.28), r.uniform(-0.2, 1.3)
        d = V(math.cos(a) * math.cos(e), math.sin(e), abs(math.sin(a)) * math.cos(e) * 0.9 + 0.1)
        c = V(0, B.shy + 0.2, 2.0) + d * V(1.95, 1.85, 1.85)
        k = r.uniform(0.35, 0.6)
        E2.glowball(m, tuple(c), (k, k * 1.2, k), '#F4FF80', '#8A7A20', emit=0.5, seg=10, rings=6, focus=tuple(d))
    for i in range(4):
        y = B.hip + 0.9 + i * 0.5
        for s in (-1, 1):
            pts = [S.at(s * x, y - x * 0.25) for x in (0.2, 0.7, 1.2)]
            S.ribbon(m, chit, spline(pts, 3), 0.22, 0.08, 0.5)
    E2.glowball(m, tuple(S.at(0, B.shy - 0.4, 0.1)), (0.6, 0.7, 0.4), '#F4FF80', '#8A7A20', emit=0.7)
    for s in (-1, 1):
        for i in range(2):
            a = V(s * 1.2, B.shy + 0.6 - i * 0.8, 1.0)
            b, c = a + [s * 1.6, 1.8 - i * 0.6, 0.6], a + [s * 2.6, 0.6 - i * 1.2, -0.6]
            m.tube(chit, [a, b, c], [0.3, 0.22, 0.03], seg=8, cap1='tip')
    B.head(eye='#E8F040', jaw=0.9)
    hc = B.hc
    for i in range(5):
        a = (i - 2) * 0.5
        base = hc + [math.sin(a) * 0.6, 0.5, 0.1 + math.cos(a) * 0.2]
        m.spike(chit, tuple(base), tuple(base + [math.sin(a) * 0.9, 1.3 - abs(i - 2) * 0.25, 0.7]), 0.22, 6)
    for s in (-1, 1):
        m.tube(bone, [hc + [s * 0.5, -0.6, -0.5], hc + [s * 0.7, -0.9, -1.1], hc + [s * 0.25, -0.8, -1.5]], [0.16, 0.12, 0.02], seg=6, cap1='tip')
    B.weapon_arm(g)
    sh = B.SH3
    E2.dome(m, chit, tuple(sh + [-0.1, 0.3, 0]), (1.3, 1.0, 1.3), axis=(-0.5, 1, 0), seg=12)
    path = spline([sh, sh + [-1.0, -1.2, 0], sh + [-1.0, -2.6, -0.8], sh + [-0.9, -3.0, -2.4], sh + [-0.7, -2.4, -3.4]], 4)
    rad = np.interp(np.linspace(0, 1, len(path)), [0, 0.3, 0.55, 0.8, 1], [0.8, 0.6, 0.85, 0.4, 0.08]) * (1 + 0.12 * np.sin(np.arange(len(path)) * 2.2))
    m.tube(chit, path, list(rad), seg=12, cap1='tip', mats=[g if i % 4 == 2 else (chit if i % 2 else skin) for i in range(len(path) - 1)])
    return B.done(0.95)


def patientzero():
    skin = flesh('#B8B4C4', grime=0.5)
    gown = cloth('#6A8AA0', grime=0.6)
    g = glow('#C060FF', 1.0)
    B = Brute('patientzero', skin, skin.dark(0.85), skin, hip=2.8, w=0.92, boots=skin.dark(0.7), sleeve=skin)
    m, S = B.m, B.S
    m.blotch('#6A4A8A', 0.5, 1.2, 0.5, 0, [skin])
    m.bone(2)
    B2.claw(m, skin, M('#2A2030', 0.4), B.W2, (0.05, -1, -0.7), 1.35, (-1, 0, 0), n=4, length=1.3)
    B2.cuff(m, IRON, B.W2 + [0, 0.4, 0.25], B.W2, 0.72, 0.5, lip=g)
    m.bone(0)
    S.belt(m, gown, B.hip - 0.3, B.hip + 1.0, 0.12, 0.14)
    strap = M('#4A3A2E', 0.7, tex=LEATHER)
    S.strap(m, strap, (0, B.shy - 0.6, 0), (1, 1.1, 0), 0.4, 0.1)
    S.strap(m, strap, (0, B.shy - 0.6, 0), (-1, 1.1, 0), 0.4, 0.14)
    p = S.at(0, B.shy - 0.6, 0.2)
    E2.glowball(m, tuple(p), (0.6, 0.6, 0.4), '#F0C0FF', '#7020C0', emit=0.9)
    m.torus(IRON_L, tuple(p), 0.68, 0.1, rot=(90, 0, 0), seg=16, sides=6)
    for i in range(6):
        a = i * 1.047
        pts = [S.at(math.cos(a) * r_, B.shy - 0.6 + math.sin(a) * r_) for r_ in (0.6, 1.0, 1.4)]
        S.ribbon(m, g, spline(pts, 3), 0.12, 0.04, 0.8)
    # containment frame and canisters on the back
    for s in (-1, 1):
        m.cyl(g, (s * 1.0, B.shy + 0.4, 1.7), 0.4, 2.6, seg=12)
        for y in (-0.95, 1.75):
            m.cyl(IRON_L, (s * 1.0, B.shy + y, 1.7), 0.52, 0.35, seg=12, bevel=0.08)
        m.beam(IRON, (s * 1.0, B.shy - 1.2, 1.2), (s * 1.0, B.shy + 2.6, 1.4), 0.25)
        hose(m, g, (s * 1.0, B.shy + 1.9, 1.7), (s * 1.2, B.shy + 3.0, 0.8), (s * 0.5, B.shy + 0.9, 0.2), 0.1)
    m.beam(IRON, (-1.4, B.shy + 2.5, 1.4), (1.4, B.shy + 2.5, 1.4), 0.3)
    B.head(eye='#D080FF', jaw=0.9)
    hc = B.hc
    m.torus(IRON_L, tuple(hc + [0, 0.45, 0]), 0.72, 0.1, seg=16, sides=6)
    for i in range(7):
        a = i * 0.9
        base = hc + [math.cos(a) * 0.7, 0.45, math.sin(a) * 0.7]
        tip = base + [math.cos(a) * 0.5, 0.9, math.sin(a) * 0.5]
        m.rod(IRON_L, tuple(base), tuple(tip), 0.06, seg=5)
        m.ball(g, tuple(tip), 0.13, seg=6, rings=4)
    m.box(IRON, tuple(hc + [0, -0.5, -0.9]), (0.9, 0.4, 0.2), 0.06)
    B.weapon_arm(g)
    sh = B.SH3
    el, wr = sh + [-1.0, -1.5, -0.2], sh + [-1.0, -2.5, -1.2]
    m.sculpt(skin, B2.brute_arm(sh + [-0.2, 0, 0], el, wr, 1.5, -1, 0.1), 1100)
    B2.cuff(m, IRON, wr + [0, 0.5, 0.4], wr, 1.0, 1.1, 14, lip=g)
    for i in range(6):
        a = i * 1.047
        c = wr + [math.cos(a) * 0.95, 0.25, math.sin(a) * 0.95 + 0.2]
        m.spike(IRON_L, tuple(c), tuple(c + [math.cos(a) * 0.6, 0, math.sin(a) * 0.6]), 0.18, 5)
    B2.claw(m, skin, M('#2A2030', 0.4), wr, (0, -0.8, -0.8), 1.7, (1, 0, 0), n=4, length=1.2)
    return B.done(0.98)


# ====================================================================== hazards and props

def snowball():
    m = Model('snowball', scale=0.4)
    S = Sculpt(0.1, 0.3)
    S.ball((0, 0, 0), 1.3)
    r = random.Random(2)
    for _ in range(14):
        d = unit(V(r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1)))
        S.ball(tuple(d * 1.05), r.uniform(0.3, 0.5), k=0.2)
    m.sculpt(SNOW, S, 700)
    m.blotch('#A8BCD4', 0.6, 1.5, 0.5)
    for _ in range(8):
        d = unit(V(r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1)))
        m.box(conc('#5A5E66'), tuple(d * 1.3), (0.35, 0.3, 0.3), 0.08, rot=(r.uniform(0, 90), r.uniform(0, 90), 0))
    m.beam(wood(), (-1.5, 0.3, 0.2), (1.6, -0.2, -0.3), 0.2)
    return m


def roller():
    """Chained tire 2.2 m across and 1.4 m wide, axis along X, centred on the origin."""
    m = Model('roller', scale=0.4)
    rub = M('#2A2B2E', 0.85, tex=LEATHER, noise=0.1)
    with m.at((0, 0, 0), (0, 0, 90)):
        m.lathe(rub, (0, 0, 0), [(0.55, -0.7), (0.9, -0.7), (1.02, -0.55), (1.02, 0.55), (0.9, 0.7), (0.55, 0.7)], seg=20)
        m.cyl(YEL, (0, 0, 0), 0.56, 1.3, seg=14)
        m.cyl(IRON_D, (0, 0, 0), 0.25, 1.45, seg=10)
    for i in range(12):
        with m.at((0, 0, 0), (i * 30, 0, 0)):
            if i % 2:
                m.box(IRON_L, (0, 1.04, 0), (1.2, 0.08, 0.12))
                for s in (-1, 1):
                    m.box(IRON_L, (s * 0.71, 0.8, 0), (0.05, 0.45, 0.1))
            else:
                m.box(rub.dark(1.3), (0, 1.04, 0), (1.0, 0.1, 0.25))
                for s in (-1, 1):
                    m.spike(IRON_L, (s * 0.3, 1.05, 0), (s * 0.3, 1.25, 0), 0.08, 4)
    return m


def blastdoor():
    """3.6 m wide, 2.6 m tall, standing on y = 0."""
    m = Model('blastdoor', scale=0.5)
    m.box(steel('#5C6670'), (0, 1.3, 0), (3.6, 2.6, 0.7), 0.08)
    for f, rot in ((1, (0, 0, 0)), (-1, FRONT)):
        hazard(m, YEL, BLK, (0, 2.25, f * 0.36), 3.5, 0.5, 8, rot=rot)
        hazard(m, YEL, BLK, (0, 0.3, f * 0.36), 3.5, 0.4, 8, rot=rot)
        for x in (-1.1, 0, 1.1):
            m.box(steel('#48505A'), (x, 1.25, f * 0.37), (0.95, 1.2, 0.1), 0.05)
            m.box(glow('#FF4030', 0.9), (x, 1.25, f * 0.43), (0.5, 0.12, 0.04))
    m.box(IRON_D, (0, 2.62, 0), (3.6, 0.1, 0.8))
    return m


def doorframe():
    m = Model('doorframe', scale=0.4)
    m.box(conc('#7A7C80'), (0, 1.4, 0), (0.5, 2.8, 1.0), 0.06)
    m.box(YEL, (0, 2.85, 0), (0.56, 0.2, 1.06), 0.04)
    m.ball(M('#FFFFFF', 0.3, emit=1.0, tint=1), (0, 3.05, 0), 0.2, seg=8, rings=5)
    return m


def vent():
    m = Model('vent', scale=0.3)
    m.box(IRON_D, (0, 0.03, 0), (2.5, 0.06, 2.5))
    m.box(glow('#FF6A1A', 0.9), (0, 0.065, 0), (2.1, 0.02, 2.1))
    for i in range(7):
        m.box(IRON, (-0.9 + i * 0.3, 0.1, 0), (0.14, 0.06, 2.2))
    for s in (-1, 1):
        m.box(YEL, (0, 0.08, s * 1.17), (2.5, 0.1, 0.16))
        m.box(YEL, (s * 1.17, 0.08, 0), (0.16, 0.1, 2.5))
    return m


def mine():
    m = Model('mine', scale=0.1)
    m.lathe(paint('#4E6A3A'), (0, 0, 0), [(0.4, 0), (0.4, 0.1), (0.3, 0.2), (0.12, 0.23)], seg=12)
    m.cyl(glow('#FF3020', 1.0), (0, 0.26, 0), 0.09, 0.08, seg=8)
    m.torus(YEL, (0, 0.12, 0), 0.38, 0.03, seg=12, sides=4)
    return m


def flare():
    m = Model('flare', scale=0.25)
    for i in range(3):
        a = i * 2.094 + 0.5
        m.beam(IRON_D, (0, 0.6, 0), (math.cos(a) * 0.7, 0.03, math.sin(a) * 0.7), 0.1)
    m.lathe(paint('#D02A20'), (0, 0.3, 0), [(0.3, 0), (0.34, 0.05), (0.34, 0.3), (0.34, 0.45), (0.34, 0.7), (0.25, 0.78)], seg=12,
            mats=[IRON_D, paint('#D02A20'), M('#F0F0F0', 0.5), paint('#D02A20'), IRON_D])
    m.ball(glow('#FF7040', 1.0), (0, 1.1, 0), (0.24, 0.16, 0.24), seg=10, rings=5)
    return m


def pod():
    m = Model('pod', scale=0.3)
    S = Sculpt(0.07, 0.25)
    S.ball((0, 0.95, 0), (0.75, 0.95, 0.75)); S.ball((0, 0.2, 0), (0.85, 0.35, 0.85))
    m.sculpt(M('#B8B060', 0.35, emit=0.25, tex=SKIN, noise=0.15), S, 600)
    m.blotch('#6A7A20', 0.6, 2.5, 0.5)
    vein = M('#5A3450', 0.5, tex=SKIN)
    for i in range(6):
        a = i * 1.047
        d = V(math.cos(a), 0, math.sin(a))
        m.tube(vein, [d * 1.0 + V(0, 0.05, 0), d * 0.85 + V(0, 0.4, 0), d * 0.78 + V(0, 1.0, 0), d * 0.45 + V(0, 1.7, 0)], [0.14, 0.12, 0.08, 0.02], seg=6, sub=2, cap1='tip')
    E2.glowball(m, (0, 1.82, 0), (0.3, 0.2, 0.3), '#F4FF80', '#8A8A20', emit=0.8)
    B2.ground_clamp(m)
    return m


def rw_mystery():
    m = Model('rw_mystery', scale=0.3)
    g = M('#FFD040', 0.35, 0.3, emit=0.35)
    pts = [(-0.3, 0.22, 0), (-0.25, 0.45, 0), (0, 0.55, 0), (0.27, 0.45, 0), (0.3, 0.22, 0), (0.1, 0.05, 0), (0, -0.1, 0), (0, -0.22, 0)]
    m.tube(g, pts, 0.12, seg=8, sub=3, cap='flat', ref=(0, 0, 1))
    m.ball(g, (0, -0.48, 0), 0.14, seg=10, rings=6)
    return m


def contraband():
    m = Model('contraband', scale=0.4)
    g = glow('#FF30C0', 1.0)
    body = paint('#2E2A36')
    m.box(g, (0, 1.0, 0), (1.8, 1.8, 1.8))
    for x in (-1, 1):
        for y in (-1, 1):
            for z in (-1, 1):
                m.box(body, (x * 0.52, 1.0 + y * 0.52, z * 0.52), (0.96, 0.96, 0.96), 0.1)
    m.prism(g, (0, 1.0, 1.0), [(0, 0.45), (0.45, 0), (0, -0.45), (-0.45, 0)], 0.08)
    return m


def mut_regen():
    m = Model('mut_regen', scale=0.15)
    m.bone(0, E2.HOST_HIP)
    S = Surface(m, E2.HOST_SPINE, E2.HOST_RAD)
    r = random.Random(3)
    for i in range(9):
        t, a = r.uniform(0.35, 0.85), (i * 97) % 360
        k = r.uniform(0.06, 0.11)
        E2.glowball(m, S.at(t, a, 0.03), (k, k, k), '#B0FF90', '#20A040', emit=0.6, seg=7, rings=4, focus=tuple(S.n(t, a)))
    for s in (-1, 1):
        E2.glowball(m, (-0.03 + s * 0.27, 1.08, -0.09), (0.13, 0.11, 0.13), '#B0FF90', '#20A040', emit=0.6, seg=8, rings=5, focus=(0, 1, -0.5))
    return m


def mut_volatile():
    m = Model('mut_volatile', scale=0.15)
    m.bone(0, E2.HOST_HIP)
    S = Surface(m, E2.HOST_SPINE, E2.HOST_RAD)
    red = E2.painted('#D0301E')
    E2.belt(m, S, E2.STRAP, 0.45, 0.55, 0.02)
    E2.belt(m, S, E2.STRAP, 0.7, 0.78, 0.02)
    for s in (-1, 1):
        m.lathe(red, (s * 0.12 - 0.03, 0.66, 0.2), [(0.1, 0), (0.11, 0.03), (0.11, 0.2), (0.11, 0.27), (0.11, 0.42), (0.05, 0.5)], seg=8, mats=[red, red, YEL, red, red])
        m.box(red, (s * 0.13 - 0.03, 0.82, -0.24), (0.12, 0.2, 0.08), 0.02)
    m.tube(E2.STRAP, [(-0.03, 1.1, 0.2), (0.0, 1.3, 0.25), (0.08, 1.4, 0.22)], 0.02, seg=4)
    m.ball(glow('#FFB030', 1.0), (0.08, 1.42, 0.22), 0.07, seg=6, rings=4)
    return m


# ====================================================================== regions
# Shared layout: <r>_road spans z in [-20, 0] with walkways at y = 0.3 over |x| 6.6-7.8;
# <r>_side<k> is a 40 m section placed at x = 16; the ground lies at y = -20.

SNOW = M('#C8D4E2', 0.85, noise=0.05)
GRANITE = conc('#5E6876')
NOSIDE = ('-y', '-z', '+z')


def deck(m, walk, kerb, under):
    for s in (-1, 1):
        m.box(walk, (s * 6.9, 0.1, -10), (2.2, 0.4, 20), skip=NOSIDE)
        m.box(kerb, (s * 5.75, 0.12, -10), (0.5, 0.36, 20), skip=NOSIDE)
        for i in range(8):
            m.box(walk.dark(0.8), (s * 7.0, 0.303, -1.25 - i * 2.5), (2.0, 0.006, 0.06), skip=('-y', '-x', '+x', '-z', '+z'))
    m.box(under, (0, -0.8, -10), (16.4, 1.4, 20), skip=('-z', '+z', '+y'))


def pine(m, p, h, seg=6):
    x, y, z = p
    g = M('#2A4438', 0.9, noise=0.15)
    m.cyl(wood('#4A3628'), (x, y + h * 0.1, z), h * 0.05, h * 0.25, seg=4, cap=False)
    for i in range(3):
        y0, rr = y + h * (0.18 + i * 0.24), h * (0.3 - i * 0.07)
        m.lathe(g, (x, y0, z), [(rr, 0), (rr * 0.6, h * 0.15), (0, h * 0.36)], seg=seg, smooth=30, mats=[g, SNOW], cap=False)


def frost_road():
    m = Model('frost_road', scale=2.0)
    st = paint('#4E6070')
    deck(m, conc('#7C8490'), conc('#98A0AC'), st.dark(0.7))
    r = random.Random(1)
    for s in (-1, 1):
        x = s * 8.1
        m.box(st, (x, 1.6, -10), (0.3, 0.25, 20), skip=('-z', '+z'))
        m.box(SNOW, (x, 1.78, -10), (0.34, 0.12, 20), skip=NOSIDE)
        m.box(st, (x, 0.4, -10), (0.3, 0.2, 20), skip=NOSIDE)
        for i in range(8):
            z = -i * 2.5
            m.beam(st, (x, 0.4 if i % 2 == 0 else 1.6, z), (x, 1.6 if i % 2 == 0 else 0.4, z - 2.5), 0.16)
            m.spike(ICE, (x, 1.5, z - 1.2), (x, 1.5 - r.uniform(0.3, 0.6), z - 1.2), 0.06, 4)
        for i in range(6):
            m.ball(SNOW, (s * 7.75, 0.3, -1.5 - i * 3.4), (0.35, 0.22, r.uniform(1.0, 1.6)), seg=6, rings=3)
        m.box(SNOW, (s * 5.75, 0.33, -10), (0.5, 0.08, 20), skip=NOSIDE)
        m.box(conc('#6A707A'), (s * 5, -11, -10), (2.5, 20, 3), skip=('-y', '+y'))
    m.box(conc('#6A707A'), (0, -2.2, -10), (14, 1.5, 3.4))
    return m


def city_road():
    m = Model('city_road', scale=2.0)
    c = conc('#6A6A70')
    deck(m, conc('#5C5C62'), conc('#7A7A80'), conc('#44444A'))
    prof = [(-0.35, 0), (0.35, 0), (0.3, 0.25), (0.14, 0.5), (0.12, 1.0), (-0.12, 1.0), (-0.14, 0.5), (-0.3, 0.25)]
    for s in (-1, 1):
        for i in range(5):
            m.prism(c.dark(0.9 + 0.05 * (i % 3)), (s * 6.25, 0.28, -2 - i * 4), prof, 3.9)
            m.box(M('#C8A040', 0.4, emit=0.25), (s * 6.11, 1.05, -2 - i * 4), (0.03, 0.12, 0.5))
        m.box(c, (s * 8.1, 0.8, -10), (0.3, 1.0, 20), skip=NOSIDE)
        m.box(IRON, (s * 8.1, 1.6, -10), (0.1, 0.1, 20), skip=('-z', '+z'))
        for i in range(5):
            m.box(IRON, (s * 8.1, 1.45, -2 - i * 4), (0.08, 0.3, 0.08))
        m.cyl(IRON_D, (s * 8.3, 4, -10), 0.14, 8, seg=6)
        m.beam(IRON_D, (s * 8.3, 8, -10), (s * 7.0, 8.4, -10), 0.14)
        m.box(IRON, (s * 6.8, 8.4, -10), (0.9, 0.2, 0.45))
        m.box(conc('#505056'), (s * 4.5, -11.5, -10), (2.2, 19, 2.6), skip=('-y', '+y'))
    m.box(conc('#505056'), (0, -2.2, -10), (14, 1.5, 3))
    return m


def dam_road():
    m = Model('dam_road', scale=2.0)
    c, cd = conc('#8E8A80'), conc('#66645E')
    deck(m, c, conc('#A29E94'), cd)
    rust = M('#7A4A30', 0.75, 0.25, tex=RUST, noise=0.15)
    for s in (-1, 1):
        m.box(c, (s * 8.1, 0.6, -10), (0.5, 0.7, 20), skip=NOSIDE)
        for y in (1.3, 1.7):
            m.box(rust, (s * 8.1, y, -10), (0.1, 0.1, 20), skip=('-z', '+z'))
        for i in range(8):
            m.box(rust, (s * 8.1, 1.3, -1.25 - i * 2.5), (0.1, 0.8, 0.1))
        for i in range(4):
            m.box(cd, (s * 6.25, 0.7, -2.5 - i * 5), (0.5, 0.8, 1.2), skip=('-y',))
        m.box(cd, (s * 6.25, 0.9, -10), (0.2, 0.2, 20), skip=('-z', '+z'))
    G = np.array([[(8.2, -0.1, z), (9.5, -7, z), (13, -21, z)] for z in np.linspace(-20, 0, 6)])
    C = np.array([[rgb('#8A867C') * (0.85 if j % 2 else 1.0) * (1 - i * 0.2) for i in range(3)] for j in range(6)])
    grid(m, G, C, conc('#FFFFFF'), (1, 0.3, 0), 20)
    m.box(cd, (10, -11, -10), (4, 20, 2.4), taper=(0.3, 0.8), shift=(-1.4, 0), skip=('-y',))
    m.box(cd, (-8.1, -11, -10), (0.4, 20, 20), skip=('-z', '+z', '-y', '+y', '+x'))
    return m


def cliff_h(x, z, k):
    """Height of the gorge wall; the ends at |z| = 20 match across variants."""
    base = np.interp(x, [-4, 0, 4, 8, 14, 20, 30], [-21, -8, -1, 1, 8, 14, 22])
    w = math.sin(math.pi * (z + 20) / 40) ** 1.5
    n = float(fbm(np.array([[x / 7, k * 13.0, z / 7]]))[0]) - 0.5
    return base + w * n * 14 * min(1, (x + 4) / 8)


def frost_side(k):
    m = Model(f'frost_side{k}', scale=4)
    xs = [-4, -2, 0, 2, 4, 6, 8, 11, 14, 17, 20, 25, 30]
    zs = np.linspace(-20, 20, 17)
    G = np.array([[(x, cliff_h(x, z, k), z) for x in xs] for z in zs])
    gy, gx = np.gradient(G[..., 1], zs, xs)
    slope = np.hypot(gx, gy)
    t = sstep(1.6, 0.7, slope)[..., None]
    var = (0.9 + 0.2 * fbm(G.reshape(-1, 3) / 3)).reshape(G.shape[:2])[..., None]
    C = (rgb('#56606E') * (1 - t) + rgb('#C4D0DE') * t) * var
    grid(m, G, C, conc('#FFFFFF'), (0, 1, 0), 35)
    r = random.Random(k + 3)
    for i in range((16, 10, 20)[k]):
        x, z = r.uniform(5, 28), r.uniform(-17, 17)
        pine(m, (x, cliff_h(x, z, k) - 0.5, z), r.uniform(5, 9))
    if k == 1:
        y = cliff_h(9, 0, k) - 1
        m.box(wood('#5E4432'), (10, y + 2, 0), (5, 6, 6), skip=('-y',))
        m.prism(SNOW, (10, y + 5, 0), [(-3.3, 0), (3.3, 0), (0, 2.6)], 7)
        m.box(GRANITE, (11, y + 7, 1.5), (0.9, 2.5, 0.9))
        for dz in (-1.5, 1.5):
            rect(m, glow('#E8A050', 0.6), (7.47, y + 3.2, dz), 1.1, 1.1, '-x')
    if k == 2:
        for i in range(5):
            x, z = r.uniform(4, 12), r.uniform(-15, 15)
            mk = m.mark()
            m.ball(GRANITE, (x, cliff_h(x, z, k), z), (2.2, 1.8, 2.0), seg=6, rings=4)
            snowcap(m, 0.9, mk, '#C8D4E2')
    return m


def block(m, x, z, w, d, top, r, base, lit=0.12, step=3.2, win=(1.5, 1.7), y0=-21):
    """Building whose front looks toward -X."""
    m.box(conc(base), (x + w / 2, (top + y0) / 2, z), (w, top - y0, d), skip=('-y',))
    m.box(conc('#303238'), (x + w / 2, top + 0.3, z), (w + 0.4, 0.6, d + 0.4), skip=('-y',))
    warm = [glow('#E8A860', 0.55), glow('#90B0D8', 0.45), glow('#D88A50', 0.5)]
    dark = M('#1C2028', 0.25, 0.4)
    cols = max(1, int(d // 2.8))
    y = max(y0, -12) + 2
    while y < top - 2:
        for i in range(cols):
            q = r.random()
            if q < 0.5 and q > lit:
                continue
            rect(m, r.choice(warm) if q < lit else dark, (x - 0.04, y, z - d / 2 + (i + 0.5) * d / cols), *win, '-x')
        for e in (-1, 1):
            for i in range(int(w // 3.5)):
                if r.random() < lit:
                    rect(m, r.choice(warm), (x + 1.8 + i * 3.5, y, z + e * (d / 2 + 0.04)), *win, '+z' if e > 0 else '-z')
        y += step


def city_side(k):
    m = Model(f'city_side{k}', scale=3)
    r = random.Random(k * 13 + 5)
    cuts = [(-19.5, -7, 6, 19.5), (-19.5, 2, 19.5), (-19.5, -10, 0, 10, 19.5)][k]
    for a, b in zip(cuts, cuts[1:]):
        z, d = (a + b) / 2, b - a - 0.8
        x = r.uniform(-2, 2)
        top = r.uniform(2, 16)
        base = r.choice(['#5A4A46', '#484E5A', '#58544C', '#42464C'])
        block(m, x, z, 14, d, top, r, base)
        if r.random() < 0.6:   # water tank
            tx, tz = x + r.uniform(4, 9), z + r.uniform(-d / 4, d / 4)
            for e in (-1, 1):
                for f in (-1, 1):
                    m.box(IRON_D, (tx + e, top + 1.2, tz + f), (0.2, 2, 0.2))
            m.cyl(wood('#5A4636'), (tx, top + 3.6, tz), 1.6, 3, seg=8)
            m.lathe(IRON_D, (tx, top + 5.1, tz), [(1.8, 0), (0, 1.2)], seg=8)
        else:
            m.box(conc('#6A6C70'), (x + 6, top + 1.2, z), (3, 1.6, 2.5), skip=('-y',))
        if r.random() < 0.7:   # fire escape
            fz = z + r.uniform(-d / 5, d / 5)
            y = top - 4
            while y > -10:
                m.box(IRON_D, (x - 0.7, y, fz), (1.4, 0.12, 4))
                m.box(IRON_D, (x - 1.4, y + 0.9, fz), (0.06, 0.06, 4))
                m.beam(IRON_D, (x - 0.8, y, fz - 1.5), (x - 0.8, y - 3.2, fz + 1.5), 0.1)
                y -= 3.2
    for z in (-10, 10):
        block(m, 16, z, 13, 18, r.uniform(14, 30), r, '#3A3E48', 0.08, 4)
    return m


def dam_side(k):
    m = Model(f'dam_side{k}', scale=3)
    r = random.Random(k + 20)
    rust = M('#7A4A30', 0.75, 0.25, tex=RUST, noise=0.15)
    tank = paint('#8A8C88', wear=0.6)
    # pipe rack shared by every variant
    for i, c in enumerate(('#7A4A30', '#5E6A66', '#8A7A50')):
        m.cyl(paint(c), (0 + i * 1.3, -3, 0), 0.5, 40, rot=(90, 0, 0), seg=8, cap=False)
    m.cyl(rust, (1.3, -1.2, 0), 0.7, 40, rot=(90, 0, 0), seg=8, cap=False)
    for z in (-15, -5, 5, 15):
        for x in (-1, 3.6):
            m.box(IRON, (x, -11, z), (0.5, 20, 0.5), skip=('-y',))
        for y in (-3.7, -2.1):
            m.box(IRON, (1.3, y, z), (5, 0.4, 0.4))
    m.box(IRON_D, (5, 0, 0), (2, 0.2, 40), skip=('-z', '+z'))
    m.box(M('#A88A30', 0.6), (4.1, 1.1, 0), (0.08, 0.08, 40), skip=('-z', '+z'))
    for z in range(-18, 20, 6):
        m.box(IRON, (4.1, 0.55, z), (0.08, 1.1, 0.08))
    if k == 0:
        for z, h in ((-9, 6), (10, 1)):
            m.cyl(tank, (15, (h - 21) / 2, z), 7, h + 21, seg=14)
            m.lathe(tank.dark(0.8), (15, h, z), [(7, 0), (4, 1.5), (0, 2)], seg=14, cap=False)
            m.cyl(rust, (15, h - 3, z), 7.05, 1, seg=14, cap=False)
    elif k == 1:
        for i, z in enumerate((-12, -2, 8)):
            h = (14, 8, 18)[i]
            m.cyl(paint('#7C8084'), (12 + i * 3, (h - 21) / 2, z), 2.2, h + 21, seg=10)
            m.ball(paint('#7C8084'), (12 + i * 3, h, z), (2.2, 1.2, 2.2), seg=10, rings=4)
            for y in range(-6, h, 6):
                m.cyl(IRON_D, (12 + i * 3, y, z), 3.2, 0.3, seg=10)
            m.ball(glow('#D04030', 0.8), (12 + i * 3, h + 1.4, z), 0.4, seg=6, rings=4)
        m.cyl(rust, (15, 4, -2), 0.5, 22, rot=(90, 0, 0), seg=6)
    else:
        m.box(conc('#6E6A62'), (16, -9, 0), (14, 24, 26), skip=('-y',))
        m.prism(rust, (16, 3, 0), [(-7.5, 0), (7.5, 0), (0, 4)], 27)
        for z in range(-10, 12, 5):
            rect(m, glow('#D87830', 0.6) if r.random() < 0.6 else M('#1C1C1C'), (8.95, -1, z), 3, 3, '-x')
        for z in (-8, 8):
            m.cyl(rust, (20, 8, z), 1.2, 14, seg=8)
            m.cyl(glow('#E07020', 0.8), (20, 15, z), 1.0, 0.2, seg=8)
    return m


def peak(k):
    m = Model(f'frost_far{k}', scale=20)
    r = np.random.default_rng(30 + k)
    h, w, n = (95, 70, 110, 60)[k], (60, 70, 55, 75)[k], 11
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    jit = r.uniform(0.7, 1.25, n)
    lean = r.uniform(-10, 10)
    ring = lambda t, s: np.stack([lean * t + np.cos(a) * w * s * jit * r.uniform(0.9, 1.1, n), h * t + r.uniform(-5, 5, n) * (t > 0) - 3, np.sin(a) * w * s * jit], 1)
    R = [ring(0, 1), ring(0.3, 0.68), ring(0.5, 0.48), ring(0.75, 0.26)]
    cols = ['#4E5A6A', '#66728A', '#AEBBCC', '#D4DEEA']
    mat = M('#FFFFFF', 0.9)
    for i in range(3):
        o = (R[i] - [lean * 0.5, 0, 0]) * [1, 0, 1]
        grid(m, [R[i], R[i + 1]], np.array([[rgb(cols[i])] * n, [rgb(cols[i + 1])] * n]), mat, o, 0, True)
    fan(m, R[3], (lean, h, 0), rgb(cols[3]), rgb('#E0E8F2'), mat)
    return m


def skyscraper(k):
    m = Model(f'city_far{k}', scale=10)
    r = random.Random(50 + k)
    h, w = (100, 75, 110, 60)[k], (22, 28, 18, 30)[k]
    body = M('#343A48', 0.8)
    tiers = [(w, 0, h * 0.6), (w * 0.75, h * 0.6, h * 0.85), (w * 0.5, h * 0.85, h)] if k % 2 == 0 else [(w, 0, h * 0.9), (w * 0.6, h * 0.9, h)]
    for ww, y0, y1 in tiers:
        m.box(body, (0, (y0 + y1) / 2, 0), (ww, y1 - y0, ww), skip=('-y',))
        for _ in range(int((y1 - y0) / 2.2)):
            c = glow(r.choice(['#E8B070', '#98B8E0', '#E8B070']), 0.7)
            u, y = r.uniform(-ww * 0.42, ww * 0.42), r.uniform(y0 + 3, y1 - 2)
            rect(m, c, (u, y, ww / 2 + 0.1), 2.4, 1.8)
            rect(m, c, (u, y, -ww / 2 - 0.1), 2.4, 1.8, '-z')
            rect(m, c, (ww / 2 + 0.1, y, u), 2.4, 1.8, '+x')
            rect(m, c, (-ww / 2 - 0.1, y, u), 2.4, 1.8, '-x')
    m.box(body, (0, h + 6, 0), (1, 12, 1))
    m.box(glow('#E03020', 1.0), (0, h + 12.5, 0), (2, 2, 2))
    return m


def plant(k):
    m = Model(f'dam_far{k}', scale=10)
    c = M('#7A746C', 0.9, noise=0.1)
    fire = glow('#E07028', 0.8)
    if k == 0:
        m.lathe(c, (0, 0, 0), [(26, 0), (19, 25), (16, 45), (18, 65)], seg=16, cap=False)
        m.cyl(M('#2A2624'), (0, 62, 0), 17, 1, seg=16)
    elif k == 1:
        m.lathe(c, (0, 0, 0), [(6, 0), (4, 90)], seg=10)
        for y in (60, 75):
            m.cyl(M('#8A3A2E'), (0, y, 0), 5.0 - (y - 60) * 0.02, 6, seg=10, cap=False)
        m.lathe(fire, (0, 90, 0), [(3.5, 0), (2, 6), (0, 12)], seg=8)
        m.lathe(c.dark(0.8), (14, 0, 6), [(3, 0), (2.5, 55)], seg=8)
    elif k == 2:
        m.box(c.dark(0.85), (0, 15, 0), (70, 30, 36), skip=('-y',))
        for i in range(5):
            m.prism(c.dark(0.7), (-28 + i * 14, 30, 0), [(-7, 0), (7, 0), (7, 10)], 36)
            for e in (-1, 1):
                rect(m, fire, (-28 + i * 14, 14, e * 18.1), 8, 8, '+z' if e > 0 else '-z')
        m.cyl(c, (25, 30, -10), 4, 60, seg=8)
    else:
        m.cyl(M('#6E5A4C', 0.8), (0, 18, 0), 22, 36, seg=16)
        for i in range(12):
            a = i * math.pi / 6
            m.box(M('#3A3634'), (math.cos(a) * 23.5, 25, math.sin(a) * 23.5), (1.2, 50, 1.2))
        for y in (25, 48):
            m.torus(M('#3A3634'), (0, y, 0), 23.5, 0.7, seg=16, sides=3)
        m.box(fire, (0, 50, 23.5), (2, 2, 2))
    return m


def ridge(reg, k):
    m = Model(f'{reg}_hill{k}', scale=20)
    r = random.Random(70 + k)
    if reg == 'city':
        x = -200
        while x < 200:
            w, h = r.uniform(10, 24), r.uniform(8, 34) * math.sin(math.pi * (x + 215) / 430) + 4
            z = r.uniform(-20, 20)
            m.box(M('#2C303C', 0.9), (x, h / 2 - 4, z), (w, h + 8, 16), skip=('-y',))
            for _ in range(3):
                rect(m, glow('#D8A060', 0.6), (x + r.uniform(-w / 3, w / 3), r.uniform(2, h), z + 8.2), 2.5, 2)
            x += w * 0.9
        return m
    N, R = 40, 7
    ph = [r.uniform(0, 6) for _ in range(3)]
    u = np.linspace(0, 1, N + 1)[:, None]
    v = np.linspace(-1, 1, R + 1)[None]
    env = np.sin(u * math.pi) ** 0.7
    amp = 60 if reg == 'frost' else 32
    top = env * amp * (1 + 0.35 * np.sin(u * 11 + ph[0]) + 0.2 * np.sin(u * 27 + ph[1]) + 0.1 * np.sin(u * 53 + ph[2]))
    X = np.broadcast_to((u - 0.5) * 400, (N + 1, R + 1))
    Z = np.broadcast_to(v * 70, X.shape)
    n = fbm(np.stack([X, np.full_like(X, k * 50.), Z], -1).reshape(-1, 3) / 30).reshape(X.shape)
    Y = top * np.maximum(0, 1 - np.abs(v)) ** 1.2 * (0.85 + 0.4 * n) - 4
    lo, hi = (('#56627A', '#D0DAE8') if reg == 'frost' else ('#3E3834', '#6A5E54'))
    t = sstep(0.35, 0.6, (Y + 4) / amp + (n - 0.5) * 0.5)[..., None]
    grid(m, np.stack([X, Y, Z], -1), rgb(lo) * (1 - t) + rgb(hi) * t, M('#FFFFFF', 0.9), (0, 1, 0), 30 if reg == 'frost' else 60)
    if reg == 'dam':
        for i in range(6):
            m.box(glow('#D86828', 0.8), (r.uniform(-120, 120), r.uniform(2, 8), 58), (6, 3, 3))
    return m


def landmark(reg):
    m = Model(f'{reg}_landmark', scale=4)
    if reg == 'frost':
        st, stone = paint('#4E6070'), conc('#6E7684')
        for s in (-1, 1):
            m.box(stone, (s * 12, 6, 0), (4, 54, 5), taper=(0.7, 0.8), skip=('-y',))
            for y in (0, 12, 24):
                m.box(stone.dark(1.1), (s * 12, y, 0), (4.6, 1, 5.6))
                m.box(SNOW, (s * 12, y + 0.7, 0), (4.4, 0.4, 5.4), skip=('-y',))
            m.lathe(SNOW, (s * 12, 33, 0), [(2.4, 0), (0, 5)], seg=4, smooth=0)
            for e in (-1, 1):
                m.tube(IRON_D, [(s * 12, 32, 0), (s * 11, 18, e * 14), (s * 10.5, 8, e * 28), (s * 10, 2, e * 40)], 0.25, seg=5, cap=None)
        B2.girder(m, st, (-11, 28, 0), (11, 28, 0), 1.5, 1.5, 8, 0.5, 0.3)
        m.box(SNOW, (0, 29.9, 0), (22, 0.4, 3.2))
    elif reg == 'city':
        c = conc('#62626A')
        m.box(c, (0, 26.5, 0), (120, 2.5, 12))
        for e in (-1, 1):
            m.box(c.dark(1.15), (0, 28.3, e * 5.8), (120, 1.2, 0.5))
        for x in (-40, -13, 13, 40):
            m.box(c.dark(0.85), (x, 1.5, 0), (4, 45, 5), skip=('-y',))
            m.box(c.dark(0.9), (x, 24.5, 0), (5, 1.6, 11))
        m.box(paint('#2E5A44'), (0, 31, 6), (10, 4, 0.3))
        for i in range(3):
            rect(m, M('#C8CCD0', 0.5, emit=0.1), (-1, 32 - i, 6.2), 6 - i, 0.4)
        m.box(glow('#E04030', 1.0), (8, 29.5, 5), (1, 0.6, 0.6)); m.box(glow('#3060E0', 1.0), (9.2, 29.5, 5), (1, 0.6, 0.6))
    else:
        y = paint('#A8842E', wear=0.6)
        for s in (-1, 1):
            for e in (-1, 1):
                m.beam(y, (s * 12, -21, e * 6), (s * 12, 27, e * 3), 1.4)
            for h in (0, 12):
                m.beam(y, (s * 12, h, -5), (s * 12, h, 5), 0.8)
                m.beam(y.dark(0.8), (s * 12, h, -5), (s * 12, h + 12, 4), 0.5)
            m.box(M('#B8BCC0', 0.8, tex=FABRIC), (s * 12, 4, 0), (3, 6, 8))
            m.box(glow('#E0A030', 0.9), (s * 12, 7.5, 4), (1, 1, 1))
        for e in (-1, 1):
            m.box(y, (0, 28, e * 3), (34, 2.6, 1.6))
            hazard(m, YEL, BLK, (0, 28, e * 3.82), 20, 1.4, 14, rot=(0, 0, 0) if e > 0 else FRONT, depth=0.05)
        m.box(paint('#7A3A2E'), (4, 30.8, 0), (6, 3, 8))
        m.box(conc('#8A8C90'), (-8, 25.6, 3), (3, 2.4, 3))
        rect(m, glow('#E8C080', 0.6), (-8, 25.8, 4.55), 2.2, 1.2)
    return m


def prop(reg, k):
    m = Model(f'{reg}_prop{k}', scale=0.5)
    r = random.Random(k)
    if reg == 'frost':
        if k == 0:
            for i in range(3):
                m.ball(SNOW, (0, 0.1, -0.8 + i * 0.8), (0.5, 0.4 + 0.15 * (i % 2), 0.7), seg=8, rings=4)
        elif k == 1:
            m.box(wood(), (0, 0.45, -0.5), (0.9, 0.9, 0.9), 0.04)
            m.box(wood('#6A4E36'), (0, 0.4, 0.6), (0.8, 0.8, 0.8), 0.04, rot=(0, 10, 0))
            m.box(wood(), (0, 1.2, -0.5), (0.6, 0.6, 0.6), 0.04)
            snowcap(m, 0.95, 0, '#C8D4E2')
        elif k == 2:
            for i in range(8):
                m.cyl(paint('#C8502A') if i % 2 else M('#D0D0D0'), (0, 0.2 + i * 0.4, 0), 0.06, 0.4, seg=6, cap=False)
            m.ball(SNOW, (0, 0, 0), (0.4, 0.25, 0.4), seg=6, rings=3)
        elif k == 3:
            for j in range(3):
                for i in range(3 - (j == 2)):
                    U2_bag(m, (0, 0.15 + j * 0.27, -0.9 + i * 0.9 + (0.45 if j == 2 else 0)))
            snowcap(m, 0.9, 0, '#C8D4E2')
        else:
            pine(m, (0, 0, 0), 1.8 + 0.0, 7)
            m.deform(lambda P: P * [1, 1.5, 1])
    elif reg == 'city':
        if k == 0:
            m.cyl(M('#6A4030', 0.7, 0.3, tex=RUST), (0, 0.5, 0), 0.38, 1.0, seg=10)
            m.cyl(glow('#FF7A20', 1.0), (0, 1.0, 0), 0.33, 0.04, seg=10)
            for i in range(3):
                m.spike(glow('#FFA030', 1.0), (r.uniform(-0.15, 0.15), 1.0, r.uniform(-0.15, 0.15)), (0, 1.5 + i * 0.15, 0), 0.16, 5)
        elif k == 1:
            m.cyl(IRON_D, (0, 1.5, 0), 0.08, 3, seg=6)
            m.box(paint('#8A7428'), (0.1, 2.7, 0), (0.35, 1.0, 0.4), 0.04)
            for i in range(3):
                m.cyl(BLK if i else glow('#C03020', 0.6), (0.29, 2.4 + i * 0.3, 0), 0.11, 0.04, rot=(0, 0, 90), seg=8)
        elif k == 2:
            m.prism(conc('#80808A'), (0, 0, 0), [(-0.35, 0), (0.35, 0), (0.3, 0.25), (0.14, 0.5), (0.12, 1.0), (-0.12, 1.0), (-0.14, 0.5), (-0.3, 0.25)], 2.8)
        elif k == 3:
            m.box(paint('#34504A'), (0, 1.0, 0), (0.9, 2.0, 2.4), 0.04)
            m.box(IRON_D, (0.05, 2.1, 0), (1.0, 0.15, 2.7))
            rect(m, glow('#D8B080', 0.4), (0.46, 1.3, 0), 1.8, 0.8, '+x')
        else:
            m.box(paint('#9A7A2A'), (0, 0.5, -0.4), (0.9, 1.0, 1.6), 0.06)
            m.cyl(IRON, (0, 1.4, 0.9), 0.05, 2.8, seg=5)
            m.box(IRON_D, (0, 2.9, 0.9), (0.3, 0.4, 0.8))
            rect(m, glow('#F0E0C0', 1.0), (0.16, 2.9, 0.9), 0.7, 0.3, '+x')
    else:
        if k == 0:
            for e in (-1, 1):
                m.box(IRON_L, (-0.4, 1.2, e), (0.1, 2.4, 0.1))
                m.box(M('#B0B8B0', 0.6, tex=FABRIC), (0, 1.2, e), (0.9, 2.2, 0.04))
            m.box(paint('#A89A30'), (0, 2.45, 0), (1.0, 0.15, 2.2))
            m.cyl(IRON, (0, 2.3, 0), 0.2, 0.1, seg=8)
        elif k == 1:
            for e in (-1.4, 0, 1.4):
                m.box(IRON, (0, 1.0, e), (0.1, 2.0, 0.1))
            m.box(M('#A8A890', 0.8, tex=FABRIC, noise=0.1), (0, 1.05, 0), (0.04, 1.7, 2.8))
            hazard(m, YEL, BLK, (0.04, 1.1, 0), 2.6, 0.35, 7, rot=(0, 90, 0))
        elif k == 2:
            for i, (y, z) in enumerate(((0.5, -0.8), (0.5, 0), (0.5, 0.8), (1.5, -0.4))):
                m.cyl(paint('#A08A2A' if i % 2 else '#5A6A50'), (0, y, z), 0.36, 1.0, seg=10)
                m.cyl(BLK, (0, y, z), 0.37, 0.15, seg=10, cap=False)
        elif k == 3:
            rust = M('#7A4A30', 0.75, 0.25, tex=RUST)
            m.cyl(rust, (0, 0.4, 0), 0.3, 3, rot=(90, 0, 0), seg=10)
            m.cyl(rust, (0, 0.9, 0), 0.15, 0.8, seg=8)
            m.torus(paint('#9A3028'), (0, 1.35, 0), 0.4, 0.05, seg=12, sides=4)
            m.box(paint('#9A3028'), (0, 1.35, 0), (0.8, 0.05, 0.06)); m.box(paint('#9A3028'), (0, 1.35, 0), (0.06, 0.05, 0.8))
        else:
            m.box(conc(), (0, 0.25, 0), (0.8, 0.5, 0.8))
            m.cyl(IRON, (0, 2.5, 0), 0.1, 4.5, seg=6)
            m.box(IRON_D, (0.1, 4.8, 0), (0.3, 0.6, 1.6))
            for e in (-0.4, 0.4):
                rect(m, glow('#F0D8B0', 1.0), (0.26, 4.8, e), 0.6, 0.45, '+x')
    return m


def U2_bag(m, p):
    sandbag(m, cloth('#8A8068'), p, (0.95, 0.32, 0.6), 90, 6)


def fit(m, k):
    m.deform(lambda P: P * k)
    m.pivots = [tuple(float(c) * k for c in p) for p in m.pivots]
    return m


MODELS = []
for w in ICONS:
    MODELS += [(f'soldier_{w}', (lambda w=w: W2.armed(w)), (0.4, 10)),
               (f'soldier_{w}_lod', (lambda w=w: W2.armed(w, True)), (0.4, 8)),
               (f'rw_{w}', (lambda w=w: W2.reward(w, *ICONS[w])), W2.FLOAT)]
for n, fn, k in (('leaper', leaper, 0.9), ('burrower', burrower, 0.85), ('mender', mender, 0.9), ('carrier', carrier, 0.85)):
    MODELS += [(n, (lambda fn=fn, k=k: fit(fn(), k)), (0.4, 8)), (n + '_lod', (lambda fn=fn, k=k: fit(fn(True), k)), (0.4, 8))]
MODELS += [('mut_regen', mut_regen, (0.3, 8, False)), ('mut_volatile', mut_volatile, (0.3, 8, False))]
MODELS += [('hero_engineer', hero_engineer, (0.4, 10)), ('veh_drone', veh_drone, (0.4, 10, False))]
MODELS += [(f.__name__, f, (1.8, 12)) for f in (plowman, warden, broodmother, patientzero)]
MODELS += [(f.__name__, f, (0.5, 8, False)) for f in (disc_proj, snowball, roller, rw_mystery)]
MODELS += [(f.__name__, f, (0.5, 8)) for f in (blastdoor, doorframe, vent, mine, flare, pod, contraband)]
for reg, road, side, far in (('frost', frost_road, frost_side, peak), ('city', city_road, city_side, skyscraper), ('dam', dam_road, dam_side, plant)):
    MODELS.append((f'{reg}_road', road, None))
    MODELS += [(f'{reg}_side{k}', (lambda f=side, k=k: f(k)), None) for k in range(3)]
    MODELS += [(f'{reg}_far{k}', (lambda f=far, k=k: f(k)), None) for k in range(4)]
    MODELS += [(f'{reg}_hill{k}', (lambda r=reg, k=k: ridge(r, k)), None) for k in range(2)]
    MODELS.append((f'{reg}_landmark', (lambda r=reg: landmark(r)), None))
    MODELS += [(f'{reg}_prop{k}', (lambda r=reg, k=k: prop(r, k)), (0.5, 8)) for k in range(5)]


if __name__ == '__main__':
    want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    out, bad = [], 0
    for name, fn, ao in MODELS:
        if want and not any(name.startswith(w) for w in want):
            continue
        t = time.time()
        try:
            m = fn()
            assert m.name == name, m.name
            if ao:
                dist, rays, ground, strength = tuple(ao) + (12, True, 0.75)[len(ao) - 1:]
                m.bake_ao(dist, rays, strength, ground)
            out.append(m)
            print(f'{name} {time.time() - t:.1f}s', flush=True)
        except Exception:
            bad += 1
            print('FAIL', name, traceback.format_exc(), flush=True)
    if bad:
        sys.exit(1)
    save(out, os.environ.get('OUT') or OUT)
