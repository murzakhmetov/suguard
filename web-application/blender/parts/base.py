"""Base plate of the new SuGuard case (the side against the wrist).

Pivot `part_base` sits at web y -6.15 (the plate centre); the plate spans local z
-0.75..0.75 (web y -6.9..-5.4), 42 x 42 with r 3 corners, like the TSX roundedPlate.
The MAX30102 window (16 x 14.4, r 1.2) is cut through with rounded edges.

Looks (photos 3_*): the face towards the wrist (Blender -Z) carries the same printed
low-poly triangle pattern as the lid (other seed); the inner face is plain printed black
(diagonal top-skin lines), edges show layer lines. Four small L-shaped locating corners
on the inner face key the plate into the cover (0.25 mm clearance to its inner walls,
clear of the port slot, the main board and the sensor).
"""

import math

import bpy  # noqa: F401  (must be imported before bmesh)
import bmesh

import common as C
from parts import cover as CV

T = C.CASE['baseTop'] - C.CASE['baseBottom']      # 1.5
HALF = C.CASE['size'] / 2.0
R_OUT = C.CASE['radius']
WIN = C.WINDOW                                      # 16 x 14.4, r 1.2
SEG = 12
SEG_WIN = 8

ROUND_TOP_OUT = 0.25       # meets the cover's 0.25 round: the seam reads as a fine groove
ROUND_BOT_OUT = 0.45       # wrist side
ROUND_WIN_TOP = 0.2
ROUND_WIN_BOT = 0.35

LOCATORS = True
LOC_CLEAR = 0.25           # gap to the cover's inner wall
LOC_T = 0.8                # wall thickness of the L
LOC_LEG = 5.0              # leg length
LOC_H = 1.2                # height above the plate
LOC_ROUND = 0.15

PATTERN_SEED = 11


def _weights_and_bevel(obj, classify, segments=3):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    lay = bm.edges.layers.float.get('bevel_weight_edge') or bm.edges.layers.float.new('bevel_weight_edge')
    for e in bm.edges:
        e[lay] = 0.0
        if len(e.link_faces) != 2:
            continue
        f1, f2 = e.link_faces
        if f1.normal.angle(f2.normal, 0.0) < math.radians(30):
            continue
        e[lay] = classify((e.verts[0].co + e.verts[1].co) / 2)
    bm.to_mesh(obj.data)
    bm.free()
    mod = obj.modifiers.new('bevel', 'BEVEL')
    mod.limit_method = 'WEIGHT'
    mod.width = 1.0
    mod.segments = segments
    mod.profile = 0.5
    mod.miter_outer = 'MITER_ARC'
    mod.use_clamp_overlap = True
    C.apply_modifiers(obj)


def build_plate(parent):
    z0, z1 = -T / 2, T / 2
    p_out = C.rounded_rect_points(2 * HALF, 2 * HALF, R_OUT, SEG)
    p_win = C.rounded_rect_points(WIN['w'], WIN['d'], WIN['r'], SEG)
    bm = bmesh.new()
    ob0, ob1 = CV._ring(bm, p_out, z0), CV._ring(bm, p_out, z1)
    wb0, wb1 = CV._ring(bm, p_win, z0), CV._ring(bm, p_win, z1)
    CV._bridge(bm, ob0, ob1)          # outer edge
    CV._bridge(bm, wb1, wb0)          # window wall
    CV._bridge(bm, ob1, wb1)          # top (inner) face, picture-frame quads
    CV._bridge(bm, wb0, ob0)          # bottom (wrist) face
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('base_plate')
    bm.to_mesh(me)
    bm.free()
    obj = C.mesh_object('base_plate', me, parent)

    def classify(mid):
        outer = abs(CV._sdf_rrect(mid.x, mid.y, HALF, R_OUT)) < 0.02
        top = mid.z > 0
        if outer:
            return ROUND_TOP_OUT if top else ROUND_BOT_OUT
        return ROUND_WIN_TOP if top else ROUND_WIN_BOT

    _weights_and_bevel(obj, classify, segments=3)
    return obj


def _locator_outline(sx, sy):
    """L-shaped outline in the (+, +) corner, mirrored by (sx, sy); CCW."""
    h = HALF - C.CASE['wall'] - LOC_CLEAR           # 18.75
    r = max(0.2, (C.CASE['radius'] - C.CASE['wall']) - LOC_CLEAR)   # 0.75
    c = h - r
    pts = [(h, h - LOC_LEG)]
    for i in range(SEG_WIN + 1):
        a = math.radians(90.0 * i / SEG_WIN)
        pts.append((c + r * math.cos(a), c + r * math.sin(a)))
    pts += [(h - LOC_LEG, h), (h - LOC_LEG, h - LOC_T), (h - LOC_T, h - LOC_T), (h - LOC_T, h - LOC_LEG)]
    pts = [(sx * x, sy * y) for x, y in pts]
    if sx * sy < 0:
        pts.reverse()
    return pts


def build_locators(parent):
    bm = bmesh.new()
    z0, z1 = T / 2 - 0.1, T / 2 + LOC_H
    for sx in (-1, 1):
        for sy in (-1, 1):
            pts = _locator_outline(sx, sy)
            ra, rb = CV._ring(bm, pts, z0), CV._ring(bm, pts, z1)
            CV._bridge(bm, ra, rb)
            bm.faces.new(rb)
            bm.faces.new(list(reversed(ra)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('base_locators')
    bm.to_mesh(me)
    bm.free()
    obj = C.mesh_object('base_locators', me, parent)
    _weights_and_bevel(obj, lambda mid: LOC_ROUND if mid.z > T / 2 else 0.0, segments=2)
    # also soften the vertical corners of the legs
    return obj


def build():
    root = C.new_part('base')
    pat = CV.make_print_pattern('base_bottom', seed=PATTERN_SEED, res=1024)
    tile = CV.make_layer_tile('base_body')
    m_bottom = CV.textured('m_base_bottom', pat, wrap=False)
    m_body = CV.textured('m_base_body', tile)

    plate = build_plate(root)
    parts = [plate]
    if LOCATORS:
        parts.append(build_locators(root))
    # one mesh for the whole plate (fewer draw calls)
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = plate
    if len(parts) > 1:
        bpy.ops.object.join()
    me = plate.data
    me.materials.clear()
    me.materials.append(m_bottom)
    me.materials.append(m_body)
    for p in me.polygons:
        is_bottom = p.normal.z < -0.9999 and p.center.z < -T / 2 + 1e-3
        p.material_index = 0 if is_bottom else 1
    CV.shell_uvs(plate, 0, mirror_lid=True, horiz_rot_deg=45.0)
    C.smooth_by_angle(plate, 35.0)
    return root
