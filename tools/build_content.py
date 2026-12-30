#!/usr/bin/env python3
"""Authoring script for Content/content.json.

The game and the harness read only the JSON. This script is a convenience for
laying out the handcrafted stages; edit either, but rerunning it overwrites the JSON.
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

rules = dict(tickRate=60, roadHalfWidth=5.5, advanceSpeed=7.0, steerSpeed=16.0, maxBodies=120,
             bodySpacing=0.62, maxSquadHalfWidth=1.9, spawnAhead=95, activateAhead=34,
             firepowerExponent=0.8, maxProjectilesPerSecond=110, barrelContactLoss=0.5,
             scorePerSoldier=20, scorePerKill=2, scorePerBarrel=50, scorePerDodge=100,
             dodgeBoost=1.5, dodgeBoostTime=2.5)

weapons = [
    dict(id="rifle", name="Assault Rifle", kind="bullet", damage=1, fireRate=4, range=28, speed=60,
         spread=0.4, splash=0, knockback=1.2, maxStreams=90, structureMultiplier=1.0, levelBonus=0.35),
    dict(id="minigun", name="Minigun", kind="bullet", damage=0.65, fireRate=10, range=27, speed=70,
         spread=1.6, splash=0, knockback=0.8, maxStreams=110, structureMultiplier=1.0, levelBonus=0.3),
    dict(id="rocket", name="Rocket Launcher", kind="rocket", damage=9, fireRate=0.8, range=32, speed=34,
         spread=0.8, splash=2.4, knockback=5, maxStreams=14, structureMultiplier=1.0, levelBonus=0.3),
]

enemies = [
    dict(id="shambler", name="Shambler", behavior="shambler", hp=6, speed=2.4, radius=0.36, homing=1.3,
         cost=1, mass=1, scale=1.0),
    dict(id="sprinter", name="Sprinter", behavior="sprinter", hp=4, speed=5.5, radius=0.32, homing=2.2,
         cost=1, mass=0.8, weave=3.0, scale=0.95),
    dict(id="bloater", name="Bloater", behavior="bloater", hp=45, speed=2.0, radius=0.7, homing=1.2,
         cost=5, mass=4, blastRadius=3.6, blastDamage=30, scale=1.6),
]


L, R = -2.75, 2.75
WDPS = {w["id"]: w["damage"] * w["fireRate"] for w in weapons}
EHP = {e["id"]: e["hp"] for e in enemies}


def nice(v):
    v = max(1, v)
    step = 1 if v < 30 else 5 if v < 200 else 10 if v < 1000 else 50 if v < 5000 else 100
    return int(max(step, round(v / step) * step))


def add(x, v, w=5.2, **k): return dict(x=x, width=w, add=int(v), **k)
def mult(x, v, w=5.2, **k): return dict(x=x, width=w, mult=v, **k)


def boss(bid, name, phases, **k):
    # Base numbers assume 1000 dps; each stage scales them with hpScale.
    return dict(id=bid, name=name, hp=1000 * k.get("secs", 30), radius=2.6, engageDistance=22, minDistance=10,
                crushPerSecond=k.get("crush", 0.06), armHP=1000 * 5, armOffset=2.9, armRadius=1.1,
                armBreakDamage=0.1, summonScale=2.0, phases=phases)


def slam(w=1.5, r=1.4, loss=0.5, lanes=1, width=3.4):
    return dict(kind="slam", windup=w, recover=r, width=width, lanes=lanes, loss=loss, needsArm=True)
def sweep(w=1.6, r=1.4, loss=0.5): return dict(kind="sweep", windup=w, recover=r, loss=loss)
def summon(n, e="shambler", r=1.2): return dict(kind="summon", windup=0.7, recover=r, enemy=e, count=n)
def dropg(a, b, r=1.5):
    return dict(kind="dropGates", windup=0.5, recover=r,
                gates=[add(L, a), dict(x=R, width=5.2, add=0, perPoint=round(1000 * 1.2 / b, 1), max=b)])
def dropb(**rw): return dict(kind="dropBarrel", windup=0.5, recover=1.5, hp=1100, reward=rw)


foreman = boss("foreman", "The Foreman", [
    dict(below=1.0, speed=0.22, attacks=[slam(1.7, 1.6, 0.45), summon(30), dropg(8, 16), slam(1.6, 1.5, 0.45), sweep(1.8, 1.6, 0.4)]),
    dict(below=0.5, speed=0.3, attacks=[sweep(1.6, 1.3, 0.45), summon(40), dropb(troops=15), slam(1.5, 1.2, 0.5)]),
], secs=18)
wrecker = boss("wrecker", "The Wrecker", [
    dict(below=1.0, speed=0.2, attacks=[slam(1.5, 1.3), summon(50), dropg(12, 25), slam(1.4, 1.2), sweep(1.6, 1.3)]),
    dict(below=0.65, speed=0.28, attacks=[summon(20, "sprinter"), slam(1.4, 1.0, 0.55, 2, 3.0), dropb(damage=0.25),
                                          sweep(1.5, 1.1), dropg(15, 30), summon(60)]),
    dict(below=0.3, speed=0.4, attacks=[sweep(1.3, 0.9, 0.55), slam(1.2, 0.8, 0.6, 2, 3.0), summon(70),
                                        dropg(20, 35, 1.0), sweep(1.2, 0.9, 0.55)]),
], secs=28, crush=0.08)


class Stage:
    """Handcrafted layout. `n` tracks the squad a decent player is expected to have,
    and prices are expressed in seconds of that squad's fire."""

    def __init__(self, diff=1.0, **kw):
        self.d = dict(kw, events=[])
        self.z = 0.0
        self.n = float(kw["startSquad"])
        self.w = kw["startWeapon"]
        self.m = 1.0
        self.diff = diff

    def dps(self):
        base = WDPS["rifle"] + (WDPS[self.w] - WDPS["rifle"]) * 0.85
        return (self.n ** rules["firepowerExponent"]) * base * (1 + (self.m - 1) * 0.85)
    def go(self, dz): self.z += dz; return self
    def ev(self, dz=0, **k): self.d["events"].append(dict(at=round(self.z + dz, 1), **k)); return self

    def gates(self, *g, gain=None):
        self.z += 4
        self.ev(kind="gates", gates=list(g))
        best = 0
        for q in g:
            if "mult" in q: v = self.n * (q["mult"] - 1)
            elif "perPoint" in q: v = q["add"] + (q["max"] - q["add"]) * 0.7
            else: v = q["add"]
            best = max(best, v)
        self.n += (gain if gain is not None else best) * 0.9
        return self

    def deep(self, x, lo, hi, secs=2.4, w=5.2):
        """Shootable gate that needs `secs` seconds of fire to max out."""
        return dict(x=x, width=w, add=lo, perPoint=round(self.dps() * secs * self.diff / (hi - lo), 2), max=hi)

    def barrel(self, x, secs, style="drum", dz=0, take=True, **reward):
        self.ev(dz, kind="barrel", x=x, hp=nice(self.dps() * secs * self.diff * 0.75), style=style, reward=reward)
        if take:
            if "troops" in reward: self.n += reward["troops"] * 0.9
            if "weapon" in reward:
                if reward["weapon"] == self.w: self.m += 0.3
                else: self.w = reward["weapon"]
            self.m += reward.get("damage", 0) + reward.get("fireRate", 0)
        return self

    def bomb(self, x, dz=0):
        return self.ev(dz, kind="barrel", x=x, hp=nice(self.dps() * 0.3), style="bomb", reward=dict(blast=nice(self.dps() * 0.4)))

    def horde(self, n, secs, enemy="shambler", x=0, w=10, dz=0, depth=None):
        if dz == 0: self.z += 6
        depth = depth or max(2, n / (w * 1.7))
        total = self.dps() * secs * self.diff * (1.3 if self.w == "rocket" else 1.0)
        hp = max(0.5, round(total / n / EHP[enemy], 2))
        return self.ev(dz, kind="horde", enemy=enemy, count=n, x=x, width=w, depth=round(depth, 1), hpScale=hp)

    def boss(self, b, scale=1.0):
        return self.ev(kind="boss", boss=b, hpScale=round(self.dps() / 1000 * scale, 3))

    def out(self, par=1.0):
        self.d["events"].sort(key=lambda e: e["at"])
        self.d["par"] = par
        return self.d


def stage1():
    s = Stage(0.8, id="toll-plaza", name="Toll Plaza", subtitle="Harbor Span · Approach", startSquad=3,
              startWeapon="rifle", hint="Drag anywhere to steer. Shoot red gates to flip them.")
    s.go(22).gates(add(L, 5), add(R, -2))
    s.go(28).barrel(2.2, 1.6, "tires", weapon="rifle")
    s.go(20).horde(12, 1.6, w=6)
    s.go(26).gates(s.deep(L, -4, 12), add(R, 5))
    s.go(28).barrel(3.8, 2.0, "tires", weapon="minigun").barrel(-3.8, 1.8, take=False, troops=6)
    s.go(22).horde(40, 2.6, w=9)
    s.go(30).gates(mult(L, 2), add(R, 10))
    s.go(28).barrel(-2.4, 2.2, damage=0.2)
    s.go(20).horde(60, 3.0)
    s.go(32).gates(add(L, 12), s.deep(R, -15, 30))
    s.go(28).barrel(-3.8, 2.2, "tires", weapon="rocket").barrel(3.8, 2.0, take=False, troops=15)
    s.go(22).horde(90, 3.2)
    s.horde(2, 0.6, "bloater", w=6, depth=2, dz=5)
    s.go(34).gates(s.deep(L, -20, 35), mult(R, 1.4))
    s.go(28).barrel(3.8, 2.2, fireRate=0.2).barrel(-3.8, 2.0, take=False, troops=20)
    s.go(22).horde(120, 3.6, w=10.5)
    s.bomb(0, dz=5)
    s.go(36).gates(add(L, 25), s.deep(R, -10, 40))
    s.go(28).barrel(-3.8, 2.0, troops=25).barrel(3.8, 2.2, "tires", take=False, weapon="rocket")
    s.go(22).horde(150, 4.0, w=10.5)
    s.horde(3, 0.8, "bloater", w=8, depth=2, dz=6)
    s.go(38).gates(mult(L, 1.3), add(R, 30))
    s.go(30).boss("foreman", 1.3)
    return s.out(par=5200)


def stage2():
    s = Stage(0.95, id="midspan", name="Midspan", subtitle="Harbor Span · Cable Run", startSquad=4, startWeapon="rifle")
    s.go(24).gates(add(L, -2), s.deep(R, 1, 10, 2.0))
    s.go(28).barrel(-2.4, 1.8, "tires", weapon="minigun").barrel(2.4, 1.6, take=False, troops=5)
    s.go(20).horde(20, 2.0, w=7)
    s.horde(5, 0.5, "sprinter", w=8, dz=8)
    s.go(30).gates(mult(L, 2), add(R, 8))
    s.go(26).barrel(3.2, 1.8, troops=10)
    s.horde(30, 1.0, x=-2, w=6, dz=14)
    s.go(30).gates(s.deep(L, -12, 25), add(R, 10))
    s.go(28).barrel(-3.8, 2.2, "tires", weapon="rocket").barrel(3.8, 2.0, take=False, damage=0.25)
    s.go(20).horde(12, 0.8, "sprinter")
    s.horde(80, 2.8, dz=8)
    s.go(38).gates(add(-3.7, 15, w=3.5), s.deep(0, -20, 40, 2.8, w=3.5), mult(3.7, 1.3, w=3.5))
    s.go(28).barrel(3.8, 2.0, troops=20).barrel(-3.8, 2.2, "tires", take=False, fireRate=0.25)
    
    s.go(24).horde(120, 3.4, w=10.5)
    s.horde(3, 0.8, "bloater", w=8, depth=2, dz=5)
    s.go(38).gates(mult(L, 0.5), s.deep(R, 0, 40, 3.0))
    s.go(28).barrel(3.8, 2.0, troops=25).barrel(-3.8, 2.4, "tires", take=False, weapon="minigun")
    s.go(20).horde(20, 1.0, "sprinter")
    s.horde(150, 3.4, w=10.5, dz=8)
    s.bomb(-2.5, dz=12).bomb(2.5, dz=12)
    s.go(42).gates(s.deep(L, -30, 60), mult(R, 1.3))
    s.go(28).barrel(2.4, 2.2, damage=0.25)
    s.go(22).horde(200, 4.2, w=10.5)
    s.horde(4, 1.0, "bloater", w=9, depth=3, dz=8)
    s.go(44).gates(add(L, 30), add(R, -20))
    s.go(28).boss("foreman", 1.4)
    return s.out(par=7000)


def stage3():
    s = Stage(1.0, id="north-tower", name="North Tower", subtitle="Harbor Span · The Wrecker", startSquad=5, startWeapon="rifle")
    s.go(22).gates(mult(L, 2), add(R, 4))
    s.go(28).barrel(2.4, 1.6, "tires", weapon="minigun").barrel(-2.4, 1.5, take=False, troops=6)
    s.go(20).horde(24, 2.0, w=8)
    s.go(28).gates(s.deep(L, -8, 20), add(R, 10))
    s.go(26).barrel(-3.2, 1.8, troops=12)
    s.horde(40, 1.0, x=2, w=6, dz=14)
    s.go(30).gates(add(L, 18), mult(R, 1.5))
    s.go(28).barrel(3.8, 2.2, "tires", weapon="rocket").barrel(-3.8, 2.0, take=False, damage=0.25)
    s.go(22).horde(100, 3.0, w=10.5)
    s.horde(3, 0.8, "bloater", w=8, depth=2, dz=5)
    s.go(36).gates(s.deep(-3.7, -25, 50, 2.8, w=3.5), add(0, 20, w=3.5), add(3.7, -10, w=3.5))
    s.go(24).horde(24, 1.2, "sprinter")
    s.go(22).barrel(-3.8, 2.0, troops=30).barrel(3.8, 2.2, take=False, fireRate=0.3)
    s.go(22).horde(160, 3.6, w=10.5)
    s.bomb(0, dz=6)
    s.go(40).gates(mult(L, 1.4), s.deep(R, -40, 80))
    s.go(28).barrel(-3.8, 2.2, "tires", weapon="rocket").barrel(3.8, 2.0, take=False, troops=30)
    s.go(24).horde(220, 4.0, w=10.5)
    s.horde(5, 1.0, "bloater", w=9, depth=3, dz=8)
    s.go(44).gates(add(L, 40), mult(R, 1.3))
    s.go(24).horde(30, 1.2, "sprinter")
    s.go(20).barrel(-3.8, 2.0, troops=40).barrel(3.8, 2.2, "tires", take=False, damage=0.3)
    s.go(24).horde(280, 4.5, w=10.5)
    s.bomb(-3, dz=8).bomb(3, dz=8)
    s.go(48).gates(s.deep(L, -50, 100), add(R, 40))
    s.go(32).boss("wrecker", 1.5)
    return s.out(par=9500)


content = dict(rules=rules, weapons=weapons, enemies=enemies, bosses=[foreman, wrecker],
               stages=[stage1(), stage2(), stage3()])
with open(os.path.join(ROOT, "Content", "content.json"), "w") as f:
    json.dump(content, f, indent=1)
    f.write("\n")
