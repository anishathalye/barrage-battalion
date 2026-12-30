import simd
import Foundation

typealias V2 = SIMD2<Float>
typealias V3 = SIMD3<Float>
typealias V4 = SIMD4<Float>

func perspective(fovY: Float, aspect: Float, near: Float, far: Float) -> float4x4 {
    let y = 1 / tan(fovY / 2), x = y / aspect, z = far / (near - far)
    return float4x4(V4(x, 0, 0, 0), V4(0, y, 0, 0), V4(0, 0, z, -1), V4(0, 0, z * near, 0))
}

func ortho(l: Float, r: Float, b: Float, t: Float, n: Float, f: Float) -> float4x4 {
    float4x4(V4(2 / (r - l), 0, 0, 0), V4(0, 2 / (t - b), 0, 0), V4(0, 0, -1 / (f - n), 0),
             V4(-(r + l) / (r - l), -(t + b) / (t - b), -n / (f - n), 1))
}

func lookAt(_ eye: V3, _ at: V3, _ up: V3 = V3(0, 1, 0)) -> float4x4 {
    let f = normalize(at - eye), s = normalize(cross(f, up)), u = cross(s, f)
    return float4x4(V4(s.x, u.x, -f.x, 0), V4(s.y, u.y, -f.y, 0), V4(s.z, u.z, -f.z, 0),
                    V4(-dot(s, eye), -dot(u, eye), dot(f, eye), 1))
}

func rgb(_ hex: UInt32, _ k: Float = 1) -> V3 {
    let c = V3(Float((hex >> 16) & 255), Float((hex >> 8) & 255), Float(hex & 255)) / 255
    return c * c * (c * 0.2 + 0.8) * k
}

@inline(__always) func sat(_ x: Float) -> Float { min(1, max(0, x)) }
@inline(__always) func mixf(_ a: Float, _ b: Float, _ t: Float) -> Float { a + (b - a) * t }
@inline(__always) func damp(_ a: Float, _ b: Float, _ k: Float, _ dt: Float) -> Float { a + (b - a) * (1 - exp(-k * dt)) }
func easeOutBack(_ t: Float) -> Float { let c: Float = 1.9, u = sat(t) - 1; return 1 + (c + 1) * u * u * u + c * u * u }
func easeOut(_ t: Float) -> Float { let u = 1 - sat(t); return 1 - u * u * u }

/// Non-deterministic random numbers for cosmetic effects only.
struct FXRandom {
    var s: UInt32 = 0x1234_5678
    mutating func f() -> Float { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return Float(s & 0xFFFFFF) / Float(0x1000000) }
    mutating func r(_ a: Float, _ b: Float) -> Float { a + (b - a) * f() }
    mutating func dir() -> V3 { normalize(V3(r(-1, 1), r(-1, 1), r(-1, 1)) + V3(0.001, 0, 0)) }
}

func hash1(_ i: Int) -> Float {
    var x = UInt32(truncatingIfNeeded: i &* 747796405 &+ 2891336453)
    x = ((x >> ((x >> 28) &+ 4)) ^ x) &* 277803737
    x = (x >> 22) ^ x
    return Float(x & 0xFFFF) / 65535
}
