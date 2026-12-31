import Foundation
import SimCore

// Headless balance harness.
//   autoplay [--content path] [--stage N [--seed N]] [--runs N] [--bots a,b] [--prefs a,b] [--trace] [--stats] [--check]
//            [--run [--route 0|1] [--fav id,id] [--threat N] [--twist N] [--seed N] [--commander id] [--layouts] [--brief]]
//            [--mode endless|rush] [--mutators a,b] [--region id] [--locked] [--feats] [--limit N] [--op id]

var args = Array(CommandLine.arguments.dropFirst())
func opt(_ name: String) -> String? {
    guard let i = args.firstIndex(of: name), i + 1 < args.count else { return nil }
    return args[i + 1]
}
let path = opt("--content") ?? "Content/content.json"
let runs = Int(opt("--runs") ?? "10") ?? 10
let trace = args.contains("--trace")
let check = args.contains("--check")
let showStats = args.contains("--stats")
let skills = (opt("--bots") ?? "idle,random,novice,average,expert").split(separator: ",").compactMap { BotSkill(rawValue: String($0)) }
let prefs = (opt("--prefs") ?? "balanced").split(separator: ",").compactMap { BotPreference(rawValue: String($0)) }

let content: Content
do { content = try Content.load(from: URL(fileURLWithPath: path)) } catch {
    FileHandle.standardError.write("failed to load \(path): \(error)\n".data(using: .utf8)!)
    exit(2)
}
let stages: [Int] = opt("--stage").flatMap { Int($0) }.map { [$0 - 1] } ?? opt("--op").flatMap { content.stageIndex($0) }.map { [$0] }
    ?? opt("--from").flatMap { Int($0) }.map { f in content.operations.filter { $0 >= f - 1 } } ?? content.operations
let mode = opt("--mode")
let mutators = (opt("--mutators") ?? "").split(separator: ",").map(String.init)
let locked = args.contains("--locked") ? content.lockable : []
let region = opt("--region")
let depthLimit = opt("--limit").flatMap { Int($0) } ?? 999

func describe(_ r: RewardDef) -> String {
    r.weapon ?? r.attachment ?? r.perk ?? r.support ?? (r.blast != nil ? "bomb" : r.troops.map { "+\($0)" } ?? "boost")
}

func run(_ stage: Int, _ skill: BotSkill, _ pref: BotPreference, _ seed: UInt64, trace: Bool = false, sim given: Simulation? = nil) -> Simulation {
    let sim = given ?? Simulation(content: content.forOperation(stage), stage: stage, seed: seed)
    sim.recordEvents = trace
    let bot = Bot(skill: skill, preference: pref, seed: seed)
    bot.route = opt("--route").flatMap { Int($0) }
    bot.region = region
    bot.favorites = (opt("--fav") ?? "").split(separator: ",").map(String.init)
    let limit = content.rules.tickRate * 600
    while sim.outcome == .running && sim.tick < limit {
        bot.update(sim)
        sim.step()
        if trace {
            for e in sim.events {
                let t = String(format: "%6.1fs z=%5.0f n=%4d dps=%6.0f", sim.time, sim.squadZ, sim.count, sim.dps)
                switch e {
                case let .gateTaken(g, d): print(t, "gate", g.reward.map(describe) ?? (g.mult > 0 ? "x\(g.mult)" : "\(g.value)"), "delta", d)
                case let .barrelBroken(b): print(t, "barrel", Int(b.maxHP), describe(b.reward))
                case .closeDodge: print(t, "dodge")
                case let .strikeWarning(x): print(t, "strike warning", x)
                case let .strike(x, _, hw): print(t, "strike", x, "half", hw, "lost", sim.stats.lostToStrikes)
                case .bossExposed: print(t, "exposed")
                case let .prototype(w): print(t, "PROTOTYPE", content.weapons[w].id)
                case let .cue(c, _, _) where c != .shield && c != .amp && c != .sabotage: print(t, "cue", c.rawValue)
                case let .routeChosen(r): print(t, "route", content.stages[r].id)
                case let .barrelCrash(b): print(t, "CRASH", Int(b.maxHP), "left", Int(b.hp), b.style.rawValue, "x", b.x, "sq", sim.squadX)
                case .bossArrived: print(t, "BOSS", sim.boss.map { content.bosses[$0.def].id } ?? "", content.weapons[sim.weapon].id)
                case .armBroken: print(t, "arm broken")
                case let .bossPhase(p): print(t, "phase", p)
                default: break
                }
            }
            sim.events.removeAll()
            if sim.tick % 120 == 0 { print(String(format: "%6.1fs z=%5.0f n=%4d dps=%6.0f  enemies=%d hordeLoss=%d", sim.time, sim.squadZ, sim.count, sim.dps, sim.enemies.filter { $0.z - sim.squadZ < 30 }.count, sim.stats.lostToHorde)) }
        }
    }
    return sim
}

func pad(_ s: String, _ n: Int) -> String { s.count >= n ? s + " " : s + String(repeating: " ", count: n - s.count) }
func f(_ v: Double) -> String { String(format: "%.0f", v) }

var failed = false
let start = Date()
var simSeconds = 0.0
let threat = Int(opt("--threat") ?? "0") ?? 0
let forcedTwist = opt("--twist").flatMap { Int($0) }
let seedBase = UInt64(opt("--seed") ?? "2") ?? 2
let commander = opt("--commander").flatMap { content.commanderIndex($0) ?? Int($0) } ?? 0
var runCache: [Int: Content] = [:]
for t in 0..<max(1, content.twists.count) { runCache[t] = content.forRun(threat: threat, twist: t, commander: commander, mode: mode, mutators: mutators, locked: locked) }
func runContent(_ seed: UInt64) -> Content { runCache[forcedTwist ?? content.twist(for: seed)] ?? content }

struct StageResult {
    var depth: Int, stage: Int, boss: Int?, weapon: Int
    var won: Bool, reachedBoss: Bool
    var start: Double, power: Double, atBoss: Double, seconds: Double, fight: Double, lossShare: Double
}
struct RunResult {
    var stages: [StageResult] = []
    var won = false
    var stats = Stats()
    var score = 0.0
    var ids: [String] = []
    var feats: [String: Int] = [:]
}

func playRun(_ first: Int, _ skill: BotSkill, _ pref: BotPreference, _ seed: UInt64, trace tr: Bool) -> RunResult {
    var out = RunResult()
    var sim = Simulation(content: runContent(seed), stage: first, seed: seed)
    var cleared = 0
    while true {
        let start = Double(sim.count), power = Double(sim.dps / sim.effectiveShooters(sim.count))
        sim = run(sim.stageIndex, skill, pref, seed &+ UInt64(cleared), trace: tr, sim: sim)
        let won = sim.outcome == .won
        let log = sim.stageLog
        out.stages.append(StageResult(depth: sim.stage.route?.depth ?? 0, stage: sim.stageIndex, boss: log.boss, weapon: sim.weapon,
                                      won: won, reachedBoss: sim.stats.squadAtBoss > 0, start: start, power: power,
                                      atBoss: Double(sim.stats.squadAtBoss), seconds: Double(sim.time), fight: Double(sim.stats.bossSeconds),
                                      lossShare: Double(log.lost) / Double(max(1, sim.stats.peak))))
        if won { cleared += 1 }
        if out.stages.count >= depthLimit { break }
        guard let next = sim.nextStage(seed: seed &+ UInt64(cleared) &* 1000) else { break }
        sim = next
    }
    out.won = sim.outcome == .won
    out.stats = sim.totalStats
    out.feats = sim.featStats
    out.score = Double(sim.carriedScore + sim.score)
    out.ids = sim.attachments.map { content.attachmentDefs[$0].id } + sim.perks.map { content.perkDefs[$0].id }
        + sim.supports.map { content.supportDefs[$0.def].id } + sim.path.dropFirst().map { content.stages[$0].id }
    out.ids.append("~" + (sim.twist?.name ?? "none"))
    out.ids.append("w:" + content.weapons[sim.weapon].id)
    for f in sim.draw?.foes ?? [] { out.ids.append("e:" + f) }
    return out
}

final class Results: @unchecked Sendable {
    var items: [RunResult]
    let lock = NSLock()
    init(_ n: Int) { items = Array(repeating: RunResult(), count: n) }
}

if args.contains("--run") || mode != nil, let rd = content.run, let first = runCache[0]?.runStart {
    let who = content.commanderDefs.indices.contains(commander) ? content.commanderDefs[commander].name : "-"
    print("\n== Run: \(runCache[0]?.mode?.name ?? rd.name), threat \(threat), \(who)\(mutators.map { ", " + $0 }.joined()) ==")
    var picks: [String: (Int, Int)] = [:]
    var all: [StageResult] = []
    for skill in skills {
        for pref in (skill == .idle || skill == .random ? [.balanced] : prefs) {
            let n = skill == .idle ? min(runs, 3) : runs
            let res = Results(n)
            if trace { res.items[0] = playRun(first, skill, pref, seedBase, trace: true) }
            DispatchQueue.concurrentPerform(iterations: n) { r in
                if trace && r == 0 { return }
                let x = playRun(first, skill, pref, seedBase &+ UInt64(r), trace: false)
                res.lock.lock(); res.items[r] = x; res.lock.unlock()
            }
            let rs = res.items
            func avg(_ g: (RunResult) -> Double) -> Double { rs.reduce(0) { $0 + g($1) } / Double(n) }
            let win = avg { $0.won ? 100 : 0 }
            let wins = rs.filter { $0.won }
            let winTime = wins.isEmpty ? 0 : wins.reduce(0) { $0 + $1.stages.reduce(0) { $0 + $1.seconds } } / Double(wins.count)
            let st = rs.flatMap { $0.stages }
            all += st
            simSeconds += st.reduce(0) { $0 + $1.seconds }
            let name = prefs.count > 1 ? "\(skill.rawValue)/\(pref.rawValue)" : skill.rawValue
            print(String(format: "%@ win %.0f%%  cleared %.1f  time %.0fs (wins %.0fs)  score %.0f  dodges %.0f  reactions %.0f  elites %.0f",
                         name, win, avg { Double($0.stages.filter { $0.won }.count) }, avg { $0.stages.reduce(0) { $0 + $1.seconds } }, winTime,
                         avg { $0.score }, avg { Double($0.stats.dodges) }, avg { Double($0.stats.reactions) }, avg { Double($0.stats.eliteKills) }))
            let dead = rs.filter { !$0.won }
            print("  deaths at boss \(dead.filter { $0.stages.last?.reachedBoss == true }.count) of \(dead.count)")
            print("  " + LossCause.allCases.compactMap { c -> String? in
                let v = avg { Double($0.stats.losses[c] ?? 0) }
                return v >= 0.5 ? "\(c.rawValue) \(f(v))" : nil }.joined(separator: "  "))
            let dmg = DamageSource.allCases.map { d in avg { Double($0.stats.damage[d.rawValue]) } }
            let tot = max(1, dmg.reduce(0, +))
            print("  damage: " + DamageSource.allCases.map { "\($0) \(f(dmg[$0.rawValue] / tot * 100))%" }.joined(separator: "  "))
            if skill != .idle && skill != .random {
                print("  " + ["stage", "n", "pass%", "@boss%", "start", "plan", "power", "plan", "@boss", "plan", "lost%", "time", "fight", "maxF"].map { pad($0, 7) }.joined())
                for d in 0..<(runCache[0]?.runLength ?? rd.length) {
                    let s = st.filter { $0.depth == d }
                    guard !s.isEmpty else { continue }
                    let plan = content.stages[s[0].stage].plan
                    let b = s.filter { $0.reachedBoss }
                    func m(_ a: [StageResult], _ g: (StageResult) -> Double) -> Double { a.isEmpty ? 0 : a.reduce(0) { $0 + g($1) } / Double(a.count) }
                    let row: [Double] = [Double(d + 1), Double(s.count), m(s) { $0.won ? 100 : 0 }, m(s) { $0.reachedBoss ? 100 : 0 },
                                         m(s) { $0.start }, Double(plan?.start ?? 0), m(s) { $0.power }, Double(plan?.power ?? 0),
                                         m(b) { $0.atBoss }, Double(plan?.end ?? 0), m(s) { $0.lossShare * 100 }, m(s) { $0.seconds },
                                         m(b) { $0.fight }, b.map { $0.fight }.max() ?? 0]
                    print("  " + row.map { pad(f($0), 7) }.joined())
                }
            }
            if args.contains("--feats") {
                for ft in content.featDefs {
                    let hit = avg { ($0.feats[ft.stat] ?? 0) >= ft.goal ? 100 : 0 }
                    print("  " + pad(ft.id, 20) + pad(ft.stat, 20) + pad("\(ft.goal)", 9) + pad(f(hit) + "%", 6) + String(format: "avg %.1f", avg { Double($0.feats[ft.stat] ?? 0) }) + (ft.total == true ? " (total)" : ""))
                }
            }
            if args.contains("--each") { for (k, r) in rs.enumerated() { print("  #\(seedBase + UInt64(k)) " + r.stages.map { f($0.atBoss) }.joined(separator: ",") + " " + r.ids.filter { !$0.hasPrefix("run-") && !$0.hasPrefix("e:") }.joined(separator: " ")) } }
            for r in rs { for i in r.ids { let o = picks[i] ?? (0, 0); picks[i] = (o.0 + 1, o.1 + (r.won ? 1 : 0)) } }
            if check {
                if skill == .expert && win < 60 { print("FAIL: expert run win rate below 60%"); failed = true }
                if skill == .idle && win > 0 { print("FAIL: idle bot wins"); failed = true }
            }
        }
    }
    func table(_ title: String, _ key: (StageResult) -> String?) {
        print("\n\(title) (stages, pass%, lost%, fight):")
        var g: [String: [StageResult]] = [:]
        for s in all { if let k = key(s) { g[k, default: []].append(s) } }
        for (k, s) in g.sorted(by: { $0.key < $1.key }) {
            let c = Double(s.count), b = s.filter { $0.reachedBoss }
            print("  " + pad(k, 18) + pad("\(s.count)", 6) + pad(f(Double(s.filter { $0.won }.count) / c * 100) + "%", 6)
                  + pad(f(s.reduce(0) { $0 + $1.lossShare } / c * 100) + "%", 6) + f(b.reduce(0) { $0 + $1.fight } / Double(max(1, b.count))))
        }
    }
    table("weapons", { content.weapons[$0.weapon].id })
    table("bosses", { s in s.reachedBoss ? s.boss.map { content.bosses[$0].id } : nil })
    table("regions", { content.stages[$0.stage].region })
    table("risk", { (content.stages[$0.stage].route?.depth ?? 0) == 0 ? nil : ((content.stages[$0.stage].route?.threat ?? 0) >= 3 ? "elite" : "safe") })
    if args.contains("--layouts") { table("routes", { content.stages[$0.stage].id }) }
    if !args.contains("--brief") {
        print("\npicks (taken, win%):")
        for (k, v) in picks.sorted(by: { $0.key < $1.key }) { print("  " + pad(k, 18) + pad("\(v.0)", 6) + "\(v.1 * 100 / v.0)%") }
    }
}

for st in (args.contains("--run") || mode != nil ? [] : stages) {
    print("\n== Stage \(st + 1): \(content.stages[st].name) (\(Int(content.stages[st].length)) m) ==")
    print(pad("bot", 18) + ["win%", "time", "left", "peak", "@boss", "fight", "maxF", "dodge", "miss", "-horde", "-brl", "-gate", "-boss", "score", "-strk", "-road", "goal%"].map { pad($0, 7) }.joined())
    for skill in skills {
        for pref in (skill == .idle || skill == .random ? [.balanced] : prefs) {
            let n = skill == .idle ? min(runs, 3) : runs
            var acc = [Double](repeating: 0, count: 17)
            var statSum: [String: Int] = [:]
            var wins = 0.0, maxF = 0.0, goalSum = 0.0
            for r in 0..<n {
                var given: Simulation?
                if let d = content.stages[st].route?.depth, d > 0 {
                    // A stage partway through a run starts with the build a bot carried that far.
                    let seed = seedBase &+ UInt64(r), c = runContent(seed)
                    given = Simulation(content: c, stage: st, seed: seed, loadout: Bot.headStart(content: c, depth: d, seed: seed))
                }
                let sim = run(st, skill, pref, UInt64(r + 1) + (opt("--seed") == nil ? 0 : seedBase), trace: trace && r == 0, sim: given)
                let s = sim.stats
                simSeconds += Double(sim.time)
                let row: [Double] = [sim.outcome == .won ? 100 : 0, Double(sim.time), Double(sim.count), Double(s.peak),
                                     Double(s.squadAtBoss), Double(s.bossSeconds), 0, Double(s.dodges),
                                     Double(s.barrelsMissed), Double(s.lostToHorde), Double(s.lostToBarrels),
                                     Double(s.lostToGates), Double(s.lostToBoss), Double(sim.score), Double(s.lostToStrikes),
                                     Double([LossCause.spikes, .flood, .road, .fire, .spit, .charge, .leap].reduce(0) { $0 + (s.losses[$1] ?? 0) }),
                                     sim.outcome == .won && (content.stages[st].op?.goal.map { sim.met($0) } ?? false) ? 100 : 0]
                if showStats { for (k, v) in sim.featStats { statSum[k, default: 0] += v } }
                if let g = content.stages[st].op?.goal { goalSum += Double(sim.featStats[g.stat] ?? 0) / Double(n) }
                for i in row.indices { acc[i] += row[i] / Double(n) }
                if s.bossSeconds > 0 { wins += 1; maxF = max(maxF, Double(s.bossSeconds)) }
            }
            // Fight length is averaged over the fights that were won.
            acc[5] = acc[5] * Double(n) / max(1, wins); acc[6] = maxF
            print(pad(prefs.count > 1 ? "\(skill.rawValue)/\(pref.rawValue)" : skill.rawValue, 18) + acc.map { pad(f($0), 7) }.joined() + (content.stages[st].op?.goal.map { " \($0.stat)=" + String(format: "%.1f", goalSum) } ?? ""))
            if showStats {
                let cells: [String] = statSum.keys.sorted().map { k in k + "=" + String(format: "%.1f", Double(statSum[k]!) / Double(n)) }
                print("  stats " + cells.joined(separator: " "))
            }
            if check {
                if skill == .expert && acc[0] < 90 { print("FAIL: expert win rate below 90%"); failed = true }
                if skill == .idle && acc[0] > 0 { print("FAIL: idle bot wins"); failed = true }
            }
        }
    }
}
let wall = Date().timeIntervalSince(start)
print(String(format: "\nSimulated %.0f s in %.1f s (%.0fx realtime)", simSeconds, wall, simSeconds / max(wall, 0.001)))
exit(failed ? 1 : 0)
