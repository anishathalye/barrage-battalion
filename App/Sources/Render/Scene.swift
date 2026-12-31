import simd
import Foundation

@inline(__always) func W(_ x: Float, _ y: Float, _ z: Float) -> V3 { V3(x, y, -z) }

struct Look {
    var sunDir: V3, sun: V3, sky: V3, ground: V3, fog: V3, fogDensity: Float, exposure: Float
    /// Sky photograph index, share of its own color, contrast, and gain.
    var photo = 0, chroma: Float = 0.6, contrast: Float = 0.8, gain = V3(1, 1, 1)
    /// Sky used when `photo` belongs to a pack that is not installed.
    var alt = 0
    static let all: [Look] = [
        // Bright midday
        Look(sunDir: normalize(V3(-0.5, 0.8, 0.4)), sun: V3(2.8, 2.6, 2.3), sky: V3(0.5, 0.62, 0.85), ground: V3(0.3, 0.28, 0.26),
             fog: V3(0.26, 0.4, 0.62), fogDensity: 0.0025, exposure: 0.95,
             photo: 0, chroma: 0.7, contrast: 0.8, gain: V3(1.1, 1.1, 1.1)),
        // Golden afternoon
        Look(sunDir: normalize(V3(0.6, 0.65, 0.4)), sun: V3(3.0, 2.3, 1.6), sky: V3(0.5, 0.55, 0.75), ground: V3(0.33, 0.27, 0.22),
             fog: V3(0.5, 0.33, 0.3), fogDensity: 0.0025, exposure: 0.97,
             photo: 1, chroma: 0.6, contrast: 0.8, gain: V3(1.25, 1.0, 0.8)),
        // Stormy dusk
        Look(sunDir: normalize(V3(-0.55, 0.7, 0.4)), sun: V3(2.3, 1.8, 1.6), sky: V3(0.45, 0.5, 0.8), ground: V3(0.26, 0.24, 0.3),
             fog: V3(0.2, 0.18, 0.36), fogDensity: 0.003, exposure: 1.1,
             photo: 2, chroma: 0.4, contrast: 1.0, gain: V3(1, 0.95, 1.2)),
        // Smoke-choked red sky over the elite routes
        Look(sunDir: normalize(V3(0.5, 0.7, 0.45)), sun: V3(2.7, 2.05, 1.65), sky: V3(0.52, 0.5, 0.64), ground: V3(0.3, 0.25, 0.24),
             fog: V3(0.38, 0.2, 0.17), fogDensity: 0.003, exposure: 1.05,
             photo: 1, chroma: 0.25, contrast: 1.0, gain: V3(1.3, 0.85, 0.7)),
        // Cold, overcast morning
        Look(sunDir: normalize(V3(0.35, 0.85, 0.4)), sun: V3(2.3, 2.45, 2.7), sky: V3(0.52, 0.62, 0.78), ground: V3(0.27, 0.3, 0.32),
             fog: V3(0.36, 0.46, 0.54), fogDensity: 0.0032, exposure: 1.0,
             photo: 0, chroma: 0.3, contrast: 0.75, gain: V3(0.95, 1.05, 1.15)),
        // Toxic haze over the swarm
        Look(sunDir: normalize(V3(-0.5, 0.7, 0.45)), sun: V3(2.5, 2.35, 1.7), sky: V3(0.5, 0.56, 0.6), ground: V3(0.28, 0.28, 0.22),
             fog: V3(0.27, 0.28, 0.16), fogDensity: 0.0032, exposure: 1.08,
             photo: 2, chroma: 0.3, contrast: 1.0, gain: V3(1.15, 1.1, 0.75)),
    ]
}

struct FlyingReward { var mesh: Mesh; var from: V3; var t: Float; var tint = V3(1, 1, 1) }

/// Turns simulation state into draw calls and owns all cosmetic state.
final class SceneRenderer {
    let r: Renderer
    let fx: Effects
    var sim: Simulation
    var look = Look.all[0]
    var time: Float = 0
    var camPos = V3(0, 14, 14), camAt = V3(0, 0, -10)
    var zoom: Float = 0
    var hurt: Float = 0, flashAmt: Float = 0
    var countPop: Float = 0
    var slowmo: Float = 0
    var flying: [FlyingReward] = []
    var menuMode = true
    /// The menu panel reaches higher than usual, so the squad sits higher in frame.
    var menuTall = false
    var hideText = false
    var endTime: Float = 0
    var bossWalk: Float = 0
    var bossPose = V3()   // raise, slam, roar
    var roarT: Float = 0
    var runPhase: Float = 0
    var gatePunch: [Int: Float] = [:]
    var lossAccum = 0, lossTimer: Float = 0
    var muzzleBudget = 0
    var bossK: Float = 0
    var bossDead: Float = 0
    var choiceK: Float = 0, choiceLift: Float = 0
    var weakShown: Float = 0
    var turretYaw: Float = 0, turretGoal: Float = 0, recoil: Float = 0
    var reactCooldown: Float = 0
    var tracers: [V3] = []
    var chosenGate = -1
    var exitRun: Float = 0
    var hintShown = false
    var soldierScale: Float = 1
    var cueBudget = 0
    var stompT: Float = 0
    var twinFall: [Float] = [0, 0], twinRusher = -1
    var desert = false
    var region = 0
    var gloom: Float = 0
    var squadTint = V3(1, 1, 1)

    let soldierMesh: [Mesh], soldierLOD: [Mesh]
    let enemyMesh: [[Mesh]], enemyLook: [UnitLook]
    let shamblerLOD: Mesh
    let bossLook: [UnitLook]
    let scenery: Scenery
    let art: MasteryArt
    let rewardMesh: [String: Mesh]
    let drum, bomb, tire, post, rocket, bridge, tower, cables, cone, crate, sandbags, sign, ship, boat: Mesh
    let bldgs: [Mesh], hills: [Mesh]
    let supportLook: [UnitLook]
    let cage, rwPerk, rwAttach, gantry, divider, shell, ice: Mesh?
    let clutter: [Mesh]
    let crowdScale: Float

    static let blue = rgb(0x35B6FF), red = rgb(0xFF3B30), amber = rgb(0xFFB020), lime = rgb(0x7CFF4F), gold = rgb(0xFFC83A)

    init(r: Renderer, sim: Simulation) {
        self.r = r
        self.sim = sim
        fx = Effects(r)
        let c = sim.content
        scenery = Scenery(r)
        art = MasteryArt(r)
        let sl = c.weapons.map { SceneRenderer.resolve(r, $0.look, id: $0.id, rig: 1, prefix: "soldier_") }
        soldierMesh = sl.map { $0.mesh }
        soldierLOD = sl.map { $0.lod ?? $0.mesh }
        let el = c.enemies.map { e in
            SceneRenderer.resolve(r, e.look, id: e.behavior == .shambler ? "shambler0" : e.id, rig: e.behavior == .sprinter ? 3 : 2, scale: SceneRenderer.enemyScale(e))
        }
        enemyLook = el
        enemyMesh = zip(c.enemies, el).map { e, l in
            e.behavior == .shambler && e.look == nil ? (0..<4).map { r.mesh("shambler\($0)") } : [l.mesh]
        }
        shamblerLOD = r.mesh("shambler_lod")
        bossLook = c.bosses.map { SceneRenderer.resolve(r, $0.look, id: $0.id, rig: $0.id == "foreman" ? 8 : 4, scale: $0.id == "wrecker" ? 1.12 : 1) }
        var rw: [String: Mesh] = ["troops": r.mesh("rw_troops"), "damage": r.mesh("rw_damage"), "fireRate": r.mesh("rw_firerate")]
        for w in c.weapons { rw[w.id] = r.mesh("rw_" + (w.look?.mesh ?? w.id)) }
        rewardMesh = rw
        drum = r.mesh("drum"); bomb = r.mesh("drum_bomb"); tire = r.mesh("tire"); post = r.mesh("gatepost")
        rocket = r.mesh("rocket_proj"); bridge = r.mesh("bridge"); tower = r.mesh("tower"); cables = r.mesh("cables")
        cone = r.mesh("cone"); crate = r.mesh("crate"); sandbags = r.mesh("sandbags"); sign = r.mesh("sign")
        ship = r.mesh("ship"); boat = r.mesh("sailboat")
        bldgs = (0..<6).map { r.mesh("bldg\($0)") }
        hills = [r.mesh("hill0"), r.mesh("hill1")]
        supportLook = c.supportDefs.map { d in
            let front = d.slot == .front
            return d.look == nil ? SceneRenderer.resolve(r, nil, id: front ? "tank" : "hero", rig: front ? 7 : 1, scale: front ? SceneRenderer.tankScale : SceneRenderer.heroScale)
                : SceneRenderer.resolve(r, d.look, id: d.id, rig: front ? 7 : 1)
        }
        cage = r.meshes["cage"]; rwPerk = r.meshes["rw_perk"]; rwAttach = r.meshes["rw_attach"]
        gantry = r.meshes["gantry"]; divider = r.meshes["divider"]; shell = r.meshes["shell"]; ice = r.meshes["ice"]
        clutter = ["barrier", "pallet"].compactMap { r.meshes[$0] }
        // In a full squad, bodies stay well inside the formation spacing so each one reads on its own.
        let widest = soldierMesh.map { $0.size.x }.max() ?? 1
        crowdScale = min(1.0, c.rules.bodySpacing * 0.7 / max(0.1, widest))
        r.loadIcons(c.attachmentDefs.map { $0.icon } + c.perkDefs.map { $0.icon } + c.supportDefs.map { $0.icon } + c.weapons.compactMap { $0.icon } + SceneRenderer.extraIcons)
        for m in bldgs + hills + [ship, boat, cables, tower] { m.castsShadow = false }
        reset(sim)
    }

    func reset(_ s: Simulation) {
        sim = s
        desert = s.stage.region == "desert"
        region = MasteryArt.ids.firstIndex(of: s.stage.region ?? "") ?? 0
        let looks = Look.regions[s.stage.region ?? ""] ?? (desert ? Look.desert : Look.all)
        look = looks[(s.stage.look ?? s.stageIndex) % looks.count]
        if look.photo >= r.textures.sunAzimuth.count { look.photo = look.alt }
        gloom = s.darkness
        stompT = 0; twinRusher = -1
        twinFall = (0..<2).map { k in (s.boss?.twins.indices.contains(k) == true && s.boss!.twins[k].down) ? 1 : 0 }
        squadTint = s.leader.map { $0.id == s.content.commanderDefs.first?.id ? V3(1, 1, 1) : V3(1, 1, 1) * 0.65 + v3($0.color) * 0.5 } ?? V3(1, 1, 1)
        bossDead = s.boss?.mode == .dead ? 10 : 0
        choiceK = 0; choiceLift = 0; turretYaw = 0; turretGoal = 0; recoil = 0; exitRun = 0; weakShown = s.boss?.weakX ?? 0
        refreshTracers()
        soldierScale = targetSoldierScale
        fx.clear()
        flying.removeAll(); gatePunch.removeAll()
        zoom = 0; bossK = s.inBossFight ? 1 : 0; hurt = 0; flashAmt = 0; slowmo = 0; endTime = 0; bossPose = .zero; roarT = 0; lossAccum = 0
        let (p, a) = camTarget()
        camPos = p; camAt = a
    }

    func reward(_ rw: RewardDef) -> Mesh? {
        if rw.support != nil { return nil }
        if rw.attachment != nil { return rwAttach ?? rewardMesh["damage"] }
        if rw.perk != nil { return rwPerk ?? rewardMesh["fireRate"] }
        if let w = rw.weapon { return rewardMesh[w] }
        if rw.troops != nil || rw.share != nil { return rewardMesh["troops"] }
        if rw.damage != nil { return rewardMesh["damage"] }
        if rw.fireRate != nil { return rewardMesh["fireRate"] }
        return nil
    }

    func rewardLabel(_ rw: RewardDef) -> String? {
        if let t = rw.troops { return "+\(t)" }
        if let t = rw.share { return "+\(max(3, Int((Float(sim.count) * t).rounded())))" }
        if rw.damage != nil && rw.fireRate != nil { return "OVERDRIVE" }
        if let d = rw.damage { return "+\(Int((d * 100).rounded()))% DMG" }
        if let d = rw.fireRate { return "+\(Int((d * 100).rounded()))% RATE" }
        return nil
    }

    // MARK: Events

    func handle(_ events: [SimEvent]) {
        muzzleBudget = sim.soldiers.count > 12 ? 2 : 4
        var hitBudget = 4, deathBudget = 6, boomBudget = 1, arcBudget = sim.weaponDef.kind == .arc ? 4 : 2, reactBudget = 2
        cueBudget = 2
        for e in events {
            switch e {
            case let .shot(x, z, w):
                guard muzzleBudget > 0 else { continue }
                muzzleBudget -= 1
                let wd = sim.content.weapons[w], kind = wd.kind
                let tip = soldierMesh[w].tip * soldierScale
                let p = W(x + tip.x, tip.y, z - 0.5 - tip.z)   // shots start 0.5 ahead of the soldier
                if kind == .flame { fx.glow(p, V3(2.4, 0.9, 0.2), 0.4, 0.08); continue }
                if kind == .disc { fx.glow(p, V3(1.2, 1.8, 2.6), 0.35, 0.08); continue }
                let heavy = wd.pellets != nil || wd.pierce != nil
                if kind == .arc {
                    fx.glow(p, tracers.isEmpty ? V3(0.6, 1.6, 3.2) : tracers[0], 0.6, 0.1)
                    continue
                }
                fx.flash(p, tracers.isEmpty ? V3(2.4, 1.1, 0.25) : tracers[0], heavy ? 0.55 : (wd.lobbed ? 0.35 : 0.22))
                if heavy && fx.rng.f() < 0.5 { fx.smoke(p, 1, c: V3(0.6, 0.6, 0.6), size: 0.3, life: 0.35, a: 0.25) }
                if wd.lobbed { if fx.rng.f() < 0.3 { fx.smoke(p + V3(0, 0, 1.2), 1, c: V3(0.6, 0.6, 0.6), size: 0.3, life: 0.4, a: 0.25) } }
                else if fx.rng.f() < 0.2 && fx.debris.count < 120 {
                    fx.debris.append(Debris(mesh: fx.casing, p: p + V3(0.1, 0, 0.6), v: V3(fx.rng.r(2, 4), fx.rng.r(3, 5), fx.rng.r(0, 2) - sim.speed * 0.5),
                                            axis: fx.rng.dir(), ang: 0, spin: 20, scale: 1.3, tint: V3(1, 1, 1), life: 0.6, rest: 0.03))
                }
            case let .hitEnemy(x, z):
                guard hitBudget > 0 else { continue }
                hitBudget -= 1
                fx.sparks(W(x, 0.9, z - 0.3), 1, V3(3, 1.6, 0.5), speed: 6, dir: V3(0, 0.5, 1), life: 0.18)
            case let .enemyDied(def, x, z, phase, force):
                let d = sim.content.enemies[def]
                let ms = enemyMesh[def]
                let m = ms[Int(phase * 10) % ms.count]
                if deathBudget > 0 || d.behavior == .bloater || d.special {
                    deathBudget -= 1
                    let l = enemyLook[def]
                    fx.corpse(fx.corpses.count > 30 && d.behavior == .shambler ? shamblerLOD : m, W(x, 0, z), yaw: .pi, scale: l.scale, force: max(1, force),
                              tint: V3(1, 1, 1), back: -1, hide: d.behavior == .riot ? 128 : 0)
                    if d.special {
                        fx.glow(W(x, 1.2, z), foeColor(d.behavior) * 2.5, 1.6, 0.25)
                        fx.ring(W(x, 0.1, z), foeColor(d.behavior) * 2.5, 0.4, 2.5, 0.35)
                    }
                    if deathBudget % 3 == 0 { fx.smoke(W(x, 0.7, z), 1, c: V3(0.5, 0.4, 0.35), size: 0.5, life: 0.4, a: 0.35) }
                    if deathBudget % 2 == 0 { fx.glow(W(x, 0.9, z), V3(1.5, 0.6, 0.2), 0.6, 0.1) }
                }
            case let .explosion(x, z, rad, big):
                // Keep blasts near the squad and on the boss smaller so bodies stay readable.
                let near = z - sim.squadZ < sim.halfDepth + 4
                let onBoss = sim.boss.map { $0.mode != .dead && abs(z - $0.z) < 4 && abs(x - $0.x) < 4 } ?? false
                if big { fx.explosion(W(x, 0, z), r: min(rad, 4) * (near ? 0.6 : 0.85), big: true) }
                else if boomBudget > 0 && (!onBoss || fx.rng.f() < 0.4) { boomBudget -= 1; fx.explosion(W(x, 0, z), r: rad * (onBoss ? 0.6 : 1), big: false) }
            case let .hitBarrel(_, x, z):
                guard hitBudget > 0 else { continue }
                hitBudget -= 1
                fx.sparks(W(x + fx.rng.r(-0.6, 0.6), fx.rng.r(0.6, 1.6), z), 2, V3(3.5, 2, 0.6), speed: 7, dir: V3(0, 0.6, 1), life: 0.25)
            case let .barrelBroken(b):
                breakFX(b)
                let p = W(b.x, 3, b.z)
                if b.style == .bomb || b.style == .pod || b.style == .flare { break }
                fx.ring(W(b.x, 0.1, b.z), SceneRenderer.lime * 2.5, 0.5, 3.5, 0.4)
                fx.glow(p, SceneRenderer.gold * 1.5, 2, 0.3)
                fx.sparks(p, 12, SceneRenderer.gold * 4, speed: 9, life: 0.5)
                if let m = reward(b.reward) { flying.append(FlyingReward(mesh: m, from: p, t: 0, tint: BuildItem(sim.content, b.reward)?.tint ?? V3(1, 1, 1))) }
                if let l = rewardLabel(b.reward) {
                    if b.reward.troops != nil || b.reward.share != nil { fx.callout(l, .gain, SceneRenderer.lime * 1.6, h: 0.12, life: 0.9) }
                    else { fx.callout(l, .banner, SceneRenderer.lime * 1.6, life: 1.3) }
                }
                if b.reward.weapon != nil { slowmo = max(slowmo, 0.15) }
            case let .barrelForfeited(b):
                fx.smoke(W(b.x, 1, b.z), 6, c: V3(0.25, 0.25, 0.27), size: 1.3, life: 0.9, a: 0.7, spread: 2.5)
                fx.chunks(W(b.x, 1, b.z), 10, V3(0.08, 0.08, 0.08), speed: 5, scale: 1.8)
            case let .barrelCrash(b):
                breakFX(b)
                fx.shake = 0.6; hurt = 0.7
            case let .gateTick(id, _, x, z):
                gatePunch[id] = 1
                if hitBudget > 0 { hitBudget -= 1; fx.sparks(W(x + fx.rng.r(-1.5, 1.5), fx.rng.r(0.5, 2), z), 1, V3(2, 3, 5), speed: 5, life: 0.2) }
            case let .gateFlipped(_, x, z):
                fx.glow(W(x, 1.6, z), SceneRenderer.blue * 2, 3.5, 0.4)
                fx.sparks(W(x, 1.6, z), 20, SceneRenderer.blue * 6, speed: 10, life: 0.5)
            case let .gateTaken(g, delta):
                let c = g.isSpecial ? gateColor(g) : (delta >= 0 ? SceneRenderer.blue : SceneRenderer.red)
                if let rw = g.reward, !rw.isBuild, let l = rewardLabel(rw) { fx.callout(l, .banner, SceneRenderer.lime * 1.6, life: 1.4) }
                for _ in 0..<26 {
                    let p = W(g.x + fx.rng.r(-g.width / 2, g.width / 2), fx.rng.r(0.2, 3), g.z)
                    fx.add(Particle(p: p, v: V3(fx.rng.r(-2, 2), fx.rng.r(1, 5), fx.rng.r(-8, -2)), life: 0.6, max: 0.6, s0: 0.35, s1: 0.05, c: c * 5, a: 1, shape: .glow, drag: 2))
                }
                fx.ring(W(sim.squadX, 0.1, sim.squadZ), c * 3, 1, sim.halfWidth + 3, 0.5)
                if delta != 0 { fx.callout(delta >= 0 ? "+\(delta)" : "\(delta)", .gain, (delta >= 0 ? SceneRenderer.blue * 1.3 + 0.25 : SceneRenderer.red * 1.3 + 0.05), h: 0.13, life: 0.9) }
                if delta < 0 { hurt = 0.6; fx.shake = 0.4 }
            case let .soldierLost(x, z, cause):
                if cause == .sacrifice || cause == .toll {
                    if fx.rng.f() < 0.4 { fx.glow(W(x, 0.8, z), SceneRenderer.pact * 3, 0.8, 0.4) }
                    break
                }
                lossAccum += 1
                hurt = min(0.6, hurt + 0.08)
                if cause != .gate && (lossAccum < 4 || fx.rng.f() < 0.3) {
                    fx.corpse(soldierLOD[sim.weapon], W(x, 0, z), yaw: 0, scale: soldierScale, force: cause == .slam || cause == .strike || cause == .charge || cause == .road || cause == .leap ? 7 : 2, tint: squadTint, back: 1)
                }
            case let .squadGrew(n):
                countPop = 1
                for _ in 0..<min(20, 4 + n) {
                    let a = fx.rng.r(0, 6.28), rr = fx.rng.r(0.3, 1) * (sim.halfWidth + 0.5)
                    fx.add(Particle(p: W(sim.squadX + cos(a) * rr, 0.3, sim.squadZ + sin(a) * rr), v: V3(0, fx.rng.r(3, 7), -sim.speed),
                                    life: 0.6, max: 0.6, s0: 0.25, s1: 0.05, c: SceneRenderer.blue * 5, a: 1, shape: .glow, drag: 1))
                }
            case let .weaponChanged(w, lvl):
                refreshTracers()
                let name = sim.content.weapons[w].name.uppercased()
                fx.callout(lvl > 1 ? "\(name) LV\(lvl)" : name, .banner, SceneRenderer.gold * 1.6, life: 1.6)
                fx.ring(W(sim.squadX, 0.1, sim.squadZ), SceneRenderer.gold * 3, 0.5, sim.halfWidth + 3.5, 0.6, w: 0.2)
            case .boost:
                countPop = 1
            case .bossArrived:
                roarT = 1.6; fx.shake = 0.8
            case let .bossPhase(p):
                roarT = 1.2; fx.shake = 0.7
                if p >= 2 { fx.callout(sim.enrageIn == nil ? "ENRAGED!" : "FINAL PHASE!", .banner, SceneRenderer.red * 1.3 + 0.05, h: 0.14, life: 1.5) }
            case .bossWindup:
                break
            case let .bossSlam(x, hw):
                fx.shake = 1.1
                bossPose.y = 1; bossPose.x = 0
                let bz = sim.boss?.z ?? sim.squadZ + 15
                var z = sim.squadZ - 3
                while z < bz {
                    fx.smoke(W(x + fx.rng.r(-hw, hw) * 0.7, 0.5, z), 1, c: V3(0.5, 0.46, 0.42), size: 1.6, life: 1.3, a: 0.6, spread: 3, rise: 2)
                    fx.chunks(W(x, 0.3, z), 2, V3(0.1, 0.1, 0.1), speed: 8, scale: 1.6)
                    z += 3.5
                }
                fx.decal(W(x, 0, sim.squadZ + 1), r: hw * 1.5, crack: true)
                fx.decal(W(x, 0, sim.squadZ + 8), r: hw * 1.3, crack: true)
                fx.ring(W(x, 0.1, sim.squadZ), V3(3, 1.5, 0.8), 1, hw * 2.5, 0.4)
            case let .armBroken(x, z):
                fx.explosion(W(x, 3, z), r: 4, big: true)
                fx.chunks(W(x, 4, z), 24, sim.boss.flatMap { sim.content.bosses[$0.def].look } != nil ? V3(0.4, 0.4, 0.42) : rgb(0xD9A21B), mesh: fx.shard, speed: 12, scale: 1.8)
                let arm = sim.boss.flatMap { sim.content.bosses[$0.def].armName } ?? "ARM"
                fx.callout("\(arm.uppercased()) DESTROYED!", .banner, SceneRenderer.gold * 1.6, h: 0.13, life: 1.8)
                slowmo = 0.6; flashAmt = 0.15; roarT = 1.5
            case let .bossDied(x, z):
                for i in 0..<5 { fx.explosion(W(x + fx.rng.r(-2.5, 2.5), Float(i) * 1.2, z + fx.rng.r(-1, 1)), r: 4, big: true) }
                fx.ring(W(x, 0.1, z), V3(4, 3, 2), 1, 16, 0.8)
                slowmo = sim.exiting ? 0.8 : 1.2; flashAmt = 0.3; fx.shake = 1.2
                bossDead = 0
            case .closeDodge:
                fx.callout("DODGE! +\(Int(((sim.rules.dodgeBoost - 1) * 100).rounded()))% DMG", .banner, SceneRenderer.gold * 1.6)
            case let .gained(kind, idx, _):
                gainedFX(BuildItem(sim.content, kind, idx))
            case let .reaction(kind, x, z, rad):
                guard reactBudget > 0 else { continue }
                reactBudget -= 1
                reactionFX(kind, W(x, 0, z), rad)
            case let .arc(x0, z0, x1, z1):
                guard arcBudget > 0 else { continue }
                arcBudget -= 1
                if sim.weaponDef.kind == .arc { fx.bolt(W(x0, 1.1, z0), W(x1, 1.0, z1), tracers.first ?? V3(0.7, 1.8, 3.6), w: 0.6) }
                else { fx.bolt(W(x0, 1.1, z0), W(x1, 1.0, z1), SceneRenderer.volt * 3) }
            case let .supportShot(def, x, z):
                supportShotFX(def, x, z)
            case let .armorHit(x, z):
                if hitBudget > 0 { hitBudget -= 1; fx.sparks(W(x, 1, z), 5, V3(1.5, 2.5, 5), speed: 7, life: 0.25) }
            case let .perkTriggered(i):
                fx.callout(sim.content.perkDefs[i].name.uppercased() + "!", .banner, SceneRenderer.gold * 1.6, life: 1.4)
                fx.ring(W(sim.squadX, 0.1, sim.squadZ), SceneRenderer.gold * 3, 0.5, sim.halfWidth + 3, 0.5)
            case .strikeWarning:
                break
            case let .strike(x, z, hw):
                for k in -1...1 { fx.explosion(W(x + Float(k) * hw * 0.5, 0, z + Float(k) * 3), r: 3.2, big: true) }
                fx.decal(W(x, 0, z), r: hw * 1.4, crack: true)
                fx.shake = 1.0
            case .bossExposed:
                fx.callout("EXPOSED!", .banner, SceneRenderer.gold * 1.6, h: 0.15, life: 1.6)
                if let b = sim.boss {
                    fx.chunks(W(b.x, 4, b.z - 1.5), 20, V3(0.3, 0.3, 0.32), mesh: fx.shard, speed: 10, scale: 1.8)
                    fx.ring(W(b.x, 0.1, b.z), SceneRenderer.gold * 3, 2, 10, 0.6)
                }
                roarT = 1; fx.shake = 0.6
            case let .routeChosen(s):
                let c = rgb(threatHex(sim.content.stages[s].route?.threat ?? 1))
                fx.ring(W(sim.squadX, 0.1, sim.squadZ), c * 3, 1, 7, 0.7)
                fx.sparks(W(sim.squadX, 2, sim.squadZ), 30, c * 5, speed: 10, life: 0.7)
                flashAmt = 0.12
            case let .cue(c, x, z):
                cueFX(c, x, z)
            case let .prototype(w):
                protoFX(w)
            case .lesson:
                break
            case .won, .lost:
                endTime = 0
            }
        }
    }

    func breakFX(_ b: Barrel) {
        let p = W(b.x, 1, b.z)
        switch b.style {
        case .tires:
            for i in 0..<4 {
                fx.debris.append(Debris(mesh: tire, p: W(b.x, 0.3 + Float(i) * 0.5, b.z), v: V3(fx.rng.r(-6, 6), fx.rng.r(6, 11), fx.rng.r(-9, -3)),
                                        axis: fx.rng.dir(), ang: 0, spin: fx.rng.r(5, 10), scale: 0.9, tint: V3(1, 1, 1), life: 1.4, rest: 0.3))
            }
            fx.smoke(p, 5, c: V3(0.2, 0.2, 0.2), size: 1.2, life: 0.9, a: 0.6, spread: 3)
        case .drum:
            fx.chunks(p, 14, rgb(0x6B5A48), mesh: fx.shard, speed: 8, scale: 1.4)
            fx.chunks(p, 6, rgb(0x3A3430), mesh: fx.shard, speed: 7, scale: 1.2)
            fx.smoke(p, 5, c: V3(0.5, 0.48, 0.45), size: 1.2, life: 0.9, a: 0.55, spread: 3)
            fx.sparks(p, 14, V3(5, 3, 1), speed: 12, life: 0.4)
        case .cage:
            fx.chunks(p + V3(0, 0.5, 0), 22, V3(0.25, 0.27, 0.3), mesh: fx.shard, speed: 10, scale: 1.8)
            fx.sparks(p, 24, V3(5, 3, 1), speed: 13, life: 0.5)
            fx.smoke(p, 6, c: V3(0.5, 0.48, 0.45), size: 1.4, life: 1, a: 0.5, spread: 3)
        case .barricade:
            for _ in 0..<3 { fx.chunks(p + V3(fx.rng.r(-b.radius, b.radius), 0, 0), 8, V3(0.45, 0.42, 0.38), speed: 8, scale: 2) }
            fx.chunks(p, 8, rgb(0x8A6440), mesh: fx.shard, speed: 9, scale: 1.6)
            fx.smoke(p, 8, c: V3(0.55, 0.5, 0.45), size: 1.4, life: 1, a: 0.55, spread: 4)
        case .bomb:
            fx.chunks(p, 10, rgb(0x8A6A1E), mesh: fx.shard, speed: 10, scale: 1.2)
        case .flare:
            fx.chunks(p, 8, V3(0.3, 0.3, 0.32), mesh: fx.shard, speed: 8, scale: 1.1)
        case .pod:
            fx.chunks(p, 12, V3(0.5, 0.55, 0.15), speed: 9, scale: 1.6)
            fx.ring(W(b.x, 0.1, b.z), SceneRenderer.brood * 3, 0.5, 3.5, 0.4)
        }
        fx.shake = min(1, fx.shake + 0.25)
    }

    // MARK: Camera

    var targetZoom: Float { min(1.1, sat(Float(sim.count) / 200) * 0.5 + sat(Float(sim.soldiers.count) / 22) * 0.5 + (sim.supports.isEmpty ? 0 : 0.2)) }

    var targetSoldierScale: Float { crowdScale * mixf(1.2, 1, sat(Float(sim.soldiers.count - 6) / 12)) }

    func camTarget() -> (V3, V3) {
        let x = sim.squadX * 0.45
        if menuMode {
            // Frames the squad in the gap between the title and the stage cards.
            let a = sin(time * 0.15) * 0.35
            if menuTall { return (W(sim.squadX * 0.5 + sin(a) * 8, 15, sim.squadZ - 16), W(sim.squadX * 0.5, 0, sim.squadZ - 6.5)) }
            return (W(sim.squadX * 0.5 + sin(a) * 8, 13, sim.squadZ - 14), W(sim.squadX * 0.5, 0, sim.squadZ - 2.5))
        }
        let z = zoom
        // While choice cards fill the bottom of the screen, the squad rides higher in frame.
        var h = 15.5 + z * 2.5 + choiceLift * 2.5
        var back = 11 + z * 2 + bossK * 1.5 + choiceLift * 5
        var ahead = 8 + z + bossK * 3 - choiceLift * 5
        // Orbit around the squad, holding its place and size on screen, until the horizon meets the top of the
        // frame. A steeper view hides the region; a flatter one stacks the crowd into a band. Boss fights
        // already look higher, and choice cards want the steep view back.
        let tilt = SceneRenderer.camTilt * (.pi / 180) * (1 - bossK * 0.6) * (1 - choiceLift)
        if tilt != 0 {
            let pitch = atan2(h, back + ahead), down = atan2(h, back)
            let len = (h * h + back * back).squareRoot()
            h = len * sin(down - tilt); back = len * cos(down - tilt)
            ahead = h / tan(pitch - tilt) - back
        }
        return (W(x, h, sim.squadZ - back), W(x * 0.8, 0, sim.squadZ + ahead))
    }
    /// Degrees the camera is lowered from its steep base view.
    static let camTilt: Float = 9

    /// Far labels fade out before they reach the HUD along the top of the screen.
    func fadeFarLabels() {
        let f = r.frame
        let k = (1 - choiceLift) * (1 - bossK)
        guard k > 0, !menuMode else { return }
        for i in f.text.indices {
            let p = V3(f.text[i].pos.x, f.text[i].pos.y, f.text[i].pos.z)
            let far = sat((-p.z - sim.squadZ - 22) / 10) * k
            guard far > 0 else { continue }
            f.text[i].col.w *= 1 - far * sat((f.ndc(p).y - 0.5) / 0.12)
        }
    }

    /// Things that appear far up the road rise into view.
    func rise(_ born: Int, _ d: Float) -> Float {
        guard d > 30, born > 0 else { return 1 }
        return max(0.01, easeOut(Float(sim.tick - born) * sim.dt / 0.7))
    }

    func update(_ dt: Float, realDt: Float) {
        time += dt
        hurt = damp(hurt, 0, 4, realDt)
        flashAmt = damp(flashAmt, 0, 6, realDt)
        countPop = damp(countPop, 0, 8, realDt)
        slowmo = max(0, slowmo - realDt)
        roarT = max(0, roarT - dt)
        stompT = max(0, stompT - dt * 2.5)
        if sim.outcome != .running { endTime += dt }
        if sim.boss?.mode == .dead { bossDead += dt }
        if sim.continuesRun { exitRun += dt * sim.speed; runPhase += dt * 13 }
        else if !sim.inBossFight && sim.outcome == .running { runPhase += dt * 13 * max(0.4, sim.pace) }
        choiceLift = damp(choiceLift, choiceK, 3, realDt)
        recoil = damp(recoil, 0, 8, dt)
        turretYaw = damp(turretYaw, turretGoal, 10, dt)
        turretGoal = damp(turretGoal, 0, 0.8, dt)
        reactCooldown -= realDt
        let dark = sim.darkness
        gloom = damp(gloom, dark, dark < gloom ? 6 : 2.5, realDt)
        if let b = sim.boss { weakShown = damp(weakShown, b.weakX, 12, dt) }
        for k in gatePunch.keys { gatePunch[k]! -= dt * 6; if gatePunch[k]! <= 0 { gatePunch[k] = nil } }

        lossTimer -= dt
        if lossTimer <= 0 && lossAccum > 0 {
            if lossAccum >= max(3, sim.count / 20) && sim.count > 0 { fx.callout("-\(lossAccum)", .loss, SceneRenderer.red * 1.3 + 0.05, h: 0.1, life: 0.7) }
            lossAccum = 0; lossTimer = 0.6
        }
        for i in flying.indices { flying[i].t += dt * 2.2 }
        flying.removeAll { $0.t >= 1 }

        zoom = damp(zoom, targetZoom, 1.5, realDt)
        soldierScale = damp(soldierScale, targetSoldierScale, 4, realDt)
        bossK = damp(bossK, (sim.inBossFight || (sim.boss?.mode == .dead && !sim.exiting)) ? 1 : 0, 2, realDt)
        let (p, a) = camTarget()
        let k: Float = 1 - exp(-5 * realDt)
        camPos.x += (p.x - camPos.x) * k; camPos.y += (p.y - camPos.y) * k * 0.5
        camAt.x += (a.x - camAt.x) * k; camAt.y += (a.y - camAt.y) * k
        if menuMode { camPos += (p - camPos) * k; camAt += (a - camAt) * k }
        else {
            camPos.z = damp(camPos.z, p.z, 12, realDt); camAt.z = damp(camAt.z, a.z, 12, realDt)
        }

        if let b = sim.boss {
            var target = V3(0, 0, roarT > 0 ? 1 : 0)
            if b.mode == .windup, let at = b.current {
                let t = Float(sim.tick - b.modeStart) / Float(max(1, b.modeEnd - b.modeStart))
                if at.kind == .slam || at.kind == .sweep || at.kind == .flood || at.kind == .barrage || at.kind == .roll { target.x = sat(t * 1.6) } else { target.z = 1 }
            }
            if b.mode == .recover && sim.tick - b.modeStart < 20, let at = b.current, at.kind == .slam || at.kind == .sweep || at.kind == .flood || at.kind == .rush { target.y = 1 }
            bossPose.x = damp(bossPose.x, target.x, target.x > bossPose.x ? 8 : 25, dt)
            bossPose.y = damp(bossPose.y, target.y, target.y > bossPose.y ? 30 : 5, dt)
            bossPose.z = damp(bossPose.z, target.z, 6, dt)
            bossWalk += dt * (b.mode == .idle || b.mode == .recover ? 3.2 : 1.2)
        }
        fx.update(dt)
    }

    // MARK: Draw

    func render(aspect: Float) {
        r.begin()
        let f = r.frame
        let sh = fx.shake * fx.shake * 0.5
        let jitter = V3(sin(time * 71) * sh, sin(time * 53 + 1) * sh, 0)
        let eye = camPos + jitter
        let view = lookAt(eye, camAt + jitter * 0.5)
        // Keep horizontal coverage constant across phone aspect ratios.
        let fov: Float = 2 * atan(tan((menuMode ? 1.1 : 1.05 + zoom * 0.03 + bossK * 0.04) / 2) * 0.46 / max(0.4, min(0.6, aspect)))
        let proj = perspective(fovY: fov, aspect: aspect, near: 0.5, far: 1500)
        var u = Uniforms()
        u.viewProj = proj * view
        u.invViewProj = u.viewProj.inverse
        u.camPos = V4(eye, time.truncatingRemainder(dividingBy: 1000))
        u.camRight = V4(view.columns.0.x, view.columns.1.x, view.columns.2.x, 0)
        u.camUp = V4(view.columns.0.y, view.columns.1.y, view.columns.2.y, 0)
        let center = W(0, 0, sim.squadZ + 14)
        let lview = lookAt(center + look.sunDir * 60, center)
        u.shadowMat = ortho(l: -26, r: 26, b: -26, t: 26, n: 10, f: 120) * lview
        u.sunDir = V4(look.sunDir, 0); u.sunColor = V4(look.sun, 0); u.skyColor = V4(look.sky, 0)
        u.groundColor = V4(look.ground, 0); u.fogColor = V4(look.fog, look.fogDensity)
        // The bright side of the photograph sits ahead of the camera, leaning toward the sun.
        let ahead = atan2(look.sunDir.x * 0.5, 1) / (2 * .pi)
        u.env = V4(Float(look.photo), r.textures.sunAzimuth[look.photo] - ahead, look.chroma, look.contrast)
        u.envTint = V4(look.gain, 0)
        u.lamp = V4(W(sim.squadX, 1, sim.squadZ + exitRun), gloom < 0.01 ? 0 : gloom)
        f.u = u
        f.road = V4(-5.6, 5.6, -(sim.squadZ - 30), -(sim.squadZ + (desert ? 1400 : 440)))
        f.water = V4(-1500, 1500, -(sim.squadZ - 200), -(sim.squadZ + 1500))
        f.post = V4(look.exposure, 0.12, hurt * 0.4, flashAmt)

        f.region = region
        drawWorld()
        drawObstacles()
        drawTraps()
        drawEnemies()
        drawObjects()
        fadeFarLabels()
        drawBoss()
        drawStrikes()
        drawProjectiles()
        drawSquad()   // last, so the squad count sits above other labels
        fx.draw(f, font: r.font)
        if hideText { f.text.removeAll(keepingCapacity: true) }
    }

    func drawWorld() {
        if desert { drawDesert(); return }
        if region >= 2 { drawRegion(); return }
        let z0 = sim.squadZ
        let seg = Int(floor((z0 - 40) / 20))
        for i in seg..<(seg + 24) {
            let z = Float(i) * 20
            bridge.batch.append(Instance(W(0, 0, z)))
            guard i < seg + 9 else { continue }
            // Roadside clutter on the walkways.
            for s in 0..<2 {
                let side: Float = s == 0 ? -1 : 1
                let h = hash1(i * 2 + s + 1000)
                let h2 = hash1(i * 7 + s + 77)
                let x = side * 7.15
                if h < 0.18 { sandbags.batch.append(Instance(W(x, 0.29, z + 4), yaw: .pi / 2, s: 0.9)) }
                else if h < 0.32 {
                    crate.batch.append(Instance(W(x, 0.29, z + 5), yaw: h2, s: 0.9))
                    crate.batch.append(Instance(W(x, 0.29, z + 6.1), yaw: h2 * 3, s: 0.8))
                    crate.batch.append(Instance(W(x, 1.19, z + 5.2), yaw: h2 * 5, s: 0.7))
                } else if h < 0.45 {
                    for k in 0..<4 { cone.batch.append(Instance(W(x - side * 0.3, 0.29, z + 13 + Float(k) * 1.5), s: 1.2)) }
                } else if h < 0.55 { sign.batch.append(Instance(W(x, 0.29, z + 15), yaw: -side * 0.5, s: 1)) }
                else if h < 0.85 && !clutter.isEmpty {
                    let m = clutter[Int(h2 * Float(clutter.count)) % clutter.count]
                    // The walkway is 1.2 m wide and a lamp post stands at z + 10.
                    m.batch.append(Instance(W(side * 7.2, 0.29, z + (h2 < 0.5 ? 5 : 15)), yaw: s == 0 ? 0 : .pi, s: min(1, 1.05 / m.size.x)))
                }
            }
        }
        // Towers every 240 m.
        let span = Int(floor(z0 / 240))
        for i in (span - 1)...(span + 3) {
            let z = Float(i) * 240 + 150
            tower.batch.append(Instance(W(0, 0, z)))
            cables.batch.append(Instance(W(0, 0, z + 120)))
        }
        // Skyline and hills drift slowly with parallax so they stay on the horizon.
        let anchor = z0 * 0.85
        for i in 0..<34 {
            let h = hash1(i + 500), h2 = hash1(i + 900)
            let side: Float = i % 2 == 0 ? -1 : 1
            let x = side * (60 + h * 260)
            let z = anchor + 380 + h2 * 160 + (i % 2 == 0 ? 0 : 60)
            let s = 0.8 + hash1(i + 40) * 0.9
            bldgs[i % 6].batch.append(Instance(W(x, -20, z), yaw: h * 3, scale: V3(1.3, s * 1.2, 1.3)))
        }
        for i in 0..<6 {
            let side: Float = i % 2 == 0 ? -1 : 1
            hills[(i / 2) % 2].batch.append(Instance(W(side * (250 + Float(i / 2) * 120), -20, anchor + 620 + Float(i) * 40), yaw: Float(i), scale: V3(1.4, 1.6 + Float(i % 3) * 0.5, 1.4)))
        }
        for i in 0..<4 {
            let side: Float = i % 2 == 0 ? -1 : 1
            hills[i % 2].batch.append(Instance(W(side * 330, -20, anchor + Float(i / 2) * 350 - 100), yaw: .pi / 2, scale: V3(1.2, 1.3, 1.2)))
        }
        let wseg = Int(floor(z0 / 150))
        for i in (wseg - 1)...(wseg + 3) {
            let h = hash1(i + 3000)
            let side: Float = h < 0.5 ? -1 : 1
            let z = Float(i) * 150
            if hash1(i + 31) < 0.4 { ship.batch.append(Instance(W(side * (70 + h * 80), -20, z), yaw: h * 6, s: 1)) }
            for k in 0..<3 {
                let hk = hash1(i * 3 + k + 4000)
                boat.batch.append(Instance(W((k % 2 == 0 ? -1 : 1) * (25 + hk * 60), -20, z + Float(k) * 45), yaw: hk * 6, s: 1.3))
            }
        }
    }

    func drawSquad() {
        let f = r.frame
        let n = sim.soldiers.count
        guard n > 0 else { return }
        let mesh = soldierMesh[sim.weapon]
        let scale = soldierScale
        let turn = max(-0.25, min(0.25, -sim.squadVX * 0.015))
        let moving = squadMoving
        let strafe = abs(sim.squadVX) > 1.5
        let cheer = sim.outcome == .won && !sim.continuesRun
        let boosted = sim.tick < sim.boostUntil
        let body = squadTint * (protoColor(sim.weaponDef).map { V3(1, 1, 1) * 0.8 + normalize($0) * 0.45 } ?? V3(1, 1, 1))
        for s in sim.soldiers {
            let age = Float(sim.tick - s.born) * sim.dt
            if age < 0 { continue }
            let pop = age < 0.3 ? easeOut(age / 0.3) : 1
            let ph = Float(s.id % 17) * 0.7
            var i = Instance(W(s.x, 0, s.z + exitRun), yaw: turn, s: scale * max(0.01, pop))
            if cheer {
                i = Instance(W(s.x, 0, s.z), yaw: .pi * sat(endTime * 2) , s: scale)
                i.anim = V4(time * 7 + ph, 1, 6, 0)
            } else {
                let amp: Float = moving ? 0.5 + 0.5 * max(sim.pace, sim.continuesRun ? 1 : 0) : (strafe ? 0.8 : 0.08)
                i.anim = V4((moving ? runPhase : time * 12) + ph, amp, 1, s.fire > 0 ? 1 : 0)
            }
            let tv = 0.92 + hash1(s.id) * 0.16
            i.tint = V4(body * tv, age < 0.3 ? (0.3 - age) * 2 : 0)
            i.ext = V4(boosted ? 1.2 : 0.4, 0, turn * 0.3, 0)
            mesh.batch.append(i)
            shadow(s.x, s.z + exitRun, 0.5 * scale, 0.65)
        }
        drawSupports()
        let c = W(sim.squadX, 0.04, sim.squadZ)
        let rad = max(sim.halfWidth, sim.halfDepth) + 0.6
        f.decals.append(Frame.ground(c + V3(0, 0, -exitRun), sim.halfWidth + 0.7, sim.halfDepth + 0.7, (boosted ? SceneRenderer.gold : squadColor) * 1.2, menuMode ? 0.3 : 0.5 + sim.stanceCharge * 0.4, .marker, uv: V4(0.08 * 2 / max(1.5, rad) + 0.03, 0.05, 0, 0)))
        if !menuMode {
            // The count sits on the open road behind the squad, above whatever fills the bottom of the screen.
            let s = "\(sim.headcount)", base: Float = 0.15
            var rear: Float = 0
            for b in sim.soldiers { rear = min(rear, b.slotZ) }
            var c = f.ndc(W(sim.squadX, 0, sim.squadZ + exitRun + rear - 0.5))
            fx.countHalfWidth = r.font.width(s, base)
            c.x = max(-0.94 + fx.countHalfWidth, min(0.94 - fx.countHalfWidth, c.x))
            c.y = max(c.y - 0.05, mixf(hintShown ? -0.72 : -0.76, -0.38, choiceLift))
            fx.countNDC = c
            if choiceK > 0 { fx.bannerY = 0.55 }
            else if !hintShown { fx.bannerY = min(-0.84, c.y - 0.12) }
            else { fx.bannerY = min(0.5, f.ndc(W(sim.squadX, 2, sim.squadZ + sim.halfDepth + (sim.supports.isEmpty ? 2 : 5))).y) }
            let (p, width) = f.screenPoint(c)
            r.font.draw(s, at: p, h: (base + countPop * 0.025) * width, color: V3(1, 1, 1), into: &f.text)
            if sim.veterancy > 1.01 {
                let v = String(format: "×%.1f", sim.veterancy), vh: Float = 0.08
                let side: Float = c.x + fx.countHalfWidth + 0.25 > 0.96 ? -1 : 1
                let (q, _) = f.screenPoint(c + V2(side * (fx.countHalfWidth + r.font.width(v, vh) + 0.03), 0))
                r.font.draw(v, at: q, h: vh * width, color: SceneRenderer.gold * 1.5, into: &f.text)
            }
        }
    }

    /// Soft contact shadow that keeps units planted on the road.
    func shadow(_ x: Float, _ z: Float, _ r: Float, _ a: Float) {
        self.r.frame.decals.append(Frame.ground(W(x, 0.03, z), r, r, V3(0, 0, 0), a, .blob))
    }

    static func enemyScale(_ d: EnemyDef) -> Float { d.scale * (d.behavior == .bloater ? 0.95 : 1.1) }

    func drawEnemies() {
        let many = sim.enemies.count > 160
        let lodAt: Float = many ? (sim.enemies.count > 500 ? 16 : 22) : 45
        // Only the nearest few tough enemies carry a health number, spaced so the numbers stay apart.
        var labelled: [(Float, Int, Float, Float)] = []
        for e in sim.enemies where e.z - sim.squadZ < 32 && !e.hidden && (e.mutation != nil || sim.content.enemies[e.def].behavior == .bloater || sim.content.enemies[e.def].special) {
            labelled.append((e.z - sim.squadZ + abs(e.x - sim.squadX) * 2, e.id, e.x, e.z))
        }
        var picked: [(Float, Int, Float, Float)] = []
        for l in labelled.sorted(by: { $0.0 < $1.0 }) where picked.count < 3 {
            if !picked.contains(where: { abs($0.2 - l.2) < 3.2 && abs($0.3 - l.3) < 5 }) { picked.append(l) }
        }
        let shown = picked.map { $0.1 }
        var statusBudget = 24
        let hull = sim.supports.first { sim.content.supportDefs[$0.def].slot == .front }
        for e in sim.enemies {
            let d = e.z - sim.squadZ
            if d > 80 { continue }
            let def = sim.content.enemies[e.def]
            let ms = enemyMesh[e.def]
            var m = ms[Int(e.phase * 10) % ms.count]
            let ul = enemyLook[e.def]
            if def.behavior == .shambler && d > lodAt && e.mutation == nil { m = shamblerLOD }
            else if def.special && d > (many ? 25 : 40), let l = ul.lod { m = l }
            let hit = sat(1 - Float(sim.tick - e.lastHit) / 6)
            let j1 = hash1(e.id) - 0.5, j2 = hash1(e.id + 101) - 0.5, j3 = hash1(e.id + 202) - 0.5
            let notable = def.special || e.mutation != nil
            let small = def.behavior != .bloater && !notable
            let yaw = Float.pi + max(-0.6, min(0.6, (e.x - sim.squadX) * 0.06)) * (d < 20 ? 1 : 0) + (small ? j3 * 0.7 : 0)
            let sc = ul.scale * (small ? 1 + j1 * 0.3 : (e.mutation != nil ? 1.45 : 1)) * sat((d + sim.halfDepth + 3) / 2) * sat((80 - d) / 10)
            if sc <= 0.01 { continue }
            // Cosmetic scatter loosens the look of the crowd without touching the simulation.
            let jit: Float = small ? 0.5 * sat(d / 6) : 0
            var ex = e.x + j2 * jit, ez = e.z + j3 * jit
            if let t = hull, d < 12 {
                // Enemies that get past the tank's armor are drawn stepping around its hull.
                let dx = ex - t.x, dz = ez - (t.z + SceneRenderer.tankLead)
                let hw = 1.0 + def.radius, hd = 1.5 + def.radius
                if abs(dx) < hw && dz > -hd && dz < hd + 1.5 {
                    let k = sat((hd + 1.5 - dz) / 1.5) * sat((dz + hd) / 0.5)
                    ex = t.x + mixf(dx, dx < 0 ? -hw : hw, k)
                }
                ez = e.z
            }
            if e.hidden && def.behavior == .burrower { drawBurrowed(e); continue }
            var i = Instance(W(ex, e.lift, ez), yaw: yaw, s: sc)
            let rate: Float = ul.rig == 3 ? 16 : (def.behavior == .bloater ? 5 : 7)
            let still = e.stun > 0 || (def.behavior == .spitter && e.mode == 1) || (def.behavior == .saboteur && e.mode == 2)
            i.anim = V4(time * rate * (e.active ? (e.chill > 0 || e.pinned > 0 ? 0.5 : (e.hasted ? 1.6 : 1)) : 0.3) + e.phase * 3, e.active && !still ? 1 : 0.3, ul.rig, e.stun > 0 ? 0.8 : hit)
            let tv = def.special ? 1.05 : 0.85 + hash1(e.id + 9) * 0.3
            i.tint = V4(V3(tv, def.special ? tv : tv * (1 + j2 * 0.3), tv), hit * 0.28)
            i.ext = V4(0.45, 0, 0, 0)
            if e.hasted { i.tint = V4(V3(1.4, 1.15, 0.7), hit * 0.28); i.ext.x = 0.8 }
            if e.stun > 0 { i.tint = V4(0.8, 0.8, 0.9, 0) }
            if e.corrode > 0 { i.tint = V4(0.9, 1.6, 0.4, hit * 0.2); i.ext.x = 1.0 }
            if e.burn > 0 || e.chill > 0 || e.shock > 0 {
                var t = V3(tv, tv, tv)
                if e.chill > 0 { t = V3(0.55, 1.1, 2.2) }
                if e.burn > 0 { t = V3(2.0, 0.75, 0.35) }
                if e.shock > 1.1 { t = V3(1.3, 0.9, 2.4) }
                i.tint = V4(t, hit * 0.2)
                i.ext.x = 1.1
                if statusBudget > 0 && d < 40 && (e.id % 3 == 0 || !small) {
                    statusBudget -= 1
                    let p = W(ex, 1.0 * sc, ez)
                    if e.burn > 0 {
                        r.frame.alpha.append(Frame.bill(p + V3(0, 0.5, 0), 0.6 * sc, V3(1, 1, 1), 0.8, .fire, aspect: 1.3, uv: V4(j1 + 0.5, 0.25 + 0.1 * sin(time * 9 + j2 * 9), 0, 0)))
                    } else if e.chill > 0 {
                        r.frame.add.append(Frame.bill(p, 0.9 * sc, V3(0.3, 0.9, 1.6), 0.5, .glow))
                        if let m = ice { m.batch.append(Instance(W(ex, 0, ez), yaw: j1 * 9, s: 0.8 * sc)) }
                    }
                }
            }
            if notable {
                if def.special { drawSpecial(e, def, ul, &i, x: ex, z: ez, yaw: yaw, sc: sc, d: d) }
                if let mu = e.mutation { drawMutation(mu, &i, host: ul.mesh, x: ex, z: ez, d: d) }
                if !menuMode && shown.contains(e.id) {
                    let p = W(ex, ul.mesh.size.y * sc + 0.7, ez)
                    let c = e.shield > 0 ? V3(0.6, 0.8, 1) : (e.mutation != nil ? SceneRenderer.gold * 1.4 : foeColor(def.behavior) * 0.6 + 0.4)
                    r.font.draw(hpText(e.shield > 0 ? e.shield : e.hp), at: p, h: 1.0, color: c, into: &r.frame.text)
                }
            }
            if e.marked { drawMark(e, x: ex, z: ez, h: ul.mesh.size.y * sc) }
            m.batch.append(i)
            if d < 45 { shadow(ex, ez, def.radius * 1.9 * min(1, sc), 0.5) }
            if def.behavior == .bloater {
                r.frame.add.append(Frame.bill(W(e.x, 1.4, e.z), 2 + sin(time * 8) * 0.2, V3(1.4, 0.5, 0.1), 0.35, .glow))
                if !menuMode && !notable && shown.contains(e.id) {
                    r.font.draw(hpText(e.hp), at: W(e.x, 3.2, e.z), h: 1.1, color: V3(1, 0.75, 0.3), into: &r.frame.text)
                }
            }
        }
    }

    func gateLabel(_ g: Gate) -> String {
        if g.mult > 0 {
            if g.mult < 1 { return "÷\(Int((1 / g.mult).rounded()))" }
            if g.mult == g.mult.rounded() { return "×\(Int(g.mult))" }
            let tenths = g.mult * 10
            return "×" + String(format: abs(tenths - tenths.rounded()) < 0.01 ? "%.1f" : "%.2f", g.mult)
        }
        return g.value >= 0 ? "+\(g.value)" : "\(g.value)"
    }

    func drawObjects() {
        let f = r.frame
        let row = sim.upcomingChoice
        chosenGate = sim.choiceIndex(row).map { row[$0].id } ?? -1
        for g in sim.gates.sorted(by: { $0.z > $1.z }) {
            let d = g.z - sim.squadZ
            if d > 85 { continue }
            if g.isSpecial { drawChoiceGate(g, d); continue }
            if g.hidden && !g.used { drawHiddenGate(g, d: d, appear: rise(g.born, d)); continue }
            let c = tacticGateColor(g)
            let appear = g.drift > 0 ? easeOutBack(Float(sim.tick - g.born) * sim.dt / 0.4) : rise(g.born, d)
            let fade: Float = g.used ? sat(1 + d / 4) : 1
            if fade <= 0 { continue }
            let hw = g.width / 2 - 0.15
            let hh: Float = 1.5 * appear
            for s: Float in [-1, 1] {
                var i = Instance(W(g.x + s * hw, 0, g.z), scale: V3(1, appear * (g.used ? fade : 1), 1))
                i.tint = V4(c, 0)
                post.batch.append(i)
            }
            let punch = gatePunch[g.id] ?? 0
            if !g.used {
                let hit = sat(1 - Float(sim.tick - g.lastHit) / 5)
                if g.id == chosenGate { laneGuide(g, c) }
                drawGateMark(g)
                f.alpha.append(Frame.card(W(g.x, hh + 0.15, g.z), hw, hh, c * 1.3, 0.95, .gate,
                                          uv: V4(hw / max(0.1, hh), g.isGood ? 0 : 1, g.shootable ? 1 : 0, hit * 0.25 + punch * 0.15)))
                f.decals.append(Frame.ground(W(g.x, 0.05, g.z - 0.8), hw, 1.4, c * 1.5, 0.5 * sat(appear), .glow))
                f.add.append(Frame.card(W(g.x, hh * 2 + 0.15, g.z), hw, 0.06, c * 3, 1, .rect, uv: V4(1, 0, 0, 0)))
                if !menuMode && d < 60 {
                    let label = gateLabel(g)
                    let h = min(2.5, (g.width - 0.8) / max(0.5, r.font.width(label, 1))) * (1 + punch * 0.1) * appear
                    r.font.draw(label, at: W(g.x, 1.75, g.z - 0.1), h: h, color: V3(1, 1, 1), alpha: sat((60 - d) / 15) * (0.25 + 0.75 * sat((d - sim.halfDepth * 0.3) / 3)), into: &f.text)
                    if g.shootable && g.value < g.maxValue {
                        let fr = g.progress / g.perPoint
                        let p = W(g.x, 0.55, g.z - 0.1)
                        f.text.append(Sprite(pos: V4(p, 1.0), col: V4(0, 0, 0, 0.5), ax: V4(0.07, 0, 0, SpriteShape.rect.rawValue), uv: V4(1, 0, 0, 0), ex: V4(0, 4, 0, 0)))
                        f.text.append(Sprite(pos: V4(p, 1.0), col: V4(1, 1, 1, 0.9), ax: V4(0.05, 0, 0, SpriteShape.rect.rawValue), uv: V4(fr, 0, 0, 0), ex: V4(0, 4, 0, 0)))
                    }
                }
            }
        }

        for b in sim.barrels where b.group != 0 && b.z - sim.squadZ < 70 && sim.leader?.unlinked != true {
            guard let o = sim.barrels.first(where: { $0.group == b.group && $0.id > b.id }) else { continue }
            let mid = (b.x + o.x) / 2, gap = abs(b.x - o.x) / 2
            f.decals.append(Frame.ground(W(mid, 0.06, b.z), gap, 0.3, SceneRenderer.gold * 2, 0.9, .tether, uv: V4(gap * 3, 0, 0, 0)))
            f.decals.append(Frame.ground(W(mid, 0.05, b.z), gap + 1.5, 2, SceneRenderer.gold, 0.25, .glow))
            let d = b.z - sim.squadZ
            if !menuMode && d < 45 {
                r.font.draw("OR", at: W(mid, 1.3, b.z), h: 1.3, color: SceneRenderer.gold * 1.6, alpha: sat((45 - d) / 10), into: &f.text)
            }
        }

        for b in sim.barrels.sorted(by: { $0.z > $1.z }) {
            let d = b.z - sim.squadZ
            if d > 85 { continue }
            let hit = sat(1 - Float(sim.tick - b.lastHit) / 5)
            let dmg = 1 - b.hp / b.maxHP
            let appear = b.drift > 0 ? easeOutBack(Float(sim.tick - b.born) * sim.dt / 0.4) : rise(b.born, d)
            shadow(b.x, b.z, b.radius * 1.6 * appear, 0.55)
            let wob = sin(time * 60) * 0.05 * hit
            let sq = 1 + hit * 0.06
            let s = b.radius * appear
            var top: Float = 2.1
            switch b.style {
            case .drum, .bomb:
                var i = Instance(W(b.x + wob, 0, b.z), yaw: Float(b.id), scale: V3(s * sq * (1 + dmg * 0.08), s / sq * (1 - dmg * 0.15), s * sq))
                i.tint.w = hit * 0.22
                (b.style == .bomb ? bomb : (isContraband(b.reward) ? art.contraband : drum)).batch.append(i)
                top = 2.1 * s * (1 - dmg * 0.15)
                if b.style == .bomb {
                    f.add.append(Frame.bill(W(b.x, 2.5 * s, b.z), 1.2 + sin(time * 12) * 0.3, V3(3, 0.8, 0.2), 0.8, .glow))
                }
            case .tires:
                let total = 4
                let left = max(1, Int(ceil(Float(total) * b.hp / b.maxHP)))
                for k in 0..<left {
                    let o = (hash1(b.id * 5 + k) - 0.5) * 0.15
                    var i = Instance(W(b.x + o + wob * Float(k + 1) * 0.5, Float(k) * 0.52 * s, b.z), yaw: Float(k + b.id), scale: V3(s * sq, s, s * sq))
                    i.tint.w = hit * 0.2
                    tire.batch.append(i)
                }
                top = Float(left) * 0.52 * s
            case .cage:
                top = drawCage(b, d: d, x: b.x + wob, hit: hit, appear: appear)
            case .barricade:
                top = drawBarricade(b, x: b.x + wob, hit: hit, appear: appear)
            case .flare, .pod:
                top = drawNewBarrel(b, d: d, x: b.x + wob, hit: hit, appear: appear)
            }
            if let m = reward(b.reward) {
                let item = BuildItem(sim.content, b.reward)
                let isW = b.reward.weapon != nil || item != nil
                let wi = sim.isRun ? b.reward.weapon.flatMap { sim.content.weaponIndex($0) } : nil
                let c = item?.tint ?? (isW ? SceneRenderer.gold : SceneRenderer.lime)
                let y = max(top, 1.4 * appear) + (isW ? 1.1 : 0.85) * appear + sin(time * 3 + Float(b.id)) * 0.12
                let p = W(b.x, y, b.z)
                let q = simd_quatf(angle: sin(time * 1.8 + Float(b.id)) * 0.7, axis: V3(0, 1, 0)) * simd_quatf(angle: 0.35, axis: V3(1, 0, 0))
                let rs: Float = (isW ? 1.3 * (b.reward.weapon != nil ? min(1, 2.05 / max(1, m.size.x)) : 1) : 0.85) * appear
                var i = Instance(p, rot: q, scale: V3(rs, rs, rs))
                i.ext.x = 1.0
                if let it = item { i.tint = V4(it.tint, 0) }
                m.batch.append(i)
                f.add.append(Frame.bill(p + V3(0, 0, -0.7), (isW ? 2.0 : 1.2) * appear, c * 1.3, isW ? 0.7 : 0.45, .glow))
                f.decals.append(Frame.ground(W(b.x, 0.05, b.z), b.radius + 0.6, b.radius + 0.6, c * 1.4, 0.7 * sat(appear), .marker, uv: V4(0.1, 0.4, 10, 0)))
                f.add.append(Frame.card(W(b.x, top + 0.8, b.z), 0.8, 0.9, c, 0.4 * sat(appear), .beam))
                if !menuMode, let it = item, d < 36 {
                    r.font.draw(it.name.uppercased(), at: p + V3(0, 1.5, 0), h: 0.9, color: it.tint * 0.6 + 0.4, alpha: sat((36 - d) / 8), into: &f.text)
                }
                if !menuMode, let wi = wi, d < 36 {
                    let al = sat((36 - d) / 8)
                    let name = sim.content.weapons[wi].name.uppercased()
                    r.font.draw(name, at: p + V3(0, 1.5, 0), h: min(0.9, 5 / max(1, r.font.width(name, 1))), color: SceneRenderer.gold * 0.6 + 0.4, alpha: al, into: &f.text)
                    if let pr = sim.protoProgress(b.reward) {
                        r.font.draw(pr.parts == 3 ? "PROTOTYPE!" : "PROTO 2/3", at: p + V3(0, 2.4, 0), h: 0.7, color: SceneRenderer.amp * 1.3, alpha: al, into: &f.text)
                    }
                }
                if !menuMode, let l = rewardLabel(b.reward), d < 36 {
                    r.font.draw(l, at: p + V3(0, 1.25, 0), h: b.reward.troops != nil || b.reward.share != nil ? 1.3 : 0.95, color: V3(0.75, 1, 0.55), alpha: sat((36 - d) / 8), into: &f.text)
                }
            }
            if !menuMode && d < 45 && d > -1 {
                let l = hpText(b.hp)
                let h = min(1.5, (b.radius * 2 + 0.5) / max(0.5, r.font.width(l, 1)))
                r.font.draw(l, at: W(b.x, b.style == .cage ? 0.5 : (b.style == .barricade ? 0.9 : 1.15), b.z - (b.style == .barricade ? 1.1 : b.radius + 0.1)), h: h + hit * 0.1,
                            color: b.style == .tires ? V3(1, 0.8, 0.35) : V3(1, 1, 1), alpha: sat((45 - d) / 10) * sat(d + 1), into: &f.text)
            }
        }

        for fr in flying {
            let to = W(sim.squadX, 1.5, sim.squadZ)
            var p = fr.from + (to - fr.from) * (fr.t * fr.t)
            p.y += sin(fr.t * .pi) * 3
            let s = 1.2 * (1 - fr.t * 0.6)
            var i = Instance(p, yaw: fr.t * 12, s: s)
            i.ext.x = 1.5
            i.tint = V4(fr.tint, 0)
            fr.mesh.batch.append(i)
            f.add.append(Frame.bill(p, 1.6, SceneRenderer.gold * 2, 0.8, .glow))
        }
    }

    func drawBoss() {
        guard let b = sim.boss else { return }
        let def = sim.content.bosses[b.def]
        let f = r.frame
        for h in sim.hazards where h.z == nil && h.kind != .flood && h.kind != .fire {
            let far = h.kind == .rush ? max(b.z, b.rushFrom) : b.z
            let len = (far - sim.squadZ) / 2 + 4
            let c = W(h.x, 0.06, sim.squadZ + len - 5)
            if h.done {
                let t = Float(sim.tick - h.hitAt) / 30
                f.decals.append(Frame.ground(c, h.halfWidth, len, V3(3, 1.2, 0.4), (1 - t) * 0.8, .rect, uv: V4(1, 0, 0, 0)))
            } else {
                let t = Float(sim.tick - h.start) / Float(max(1, h.hitAt - h.start))
                f.decals.append(Frame.ground(c, h.halfWidth, len, SceneRenderer.red * 1.6, 1, .hazard, uv: V4(t, len / h.halfWidth, 0, 0)))
            }
        }
        if b.twins.count == 2 { drawTwins(b, def); return }
        let ul = bossLook[b.def]
        let sc = ul.scale
        let height = (def.height ?? 8.2) + (def.look != nil ? 0.4 : 0)
        var i: Instance
        if b.mode == .dead {
            let t = bossDead
            if sim.exiting && t > 4 { return }
            let fall = min(1, t / 1.1)
            let q = simd_quatf(angle: .pi, axis: V3(0, 1, 0)) * simd_quatf(angle: fall * fall * 1.45, axis: V3(1, 0, 0))
            let sinkAt: Float = sim.exiting ? 1.6 : 3
            i = Instance(W(b.x, -max(0, t - sinkAt) * (sim.exiting ? 3 : 2), b.z), rot: q, scale: V3(sc, sc, sc))
            i.anim = V4(time * 10, 1, 5, 1 - fall * 0.5)
            i.tint = V4(1, 1, 1, max(0, 1 - t * 3))
        } else {
            i = Instance(W(b.x, 0, b.z), yaw: .pi, s: sc)
            let walking: Float = (b.mode == .idle || b.mode == .recover) ? 1 : 0.15
            i.anim = V4(bossWalk, walking, ul.rig, bossPose.x)
            let hit = sat(1 - Float(sim.tick - b.lastHit) / 4)
            let rage: Float = b.phase >= 2 ? 1 : 0
            var t = V3(1.15 + rage * 0.2, 1.15 - rage * 0.2, 1.15 - rage * 0.2)
            if b.chill > 0 { t *= V3(0.85, 1.0, 1.3) }
            if b.burn > 0 { t *= V3(1.2, 0.95, 0.8) }
            if b.exposed { t *= 1 + 0.15 * sin(time * 10) }
            i.tint = V4(t, hit * 0.05)
        }
        i.ext = V4(0.8, b.hasArm || b.armMaxHP == 0 ? 0 : 8, bossPose.y, bossPose.z)
        if b.mode != .dead { dressBoss(b, &i, height: height) }
        shadow(b.x, b.z - 0.5, 4.5, 0.6)
        ul.mesh.batch.append(i)

        guard b.mode != .dead, !menuMode else { return }
        var top = W(b.x, height + 0.4, b.z)
        // Tall bosses would push their health up into the HUD.
        while top.y > 4 && f.ndc(top).y > 0.5 { top.y -= 0.25 }
        let frac = sat(b.hp / b.maxHP)
        let open = b.exposed || sim.tick < b.staggerUntil
        bar(top, w: 3.2, h: 0.32, frac: frac, c: (open ? SceneRenderer.gold : SceneRenderer.red) * 1.2)
        r.font.draw(hpText(b.hp), at: top + V3(0, 1.6, 0), h: 2.0, color: open ? SceneRenderer.gold * 1.5 : V3(1, 0.3, 0.22), into: &f.text)
        if let wr = def.weakRadius, b.mode != .approach, !sim.bossHidden, sim.tick >= b.staggerUntil {
            let wx = b.x + weakShown
            let hit = sat(1 - Float(sim.tick - b.weakLastHit) / 8)
            let on = abs(sim.squadX - (b.x + b.weakX)) < wr
            let c = V3(1.0, 0.25, 0.75)
            let p = W(wx, height * 0.55, b.z - 2.4)
            let s = 1.25 + sin(time * 8) * 0.1 + hit * 0.2
            f.add.append(Frame.bill(p, 2.0 + hit, c * 2, 0.6 + hit * 0.4, .glow))
            f.text.append(Sprite(pos: V4(p, s), col: V4(on ? V3(1, 0.95, 0.6) : V3(1, 0.3, 0.8), 1), ax: V4(s, 0, 0, SpriteShape.reticle.rawValue), uv: V4(), ex: V4(0, 4, 0, 0)))
            let len = (b.z - 2.5 - (sim.squadZ + sim.halfDepth + 0.5)) / 2
            if len > 0.5 {
                f.decals.append(Frame.ground(W(wx, 0.07, b.z - 2.5 - len), wr, len, c * 1.8, on ? 0.9 : 0.5, .lane, uv: V4(len / wr, 0, 0, 0)))
            }
            if hit > 0.5 && fx.rng.f() < 0.3 { fx.sparks(p, 2, c * 5, speed: 8, dir: V3(0, 0.5, 1), life: 0.25) }
        }
        if b.burn > 0 {
            for k in 0..<3 {
                f.alpha.append(Frame.bill(W(b.x + Float(k - 1) * 1.6, height * (0.3 + 0.15 * Float(k % 2)), b.z - 2), 1.1, V3(1, 1, 1), 0.7, .fire, aspect: 1.3,
                                          uv: V4(Float(k) * 0.3, 0.3 + 0.1 * sin(time * 7 + Float(k)), 0, 0)))
            }
        }
        if b.hasArm && b.mode != .approach {
            let ax = b.x + (def.armOffset ?? 2)
            // The label lies in front of the arm so the arm itself stays visible.
            let p = W(ax, 0.3, b.z - 5.4)
            f.decals.append(Frame.ground(W(ax, 0.06, b.z - 2.8), 1.5, 1.5, SceneRenderer.gold * 2, 0.9, .marker, uv: V4(0.15, 0.4, 6, 0)))
            f.add.append(Frame.bill(W(ax, 1.2, b.z - 2.8), 1.3 + sin(time * 6) * 0.2, SceneRenderer.gold * 1.2, 0.35, .glow))
            bar(p, w: 1.1, h: 0.16, frac: b.armHP / b.armMaxHP, c: SceneRenderer.gold * 1.5)
            r.font.draw((def.armName ?? "ARM").uppercased(), at: p + V3(0, 0.7, 0), h: 1.0, color: SceneRenderer.gold * 1.6, into: &f.text)
        }
    }

    func bar(_ p: V3, w: Float, h: Float, frac: Float, c: V3) {
        let f = r.frame
        f.text.append(Sprite(pos: V4(p, w + 0.1), col: V4(0.01, 0.01, 0.01, 0.85), ax: V4(h + 0.1, 0, 0, SpriteShape.rect.rawValue), uv: V4(1, 0, 0, 0), ex: V4(0, 4, 0, 0)))
        f.text.append(Sprite(pos: V4(p, w), col: V4(c, 1), ax: V4(h, 0, 0, SpriteShape.rect.rawValue), uv: V4(frac, 0, 0, 0), ex: V4(0, 4, 0, 0)))
    }

    func drawProjectiles() {
        let f = r.frame
        let dense = sim.projectiles.count > 25
        let front = sim.squadZ + sim.halfDepth
        let muzzleY = soldierMesh[sim.weapon].tip.y * soldierScale
        for p in sim.projectiles {
            let w = sim.content.weapons[p.weapon]
            let t = (p.z - p.startZ) / max(1, p.range)
            if p.support >= 0 { drawSupportShot(p); continue }
            var tc: V3? = tracers.isEmpty ? nil : tracers[abs(Int(p.startZ * 37 + p.vx * 11)) % tracers.count]
            if p.amped {
                tc = SceneRenderer.amp * 3.2
                if !w.lobbed { f.add.append(Frame.bill(W(p.x, max(0.6, muzzleY), p.z), 0.4, SceneRenderer.amp * 2.5, 0.8, .glow)) }
            }
            if w.kind != .rocket && drawTacticShot(p, w, tc, dense: dense, clear: 0.15 + 0.85 * sat((p.z - front + 0.5) / 1.5), y: muzzleY) { continue }
            if w.kind == .rocket {
                let arc: Float = min(4, p.range * 0.12)
                let y = 1 + sin(t * .pi) * arc - t * 0.6
                let dy = cos(t * .pi) * .pi * arc / max(1, p.range)
                let pos = W(p.x, y, p.z)
                let q = simd_quatf(angle: -atan2(p.vx, p.vz), axis: V3(0, 1, 0)) * simd_quatf(angle: atan(dy), axis: V3(1, 0, 0))
                rocket.batch.append(Instance(pos, rot: q, scale: V3(1.2, 1.2, 1.2)))
                let tail = pos + q.act(V3(0, 0, 0.5))
                f.add.append(Frame.bill(tail, tc == nil ? 0.45 : 0.6, tc ?? V3(3, 1.2, 0.3), 1, .glow))
                if fx.rng.f() < 0.4 {
                    fx.add(Particle(p: tail, v: fx.rng.dir() * 0.4, life: 0.4, max: 0.4, s0: 0.18, s1: 0.5, c: V3(0.6, 0.58, 0.56), a: 0.35,
                                    shape: .smoke, rot: fx.rng.r(0, 6), seed: fx.rng.f(), additive: false))
                }
            } else {
                let len = min(dense ? 1.1 : 1.5, (p.z - p.startZ) * 0.5 + 0.3)
                // Tracers from the back ranks fade in as they clear the formation.
                let clear = 0.15 + 0.85 * sat((p.z - front + 0.5) / 1.5)
                let mini = w.id == "minigun"
                let c = tc ?? (mini ? V3(2.8, 0.8, 0.1) : V3(2.8, 1.4, 0.2))
                let dir = normalize(V3(p.vx, 0, -p.vz))
                f.add.append(Frame.axial(W(p.x, max(0.6, muzzleY), p.z) - dir * len, dir * len, dense ? 0.1 : 0.15, c, (dense ? 0.7 : 1) * clear))
            }
        }
    }
}
