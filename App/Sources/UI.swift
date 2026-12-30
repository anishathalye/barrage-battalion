import SwiftUI

extension Color {
    init(hex: UInt32) { self.init(red: Double((hex >> 16) & 255) / 255, green: Double((hex >> 8) & 255) / 255, blue: Double(hex & 255) / 255) }
    static let cobalt = Color(hex: 0x2F7BFF), sky = Color(hex: 0x35B6FF), danger = Color(hex: 0xFF3B30)
    static let amber = Color(hex: 0xFFB020), lime = Color(hex: 0x7CFF4F), gold = Color(hex: 0xFFC83A), ink = Color(hex: 0x0E1626)
}

func heavy(_ s: CGFloat) -> Font { .system(size: s, weight: .black, design: .rounded) }

struct Slant: Shape {
    var k: CGFloat = 10
    func path(in r: CGRect) -> Path {
        var p = Path()
        p.move(to: CGPoint(x: r.minX + k, y: r.minY)); p.addLine(to: CGPoint(x: r.maxX, y: r.minY))
        p.addLine(to: CGPoint(x: r.maxX, y: r.maxY - k)); p.addLine(to: CGPoint(x: r.maxX - k, y: r.maxY))
        p.addLine(to: CGPoint(x: r.minX, y: r.maxY)); p.addLine(to: CGPoint(x: r.minX, y: r.minY + k))
        p.closeSubpath(); return p
    }
}

struct ChunkyButton: ButtonStyle {
    var color: Color = .amber
    var text: Color = .ink
    var size: CGFloat = 24
    func makeBody(configuration c: Configuration) -> some View {
        let down = c.isPressed
        c.label
            .font(heavy(size)).italic().foregroundStyle(text)
            .frame(maxWidth: .infinity).padding(.vertical, size * 0.6)
            .background(Slant(k: 12).fill(LinearGradient(colors: [color.opacity(0.85), color], startPoint: .top, endPoint: .bottom)))
            .overlay(Slant(k: 12).stroke(.white.opacity(0.35), lineWidth: 1.5))
            .offset(y: down ? 4 : 0)
            .background(Slant(k: 12).fill(color).brightness(-0.3).offset(y: 5))
            .shadow(color: .black.opacity(0.35), radius: 8, y: 6)
            .animation(.spring(duration: 0.15), value: down)
    }
}

struct Outlined: View {
    var s: String; var size: CGFloat; var color: Color = .white
    var body: some View {
        Text(s).font(heavy(size)).italic().foregroundStyle(color)
            .shadow(color: .ink, radius: 0, x: 0, y: size * 0.07)
            .shadow(color: .black.opacity(0.6), radius: 3, y: 1)
    }
}

struct Overlay: View {
    @ObservedObject var m: GameModel
    var body: some View {
        ZStack {
            switch m.screen {
            case .menu: MenuView(m: m).transition(.opacity)
            case .playing: HUDView(m: m).transition(.opacity)
            case .paused: PauseView(m: m).transition(.opacity)
            case .results: if let r = m.result { ResultsView(m: m, r: r).transition(.move(edge: .bottom).combined(with: .opacity)) }
            }
            if m.showSettings { SettingsView(m: m).transition(.opacity) }
        }
        .animation(.easeOut(duration: 0.25), value: m.screen)
        .animation(.easeOut(duration: 0.2), value: m.showSettings)
    }
}

struct IconButton: View {
    var icon: String; var label: String; var action: () -> Void
    var body: some View {
        Button(action: action) {
            Image(systemName: icon).font(.system(size: 17, weight: .heavy)).foregroundStyle(.white)
                .frame(width: 42, height: 42).background(Circle().fill(Color.ink.opacity(0.55)))
                .overlay(Circle().stroke(.white.opacity(0.2)))
        }.accessibilityLabel(label)
    }
}

func gradeColor(_ g: String) -> Color {
    switch g { case "S": return .gold; case "A": return .lime; case "B": return .sky; case "C": return .amber; default: return .danger }
}

struct MenuView: View {
    @ObservedObject var m: GameModel
    @State private var pulse = false
    var body: some View {
        ZStack {
            LinearGradient(stops: [.init(color: .ink.opacity(0.75), location: 0), .init(color: .clear, location: 0.32),
                                   .init(color: .clear, location: 0.5), .init(color: .ink.opacity(0.92), location: 0.85)],
                           startPoint: .top, endPoint: .bottom).ignoresSafeArea()
            VStack(spacing: 0) {
                HStack {
                    Spacer()
                    IconButton(icon: "gearshape.fill", label: "Settings") { m.game?.click(); m.showSettings = true }
                }.padding(.horizontal, 20)
                VStack(spacing: -14) {
                    Text("BARRAGE").font(heavy(compact ? 48 : 62)).italic().foregroundStyle(.white)
                    Text("BATTALION").font(heavy(compact ? 39 : 50)).italic()
                        .foregroundStyle(LinearGradient(colors: [.gold, .amber, Color(hex: 0xF07A10)], startPoint: .top, endPoint: .bottom))
                }
                .lineLimit(1).minimumScaleFactor(0.6)
                .shadow(color: Color(hex: 0x12306E), radius: 0, x: 0, y: 5)
                .shadow(color: .black.opacity(0.5), radius: 10, y: 8)
                .rotationEffect(.degrees(-4))
                .padding(.horizontal, 24)
                .accessibilityElement(children: .combine)
                Spacer()
                VStack(spacing: 12) {
                    if let run = m.run, let rs = m.runStart { runCard(run, rs) }
                    if compact { RunSetupView(m: m).transition(.opacity) }
                    HStack(spacing: 8) {
                        Rectangle().fill(.white.opacity(0.3)).frame(height: 1)
                        Text("HARBOR SPAN").font(heavy(13)).tracking(3).foregroundStyle(.white.opacity(0.8)).fixedSize()
                        Rectangle().fill(.white.opacity(0.3)).frame(height: 1)
                    }
                    HStack(spacing: 10) {
                        ForEach(Array(m.operations.enumerated()), id: \.element) { k, i in stageCard(i, k) }
                    }
                    if !compact {
                        Text(m.runSelected ? "THREE STAGES · ONE BUILD" : m.stages[m.selected].subtitle.uppercased()).font(heavy(12)).tracking(1.5).foregroundStyle(.white.opacity(0.6))
                    }
                    Button("DEPLOY") { m.game?.deploy() }
                        .buttonStyle(ChunkyButton(size: 30))
                        .scaleEffect(pulse ? 1.03 : 1)
                        .padding(.horizontal, 20)
                }
                .padding(.horizontal, 20).padding(.bottom, 24)
            }
        }
        .onAppear { withAnimation(.easeInOut(duration: 0.9).repeatForever()) { pulse = true } }
    }

    var compact: Bool { m.runSelected && m.ladderOpen }

    func runCard(_ run: RunDef, _ i: Int) -> some View {
        let sel = m.runSelected
        return Button { m.game?.selectRun() } label: {
            HStack(spacing: 12) {
                ZStack {
                    if !m.grades[i].isEmpty { Text(m.grades[i]).font(heavy(32)).italic().foregroundStyle(gradeColor(m.grades[i])) }
                    else { Image(systemName: "point.topleft.down.to.point.bottomright.curvepath.fill").font(.system(size: 26, weight: .bold)).foregroundStyle(Color.gold) }
                }.frame(width: 40)
                VStack(alignment: .leading, spacing: 3) {
                    Text(run.name.uppercased()).font(heavy(18)).italic().foregroundStyle(.white)
                    Text(m.threatCleared > 0 ? "Highest threat cleared: \(m.threatCleared) of \(m.maxThreat)" : "Build a squad over three stages").font(.system(size: 12, weight: .semibold, design: .rounded)).foregroundStyle(.white.opacity(0.7))
                }
                Spacer(minLength: 0)
                Text(m.best[i] > 1 ? "\(m.best[i])" : "NEW").font(heavy(12)).foregroundStyle(m.best[i] > 1 ? .white.opacity(0.7) : Color.lime)
            }
            .padding(.vertical, 12).padding(.horizontal, 14).frame(maxWidth: .infinity)
            .background(Slant().fill(sel ? Color.amber.opacity(0.35) : Color.ink.opacity(0.6)).background(Slant().fill(Color.ink.opacity(0.5))))
            .overlay(Slant().stroke(sel ? Color.gold : .white.opacity(0.15), lineWidth: sel ? 2.5 : 1))
        }
        .buttonStyle(.plain)
        .accessibilityLabel("Run, \(run.name)")
    }

    func stageCard(_ i: Int, _ k: Int) -> some View {
        let locked = k > m.unlocked, sel = i == m.selected && !m.runSelected
        return Button { if !locked { m.game?.select(i) } } label: {
            VStack(spacing: 6) {
                ZStack {
                    if locked { Image(systemName: "lock.fill").font(.system(size: 22, weight: .bold)).foregroundStyle(.white.opacity(0.4)) }
                    else if !m.grades[i].isEmpty { Text(m.grades[i]).font(heavy(30)).italic().foregroundStyle(gradeColor(m.grades[i])) }
                    else { Text("\(k + 1)").font(heavy(30)).italic().foregroundStyle(.white) }
                }.frame(height: 36)
                Text(m.stages[i].name.uppercased()).font(heavy(12)).foregroundStyle(.white.opacity(locked ? 0.4 : 1))
                    .lineLimit(1).minimumScaleFactor(0.7)
                Text(m.best[i] > 1 ? "\(m.best[i])" : (locked ? "LOCKED" : "NEW")).font(.system(size: 11, weight: .bold, design: .rounded))
                    .foregroundStyle(.white.opacity(0.5))
            }
            .padding(.vertical, 9).padding(.horizontal, 6).frame(maxWidth: .infinity)
            .background(Slant().fill(sel ? Color.cobalt.opacity(0.55) : Color.ink.opacity(0.6)))
            .overlay(Slant().stroke(sel ? Color.sky : .white.opacity(0.15), lineWidth: sel ? 2.5 : 1))
        }
        .buttonStyle(.plain)
        .accessibilityLabel("Stage \(k + 1), \(m.stages[i].name)\(locked ? ", locked" : "")")
    }
}

struct HUDView: View {
    @ObservedObject var m: GameModel
    var body: some View {
        VStack(spacing: 10) {
            HStack(spacing: 12) {
                IconButton(icon: "pause.fill", label: "Pause") { m.game?.click(); m.game?.pause() }
                Group {
                    if let b = m.bossName {
                        Text(b.uppercased()).font(heavy(15)).italic().tracking(2).foregroundStyle(Color.danger)
                            .padding(.horizontal, 14).padding(.vertical, 6)
                            .background(Slant(k: 6).fill(Color.ink.opacity(0.6)))
                            .frame(maxWidth: .infinity)
                    } else {
                        HStack(spacing: 6) {
                            if let s = m.runStep { Outlined(s: s, size: 12, color: .gold).fixedSize() }
                            GeometryReader { g in
                                ZStack(alignment: .leading) {
                                    Capsule().fill(Color.ink.opacity(0.5))
                                    Capsule().fill(LinearGradient(colors: [.cobalt, .sky], startPoint: .leading, endPoint: .trailing))
                                        .frame(width: max(8, g.size.width * CGFloat(m.progress)))
                                        .animation(.linear(duration: 0.15), value: m.progress)
                                }
                            }.frame(height: 8)
                            Image(systemName: "exclamationmark.shield.fill").font(.system(size: 20, weight: .bold)).foregroundStyle(Color.danger)
                                .shadow(color: .black.opacity(0.6), radius: 2)
                        }
                    }
                }.allowsHitTesting(false)
                Color.clear.frame(width: 30, height: 1)
            }.padding(.horizontal, 16).padding(.top, 4)

            Group {
                if !m.build.isEmpty || m.armor > 0 {
                    BuildStrip(items: m.build, armor: m.armor).padding(.horizontal, 16)
                }
                HStack {
                    Spacer()
                    if m.streak > 0 {
                        VStack(alignment: .trailing, spacing: -4) {
                            Outlined(s: "\(m.streak)", size: 30, color: .amber)
                            Outlined(s: "STREAK", size: 12)
                        }
                        .transition(.scale.combined(with: .opacity))
                    }
                }.frame(height: 54).padding(.trailing, 20)
                .animation(.spring(duration: 0.2), value: m.streak > 0)
                Spacer()
                if let c = m.choice {
                    ChoiceView(row: c).transition(.move(edge: .bottom).combined(with: .opacity))
                } else if let h = m.hint {
                    Text(h).font(.system(size: 15, weight: .bold, design: .rounded)).foregroundStyle(.white).multilineTextAlignment(.center)
                        .padding(.horizontal, 16).padding(.vertical, 10)
                        .background(Capsule().fill(Color.ink.opacity(0.65)))
                        .padding(.horizontal, 24).padding(.bottom, 6)
                        .transition(.opacity.combined(with: .move(edge: .bottom)))
                        .id(h)
                }
            }.allowsHitTesting(false)
        }
        .animation(.easeOut(duration: 0.25), value: m.hint)
        .animation(.easeOut(duration: 0.25), value: m.choice == nil)
        .overlay(alignment: .top) {
            if let b = m.banner { BannerView(b: b).id(b.id).padding(.top, 230).allowsHitTesting(false) }
            else if let t = m.toast { ToastView(t: t).id(t.id).padding(.top, 150).allowsHitTesting(false) }
        }
        .animation(.easeOut(duration: 0.3), value: m.banner)
        .animation(.easeOut(duration: 0.3), value: m.toast)
        .overlay { if let c = m.carry { CarryView(c: c).transition(.opacity).allowsHitTesting(false) } }
        .animation(.easeInOut(duration: 0.35), value: m.carry)
    }
}

struct BannerView: View {
    let b: Banner
    @State private var on = false
    var body: some View {
        VStack(spacing: 2) {
            Outlined(s: b.title, size: 46, color: b.danger ? .danger : .white).lineLimit(1).minimumScaleFactor(0.5)
            if !b.sub.isEmpty { Outlined(s: b.sub, size: 15, color: b.danger ? .white : .gold) }
        }
        .padding(.vertical, 14).padding(.horizontal, 20).frame(maxWidth: .infinity)
        .background(LinearGradient(colors: [.clear, (b.danger ? Color(hex: 0x400808) : .ink).opacity(0.7), .clear], startPoint: .leading, endPoint: .trailing))
        .scaleEffect(on ? 1 : 1.6).opacity(on ? 1 : 0)
        .onAppear { withAnimation(.spring(duration: 0.35, bounce: 0.4)) { on = true } }
        .transition(.opacity)
    }
}

struct Panel<C: View>: View {
    @ViewBuilder var c: C
    var body: some View {
        ZStack {
            Color.ink.opacity(0.7).ignoresSafeArea()
            VStack(spacing: 16) { c }
                .padding(24).frame(maxWidth: 360)
                .background(Slant(k: 18).fill(LinearGradient(colors: [Color(hex: 0x1C2A44), .ink], startPoint: .top, endPoint: .bottom)))
                .overlay(Slant(k: 18).stroke(.white.opacity(0.15), lineWidth: 1.5))
                .padding(20)
        }
    }
}

struct Toggles: View {
    @ObservedObject var m: GameModel
    var body: some View {
        VStack(spacing: 12) {
            row("speaker.wave.2.fill", "Sound", $m.sfx)
            row("music.note", "Music", $m.music)
            row("iphone.radiowaves.left.and.right", "Haptics", $m.haptics)
        }.padding(.vertical, 6)
    }
    func row(_ i: String, _ t: String, _ b: Binding<Bool>) -> some View {
        Toggle(isOn: b) {
            Label(t, systemImage: i).font(.system(size: 17, weight: .bold, design: .rounded)).foregroundStyle(.white)
        }.tint(.cobalt)
    }
}

struct SettingsView: View {
    @ObservedObject var m: GameModel
    var body: some View {
        Panel {
            Outlined(s: "SETTINGS", size: 30)
            Toggles(m: m)
            Button("DONE") { m.game?.click(); m.showSettings = false }.buttonStyle(ChunkyButton(size: 20))
        }
    }
}

struct PauseView: View {
    @ObservedObject var m: GameModel
    var body: some View {
        Panel {
            Outlined(s: "PAUSED", size: 38)
            if let p = m.activePlan, p.threat > 0 {
                Text((p.day > 0 ? "DAILY RUN · " : "") + "THREAT \(p.threat)").font(heavy(14)).tracking(2).foregroundStyle(levelHex(p.threat))
            }
            if !m.build.isEmpty || !m.activeMods.isEmpty {
                ScrollView {
                    VStack(alignment: .leading, spacing: 14) {
                        if !m.build.isEmpty { BuildList(items: m.build) }
                        if !m.activeMods.isEmpty { RunModList(mods: m.activeMods, hasTwist: (m.activePlan?.twist ?? 0) > 0) }
                    }
                }.frame(maxHeight: min(250, CGFloat(m.build.count) * 46 + CGFloat(m.activeMods.count) * 38))
            }
            Toggles(m: m)
            Button("RESUME") { m.game?.resume() }.buttonStyle(ChunkyButton())
            HStack(spacing: 12) {
                Button("RESTART") { m.game?.restart() }.buttonStyle(ChunkyButton(color: .cobalt, text: .white, size: 17))
                Button("QUIT") { m.game?.quit() }.buttonStyle(ChunkyButton(color: Color(hex: 0x46536B), text: .white, size: 17))
            }
        }
    }
}

struct ResultsView: View {
    @ObservedObject var m: GameModel
    let r: RunResult
    @State private var shown = false
    var body: some View {
        Panel {
            VStack(spacing: 0) {
                Outlined(s: r.won ? "VICTORY" : "DEFEAT", size: 40, color: r.won ? .gold : .danger)
                Text(heading.uppercased()).font(heavy(13)).tracking(2).foregroundStyle(.white.opacity(0.6)).lineLimit(1).minimumScaleFactor(0.7)
                if r.isRun {
                    Text(r.path.joined(separator: "  ›  ")).font(.system(size: 12, weight: .semibold, design: .rounded))
                        .foregroundStyle(.white.opacity(0.5)).multilineTextAlignment(.center).padding(.top, 4)
                }
            }
            if r.won {
                HStack(spacing: 20) {
                    Text(r.grade).font(heavy(64)).italic().foregroundStyle(gradeColor(r.grade))
                        .frame(width: 96, height: 96)
                        .background(Slant(k: 16).fill(gradeColor(r.grade).opacity(0.15)))
                        .overlay(Slant(k: 16).stroke(gradeColor(r.grade), lineWidth: 3))
                        .scaleEffect(shown ? 1 : 2.5).opacity(shown ? 1 : 0).rotationEffect(.degrees(-6))
                    VStack(alignment: .leading, spacing: 2) {
                        Text("SCORE").font(heavy(12)).foregroundStyle(.white.opacity(0.6))
                        Text("\(r.score)").font(heavy(34)).foregroundStyle(.white).monospacedDigit()
                        Text(r.newBest ? "NEW BEST!" : "BEST \(r.best)").font(heavy(13)).foregroundStyle(r.newBest ? Color.lime : .white.opacity(0.6))
                    }
                }
            } else {
                Text(advice).font(.system(size: 15, weight: .semibold, design: .rounded)).foregroundStyle(.white.opacity(0.85))
                    .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
            }
            if let t = r.opened, let levels = m.run?.threats, levels.indices.contains(t - 1) {
                VStack(spacing: 2) {
                    Label("THREAT \(t) UNLOCKED: \(levels[t - 1].name.uppercased())", systemImage: "flame.fill").font(heavy(12)).foregroundStyle(levelHex(t))
                        .lineLimit(1).minimumScaleFactor(0.7)
                    Text(levels[t - 1].desc).font(.system(size: 12, weight: .semibold, design: .rounded)).foregroundStyle(.white.opacity(0.8))
                        .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
                }
            }
            SquadChart(values: r.stats.timeline, color: r.won ? .sky : .danger).frame(height: r.opened == nil ? 64 : 48)
            HStack {
                stat("\(r.survivors)", "SAVED"); stat("\(r.stats.peak)", "PEAK")
                stat("\(r.stats.kills)", "KILLS")
                if r.isRun { stat("\(r.stats.reactions)", "COMBOS") } else { stat("\(r.stats.barrels)", "BARRELS") }
            }
            if !r.items.isEmpty {
                LazyVGrid(columns: Array(repeating: GridItem(.fixed(28), spacing: 4), count: min(9, r.items.count)), spacing: 4) {
                    ForEach(r.items) { BuildChip(item: $0) }
                }
            }
            if r.won && r.hasNext {
                Button("NEXT STAGE") { m.game?.start(r.stage + 1) }.buttonStyle(ChunkyButton())
            } else if let t = r.opened {
                Button("PLAY THREAT \(t)") { m.game?.replay(nil) }.buttonStyle(ChunkyButton())
            } else if r.plan != nil {
                Button(r.won ? "PLAY AGAIN" : "RETRY") { m.game?.replay(r.plan) }.buttonStyle(ChunkyButton())
            } else {
                Button(r.won ? "PLAY AGAIN" : "RETRY") { m.game?.start(r.retry) }.buttonStyle(ChunkyButton())
            }
            HStack(spacing: 12) {
                if r.won && r.hasNext { Button("REPLAY") { m.game?.start(r.stage) }.buttonStyle(ChunkyButton(color: .cobalt, text: .white, size: 17)) }
                if r.opened != nil { Button("REPLAY") { m.game?.replay(r.plan) }.buttonStyle(ChunkyButton(color: .cobalt, text: .white, size: 17)) }
                Button("MENU") { m.game?.quit() }.buttonStyle(ChunkyButton(color: Color(hex: 0x46536B), text: .white, size: 17))
            }
        }
        .onAppear { withAnimation(.spring(duration: 0.45, bounce: 0.5).delay(0.25)) { shown = true } }
    }
    var heading: String {
        guard let p = r.plan else { return r.title }
        if p.day > 0 { return "Daily run · Threat \(p.threat)" }
        return p.threat > 0 ? "\(r.title) · Threat \(p.threat)" : r.title
    }
    var advice: String {
        let s = r.stats
        let worst = max(s.lostToHorde, s.lostToBarrels, s.lostToGates, s.lostToBoss, s.lostToStrikes, s.sacrificed)
        if worst == s.lostToStrikes && worst > 0 { return "Mortar fire cost you the most. Leave the red lanes before the shells land." }
        if worst == s.sacrificed && worst > 0 { return "Sacrifice gates took too many soldiers. Trade only when your squad can spare them." }
        if worst == s.lostToBoss && worst > 0 { return "The boss crushed most of your squad. Leave the red lanes early and aim for its glowing weak point." }
        if worst == s.lostToBarrels && worst > 0 { return "Unbroken barrels cost you the most. Commit to one target, or steer around it." }
        if worst == s.lostToGates && worst > 0 { return "Red gates drained your squad. Shoot them up to blue first, or take the safe gate." }
        if r.isRun { return "The horde overran you at \(m.stages[r.stage].name). Look for perks and attachments that combo." }
        return "The horde overran you \(Int(r.progress * 100))% of the way in. Grab more troops and upgrades early."
    }
    func stat(_ v: String, _ l: String) -> some View {
        VStack(spacing: 2) {
            Text(v).font(heavy(20)).foregroundStyle(.white).monospacedDigit()
            Text(l).font(heavy(10)).foregroundStyle(.white.opacity(0.55))
        }.frame(maxWidth: .infinity)
    }
}

struct SquadChart: View {
    let values: [Int]; let color: Color
    var body: some View {
        GeometryReader { g in
            let mx = CGFloat(max(1, values.max() ?? 1))
            let pts = values.enumerated().map { i, v in
                CGPoint(x: g.size.width * CGFloat(i) / CGFloat(max(1, values.count - 1)), y: g.size.height * (1 - CGFloat(v) / mx * 0.9))
            }
            ZStack(alignment: .topLeading) {
                Path { p in
                    p.move(to: CGPoint(x: 0, y: g.size.height)); pts.forEach { p.addLine(to: $0) }
                    p.addLine(to: CGPoint(x: pts.last?.x ?? 0, y: g.size.height)); p.closeSubpath()
                }.fill(LinearGradient(colors: [color.opacity(0.5), color.opacity(0.05)], startPoint: .top, endPoint: .bottom))
                Path { p in p.addLines(pts) }.stroke(color, style: StrokeStyle(lineWidth: 2.5, lineJoin: .round))
                Text("SQUAD SIZE").font(heavy(9)).foregroundStyle(.white.opacity(0.5))
            }
        }
    }
}
