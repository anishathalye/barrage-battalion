import AVFoundation
import os
import UIKit

/// Software mixer for the sound bank. Voices are resampled for pitch
/// and three synced music stems fade in as the army grows.
final class Audio {
    private struct Voice {
        var buf: UnsafePointer<Float>
        var len: Int
        var pos: Float
        var rate: Float
        var l: Float, r: Float
        var delay: Int
    }
    private struct Sound { var buf: UnsafeMutablePointer<Float>; var len: Int }

    private let engine = AVAudioEngine()
    private var sounds: [String: Sound] = [:]
    /// Numbered takes such as rifle0, rifle1, keyed by family, with the take played last.
    private var variants: [String: (takes: [Sound], last: Int)] = [:]
    private var sampleRate: Float = 32000
    private var voices: [Voice] = []
    private let lock: UnsafeMutablePointer<os_unfair_lock>
    private var stems: [Sound] = []
    /// Decoded music by track name. The empty name is the short loop in the bank.
    private var tracks: [String: [Sound]] = [:]
    private var loading: Set<String> = []
    private(set) var track = ""
    /// Every compressed stem is 32 bars at 128 BPM.
    private static let stemLength = 1_920_000
    private var stemPos = 0
    private var stemGain: [Float] = [0, 0, 0]
    private var stemTarget: [Float] = [0, 0, 0]
    private var last: [String: Double] = [:]
    private var rng = FXRandom(s: 99)
    var sfxOn = true
    var musicOn = true
    var master: Float = 1

    init() {
        lock = .allocate(capacity: 1); lock.initialize(to: os_unfair_lock())
        voices.reserveCapacity(64)
        guard let url = Bundle.main.url(forResource: "audio", withExtension: "bin"), let data = try? Data(contentsOf: url) else { return }
        var rate = 24000.0
        data.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in
            var o = 4
            func u32() -> Int { let v = raw.loadUnaligned(fromByteOffset: o, as: UInt32.self); o += 4; return Int(v) }
            rate = Double(u32())
            let n = u32()
            for _ in 0..<n {
                let len = u32()
                let name = String(decoding: UnsafeRawBufferPointer(rebasing: raw[o..<o + len]), as: UTF8.self)
                o += (len + 3) & ~3
                let c = u32()
                let p = UnsafeMutablePointer<Float>.allocate(capacity: c + 1)
                for i in 0..<c { p[i] = Float(raw.loadUnaligned(fromByteOffset: o + i * 2, as: Int16.self)) / 32768 }
                p[c] = 0
                o += (c * 2 + 3) & ~3
                sounds[name] = Sound(buf: p, len: c)
            }
        }
        sampleRate = Float(rate)
        stems = (0..<3).compactMap { sounds["music\($0)"] }
        tracks[""] = stems
        for name in sounds.keys where name.hasSuffix("0") && !name.contains("music") {
            let base = String(name.dropLast())
            var takes: [Sound] = []
            while let s = sounds[base + String(takes.count)] { takes.append(s) }
            variants[base] = (takes, -1)
        }

        try? AVAudioSession.sharedInstance().setCategory(.ambient, mode: .default)
        try? AVAudioSession.sharedInstance().setActive(true)
        let fmt = AVAudioFormat(standardFormatWithSampleRate: rate, channels: 2)!
        let node = AVAudioSourceNode(format: fmt) { [unowned self] _, _, frames, abl in
            let list = UnsafeMutableAudioBufferListPointer(abl)
            let L = list[0].mData!.assumingMemoryBound(to: Float.self)
            let R = list[1].mData!.assumingMemoryBound(to: Float.self)
            self.mix(L, R, Int(frames))
            return noErr
        }
        engine.attach(node)
        engine.connect(node, to: engine.mainMixerNode, format: fmt)
        start()
        NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: engine, queue: .main) { [weak self] _ in self?.start() }
        NotificationCenter.default.addObserver(forName: UIApplication.didBecomeActiveNotification, object: nil, queue: .main) { [weak self] _ in self?.start() }
    }

    func start() { if !engine.isRunning { try? engine.start() } }

    private func mix(_ L: UnsafeMutablePointer<Float>, _ R: UnsafeMutablePointer<Float>, _ n: Int) {
        for i in 0..<n { L[i] = 0; R[i] = 0 }
        os_unfair_lock_lock(lock)
        defer { os_unfair_lock_unlock(lock) }
        if let len = stems.first?.len {
            for s in stems.indices {
                let target = musicOn ? stemTarget[s] : 0
                var g = stemGain[s]
                if g < 0.0005 && target == 0 { stemGain[s] = 0; continue }
                let b = stems[s].buf
                var p = stemPos
                for i in 0..<n {
                    g += (target - g) * 0.00008
                    let v = b[p] * g
                    L[i] += v; R[i] += v
                    p += 1; if p >= len { p = 0 }
                }
                stemGain[s] = g
            }
            stemPos = (stemPos + n) % len
        }
        var k = 0
        while k < voices.count {
            var v = voices[k]
            var i = 0
            if v.delay > 0 { i = min(n, v.delay); v.delay -= i }
            let end = Float(v.len - 1)
            while i < n && v.pos < end {
                let j = Int(v.pos), f = v.pos - Float(j)
                let s = v.buf[j] + (v.buf[j + 1] - v.buf[j]) * f
                L[i] += s * v.l; R[i] += s * v.r
                v.pos += v.rate; i += 1
            }
            if v.pos >= end { voices.swapAt(k, voices.count - 1); voices.removeLast() } else { voices[k] = v; k += 1 }
        }
        for i in 0..<n {
            L[i] = tanhf(L[i] * master); R[i] = tanhf(R[i] * master)
        }
    }

    /// `gap` limits how often the same group of sounds may retrigger.
    /// A family name such as "rifle" plays one of its numbered takes, never the same one twice in a row.
    func play(_ name: String, vol: Float = 1, pitch: Float = 1, jitter: Float = 0, pan: Float = 0, gap: Double = 0, group: String? = nil, delay: Float = 0) {
        guard sfxOn, sounds[name] != nil || variants[name] != nil else { return }
        if gap > 0 {
            let now = CACurrentMediaTime(), key = group ?? name
            if now - (last[key] ?? 0) < gap { return }
            last[key] = now
        }
        let s: Sound
        if let one = sounds[name] { s = one } else {
            var v = variants[name]!
            let n = v.takes.count
            var k = Int(rng.f() * Float(n)) % n
            if n > 1 && k == v.last { k = (k + 1) % n }
            v.last = k; variants[name] = v
            s = v.takes[k]
        }
        let rate = pitch * (jitter > 0 ? 1 + rng.r(-jitter, jitter) : 1)
        let p = max(-1, min(1, pan))
        os_unfair_lock_lock(lock)
        if voices.count < 40 {
            voices.append(Voice(buf: s.buf, len: s.len, pos: 0, rate: rate, l: vol * min(1, 1 - p), r: vol * min(1, 1 + p), delay: Int(delay * sampleRate)))
        }
        os_unfair_lock_unlock(lock)
    }

    func has(_ name: String) -> Bool { sounds[name] != nil || variants[name] != nil }

    /// The region's track. Stingers follow it even while boss music plays.
    var region = ""

    /// The current region's version of a stinger such as "win", when it has one.
    func stinger(_ name: String) -> String {
        let key = region + "_" + name
        return has(key) ? key : name
    }

    /// Switches to a region's music. Tracks decode in the background and the current one plays until then.
    func select(track name: String) {
        guard name != track else { return }
        track = name
        if let t = tracks[name] { swap(t, name); return }
        guard !loading.contains(name) else { return }
        loading.insert(name)
        let rate = Double(sampleRate)
        DispatchQueue.global(qos: .userInitiated).async {
            let t = (0..<3).compactMap { Audio.decode("\(name)_music\($0)", rate: rate) }
            DispatchQueue.main.async {
                self.loading.remove(name)
                guard t.count == 3 else { t.forEach { $0.buf.deallocate() }; return }
                self.tracks[name] = t
                if self.track == name { self.swap(t, name) } else { self.release(keeping: self.playing) }
            }
        }
    }

    private var playing = ""

    private func swap(_ t: [Sound], _ name: String) {
        os_unfair_lock_lock(lock)
        stems = t
        stemPos = 0
        for i in stemGain.indices { stemGain[i] = 0 }
        os_unfair_lock_unlock(lock)
        let old = playing
        playing = name
        release(keeping: old)
    }

    /// Each decoded track holds about 23 MB, so only the current one and the one before it stay.
    private func release(keeping other: String) {
        for (k, t) in tracks where !k.isEmpty && k != playing && k != other && k != track {
            t.forEach { $0.buf.deallocate() }
            tracks[k] = nil
        }
    }

    /// Decodes one stem, trimmed or padded so all stems of a track loop together.
    private static func decode(_ name: String, rate: Double) -> Sound? {
        guard let url = Bundle.main.url(forResource: name, withExtension: "m4a"),
              let file = try? AVAudioFile(forReading: url), file.processingFormat.sampleRate == rate,
              let pcm = AVAudioPCMBuffer(pcmFormat: file.processingFormat, frameCapacity: AVAudioFrameCount(file.length)),
              (try? file.read(into: pcm)) != nil, let src = pcm.floatChannelData?[0] else { return nil }
        let n = stemLength, have = min(n, Int(pcm.frameLength))
        let p = UnsafeMutablePointer<Float>.allocate(capacity: n + 1)
        p.initialize(repeating: 0, count: n + 1)
        p.update(from: src, count: have)
        return Sound(buf: p, len: n)
    }

    func music(_ a: Float, _ b: Float, _ c: Float) {
        os_unfair_lock_lock(lock)
        stemTarget[0] = a; stemTarget[1] = b; stemTarget[2] = c
        os_unfair_lock_unlock(lock)
    }
}

final class Haptics {
    var on = true
    private let light = UIImpactFeedbackGenerator(style: .light)
    private let medium = UIImpactFeedbackGenerator(style: .medium)
    private let heavy = UIImpactFeedbackGenerator(style: .heavy)
    private let rigid = UIImpactFeedbackGenerator(style: .rigid)
    private let note = UINotificationFeedbackGenerator()
    private var last = 0.0

    func prepare() { light.prepare(); medium.prepare(); heavy.prepare(); rigid.prepare() }

    private func ok(_ gap: Double) -> Bool {
        guard on else { return false }
        let now = CACurrentMediaTime()
        if now - last < gap { return false }
        last = now
        return true
    }
    func tap(_ i: CGFloat = 0.6) { if ok(0.07) { light.impactOccurred(intensity: i) } }
    func tick() { if ok(0.09) { rigid.impactOccurred(intensity: 0.4) } }
    func hit(_ i: CGFloat = 0.8) { if ok(0.12) { medium.impactOccurred(intensity: i) } }
    func slam() { if ok(0.05) { heavy.impactOccurred(intensity: 1) } }
    func success() { if on { note.notificationOccurred(.success) } }
    func failure() { if on { note.notificationOccurred(.error) } }
    func warning() { if ok(0.3) { note.notificationOccurred(.warning) } }
}
