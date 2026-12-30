"""Builds every mesh in the game. Run with Blender's Python:
    blender -b --python tools/build_models.py
or with the bpy module:  python tools/build_models.py

Optional: `build_models.py --only tank,hero* --out preview.bin` builds a subset.
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from meshkit import save
import models_soldiers, models_zombies, models_bosses, models_units, models_pickups, models_props, models_env
import models_enemies2, models_bosses2, models_weapons2, models_units2, models_desert

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]


def opt(k, d=None):
    return args[args.index(k) + 1] if k in args else d


only = opt('--only')
only = only.split(',') if only else None
out = opt('--out', os.path.join(ROOT, 'App', 'Resources', 'models.bin'))


def wanted(n):
    return only is None or any(n == k or (k.endswith('*') and n.startswith(k[:-1])) for k in only)


registry = []
for mod in (models_soldiers, models_zombies, models_bosses, models_units, models_pickups, models_props, models_env,
            models_enemies2, models_bosses2, models_weapons2, models_units2, models_desert):
    registry += mod.MODELS

models = []
t0 = time.time()
for name, build, ao in registry:
    if not wanted(name):
        continue
    m = build()
    assert m.name == name, (m.name, name)
    if ao:
        dist, rays, ground, strength = tuple(ao) + (12, True, 0.75)[len(ao) - 1:]
        m.bake_ao(dist, rays, strength, ground)
    models.append(m)
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
save(models, out)
print(f'built in {time.time() - t0:.1f}s')
