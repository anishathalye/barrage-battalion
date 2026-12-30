#!/usr/bin/env python3
"""Bakes CC0 Poly Haven textures and skies into App/Resources/textures.bin.

Requires numpy, ffmpeg and curl. Sources download once into a cache folder
(pass --cache DIR; the default is a folder in the system temp directory).
Licenses are listed in ASSETS.md.

Layout: 'BBTX', u32 layer size, u32 layer count, u32 sky width, u32 sky height,
u32 sky count, one f32 sun azimuth (0..1 across the image) per sky, then one
JPEG per layer and per sky, each prefixed by its u32 byte length.

Layer channels: R, G = normal x, y (y points up the image), B = brightness
(0.5 leaves the surface unchanged). Layer 0 is asphalt for the road; layers
1-7 match the surface ids in meshkit.py.
Skies hold the upper hemisphere with mean brightness 1, stored as sqrt(x / (1 + x)).
"""
import os, struct, subprocess, sys, tempfile
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = sys.argv[sys.argv.index('--cache') + 1] if '--cache' in sys.argv else os.path.join(tempfile.gettempdir(), 'barrage-textures')
N = 512
SW, SH = 1024, 256
LUM = np.array([0.2126, 0.7152, 0.0722])

REPOS = {
    'asphalt': ('polyhaven-textures-asphalt-and-bitumen', 'a6078abb83dd42a754203a3df95007e2735b0159'),
    'concrete': ('polyhaven-textures-concrete', 'aec5170acc4bcfe672a09f5103e2bb5f016db73d'),
    'metal': ('polyhaven-textures-metal', '71e052980d6e7ef1adf83dadd58d993af5f93192'),
    'textile': ('polyhaven-textures-textiles-and-leather-2', '027e0b7af6b56f78c4516e8b707412aecb42b146'),
    'wood': ('polyhaven-textures-wood-3', '208f39d27b7abf79417849e0a599b229f82e6198'),
    'sky': ('polyhaven-hdris-pure-skies', 'fe4e7f18f2f4f589354a9b83a7ac3ba3b9495d6d'),
}
# repo, asset, brightness spread, normal spread, diffuse suffix
LAYERS = [
    ('asphalt', 'worn_asphalt', 0.11, 0.16, 'diff'),
    ('concrete', 'concrete_floor_02', 0.10, 0.10, 'diff'),
    ('metal', 'green_metal_rust', 0.08, 0.08, 'diff'),
    ('metal', 'rusty_metal_02', 0.15, 0.12, 'diff'),
    ('textile', 'hessian_230', 0.09, 0.14, 'diff'),
    ('wood', 'plywood', 0.11, 0.08, 'diff'),
    ('textile', 'leather_red_02', 0.08, 0.10, 'coll1'),
]
SKIES = ['kloofendal_48d_partly_cloudy_puresky', 'industrial_sunset_02_puresky', 'belfast_sunset_puresky']


def fetch(repo, path):
    name, sha = REPOS[repo]
    dst = os.path.join(CACHE, os.path.basename(path))
    if not os.path.exists(dst):
        os.makedirs(CACHE, exist_ok=True)
        subprocess.run(['curl', '-sSfL', '--retry', '3', '-o', dst + '.part',
                        f'https://raw.githubusercontent.com/zuujis-cc0/{name}/{sha}/{path}'], check=True)
        os.rename(dst + '.part', dst)
    return dst


def load(path, w, h, hdr=False):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vf', f'scale={w}:{h}:flags=area', '-f', 'rawvideo',
                          '-pix_fmt', 'gbrpf32le' if hdr else 'rgb24', '-'], capture_output=True, check=True).stdout
    if hdr:
        return np.frombuffer(raw, np.float32).reshape(3, h, w)[[2, 0, 1]].transpose(1, 2, 0).astype(float)
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3) / 255.0


def jpeg(a):
    a = np.ascontiguousarray(np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8))
    h, w, _ = a.shape
    return subprocess.run(['ffmpeg', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-i', '-',
                           '-frames:v', '1', '-pix_fmt', 'yuvj444p', '-q:v', '3', '-f', 'mjpeg', '-'],
                          input=a.tobytes(), capture_output=True, check=True).stdout


def blur(a, sigma):
    """Gaussian blur that wraps at the edges, so tiles stay seamless."""
    f = np.fft.fftfreq(a.shape[0])
    g = np.exp(-2 * (np.pi * sigma) ** 2 * (f[:, None] ** 2 + f[None, :] ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * g))


def norm(a, spread):
    a = a - a.mean()
    return a / max(a.std(), 1e-6) * spread


def layer(repo, asset, spread, nspread, diff):
    get = lambda s: load(fetch(repo, f'{asset}/1k/{asset}_{s}_1k.jpg'), N, N)
    d, n, arm = get(diff), get('nor_gl'), get('arm')
    lum = (d ** 2.2) @ LUM
    lum = np.log(lum + 0.01) + 0.5 * np.log(arm[..., 0] + 0.05)
    # Drop the broadest blotches, which give away the tiling.
    lum = lum - 0.6 * blur(lum, N / 8)
    b = norm(lum, spread)
    nx, ny = n[..., 0] - n[..., 0].mean(), n[..., 1] - n[..., 1].mean()
    k = nspread / max(np.sqrt((nx.var() + ny.var()) / 2), 1e-6)
    return np.stack([nx * k, ny * k, b], -1)


def camo(base):
    """Three-tone camouflage over the fabric weave."""
    rng = np.random.default_rng(11)
    field = lambda s: norm(blur(rng.standard_normal((N, N)), s), 1)
    a = field(26) + 0.35 * field(9)
    b = field(20) + 0.35 * field(8)
    tone = np.where(a > 0.45, -0.2, 0.0) + np.where(b > 0.7, 0.16, 0.0) + np.where(b < -1.0, -0.1, 0.0)
    tone = blur(tone, 1.2)
    out = base.copy()
    out[..., 2] = tone - tone.mean() + base[..., 2] * 0.6
    return out


def sky(asset):
    a = load(fetch('sky', f'{asset}/{asset}_1k.hdr'), SW, SH * 2, hdr=True)[:SH]
    lum = a @ LUM
    small = lum.reshape(SH // 8, 8, SW // 8, 8).mean((1, 3))
    az = ((np.unravel_index(small.argmax(), small.shape)[1]) + 0.5) / (SW // 8)
    # Clip the sun: the renderer adds its own.
    cap = np.median(lum) * 12
    a = a * np.minimum(1, cap / np.maximum(lum, 1e-6))[..., None]
    w = np.cos((1 - (np.arange(SH) + 0.5) / SH) * np.pi / 2)[:, None]
    a = a / ((a @ LUM * w).sum() / (w.sum() * SW))
    return az, np.sqrt(a / (1 + a))


layers = [layer(*l) for l in LAYERS]
layers.append(camo(layers[4]))
skies = [sky(s) for s in SKIES]
out = bytearray(b'BBTX' + struct.pack('<5I', N, len(layers), SW, SH, len(skies)))
out += struct.pack(f'<{len(skies)}f', *[az for az, _ in skies])
for img in [np.clip(l, -0.5, 0.5) + 0.5 for l in layers] + [s for _, s in skies]:
    blob = jpeg(img)
    out += struct.pack('<I', len(blob)) + blob
open(os.path.join(ROOT, 'App', 'Resources', 'textures.bin'), 'wb').write(out)
print(len(layers), 'layers', len(skies), 'skies', len(out) // 1024, 'KB')
