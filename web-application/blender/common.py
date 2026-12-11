"""Shared conventions and helpers for the SuGuard bracelet model (Blender 5.3, bpy).

Units: 1 Blender unit = 1 mm. Blender is Z-up.
The web scene (three.js, Bracelet3DShowcase.tsx) is Y-up with +z towards the side face
with the USB-C port and the strap running along +-x. Map web (x, y, z) -> Blender
(x, -z, y) with t2b(). The glTF exporter maps Blender (x, y, z) -> glTF (x, z, -y), so a
point built with t2b() lands back on the web coordinates (in mm; the page scales by 0.08).

Every part is an Empty named `part_<name>` placed at HOME_WEB[name] (through t2b) with all of
its mesh objects parented to it, and its geometry is modelled around that pivot. The page
reads the assembled position of every part from these pivots and animates around them.
"""

import math
import os

import bpy  # noqa: I001  (bpy must be imported before mathutils)
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(ROOT, 'tex')
PREVIEWS = os.path.join(ROOT, 'previews')
OUT = os.path.join(ROOT, 'out')
FONTS = os.path.join(ROOT, 'fonts')
for _d in (TEX, OUT):
    os.makedirs(_d, exist_ok=True)


def font(name):
    """Path of a font in fonts/ (vendored, so the painted textures do not depend on the
    system). A missing file is an error: another font would silently change the textures."""
    path = os.path.join(FONTS, name)
    if not os.path.isfile(path):
        raise FileNotFoundError(f'font not found: {path}')
    return path


# --------------------------------------------------------------------------------------
# Dimensions in mm, web coordinates
# --------------------------------------------------------------------------------------
CASE = dict(size=42.0, radius=3.0, wall=2.0, baseBottom=-6.9, baseTop=-5.4, slotTop=0.4,
            notchTop=2.6, roofBottom=6.6, roofTop=8.1)
PORT_SLOT = (-12.0, 12.0)   # x range of the long slot in the port face (web +z face)
USB_NOTCH = (-4.4, 4.4)     # x range of the taller USB-C notch
BOARD = dict(w=26.5, d=32.0, t=1.0, y=-2.5, z=3.0)
SENSOR = dict(w=18.0, d=16.0, t=0.8, y=-5.0)
WINDOW = dict(w=16.0, d=14.4, r=1.2)
BATTERY = dict(w=20.0, t=5.0, l=30.0, y=3.95, z=-0.5)
BASE_CENTER_Y = (CASE['baseBottom'] + CASE['baseTop']) / 2.0
STRAP = dict(width=22.0, thickness=2.4)

# Web-space (x, y, z) mm pivot of each part (exported as part_<name>).
HOME_WEB = {
    'cover': (0.0, 0.0, 0.0),
    'base': (0.0, BASE_CENTER_Y, 0.0),
    'strap': (0.0, BASE_CENTER_Y, 0.0),
    'battery': (0.0, BATTERY['y'], BATTERY['z']),
    'pcb': (0.0, BOARD['y'], BOARD['z']),
    'sensor': (0.0, SENSOR['y'], 0.0),
}


def t2b(x, y, z):
    """Web (x, y-up, z-towards-ports) mm -> Blender (x, y, z-up) mm."""
    return Vector((x, -z, y))


def env_flag(name):
    """True when the environment variable is set to anything but '', '0', 'false' or 'no'."""
    return os.environ.get(name, '').strip().lower() not in ('', '0', 'false', 'no')


def render_threads(sc):
    """Cycles uses every CPU core; SUGUARD_THREADS=<n> limits it to n threads. The PCB AO
    bake gives the same pixels with any thread count."""
    n = int(os.environ.get('SUGUARD_THREADS', '0') or 0)
    if n > 0:
        sc.render.threads_mode = 'FIXED'
        sc.render.threads = n
    else:
        sc.render.threads_mode = 'AUTO'


# --------------------------------------------------------------------------------------
# Scene / part helpers
# --------------------------------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = 'MILLIMETERS'
    return sc


def new_part(name):
    """Creates the pivot Empty `part_<name>` at its HOME position (Blender coords)."""
    empty = bpy.data.objects.new(f'part_{name}', None)
    empty.empty_display_type = 'PLAIN_AXES'
    empty.empty_display_size = 5.0
    empty.location = t2b(*HOME_WEB[name])
    bpy.context.scene.collection.objects.link(empty)
    return empty


def link(obj, parent=None):
    """Links `obj` into the scene and parents it to `parent` keeping its local transform
    (obj.location etc. are then relative to the parent pivot)."""
    if obj.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
        obj.matrix_parent_inverse = Matrix.Identity(4)
    return obj


def mesh_object(name, me, parent=None, location=(0, 0, 0), rotation=(0, 0, 0)):
    obj = bpy.data.objects.new(name, me)
    obj.location = Vector(location)
    obj.rotation_euler = rotation
    return link(obj, parent)


def apply_modifiers(obj):
    """Bakes all modifiers of `obj` into its mesh."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    old = obj.data
    obj.modifiers.clear()
    obj.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return obj


def curve_to_mesh_object(curve_obj, name=None):
    """Converts a curve object into a new mesh object with the same transform/parent."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(curve_obj.evaluated_get(dg), depsgraph=dg)
    obj = bpy.data.objects.new(name or curve_obj.name, me)
    obj.matrix_world = curve_obj.matrix_world.copy()
    for m in curve_obj.data.materials:
        me.materials.append(m)
    link(obj)
    if curve_obj.parent is not None:
        mw = obj.matrix_world.copy()
        obj.parent = curve_obj.parent
        obj.matrix_world = mw
    cu = curve_obj.data
    bpy.data.objects.remove(curve_obj)
    if cu.users == 0:
        bpy.data.curves.remove(cu)
    return obj


def smooth_by_angle(obj, angle_deg=35.0, weighted=True):
    """Smooth shading with sharp edges above `angle_deg`, then face-area weighted normals so
    large flat faces stay flat next to small bevel faces (exported as split normals).
    Call it once, after all modifiers have been applied."""
    me = obj.data
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(angle_deg))
    if weighted:
        mod = obj.modifiers.new('wnormal', 'WEIGHTED_NORMAL')
        mod.mode = 'FACE_AREA'
        mod.weight = 50
        mod.keep_sharp = True
        apply_modifiers(obj)
    return obj


def boolean(obj, cutter, op='DIFFERENCE', apply=True, remove_cutter=True):
    mod = obj.modifiers.new('bool', 'BOOLEAN')
    mod.operation = op
    mod.object = cutter
    mod.solver = 'EXACT'
    if apply:
        apply_modifiers(obj)
        if remove_cutter:
            me = cutter.data
            bpy.data.objects.remove(cutter)
            if me is not None and getattr(me, 'users', 1) == 0:
                bpy.data.meshes.remove(me)
    return obj


def tri_count(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    n = sum(len(p.vertices) - 2 for p in me.polygons)
    ev.to_mesh_clear()
    return n


# --------------------------------------------------------------------------------------
# 2D outlines (Blender XY plane; for a web XZ outline use y = -z)
# --------------------------------------------------------------------------------------

def rounded_rect_points(w, d, r, seg=8, cx=0.0, cy=0.0):
    """CCW points of a rounded rectangle centred on (cx, cy) in the XY plane."""
    r = max(1e-4, min(r, w / 2 - 1e-4, d / 2 - 1e-4))
    pts = []
    corners = [(w / 2 - r, d / 2 - r, 0.0), (-w / 2 + r, d / 2 - r, 90.0),
               (-w / 2 + r, -d / 2 + r, 180.0), (w / 2 - r, -d / 2 + r, 270.0)]
    for (x, y, a0) in corners:
        for i in range(seg + 1):
            a = math.radians(a0 + 90.0 * i / seg)
            pts.append((cx + x + r * math.cos(a), cy + y + r * math.sin(a)))
    return pts


def circle_points(r, seg=24, cx=0.0, cy=0.0):
    return [(cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg))
            for i in range(seg)]


# --------------------------------------------------------------------------------------
# Materials (Principled BSDF only, so the glTF exporter maps them cleanly)
# --------------------------------------------------------------------------------------

def _principled(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    return nt, bsdf


def srgb(hex_color):
    """'#rrggbb' -> linear RGBA tuple for Blender inputs."""
    h = hex_color.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (lin[0], lin[1], lin[2], 1.0)


def material(name, color='#808080', rough=0.5, metal=0.0, coat=0.0, coat_rough=0.1,
             emission=None, emission_strength=0.0, transmission=0.0, alpha=1.0, ior=1.5,
             specular=0.5):
    """Get-or-create a plain Principled material (shared by name across parts)."""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    nt, b = _principled(mat)
    b.inputs['Base Color'].default_value = srgb(color) if isinstance(color, str) else color
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Coat Weight'].default_value = coat
    b.inputs['Coat Roughness'].default_value = coat_rough
    b.inputs['IOR'].default_value = ior
    b.inputs['Specular IOR Level'].default_value = specular
    if transmission > 0:
        b.inputs['Transmission Weight'].default_value = transmission
    if emission is not None:
        b.inputs['Emission Color'].default_value = srgb(emission) if isinstance(emission, str) else emission
        b.inputs['Emission Strength'].default_value = emission_strength
    if alpha < 1.0:
        b.inputs['Alpha'].default_value = alpha
        mat.surface_render_method = 'BLENDED'
    mat.diffuse_color = srgb(color) if isinstance(color, str) else color
    return mat


def load_image(path, non_color=False):
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = 'Non-Color' if non_color else 'sRGB'
    return img


def textured_material(name, base_color_png=None, orm_png=None, normal_png=None,
                      normal_strength=1.0, color='#808080', rough=0.5, metal=0.0, coat=0.0,
                      coat_rough=0.1, emission_png=None, emission_strength=1.0, alpha=1.0):
    """Principled material with optional textures.

    base_color_png: sRGB colour texture.
    orm_png: packed texture, G = roughness, B = metallic (R unused) -> glTF metallicRoughness.
    normal_png: tangent-space OpenGL-style normal map (Y up), Non-Color.
    All images use the mesh's 'UVMap'.
    """
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    nt, b = _principled(mat)
    nodes, links = nt.nodes, nt.links
    b.inputs['Base Color'].default_value = srgb(color)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Coat Weight'].default_value = coat
    b.inputs['Coat Roughness'].default_value = coat_rough
    x = -700
    if base_color_png:
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = load_image(base_color_png)
        tex.location = (x, 300)
        links.new(tex.outputs['Color'], b.inputs['Base Color'])
    if orm_png:
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = load_image(orm_png, non_color=True)
        tex.location = (x, 0)
        sep = nodes.new('ShaderNodeSeparateColor')
        sep.location = (x + 300, 0)
        links.new(tex.outputs['Color'], sep.inputs['Color'])
        links.new(sep.outputs['Green'], b.inputs['Roughness'])
        links.new(sep.outputs['Blue'], b.inputs['Metallic'])
    if normal_png:
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = load_image(normal_png, non_color=True)
        tex.location = (x, -300)
        nm = nodes.new('ShaderNodeNormalMap')
        nm.location = (x + 300, -300)
        nm.inputs['Strength'].default_value = normal_strength
        links.new(tex.outputs['Color'], nm.inputs['Color'])
        links.new(nm.outputs['Normal'], b.inputs['Normal'])
    if emission_png:
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = load_image(emission_png)
        tex.location = (x, -600)
        links.new(tex.outputs['Color'], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = emission_strength
    if alpha < 1.0:
        b.inputs['Alpha'].default_value = alpha
        mat.surface_render_method = 'BLENDED'
    return mat


# Shared electronics materials (same look on every board).
def mat_solder():
    return material('m_solder', '#c9ced6', rough=0.22, metal=1.0)


def mat_gold():
    return material('m_gold', '#d4a640', rough=0.25, metal=1.0)


def mat_chrome():
    return material('m_chrome', '#d9dde3', rough=0.18, metal=1.0)


def assign(obj, mat):
    if mat.name not in [m.name for m in obj.data.materials if m]:
        obj.data.materials.append(mat)
    idx = [m.name if m else None for m in obj.data.materials].index(mat.name)
    for p in obj.data.polygons:
        p.material_index = idx
    return obj


# --------------------------------------------------------------------------------------
# Preview rendering (Cycles, CPU) and test export
# --------------------------------------------------------------------------------------

VIEW_DIRS = {
    # Directions from the target towards the camera (Blender coords).
    'iso': (1.0, -1.25, 0.95),     # front-right-top; front = port face (-Y in Blender)
    'iso_back': (-1.0, 1.25, 0.95),
    'top': (0.0, -0.001, 1.0),
    'bottom': (0.0, -0.001, -1.0),
    'front': (0.0, -1.0, 0.15),     # looking at the port face
    'side': (1.0, 0.0, 0.15),       # looking along -X at the strap side
    'low': (0.9, -1.2, -0.35),
}


def _world_bounds(objs):
    pts = []
    for o in objs:
        if o.type not in {'MESH', 'CURVE'}:
            continue
        for c in o.bound_box:
            pts.append(o.matrix_world @ Vector(c))
    if not pts:
        return Vector((0, 0, 0)), 10.0
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return (mn + mx) / 2, (mx - mn).length / 2


def setup_studio(sc, strength=1.0):
    """Dark studio: soft key, rim and fill area lights + dim grey world."""
    for o in [o for o in sc.objects if o.name.startswith('_studio_')]:
        bpy.data.objects.remove(o)
    world = bpy.data.worlds.get('_studio_world') or bpy.data.worlds.new('_studio_world')
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (0.035, 0.038, 0.045, 1.0)
    bg.inputs['Strength'].default_value = 1.0
    sc.world = world
    lights = [
        ('_studio_key', (60, -80, 120), 9000 * strength, 70, (1.0, 0.98, 0.95)),
        ('_studio_rim', (-90, 70, 60), 6000 * strength, 60, (0.75, 0.95, 1.0)),
        ('_studio_fill', (-60, -110, 20), 2500 * strength, 90, (0.9, 0.93, 1.0)),
        ('_studio_under', (20, -40, -90), 1500 * strength, 80, (1.0, 1.0, 1.0)),
    ]
    for name, loc, energy, size, col in lights:
        ld = bpy.data.lights.new(name, 'AREA')
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        direction = -Vector(loc)
        lo.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(lo)


def render_views(objs, prefix, views=('iso',), res=(900, 640), samples=40, margin=1.15,
                 lens=70.0):
    """Renders `objs` (list of objects incl. children) from the named views into
    previews/<prefix>_<view>.png. Returns the list of written paths."""
    os.makedirs(PREVIEWS, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    render_threads(sc)
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    setup_studio(sc)
    cam_data = bpy.data.cameras.get('_studio_cam') or bpy.data.cameras.new('_studio_cam')
    cam_data.lens = lens
    cam_data.clip_start = 0.5
    cam_data.clip_end = 5000
    cam = bpy.data.objects.get('_studio_cam') or bpy.data.objects.new('_studio_cam', cam_data)
    if cam.name not in sc.collection.objects:
        sc.collection.objects.link(cam)
    sc.camera = cam
    allobjs = []
    for o in objs:
        allobjs.append(o)
        allobjs.extend(o.children_recursive)
    center, radius = _world_bounds(allobjs)
    fov = 2 * math.atan(cam_data.sensor_width / (2 * cam_data.lens))
    aspect = res[0] / res[1]
    vfov = 2 * math.atan(math.tan(fov / 2) / aspect) if aspect > 1 else fov
    dist = radius * margin / math.sin(min(fov, vfov) / 2)
    out = []
    for v in views:
        d = Vector(VIEW_DIRS[v]).normalized()
        cam.location = center + d * dist
        cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        path = os.path.join(PREVIEWS, f'{prefix}_{v}.png')
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        out.append(path)
    return out


def export_glb(path, roots, apply_modifiers_on_export=True):
    """Exports `roots` and their children to a GLB (no compression; done later)."""
    bpy.ops.object.select_all(action='DESELECT')
    for r in roots:
        r.select_set(True)
        for c in r.children_recursive:
            c.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format='GLB',
        use_selection=True,
        export_apply=apply_modifiers_on_export,
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_tangents=False,
        export_materials='EXPORT',
        export_image_format='AUTO',
        export_cameras=False,
        export_lights=False,
        export_extras=False,
    )
    return path


def part_stats(root):
    objs = [root] + list(root.children_recursive)
    tris = sum(tri_count(o) for o in objs if o.type == 'MESH')
    mats = sorted({m.name for o in objs if o.type == 'MESH' for m in o.data.materials if m})
    imgs = sorted({n.image.filepath for o in objs if o.type == 'MESH' for m in o.data.materials if m
                   for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image})
    center, radius = _world_bounds(objs)
    return dict(objects=len(objs) - 1, triangles=tris, materials=mats, images=imgs,
                center_blender=tuple(round(c, 2) for c in center), radius=round(radius, 2))
