import Metal
import CoreGraphics
import ImageIO
import Foundation

/// Surface detail and sky photographs baked by tools/build_textures.py.
final class TexturePack {
    let detail: MTLTexture
    let skies: MTLTexture
    let sunAzimuth: [Float]

    init(device: MTLDevice, queue: MTLCommandQueue) {
        struct Pack { var n = 0, sw = 0, sh = 0; var sun: [Float] = []; var layers: [[UInt8]] = []; var skies: [[UInt8]] = [] }
        func read(_ data: Data) -> Pack {
            var o = 4
            func u32() -> Int {
                defer { o += 4 }
                return Int(data.withUnsafeBytes { $0.loadUnaligned(fromByteOffset: o, as: UInt32.self) })
            }
            func f32() -> Float {
                defer { o += 4 }
                return data.withUnsafeBytes { $0.loadUnaligned(fromByteOffset: o, as: Float.self) }
            }
            func pixels(_ w: Int, _ h: Int) -> [UInt8] {
                let len = u32()
                let blob = data.subdata(in: o..<o + len); o += len
                let src = CGImageSourceCreateWithData(blob as CFData, nil)!
                let img = CGImageSourceCreateImageAtIndex(src, 0, nil)!
                var px = [UInt8](repeating: 255, count: w * h * 4)
                px.withUnsafeMutableBytes { buf in
                    // Drawing in the image's own color space keeps the stored values untouched.
                    let space = img.colorSpace.flatMap { $0.model == .rgb ? $0 : nil } ?? CGColorSpaceCreateDeviceRGB()
                    let c = CGContext(data: buf.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
                                      space: space, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
                    c.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h))
                }
                return px
            }
            var p = Pack()
            p.n = u32(); let layers = u32(); p.sw = u32(); p.sh = u32(); let count = u32()
            p.sun = (0..<count).map { _ in f32() }
            p.layers = (0..<layers).map { _ in pixels(p.n, p.n) }
            p.skies = (0..<count).map { _ in pixels(p.sw, p.sh) }
            return p
        }
        var pack = read(try! Data(contentsOf: Bundle.main.url(forResource: "textures", withExtension: "bin")!))
        // A second pack continues the numbering of layers and skies.
        if let u = Bundle.main.url(forResource: "textures_pack3", withExtension: "bin") {
            let more = read(try! Data(contentsOf: u))
            if more.n == pack.n { pack.layers += more.layers }
            if more.sw == pack.sw && more.sh == pack.sh { pack.skies += more.skies; pack.sun += more.sun }
        }
        func array(_ f: MTLPixelFormat, _ w: Int, _ h: Int, _ n: Int) -> MTLTexture {
            let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: f, width: w, height: h, mipmapped: true)
            d.textureType = .type2DArray; d.arrayLength = n
            return device.makeTexture(descriptor: d)!
        }
        let n = pack.n, sw = pack.sw, sh = pack.sh
        sunAzimuth = pack.sun
        detail = array(.rgba8Unorm, n, n, pack.layers.count)
        for (i, px) in pack.layers.enumerated() {
            detail.replace(region: MTLRegionMake2D(0, 0, n, n), mipmapLevel: 0, slice: i, withBytes: px,
                           bytesPerRow: n * 4, bytesPerImage: n * n * 4)
        }
        // Skies are expanded to linear light here so their mipmaps blur correctly.
        let lut: [Float16] = (0..<256).map { v in
            let e = Float(v) / 255, t = min(e * e, 0.94)
            return Float16(t / (1 - t))
        }
        skies = array(.rgba16Float, sw, sh, pack.skies.count)
        for (i, raw) in pack.skies.enumerated() {
            let px = raw.map { lut[Int($0)] }
            skies.replace(region: MTLRegionMake2D(0, 0, sw, sh), mipmapLevel: 0, slice: i, withBytes: px,
                          bytesPerRow: sw * 8, bytesPerImage: sw * sh * 8)
        }
        let cb = queue.makeCommandBuffer()!, b = cb.makeBlitCommandEncoder()!
        b.generateMipmaps(for: detail); b.generateMipmaps(for: skies)
        b.endEncoding(); cb.commit()
    }
}
