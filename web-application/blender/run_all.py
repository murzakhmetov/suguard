"""Build every part module found in parts/, render the assembly (optionally exploded).

usage: .venv/bin/python run_all.py [views=iso,top,front,bottom] [exploded=0|1] [samples=40]
Exploded offsets follow stage 1 of the page (web units / 0.08 -> mm, web y -> Blender z).
"""
import importlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

views = sys.argv[1].split(',') if len(sys.argv) > 1 else ['iso', 'top', 'front', 'bottom']
exploded = len(sys.argv) > 2 and sys.argv[2] == '1'
samples = int(sys.argv[3]) if len(sys.argv) > 3 else 40
ORDER = ['cover', 'base', 'strap', 'battery', 'pcb', 'sensor']
# stage-1 offsets (web units): cover y 2.3 z -0.2, battery y 1.15, pcb y 0.2 z 0.05,
# sensor y -0.6 z 0.15, base (+strap) y -1.45 z -0.1
EXPLODE = {'cover': (0, 2.3, -0.2), 'battery': (0, 1.15, 0), 'pcb': (0, 0.2, 0.05),
           'sensor': (0, -0.6, 0.15), 'base': (0, -1.45, -0.1), 'strap': (0, -1.45, -0.1)}
common.reset_scene()
roots = []
for name in ORDER:
    path = os.path.join(common.ROOT, 'parts', f'{name}.py')
    if not os.path.exists(path):
        print('missing part', name)
        continue
    root = importlib.import_module(f'parts.{name}').build()
    if name == 'sensor':
        root.rotation_euler[0] = 3.141592653589793  # assembled: optics face the window (-Z)
    if exploded:
        dx, dy, dz = (v / 0.08 for v in EXPLODE[name])
        root.location += common.t2b(dx, dy, dz)
    roots.append(root)
    print('STATS', name, json.dumps(common.part_stats(root)))
tag = 'assembly_exploded' if exploded else 'assembly'
print('PREVIEWS', ' '.join(common.render_views(roots, tag, views, samples=samples)))
