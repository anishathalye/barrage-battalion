import Foundation

public enum BotSkill: String, CaseIterable {
    /// Never steers.
    case idle
    /// Wanders without looking.
    case random
    /// Slow reactions, noisy aim, only considers the nearest choice, often misses telegraphs.
    case novice
    /// Reasonable play with human-like delay.
    case average
    /// Fast, accurate, looks ahead.
    case expert
}

public enum BotPreference: String, CaseIterable { case balanced, troops, weapons, synergy, reckless }

/// Scripted player used by the balance harness and the attract mode.
public final class Bot {
    public let skill: BotSkill
    public let preference: BotPreference
    var rng: RNG
    var nextThink = 0
    var goal: Float = 0
    var noise: Float = 0
    var ignored: [Int: Bool] = [:]
    var commitment: [Int: Bool] = [:]
    var whim: [Int: Float] = [:]
    /// Forces a side at forks: 0 left, 1 right.
    public var route: Int?
    /// Item ids this bot always prefers when offered.
    public var favorites: [String] = []

    public init(skill: BotSkill, preference: BotPreference = .balanced, seed: UInt64 = 7) {
        self.skill = skill
        self.preference = preference
        rng = RNG(seed: seed &* 31 &+ 17)
    }

    var reaction: Float {
        switch skill { case .expert: return 0.1; case .average: return 0.25; default: return 0.45 }
    }
    var aimError: Float {
        switch skill { case .expert: return 0.05; case .average: return 0.3; default: return 0.6 }
    }

    public func update(_ sim: Simulation) {
        if skill == .idle { return }
        if sim.tick >= nextThink {
            nextThink = sim.tick + max(1, Int(reaction / sim.dt))
            if skill == .random {
                if rng.unit() < 0.4 { goal = rng.range(-4, 4) }
            } else {
                goal = decide(sim) + rng.range(-aimError, aimError)
            }
        }
        sim.targetX = goal
    }

    func weaponValue(_ sim: Simulation, _ r: RewardDef) -> Float {
        // Value expressed in soldiers.
        let n = Float(max(4, sim.count))
        var v = Float(r.troops ?? 0)
        if let w = r.weapon, let wi = sim.content.weaponIndex(w) {
            let cur = sim.weaponDef, nw = sim.content.weapons[wi]
            func power(_ w: WeaponDef, _ lvl: Int) -> Float {
                w.dps * (1 + w.levelBonus * Float(lvl - 1)) * (w.crowdValue ?? 1)
            }
            let now = power(cur, sim.weaponLevel)
            let then = power(nw, wi == sim.weapon ? sim.weaponLevel + 1 : 1)
            var gain = (then / now - 1) * n * 1.3
            if preference == .weapons { gain = gain * 1.8 + n * 0.2 }
            if preference == .troops { gain *= 0.6 }
            v += gain
        }
        let boost = (r.damage ?? 0) / sim.damageMult + (r.fireRate ?? 0) / sim.rateMult
        v += boost * n * (preference == .weapons ? 1.6 : 1.1)
        if r.blast != nil { v += n * 0.3 }
        v += buildValue(sim, r) * n
        if preference == .troops { v += Float(r.troops ?? 0) * 0.8 }
        return v
    }

    /// Worth of a build item as a share of the squad.
    func buildValue(_ sim: Simulation, _ r: RewardDef) -> Float {
        guard r.isBuild else { return 0 }
        let c = sim.content
        var v: Float = 0
        var key = ""
        if let a = r.attachment.flatMap({ c.attachmentIndex($0) }) {
            let d = c.attachmentDefs[a]
            v += d.value; key = d.id
            if sim.attachments.count >= (sim.rules.maxAttachments ?? 3) { v -= c.attachmentDefs[sim.attachments[0]].value * 0.8 }
        }
        if let p = r.perk.flatMap({ c.perkIndex($0) }) {
            let d = c.perkDefs[p]
            var pv = d.value
            key = d.id
            switch d.kind {
            case .catalyst: pv *= (sim.hasShock && sim.hasAttachment(.incendiary)) || (sim.hasHeavy && sim.hasAttachment(.cryo)) ? 1.6 : 0.4
            case .demolitions: pv *= sim.hasHeavy ? 1.4 : 0.5
            case .lastStand: pv *= sim.count < 40 ? 1.5 : 0.4
            case .recruiter, .rally, .bulwark, .reserves: if preference == .troops { pv *= 1.6 }
            case .salvage, .frenzy, .giantSlayer, .marksman, .overwatch: if preference == .weapons { pv *= 1.5 }
            case .medic, .scavenger: if preference == .troops { pv *= 1.6 }
            case .commander: pv *= sim.supports.isEmpty ? 0.8 : 1.2
            default: break
            }
            v += pv
        }
        if let s = r.support.flatMap({ c.supportIndex($0) }) { v += c.supportDefs[s].value; key = c.supportDefs[s].id }
        if sim.synergy(r) != nil { v += preference == .synergy ? 0.6 : (skill == .novice ? 0 : 0.2) }
        if favorites.contains(key) { v += 5 }
        return v
    }

    /// A stable per-bot bias for one option, so bots of equal skill explore different builds.
    func bias(_ id: Int, _ amount: Float) -> Float {
        if let w = whim[id] { return w * amount }
        let w = rng.range(-1, 1)
        whim[id] = w
        return w * amount
    }

    func choose(_ sim: Simulation, _ row: [Gate]) -> Float {
        let n = Float(max(4, sim.count))
        if row[0].route >= 0 {
            if let r = route { return row[min(r, row.count - 1)].x }
            var best = row[0], bs = -Float.greatestFiniteMagnitude
            for g in row {
                let t = Float(sim.content.stages[g.route].route?.threat ?? 1)
                var s = bias(g.id, 1.2)
                switch preference {
                case .reckless: s += t * 2
                case .troops: s -= t
                default: s += skill == .expert ? t * 0.3 : -t * 0.3
                }
                if s > bs { bs = s; best = g }
            }
            return best.x
        }
        var best = row[0], bs = -Float.greatestFiniteMagnitude
        let spread: Float = skill == .novice ? 0.5 : (skill == .average ? 0.15 : 0.06)
        for g in row {
            let s = gateValue(sim, g, seconds: 0) / n + bias(g.id, spread)
            if s > bs { bs = s; best = g }
        }
        return best.x
    }

    /// Fraction of fire that lands on a focused target.
    let coverage: Float = 0.95

    func gateValue(_ sim: Simulation, _ g: Gate, seconds: Float) -> Float {
        var g2 = g
        if let r = g.reward {
            g2.sacrifice *= 1 - sim.perkPower(.bloodPact)
            var v = weaponValue(sim, r)
            if g.sacrifice > 0 && preference == .reckless { v *= 1.8 }
            return v + Float(g2.apply(sim.count) - sim.count)
        }
        if sim.countermandReady && !g.isGood && !g.shootable {
            if g2.mult > 0 { g2.mult = 1 / g2.mult } else { g2.value = -g2.value }
            return Float(g2.apply(sim.count) - sim.count)
        }
        if g.shootable {
            let dmg = sim.dps * coverage * (1 + sim.perkPower(.banker)) * max(0, seconds)
            g2.value = min(g.maxValue, g.value + Int((g.progress + dmg) / g.perPoint))
        }
        return Float(g2.apply(sim.count) - sim.count)
    }

    func decide(_ sim: Simulation) -> Float {
        let lo = sim.steerMin, hi = sim.steerMax
        let choice = sim.upcomingChoice
        if !choice.isEmpty && (sim.exiting || choice[0].z - sim.squadZ < 24) && !sim.hazards.contains(where: { !$0.done }) {
            return choose(sim, choice)
        }
        let look: Float = skill == .novice ? 22 : (skill == .average ? 28 : 32)

        // Dodge telegraphs.
        let live = sim.hazards.filter { !$0.done }
        var danger: [Hazard] = []
        for h in live {
            if ignored[h.id] == nil {
                let miss: Float = skill == .novice ? 0.25 : (skill == .average ? 0.1 : 0)
                ignored[h.id] = rng.unit() < miss
            }
            if ignored[h.id] == false { danger.append(h) }
        }

        var best: Float = sim.squadX
        var bestScore = -Float.greatestFiniteMagnitude
        func consider(_ x: Float, _ s: Float) {
            let cx = clamp(x, lo, hi)
            var sc = s - abs(cx - sim.squadX) * 0.02 * Float(max(5, sim.count)) * 0.2
            for h in danger {
                let o = h.halfWidth + sim.halfWidth - abs(cx - h.x)
                if o > 0 { sc -= 100000 + o * 10000 }
            }
            if sc > bestScore { bestScore = sc; best = cx }
        }

        let n = Float(max(4, sim.count))
        let range = sim.weaponDef.range

        // Nearest gate row.
        let ahead = sim.gates.filter { !$0.used && $0.z > sim.squadZ && $0.z - sim.squadZ < look }
        let row = ahead.min { $0.z < $1.z }
        let rowDist = row.map { $0.z - sim.squadZ } ?? 1000

        // Barrels.
        for b in sim.barrels where b.alive {
            let d = b.z - sim.squadZ
            guard d > 0, d < look, d < rowDist + 4 else { continue }
            let closing = (sim.inBossFight ? 0 : sim.speed) + b.drift
            let t = max(0, (min(d, range) - sim.halfDepth - b.radius) / max(1, closing))
            let cap = sim.dps * coverage * sim.weaponDef.structureMultiplier * (1 + sim.perkPower(.salvage)) * t
            let optimism: Float = skill == .novice ? 1.5 : (skill == .average ? 1.05 : 0.9)
            let aligned = abs(sim.squadX - b.x) < b.radius + 0.3
            // Swinging across to a second barrel late is how squads crash.
            let reachable = aligned || b.drift > 0 || d > 8 + sim.halfDepth + abs(sim.squadX - b.x) * 0.5
            if cap * optimism >= b.hp && reachable {
                let v = weaponValue(sim, b.reward)
                // Stick with a target already under fire.
                let commit: Float = aligned && b.hp < b.maxHP ? 1.5 : 1
                if b.group != 0 && b.hp == b.maxHP && sim.barrels.contains(where: { $0.group == b.group && $0.id != b.id && $0.hp < $0.maxHP * 0.7 }) { continue }
                if v > 0 { consider(b.x, v * commit * (1.6 - d / look)) }
            }
        }

        if let row = row {
            let closing = (sim.inBossFight ? 0 : sim.speed) + row.drift
            let t = min(rowDist, range) / max(1, closing)
            let urgency: Float = rowDist < 8 ? 1000 : 1
            for g in ahead where g.row == row.row {
                var v = gateValue(sim, g, seconds: t * 0.85)
                if skill == .novice && g.shootable { v = gateValue(sim, g, seconds: t * 0.4) }
                consider(g.x, v * urgency + 0.5)
            }
            if urgency > 1 { consider(sim.squadX, 0) }
        }

        // Horde: aim at the densest nearby column.
        var bins = [Float](repeating: 0, count: 12)
        let hw = sim.rules.roadHalfWidth
        for e in sim.enemies where e.z - sim.squadZ < 22 && e.z > sim.squadZ - 1 {
            let k = max(0, min(11, Int((e.x + hw) / (2 * hw) * 12)))
            let near = 1 - (e.z - sim.squadZ) / 22
            let w = e.bite * (0.3 + 2.5 * near * near)
            bins[k] += w
            if k > 0 { bins[k - 1] += w * 0.6 }
            if k < 11 { bins[k + 1] += w * 0.6 }
        }
        if let m = bins.max(), m > 0, let k = bins.firstIndex(of: m) {
            var x = -hw + (Float(k) + 0.5) / 12 * 2 * hw
            if skill == .novice { x = (x + sim.squadX) / 2 }
            consider(x, min(n * (sim.inBossFight ? 0.15 : (skill == .expert ? 0.9 : 0.6)), m * (skill == .expert ? 1.2 : 0.8)) + n * 0.03)
        }

        if let b = sim.boss, sim.inBossFight {
            let def = sim.content.bosses[b.def]
            consider(b.x, n * 0.25)
            consider(b.x - def.radius * 0.6, n * 0.2)
            consider(b.x + def.radius * 0.6, n * 0.2)
            if def.weakRadius != nil {
                let key = -b.weakNext
                if ignored[key] == nil { ignored[key] = rng.unit() < (skill == .novice ? 0.75 : (skill == .average ? 0.35 : 0)) }
                if ignored[key] == false { consider(b.x + b.weakX, n * 0.5) }
            }
            if b.hasArm && skill != .novice && b.hp > b.maxHP * 0.6 {
                consider(b.x + (def.armOffset ?? 2), n * (skill == .expert ? 0.6 : 0.3))
            }
        }

        consider(sim.squadX, 0.01)
        if !danger.isEmpty {
            var x = lo
            while x <= hi { consider(x, -abs(x - sim.squadX)); x += 0.5 }
            consider(hi, -abs(hi - sim.squadX))
        }

        // Avoid driving into a barrel we will not break.
        var out = best
        let closingBase: Float = sim.inBossFight ? 0 : sim.speed
        let threats = sim.barrels.filter { b in
            let d = b.z - sim.squadZ
            guard b.alive, b.drift == 0, b.style != .bomb, d > -1, d < 12 + sim.halfDepth else { return false }
            let t = max(0, (d - sim.halfDepth - b.radius) / max(1, closingBase + b.drift))
            let cap = sim.dps * coverage * sim.weaponDef.structureMultiplier * t
            if cap > b.hp * 1.1 && abs(best - b.x) < 1 && abs(sim.squadX - b.x) < 1.5 { return false }
            if skill == .novice {
                if commitment[b.id] == nil { commitment[b.id] = rng.unit() < 0.8 }
                return commitment[b.id]!
            }
            return true
        }
        func overlap(_ x: Float) -> Float {
            var o: Float = 0
            for b in threats { o += max(0, b.radius + sim.halfWidth + 0.5 - abs(x - b.x)) }
            for h in danger { o += max(0, h.halfWidth + sim.halfWidth * 0.6 - abs(x - h.x)) * 2 }
            return o
        }
        // Crossing in front of a nearby barrel is as bad as parking behind it.
        func crosses(_ x: Float) -> Bool {
            threats.contains { b in
                b.z - sim.squadZ < sim.halfDepth + 5 && (b.x - sim.squadX) * (b.x - x) < 0
            }
        }
        if !threats.isEmpty && (overlap(out) > 0 || crosses(out)) {
            var bestCost = Float.greatestFiniteMagnitude
            var x = lo
            while x <= hi + 0.01 {
                let c = overlap(x) * 10 + (crosses(x) ? 200 : 0) + abs(x - best) * 0.5 + abs(x - sim.squadX) * 0.5
                if c < bestCost { bestCost = c; out = x }
                x += 0.25
            }
        }
        return out
    }
}
