import Foundation

/// Rules that threat levels, mutators and operations switch on.
public enum Rule: String, Codable, CaseIterable {
    case enrage        // bosses enrage sooner
    case champions     // every boss is a champion
    case ambush        // hordes spring out close to the squad
    case barrage       // bosses add a rolling barrage
    case noSpoils      // safe routes pay no spoils
    case oneWay        // forks offer a single road
    case eliteOnly     // every road is an elite road
    case attrition     // part of the squad deserts between stages
    case brittle       // armor and shields regenerate slower
    case fog           // every road is dark
    case mystery       // many gates hide their value
    case contraband    // the run starts with contraband
    case lone          // no support units
    case stampede      // barrels roll at the squad
    case sliders       // gates slide
    case minefield     // vents and rollers litter the road
    case noProto       // prototypes never form
    case bossRush      // hordes are light, bosses are champions
    case glassRoad     // every loss is doubled and so is damage
    case tithe         // each choice gate costs soldiers
    case hunters       // specialists come in pairs
    case lastCall      // bosses crush from the start
    case volatile      // elites are volatile
    case regen         // elites regenerate
    case noMedkits     // nothing heals
    case pistol        // no new weapons drop
    case blind         // forks hide their intel
    case allIn         // every gate multiplies or divides
}

/// A handcrafted stage outside the run.
public struct OperationDef: Codable {
    /// What the operation teaches, in a few words.
    public var lesson: String
    public var brief: String
    public var chapter: String
    public var commander: String?
    public var kit: [RewardDef]?
    public var rules: [Rule]?
    /// Optional objective for a third star.
    public var goal: GoalDef?
    /// Training operations keep the gentler bosses.
    public var gentle: Bool?
    /// Multiplier on how long the boss holds out before it enrages.
    public var hold: Float?
    /// How hard the boss presses, from 0.
    public var fury: Float?
}

public struct GoalDef: Codable {
    public var stat: String
    public var goal: Int
    public var desc: String
    /// True when the stat must stay at or under the goal.
    public var atMost: Bool?
}

public struct FeatDef: Codable {
    public var id: String
    public var name: String
    public var desc: String
    public var stat: String
    public var goal: Int
    /// Counts across every run. Otherwise it must happen in one.
    public var total: Bool?
    /// Unlocks as "kind:id", such as "weapon:flamer".
    public var unlocks: [String]?
    public var icon: String?
}

public struct ModeDef: Codable {
    public var id: String
    public var name: String
    public var desc: String
    public var start: String
    public var length: Int
    public var par: Int
    public var rules: [Rule]?
}

extension Content {
    public var featDefs: [FeatDef] { feats ?? [] }
    public var modeDefs: [ModeDef] { modes ?? [] }
    public var mutators: [RunMod] { run?.mutators ?? [] }
    public func has(_ r: Rule) -> Bool { run?.active?.rules?.contains(r) ?? false }
    public var mode: ModeDef? { run?.mode.flatMap { m in modeDefs.first { $0.id == m } } }

    /// First stage of the mode this content was set up for.
    public var runStart: Int? { (mode?.start ?? run?.start).flatMap { stageIndex($0) } }
    public var runLength: Int { mode?.length ?? run?.length ?? 1 }
    public var runPar: Int { mode?.par ?? run?.par ?? 1 }

    /// Every item a feat can unlock.
    public var lockable: [String] { featDefs.flatMap { $0.unlocks ?? [] } }

    public func isLocked(_ kind: String, _ id: String) -> Bool {
        guard let l = locked, !l.isEmpty else { return false }
        return l.contains(kind + ":" + id)
    }

    public func unlockName(_ u: String) -> String? {
        let p = u.split(separator: ":").map(String.init)
        guard p.count == 2 else { return nil }
        let id = p[1]
        switch p[0] {
        case "weapon": return weaponIndex(id).map { weapons[$0].name }
        case "attachment": return attachmentIndex(id).map { attachmentDefs[$0].name }
        case "perk": return perkIndex(id).map { perkDefs[$0].name }
        case "support": return supportIndex(id).map { supportDefs[$0].name }
        case "commander": return commanderIndex(id).map { commanderDefs[$0].name }
        case "mode": return modeDefs.first { $0.id == id }?.name
        case "mutator": return mutators.first { $0.id == id }?.name
        default: return nil
        }
    }

    public func feat(unlocking u: String) -> FeatDef? { featDefs.first { $0.unlocks?.contains(u) ?? false } }

    /// Content for one operation, with its commander and rules applied.
    public func forOperation(_ i: Int) -> Content {
        guard let op = stages[i].op else { return self }
        var c = self
        var m = RunMod(name: stages[i].name, desc: "")
        if let k = op.commander.flatMap({ commanderIndex($0) }) {
            c.commander = k
            if let cm = commanderDefs[k].mod { m.stack(cm) }
        }
        m.rules = op.rules
        c.run?.active = m
        return c
    }
}
