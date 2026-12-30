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
    /// Region this bot heads for at forks, when offered.
    public var region: String?
    /// Tick at which the bot reacts to each telegraph.
    var notice: [Int: Int] = [:]
    var thumb: Float?
    var lapseUntil = 0
    var nextLapse = 0
    var seenWeak: Float = 0
    var weakKey = 0
    var weakAt = 0

    public init(skill: BotSkill, preference: BotPreference = .balanced, seed: UInt64 = 7) {
        self.skill = skill
        self.preference = preference
        rng = RNG(seed: seed &* 31 &+ 17)
    }

    func by(_ expert: Float, _ average: Float, _ novice: Float) -> Float {
        switch skill { case .expert: return expert; case .average: return average; default: return novice }
    }
    var reaction: Float { by(0.12, 0.25, 0.42) }
    var aimError: Float { by(0.1, 0.3, 0.55) }
    /// Seconds between a telegraph appearing and the thumb moving.
    var reflex: Float { by(0.25, 0.45, 0.65) }
    /// Fastest a thumb drags the squad, in metres per second.
    var thumbSpeed: Float { by(14, 10, 7.5) }

    public func update(_ sim: Simulation) {
        if skill == .idle { return }
        if skill == .random {
            if sim.tick >= nextThink {
                nextThink = sim.tick + max(1, Int(reaction / sim.dt))
                if rng.unit() < 0.4 { goal = rng.range(-4, 4) }
            }
            sim.targetX = goal
            return
        }
        if thumb == nil { thumb = sim.targetX; goal = sim.targetX; nextLapse = sim.tick + sim.ticks(rng.range(4, 10)) }
        // Attention wanders now and then.
        if sim.tick >= nextLapse {
            lapseUntil = sim.tick + sim.ticks(rng.range(0.3, by(0.5, 0.8, 1.1)))
            nextLapse = lapseUntil + sim.ticks(by(30, 12, 7) * rng.range(0.5, 1.5))
        }
        if sim.tick >= nextThink && (sim.tick >= lapseUntil || sim.exiting) {
            nextThink = sim.tick + max(1, sim.ticks(reaction * rng.range(0.8, 1.3)))
            goal = decide(sim) + rng.range(-aimError, aimError)
        }
        let step = thumbSpeed * sim.dt
        let t = (thumb ?? 0) + clamp(goal - (thumb ?? 0), -step, step)
        thumb = t
        sim.targetX = t
    }

    /// Whether the bot has had time to react to something that appeared at `start`.
    func noticed(_ sim: Simulation, _ id: Int, start: Int, miss: Float) -> Bool {
        if let at = notice[id] { return sim.tick >= at }
        var wait = reflex * rng.range(0.75, 1.4)
        if sim.darkness > 0.5 { wait *= 1.2 }
        if rng.unit() < miss { wait += rng.range(0.5, 1.0) }
        let at = start + sim.ticks(wait)
        notice[id] = at
        return sim.tick >= at
    }

    func weaponValue(_ sim: Simulation, _ r: RewardDef) -> Float {
        // Value expressed in soldiers.
        let n = Float(max(4, sim.count))
        var v = Float(r.troops ?? 0) + (r.share ?? 0) * n
        if let w = r.weapon, let wi = sim.content.weaponIndex(w) {
            let cur = sim.weaponDef
            let nw = sim.content.weapons[sim.prototype(weapon: wi, attachments: sim.attachments, perks: sim.perks) ?? wi]
            func power(_ w: WeaponDef, _ lvl: Int) -> Float {
                w.dps * (1 + w.levelBonus * Float(lvl - 1)) * (w.crowdValue ?? 1)
            }
            let now = power(cur, sim.weaponLevel)
            let then = power(nw, sim.levelAfter(wi))
            var gain = (then / now - 1) * n * 1.3
            if sim.isRun && wi != sim.content.baseWeapon(sim.weapon) && skill != .expert { gain += n * bias(wi + 90000, 0.25) }
            if favorites.contains(w) { gain += n * 5 }
            if preference == .weapons { gain = gain * 1.8 + n * 0.2 }
            if preference == .troops { gain *= 0.6 }
            v += gain
        }
        let boost = ((r.damage ?? 0) / sim.damageMult + (r.fireRate ?? 0) / sim.rateMult) * (1 + sim.perkPower(.blackMarket))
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
            case .demolitions: pv *= sim.hasHeavy || sim.weaponDef.lobbed ? 1.4 : 0.5
            case .lastStand: pv *= sim.count < 40 ? 1.5 : 0.4
            case .recruiter, .rally, .bulwark, .reserves: if preference == .troops { pv *= 1.6 }
            case .salvage, .frenzy, .giantSlayer, .marksman, .overwatch: if preference == .weapons { pv *= 1.5 }
            case .medic, .scavenger: if preference == .troops { pv *= 1.6 }
            case .commander: pv *= sim.supports.isEmpty ? 0.8 : 1.2
            case .volatile: pv *= sim.hasHeavy || sim.weaponDef.lobbed ? 1.4 : 0.3
            case .mirror, .spite, .bounty, .cursed, .bloodMoney: if preference == .troops { pv *= 1.5 }
            case .slug, .glass, .hotBarrel, .blackMarket, .closeQuarters, .tunnel: if preference == .weapons { pv *= 1.4 }
            case .overdraft: if (sim.stage.route?.depth ?? 0) >= 3 { pv *= 1.5 }; if preference == .troops { pv *= 1.3 }
            default: break
            }
            v += pv
        }
        if let s = r.support.flatMap({ c.supportIndex($0) }) {
            let d = c.supportDefs[s]
            v += d.value; key = d.id
            if let old = sim.supports.first(where: { c.supportDefs[$0.def].slot == d.slot }) { v -= c.supportDefs[old.def].value * 0.9 }
        }
        if let pr = sim.protoProgress(r), skill != .novice, !(pr.parts == 3 && sim.protosOpen) { v += pr.parts == 3 ? 0.12 : 0.04 }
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
            if let g = region.flatMap({ id in row.first { sim.content.stages[$0.route].region == id } }) { return g.x }
            var best = row[0], bs = -Float.greatestFiniteMagnitude
            for g in row {
                let t = Float(sim.content.stages[g.route].route?.threat ?? 1)
                var s = bias(g.id, 1.2)
                switch preference {
                case .reckless: s += t * 2
                case .troops: s -= t
                default: s += skill == .expert ? t * 0.3 : -t * 0.3
                }
                if preference != .reckless, sim.content.intel(stage: g.route, seed: sim.runSeed)?.cache == true { s += 1 }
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
        if g.hidden {
            // A hidden gate is judged by its odds.
            let n = Float(max(4, sim.count))
            if g.dark { return n * 0.05 }
            var taste: Float = preference == .reckless ? 0.2 : (skill == .expert ? 0.08 : 0.1)
            if sim.stage.op?.goal?.stat == "gambles" { taste = 0.25 }
            return n * max(0.01, taste + bias(g.id, 0.1))
        }
        var g2 = g
        if g.hijackAt > 0 { g2.value = -max(3, abs(g.maxValue)) }
        if let r = g.reward {
            g2.sacrifice *= 1 - sim.perkPower(.bloodPact)
            var v = weaponValue(sim, r)
            if g.sacrifice > 0 && (preference == .reckless || sim.stage.op?.goal?.stat == "sacrifices") { v *= 1.8 }
            return v + Float(g2.apply(sim.count) - sim.count)
        }
        if sim.countermandReady && !g.isGood && !g.shootable {
            if g2.mult > 0 { g2.mult = sim.countermanded(g2.mult) } else { g2.value = -g2.value }
            return Float(g2.apply(sim.count) - sim.count)
        }
        if g.shootable {
            let dmg = sim.dps * coverage * (1 + sim.perkPower(.banker)) * (sim.weaponDef.reachScale ?? 1) * (g.hijacked || g.hijackAt > 0 ? 1.5 : 1) * max(0, seconds)
            g2.value = min(g.maxValue, g.value + Int((g.progress + dmg) / g.perPoint))
        }
        let d = Float(g2.apply(sim.count) - sim.count)
        if d < 0 && sim.hasPerk(.bloodMoney) { return d * (1 + sim.mods.c(.bloodMoney)) }
        if d < 0 && sim.hasPerk(.spite) && -d < Float(sim.count) * 0.12 { return Float(sim.count) * sim.perkPower(.spite) + d }
        return d > 0 ? d * sim.gateGain : d
    }

    func decide(_ sim: Simulation) -> Float {
        var lo = sim.steerMin, hi = sim.steerMax
        if let (a, b) = sim.laneBounds { lo = a; hi = b }
        let choice = sim.upcomingChoice
        if !choice.isEmpty && (sim.exiting || choice[0].z - sim.squadZ < 24) && !sim.hazards.contains(where: { $0.live }) {
            return choose(sim, choice)
        }
        var look: Float = by(32, 28, 22)
        if sim.darkness > 0.5 { look = min(look, 20) }

        // Dodge telegraphs.
        let live = sim.hazards.filter { $0.live }
        var danger: [Hazard] = []
        let miss = by(0.01, 0.08, 0.2)
        for h in live where noticed(sim, h.id, start: h.start, miss: miss) || (h.done && h.linger > 0) { danger.append(h) }
        // With strikes queued on both sides, deal with the one that lands first.
        if let first = danger.filter({ !$0.done && $0.kind != .charge }).map({ $0.hitAt }).min() {
            danger.removeAll { !$0.done && $0.kind != .charge && $0.hitAt > first + sim.ticks(0.5) }
        }
        var soonest = Float.greatestFiniteMagnitude
        var road: [(Hazard, Float)] = []
        for o in sim.obstacles where o.kind != .wreck && !o.hit {
            let dist = o.z - o.halfLength - sim.squadZ
            var eta = dist / max(1, sim.speed)
            switch o.kind {
            case .roller, .snowball:
                guard o.moving else { continue }
                eta = (dist - sim.halfDepth * 0.6) / (o.speed + (sim.inBossFight ? 0 : sim.speed))
                guard eta < by(1.8, 1.6, 1.3) else { continue }
            case .door, .vent:
                guard o.shutAtArrival, dist < Simulation.settle + by(6, 2, -3) else { continue }
            default:
                guard dist < by(15, 13, 11) else { continue }
            }
            if noticed(sim, o.id, start: sim.tick, miss: miss) {
                road.append((Hazard(id: o.id, x: o.x, halfWidth: o.halfWidth, start: 0, hitAt: 0, loss: o.loss, wasInside: false, done: false), eta))
                soonest = min(soonest, eta)
            }
        }
        for (h, eta) in road where eta < soonest + 0.6 { danger.append(h) }
        // Pick a side of an approaching wreck and stay on it.
        if let o = sim.obstacles.first(where: { $0.kind == .wreck && $0.side == 0 && $0.z - $0.halfLength - sim.squadZ < 18 }) {
            let road = sim.rules.roadHalfWidth
            let left = o.x - o.halfWidth + road, right = road - (o.x + o.halfWidth)
            if commitment[o.id] == nil {
                func worth(_ side: Float) -> Float {
                    var s: Float = (sim.squadX - o.x) * side * 0.05
                    for b in sim.barrels where b.alive && abs(b.z - o.z) < o.halfLength + 6 && (b.x - o.x) * side > 0 { s += weaponValue(sim, b.reward) / Float(max(4, sim.count)) }
                    for g in sim.gates where !g.used && abs(g.z - o.z) < o.halfLength + 6 && (g.x - o.x) * side > 0 { s += gateValue(sim, g, seconds: 2) / Float(max(4, sim.count)) }
                    for q in sim.obstacles where q.kind == .spikes && abs(q.z - o.z) < o.halfLength + 4 && (q.x - o.x) * side > 0 { s -= q.loss }
                    for e in sim.enemies where abs(e.z - o.z) < o.halfLength + 10 && (e.x - o.x) * side > 0 { s -= e.bite / Float(max(4, sim.count)) * 0.3 }
                    return s
                }
                commitment[o.id] = left < 2.5 ? false : right < 2.5 ? true : worth(-1) >= worth(1)
            }
            if commitment[o.id] == true { hi = max(lo, o.x - o.halfWidth - sim.halfWidth * 0.6 - 0.1) }
            else { lo = min(hi, o.x + o.halfWidth + sim.halfWidth * 0.6 + 0.1) }
        }

        let zone = sim.mods.has(.flanker) ? 1 : (sim.mods.has(.centerline) ? -1 : 0)
        var best: Float = sim.squadX
        var bestScore = -Float.greatestFiniteMagnitude
        func consider(_ x: Float, _ s: Float) {
            let cx = clamp(x, lo, hi)
            var sc = s - abs(cx - sim.squadX) * 0.02 * Float(max(5, sim.count)) * 0.2
            if zone != 0 && skill != .novice && ((zone > 0) == (abs(cx) > 1.9)) { sc += Float(max(5, sim.count)) * 0.08 }
            for h in danger {
                let o = h.halfWidth + sim.halfWidth - abs(cx - h.x)
                if o > 0 { sc -= 100000 + o * 10000 }
            }
            if sc > bestScore { bestScore = sc; best = cx }
        }

        let n = Float(max(4, sim.count))
        let range = sim.structureRange
        let sm = sim.weaponDef.structureMultiplier * (sim.weaponDef.reachScale ?? 1)
        var ram = sim.perkPower(.ram)
        for s in sim.supports where sim.content.supportDefs[s.def].role == .ram { ram = max(ram, sim.content.supportDefs[s.def].power ?? 0.5) }

        // Nearest gate row.
        let ahead = sim.gates.filter { !$0.used && $0.z > sim.squadZ && $0.z - sim.squadZ < look }
        let row = ahead.min { $0.z < $1.z }
        let rowDist = row.map { $0.z - sim.squadZ } ?? 1000

        // Barrels.
        for b in sim.barrels where b.alive {
            let d = b.z - sim.squadZ
            guard d > 0, d < look, d < rowDist + 4 else { continue }
            let closing = (sim.inBossFight ? 0 : sim.speed) + b.drift
            var t = max(0, (min(d, range) - sim.halfDepth - b.radius) / max(1, closing))
            if b.style == .pod { t = b.hatch > 0 ? Float(b.hatch - sim.tick) * sim.dt : max(0, (min(d, range) - 9) / max(1, closing)) }
            if b.style == .flare && sim.inBossFight { t = 4 }
            let cap = sim.dps * coverage * sm * (1 + sim.perkPower(.salvage)) * t
            let optimism: Float = skill == .novice ? 1.5 : (skill == .average ? 1.05 : 0.9)
            let aligned = abs(sim.squadX - b.x) < b.radius + 0.3
            // Swinging across to a second barrel late is how squads crash.
            let reachable = aligned || (b.drift > 0 && !b.rolling) || d > 8 + sim.halfDepth + abs(sim.squadX - b.x) * 0.5
            if cap * optimism >= b.hp - b.maxHP * ram && reachable {
                var v = b.style == .barricade ? n * 0.05 : weaponValue(sim, b.reward)
                if b.style == .flare { v = n * (sim.inBossFight ? by(1.2, 0.9, 0.4) : 0.3) }
                if b.style == .pod { v = n * by(0.7, 0.5, 0.3) }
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
            if row.hijacked || row.hijackAt > 0 {
                consider(row.x > 0 ? lo : hi, n * 0.3 * urgency)
            }
        }
        if skill != .novice, let a = sim.amps.first(where: { $0.z > sim.squadZ && $0.z - sim.squadZ < 10 }) { consider(a.x, n * 0.25) }

        // Horde: aim at the densest nearby column.
        var bins = [Float](repeating: 0, count: 12)
        let hw = sim.rules.roadHalfWidth
        for e in sim.enemies where e.z - sim.squadZ < min(26, look + 4) && e.z > sim.squadZ - 1 && !e.hidden {
            let beh = sim.content.enemies[e.def].behavior
            let special = sim.content.enemies[e.def].special
            if !special && e.z - sim.squadZ >= 22 { continue }
            let k = max(0, min(11, Int((e.x + hw) / (2 * hw) * 12)))
            let near = max(0, 1 - (e.z - sim.squadZ) / 22)
            var w = e.bite * (0.3 + 2.5 * near * near)
            if special && skill != .novice {
                switch beh {
                case .saboteur, .spitter, .screamer, .mender, .carrier: w += n * 0.5
                case .leaper, .burrower: w += n * 0.3
                case .riot: w *= sim.weaponDef.lobbed || sim.weaponDef.kind == .arc ? 1.5 : 0.5
                default: break
                }
            }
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
            if b.twins.count == 2 {
                for (i, t) in b.twins.enumerated() where !t.down {
                    let o = b.twins[1 - i]
                    // Skilled bots wear the pair down evenly.
                    let lead = (t.hp - o.hp) / t.maxHP
                    var s = n * 0.3 + (abs(sim.squadX - t.x) < 1.5 ? n * 0.1 : 0)
                    if skill != .novice { s += lead * n * 1.5 }
                    consider(t.x, s)
                }
            } else {
                consider(b.x, n * 0.25)
                consider(b.x - def.radius * 0.6, n * 0.2)
                consider(b.x + def.radius * 0.6, n * 0.2)
            }
            if def.weakRadius != nil {
                let key = -b.weakNext
                if ignored[key] == nil { ignored[key] = rng.unit() < by(0.05, 0.3, 0.65) }
                if weakKey != key { weakKey = key; weakAt = sim.tick + sim.ticks(reflex * rng.range(1, 2.2)) }
                if sim.tick >= weakAt { seenWeak = b.weakX }
                if ignored[key] == false { consider(b.x + seenWeak, n * 0.7) }
            }
            if b.hasArm && skill != .novice && b.hp > b.maxHP * 0.6 {
                consider(b.x + (def.armOffset ?? 2), n * (skill == .expert ? 0.6 : 0.3))
            }
        }

        consider(sim.squadX, 0.01)
        if sim.hasPerk(.momentum) && skill != .novice && danger.isEmpty && abs(best - sim.squadX) < 0.5 && !sim.inBossFight {
            best = clamp(best + dsin(sim.time * 3) * 0.9, lo, hi)
        }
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
            guard b.alive, b.drift == 0 || b.rolling, b.style != .bomb, b.style != .flare, b.style != .pod, d > -1, d < 12 + sim.halfDepth else { return false }
            let t = max(0, (d - sim.halfDepth - b.radius) / max(1, closingBase + b.drift))
            let cap = sim.dps * coverage * sm * t
            if ram > 0 && b.hp - cap < b.maxHP * ram { return false }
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

extension Bot {
    /// Plays a run from its start up to `depth` and returns the build carried there,
    /// so a test can begin partway through a run with a believable squad.
    public static func headStart(content: Content, depth: Int, seed: UInt64, favorites: [String] = []) -> Loadout? {
        guard depth > 0, let first = content.runStart else { return nil }
        var best: Loadout?, bestDepth = 0
        for attempt in 0..<8 {
            // After a few losses on this run's own road, borrow a build from another run.
            let road = attempt < 3 ? seed : seed &+ UInt64(attempt) &* 7919
            var sim = Simulation(content: content, stage: first, seed: road)
            var reached = 0
            while reached < depth {
                let b = Bot(skill: .expert, seed: UInt64(attempt * 100 + reached + 1))
                b.favorites = favorites
                sim.recordEvents = false
                let limit = content.rules.tickRate * 600
                while sim.outcome == .running && sim.tick < limit { b.update(sim); sim.step() }
                guard let n = sim.nextStage(seed: UInt64(reached + 1)) else { break }
                sim = n
                reached += 1
                // Remember the build as it arrived, in case the next stage is lost.
                if reached > bestDepth {
                    var l = sim.loadout
                    l.score = 0; l.stats = Stats(); l.runSeed = seed
                    best = l; bestDepth = reached
                }
            }
            if reached == depth { break }
        }
        return best
    }
}
