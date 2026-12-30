import Foundation

public struct RNG {
    public var state: UInt64
    public init(seed: UInt64) { state = seed &+ 0x9E37_79B9_7F4A_7C15 }
    public mutating func next() -> UInt64 {
        state &+= 0x9E37_79B9_7F4A_7C15
        var z = state
        z = (z ^ (z >> 30)) &* 0xBF58_476D_1CE4_E5B9
        z = (z ^ (z >> 27)) &* 0x94D0_49BB_1331_11EB
        return z ^ (z >> 31)
    }
    public mutating func unit() -> Float { Float(next() >> 40) / Float(1 << 24) }
    public mutating func range(_ a: Float, _ b: Float) -> Float { a + (b - a) * unit() }
    public mutating func int(_ n: Int) -> Int { n <= 0 ? 0 : Int(next() % UInt64(n)) }
}

/// Deterministic sine approximation, so results do not depend on libm.
@inline(__always) public func dsin(_ x: Float) -> Float {
    let twoPi: Float = 6.2831853
    var t = x / twoPi
    t -= t.rounded(.down)
    // t in [0,1); map to triangle-based parabola.
    let u = t * 2 - 1            // [-1,1]
    let y = 4 * u * (1 - abs(u)) // parabola
    return -(0.775 * y + 0.225 * y * abs(y))
}
@inline(__always) public func dcos(_ x: Float) -> Float { dsin(x + 1.5707963) }
@inline(__always) func clamp(_ v: Float, _ a: Float, _ b: Float) -> Float { v < a ? a : (v > b ? b : v) }

public struct Soldier {
    public var x: Float
    public var z: Float
    public var slotX: Float
    public var slotZ: Float
    public var born: Int
    public var id: Int
    public var fire: Float
    /// Offset from the squad centre. The whole formation moves as one body.
    public var ox: Float = 0
    public var oz: Float = 0
}

public struct Support {
    public var def: Int
    public var x: Float
    public var z: Float
    public var ox: Float
    public var oz: Float
    public var cooldown: Float
    public var fire: Float
    public var armor: Float
    public var maxArmor: Float
    public var lastHit: Int
    public var born: Int
    public var ability: Float = 0
}

public struct Gate {
    public var id: Int
    public var row: Int
    public var baseX: Float
    public var x: Float
    public var z: Float
    public var width: Float
    public var value: Int
    public var mult: Float
    public var perPoint: Float
    public var maxValue: Int
    public var progress: Float
    public var slide: Float
    public var slideSpeed: Float
    public var drift: Float
    public var used: Bool
    public var taken: Bool
    public var lastHit: Int
    public var born: Int
    public var sacrifice: Float = 0
    public var reward: RewardDef?
    /// Index of the stage this fork leads to.
    public var route: Int = -1
    /// Tick at which the Hijacker rewrites this gate.
    public var hijackAt = 0
    public var hijacked = false
    public var drained = false
    /// Hidden until taken.
    public var mystery = false
    /// Hidden by darkness until lit or close.
    public var dark = false
    public var hidden: Bool { mystery || dark }

    public var isChoice: Bool { reward != nil && sacrifice == 0 }
    public var isSpecial: Bool { reward != nil || route >= 0 }
    public var shootable: Bool { perPoint > 0 }
    /// Maxed gates let fire pass through to whatever stands behind.
    var absorbs: Bool { shootable && !used && value < maxValue }
    public var isGood: Bool { sacrifice > 0 ? false : (mult > 0 ? mult >= 1 : value >= 0) }
    public func apply(_ n: Int) -> Int {
        if sacrifice > 0 { return Swift.max(Swift.min(1, n), n - Int((Float(n) * sacrifice).rounded())) }
        if mult > 0 { return Swift.max(mult >= 1 ? n : 0, Int((Float(n) * mult).rounded())) }
        return Swift.max(0, n + value)
    }
}

public struct Barrel {
    public var id: Int
    public var x: Float
    public var z: Float
    public var radius: Float
    public var hp: Float
    public var maxHP: Float
    public var style: BarrelStyle
    public var reward: RewardDef
    public var drift: Float
    public var alive: Bool
    public var lastHit: Int
    public var born: Int
    /// Tick at which a bomb caught in another blast goes off.
    public var fuse: Int = 0
    public var group: Int = 0
    /// Rolling barrels from a twist still hurt on contact.
    public var rolling = false
    /// Tick at which a pod hatches.
    public var hatch = 0
    public var brood = 0
    public var broodHP: Float = 1
    public var broodBite: Float = 1
}

public struct Enemy {
    public var id: Int
    public var def: Int
    public var x: Float
    public var z: Float
    public var kx: Float
    public var kz: Float
    public var hp: Float
    public var maxHP: Float
    public var phase: Float
    public var active: Bool
    public var alive: Bool
    public var lastHit: Int
    public var bite: Float = 1
    public var burn: Float = 0
    public var burnDPS: Float = 0
    public var chill: Float = 0
    public var shock: Float = 0
    public var shield: Float = 0
    public var maxShield: Float = 0
    public var mutation: Mutation?
    /// Behavior state: 0 walking, 1 winding up or holding, 2 acting, 3 spent.
    public var mode = 0
    public var timer: Float = 0
    public var uses = 0
    public var target = 0
    public var laneX: Float = 0
    public var stun: Float = 0
    public var pinned: Float = 0
    public var hasted = false
    public var corrode: Float = 0
    public var marked = false
    /// Under the road or in the air, out of reach of gunfire.
    public var hidden = false
    public var lift: Float = 0
    public var fromZ: Float = 0
    public var shoved = false
}

public struct Projectile {
    public var x: Float
    public var z: Float
    public var vx: Float
    public var vz: Float
    public var startZ: Float
    public var range: Float
    public var damage: Float
    public var weapon: Int
    public var alive: Bool
    /// Index of the support unit that fired, or -1 for the squad.
    public var support: Int = -1
    public var bounces: Int = 0
    public var skip: Int = 0
    public var pierce = 0
    public var hops = 0
    public var amped = false
    public var slug = false
    public var seek = 0
    public var walls = 0
}

public struct Hazard {
    public var id: Int
    public var x: Float
    public var halfWidth: Float
    public var start: Int
    public var hitAt: Int
    public var loss: Float
    public var wasInside: Bool
    public var done: Bool
    /// Road strikes sit at a fixed spot; boss slams cover the whole lane.
    public var z: Float?
    public var kind = HazardKind.slam
    /// Ticks a flood keeps hurting after it lands.
    public var linger = 0
    /// Enemy that owns this telegraph.
    public var owner = 0
    public var fromX: Float = 0
    public var fromZ: Float = 0
    var accum: Float = 0

    public var live: Bool { !done || linger > 0 }
}

public enum HazardKind { case slam, spit, charge, flood, rush, leap, fire }

public struct Obstacle {
    public var id: Int
    public var kind: ObstacleKind
    public var x: Float
    public var z: Float
    public var halfWidth: Float
    public var halfLength: Float
    public var loss: Float
    /// Side the squad committed to: -1 left, 1 right, 0 undecided.
    public var side: Float = 0
    public var hit = false
    /// Speed toward the squad, for rollers.
    public var speed: Float = 0
    public var moving = false
    /// Cycle offset for doors and vents.
    public var phase: Float = 0
    /// Doors: 0 open, 1 shut. Vents: 1 while burning.
    public var shut: Float = 0
    public var warning = false
    public var seen = false
    /// Whether a door or vent will be dangerous when the squad reaches it.
    public var shutAtArrival = false
    public var active: Bool { !hit && ((kind != .door && kind != .vent) || shut > 0.5 || warning) }
}

public struct AmpGate {
    public var id: Int
    public var x: Float
    public var z: Float
    public var width: Float
    public var mult: Float
    public var lastHit = -100
    public var baseX: Float = 0
    public var slide: Float = 0
}

public struct BurnZone {
    public var x: Float, z: Float, r: Float, dps: Float
    public var until: Int
    public var spreadAt = 0
}

public struct Mine {
    public var id: Int
    public var x: Float, z: Float, dmg: Float
    public var armed: Int
    public var until: Int
}

public struct Decoy {
    public var x: Float, z: Float
    public var until: Int
    public var hp: Float
}

public struct Twin {
    public var x: Float
    public var hp: Float
    public var maxHP: Float
    public var lastHit = -100
    public var reviveAt = 0
    public var down: Bool { hp <= 0 }
}

public enum BossMode { case approach, idle, windup, recover, dead }

public struct Boss {
    public var def: Int
    public var x: Float
    public var z: Float
    public var hp: Float
    public var maxHP: Float
    public var armHP: Float
    public var armMaxHP: Float
    public var phase: Int
    public var mode: BossMode
    public var modeStart: Int
    public var modeEnd: Int
    public var attackIndex: Int
    public var current: AttackDef?
    public var lastHit: Int
    public var armLastHit: Int
    public var crush: Float
    public var hpScale: Float
    public var escort: Float = 0
    public var squadScale: Float = 1
    public var weakX: Float = 0
    public var weakNext = 0
    public var weakLastHit = -100
    public var burn: Float = 0
    public var burnDPS: Float = 0
    public var chill: Float = 0
    public var exposed = false
    public var twins: [Twin] = []
    public var homeX: Float?
    public var rushFrom: Float = 0
    public var enraged = false
    public var champion = false
    public var stagger: Float = 0
    public var staggerUntil = 0
    public var darkUntil = 0
    public var litUntil = 0

    public var hasArm: Bool { armHP > 0 }
}

public enum LossCause: String, CaseIterable, Codable, CodingKeyRepresentable { case horde, barrel, gate, slam, crush, strike, sacrifice, spit, charge, spikes, flood, toll, road, fire, leap }

public enum Cue: String { case shield, shieldBreak, spit, acid, charge, chargeHit, scream, sabotage, split, heal, stomp, flood, hijack, spikes, ram, airstrike, revive, twinDown, twinUp, backfire, amp, elite, reinforce, leap, burrow, mend, hatch, roll, flare, door, vent, mine, repair, blackout, avalanche, enrage, stagger, gamble, ambush, corrode, ricochet, decoy, shockwave, jackpot, mark }

public enum DamageSource: Int, CaseIterable { case weapons, blasts, reactions, support, perks }

public enum Reaction { case shatter, detonate, corrode }
public enum BuildKind { case attachment, perk, support }

public enum SimEvent {
    case shot(x: Float, z: Float, weapon: Int)
    case hitEnemy(x: Float, z: Float)
    case enemyDied(def: Int, x: Float, z: Float, phase: Float, force: Float)
    case explosion(x: Float, z: Float, radius: Float, big: Bool)
    case hitBarrel(id: Int, x: Float, z: Float)
    case barrelBroken(barrel: Barrel)
    case barrelCrash(barrel: Barrel)
    case barrelForfeited(barrel: Barrel)
    case gateTick(id: Int, value: Int, x: Float, z: Float)
    case gateFlipped(id: Int, x: Float, z: Float)
    case gateTaken(gate: Gate, delta: Int)
    case soldierLost(x: Float, z: Float, cause: LossCause)
    case squadGrew(amount: Int)
    case weaponChanged(weapon: Int, level: Int)
    case boost(damage: Float, fireRate: Float)
    case bossArrived
    case bossWindup(kind: AttackKind)
    case bossSlam(x: Float, halfWidth: Float)
    case bossPhase(Int)
    case armBroken(x: Float, z: Float)
    case bossDied(x: Float, z: Float)
    case closeDodge
    case gained(kind: BuildKind, index: Int, replaced: Int?)
    case reaction(kind: Reaction, x: Float, z: Float, radius: Float)
    case arc(x0: Float, z0: Float, x1: Float, z1: Float)
    case supportShot(def: Int, x: Float, z: Float)
    case armorHit(x: Float, z: Float)
    case perkTriggered(index: Int)
    case strikeWarning(x: Float)
    case strike(x: Float, z: Float, halfWidth: Float)
    case bossExposed
    case routeChosen(stage: Int)
    case cue(Cue, x: Float, z: Float)
    case prototype(weapon: Int)
    case lesson(String)
    case won
    case lost
}

public enum Outcome { case running, won, lost }

public struct Stats: Codable {
    public var kills = 0
    public var barrels = 0
    public var barrelsMissed = 0
    public var dodges = 0
    public var peak = 0
    public var lostToHorde = 0
    public var lostToBarrels = 0
    public var lostToGates = 0
    public var lostToBoss = 0
    public var squadAtBoss = 0
    public var bossSeconds: Float = 0
    public var weaponsTaken: [Int] = []
    public var timeline: [Int] = []
    public var rewards = 0
    public var lostToStrikes = 0
    public var sacrificed = 0
    public var reactions = 0
    public var absorbed = 0
    public var weakDamage: Float = 0
    public var lostToHazards = 0
    public var damage = [Float](repeating: 0, count: DamageSource.allCases.count)
    public var losses: [LossCause: Int] = [:]
    public var log: [StageLog] = []
    public var worst: Moment?
    public var startCount = 0
    public var eliteKills = 0
    /// Counters that feats read.
    public var tally: [String: Int] = [:]
    public init() {}
}

public struct StageLog: Codable {
    public var stage: Int
    public var boss: Int?
    public var start: Int
    public var end: Int
    public var lost: Int
    public var seconds: Float
    public var won: Bool
}

/// A burst of losses close together.
public struct Moment: Codable {
    public var stage: Int
    public var cause: LossCause
    public var lost: Int
    public var before: Int
    public var progress: Float
    public var boss: Bool
    public var share: Float { Float(lost) / Float(max(1, before)) }
}
