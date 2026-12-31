import SwiftUI
import MetalKit
import QuartzCore
import Combine

enum Screen { case menu, playing, paused, results }

struct RunResult {
    var won: Bool
    var stage: Int
    var grade: String
    var score: Int
    var best: Int
    var newBest: Bool
    var survivors: Int
    var stats: Stats
    var progress: Float
    var hasNext: Bool
    var title = ""
    var isRun = false
    var retry = 0
    var items: [BuildItem] = []
    var path: [String] = []
    var plan: RunPlan?
    /// Threat level this win opened.
    var opened: Int?
    var earned: [IntelLine] = []
    var commander: String?
    /// Position of the costliest moment along the timeline, 0...1.
    var mark: Float?
    var next: Int?
    /// Operation objectives: cleared, par, goal.
    var goals: [(String, Bool)] = []
    var stars = 0
    var cleared = 0
}

/// The weapon in hand and how close it is to a prototype.
struct WeaponHUD: Equatable {
    var item: BuildItem
    var parts: [Bool] = []
    var stance: Float = 0
    var leader: BuildItem?
}

struct Banner: Equatable { var title: String; var sub: String; var danger: Bool; var id: Int }

/// Observable state for the SwiftUI overlay. Updated at a modest rate.
final class GameModel: ObservableObject {
    @Published var screen = Screen.menu
    @Published var selected = 0
    @Published var progress: Float = 0
    @Published var streak = 0
    @Published var bossName: String?
    @Published var banner: Banner?
    @Published var hint: String?
    @Published var result: RunResult?
    @Published var showSettings = false
    @Published var choice: ChoiceRow?
    @Published var build: [BuildItem] = []
    @Published var armor = 0
    @Published var toast: Toast?
    @Published var carry: StageCarry?
    @Published var runStep: String?
    @Published var runSelected = false
    var operations: [Int] = []
    var run: RunDef?
    var runStart: Int?
    @Published var best: [Int] = []
    @Published var grades: [String] = []
    @Published var sfx = true { didSet { save() } }
    @Published var music = true { didSet { save() } }
    @Published var haptics = true { didSet { save() } }
    var stages: [StageDef] = []
    weak var game: Game?
    let d = UserDefaults.standard
    @Published var plan = RunPlan()
    @Published var threat = 0
    @Published var threatOpen = 0
    @Published var activeMods: [RunMod] = []
    @Published var activePlan: RunPlan?
    var daily = false
    var runsPlayed = 0
    var threatCleared = -1
    var debugUnlock = false
    @Published var weaponHUD: WeaponHUD?
    @Published var commander = 0
    /// A locked commander being looked at.
    @Published var browsing: Int?
    @Published var showManual = false
    var commanders: [CommanderDef] = []
    var actReached = 0
    var records: [String: Int] = [:]
    var base: Content?
    var chapters: [(id: String, ops: [Int])] = []
    @Published var feats = FeatBook()
    @Published var stars: [Int] = []
    @Published var mode: String?
    @Published var mutators: [String] = []
    @Published var showMutators = false
    @Published var saved: SavedGame?
    @Published var bossHUD: BossHUD?
    @Published var goalHUD: GoalHUD?
    /// Why a locked mode is shut, shown briefly in the menu.
    @Published var notice: String?
    /// Testing with some progress granted: nothing is saved, but locks still apply.
    var partial = false
    var allOpen: Bool { debugUnlock && !partial }
    var found = Set<String>()
    var intel: Intel?
    var protoHint: String?
    /// Records from the earlier three-stage run stay behind under their old keys.
    let savePrefix = "v2."
    func key(_ i: Int) -> String { (stages[i].route == nil ? "" : savePrefix) + stages[i].id }

    func load(_ c: Content) {
        stages = c.stages
        operations = c.operations
        run = c.run
        runStart = c.run.flatMap { c.stageIndex($0.start) }
        best = stages.indices.map { d.integer(forKey: "best." + key($0)) }
        grades = stages.indices.map { d.string(forKey: "grade." + key($0)) ?? "" }
        loadRecords(c)
        sfx = d.object(forKey: "sfx") as? Bool ?? true
        music = d.object(forKey: "music") as? Bool ?? true
        haptics = d.object(forKey: "haptics") as? Bool ?? true
        loadLadder()
        selected = suggested(operations)
        // The run is the headline mode once the player has finished the first operation.
        runSelected = runStart != nil && (d.object(forKey: savePrefix + "runSelected") as? Bool ?? true)
    }
    func rememberMode() { d.set(runSelected, forKey: savePrefix + "runSelected") }
    func save() {
        d.set(sfx, forKey: "sfx"); d.set(music, forKey: "music"); d.set(haptics, forKey: "haptics")
        game?.applySettings()
    }
    func record(_ i: Int, score: Int, grade: String) -> Bool {
        guard score > best[i] else { return false }
        best[i] = score; grades[i] = grade
        if !debugUnlock { d.set(score, forKey: "best." + key(i)); d.set(grade, forKey: "grade." + key(i)) }
        return true
    }
}

final class Game: NSObject, MTKViewDelegate {
    let content: Content
    let model: GameModel
    let renderer: Renderer
    let scene: SceneRenderer
    let audio = Audio()
    let haptics = Haptics()
    var sim: Simulation
    var bot: Bot?
    private var acc: Float = 0
    private var lastT = CACurrentMediaTime()
    private var hudT: Float = 0
    private var endT: Float = 0
    private var bannerID = 0
    private var bannerT: Float = 0
    private var hintT: Float = 0
    private var shownHints = Set<String>()
    private var tickGate = -1, tickCount = 0
    private var groanT: Float = 2
    private var stepT: Float = 0
    private var seed: UInt64 = 1
    private var dragStart: Float = 0
    private var autoplay: BotSkill?
    private var speedup: Float = 1
    private var fpsAcc: Float = 0, fpsN = 0
    private var logFPS = false
    private var logEvents = false
    private var toastT: Float = 0
    private var carryT: Float = 0
    private var runRoot = 0
    private var botRoute: Int?
    private var botFavs: [String] = []
    private var testKit: [String] = []
    private var nextSeed = UInt64.random(in: 2...UInt64(UInt32.max))
    private var testPlan: RunPlan?
    /// A bot that plays from the menu and earns progress, for demonstrations.
    private var pilot: BotSkill?
    private var pilotSkip: Float = 0
    private var earnedFeats: [FeatDef] = []
    private var featQueue: [FeatDef] = []
    private var featT: Float = 1
    private var noticeT: Float = 0
    private var runLocked: [String] = []
    private var recording: Bool { autoplay == nil || testPlan != nil || pilot != nil }

    init(view: MTKView, model: GameModel) {
        var loaded = try! Content.load(from: Bundle.main.url(forResource: "content", withExtension: "json")!)
        Icons.dress(&loaded)
        content = loaded
        self.model = model
        renderer = Renderer(view: view)
        sim = Simulation(content: content, stage: 0, seed: 1)
        scene = SceneRenderer(r: renderer, sim: sim)
        super.init()
        model.load(content)
        model.game = self
        applySettings()
        haptics.prepare()
        view.delegate = self
        NotificationCenter.default.addObserver(forName: UIApplication.willResignActiveNotification, object: nil, queue: .main) { [weak self] _ in
            if self?.autoplay == nil { self?.pause(); self?.suspend() }
        }
        toMenu()
        parseArgs()
    }

    /// Launch options for testing: -stage N -bot expert -skip SECONDS -speed X -fps -unlock
    /// -route 0|1 -fav id,id -kit id,id -events -seed N -threat N -twist N -daily -commander id -manual -results
    /// -op id -mode id -mutators id,id -pilot skill -cleared N -feats id,id -show mutators
    private func parseArgs() {
        let a = UserDefaults.standard
        logFPS = CommandLine.arguments.contains("-fps")
        logEvents = CommandLine.arguments.contains("-events")
        botRoute = a.string(forKey: "route").flatMap { Int($0) }
        botFavs = (a.string(forKey: "fav") ?? "").split(separator: ",").map(String.init)
        testKit = (a.string(forKey: "kit") ?? "").split(separator: ",").map(String.init)
        pilot = a.string(forKey: "pilot").flatMap { BotSkill(rawValue: $0) }
        if a.integer(forKey: "cleared") > 0 || a.string(forKey: "feats") != nil {
            model.debugUnlock = true
            for i in model.operations.prefix(a.integer(forKey: "cleared")) { model.stars[i] = 2; model.best[i] = max(model.best[i], content.stages[i].par) }
            model.feats.earned += (a.string(forKey: "feats") ?? "").split(separator: ",").map(String.init)
            model.partial = true
            model.selected = model.suggested(model.operations)
        }
        if CommandLine.arguments.contains("-unlock") {
            for i in model.best.indices where model.best[i] == 0 { model.best[i] = 1 }
            model.debugUnlock = true
            model.threatOpen = model.maxThreat
        }
        if let s = a.string(forKey: "seed").flatMap({ UInt64($0) }) { nextSeed = s }
        if a.object(forKey: "threat") != nil { model.threat = max(0, min(model.maxThreat, a.integer(forKey: "threat"))); model.threatOpen = max(model.threatOpen, model.threat) }
        if CommandLine.arguments.contains("-daily") { model.daily = true }
        if let k = a.string(forKey: "commander").flatMap({ content.commanderIndex($0) }) { model.debugUnlock = true; model.commander = k }
        if CommandLine.arguments.contains("-manual") { model.showManual = true }
        if CommandLine.arguments.contains("-unlock") || a.object(forKey: "threat") != nil || a.object(forKey: "commander") != nil || model.daily { model.runSelected = model.runStart != nil }
        var st = a.integer(forKey: "stage")
        if let o = a.string(forKey: "op").flatMap({ content.stageIndex($0) }) { st = o + 1 }
        if let md = a.string(forKey: "mode"), let s = model.start(of: md) {
            model.mode = md; model.runSelected = true; model.debugUnlock = true
            if st == 0 && a.string(forKey: "bot") != nil { st = s + 1 }
        }
        if let mu = a.string(forKey: "mutators") { model.mutators = mu.split(separator: ",").map(String.init); model.debugUnlock = true; model.runSelected = true }
        if a.string(forKey: "show") == "mutators" { model.showMutators = true }
        if a.string(forKey: "show") == "ops" { model.runSelected = false }
        replan()
        if a.float(forKey: "speed") > 0 { speedup = a.float(forKey: "speed") }
        if pilot != nil { pilotSkip = a.float(forKey: "skip") }
        guard st > 0 else { if model.debugUnlock || a.string(forKey: "show") != nil { startAttract() }; return }
        autoplay = a.string(forKey: "bot").flatMap { BotSkill(rawValue: $0) }
        if ["seed", "threat", "twist", "commander", "mode", "mutators"].contains(where: { a.object(forKey: $0) != nil }) || model.daily {
            var p = model.plan
            p.commander = model.commander
            if p.day == 0 { p.seed = a.object(forKey: "seed") != nil ? nextSeed : guidedSeed; p.threat = model.threat; p.twist = content.twist(for: p.seed) }
            if a.object(forKey: "twist") != nil { p.twist = a.integer(forKey: "twist") }
            testPlan = p
            model.debugUnlock = true
        }
        start(min(st, content.stages.count) - 1)
        if a.float(forKey: "skip") > 0 { fastForward(a.float(forKey: "skip")) }
        if CommandLine.arguments.contains("-results") {
            sim.recordEvents = false
            while true {
                let b = makeBot(.expert, seed: 1)
                while sim.outcome == .running { b.update(sim); sim.step() }
                guard let n = sim.nextStage(seed: 1) else { break }
                sim = n; sim.recordEvents = false
            }
            scene.reset(sim)
            finish()
        }
    }

    private func fastForward(_ seconds: Float) {
        var b = makeBot(.expert, seed: 1)
        var left = seconds
        sim.recordEvents = false
        while left > 0 {
            if sim.continuesRun, let n = sim.nextStage(seed: 1) { sim = n; sim.recordEvents = false; b = makeBot(.expert, seed: 1) }
            guard sim.outcome == .running else { break }
            b.update(sim); sim.step(); left -= sim.dt
        }
        sim.recordEvents = true
        if bot != nil { bot = b }
        rejoin()
        if sim.gates.contains(where: { $0.slide != 0 && !$0.used && $0.z - sim.squadZ < 34 }) { showHint("slide", "Follow the sliding gate to catch it") }
    }

    /// Sets up the view for a stage already under way.
    private func rejoin() {
        enterStage()
        snapCamera()
        if sim.inBossFight, let bs = sim.boss { model.bossName = bossTitle(bs) }
    }

    private func snapCamera() {
        scene.zoom = scene.targetZoom
        let (p, t) = scene.camTarget(); scene.camPos = p; scene.camAt = t
    }

    private func bossTitle(_ b: Boss) -> String {
        let n = content.bosses[b.def].name
        return b.champion ? "Champion " + n.replacingOccurrences(of: "The ", with: "") : n
    }

    private func makeBot(_ s: BotSkill, seed: UInt64) -> Bot {
        let b = Bot(skill: s, seed: seed)
        b.route = botRoute; b.favorites = botFavs
        return b
    }

    private func clearHUD() {
        model.result = nil; model.banner = nil; model.hint = nil; model.bossName = nil
        model.choice = nil; model.toast = nil; model.carry = nil; model.streak = 0; model.bossHUD = nil; model.goalHUD = nil
        carryT = 0
    }

    func applySettings() {
        audio.sfxOn = model.sfx; audio.musicOn = model.music; haptics.on = model.haptics
    }

    // MARK: Flow

    func toMenu() {
        autoplay = nil
        testPlan = nil
        featQueue = []
        model.screen = .menu
        clearHUD()
        replan()
        startAttract()
    }

    private func startAttract() {
        seed += 1
        let led = model.runSelected ? content.forRun(commander: model.plan.commander, mode: model.mode) : content.forOperation(model.selected)
        sim = Simulation(content: led, stage: model.runSelected ? (model.start(of: model.mode) ?? model.selected) : model.selected, seed: seed)
        selectMusic()
        let b = Bot(skill: .expert, seed: seed)
        sim.recordEvents = false
        while sim.time < 22 && sim.outcome == .running { b.update(sim); sim.step() }
        sim.recordEvents = true
        bot = b
        scene.menuMode = true
        scene.menuTall = !model.runSelected
        scene.reset(sim)
        endT = 0
        audio.music(0.5, 0.25, 0)
    }

    func select(_ i: Int) {
        guard i != model.selected || model.runSelected else { return }
        click()
        model.selected = i
        model.runSelected = false
        model.rememberMode()
        startAttract()
    }

    func selectChapter(_ k: Int) { select(model.suggested(model.chapters[k].ops)) }

    func selectMode(_ id: String?) {
        click()
        if let id = id, !model.isOpen("mode:" + id) {
            let name = content.modeDefs.first { $0.id == id }?.name ?? id
            model.notice = "\(name): \(model.lockText("mode:" + id))"; noticeT = 3
            return
        }
        model.notice = nil
        guard !model.runSelected || model.mode != id else { return }
        model.mode = id
        if id != nil { model.daily = false }
        model.runSelected = true
        model.rememberMode(); model.saveSetup()
        replan()
        startAttract()
    }

    func toggleMutator(_ id: String) {
        click()
        if let k = model.mutators.firstIndex(of: id) { model.mutators.remove(at: k) } else { model.mutators.append(id) }
        model.saveSetup(); replan()
    }
    func clearMutators() { click(); model.mutators = []; model.saveSetup(); replan() }

    private func selectMusic() {
        let track = content.region(sim.stage.region)?.music ?? "harbor"
        audio.region = track
        let finale = sim.boss.map { content.bosses[$0.def].finale == true && sim.inBossFight } ?? false
        audio.select(track: sim.stage.route?.mode == "rush" || finale ? "boss" : track)
    }

    func pickCommander(_ i: Int) {
        click()
        guard model.commanderOpen(i) else { model.browsing = i; return }
        model.browsing = nil
        guard i != model.commander else { return }
        model.commander = i
        if !model.debugUnlock { model.d.set(i, forKey: model.savePrefix + "commander") }
        replan()
        startAttract()
    }

    func deploy() {
        model.browsing = nil; replan()
        if !model.runSelected && !model.opOpen(model.selected) { return }
        abandonSaved()
        start(model.runSelected ? (model.start(of: model.mode) ?? model.selected) : model.selected)
        if pilot != nil && pilotSkip > 0 { fastForward(pilotSkip); pilotSkip = 0 }
    }
    /// Restarting from the pause screen replays the same road.
    func restart() { bankProgress(); start(runRoot, plan: model.activePlan) }

    func replay(_ p: RunPlan?) {
        if let p = p, p.day == 0, p.threat != model.threat { model.threat = p.threat; model.saveLadder() }
        if let p = p, p.day == 0, model.commanderOpen(p.commander) { model.commander = p.commander }
        if let p = p, p.day == 0 { model.mode = p.mode; model.mutators = p.mutators }
        replan()
        start(model.start(of: model.plan.mode) ?? runRoot)
    }

    private func runContent(_ p: RunPlan, _ locked: [String]) -> Content {
        content.forRun(threat: p.threat, twist: p.twist, commander: p.commander, mode: p.mode, mutators: p.mutators, locked: locked)
    }
    private func mods(_ p: RunPlan) -> [RunMod] {
        content.runMods(threat: p.threat, twist: p.twist) + content.mutators.filter { p.mutators.contains($0.id ?? "") }
    }

    // MARK: Suspending

    private var canSuspend: Bool { autoplay == nil && pilot == nil && sim.outcome == .running && sim.recordTape }

    private func suspend() {
        guard canSuspend, model.screen == .playing || model.screen == .paused else { return }
        let label = sim.isRun ? "\(sim.content.mode?.name ?? content.run?.name ?? "Run") · \((model.runStep ?? "").capitalized)" : sim.stage.name
        model.store(SavedGame(stage: sim.suspend(), root: runRoot, plan: model.activePlan, locked: runLocked, feats: earnedFeats.map(\.id), label: label))
    }

    private func restore(_ s: SavedGame) -> Simulation? {
        Simulation.resume(s.stage, content: s.plan.map { runContent($0, s.locked) } ?? content.forOperation(s.root))
    }

    func resumeSaved() {
        guard let s = model.saved else { return }
        guard let r = restore(s) else { model.store(nil); return }
        sim = r; runRoot = s.root; runLocked = s.locked
        earnedFeats = s.feats.compactMap { id in content.featDefs.first { $0.id == id } }
        featQueue = []
        model.activePlan = s.plan
        model.activeMods = s.plan.map { mods($0) } ?? []
        if s.plan == nil { model.selected = s.root; model.runSelected = false } else { model.runSelected = true; model.mode = s.plan?.mode }
        bot = nil
        scene.menuMode = false
        shownHints.removeAll()
        rejoin()
        model.screen = .playing
        lastT = CACurrentMediaTime()
        audio.play("start", vol: 0.6)
        showBanner(sim.stage.name.uppercased(), "BACK ON THE ROAD", danger: false, time: 1.8)
        UIApplication.shared.isIdleTimerDisabled = true
    }

    /// Starting something new gives up the suspended game but keeps its credit.
    private func abandonSaved() {
        guard let s = model.saved else { return }
        if let r = restore(s) {
            model.bank(r.featStats)
            if let p = s.plan { _ = model.finishRun(p, won: false, score: 0); _ = model.file(RunRecord(r)) }
        }
        model.store(nil)
    }

    private func bankProgress() {
        guard recording, sim.outcome == .running else { return }
        earnedFeats += model.award(sim.featStats)
        model.bank(sim.featStats)
        if let p = model.activePlan { _ = model.finishRun(p, won: false, score: 0); _ = model.file(RunRecord(sim)) }
        if sim.recordTape { model.store(nil) }
    }

    private func replan() {
        if model.daily && model.ladderOpen {
            let day = RunPlan.today(), s = content.dailySeed(day)
            model.plan = RunPlan(seed: s, threat: content.dailyThreat, twist: content.twist(for: s), day: day,
                                 commander: Int((s >> 7) % UInt64(max(1, content.commanderDefs.count))))
        } else if model.guided && model.threat == 0 && model.mode == nil && model.mutators.isEmpty {
            model.plan = RunPlan(commander: model.commander)
        } else {
            model.plan = RunPlan(seed: nextSeed, threat: model.threat, twist: content.twist(for: nextSeed), commander: model.commander,
                                 mode: model.mode, mutators: model.mutators)
        }
    }

    func setThreat(_ t: Int) {
        let t = max(0, min(model.threatOpen, t))
        guard t != model.threat else { return }
        click()
        model.threat = t
        model.saveLadder()
        replan()
    }

    func toggleDaily() { click(); model.daily.toggle(); replan() }

    func click() { audio.play("click", vol: 0.5); haptics.tap(0.5) }

    func start(_ i: Int, plan again: RunPlan? = nil) {
        runRoot = i
        if content.stages[i].route == nil { model.selected = i; model.runSelected = false } else { model.runSelected = true }
        seed += 1
        var kit: Loadout?
        let depth = content.stages[i].route?.depth ?? 0
        var p = again ?? testPlan ?? (autoplay == nil ? model.plan : RunPlan())
        if let r = content.stages[i].route { p.mode = r.mode }
        // Everyone plays the daily run with the full roster.
        runLocked = p.day > 0 || autoplay != nil ? [] : model.lockedItems
        earnedFeats = []; featQueue = []
        if pilot != nil { autoplay = pilot }
        let led = content.stages[i].route != nil ? runContent(p, runLocked) : content.forOperation(i)
        if !testKit.isEmpty || depth > 0 {
            let st = content.stages[i]
            let w = testKit.compactMap { content.weaponIndex($0) }.first
            var l = Loadout(count: st.startSquad, weapon: w ?? content.weaponIndex(st.startWeapon) ?? 0)
            // Starting partway through a run, for testing: bring the build a bot carried that far.
            if depth > 0 {
                if let h = Bot.headStart(content: led, depth: depth, seed: p.seed, favorites: botFavs) {
                    l = h
                    if let w = w { l.damageMult *= led.weapons[h.weapon].dps / led.weapons[w].dps; l.weapon = w }
                } else if let plan = st.plan { l.damageMult = plan.power / led.weapons[l.weapon].dps }
            }
            if let n = testKit.compactMap({ Int($0) }).first { l.count = n }
            let att = testKit.compactMap { content.attachmentIndex($0) }, sup = testKit.compactMap { content.supportIndex($0) }
            if !att.isEmpty { l.attachments = att }
            if !sup.isEmpty { l.supports = sup }
            l.perks += testKit.compactMap { content.perkIndex($0) }.filter { !l.perks.contains($0) }
            kit = l
        }
        if content.stages[i].route != nil {
            model.activePlan = p
            model.activeMods = mods(p)
            sim = Simulation(content: led, stage: i, seed: p.seed, loadout: kit)
            if p.seed == nextSeed { nextSeed = UInt64.random(in: 2...UInt64(UInt32.max)) }
            replan()
            log("run seed \(p.seed) threat \(p.threat) twist \(p.twist) commander \(p.commander)")
        } else {
            model.activePlan = nil; model.activeMods = []
            sim = Simulation(content: led, stage: i, seed: autoplay == nil ? seed &+ UInt64(Date().timeIntervalSince1970) : 1, loadout: kit)
        }
        bot = autoplay.map { makeBot($0, seed: 1) }
        scene.menuMode = false
        shownHints.removeAll()
        enterStage()
        model.screen = .playing
        audio.play("start", vol: 0.6)
        haptics.hit()
        var sub = sim.isRun ? (actTitle.map { "\($0) · " } ?? "") + (model.runStep ?? "") : (content.region(sim.stage.region)?.name ?? "Harbor Span").uppercased()
        if let p = model.activePlan, p.threat > 0 || p.day > 0 { sub = (p.day > 0 ? "DAILY RUN · " : "") + "THREAT \(p.threat)" }
        showBanner(sim.stage.name.uppercased(), sub, danger: false, time: 2.2)
        let lead = (sim.content.commander ?? 0) > 0 ? sim.leader.map { "\($0.name): \($0.desc)" } : nil
        if let t = sim.twist { showHint("start", (lead.map { $0 + "\n" } ?? "") + "\(t.name): \(t.desc)", 5) }
        else if let l = lead { showHint("start", l, 4.5) }
        else if let h = sim.stage.hint, !sim.isRun || sim.runSeed == guidedSeed { showHint("start", h, 4.5) }
        UIApplication.shared.isIdleTimerDisabled = true
        suspend()
    }

    private func enterStage() {
        if autoplay == nil { sim.recordTape = true }
        scene.reset(sim)
        selectMusic()
        model.intel = Intel(sim.content, sim.intel)
        refreshWeapon()
        acc = 0; endT = 0; hudT = 0
        clearHUD()
        model.progress = 0
        model.build = BuildItem.all(sim)
        model.armor = Int(sim.armor)
        model.runStep = sim.stage.route.map {
            switch $0.mode {
            case "endless": return "LEG \($0.depth + 1)"
            case "rush": return "BOSS \($0.depth + 1)/\(sim.content.runLength)"
            default: return "STAGE \($0.depth + 1)/\(sim.content.runLength)"
            }
        }
    }

    private var actTitle: String? {
        if let md = sim.content.mode { return md.name.uppercased() }
        guard let d = sim.stage.route?.depth, let acts = content.run?.acts else { return nil }
        let a = content.act(of: d)
        return "ACT \(a + 1) · \(acts[a].name.uppercased())"
    }

    private func refreshWeapon() {
        guard sim.isRun || (sim.stage.op != nil && sim.stage.op?.gentle != true) else { if model.weaponHUD != nil { model.weaponHUD = nil }; model.protoHint = nil; return }
        let c = sim.content
        var h = WeaponHUD(item: BuildItem(weapon: sim.weapon, c))
        h.leader = sim.leader.map { BuildItem(leader: $0) }
        model.protoHint = nil
        if sim.isRun, let p = sim.protoParts, let def = c.weapons[p.weapon].proto {
            h.parts = p.parts
            let need = [c.weaponIndex(def.base).map { c.weapons[$0].name }, c.attachmentIndex(def.attachment).map { c.attachmentDefs[$0].name },
                        c.perkIndex(def.perk).map { c.perkDefs[$0].name }]
            let missing = zip(need, p.parts).filter { !$0.1 }.compactMap { $0.0 }
            let name = model.seen("w." + c.weapons[p.weapon].id) ? c.weapons[p.weapon].name : "a prototype"
            model.protoHint = missing.isEmpty ? "\(name.prefix(1).uppercased() + name.dropFirst()) assembles in act 2." : "Add \(missing.joined(separator: " and ")) to assemble \(name)."
        }
        h.stance = (sim.stanceCharge * 10).rounded() / 10
        if h != model.weaponHUD { model.weaponHUD = h }
    }

    private func advance() {
        seed += 1
        guard let n = sim.nextStage(seed: autoplay == nil ? seed : 1) else { return }
        sim = n
        bot = autoplay.map { makeBot($0, seed: 1) }
        enterStage()
        snapCamera()
        let newAct = sim.content.mode == nil && (content.run?.acts?.contains { $0.first == sim.stage.route?.depth } ?? false)
        model.carry = StageCarry(title: sim.stage.name.uppercased(), stage: model.runStep ?? "", squad: sim.headcount,
                                 weapon: sim.weaponDef.name, items: model.build, act: newAct ? actTitle : nil, intel: model.intel, leader: model.weaponHUD?.leader, weaponIcon: model.weaponHUD?.item.icon ?? "scope")
        carryT = newAct ? 4.6 : 3.8
        audio.play("start", vol: 0.6)
        log("stage \(sim.stage.id)")
        suspend()
    }

    private func log(_ s: String) {
        guard logEvents else { return }
        print(String(format: "%.2f %@", CACurrentMediaTime(), s)); fflush(stdout)
    }

    func pause() {
        guard model.screen == .playing, sim.outcome == .running else { return }
        model.screen = .paused
        audio.music(0.25, 0, 0)
        suspend()
    }
    func resume() { click(); model.screen = .playing; lastT = CACurrentMediaTime() }
    func quit() { click(); UIApplication.shared.isIdleTimerDisabled = false; if model.screen == .paused { bankProgress() }; toMenu() }
    func saveAndQuit() { click(); suspend(); UIApplication.shared.isIdleTimerDisabled = false; toMenu() }

    private func showBanner(_ t: String, _ s: String, danger: Bool, time: Float = 2.2) {
        bannerID += 1
        model.banner = Banner(title: t, sub: s, danger: danger, id: bannerID)
        bannerT = time
    }
    private func showHint(_ key: String, _ s: String, _ time: Float = 3.2) {
        guard !shownHints.contains(key), autoplay == nil || key == "start" || key.hasPrefix("lesson") else { return }
        shownHints.insert(key)
        model.hint = s; hintT = time
    }

    // MARK: Input

    func dragBegan() { dragStart = sim.squadX; sim.targetX = sim.squadX }
    /// `dx` is the horizontal drag as a fraction of the screen width.
    func dragged(_ dx: Float) {
        guard model.screen == .playing, bot == nil else { return }
        var t = dragStart + dx * 15
        // Re-anchor at the edges so reversing direction responds immediately.
        if t > sim.steerMax { dragStart -= t - sim.steerMax; t = sim.steerMax }
        if t < sim.steerMin { dragStart += sim.steerMin - t; t = sim.steerMin }
        sim.targetX = t
    }

    // MARK: Loop

    func mtkView(_ view: MTKView, drawableSizeWillChange size: CGSize) {}

    func draw(in view: MTKView) {
        let now = CACurrentMediaTime()
        let real = Float(max(0, min(0.05, now - lastT)))
        if logFPS {
            fpsAcc += Float(now - lastT); fpsN += 1
            if fpsAcc > 3 {
                print(String(format: "fps %.1f gpu %.1fms enemies %d soldiers %d parts %d", Float(fpsN) / fpsAcc, renderer.gpuTime * 1000,
                             sim.enemies.count, sim.soldiers.count, scene.fx.parts.count))
                fflush(stdout)
                fpsAcc = 0; fpsN = 0
            }
        }
        lastT = now
        if model.screen != .paused { update(real) }
        let sz = view.drawableSize
        scene.hideText = model.screen == .menu || model.screen == .results || model.screen == .paused || model.carry != nil
        scene.choiceK = model.choice == nil ? 0 : 1
        scene.hintShown = model.hint != nil
        scene.render(aspect: Float(sz.width / max(1, sz.height)))
        renderer.draw(in: view)
    }

    private func update(_ real: Float) {
        let playing = model.screen == .playing
        let scale: Float = (scene.slowmo > 0 ? 0.3 : 1) * (playing ? speedup : 1)
        let dt = real * scale
        if carryT > 0 {
            carryT -= real
            if carryT <= 0 { model.carry = nil }
            scene.update(0, realDt: real)
            return
        }
        acc += dt
        var n = 0
        while acc >= sim.dt && n < 12 {
            bot?.update(sim)
            sim.step()
            acc -= sim.dt; n += 1
        }
        if n == 12 { acc = 0 }
        if !sim.events.isEmpty {
            scene.handle(sim.events)
            if playing { feedback(sim.events) }
            sim.events.removeAll(keepingCapacity: true)
        }
        scene.update(dt, realDt: real)

        if model.screen == .menu {
            if noticeT > 0 { noticeT -= real; if noticeT <= 0 { model.notice = nil } }
            if sim.time > 60 { startAttract() } else if sim.outcome != .running { endT += real; if endT > 2.5 { startAttract() } }
            return
        }
        guard playing else { return }

        if bannerT > 0 { bannerT -= real; if bannerT <= 0 { model.banner = nil } }
        if hintT > 0 { hintT -= real; if hintT <= 0 { model.hint = nil } }
        if toastT > 0 { toastT -= real; if toastT <= 0 { model.toast = nil } }
        let ch = sim.outcome == .running ? ChoiceRow(sim) : nil
        if ch != model.choice {
            if let c = ch, let o = model.choice, c.selected != o.selected { audio.play("click", vol: 0.6, pitch: 1.3); haptics.tick() }
            if let c = ch, model.choice == nil { log("choice \(c.title)"); if sim.exiting { model.toast = nil } }
            model.choice = ch
        }
        hudT -= real
        if hudT <= 0 {
            hudT = 0.15
            if abs(model.progress - sim.progress) > 0.004 { model.progress = sim.progress }
            let s = sim.streak >= 100 ? sim.streak / 10 * 10 : 0
            if s != model.streak { model.streak = s }
            if Int(sim.armor) != model.armor { model.armor = Int(sim.armor) }
            refreshWeapon()
            refreshMeters()
            contextualHints()
            let c = Float(sim.count)
            if sim.outcome == .running {
                if sim.inBossFight { audio.music(0.55, 0.55, 0.6) }
                else { audio.music(0.5, 0.5 * sat((c - 8) / 25), 0.55 * sat((c - 50) / 60)) }
            }
        }
        ambience(dt)

        if sim.outcome != .running {
            endT += real
            if sim.continuesRun { if endT > 1.0 { advance() } }
            else if endT > (sim.outcome == .won ? 2.8 : 1.8) { finish() }
        }
    }

    private func refreshMeters() {
        var bh: BossHUD?
        if sim.inBossFight, let b = sim.boss, let t = sim.enrageIn {
            bh = BossHUD(enrageIn: Int(t.rounded(.up)), enraged: b.enraged, stagger: (sim.staggerMeter * 20).rounded() / 20,
                         staggered: sim.tick < b.staggerUntil, hidden: sim.bossHidden)
        }
        if bh != model.bossHUD { model.bossHUD = bh }
        featT -= 0.15
        if featT <= 0 {
            featT = 0.6
            let live = sim.featStats
            if let g = sim.stage.op?.goal {
                let v = live[g.stat] ?? 0
                let gh = GoalHUD(text: g.desc, value: "\(v)/\(g.goal)", met: g.atMost != true && v >= g.goal)
                if gh != model.goalHUD { model.goalHUD = gh }
            }
            if recording && sim.outcome == .running {
                let got = model.award(live)
                earnedFeats += got; featQueue += got
            }
        }
        if !featQueue.isEmpty && model.banner == nil && model.toast == nil && model.choice == nil && sim.outcome == .running {
            let f = featQueue.removeFirst()
            bannerID += 1
            model.toast = Toast(item: BuildItem(feat: f, content), sub: f.unlocks == nil ? "FEAT EARNED" : "FEAT EARNED · NEW UNLOCK", id: bannerID)
            toastT = 3.4
            audio.play("feat", vol: 0.7); haptics.success()
            log("feat \(f.id)")
        }
    }

    private func contextualHints() {
        if model.hint == nil && autoplay == nil { tacticHints() }
        if sim.barrels.contains(where: { $0.group != 0 && $0.z - sim.squadZ < 34 }) { showHint("linked", "Linked barrels: break one and the other is lost") }
        if sim.barrels.contains(where: { $0.style == .cage && $0.z - sim.squadZ < 34 }) { showHint("cage", "Break the cage to free a support unit") }
        if sim.inBossFight, let b = sim.boss, content.bosses[b.def].weakRadius != nil, model.hint == nil, shownHints.contains("arm") {
            showHint("weak", sim.enrageIn == nil ? "Aim at the glowing weak point for extra damage" : "Keep hitting the weak point to stagger the boss")
        }
        guard sim.stageIndex == 0 || sim.inBossFight else { return }
        for g in sim.gates where g.shootable && g.value < 0 && g.z - sim.squadZ < 32 && !g.used {
            showHint("deep", "Keep firing at the red gate to raise its number")
        }
        if sim.barrels.contains(where: { $0.style == .bomb && $0.z - sim.squadZ < 32 }) { showHint("bomb", "Shoot bomb barrels to set off a chain reaction") }
        if sim.enemies.contains(where: { content.enemies[$0.def].behavior == .bloater && $0.z - sim.squadZ < 32 }) {
            showHint("bloat", "Bloaters explode. Pop them in the crowd")
        }
    }

    private func tacticHints() {
        for e in sim.enemies where e.z - sim.squadZ < 34 {
            let d = content.enemies[e.def]
            if d.special, let t = d.desc, !shownHints.contains(d.id) { showHint(d.id, "\(d.name): \(t)", 3.8); return }
            if e.mutation == .armor && !shownHints.contains("armor") { showHint("armor", "Armored elite: blasts and heavy rounds break through", 3.4); return }
            if e.mutation == .split && !shownHints.contains("split") { showHint("split", "Splitting elite: it bursts into a pack when killed", 3.4); return }
            if e.mutation == .regen && !shownHints.contains("regen") { showHint("regen", "Regenerating elite: keep firing, or burn it to stop the healing", 3.4); return }
            if e.mutation == .volatile && !shownHints.contains("volatile") { showHint("volatile", "Volatile elite: it explodes, so kill it from afar", 3.4); return }
        }
        for o in sim.obstacles where o.z - sim.squadZ < 34 && !o.hit && !shownHints.contains(o.kind.rawValue) {
            switch o.kind {
            case .roller: showHint("roller", "Rolling tire! Step out of its lane"); return
            case .snowball: showHint("snowball", "Snowball! It crushes anything in its lane"); return
            case .door: showHint("door", "Blast doors lock in as you approach. Take the open lane"); return
            case .vent: showHint("vent", "Fire vents burn soldiers and zombies alike"); return
            default: break
            }
        }
        if sim.barrels.contains(where: { $0.style == .flare && $0.z - sim.squadZ < 32 }) && !shownHints.contains("flare") { showHint("flare", "Shoot the flare to light the road"); return }
        if sim.barrels.contains(where: { $0.style == .pod && $0.z - sim.squadZ < 32 }) && !shownHints.contains("pod") { showHint("pod", "Destroy egg pods before they hatch"); return }
        if sim.gates.contains(where: { $0.mystery && !$0.used && $0.z - sim.squadZ < 30 }) && !shownHints.contains("mystery") { showHint("mystery", "A hidden gate is a gamble"); return }
        if sim.obstacles.contains(where: { $0.kind == .spikes && $0.z - sim.squadZ < 30 }) { showHint("spikes", "Spike strips! Steer around them"); return }
        if sim.obstacles.contains(where: { $0.kind == .wreck && $0.z - sim.squadZ < 30 }) { showHint("wreck", "Wrecks split the road. Pick a side early"); return }
        if sim.amps.contains(where: { $0.z - sim.squadZ < 30 }) { showHint("amp", "Fire through the amplifier gate for extra damage"); return }
        if let h = model.protoHint, model.weaponHUD?.parts.filter({ $0 }).count == 2 { showHint("proto" + h, h, 3.8) }
    }

    private var roar: String {
        if let s = sim.boss.flatMap({ content.bosses[$0.def].sound }), audio.has("roar_" + s) { return "roar_" + s }
        return "roar"
    }

    private func ambience(_ dt: Float) {
        guard sim.outcome == .running else { return }
        groanT -= dt
        if groanT <= 0 {
            groanT = Float.random(in: 1.2...3)
            if let e = sim.enemies.first(where: { $0.active && $0.z - sim.squadZ < 28 }) {
                audio.play("groan", vol: 0.12, jitter: 0.2, pan: e.x / 6)
            }
        }
        if let b = sim.boss, b.mode == .idle || b.mode == .recover {
            stepT -= dt
            if stepT <= 0 { stepT = 0.98; audio.play(["dredger", "plowman"].contains(content.bosses[b.def].id) ? "mechstep" : "step", vol: 0.35, jitter: 0.1) }
        }
    }

    private func finish() {
        let won = sim.outcome == .won
        let run = sim.isRun
        let mode = sim.content.mode
        let i = run ? (sim.content.runStart ?? sim.stageIndex) : sim.stageIndex
        let plan = run ? model.activePlan : nil
        let day = plan?.day ?? 0
        let prev = day > 0 ? model.dailyBest(day) : model.best[i]
        let score = run ? sim.carriedScore + sim.score : sim.score
        let grade = run ? sim.runGrade : sim.grade
        let cleared = (sim.stage.route?.depth ?? 0) + (won ? 1 : 0)
        // Endless keeps its best score however the run ends.
        let scored = won || mode?.id == "endless"
        var nb = scored && autoplay == nil && day == 0 ? model.record(i, score: score, grade: won ? grade : "") : false
        var opened: Int?
        var earned: [IntelLine] = []
        if recording {
            if !run && won { model.recordStars(i, sim.stars) }
            let live = sim.featStats
            earnedFeats += model.award(live)
            model.bank(live)
            if sim.recordTape { model.store(nil) }
            earned = earnedFeats.sorted { ($0.unlocks != nil ? 0 : 1) < ($1.unlocks != nil ? 0 : 1) }.map { f in
                let it = BuildItem(feat: f, content)
                return IntelLine(icon: it.icon, name: f.name, desc: unlockText(f, content).map { "Unlocked: " + $0 } ?? f.desc, hex: it.hex)
            }
        }
        if let p = plan, recording {
            if day > 0 { nb = won && score > prev }
            opened = model.finishRun(p, won: won, score: score)
            earned = model.file(RunRecord(sim)) + earned
            replan()
        }
        if !earned.isEmpty || opened != nil { audio.play(earnedFeats.isEmpty ? "unlock" : "feat", vol: 0.7, delay: 0.5) }
        let next = run ? nil : model.nextOp(i)
        clearHUD()
        var r = RunResult(won: won, stage: sim.stageIndex, grade: grade, score: score, best: max(prev, scored ? score : 0),
                          newBest: nb && prev > 0, survivors: sim.headcount, stats: run ? sim.totalStats : sim.stats, progress: sim.progress,
                          hasNext: next != nil, title: run ? (mode?.name ?? content.run?.name ?? sim.stage.name) : sim.stage.name, isRun: run,
                          retry: run ? runRoot : i, items: BuildItem.all(sim), path: run ? sim.path.map { content.stages[$0].name } : [], plan: plan, opened: opened, earned: earned,
                          commander: sim.leader?.name, mark: run ? worstMark() : nil)
        r.next = next; r.cleared = cleared
        if !run {
            r.stars = sim.stars
            r.goals = [("Clear the operation", won), ("Score \(sim.stage.par.formatted())", won && score >= sim.stage.par)]
            if let g = sim.stage.op?.goal { r.goals.append((g.desc, won && sim.met(g))) }
        }
        model.result = r
        model.screen = .results
        audio.music(0.4, 0.15, 0)
    }

    private func worstMark() -> Float? {
        let s = sim.totalStats
        guard let w = s.worst, let k = s.log.firstIndex(where: { $0.stage == w.stage }) else { return nil }
        let total = s.log.reduce(0) { $0 + $1.seconds }
        guard total > 0 else { return nil }
        let before = s.log.prefix(k).reduce(0) { $0 + $1.seconds }
        let l = s.log[k]
        return min(1, (before + l.seconds * (w.boss ? 0.92 : min(0.85, w.progress * 0.85))) / total)
    }

    private func feedback(_ events: [SimEvent]) {
        let crowd = sat(Float(sim.count) / 120)
        for e in events {
            switch e {
            case let .shot(x, _, w):
                let pan = x / 8
                let wd = content.weapons[w]
                switch wd.sound ?? (wd.id == "minigun" ? "mini" : wd.id) {
                case "mini": audio.play("mini", vol: 0.16 - crowd * 0.05, jitter: 0.08, pan: pan, gap: 0.055, group: "shot")
                case "rocket": audio.play("rocket", vol: 0.3 - crowd * 0.12, jitter: 0.12, pan: pan, gap: 0.12, group: "shot")
                case "shotgun": audio.play("shotgun", vol: 0.26 - crowd * 0.06, jitter: 0.06, pan: pan, gap: 0.12, group: "shot")
                case "grenade": audio.play("grenade", vol: 0.32 - crowd * 0.08, jitter: 0.08, pan: pan, gap: 0.12, group: "shot")
                case "tesla": audio.play("tesla", vol: 0.27 - crowd * 0.07, jitter: 0.08, pan: pan, gap: 0.1, group: "shot")
                case "sniper": audio.play("sniper", vol: 0.42 - crowd * 0.1, jitter: 0.05, pan: pan, gap: 0.3)
                case "flamer": audio.play("flamer", vol: 0.3 - crowd * 0.06, jitter: 0.04, pan: pan, gap: 0.2, group: "flamer")
                case "disc": audio.play("disc", vol: 0.3 - crowd * 0.08, jitter: 0.06, pan: pan, gap: 0.15, group: "shot")
                case "seeker": audio.play("seeker", vol: 0.3 - crowd * 0.1, jitter: 0.08, pan: pan, gap: 0.1, group: "shot")
                default: audio.play("rifle", vol: 0.22 - crowd * 0.08, jitter: 0.08, pan: pan, gap: 0.075, group: "shot")
                }
            case let .hitEnemy(x, _):
                audio.play("hit", vol: 0.18, jitter: 0.2, pan: x / 8, gap: 0.08)
            case let .enemyDied(_, x, _, _, _):
                audio.play("kill", vol: 0.3, jitter: 0.2, pan: x / 8, gap: 0.07)
            case let .explosion(x, _, _, big):
                if big { audio.play("bigboom", vol: 0.6, jitter: 0.1, pan: x / 8, gap: 0.15); haptics.slam() }
                else { audio.play("boom", vol: 0.22, jitter: 0.15, pan: x / 8, gap: 0.14) }
            case let .hitBarrel(id, x, _):
                let style = sim.barrels.first { $0.id == id }?.style
                if style == .pod { audio.play("hit", vol: 0.3, pitch: 0.7, jitter: 0.15, pan: x / 8, gap: 0.1, group: "barrel"); break }
                if style == .barricade { audio.play("thud", vol: 0.25, pitch: 0.7, jitter: 0.15, pan: x / 8, gap: 0.1, group: "barrel"); break }
                let tires = style == .tires
                audio.play(tires ? "thud" : "clang", vol: tires ? 0.25 : 0.3, jitter: 0.15, pan: x / 8, gap: 0.09, group: "barrel")
            case let .barrelBroken(b):
                if b.style == .flare { haptics.success(); break }
                if b.style == .pod { audio.play("split", vol: 0.5, jitter: 0.1, pan: b.x / 8); haptics.hit(); break }
                if b.style == .barricade { audio.play("crash", vol: 0.45, pitch: 0.8, pan: b.x / 8); haptics.hit(); break }
                audio.play(b.style == .tires ? "tires" : "drum", vol: 0.5, pan: b.x / 8)
                if b.style != .bomb && !b.reward.isBuild { audio.play("powerup", vol: 0.6, delay: 0.1); haptics.success() }
            case .barrelForfeited: break
            case .barrelCrash:
                audio.play("crash", vol: 0.45); haptics.slam()
            case let .gateTick(id, _, x, _):
                if id != tickGate { tickGate = id; tickCount = 0 }
                tickCount += 1
                let semis = Float(min(tickCount, 24)) * 0.5
                audio.play("tick", vol: 0.4, pitch: 0.7 * powf(2, semis / 12), pan: x / 8, gap: 0.05)
                haptics.tick()
            case .gateFlipped:
                audio.play("flip", vol: 0.6); haptics.hit()
            case let .gateTaken(g, delta):
                if g.isChoice { audio.play("gate", vol: 0.5); haptics.hit(1) }
                else if g.sacrifice > 0 { audio.play("sacrifice", vol: 0.7); haptics.slam() }
                else if delta >= 0 { audio.play("gate", vol: 0.6); haptics.hit(1) } else { audio.play("badgate", vol: 0.6); haptics.failure() }
            case let .soldierLost(x, _, cause):
                if cause != .gate && cause != .sacrifice { audio.play("hurt", vol: 0.35, jitter: 0.15, pan: x / 8, gap: 0.12); haptics.hit(0.6) }
            case let .squadGrew(n):
                for k in 0..<min(8, n) { audio.play("pop", vol: 0.25, pitch: 1 + Float(k) * 0.08, delay: 0.05 + Float(k) * 0.045) }
            case .weaponChanged, .boost:
                break
            case .bossArrived:
                audio.play(roar, vol: 0.8); haptics.slam()
                if let b = sim.boss {
                    let def = content.bosses[b.def]
                    let title = bossTitle(b)
                    model.bossName = title
                    selectMusic()
                    showBanner(title.uppercased(), b.champion ? "CHAMPION · EXTRA ATTACK" : "DODGE THE RED LANES", danger: true, time: 2.4)
                    if def.look != nil, let t = def.desc { showHint("boss", t, 5) }
                    log("boss \(def.id)")
                }
            case let .bossWindup(kind):
                if kind == .slam || kind == .sweep {
                    audio.play("warn", vol: 0.3); haptics.warning()
                    let arm = sim.boss.flatMap { content.bosses[$0.def].armName }?.lowercased() ?? "arm"
                    showHint("arm", "Shoot the \(arm == "arm" ? "crane arm" : arm) to stop the slams", 3.5)
                } else if kind == .summon || kind == .dropGates { audio.play(roar, vol: 0.35, pitch: 1.2) }
                else if kind == .barrage { audio.play("warn", vol: 0.3); haptics.warning(); showHint("barrage", "Barrage! Keep moving to the open side", 2.5) }
                else if kind == .furnace { audio.play("warn", vol: 0.3); haptics.warning(); showHint("furnace", "Stay out of the burning lane", 2.5) }
                else if kind == .roll { audio.play("warn", vol: 0.3); haptics.warning(); showHint("rockslide", "Get out of the way of the avalanche", 2.5) }
                else if kind == .pods { showHint("pods", "Destroy the egg pods before they hatch", 3) }
                else if kind == .blackout { showHint("blackout", "Lights out! Shoot the flare to expose the boss", 3.5); haptics.warning() }
            case .bossSlam:
                audio.play("slam", vol: 0.8, gap: 0.1); haptics.slam()
            case .bossPhase:
                audio.play(roar, vol: 0.6, pitch: 1.1); haptics.slam()
            case .armBroken:
                audio.play("bigboom", vol: 0.7); audio.play(roar, vol: 0.6, pitch: 1.3, delay: 0.3); haptics.success()
            case .bossDied:
                if sim.exiting {
                    model.bossName = nil
                    showBanner("STAGE CLEAR", "CLAIM YOUR SPOILS", danger: false, time: 2.2)
                    audio.play(audio.stinger("clear"), vol: 0.7, delay: 0.8)
                    log("clear")
                }
                audio.play("bigboom", vol: 0.9); audio.play(roar, vol: 0.6, pitch: 0.8, delay: 0.2); haptics.slam()
            case .closeDodge:
                audio.play("dodge", vol: 0.6); haptics.hit()
            case let .gained(kind, idx, replaced):
                let item = BuildItem(content, kind, idx)
                var sub = kind == .support ? "SUPPORT JOINS" : "NEW " + item.kindName
                if let o = replaced { sub = "REPLACED " + BuildItem(content, kind, o).name.uppercased() }
                bannerID += 1
                model.toast = Toast(item: item, sub: sub, id: bannerID); toastT = 2.6
                model.build = BuildItem.all(sim)
                switch kind {
                case .attachment: audio.play("attach", vol: 0.7)
                case .perk: audio.play("perk", vol: 0.7)
                case .support: audio.play("reinforce", vol: 0.8)
                }
                haptics.success()
                log("gained \(item.id)")
            case let .reaction(kind, x, _, _):
                switch kind {
                case .shatter: audio.play("shatter", vol: 0.4, jitter: 0.12, pan: x / 8, gap: 0.18)
                case .detonate: audio.play("detonate", vol: 0.4, jitter: 0.12, pan: x / 8, gap: 0.18)
                case .corrode: audio.play("corrode", vol: 0.4, jitter: 0.1, pan: x / 8, gap: 0.25)
                }
            case let .arc(x, _, _, _):
                audio.play("zap", vol: 0.16, jitter: 0.2, pan: x / 8, gap: 0.15)
            case let .supportShot(def, x, _):
                let sd = content.supportDefs[def]
                switch sd.role {
                case .gun: audio.play("mini", vol: 0.1, pitch: 0.85, jitter: 0.08, pan: x / 8, gap: 0.12, group: "hero")
                case .ram: audio.play("rifle", vol: 0.14, pitch: 0.8, jitter: 0.08, pan: x / 8, gap: 0.15, group: "hero")
                case .drone: audio.play("drone", vol: 0.3, jitter: 0.08, pan: x / 8, gap: 0.35, group: "drone")
                case .medic, .engineer: audio.play("rifle", vol: 0.1, pitch: 1.2, jitter: 0.08, pan: x / 8, gap: 0.2, group: "hero")
                default:
                if sd.heavy == true { audio.play("cannon", vol: 0.45, jitter: 0.08, pan: x / 8); haptics.tap(0.5) }
                else { audio.play("zap", vol: 0.22, pitch: 0.8, jitter: 0.1, pan: x / 8, gap: 0.1, group: "hero") }
                }
            case .armorHit:
                audio.play("clang", vol: 0.3, pitch: 0.7, gap: 0.15, group: "armor")
            case .perkTriggered:
                audio.play("flip", vol: 0.5, pitch: 1.2); haptics.hit()
            case .strikeWarning:
                audio.play("whistle", vol: 0.45, gap: 0.3); audio.play("warn", vol: 0.25, gap: 0.5); haptics.warning()
                showHint("strike", "Incoming fire! Get out of the red lane", 2.5)
            case let .strike(x, _, _):
                audio.play("bigboom", vol: 0.6, jitter: 0.1, pan: x / 8, gap: 0.1); haptics.slam()
            case .bossExposed:
                audio.play("crash", vol: 0.6, pitch: 0.8); haptics.success()
                showHint("exposed", "The boss is exposed and takes extra damage", 3)
            case let .routeChosen(s):
                audio.play(audio.stinger("clear"), vol: 0.7); haptics.success()
                let elite = (content.stages[s].route?.threat ?? 0) >= 3
                if elite { audio.play("alarm", vol: 0.5, gap: 1.0) }
                showBanner(content.stages[s].name.uppercased(), elite ? "ELITE ROUTE AHEAD" : "MOVING OUT", danger: elite, time: 1.5)
                log("route \(content.stages[s].id)")
            case .won:
                if sim.continuesRun { break }
                log("won")
                audio.music(0, 0, 0); audio.play(audio.stinger("win"), vol: 0.7, delay: 0.6); haptics.success()
                showBanner("VICTORY", "\(sim.headcount) SOLDIERS SURVIVED", danger: false, time: 3)
            case .lost:
                log("lost")
                audio.music(0, 0, 0); audio.play(audio.stinger("lose"), vol: 0.7); haptics.failure()
                showBanner("OVERRUN", "", danger: true, time: 2)
            case let .prototype(w):
                bannerID += 1
                model.toast = Toast(item: BuildItem(weapon: w, content), sub: "PROTOTYPE ASSEMBLED", id: bannerID); toastT = 3.6
                audio.play("unlock", vol: 0.8); audio.play("attach", vol: 0.6); haptics.success()
                log("prototype \(content.weapons[w].id)")
            case let .lesson(t):
                showHint("lesson" + t, t, 4.2)
                log("lesson \(t)")
            case let .cue(k, x, _):
                cueFeedback(k, x / 8)
            }
        }
    }

    private func cueFeedback(_ k: Cue, _ pan: Float) {
        switch k {
        case .shield: audio.play("shield", vol: 0.18, jitter: 0.15, pan: pan, gap: 0.08)
        case .shieldBreak: audio.play("shieldbreak", vol: 0.45, jitter: 0.08, pan: pan, gap: 0.15); haptics.tap()
        case .spit: audio.play("spit", vol: 0.4, jitter: 0.1, pan: pan, gap: 0.25)
        case .charge: audio.play("charge", vol: 0.45, jitter: 0.08, pan: pan, gap: 0.4); haptics.warning()
        case .scream: audio.play("scream", vol: 0.4, jitter: 0.06, pan: pan, gap: 0.8)
        case .sabotage: audio.play("sabotage", vol: 0.4, jitter: 0.06, pan: pan, gap: 0.5)
        case .split: audio.play("split", vol: 0.4, jitter: 0.1, pan: pan, gap: 0.15)
        case .heal: audio.play("heal", vol: 0.45, gap: 0.6)
        case .flood: audio.play("flood", vol: 0.5, pan: pan); haptics.warning(); showHint("flood", "Flood incoming! Get to the dry half", 2.5)
        case .acid: audio.play("split", vol: 0.25, pitch: 1.4, jitter: 0.1, pan: pan, gap: 0.25)
        case .chargeHit: audio.play("crash", vol: 0.5, pan: pan, gap: 0.2); haptics.slam()
        case .stomp: audio.play("mechstep", vol: 0.6, pitch: 0.8, pan: pan, gap: 0.3); haptics.hit()
        case .ram: audio.play("crash", vol: 0.5, pitch: 1.1, pan: pan, gap: 0.2); haptics.hit()
        case .amp: audio.play("tick", vol: 0.12, pitch: 1.6, pan: pan, gap: 0.4, group: "amp")
        case .reinforce: audio.play("reinforce", vol: 0.5); showHint("reinforce", "Reinforcements dropped ahead. Break the barrel open", 3)
        case .hijack: audio.play("hijack", vol: 0.5, pan: pan, gap: 0.5); haptics.warning(); showHint("hijack", "Gate hijacked! Shoot it back up, or let it pass to hurt the boss", 3.2)
        case .spikes: audio.play("spikes", vol: 0.45, jitter: 0.06, pan: pan, gap: 0.3); haptics.hit()
        case .airstrike: audio.play("whistle", vol: 0.35, pitch: 1.2, pan: pan, gap: 0.5)
        case .twinDown: audio.play(roar, vol: 0.5, pitch: 0.8, pan: pan); haptics.slam(); showHint("twin", "One is down! Finish the other before it gets back up", 3)
        case .twinUp: audio.play(roar, vol: 0.6, pitch: 1.15, pan: pan); haptics.slam()
        case .backfire: audio.play("flip", vol: 0.7, pitch: 0.8); audio.play("bigboom", vol: 0.5, delay: 0.1); haptics.success()
        case .elite: audio.play("dodge", vol: 0.35, pitch: 1.3, pan: pan, gap: 0.3)
        case .leap: audio.play("leap", vol: 0.45, jitter: 0.08, pan: pan, gap: 0.3); haptics.warning()
        case .burrow: audio.play("burrow", vol: 0.45, jitter: 0.08, pan: pan, gap: 0.4)
        case .mend: audio.play("mend", vol: 0.4, pan: pan, gap: 0.6)
        case .hatch: audio.play("hatch", vol: 0.45, jitter: 0.1, pan: pan, gap: 0.25)
        case .roll: audio.play("roll", vol: 0.5, jitter: 0.06, pan: pan, gap: 0.6)
        case .flare: audio.play("flare", vol: 0.5, jitter: 0.06, pan: pan, gap: 0.4)
        case .door: audio.play("blastdoor", vol: 0.55, jitter: 0.04, pan: pan, gap: 0.4); haptics.hit(0.6)
        case .vent: audio.play("vent", vol: 0.5, jitter: 0.06, pan: pan, gap: 0.4)
        case .mine: audio.play("mine", vol: 0.4, pan: pan, gap: 0.2)
        case .repair: audio.play("repair", vol: 0.45, jitter: 0.03, pan: pan, gap: 0.5)
        case .blackout: audio.play("blackout", vol: 0.6)
        case .avalanche: audio.play("avalanche", vol: 0.55, pan: pan, gap: 1.5)
        case .enrage:
            audio.play("enrage", vol: 0.6); haptics.slam()
            showBanner("ENRAGED", "FINISH IT NOW", danger: true, time: 2)
            log("enrage")
        case .stagger: audio.play("stagger", vol: 0.6, gap: 0.5); haptics.success(); log("stagger")
        case .gamble: audio.play("gamble", vol: 0.5, gap: 0.3)
        case .ambush: audio.play("alarm", vol: 0.5, gap: 1.0); haptics.warning()
        case .corrode: audio.play("corrode", vol: 0.35, jitter: 0.1, pan: pan, gap: 0.3)
        case .ricochet: audio.play("ricochet", vol: 0.3, jitter: 0.1, pan: pan, gap: 0.12)
        case .decoy: audio.play("reinforce", vol: 0.35, pitch: 1.3, pan: pan, gap: 0.5)
        case .shockwave: audio.play("detonate", vol: 0.45, pitch: 0.8, gap: 0.3); haptics.hit()
        case .jackpot: audio.play("powerup", vol: 0.55, pitch: 1.2, gap: 0.3); haptics.success()
        case .mark: audio.play("tick", vol: 0.35, pitch: 1.5, pan: pan, gap: 0.5, group: "mark")
        case .revive:
            audio.play("reinforce", vol: 0.8); haptics.success()
            showBanner("SECOND WIND", "BACK IN THE FIGHT", danger: false, time: 1.8)
        }
    }
}
