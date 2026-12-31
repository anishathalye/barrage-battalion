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
            if m.showManual, let c = m.game?.content { ManualView(m: m, c: c).transition(.opacity) }
            if m.showMutators, let c = m.game?.content { MutatorView(m: m, c: c).transition(.opacity) }
        }
        .animation(.easeOut(duration: 0.25), value: m.screen)
        .animation(.easeOut(duration: 0.2), value: m.showSettings)
        .animation(.easeOut(duration: 0.2), value: m.showManual)
        .animation(.easeOut(duration: 0.2), value: m.showMutators)
    }
}

struct IconButton: View {
    var icon: String; var label: String; var action: () -> Void
    var body: some View {
        Button(action: action) {
            Glyph(icon, 17, .heavy).foregroundStyle(.white)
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
                                   .init(color: .clear, location: 0.36), .init(color: .ink.opacity(0.92), location: 0.75)],
                           startPoint: .top, endPoint: .bottom).ignoresSafeArea()
            VStack(spacing: 0) {
                HStack {
                    IconButton(icon: Icons.pick("ui_manual"), label: "Field manual") { m.game?.click(); m.showManual = true }
                    HStack(spacing: 10) {
                        HStack(spacing: 4) { Glyph(Icons.pick("ui_feat"), 12).foregroundStyle(Color(hex: 0x3DFFC0)); Text("\(m.feats.earned.count)") }
                        HStack(spacing: 4) { Glyph(Icons.pick("ui_star"), 12).foregroundStyle(Color.gold); Text("\(m.totalStars)") }
                    }.font(heavy(13)).foregroundStyle(.white).padding(.horizontal, 12).frame(height: 30).background(Capsule().fill(Color.ink.opacity(0.55)))
                    Spacer()
                    IconButton(icon: Icons.pick("ui_settings"), label: "Settings") { m.game?.click(); m.showSettings = true }
                }.padding(.horizontal, 20)
                VStack(spacing: -12) {
                    Text("BARRAGE").font(heavy(tall ? 40 : 48)).italic().foregroundStyle(.white)
                    Text("BATTALION").font(heavy(tall ? 32 : 39)).italic()
                        .foregroundStyle(LinearGradient(colors: [.gold, .amber, Color(hex: 0xF07A10)], startPoint: .top, endPoint: .bottom))
                }
                .lineLimit(1).minimumScaleFactor(0.6)
                .shadow(color: Color(hex: 0x12306E), radius: 0, x: 0, y: 5)
                .shadow(color: .black.opacity(0.5), radius: 10, y: 8)
                .rotationEffect(.degrees(-4))
                .padding(.horizontal, 24)
                .accessibilityElement(children: .combine)
                Spacer(minLength: 8)
                VStack(spacing: 9) {
                    if let n = m.notice {
                        HStack(spacing: 6) { Glyph(Icons.pick("ui_lock"), 12); Text(n).font(small(13)) }
                            .foregroundStyle(.white).padding(.horizontal, 14).padding(.vertical, 8)
                            .background(Capsule().fill(Color.ink.opacity(0.9))).transition(.opacity)
                    }
                    if let s = m.saved {
                        Button { m.game?.resumeSaved() } label: {
                            HStack(spacing: 10) {
                                Glyph(Icons.pick("ui_resume"), 16)
                                VStack(alignment: .leading, spacing: 0) {
                                    Text("RESUME").font(heavy(15)).italic()
                                    Text(s.label).font(small(11.5)).lineLimit(1)
                                }
                                Spacer(minLength: 0)
                                Image(systemName: "chevron.right").font(.system(size: 13, weight: .black))
                            }
                            .foregroundStyle(Color.ink).padding(.horizontal, 14).frame(height: 46)
                            .background(Slant(k: 8).fill(Color.lime))
                        }.buttonStyle(.plain).accessibilityLabel("Resume \(s.label)")
                    }
                    if m.runStart != nil { ModeTabs(m: m) }
                    if m.runSelected, let run = m.run, let rs = m.start(of: m.mode) {
                        runCard(run, rs)
                        if !m.commanders.isEmpty { CommanderPicker(m: m).transition(.opacity) }
                        if m.ladderOpen || !m.guided || m.mode != nil || !m.mutators.isEmpty { RunSetupView(m: m).transition(.opacity) }
                    } else if !m.chapters.isEmpty {
                        OperationsView(m: m).transition(.opacity)
                    }
                    let open = m.runSelected || m.opOpen(m.selected)
                    Button(!open ? "LOCKED" : m.saved != nil ? "START NEW" : "DEPLOY") { m.game?.deploy() }
                        .buttonStyle(ChunkyButton(color: open ? .amber : Color(hex: 0x46536B), text: open ? .ink : .white.opacity(0.5), size: 24))
                        .disabled(!open)
                        .scaleEffect(pulse && open ? 1.02 : 1)
                        .padding(.horizontal, 20)
                }
                .animation(.easeOut(duration: 0.2), value: m.notice)
                .padding(.horizontal, 18).padding(.bottom, 14)
            }
        }
        .onAppear { withAnimation(.easeInOut(duration: 0.9).repeatForever()) { pulse = true } }
    }

    var tall: Bool { !m.runSelected || m.ladderOpen || m.saved != nil }

    func runCard(_ run: RunDef, _ i: Int) -> some View {
        let md = m.modeDef
        var sub = m.threatCleared > 0 ? "Highest threat cleared: \(m.threatCleared) of \(m.maxThreat)" : "\(run.length) stages, \(run.acts?.count ?? 1) acts, one build"
        if let md = md {
            let d = m.deepest(md.id)
            sub = d > 0 ? "Best: \(d) \(md.id == "rush" ? "of \(md.length) bosses" : "legs"). \(md.desc)" : md.desc
        }
        return HStack(spacing: 12) {
            ZStack {
                if !m.grades[i].isEmpty { Text(m.grades[i]).font(heavy(30)).italic().foregroundStyle(gradeColor(m.grades[i])) }
                else { Glyph(Icons.mode(m.mode), 24).foregroundStyle(Color.gold) }
            }.frame(width: 40)
            VStack(alignment: .leading, spacing: 2) {
                HStack {
                    Text((md?.name ?? run.name).uppercased()).font(heavy(18)).italic().foregroundStyle(.white)
                    Spacer(minLength: 0)
                    Text(m.best[i] > 1 ? "\(m.best[i])" : "NEW").font(heavy(12)).foregroundStyle(m.best[i] > 1 ? .white.opacity(0.7) : Color.lime)
                }
                Text(sub).font(small(11.5)).foregroundStyle(.white.opacity(0.7)).fixedSize(horizontal: false, vertical: true)
            }
        }
        .padding(.vertical, 8).padding(.horizontal, 14).frame(maxWidth: .infinity)
        .background(Slant().fill(Color.amber.opacity(0.25)).background(Slant().fill(Color.ink.opacity(0.75))))
        .overlay(Slant().stroke(Color.gold, lineWidth: 2))
        .accessibilityElement(children: .combine)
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
                        Text(b.uppercased()).font(heavy(15)).italic().tracking(2).foregroundStyle(Color(hex: 0xFF6A5C))
                            .lineLimit(1).minimumScaleFactor(0.7)
                            .padding(.horizontal, 16).padding(.vertical, 7)
                            .background(Slant(k: 6).fill(Color.ink.opacity(0.88)))
                            .overlay(Slant(k: 6).stroke(Color.danger.opacity(0.6), lineWidth: 1.5))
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
                            Glyph(Icons.pick("ui_skull"), 20).foregroundStyle(Color.danger)
                                .shadow(color: .black.opacity(0.6), radius: 2)
                        }
                    }
                }.allowsHitTesting(false)
                Color.clear.frame(width: 30, height: 1)
            }.padding(.horizontal, 16).padding(.top, 4)

            Group {
                if let b = m.bossHUD { BossMeter(b: b).padding(.top, -4) }
                else if let g = m.goalHUD { GoalBadge(g: g).padding(.top, -4) }
                if !m.build.isEmpty || m.armor > 0 {
                    BuildStrip(items: m.build, armor: m.armor).padding(.horizontal, 16)
                }
                HStack(alignment: .top) {
                    if let w = m.weaponHUD { WeaponBadge(w: w).padding(.leading, 16) }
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
                        .background(RoundedRectangle(cornerRadius: 19).fill(Color.ink.opacity(0.65)))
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
            if let g = m.goalHUD { GoalBadge(g: g) }
            if !m.build.isEmpty || !m.activeMods.isEmpty || m.weaponHUD != nil {
                ScrollView {
                    VStack(alignment: .leading, spacing: 14) {
                        if let w = m.weaponHUD {
                            BuildList(items: (w.leader.map { [$0] } ?? []) + [w.item])
                            if let h = m.protoHint { Label(h, systemImage: "diamond.fill").font(small(12)).foregroundStyle(Color(hex: 0x3DFFC0)) }
                        }
                        if !m.build.isEmpty { BuildList(items: m.build) }
                        if let i = m.intel { IntelView(i: i) }
                        if !m.activeMods.isEmpty { RunModList(mods: m.activeMods, hasTwist: (m.activePlan?.twist ?? 0) > 0) }
                    }
                }.frame(maxHeight: min(300, CGFloat(m.build.count) * 46 + CGFloat(m.activeMods.count) * 38 + (m.weaponHUD == nil ? 0 : 260)))
            }
            Toggles(m: m)
            Button("RESUME") { m.game?.resume() }.buttonStyle(ChunkyButton())
            HStack(spacing: 12) {
                Button("RESTART") { m.game?.restart() }.buttonStyle(ChunkyButton(color: .cobalt, text: .white, size: 17))
                Button("QUIT") { m.game?.quit() }.buttonStyle(ChunkyButton(color: Color(hex: 0x46536B), text: .white, size: 17))
            }
            Button("SAVE & EXIT") { m.game?.saveAndQuit() }.buttonStyle(ChunkyButton(color: Color(hex: 0x2E7D5B), text: .white, size: 15))
        }
    }
}

struct ResultsView: View {
    @ObservedObject var m: GameModel
    let r: RunResult
    @State private var shown = false
    @State private var report = false
    var body: some View {
        Panel {
            VStack(spacing: 0) {
                if endless && !r.won { Outlined(s: "\(r.cleared) LEGS", size: 40, color: .gold) }
                else { Outlined(s: r.won ? "VICTORY" : "DEFEAT", size: 40, color: r.won ? .gold : .danger) }
                Text(heading.uppercased()).font(heavy(13)).tracking(2).foregroundStyle(.white.opacity(0.6)).lineLimit(1).minimumScaleFactor(0.7)
                if r.isRun && !r.won {
                    Text(fell).font(.system(size: 12, weight: .semibold, design: .rounded))
                        .foregroundStyle(.white.opacity(0.5)).multilineTextAlignment(.center).padding(.top, 4)
                }
            }
            if r.isRun {
                HStack(spacing: 6) {
                    ForEach([false, true], id: \.self) { t in
                        Button { m.game?.click(); report = t } label: {
                            Text(t ? "REPORT" : "SUMMARY").font(heavy(11)).foregroundStyle(report == t ? Color.ink : .white)
                                .frame(maxWidth: .infinity).frame(height: 26)
                                .background(Slant(k: 5).fill(report == t ? Color.amber : .white.opacity(0.1)))
                        }.buttonStyle(.plain)
                    }
                }
            }
            if report, let c = m.game?.content { RunReport(c: c, s: r.stats) } else { summary }
            if r.won && r.hasNext {
                Button("NEXT OPERATION") { m.game?.start(r.next ?? r.stage) }.buttonStyle(ChunkyButton())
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
    var endless: Bool { r.plan?.mode == "endless" }
    var fell: String {
        let n = (m.stages[r.stage].route?.depth ?? 0) + 1, at = m.stages[r.stage].name
        if endless { return "Fell at \(at)" }
        if r.plan?.mode == "rush" { return "Fell at \(at) · boss \(n) of \(m.content?.modeDefs.first { $0.id == "rush" }?.length ?? 9)" }
        return "Fell at \(at) · stage \(n) of \(m.run?.length ?? 6)"
    }
    @ViewBuilder var summary: some View {
            if r.won || endless {
                HStack(spacing: 20) {
                    if !r.goals.isEmpty {
                        Stars(n: r.stars, size: 24).scaleEffect(shown ? 1 : 2).opacity(shown ? 1 : 0)
                    } else if r.won {
                    Text(r.grade).font(heavy(64)).italic().foregroundStyle(gradeColor(r.grade))
                        .frame(width: 96, height: 96)
                        .background(Slant(k: 16).fill(gradeColor(r.grade).opacity(0.15)))
                        .overlay(Slant(k: 16).stroke(gradeColor(r.grade), lineWidth: 3))
                        .scaleEffect(shown ? 1 : 2.5).opacity(shown ? 1 : 0).rotationEffect(.degrees(-6))
                    }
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
            if r.won && !r.goals.isEmpty {
                VStack(alignment: .leading, spacing: 4) {
                    ForEach(Array(r.goals.enumerated()), id: \.offset) { _, g in
                        HStack(spacing: 7) {
                            Glyph(Icons.pick("ui_star"), 11).foregroundStyle(g.1 ? Color.gold : .white.opacity(0.25))
                            Text(g.0).font(small(12.5)).foregroundStyle(.white.opacity(g.1 ? 0.95 : 0.5))
                            Spacer(minLength: 0)
                        }
                    }
                }
            }
            if let t = r.opened, let levels = m.run?.threats, levels.indices.contains(t - 1) {
                VStack(spacing: 2) {
                    Label("THREAT \(t) UNLOCKED: \(levels[t - 1].name.uppercased())", systemImage: "flame.fill").font(heavy(12)).foregroundStyle(levelHex(t))
                        .lineLimit(1).minimumScaleFactor(0.7)
                    Text(levels[t - 1].desc).font(.system(size: 12, weight: .semibold, design: .rounded)).foregroundStyle(.white.opacity(0.8))
                        .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
                }
            }
            if !r.earned.isEmpty {
                VStack(alignment: .leading, spacing: 3) {
                    let cap = r.opened == nil ? 3 : 2
                    ForEach(r.earned.prefix(cap)) { IntelRow(l: $0, detail: true) }
                    let more = r.earned.count - cap
                    if more > 0 { Text("+\(more) MORE IN THE FIELD MANUAL").font(heavy(10)).foregroundStyle(.white.opacity(0.6)) }
                }
            }
            if r.earned.count < 3 && (r.goals.isEmpty || !r.won || r.earned.isEmpty) {
                SquadChart(values: r.stats.timeline, color: r.won ? .sky : .danger, mark: r.mark).frame(height: r.opened == nil && r.earned.isEmpty ? 60 : 40)
            }
            HStack {
                stat("\(r.survivors)", "SAVED"); stat("\(r.stats.peak)", "PEAK")
                stat("\(r.stats.kills)", "KILLS")
                if r.isRun { stat("\(r.stats.reactions)", "COMBOS") } else { stat("\(r.stats.barrels)", "BARRELS") }
            }
            if !r.items.isEmpty {
                let sz: CGFloat = r.items.count > 9 ? 22 : 28
                LazyVGrid(columns: Array(repeating: GridItem(.fixed(sz), spacing: 3), count: min(sz < 28 ? 11 : 9, r.items.count)), spacing: 3) {
                    ForEach(r.items.prefix(22)) { BuildChip(item: $0, size: sz) }
                }
            }
    }
    var heading: String {
        guard let p = r.plan else { return r.title }
        let who = r.commander.map { " · " + $0 } ?? ""
        if p.day > 0 { return "Daily run · Threat \(p.threat)" + who }
        return (p.threat > 0 ? "\(r.title) · Threat \(p.threat)" : r.title) + who
    }
    var advice: String {
        let s = r.stats
        if !r.isRun, let top = s.losses.max(by: { $0.value < $1.value })?.key, let a = top.advice { return a }
        if r.isRun {
            // On a long run the last stage explains the defeat better than the totals.
            if let w = s.worst, w.stage == r.stage, let a = w.cause.advice { return a }
            if let top = s.losses.max(by: { $0.value < $1.value })?.key, let a = top.advice { return a }
        }
        let worst = max(s.lostToHorde, s.lostToBarrels, s.lostToGates, s.lostToBoss, s.lostToStrikes, s.sacrificed)
        if worst == s.lostToStrikes && worst > 0 { return "Mortar fire cost you the most. Leave the red lanes before the shells land." }
        if worst == s.sacrificed && worst > 0 { return "Sacrifice gates took too many soldiers. Trade only when your squad can spare them." }
        if worst == s.lostToBoss && worst > 0 { return "The boss crushed most of your squad. Leave the red lanes early and aim for its glowing weak point." }
        if worst == s.lostToBarrels && worst > 0 { return "Unbroken barrels cost you the most. Commit to one target, or steer around it." }
        if worst == s.lostToGates && worst > 0 { return "Red gates drained your squad. Shoot them up to blue first, or take the safe gate." }
        if r.isRun { return "The horde overran you. Check the intel at each fork and pick weapons that answer it." }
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
    var mark: Float? = nil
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
                if let k = mark {
                    Rectangle().fill(Color.amber).frame(width: 2, height: g.size.height).offset(x: g.size.width * CGFloat(k) - 1)
                    Image(systemName: "exclamationmark.circle.fill").font(.system(size: 12, weight: .bold)).foregroundStyle(Color.amber)
                        .background(Circle().fill(Color.ink)).offset(x: g.size.width * CGFloat(k) - 6, y: -4)
                }
                Text("SQUAD SIZE").font(heavy(9)).foregroundStyle(.white.opacity(0.5))
            }
        }
    }
}
