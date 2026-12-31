import Foundation

public enum Mutation: String, Codable, CaseIterable { case armor, split, regen, volatile }
public enum ObstacleKind: String, Codable, CaseIterable { case wreck, spikes, roller, snowball, door, vent }
public enum SupportRole: String, Codable { case gun, medic, stomp, ram, engineer, drone }

/// How a unit is drawn: its mesh in the model pack, animation rig, and scale.
public struct LookDef: Codable {
    public var mesh: String
    public var rig: Float?
    public var scale: Float?
}

/// A weapon that only exists once its base weapon, attachment and perk are held together.
public struct ProtoDef: Codable {
    public var base: String
    public var attachment: String
    public var perk: String
    public var effect: ProtoEffect
    public var power: Float
}

public enum ProtoEffect: String, Codable {
    case storm      // hits arc onward
    case inferno    // blasts leave burning ground
    case cluster    // blasts throw bomblets
    case rail       // shots pierce everything
    case flak       // hits burst
    case shatter    // every hit shatters
    case venom      // kills burst
    case dragon     // flames leave the road burning
    case saw        // discs grind through crowds
    case swarm      // missiles split on the way
}

public struct CommanderDef: Codable {
    public var id: String
    public var name: String
    public var icon: String
    public var desc: String
    public var rules: [String]
    public var color: [Float]
    public var mod: RunMod?
    /// Both barrels of a linked pair can be taken.
    public var unlinked: Bool?
    /// Most soldiers on the road. Recruits beyond it become veterancy.
    public var cap: Int?
    /// Share of each recruit beyond the cap that counts.
    public var overflow: Float?
    public var spacing: Float?
    public var width: Float?
    public var bodies: Int?
    public var steer: Float?
    public var pierce: Int?
    public var focus: Float?
    public var startSupport: String?
    public var startPerk: String?
    /// Multiplier on how often contraband turns up.
    public var contraband: Float?
    /// Act (1-based) that must be reached once before this commander is available.
    public var unlockAct: Int?
    /// Share of gates that hide a gamble.
    public var gamble: Float?
    /// Seconds between mines laid ahead of the squad.
    public var mines: Float?
    public var startWeapon: String?
}

public struct RegionDef: Codable {
    public var id: String
    public var name: String
    public var music: String?
    public var desc: String?
    /// The road is dark and flares light it.
    public var dark: Bool?
    /// Speed at which fixed gates slide.
    public var drift: Float?
    /// Speed at which barrels roll.
    public var rolling: Float?
}

public struct ActDef: Codable {
    public var name: String
    public var first: Int
}

/// A stretch of road authored against a reference squad. The director rescales it for where it lands.
public struct ChunkDef: Codable {
    public var id: String
    public var role: String
    public var length: Float
    /// Squad size and firepower the events were priced for. 0 keeps the numbers as authored.
    public var ref: Float
    public var refDPS: Float
    /// Squad growth the chunk is expected to give, as a share of the squad.
    public var growth: Float?
    /// Firepower the chunk is expected to add.
    public var gain: Float?
    public var tags: [String]?
    /// Special enemies the chunk features. It is only used when all of them are on this stage.
    public var needs: [String]?
    public var region: String?
    public var minDepth: Int?
    public var events: [StageEvent]
}

/// What the director builds for one route.
public struct PlanDef: Codable {
    public var slots: String
    public var start: Float
    public var end: Float
    /// Expected firepower per effective shooter at the start of the stage.
    public var power: Float
    public var diff: Float
    public var threat: Float?
    public var crowd: Float?
    public var bosses: [String]
    public var bossHP: Float
    public var escort: Int?
    public var elites: Float?
    /// Chunk tags this route prefers.
    public var tags: [String]?
    public var foes: [String]?
    public var support: Float?
    /// Multiplier on how long the boss holds out before it is exposed.
    public var bossHold: Float?
    /// Multiplier on the bite of the boss's escort.
    public var bossBite: Float?
    /// Chance the boss is a champion with an extra attack.
    public var champion: Float?
    /// Number of ambushes along the road.
    public var ambush: Int?
    /// Depth used for picking chunks, when it differs from the route depth.
    public var tier: Int?
    /// How hard the boss presses, from 0. Raises the pace and weight of its attacks.
    public var fury: Float?
    /// Endless only: how closely this leg follows the strength the squad brings, from 0 to 1.
    public var track: Float?
    /// Endless only: scale on the recruits bosses drop and perks earn, so squads stop compounding.
    public var supply: Float?
    /// Scale on recruits along the road once `track` has resized the plan.
    var recruits: Float?
}

public struct DirectorDef: Codable {
    public var chunks: [ChunkDef]
    public var specials: [String]
    public var rosterSize: Int
    public var arsenalSize: Int
    public var perkPool: Int
    public var supportChance: Float
    public var contrabandChance: Float
    /// Most support units offered in one run.
    public var maxCaches: Int
    public var guidedFoes: [String]?
    public var guidedArsenal: [String]?
    /// Chance that a row of perks offers the one that completes a prototype.
    public var protoChance: Float?
    /// First stage depth at which prototypes can form.
    public var protoDepth: Int?
    /// Share of the stage's expected squad that kill and barrel perks may recruit.
    public var recruitCap: Float?
    /// Share of the stage's starting squad in the reinforcements a depleted squad finds.
    public var reinforce: Float?
    /// Seconds a boss holds out before it enrages, as a multiple of its exposure time.
    public var enrage: Float?
    /// Share of boss health in weak-point damage that staggers it.
    public var stagger: Float?
    /// Damage multiplier on a boss outside its weak point.
    public var hide: Float?
}

/// What the director drew for one run.
public struct RunDraw {
    public var foes: [String]
    public var arsenal: [String]
    public var perks: Set<String>
}
