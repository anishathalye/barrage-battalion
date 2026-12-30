import Foundation

/// All tunable game content. Loaded from JSON so designers and the harness can
/// change balance without recompiling.
public struct Content: Codable {
    public var rules: Rules
    public var weapons: [WeaponDef]
    public var enemies: [EnemyDef]
    public var bosses: [BossDef]
    public var stages: [StageDef]
    public var attachments: [AttachmentDef]?
    public var perks: [PerkDef]?
    public var supports: [SupportDef]?
    public var reactions: ReactionRules?
    public var run: RunDef?
    public var commanders: [CommanderDef]?
    public var regions: [RegionDef]?
    public var director: DirectorDef?
    /// Set by `Content.forRun`: index of the commander leading this run.
    public var commander: Int?
    public var feats: [FeatDef]?
    public var modes: [ModeDef]?
    /// Set by `Content.forRun`: ids of items this player has not unlocked yet.
    public var locked: [String]?

    public var attachmentDefs: [AttachmentDef] { attachments ?? [] }
    public var perkDefs: [PerkDef] { perks ?? [] }
    public var supportDefs: [SupportDef] { supports ?? [] }
    public func attachmentIndex(_ id: String) -> Int? { attachmentDefs.firstIndex { $0.id == id } }
    public func perkIndex(_ id: String) -> Int? { perkDefs.firstIndex { $0.id == id } }
    public func supportIndex(_ id: String) -> Int? { supportDefs.firstIndex { $0.id == id } }
    public func stageIndex(_ id: String) -> Int? { stages.firstIndex { $0.id == id } }
    public var commanderDefs: [CommanderDef] { commanders ?? [] }
    public var commanderDef: CommanderDef? { commander.flatMap { commanderDefs.indices.contains($0) ? commanderDefs[$0] : nil } }
    public func commanderIndex(_ id: String) -> Int? { commanderDefs.firstIndex { $0.id == id } }
    public func region(_ id: String?) -> RegionDef? { regions?.first { $0.id == (id ?? "harbor") } }
    /// The weapon a prototype grew out of, or the weapon itself.
    public func baseWeapon(_ i: Int) -> Int { weapons[i].proto.flatMap { weaponIndex($0.base) } ?? i }
    public func act(of depth: Int) -> Int { run?.acts?.lastIndex { $0.first <= depth } ?? 0 }
    /// Standalone stages shown in the menu.
    public var operations: [Int] { stages.indices.filter { stages[$0].route == nil } }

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
        for w in weapons {
            if let p = w.proto {
                try check(weaponIndex(p.base) != nil && attachmentIndex(p.attachment) != nil && perkIndex(p.perk) != nil, "\(w.id): bad prototype")
            }
        }
        for c in commanderDefs {
            if let u = c.startSupport { try check(u == "*" || supportIndex(u) != nil, "\(c.id): unknown support") }
            if let p = c.startPerk { try check(p == "*" || p == "!" || perkIndex(p) != nil, "\(c.id): unknown perk") }
        }
        var all = stages
        if let d = director {
            for f in d.specials { try check(enemyIndex(f) != nil, "director: unknown enemy \(f)") }
            for ch in d.chunks {
                var s = stages[0]
                s.id = ch.id; s.route = nil; s.op = nil; s.variants = nil; s.events = ch.events; s.plan = nil
                all.append(s)
            }
        }
        for s in all {
            for b in s.plan?.bosses ?? [] { try check(bossIndex(b) != nil, "\(s.id): unknown boss \(b)") }
            try check(weaponIndex(s.startWeapon) != nil, "\(s.id): unknown weapon \(s.startWeapon)")
            try check(s.startSquad > 0, "\(s.id): empty start squad")
            for r in s.route?.next ?? [] { try check(stageIndex(r) != nil, "\(s.id): unknown route \(r)") }
            func checkReward(_ r: RewardDef?) throws {
                guard let r = r else { return }
                if let w = r.weapon { try check(w == "*" || w == "^" || weaponIndex(w) != nil, "\(s.id): unknown weapon \(w)") }
                if let a = r.attachment { try check(a == "*" || attachmentIndex(a) != nil, "\(s.id): unknown attachment \(a)") }
                if let p = r.perk { try check(p == "*" || p == "!" || perkIndex(p) != nil, "\(s.id): unknown perk \(p)") }
                if let u = r.support { try check(u == "*" || supportIndex(u) != nil, "\(s.id): unknown support \(u)") }
            }
            for r in (s.route?.spoils ?? []) + (s.route?.kit ?? []) { try checkReward(r) }
            for r in s.op?.kit ?? [] { try checkReward(r) }
            if let k = s.op?.commander { try check(commanderIndex(k) != nil, "\(s.id): unknown commander") }
            for layout in [s.events] + (s.variants ?? []) {
                var last: Float = -1
                for e in layout {
                    try check(e.at >= last, "\(s.id): events out of order at \(e.at)")
                    last = e.at
                    switch e.kind {
                    case .gates:
                        try check(!(e.gates ?? []).isEmpty, "\(s.id): empty gate row at \(e.at)")
                        for g in e.gates ?? [] { try checkReward(g.reward) }
                    case .barrel:
                        try check(e.hp != nil, "\(s.id): barrel without hp at \(e.at)")
                        try checkReward(e.reward)
                    case .obstacle: try check(e.obstacle != nil && e.x != nil && e.width != nil, "\(s.id): bad obstacle at \(e.at)")
                    case .amp: try check(e.x != nil && e.width != nil && e.hpScale != nil, "\(s.id): bad amplifier at \(e.at)")
                    case .strike: try check(e.width != nil, "\(s.id): strike without width at \(e.at)")
                    case .horde:
                        try check(enemyIndex(e.enemy ?? "") != nil && (e.count ?? 0) > 0, "\(s.id): bad horde at \(e.at)")
                    case .boss: try check(bossIndex(e.boss ?? "") != nil, "\(s.id): unknown boss at \(e.at)")
                    case .lesson: try check(e.text != nil, "\(s.id): lesson without text")
                    }
                }
            }
        }
        if let r = run { try check(stageIndex(r.start) != nil, "run: unknown start \(r.start)") }
        for m in modes ?? [] { try check(stageIndex(m.start) != nil, "\(m.id): unknown start") }
        for f in feats ?? [] {
            for u in f.unlocks ?? [] { try check(unlockName(u) != nil, "\(f.id): unknown unlock \(u)") }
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
    /// Sideways reach of one soldier's aim when picking a barrel or gate in its own lane.
    public var laneReach: Float?
    /// Extra damage against enemies directly ahead of the squad's centre.
    public var focusBonus: Float?
    /// Share of the advance speed kept while a choice row is just ahead.
    public var choicePace: Float?
    public var maxAttachments: Int?
    public var maxSupports: Int?
}

public enum WeaponKind: String, Codable { case bullet, rocket, grenade, arc, flame, disc, seeker }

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
    /// Heavy hits shatter chilled enemies.
    public var heavy: Bool?
    public var desc: String?
    public var icon: String?
    /// Pellets per shot, fanned across `fan` units of sideways travel per unit forward.
    public var pellets: Int?
    public var fan: Float?
    /// Share of damage lost at full range.
    public var falloff: Float?
    /// Enemies one shot passes through.
    public var pierce: Int?
    /// Multiplier against specials and elites.
    public var hunter: Float?
    /// Multiplier against shields and armor.
    public var breaker: Float?
    public var bounces: Int?
    public var chain: Int?
    public var chainRange: Float?
    /// Multiplier on damage to barrels and gates, to make up for a short reach.
    public var reachScale: Float?
    public var proto: ProtoDef?
    public var look: LookDef?
    public var sound: String?
    /// Share of each hit dealt again as burning.
    public var ignite: Float?

    public var dps: Float { damage * fireRate }
    public var lobbed: Bool { kind == .rocket || kind == .grenade || kind == .seeker }
}

public enum EnemyBehavior: String, Codable, CaseIterable { case shambler, sprinter, bloater, riot, saboteur, spitter, charger, screamer, leaper, burrower, mender, carrier }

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
    public var desc: String?
    /// Strength of the behavior: shield health, drain rate, spit loss, charge loss or aura speed.
    public var power: Float?
    /// Distance from the squad at which the behavior starts.
    public var reach: Float?
    public var look: LookDef?
    public var special: Bool { behavior != .shambler && behavior != .sprinter && behavior != .bloater }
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
    /// Share of the squad a sacrifice gate takes.
    public var sacrifice: Float?
    /// Granted when the gate is taken. A gate with a reward and no cost is a free choice.
    public var reward: RewardDef?
    /// The value stays hidden until the gate is taken.
    public var mystery: Bool?
}

public struct RewardDef: Codable, Equatable {
    public var weapon: String?
    public var troops: Int?
    public var damage: Float?
    public var fireRate: Float?
    public var blast: Float?
    /// Ids of build items. "*" draws one the squad does not own yet.
    public var attachment: String?
    public var perk: String?
    public var support: String?
    /// Share of the squad granted at once.
    public var share: Float?

    public var isBuild: Bool { attachment != nil || perk != nil || support != nil }
}

public enum BarrelStyle: String, Codable { case drum, tires, bomb, cage, barricade, flare, pod }

public enum EventKind: String, Codable { case gates, barrel, horde, boss, strike, obstacle, amp, lesson }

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
    /// Strike only: share of the soldiers caught in the lane that fall, and seconds of warning.
    public var loss: Float?
    public var warn: Float?
    public var obstacle: ObstacleKind?
    public var mutation: Mutation?
    /// Number of elites in the horde.
    public var elites: Int?
    /// Lesson text shown when the squad reaches this point.
    public var text: String?
    /// Barrels: speed at which they roll toward the squad. Obstacles: cycle phase or speed.
    public var roll: Float?
    /// Hordes: spring out close to the squad.
    public var ambush: Bool?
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
    /// Present on stages that belong to a run.
    public var route: RouteDef?
    public var look: Int?
    /// Alternative layouts. A run's seed picks one of these or `events`.
    public var variants: [[StageEvent]]?
    public var region: String?
    /// Which scenery of the region lines this stage.
    public var terrain: String?
    public var plan: PlanDef?
    public var op: OperationDef?

    public var layoutCount: Int { 1 + (variants?.count ?? 0) }

    public var length: Float { events.last?.at ?? 1 }
}

public enum AttackKind: String, Codable { case slam, sweep, summon, dropGates, dropBarrel, flood, hijack, rush, barrage, roll, blackout, pods, furnace }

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
    public var duration: Float?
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
    /// A weak point that shifts across the boss's body.
    public var weakRadius: Float?
    public var weakMultiplier: Float?
    public var weakPeriod: Float?
    /// After this many seconds the boss is exposed and takes growing damage.
    public var exposeAfter: Float?
    public var exposeRamp: Float?
    public var armName: String?
    public var height: Float?
    public var desc: String?
    /// Seconds a fallen partner of a pair stays down before the survivor revives it.
    public var pair: Float?
    public var look: LookDef?
    public var sound: String?
    /// Attack added to every phase when the boss is a champion.
    public var champion: AttackDef?
    /// Final bosses get their own music.
    public var finale: Bool?
}

public enum AttachmentKind: String, Codable { case incendiary, cryo, shock, ricochet, split, impact, corrosive, concussive }

public struct AttachmentDef: Codable {
    public var id: String
    public var name: String
    public var desc: String
    public var icon: String
    public var kind: AttachmentKind
    /// Meaning depends on the kind: burn share, slow share, arc share, bounce share, side-shot share, or bonus damage.
    public var power: Float
    public var duration: Float?
    public var radius: Float?
    public var count: Int?
    /// Worth as a share of squad power, for bots and pricing.
    public var value: Float
}

public struct ReactionRules: Codable {
    /// Shatter: extra damage as a share of the hit, and the burst radius.
    public var shatter: Float
    public var shatterRadius: Float
    public var detonate: Float
    public var detonateRadius: Float
    /// Share of reaction damage that applies to bosses.
    public var bossShare: Float
}

public enum PerkKind: String, Codable, CaseIterable {
    case countermand, lastStand, reserves, recruiter, salvage, banker, sidestep, frenzy
    case demolitions, catalyst, bloodPact, rally, giantSlayer, bulwark
    case commander, marksman, medic, overwatch, scavenger, vengeance
    case twinGate, amplifier, corpseBomb, ram, overcharge, slug, airstrike, phalanx, momentum, bounty
    case secondWind, martyr, spite, mirror, wildfire, echo, closeQuarters, hunter
    case glass, blackMarket, overdraft, volatile, tunnel, cursed, hotBarrel, bloodMoney
    case minelayer, napalm, shrapnel, executioner, overkill, decoy, flanker, centerline, toll, jackpot
    case insurance, conscript, pyromaniac, cryostasis, conductor, meltdown, domino, vulture, locksmith, quarry
    case adrenaline, bodyguard, entourage, arsenal, gambit, snowball, underdog, spotlight
    case roulette, famine, onetrick, moths, loan, shortfuse
}

public struct PerkDef: Codable {
    public var id: String
    public var name: String
    public var desc: String
    public var icon: String
    public var kind: PerkKind
    public var power: Float
    public var threshold: Float?
    public var value: Float
    /// Strength of the drawback. Perks with a cost are contraband and only come from contraband crates.
    public var cost: Float?
    public var isContraband: Bool { cost != nil }
}

public enum SupportSlot: String, Codable { case flank, front }

public struct SupportDef: Codable {
    public var id: String
    public var name: String
    public var desc: String
    public var icon: String
    public var slot: SupportSlot
    /// Damage per second as a share of the squad's, with a floor.
    public var share: Float
    public var minDPS: Float
    public var fireRate: Float
    public var range: Float
    public var splash: Float
    public var heavy: Bool?
    public var shock: Bool?
    /// Bites absorbed, as a share of the squad, and the share regained per second.
    public var armor: Float?
    public var regen: Float?
    public var radius: Float
    public var value: Float
    public var role: SupportRole?
    /// Medic: share of losses revived. Stomp: seconds of squad fire. Ram: share of barrel health smashed.
    public var power: Float?
    public var slow: Float?
    public var look: LookDef?
}

public struct RouteDef: Codable {
    public var depth: Int
    public var threat: Int
    public var threatText: String
    public var rewardText: String
    public var next: [String]?
    /// Offered on the road after the boss falls.
    public var spoils: [RewardDef]?
    /// Multiplier on the points earned during this stage.
    public var scoreMult: Float?
    /// Mode this stage belongs to. Nil is the standard run.
    public var mode: String?
    /// Handed to a squad that starts here.
    public var kit: [RewardDef]?
    /// A second row of spoils.
    public var bonus: [RewardDef]?
}

public struct RunDef: Codable {
    public var name: String
    public var start: String
    public var length: Int
    public var par: Int
    /// Stacking difficulty steps. Threat level N applies the first N.
    public var threats: [RunMod]?
    /// Run-wide twists. The first is the neutral one.
    public var twists: [RunMod]?
    /// Extra score per threat level.
    public var threatScore: Float?
    /// Threat level of the daily run.
    public var dailyThreat: Int?
    /// Set by `Content.forRun`: the combined modifiers in effect.
    public var active: RunMod?
    public var level: Int?
    public var twist: Int?
    public var acts: [ActDef]?
    /// Weapon levels kept when switching to another weapon.
    public var keepLevels: Float?
    public var mutators: [RunMod]?
    /// Set by `Content.forRun`.
    public var mode: String?
    public var picked: [String]?
}

/// A change to the rules of one run. Every number is a multiplier unless noted.
public struct RunMod: Codable {
    public var name: String
    public var desc: String
    public var hordeHP: Float?
    public var bite: Float?
    public var speed: Float?
    public var crowd: Float?
    public var bossHP: Float?
    public var escortBite: Float?
    public var recover: Float?
    public var expose: Float?
    public var warn: Float?
    public var loss: Float?
    /// Recruits from gates and barrels.
    public var recruits: Float?
    /// Recruits from gates only.
    public var gates: Float?
    public var barrelHP: Float?
    public var blast: Float?
    public var reaction: Float?
    public var support: Float?
    public var damage: Float?
    public var dodge: Float?
    /// Absolute limits.
    public var maxChoices: Int?
    public var maxAttachments: Int?
    public var elites: Float?
    public var specials: Float?
    public var supports: Float?
    public var contraband: Float?
    /// Sideways speed of rolling barrels, and drift of fixed gates. Absolute values.
    public var rolling: Float?
    public var drift: Float?
    /// Every weapon is in the arsenal.
    public var armory: Bool?
    /// Hazards and wrecks on every road.
    public var wreckage: Bool?
    public var id: String?
    /// Rule family, used for its icon.
    public var icon: String?
    /// Named rules this modifier switches on.
    public var rules: [Rule]?
    /// Mutators: extra score, as a share.
    public var score: Float?
}
