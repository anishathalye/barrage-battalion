"""Content for the six-stage run: new weapons, enemies, bosses, perks, support units,
commanders, the chunk library the director assembles roads from, and the route map."""
import os

def env(k, d): return float(os.environ.get(k, d))


def look(mesh, rig, scale=1.0):
    return dict(mesh=mesh, rig=rig, scale=scale)


def weapon(i, name, kind, icon, desc, damage, rate, rng, speed, **k):
    w = dict(id=i, name=name, kind=kind, icon=icon, desc=desc, damage=damage, fireRate=rate, range=rng, speed=speed,
             spread=0.4, splash=0, knockback=1.2, maxStreams=60, structureMultiplier=1.0, levelBonus=0.3, crowdValue=1.0,
             sound=i, look=look(i, 1))
    w.update(k)
    return w


def proto(i, name, icon, desc, base, att, perk, effect, power, **k):
    w = dict(base, id=i, name=name, icon=icon, desc=desc, sound=base["sound"],
             proto=dict(base=base["id"], attachment=att, perk=perk, effect=effect, power=power))
    w.update(k)
    return w


def build(B):
    L, R = B.L, B.R
    add, mult, T, W, D, F, X, A, P, U = B.add, B.mult, B.T, B.W, B.D, B.F, B.X, B.A, B.P, B.U

    # ---- Weapons
    rifle, minigun, rocket = B.weapons
    rifle.update(icon="scope", desc="Steady, accurate fire at medium range.", sound="rifle")
    minigun.update(damage=1.5, icon="hurricane", desc="A wide stream of fire that cuts through crowds.", sound="mini")
    rocket.update(damage=20, crowdValue=1.0, icon="burst.fill", desc="Heavy blasts that clear crowds and shatter chilled enemies.", sound="rocket")
    shotgun = weapon("shotgun", "Shotgun", "bullet", "aqi.medium", "A fan of pellets. Brutal up close, weak at range.",
                     10.5, 2.2, 19, 50, pellets=5, fan=0.14, falloff=0.5, cleave=1.0, knockback=4, maxStreams=24,
                     reachScale=1.0, crowdValue=0.75)
    grenade = weapon("grenade", "Grenade Launcher", "grenade", "circle.hexagongrid.fill",
                     "Lobs shells over the front rank. They bounce and blast twice.",
                     16, 1.2, 24, 30, splash=2.4, bounces=1, knockback=3.5, maxStreams=9, spread=1.2, crowdValue=1.15,
                     structureMultiplier=1.0)
    tesla = weapon("tesla", "Tesla Gun", "arc", "bolt.horizontal.fill", "Lightning chains through five enemies and shocks them.",
                   6.5, 2.4, 20, 80, chain=5, chainRange=3.2, knockback=0.3, maxStreams=12, crowdValue=1.45,
                   structureMultiplier=1.2)
    sniper = weapon("sniper", "Anti-Materiel Rifle", "bullet", "target", "Long-range rounds pierce a whole line and seek out elites and specials.",
                    21, 0.8, 32, 110, pierce=4, hunter=1.4, spread=0.1, knockback=3, maxStreams=12, heavy=True,
                    crowdValue=1.4)
    mg = dict(minigun, look=look("minigun", 1))
    rk = dict(rocket, look=look("rocket", 1))
    protos = [
        proto("stormcaller", "Stormcaller", "cloud.bolt.rain.fill", "A storm of lightning chains across the whole road.",
              tesla, "split", "amplifier", "storm", 0.6, chain=9, chainRange=4.5, damage=8),
        proto("inferno", "Inferno", "flame.circle.fill", "Rocket blasts leave the road ablaze.",
              rk, "incendiary", "wildfire", "inferno", 0.4, damage=21),
        proto("cluster", "Cluster Launcher", "circle.grid.cross.fill", "Every grenade bursts into a ring of bomblets.",
              grenade, "split", "demolitions", "cluster", 0.5, damage=19),
        proto("railgun", "Railgun", "line.diagonal.arrow", "A rail slug pierces everything in its lane, shields included.",
              sniper, "impact", "hunter", "rail", 0.6, damage=34, pierce=30, breaker=2.0),
        proto("flak", "Flak Cannon", "aqi.high", "Flak bursts inside the crowd and shreds shields.",
              shotgun, "impact", "closequarters", "flak", 2.0, damage=13, range=21, breaker=1.5),
        proto("cryocannon", "Cryo Cannon", "snowflake.circle.fill", "Rounds freeze whatever they hit and set off shatters.",
              mg, "cryo", "frenzy", "shatter", 2.0, damage=1.8),
        proto("venom", "Venom Spitter", "allergens", "Venom eats through shields and armor, and kills burst.",
              mg, "shock", "bounty", "venom", 1.2, damage=1.8, breaker=2.0),
    ]
    weapons = B.weapons + [shotgun, grenade, tesla, sniper] + protos

    # ---- Enemies
    sh, sp, bl = B.enemies
    sh.update(desc="Slow and endless.")
    sp.update(desc="Fast and fragile. Weaves across the road.")
    bl.update(desc="Bursts when killed and takes the crowd around it along.")

    def foe(i, name, beh, desc, hp, speed, radius, cost, bite, mass, scale, power, reach, lk, **k):
        return dict(id=i, name=name, behavior=beh, desc=desc, hp=hp, speed=speed, radius=radius, homing=k.pop("homing", 1.0),
                    cost=cost, bite=bite, mass=mass, scale=scale, power=power, reach=reach, look=lk, **k)
    enemies = B.enemies + [
        foe("riot", "Riot Zombie", "riot", "Its shield soaks up bullets from the front. Blasts, lightning, and angled shots get past it.",
            40, 2.3, 0.45, 3, 2, 3, 1.1, 1.5, 0, look("riot", 2)),
        foe("saboteur", "Saboteur", "saboteur", "Runs to the nearest gate and drains it. Kill it before it gets there.",
            45, 5.0, 0.38, 2, 1, 1, 1.05, 0.12, 34, look("saboteur", 3)),
        foe("spitter", "Spitter", "spitter", "Hangs back and lobs acid at a marked lane. Step out of the mark.",
            70, 2.4, 0.45, 3, 1.5, 2, 1.1, 0.15, 24, look("spitter", 2), homing=0.6),
        foe("charger", "Charger", "charger", "Marks a lane, then stampedes down it. Sidestep to dodge.",
            160, 2.8, 0.7, 5, 4, 6, 1.2, 0.4, 28, look("charger", 3), homing=0.6),
        foe("screamer", "Screamer", "screamer", "Its scream speeds up everything nearby. Kill it to stun the crowd around it.",
            70, 2.6, 0.42, 3, 1, 1.5, 1.1, 0.4, 16, look("screamer", 2), homing=0.8),
    ]
    for e in enemies:
        B.EHP[e["id"]] = e["hp"]; B.EBITE[e["id"]] = e["bite"]

    # ---- Bosses
    slam, sweep, summon, dropg, dropb = B.slam, B.sweep, B.summon, B.dropg, B.dropb
    K = B.LOSSK
    def flood(w=1.6, r=2.6, loss=0.3, dur=3.0):
        return dict(kind="flood", windup=w, recover=r, loss=round(loss * K, 2), duration=dur)
    def rush(w=1.5, r=1.3, loss=0.5, width=3.6):
        return dict(kind="rush", windup=w, recover=r, width=width, lanes=1, loss=round(loss * K, 2))
    def hijack(a=6, b=10, r=1.8):
        return dict(kind="hijack", windup=0.8, recover=r,
                    gates=[dict(x=0, width=4.5, add=a, perPoint=round(1000 * 3.0 / (2 * b), 1), max=b)])

    B.foreman.update(desc="A drill-armed brute. Break its drills to stop the slams.", sound="foreman")
    B.wrecker.update(desc="Swings a wrecking ball across the road.", sound="wrecker")
    dredger = B.boss("dredger", "The Dredger", [
        dict(below=1.0, speed=0.4, attacks=[flood(), slam(1.5, 0.8, 0.4), dropg(4, 8, 0.8), flood(1.5)]),
        dict(below=0.5, speed=0.5, attacks=[flood(1.5, 2.6, 0.35), summon(50, "sprinter", r=0.7), slam(1.4, 0.8, 0.45),
                                             dropb(troops=8), flood(1.4, 2.6, 0.35)]),
    ], secs=17, escort=45, bite=0.1, ss=1.0, crush=0.1, arm="BUCKETS", height=7.5, expose=14)
    dredger.update(desc="Climbs onto one side of the road and floods that half.", sound="dredger",
                   look=look("dredger", 4))
    hijacker = B.boss("hijacker", "The Hijacker", [
        dict(below=1.0, speed=0.4, attacks=[hijack(), slam(1.4, 0.8, 0.45), sweep(1.5, 0.8, 0.45), hijack(5, 10)]),
        dict(below=0.6, speed=0.45, attacks=[hijack(6, 12), slam(1.3, 0.7, 0.5, 2, 3.0), summon(60, r=0.7),
                                              sweep(1.4, 0.7, 0.5), dropb(damage=0.15)]),
        dict(below=0.25, speed=0.55, attacks=[hijack(8, 12), sweep(1.3, 0.7, 0.5), slam(1.2, 0.7, 0.55, 2, 3.0)]),
    ], secs=21, expose=17, crush=0.11, escort=50, bite=0.12, ss=1.0, arm="ANTENNA", height=7.5)
    hijacker.update(desc="Rewrites your gates as penalties. Shoot them back up, or let them pass and backfire.", sound="hijacker",
                    look=look("hijacker", 4), armOffset=3.0, radius=2.2)
    bruiser = B.boss("bruiser", "The Bruisers", [
        dict(below=1.0, speed=0.35, attacks=[rush(1.6, 1.0, 0.45), rush(1.5, 1.1, 0.45), dropg(5, 10, 0.8), sweep(1.6, 0.9, 0.45)]),
        dict(below=0.55, speed=0.45, attacks=[rush(1.4, 0.8, 0.5), rush(1.3, 0.9, 0.5), summon(80, r=0.7),
                                               sweep(1.4, 0.8, 0.5), dropg(6, 12, 0.8)]),
        dict(below=0.25, speed=0.5, attacks=[rush(1.25, 0.7, 0.55), rush(1.25, 0.7, 0.55), sweep(1.3, 0.7, 0.55), dropb(troops=10)]),
    ], secs=24, expose=20, crush=0.12, escort=60, bite=0.2, ss=1.3, arm="GAUNTLET", height=5.1)
    bruiser.update(desc="Twins that charge down lanes. Fell one and the other revives it unless you finish fast.", sound="bruiser",
                   pair=8.0, radius=1.5, armOffset=1.6, armRadius=0.8, look=look("bruiser", 4))
    for k in ("armHP", "weakRadius", "weakMultiplier", "weakPeriod"): bruiser.pop(k)
    bosses = [B.foreman, B.wrecker, dredger, hijacker, bruiser]

    # ---- Perks
    perk = B.perk
    def bad(i, kind, name, icon, desc, power, cost, value, **k):
        return perk(i, kind, name, icon, desc, power, value, cost=cost, **k)
    for pk in B.perks:
        if pk["id"] == "rally": pk.update(desc="Every 250 kills recruits a few soldiers.", power=0.03, threshold=250)
        if pk["id"] == "scavenger": pk.update(desc="Each barrel you break recruits a few soldiers.", power=0.015)
    perks = B.perks + [
        perk("twingate", "twinGate", "Twin Gate", "rectangle.split.2x1.fill", "The first blue gate you take each stage gives double.", 1.0, 0.25),
        perk("amplifier", "amplifier", "Amplifier", "dot.radiowaves.left.and.right", "An amplifier gate appears ahead of every large horde. Shots through it hit 60% harder.", 0.6, 0.28),
        perk("corpsebomb", "corpseBomb", "Corpse Bomb", "burst", "One kill in eight explodes.", 0.12, 0.25),
        perk("ram", "ram", "Battering Ram", "arrow.right.to.line", "Crashing into a barrel with under half its health left breaks it for free.", 0.5, 0.2),
        perk("overcharge", "overcharge", "Overcharge", "battery.100percent.bolt", "Shootable gates can climb 40% past their limit.", 0.4, 0.22),
        perk("slug", "slug", "Slug Rounds", "arrow.up.to.line", "Every so often a shot becomes a heavy slug that pierces the whole line.", 3, 0.25, threshold=12),
        perk("airstrike", "airstrike", "Air Support", "airplane", "Every dodge calls in an airstrike.", 2.5, 0.25),
        perk("phalanx", "phalanx", "Phalanx", "square.grid.3x3.fill", "Hold your lane to build up to +35% damage.", 0.35, 0.25),
        perk("momentum", "momentum", "Momentum", "wind", "Keep weaving to build up to +40% damage.", 0.4, 0.25),
        perk("bounty", "bounty", "Bounty Hunter", "dollarsign.circle.fill", "Each elite or special enemy killed recruits a few soldiers.", 0.015, 0.25),
        perk("secondwind", "secondWind", "Second Wind", "heart.circle.fill", "Once per run, a wiped-out squad comes back with 30% of its peak strength.", 0.3, 0.25),
        perk("martyr", "martyr", "Martyrdom", "flame", "Soldiers lost in combat explode and damage nearby enemies.", 1.5, 0.2),
        perk("spite", "spite", "Spite", "hand.thumbsdown.fill", "Each red gate you take gives +8% damage for the rest of the run.", 0.08, 0.22),
        perk("mirror", "mirror", "Mirror Gate", "rectangle.on.rectangle", "Blue gates also give half of another blue gate in the same row.", 0.5, 0.25),
        perk("wildfire", "wildfire", "Wildfire", "smoke.fill", "Burning enemies spread fire when they die.", 1.0, 0.2),
        perk("echo", "echo", "Echo", "waveform", "Once per stage, a free choice also gives you another option from the row.", 1, 0.32),
        perk("closequarters", "closeQuarters", "Close Quarters", "figure.boxing", "+40% damage to enemies within 10 m.", 0.4, 0.25, threshold=10),
        perk("hunter", "hunter", "Big Game", "pawprint.fill", "+50% damage to elites and special enemies.", 0.5, 0.22),
        bad("glass", "glass", "Glass Rounds", "diamond.fill", "+60% damage. You lose 40% more soldiers.", 0.6, 0.4, 0.3),
        bad("blackmarket", "blackMarket", "Black Market", "bag.fill", "Damage and fire rate boosts are 80% stronger. Gates give 20% fewer soldiers.", 0.8, 0.2, 0.3),
        bad("overdraft", "overdraft", "Overdraft", "creditcard.fill", "Gain 50% more soldiers now. Lose 10% at the start of every later stage.", 0.5, 0.1, 0.25),
        bad("volatile", "volatile", "Volatile Mix", "exclamationmark.triangle.fill", "Explosions are 80% bigger and stronger. Close blasts cost soldiers.", 0.8, 0.03, 0.28),
        bad("tunnel", "tunnel", "Tunnel Vision", "eye.trianglebadge.exclamationmark.fill", "Enemies straight ahead take 60% more damage. Your fire covers a narrower front.", 0.6, 0.5, 0.28),
        bad("cursed", "cursed", "Cursed Banner", "flag.slash.fill", "Gates give 35% more soldiers. Hordes have 20% more health.", 0.35, 0.2, 0.28),
        bad("hotbarrel", "hotBarrel", "Hot Barrel", "thermometer.high", "+50% fire rate. Lose 1% of your squad every 6 seconds.", 0.5, 0.01, 0.28),
        bad("bloodmoney", "bloodMoney", "Blood Money", "banknote.fill", "Kills recruit a few soldiers. Red gates cost double.", 0.0002, 1.0, 0.28),
    ]

    # ---- Supports
    volt, tank = B.supports
    volt["share"] = 0.25; tank["share"] = 0.25
    volt["value"] = 0.5; tank["value"] = 0.55
    supports = B.supports + [
        dict(id="gunner", name="Cpl. Hale", icon="figure.strengthtraining.traditional", slot="flank", role="gun", slow=0.6,
             desc="Heavy gunner on your flank. Suppressing fire pins enemies in place.",
             share=0.25, minDPS=50, fireRate=6, range=22, splash=1.2, radius=0.6, value=0.5,
             look=look("hero_gunner", 1)),
        dict(id="doc", name="Doc Reyes", icon="cross.circle.fill", slot="flank", role="medic", power=0.35,
             desc="Medic on your flank. Every few seconds, brings back 35% of the soldiers just lost.",
             share=0.1, minDPS=20, fireRate=3, range=18, splash=0.8, radius=0.6, value=0.5,
             look=look("hero_medic", 1)),
        dict(id="jeep", name="Ram Jeep", icon="car.fill", slot="front", role="ram", power=0.6,
             desc="Smashes through barricades and weakened barrels, and clears spike strips.",
             share=0.2, minDPS=40, fireRate=5, range=22, splash=0.8, armor=0.15, regen=0.03, radius=1.1, value=0.5,
             look=look("veh_jeep", 7, 0.95)),
        dict(id="mech", name="Stomper Mech", icon="figure.walk.motion", slot="front", role="stomp", power=1.2,
             desc="Soaks up bites. Its stomp stuns and crushes everything nearby.",
             share=0.2, minDPS=40, fireRate=1.2, range=22, splash=2.0, heavy=True, armor=0.25, regen=0.03, radius=1.2, value=0.55,
             look=look("veh_mech", 1, 0.95)),
    ]

    # ---- Commanders
    def mod(name, desc, **k): return dict(name=name, desc=desc, **k)
    commanders = [
        dict(id="captain", name="Captain", icon="star.fill", color=[0.3, 0.6, 1.0],
             desc="A steady officer with a balanced company.",
             rules=["Standard rules", "Starts with a random perk"], startPerk="*"),
        dict(id="quartermaster", name="Quartermaster", icon="shippingbox.fill", color=[1.0, 0.7, 0.2],
             desc="Lives off salvage and deals in contraband.",
             rules=["Barrels take 30% less fire", "Claim both barrels of a linked pair", "Contraband turns up twice as often",
                    "Gates give 15% fewer soldiers"],
             mod=mod("Quartermaster", "", barrelHP=0.7, gates=0.85), unlinked=True, contraband=2.0),
        dict(id="ranger", name="Ranger", icon="scope", color=[0.4, 0.9, 0.5],
             desc="Leads a small, elite fireteam.",
             rules=["At most 30 soldiers", "Extra recruits become veterancy and add damage", "Shots pierce one extra enemy",
                    "Stronger focused fire and a narrow formation"],
             cap=30, overflow=env("OVF", 1.0), spacing=0.95, width=1.1, bodies=12, steer=1.25, pierce=1, focus=0.4,
             mod=mod("Ranger", "", damage=env("RDMG", 1.0))),
        dict(id="marshal", name="Marshal", icon="shield.lefthalf.filled.badge.checkmark", color=[1.0, 0.4, 0.35],
             desc="Commands from behind heavy support.",
             rules=["Starts with a support unit", "Support units deal 60% more damage", "More support caches",
                    "Your soldiers deal 25% less damage"],
             startSupport="*", mod=mod("Marshal", "", support=1.6, damage=env("MDMG", 0.75), supports=1.5), unlockAct=2),
    ]

    # ---- Chunks
    chunks = []
    REF, SECS, TH, CROWD = 100, 2.8 * 0.9, 1.0 * 0.9, 240

    def chunk(i, role, fn, ref=REF, **k):
        s = B.Stage(1.0, m=1.0, id=i, startSquad=ref, startWeapon="rifle")
        s.biteCap = 50.0
        dps0, n0 = s.dps(), s.n
        fn(s)
        c = dict(id=i, role=role, length=round(s.z, 1), ref=ref, refDPS=round(dps0, 1),
                 growth=round(max(0, s.n / n0 - 1), 3), gain=round(s.m - 1, 3), events=sorted(s.d["events"], key=lambda e: e["at"]))
        c.update(k)
        chunks.append(c)
        return c

    # Openings
    def opening(a, b, m, c):
        def f(s):
            s.pick(a, b, dz=14); s.pick(X(m), c, dz=14)
        return f
    for i, (a, b, m, c) in enumerate([(5, 3, 2, 4), (6, 2, 2, 5), (4, 3, 2.5, 5), (7, 3, 1.5, 6)]):
        ch = chunk(f"open{i}", "I", opening(a, b, m, c), ref=1)
        ch.update(ref=0, growth=round((1 + a) * m, 1))
    chunk("entry", "E", lambda s: s.pick(0.2, 0.1, dz=24))
    chunk("entry2", "E", lambda s: s.pick(X(1.2), 0.1, dz=24))

    g = 0.3
    def gchunk(i, fn, **k): chunk(i, "G", fn, **k)
    gchunk("g-pick", lambda s: s.pick(g, 0.13), tags=["safe"])
    gchunk("g-pick-h", lambda s: s.pick(g, -0.2), tags=["hard"])
    gchunk("g-mult", lambda s: s.pick(X(1.3), 0.13), tags=["safe"])
    gchunk("g-mult-h", lambda s: s.pick(X(1.3), X(0.5)), tags=["hard"])
    gchunk("g-risk", lambda s: s.risk(0.15, 0.35, 0.48, 1.7))
    gchunk("g-risk2", lambda s: s.risk(0.12, 0.45, 0.52, 1.9))
    gchunk("g-trio", lambda s: s.trio(0.18, 0.45, 0.5, -0.25, 1.9), tags=["hard"])
    def dbl(s):
        s.go(); s.gates(s.deep(R, -0.5, 0.5, 1.9), s.deep(L, -0.2, 0.33, 1.3))
    gchunk("g-double", dbl, tags=["hard"])
    def ctr(s):
        s.go(); s.gates(add(-3.7, -25, w=3.5), mult(0, 1.3, w=3.5), add(3.7, -25, w=3.5))
    gchunk("g-center", ctr, tags=["hard"])
    def drift(s):
        s.go(); s.gates(dict(x=0, width=3.4, mult=1.36, slide=3.4, slideSpeed=1.2))
    gchunk("g-drift", drift, tags=["safe"])
    def ladder(s):
        s.pick(0.14, 0.06); s.pick(0.14, 0.06, dz=12)
    gchunk("g-ladder", ladder, tags=["safe"])
    def four(s):
        s.go(); s.gates(*[add(-4.1 + 2.73 * i, v, w=2.6) for i, v in enumerate((10, 30, -15, 18))])
    gchunk("g-four", four, minDepth=1)
    def swing(s):
        s.go(); s.gates(dict(s.deep(0, -0.3, 0.5, 1.6, w=4.0), slide=3.0, slideSpeed=1.0))
    gchunk("g-swing", swing, minDepth=1)

    def fchunk(i, fn, role="F", **k): chunk(i, role, fn, **k)
    fchunk("f-surge", lambda s: s.surge(CROWD, SECS, threat=TH))
    fchunk("f-heavy", lambda s: s.surge(CROWD, SECS, bloaters=2, threat=TH))
    fchunk("f-mixed", lambda s: s.surge(CROWD, SECS * 0.9, sprinters=20, threat=TH * 0.9))
    fchunk("f-bombs", lambda s: s.surge(CROWD, SECS * 0.9, bloaters=1, bombs=2, threat=TH * 0.9))
    fchunk("f-pincer", lambda s: B.pincer(s, CROWD, SECS, TH))
    fchunk("f-powder", lambda s: B.powder(s, CROWD, SECS, TH))
    fchunk("f-shelled", lambda s: B.shelled(s, CROWD, SECS, TH), tags=["hard"])
    fchunk("f-stampede", lambda s: B.stampede(s, CROWD, SECS, TH))
    fchunk("f-wave", lambda s: s.surge(320, SECS * 1.05, bloaters=3, threat=TH), minDepth=2)
    def column(s):
        s.go(22)
        s.horde(160, SECS * 0.9, w=5, depth=18, threat=TH * 0.9)
        s.z += 18
    fchunk("f-column", column)
    def checker(s):
        s.go(22)
        for i in range(4):
            s.horde(55, SECS / 4, x=(2.6 if i % 2 else -2.6), w=5, dz=i * 9, depth=5, threat=TH * 0.4)
        s.z += 32
    fchunk("f-checker", checker)
    fchunk("f-flank", lambda s: s.flank(40, SECS * 0.6))

    # Special fights
    def spec(s, e, n, secs, dz=0, x=0, w=8, depth=3, threat=None):
        s.horde(n, secs, e, x=x, w=w, dz=dz, depth=depth, threat=threat if threat is not None else 0.08 * n)
    def xchunk(i, need, fn, **k): chunk(i, "X", fn, needs=[need], **k)
    def shieldwall(s):
        s.go(22); spec(s, "riot", 4, 0.4, w=8, depth=1.5); s.horde(140, SECS * 0.6, w=9, dz=5, depth=10, threat=TH * 0.8); s.z += 15
    xchunk("x-shieldwall", "riot", shieldwall)
    def shieldflank(s):
        s.go(22); spec(s, "riot", 3, 0.35, x=2.8, w=4, depth=1.5); s.horde(100, SECS * 0.45, x=2.6, w=5, dz=3, depth=8, threat=TH * 0.8)
        s.horde(80, SECS * 0.35, x=-2.8, w=4.5, dz=14, depth=7, threat=TH * 0.6); s.z += 22
    xchunk("x-shieldflank", "riot", shieldflank)
    def sabotage(s):
        s.go(14); s.horde(70, SECS * 0.4, depth=4, threat=TH * 0.5)
        s.pick(0.25, 0.12, dz=24); spec(s, "saboteur", 2, 0.35, dz=6, w=8, depth=2); s.z += 8
    xchunk("x-sabotage", "saboteur", sabotage)
    def sabotage2(s):
        s.go(14); s.horde(24, 0.4, "sprinter", depth=3, threat=0.4)
        s.risk(0.12, 0.3, 0.4, 1.6, dz=24); spec(s, "saboteur", 3, 0.45, dz=6, w=9, depth=4); s.z += 10
    xchunk("x-sabotage2", "saboteur", sabotage2)
    def battery(s):
        s.go(22); s.horde(130, SECS * 0.6, w=9, depth=7, threat=TH * 0.9); spec(s, "spitter", 3, 0.6, dz=12, w=8); s.z += 16
    xchunk("x-battery", "spitter", battery)
    def crossfire(s):
        s.go(22); spec(s, "spitter", 2, 0.4, x=3.5, w=2.5); spec(s, "spitter", 2, 0.4, x=-3.5, w=2.5, dz=8)
        s.horde(110, SECS * 0.55, w=6, dz=4, depth=8, threat=TH * 0.8); s.z += 14
    xchunk("x-crossfire", "spitter", crossfire)
    def stampede2(s):
        s.go(22); spec(s, "charger", 1, 0.8, x=2, w=2, depth=1, threat=0.15); s.horde(120, SECS * 0.6, dz=6, depth=7, threat=TH * 0.9)
        spec(s, "charger", 1, 0.8, x=-2.5, w=2, dz=20, depth=1, threat=0.15); s.z += 22
    xchunk("x-charge", "charger", stampede2)
    def herd(s):
        s.go(22)
        for i, x in enumerate((-3, 3, 0)): spec(s, "charger", 1, 0.7, x=x, w=1.5, dz=i * 10, depth=1, threat=0.15)
        s.horde(80, SECS * 0.35, dz=26, depth=4, threat=TH * 0.6); s.z += 30
    xchunk("x-herd", "charger", herd, minDepth=2)
    def rally(s):
        s.go(22); s.horde(160, SECS * 0.7, w=9, depth=12, threat=TH * 0.85); spec(s, "screamer", 2, 0.4, dz=12, w=6, depth=2); s.z += 15
    xchunk("x-rally", "screamer", rally)
    def choir(s):
        s.go(22)
        for i, x in enumerate((2.6, -2.6)):
            s.horde(90, SECS * 0.4, x=x, w=5, dz=i * 14, depth=7, threat=TH * 0.7); spec(s, "screamer", 1, 0.3, x=x, w=2, dz=i * 14 + 8, depth=1)
        s.z += 24
    xchunk("x-choir", "screamer", choir)

    # Strikes
    def hchunk(i, xs, **k):
        def f(s):
            s.strike(*xs, width=4.0 if all(x is None for x in xs) else 5.0, gap=14 if len(xs) < 3 else 12, dz=16); s.z += 2
        chunk(i, "H", f, **k)
    hchunk("h-one", [None], tags=["safe"]); hchunk("h-sides", [R, L]); hchunk("h-two", [None, None], minDepth=1)
    hchunk("h-mixed", [R, None], minDepth=1); hchunk("h-three", [None, R, L], tags=["hard"]); hchunk("h-zig", [R, L, R], tags=["hard"])

    # Loot
    t = 0.1
    def lchunk(i, fn, **k): chunk(i, "L", fn, **k)
    lchunk("o-split", lambda s: s.split([T(t), D(0.1), T(t)], 130, 1.4))
    lchunk("o-split2", lambda s: s.split([F(0.1), T(t), T(t)], 130, 1.4))
    lchunk("o-pair", lambda s: s.pair(T(0.12), D()))
    lchunk("o-pair2", lambda s: s.pair(F(), T(0.12)))
    lchunk("o-trade", lambda s: s.loot(1.0, alt=T(0.25), **D(0.25)))
    lchunk("o-trade2", lambda s: s.loot(1.0, alt=T(0.25), **F(0.25)))
    def convoy(s):
        s.go()
        for i, rw in enumerate((T(t), F(0.1), T(t))): s.barrel(2.0 if i % 2 == 0 else -2.0, 0.5, dz=i * 10, take=0.7, **rw)
        s.z += 22
    lchunk("o-convoy", convoy)
    def stash(s):
        s.go(); s.barrel(0, 1.4, take=0.8, troops=0.15, damage=0.15)
    lchunk("o-stash", stash, minDepth=1)
    chunk("b-wall", "B", lambda s: s.wall(0.04, rows=2))
    chunk("b-wall3", "B", lambda s: s.wall(0.03, rows=3))

    # Obstacles
    def wreck(s, x, dz=0, w=2.0, ln=8.0): s.ev(dz, kind="obstacle", obstacle="wreck", x=x, width=w, depth=ln)
    def spikes(s, x, dz=0, w=3.6, ln=3.0): s.ev(dz, kind="obstacle", obstacle="spikes", x=x, width=w, depth=ln, loss=0.2)
    def amp(s, x, dz=0, m=1.5, slide=0): s.ev(dz, kind="amp", x=x, width=3.6, hpScale=m, depth=slide)
    def barricade(s, x, dz=0, secs=0.8): s.barrel(x, secs, "barricade", dz=dz, take=0, r=1.5, troops=0.06)
    def ochunk(i, fn, region="desert", **k):
        if region: k["region"] = region
        chunk(i, "O", fn, **k)
    def lane(s, x, v, dz):
        s.ev(dz, kind="gates", gates=[add(x, s.amt(v), w=4.0)]); s.n += s.amt(v) * 0.6
    def divider(s):
        # One lane holds loot, the other a horde with a gate behind it.
        s.go(22); wreck(s, 0, ln=16)
        s.barrel(3.2, 0.6, dz=6, take=0.6, **D()); s.barrel(3.2, 0.5, dz=14, take=0.6, **T(0.08))
        s.horde(90, 1.3, x=-3.2, w=4, dz=6, depth=8, threat=0.7); lane(s, -3.2, 0.2, 18); s.z += 20
    ochunk("w-divider", divider)
    def fork(s):
        s.go(22); wreck(s, 0, ln=14)
        s.ev(15, kind="gates", gates=[add(3.2, 15, w=4.0), s.deep(-3.2, -0.3, 0.4, 1.6, w=4.0)]); s.n += 22; s.z += 16
    ochunk("w-fork", fork)
    def slalom(s):
        s.go(22); wreck(s, 4.3, ln=8); s.horde(70, 0.9, x=-2, w=6, dz=8, depth=5, threat=0.5)
        wreck(s, -4.3, 22, ln=8); s.horde(70, 0.9, x=2, w=6, dz=30, depth=5, threat=0.5); s.z += 36
    ochunk("w-slalom", slalom)
    def pileup(s):
        s.go(22); wreck(s, 0, ln=12); spikes(s, 3.3, 2, w=4.0); s.barrel(3.3, 0.5, dz=10, take=0.4, **D(0.2))
        s.horde(100, 1.3, x=-3.2, w=4, dz=10, depth=8, threat=0.8); s.z += 20
    ochunk("w-pileup", pileup)
    def cover(s):
        s.go(22); wreck(s, -4.3, ln=12); amp(s, 1.5, 4); s.horde(160, SECS * 0.9, x=1.5, w=7, dz=14, depth=9, threat=TH); s.z += 24
    ochunk("w-cover", cover)
    def field(s):
        s.go(22); spikes(s, -3.6); spikes(s, 3.6, 16); spikes(s, -3.6, 32); s.z += 34
    ochunk("w-spikes", field, region=None)
    def spikerun(s):
        s.go(22); spikes(s, -4.4, w=2.2); spikes(s, 4.4, w=2.2); s.horde(100, 1.3, w=5, dz=10, depth=8, threat=0.8); s.z += 18
    ochunk("w-funnel", spikerun, region=None)
    def roadblock(s):
        s.go(22); barricade(s, -3.6, secs=0.6); barricade(s, -0.4, secs=0.6); s.horde(90, 1.1, dz=10, depth=5, threat=0.7); s.z += 16
    ochunk("w-block", roadblock, region=None)
    def ampfield(s):
        s.go(22); amp(s, 2.5); s.horde(180, SECS, dz=14, depth=12, threat=TH * 0.9); s.z += 24
    ochunk("w-amp", ampfield, region=None)
    def ampdrift(s):
        s.go(22); amp(s, 0, m=1.7, slide=3.0); s.horde(180, SECS, dz=14, depth=12, threat=TH * 0.9); s.z += 24
    ochunk("w-ampdrift", ampdrift, region=None, minDepth=1)

    # Fixed slots
    chunk("a-pick", "A", lambda s: s.choose(A(), A(), A(), dz=24))
    chunk("p-pick", "P", lambda s: s.choose(P(), P(), P(), dz=24))
    chunk("c-pick", "C", lambda s: s.choose(A(), P(), D(0.3), dz=24))
    chunk("c-pick2", "C", lambda s: s.choose(A(), P(), F(0.3), dz=24))
    chunk("c-pick3", "C", lambda s: s.choose(P(), P(), W("^"), dz=24), minDepth=1)
    chunk("k-pick", "K", lambda s: s.choose(P("!"), P("!"), dict(share=0.06), dz=24))
    chunk("s-dmg", "S", lambda s: s.sacrifice(0.3, 0.12, dz=24, damage=0.5))
    chunk("s-rate", "S", lambda s: s.sacrifice(0.25, 0.12, dz=24, fireRate=0.45))
    chunk("s-both", "S", lambda s: s.sacrifice(0.35, 0.12, dz=24, damage=0.35, fireRate=0.35))
    chunk("s-perk", "S", lambda s: s.sacrifice(0.25, 0.12, dz=24, perk="*"), minDepth=1)
    chunk("u-cage", "U", lambda s: s.rescue("*", 0.9))
    chunk("u-pick", "U", lambda s: s.choose(U(), U(), dz=24, gain=0.35))
    def wchunk(i, fn, **k):
        ch = chunk(i, "W", fn, **k); ch["gain"] = 0.25
    wchunk("w-first", lambda s: s.choose(W("*"), W("*"), dz=22), tags=["first"])
    wchunk("w-new", lambda s: s.loot(0.9, alt=W("^"), weapon="*"))
    wchunk("w-two", lambda s: s.choose(W("*"), W("*"), W("^"), dz=24))
    wchunk("w-trade", lambda s: s.loot(0.9, alt=T(0.2), weapon="*"))
    wchunk("w-up", lambda s: s.loot(0.9, alt=D(0.2), weapon="^"))

    # ---- Route map
    GD, GT, GB = env("GD", 1.0), env("GT", 1.0), env("GB", 1.0)
    # start, end, power, diff, threat, crowd, bossHP, elites
    CURVE = [(12, 40, 10, 1.05, 1.0, 0.75, 2.2, 0),
             (58, 88, 25, 0.95, 0.9, 0.9, 2.0, 0.25),
             (95, 135, 50, 1.1, 1.1, 1.0, 2.3, 0.3),
             (150, 195, 85, 1.3, 1.35, 1.1, 2.5, 0.35),
             (225, 275, 135, 1.5, 1.6, 1.15, 2.8, 0.4),
             (330, 390, 210, 1.7, 1.9, 1.2, 3.0, 0.45)]
    BITE = [1.0, 1.4, 2.0, 2.8, 3.5, 4.2]
    ACTS = [("Harbor Span", 0), ("Dustline Interstate", 2), ("Last Stand", 4)]
    BOSS = [["foreman", "dredger"], ["foreman", "dredger"], ["hijacker", "dredger", "foreman"], ["hijacker", "wrecker"],
            ["hijacker", "wrecker", "dredger"], ["bruiser", "wrecker"]]
    stages = []
    # Desert stages without an entry mix canyon stretches with open ground.
    TERRAIN = dict(dunes="open", mirage="open", saltflat="open", canyon="canyon", mesa="canyon", crater="canyon",
                   truckstop="stop", refinery="stop", boneyard="junk", scrapyard="junk")
    def stage(i, name, depth, threat, region, lk, slots, tt, rt, spoils=None, **k):
        a, b, pw, df, th, cr, bh, el = CURVE[depth]
        hard = threat >= 3
        sl = slots.split()
        mid = ("G O F X L F G" if region == "desert" else "G L F X G F").split() if depth else "G f L F".split()
        late = ("F G H F X G F" if depth else "F G f").split()
        if region == "desert": late[2] = "O"
        half = len(sl) // 2
        slots = " ".join(sl[:half] + mid + sl[half:-2] + late + sl[-2:])
        plan = dict(slots=slots, start=a, end=int(b * (0.95 if hard else 1.0) * k.pop("grow", 1.0)), power=pw * env(f"PW{depth}", 1.0),
                    diff=round(df * GD * env(f"GD{depth}", 1.0) * (1.12 if hard else 1.0), 3),
                    threat=round(th * GT * (1.2 if hard else 1.0), 3), bossHold=round(1.0 + 0.15 * depth, 2), bossBite=round(BITE[depth] * env("BB", 1.0) * (1.15 if hard else 1.0), 2), crowd=cr * (1.1 if hard else 1.0),
                    bosses=k.pop("bosses", BOSS[depth]), bossHP=round(bh * GB * (1.12 if hard else 1.0), 3),
                    escort=150 + depth * 20, elites=el * (1.5 if hard else 1.0), tags=["hard" if hard else "safe"])
        plan.update(k)
        rt_ = dict(depth=depth, threat=threat, threatText=tt, rewardText=rt)
        if hard: rt_["scoreMult"] = 1.5
        if spoils: rt_["spoils"] = spoils
        d = dict(id="run-" + i, name=name, subtitle=f"{ACTS[depth // 2][0]} · Stage {depth + 1}", startSquad=1 if depth == 0 else a,
                 startWeapon="rifle", look=lk, region=region, route=rt_, plan=plan, events=[], par=8000 + depth * 5000 + (4000 if hard else 0))
        if i in TERRAIN: d["terrain"] = TERRAIN[i]
        if depth == 0: d["hint"] = "Drag anywhere to steer"
        stages.append(d)
    SP, SA, SM = [P(), P(), P()], [A(), A(), A()], [A(), P(), D(0.25)]
    stage("onramp", "On-Ramp", 0, 1, "harbor", 0, "A f P W G F X L H B F G", "Light hordes", "Starter kit", SP, bosses=["foreman"])
    stage("supply", "Supply Lane", 1, 1, "harbor", 1, "F A W L G X P B F G", "Light hordes", "Extra troops and a perk", SA, grow=1.1)
    stage("gauntlet", "The Gauntlet", 1, 3, "harbor", 3, "f A F P H S X G P W F G", "Mortar fire and elites", "Two perks and bonus score", SA)
    stage("depot", "Fuel Depot", 1, 2, "harbor", 0, "F P W B G X A O L F G", "Wrecks and barricades", "Barrels and a mixed pick", SM)
    stage("checkpoint", "Checkpoint", 1, 3, "harbor", 3, "F A S G X K G P W F G", "Red gates and costly bargains", "Contraband and bonus score", SA)
    stage("dunes", "Dune Sea", 2, 2, "desert", 0, "F P O G X W L F G", "Open sand and wrecks", "A perk and a weapon", SP)
    stage("canyon", "Red Canyon", 2, 3, "desert", 1, "f A X H G P F O K F G", "Ambushes in the canyon", "An attachment, a perk, contraband", SP)
    stage("truckstop", "Truck Stop", 2, 1, "desert", 2, "F C L G O W B X F G", "Scattered hordes", "Plenty of loot", SM, grow=1.08)
    stage("boneyard", "Boneyard", 2, 3, "desert", 3, "X P F O G S X H P F G", "Elite packs", "Two perks and bonus score", SA, elites=0.9)
    stage("mesa", "Mesa Pass", 3, 2, "desert", 1, "F A O G X W S F G", "Rockfall and chargers", "An attachment and a trade", SM)
    stage("mirage", "Mirage Flats", 3, 1, "desert", 0, "F P L G X C O F G", "Thin patrols", "Two picks", SP, grow=1.05)
    stage("refinery", "Refinery", 3, 3, "desert", 2, "F K B G X P H F O W F G", "Burning refinery", "Contraband, a perk, bonus score", SA)
    stage("overpass", "Overpass", 3, 3, "desert", 3, "X A F O G P X S F G", "Special enemies in force", "An attachment, a perk, bonus score", SP)
    stage("causeway", "Causeway", 4, 2, "harbor", 4, "F C O G X W L F G", "Sprinters off the water", "A mixed pick", SM)
    stage("swarm", "Swarm Nest", 4, 3, "harbor", 5, "f P F G A X S F K F G", "Wave after wave", "Three picks and bonus score", SP)
    stage("saltflat", "Salt Flats", 4, 1, "desert", 0, "F P L G O X W F G", "Open ground", "Extra troops and a perk", SA, grow=1.08)
    stage("scrapyard", "Scrapyard", 4, 3, "desert", 3, "O A X G P F O S X G", "A maze of wrecks", "An attachment, a perk, bonus score", SP)
    stage("anchorage", "Anchorage", 5, 2, "harbor", 2, "F P L G X S W B F G", "Heavy hordes", "Reinforcements before the end")
    stage("breach", "The Breach", 5, 3, "harbor", 3, "f P X H A G F S F G", "Barrage and elites", "Two picks and bonus score")
    stage("laststand", "Last Outpost", 5, 2, "desert", 1, "F C O G X W B L F G", "Heavy hordes", "A mixed pick before the end")
    stage("crater", "The Crater", 5, 3, "desert", 2, "X K F O G P X S F G", "The worst of the horde", "Contraband, a perk, bonus score")
    for s in stages:
        nxt = [o["id"] for o in stages if o["route"]["depth"] == s["route"]["depth"] + 1]
        if nxt: s["route"]["next"] = nxt

    threats = [
        mod("Thick Hide", "Hordes have 12% more health.", hordeHP=1.12),
        mod("Ravenous", "Horde bites cost 15% more soldiers.", bite=1.15),
        mod("Iron Bosses", "Bosses have 20% more health and their escorts bite harder.", bossHP=1.2, escortBite=1.6),
        mod("Mutants", "More elite enemies.", elites=1.8),
        mod("Thin Ranks", "Gates and barrels give 7% fewer recruits.", recruits=0.93),
        mod("Frenzied", "Hordes move 10% faster.", speed=1.1),
        mod("Locked Crates", "Barrels and red gates take 15% more fire.", barrelHP=1.15),
        mod("Scarcity", "Choices offer at most two options.", maxChoices=2),
        mod("Ambush", "Slams and shells land sooner and hit harder.", warn=0.85, loss=1.2),
        mod("Hunters", "Special enemies appear more often and in larger groups.", specials=1.5, hordeHP=1.05),
        mod("Relentless", "Bosses attack more often.", recover=0.75, expose=1.25, escortBite=1.3),
        mod("Overrun", "Hordes have 15% more health and bite 10% harder.", hordeHP=1.15, bite=1.1),
    ]
    twists = [
        mod("Open Road", "Standard conditions."),
        mod("Powder Keg", "Explosions are 40% bigger. Hordes have 10% more health.", blast=1.4, hordeHP=1.1),
        mod("Chain Reaction", "Shatter and Detonate hit 60% harder. Hordes have 10% more health.", reaction=1.6, hordeHP=1.1),
        mod("Arms Fair", "Barrels are 25% cheaper. Gates give 10% fewer recruits.", barrelHP=0.75, gates=0.9),
        mod("Recruit Drive", "Gates give 20% more recruits. Barrels take 25% more fire.", gates=1.2, barrelHP=1.25),
        mod("Vanguard", "An extra support cache, and support units deal 40% more damage. Hordes bite 15% harder.", support=1.4, supports=1.5, bite=1.15),
        mod("Glass Cannon", "+20% damage. Hordes bite 35% harder.", damage=1.2, bite=1.35),
        mod("Overclock", "Carry a fourth attachment. Bosses have 20% more health.", maxAttachments=4, bossHP=1.2),
        mod("Daredevil", "Dodges give a stronger, longer boost. Slams and shells hit harder.", dodge=1.5, loss=1.3),
        mod("Swarm", "Hordes are 30% larger and each zombie is weaker.", crowd=1.3, hordeHP=0.8),
        mod("Smugglers' Run", "Contraband turns up far more often.", contraband=3.0, hordeHP=1.05),
        mod("Outbreak", "Twice as many elites. Gates give 10% more recruits.", elites=2.0, gates=1.1),
        mod("Rolling Stock", "Barrels roll down the road toward you and are 20% cheaper.", rolling=2.5, barrelHP=0.8),
        mod("Shifting Lanes", "Gates drift across the road and give 10% more recruits.", drift=1.2, gates=1.1),
        mod("Full Armory", "Every weapon can turn up in this run. Hordes have 10% more health.", armory=True, hordeHP=1.1),
        mod("Pileup", "The road is choked with wrecks and spikes. Gates give 10% more recruits.", wreckage=True, gates=1.1),
    ]
    director = dict(chunks=chunks, specials=["riot", "saboteur", "spitter", "charger", "screamer"], rosterSize=3, arsenalSize=3,
                    perkPool=int(env("POOL", 22)), supportChance=env("SUP", 0.3), contrabandChance=0.3, maxCaches=2, protoChance=env("PROTO", 0.25), protoDepth=2, recruitCap=0.2, reinforce=0.4,
                    guidedFoes=["riot", "charger", "spitter"], guidedArsenal=["minigun", "shotgun", "tesla"])
    regions = [dict(id="harbor", name="Harbor Span", music="harbor"), dict(id="desert", name="Dustline Interstate", music="desert")]
    return dict(rules=B.rules, weapons=weapons, enemies=enemies, bosses=bosses,
                attachments=B.attachments, perks=perks, supports=supports, reactions=B.reactions,
                commanders=commanders, regions=regions, director=director,
                run=dict(name="The Long Haul", start="run-onramp", length=6, par=int(env("RPAR", 450000)),
                         threats=threats, twists=twists, threatScore=0.1, dailyThreat=3, keepLevels=1,
                         acts=[dict(name=n, first=f) for n, f in ACTS]),
                stages=[B.stage1(), B.stage2(), B.stage3()] + stages)
