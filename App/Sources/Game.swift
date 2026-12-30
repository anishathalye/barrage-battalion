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
    @Published var best: [Int] = []
    @Published var grades: [String] = []
    @Published var sfx = true { didSet { save() } }
    @Published var music = true { didSet { save() } }
    @Published var haptics = true { didSet { save() } }
    var stages: [StageDef] = []
    weak var game: Game?
    private let d = UserDefaults.standard

    func load(_ c: Content) {
        stages = c.stages
        best = stages.map { d.integer(forKey: "best." + $0.id) }
        grades = stages.map { d.string(forKey: "grade." + $0.id) ?? "" }
        sfx = d.object(forKey: "sfx") as? Bool ?? true
        music = d.object(forKey: "music") as? Bool ?? true
        haptics = d.object(forKey: "haptics") as? Bool ?? true
        selected = min(stages.count - 1, unlocked)
    }
    var unlocked: Int {
        var i = 0
        while i < best.count - 1 && best[i] > 0 { i += 1 }
        return i
    }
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
    private func parseArgs() {
        let a = UserDefaults.standard
        logFPS = CommandLine.arguments.contains("-fps")
        if CommandLine.arguments.contains("-unlock") { for i in model.best.indices where model.best[i] == 0 { model.best[i] = 1 } }
        if a.float(forKey: "speed") > 0 { speedup = a.float(forKey: "speed") }
        let st = a.integer(forKey: "stage")
        guard st > 0 else { return }
        autoplay = a.string(forKey: "bot").flatMap { BotSkill(rawValue: $0) }
        start(min(st, content.stages.count) - 1)
        let skip = a.float(forKey: "skip")
        if skip > 0 {
            let b = Bot(skill: .expert, seed: 1)
            sim.recordEvents = false
            while sim.time < skip && sim.outcome == .running { b.update(sim); sim.step() }
            sim.recordEvents = true
            scene.reset(sim)
            scene.zoom = scene.targetZoom
            let (p, t) = scene.camTarget(); scene.camPos = p; scene.camAt = t
            if sim.inBossFight, let bs = sim.boss { model.bossName = content.bosses[bs.def].name }
            model.banner = nil
        }
    }

    func applySettings() {
        audio.sfxOn = model.sfx; audio.musicOn = model.music; haptics.on = model.haptics
    }

    // MARK: Flow

    func toMenu() {
        autoplay = nil
        model.screen = .menu
        model.result = nil; model.banner = nil; model.hint = nil; model.bossName = nil
        startAttract()
    }

    private func startAttract() {
        seed += 1
        sim = Simulation(content: content, stage: model.selected, seed: seed)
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
        guard i != model.selected else { return }
        click()
        model.selected = i
        startAttract()
    }

    func click() { audio.play("click", vol: 0.5); haptics.tap(0.5) }

    func start(_ i: Int) {
        model.selected = i
        seed += 1
        sim = Simulation(content: content, stage: i, seed: autoplay == nil ? seed : 1)
        bot = autoplay.map { Bot(skill: $0, seed: 1) }
        scene.menuMode = false
        scene.reset(sim)
        acc = 0; endT = 0
        shownHints.removeAll()
        model.result = nil; model.bossName = nil; model.streak = 0; model.progress = 0; model.hint = nil
        model.screen = .playing
        audio.play("start", vol: 0.6)
        haptics.hit()
        showBanner(sim.stage.name.uppercased(), "STAGE \(i + 1) · HARBOR SPAN", danger: false, time: 2.2)
        if let h = sim.stage.hint { showHint("start", h, 4.5) }
        UIApplication.shared.isIdleTimerDisabled = true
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
        let lim = sim.steerLimit
        var t = dragStart + dx * 15
        // Re-anchor at the edges so reversing direction responds immediately.
        if t > lim { dragStart -= t - lim; t = lim }
        if t < -lim { dragStart += -lim - t; t = -lim }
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
        scene.hideText = model.screen == .results || model.screen == .paused
        scene.fx.bannerY = model.hint == nil ? -0.84 : -0.7
        scene.render(aspect: Float(sz.width / max(1, sz.height)))
        renderer.draw(in: view)
    }

    private func update(_ real: Float) {
        let playing = model.screen == .playing
        let scale: Float = (scene.slowmo > 0 ? 0.3 : 1) * (playing ? speedup : 1)
        let dt = real * scale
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
        hudT -= real
        if hudT <= 0 {
            hudT = 0.15
            if abs(model.progress - sim.progress) > 0.004 { model.progress = sim.progress }
            let s = sim.streak >= 100 ? sim.streak / 10 * 10 : 0
            if s != model.streak { model.streak = s }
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
            if endT > (sim.outcome == .won ? 2.8 : 1.8) { finish() }
        }
    }

    private func contextualHints() {
        if sim.barrels.contains(where: { $0.group != 0 && $0.z - sim.squadZ < 34 }) { showHint("linked", "Linked barrels: break one and the other is lost") }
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
                audio.play(audio.pick("groan", 2), vol: 0.12, jitter: 0.2, pan: e.x / 6)
            }
        }
        if let b = sim.boss, b.mode == .idle || b.mode == .recover {
            stepT -= dt
            if stepT <= 0 { stepT = 0.98; audio.play("step", vol: 0.35, jitter: 0.1) }
        }
    }

    private func finish() {
        let won = sim.outcome == .won
        let i = sim.stageIndex
        let prev = model.best[i]
        let nb = won && autoplay == nil ? model.record(i, score: sim.score, grade: sim.grade) : false
        model.result = RunResult(won: won, stage: i, grade: sim.grade, score: sim.score, best: max(prev, won ? sim.score : 0),
                                 newBest: nb && prev > 0, survivors: sim.count, stats: sim.stats, progress: sim.progress,
                                 hasNext: i + 1 < content.stages.count)
        model.banner = nil; model.hint = nil; model.streak = 0; model.bossName = nil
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
                case "minigun": audio.play(audio.pick("mini", 2), vol: 0.16 - crowd * 0.05, jitter: 0.08, pan: pan, gap: 0.055, group: "shot")
                case "rocket": audio.play("rocket", vol: 0.3 - crowd * 0.12, jitter: 0.12, pan: pan, gap: 0.12, group: "shot")
                default: audio.play(audio.pick("rifle", 3), vol: 0.22 - crowd * 0.08, jitter: 0.08, pan: pan, gap: 0.075, group: "shot")
                }
            case let .hitEnemy(x, _):
                audio.play(audio.pick("hit", 2), vol: 0.18, jitter: 0.2, pan: x / 8, gap: 0.08, group: "hit")
            case let .enemyDied(_, x, _, _, _):
                audio.play(audio.pick("kill", 3), vol: 0.3, jitter: 0.2, pan: x / 8, gap: 0.07, group: "kill")
            case let .explosion(x, _, _, big):
                if big { audio.play("bigboom", vol: 0.6, jitter: 0.1, pan: x / 8, gap: 0.15); haptics.slam() }
                else { audio.play(audio.pick("boom", 2), vol: 0.22, jitter: 0.15, pan: x / 8, gap: 0.14, group: "boom") }
            case let .hitBarrel(id, x, _):
                let tires = sim.barrels.first { $0.id == id }?.style == .tires
                audio.play(tires ? "thud" : audio.pick("clang", 2), vol: tires ? 0.25 : 0.3, jitter: 0.15, pan: x / 8, gap: 0.09, group: "barrel")
            case let .barrelBroken(b):
                audio.play(b.style == .tires ? "tires" : "drum", vol: 0.5, pan: b.x / 8)
                if b.style != .bomb { audio.play("powerup", vol: 0.6, delay: 0.1); haptics.success() }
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
            case let .gateTaken(_, delta):
                if delta >= 0 { audio.play("gate", vol: 0.6); haptics.hit(1) } else { audio.play("badgate", vol: 0.6); haptics.failure() }
            case let .soldierLost(x, _, cause):
                if cause != .gate { audio.play("hurt", vol: 0.35, jitter: 0.15, pan: x / 8, gap: 0.12); haptics.hit(0.6) }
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
                    showHint("arm", "Shoot the crane arm to stop the slams", 3.5)
                } else { audio.play("roar", vol: 0.35, pitch: 1.2) }
            case .bossSlam:
                audio.play("slam", vol: 0.8, gap: 0.1); haptics.slam()
            case .bossPhase:
                audio.play("roar", vol: 0.6, pitch: 1.1); haptics.slam()
            case .armBroken:
                audio.play("bigboom", vol: 0.7); audio.play("roar", vol: 0.6, pitch: 1.3, delay: 0.3); haptics.success()
            case .bossDied:
                audio.play("bigboom", vol: 0.9); audio.play("roar", vol: 0.6, pitch: 0.8, delay: 0.2); haptics.slam()
            case .closeDodge:
                audio.play("dodge", vol: 0.6); haptics.hit()
            case .won:
                audio.music(0, 0, 0); audio.play("win", vol: 0.7, delay: 0.6); haptics.success()
                showBanner("VICTORY", "\(sim.count) SOLDIERS SURVIVED", danger: false, time: 3)
            case .lost:
                audio.music(0, 0, 0); audio.play("lose", vol: 0.7); haptics.failure()
                showBanner("OVERRUN", "", danger: true, time: 2)
            }
        }
    }
}
