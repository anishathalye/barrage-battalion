import simd

struct Particle {
    var p: V3, v: V3
    var life: Float, max: Float
    var s0: Float, s1: Float
    var c: V3, a: Float
    var shape: SpriteShape
    var drag: Float = 0, grav: Float = 0
    var rot: Float = 0, spin: Float = 0
    var seed: Float = 0
    var ground = false
    var additive = true
    var param: Float = 0
}

struct Debris {
    var mesh: Mesh
    var p: V3, v: V3
    var axis: V3, ang: Float, spin: Float
    var scale: Float
    var tint: V3
    var life: Float
    var rest: Float = 0.1
}

struct Corpse {
    var mesh: Mesh
    var p: V3, v: V3
    var yaw: Float, tilt: Float, tiltV: Float, roll: Float
    var scale: Float
    var t: Float = 0
    var tint: V3
    var phase: Float
    var landed = false
    var hide: Float = 0
}

struct FloatText {
    var s: String
    var c: V3
    var h: Float
    var t: Float = 0
    var life: Float = 1
    var slot: CalloutSlot
}

/// Screen-anchored places for callouts, so they never overlap the squad count or leave the screen.
enum CalloutSlot { case banner, gain, loss }

struct Bolt { var a: V3, b: V3; var c: V3; var life: Float; var seed: Float; var w: Float }

struct Decal {
    var p: V3, r: Float, t: Float, life: Float, seed: Float, crack: Bool
}

final class Effects {
    var parts: [Particle] = []
    var debris: [Debris] = []
    var corpses: [Corpse] = []
    var texts: [FloatText] = []
    var decals: [Decal] = []
    var bolts: [Bolt] = []
    var rng = FXRandom()
    var shake: Float = 0
    /// Where the squad count sits this frame, in NDC.
    var countNDC = V2(0, -0.3)
    var countHalfWidth: Float = 0.1
    var bannerY: Float = -0.84
    let shard: Mesh, chunk: Mesh, casing: Mesh, tire: Mesh

    init(_ r: Renderer) {
        shard = r.mesh("shard"); chunk = r.mesh("chunk"); casing = r.mesh("casing"); tire = r.mesh("tire")
        parts.reserveCapacity(3000)
    }

    func clear() { parts.removeAll(); debris.removeAll(); corpses.removeAll(); texts.removeAll(); decals.removeAll(); bolts.removeAll(); shake = 0 }

    func bolt(_ a: V3, _ b: V3, _ c: V3, w: Float = 0.5, life: Float = 0.16) {
        if bolts.count < 24 { bolts.append(Bolt(a: a, b: b, c: c, life: life, seed: rng.r(0, 100), w: w)) }
    }

    func add(_ p: Particle) { if parts.count < 3500 { parts.append(p) } }

    func glow(_ p: V3, _ c: V3, _ s: Float, _ life: Float, a: Float = 1, grow: Float = 1.3) {
        add(Particle(p: p, v: .zero, life: life, max: life, s0: s, s1: s * grow, c: c, a: a, shape: .glow))
    }
    func ring(_ p: V3, _ c: V3, _ r0: Float, _ r1: Float, _ life: Float, w: Float = 0.15) {
        add(Particle(p: p, v: .zero, life: life, max: life, s0: r0, s1: r1, c: c, a: 1, shape: .ring, ground: true, param: w))
    }
    func sparks(_ p: V3, _ n: Int, _ c: V3, speed: Float = 8, dir: V3 = V3(0, 0.5, 0), life: Float = 0.3) {
        for _ in 0..<n {
            let l = life * rng.r(0.5, 1.3)
            add(Particle(p: p, v: (rng.dir() + dir) * speed * rng.r(0.4, 1.2), life: l, max: l, s0: 0.05, s1: 0.02,
                         c: c, a: 1, shape: .tracer, drag: 2, grav: 14))
        }
    }
    func smoke(_ p: V3, _ n: Int, c: V3 = V3(0.35, 0.33, 0.32), size: Float = 1, life: Float = 1.2, a: Float = 0.5, spread: Float = 1, rise: Float = 1.5) {
        for _ in 0..<n {
            let l = life * rng.r(0.7, 1.3)
            let v = V3(rng.r(-1, 1) * spread, rise * rng.r(0.5, 1.3), rng.r(-1, 1) * spread)
            add(Particle(p: p + rng.dir() * size * 0.3, v: v, life: l, max: l, s0: size * 0.6, s1: size * 1.8, c: c, a: a,
                         shape: .smoke, drag: 1.5, rot: rng.r(0, 6), spin: rng.r(-1, 1), seed: rng.f(), additive: false))
        }
    }
    func flash(_ p: V3, _ c: V3, _ s: Float) {
        add(Particle(p: p, v: .zero, life: 0.06, max: 0.06, s0: s, s1: s * 0.7, c: c, a: 1, shape: .star, rot: rng.r(0, 6), seed: rng.f()))
    }
    func chunks(_ p: V3, _ n: Int, _ c: V3, mesh: Mesh? = nil, speed: Float = 7, scale: Float = 1) {
        for _ in 0..<n where debris.count < 400 {
            let v = V3(rng.r(-1, 1), rng.r(0.6, 1.6), rng.r(-1, 1)) * speed
            debris.append(Debris(mesh: mesh ?? chunk, p: p + rng.dir() * 0.4, v: v, axis: rng.dir(), ang: rng.r(0, 6),
                                 spin: rng.r(-14, 14), scale: scale * rng.r(0.6, 1.4), tint: c * rng.r(0.7, 1.2), life: rng.r(0.9, 1.6)))
        }
    }
    /// Callout pinned to a screen slot. `h` is a fraction of the screen width.
    func callout(_ s: String, _ slot: CalloutSlot, _ c: V3, h: Float = 0.11, life: Float = 1.1) {
        texts.removeAll { $0.slot == slot }
        texts.append(FloatText(s: s, c: c, h: h, life: life, slot: slot))
    }

    func explosion(_ p: V3, r: Float, big: Bool) {
        let k: Float = big ? 0.8 : 0.6
        let c = p + V3(0, 0.6, 0)
        glow(c, V3(1.5, 0.6, 0.12), r * 0.9 * k, 0.14)
        add(Particle(p: V3(p.x, 0.08, p.z), v: .zero, life: 0.25, max: 0.25, s0: r * 1.2, s1: r * 1.5, c: V3(1.2, 0.4, 0.08), a: 0.5, shape: .glow, ground: true))
        let n = big ? 6 : 2
        for _ in 0..<n {
            let l = rng.r(0.22, 0.38) * (big ? 1.5 : 1)
            let d = rng.dir()
            add(Particle(p: c + d * r * 0.25, v: V3(d.x, abs(d.y) + 0.3, d.z) * r * 1.3, life: l, max: l, s0: r * 0.35, s1: r * 0.8 * k,
                         c: V3(1, 1, 1), a: big ? 0.9 : 0.75, shape: .fire, drag: 3, rot: rng.r(0, 6), spin: rng.r(-2, 2), seed: rng.f(), additive: false))
        }
        if big || rng.f() < 0.4 { smoke(c + V3(0, 0.5, 0), big ? 4 : 1, c: V3(0.14, 0.13, 0.13), size: r * 0.4, life: big ? 1.1 : 0.5, a: 0.3, spread: r, rise: 2.5) }
        sparks(c, big ? 16 : 4, V3(4, 1.8, 0.4), speed: big ? 14 : 9, life: 0.4)
        if big { ring(V3(p.x, 0.1, p.z), V3(2, 1.0, 0.4), r * 0.3, r * 1.4, 0.35, w: 0.12) }
        if big || rng.f() < 0.15 { decal(p, r: r * 0.8, crack: false) }
        if big { chunks(c, 8, V3(0.08, 0.08, 0.08), speed: 8) }
        shake = min(1.2, shake + (big ? 0.35 : 0.04))
    }

    func decal(_ p: V3, r: Float, crack: Bool) {
        if decals.count > 20 { decals.removeFirst() }
        decals.append(Decal(p: V3(p.x, 0.03, p.z), r: r, t: 0, life: crack ? 8 : 4, seed: rng.r(0.1, 9), crack: crack))
    }

    func corpse(_ m: Mesh, _ p: V3, yaw: Float, scale: Float, force: Float, tint: V3, back: Float, hide: Float = 0) {
        if corpses.count > 70 { corpses.removeFirst() }
        let f = min(force, 8)
        let v = V3(rng.r(-1.5, 1.5) * (1 + f * 0.3), 2.5 + f * 1.1 + rng.r(0, 1.5), back * (2 + f * 1.2 + rng.r(0, 2)))
        corpses.append(Corpse(mesh: m, p: p, v: v, yaw: yaw, tilt: 0, tiltV: (5 + f * 1.5) * ((back * cos(yaw)) < 0 ? 1 : -1),
                              roll: rng.r(-0.5, 0.5), scale: scale, tint: tint, phase: rng.r(0, 6), hide: hide))
    }

    func update(_ dt: Float) {
        shake = max(0, shake - dt * 2.2)
        var i = 0
        while i < parts.count {
            parts[i].life -= dt
            if parts[i].life <= 0 { parts.swapAt(i, parts.count - 1); parts.removeLast(); continue }
            var q = parts[i]
            q.v *= max(0, 1 - q.drag * dt)
            q.v.y -= q.grav * dt
            q.p += q.v * dt
            q.rot += q.spin * dt
            if q.grav > 0 && q.p.y < 0.03 { q.p.y = 0.03; q.v.y *= -0.4 }
            parts[i] = q
            i += 1
        }
        i = 0
        while i < debris.count {
            var d = debris[i]
            d.life -= dt
            if d.life <= 0 { debris.swapAt(i, debris.count - 1); debris.removeLast(); continue }
            d.v.y -= 22 * dt
            d.p += d.v * dt
            d.ang += d.spin * dt
            if d.p.y < d.rest {
                d.p.y = d.rest; d.v.y *= -0.35; d.v.x *= 0.6; d.v.z *= 0.6; d.spin *= 0.5
            }
            debris[i] = d
            i += 1
        }
        for j in corpses.indices {
            var c = corpses[j]
            c.t += dt
            if !c.landed {
                c.v.y -= 24 * dt
                c.p += c.v * dt
                c.tilt += c.tiltV * dt
                if c.p.y <= 0 && c.v.y < 0 {
                    c.p.y = 0
                    if c.v.y < -7 { c.v.y *= -0.3; c.v.x *= 0.5; c.v.z *= 0.5 } else { c.landed = true }
                }
            } else {
                c.v *= max(0, 1 - 8 * dt)
                c.p += V3(c.v.x, 0, c.v.z) * dt
                let target: Float = c.tiltV < 0 ? -1.5 : 1.5
                let wrapped = remainder(c.tilt, 2 * .pi)
                c.tilt = wrapped + (target - wrapped) * min(1, dt * 14)
            }
            corpses[j] = c
        }
        corpses.removeAll { $0.t > 1.4 }
        for j in texts.indices { texts[j].t += dt }
        texts.removeAll { $0.t > $0.life }
        for j in bolts.indices { bolts[j].life -= dt }
        bolts.removeAll { $0.life <= 0 }
        for j in decals.indices { decals[j].t += dt }
        decals.removeAll { $0.t > $0.life }
    }

    func draw(_ f: Frame, font: GlyphAtlas) {
        for d in decals {
            let a = sat((d.life - d.t) / 2)
            if d.crack { f.decals.append(Frame.ground(d.p, d.r, d.r, V3(0.01, 0.01, 0.01), 0.6 * a, .crack, uv: V4(d.seed, 0, 0, 0))) }
            else { f.decals.append(Frame.ground(d.p, d.r, d.r, V3(0.01, 0.01, 0.01), 0.4 * a, .blob, uv: V4(d.seed, 0, 0, 0))) }
        }
        for q in parts {
            let t = 1 - q.life / q.max
            let s = q.ground ? mixf(q.s0, q.s1, easeOut(t)) : mixf(q.s0, q.s1, t)
            var a = q.a * (1 - t)
            var spr: Sprite
            switch q.shape {
            case .smoke:
                a = q.a * min(1, t * 6) * (1 - t)
                spr = Frame.bill(q.p, s, q.c, a, .smoke, rot: q.rot, uv: V4(q.seed, t, 0, 0))
            case .fire:
                spr = Frame.bill(q.p, mixf(q.s0, q.s1, easeOut(t)), q.c, q.a * sat((1 - t) * 3), .fire, rot: q.rot, uv: V4(q.seed, t, 0, 0))
            case .tracer:
                spr = Frame.axial(q.p, q.v * 0.025 + V3(0, 0.001, 0), s, q.c, a)
            default:
                spr = q.ground ? Frame.ground(q.p, s, s, q.c, a, q.shape, uv: V4(q.param, 0, 0, 0))
                               : Frame.bill(q.p, s, q.c, a, q.shape, rot: q.rot, uv: V4(q.seed, 0, 0, 0))
            }
            if q.additive { f.add.append(spr) } else { f.alpha.append(spr) }
        }
        for b in bolts {
            var s = Frame.axial((b.a + b.b) / 2, (b.b - b.a) / 2, b.w, b.c, sat(b.life * 10), .bolt)
            s.uv.x = b.seed + floor(b.life * 25)
            f.add.append(s)
        }
        for d in debris {
            let s = d.scale * sat(d.life * 4)
            var inst = Instance(d.p, rot: simd_quatf(angle: d.ang, axis: d.axis), scale: V3(s, s, s))
            inst.tint = V4(d.tint, 0)
            d.mesh.batch.append(inst)
        }
        for c in corpses {
            let sink = sat((c.t - 1.0) / 0.4)
            let q = simd_quatf(angle: c.yaw, axis: V3(0, 1, 0)) * simd_quatf(angle: c.tilt, axis: V3(1, 0, 0)) * simd_quatf(angle: c.roll, axis: V3(0, 0, 1))
            let s = c.scale * (1 - sink * 0.6)
            var inst = Instance(c.p + V3(0, 0.15 * sat(abs(c.tilt)) - sink * 0.3, 0), rot: q, scale: V3(s, s, s))
            inst.tint = V4(c.tint * (1 - 0.4 * sat(c.t * 2)), max(0, 0.5 - c.t * 6))
            inst.anim = V4(c.phase + (c.landed ? 0 : c.t * 14), 1, 5, 1)
            inst.ext.y = c.hide
            c.mesh.batch.append(inst)
        }
        for t in texts {
            let k = t.t / t.life
            let pop = easeOutBack(t.t / 0.25)
            let a = sat((1 - k) * 3)
            let slot = t.slot
            let h = min(t.h, 0.9 / max(0.1, font.width(t.s, 1)))
            let hw = font.width(t.s, h)   // half width in NDC
            var c: V2
            switch slot {
            case .banner: c = V2(0, bannerY)
            case .gain: c = countNDC + V2(countHalfWidth + hw + 0.04, easeOut(k) * 0.05)
            case .loss: c = countNDC + V2(-(countHalfWidth + hw + 0.04), -easeOut(k) * 0.03)
            }
            // Flip to the other side of the count near a screen edge.
            if abs(c.x) + hw > 0.96 && slot != .banner { c.x = 2 * countNDC.x - c.x }
            c.x = max(-0.96 + hw, min(0.96 - hw, c.x))
            let (p, width) = f.screenPoint(c)
            font.draw(t.s, at: p, h: h * width * pop, color: t.c, alpha: a, into: &f.text)
        }
    }
}
