import Foundation

/// Everything a squad carries from one stage of a run into the next.
public struct Loadout: Equatable, Codable {
    public var count: Int
    public var weapon: Int
    public var weaponLevel = 1
    public var damageMult: Float = 1
    public var rateMult: Float = 1
    public var attachments: [Int] = []
    public var perks: [Int] = []
    public var supports: [Int] = []
    public var armor: Float = 0
    public var score = 0
    public var stats = Stats()
    public var path: [Int] = []
    public var runSeed: UInt64?
    public var revived = false
    public var spite: Float = 0
    public var side = -1
    public var stages = 0
    public var debt = 0
    public var gatesTaken = 0

    public init(count: Int, weapon: Int) { self.count = count; self.weapon = weapon }

    public static func == (a: Loadout, b: Loadout) -> Bool {
        a.count == b.count && a.weapon == b.weapon && a.weaponLevel == b.weaponLevel && a.damageMult == b.damageMult
            && a.rateMult == b.rateMult && a.attachments == b.attachments && a.perks == b.perks
            && a.supports == b.supports && a.score == b.score
    }
}

/// Resolved effects of the current build, recomputed whenever it changes.
struct BuildMods {
    var burn: Float = 0, burnTime: Float = 0
    var chill: Float = 0, chillTime: Float = 0
    var shock: Float = 0, shockCount = 0, shockRadius: Float = 0
    var ricochet: Float = 0, bounces = 0, ricochetRadius: Float = 0
    var split: Float = 0
    var impact: Float = 0
    var corrode: Float = 0
    var concuss: Float = 0
    var perks = [Int](repeating: -1, count: PerkKind.allCases.count)
    var power = [Float](repeating: 0, count: PerkKind.allCases.count)
    var threshold = [Float](repeating: 0, count: PerkKind.allCases.count)
    var cost = [Float](repeating: 0, count: PerkKind.allCases.count)

    @inline(__always) func has(_ k: PerkKind) -> Bool { perks[k.slot] >= 0 }
    @inline(__always) func p(_ k: PerkKind) -> Float { power[k.slot] }
    @inline(__always) func t(_ k: PerkKind, _ d: Float = 0) -> Float { perks[k.slot] >= 0 ? threshold[k.slot] : d }
    @inline(__always) func c(_ k: PerkKind) -> Float { cost[k.slot] }
}

extension PerkKind {
    static let slots: [PerkKind: Int] = Dictionary(uniqueKeysWithValues: allCases.enumerated().map { ($1, $0) })
    var slot: Int { PerkKind.slots[self]! }
}

extension Simulation {
    // MARK: Carry-over

    public var loadout: Loadout {
        var l = Loadout(count: count, weapon: weapon)
        l.weaponLevel = weaponLevel; l.damageMult = damageMult; l.rateMult = rateMult
        l.attachments = attachments; l.perks = perks; l.supports = supports.map { $0.def }
        l.armor = armor
        l.score = carriedScore + score
        l.stats = totalStats
        l.path = path
        l.runSeed = runSeed
        l.revived = tac.revived; l.spite = tac.spite
        l.side = mst.side; l.stages = mst.stages; l.debt = mst.debt; l.gatesTaken = mst.gatesTaken
        return l
    }

    /// Stats over the whole run so far.
    public var totalStats: Stats {
        var t = carriedStats
        t.kills += stats.kills; t.barrels += stats.barrels; t.barrelsMissed += stats.barrelsMissed
        t.dodges += stats.dodges; t.peak = max(t.peak, stats.peak)
        t.lostToHorde += stats.lostToHorde; t.lostToBarrels += stats.lostToBarrels; t.lostToGates += stats.lostToGates
        t.lostToBoss += stats.lostToBoss; t.lostToStrikes += stats.lostToStrikes; t.sacrificed += stats.sacrificed
        t.reactions += stats.reactions; t.absorbed += stats.absorbed; t.rewards += stats.rewards
        t.squadAtBoss = stats.squadAtBoss; t.bossSeconds = stats.bossSeconds
        t.weaponsTaken += stats.weaponsTaken; t.timeline += stats.timeline
        t.lostToHazards += stats.lostToHazards; t.eliteKills += stats.eliteKills
        for i in t.damage.indices { t.damage[i] += stats.damage[i] }
        for (k, v) in stats.losses { t.losses[k, default: 0] += v }
        for (k, v) in stats.tally { t.tally[k] = FeatBook.isPeak(k) ? max(t.tally[k] ?? 0, v) : (t.tally[k] ?? 0) + v }
        t.log.append(stageLog)
        if let w = stats.worst, w.share > (t.worst?.share ?? 0) { t.worst = w }
        return t
    }

    public var isRun: Bool { stage.route != nil }
    public var continuesRun: Bool { outcome == .won && chosenRoute != nil }

    /// The next stage of the run, carrying this build.
    public func nextStage(seed: UInt64) -> Simulation? {
        guard outcome == .won, let r = chosenRoute else { return nil }
        var l = loadout
        // Survivors are scored once, when the run ends.
        l.score -= survivorScore
        let s = Simulation(content: content, stage: r, seed: seed, loadout: l)
        s.origin.x = squadX
        s.squadX = squadX; s.targetX = squadX
        s.placeFormation()
        return s
    }

    public var runGrade: String {
        guard outcome == .won else { return "F" }
        return Simulation.grade(Float(carriedScore + score) / Float(max(1, content.run == nil ? stage.par : content.runPar)))
    }

    // MARK: Gaining items

    func rebuildMods() {
        var m = BuildMods()
        for i in attachments {
            let a = content.attachmentDefs[i]
            switch a.kind {
            case .incendiary: m.burn = a.power; m.burnTime = a.duration ?? 2
            case .cryo: m.chill = a.power; m.chillTime = a.duration ?? 2
            case .shock: m.shock = a.power; m.shockCount = a.count ?? 2; m.shockRadius = a.radius ?? 3
            case .ricochet: m.ricochet = a.power; m.bounces = a.count ?? 1; m.ricochetRadius = a.radius ?? 4
            case .split: m.split = a.power
            case .impact: m.impact = a.power
            case .corrosive: m.corrode = a.power
            case .concussive: m.concuss = a.power
            }
        }
        for i in perks {
            let p = content.perkDefs[i]
            let k = p.kind.slot
            m.perks[k] = i; m.power[k] = p.power; m.threshold[k] = p.threshold ?? 0; m.cost[k] = p.cost ?? 0
        }
        mods = m
    }

    func trigger(_ k: PerkKind) { if mods.has(k) { emit(.perkTriggered(index: mods.perks[k.slot])) } }

    public func hasPerk(_ k: PerkKind) -> Bool { mods.has(k) }
    public func hasAttachment(_ k: AttachmentKind) -> Bool { attachments.contains { content.attachmentDefs[$0].kind == k } }
    public var hasShock: Bool { mods.shock > 0 || weaponDef.kind == .arc || supports.contains { content.supportDefs[$0.def].shock == true } }
    public var hasHeavy: Bool {
        mods.impact > 0 || weaponDef.heavy == true || supports.contains { content.supportDefs[$0.def].heavy == true }
    }

    /// Name of the reaction this item would unlock with the current build.
    public func synergy(_ r: RewardDef) -> String? {
        if let pr = protoProgress(r), pr.parts == 3, protosOpen { return "PROTOTYPE" }
        let cold = mods.chill > 0, hot = mods.burn > 0 || weaponDef.ignite != nil
        if let a = r.attachment.flatMap({ content.attachmentIndex($0) }) {
            switch content.attachmentDefs[a].kind {
            case .cryo: return hasHeavy ? "SHATTER" : (mods.concuss > 0 ? "SHATTER" : nil)
            case .impact: return cold && !hasHeavy ? "SHATTER" : nil
            case .concussive: return cold && !hasHeavy ? "SHATTER" : nil
            case .corrosive: return hot ? "MELTDOWN" : nil
            case .incendiary: return hasShock ? "DETONATE" : (mods.corrode > 0 ? "MELTDOWN" : nil)
            case .shock: return hot && !hasShock ? "DETONATE" : nil
            default: return nil
            }
        }
        if let s = r.support.flatMap({ content.supportIndex($0) }) {
            let d = content.supportDefs[s]
            if d.shock == true && hot && !hasShock { return "DETONATE" }
            if d.heavy == true && cold && !hasHeavy { return "SHATTER" }
        }
        if let w = r.weapon.flatMap({ content.weaponIndex($0) }) {
            if content.weapons[w].heavy == true, cold, !hasHeavy { return "SHATTER" }
            if content.weapons[w].kind == .arc, hot, !hasShock { return "DETONATE" }
            if content.weapons[w].ignite != nil, !hot, hasShock { return "DETONATE" }
        }
        return nil
    }

    func gain(_ r: RewardDef) {
        if let a = r.attachment.flatMap({ content.attachmentIndex($0) }), !attachments.contains(a) {
            var old: Int?
            if attachments.count >= (rules.maxAttachments ?? 3) {
                // The attachment holding a prototype together is kept.
                let keep = weaponDef.proto.flatMap { content.attachmentIndex($0.attachment) }
                old = attachments.remove(at: attachments.firstIndex { $0 != keep } ?? 0)
            }
            attachments.append(a)
            rebuildMods()
            emit(.gained(kind: .attachment, index: a, replaced: old))
        }
        if let p = r.perk.flatMap({ content.perkIndex($0) }), !perks.contains(p) {
            perks.append(p)
            rebuildMods()
            emit(.gained(kind: .perk, index: p, replaced: nil))
            let d = content.perkDefs[p]
            switch d.kind {
            case .overdraft: addSoldiers(max(3, Int((Float(count) * d.power).rounded())))
            case .overcharge:
                for g in gates.indices where gates[g].shootable && !gates[g].used { gates[g].maxValue = overcharged(gates[g].maxValue) }
            case .amplifier:
                if let e = enemies.first(where: { $0.z > squadZ + 30 }) { addAmp(before: e.z) }
            default: gained(d)
            }
            if d.kind == .reserves {
                let cap = Int(d.threshold ?? 150)
                armor += max(10, Float(count) * 0.3)
                if count > cap {
                    armor += Float(count - cap) * d.power
                    count = cap
                    syncSoldiers()
                }
            }
        }
        if let s = r.support.flatMap({ content.supportIndex($0) }), !supports.contains(where: { $0.def == s }) {
            var old: Int?
            // One unit per slot: a second vehicle or hero replaces the first.
            let slot = content.supportDefs[s].slot
            let room = mods.has(.entourage) && slot == .flank ? 2 : 1
            let same = supports.indices.filter { content.supportDefs[supports[$0].def].slot == slot }
            if same.count >= room { old = supports.remove(at: same[0]).def }
            else if supports.count >= supportSlots { old = supports.removeFirst().def }
            addSupport(s, instant: false)
            layout()
            emit(.gained(kind: .support, index: s, replaced: old))
        }
        evolve()
    }

    func addSupport(_ s: Int, instant: Bool) {
        let d = content.supportDefs[s]
        let a = armorCap(d)
        supports.append(Support(def: s, x: squadX, z: squadZ, ox: 0, oz: 0, cooldown: 0.3, fire: 0, armor: a, maxArmor: a,
                                lastHit: -100, born: instant ? -1000 : tick))
        let i = supports.count - 1
        (supports[i].ox, supports[i].oz) = supportSpot(i)
        supports[i].x = squadX + supports[i].ox; supports[i].z = squadZ + supports[i].oz
    }

    func armorCap(_ d: SupportDef) -> Float { (d.armor ?? 0) > 0 ? max(6, Float(max(count, stats.peak)) * (d.armor ?? 0)) : 0 }

    // MARK: Offers

    /// Turns "*" placeholders into concrete items the squad lacks. `taken` keeps one row free of repeats.
    func resolve(_ r: RewardDef, taken: inout [String]) -> RewardDef {
        var r = r
        func draw(_ ids: [String], owned: [Int], allow: (Int) -> Bool = { _ in true }) -> String? {
            let free = ids.indices.filter { !owned.contains($0) && !taken.contains(ids[$0]) && allow($0) }
            guard !free.isEmpty else { return nil }
            return ids[free[offerRNG.int(free.count)]]
        }
        func fallback() { r.damage = (r.damage ?? 0) + 0.2 }
        let locks = !(content.locked ?? []).isEmpty
        if has(.lone) && r.support != nil { r.support = nil; r.perk = r.perk ?? "*" }
        if has(.pistol) && (r.weapon == "*" || r.weapon == "^") { r.weapon = nil; fallback() }
        if r.weapon == "*" {
            var w = drawWeapon()
            for _ in 0..<6 where taken.contains("w:" + (w ?? "")) { w = drawWeapon() }
            r.weapon = w
            if let w = w { taken.append("w:" + w) }
        } else if r.weapon == "^" { r.weapon = content.weapons[content.baseWeapon(weapon)].id }
        if let a = r.attachment {
            let ids = content.attachmentDefs.map { $0.id }
            let dup = content.attachmentIndex(a).map { attachments.contains($0) } ?? true
            let open: (Int) -> Bool = { !locks || !self.content.isLocked("attachment", ids[$0]) }
            r.attachment = dup ? draw(ids, owned: attachments, allow: open) : a
            // The first draw in a row leans toward a combo half the time, so combos stay within reach.
            if dup, !taken.contains(where: { ids.contains($0) }), offerRNG.unit() < 0.5 {
                let combos = ids.indices.filter { !attachments.contains($0) && open($0) && synergy(RewardDef(attachment: ids[$0])).map { $0 != "PROTOTYPE" } ?? false }
                if !combos.isEmpty { r.attachment = ids[combos[offerRNG.int(combos.count)]] }
            }
            if let x = r.attachment { taken.append(x) } else { fallback() }
        }
        if let p = r.perk {
            let ids = content.perkDefs.map { $0.id }
            let dup = content.perkIndex(p).map { perks.contains($0) } ?? true
            if dup {
                let defs = content.perkDefs
                let contra = p == "!"
                let pool = self.draw?.perks
                let ok: (Int) -> Bool = { i in
                    let k = defs[i].kind
                    if defs[i].isContraband != contra { return false }
                    if k == .commander && self.supports.isEmpty && self.isRun { return false }
                    if (k == .phalanx && self.mods.has(.momentum)) || (k == .momentum && self.mods.has(.phalanx)) { return false }
                    if k == .reserves && self.leader?.cap != nil { return false }
                    if k == .wildfire && self.mods.burn <= 0 && self.weaponDef.ignite == nil { return false }
                    if k == .echo && self.stage.route?.depth ?? 0 > 3 { return false }
                    if locks && self.content.isLocked("perk", ids[i]) { return false }
                    return self.perkFits(k)
                }
                r.perk = draw(ids, owned: perks) { ok($0) && (contra || pool == nil || pool!.contains(ids[$0])) } ?? draw(ids, owned: perks, allow: ok)
                if !contra, !taken.contains(where: { ids.contains($0) }), protosOpen, offerRNG.unit() < (content.director?.protoChance ?? 0.3) {
                    let base = content.weapons[content.baseWeapon(weapon)].id
                    for w in content.weapons {
                        guard let pr = w.proto, pr.base == base, let i = content.perkIndex(pr.perk), ok(i), !perks.contains(i),
                              attachments.contains(where: { content.attachmentDefs[$0].id == pr.attachment }) else { continue }
                        r.perk = pr.perk
                    }
                }
            }
            if let x = r.perk { taken.append(x) } else { fallback() }
        }
        if let s = r.support {
            let ids = content.supportDefs.map { $0.id }
            let owned = supports.map { $0.def }
            let dup = content.supportIndex(s).map { owned.contains($0) } ?? true
            if dup {
                let defs = content.supportDefs
                let busy = owned.map { defs[$0].slot }
                let open: (Int) -> Bool = { !locks || !self.content.isLocked("support", ids[$0]) }
                r.support = draw(ids, owned: owned) { !busy.contains(defs[$0].slot) && open($0) } ?? draw(ids, owned: owned, allow: open)
            }
            if let x = r.support { taken.append(x) } else { fallback() }
        }
        return r
    }

    /// The choice or fork row the squad is approaching, left to right.
    public var upcomingChoice: [Gate] {
        var best: Gate?
        for g in gates where !g.used && g.isSpecial && g.z > squadZ && g.z - squadZ < 30 {
            if best == nil || g.z < best!.z { best = g }
        }
        guard let b = best else { return [] }
        return gates.filter { $0.row == b.row }.sorted { $0.x < $1.x }
    }

    /// Which gate of a special row the squad would take from where it stands.
    public func choiceIndex(_ row: [Gate]) -> Int? {
        row.indices.min { abs(row[$0].x - squadX) < abs(row[$1].x - squadX) }
    }

    // MARK: End of a run stage

    func openExit() {
        guard let route = stage.route else { return }
        var z = squadZ + 26
        if let spoils = route.spoils, !spoils.isEmpty {
            let w = rules.roadHalfWidth * 2 / Float(spoils.count)
            let defs = spoils.enumerated().map { i, r in
                GateDef(x: -rules.roadHalfWidth + w * (Float(i) + 0.5), width: w - 0.2, reward: r)
            }
            spawnGates(defs, z: z, drift: 0)
            z += 34
        }
        if let more = route.bonus, !more.isEmpty {
            let w = rules.roadHalfWidth * 2 / Float(more.count)
            spawnGates(more.enumerated().map { i, r in GateDef(x: -rules.roadHalfWidth + w * (Float(i) + 0.5), width: w - 0.2, reward: r) }, z: z, drift: 0)
            z += 34
        }
        let next = forkOptions((route.next ?? []).compactMap { content.stageIndex($0) })
        guard !next.isEmpty else { return }
        let w = rules.roadHalfWidth * 2 / Float(next.count)
        spawnGates(next.indices.map { GateDef(x: -rules.roadHalfWidth + w * (Float($0) + 0.5), width: w - 0.3) }, z: z, drift: 0)
        for (k, s) in next.enumerated() { gates[gates.count - next.count + k].route = s }
        exitZ = z
    }

    // MARK: Taking gates

    func takeGate(_ i: Int) {
        var g = gates[i]
        gates[i].taken = true
        g.taken = true
        let passed = g
        defer { if passed.route < 0 { passedGate(passed) } }
        if g.route >= 0 {
            chosenRoute = g.route
            emit(.routeChosen(stage: g.route))
            return
        }
        if g.sacrifice > 0 {
            g.sacrifice *= 1 - mods.p(.bloodPact)
            if mods.has(.bloodPact) { trigger(.bloodPact) }
            let delta = g.apply(count) - count
            emit(.gateTaken(gate: g, delta: delta))
            removeSoldiers(-delta, cause: .sacrifice)
            stats.rewards += 1
            if let r = g.reward { grant(r, x: g.x, z: g.z) }
            return
        }
        if let r = g.reward {
            emit(.gateTaken(gate: g, delta: 0))
            stats.rewards += 1
            grant(r, x: g.x, z: g.z)
            if mods.has(.echo) && !tac.echoed && r.isBuild {
                // Echo copies one of the options left behind.
                for o in gates where o.row == g.row && o.id != g.id && o.sacrifice == 0 {
                    guard let x = o.reward, x.attachment != nil || (x.perk.flatMap { content.perkIndex($0) }.map { !content.perkDefs[$0].isContraband } ?? false) else { continue }
                    tac.echoed = true
                    trigger(.echo)
                    gain(x)
                    break
                }
            }
            return
        }
        var delta = g.apply(count) - count
        if g.dark { g.dark = false; gates[i].dark = false }
        if g.mystery { gates[i].mystery = false }
        if delta < 0 && mods.has(.countermand) && !countermandUsed {
            countermandUsed = true
            countermand(&g)
            gates[i].mult = g.mult; gates[i].value = g.value
            delta = g.apply(count) - count
            trigger(.countermand)
            emit(.gateFlipped(id: g.id, x: g.x, z: g.z))
        }
        if delta > 0 && gateGain != 1 { delta = max(1, Int((Float(delta) * gateGain).rounded(.up))) }
        if delta > 0 && mods.has(.twinGate) && !tac.twinned {
            tac.twinned = true
            delta = Int((Float(delta) * (1 + mods.p(.twinGate))).rounded())
            trigger(.twinGate)
        }
        if delta < 0 && mods.has(.bloodMoney) { delta = max(-count, Int((Float(delta) * (1 + mods.c(.bloodMoney))).rounded())) }
        if delta > 0 && mods.has(.mirror) {
            for o in gates where o.row == g.row && o.id != g.id && !o.taken && !o.isSpecial && o.sacrifice == 0 {
                let extra = o.apply(count) - count
                if extra > 0 { delta += max(1, Int(Float(extra) * mods.p(.mirror))); break }
            }
        }
        if g.mystery || !perks.isEmpty { delta = gateDelta(delta, g) }
        emit(.gateTaken(gate: g, delta: delta))
        if delta > 0 { stats.rewards += 1; addSoldiers(delta) } else if delta < 0 {
            removeSoldiers(-delta, cause: .gate)
            if mods.has(.spite) && count > 0 { tac.spite += mods.p(.spite); trigger(.spite) }
        }
    }

    func countermand(_ g: inout Gate) {
        if g.mult > 0 {
            g.mult = countermanded(g.mult)
            if stage.plan?.recruits != nil { g.value = turned(g.apply(count) - count); g.mult = 0 }
        } else { g.value = turned(-g.value) }
    }

    func countermanded(_ m: Float) -> Float { stage.plan == nil ? 1 / m : min(1.25, 1 / m) }

    public var countermandReady: Bool { mods.has(.countermand) && !countermandUsed }
    public func perkPower(_ k: PerkKind) -> Float { mods.p(k) }

    // MARK: Damage modifiers

    var buildDamage: Float {
        var m: Float = (1 + mods.impact) * runDamage * tacticDamage
        if tick < vengeanceUntil { m *= 1 + mods.p(.vengeance) }
        if mods.has(.lastStand) && Float(count) < mods.t(.lastStand) { m *= mods.p(.lastStand) }
        return m
    }

    public var currentRate: Float {
        let base = rateMult * (1 + mods.p(.hotBarrel)) * masteryRate
        return mods.has(.frenzy) ? base * (1 + min(mods.t(.frenzy), Float(streak) * mods.p(.frenzy))) : base
    }

    var blastScale: Float { (1 + mods.p(.demolitions) + mods.p(.volatile)) * runBlast }
    var reactionScale: Float { (1 + mods.p(.catalyst)) * runReaction }

    func provoke() {
        guard mods.has(.vengeance) else { return }
        // Announce it only after a lull, so steady chip damage does not flood the screen.
        if tick >= vengeanceUntil + ticks(4) || vengeanceUntil == 0 { trigger(.vengeance) }
        vengeanceUntil = tick + ticks(mods.t(.vengeance, 4))
    }

    /// Armor soaks combat losses first. Returns what gets through.
    func soak(_ n: Int, at p: (Float, Float)?) -> Int {
        guard armor >= 1, n > 0 else { return n }
        let s = min(n, Int(armor))
        armor -= Float(s)
        stats.absorbed += s
        emit(.armorHit(x: p?.0 ?? squadX, z: p?.1 ?? squadZ))
        return n - s
    }

    // MARK: Status and reactions

    /// One hit on an enemy, with the build's status effects and reactions.
    func strike(_ i: Int, _ dmg: Float, knock: Float, heavy: Bool, shock: Bool, squad: Bool) {
        guard enemies[i].alive else { return }
        var dmg = dmg
        let x = enemies[i].x, z = enemies[i].z
        if let rx = content.reactions {
            if heavy && enemies[i].chill > 0 {
                enemies[i].chill = 0
                let extra = dmg * rx.shatter * reactionScale
                dmg += extra
                react(.shatter, x, z, rx.shatterRadius, extra * 0.5)
            }
            let burning = enemies[i].burn > 0
            if squad && mods.concuss > 0 && !heavy && enemies[i].chill > 0 && tick - enemies[i].lastHit > 15 {
                enemies[i].chill = 0
                let extra = dmg * rx.shatter * 0.6 * reactionScale
                dmg += extra
                react(.shatter, x, z, rx.shatterRadius, extra * 0.5)
            }
            if enemies[i].corrode > 0 && (burning || (squad && mods.burn > 0)) && (enemies[i].id + tick) % 7 == 0 {
                let extra = dmg * rx.detonate * 0.6 * reactionScale
                dmg += extra
                react(.corrode, x, z, rx.detonateRadius, extra * 0.5)
            }
            if (shock && burning) || (squad && mods.burn > 0 && enemies[i].shock > 0 && !burning) {
                enemies[i].burn = 0; enemies[i].shock = 0
                let extra = max(dmg, enemies[i].burnDPS) * rx.detonate * reactionScale
                dmg += extra
                react(.detonate, x, z, rx.detonateRadius * blastScale, extra * 0.6)
                damageEnemy(i, dmg, knock: knock)
                return
            }
        }
        if squad {
            if mods.corrode > 0 { enemies[i].corrode = 3 }
            if mods.burn > 0 {
                enemies[i].burnDPS = max(enemies[i].burn > 0 ? enemies[i].burnDPS : 0, dmg * mods.burn / mods.burnTime)
                enemies[i].burn = mods.burnTime
            }
            if mods.chill > 0 && !heavy { enemies[i].chill = mods.chillTime }
        }
        if shock { enemies[i].shock = 1.5 }
        damageEnemy(i, dmg, knock: knock)
    }

    func react(_ k: Reaction, _ x: Float, _ z: Float, _ r: Float, _ dmg: Float) {
        // Bursts are rationed so a dense crowd cannot set off hundreds in one tick.
        guard reactionBudget >= 1 else { return }
        reactionBudget -= 1
        stats.reactions += 1
        if !inBossFight { score += 5 }
        emit(.reaction(kind: k, x: x, z: z, radius: r))
        pendingBursts.append((x, z, r, dmg))
        reactionBursts = true
    }

    /// Squad fire landing on one enemy.
    func squadHit(_ i: Int, _ dmg: Float, _ w: WeaponDef) {
        let heavy = mods.impact > 0 || w.heavy == true
        let x = enemies[i].x, z = enemies[i].z
        let shock = mods.shock > 0 || w.kind == .arc
        if heavy && mods.chill > 0 && enemies[i].chill <= 0 && tick - enemies[i].lastHit > 20 {
            // Carrying both, every other volley chills so the next heavy hit shatters.
            enemies[i].chill = mods.chillTime
            strike(i, dmg, knock: w.knockback, heavy: false, shock: false, squad: true)
            if !enemies[i].alive, let rx = content.reactions, rng.unit() < 0.2 {
                react(.shatter, x, z, rx.shatterRadius, dmg * rx.shatter * reactionScale * 0.5)
            }
        } else if shock && mods.burn > 0 && enemies[i].burn <= 0 {
            strike(i, dmg, knock: w.knockback, heavy: heavy, shock: false, squad: true)
            if !enemies[i].alive, let rx = content.reactions, rng.unit() < 0.2 {
                react(.detonate, x, z, rx.detonateRadius * blastScale, dmg * rx.detonate * reactionScale * 0.6)
            }
        } else {
            strike(i, dmg, knock: w.knockback * (mods.impact > 0 ? 2 : 1), heavy: heavy, shock: shock, squad: true)
        }
        if mods.shock > 0 { arc(from: i, x: x, z: z, n: mods.shockCount, r: mods.shockRadius, dmg: dmg * mods.shock) }
        if let n = w.chain { arc(from: i, x: x, z: z, n: n, r: w.chainRange ?? 4, dmg: dmg * 0.55) }
    }

    func arc(from i: Int, x: Float, z: Float, n: Int, r: Float, dmg: Float) {
        let cd = mods.p(.conductor)
        let r = r * (1 + cd)
        var left = n + (cd > 0 ? Int(mods.t(.conductor, 2)) : 0)
        var px = x, pz = z
        var hits: [Int] = []
        grid.forEach(x: x, z: z, radius: r) { j in
            guard left > 0, j != i, j < enemies.count, enemies[j].alive else { return }
            let dx = enemies[j].x - x, dz = enemies[j].z - z
            if dx * dx + dz * dz < r * r { hits.append(j); left -= 1 }
        }
        for j in hits {
            let tx = enemies[j].x, tz = enemies[j].z
            emit(.arc(x0: px, z0: pz, x1: tx, z1: tz))
            px = tx; pz = tz
            strike(j, dmg, knock: 0.5, heavy: false, shock: true, squad: false)
        }
    }

    /// Squad fire landing on the boss.
    func bossHit(_ dmg: Float, x: Float, heavy: Bool, squad: Bool, shock: Bool) {
        guard var b = boss, b.mode != .dead else { return }
        let def = content.bosses[b.def]
        var d = dmg * (1 + mods.p(.giantSlayer))
        if squad, weaponDef.proto != nil { d *= 1.2 }
        let weak = def.weakRadius.map { abs(x - (b.x + b.weakX)) < $0 } ?? false
        if fierce { d *= fierceHit(&b, def, dmg: dmg, weak: weak, squad: squad) }
        if weak {
            d *= (def.weakMultiplier ?? 1.5) * (1 + mods.p(.marksman) + mods.p(.spotlight))
            b.weakLastHit = tick
            stats.weakDamage += d
        }
        if b.exposed && !fierce {
            // Damage climbs ever faster once the boss is exposed, so no fight drags on.
            let t = max(0, Float(tick - bossStartTick) * dt - exposeTime(def))
            d *= 1.25 + (def.exposeRamp ?? 0.1) * t * (1 + t * 0.3)
        }
        if let rx = content.reactions {
            let share = rx.bossShare * reactionScale
            let cold = b.chill > 0, hot = b.burn > 0
            if heavy && cold {
                d += dmg * rx.shatter * share
                bossReact(.shatter, x, b.z - def.radius * 0.7)
            }
            if (shock && hot) || (squad && mods.burn > 0 && (mods.shock > 0 || shock) && hot) {
                d += dmg * rx.detonate * share
                bossReact(.detonate, x, b.z - def.radius * 0.7)
            }
            if squad {
                if mods.chill > 0 { b.chill = mods.chillTime }
                if mods.burn > 0 {
                    b.burnDPS = min(dps * mods.burn, b.burnDPS + dmg * mods.burn / mods.burnTime)
                    b.burn = mods.burnTime
                }
                if mods.shock > 0 { d += dmg * mods.shock * share }
                if mods.ricochet > 0 { d += dmg * mods.ricochet * share }
                if mods.corrode > 0 { d += dmg * mods.corrode * 0.6 }
                if mods.concuss > 0 { d += dmg * 0.1 }
                if let ig = weaponDef.ignite { d += dmg * ig * 0.3 }
                if mods.has(.closeQuarters) { d *= 1 + mods.p(.closeQuarters) * 0.5 }
            }
        }
        boss = b
        damageBoss(d, x: x)
    }

    func bossReact(_ k: Reaction, _ x: Float, _ z: Float) {
        guard tick - lastBossReact > 30 else { return }
        lastBossReact = tick
        stats.reactions += 1
        emit(.reaction(kind: k, x: x, z: z, radius: 2.5))
    }

    func resolveBursts() {
        reactionBudget = min(3, reactionBudget + 0.04)
        guard !pendingBursts.isEmpty else { return }
        tac.source = reactionBursts ? .reactions : .perks
        reactionBursts = false
        for (x, z, r, dmg) in pendingBursts {
            for j in enemies.indices where enemies[j].alive {
                let dx = enemies[j].x - x, dz = enemies[j].z - z
                if dx * dx + dz * dz < r * r { damageEnemy(j, dmg, knock: 4) }
            }
        }
        tac.source = .weapons
        pendingBursts.removeAll(keepingCapacity: true)
    }

    // MARK: Support units

    func updateSupports() {
        for i in supports.indices {
            let d = content.supportDefs[supports[i].def]
            var s = supports[i]
            if s.fire > 0 { s.fire -= dt }
            if (d.armor ?? 0) > 0 {
                s.maxArmor = max(s.maxArmor, armorCap(d))
                s.armor = min(s.maxArmor, s.armor + s.maxArmor * (d.regen ?? 0.05) * dt)
            }
            if d.role != nil { supportAbility(&s, d) }
            s.cooldown -= dt
            if s.cooldown <= 0 && !exiting {
                let power = max(d.minDPS, dps * d.share) / d.fireRate * (1 + mods.p(.commander)) * runSupport
                if fireSupport(s, d, power) { s.cooldown = 1 / d.fireRate; s.fire = 0.12 } else { s.cooldown = 0.1 }
            }
            supports[i] = s
        }
    }

    func fireSupport(_ s: Support, _ d: SupportDef, _ power: Float) -> Bool {
        let z0 = s.z + d.radius
        let heavy = d.heavy == true, shock = d.shock == true
        let speed: Float = heavy ? 40 : 70
        // Support units hold their own lane, reaching a little to either side.
        let reach: Float = d.role == .drone ? 11 : (d.slow != nil ? 5 : 3.5)
        var tx = s.x, tz = Float.greatestFiniteMagnitude
        var found = false
        for b in barrels where b.alive && b.style != .bomb && b.group == 0 && b.z > z0 && b.z - z0 < d.range && abs(b.x - s.x) < reach && b.z < tz {
            tx = b.x; tz = b.z; found = true
        }
        for g in gates where g.absorbs && g.z > z0 && g.z - z0 < d.range && abs(g.x - s.x) < g.width / 2 + 1 && g.z < tz {
            tx = clamp(s.x, g.x - g.width / 2 + 0.5, g.x + g.width / 2 - 0.5); tz = g.z; found = true
        }
        if !found {
            var best = Float.greatestFiniteMagnitude
            for e in enemies where e.alive && !e.hidden && e.z > z0 + 1 && e.z - z0 < d.range && abs(e.x - s.x) < reach + 1 {
                // Prefer targets that set off a reaction.
                var c = e.z - z0 + abs(e.x - s.x)
                if (heavy && e.chill > 0) || (shock && e.burn > 0) { c -= 8 }
                if d.role == .drone && (e.corrode > 0 || e.mutation != nil) { c -= 12 }
                if c < best { best = c; tx = e.x; tz = e.z; found = true }
            }
            if inBossFight, let b = boss, !found || best > 6 {
                let r = content.bosses[b.def].radius
                let bx = bossAimX(b)
                tx = clamp(s.x, bx - r * 0.7, bx + r * 0.7); tz = b.z; found = true
            }
        }
        guard found else { return false }
        let dz = max(2, tz - z0)
        projectiles.append(Projectile(x: s.x, z: z0, vx: (tx - s.x) * speed / dz, vz: speed, startZ: z0,
                                      range: heavy ? dz + 0.5 : d.range + 4, damage: power, weapon: weapon, alive: true, support: s.def))
        emit(.supportShot(def: s.def, x: s.x, z: z0))
        return true
    }

    func supportImpact(_ p: Projectile, kind: Int, idx: Int, z: Float) {
        let d = content.supportDefs[p.support]
        let heavy = d.heavy == true, shock = d.shock == true
        tac.source = .support
        defer { tac.source = .weapons }
        switch kind {
        case 1: damageGate(idx, p.damage)
        case 2: damageBarrel(idx, p.damage)
        case 4: bossHit(p.damage, x: p.x, heavy: heavy, squad: false, shock: shock)
        case 5: damageArm(p.damage)
        default: break
        }
        let r = d.splash * blastScale
        let area = (kind == 3 || kind == 0) ? p.damage : p.damage * 0.4
        if heavy { emit(.explosion(x: p.x, z: z, radius: r, big: false)) }
        if kind == 3 {
            if let sl = d.slow {
                enemies[idx].pinned = sl
                grid.forEach(x: p.x, z: z, radius: r) { j in if j < enemies.count && enemies[j].alive { enemies[j].pinned = sl } }
            }
            strike(idx, p.damage, knock: heavy ? 6 : 1, heavy: heavy, shock: shock, squad: false)
            if d.slow != nil { _ = cleave(x: p.x, z: z, r: r, dmg: p.damage * 0.6, knock: 1) }
            if shock { arc(from: idx, x: p.x, z: z, n: 3, r: r, dmg: p.damage * 0.4) }
        }
        if heavy {
            for j in enemies.indices where enemies[j].alive && j != (kind == 3 ? idx : -1) {
                let dx = enemies[j].x - p.x, dz = enemies[j].z - z
                if dx * dx + dz * dz < r * r { strike(j, area * 0.5, knock: 6, heavy: true, shock: false, squad: false) }
            }
        }
    }
}
