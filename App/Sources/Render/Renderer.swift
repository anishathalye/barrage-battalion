import Metal
import MetalKit
import simd

struct Uniforms {
    var viewProj = matrix_identity_float4x4
    var shadowMat = matrix_identity_float4x4
    var invViewProj = matrix_identity_float4x4
    var camPos = V4(), camRight = V4(), camUp = V4()
    var sunDir = V4(), sunColor = V4(), skyColor = V4(), groundColor = V4(), fogColor = V4()
    var params = V4()
    var env = V4(0, 0, 0.5, 0.8)
    var envTint = V4(1, 1, 1, 0)
    var lamp = V4()
}

struct Instance {
    var r0: V4, r1: V4, r2: V4
    var tint = V4(1, 1, 1, 0)
    var anim = V4()
    var ext = V4()

    init(_ p: V3, yaw: Float = 0, scale: V3 = V3(1, 1, 1)) {
        let c = cos(yaw), s = sin(yaw)
        r0 = V4(c * scale.x, 0, s * scale.z, p.x)
        r1 = V4(0, scale.y, 0, p.y)
        r2 = V4(-s * scale.x, 0, c * scale.z, p.z)
    }
    init(_ p: V3, yaw: Float = 0, s: Float) { self.init(p, yaw: yaw, scale: V3(s, s, s)) }
    init(_ p: V3, rot: simd_quatf, scale: V3) {
        let m = float3x3(rot)
        let a = m.columns.0 * scale.x, b = m.columns.1 * scale.y, c = m.columns.2 * scale.z
        r0 = V4(a.x, b.x, c.x, p.x); r1 = V4(a.y, b.y, c.y, p.y); r2 = V4(a.z, b.z, c.z, p.z)
    }
}

enum SpriteShape: Float { case glow, smoke, tracer, ring, blob, gate, hazard, glyph, rect, fire, star, marker, crack, beam, tether, icon, bolt, lane, reticle, pool }

struct Sprite {
    var pos: V4, col: V4, ax: V4, uv: V4, ex: V4
}

final class Mesh {
    let vb: MTLBuffer, ib: MTLBuffer
    let count: Int
    var pivots: [V4]
    var castsShadow = true
    var size = V3(1, 1, 1)
    /// Centre of the vertices nearest the front (-Z) of the mesh, which is the muzzle on armed units.
    var tip = V3()
    var batch: [Instance] = []
    var offset = 0
    init(vb: MTLBuffer, ib: MTLBuffer, count: Int, pivots: [V4]) { self.vb = vb; self.ib = ib; self.count = count; self.pivots = pivots }
}

/// Everything the scene wants drawn this frame.
final class Frame {
    var u = Uniforms()
    var decals: [Sprite] = []
    var alpha: [Sprite] = []
    var add: [Sprite] = []
    var text: [Sprite] = []
    var road = V4(-5.6, 5.6, 0, 0)
    var water = V4()
    /// 0 harbor, 1 desert, 2 frost, 3 city, 4 dam.
    var region = 0
    var post = V4(1, 0.5, 0, 0)

    /// World point under an NDC coordinate at a fixed depth, plus the world width of the screen there.
    func screenPoint(_ c: V2, depth: Float = 0.05) -> (V3, Float) {
        func un(_ x: Float) -> V3 { let w = u.invViewProj * V4(x, c.y, depth, 1); return V3(w.x, w.y, w.z) / w.w }
        return (un(c.x), distance(un(-1), un(1)))
    }
    func ndc(_ p: V3) -> V2 { let w = u.viewProj * V4(p, 1); return V2(w.x, w.y) / w.w }

    func reset() {
        decals.removeAll(keepingCapacity: true); alpha.removeAll(keepingCapacity: true)
        add.removeAll(keepingCapacity: true); text.removeAll(keepingCapacity: true)
    }
    @inline(__always) static func bill(_ p: V3, _ size: Float, _ c: V3, _ a: Float, _ s: SpriteShape, aspect: Float = 1, rot: Float = 0, uv: V4 = V4()) -> Sprite {
        Sprite(pos: V4(p, size), col: V4(c, a), ax: V4(aspect, 0, 0, s.rawValue), uv: uv, ex: V4(rot, 0, 0, 0))
    }
    @inline(__always) static func ground(_ p: V3, _ hw: Float, _ hl: Float, _ c: V3, _ a: Float, _ s: SpriteShape, rot: Float = 0, uv: V4 = V4()) -> Sprite {
        Sprite(pos: V4(p, hw), col: V4(c, a), ax: V4(hl, 0, 0, s.rawValue), uv: uv, ex: V4(rot, 1, 0, 0))
    }
    @inline(__always) static func axial(_ p: V3, _ axis: V3, _ w: Float, _ c: V3, _ a: Float, _ s: SpriteShape = .tracer) -> Sprite {
        Sprite(pos: V4(p, w), col: V4(c, a), ax: V4(axis, s.rawValue), uv: V4(), ex: V4(0, 2, 0, 0))
    }
    @inline(__always) static func card(_ p: V3, _ hw: Float, _ hh: Float, _ c: V3, _ a: Float, _ s: SpriteShape, uv: V4 = V4()) -> Sprite {
        Sprite(pos: V4(p, hw), col: V4(c, a), ax: V4(hh, 0, 0, s.rawValue), uv: uv, ex: V4(0, 3, 0, 0))
    }
}

final class Renderer {
    let device: MTLDevice
    let queue: MTLCommandQueue
    var meshes: [String: Mesh] = [:]
    var meshList: [Mesh] = []
    let frame = Frame()
    let font: GlyphAtlas
    let textures: TexturePack
    var icons: IconAtlas?

    private var sandPSO: MTLRenderPipelineState
    private var meshPSO, shadowPSO, skyPSO, roadPSO, waterPSO, spritePSO, textPSO: MTLRenderPipelineState
    private var prePSO, downPSO, upPSO, compPSO: MTLRenderPipelineState
    private var depthWrite, depthRead, depthNone: MTLDepthStencilState
    private var shadowMap: MTLTexture
    private var msaaColor: MTLTexture?, msaaDepth: MTLTexture?, hdr: MTLTexture?
    private var bloom: [MTLTexture] = []
    private var instBuf: [MTLBuffer] = [], sprBuf: [MTLBuffer] = []
    private var slot = 0
    private let sem = DispatchSemaphore(value: 3)
    private let samples: Int
    private let maxInst = 6000, maxSpr = 16000
    var gpuTime: Double = 0

    init(view: MTKView) {
        device = view.device!
        queue = device.makeCommandQueue()!
        view.colorPixelFormat = .bgra8Unorm_srgb
        view.depthStencilPixelFormat = .invalid
        view.framebufferOnly = true
        samples = device.supportsTextureSampleCount(4) ? 4 : 1

        let src = try! String(contentsOf: Bundle.main.url(forResource: "Shaders", withExtension: "msl")!, encoding: .utf8)
        let lib: MTLLibrary
        do { lib = try device.makeLibrary(source: src, options: nil) } catch { fatalError("shader: \(error)") }
        let dev = device, smp = samples

        func pso(_ vs: String, _ fs: String?, _ fmt: MTLPixelFormat, samples: Int = 1, depth: Bool = false, blend: Int = 0) -> MTLRenderPipelineState {
            let d = MTLRenderPipelineDescriptor()
            d.vertexFunction = lib.makeFunction(name: vs)
            if let fs = fs {
                d.fragmentFunction = lib.makeFunction(name: fs)
                let c = d.colorAttachments[0]!
                c.pixelFormat = fmt
                if blend > 0 {
                    c.isBlendingEnabled = true
                    c.sourceRGBBlendFactor = .one; c.sourceAlphaBlendFactor = .one
                    c.destinationRGBBlendFactor = blend == 1 ? .oneMinusSourceAlpha : .one
                    c.destinationAlphaBlendFactor = blend == 1 ? .oneMinusSourceAlpha : .one
                }
            }
            d.rasterSampleCount = samples
            if depth { d.depthAttachmentPixelFormat = .depth32Float }
            do { return try dev.makeRenderPipelineState(descriptor: d) } catch { fatalError("pso \(vs): \(error)") }
        }
        let hf = MTLPixelFormat.rgba16Float
        meshPSO = pso("meshVS", "meshFS", hf, samples: smp, depth: true)
        shadowPSO = pso("shadowVS", nil, hf, depth: true)
        skyPSO = pso("fullVS", "skyFS", hf, samples: smp, depth: true)
        roadPSO = pso("groundVS", "roadFS", hf, samples: smp, depth: true)
        sandPSO = pso("groundVS", "sandFS", hf, samples: smp, depth: true)
        waterPSO = pso("groundVS", "waterFS", hf, samples: smp, depth: true)
        spritePSO = pso("spriteVS", "spriteFS", hf, samples: smp, depth: true, blend: 1)
        textPSO = pso("spriteVS", "spriteFS", .bgra8Unorm_srgb, blend: 1)
        prePSO = pso("fullVS", "bloomPre", hf)
        downPSO = pso("fullVS", "bloomDown", hf)
        upPSO = pso("fullVS", "bloomUp", hf, blend: 2)
        compPSO = pso("fullVS", "compositeFS", .bgra8Unorm_srgb)

        func ds(_ f: MTLCompareFunction, _ w: Bool) -> MTLDepthStencilState {
            let d = MTLDepthStencilDescriptor(); d.depthCompareFunction = f; d.isDepthWriteEnabled = w
            return dev.makeDepthStencilState(descriptor: d)!
        }
        depthWrite = ds(.lessEqual, true); depthRead = ds(.lessEqual, false); depthNone = ds(.always, false)

        let sd = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .depth32Float, width: 2048, height: 2048, mipmapped: false)
        sd.usage = [.renderTarget, .shaderRead]; sd.storageMode = .private
        shadowMap = device.makeTexture(descriptor: sd)!
        for _ in 0..<3 {
            instBuf.append(device.makeBuffer(length: maxInst * MemoryLayout<Instance>.stride, options: .storageModeShared)!)
            sprBuf.append(device.makeBuffer(length: maxSpr * MemoryLayout<Sprite>.stride, options: .storageModeShared)!)
        }
        font = GlyphAtlas(device: device, queue: queue)
        textures = TexturePack(device: device, queue: queue)
        loadMeshes()
    }

    private func loadMeshes() {
        // A later pack adds models, or replaces earlier ones of the same name.
        loadPack(Bundle.main.url(forResource: "models", withExtension: "bin")!)
        for pack in ["models_mastery", "models_pack3"] {
            if let u = Bundle.main.url(forResource: pack, withExtension: "bin") { loadPack(u) }
        }
    }

    private func loadPack(_ url: URL) {
        let data = try! Data(contentsOf: url)
        data.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in
            var o = 4
            func u32() -> Int { let v = raw.loadUnaligned(fromByteOffset: o, as: UInt32.self); o += 4; return Int(v) }
            func f32() -> Float { let v = raw.loadUnaligned(fromByteOffset: o, as: Float.self); o += 4; return v }
            let n = u32()
            for _ in 0..<n {
                let len = u32()
                let name = String(decoding: UnsafeRawBufferPointer(rebasing: raw[o..<o + len]), as: UTF8.self)
                o += (len + 3) & ~3
                let vc = u32(), ic = u32()
                var piv: [V4] = []
                for _ in 0..<8 { let x = f32(), y = f32(), z = f32(); piv.append(V4(x, y, z, 0)) }
                var lo = V3(repeating: .greatestFiniteMagnitude), hi = -lo
                for k in 0..<vc {
                    let b = o + k * 24
                    let p = V3(raw.loadUnaligned(fromByteOffset: b, as: Float.self), raw.loadUnaligned(fromByteOffset: b + 4, as: Float.self),
                               raw.loadUnaligned(fromByteOffset: b + 8, as: Float.self))
                    lo = simd_min(lo, p); hi = simd_max(hi, p)
                }
                let v0 = o
                let vb = device.makeBuffer(bytes: raw.baseAddress! + o, length: vc * 24)!; o += vc * 24
                let ib = device.makeBuffer(bytes: raw.baseAddress! + o, length: ic * 4)!; o += ic * 4
                let m = Mesh(vb: vb, ib: ib, count: ic, pivots: piv)
                if vc > 0 {
                    m.size = hi - lo
                    var sum = V3(), n: Float = 0
                    for k in 0..<vc {
                        let b = v0 + k * 24
                        let z = raw.loadUnaligned(fromByteOffset: b + 8, as: Float.self)
                        guard z < lo.z + 0.06 else { continue }
                        sum += V3(raw.loadUnaligned(fromByteOffset: b, as: Float.self), raw.loadUnaligned(fromByteOffset: b + 4, as: Float.self), z)
                        n += 1
                    }
                    m.tip = sum / max(1, n)
                }
                if let old = meshes[name] { meshList.removeAll { $0 === old } }
                meshes[name] = m
                meshList.append(m)
            }
        }
    }

    func loadIcons(_ names: [String]) { icons = IconAtlas(device: device, queue: queue, names: names) }

    func mesh(_ n: String) -> Mesh {
        guard let m = meshes[n] else { fatalError("missing mesh \(n)") }
        return m
    }

    private func resize(_ w: Int, _ h: Int) {
        if let t = hdr, t.width == w, t.height == h { return }
        func tex(_ f: MTLPixelFormat, _ w: Int, _ h: Int, ms: Int = 1, read: Bool = true) -> MTLTexture {
            let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: f, width: max(1, w), height: max(1, h), mipmapped: false)
            d.usage = read ? [.renderTarget, .shaderRead] : .renderTarget
            d.storageMode = .private
            if ms > 1 { d.textureType = .type2DMultisample; d.sampleCount = ms }
            #if !targetEnvironment(simulator)
            if !read { d.storageMode = .memoryless }
            #endif
            return device.makeTexture(descriptor: d)!
        }
        hdr = tex(.rgba16Float, w, h)
        msaaColor = samples > 1 ? tex(.rgba16Float, w, h, ms: samples, read: false) : nil
        msaaDepth = tex(.depth32Float, w, h, ms: samples, read: false)
        bloom = (1...5).map { tex(.rgba16Float, w >> $0, h >> $0) }
    }

    func begin() {
        frame.reset()
        for m in meshList { m.batch.removeAll(keepingCapacity: true) }
    }

    func draw(in view: MTKView) {
        let w = Int(view.drawableSize.width), h = Int(view.drawableSize.height)
        guard w > 0, h > 0 else { return }
        sem.wait()
        guard let drawable = view.currentDrawable, let cb = queue.makeCommandBuffer() else { sem.signal(); return }
        resize(w, h)
        slot = (slot + 1) % 3
        let ibuf = instBuf[slot], sbuf = sprBuf[slot]

        var n = 0
        let ip = ibuf.contents().bindMemory(to: Instance.self, capacity: maxInst)
        for m in meshList {
            m.offset = n
            let c = min(m.batch.count, maxInst - n)
            if c < m.batch.count { m.batch.removeLast(m.batch.count - c) }
            m.batch.withUnsafeBufferPointer { if c > 0 { (ip + n).update(from: $0.baseAddress!, count: c) } }
            n += c
        }
        var sn = 0
        let sp = sbuf.contents().bindMemory(to: Sprite.self, capacity: maxSpr)
        func upload(_ a: [Sprite]) -> (Int, Int) {
            let c = min(a.count, maxSpr - sn), o = sn
            a.withUnsafeBufferPointer { if c > 0 { (sp + o).update(from: $0.baseAddress!, count: c) } }
            sn += c
            return (o, c)
        }
        let rText = upload(frame.text), rDecal = upload(frame.decals), rAlpha = upload(frame.alpha), rAdd = upload(frame.add)

        var u = frame.u
        u.params.w = 1 / 2048
        u.params.y = Float(frame.region)
        let istride = MemoryLayout<Instance>.stride, sstride = MemoryLayout<Sprite>.stride

        func drawMeshes(_ e: MTLRenderCommandEncoder, shadow: Bool) {
            e.setVertexBytes(&u, length: MemoryLayout<Uniforms>.stride, index: 2)
            for m in meshList where !m.batch.isEmpty && (!shadow || m.castsShadow) {
                e.setVertexBuffer(m.vb, offset: 0, index: 0)
                e.setVertexBuffer(ibuf, offset: m.offset * istride, index: 1)
                e.setVertexBytes(m.pivots, length: 128, index: 3)
                e.drawIndexedPrimitives(type: .triangle, indexCount: m.count, indexType: .uint32, indexBuffer: m.ib,
                                        indexBufferOffset: 0, instanceCount: m.batch.count)
            }
        }

        // Shadows
        let srp = MTLRenderPassDescriptor()
        srp.depthAttachment.texture = shadowMap
        srp.depthAttachment.loadAction = .clear; srp.depthAttachment.storeAction = .store; srp.depthAttachment.clearDepth = 1
        if let e = cb.makeRenderCommandEncoder(descriptor: srp) {
            e.setRenderPipelineState(shadowPSO)
            e.setDepthStencilState(depthWrite)
            e.setCullMode(.none)
            e.setDepthBias(0.0005, slopeScale: 1.5, clamp: 0.01)
            drawMeshes(e, shadow: true)
            e.endEncoding()
        }

        // Main
        let rp = MTLRenderPassDescriptor()
        let ca = rp.colorAttachments[0]!
        if samples > 1 { ca.texture = msaaColor; ca.resolveTexture = hdr; ca.storeAction = .multisampleResolve }
        else { ca.texture = hdr; ca.storeAction = .store }
        ca.loadAction = .dontCare
        rp.depthAttachment.texture = msaaDepth
        rp.depthAttachment.loadAction = .clear; rp.depthAttachment.storeAction = .dontCare; rp.depthAttachment.clearDepth = 1
        if let e = cb.makeRenderCommandEncoder(descriptor: rp) {
            e.setFragmentBytes(&u, length: MemoryLayout<Uniforms>.stride, index: 2)
            e.setFragmentTexture(shadowMap, index: 0)
            e.setFragmentTexture(font.texture, index: 1)
            e.setFragmentTexture(icons?.texture ?? font.texture, index: 2)
            e.setFragmentTexture(textures.detail, index: 3)
            e.setFragmentTexture(textures.skies, index: 4)
            e.setCullMode(.none)
            e.setFrontFacing(.counterClockwise)
            e.setDepthStencilState(depthWrite)
            e.setRenderPipelineState(meshPSO)
            drawMeshes(e, shadow: false)

            var road = frame.road, water = frame.water
            var y0 = V4(0, 0, 0, 0), y1 = V4(frame.region == 1 ? -0.5 : -20, 0, 0, 0)
            e.setRenderPipelineState(roadPSO)
            e.setVertexBytes(&road, length: 16, index: 4); e.setVertexBytes(&y0, length: 16, index: 5)
            e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6)
            e.setVertexBytes(&y1, length: 16, index: 5)
            if frame.region == 4 {
                // The reservoir lies left of the dam and the industrial valley to its right.
                var left = water, right = water
                left.y = 0; right.x = 0
                e.setRenderPipelineState(waterPSO); e.setVertexBytes(&left, length: 16, index: 4)
                e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6)
                e.setRenderPipelineState(sandPSO); e.setVertexBytes(&right, length: 16, index: 4)
                e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6)
            } else {
                e.setRenderPipelineState(frame.region == 0 ? waterPSO : sandPSO)
                e.setVertexBytes(&water, length: 16, index: 4)
                e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6)
            }

            e.setDepthStencilState(depthRead)
            e.setRenderPipelineState(skyPSO)
            e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)

            e.setRenderPipelineState(spritePSO)
            func sprites(_ r: (Int, Int)) {
                guard r.1 > 0 else { return }
                e.setVertexBuffer(sbuf, offset: r.0 * sstride, index: 1)
                e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: r.1)
            }
            sprites(rDecal); sprites(rAlpha); sprites(rAdd)
            e.endEncoding()
        }

        func pass(_ dst: MTLTexture, _ p: MTLRenderPipelineState, _ src: MTLTexture, load: Bool = false, extra: MTLTexture? = nil) {
            let d = MTLRenderPassDescriptor()
            d.colorAttachments[0].texture = dst
            d.colorAttachments[0].loadAction = load ? .load : .dontCare
            d.colorAttachments[0].storeAction = .store
            guard let e = cb.makeRenderCommandEncoder(descriptor: d) else { return }
            e.setRenderPipelineState(p)
            e.setFragmentTexture(src, index: 0)
            if let x = extra {
                e.setFragmentTexture(x, index: 1)
                var post = frame.post
                e.setFragmentBytes(&post, length: 16, index: 0)
            }
            e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
            if extra != nil && rText.1 > 0 {
                // World text goes on after tone mapping so it stays crisp over explosions.
                e.setRenderPipelineState(textPSO)
                e.setVertexBytes(&u, length: MemoryLayout<Uniforms>.stride, index: 2)
                e.setFragmentBytes(&u, length: MemoryLayout<Uniforms>.stride, index: 2)
                e.setFragmentTexture(font.texture, index: 1)
                e.setFragmentTexture(icons?.texture ?? font.texture, index: 2)
                e.setVertexBuffer(sbuf, offset: rText.0 * sstride, index: 1)
                e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 6, instanceCount: rText.1)
            }
            e.endEncoding()
        }
        pass(bloom[0], prePSO, hdr!)
        for i in 1..<bloom.count { pass(bloom[i], downPSO, bloom[i - 1]) }
        for i in stride(from: bloom.count - 1, to: 0, by: -1) { pass(bloom[i - 1], upPSO, bloom[i], load: true) }
        pass(drawable.texture, compPSO, hdr!, extra: bloom[0])

        cb.present(drawable)
        cb.addCompletedHandler { [weak self, sem] b in
            self?.gpuTime = b.gpuEndTime - b.gpuStartTime
            sem.signal()
        }
        cb.commit()
    }
}
