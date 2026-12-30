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

    func load(_ c: Content) {
        stages = c.stages
        operations = c.operations
        run = c.run
        runStart = c.run.flatMap { c.stageIndex($0.start) }
        best = stages.map { d.integer(forKey: "best." + $0.id) }
        grades = stages.map { d.string(forKey: "grade." + $0.id) ?? "" }
        sfx = d.object(forKey: "sfx") as? Bool ?? true
        music = d.object(forKey: "music") as? Bool ?? true
        haptics = d.object(forKey: "haptics") as? Bool ?? true
        loadLadder()
        selected = operations[min(operations.count - 1, unlocked)]
        // The run is the headline mode once the player has finished the first operation.
        runSelected = runStart != nil && (d.object(forKey: "runSelected") as? Bool ?? (best[operations[0]] > 0))
    }
    /// Position in `operations` of the furthest open stage.
    var unlocked: Int {
        var i = 0
        while i < operations.count - 1 && best[operations[i]] > 0 { i += 1 }
        return i
    }
    func rememberMode() { d.set(runSelected, forKey: "runSelected") }
    func save() {
        d.set(sfx, forKey: "sfx"); d.set(music, forKey: "music"); d.set(haptics, forKey: "haptics")
        game?.applySettings()
    }
    func record(_ i: Int, score: Int, grade: String) -> Bool {
        guard score > best[i] else { return false }
        best[i] = score; grades[i] = grade
        d.set(score, forKey: "best." + stages[i].id); d.set(grade, forKey: "grade." + stages[i].id)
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

    init(view: MTKView, model: GameModel) {
        content = try! Content.load(from: Bundle.main.url(forResource: "content", withExtension: "json")!)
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
            if self?.autoplay == nil { self?.pause() }
        }
        toMenu()
        parseArgs()
    }

    /// Launch options for testing: -stage N -bot expert -skip SECONDS -speed X -fps -unlock
    /// -route 0|1 -fav id,id -kit id,id -events -seed N -threat N -twist N -daily
    private func parseArgs() {
        let a = UserDefaults.standard
        logFPS = CommandLine.arguments.contains("-fps")
        logEvents = CommandLine.arguments.contains("-events")
        botRoute = a.string(forKey: "route").flatMap { Int($0) }
        botFavs = (a.string(forKey: "fav") ?? "").split(separator: ",").map(String.init)
        testKit = (a.string(forKey: "kit") ?? "").split(separator: ",").map(String.init)
        if CommandLine.arguments.contains("-unlock") {
            for i in model.best.indices where model.best[i] == 0 { model.best[i] = 1 }
            model.debugUnlock = true
            model.threatOpen = model.maxThreat
        }
        if let s = a.string(forKey: "seed").flatMap({ UInt64($0) }) { nextSeed = s }
        if a.object(forKey: "threat") != nil { model.threat = max(0, min(model.maxThreat, a.integer(forKey: "threat"))); model.threatOpen = max(model.threatOpen, model.threat) }
        if CommandLine.arguments.contains("-daily") { model.daily = true }
        if CommandLine.arguments.contains("-unlock") || a.object(forKey: "threat") != nil || model.daily { model.runSelected = model.runStart != nil }
        replan()
        if a.float(forKey: "speed") > 0 { speedup = a.float(forKey: "speed") }
        let st = a.integer(forKey: "stage")
        guard st > 0 else { return }
        autoplay = a.string(forKey: "bot").flatMap { BotSkill(rawValue: $0) }
        if a.object(forKey: "seed") != nil || a.object(forKey: "threat") != nil || a.object(forKey: "twist") != nil || model.daily {
            var p = model.plan
            if p.day == 0 { p.seed = a.object(forKey: "seed") != nil ? nextSeed : guidedSeed; p.threat = model.threat; p.twist = content.twist(for: p.seed) }
            if a.object(forKey: "twist") != nil { p.twist = a.integer(forKey: "twist") }
            testPlan = p
            model.debugUnlock = true
        }
        start(min(st, content.stages.count) - 1)
        let skip = a.float(forKey: "skip")
        if skip > 0 {
            let b = makeBot(.expert, seed: 1)
            var left = skip
            sim.recordEvents = false
            while left > 0 {
                if sim.continuesRun, let n = sim.nextStage(seed: 1) { sim = n; sim.recordEvents = false }
                guard sim.outcome == .running else { break }
                b.update(sim); sim.step(); left -= sim.dt
            }
            sim.recordEvents = true
            if bot != nil { bot = b }
            enterStage()
            model.carry = nil
            scene.reset(sim)
            scene.zoom = scene.targetZoom
            let (p, t) = scene.camTarget(); scene.camPos = p; scene.camAt = t
            if sim.gates.contains(where: { $0.slide != 0 && !$0.used && $0.z - sim.squadZ < 34 }) { showHint("slide", "Follow the sliding gate to catch it") }
        if sim.inBossFight, let bs = sim.boss { model.bossName = content.bosses[bs.def].name }
            model.banner = nil
        }
    }

    private func makeBot(_ s: BotSkill, seed: UInt64) -> Bot {
        let b = Bot(skill: s, seed: seed)
        b.route = botRoute; b.favorites = botFavs
        return b
    }

    private func clearHUD() {
        model.result = nil; model.banner = nil; model.hint = nil; model.bossName = nil
        model.choice = nil; model.toast = nil; model.carry = nil; model.streak = 0
        carryT = 0
    }

    func applySettings() {
        audio.sfxOn = model.sfx; audio.musicOn = model.music; haptics.on = model.haptics
    }

    // MARK: Flow

    func toMenu() {
        autoplay = nil
        testPlan = nil
        model.screen = .menu
        clearHUD()
        replan()
        startAttract()
    }

    private func startAttract() {
        seed += 1
        sim = Simulation(content: content, stage: model.runSelected ? (model.runStart ?? model.selected) : model.selected, seed: seed)
        let b = Bot(skill: .expert, seed: seed)
        sim.recordEvents = false
        while sim.time < 22 && sim.outcome == .running { b.update(sim); sim.step() }
        sim.recordEvents = true
        bot = b
        scene.menuMode = true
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

    func selectRun() {
        guard !model.runSelected else { return }
        click()
        model.runSelected = true
        model.rememberMode()
        startAttract()
    }

    func deploy() { replan(); start(model.runSelected ? (model.runStart ?? model.selected) : model.selected) }
    /// Restarting from the pause screen replays the same road.
    func restart() { start(runRoot, plan: model.activePlan) }

    func replay(_ p: RunPlan?) {
        if let p = p, p.day == 0, p.threat != model.threat { model.threat = p.threat; model.saveLadder() }
        replan()
        start(runRoot)
    }

    private func replan() {
        if model.daily && model.ladderOpen {
            let day = RunPlan.today(), s = content.dailySeed(day)
            model.plan = RunPlan(seed: s, threat: content.dailyThreat, twist: content.twist(for: s), day: day)
        } else if model.guided && model.threat == 0 {
            model.plan = RunPlan()
        } else {
            model.plan = RunPlan(seed: nextSeed, threat: model.threat, twist: content.twist(for: nextSeed))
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
        if !testKit.isEmpty {
            let st = content.stages[i]
            var l = Loadout(count: st.startSquad, weapon: content.weaponIndex(st.startWeapon) ?? 0)
            l.attachments = testKit.compactMap { content.attachmentIndex($0) }
            l.perks = testKit.compactMap { content.perkIndex($0) }
            l.supports = testKit.compactMap { content.supportIndex($0) }
            kit = l
        }
        if content.stages[i].route != nil {
            let p = again ?? testPlan ?? (autoplay == nil ? model.plan : RunPlan())
            model.activePlan = p
            model.activeMods = content.runMods(threat: p.threat, twist: p.twist)
            sim = Simulation(content: content.forRun(threat: p.threat, twist: p.twist), stage: i, seed: p.seed, loadout: kit)
            if p.seed == nextSeed { nextSeed = UInt64.random(in: 2...UInt64(UInt32.max)) }
            replan()
            log("run seed \(p.seed) threat \(p.threat) twist \(p.twist)")
        } else {
            model.activePlan = nil; model.activeMods = []
            sim = Simulation(content: content, stage: i, seed: autoplay == nil ? seed &+ UInt64(Date().timeIntervalSince1970) : 1, loadout: kit)
        }
        bot = autoplay.map { makeBot($0, seed: 1) }
        scene.menuMode = false
        shownHints.removeAll()
        enterStage()
        model.screen = .playing
        audio.play("start", vol: 0.6)
        haptics.hit()
        var sub = sim.isRun ? "\((content.run?.name ?? "Run").uppercased()) · \(model.runStep ?? "")" : "STAGE \((model.operations.firstIndex(of: i) ?? i) + 1) · HARBOR SPAN"
        if let p = model.activePlan, p.threat > 0 || p.day > 0 { sub = (p.day > 0 ? "DAILY RUN · " : "") + "THREAT \(p.threat)" }
        showBanner(sim.stage.name.uppercased(), sub, danger: false, time: 2.2)
        if let t = sim.twist { showHint("start", "\(t.name): \(t.desc)", 5) }
        else if let h = sim.stage.hint, !sim.isRun || sim.runSeed == guidedSeed { showHint("start", h, 4.5) }
        UIApplication.shared.isIdleTimerDisabled = true
    }

    private func enterStage() {
        scene.reset(sim)
        acc = 0; endT = 0; hudT = 0
        clearHUD()
        model.progress = 0
        model.build = BuildItem.all(sim)
        model.armor = Int(sim.armor)
        model.runStep = sim.stage.route.map { "STAGE \($0.depth + 1)/\(content.run?.length ?? 3)" }
    }

    private func advance() {
        seed += 1
        guard let n = sim.nextStage(seed: autoplay == nil ? seed : 1) else { return }
        sim = n
        bot = autoplay.map { makeBot($0, seed: 1) }
        enterStage()
        scene.zoom = scene.targetZoom
        let (p, t) = scene.camTarget(); scene.camPos = p; scene.camAt = t
        model.carry = StageCarry(title: sim.stage.name.uppercased(), stage: model.runStep ?? "", squad: sim.count,
                                 weapon: sim.weaponDef.name, items: model.build)
        carryT = 3.2
        audio.play("start", vol: 0.6)
        log("stage \(sim.stage.id)")
    }

    private func log(_ s: String) {
        guard logEvents else { return }
        print(String(format: "%.2f %@", CACurrentMediaTime(), s)); fflush(stdout)
    }

    func pause() {
        guard model.screen == .playing, sim.outcome == .running else { return }
        model.screen = .paused
        audio.music(0.25, 0, 0)
    }
    func resume() { click(); model.screen = .playing; lastT = CACurrentMediaTime() }
    func quit() { click(); UIApplication.shared.isIdleTimerDisabled = false; toMenu() }

    private func showBanner(_ t: String, _ s: String, danger: Bool, time: Float = 2.2) {
        bannerID += 1
        model.banner = Banner(title: t, sub: s, danger: danger, id: bannerID)
        bannerT = time
    }
    private func showHint(_ key: String, _ s: String, _ time: Float = 3.2) {
        guard !shownHints.contains(key), autoplay == nil || key == "start" else { return }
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
            if let c = ch, model.choice == nil { log("choice \(c.title)") }
            model.choice = ch
        }
        hudT -= real
        if hudT <= 0 {
            hudT = 0.15
            if abs(model.progress - sim.progress) > 0.004 { model.progress = sim.progress }
            let s = sim.streak >= 100 ? sim.streak / 10 * 10 : 0
            if s != model.streak { model.streak = s }
            if Int(sim.armor) != model.armor { model.armor = Int(sim.armor) }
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

    private func contextualHints() {
        if sim.barrels.contains(where: { $0.group != 0 && $0.z - sim.squadZ < 34 }) { showHint("linked", "Linked barrels: break one and the other is lost") }
        if sim.barrels.contains(where: { $0.style == .cage && $0.z - sim.squadZ < 34 }) { showHint("cage", "Break the cage to free a support unit") }
        if sim.inBossFight, let b = sim.boss, content.bosses[b.def].weakRadius != nil, model.hint == nil, shownHints.contains("arm") {
            showHint("weak", "Aim at the glowing weak point for extra damage")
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
            if stepT <= 0 { stepT = 0.98; audio.play("step", vol: 0.35, jitter: 0.1) }
        }
    }

    private func finish() {
        let won = sim.outcome == .won
        let run = sim.isRun
        let i = run ? (model.runStart ?? sim.stageIndex) : sim.stageIndex
        let plan = run ? model.activePlan : nil
        let day = plan?.day ?? 0
        let prev = day > 0 ? model.dailyBest(day) : model.best[i]
        let score = run ? sim.carriedScore + sim.score : sim.score
        let grade = run ? sim.runGrade : sim.grade
        var nb = won && autoplay == nil && day == 0 ? model.record(i, score: score, grade: grade) : false
        var opened: Int?
        if let p = plan, autoplay == nil || testPlan != nil {
            if day > 0 { nb = won && score > prev }
            opened = model.finishRun(p, won: won, score: score)
            replan()
        }
        let next = !run && model.operations.contains(i + 1)
        clearHUD()
        model.result = RunResult(won: won, stage: sim.stageIndex, grade: grade, score: score, best: max(prev, won ? score : 0),
                                 newBest: nb && prev > 0, survivors: sim.count, stats: run ? sim.totalStats : sim.stats, progress: sim.progress,
                                 hasNext: next, title: run ? (content.run?.name ?? sim.stage.name) : sim.stage.name, isRun: run,
                                 retry: run ? runRoot : i, items: BuildItem.all(sim), path: run ? sim.path.map { content.stages[$0].name } : [], plan: plan, opened: opened)
        model.screen = .results
        audio.music(0.4, 0.15, 0)
    }

    private func feedback(_ events: [SimEvent]) {
        let crowd = sat(Float(sim.count) / 120)
        for e in events {
            switch e {
            case let .shot(x, _, w):
                let pan = x / 8
                switch content.weapons[w].id {
                case "minigun": audio.play("mini", vol: 0.16 - crowd * 0.05, jitter: 0.08, pan: pan, gap: 0.055, group: "shot")
                case "rocket": audio.play("rocket", vol: 0.3 - crowd * 0.12, jitter: 0.12, pan: pan, gap: 0.12, group: "shot")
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
                let tires = sim.barrels.first { $0.id == id }?.style == .tires
                audio.play(tires ? "thud" : "clang", vol: tires ? 0.25 : 0.3, jitter: 0.15, pan: x / 8, gap: 0.09, group: "barrel")
            case let .barrelBroken(b):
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
                audio.play("roar", vol: 0.8); haptics.slam()
                if let b = sim.boss {
                    let name = content.bosses[b.def].name
                    model.bossName = name
                    showBanner(name.uppercased(), "DODGE THE RED LANES", danger: true, time: 2.4)
                }
            case let .bossWindup(kind):
                if kind == .slam || kind == .sweep {
                    audio.play("warn", vol: 0.3); haptics.warning()
                    let arm = sim.boss.flatMap { content.bosses[$0.def].armName }?.lowercased() ?? "arm"
                    showHint("arm", "Shoot the \(arm == "arm" ? "crane arm" : arm) to stop the slams", 3.5)
                } else { audio.play("roar", vol: 0.35, pitch: 1.2) }
            case .bossSlam:
                audio.play("slam", vol: 0.8, gap: 0.1); haptics.slam()
            case .bossPhase:
                audio.play("roar", vol: 0.6, pitch: 1.1); haptics.slam()
            case .armBroken:
                audio.play("bigboom", vol: 0.7); audio.play("roar", vol: 0.6, pitch: 1.3, delay: 0.3); haptics.success()
            case .bossDied:
                if sim.exiting {
                    model.bossName = nil
                    showBanner("STAGE CLEAR", "CLAIM YOUR SPOILS", danger: false, time: 2.2)
                    audio.play("clear", vol: 0.7, delay: 0.8)
                    log("clear")
                }
                audio.play("bigboom", vol: 0.9); audio.play("roar", vol: 0.6, pitch: 0.8, delay: 0.2); haptics.slam()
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
                audio.play(kind == .shatter ? "shatter" : "detonate", vol: 0.4, jitter: 0.12, pan: x / 8, gap: 0.18)
            case let .arc(x, _, _, _):
                audio.play("zap", vol: 0.16, jitter: 0.2, pan: x / 8, gap: 0.15)
            case let .supportShot(def, x, _):
                if content.supportDefs[def].heavy == true { audio.play("cannon", vol: 0.45, jitter: 0.08, pan: x / 8); haptics.tap(0.5) }
                else { audio.play("zap", vol: 0.22, pitch: 0.8, jitter: 0.1, pan: x / 8, gap: 0.1, group: "hero") }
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
                audio.play("clear", vol: 0.7); haptics.success()
                showBanner(content.stages[s].name.uppercased(), "MOVING OUT", danger: false, time: 1.5)
                log("route \(content.stages[s].id)")
            case .won:
                if sim.continuesRun { break }
                audio.music(0, 0, 0); audio.play("win", vol: 0.7, delay: 0.6); haptics.success()
                showBanner("VICTORY", "\(sim.count) SOLDIERS SURVIVED", danger: false, time: 3)
            case .lost:
                audio.music(0, 0, 0); audio.play("lose", vol: 0.7); haptics.failure()
                showBanner("OVERRUN", "", danger: true, time: 2)
            }
        }
    }
}
