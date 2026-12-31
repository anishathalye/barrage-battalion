"""Mastery content: the rest of the roster, three more regions, four bosses, rule-changing
threat levels, mutators, feats, and the Endless and Boss Rush modes."""
import os
from content_run import look, weapon, proto, env
import content_ops

B = None


# ---- Set pieces shared by director chunks and operations.

def spec(s, e, n, secs, dz=0, x=0, w=8, depth=3, threat=None):
    s.horde(n, secs, e, x=x, w=w, dz=dz, depth=depth, threat=threat if threat is not None else 0.08 * n)


def last(s, **k):
    s.d["events"][-1].update(k)
    return s


def roller(s, x, dz=0, kind="roller", w=None, loss=0.4):
    """A rolling hazard that meets the squad about `dz` ahead."""
    sp = 7.0 if kind == "roller" else 8.0
    lead = 40 * sp / (sp + 8)
    s.ev(round(dz + lead, 1), kind="obstacle", obstacle=kind, x=x, width=w or (2.8 if kind == "roller" else 3.4),
         depth=2.2, loss=loss, roll=sp)


def doors(s, shut, dz=0, loss=0.4):
    """A row of blast doors. `shut` has one character per lane: X shuts, O opens."""
    n = len(shut)
    w = 11.0 / n
    for i, c in enumerate(shut):
        s.ev(dz, kind="obstacle", obstacle="door", x=round(-5.5 + w * (i + 0.5), 2), width=round(w - 0.3, 2), depth=0.8,
             loss=loss, roll=0.8 if c == "X" else 0.2)


def vent(s, x, dz=0, w=3.2, on=True, ln=3.0, loss=0.3):
    s.ev(dz, kind="obstacle", obstacle="vent", x=x, width=w, depth=ln, loss=loss, roll=0.8 if on else 0.2)


def flare(s, x, dz=0, secs=0.3):
    s.ev(dz, kind="barrel", x=x, hp=B.nice(s.dps() * secs), style="flare", radius=1.0, reward={})


def pod(s, x, dz=0, secs=0.4, brood=16, threat=0.2):
    s.horde(brood, 0.5, "sprinter", x=x, w=3, dz=dz, depth=2, threat=threat)
    e = s.d["events"].pop()
    s.ev(dz, kind="barrel", x=x, hp=B.nice(s.dps() * secs * s.diff), style="pod", radius=1.0, count=brood,
         hpScale=e["hpScale"], biteScale=e["biteScale"])


def ambush(s, n=30, secs=0.7, dz=0, x=2.5, threat=0.3):
    s.horde(n, secs, "sprinter", x=x, w=5, dz=dz, depth=4, threat=threat)
    last(s, ambush=True)


def mystery(s, x, v, w=5.2):
    return dict(x=x, width=w, add=s.amt(v), mystery=True)


def slider(s, x, v, w=3.6, slide=1.6, sp=1.1):
    return dict(x=x, width=w, add=s.amt(v), slide=slide, slideSpeed=sp)


def rolling(s, x, secs, dz=0, sp=3.0, take=0.7, **rw):
    s.barrel(x, secs, "tires" if "weapon" in rw else "drum", dz=dz + 8, take=take, **rw)
    last(s, roll=sp)


def elites(s, n, mut=None, secs=0.6, dz=0, x=0, w=8):
    s.horde(max(12, n * 8), secs, x=x, w=w, dz=dz, depth=3, threat=0.3)
    last(s, elites=n, **({"mutation": mut} if mut else {}))


def lesson(s, text, dz=0):
    s.ev(dz, kind="lesson", text=text)


def build(mod, c):
    global B
    B = mod
    add, T, W, D, F, X, A, P, U = B.add, B.T, B.W, B.D, B.F, B.X, B.A, B.P, B.U
    L, R = B.L, B.R

    # ---- Weapons
    flamer = weapon("flamer", "Flamethrower", "flame", "flame.fill",
                    "Short-range fire washes through crowds and past shields, and sets everything burning.",
                    env("FLD", 2.6), 8, 18, 36, pierce=8, spread=2.5, knockback=0.6, maxStreams=60, ignite=0.6,
                    reachScale=1.0, crowdValue=1.1)
    disc = weapon("disc", "Disc Launcher", "disc", "circle.dashed",
                  "Saw discs carom off the rails and cut through whole crowds.",
                  env("DSD", 7.8), 2.4, 26, 40, pierce=8, fan=0.3, spread=0.5, knockback=1.2, maxStreams=16, crowdValue=1.2)
    seeker = weapon("seeker", "Seeker Pod", "seeker", "location.north.line.fill",
                    "Homing micro-missiles hunt elites and specials anywhere on the road.",
                    env("SKD", 7.5), 2.6, 26, 40, splash=2.1, spread=1.0, knockback=2.5, maxStreams=14, crowdValue=1.2)
    protos = [
        proto("dragon", "Dragon's Breath", "flame.circle", "A torrent of fire that leaves the whole road burning.",
              flamer, "concussive", "pyromaniac", "dragon", 1.5, damage=round(flamer["damage"] * 1.5, 2), range=21, pierce=10),
        proto("buzzsaw", "Buzzsaw", "gearshape.2.fill", "Oversized blades burst through the crowd around each cut.",
              disc, "ricochet", "overkill", "saw", 1.2, damage=round(disc["damage"] * 1.5, 2), pierce=12),
        proto("swarm", "Hornet Swarm", "ant.fill", "Every missile releases two more that hunt fresh targets.",
              seeker, "corrosive", "quarry", "swarm", 0.5, damage=round(seeker["damage"] * 1.2, 2)),
    ]
    base = [w for w in c["weapons"] if "proto" not in w]
    old = [w for w in c["weapons"] if "proto" in w]
    c["weapons"] = base + [flamer, disc, seeker] + old + protos
    for w in c["weapons"]:
        k = dict(grenade=env("GRD", 1.05), tesla=env("TSD", 1.12), inferno=1.2, stormcaller=1.15, minigun=env("MGD", 1.1), rocket=env("RKD", 1.2), shotgun=env("SGD", 1.15), sniper=env("SND", 1.12), cryocannon=1.1, venom=1.15).get(w["id"])
        if k: w["damage"] = round(w["damage"] * k, 2)
        B.WDPS[w["id"]] = w["damage"] * w["fireRate"]

    c["attachments"] += [
        B.att("corrosive", "corrosive", "Corrosive", "drop.triangle.fill",
              "Acid eats shields and makes enemies take 25% more damage. Fire melts them down.", 0.25, 0.25),
        B.att("concussive", "concussive", "Concussive", "wind.circle.fill",
              "Hits shove enemies back and can stun them. Shatters chilled enemies.", 3.0, 0.22),
    ]

    # ---- Enemies
    def foe(i, name, desc, hp, speed, radius, cost, bite, mass, scale, power, reach, rig, **k):
        return dict(id=i, name=name, behavior=i, desc=desc, hp=hp, speed=speed, radius=radius, homing=k.pop("homing", 0.8),
                    cost=cost, bite=bite, mass=mass, scale=scale, power=power, reach=reach, look=look(i, rig), **k)
    foes = [
        foe("leaper", "Leaper", "Crouches, marks a lane, and pounces over the front ranks. Kill it early or step aside.",
            60, 3.4, 0.42, 3, 2, 1.5, 1.1, 0.3, 14, 3),
        foe("burrower", "Burrower", "Tunnels under the road and erupts in a marked lane. Leave the mark.",
            90, 2.6, 0.55, 3, 2, 3, 1.1, 0.3, 24, 3),
        foe("mender", "Mender", "Hangs back and heals the crowd around it. Cut it down first.",
            70, 2.6, 0.42, 3, 1, 1.5, 1.1, 0.25, 22, 2),
        foe("carrier", "Carrier", "Releases sprinters from the cage on its back, and more when it dies.",
            150, 2.3, 0.65, 5, 4, 5, 1.2, 0.6, 26, 2),
    ]
    c["enemies"] += foes
    for e in c["enemies"]:
        B.EHP[e["id"]] = e["hp"]; B.EBITE[e["id"]] = e["bite"]
        if e["id"] == "spitter": e["power"] = 0.22
        if e["id"] == "charger": e["power"] = 0.45

    # ---- Bosses
    slam, sweep, summon, dropg, dropb, K = B.slam, B.sweep, B.summon, B.dropg, B.dropb, B.LOSSK
    def ls(v): return round(v * K, 2)
    def barrage(n=3, w=1.5, gap=1.25, loss=0.4): return dict(kind="barrage", windup=w, recover=0.8, count=n, duration=gap, loss=ls(loss))
    def roll(n=2, loss=0.4): return dict(kind="roll", windup=0.6, recover=0.8, count=n, width=3.2, loss=ls(loss))
    def blackout(dur=8): return dict(kind="blackout", windup=0.6, recover=0.6, duration=dur, hp=350)
    def pods(n=2, fuse=6, arm=True):
        a = dict(kind="pods", windup=0.6, recover=1.0, count=n, duration=fuse, hp=450)
        if arm: a["needsArm"] = True
        return a
    def furnace(w=1.5, r=2.6, loss=0.35, dur=2.8, arm=False):
        a = dict(kind="furnace", windup=w, recover=r, width=4.2, loss=ls(loss), duration=dur)
        if arm: a["needsArm"] = True
        return a
    def rush(w=1.5, r=1.0, loss=0.45): return dict(kind="rush", windup=w, recover=r, width=3.6, lanes=1, loss=ls(loss))
    def ph(below, speed, *a): return dict(below=below, speed=speed, attacks=list(a))

    plow = B.boss("plowman", "The Plowman", [
        ph(1.0, 0.4, roll(2), slam(1.5, 0.8, 0.45), sweep(1.5, 0.8, 0.45), dropg(5, 10, 0.8), roll(2)),
        ph(0.55, 0.5, roll(2, 0.45), rush(1.5), summon(60, r=0.7), slam(1.3, 0.8, 0.5, 2, 3.0), dropb(troops=8)),
        ph(0.25, 0.55, rush(1.4, 1.0, 0.5), roll(2, 0.45), sweep(1.4, 0.8, 0.5), dropg(6, 12, 0.8)),
    ], secs=env("PLW", 24), expose=17, crush=0.11, escort=50, bite=0.12, ss=1.0, arm="PLOW", height=7.5)
    plow.update(desc="Shoves avalanches down the lanes and rams the squad. Break its plow to stop the slams.",
                sound="plowman", look=look("plowman", 4), champion=barrage(2))
    warden = B.boss("warden", "The Warden", [
        ph(1.0, 0.4, furnace(arm=True), slam(1.5, 0.8, 0.45), dropg(5, 10, 0.8), barrage(2)),
        ph(0.6, 0.45, furnace(1.4, arm=True), barrage(3), summon(60, r=0.7), dropb(damage=0.15), sweep(1.5, 0.8, 0.5)),
        ph(0.25, 0.55, barrage(3, 1.4, 1.2, 0.45), furnace(1.4, 2.4, 0.4), slam(1.3, 0.8, 0.5, 2, 3.0), dropg(6, 12, 0.8)),
    ], secs=env("WRD", 26), expose=18, crush=0.11, escort=50, bite=0.12, ss=1.1, arm="BURNER", height=7.8)
    warden.update(desc="Sets lanes ablaze and walks barrages across the road. Break its burner arm to starve the fire.",
                  sound="warden", look=look("warden", 4), champion=furnace(1.5, 2.6))
    brood = B.boss("broodmother", "The Broodmother", [
        ph(1.0, 0.35, pods(2), sweep(1.6, 0.8, 0.45), dropg(5, 10, 0.8), pods(2)),
        ph(0.55, 0.45, pods(3, 6.5), sweep(1.5, 0.8, 0.5), summon(40, "sprinter", r=0.8), dropb(troops=8), barrage(2)),
        ph(0.25, 0.5, pods(2, 5.5, False), barrage(3), sweep(1.4, 0.8, 0.5), dropg(6, 12, 0.8)),
    ], secs=env("BRD", 20), expose=17, crush=0.11, escort=45, bite=0.12, ss=1.0, arm="OVIPOSITOR", height=7.0)
    brood.update(desc="Lays egg pods that hatch unless you shoot them. Break its egg-laying limb.",
                 sound="broodmother", look=look("broodmother", 4), champion=pods(2, 6, False))
    zero = B.boss("patientzero", "Patient Zero", [
        ph(1.0, 0.4, blackout(), slam(1.4, 0.8, 0.45, 2, 3.0), dropg(6, 12, 0.8), barrage(3), sweep(1.4, 0.8, 0.5), rush(1.5)),
        ph(0.66, 0.45, blackout(9), pods(2, 6, False), barrage(3), rush(1.5), dropb(troops=10), slam(1.3, 0.8, 0.5, 2, 3.0)),
        ph(0.33, 0.5, blackout(10), furnace(), barrage(3, 1.4, 1.2, 0.45), summon(80, r=0.7), dropg(8, 14, 0.8), rush(1.4, 0.9, 0.5)),
    ], secs=env("PZ", 34), expose=22, crush=0.12, escort=60, bite=0.15, ss=1.2, arm="SHACKLE", height=8.0)
    zero.update(desc="Blacks out the road and hides its core. Light a flare to expose it.",
                sound="patientzero", look=look("patientzero", 4), finale=True, champion=pods(3, 6.5, False))
    champ = dict(foreman=barrage(2), wrecker=barrage(3), dredger=roll(2), hijacker=barrage(3), bruiser=barrage(2))
    for b in c["bosses"]:
        b["champion"] = champ[b["id"]]
        if b["id"] == "dredger": b["hp"] = round(b["hp"] * env("DRG", 0.72))
        if b["id"] == "bruiser":
            b["hp"] = round(b["hp"] * env("BRU", 1.2))
            for p_ in b["phases"]:
                for a in p_["attacks"]:
                    if a["kind"] == "rush": a.update(width=4.0)
                p_["attacks"].insert(2, barrage(2, 1.5, 1.3, 0.4))
        if b["id"] == "wrecker": b["hp"] = round(b["hp"] * env("WRK", 1.15))
    c["bosses"] += [plow, warden, brood, zero]

    # ---- Perks
    def pk(i, name, icon, desc, power, value=0.25, **k): return B.perk(i, i, name, icon, desc, power, value, **k)
    c["perks"] += [
        pk("minelayer", "Minelayer", "smallcircle.filled.circle", "Every dodge drops a heavy mine ahead of the squad.", 3.0),
        pk("napalm", "Napalm", "flame.circle", "Burning ground lasts longer and spreads. Blasts and burning kills leave fire.", 0.6),
        pk("shrapnel", "Shrapnel", "sparkle", "Explosions throw three piercing fragments onward.", 0.5),
        pk("executioner", "Executioner", "scissors", "Hits finish off any enemy left below 20% health.", 0.2),
        pk("overkill", "Overkill", "arrow.up.forward.circle.fill", "Damage beyond a kill spills into the enemies behind it.", 0.8),
        pk("decoy", "Decoy", "figure.stand", "Every 12 seconds a decoy draws the horde to the other side of the road.", 4.0, threshold=12),
        pk("flanker", "Flanker", "arrow.left.and.right", "+30% damage while you hug either edge of the road.", 0.3, threshold=1.8),
        pk("centerline", "Centerline", "align.horizontal.center.fill", "+30% damage while you hold the middle of the road.", 0.3, threshold=1.2),
        pk("toll", "Toll Collector", "dot.circle.and.hand.point.up.left.fill", "Each gate you pass fires a shockwave that stuns and damages everything ahead.", 1.5),
        pk("jackpot", "Jackpot", "suit.diamond.fill", "Every sixth blue gate gives double.", 2.0, 0.28, threshold=6),
        pk("insurance", "Insurance", "umbrella.fill", "Red gates refund 70% of the soldiers they took, six seconds later.", 0.7, 0.2, threshold=6),
        pk("conscript", "Conscription", "person.badge.plus", "Each special enemy you kill recruits soldiers.", 0.025),
        pk("pyromaniac", "Pyromaniac", "flame.fill", "Burning kills stoke your fire rate, up to +50%.", 0.01, threshold=0.5),
        pk("cryostasis", "Cryostasis", "snowflake", "Chill lasts twice as long and nearly freezes enemies in place.", 1.0),
        pk("conductor", "Conductor", "bolt.circle.fill", "Lightning chains to two more enemies and reaches 40% farther.", 0.4, threshold=2),
        pk("meltdown", "Meltdown", "aqi.low", "Corroded enemies burst when they die and spread the acid.", 1.5),
        pk("domino", "Domino", "rectangle.stack.fill", "Enemies you knock back crash into the ones behind them.", 1.0),
        pk("vulture", "Vulture", "bird.fill", "Barrels that get past you still pay half their soldiers, or a few recruits.", 0.5, 0.2),
        pk("locksmith", "Locksmith", "key.fill", "Breaking one barrel of a linked pair weakens the other, and you can take it too.", 0.5),
        pk("quarry", "Quarry", "scope", "Marks the toughest enemy in sight. Kill it to recruit soldiers.", 0.015, threshold=6),
        pk("adrenaline", "Adrenaline", "waveform.path.ecg", "+80% fire rate while you stand inside a warning zone.", 0.8, 0.2),
        pk("bodyguard", "Bodyguard", "shield.righthalf.filled", "Each support unit cuts your losses by 15%.", 0.15),
        pk("entourage", "Entourage", "person.3.sequence.fill", "Carry a third support unit, including a second hero.", 1, 0.22),
        pk("arsenal", "Arsenal", "square.stack.3d.up.fill", "The weapon you replaced keeps firing from your flanks at 35% strength.", 0.35, 0.28),
        pk("gambit", "Gambit", "crown.fill", "Sacrifice gates also grant a random perk.", 1, 0.25),
        pk("snowball", "Snowball", "chart.bar.fill", "+10% damage for every stage cleared in this run.", 0.1, 0.28),
        pk("underdog", "Underdog", "pawprint.circle.fill", "Up to +60% damage as your squad falls below its peak.", 0.6),
        pk("spotlight", "Spotlight", "flashlight.on.fill", "Reveals hidden gates. Flares last longer and boost damage. Weak points take 40% more damage.", 0.4),
        pk("roulette", "Roulette", "die.face.5.fill", "Every fixed gate is hidden. Most pay double and the rest cost soldiers.", 2.0, 0.28, cost=0.7),
        pk("famine", "Famine", "fork.knife", "+60% damage. You recruit 30% fewer soldiers and get no reinforcements.", 0.6, 0.28, cost=0.3),
        pk("onetrick", "One Trick", "lock.fill", "+60% damage. You can never switch weapons again.", 0.6, 0.28, cost=1),
        pk("moths", "Moth Lantern", "lightbulb.max.fill", "Kills recruit soldiers and score more. Hordes chase you from farther away.", 0.00025, 0.28, cost=0.8),
        pk("loan", "Loan Shark", "dollarsign.arrow.circlepath", "Gain 60% more soldiers now. Repay them with 30% interest over time.", 0.6, 0.25, cost=1.3),
        pk("shortfuse", "Short Fuse", "timer", "Broken barrels explode. Breaking one up close costs soldiers.", 2.5, 0.25, cost=0.05),
    ]

    # ---- Supports
    c["supports"] += [
        dict(id="engineer", name="Eng. Okafor", icon="wrench.adjustable.fill", slot="flank", role="engineer", power=0.2,
             desc="Combat engineer. Plates the squad with armor, repairs your vehicle, and lays mines.",
             share=0.15, minDPS=30, fireRate=4, range=20, splash=0.8, radius=0.6, value=0.5, look=look("hero_engineer", 1)),
        dict(id="drone", name="Spotter Drone", icon="airplane.circle.fill", slot="flank", role="drone",
             desc="Hovers on your flank. Marks the toughest enemy for extra damage and hunts across the whole road.",
             share=0.22, minDPS=40, fireRate=5, range=28, splash=0.8, radius=0.6, value=0.5, look=look("veh_drone", 7)),
    ]

    # ---- Commanders
    def mod(name, desc, **k): return dict(name=name, desc=desc, **k)
    c["commanders"] += [
        dict(id="gambler", name="Gambler", icon="die.face.5.fill", color=[0.85, 0.45, 1.0],
             desc="Plays the odds and deals from under the table.",
             rules=["Many gates hide a gamble that usually pays double", "Starts with a piece of contraband",
                    "Contraband turns up more often", "Dodges give a stronger boost"],
             gamble=0.5, startPerk="!", contraband=1.6, mod=mod("Gambler", "", dodge=1.3, damage=env("GDMG", 1.0))),
        dict(id="sapper", name="Sapper", icon="hammer.fill", color=[1.0, 0.55, 0.15],
             desc="Turns the road ahead into a minefield.",
             rules=["Starts with a Grenade Launcher", "Lays a mine ahead of the squad every few seconds",
                    "Explosions are 25% bigger", "Your soldiers deal 10% less damage"],
             mines=2.5, startWeapon="grenade", mod=mod("Sapper", "", blast=1.25, damage=env("SDMG", 0.9))),
    ]

    # ---- Chunks
    chunks = c["director"]["chunks"]
    def chunk(i, role, fn, ref=100, **k):
        s = B.Stage(1.0, m=1.0, id=i, startSquad=ref, startWeapon="rifle")
        s.biteCap = 50.0
        dps0, n0 = s.dps(), s.n
        fn(s)
        ch = dict(id=i, role=role, length=round(s.z, 1), ref=ref, refDPS=round(dps0, 1),
                  growth=round(max(0, s.n / n0 - 1), 3), gain=round(s.m - 1, 3), events=sorted(s.d["events"], key=lambda e: e["at"]))
        ch.update(k)
        chunks.append(ch)

    # Specials
    def pounce(s):
        s.go(22); spec(s, "leaper", 1, 0.4, x=2.5, w=1.5, depth=1); s.horde(110, 1.3, dz=6, depth=7, threat=0.7)
        spec(s, "leaper", 1, 0.4, x=-2.5, w=1.5, dz=20, depth=1); s.z += 24
    chunk("x-pounce", "X", pounce, needs=["leaper"])
    def pounce2(s):
        s.go(22)
        for i, x in enumerate((-3, 3, 0)): spec(s, "leaper", 1, 0.35, x=x, w=1.5, dz=i * 12, depth=1)
        s.horde(70, 0.8, dz=28, depth=4, threat=0.5); s.z += 32
    chunk("x-pounce2", "X", pounce2, needs=["leaper"], minDepth=2)
    def tunnel(s):
        s.go(22); spec(s, "burrower", 1, 0.5, x=-2, w=1.5, depth=1); s.horde(120, 1.4, dz=10, depth=7, threat=0.7)
        spec(s, "burrower", 1, 0.5, x=2.5, w=1.5, dz=24, depth=1); s.z += 28
    chunk("x-tunnel", "X", tunnel, needs=["burrower"])
    def tunnel2(s):
        s.go(22); s.horde(100, 1.2, depth=6, threat=0.7)
        spec(s, "burrower", 1, 0.5, x=3, w=1.5, dz=12, depth=1); spec(s, "burrower", 1, 0.5, x=-3, w=1.5, dz=26, depth=1); s.z += 30
    chunk("x-tunnel2", "X", tunnel2, needs=["burrower"])
    def ward(s):
        s.go(22); s.horde(150, 1.6, w=9, depth=10, threat=0.8); spec(s, "mender", 2, 0.5, dz=11, w=6, depth=2); s.z += 15
    chunk("x-ward", "X", ward, needs=["mender"])
    def ward2(s):
        s.go(22)
        for i, x in enumerate((2.6, -2.6)):
            s.horde(80, 0.9, x=x, w=5, dz=i * 14, depth=7, threat=0.6); spec(s, "mender", 1, 0.3, x=x, w=2, dz=i * 14 + 8, depth=1)
        s.z += 24
    chunk("x-ward2", "X", ward2, needs=["mender"])
    def cages(s):
        s.go(22); spec(s, "carrier", 1, 0.7, x=2, w=1.5, depth=1, threat=0.15); s.horde(100, 1.1, dz=6, depth=6, threat=0.7)
        spec(s, "carrier", 1, 0.7, x=-2.5, w=1.5, dz=16, depth=1, threat=0.15); s.z += 20
    chunk("x-cages", "X", cages, needs=["carrier"])
    def cages2(s):
        s.go(22); spec(s, "carrier", 2, 1.2, w=7, depth=2, threat=0.25); s.horde(80, 0.9, dz=8, depth=5, threat=0.6); s.z += 16
    chunk("x-cages2", "X", cages2, needs=["carrier"], minDepth=2)

    # Frostpine: sliding gates, rolling stock, giant tires
    def fr(i, fn, **k): chunk("fr-" + i, "R", fn, region="frost", **k)
    def tires(s):
        s.go(20); roller(s, -3.2); roller(s, 3.2, 18); s.pick(0.22, 0.1, dz=34)
    fr("tires", tires)
    def tires3(s):
        s.go(20); roller(s, 3.4); roller(s, -3.4, 16); roller(s, 3.4, 32); s.z += 36
    fr("tires3", tires3, tags=["hard"])
    def ice(s):
        s.go(20); s.gates(slider(s, -2.2, 0.3), slider(s, 2.2, -0.15))
        s.go(14); s.gates(slider(s, 0, 0.15, slide=3.4, sp=1.3))
    fr("ice", ice)
    def stock(s):
        s.go(20)
        for i, rw in enumerate((T(0.1), D(0.1), T(0.1))): rolling(s, (2.4, -2.4, 1.0)[i], 0.45, dz=i * 12, **rw)
        s.z += 30
    fr("stock", stock)
    def slide(s):
        s.go(20); s.horde(120, 1.5, x=-2.5, w=5.5, dz=8, depth=10, threat=0.8); roller(s, -3.0, 4, "snowball")
        s.pick(0.2, 0.1, dz=30)
    fr("avalanche", slide)
    def chute(s):
        s.go(20); roller(s, -4.0, w=2.6); roller(s, 4.0, w=2.6); s.horde(90, 1.1, w=5, dz=10, depth=8, threat=0.7)
        s.pick(0.2, 0.08, dz=30)
    fr("chute", chute)

    # Blackout: flares and ambushes
    def ct(i, fn, **k): chunk("ct-" + i, "R", fn, region="city", **k)
    def lit(s):
        s.go(18); flare(s, 2.8); s.go(16)
        s.gates(add(-3.7, -25, w=3.5), add(0, 10, w=3.5), add(3.7, 35, w=3.5))
    ct("lit", lit)
    def lit2(s):
        s.go(18); flare(s, -3.0); s.horde(130, 1.6, dz=14, depth=8, threat=0.8); s.pick(0.22, -0.2, dz=36)
    ct("glare", lit2)
    def alley(s):
        s.go(20); ambush(s); ambush(s, dz=16, x=-2.5); s.pick(0.25, 0.1, dz=36)
    ct("alley", alley)
    def alley2(s):
        s.go(18); flare(s, 0); ambush(s, 36, 0.8, dz=10); s.horde(100, 1.2, dz=22, depth=6, threat=0.7); s.z += 30
    ct("underpass", alley2, tags=["hard"])
    def dark(s):
        s.go(20); s.gates(*[add(-4.1 + 2.73 * i, v, w=2.6) for i, v in enumerate((-15, 32, 8, -20))])
        s.go(14); s.gates(add(R, 12), mystery(s, L, 0.3))
    ct("blind", dark)
    def stash(s):
        s.go(18); flare(s, -2.5); s.barrel(2.6, 0.6, dz=12, take=0.7, **T(0.12)); s.barrel(-2.6, 0.6, dz=20, take=0.7, **F(0.12))
        ambush(s, 24, 0.5, dz=14); s.z += 26
    ct("stash", stash)

    # Dam: blast doors, vents, pods
    def dm(i, fn, **k): chunk("dm-" + i, "R", fn, region="dam", **k)
    def lock(s):
        s.go(22); doors(s, "XO"); doors(s, "OX", 22); s.pick(0.22, 0.1, dz=36)
    dm("lock", lock)
    def lock3(s):
        s.go(22); doors(s, "XOO"); doors(s, "OOX", 20); doors(s, "XOO", 40); s.z += 44
    dm("locks", lock3, tags=["hard"])
    def burn(s):
        s.go(20); vent(s, -3.6); vent(s, 3.6, 14); s.horde(100, 1.2, dz=24, depth=6, threat=0.7); s.pick(0.2, 0.1, dz=42)
    dm("vents", burn)
    def grate(s):
        s.go(20); vent(s, -4.0, w=2.8); vent(s, 4.0, w=2.8); vent(s, 0, 0, w=4, on=False)
        s.horde(120, 1.4, w=7, dz=10, depth=8, threat=0.8); s.pick(0.2, 0.1, dz=30)
    dm("grate", grate)
    def nest(s):
        s.go(20); pod(s, -2.8); pod(s, 2.8, 10); pod(s, 0, 22); s.pick(0.25, 0.1, dz=36)
    dm("nest", nest)
    def sluice(s):
        s.go(22); doors(s, "OX"); s.barrel(2.8, 0.5, dz=8, take=0.6, **D(0.12)); s.horde(90, 1.1, dz=16, depth=5, threat=0.7)
        s.pick(0.18, 0.08, dz=32)
    dm("sluice", sluice)

    # Desert and harbor get a signature piece too.
    def sink(s):
        s.go(20); pod(s, 2.8); pod(s, -2.8, 12); s.horde(80, 1.0, dz=20, depth=5, threat=0.6); s.pick(0.2, 0.1, dz=36)
    chunk("ds-sink", "R", sink, region="desert")
    def mirage(s):
        s.go(20); s.gates(add(R, 14), mystery(s, L, 0.4))
    chunk("ds-mirage", "R", mirage, region="desert")
    def cargo(s):
        s.go(20); roller(s, 3.2); s.pick(0.25, 0.1, dz=16)
    chunk("hb-cargo", "R", cargo, region="harbor", minDepth=1)

    # Minefield mutator
    def mf1(s):
        s.go(20); vent(s, -3.6); vent(s, 3.6, 16); vent(s, -3.6, 32); s.z += 36
    chunk("m-vents", "M", mf1)
    def mf2(s):
        s.go(20); roller(s, 3.2); roller(s, -3.2, 18); s.z += 22
    chunk("m-rollers", "M", mf2)
    def mf3(s):
        s.go(20); pod(s, -2.8); pod(s, 2.8, 12); vent(s, 3.6, 26); s.z += 30
    chunk("m-pods", "M", mf3)

    c["director"].update(specials=c["director"]["specials"] + [f["id"] for f in foes], rosterSize=4, arsenalSize=4,
                         perkPool=int(env("POOL", 30)), enrage=env("ENR", 1.6), stagger=env("STG", 0.04), hide=env("HIDE", 0.7))

    # ---- Regions
    c["regions"] = [
        dict(id="harbor", name="Harbor Span", music="harbor", desc="A suspension bridge over the bay. Open road and mortar fire."),
        dict(id="desert", name="Dustline Interstate", music="desert", desc="A desert highway split by wrecks and spike strips."),
        dict(id="frost", name="Frostpine Pass", music="frost", drift=0.8, rolling=2.5,
             desc="An icy mountain bridge. Gates slide and giant tires roll downhill."),
        dict(id="city", name="Blackout Expressway", music="city", dark=True,
             desc="A city highway in a power cut. Shoot flares to light the road."),
        dict(id="dam", name="Quarantine Dam", music="dam", desc="The crest of a sealed dam. Blast doors and fire vents close off lanes."),
    ]
    names = {r["id"]: r["name"] for r in c["regions"]}

    # ---- Route map
    GD, GT, GB = env("GD", 1.05), env("GT", 1.05), env("GB", 1.15)
    CURVE = [(12, 40, 10, 1.05, 1.0, 0.75, 2.0, 0),
             (55, 85, 25, 0.9, 0.9, 0.9, 1.5, 0.25),
             (100, 145, 52, 1.15, 1.2, 1.0, 2.0, 0.3),
             (165, 225, 100, 1.3, 1.4, 1.1, 1.95, 0.35),
             (250, 325, 175, 1.55, 1.7, 1.15, 2.3, 0.4),
             (360, 450, 280, 1.75, 1.95, 1.2, 2.35, 0.45)]
    BITE = [1.0, 1.2, 1.5, 1.9, 2.2, 2.5]
    HOLD = [1.4, 1.45, 1.5, 1.6, 1.75, 1.9]
    FURY = [0.0, 0.05, 0.2, 0.3, 0.5, 0.7]
    ACTS = [("Harbor Span", 0), ("The Crossing", 2), ("Ground Zero", 4)]
    BOSS = {("harbor", 1): ["foreman", "dredger"], ("desert", 2): ["hijacker", "broodmother", "foreman"],
            ("desert", 3): ["hijacker", "wrecker", "broodmother"], ("frost", 2): ["plowman", "hijacker"],
            ("frost", 3): ["plowman", "wrecker", "bruiser"], ("city", 4): ["broodmother", "hijacker", "bruiser"],
            ("dam", 4): ["warden", "warden", "dredger"], ("city", 5): ["patientzero"], ("dam", 5): ["patientzero"]}
    FOES = dict(frost=["leaper"], city=["mender", "carrier"], dam=["carrier"], desert=["burrower"])
    TERRAIN = dict(dunes="open", canyon="canyon", truckstop="stop", boneyard="junk", mesa="canyon", mirage="open", refinery="stop")
    SP, SA, SM = [P(), P(), P()], [A(), A(), A()], [A(), P(), D(0.25)]
    BONUS = [W("^"), dict(share=0.1), D(0.2)]
    stages = []

    def plan(depth, hard, region, slots, k):
        a, b, pw, df, th, cr, bh, el = CURVE[depth]
        p = dict(slots=slots, start=a, end=int(b * (0.95 if hard else 1.0) * k.pop("grow", 1.0)), power=pw * env(f"PW{depth}", 1.0),
                 diff=round(df * GD * env(f"GD{depth}", 1.0) * (env("ED", 1.15) if hard else 1.0), 3),
                 threat=round(th * GT * (env("ET", 1.3) if hard else 1.0), 3), bossHold=round(HOLD[depth] * env("HOLD", 1.0), 2),
                 bossBite=round(BITE[depth] * env("BB", 1.0) * (1.2 if hard else 1.0), 2), crowd=cr * (1.1 if hard else 1.0),
                 bosses=k.pop("bosses", BOSS.get((region, depth), ["foreman"])),
                 bossHP=round(bh * GB * env(f"GB{depth}", 1.0) * (env("EB", 1.16) if hard else 1.0), 3),
                 fury=round(FURY[depth] * env("FURY", 1.0) + (env("EF", 0.3) if hard else 0), 2),
                 escort=150 + depth * 20, elites=el * (1.6 if hard else 1.0), tags=["hard" if hard else "safe"])
        if hard:
            p["champion"] = env("CH", 1.0 if depth >= 2 else 0.6)
            p["ambush"] = 1 if depth < 3 else 2
        elif depth >= 3: p["champion"] = 0.15
        if region in FOES: p["foes"] = FOES[region]
        p.update(k)
        return p

    def stage(i, name, depth, threat, region, lk, slots, tt, rt, spoils=None, **k):
        hard = threat >= 3
        sl = slots.split()
        mid = {"desert": "G O F X L F G", "harbor": "G L F X G F"}.get(region, "G R F X L R F") if depth else "G f L F"
        late = ("F G H F X G F" if depth else "F G f").split()
        if depth >= 3:
            # Fewer, richer gates keep late rewards meaningful.
            mid = mid[:-1] + "X" if mid.endswith("G") else mid.replace("G ", "")
            late[5] = "X" if hard else "f"
        if region == "desert": late[2] = "O"
        if region in ("frost", "city", "dam"): late[2] = "R"
        half = len(sl) // 2
        slots = " ".join(sl[:half] + mid.split() + sl[half:-2] + late + sl[-2:])
        p = plan(depth, hard, region, slots, k)
        if depth:
            # Bonus spoils compound, so elite bosses toughen with depth and safer ones ease off.
            p["bossHP"] = round(p["bossHP"] * (1 + 0.06 * (depth - 1) if hard else 0.9), 3)
        rt_ = dict(depth=depth, threat=threat, threatText=tt, rewardText=rt)
        if hard:
            rt_["scoreMult"] = 1.5
            if spoils: rt_["bonus"] = [W("^"), dict(share=0.1), D(0.15)]
        if spoils: rt_["spoils"] = spoils
        d = dict(id="run-" + i, name=name, subtitle=f"{names[region]} · Stage {depth + 1}", startSquad=1 if depth == 0 else p["start"],
                 startWeapon="rifle", look=lk, region=region, route=rt_, plan=p, events=[], par=8000 + depth * 5000 + (4000 if hard else 0))
        if i in TERRAIN: d["terrain"] = TERRAIN[i]
        if depth == 0: d["hint"] = "Drag anywhere to steer"
        stages.append(d)

    stage("onramp", "On-Ramp", 0, 1, "harbor", 0, "A f P W G F X L H B F G", "Light hordes", "Starter kit", SP, bosses=["foreman"])
    stage("supply", "Supply Lane", 1, 1, "harbor", 1, "F A W L G X P B F G", "Light hordes", "Extra troops and an attachment", SA, grow=1.1)
    stage("gauntlet", "The Gauntlet", 1, 3, "harbor", 3, "f A F P H S X G P W F G", "Mortar fire, ambushes, elites", "Two perks and bonus spoils", SA)
    stage("depot", "Fuel Depot", 1, 2, "harbor", 0, "F P W B G X A O L F G", "Wrecks and barricades", "Barrels and a mixed pick", SM)
    stage("checkpoint", "Checkpoint", 1, 3, "harbor", 3, "F A S G X K G P W F G", "Red gates and costly bargains", "Contraband and bonus spoils", SA)
    stage("dunes", "Dune Sea", 2, 2, "desert", 0, "F P O G X W L F G", "Open sand and wrecks", "A perk and a weapon", SP)
    stage("canyon", "Red Canyon", 2, 3, "desert", 1, "f A X H G P F O K F G", "Ambushes in the canyon", "Contraband and bonus spoils", SP)
    stage("truckstop", "Truck Stop", 2, 1, "desert", 2, "F C L G O W B X F G", "Scattered hordes", "Plenty of loot", SM, grow=1.08)
    stage("boneyard", "Boneyard", 2, 3, "desert", 3, "X P F O G S X H P F G", "Elite packs", "Two perks and bonus spoils", SA, elites=0.9)
    stage("treeline", "Treeline", 2, 1, "frost", 0, "F P R G X W L F G", "Sliding gates", "Extra troops and a perk", SP, grow=1.08)
    stage("lodge", "Pine Lodge", 2, 2, "frost", 1, "F C L G R W B X F G", "Tires on the slope", "Barrels and a mixed pick", SM)
    stage("glacier", "Glacier Shelf", 2, 3, "frost", 2, "f A X R G P F R K F G", "Avalanches and leapers", "Contraband and bonus spoils", SP)
    stage("switchback", "Switchback", 2, 3, "frost", 2, "X P F R G S X H P F G", "Elite packs on ice", "Two perks and bonus spoils", SA, elites=0.8)
    stage("mesa", "Mesa Pass", 3, 2, "desert", 1, "F A O G X W S F G", "Rockfall and burrowers", "An attachment and a trade", SM)
    stage("mirage", "Mirage Flats", 3, 1, "desert", 0, "F P L G X C O F G", "Thin patrols", "Two picks", SP, grow=1.05)
    stage("refinery", "Refinery", 3, 3, "desert", 2, "F K B G X P H F O W F G", "Burning refinery", "Contraband and bonus spoils", SA)
    stage("overpass", "Overpass", 3, 3, "desert", 3, "X A F O G P X S F G", "Special enemies in force", "Two picks and bonus spoils", SP)
    stage("gorge", "White Gorge", 3, 2, "frost", 1, "F A R G X W S F G", "Narrow ice and rolling stock", "An attachment and a trade", SM)
    stage("relay", "Relay Station", 3, 1, "frost", 0, "F P L G X C R F G", "Thin patrols", "Two picks", SP, grow=1.05)
    stage("summit", "The Summit", 3, 3, "frost", 2, "F K B G X P R F R W F G", "Blizzard and avalanches", "Contraband and bonus spoils", SA, bosses=["plowman"])
    stage("cornice", "Cornice", 3, 3, "frost", 2, "X A F R G P X S F G", "Leapers in force", "Two picks and bonus spoils", SP)
    stage("downtown", "Downtown", 4, 2, "city", 0, "F C R G X W L F G", "Dark streets and ambushes", "A mixed pick", SM)
    stage("ringroad", "Ring Road", 4, 1, "city", 1, "F P L G R X W F G", "Scattered hordes", "Extra troops and a perk", SA, grow=1.08)
    stage("underpass", "Underpass", 4, 3, "city", 2, "f P F G A X S R K F G", "Wave after wave in the dark", "Three picks and bonus spoils", SP, ambush=3)
    stage("interchange", "Interchange", 4, 3, "city", 2, "R A X G P F R S X G", "A maze of dark ramps", "Two picks and bonus spoils", SP)
    stage("spillway", "Spillway", 4, 2, "dam", 0, "F C R G X W L F G", "Blast doors on the crest", "A mixed pick", SM)
    stage("reservoir", "Reservoir", 4, 1, "dam", 1, "F P L G R X W F G", "Light patrols", "Extra troops and a perk", SA, grow=1.08)
    stage("turbines", "Turbine Hall", 4, 3, "dam", 2, "f P F G A X S R K F G", "Fire vents and elites", "Three picks and bonus spoils", SP)
    stage("lockdown", "Lockdown", 4, 3, "dam", 2, "R A X G P F R S X G", "Door after door", "Two picks and bonus spoils", SP)
    stage("plaza", "Civic Plaza", 5, 2, "city", 1, "F P L G X S W B F G", "Heavy hordes", "Reinforcements before the end")
    stage("groundzero", "Ground Zero", 5, 3, "city", 2, "f P X R A G F S F G", "Ambushes and elites", "Two picks and bonus score", bosses=["patientzero"])
    stage("crest", "Dam Crest", 5, 2, "dam", 1, "F C R G X W B L F G", "Heavy hordes", "A mixed pick before the end")
    stage("vault", "The Vault", 5, 3, "dam", 2, "X K F R G P X S F G", "The worst of the horde", "Contraband, a perk, bonus score")
    for s in stages:
        nxt = [o["id"] for o in stages if o["route"]["depth"] == s["route"]["depth"] + 1]
        if nxt: s["route"]["next"] = nxt

    # ---- Endless
    ORDER = ["harbor", "desert", "frost", "city", "dam"]
    POOLS = dict(harbor=["foreman", "dredger", "wrecker"], desert=["hijacker", "broodmother", "wrecker"],
                 frost=["plowman", "hijacker", "bruiser"], city=["broodmother", "hijacker", "bruiser"], dam=["warden", "dredger", "plowman"])
    SPOTS = dict(harbor=["Pier Nine", "Ferry Slip", "Cable Yard"], desert=["Dry Gulch", "Mile Marker", "Dust Bowl"],
                 frost=["Fir Hollow", "Ice Shelf", "Snow Line"], city=["Old Quarter", "Night Market", "Rail Yards"],
                 dam=["Intake", "Penstock", "Control Deck"])
    LEN = 40
    EK, E0, ES, ET_, ER = env("EK", 1.14), env("E0", 0.8), env("ES", 0.6), env("ETR", 0.6), env("ER", 0.15)
    EB0, ESU = env("EB0", 0.85), env("ESU", 0.12)
    endless = []
    def leg(d, side):
        # Legs are shorter than run stages, so the curve climbs more slowly.
        x = min(5.0, 1 + d * ES)
        tier = int(x)
        over = max(0, d - 4)
        region = ORDER[(d // 2 + side * 2 * (d > 0)) % 5] if d else "harbor"
        hard = side == 1
        picks = ["A", "P", "W", "C", "P", "S", "K"]
        a, b = picks[d % 7], picks[(d * 3 + 1 + side) % 7]
        if a == b: b = "C" if a != "C" else "P"
        if d == 0: a, b = "A", "P"
        hz = {"desert": "O", "harbor": "H"}.get(region, "R")
        slots = f"F {a} G {hz} X {b} L F G {'S' if hard else 'G'} {hz} F G"
        bosses = ["patientzero"] if d % 10 == 9 else ["foreman", "dredger"] if d < 2 else POOLS[region]
        p = plan(tier, hard, region, slots, dict(bosses=bosses, tier=tier))
        q = plan(min(5, tier + 1), hard, region, slots, dict(bosses=bosses))
        t = x - tier
        for key in ("start", "end", "power", "diff", "threat", "bossHold", "bossBite", "crowd", "bossHP", "fury", "elites"):
            p[key] = p[key] + (q[key] - p[key]) * t
        g = 1 + 0.08 * over
        sup = max(0.25, 1 - ESU * over)
        p["start"] = int(p["start"] * g); p["end"] = int(p["start"] * (1 + (p["end"] * g / p["start"] - 1) * sup))
        if over: p["supply"] = round(sup, 2)
        p["power"] = round(p["power"] * (1.2 ** over), 1)
        # From the third leg the road partly follows the squad's strength, and past the fifth it presses harder each time.
        k = E0 * (EK ** over)
        p["diff"] = round(p["diff"] * k, 3); p["threat"] = round(p["threat"] * (1 + (k - 1) * 0.4), 3)
        p["bossHP"] = round(p["bossHP"] * k * EB0, 3); p["elites"] = round(min(1.5, p["elites"] + 0.03 * over), 2)
        p["fury"] = round(min(1.8, p["fury"] + 0.1 * over), 2)
        p["bossBite"] *= 1 + 0.03 * over
        for key in ("bossHold", "bossBite", "crowd"): p[key] = round(p[key], 2)
        if d < 3 and hard:
            # The first elite legs are an invitation, not a wall.
            p["champion"] = 0.3; p["ambush"] = 0; p["bossBite"] = round(p["bossBite"] * 0.85, 2); p["fury"] = round(p["fury"] * 0.5, 2)
        if d >= 2: p["track"] = round(min(ET_, ER * (d - 1)), 2)
        if over: p["champion"] = 1.0 if hard else round(min(1.0, 0.2 + 0.05 * over), 2)
        if over > 3 and not hard: p["ambush"] = 1
        rt_ = dict(depth=d, threat=3 if hard else 1, mode="endless",
                   threatText=("Champion boss and ambushes" if over else "Tougher boss and more elites") if hard else "Steady pressure",
                   rewardText="Bonus spoils" if hard else "One pick")
        if d < LEN - 1:
            rt_["spoils"] = [SP, SA, SM][d % 3]
            if hard: rt_["bonus"] = [dict(troops=max(5, int(p["end"] * r["share"] * sup))) if over and "share" in r else r for r in BONUS]
        if hard: rt_["scoreMult"] = 1.5
        if d == 0: rt_["kit"] = [W("*"), P(), D(0.3), F(0.2)]
        lk = (2 if hard else d % 2) if region in ("frost", "city", "dam") else (3 if hard else d % 3)
        endless.append(dict(id=f"end-{d}{'ab'[side]}", name=SPOTS[region][(d + side) % 3], subtitle=f"{names[region]} · Leg {d + 1}",
                            startSquad=p["start"], startWeapon="rifle", look=lk, region=region, route=rt_, plan=p, events=[], par=20000 + d * 5000))
    for d in range(LEN):
        for side in ((0,) if d == 0 else (0, 1)): leg(d, side)
    for s in endless:
        nxt = [o["id"] for o in endless if o["route"]["depth"] == s["route"]["depth"] + 1]
        if nxt: s["route"]["next"] = nxt

    # ---- Boss Rush
    RUSH = [("foreman", "harbor"), ("dredger", "harbor"), ("hijacker", "desert"), ("plowman", "frost"), ("wrecker", "desert"),
            ("broodmother", "city"), ("warden", "dam"), ("bruiser", "city"), ("patientzero", "dam")]
    bname = {b["id"]: b["name"] for b in c["bosses"]}
    rush = []
    RK = env("RUSH", 1.0)
    for d, (bid, region) in enumerate(RUSH):
        n = 120 + d * 30
        p = dict(slots="A P" if d == 0 else ("G W" if d % 3 == 1 else "G C" if d % 2 else "G S"), start=n, end=int(n * 1.15),
                 power=round(60 * (1.22 ** d), 1), diff=1.0, threat=1.0, crowd=1.0, bosses=[bid],
                 bossHP=round(env("RHP", 2.0) * RK * (1 + 0.03 * d), 3), escort=80, elites=0, tags=[], bossHold=1.6,
                 bossBite=round(1.6 + 0.3 * d, 2), champion=1.0, tier=3, fury=round(0.1 + 0.08 * d, 2))
        rt_ = dict(depth=d, threat=3 if d >= 4 else 2, mode="rush", threatText="Champion", rewardText="Two picks")
        if d < len(RUSH) - 1:
            rt_["next"] = [f"rush-{d + 1}"]
            rt_["spoils"] = [SP, SA, SM][d % 3]
            rt_["bonus"] = [dict(share=0.2), W("^"), D(0.25)]
        if d == 0: rt_["kit"] = [W("*"), W("^"), A(), P(), D(0.6), F(0.3)]
        rush.append(dict(id=f"rush-{d}", name=bname[bid], subtitle=f"Boss Rush · {d + 1} of {len(RUSH)}", startSquad=n, startWeapon="rifle",
                         look=(2 if d >= 4 else 0) if region in ("frost", "city", "dam") else 1, region=region, route=rt_, plan=p, events=[], par=15000))

    c["modes"] = [
        dict(id="endless", name="Endless", desc="Enemies scale with your squad and press harder each leg. See how far you last.",
             start="end-0a", length=LEN, par=int(env("EPAR", 900000))),
        dict(id="rush", name="Boss Rush", desc="All nine bosses back to back. Every boss is a champion. Build between fights.",
             start="rush-0", length=len(RUSH), rules=["bossRush"], par=int(env("BPAR", 400000))),
    ]

    # ---- Threat levels
    def th(name, desc, icon, *rules, **k):
        m = mod(name, desc, icon=icon, **k)
        if rules: m["rules"] = list(rules)
        return m
    c["run"]["threats"] = [
        th("Thick Hide", "Hordes have 10% more health.", "horde", hordeHP=1.1),
        th("Ambuscade", "Hordes spring out close to the squad on every road.", "ambush", "ambush"),
        th("Short Fuse", "Bosses enrage sooner.", "boss", "enrage"),
        th("Volatile Strain", "More elites, and most of them explode.", "mutation", "volatile", elites=1.5),
        th("Toll Road", "Every free choice costs 6% of your squad.", "gate", "tithe"),
        th("Minefield", "Fire vents and rollers litter every road.", "hazard", "minefield"),
        th("Ravenous", "Horde bites cost 15% more soldiers.", "horde", bite=1.15),
        th("Barrage", "Every boss adds a rolling barrage.", "boss", "barrage"),
        th("Scarcity", "Choices offer at most two options.", "scarcity", maxChoices=2),
        th("Fog of War", "Forks hide what waits down each road.", "darkness", "blind"),
        th("Desertion", "A tenth of your squad deserts between stages.", "attrition", "attrition"),
        th("Hunting Party", "Special enemies come in pairs.", "horde", "hunters"),
        th("Brittle Plating", "Vehicle armor repairs at half speed.", "attrition", "brittle", bossHP=1.1),
        th("Quick Draw", "Attacks land sooner and hit harder.", "speed", warn=0.88, loss=1.15),
        th("Spoils of War", "Safer routes pay no spoils.", "scarcity", "noSpoils"),
        th("Regrowth", "Elites regenerate unless burned or corroded.", "mutation", "regen", elites=1.3),
        th("Champions", "Every boss is a champion with an extra attack.", "champion", "champions"),
        th("Field Shortage", "Nothing heals or reinforces the squad.", "attrition", "noMedkits"),
        th("Frenzied", "Hordes move faster and bosses attack more often.", "speed", speed=1.1, recover=0.8),
        th("Last Call", "Bosses wear the squad down from the first second.", "boss", "lastCall"),
    ]

    def mu(i, name, desc, icon, score, *rules, **k): return dict(th(name, desc, icon, *rules, **k), id=i, score=score)
    c["run"]["mutators"] = [
        mu("fog", "Blackout", "Every road is dark.", "darkness", 0.25, "fog"),
        mu("mystery", "Blind Gates", "Half of all gates hide their value.", "gate", 0.15, "mystery"),
        mu("allin", "All In", "Every gate multiplies or divides your squad.", "gate", 0.1, "allIn"),
        mu("glass", "Glass Road", "You deal double damage and lose double the soldiers.", "attrition", 0.25, "glassRoad"),
        mu("lone", "Lone Company", "No support units.", "scarcity", 0.25, "lone"),
        mu("noproto", "Standard Issue", "Prototypes never form.", "scarcity", 0.2, "noProto"),
        mu("pistol", "Sidearms Only", "No new weapons drop. Their slots give damage instead.", "scarcity", 0.3, "pistol"),
        mu("contraband", "Hot Cargo", "Start with a random piece of contraband.", "barrel", 0.1, "contraband"),
        mu("stampede", "Stampede", "Barrels roll at the squad.", "barrel", 0.15, "stampede"),
        mu("sliders", "Black Ice", "Gates slide across the road.", "gate", 0.1, "sliders"),
        mu("minefield", "Minefield", "Vents, rollers, and pods on every road.", "hazard", 0.2, "minefield"),
        mu("ambush", "Ambush", "Hordes spring out close to the squad.", "ambush", 0.2, "ambush"),
        mu("hunters", "Hunting Party", "Special enemies come in pairs.", "horde", 0.2, "hunters"),
        mu("volatile", "Powder Keg Elites", "Twice the elites, mostly volatile.", "mutation", 0.2, "volatile", elites=2.0),
        mu("champions", "Champions", "Every boss is a champion.", "champion", 0.3, "champions"),
        mu("enrage", "Hair Trigger", "Bosses enrage sooner and add a barrage.", "boss", 0.3, "enrage", "barrage"),
        mu("elite", "Hard Way", "Every road is an elite route.", "champion", 0.4, "eliteOnly"),
        mu("oneway", "One Way", "Forks offer a single road.", "darkness", 0.15, "oneWay"),
        mu("attrition", "Long March", "Desertion between stages, and nothing heals.", "attrition", 0.35, "attrition", "noMedkits"),
        mu("swarm", "Tidal Wave", "Hordes are 50% larger and faster.", "speed", 0.2, crowd=1.5, speed=1.1),
    ]
    c["run"]["twists"] += [
        mod("High Stakes", "Many gates hide a gamble.", rules=["mystery"], icon="gate"),
        mod("Night March", "Every road is dark. Gates give 10% more recruits.", rules=["fog"], gates=1.1, icon="darkness"),
        mod("Double or Nothing", "Every gate multiplies or divides your squad.", rules=["allIn"], icon="gate"),
        mod("Hot Cargo", "Start with contraband. Hordes have 5% more health.", rules=["contraband"], hordeHP=1.05, icon="barrel"),
        mod("Wanted", "Every boss is a champion. Gates give 15% more recruits.", rules=["champions"], gates=1.15, icon="champion"),
    ]
    c["run"]["acts"] = [dict(name=n, first=f) for n, f in ACTS]
    c["run"]["par"] = int(env("RPAR", 300000))

    # ---- Operations
    ops = c["stages"][:3]
    for s, (les, brief, goal) in zip(ops, [
        ("Steering and gates", "Learn to steer, pick gates, and shoot red gates blue.", dict(stat="survivors", goal=300, desc="Finish with 300 soldiers")),
        ("Splitting fire", "Straddle barrels and dodge mortar fire on the open span.", dict(stat="missed", goal=2, atMost=True, desc="Miss at most 2 barrels")),
        ("Boss weak points", "Face the Wrecker. Break its arm and chase its weak point.", dict(stat="bossLost", goal=20, atMost=True, desc="Lose at most 20 soldiers to the boss")),
    ]):
        s["op"] = dict(lesson=les, brief=brief, chapter="harbor", goal=goal, gentle=True)
        s["region"] = "harbor"
    c["stages"] = ops + stages + content_ops.build(B, names) + endless + rush
    c["feats"] = feats(c)
    return c


def feats(c):
    out = []
    def f(i, name, desc, stat, goal, *unl, total=False, icon="ui_feat"):
        d = dict(id=i, name=name, desc=desc, stat=stat, goal=goal, icon=icon)
        if total: d["total"] = True
        if unl: d["unlocks"] = list(unl)
        out.append(d)
    # Early
    f("firstblood", "First Contact", "Defeat a boss.", "bosses", 1, "perk:flanker", total=True, icon="ui_skull")
    f("nimble", "Nimble", "Dodge 5 attacks in one outing.", "dodges", 5, "perk:minelayer", icon="rule_speed")
    f("roadwise", "Roadwise", "Evade 3 road hazards in one outing.", "evaded", 3, "weapon:disc", icon="rule_hazard")
    f("flipper", "Turncoat", "Shoot 10 red gates blue.", "flips", 10, "perk:insurance", total=True, icon="rule_gate")
    f("salvager", "Salvage Rights", "Break 100 barrels.", "barrels", 100, "perk:locksmith", total=True, icon="rule_barrel")
    f("crossing", "Across the Span", "Clear 2 stages in one run.", "depth", 2, "mode:endless", "perk:snowball", total=True, icon="ui_endless")
    f("chemist", "Field Chemistry", "Set off 300 reactions in one outing.", "reactions", 300, "attachment:corrosive", icon="attach_shock")
    f("streak", "Unbroken", "Kill 2,000 enemies without losing a soldier.", "streak", 2000, "perk:overkill", total=True, icon="ui_kills")
    f("pyro", "Scorched Earth", "Kill 10,000 enemies.", "kills", 10000, "weapon:flamer", total=True, icon="weapon_flamer")
    f("disarm", "Disarmed", "Break 5 boss arms.", "arms", 5, "attachment:concussive", total=True, icon="ui_target")
    f("liberator", "Liberator", "Free 5 caged support units.", "rescues", 5, "support:engineer", total=True, icon="ui_troops")
    f("hunter", "Specialist", "Kill 60 special enemies.", "specials", 60, "weapon:seeker", total=True, icon="ui_target")
    f("highroad", "The Hard Way", "Clear 3 elite routes.", "eliteRoutes", 3, "perk:gambit", total=True, icon="ui_elite")
    f("lucky", "Lucky Streak", "Win 5 gambles on hidden gates.", "luckyGambles", 5, "commander:gambler", total=True, icon="ui_mystery")
    f("sappers", "Demolition Expert", "Break 400 barrels.", "barrels", 400, "commander:sapper", total=True, icon="commander_sapper")
    f("spotter", "Spotter", "Kill 100 elites.", "elites", 100, "support:drone", total=True, icon="rule_mutation")
    f("lights", "Lights On", "Light 10 flares.", "flares", 10, "perk:spotlight", total=True, icon="rule_darkness")
    f("omelette", "Omelette", "Destroy 15 egg pods.", "pods", 15, "perk:meltdown", total=True, icon="rule_mutation")
    f("prototype", "Field Prototype", "Assemble a prototype weapon.", "protos", 1, "perk:arsenal", total=True, icon="ui_damage")
    f("loaded", "Loaded Out", "Hold 12 perks at once.", "perksHeld", 12, "perk:entourage", total=True, icon="ui_manual")
    f("price", "Price of Victory", "Take 6 sacrifice gates.", "sacrifices", 6, "perk:loan", total=True, icon="rule_attrition")
    f("stagger", "Off Balance", "Stagger bosses 20 times.", "staggers", 20, "perk:adrenaline", total=True, icon="rule_boss")
    f("champion", "Giant Killer", "Defeat a champion boss.", "champions", 1, "mode:rush", "mutator:champions", total=True, icon="ui_bossrush")
    f("flawless", "Untouchable", "Defeat 5 bosses without taking a hit from them.", "flawless", 5, "perk:jackpot", total=True, icon="ui_star")
    f("clean", "Clean Driving", "Clear 3 hazardous stages without hitting a road hazard.", "cleanRoad", 3, "perk:decoy", total=True, icon="ui_route")
    f("ambushed", "Eyes Open", "Survive 15 ambushes.", "ambushes", 15, "mutator:ambush", "perk:moths", total=True, icon="rule_ambush")
    f("doors", "Right on Time", "Pass through 20 open blast doors.", "doors", 20, "mutator:minefield", total=True, icon="region_dam")
    # Wins
    f("win", "Long Haul", "Win a run.", "runWins", 1, "mutator:glass", "perk:onetrick", total=True, icon="ui_trophy")
    f("win3", "Seasoned", "Win 3 runs.", "runWins", 3, "mutator:pistol", total=True, icon="ui_trophy")
    f("win10", "Decorated", "Win 10 runs.", "runWins", 10, total=True, icon="ui_trophy")
    for cm, u in zip(c["commanders"], ["mutator:lone", "mutator:contraband", "perk:famine", "perk:bodyguard", "perk:roulette", "perk:shortfuse"]):
        f("win-" + cm["id"], cm["name"] + "'s Star", f"Win with the {cm['name']}.", "win_" + cm["id"], 1, u, total=True, icon="commander_" + cm["id"])
    f("staff", "General Staff", "Win with 3 different commanders.", "commandersWon", 3, "mutator:elite", total=True, icon="ui_medal")
    f("staff6", "Supreme Command", "Win with all 6 commanders.", "commandersWon", 6, total=True, icon="ui_medal")
    f("solo", "No Backup", "Win without a support unit.", "soloWins", 1, "mutator:noproto", total=True)
    f("smuggler", "Smuggler", "Win while carrying 3 pieces of contraband.", "contraWins", 1, "mutator:oneway", total=True)
    f("gauntlet", "Gauntlet Runner", "Win after taking 3 elite routes.", "gauntlet", 1, "mutator:enrage", total=True, icon="ui_elite")
    f("protowin", "Proven Design", "Win holding a prototype.", "protoWins", 1, total=True)
    for t, u in ((3, "mutator:attrition"), (5, "mutator:hunters"), (10, None), (15, None), (20, None)):
        f(f"threat{t}", f"Threat {t}", f"Win a run at Threat {t} or higher.", "threatWon", t, *([u] if u else []), total=True, icon="ui_threat")
    f("mutated", "House Rules", "Win with 3 mutators active.", "mutatorsWon", 3, total=True, icon="ui_mutator")
    f("mutated6", "Chaos Theory", "Win with 6 mutators active.", "mutatorsWon", 6, total=True, icon="ui_mutator")
    # Modes
    f("endless5", "Long Road", "Clear 5 legs in Endless.", "endlessDepth", 5, "mutator:swarm", total=True, icon="ui_endless")
    f("endless10", "Far Horizon", "Clear 10 legs in Endless.", "endlessDepth", 10, total=True, icon="ui_endless")
    f("endless15", "No End in Sight", "Clear 15 legs in Endless.", "endlessDepth", 15, total=True, icon="ui_endless")
    f("rush5", "Halfway There", "Defeat 5 bosses in Boss Rush.", "rushDepth", 5, total=True, icon="ui_bossrush")
    f("rushwin", "Clean Sweep", "Finish Boss Rush.", "rushWins", 1, total=True, icon="ui_bossrush")
    # Operations
    nops = sum(1 for s in c["stages"] if "op" in s)
    f("ops5", "Field Training", "Clear 5 different Operations.", "opsCleared", 5, "mutator:volatile", total=True, icon="ui_operation")
    f("ops10", "Veteran Operator", "Clear 10 different Operations.", "opsCleared", 10, total=True, icon="ui_operation")
    f("opsall", "Full Campaign", "Clear every Operation.", "opsCleared", nops, total=True, icon="ui_operation")
    f("stars20", "Commended", "Earn 20 Operation stars.", "opStars", 20, total=True, icon="ui_star")
    f("stars40", "Distinguished", "Earn 40 Operation stars.", "opStars", 40, total=True, icon="ui_star")
    f("starsall", "Perfect Record", "Earn every Operation star.", "opStars", nops * 3, total=True, icon="ui_star")
    # Regions and bosses
    for r in c["regions"]:
        f("clear-" + r["id"], r["name"], f"Clear 10 stages in {r['name']}.", "clear_" + r["id"], 10, total=True, icon="region_" + r["id"])
    for b in c["bosses"]:
        f("boss-" + b["id"], b["name"].replace("The ", "") + " Down", f"Defeat {b['name']}.", "boss_" + b["id"], 1, total=True, icon="ui_skull")
    for w in c["weapons"]:
        if "proto" in w:
            f("proto-" + w["id"], w["name"], f"Assemble the {w['name']}.", "proto_" + w["id"], 1, total=True, icon="weapon_" + w["id"])
    for w in c["weapons"]:
        if "proto" not in w and w["id"] != "rifle":
            f("winw-" + w["id"], w["name"] + " Ace", f"Win holding the {w['name']}.", "winw_" + w["id"], 1, total=True, icon="weapon_" + w["id"])
    f("army", "Battalion", "Field 600 soldiers at once.", "peak", 600, total=True, icon="ui_troops")
    f("kills50k", "Exterminator", "Kill 250,000 enemies.", "kills", 250000, total=True, icon="ui_kills")
    f("bosses100", "Centurion", "Defeat 100 bosses.", "bosses", 100, total=True, icon="ui_skull")
    f("blitz", "Blitz", "Defeat 5 bosses in under 20 seconds each in one run.", "blitz", 5, icon="ui_timer")
    return out
