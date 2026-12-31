import simd
import Foundation

extension Look {
    /// Lighting for the later regions. `photo` names a sky of the second texture pack and `alt` stands in without it.
    static let regions: [String: [Look]] = [
        "frost": [
            // Clear alpine morning
            Look(sunDir: normalize(V3(-0.5, 0.75, 0.45)), sun: V3(2.6, 2.5, 2.4), sky: V3(0.48, 0.6, 0.82), ground: V3(0.3, 0.33, 0.38),
                 fog: V3(0.3, 0.42, 0.6), fogDensity: 0.0018, exposure: 0.85, photo: 5, chroma: 0.5, contrast: 0.8, gain: V3(1, 1.05, 1.12), alt: 0),
            // Overcast snowfall
            Look(sunDir: normalize(V3(0.4, 0.85, 0.4)), sun: V3(1.9, 2.0, 2.2), sky: V3(0.6, 0.66, 0.78), ground: V3(0.32, 0.34, 0.38),
                 fog: V3(0.34, 0.39, 0.47), fogDensity: 0.0028, exposure: 0.92, photo: 6, chroma: 0.2, contrast: 0.6, gain: V3(0.98, 1.02, 1.08), alt: 2),
            // Aurora over the hardest routes
            Look(sunDir: normalize(V3(0.55, 0.7, 0.45)), sun: V3(1.9, 2.1, 2.6), sky: V3(0.42, 0.56, 0.74), ground: V3(0.26, 0.3, 0.36),
                 fog: V3(0.16, 0.3, 0.36), fogDensity: 0.003, exposure: 1.0, photo: 7, chroma: 0.25, contrast: 0.9, gain: V3(0.8, 1.15, 1.2), alt: 2),
        ],
        "city": [
            // Moonlit night
            Look(sunDir: normalize(V3(-0.45, 0.8, 0.4)), sun: V3(1.5, 1.7, 2.4), sky: V3(0.28, 0.36, 0.66), ground: V3(0.2, 0.2, 0.26),
                 fog: V3(0.07, 0.09, 0.2), fogDensity: 0.0022, exposure: 1.35, photo: 7, chroma: 0.3, contrast: 0.8, gain: V3(0.85, 0.95, 1.2), alt: 2),
            // Night with city glow
            Look(sunDir: normalize(V3(0.5, 0.75, 0.45)), sun: V3(1.7, 1.45, 1.6), sky: V3(0.44, 0.42, 0.64), ground: V3(0.24, 0.2, 0.22),
                 fog: V3(0.17, 0.12, 0.16), fogDensity: 0.003, exposure: 1.35, photo: 8, chroma: 0.3, contrast: 0.8, gain: V3(1.1, 0.95, 1.0), alt: 1),
            // Emergency red
            Look(sunDir: normalize(V3(0.5, 0.75, 0.45)), sun: V3(1.9, 1.4, 1.4), sky: V3(0.46, 0.4, 0.58), ground: V3(0.24, 0.19, 0.2),
                 fog: V3(0.2, 0.08, 0.09), fogDensity: 0.0032, exposure: 1.35, photo: 8, chroma: 0.25, contrast: 0.9, gain: V3(1.25, 0.85, 0.85), alt: 2),
        ],
        "dam": [
            // Smoky industrial dusk
            Look(sunDir: normalize(V3(0.6, 0.7, 0.42)), sun: V3(2.9, 2.2, 1.6), sky: V3(0.52, 0.54, 0.68), ground: V3(0.32, 0.27, 0.23),
                 fog: V3(0.34, 0.23, 0.18), fogDensity: 0.002, exposure: 1.0, photo: 9, chroma: 0.4, contrast: 0.85, gain: V3(1.15, 1.0, 0.88), alt: 1),
            // Ash-grey day
            Look(sunDir: normalize(V3(-0.4, 0.85, 0.4)), sun: V3(2.5, 2.4, 2.3), sky: V3(0.46, 0.49, 0.58), ground: V3(0.3, 0.29, 0.28),
                 fog: V3(0.28, 0.29, 0.32), fogDensity: 0.0022, exposure: 1.0, photo: 10, chroma: 0.2, contrast: 0.7, gain: V3(1.02, 1.0, 0.98), alt: 2),
            // Firestorm over the hardest routes
            Look(sunDir: normalize(V3(0.55, 0.7, 0.45)), sun: V3(2.8, 1.95, 1.5), sky: V3(0.54, 0.48, 0.6), ground: V3(0.34, 0.24, 0.2),
                 fog: V3(0.36, 0.16, 0.1), fogDensity: 0.0024, exposure: 1.05, photo: 9, chroma: 0.25, contrast: 1.0, gain: V3(1.3, 0.85, 0.7), alt: 1),
        ],
    ]
}

/// Scenery of one of the later regions, which all share a layout.
struct RegionScenery {
    let road, landmark: Mesh
    let sides, far, hills, props: [Mesh]

    init(_ r: Renderer, _ id: String) {
        road = r.mesh(id + "_road"); landmark = r.mesh(id + "_landmark")
        sides = (0..<3).map { r.mesh("\(id)_side\($0)") }
        far = (0..<4).map { r.mesh("\(id)_far\($0)") }
        hills = (0..<2).map { r.mesh("\(id)_hill\($0)") }
        props = (0..<5).map { r.mesh("\(id)_prop\($0)") }
        for m in sides + far + hills + [landmark] { m.castsShadow = false }
    }
}

/// Models of the later regions, hazards and enemies.
struct MasteryArt {
    static let ids = ["harbor", "desert", "frost", "city", "dam"]
    let regions: [RegionScenery]
    let roller, snowball, flare, door, frame, vent, mine, pod, disc, mystery, contraband, regen, volatile: Mesh

    init(_ r: Renderer) {
        regions = MasteryArt.ids.dropFirst(2).map { RegionScenery(r, $0) }
        roller = r.mesh("roller"); snowball = r.mesh("snowball"); flare = r.mesh("flare")
        door = r.mesh("blastdoor"); frame = r.mesh("doorframe"); vent = r.mesh("vent"); mine = r.mesh("mine")
        pod = r.mesh("pod"); disc = r.mesh("disc_proj"); mystery = r.mesh("rw_mystery"); contraband = r.mesh("contraband")
        regen = r.mesh("mut_regen"); volatile = r.mesh("mut_volatile")
        disc.castsShadow = false
    }
}

extension SceneRenderer {
    static let mend = V3(0.3, 1.0, 0.45), brood = V3(0.8, 0.95, 0.2), earth = V3(0.95, 0.65, 0.35), leap = V3(0.75, 0.45, 1.0)
    static let gamble = V3(0.62, 0.35, 1.0), ember = V3(1.0, 0.42, 0.1), flareGlow = V3(1.0, 0.75, 0.45)

    // MARK: Regions

    func drawRegion() {
        let s = art.regions[region - 2], z0 = sim.squadZ
        let seed = sim.stageIndex * 1000
        let f = r.frame
        let seg = Int(floor((z0 - 40) / 20))
        for i in seg..<(seg + 24) {
            let z = Float(i) * 20
            s.road.batch.append(Instance(W(0, 0, z)))
            guard i < seg + 9 else { continue }
            for k in 0..<4 {
                let side: Float = k % 2 == 0 ? -1 : 1
                let h = hash1(seed + i * 4 + k + 1000), h2 = hash1(seed + i * 7 + k + 77)
                guard h < 0.55 else { continue }
                let n = Int(h2 * 4.999)
                // The walkway is 1.2 m wide and city lamp posts stand at z + 10.
                let p = W(side * 7.2, 0.3, z + (k < 2 ? 4.5 : 15.5))
                s.props[n].batch.append(Instance(p, yaw: side < 0 ? 0 : .pi))
                if region == 3 && n == 0 && z - z0 < 80 {
                    f.add.append(Frame.bill(p + V3(0, 1.5, 0), 1.6 + 0.15 * sin(time * 11 + h * 20), SceneRenderer.ember * 1.6, 0.6, .glow))
                    f.decals.append(Frame.ground(p + V3(-side * 1.5, -0.24, 0), 4, 4, SceneRenderer.ember * 1.2, 0.35, .glow))
                }
            }
        }
        let span = Int(floor(z0 / 240))
        for i in (span - 1)...(span + 2) { s.landmark.batch.append(Instance(W(0, 0, Float(i) * 240 + 160))) }
        let side0 = Int(floor((z0 - 60) / 40))
        for i in side0..<(side0 + 12) {
            let z = Float(i) * 40 + 20
            // The city's overhead interchange and the dam's crane need a gap in the frontage.
            let gap = region >= 3 && abs(z - (floor((z - 40) / 240) * 240 + 160)) < 21
            if gap { continue }
            s.sides[Int(hash1(seed + i * 2) * 2.999)].batch.append(Instance(W(16, 0, z)))
            if region != 4 { s.sides[Int(hash1(seed + i * 2 + 1) * 2.999)].batch.append(Instance(W(-16, 0, z), yaw: .pi)) }
        }

        // Landmarks and ridges drift slowly with parallax so they stay on the horizon.
        let anchor = z0 * 0.85
        switch region {
        case 2:
            let spots: [V2] = [V2(-150, 480), V2(150, 520), V2(-50, 700), V2(80, 780), V2(-260, 600), V2(250, 640), V2(-200, 380), V2(210, 400)]
            for (i, q) in spots.enumerated() {
                let h = hash1(seed + i + 500)
                s.far[(i + sim.stageIndex) % 4].batch.append(Instance(W(q.x + (h - 0.5) * 40, -20, anchor + q.y), yaw: h * 6.28, s: 1.1 + h * 0.6))
            }
        case 3:
            for i in 0..<30 {
                let h = hash1(seed + i + 500), h2 = hash1(seed + i + 900)
                let side: Float = i % 2 == 0 ? -1 : 1
                let sc = 0.9 + hash1(i + 40) * 0.8
                s.far[i % 4].batch.append(Instance(W(side * (45 + h * 260), -20, anchor + 400 + h2 * 220), yaw: h * 3, scale: V3(1.4, sc, 1.4)))
            }
        default:
            for i in 0..<12 {
                let h = hash1(seed + i + 500), h2 = hash1(seed + i + 900)
                let x = 30 + h * 300, z = anchor + 380 + h2 * 260
                s.far[i % 4].batch.append(Instance(W(x, -20, z), yaw: h * 6.28, s: 1.2 + h2 * 0.7))
                if i % 3 == 0 { f.add.append(Frame.bill(W(x, -5, z - 30), 40, SceneRenderer.ember * 0.8, 0.35, .glow)) }
            }
        }
        for i in 0..<6 {
            let side: Float = i % 2 == 0 ? -1 : 1
            let yaw: Float = region == 3 ? 0 : Float(i)
            s.hills[(i / 2) % 2].batch.append(Instance(W(side * (200 + Float(i / 2) * 160), -20, anchor + 640 + Float(i) * 40), yaw: yaw, scale: V3(1.4, 1.6 + Float(i % 3) * 0.5, 1.4)))
        }
        for i in 0..<4 {
            let side: Float = i % 2 == 0 ? -1 : 1
            let yaw: Float = region == 3 && side > 0 ? -.pi / 2 : .pi / 2
            s.hills[i % 2].batch.append(Instance(W(side * 330, -20, anchor + Float(i / 2) * 350 - 100), yaw: yaw, scale: V3(1.2, 1.3, 1.2)))
        }
        drawWeather(z0)
    }

    func drawWeather(_ z0: Float) {
        let carry = -sim.speed * sim.pace * 0.6
        switch region {
        case 2:
            let heavy = (sim.stage.look ?? 0) == 1
            for _ in 0..<(heavy ? 4 : 2) {
                let l = fx.rng.r(1.6, 2.6), s = fx.rng.r(0.07, 0.14)
                fx.add(Particle(p: W(fx.rng.r(-14, 14), fx.rng.r(4, 11), z0 + fx.rng.r(-4, 40)), v: V3(fx.rng.r(0.5, 2), -fx.rng.r(2.5, 4), carry),
                                life: l, max: l, s0: s, s1: s, c: V3(1.4, 1.5, 1.7), a: 0.9, shape: .glow))
            }
        case 3:
            for _ in 0..<3 {
                let l: Float = 0.5
                fx.add(Particle(p: W(fx.rng.r(-12, 12), fx.rng.r(6, 12), z0 + fx.rng.r(-4, 40)), v: V3(1.5, -22, carry),
                                life: l, max: l, s0: 0.025, s1: 0.025, c: V3(0.5, 0.6, 0.8), a: 0.5, shape: .tracer))
            }
        default:
            if fx.rng.f() < 0.6 {
                let l = fx.rng.r(1.5, 3)
                fx.add(Particle(p: W(fx.rng.r(-6, 16), fx.rng.r(0, 6), z0 + fx.rng.r(0, 40)), v: V3(-fx.rng.r(1, 3), fx.rng.r(0.5, 2), carry),
                                life: l, max: l, s0: 0.12, s1: 0.03, c: SceneRenderer.ember * 4, a: 0.9, shape: .glow))
            }
            if fx.rng.f() < 0.06 {
                let l: Float = 5
                fx.add(Particle(p: W(fx.rng.r(25, 45), -8, z0 + fx.rng.r(30, 120)), v: V3(-1.5, 4, 0), life: l, max: l, s0: 4, s1: 10,
                                c: V3(0.16, 0.14, 0.13), a: 0.35, shape: .smoke, rot: fx.rng.r(0, 6), spin: 0.2, seed: fx.rng.f(), additive: false))
            }
        }
    }

    // MARK: Effects

    func masteryFX(_ c: Cue, _ x: Float, _ z: Float) {
        let p = W(x, 1.1, z), g = W(x, 0.1, z)
        let sq = W(sim.squadX, 0.1, sim.squadZ)
        let dust = region == 2 ? V3(0.85, 0.9, 0.95) : V3(0.55, 0.47, 0.4)
        switch c {
        case .leap:
            fx.ring(g, SceneRenderer.leap * 3, 0.5, 3, 0.4)
            fx.smoke(g + V3(0, 0.3, 0), 3, c: dust, size: 0.9, life: 0.7, a: 0.45, spread: 2, rise: 0.8)
        case .burrow:
            fx.chunks(g + V3(0, 0.3, 0), 10, V3(0.2, 0.18, 0.16), speed: 8, scale: 1.6)
            fx.smoke(g + V3(0, 0.5, 0), 5, c: dust, size: 1.2, life: 0.9, a: 0.5, spread: 2.5, rise: 1)
            fx.decal(g, r: 1.8, crack: true)
        case .mend:
            fx.ring(g, SceneRenderer.mend * 3, 0.5, 6, 0.6, w: 0.1)
            fx.glow(p + V3(0, 0.8, 0), SceneRenderer.mend * 2.2, 1.6, 0.4)
            for _ in 0..<8 {
                fx.add(Particle(p: W(x + fx.rng.r(-3, 3), 0.5, z + fx.rng.r(-3, 3)), v: V3(0, 3, 0), life: 0.7, max: 0.7, s0: 0.3, s1: 0.05, c: SceneRenderer.mend * 4, a: 1, shape: .glow))
            }
        case .hatch:
            guard cueBudget > -3 else { return }
            cueBudget -= 1
            fx.glow(p, SceneRenderer.brood * 2, 1.6, 0.25)
            fx.sparks(p, 10, SceneRenderer.brood * 4, speed: 8, life: 0.4)
            fx.smoke(p, 3, c: V3(0.45, 0.5, 0.2), size: 0.9, life: 0.6, a: 0.45, spread: 2)
        case .roll, .avalanche:
            fx.smoke(p, 6, c: c == .avalanche ? V3(0.9, 0.93, 1) : dust, size: 1.6, life: 1.1, a: 0.5, spread: 3, rise: 1)
            fx.shake = min(1, fx.shake + 0.25)
        case .flare:
            fx.glow(p + V3(0, 2, 0), SceneRenderer.flareGlow * 3, 6, 0.7)
            fx.ring(g, SceneRenderer.flareGlow * 3, 1, 16, 0.8, w: 0.1)
            fx.sparks(p, 30, SceneRenderer.flareGlow * 5, speed: 12, dir: V3(0, 1.2, 0), life: 0.8)
            flashAmt = 0.2
            fx.callout("LIGHTS UP!", .banner, SceneRenderer.flareGlow * 1.6, h: 0.11, life: 1.2)
        case .door:
            fx.smoke(g + V3(0, 0.3, 0), 5, c: dust, size: 1.0, life: 0.8, a: 0.45, spread: 3, rise: 0.8)
            fx.sparks(g + V3(0, 0.5, 0), 8, V3(4, 2, 0.6), speed: 7, life: 0.3)
        case .vent:
            fx.glow(p, SceneRenderer.ember * 2.5, 2.5, 0.35)
            fx.sparks(p, 16, SceneRenderer.ember * 5, speed: 10, dir: V3(0, 1.2, 0), life: 0.6)
            if abs(z - sim.squadZ) < 1 { fx.shake = min(1, fx.shake + 0.4) }
        case .mine:
            fx.ring(g, SceneRenderer.amber * 2.5, 0.3, 1.8, 0.35)
        case .repair:
            fx.ring(g, SceneRenderer.amber * 3, 0.5, 4, 0.6)
            fx.sparks(p, 16, SceneRenderer.amber * 5, speed: 8, life: 0.5)
        case .blackout:
            fx.callout("BLACKOUT! SHOOT THE FLARE", .banner, SceneRenderer.flareGlow * 1.6, h: 0.09, life: 2)
            fx.sparks(W(x, 5, z - 1.5), 20, V3(2, 3, 5), speed: 10, life: 0.5)
        case .enrage:
            fx.ring(g, SceneRenderer.red * 3, 1, 14, 0.8)
            fx.glow(W(x, 4, z - 1.5), SceneRenderer.red * 2.5, 6, 0.6)
            roarT = 1.5; fx.shake = 0.9; hurt = 0.6
        case .stagger:
            fx.callout("STAGGERED!", .banner, SceneRenderer.gold * 1.6, h: 0.14, life: 1.5)
            fx.ring(g, SceneRenderer.gold * 3, 1, 10, 0.6)
            fx.glow(W(x, 4, z - 2), SceneRenderer.gold * 2.5, 5, 0.4)
            fx.sparks(W(x, 4, z - 2), 30, SceneRenderer.gold * 5, speed: 12, life: 0.6)
            slowmo = max(slowmo, 0.3); fx.shake = 0.6
        case .gamble:
            fx.sparks(p, 20, SceneRenderer.gamble * 5, speed: 9, life: 0.5)
        case .ambush:
            fx.callout("AMBUSH!", .banner, SceneRenderer.red * 1.3 + 0.05, h: 0.14, life: 1.4)
            fx.smoke(p, 8, c: dust, size: 1.6, life: 1.1, a: 0.5, spread: 5)
            fx.ring(g, SceneRenderer.red * 3, 1, 7, 0.5)
        case .corrode:
            fx.sparks(p, 5, SceneRenderer.acid * 4, speed: 5, life: 0.3)
        case .ricochet:
            fx.sparks(p, 6, V3(2, 3, 4), speed: 8, life: 0.25)
        case .decoy:
            fx.ring(g, SceneRenderer.blue * 3, 0.5, 5, 0.6)
            fx.glow(p, SceneRenderer.blue * 2.5, 2, 0.4)
        case .shockwave:
            fx.ring(g, SceneRenderer.blue * 3, 1, 10, 0.5, w: 0.12)
            fx.ring(g, V3(2, 3, 4), 0.5, 6, 0.35)
            fx.shake = min(1, fx.shake + 0.2)
        case .jackpot:
            fx.ring(sq, SceneRenderer.gold * 3, 0.5, sim.halfWidth + 4, 0.7)
            fx.sparks(p, 30, SceneRenderer.gold * 5, speed: 11, dir: V3(0, 1, 0), life: 0.7)
        case .mark:
            fx.ring(g, SceneRenderer.gold * 3, 3, 1, 0.4)
        default: break
        }
    }

    // MARK: Enemies

    func drawNewFoe(_ e: Enemy, _ def: EnemyDef, _ look: UnitLook, _ i: inout Instance, base: V3, fwd: V3, sc: Float, d: Float) {
        let f = r.frame
        let c = foeColor(def.behavior)
        let h = look.mesh.size.y * sc
        switch def.behavior {
        case .leaper:
            if e.mode == 1 && !e.hidden {
                i.r1.y *= 0.75
                i.r0.w += sin(time * 70) * 0.06
                i.anim = V4(0, 0.2, look.rig, 1)
                i.tint = V4(1.3, 1.0, 1.5, 0.1 + 0.1 * sin(time * 25))
            } else if e.hidden {
                i.anim = V4(1.5, 1.2, look.rig, 1)
                f.add.append(Frame.bill(base + V3(0, e.lift + h * 0.5, 0), 1.6, c * 1.8, 0.6, .glow))
                if fx.rng.f() < 0.7 { fx.add(Particle(p: base + V3(0, e.lift + h * 0.5, 0), v: .zero, life: 0.25, max: 0.25, s0: 0.6, s1: 0.1, c: c * 2.5, a: 0.8, shape: .glow)) }
            }
        case .mender:
            if d < 45 {
                let tip = base + V3(0, h + 0.2, 0)
                f.add.append(Frame.bill(tip, 0.9 + 0.15 * sin(time * 5), c * 1.8, 0.7, .glow))
                if e.active && e.stun <= 0 {
                    f.decals.append(Frame.ground(base + V3(0, 0.06, 0), 5, 7, c * 1.2, 0.3, .marker, uv: V4(0.04, 0.15, 16, 0)))
                }
            }
        case .carrier:
            let pulse = 1 + 0.05 * sin(time * 6 + e.phase)
            i.r0.x *= pulse; i.r2.x *= pulse; i.r0.z *= pulse; i.r2.z *= pulse
            if d < 45 { f.add.append(Frame.bill(base + V3(0, h * 0.7, 0) - fwd * 0.4, 1.3, c * 1.4, 0.4, .glow)) }
        default: break
        }
    }

    /// A burrower travels under the road and shows only as a moving mound.
    func drawBurrowed(_ e: Enemy) {
        let f = r.frame
        let g = W(e.x, 0.07, e.z)
        f.decals.append(Frame.ground(g, 1.8, 1.8, V3(0.02, 0.015, 0.01), 0.8, .crack, uv: V4(Float(e.id % 7), 0, 0, 0)))
        f.decals.append(Frame.ground(g, 1.3, 1.3, SceneRenderer.earth * 1.8, 0.9, .marker, uv: V4(0.16, 0.4, 8, 0)))
        for k in 0..<5 {
            let a = Float(k) * 1.26 + time * 3
            fx.shard.batch.append(Instance(g + V3(cos(a) * 0.6, 0.15 + 0.12 * sin(time * 30 + Float(k)), sin(a) * 0.6), yaw: a, s: 2.2).tinted(V3(0.3, 0.26, 0.22)))
        }
        if fx.rng.f() < 0.5 { fx.smoke(g + V3(0, 0.3, 0), 1, c: V3(0.55, 0.47, 0.4), size: 0.7, life: 0.6, a: 0.45, spread: 1, rise: 0.8) }
    }

    func drawMark(_ e: Enemy, x: Float, z: Float, h: Float) {
        let f = r.frame
        let c = SceneRenderer.gold
        f.decals.append(Frame.ground(W(x, 0.08, z), 1.6, 1.6, c * 2, 1, .marker, uv: V4(0.14, 0.4, 6, 0)))
        guard !menuMode else { return }
        let s = 1.0 + sin(time * 8) * 0.1
        f.text.append(Sprite(pos: V4(W(x, h * 0.6, z), s), col: V4(c * 1.4, 1), ax: V4(s, 0, 0, SpriteShape.reticle.rawValue), uv: V4(), ex: V4(0, 4, 0, 0)))
    }

    // MARK: Road hazards

    func flame(_ p: V3, _ s: Float, _ a: Float, seed: Float) {
        r.frame.alpha.append(Frame.bill(p, s, V3(1, 1, 1), a, .fire, aspect: 1.4, uv: V4(seed, 0.28 + 0.12 * sin(time * 9 + seed * 20), 0, 0)))
    }

    func drawRoadHazard(_ o: Obstacle, d: Float, grow: Float) {
        let f = r.frame
        switch o.kind {
        case .roller, .snowball:
            let snow = o.kind == .snowball
            let m = snow ? art.snowball : art.roller
            let n = snow ? 1 : max(1, Int((o.halfWidth * 2 / 1.4).rounded()))
            let rad: Float = snow ? o.halfWidth : min(1.3, o.halfWidth * 2 / Float(n) * 0.85)
            let s = rad / (snow ? 1.5 : 1.1) * grow
            // Rolling toward the squad (+Z in the world) turns the top forward.
            let spin = -o.z / rad
            for k in 0..<n {
                let x = o.x - o.halfWidth + o.halfWidth * 2 / Float(n) * (Float(k) + 0.5)
                let q = simd_quatf(angle: (spin + Float(k) * 1.3).truncatingRemainder(dividingBy: 2 * .pi), axis: V3(1, 0, 0))
                var i = Instance(W(x, rad * grow * 0.95, o.z), rot: q, scale: V3(s, s, s))
                i.ext.x = 0.6
                m.batch.append(i)
            }
            f.decals.append(Frame.ground(W(o.x, 0.04, o.z), o.halfWidth + 0.6, rad + 0.6, V3(0, 0, 0), 0.55, .blob))
            guard !o.hit else { return }
            if o.moving {
                let near = sim.squadZ - 3, len = max(1, (o.z - near) / 2)
                f.decals.append(Frame.ground(W(o.x, 0.06, near + len), o.halfWidth, len, SceneRenderer.red * 1.5, 0.9, .hazard, uv: V4(sat(1 - d / 30), len / o.halfWidth, 0, 0)))
                if fx.rng.f() < 0.4 {
                    fx.smoke(W(o.x, 0.4, o.z + rad), 1, c: snow || region == 2 ? V3(0.9, 0.93, 1) : V3(0.55, 0.5, 0.45), size: 0.9, life: 0.7, a: 0.45, spread: 1.5, rise: 1)
                }
            }
        case .door, .vent:
            let door = o.kind == .door
            let locked = d < 27
            let danger = locked ? o.shutAtArrival : o.shut > 0.5
            let c = danger ? SceneRenderer.red : SceneRenderer.lime
            let hw = o.halfWidth
            if door {
                let top = art.door.size.y
                if o.shut > 0.02 {
                    art.door.batch.append(Instance(W(o.x, -(1 - o.shut) * (top + 0.05), o.z), scale: V3((hw * 2 - 0.4) / art.door.size.x, grow, 1)))
                }
                for s: Float in [-1, 1] {
                    var i = Instance(W(o.x + s * (hw - 0.15), 0, o.z), scale: V3(1, grow, 1))
                    i.tint = V4(c, 0)
                    art.frame.batch.append(i)
                    f.add.append(Frame.bill(W(o.x + s * (hw - 0.15), 3.1 * grow, o.z), 0.7, c * 2.5, 0.8, .glow))
                }
                f.decals.append(Frame.ground(W(o.x, 0.05, o.z), hw, 0.5, V3(0.02, 0.02, 0.02), 0.8 * grow, .rect, uv: V4(1, 0, 0, 0)))
            } else {
                let n = max(1, Int((hw * 2 / 2.5).rounded())), cw = hw * 2 / Float(n)
                for k in 0..<n {
                    art.vent.batch.append(Instance(W(o.x - hw + cw * (Float(k) + 0.5), 0, o.z), scale: V3(cw / 2.5 * grow, 1, o.halfLength * 2 / 2.5 * grow)))
                }
                if o.shut > 0.5 && d < 70 {
                    f.decals.append(Frame.ground(W(o.x, 0.16, o.z), hw + 0.8, o.halfLength + 0.8, SceneRenderer.ember * 2, 0.7, .glow))
                    for k in 0..<5 {
                        let u = (Float(k) + 0.5) / 5 * 2 - 1
                        flame(W(o.x + u * hw * 0.8, 1.0 + Float(k % 2) * 0.5, o.z + (k % 2 == 0 ? -0.5 : 0.5)), 1.1, 0.9, seed: Float(k) * 0.21 + Float(o.id % 9) * 0.1)
                    }
                    if d < 40 && fx.rng.f() < 0.2 { fx.sparks(W(o.x, 1, o.z), 1, SceneRenderer.ember * 5, speed: 6, dir: V3(0, 1.5, 0), life: 0.6) }
                }
            }
            guard !o.hit, d < 45 else { return }
            // Once a lane has locked in, the road ahead of it says what the squad will meet.
            if locked {
                let len: Float = 2.5, cz = o.z - o.halfLength - len
                if danger {
                    let blink: Float = o.shut < 0.5 ? 0.6 + 0.4 * sin(time * 16) : 1
                    f.decals.append(Frame.ground(W(o.x, 0.07, cz), hw, len, SceneRenderer.red * 1.6, blink, .hazard, uv: V4(1, len / hw, 0, 0)))
                } else {
                    f.decals.append(Frame.ground(W(o.x, 0.07, cz), hw * 0.8, len, SceneRenderer.lime * 1.4, 0.8, .lane, uv: V4(len / (hw * 0.8), 0, 0, 0)))
                }
                if !menuMode && d > 4 {
                    let label = danger ? (door ? "SHUT" : "FIRE") : "GO"
                    r.font.draw(label, at: W(o.x, door ? 3.7 : 2.8, o.z), h: 1.2, color: c * 0.8 + 0.25, alpha: sat((27 - d) / 4), into: &f.text)
                }
            }
        default: break
        }
    }

    func drawTraps() {
        let f = r.frame
        for m in sim.mines {
            art.mine.batch.append(Instance(W(m.x, 0, m.z), s: 1.5))
            let armed = sim.tick >= m.armed
            let c = armed ? SceneRenderer.amber : V3(0.6, 0.6, 0.6)
            f.add.append(Frame.bill(W(m.x, 0.5, m.z), 0.5, c * 3, sin(time * 12 + Float(m.id)) > 0 ? 1 : 0.3, .glow))
            f.decals.append(Frame.ground(W(m.x, 0.06, m.z), 1.8, 1.8, c * 1.4, 0.5, .marker, uv: V4(0.08, 0.2, 10, 0)))
        }
        if let dc = sim.decoy {
            let c = SceneRenderer.blue
            let flick: Float = 0.7 + 0.3 * sin(time * 23)
            for k in 0..<3 {
                let a = Float(k) * 2.1
                var i = Instance(W(dc.x + cos(a) * 0.7, 0, dc.z + sin(a) * 0.7), yaw: 0, s: soldierScale * 1.2)
                i.anim = V4(time * 8 + a, 0.3, 1, 0)
                i.tint = V4(c * 1.6, 0.3 * flick)
                i.ext.x = 2
                soldierLOD[sim.weapon].batch.append(i)
            }
            f.add.append(Frame.card(W(dc.x, 3, dc.z), 1.4, 3, c, 0.4 * flick, .beam))
            let t = time.truncatingRemainder(dividingBy: 1)
            f.decals.append(Frame.ground(W(dc.x, 0.07, dc.z), 1 + t * 4, 1 + t * 4, c * 2, 1 - t, .ring, uv: V4(0.1, 0, 0, 0)))
        }
    }

    func drawNewHazard(_ h: Hazard, t: Float) {
        let f = r.frame
        if h.kind == .leap {
            let z = h.z ?? sim.squadZ, len: Float = 5
            let c = W(h.x, 0.06, z)
            if h.done {
                let k = sat(Float(sim.tick - h.hitAt) / 30)
                f.decals.append(Frame.ground(c, h.halfWidth, len, V3(3, 1.2, 0.4), (1 - k) * 0.7, .rect, uv: V4(1, 0, 0, 0)))
                return
            }
            f.decals.append(Frame.ground(c, h.halfWidth, len, SceneRenderer.red * 1.6, 1, .hazard, uv: V4(t, len / h.halfWidth, 0, 0)))
            if !menuMode { r.font.draw("!", at: W(h.x, 1.0, z + 4), h: 2.4 + sin(time * 18) * 0.3, color: V3(1, 0.3, 0.25), into: &f.text) }
            return
        }
        var cz: Float, len: Float
        if let z = h.z { cz = z; len = 6 } else {
            let far = max(sim.boss?.z ?? sim.squadZ + 15, sim.squadZ + 10)
            len = (far - sim.squadZ) / 2 + 4
            cz = sim.squadZ + len - 5
        }
        let c = W(h.x, 0.06, cz)
        if !h.done {
            f.decals.append(Frame.ground(c, h.halfWidth, len, SceneRenderer.ember * 1.7, 1, .hazard, uv: V4(t, len / h.halfWidth, 0, 0)))
            if h.z != nil && !menuMode { r.font.draw("!", at: W(h.x, 1.0, cz + 4), h: 2.4 + sin(time * 18) * 0.3, color: V3(1, 0.6, 0.25), into: &f.text) }
            return
        }
        let a: Float = h.linger > 0 ? 0.4 + 0.6 * sat(Float(h.linger) / 20) : 0.8 * (1 - sat(Float(sim.tick - h.hitAt) / 30))
        guard a > 0.01 else { return }
        f.decals.append(Frame.ground(c, h.halfWidth, len, SceneRenderer.ember * 2.2, a * 0.7, .rect, uv: V4(1, 0, 0, 0)))
        let n = min(14, Int(len * 1.2))
        for k in 0..<n {
            let u = hash1(h.id * 31 + k) * 2 - 1
            let z = cz - len + (Float(k) + 0.5) / Float(n) * len * 2
            flame(W(h.x + u * h.halfWidth * 0.75, 0.9, z), 1.2, a, seed: Float(k) * 0.13)
        }
    }

    // MARK: Barrels and gates

    func isContraband(_ rw: RewardDef) -> Bool {
        rw.perk.flatMap { sim.content.perkIndex($0) }.map { sim.content.perkDefs[$0].isContraband } ?? false
    }

    func drawNewBarrel(_ b: Barrel, d: Float, x: Float, hit: Float, appear: Float) -> Float {
        let f = r.frame
        if b.style == .flare {
            let s = 1.6 * appear
            var i = Instance(W(x, 0, b.z), s: s)
            i.tint.w = hit * 0.25
            art.flare.batch.append(i)
            let top = 1.25 * s, c = SceneRenderer.flareGlow
            let tip = W(x, top, b.z)
            f.add.append(Frame.bill(tip, 1.6 + 0.25 * sin(time * 13), c * 2.5, 0.9, .glow))
            f.add.append(Frame.card(tip + V3(0, 5, 0), 1.2, 5, c, 0.4, .beam))
            f.decals.append(Frame.ground(W(b.x, 0.06, b.z), 4, 4, c * 1.5, 0.6, .glow))
            f.decals.append(Frame.ground(W(b.x, 0.07, b.z), b.radius + 0.7, b.radius + 0.7, c * 2, 0.9, .marker, uv: V4(0.12, 0.3, 10, 0)))
            if d < 50 && fx.rng.f() < 0.25 { fx.sparks(tip, 1, c * 5, speed: 5, dir: V3(0, 1.5, 0), life: 0.5) }
            if !menuMode && d < 45 { r.font.draw("FLARE", at: tip + V3(0, 1.3, 0), h: 1.1, color: c * 1.3, alpha: sat((45 - d) / 10), into: &f.text) }
            return top
        }
        // A pod swells and quickens as it nears hatching.
        let left: Float = b.hatch > 0 ? max(0, Float(b.hatch - sim.tick) * sim.dt) : max(0, (d - 9) / max(1, sim.speed))
        let urge = sat(1 - left / 3)
        let pulse = 1 + (0.04 + urge * 0.08) * sin(time * (5 + urge * 12) + Float(b.id))
        let s = b.radius * 1.1 * appear
        var i = Instance(W(x, 0, b.z), yaw: Float(b.id), scale: V3(s * pulse, s / pulse, s * pulse))
        i.tint.w = hit * 0.25 + urge * 0.1
        i.ext.x = 0.8
        art.pod.batch.append(i)
        let c = SceneRenderer.brood, top = 2 * s
        f.add.append(Frame.bill(W(x, top * 0.6, b.z), 2 * pulse, c * 1.3, 0.4 + urge * 0.3, .glow))
        f.decals.append(Frame.ground(W(b.x, 0.06, b.z), b.radius + 0.8, b.radius + 0.8, c * 1.6, 0.8, .marker, uv: V4(0.12, 0.35, 8, 0)))
        if !menuMode && d < 40 {
            let label = b.hatch > 0 || left < 4 ? "HATCHES \(Int(ceil(left)))" : "POD"
            r.font.draw(label, at: W(b.x, max(top, 1.6) + 1.4, b.z), h: 0.85, color: urge > 0.3 ? V3(1, 0.55, 0.35) : c * 0.5 + 0.5, alpha: sat((40 - d) / 8), into: &f.text)
        }
        return top
    }

    func drawHiddenGate(_ g: Gate, d: Float, appear: Float) {
        let f = r.frame
        let hw = g.width / 2 - 0.15, hh: Float = 1.5 * appear
        let c = g.mystery ? SceneRenderer.gamble : V3(0.22, 0.24, 0.3)
        for s: Float in [-1, 1] {
            var i = Instance(W(g.x + s * hw, 0, g.z), scale: V3(1, appear, 1))
            i.tint = V4(c, 0)
            post.batch.append(i)
        }
        f.alpha.append(Frame.card(W(g.x, hh + 0.15, g.z), hw, hh, c * 1.3, 0.95, .gate, uv: V4(hw / max(0.1, hh), 0, g.mystery ? 1 : 0, 0)))
        f.add.append(Frame.card(W(g.x, hh * 2 + 0.15, g.z), hw, 0.06, c * 3, 1, .rect, uv: V4(1, 0, 0, 0)))
        if g.id == chosenGate { laneGuide(g, c) }
        if g.mystery {
            f.decals.append(Frame.ground(W(g.x, 0.05, g.z - 0.8), hw, 1.4, c * 1.5, 0.5, .glow))
            let s = 1.7 * appear
            var i = Instance(W(g.x, 1.7 + sin(time * 3 + Float(g.id)) * 0.1, g.z - 0.3), yaw: sin(time * 2 + Float(g.id)) * 0.5, s: max(0.01, s))
            i.ext.x = 1.2
            art.mystery.batch.append(i)
        } else if !menuMode && d < 50 {
            r.font.draw("?", at: W(g.x, 1.75, g.z - 0.1), h: 2.2 * appear, color: V3(0.55, 0.58, 0.68), alpha: 0.8 * sat((50 - d) / 12), into: &f.text)
        }
    }

    // MARK: Bosses

    func dressBoss(_ b: Boss, _ i: inout Instance, height: Float) {
        let f = r.frame
        var t = V3(i.tint.x, i.tint.y, i.tint.z)
        if b.champion {
            t *= V3(1.15, 1.05, 0.8)
            i.ext.x = 1.3
            f.decals.append(Frame.ground(W(b.x, 0.07, b.z), 5, 5, SceneRenderer.gold * 1.6, 0.7, .marker, uv: V4(0.06, 0.2, 16, 0)))
        }
        if b.enraged {
            let k = 0.5 + 0.5 * sin(time * 10)
            t *= V3(1.35, 0.7, 0.65)
            f.add.append(Frame.bill(W(b.x, height * 0.5, b.z + 1), height * 0.8 + k, SceneRenderer.red * 2, 0.5, .glow))
            if fx.rng.f() < 0.4 { fx.sparks(W(b.x + fx.rng.r(-2, 2), fx.rng.r(1, height), b.z - 1.5), 1, SceneRenderer.red * 5, speed: 6, dir: V3(0, 1.5, 0), life: 0.6) }
        }
        if sim.tick < b.staggerUntil {
            t *= V3(1.2, 1.1, 0.8)
            i.r0.w += sin(time * 9) * 0.25
            i.anim.y = 0.1
            i.ext.z = 0.7
            for k in 0..<5 {
                let a = time * 5 + Float(k) * 1.257
                f.add.append(Frame.bill(W(b.x + cos(a) * 2.2, height * 0.85, b.z + sin(a) * 2.2 - 1), 0.7, SceneRenderer.gold * 3, 1, .star, rot: time * 4))
            }
        }
        if sim.bossHidden {
            t *= 0.25
            i.ext.x = 0.2
            for s: Float in [-0.5, 0.5] { f.add.append(Frame.bill(W(b.x + s, height * 0.8, b.z - 2), 0.6, V3(4, 0.6, 0.3), 1, .glow)) }
        }
        i.tint = V4(t, i.tint.w)
    }

    // MARK: Projectiles

    func drawNewShot(_ p: Projectile, _ w: WeaponDef, _ tc: V3?, pos: V3, dir: V3, dense: Bool, clear: Float) -> Bool {
        let f = r.frame
        let travelled = p.z - p.startZ
        let t = sat(travelled / max(1, p.range))
        let seed = (p.startZ * 7.31 + p.vx * 3.1).truncatingRemainder(dividingBy: 1)
        switch w.kind {
        case .flame:
            let s = 0.35 + t * (dense ? 0.8 : 1.1)
            let a = clear * (1 - t * t) * (dense ? 0.5 : 0.8)
            f.alpha.append(Frame.bill(pos, s, V3(1, 1, 1), a, .fire, rot: seed * 6, uv: V4(abs(seed), 0.1 + t * 0.5, 0, 0)))
            if let c = tc { f.add.append(Frame.bill(pos, s * 1.2, c * 0.6, a * 0.6, .glow)) }
            else if !dense { f.add.append(Frame.bill(pos, s, V3(2, 0.7, 0.1), a * 0.5, .glow)) }
            return true
        case .disc:
            let saw = w.proto?.effect == .saw
            let c = tc ?? V3(1.6, 2.4, 3.4)
            let s: Float = saw ? 1.7 : 1.3
            var i = Instance(pos, yaw: time * 25 + seed * 6, s: s)
            i.ext.x = 1.2
            art.disc.batch.append(i)
            let len = min(1.6, travelled * 0.5 + 0.3)
            f.add.append(Frame.axial(pos - dir * len, dir * len, 0.25, c, 0.6 * clear))
            f.add.append(Frame.bill(pos, 0.6 * s, c * 0.7, 0.6 * clear, .glow))
            return true
        case .seeker:
            // Micro-missiles climb out of the pod and weave down onto their target.
            let arc: Float = 2.5 + abs(seed) * 2.5
            let sway = sin(t * .pi) * seed * 2
            let q = W(p.x + sway, 1.2 - t * 0.6 + sin(t * .pi) * arc, p.z)
            let dy = cos(t * .pi) * .pi * arc / max(1, p.range)
            let head = normalize(dir + V3(0, dy, 0))
            let c = tc ?? V3(3.2, 1.3, 0.5)
            let rot = simd_quatf(angle: -atan2(p.vx, p.vz), axis: V3(0, 1, 0)) * simd_quatf(angle: atan(dy), axis: V3(1, 0, 0))
            rocket.batch.append(Instance(q, rot: rot, scale: V3(0.8, 0.8, 0.8)))
            f.add.append(Frame.axial(q - head * 1.2, head * 1.2, 0.18, c, 0.9))
            f.add.append(Frame.bill(q, 0.5, c, 1, .glow))
            if fx.rng.f() < (dense ? 0.15 : 0.4) {
                fx.add(Particle(p: q - head * 0.5, v: .zero, life: 0.4, max: 0.4, s0: 0.15, s1: 0.4, c: V3(0.7, 0.68, 0.66), a: 0.3,
                                shape: .smoke, rot: fx.rng.r(0, 6), seed: fx.rng.f(), additive: false))
            }
            return true
        default: return false
        }
    }
}
