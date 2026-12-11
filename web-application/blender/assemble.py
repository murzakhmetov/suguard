"""Builds all parts, joins each part into one mesh, exports the model.

usage: .venv/bin/python assemble.py [parts=cover,base,strap,battery,pcb,sensor]
                                    [out=out/suguard-bracelet.glb]
   or: blender -b --factory-startup -P assemble.py -- [parts] [out]

Each part keeps its pivot Empty `part_<name>` (assembled position) with ONE child mesh
`<name>` (one glTF primitive per material). `npm run optimize` then writes the web model.
"""
import importlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import bpy  # noqa: E402

# Inside Blender (`blender -b -P assemble.py -- ...`) the script's own arguments follow `--`.
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
names = argv[0].split(',') if len(argv) > 0 and argv[0] else \
    ['cover', 'base', 'strap', 'battery', 'pcb', 'sensor']
out_path = argv[1] if len(argv) > 1 else os.path.join(common.OUT, 'suguard-bracelet.glb')


def to_mesh_objects(root):
    """Converts curves/text under `root` to meshes and applies all modifiers."""
    for ob in list(root.children_recursive):
        if ob.type in {'CURVE', 'FONT', 'SURFACE'}:
            common.curve_to_mesh_object(ob)
    for ob in list(root.children_recursive):
        if ob.type == 'MESH' and ob.modifiers:
            common.apply_modifiers(ob)


def join_part(root, name):
    meshes = [o for o in root.children_recursive if o.type == 'MESH']
    if not meshes:
        return None
    me = bpy.data.meshes.new(name)
    # The parts' textures use the mesh's 'UVMap'; create it on the (empty) target first so
    # the joined UVs land in a layer that is active for rendering (the glTF exporter only
    # maps textures to the active render UV map).
    me.uv_layers.new(name='UVMap')
    target = bpy.data.objects.new(name, me)
    common.link(target, root)  # identity transform relative to the pivot
    bpy.context.view_layer.update()
    objs = [target] + meshes
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = target
    with bpy.context.temp_override(active_object=target, object=target,
                                   selected_objects=objs, selected_editable_objects=objs):
        bpy.ops.object.join()
    uvs = target.data.uv_layers
    if len(uvs) and not any(layer.active_render for layer in uvs):
        main = uvs.get('UVMap') or uvs[0]
        main.active = True
        main.active_render = True
    # Drop leftover empties under the pivot (their children were joined).
    for o in list(root.children_recursive):
        if o is not target and o.type == 'EMPTY':
            bpy.data.objects.remove(o)
    target.parent = root
    return target


common.reset_scene()
summary = {}
roots = []
for name in names:
    root = importlib.import_module(f'parts.{name}').build()
    to_mesh_objects(root)
    roots.append(root)
    bpy.context.view_layer.update()
    joined = join_part(root, name)
    summary[name] = common.part_stats(root)
    if joined is not None:
        # one glTF primitive per material slot that faces use
        summary[name]['primitives'] = len({p.material_index for p in joined.data.polygons})

# Closed meshes only need their front faces: single-sided materials render faster and
# fade more cleanly on the page. A material can opt out with the custom property
# `double_sided` (thin open sheets).
for mat in bpy.data.materials:
    mat.use_backface_culling = not bool(mat.get('double_sided', False))

common.export_glb(out_path, roots)
print('SUMMARY', json.dumps(summary, indent=1))
print('WROTE', out_path, os.path.getsize(out_path))
