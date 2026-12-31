import Foundation

/// What a route holds in one run, known before the squad gets there.
public struct StageIntel {
    public var boss: Int?
    public var foes: [Int]
    public var cache: Bool
    public var contraband: Bool
    public var champion = false
}

extension RNG {
    mutating func shuffled<T>(_ a: [T]) -> [T] {
        var a = a
        if a.count > 1 { for i in stride(from: a.count - 1, to: 0, by: -1) { a.swapAt(i, int(i + 1)) } }
        return a
    }
    mutating func pick<T>(_ a: [T]) -> T? { a.isEmpty ? nil : a[int(a.count)] }
}

func niceRound(_ v: Float) -> Int {
    let v = max(1, v)
    let step: Float = v < 30 ? 1 : v < 200 ? 5 : v < 1000 ? 10 : v < 5000 ? 50 : 100
    return Int(max(step, (v / step).rounded() * step))
}

/// Assembles each stage of a run from authored chunks. Everything it decides follows from
/// the run seed, so a route previewed at a fork is the route that gets played.
extension Content {
    public func draw(seed: UInt64) -> RunDraw? {
        guard let d = director else { return nil }
        var r = Simulation.layoutRNG(seed, 0, 11)
        let guided = seed == guidedSeed
        let foes = guided ? (d.guidedFoes ?? d.specials) : Array(r.shuffled(d.specials).prefix(d.rosterSize))
        let base = weapons.filter { $0.proto == nil }.dropFirst().map { $0.id }.filter { !isLocked("weapon", $0) }
        var arsenal = run?.active?.armory == true ? base : Array(r.shuffled(base).prefix(d.arsenalSize))
        if guided, let g = d.guidedArsenal { arsenal = g }
        let regular = perkDefs.filter { !$0.isContraband && !isLocked("perk", $0.id) }.map { $0.id }
        var perks = Set(r.shuffled(regular).prefix(d.perkPool))
        // Every weapon in the arsenal can reach its prototype.
        for w in weapons { if let p = w.proto, arsenal.contains(p.base) { perks.insert(p.perk) } }
        return RunDraw(foes: foes, arsenal: arsenal, perks: perks)
    }

    /// Depths at which this run hides a support unit, and which side of the fork holds it.
    func caches(seed: UInt64) -> [Int: Bool] {
        guard let d = director, run != nil, !has(.lone) else { return [:] }
        let len = min(runLength, 12)
        var r = Simulation.layoutRNG(seed, 0, 12)
        let k = run?.active?.supports ?? 1
        var out: [Int: Bool] = [:]
        if seed == guidedSeed { return [1: false, 3: true] }
        let limit = max(1, Int((Float(d.maxCaches) * k).rounded()))
        let depths = r.shuffled(Array(1..<max(2, len - 1)))
        for dep in depths where out.count < limit {
            if out.isEmpty || r.unit() < d.supportChance * k { out[dep] = r.unit() < 0.5 }
        }
        return out
    }

    public func intel(stage i: Int, seed: UInt64) -> StageIntel? {
        let s = stages[i]
        guard let plan = s.plan, let route = s.route, let d = director, let draw = draw(seed: seed) else { return nil }
        var r = Simulation.layoutRNG(seed, i, 13)
        let guided = seed == guidedSeed
        let boss = (guided ? plan.bosses.first : r.pick(plan.bosses)).flatMap { bossIndex($0) }
        // Later acts field more of the run's roster.
        let depth = plan.tier ?? route.depth
        let want = min(draw.foes.count, 1 + (depth + 1) / 2 + (route.threat >= 3 ? 1 : 0))
        var pool = guided ? draw.foes : r.shuffled(draw.foes)
        if guided && route.depth > 0 { pool = Array(pool.dropFirst(route.depth % pool.count)) + pool.prefix(route.depth % pool.count) }
        for f in (plan.foes ?? []).reversed() where draw.foes.contains(f) || (depth > 1 && !guided) {
            pool.removeAll { $0 == f }; pool.insert(f, at: 0)
        }
        let foes = pool.prefix(want).compactMap { enemyIndex($0) }
        let hard = route.threat >= 3
        var cache = false
        if let side = caches(seed: seed)[route.depth] { cache = side == hard || plan.support != nil && (plan.support ?? 0) >= 1 }
        let cc = d.contrabandChance * (run?.active?.contraband ?? 1) * (commanderDef?.contraband ?? 1)
        let contra = route.depth > 0 && !(has(.bossRush) && route.depth % 3 != 0) && (plan.slots.contains("K") || r.unit() < cc)
        let champ = (plan.champion ?? 0) >= 1 || ((plan.champion ?? 0) > 0 && !guided && r.unit() < plan.champion!)
        return StageIntel(boss: boss, foes: foes, cache: cache, contraband: contra, champion: champ)
    }

    /// Builds the road for one route.
    func direct(stage i: Int, seed: UInt64, tracked: PlanDef? = nil) -> [StageEvent]? {
        let s = stages[i]
        guard let plan = tracked ?? s.plan, let route = s.route, let d = director, let info = intel(stage: i, seed: seed) else { return nil }
        var r = Simulation.layoutRNG(seed, i, 14)
        let mod = run?.active
        let hard = route.threat >= 3
        let foes = Set(info.foes.map { enemies[$0].id })
        let region = s.region ?? "harbor"
        let reg = self.region(region)
        let depth = plan.tier ?? route.depth

        // Shuffle the free slots between build picks.
        var slots: [Character] = [], act: [Character] = []
        func flush() {
            if seed != guidedSeed {
                for _ in 0..<6 {
                    act = r.shuffled(act)
                    if !zip(act, act.dropFirst()).contains(where: { $0 == $1 }) { break }
                }
            }
            slots += act; act = []
        }
        for c in plan.slots where c != " " {
            if "GfHLBXOR".contains(c) { act.append(c) } else { flush(); slots.append(c) }
        }
        flush()
        if info.cache && !slots.contains("U") { slots.insert("U", at: slots.count / 2) }
        if !info.cache { slots = slots.map { $0 == "U" ? "L" : $0 } }
        if info.contraband && !slots.contains("K") { slots.insert("K", at: max(1, slots.count * 2 / 3)) }
        if mod?.wreckage == true { slots.insert("O", at: slots.count / 3); slots.insert("O", at: slots.count * 3 / 4) }
        if has(.minefield) { slots.insert("M", at: slots.count / 3); slots.insert("M", at: slots.count * 3 / 4) }
        if route.depth == 0 && plan.tier == nil { slots.insert("I", at: 0) } else { slots.insert("E", at: 0) }

        let usable = d.chunks.filter { c in
            (c.region == nil || c.region == region) && (c.minDepth ?? 0) <= depth && (c.needs ?? []).allSatisfy { foes.contains($0) }
                && (c.role != "W" || (c.tags ?? []).contains("first") == (depth == 0))
        }
        var byRole: [String: [ChunkDef]] = [:]
        for c in usable { byRole[c.role, default: []].append(c) }
        var used = Set<String>()
        let tags = Set(plan.tags ?? [])

        func choose(_ slot: Character) -> ChunkDef? {
            var role = String(slot)
            if slot == "f" { role = "F" }
            if slot == "X" && (byRole["X"] ?? []).isEmpty { role = "F" }
            if slot == "R" && (byRole["R"] ?? []).isEmpty { role = "G" }
            if slot == "F" && depth > 0 && !(byRole["X"] ?? []).isEmpty && r.unit() < 0.25 * (mod?.specials ?? 1) { role = "X" }
            guard var opts = byRole[role], !opts.isEmpty else { return nil }
            if slot == "O" && mod?.wreckage == true && region == "harbor" {
                opts = d.chunks.filter { $0.role == "O" && ($0.needs ?? []).isEmpty && $0.region == "desert" }
            }
            let mood = hard ? "hard" : "safe"
            let fit = opts.filter { !($0.tags ?? []).contains(hard ? "safe" : "hard") }
            if !fit.isEmpty { opts = fit }
            let fresh = opts.filter { !used.contains($0.id) }
            if !fresh.isEmpty { opts = fresh }
            let liked = opts.filter { c in (c.tags ?? []).contains { tags.contains($0) } }
            if !liked.isEmpty && r.unit() < 0.7 { opts = liked }
            else if slot == "G" {
                let themed = opts.filter { ($0.tags ?? []).contains(mood) }
                if !themed.isEmpty && r.unit() < 0.6 { opts = themed }
            }
            let c = r.pick(opts)
            if let c = c { used.insert(c.id) }
            return c
        }

        let chunks = slots.compactMap { c in choose(c).map { (c, $0) } }
        // Spread the stage's growth over every chunk that gives soldiers.
        var authored: Float = 0
        for (_, c) in chunks where c.ref > 0 { authored += logf(1 + (c.growth ?? 0)) }
        let opening = chunks.first { $0.0 == "I" }?.1.growth ?? plan.start
        let grow = clamp(logf(max(1.05, plan.end / max(1, opening))) / max(0.1, authored), 0.1, 1.6)

        var out: [StageEvent] = []
        var z: Float = 0, n = plan.start, power = plan.power
        var group = 0
        let expo = rules.firepowerExponent
        func dps() -> Float { powf(max(1, n), expo) * power }
        let eliteRate = (plan.elites ?? 0) * (mod?.elites ?? 1)
        var prev: Character = " "
        let mirror: Float = r.unit() < 0.5 ? -1 : 1
        let ambushes = plan.ambush ?? 0
        let ambushAt = (0..<ambushes).map { (chunks.count * (2 * $0 + 1)) / (2 * ambushes) }
        let drift = mod?.drift ?? reg?.drift
        let mystery: Float = has(.mystery) ? 0.5 : (commanderDef?.gamble ?? 0)
        let allIn = has(.allIn), hunters = has(.hunters)

        for (ci, (slot, c)) in chunks.enumerated() {
            if ambushAt.contains(ci) && ci > 0 {
                var e = StageEvent(kind: .horde, at: z + c.length * 0.5)
                let k = Int(40 * clamp(0.6 + n / 100, 0.6, 1.5))
                let def = enemies[min(1, enemies.count - 1)]
                e.enemy = def.id; e.count = k; e.x = r.unit() < 0.5 ? -2.5 : 2.5; e.width = 5; e.depth = 4
                e.hpScale = dps() * 1.1 * plan.diff * (mod?.hordeHP ?? 1) / Float(k) / def.hp
                e.biteScale = n * 0.12 * (plan.threat ?? 1) * (mod?.bite ?? 1) / Float(k) / (def.bite ?? 1)
                e.ambush = true
                out.append(e)
            }
            let flip: Float = r.unit() < 0.5 ? -mirror : mirror
            if "FfXHOR".contains(prev) && "GLBW".contains(slot) { z += 4 }
            if "APCKS".contains(slot) { z += 4 }
            prev = slot
            let live = c.ref > 0
            let kn = live ? n / c.ref : 1
            let kd = live ? dps() / c.refDPS : 1
            let kg: Float = live ? grow : 1
            let light: Float = slot == "f" ? 0.75 : 1
            let diff = live ? plan.diff : 1
            group += 10

            func amount(_ v: Int, grow: Bool) -> Int {
                guard live else { return v }
                let a = niceRound(Float(abs(v)) * kn * (grow ? (v > 0 ? kg * (plan.recruits ?? 1) : max(0.5, min(1, kg))) : 1))
                return v < 0 ? -a : a
            }
            func reward(_ rw: RewardDef?) -> RewardDef? {
                guard var rw = rw, live else { return rw }
                rw.troops = rw.troops.map { amount($0, grow: true) }
                rw.blast = rw.blast.map { Float(niceRound($0 * kd)) }
                if let k = plan.recruits, let s = rw.share { rw.share = nil; rw.troops = niceRound(s * n * k * (plan.supply ?? 1)) }
                return rw
            }
            for var e in c.events {
                e.at += z
                e.x = e.x.map { $0 * flip }
                switch e.kind {
                case .gates:
                    let row = e.gates ?? []
                    let drifting = drift != nil && row.count == 2 && row.allSatisfy { $0.reward == nil && $0.slide == nil }
                    let hide = mystery > 0 && live && row.count >= 2 && row.allSatisfy { $0.reward == nil && $0.perPoint == nil } && r.unit() < mystery
                        ? r.int(row.count) : -1
                    e.gates = row.enumerated().map { gi, g in
                        var g = g
                        g.x *= flip
                        g.reward = reward(g.reward)
                        if live && g.reward == nil {
                            let span = Float(max(1, (g.max ?? 0) - (g.add ?? 0)))
                            g.add = g.add.map { amount($0, grow: true) }
                            g.max = g.max.map { amount($0, grow: true) }
                            if let m = g.mult, m > 1 {
                                // Past the opening, multipliers become flat rewards, which help a small squad most.
                                if depth > 0 { g.mult = nil; g.add = niceRound((m - 1) * n * kg * (plan.recruits ?? 1)) }
                                else { g.mult = ((1 + max(0.05, (m - 1) * kg)) * 100).rounded() / 100 }
                            }
                            if let p = g.perPoint { g.perPoint = p * kd * diff * span / Float(max(1, (g.max ?? 0) - (g.add ?? 0))) }
                        }
                        if gi == hide {
                            // A hidden gate pays double, or costs a share of what it would have paid.
                            let v = max(2, abs(g.add ?? Int(((g.mult ?? 1) - 1) * n)))
                            let bad = (g.add ?? 0) < 0 || (g.mult ?? 1) < 1
                            let stake = bad && plan.recruits != nil ? min(Float(v), n * (plan.recruits ?? 1) * (plan.supply ?? 1) * 0.12) : Float(v)
                            g.mult = nil; g.mystery = true
                            g.add = r.unit() < 0.6 ? niceRound(stake * 2) : -niceRound(Float(v) * 0.6)
                        } else if allIn && live && g.reward == nil && g.perPoint == nil {
                            let v = g.mult.map { ($0 - 1) * n } ?? Float(g.add ?? 0)
                            g.add = nil
                            g.mult = v >= 0 ? ((1 + clamp(v / n, 0.03, 0.5)) * 100).rounded() / 100 : 0.8
                        }
                        if drifting, let dr = drift {
                            g.x = g.x < 0 ? -2.1 : 2.1; g.width = 3.8; g.slide = 1.4; g.slideSpeed = dr
                        }
                        return g
                    }
                case .barrel:
                    e.reward = reward(e.reward)
                    if live { e.hp = e.hp.map { Float(niceRound($0 * kd * (e.style == .bomb ? 1 : diff))) } }
                    e.group = e.group.map { $0 + group }
                    if e.style == .pod && live {
                        e.hpScale = (e.hpScale ?? 1) * kd * diff
                        e.biteScale = (e.biteScale ?? 1) * kn * (plan.threat ?? 1)
                    }
                    if let sp = reg?.rolling, live, e.style != .bomb, e.style != .barricade, e.style != .flare, e.group == nil, r.unit() < 0.5 { e.roll = sp }
                case .horde:
                    let special = enemyIndex(e.enemy ?? "").map { enemies[$0].special } ?? false
                    if live {
                        var hp = (e.hpScale ?? 1) * kd * diff * light
                        var bite = (e.biteScale ?? 1) * kn * (plan.threat ?? 1) * light
                        if special {
                            if (mod?.specials ?? 1) > 1, let k = e.count { e.count = k + max(1, k / 2) }
                            if hunters, let k = e.count { e.count = k * 2; hp *= 0.7; bite *= 0.7 }
                        } else if let k = e.count, k > 8 {
                            let ck = (plan.crowd ?? 1) * (slot == "f" ? 0.65 : 1) * clamp(0.55 + n / 80, 0.55, 1)
                            let k2 = max(4, Int(Float(k) * ck))
                            let f = Float(k) / Float(k2)
                            e.count = k2; hp *= f; bite *= f
                            e.depth = e.depth.map { max(1.5, $0 * min(1.2, ck)) }
                        }
                        e.hpScale = hp; e.biteScale = bite
                    }
                    if eliteRate > 0 && e.elites == nil && (e.count ?? 0) >= 40 {
                        let want = eliteRate * Float(e.count ?? 0) / 100
                        let k = Int(want) + (r.unit() < want - want.rounded(.down) ? 1 : 0)
                        if k > 0 { e.elites = k }
                    }
                case .obstacle, .strike, .boss, .amp, .lesson: break
                }
                out.append(e)
            }
            // Light fodder in the gap ahead of the next chunk.
            if live && "GLBW".contains(slot) && c.length < 40 {
                let k = Int(30 * clamp(0.5 + n / 80, 0.5, 1.2))
                var e = StageEvent(kind: .horde, at: z + 9)
                e.enemy = enemies[0].id; e.count = k; e.x = 0; e.width = 10; e.depth = 3
                e.hpScale = dps() * 0.5 * diff * (mod?.hordeHP ?? 1) / Float(k) / enemies[0].hp
                e.biteScale = n * 0.06 * (mod?.bite ?? 1) / Float(k) / (enemies[0].bite ?? 1)
                out.append(e)
            }
            z += c.length
            if slot == "I" { n = c.growth ?? n } else { n *= 1 + (c.growth ?? 0) * kg }
            power += plan.power * (c.gain ?? 0) * 0.5
        }

        if let b = info.boss {
            z += 22
            var e = StageEvent(kind: .boss, at: z)
            e.boss = bosses[b].id
            e.hpScale = dps() / 1000 * plan.bossHP * (mod?.bossHP ?? 1)
            e.squad = Float(niceRound(n))
            if info.champion { e.elites = 1 }
            var h = StageEvent(kind: .horde, at: z + 16)
            let k = plan.escort ?? 200
            h.enemy = enemies[0].id; h.count = k; h.x = 0; h.width = 10.4; h.depth = 11
            h.hpScale = dps() * 4.5 * plan.diff * (mod?.hordeHP ?? 1) / Float(k) / enemies[0].hp
            h.biteScale = n * 0.15 * (mod?.bite ?? 1) / Float(k) / (enemies[0].bite ?? 1)
            out.append(e); out.append(h)
        }
        return out.enumerated().sorted { $0.element.at != $1.element.at ? $0.element.at < $1.element.at : $0.offset < $1.offset }.map { $0.element }
    }
}
