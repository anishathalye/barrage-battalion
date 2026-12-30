import Foundation

/// All tunable game content. Loaded from JSON so designers and the harness can
/// change balance without recompiling.
public struct Content: Codable {
    public var rules: Rules
    public var weapons: [WeaponDef]
    public var enemies: [EnemyDef]
    public var bosses: [BossDef]
    public var stages: [StageDef]

    public static func load(from url: URL) throws -> Content {
        let content = try JSONDecoder().decode(Content.self, from: Data(contentsOf: url))
        try content.validate()
        return content
    }

    public func weaponIndex(_ id: String) -> Int? { weapons.firstIndex { $0.id == id } }
    public func enemyIndex(_ id: String) -> Int? { enemies.firstIndex { $0.id == id } }
    public func bossIndex(_ id: String) -> Int? { bosses.firstIndex { $0.id == id } }

    public struct Invalid: Error, CustomStringConvertible { public let description: String }

    public func validate() throws {
        func check(_ ok: Bool, _ msg: @autoclosure () -> String) throws {
            if !ok { throw Invalid(description: msg()) }
        }
        try check(!weapons.isEmpty && !stages.isEmpty, "content needs weapons and stages")
        try check(rules.maxBodies > 0 && rules.tickRate > 0, "bad rules")
        for s in stages {
            try check(weaponIndex(s.startWeapon) != nil, "\(s.id): unknown weapon \(s.startWeapon)")
            try check(s.startSquad > 0, "\(s.id): empty start squad")
            var last: Float = -1
            for e in s.events {
                try check(e.at >= last, "\(s.id): events out of order at \(e.at)")
                last = e.at
                switch e.kind {
                case .gates: try check(!(e.gates ?? []).isEmpty, "\(s.id): empty gate row at \(e.at)")
                case .barrel:
                    try check(e.hp != nil, "\(s.id): barrel without hp at \(e.at)")
                    if let w = e.reward?.weapon { try check(weaponIndex(w) != nil, "\(s.id): unknown weapon \(w)") }
                case .horde:
                    try check(enemyIndex(e.enemy ?? "") != nil && (e.count ?? 0) > 0, "\(s.id): bad horde at \(e.at)")
                case .boss: try check(bossIndex(e.boss ?? "") != nil, "\(s.id): unknown boss at \(e.at)")
                }
            }
        }
        for b in bosses {
            try check(!b.phases.isEmpty, "\(b.id): no phases")
            for p in b.phases {
                for a in p.attacks where a.kind == .summon {
                    try check(enemyIndex(a.enemy ?? "") != nil, "\(b.id): unknown summon")
                }
            }
        }
    }
}

public struct Rules: Codable {
    public var tickRate: Int
    public var roadHalfWidth: Float
    public var advanceSpeed: Float
    public var steerSpeed: Float
    public var maxBodies: Int
    public var bodySpacing: Float
    public var maxSquadHalfWidth: Float
    public var spawnAhead: Float
    public var activateAhead: Float
    /// Effective shooters = n ^ firepowerExponent.
    public var firepowerExponent: Float
    public var maxProjectilesPerSecond: Float
    public var barrelContactLoss: Float
    public var scorePerSoldier: Int
    public var scorePerKill: Int
    public var scorePerBarrel: Int
    public var scorePerDodge: Int
    public var dodgeBoost: Float
    public var dodgeBoostTime: Float
    /// How strongly shots from the flanks converge on the squad's centre line (0 = parallel).
    public var aimConverge: Float?
    /// Sideways reach of shots when firing into a horde with no structure in line.
    public var hordeFan: Float?
}

public enum WeaponKind: String, Codable { case bullet, rocket }

public struct WeaponDef: Codable {
    public var id: String
    public var name: String
    public var kind: WeaponKind
    public var damage: Float
    public var fireRate: Float
    public var range: Float
    public var speed: Float
    public var spread: Float
    public var splash: Float
    public var knockback: Float
    public var maxStreams: Float
    public var structureMultiplier: Float
    public var levelBonus: Float
    /// Radius of the small burst a bullet makes on impact, so dense crowds fall in clumps.
    public var cleave: Float?
    /// How much more a weapon is worth against crowds than its single-target damage suggests.
    /// Used by autoplay bots and by the end-of-stage score.
    public var crowdValue: Float?

    public var dps: Float { damage * fireRate }
}

public enum EnemyBehavior: String, Codable { case shambler, sprinter, bloater }

public struct EnemyDef: Codable {
    public var id: String
    public var name: String
    public var behavior: EnemyBehavior
    public var hp: Float
    public var speed: Float
    public var radius: Float
    public var homing: Float
    public var cost: Int
    /// Fractional soldiers lost on contact. Overrides `cost` when present.
    public var bite: Float?
    public var mass: Float
    public var weave: Float?
    public var blastRadius: Float?
    public var blastDamage: Float?
    public var scale: Float
}

public struct GateDef: Codable {
    public var x: Float
    public var width: Float
    public var add: Int?
    public var mult: Float?
    /// Damage needed to raise the value by one. Absent for fixed gates.
    public var perPoint: Float?
    public var max: Int?
    public var slide: Float?
    public var slideSpeed: Float?
}

public struct RewardDef: Codable, Equatable {
    public var weapon: String?
    public var troops: Int?
    public var damage: Float?
    public var fireRate: Float?
    public var blast: Float?
}

public enum BarrelStyle: String, Codable { case drum, tires, bomb }

public enum EventKind: String, Codable { case gates, barrel, horde, boss }

public struct StageEvent: Codable {
    public var kind: EventKind
    public var at: Float
    public var gates: [GateDef]?
    public var x: Float?
    public var hp: Float?
    public var style: BarrelStyle?
    public var radius: Float?
    public var reward: RewardDef?
    public var enemy: String?
    public var count: Int?
    public var width: Float?
    public var depth: Float?
    public var hpScale: Float?
    public var biteScale: Float?
    public var boss: String?
    /// Boss only: the squad size its drops and escort bites are priced for.
    public var squad: Float?
    /// Barrels sharing a group are one choice: breaking any of them forfeits the rest.
    public var group: Int?
}

public struct StageDef: Codable {
    public var id: String
    public var name: String
    public var subtitle: String
    public var startSquad: Int
    public var startWeapon: String
    public var speed: Float?
    public var par: Int
    public var hint: String?
    public var events: [StageEvent]

    public var length: Float { events.last?.at ?? 1 }
}

public enum AttackKind: String, Codable { case slam, sweep, summon, dropGates, dropBarrel }

public struct AttackDef: Codable {
    public var kind: AttackKind
    public var windup: Float
    public var recover: Float
    public var width: Float?
    public var lanes: Int?
    public var loss: Float?
    public var enemy: String?
    public var count: Int?
    public var gates: [GateDef]?
    public var hp: Float?
    public var reward: RewardDef?
    public var needsArm: Bool?
}

public struct PhaseDef: Codable {
    public var below: Float
    public var speed: Float
    public var attacks: [AttackDef]
}

public struct BossDef: Codable {
    public var id: String
    public var name: String
    public var hp: Float
    public var radius: Float
    public var engageDistance: Float
    public var minDistance: Float
    public var crushPerSecond: Float
    public var armHP: Float?
    public var armOffset: Float?
    public var armRadius: Float?
    public var armBreakDamage: Float?
    public var summonScale: Float?
    public var summonBite: Float?
    /// Horde that streams in around the boss throughout the fight.
    public var escort: String?
    public var escortPerSecond: Float?
    public var phases: [PhaseDef]
}
