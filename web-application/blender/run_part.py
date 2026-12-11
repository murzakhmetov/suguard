"""Build one part module, print stats, export out/<part>.glb and render previews.

usage: .venv/bin/python run_part.py <part> [views=iso,top,front] [samples=40]
"""
import importlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

part = sys.argv[1]
views = sys.argv[2].split(',') if len(sys.argv) > 2 else ['iso', 'top', 'front']
samples = int(sys.argv[3]) if len(sys.argv) > 3 else 40
t0 = time.time()
common.reset_scene()
mod = importlib.import_module(f'parts.{part}')
root = mod.build()
print('STATS', json.dumps(common.part_stats(root)))
common.export_glb(os.path.join(common.OUT, f'{part}.glb'), [root])
paths = common.render_views([root], part, views, samples=samples)
print('PREVIEWS', ' '.join(paths))
print('TIME', round(time.time() - t0, 1), 's')
