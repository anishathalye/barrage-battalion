import simd
import Foundation

/// Drawing and effects for builds: support units, choice gates, forks, reactions and strikes.
extension SceneRenderer {
    static let pact = rgb(0xE0409A), volt = rgb(0xB98BFF), frost = rgb(0x7FE3FF)
    static let extraIcons = ["scope", "gauge.with.dots.needle.100percent", "person.2.fill", "shippingbox.fill",
                             "exclamationmark.triangle.fill", "arrow.triangle.turn.up.right.diamond.fill", "flame.fill"]

    /// The hull is drawn a little ahead of its slot so rifles in the front row stay clear of it.
    static let tankLead: Float = 0.15, tankScale: Float = 0.95, heroScale: Float = 1.0

    var squadMoving: Bool {
        if sim.continuesRun { return true }
        return !sim.inBossFight && sim.outcome == .running && sim.pace > 0.15
    }

    func refreshTracers() {
        tracers = sim.attachments.map { i in
            switch sim.content.attachmentDefs[i].kind {
            case .incendiary: return V3(3.2, 0.55, 0.05)
            case .cryo: return V3(0.4, 1.8, 3.2)
            case .shock: return V3(1.6, 0.7, 3.4)
            case .ricochet: return V3(0.4, 2.6, 1.1)
            case .split: return V3(2.8, 2.2, 0.4)
            case .impact: return V3(3.0, 0.5, 1.0)
            case .corrosive: return V3(1.5, 3.0, 0.1)
            case .concussive: return V3(3.0, 2.4, 1.7)
            }
        }
        if let c = protoColor(sim.weaponDef) { tracers = [c] }
    }

    var squadColor: V3 {
        if let c = protoColor(sim.weaponDef) { return normalize(c) * 1.3 }
        if let l = sim.leader, l.id != sim.content.commanderDefs.first?.id { return v3(l.color) }
        return SceneRenderer.blue
    }

    // MARK: Effects

    func gainedFX(_ item: BuildItem) {
        refreshTracers()
        let c = item.tint
        let p = W(sim.squadX, 0.1, sim.squadZ)
        fx.ring(p, c * 3, 0.5, sim.halfWidth + 4, 0.7, w: 0.2)
        fx.glow(p + V3(0, 1.5, 0), c * 2, 3, 0.4)
        fx.sparks(p + V3(0, 1.5, 0), 24, c * 5, speed: 10, life: 0.6)
        if item.kind == .support {
            slowmo = max(slowmo, 0.3)
            fx.smoke(p + V3(0, 0.4, -sim.halfDepth - 1.5), 8, c: V3(0.55, 0.52, 0.5), size: 1.3, life: 1, a: 0.5, spread: 4, rise: 0.8)
        }
    }

    func reactionFX(_ k: Reaction, _ p: V3, _ rad: Float) {
        let c = p + V3(0, 1, 0)
        let r = min(rad, 3.5)
        let label: String, col: V3
        switch k {
        case .shatter where sim.weaponDef.proto?.effect == .venom:
            fx.glow(c, SceneRenderer.acid * 2.5, r * 0.9, 0.25)
            fx.ring(p + V3(0, 0.1, 0), SceneRenderer.acid * 3, 0.4, r * 1.3, 0.35)
            fx.sparks(c, 10, SceneRenderer.acid * 5, speed: 10, life: 0.35)
            return
        case .shatter:
            label = "SHATTER!"; col = SceneRenderer.frost
            fx.glow(c, col * 2.5, r * 0.9, 0.2)
            fx.ring(p + V3(0, 0.1, 0), col * 3, 0.4, r * 1.3, 0.35)
            fx.sparks(c, 10, col * 5, speed: 11, life: 0.35)
            fx.chunks(c, 6, V3(0.5, 0.85, 1.2), mesh: ice ?? fx.shard, speed: 8, scale: ice == nil ? 1.4 : 0.4)
        case .detonate:
            label = "DETONATE!"; col = V3(1, 0.45, 0.1)
            fx.explosion(p, r: r * 0.9, big: false)
            fx.ring(p + V3(0, 0.1, 0), SceneRenderer.volt * 3.5, 0.4, r * 1.4, 0.35)
            for _ in 0..<2 { fx.bolt(c, c + fx.rng.dir() * r, SceneRenderer.volt * 3) }
        case .corrode:
            label = "MELTDOWN!"; col = SceneRenderer.acid
            fx.glow(c, col * 2.5, r * 0.9, 0.25)
            fx.ring(p + V3(0, 0.1, 0), col * 3, 0.4, r * 1.3, 0.35)
            fx.sparks(c, 10, col * 5, speed: 10, life: 0.35)
            fx.smoke(c, 2, c: V3(0.35, 0.6, 0.2), size: 1.0, life: 0.7, a: 0.4, spread: 2)
        }
        if reactCooldown <= 0 && !fx.texts.contains(where: { $0.slot == .banner }) {
            reactCooldown = 4
            fx.callout(label, .banner, col * 1.2 + 0.15, h: 0.1, life: 0.9)
        }
    }

    func supportShotFX(_ def: Int, _ x: Float, _ z: Float) {
        let d = sim.content.supportDefs[def]
        guard let p = sim.projectiles.last(where: { $0.support == def }) else { return }
        let dir = normalize(V3(p.vx, 0, -p.vz))
        let ul = supportLook[def]
        if d.role != nil {
            let tip = ul.mesh.tip * ul.scale
            let front = d.slot == .front
            let right = V3(-dir.z, 0, dir.x)
            let o = W(x, tip.y, z - d.radius + (front ? SceneRenderer.tankLead : 0))
            let m = o + dir * -tip.z + right * tip.x
            if front { turretGoal = -atan2(p.vx, p.vz); turretYaw = turretGoal; recoil = d.heavy == true ? 1 : 0.4 }
            let c = d.role == .medic ? V3(0.6, 3, 1.2) : V3(3.5, 1.8, 0.4)
            fx.flash(m, c, d.heavy == true ? 0.9 : 0.45)
            if d.heavy == true {
                // The walker fires both guns together.
                let m2 = o + dir * (-tip.z * 0.8) - right * tip.x
                fx.flash(m2, c, 0.8)
                fx.glow(m, V3(2.5, 1.2, 0.3), 1.5, 0.12)
                fx.smoke(m, 2, c: V3(0.6, 0.58, 0.55), size: 0.5, life: 0.6, a: 0.35, spread: 1.2)
            }
            return
        }
        if d.slot == .front {
            turretGoal = -atan2(p.vx, p.vz); turretYaw = turretGoal
            recoil = 1
            let tip = ul.mesh.tip * ul.scale
            let m = W(x, tip.y, z - d.radius + SceneRenderer.tankLead) + dir * -tip.z
            fx.flash(m, V3(4, 2, 0.5), 1.1)
            fx.glow(m, V3(2.5, 1.2, 0.3), 1.8, 0.15)
            fx.smoke(m, 3, c: V3(0.6, 0.58, 0.55), size: 0.6, life: 0.7, a: 0.4, spread: 1.5)
            fx.shake = min(1, fx.shake + 0.08)
        } else {
            let tip = ul.mesh.tip * ul.scale
            let m = W(x + tip.x, tip.y, z - d.radius) + dir * -tip.z
            fx.flash(m, V3(0.6, 2.5, 3.5), 0.7)
            fx.glow(m, V3(0.4, 1.6, 2.5), 1.2, 0.12)
        }
    }

    // MARK: Support units

    func drawSupports() {
        let f = r.frame
        for s in sim.supports {
            let d = sim.content.supportDefs[s.def]
            let item = BuildItem(sim.content, .support, s.def)
            let age = Float(sim.tick - s.born) * sim.dt
            let pop = age < 0.5 ? max(0.01, easeOutBack(age / 0.5)) : 1
            let drop = age < 0.4 ? (1 - age / 0.4) * 4 : 0
            var z = s.z + exitRun
            let hit = sat(1 - Float(sim.tick - s.lastHit) / 8)
            var i: Instance
            let ul = supportLook[s.def]
            switch d.slot {
            case .front:
                z += SceneRenderer.tankLead
                i = Instance(W(s.x, drop, z), yaw: -sim.squadVX * 0.012, s: pop * ul.scale)
                if ul.rig == 7 {
                    i.anim = V4(time * 30, squadMoving ? 1 : 0, 7, turretYaw + sim.squadVX * 0.012)
                    i.ext = V4(0.5, 0, recoil, 0)
                } else {
                    // Walkers stride, and hop as they stomp.
                    let hop = stompT > 0.6 ? (stompT - 0.6) * 2 : 0
                    i = Instance(W(s.x, drop + hop, z), yaw: turretYaw, s: pop * ul.scale)
                    i.anim = V4(runPhase * 0.6, squadMoving ? 0.7 : 0.1, ul.rig, max(recoil, stompT))
                    i.ext = V4(0.6, 0, 0, 0)
                }
                f.decals.append(Frame.ground(W(s.x, 0.03, z), 1.6, 2.1, V3(0, 0, 0), 0.6, .blob))
                if squadMoving && fx.rng.f() < 0.15 {
                    fx.smoke(W(s.x + (fx.rng.f() < 0.5 ? -0.9 : 0.9), 0.2, z - 1.5), 1, c: V3(0.45, 0.42, 0.4), size: 0.35, life: 0.5, a: 0.25, spread: 0.5, rise: 0.6)
                }
                if !menuMode && s.maxArmor > 0 {
                    bar(W(s.x, 0.3, z + 2.7), w: 0.9, h: 0.1, frac: sat(s.armor / s.maxArmor), c: item.tint * 1.3)
                }
            case .flank:
                let cheer = sim.outcome == .won && !sim.continuesRun
                i = Instance(W(s.x, drop, z), yaw: cheer ? .pi * sat(endTime * 2) : -sim.squadVX * 0.02, s: ul.scale * pop)
                i.anim = cheer ? V4(time * 7, 1, 6, 0) : V4(runPhase, squadMoving ? 0.9 : 0.1, 1, s.fire > 0 ? 1 : 0)
                i.ext = V4(0.9, 0, -sim.squadVX * 0.008, 0)
                if ul.rig == 7 {
                    // Drones hover and bank into turns.
                    let q = simd_quatf(angle: -sim.squadVX * 0.02, axis: V3(0, 1, 0)) * simd_quatf(angle: max(-0.35, min(0.35, -sim.squadVX * 0.025)), axis: V3(0, 0, 1))
                    let k = ul.scale * pop
                    i = Instance(W(s.x, drop + sin(time * 3) * 0.15, z), rot: q, scale: V3(k, k, k))
                    i.anim = V4(time * 30, 0, 7, 0)
                    i.ext = V4(0.9, 0, s.fire > 0 ? 0.3 : 0, 0)
                    for a: Float in [-0.62, 0.62] { for o: Float in [-0.55, 0.55] {
                        f.add.append(Frame.ground(W(s.x + a * k, drop + 2.35 * k + sin(time * 3) * 0.15, z + o * k), 0.3, 0.3, item.tint * 1.5, 0.5, .glow))
                    } }
                }
                shadow(s.x, z, 0.8, 0.6)
                f.decals.append(Frame.ground(W(s.x, 0.05, z), 0.85, 0.85, item.tint * 1.8, 0.8, .marker, uv: V4(0.14, 0.4, 0, 0)))
                f.add.append(Frame.bill(W(s.x, 1.3, z), 1.3, item.tint, 0.3, .glow))
                if d.role == .medic && !menuMode { r.icons?.draw(d.icon, at: W(s.x, 2.9, z), h: 0.8, color: V3(0.5, 1, 0.6), alpha: 0.9, into: &f.text) }
            }
            i.tint = V4(1, 1, 1, max(hit * 0.25, sat(0.5 - age)))
            ul.mesh.batch.append(i)
        }
    }

    func drawSupportShot(_ p: Projectile) {
        let f = r.frame
        let d = sim.content.supportDefs[p.support]
        let dir = normalize(V3(p.vx, 0, -p.vz))
        // Shots leave at muzzle height and settle toward their targets.
        let ul = supportLook[p.support], tip = ul.mesh.tip * ul.scale
        let settle = sat((p.z - p.startZ) / 14)
        let y = mixf(tip.y, 1.2, settle)
        let at = W(p.x, y, p.z) + V3(-dir.z, 0, dir.x) * tip.x * (1 - settle)
        if d.role != nil && d.heavy != true {
            let pos = at, len = min(1.8, (p.z - p.startZ) * 0.5 + 0.3)
            f.add.append(Frame.axial(pos - dir * len, dir * len, 0.2, d.role == .medic ? V3(0.6, 3, 1.2) : V3(4, 2, 0.4), 1))
        } else if d.heavy == true {
            let pos = d.role != nil ? at : W(p.x, 1.2 - (p.z - p.startZ) / max(1, p.range) * 0.5, p.z)
            let len = min(1.8, (p.z - p.startZ) * 0.5 + 0.2)
            f.add.append(Frame.axial(pos - dir * len, dir * len, 0.28, V3(4, 1.8, 0.4), 1))
            f.add.append(Frame.bill(pos, 0.7, V3(3, 1.5, 0.4), 1, .glow))
        } else {
            let pos = W(p.x, 1.3, p.z)
            let len = min(2, (p.z - p.startZ) * 0.5 + 0.2)
            var s = Frame.axial(pos - dir * len, dir * len, 0.6, V3(0.5, 2.2, 3.5), 1, .bolt)
            s.uv.x = floor(time * 30)
            f.add.append(s)
            f.add.append(Frame.bill(pos, 0.7, V3(0.5, 2, 3), 1, .glow))
        }
    }

    /// Draws a cage with its prisoner and returns the height of its roof.
    func drawCage(_ b: Barrel, d: Float, x: Float, hit: Float, appear: Float) -> Float {
        let f = r.frame
        let s = b.radius / 1.3 * appear
        let item = BuildItem(sim.content, b.reward)
        let c = item?.tint ?? SceneRenderer.gold
        if let si = b.reward.support.flatMap({ sim.content.supportIndex($0) }) {
            let def = sim.content.supportDefs[si]
            var i: Instance
            let ul = supportLook[si]
            if def.slot == .front {
                i = Instance(W(b.x + 0.1 * s, 0.12, b.z + 0.2 * s), yaw: .pi - 0.5, s: (ul.rig == 7 ? 0.61 : 0.74) * s * ul.scale)
                i.anim = ul.rig == 7 ? V4(0, 0, 7, sin(time * 1.5) * 0.4) : V4(time * 3, 0.3, ul.rig, 0)
            } else {
                i = Instance(W(b.x, 0.12, b.z + 0.3 * s), yaw: .pi, s: (def.look == nil ? 1.0 : 0.9) * s * ul.scale)
                i.anim = V4(time * 6, 0.6, 6, 0)
                if ul.rig == 7 {
                    i = Instance(W(b.x, -0.2 * s + sin(time * 3) * 0.08, b.z), yaw: .pi, s: 0.7 * s * ul.scale)
                    i.anim = V4(0, 0, 7, 0)
                }
            }
            i.ext.x = 0.8
            ul.mesh.batch.append(i)
        } else if let m = reward(b.reward) {
            m.batch.append(Instance(W(b.x, 1.3 * appear, b.z), yaw: time, s: appear))
        }
        if let m = cage {
            var i = Instance(W(x, 0, b.z), s: s)
            i.tint.w = hit * 0.25
            m.batch.append(i)
        }
        f.decals.append(Frame.ground(W(b.x, 0.05, b.z), b.radius + 0.8, b.radius + 0.8, c * 1.6, 0.8 * sat(appear), .marker, uv: V4(0.1, 0.4, 12, 0)))
        f.add.append(Frame.card(W(b.x, 5, b.z + 0.5), 1.6, 5, c, 0.35 * sat(appear), .beam))
        let top = 2.6 * s
        if !menuMode, let it = item, d < 45 {
            let a = sat((45 - d) / 10)
            r.icons?.draw(it.icon, at: W(b.x, top + 2.3 + sin(time * 3) * 0.1, b.z), h: 1.8, color: c * 0.7 + 0.3, alpha: a, into: &f.text)
            r.font.draw("FREE " + it.name.uppercased(), at: W(b.x, top + 1.0, b.z), h: 0.95, color: c * 0.5 + 0.5, alpha: a, into: &f.text)
            if let syn = sim.synergy(b.reward) {
                r.font.draw(syn + " COMBO", at: W(b.x, top + 3.6, b.z), h: 0.75, color: SceneRenderer.gold * 1.5, alpha: a, into: &f.text)
            }
        }
        return top
    }

    // MARK: Choice gates and forks

    func gateColor(_ g: Gate) -> V3 {
        if g.route >= 0 { return rgb(threatHex(sim.content.stages[g.route].route?.threat ?? 1)) }
        if g.sacrifice > 0 { return SceneRenderer.pact }
        if g.reward?.weapon != nil { return SceneRenderer.gold }
        return BuildItem(sim.content, g.reward)?.tint ?? SceneRenderer.lime
    }

    func laneGuide(_ g: Gate, _ c: V3) {
        let z0 = sim.squadZ, len = (g.z - z0) / 2
        guard len > 0.5 else { return }
        let hw = min(g.width / 2 - 0.3, 1.8)
        r.frame.decals.append(Frame.ground(W(g.x, 0.06, z0 + len), hw, len, c * 1.6, 0.8, .lane, uv: V4(len / hw, 0, 0, 0)))
    }

    func gateFace(_ g: Gate) -> (icon: String, name: String) {
        if g.route >= 0 {
            let s = sim.content.stages[g.route]
            return ((s.route?.threat ?? 1) >= 3 ? "exclamationmark.triangle.fill" : "arrow.triangle.turn.up.right.diamond.fill", s.name.uppercased())
        }
        if let it = BuildItem(sim.content, g.reward) { return (it.icon, it.name.uppercased()) }
        guard let rw = g.reward else { return ("shippingbox.fill", "") }
        if let w = rw.weapon.flatMap({ sim.content.weaponIndex($0) }) { return (sim.content.weapons[w].icon ?? "scope", sim.content.weapons[w].name.uppercased()) }
        let icon = rw.fireRate != nil && rw.damage == nil ? "gauge.with.dots.needle.100percent" : (rw.troops != nil || rw.share != nil ? "person.2.fill" : "scope")
        return (icon, rewardLabel(rw) ?? rw.weapon.flatMap { sim.content.weaponIndex($0) }.map { sim.content.weapons[$0].name.uppercased() } ?? "")
    }

    func drawChoiceGate(_ g: Gate, _ d: Float) {
        let f = r.frame
        let c = gateColor(g)
        let fork = g.route >= 0
        let age = Float(sim.tick - g.born) * sim.dt
        let appear = sim.exiting ? max(0.01, easeOutBack((age - 0.8) / 0.6)) : rise(g.born, d)
        let fade: Float = g.used ? sat(1 + (d - exitRun) / 4) : 1
        if fade <= 0 { return }
        let on = g.id == chosenGate
        let hw = g.width / 2 - (fork ? 0.45 : 0.1)
        let hh: Float = (fork ? 2.3 : 1.9) * appear
        let dim: Float = chosenGate >= 0 && !on ? 0.55 : 1

        if fork {
            let row = sim.gates.filter { $0.row == g.row }.sorted { $0.x < $1.x }
            if row.first?.id == g.id {
                gantry?.batch.append(Instance(W(0, 0, g.z), scale: V3(1, appear, 1)))
                if let m = divider {
                    for k in row.indices.dropFirst() {
                        m.batch.append(Instance(W((row[k - 1].x + row[k].x) / 2, 0, g.z), scale: V3(1, appear, 1)))
                    }
                }
            }
            // The road beyond the fork glows in the route's color.
            f.decals.append(Frame.ground(W(g.x, 0.05, g.z + 14), hw, 14, c * 1.2, (on ? 0.8 : 0.4) * fade, .lane, uv: V4(14 / hw, 0, 0, 0)))
        }
        if !fork || gantry == nil {
            for s: Float in [-1, 1] {
                var i = Instance(W(g.x + s * hw, 0, g.z), scale: V3(1.1, hh / 1.5 * fade, 1.1))
                i.tint = V4(c, 0)
                post.batch.append(i)
            }
        }
        guard !g.used else { return }
        f.alpha.append(Frame.card(W(g.x, hh + 0.1, g.z), hw, hh, c * (on ? 1.5 : 0.9) * dim, 0.95, .gate,
                                  uv: V4(hw / max(0.1, hh), g.sacrifice > 0 ? 1 : 0, on ? 1 : 0, on ? 0.08 : 0)))
        f.add.append(Frame.card(W(g.x, hh * 2 + 0.1, g.z), hw, on ? 0.12 : 0.06, c * 3, 1, .rect, uv: V4(1, 0, 0, 0)))
        f.decals.append(Frame.ground(W(g.x, 0.05, g.z - 0.8), hw, 1.4, c * 1.5, 0.5 * dim, .glow))
        if on { laneGuide(g, c) }
        guard !menuMode, d < 60 else { return }
        let a = sat((60 - d) / 15) * (0.3 + 0.7 * sat((d - sim.halfDepth * 0.3) / 3)) * (on || chosenGate < 0 ? 1 : 0.75)
        // Neighboring names run together in the distance.
        let named = fork || sim.exiting ? a : a * sat((40 - d) / 10)
        let face = gateFace(g)
        let size = min(fork ? 2.0 : 2.6, g.width * 0.62) * (on ? 1.12 + sin(time * 6) * 0.04 : 1) * appear
        let y = hh * (fork ? 0.95 : 1.25)
        r.icons?.draw(face.icon, at: W(g.x, y, g.z - 0.15), h: size, color: c * 0.45 + 0.55, alpha: a, into: &f.text)
        // Long names wrap onto two lines.
        let words = face.name.split(separator: " ").map(String.init)
        let lines = words.count > 1 && r.font.width(face.name, 0.8) > g.width ? [words.dropLast().joined(separator: " "), words.last!] : [face.name]
        let widest = lines.map { r.font.width($0, 1) }.max() ?? 1
        let th = min(1.0, (g.width - (fork ? 1.2 : 0.5)) / max(0.5, widest))
        // Fork names sit inside the pane, clear of the gantry and the HUD.
        let base = fork ? hh * 1.6 : hh * 2 + 0.7
        for (k, l) in lines.reversed().enumerated() {
            r.font.draw(l, at: W(g.x, base + Float(k) * th * 0.85, g.z - 0.1), h: th, color: V3(1, 1, 1), alpha: named, into: &f.text)
        }
        if g.sacrifice > 0 {
            var gg = g
            gg.sacrifice *= 1 - sim.perkPower(.bloodPact)
            r.font.draw("-\(sim.count - gg.apply(sim.count))", at: W(g.x, 0.75, g.z - 0.2), h: 1.3, color: V3(1, 0.35, 0.35), alpha: a, into: &f.text)
        }
    }

    // MARK: Strikes

    func drawStrikes() {
        let f = r.frame
        for h in sim.hazards {
            if h.kind != .slam { drawTacticHazard(h); continue }
            guard let z = h.z else { continue }
            let len: Float = 9
            let c = W(h.x, 0.06, z)
            if h.done {
                let t = sat(Float(sim.tick - h.hitAt) / 30)
                f.decals.append(Frame.ground(c, h.halfWidth, len, V3(3, 1.2, 0.4), (1 - t) * 0.8, .rect, uv: V4(1, 0, 0, 0)))
                continue
            }
            let t = Float(sim.tick - h.start) / Float(max(1, h.hitAt - h.start))
            f.decals.append(Frame.ground(c, h.halfWidth, len, SceneRenderer.red * 1.6, 1, .hazard, uv: V4(t, len / h.halfWidth, 0, 0)))
            for k in 0..<3 {
                let off = Float(k - 1)
                let p = W(h.x + off * h.halfWidth * 0.45, (1 - t) * 26 + Float(k) * 1.5 * (1 - t), z + off * 3)
                if let m = shell { m.batch.append(Instance(p, s: 1.6)) }
                f.add.append(Frame.axial(p + V3(0, 2.5, 0), V3(0, -2.5, 0), 0.25, V3(4, 1.2, 0.3), 1))
                f.add.append(Frame.bill(p, 0.8, V3(3, 1, 0.3), 1, .glow))
            }
            if !menuMode {
                r.font.draw("!", at: W(h.x, 1.0, z + 5), h: 2.6 + sin(time * 18) * 0.3, color: V3(1, 0.3, 0.25), into: &f.text)
            }
        }
    }
}
