import simd
import Foundation

/// A resolved model for one unit.
struct UnitLook {
    var mesh: Mesh
    var lod: Mesh?
    var rig: Float
    var scale: Float = 1
}

/// Health numbers stay short enough to fit over what they label.
func hpText(_ v: Float) -> String {
    let n = Int(ceil(v))
    if n < 10_000 { return "\(n)" }
    if n < 100_000 { return "\(n / 1000).\(n / 100 % 10)K" }
    if n < 1_000_000 { return "\(n / 1000)K" }
    return "\(n / 1_000_000).\(n / 100_000 % 10)M"
}

func v3(_ a: [Float]?) -> V3 { guard let a = a, a.count >= 3 else { return V3(1, 1, 1) }; return V3(a[0], a[1], a[2]) }

extension Look {
    static let desert: [Look] = [
        // Hazy desert noon
        Look(sunDir: normalize(V3(-0.45, 0.85, 0.4)), sun: V3(2.75, 2.45, 2.0), sky: V3(0.52, 0.6, 0.76), ground: V3(0.38, 0.31, 0.24),
             fog: V3(0.46, 0.42, 0.38), fogDensity: 0.0028, exposure: 0.8,
             photo: 3, chroma: 0.6, contrast: 0.7, gain: V3(1.08, 1.04, 0.98)),
        // Golden afternoon
        Look(sunDir: normalize(V3(0.6, 0.7, 0.42)), sun: V3(2.9, 2.25, 1.6), sky: V3(0.5, 0.55, 0.75), ground: V3(0.37, 0.29, 0.23),
             fog: V3(0.48, 0.37, 0.3), fogDensity: 0.0028, exposure: 0.9,
             photo: 4, chroma: 0.55, contrast: 0.8, gain: V3(1.12, 1.02, 0.92)),
        // Desert dusk
        Look(sunDir: normalize(V3(0.65, 0.55, 0.45)), sun: V3(2.9, 1.95, 1.25), sky: V3(0.46, 0.5, 0.72), ground: V3(0.33, 0.27, 0.23),
             fog: V3(0.44, 0.32, 0.27), fogDensity: 0.0028, exposure: 1.02,
             photo: 4, chroma: 0.7, contrast: 0.85, gain: V3(1.1, 1.0, 0.9)),
        // Dust storm over the hardest routes
        Look(sunDir: normalize(V3(-0.5, 0.7, 0.45)), sun: V3(2.75, 2.05, 1.6), sky: V3(0.55, 0.5, 0.58), ground: V3(0.38, 0.28, 0.22),
             fog: V3(0.44, 0.27, 0.2), fogDensity: 0.0034, exposure: 0.95,
             photo: 4, chroma: 0.3, contrast: 1.0, gain: V3(1.25, 0.92, 0.75)),
    ]
}

/// Scenery and props of the desert region and the road hazards.
struct Scenery {
    let road, arch, cactus, rocks, sign, pump, bus: Mesh
    let walls: [Mesh], mesas: [Mesh], hills: [Mesh]
    let truck, car, spikes, barricade, armor, split: Mesh

    init(_ r: Renderer) {
        road = r.mesh("desert_road"); arch = r.mesh("desert_arch")
        walls = (0..<3).map { r.mesh("desert_wall\($0)") }
        mesas = (0..<4).map { r.mesh("desert_mesa\($0)") }
        hills = (0..<2).map { r.mesh("desert_hill\($0)") }
        cactus = r.mesh("desert_cactus"); rocks = r.mesh("desert_rocks"); sign = r.mesh("desert_sign")
        pump = r.mesh("desert_pump"); bus = r.mesh("desert_bus")
        truck = r.mesh("wreck_truck"); car = r.mesh("wreck_car")
        spikes = r.mesh("spikes"); barricade = r.mesh("barricade")
        armor = r.mesh("mut_armor"); split = r.mesh("mut_split")
        for m in walls + mesas + hills + [arch] { m.castsShadow = false }
    }
}

extension Instance {
    /// Recolors a static prop.
    func tinted(_ t: V3) -> Instance { var i = self; i.tint = V4(t, tint.w); i.anim.z = 0.4; return i }
}

extension SceneRenderer {
    static let acid = V3(0.45, 1.0, 0.15), water = V3(0.15, 0.55, 0.9), hack = V3(1.0, 0.2, 0.85), amp = V3(0.2, 1.0, 0.75)
    static let spore = V3(0.95, 0.35, 0.85), howl = V3(1.0, 0.6, 0.2)

    // MARK: Looks

    static func resolve(_ r: Renderer, _ look: LookDef?, id: String, rig: Float, scale: Float = 1, prefix: String = "") -> UnitLook {
        let name = prefix + (look?.mesh ?? id)
        return UnitLook(mesh: r.mesh(name), lod: r.meshes[name + "_lod"], rig: look?.rig ?? rig, scale: scale * (look?.scale ?? 1))
    }

    func protoColor(_ w: WeaponDef) -> V3? {
        switch w.proto?.effect {
        case .storm: return V3(0.8, 0.6, 3.6)
        case .inferno: return V3(3.6, 0.7, 0.05)
        case .cluster: return V3(3.0, 1.8, 0.2)
        case .rail: return V3(0.4, 2.2, 3.6)
        case .flak: return V3(3.4, 0.9, 0.3)
        case .shatter: return V3(0.6, 2.0, 3.4)
        case .venom: return V3(0.7, 3.0, 0.2)
        case .dragon: return V3(3.6, 1.6, 0.3)
        case .saw: return V3(3.2, 0.6, 1.6)
        case .swarm: return V3(1.4, 3.0, 0.6)
        case nil: return nil
        }
    }

    func foeColor(_ b: EnemyBehavior) -> V3 {
        switch b {
        case .riot: return V3(0.3, 0.55, 1.0)
        case .saboteur: return SceneRenderer.hack
        case .spitter: return SceneRenderer.acid
        case .charger: return V3(1.0, 0.3, 0.12)
        case .screamer: return SceneRenderer.howl
        case .leaper: return SceneRenderer.leap
        case .burrower: return SceneRenderer.earth
        case .mender: return SceneRenderer.mend
        case .carrier: return SceneRenderer.brood
        default: return V3(1, 1, 1)
        }
    }

    // MARK: Effects

    func cueFX(_ c: Cue, _ x: Float, _ z: Float) {
        let p = W(x, 1.1, z), g = W(x, 0.1, z)
        let sq = W(sim.squadX, 0.1, sim.squadZ)
        switch c {
        case .shield:
            if cueBudget > 0 { cueBudget -= 1; fx.sparks(p, 3, V3(1.5, 2.5, 5), speed: 7, dir: V3(0, 0.5, 1), life: 0.2) }
        case .shieldBreak:
            guard cueBudget > -3 else { return }
            cueBudget -= 2
            fx.chunks(p, 8, V3(0.35, 0.38, 0.45), mesh: fx.shard, speed: 8, scale: 1.3)
            fx.sparks(p, 10, V3(1.5, 2.5, 5), speed: 9, life: 0.35)
            fx.glow(p, V3(0.8, 1.4, 3), 1.4, 0.2)
        case .spit:
            fx.glow(p + V3(0, 0.4, 0), SceneRenderer.acid * 2.5, 1.2, 0.3)
            fx.sparks(p, 8, SceneRenderer.acid * 4, speed: 6, dir: V3(0, 1, 0.5), life: 0.4)
        case .acid:
            fx.ring(g, SceneRenderer.acid * 3, 0.5, 4, 0.45)
            fx.glow(p, SceneRenderer.acid * 2, 2.5, 0.3)
            for _ in 0..<5 { fx.sparks(W(x + fx.rng.r(-1.4, 1.4), 0.3, z + fx.rng.r(-4, 4)), 4, SceneRenderer.acid * 4, speed: 8, dir: V3(0, 1.2, 0), life: 0.5) }
            fx.smoke(p, 5, c: V3(0.35, 0.6, 0.2), size: 1.3, life: 1, a: 0.45, spread: 3)
            fx.shake = min(1, fx.shake + 0.3)
        case .charge:
            fx.smoke(g + V3(0, 0.4, 0), 4, c: V3(0.6, 0.5, 0.4), size: 1.0, life: 0.8, a: 0.5, spread: 2, rise: 0.8)
            fx.ring(g, SceneRenderer.red * 3, 0.5, 3, 0.4)
        case .chargeHit:
            fx.shake = 0.9; hurt = 0.8
            fx.smoke(g + V3(0, 0.5, 0), 6, c: V3(0.6, 0.5, 0.4), size: 1.4, life: 1, a: 0.55, spread: 3)
            fx.ring(g, SceneRenderer.red * 3, 0.5, 5, 0.4)
        case .scream:
            for k in 0..<3 { fx.ring(g, SceneRenderer.howl * 2.6, 0.5, 7 + Float(k) * 1.5, 0.5 + Float(k) * 0.25, w: 0.08) }
            fx.glow(p + V3(0, 0.7, 0), SceneRenderer.howl * 2.5, 1.8, 0.5)
        case .sabotage:
            fx.sparks(p, 12, SceneRenderer.hack * 5, speed: 8, life: 0.4)
            fx.glow(p, SceneRenderer.hack * 2, 1.6, 0.25)
        case .split:
            guard cueBudget > -3 else { return }
            cueBudget -= 2
            fx.glow(p, SceneRenderer.spore * 2.2, 1.8, 0.25)
            fx.sparks(p, 12, SceneRenderer.spore * 4, speed: 9, life: 0.4)
            fx.smoke(p, 3, c: V3(0.6, 0.3, 0.55), size: 0.9, life: 0.6, a: 0.5, spread: 2)
        case .heal:
            let col = V3(0.3, 1.0, 0.5)
            fx.ring(sq, col * 3, 0.5, sim.halfWidth + 3, 0.7, w: 0.2)
            fx.glow(p, col * 2, 1.8, 0.4)
            for _ in 0..<16 {
                let a = fx.rng.r(0, 6.28), rr = fx.rng.r(0.3, 1) * (sim.halfWidth + 0.5)
                fx.add(Particle(p: W(sim.squadX + cos(a) * rr, 0.5, sim.squadZ + sin(a) * rr), v: V3(0, fx.rng.r(2, 5), -sim.speed * sim.pace),
                                life: 0.8, max: 0.8, s0: 0.3, s1: 0.05, c: col * 5, a: 1, shape: .glow, drag: 1))
            }
        case .stomp:
            fx.ring(g, V3(3, 1.8, 0.8), 1, 8, 0.45, w: 0.12)
            fx.smoke(g + V3(0, 0.4, 0), 8, c: V3(0.6, 0.52, 0.45), size: 1.3, life: 0.9, a: 0.5, spread: 6, rise: 0.8)
            fx.decal(g, r: 3, crack: true)
            fx.shake = min(1, fx.shake + 0.45)
            stompT = 1
        case .flood:
            var zz = z - 4
            let bz = sim.boss?.z ?? z + 15
            while zz < bz {
                fx.smoke(W(x + fx.rng.r(-2, 2), 0.6, zz), 1, c: V3(0.6, 0.8, 1.0), size: 1.6, life: 1.1, a: 0.5, spread: 3, rise: 2)
                fx.sparks(W(x + fx.rng.r(-2, 2), 0.3, zz), 5, V3(1, 2.2, 4), speed: 10, dir: V3(0, 1.2, 0), life: 0.6)
                zz += 3
            }
            fx.shake = 0.8
        case .hijack:
            fx.glow(p + V3(0, 0.6, 0), SceneRenderer.hack * 2.5, 3.5, 0.4)
            fx.sparks(p, 20, SceneRenderer.hack * 5, speed: 10, life: 0.5)
            if let b = sim.boss { for k in 0..<3 { fx.bolt(W(b.x, 6 - Float(k), b.z - 1.5), p + V3(Float(k - 1), 0.8, 0), SceneRenderer.hack * 3, w: 0.8, life: 0.4) } }
            fx.callout("HIJACKED!", .banner, SceneRenderer.hack * 1.2 + 0.15, h: 0.12, life: 1.2)
        case .spikes:
            fx.sparks(g + V3(0, 0.4, 0), 20, V3(4, 1.5, 0.5), speed: 9, life: 0.4)
            fx.shake = 0.5; hurt = 0.7
        case .ram:
            fx.shake = 0.6
            fx.callout("RAMMED!", .banner, SceneRenderer.gold * 1.6, h: 0.11, life: 1)
        case .airstrike:
            for k in 0..<4 { fx.explosion(W(x + fx.rng.r(-1.5, 1.5), 0, z - 4 + Float(k) * 3), r: 3, big: k % 2 == 0) }
            fx.callout("AIRSTRIKE!", .banner, SceneRenderer.gold * 1.6, h: 0.13, life: 1.3)
            fx.shake = 0.9
        case .revive:
            fx.ring(sq, SceneRenderer.gold * 3, 1, 14, 0.9, w: 0.15)
            fx.glow(sq + V3(0, 1.5, 0), SceneRenderer.gold * 2.5, 5, 0.6)
            flashAmt = 0.3; slowmo = 0.6
        case .twinDown:
            fx.explosion(W(x, 1, z), r: 4, big: true)
            fx.ring(g, V3(4, 2, 1), 1, 9, 0.6)
            fx.callout("ONE DOWN! FINISH THE OTHER", .banner, SceneRenderer.gold * 1.6, h: 0.09, life: 2)
            slowmo = 0.4; fx.shake = 0.9
        case .twinUp:
            fx.ring(g, SceneRenderer.red * 3, 1, 8, 0.7)
            fx.glow(W(x, 3, z), SceneRenderer.red * 2.5, 4, 0.5)
            fx.callout("REVIVED!", .banner, SceneRenderer.red * 1.3 + 0.05, h: 0.13, life: 1.4)
            roarT = 1
        case .backfire:
            if let b = sim.boss {
                for k in 0..<4 { fx.bolt(p + V3(Float(k) - 1.5, 0.5, 0), W(b.x, 4, b.z - 1.5), SceneRenderer.hack * 3, w: 0.9, life: 0.45) }
                fx.explosion(W(b.x, 3, b.z - 2), r: 3.5, big: true)
            }
            fx.callout("BACKFIRE!", .banner, SceneRenderer.gold * 1.6, h: 0.14, life: 1.4)
        case .amp:
            fx.sparks(p, 4, SceneRenderer.amp * 4, speed: 6, dir: V3(0, 0.3, -1), life: 0.25)
        case .elite:
            fx.ring(g, V3(3, 2.5, 0.8), 0.5, 9, 0.6, w: 0.1)
            fx.glow(p, V3(3, 2.5, 0.8), 2.5, 0.3)
            if !fx.texts.contains(where: { $0.slot == .banner }) { fx.callout("STUNNED!", .banner, V3(1.6, 1.4, 0.4), h: 0.1, life: 1) }
        case .reinforce:
            fx.ring(g, SceneRenderer.lime * 3, 0.5, 5, 0.8)
            fx.callout("REINFORCEMENTS AHEAD", .banner, SceneRenderer.lime * 1.6, h: 0.09, life: 1.6)
        default:
            masteryFX(c, x, z)
        }
    }

    func protoFX(_ w: Int) {
        refreshTracers()
        let d = sim.content.weapons[w]
        let c = protoColor(d) ?? SceneRenderer.gold * 3
        let p = W(sim.squadX, 0.1, sim.squadZ)
        fx.callout(d.name.uppercased(), .banner, normalize(c) * 2.2, h: 0.14, life: 2)
        fx.ring(p, c, 0.5, sim.halfWidth + 6, 0.8, w: 0.2)
        fx.ring(p, c, 0.5, sim.halfWidth + 3, 0.5, w: 0.2)
        fx.glow(p + V3(0, 1.5, 0), c * 0.7, 4, 0.5)
        fx.sparks(p + V3(0, 1.5, 0), 40, c * 1.5, speed: 12, life: 0.7)
        slowmo = max(slowmo, 0.4); flashAmt = 0.15
    }

    // MARK: Desert

    func drawDesert() {
        let s = scenery, z0 = sim.squadZ
        let seed = sim.stageIndex * 1000
        let terrain = sim.stage.terrain ?? ""
        let walls: Float = ["open": 0, "canyon": 2, "stop": 0.25, "junk": 0.25][terrain] ?? 0.5
        let junk: Float = terrain == "junk" ? 0.55 : 0.1
        let stops: Float = terrain == "stop" ? 0.5 : 0.14

        let seg = Int(floor((z0 - 40) / 20))
        for i in seg..<(seg + 20) { s.road.batch.append(Instance(W(0, 0, Float(i) * 20))) }

        // A rock arch spans the road every 240 m. Canyon walls run between arches and slope away at open ends.
        let run: Float = 240, lead: Float = 160
        let arches = terrain != "open"
        func walled(_ j: Int, _ k: Int) -> Bool { hash1(seed + j * 2 + k + 7000) < walls }
        let first = Int(floor((z0 - 60 - lead) / run))
        if arches {
            for j in first..<(first + 4) {
                let start = Float(j) * run + lead
                s.arch.batch.append(Instance(W(0, 0, start), yaw: hash1(seed + j) < 0.5 ? 0 : .pi))
                for k in 0..<2 where walled(j, k) {
                    for n in 0..<6 {
                        let z = start + Float(n) * 40 + 20
                        guard z > z0 - 50 && z < z0 + 520 else { continue }
                        var i = Instance(W(k == 0 ? 15 : -15, 0, z), yaw: k == 0 ? 0 : .pi)
                        let near: Float = k == 0 ? 1 : -1
                        if n == 0 && !walled(j - 1, k) { i.anim = V4(near, 0, 9, 0) }
                        else if n == 5 && !walled(j + 1, k) { i.anim = V4(-near, 0, 9, 0) }
                        s.walls[Int(hash1(seed + j * 12 + n * 2 + k) * 2.99)].batch.append(i)
                    }
                }
            }
        }

        // Roadside props stand on the flat strip beside the highway.
        func prop(_ m: Mesh, _ x: Float, _ z: Float, yaw: Float, s sc: Float = 1) {
            let grow = sat((230 - (z - z0)) / 40)
            guard grow > 0.01 else { return }
            m.batch.append(Instance(W(x, 0, z), yaw: yaw, s: sc * grow))
            if z - z0 < 70 {
                let long = m.size.z > m.size.x * 1.5, wide = max(m.size.x, m.size.z) * 0.6 * sc
                let rx = long ? m.size.x * 0.75 * sc : wide, rz = long ? m.size.z * 0.65 * sc : wide
                r.frame.decals.append(Frame.ground(W(x, 0.06, z), rx, rz, V3(0, 0, 0), 0.4, .blob))
            }
        }
        for i in seg..<(seg + 14) {
            let z = Float(i) * 20
            for k in 0..<4 {
                let side: Float = k % 2 == 0 ? -1 : 1
                let h = hash1(seed + i * 4 + k + 5000), h2 = hash1(seed + i * 9 + k + 77), h3 = hash1(i * 5 + k + 300)
                let pz = z + Float(k / 2) * 10 + 3 + h3 * 4
                let rel = pz - lead, j = Int(floor(rel / run))
                if arches && min(rel - Float(j) * run, Float(j + 1) * run - rel) < 14 { continue }
                let narrow = arches && walled(j, side > 0 ? 0 : 1)
                let flip: Float = h3 > 0.5 ? .pi : 0
                if h < junk {
                    let bus = h2 < 0.3
                    let m = bus ? s.bus : s.car
                    prop(m, side * (bus ? 9.2 : 9 + h3 * 1.5), pz, yaw: flip + (hash1(i * 3 + k) - 0.5) * (bus ? 0.4 : 0.8))
                } else if h < junk + stops {
                    if h2 < 0.4 {
                        prop(s.sign, side * 8.2, pz, yaw: -side * 0.5)
                    } else {
                        let sc = 1 + h3 * 0.2
                        prop(s.pump, side * 8.2, pz - 1.5, yaw: -side * 0.4, s: sc)
                        prop(s.pump, side * 8.2, pz + 1.5, yaw: -side * 0.4, s: sc)
                        if h2 > 0.75 && !narrow { prop(s.bus, side * 11.5, pz, yaw: flip + 0.15 * side) }
                    }
                } else if h < 0.8 {
                    let cactus = h2 < 0.5, v = hash1(i + k * 31)
                    let x = (cactus ? 7.8 : 8.5) + h3 * (narrow ? 2 : (cactus ? 3.2 : 2.5))
                    prop(cactus ? s.cactus : s.rocks, side * x, pz, yaw: h2 * 12, s: cactus ? 0.8 + v * 0.4 : 0.7 + v * 0.6)
                }
            }
        }

        // Mesas and ridges drift slowly with parallax so they stay on the horizon.
        let anchor = z0 * 0.85
        let spots: [V2] = [V2(-150, 480), V2(150, 520), V2(-55, 700), V2(70, 780), V2(-260, 600), V2(250, 640), V2(-200, 380), V2(210, 400)]
        for (i, q) in spots.enumerated() {
            let h = hash1(seed + i + 500), h2 = hash1(seed + i + 900)
            let m = (i + sim.stageIndex) % 4
            let x = q.x + (h - 0.5) * 40, z = anchor + q.y + (h2 - 0.5) * 60
            let yaw = m == 2 ? (h < 0.5 ? 0 : .pi) + (h2 - 0.5) * 0.5 : h2 * 6.28
            s.mesas[m].batch.append(Instance(W(x, 0, z), yaw: yaw, s: 0.8 + hash1(i + 40) * 0.5))
        }
        for i in 0..<6 {
            let side: Float = i % 2 == 0 ? -1 : 1
            s.hills[(i / 2) % 2].batch.append(Instance(W(side * (250 + Float(i / 2) * 120), 0, anchor + 620 + Float(i) * 40), yaw: Float(i), scale: V3(1.4, 1.6 + Float(i % 3) * 0.5, 1.4)))
        }
        for i in 0..<4 {
            let side: Float = i % 2 == 0 ? -1 : 1
            s.hills[i % 2].batch.append(Instance(W(side * 330, 0, anchor + Float(i / 2) * 350 - 100), yaw: .pi / 2, scale: V3(1.2, 1.3, 1.2)))
        }
        // Blowing dust.
        if fx.rng.f() < 0.08 {
            let l = fx.rng.r(2, 3.5)
            fx.add(Particle(p: W(-9, fx.rng.r(0.3, 1.2), z0 + fx.rng.r(5, 45)), v: V3(fx.rng.r(4, 7), 0.2, 0), life: l, max: l, s0: 1.2, s1: 3,
                            c: V3(0.7, 0.6, 0.48), a: 0.1, shape: .smoke, rot: fx.rng.r(0, 6), spin: 0.3, seed: fx.rng.f(), additive: false))
        }
    }

    // MARK: Enemies

    func drawSpecial(_ e: Enemy, _ def: EnemyDef, _ look: UnitLook, _ i: inout Instance, x: Float, z: Float, yaw: Float, sc: Float, d: Float) {
        let f = r.frame
        let c = foeColor(def.behavior)
        let h = look.mesh.size.y * sc
        let fwd = V3(-sin(yaw), 0, -cos(yaw))
        let base = W(x, 0, z)
        if d < 50 {
            f.decals.append(Frame.ground(base + V3(0, 0.05, 0), def.radius + 0.7, def.radius + 0.7, c * 1.6, 0.8, .marker, uv: V4(0.16, 0.35, 0, 0)))
        }
        i.ext.x = 0.7
        switch def.behavior {
        case .riot:
            if e.shield <= 0 { i.ext.y = 128 }   // bone 7 carries the shield
        case .spitter:
            if d < 45 { f.add.append(Frame.bill(base + (V3(0, 0.95, 0) + fwd * 0.5) * sc, 0.7, c * 1.5, 0.4, .glow)) }
        case .saboteur:
            if e.mode == 2 {
                let tip = base + (V3(cos(yaw), 0, -sin(yaw)) * 0.26 + V3(0, 0.64, 0) + fwd * 0.69) * sc
                var b = Frame.axial(tip + V3(0, 0.5, 0.3), V3(0, 0.5, 0.3), 0.6, c * 3, 1, .bolt)
                b.uv.x = floor(time * 20) + Float(e.id)
                f.add.append(b)
                if fx.rng.f() < 0.3 { fx.sparks(tip, 1, V3(5, 3, 0.8), speed: 6, life: 0.3) }
            }
        case .charger:
            if e.mode == 1 {
                i.r0.w += sin(time * 70) * 0.08
                i.anim.x = time * 20; i.anim.y = 0.6
                i.tint = V4(V3(i.tint.x, i.tint.y, i.tint.z) * V3(1.5, 0.8, 0.7), 0.1 + 0.1 * sin(time * 25))
            } else if e.mode == 2 {
                i.anim = V4(time * 26, 1.1, look.rig, -0.6)
                f.add.append(Frame.axial(base + V3(0, h * 0.5, -3), V3(0, 0, 3), 0.9, c * 2, 0.7))
                if fx.rng.f() < 0.6 { fx.smoke(base + V3(0, 0.3, -0.5), 1, c: V3(0.6, 0.5, 0.4), size: 0.7, life: 0.5, a: 0.4, spread: 1, rise: 0.6) }
            }
        case .screamer:
            if e.active && e.stun <= 0 && d < 40 {
                let t = (time * 0.8 + e.phase).truncatingRemainder(dividingBy: 1)
                f.add.append(Frame.bill(base + (V3(0, 1.44, 0) + fwd * 0.4) * sc, 0.7, c * 1.6, 0.5, .glow))
                f.decals.append(Frame.ground(base + V3(0, 0.06, 0), 6, 8, c * 1.2, 0.35, .marker, uv: V4(0.04, 0.15, 16, 0)))
                f.decals.append(Frame.ground(base + V3(0, 0.07, 0), 1 + t * 5, 1 + t * 7, c * 1.5, (1 - t) * 0.6, .ring, uv: V4(0.1, 0, 0, 0)))
            }
        default:
            drawNewFoe(e, def, look, &i, base: base, fwd: fwd, sc: sc, d: d)
        }
    }

    /// The overlay shares the host's transform and animation so it moves with the body.
    func drawMutation(_ m: Mutation, _ i: inout Instance, host: Mesh, x: Float, z: Float, d: Float) {
        let mesh: Mesh, c: V3
        switch m {
        case .armor: (mesh, c) = (scenery.armor, SceneRenderer.gold)
        case .split: (mesh, c) = (scenery.split, SceneRenderer.spore)
        case .regen: (mesh, c) = (art.regen, SceneRenderer.mend)
        case .volatile: (mesh, c) = (art.volatile, SceneRenderer.ember)
        }
        var k = i
        k.tint = V4(1, 1, 1, i.tint.w); k.ext.x = 0.8; k.ext.y = 0
        // The overlays fit a shambler. Other hosts carry them at their own hip.
        let dy = host.pivots[0].y - mesh.pivots[0].y
        if abs(dy) > 0.01 {
            k.r1.w += dy * k.r1.y
            let wide = max(1, min(1.6, host.size.x / 0.8))
            k.r0.x *= wide; k.r2.x *= wide
        }
        mesh.batch.append(k)
        i.ext.x = 1.2
        if d < 50 {
            r.frame.decals.append(Frame.ground(W(x, 0.05, z), 1.3, 1.3, c * 1.6, 0.9, .marker, uv: V4(0.14, 0.4, 8, 0)))
        }
    }

    // MARK: Road furniture

    func drawObstacles() {
        let f = r.frame
        for o in sim.obstacles {
            let d = o.z - sim.squadZ
            if d - o.halfLength > 80 { continue }
            let grow = max(0.01, sat((80 - (d - o.halfLength)) / 12))
            switch o.kind {
            case .wreck:
                // A row of wrecks fills the divider, hazard markings toward the squad.
                let len = o.halfLength * 2
                let m = len >= 7.5 ? scenery.truck : scenery.car
                let n = max(1, Int((len / (m.size.z + 0.5)).rounded()))
                let each = len / Float(n)
                let sw = o.halfWidth * 2 / m.size.x
                for k in 0..<n {
                    let h = hash1(o.id * 13 + k)
                    let z = o.z - o.halfLength + each * (Float(k) + 0.5)
                    let i = Instance(W(o.x, 0, z), yaw: (h - 0.5) * 0.06, scale: V3(sw, sw * grow, min(1.25, (each - 0.3) / m.size.z)))
                    m.batch.append(i.tinted(V3(0.9 + h * 0.2, 0.9 + hash1(k + o.id) * 0.15, 0.9 + hash1(k * 3 + o.id) * 0.15)))
                }
                f.decals.append(Frame.ground(W(o.x, 0.03, o.z), o.halfWidth + 0.8, o.halfLength + 1, V3(0, 0, 0), 0.5 * grow, .blob))
                if d < 60 && fx.rng.f() < 0.12 {
                    fx.smoke(W(o.x, m.size.y * sw, o.z - o.halfLength + 1.5), 1, c: V3(0.15, 0.14, 0.14), size: 0.6, life: 1.6, a: 0.35, spread: 0.5, rise: 2)
                }
                f.alpha.append(Frame.bill(W(o.x + 0.3, m.size.y * sw * grow + 0.3, o.z - o.halfLength + 1.5), 0.5, V3(1, 1, 1), 0.8 * grow, .fire, aspect: 1.3, uv: V4(Float(o.id % 10) * 0.1, 0.3 + 0.1 * sin(time * 8), 0, 0)))
            case .spikes:
                let m = scenery.spikes
                let cols = max(1, Int((o.halfWidth * 2 / m.size.x).rounded())), rows = max(1, Int((o.halfLength * 2 / (m.size.z + 0.2)).rounded()))
                let cw = o.halfWidth * 2 / Float(cols), rl = o.halfLength * 2 / Float(rows)
                for c in 0..<cols {
                    for q in 0..<rows {
                        m.batch.append(Instance(W(o.x - o.halfWidth + cw * (Float(c) + 0.5), 0, o.z - o.halfLength + rl * (Float(q) + 0.5)),
                                                scale: V3(cw / m.size.x, (o.hit ? 0.35 : 1) * grow, min(1.3, rl / m.size.z))))
                    }
                }
                if !o.hit {
                    f.decals.append(Frame.ground(W(o.x, 0.06, o.z - 0.5), o.halfWidth + 0.15, o.halfLength + 0.7, SceneRenderer.red * 1.3, 0.4 * grow, .hazard, uv: V4(1, (o.halfLength + 0.7) / o.halfWidth, 0, 0)))
                }
            default:
                drawRoadHazard(o, d: d, grow: grow)
            }
        }
        for a in sim.amps {
            let d = a.z - sim.squadZ
            if d > 80 { continue }
            let c = SceneRenderer.amp, hw = a.width / 2
            let hit = sat(1 - Float(sim.tick - a.lastHit) / 6)
            let grow = max(0.01, sat((66 - d) / 10))   // some appear 14 m nearer than the spawn line
            let fade = sat((d - sim.halfDepth) / 3) * grow
            for s: Float in [-1, 1] {
                var i = Instance(W(a.x + s * hw, 0, a.z), scale: V3(0.8, 0.7 * grow, 0.8))
                i.tint = V4(c, 0)
                post.batch.append(i)
            }
            f.alpha.append(Frame.card(W(a.x, 1.2 * grow, a.z), hw, 1.1 * grow, c * 1.2, 0.6 * fade, .gate, uv: V4(hw / 1.1, 0, 1, hit * 0.3)))
            f.add.append(Frame.card(W(a.x, 2.3 * grow, a.z), hw, 0.06, c * 3, fade, .rect, uv: V4(1, 0, 0, 0)))
            f.decals.append(Frame.ground(W(a.x, 0.05, a.z + 4), hw, 4, c * 1.3, 0.45 * fade, .lane, uv: V4(4 / hw, 0, 0, 0)))
            if !menuMode && d < 50 {
                let al = sat((50 - d) / 12) * fade
                r.font.draw("+\(Int(((a.mult - 1) * 100).rounded()))%", at: W(a.x, 1.45, a.z - 0.1), h: 1.2, color: c * 0.5 + 0.5, alpha: al, into: &f.text)
                r.font.draw("DAMAGE", at: W(a.x, 0.6, a.z - 0.1), h: 0.6, color: V3(1, 1, 1), alpha: al, into: &f.text)
            }
        }
        for (k, zn) in sim.zones.enumerated() {
            let a = sat(Float(zn.until - sim.tick) / 20)
            f.decals.append(Frame.ground(W(zn.x, 0.06, zn.z), zn.r * 1.2, zn.r * 1.2, V3(2.2, 0.7, 0.1), 0.7 * a, .glow))
            for j in 0..<3 {
                let ang = Float(j) * 2.1 + Float(k)
                f.alpha.append(Frame.bill(W(zn.x + cos(ang) * zn.r * 0.5, 0.6, zn.z + sin(ang) * zn.r * 0.5), 0.8, V3(1, 1, 1), 0.75 * a, .fire, aspect: 1.3,
                                          uv: V4(Float(j) * 0.3 + Float(k) * 0.07, 0.3 + 0.12 * sin(time * 9 + ang), 0, 0)))
            }
        }
    }

    func drawBarricade(_ b: Barrel, x: Float, hit: Float, appear: Float) -> Float {
        let m = scenery.barricade
        let dmg = 1 - b.hp / b.maxHP
        let s = b.radius * 2 / m.size.x * appear
        let sy = s * (1 - dmg * 0.3)
        var i = Instance(W(x, 0, b.z), scale: V3(s, sy, s))
        i.tint.w = hit * 0.22
        m.batch.append(i)
        return m.size.y * sy
    }

    // MARK: Hazards

    func drawTacticHazard(_ h: Hazard) {
        let f = r.frame
        let t = sat(Float(sim.tick - h.start) / Float(max(1, h.hitAt - h.start)))
        switch h.kind {
        case .spit:
            let z = h.z ?? sim.squadZ, len: Float = 6
            let c = W(h.x, 0.06, z)
            if h.done {
                let k = sat(Float(sim.tick - h.hitAt) / 30)
                f.decals.append(Frame.ground(c, h.halfWidth, len, SceneRenderer.acid, (1 - k) * 0.8, .pool, uv: V4(len / h.halfWidth, 0.5, Float(h.id % 50), 0)))
                return
            }
            f.decals.append(Frame.ground(c, h.halfWidth, len, V3(1.3, 1.1, 0.1), 1, .hazard, uv: V4(t, len / h.halfWidth, 0, 0)))
            let a = W(h.fromX, 1.55, h.fromZ - 0.5), b = W(h.x, 0.3, z)
            var p = a + (b - a) * t
            p.y += sin(t * .pi) * 6
            f.alpha.append(Frame.bill(p, 0.6, SceneRenderer.acid * 0.5, 1, .blob))
            f.add.append(Frame.bill(p, 1.3, SceneRenderer.acid * 2, 0.9, .glow))
            if fx.rng.f() < 0.6 { fx.add(Particle(p: p, v: fx.rng.dir(), life: 0.35, max: 0.35, s0: 0.35, s1: 0.05, c: SceneRenderer.acid * 3, a: 1, shape: .glow)) }
            if !menuMode { r.font.draw("!", at: W(h.x, 1.0, z + 4), h: 2.4 + sin(time * 18) * 0.3, color: V3(0.9, 1, 0.3), into: &f.text) }
        case .charge:
            guard !h.done else { return }
            let far = sim.enemies.first { $0.id == h.owner }?.z ?? sim.squadZ + 15
            let near = sim.squadZ - 4
            let len = max(1, (far - near) / 2)
            f.decals.append(Frame.ground(W(h.x, 0.06, near + len), h.halfWidth, len, SceneRenderer.red * 1.6, 1, .hazard, uv: V4(t, len / h.halfWidth, 0, 0)))
        case .flood:
            let far = max(sim.boss?.z ?? sim.squadZ + 15, sim.squadZ + 10)
            let len = (far - sim.squadZ) / 2 + 4
            let c = W(h.x, 0.06, sim.squadZ + len - 5)
            let uv = V4(len / h.halfWidth, 2.5, 3, 0)
            if !h.done {
                f.decals.append(Frame.ground(c, h.halfWidth, len, SceneRenderer.red * 1.6, 1, .hazard, uv: V4(t, len / h.halfWidth, 0, 0)))
                // Water creeps down the lane as the warning runs out.
                let l2 = max(0.5, len * t)
                f.decals.append(Frame.ground(W(h.x, 0.08, sim.squadZ + len * 2 - 5 - l2), h.halfWidth, l2, SceneRenderer.water, 0.6, .pool, uv: V4(l2 / h.halfWidth, 3, 3, 0)))
            } else {
                let a: Float = h.linger > 0 ? 0.4 + 0.6 * sat(Float(h.linger) / 20) : 0.4 * (1 - sat(Float(sim.tick - h.hitAt) / 30))
                f.decals.append(Frame.ground(c, h.halfWidth + 0.2, len, SceneRenderer.water * 1.2, a, .pool, uv: uv))
                if h.linger > 0 && fx.rng.f() < 0.5 {
                    fx.sparks(W(h.x + fx.rng.r(-1, 1) * h.halfWidth, 0.2, sim.squadZ + fx.rng.r(-3, 12)), 2, V3(0.8, 1.8, 3), speed: 5, dir: V3(0, 1.2, 0.5), life: 0.4)
                }
            }
        case .leap, .fire: drawNewHazard(h, t: t)
        case .slam, .rush: break
        }
    }

    // MARK: Twin bosses

    func drawTwins(_ b: Boss, _ def: BossDef) {
        let f = r.frame
        let look = bossLook[b.def]
        let sc = look.scale
        let height = (def.height ?? look.mesh.size.y * sc) + 0.8
        let rush = b.current?.kind == .rush && b.rushFrom > 0
        if rush && b.mode == .windup {
            let hx = sim.hazards.last { $0.kind == .rush }?.x ?? b.x
            twinRusher = b.twins.indices.filter { !b.twins[$0].down }.min { abs(b.twins[$0].x - hx) < abs(b.twins[$1].x - hx) } ?? -1
        }
        let rusher = twinRusher
        for (k, t) in b.twins.enumerated() {
            let dead = b.mode == .dead
            let down = t.down || dead
            twinFall[k] = down ? min(1, twinFall[k] + 1 / 40) : max(0, twinFall[k] - 1 / 30)
            var x = t.x, z = b.z
            if rush {
                if k == rusher { x = mixf(t.x, b.x, sat((b.rushFrom - b.z) / 3)) } else { z = max(b.z, b.rushFrom) }
            } else if b.mode == .dead && k != rusher && b.rushFrom > b.z { z = b.rushFrom }
            let fall = twinFall[k]
            let tint = k == 0 ? V3(1, 1, 1) : V3(0.85, 0.95, 1.2)
            var i: Instance
            if fall > 0 {
                let sinkAt: Float = sim.exiting ? 1.6 : 3
                let sink = dead ? -max(0, bossDead - sinkAt) * (sim.exiting ? 3 : 2) : 0
                let q = simd_quatf(angle: .pi, axis: V3(0, 1, 0)) * simd_quatf(angle: fall * fall * 1.45, axis: V3(1, 0, 0))
                i = Instance(W(x, sink + fall * 0.5, z), rot: q, scale: V3(sc, sc, sc))
                i.anim = V4(time * 4, 1, 5, 0.6)
                i.tint = V4(tint * 0.7, 0)
            } else {
                i = Instance(W(x, 0, z), yaw: .pi, s: sc)
                let acting = !rush || k == rusher
                let walking: Float = rush && k == rusher ? 1.6 : ((b.mode == .idle || b.mode == .recover) ? 1 : 0.3)
                i.anim = V4(bossWalk * (rush && k == rusher ? 3 : 1.4) + Float(k) * 2, walking, look.rig, acting ? bossPose.x : 0)
                let hit = sat(1 - Float(sim.tick - t.lastHit) / 4)
                let rage: Float = b.phase >= 2 ? 1 : 0
                var c = tint * V3(1.15 + rage * 0.2, 1.15 - rage * 0.2, 1.15 - rage * 0.2)
                if b.exposed { c *= 1 + 0.15 * sin(time * 10) }
                i.tint = V4(c, hit * 0.08)
                i.ext = V4(0.8, 0, acting ? bossPose.y : 0, acting ? bossPose.z : 0)
            }
            if dead && sim.exiting && bossDead > 4 { continue }
            shadow(x, z - 0.3, 2.6, 0.6)
            look.mesh.batch.append(i)
            guard !dead, !menuMode else { continue }
            if t.down {
                guard !b.exposed, t.reviveAt > 0 else { continue }
                let left = max(0, Float(t.reviveAt - sim.tick) * sim.dt)
                let p = W(x, 2.5, z)
                r.font.draw("\(Int(ceil(left)))", at: p + V3(0, 0.8, 0), h: 2.4, color: V3(1, 0.5, 0.3), into: &f.text)
                r.font.draw("REVIVES IN", at: p + V3(0, 2.5, 0), h: 0.9, color: V3(1, 1, 1), into: &f.text)
                bar(p - V3(0, 0.6, 0), w: 1.6, h: 0.18, frac: 1 - sat(left / (def.pair ?? 8)), c: SceneRenderer.amber * 1.4)
                if let o = b.twins.first(where: { !$0.down }) {
                    var s = Frame.axial(W((x + o.x) / 2, 2, z), V3((o.x - x) / 2, 1, 0), 0.8, SceneRenderer.red * 3, 0.8, .bolt)
                    s.uv.x = floor(time * 15)
                    f.add.append(s)
                }
            } else {
                let top = W(x, height, z)
                bar(top, w: 2.0, h: 0.26, frac: sat(t.hp / t.maxHP), c: (b.exposed ? SceneRenderer.gold : SceneRenderer.red) * 1.2)
                let l = hpText(t.hp)
                r.font.draw(l, at: top + V3(0, 1.0, 0), h: min(1.6, 3.6 / max(0.5, r.font.width(l, 1))), color: b.exposed ? SceneRenderer.gold * 1.5 : V3(1, 0.3, 0.22), into: &f.text)
            }
        }
    }

    // MARK: Gates

    func tacticGateColor(_ g: Gate) -> V3 {
        let base = g.isGood ? SceneRenderer.blue : SceneRenderer.red
        if g.hijackAt > 0 { return sin(time * 14) > 0 ? SceneRenderer.hack : base }
        if (g.hijacked && !g.isGood) || (g.drained && sim.enemies.contains { $0.target == g.id && $0.mode == 2 }) { return SceneRenderer.hack }
        return base
    }

    func drawGateMark(_ g: Gate) {
        guard g.hijackAt > 0 || g.hijacked || g.drained else { return }
        let f = r.frame
        let c = SceneRenderer.hack
        let top = W(g.x, 3.9, g.z)
        if g.hijackAt > 0 {
            if let b = sim.boss {
                let a = W(b.x + (b.hasArm ? sim.content.bosses[b.def].armOffset ?? 2 : 0), 4.5, b.z - 2), e = W(g.x, 3.1, g.z)
                var s = Frame.axial((a + e) / 2, (e - a) / 2, 0.9, c * 3, 1, .bolt)
                s.uv.x = floor(time * 20)
                f.add.append(s)
            }
            if !menuMode { r.font.draw("HACKING!", at: top, h: 1.0, color: c * 0.8 + 0.3, into: &f.text) }
        } else if g.hijacked && !g.isGood && !menuMode {
            r.font.draw("SHOOT OR SKIP", at: top, h: 0.85, color: c * 0.8 + 0.3, into: &f.text)
        } else if g.drained && !menuMode && g.z - sim.squadZ < 45 && sim.enemies.contains(where: { $0.target == g.id && $0.mode == 2 }) {
            r.font.draw("DRAINING!", at: top, h: 0.95, color: c * 0.8 + 0.3, into: &f.text)
        }
    }

    // MARK: Projectiles

    /// Draws the newer kinds of shots. Returns false for the ones the plain path handles.
    func drawTacticShot(_ p: Projectile, _ w: WeaponDef, _ tc: V3?, dense: Bool, clear: Float, y: Float) -> Bool {
        let f = r.frame
        let travelled = p.z - p.startZ
        let dir = normalize(V3(p.vx, 0, -p.vz))
        let pos = W(p.x, max(0.6, y), p.z)
        if !p.slug && drawNewShot(p, w, tc, pos: pos, dir: dir, dense: dense, clear: clear) { return true }
        if w.kind == .grenade {
            let t = sat(travelled / max(1, p.range))
            let hop = p.hops < (w.bounces ?? 0)
            let arc: Float = hop ? 1.2 : min(5, 1.5 + p.range * 0.2)
            let q = W(p.x, (hop ? 0.3 : 1.1 * (1 - t) + 0.2) + sin(t * .pi) * arc, p.z)
            let c = tc ?? V3(1.6, 2.6, 0.3)
            f.alpha.append(Frame.bill(q, 0.4, c * 0.15, 1, .blob))
            f.add.append(Frame.bill(q, 0.7, c, 0.9, .glow))
            if fx.rng.f() < 0.5 { fx.add(Particle(p: q, v: .zero, life: 0.25, max: 0.25, s0: 0.25, s1: 0.05, c: c, a: 0.8, shape: .glow)) }
            if !hop { f.decals.append(Frame.ground(W(p.x + p.vx / p.vz * (p.range - travelled), 0.06, p.startZ + p.range), 0.9, 0.9, c * 0.6, 0.4 * t, .marker, uv: V4(0.15, 0.2, 0, 0))) }
            return true
        }
        if w.kind == .arc {
            let len = min(3.5, travelled * 0.5 + 0.5)
            let c = tc ?? V3(0.7, 1.8, 3.6)
            var s = Frame.axial(pos - dir * len, dir * len, 0.7, c, clear, .bolt)
            s.uv.x = floor(time * 30) + p.startZ
            f.add.append(s)
            f.add.append(Frame.bill(pos, 0.6, c, clear, .glow))
            return true
        }
        if p.slug || (w.pierce ?? 0) > 0 {
            let rail = w.proto?.effect == .rail
            let len = min(rail ? 9 : 6, travelled * 0.5 + 0.5)
            let c = p.slug ? V3(4, 2.6, 0.8) : (tc ?? V3(3.2, 2.8, 2.0))
            f.add.append(Frame.axial(pos - dir * len, dir * len, rail ? 0.5 : 0.3, c, clear))
            f.add.append(Frame.axial(pos - dir * len * 0.6, dir * len * 0.6, 0.12, V3(4, 4, 4), clear))
            f.add.append(Frame.bill(pos, rail ? 1.0 : 0.6, c, clear, .glow))
            if rail && fx.rng.f() < 0.7 { fx.add(Particle(p: pos, v: .zero, life: 0.3, max: 0.3, s0: 0.3, s1: 1.0, c: c, a: 0.8, shape: .ring, param: 0.15)) }
            return true
        }
        if w.pellets != nil {
            let len = min(0.8, travelled * 0.5 + 0.2)
            let a = clear * (1 - 0.6 * sat(travelled / max(1, w.range)))
            f.add.append(Frame.axial(pos - dir * len, dir * len, dense ? 0.12 : 0.17, tc ?? V3(3.2, 1.1, 0.2), a))
            return true
        }
        return false
    }
}
