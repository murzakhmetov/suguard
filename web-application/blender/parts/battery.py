"""Li-Po 502030 cell with its protection board (part_battery).

Pivot `part_battery` = web (0, 3.95, -0.5). Geometry follows the TSX batteryGroup; web
coordinates inside the group are mapped with W() to Blender local (x, -z, y):

* pouch 20 x 26 x 5 (web z -15..11, y -2.5..2.5): aluminium-laminate body (19.4 wide,
  plan corners r 1.2, soft 0.6 mm edges) + folded side seals (0.3) along the straight part
  of the long sides (they stop where the r 1.2 corners begin), flat top seal ("head") under
  the protection board;
* label printed on the top face as on the photographed cell: "-JX 502030 3.7V",
  "200mAh 0.74Wh", "+2026.08.15", CE and the bin symbol (texture atlas
  tex/battery_atlas_*.png, 1024 px);
* protection board 18 x 3.2 x 0.6 (web y 0.1..0.7, z 11.4..14.6) with DW01 + FS8205A
  (SOT-23-6), 0402 passives, nickel tabs from the cell, P+/P- pads with the leads;
* amber Kapton wrapped tightly round the head: 20.4 wide, from the tape edge on the cell
  (web z 9.9, 1.1 mm overlap) to the end (z 15.45), stepping down over the rounded head
  edge onto the protection board and the top seal (KAPTON_PROFILE). Alpha blending cannot
  filter colour, so the tape itself is a dark, glossy amber at alpha 0.5 and everything
  that always lies under it (protection board, its parts, top seal, the head end of the
  pouch, the tinned lead ends) is pre-tinted with the tape's two-pass transmission
  (KAPTON_FILTER): silver reads amber, black parts stay dark, as on the photo;
* red (VDD) and black (GND) silicone leads, d 1.1, routed like bent wires (LEADS): from the
  P+ / P- pads out through the tape's end face, down and back in a U of two 1.0 mm bends
  (exact arcs, so the insulation never folds; bend radius and clearance are asserted) to the
  TSX end points, tinned tips in the main-board pads padInBattery(6.8, 6.0) /
  padInBattery(6.8, 3.6).

The first half of this file holds small generic helpers (mesh builder, rounded boxes,
sweeps, SMD parts, gull-wing ICs, texture-atlas painter); parts/sensor.py imports them.
"""
import math
import os
import random

import bpy  # noqa: F401  (bpy before bmesh / mathutils)
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import common as C

# =======================================================================================
# Generic helpers (also used by parts/sensor.py)
# =======================================================================================


def W(x, y, z):
    """Web-local (x, y up, z towards the ports) -> Blender-local (x, -z, y)."""
    return Vector((x, -z, y))


FONT_MONO = C.font('DejaVuSansMono.ttf')
FONT_SANS = C.font('LiberationSans-Regular.ttf')
FONT_SANS_B = C.font('LiberationSans-Bold.ttf')


class MB:
    """Mesh builder: faces with material slots and per-corner UVs -> one mesh object.
    Primitives return the range of faces they added (for uv_map / uv_const)."""

    def __init__(self):
        self.v = []
        self.f = []
        self.m = []
        self.uv = []

    def vert(self, co):
        self.v.append((float(co[0]), float(co[1]), float(co[2])))
        return len(self.v) - 1

    def face(self, idx, mi=0):
        self.f.append(tuple(idx))
        self.m.append(mi)
        self.uv.append(None)
        return len(self.f) - 1

    def mark(self):
        return len(self.f)

    def faces_since(self, start):
        return range(start, len(self.f))

    def normal(self, fi):
        pts = [self.v[i] for i in self.f[fi]]
        nx = ny = nz = 0.0
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            nx += (a[1] - b[1]) * (a[2] + b[2])
            ny += (a[2] - b[2]) * (a[0] + b[0])
            nz += (a[0] - b[0]) * (a[1] + b[1])
        n = Vector((nx, ny, nz))
        return n.normalized() if n.length > 1e-12 else Vector((0, 0, 1))

    def uv_map(self, faces, fn):
        """fn(co, face_normal) -> (u, v) for every corner of `faces`."""
        for fi in faces:
            n = self.normal(fi)
            self.uv[fi] = [fn(Vector(self.v[i]), n) for i in self.f[fi]]

    def uv_const(self, faces, uv):
        for fi in faces:
            self.uv[fi] = [uv] * len(self.f[fi])

    def extend(self, other, mat=None):
        """Appends another builder, optionally transformed by a 4x4 matrix."""
        off = len(self.v)
        for co in other.v:
            self.v.append(tuple(mat @ Vector(co)) if mat is not None else co)
        start = len(self.f)
        for f, m, uv in zip(other.f, other.m, other.uv):
            self.f.append(tuple(i + off for i in f))
            self.m.append(m)
            self.uv.append(uv)
        return range(start, len(self.f))

    def build(self, name, mats, parent=None, smooth_angle=40.0, weighted=True,
              all_smooth=False, shading=True):
        """shading=False leaves normals alone (call finish_shading() later)."""
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in mats:
            me.materials.append(m)
        uvl = me.uv_layers.new(name='UVMap')
        uvs = np.zeros((len(me.loops), 2), np.float32)
        mis = np.zeros(len(me.polygons), np.int32)
        for k, (poly, mi, uv) in enumerate(zip(me.polygons, self.m, self.uv)):
            mis[k] = mi
            if uv is not None:
                uvs[poly.loop_start:poly.loop_start + poly.loop_total] = uv
            else:
                uvs[poly.loop_start:poly.loop_start + poly.loop_total] = (0.5, 0.5)
        me.polygons.foreach_set('material_index', mis)
        uvl.data.foreach_set('uv', uvs.ravel())
        me.update()
        obj = C.mesh_object(name, me, parent)
        if shading:
            finish_shading(obj, smooth_angle, weighted, all_smooth)
        return obj


def finish_shading(obj, smooth_angle=40.0, weighted=True, all_smooth=False):
    if all_smooth:
        obj.data.shade_smooth()
    else:
        C.smooth_by_angle(obj, smooth_angle, weighted=weighted)
    return obj


# ---------------------------------------------------------------------------------------
# Outlines and primitives (all faces outward, CCW)
# ---------------------------------------------------------------------------------------

def rr_points(w, d, r, seg=6, cx=0.0, cy=0.0):
    """CCW rounded rectangle; the vertex count does not depend on r."""
    r = max(0.0, min(r, w / 2, d / 2))
    pts = []
    corners = [(w / 2 - r, d / 2 - r, 0.0), (-w / 2 + r, d / 2 - r, 90.0),
               (-w / 2 + r, -d / 2 + r, 180.0), (w / 2 - r, -d / 2 + r, 270.0)]
    for (x, y, a0) in corners:
        for i in range(seg + 1):
            a = math.radians(a0 + 90.0 * i / seg)
            pts.append((cx + x + r * math.cos(a), cy + y + r * math.sin(a)))
    return pts


def rr_points4(w, h, radii, segs, cx=0.0, cy=0.0, edge_steps=(0, 0, 0, 0)):
    """CCW rounded rectangle with per-corner radii / segments (corners +x+y, -x+y, -x-y,
    +x-y) and extra points on the straight edges (top, left, bottom, right)."""
    base = [(w / 2, h / 2, 0.0), (-w / 2, h / 2, 90.0), (-w / 2, -h / 2, 180.0),
            (w / 2, -h / 2, 270.0)]
    arcs = []
    for (x, y, a0), r, n in zip(base, radii, segs):
        r = max(0.015, min(r, w / 2 - 1e-3, h / 2 - 1e-3))
        ccx = x - math.copysign(r, x)
        ccy = y - math.copysign(r, y)
        arcs.append([(cx + ccx + r * math.cos(math.radians(a0 + 90.0 * i / n)),
                      cy + ccy + r * math.sin(math.radians(a0 + 90.0 * i / n))) for i in range(n + 1)])
    pts = []
    for k in range(4):
        pts += arcs[k]
        a, b = arcs[k][-1], arcs[(k + 1) % 4][0]
        ns = edge_steps[k]
        for i in range(1, ns + 1):
            f = i / (ns + 1)
            pts.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
    return pts


def slab(mb, outline_at, z0, z1, re_top=0.0, re_bot=0.0, se=3, mi=0, mi_top=None,
         mi_bot=None, cap_top=True, cap_bot=True, mid_steps=0):
    """Prism from `outline_at(inset)` (CCW points, same count for every inset) with rounded
    top / bottom edges. Returns (faces, top_cap, bottom_cap)."""
    start = mb.mark()
    prof = []
    if re_bot > 0:
        for k in range(se + 1):
            t = math.radians(-90 + 90.0 * k / se)
            prof.append((re_bot * (1 - math.cos(t)), z0 + re_bot * (1 + math.sin(t))))
    else:
        prof.append((0.0, z0))
    za, zb = prof[-1][1], (z1 - re_top if re_top > 0 else z1)
    for k in range(1, mid_steps + 1):
        prof.append((0.0, za + (zb - za) * k / (mid_steps + 1)))
    if re_top > 0:
        for k in range(se + 1):
            t = math.radians(90.0 * k / se)
            prof.append((re_top * (1 - math.cos(t)), z1 - re_top + re_top * math.sin(t)))
    else:
        prof.append((0.0, z1))
    clean = [prof[0]]
    for p in prof[1:]:
        if abs(p[0] - clean[-1][0]) > 1e-7 or abs(p[1] - clean[-1][1]) > 1e-7:
            clean.append(p)
    rings = [[mb.vert((x, y, z)) for (x, y) in outline_at(d)] for (d, z) in clean]
    n = len(rings[0])
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            mb.face((a[i], a[j], b[j], b[i]), mi)
    top = bot = None
    if cap_top:
        top = mb.face(rings[-1], mi if mi_top is None else mi_top)
    if cap_bot:
        bot = mb.face(list(reversed(rings[0])), mi if mi_bot is None else mi_bot)
    return mb.faces_since(start), top, bot


def rr_slab(mb, w, d, z0, z1, r=0.2, re_top=0.0, re_bot=0.0, seg=6, se=3, cx=0.0, cy=0.0,
            **kw):
    def outline(inset):
        return rr_points(w - 2 * inset, d - 2 * inset, max(r - inset, 0.0), seg, cx, cy)
    return slab(mb, outline, z0, z1, re_top, re_bot, se, **kw)


def rounded_box(mb, sx, sy, sz, r, seg=2, c=(0.0, 0.0, 0.0), mi=0):
    """Box centred on c with every edge / corner rounded by r (spherified grid, `seg` arc
    segments per 90 degrees)."""
    r = max(1e-4, min(r, sx / 2, sy / 2, sz / 2))
    half = (sx / 2, sy / 2, sz / 2)
    inner = [h - r for h in half]
    nh = max(1, seg // 2)

    def coords(i, h):
        out = [-(i + r * math.tan(math.radians(45.0 * k / nh))) for k in range(nh, 0, -1)]
        out.append(-i)
        if i > 1e-6:
            out.append(i)
        out += [i + r * math.tan(math.radians(45.0 * k / nh)) for k in range(1, nh + 1)]
        out[0], out[-1] = -h, h
        return out

    cs = [coords(inner[a], half[a]) for a in range(3)]
    cache = {}
    start = mb.mark()

    def vid(p):
        q = [max(-inner[a], min(inner[a], p[a])) for a in range(3)]
        dv = Vector((p[0] - q[0], p[1] - q[1], p[2] - q[2]))
        pp = Vector(q) + (dv.normalized() * r if dv.length > 1e-9 else Vector((0, 0, 0)))
        key = (round(pp.x, 6), round(pp.y, 6), round(pp.z, 6))
        if key not in cache:
            cache[key] = mb.vert((pp.x + c[0], pp.y + c[1], pp.z + c[2]))
        return cache[key]

    for axis in range(3):
        for sign in (-1, 1):
            a1, a2 = (axis + 1) % 3, (axis + 2) % 3
            if sign < 0:
                a1, a2 = a2, a1
            grid = []
            for u in cs[a1]:
                row = []
                for v in cs[a2]:
                    p = [0.0, 0.0, 0.0]
                    p[axis] = sign * half[axis]
                    p[a1], p[a2] = u, v
                    row.append(vid(p))
                grid.append(row)
            for i in range(len(cs[a1]) - 1):
                for j in range(len(cs[a2]) - 1):
                    q = (grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1])
                    uq = tuple(dict.fromkeys(q))
                    if len(uq) >= 3:
                        mb.face(uq, mi)
    return mb.faces_since(start)


def cylinder(mb, r, z0, z1, seg=12, cx=0.0, cy=0.0, mi=0, cap_top=True, cap_bot=True,
             r_top=None):
    start = mb.mark()
    rt = r if r_top is None else r_top
    ang = [2 * math.pi * i / seg for i in range(seg)]
    b = [mb.vert((cx + r * math.cos(a), cy + r * math.sin(a), z0)) for a in ang]
    t = [mb.vert((cx + rt * math.cos(a), cy + rt * math.sin(a), z1)) for a in ang]
    for i in range(seg):
        j = (i + 1) % seg
        mb.face((b[i], b[j], t[j], t[i]), mi)
    if cap_top:
        mb.face(t, mi)
    if cap_bot:
        mb.face(list(reversed(b)), mi)
    return mb.faces_since(start)


def dome(mb, rx, ry, h, nseg=12, nring=4, cx=0.0, cy=0.0, z0=0.0, mi=0, power=1.0,
         seed=None, wobble=0.0, angle0=0.0):
    """Ellipsoidal solder dome standing on z0 (open bottom). power < 1: fuller top."""
    rnd = random.Random(seed) if seed is not None else None
    start = mb.mark()
    rings = []
    for k in range(nring):
        a = (math.pi / 2) * k / nring
        rr, zz = math.cos(a), math.sin(a) ** power
        ring = []
        for i in range(nseg):
            t = angle0 + 2 * math.pi * i / nseg
            w = 1.0 + (rnd.uniform(-wobble, wobble) if (rnd and k > 0) else 0.0)
            ring.append(mb.vert((cx + rx * rr * math.cos(t) * w, cy + ry * rr * math.sin(t) * w,
                                 z0 + h * zz)))
        rings.append(ring)
    top = mb.vert((cx, cy, z0 + h))
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(nseg):
            j = (i + 1) % nseg
            mb.face((a[i], a[j], b[j], b[i]), mi)
    last = rings[-1]
    for i in range(nseg):
        mb.face((last[i], last[(i + 1) % nseg], top), mi)
    return mb.faces_since(start)


def frames_along(pts, up_hint=Vector((0, 0, 1))):
    """Parallel-transport frames (tangent, normal, binormal) along a polyline."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    tans = []
    for i in range(n):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, n - 1)]
        tans.append((b - a).normalized())
    nrm = up_hint.cross(tans[0])
    if nrm.length < 1e-6:
        nrm = Vector((1, 0, 0)).cross(tans[0])
    nrm.normalize()
    out = []
    for i in range(n):
        if i > 0:
            axis = tans[i - 1].cross(tans[i])
            if axis.length > 1e-9:
                nrm = Matrix.Rotation(tans[i - 1].angle(tans[i]), 3, axis.normalized()) @ nrm
            nrm = (nrm - tans[i] * nrm.dot(tans[i])).normalized()
        out.append((tans[i], nrm, tans[i].cross(nrm)))
    return pts, out


def sweep_circle(mb, pts, radius, seg=10, mi=0, cap0=True, cap1=True, mi_cap=None,
                 up_hint=Vector((0, 0, 1))):
    """Round tube along a polyline; `radius` is a float or one value per point."""
    pts, fr = frames_along(pts, up_hint)
    rads = radius if isinstance(radius, (list, tuple)) else [radius] * len(pts)
    start = mb.mark()
    rings = []
    for p, (t, nn, bb), r in zip(pts, fr, rads):
        rings.append([mb.vert(p + (nn * math.cos(2 * math.pi * i / seg) +
                                   bb * math.sin(2 * math.pi * i / seg)) * r) for i in range(seg)])
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            mb.face((a[i], a[j], b[j], b[i]), mi)
    mc = mi if mi_cap is None else mi_cap
    if cap0:
        mb.face(list(reversed(rings[0])), mc)
    if cap1:
        mb.face(rings[-1], mc)
    return mb.faces_since(start)


def sweep_rect(mb, pts, side, w, t, mi=0, caps=True):
    """Flat strip (w wide along `side`, t thick) along a polyline bending about `side`
    (gull-wing leads, folded tabs). Thickness kept constant through the bends."""
    pts = [Vector(p) for p in pts]
    side = Vector(side).normalized()
    start = mb.mark()
    n = len(pts)
    segs = [(pts[i + 1] - pts[i]).normalized() for i in range(n - 1)]
    rings = []
    for i in range(n):
        if i == 0:
            tg = segs[0]
        elif i == n - 1:
            tg = segs[-1]
        else:
            tg = (segs[i - 1] + segs[i]).normalized()
        up = side.cross(tg).normalized()
        if 0 < i < n - 1:
            cosh = max(0.35, up.dot(side.cross(segs[i - 1]).normalized()))
        else:
            cosh = 1.0
        hw, ht = w / 2, t / 2 / cosh
        rings.append([mb.vert(pts[i] + side * sx * hw + up * sy * ht)
                      for (sx, sy) in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(4):
            j = (i + 1) % 4
            mb.face((a[i], b[i], b[j], a[j]), mi)
    if caps:
        mb.face(rings[0], mi)
        mb.face(list(reversed(rings[-1])), mi)
    return mb.faces_since(start)


def fillet_polyline(corners, radii, step=0.3, max_turn_deg=10.0):
    """A bent wire: the polyline through `corners` with every interior corner rounded by a
    circular arc of radius radii[i - 1], tangent to both legs. Straight runs are sampled every
    <= step, arcs every <= max_turn_deg and <= step, so the points double as sweep rings and
    the bend radius is exact. Raises if two arcs do not fit on the leg between them."""
    P = [Vector(p) for p in corners]
    n = len(P)
    if len(radii) != n - 2:
        raise ValueError('fillet_polyline: one radius per interior corner')
    tang = [0.0] * n                          # tangent length of each corner's arc
    for i in range(1, n - 1):
        d1, d2 = (P[i] - P[i - 1]).normalized(), (P[i + 1] - P[i]).normalized()
        tang[i] = radii[i - 1] * math.tan(d1.angle(d2) / 2)
    for i in range(n - 1):
        if tang[i] + tang[i + 1] > (P[i + 1] - P[i]).length + 1e-9:
            raise ValueError(f'fillet_polyline: the arcs at corners {i} and {i + 1} overlap')
    out = [P[0]]

    def line_to(q):
        a = out[-1]
        L = (q - a).length
        if L < 1e-6:
            return
        k = max(1, int(math.ceil(L / step - 1e-9)))
        out.extend(a.lerp(q, j / k) for j in range(1, k + 1))

    for i in range(1, n - 1):
        d1, d2 = (P[i] - P[i - 1]).normalized(), (P[i + 1] - P[i]).normalized()
        th = d1.angle(d2)
        t1 = P[i] - d1 * tang[i]
        line_to(t1)
        if th < 1e-6:
            continue
        axis = d1.cross(d2).normalized()
        centre = t1 + axis.cross(d1) * radii[i - 1]
        k = max(1, int(math.ceil(th / math.radians(max_turn_deg))),
                int(math.ceil(th * radii[i - 1] / step)))
        out.extend(centre + Matrix.Rotation(th * j / k, 3, axis) @ (t1 - centre)
                   for j in range(1, k + 1))
    line_to(P[-1])
    return out


def min_bend_radius(pts, s0=0.0, s1=0.0):
    """Smallest circumradius of three consecutive vertices of a polyline sampled on its arcs
    (= the bend radius) between arc length s0 and s1 before the end. Returns (R, point)."""
    total = polyline_length(pts)
    best = (float('inf'), None)
    s = 0.0
    for a, b, c in zip(pts[:-2], pts[1:-1], pts[2:]):
        a, b, c = Vector(a), Vector(b), Vector(c)
        s += (b - a).length
        cr = (b - a).cross(c - a).length
        if not (s0 <= s <= total - s1) or cr < 1e-12:
            continue
        R = (b - a).length * (c - b).length * (a - c).length / (2 * cr)
        if R < best[0]:
            best = (R, b)
    return best


def cut_polyline(pts, s0, s1):
    """Part of a polyline between arc lengths s0 and s1, keeping its own vertices (unlike
    sub_polyline, which resamples uniformly)."""
    out = [point_at(pts, s0)]
    acc = 0.0
    for a, b in zip(pts[:-1], pts[1:]):
        acc += (Vector(b) - Vector(a)).length
        if s0 + 1e-6 < acc < s1 - 1e-6:
            out.append(Vector(b))
    out.append(point_at(pts, s1))
    return out


def polyline_length(pts):
    return sum((Vector(b) - Vector(a)).length for a, b in zip(pts[:-1], pts[1:]))


def point_at(pts, s):
    """Point at arc length s of a polyline."""
    acc = 0.0
    for a, b in zip(pts[:-1], pts[1:]):
        a, b = Vector(a), Vector(b)
        L = (b - a).length
        if acc + L >= s:
            return a.lerp(b, (s - acc) / max(L, 1e-9))
        acc += L
    return Vector(pts[-1])


def sub_polyline(pts, s0, s1, step):
    """Uniformly resampled part of a polyline between arc lengths s0 and s1."""
    n = max(2, int(math.ceil((s1 - s0) / step)) + 1)
    return [point_at(pts, s0 + (s1 - s0) * i / (n - 1)) for i in range(n)]


# ---------------------------------------------------------------------------------------
# Components (local frame: board surface at z0, Blender axes)
# ---------------------------------------------------------------------------------------

def chip_passive(mb, L, Wd, H, mi_body, mi_term, mi_solder, along_y=False, c=(0, 0),
                 z0=0.0, fillet=True, uv_body=None, uv_term=None, uv_solder=None):
    """0402 / 0603 chip resistor or capacitor: ceramic body, tinned end caps and concave
    solder fillets on the pads. Length along x (or y with along_y)."""
    sub = MB()
    tl = L * 0.2
    gap = 0.03
    body = rounded_box(sub, L - 2 * tl + 0.04, Wd * 0.97, H * 0.97, min(0.05, H * 0.12), 2,
                       c=(0, 0, gap + H * 0.97 / 2), mi=mi_body)
    if uv_body:
        sub.uv_map(body, uv_body)
    terms = []
    for s in (-1, 1):
        terms += list(rounded_box(sub, tl, Wd, H, min(0.07, H * 0.16), 2,
                                  c=(s * (L / 2 - tl / 2), 0, gap + H / 2), mi=mi_term))
        if not fillet:
            continue
        nf = 4
        prof = []
        for k in range(nf + 1):
            a = math.radians(90.0 * k / nf)
            prof.append((0.24 * L * (1 - math.sin(a)), 0.6 * H * (1 - math.cos(a))))
        ex = L / 2 - 0.005
        hw = Wd * 0.46
        ring_l = [sub.vert((s * (ex + x), -hw, z + 0.004)) for (x, z) in prof]
        ring_r = [sub.vert((s * (ex + x), hw, z + 0.004)) for (x, z) in prof]
        inner_l = sub.vert((s * (ex - 0.03), -hw, 0.004))
        inner_r = sub.vert((s * (ex - 0.03), hw, 0.004))
        f0 = sub.mark()
        for k in range(nf):
            q = (ring_l[k], ring_l[k + 1], ring_r[k + 1], ring_r[k])
            sub.face(tuple(reversed(q)) if s > 0 else q, mi_solder)
        side_l = [inner_l] + ring_l
        side_r = [inner_r] + ring_r
        sub.face(side_l if s > 0 else list(reversed(side_l)), mi_solder)
        sub.face(list(reversed(side_r)) if s > 0 else side_r, mi_solder)
        if uv_solder:
            sub.uv_const(sub.faces_since(f0), uv_solder)
    if uv_term:
        sub.uv_map(terms, uv_term)
    m = Matrix.Translation((c[0], c[1], z0))
    if along_y:
        m = m @ Matrix.Rotation(math.pi / 2, 4, 'Z')
    return mb.extend(sub, m)


def gullwing_ic(mb, w, d, h, n_front, n_back, mi_body, mi_lead, c=(0, 0), z0=0.0, rot=0.0,
                pitch=0.95, lead_w=0.4, lead_t=0.13, standoff=0.08, reach=0.55, foot=0.42,
                uv_body=None, uv_lead=None, r_body=0.08, body_seg=2):
    """SOT-23 / SOIC style package: body w (x) x d (y) x h on z0, gull-wing leads leaving
    along -y (n_front) and +y (n_back), rotated by `rot` about z."""
    sub = MB()
    body = rounded_box(sub, w, d, h, r_body, body_seg, c=(0, 0, standoff + h / 2), mi=mi_body)
    if uv_body:
        sub.uv_map(body, uv_body)
    zc = standoff + h * 0.4
    leads = []
    for count, side in ((n_front, -1), (n_back, 1)):
        for i in range(count):
            if count == 1:
                x = 0.0
            elif count == 2:
                x = (i - 0.5) * 2 * pitch
            else:
                x = (i - (count - 1) / 2) * pitch
            e = d / 2
            pts = [(x, side * (e - 0.06), zc), (x, side * (e + 0.1), zc),
                   (x, side * (e + 0.2), zc - 0.07),
                   (x, side * (e + reach - foot), lead_t / 2 + 0.05),
                   (x, side * (e + reach - foot + 0.1), lead_t / 2),
                   (x, side * (e + reach), lead_t / 2)]
            leads += list(sweep_rect(sub, pts, (1, 0, 0), lead_w, lead_t, mi=mi_lead))
    if uv_lead:
        sub.uv_const(leads, uv_lead)
    m = Matrix.Translation((c[0], c[1], z0)) @ Matrix.Rotation(rot, 4, 'Z')
    return mb.extend(sub, m)


# ---------------------------------------------------------------------------------------
# Texture atlas painter (PIL + numpy, supersampled masks)
# ---------------------------------------------------------------------------------------

def hexc(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


class Atlas:
    """Layers: col (sRGB 0..1), rough, metal, height (mm)."""

    def __init__(self, w, h, ss=3):
        self.w, self.h, self.ss = w, h, ss
        self.col = np.zeros((h, w, 3))
        self.rough = np.full((h, w), 0.5)
        self.metal = np.zeros((h, w))
        self.height = np.zeros((h, w))

    def new_mask(self):
        img = Image.new('L', (self.w * self.ss, self.h * self.ss), 0)
        return img, ImageDraw.Draw(img)

    def finish_mask(self, img):
        return np.asarray(img.resize((self.w, self.h), Image.BOX), float) / 255.0

    def paint(self, m, col=None, rough=None, metal=None, height=None, add_height=False):
        if col is not None:
            c = hexc(col) if isinstance(col, str) else np.asarray(col, float)
            if c.ndim == 1:
                c = c[None, None, :]
            self.col = self.col * (1 - m[..., None]) + c * m[..., None]
        if rough is not None:
            self.rough = self.rough * (1 - m) + np.asarray(rough) * m
        if metal is not None:
            self.metal = self.metal * (1 - m) + np.asarray(metal) * m
        if height is not None:
            if add_height:
                self.height = self.height + np.asarray(height) * m
            else:
                self.height = self.height * (1 - m) + np.asarray(height) * m

    def save(self, base_path, orm_path, nrm_path=None, px_per_mm=40.0, nrm_strength=1.0):
        Image.fromarray((np.clip(self.col, 0, 1) * 255 + 0.5).astype(np.uint8)).save(base_path)
        orm = np.zeros((self.h, self.w, 3))
        orm[..., 0] = 1.0
        orm[..., 1] = np.clip(self.rough, 0.03, 1)
        orm[..., 2] = np.clip(self.metal, 0, 1)
        Image.fromarray((orm * 255 + 0.5).astype(np.uint8)).save(orm_path)
        if nrm_path:
            Image.fromarray(height_to_normal(self.height, px_per_mm, nrm_strength)).save(nrm_path)


def height_to_normal(hmm, px_per_mm, strength=1.0):
    """Height (mm) -> OpenGL-style (green up) tangent-space normal map (uint8 RGB)."""
    dy, dx = np.gradient(hmm)                 # rows grow downwards = v decreases
    nx = -dx * px_per_mm * strength
    ny = dy * px_per_mm * strength
    ln = np.sqrt(nx * nx + ny * ny + 1.0)
    n = np.stack([nx / ln, ny / ln, 1.0 / ln], -1)
    return ((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)


def text_tile(s, px_size, font, spacing_px=0.0):
    """Cropped 'L' image of a text string (white on black)."""
    f = ImageFont.truetype(font, max(4, int(round(px_size))))
    widths = [f.getlength(ch) for ch in s]
    tw = sum(widths) + spacing_px * max(0, len(s) - 1)
    asc, desc = f.getmetrics()
    tile = Image.new('L', (int(tw + px_size * 2), int(asc + desc + px_size)), 0)
    td = ImageDraw.Draw(tile)
    x = px_size
    if spacing_px:
        for ch, wch in zip(s, widths):
            td.text((x, px_size / 2), ch, font=f, fill=255)
            x += wch + spacing_px
    else:
        td.text((x, px_size / 2), s, font=f, fill=255)
    bb = tile.getbbox()
    return tile.crop(bb) if bb else tile


class Region:
    """Maps a mm rectangle (x0..x1, y0..y1; y up) onto an atlas pixel rectangle
    (px0, py0 = top-left, pw x ph). rot90: mm x runs down the rows, mm y along the columns.
    Drawing uses the supersampling factor ss of the masks it draws into."""

    def __init__(self, aw, ah, x0, x1, y0, y1, px0, py0, pw, ph, rot90=False, ss=1):
        self.aw, self.ah, self.ss = aw, ah, ss
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1
        self.px0, self.py0, self.pw, self.ph = px0, py0, pw, ph
        self.rot90 = rot90

    def pix(self, x, y, s=None):
        s = self.ss if s is None else s
        fx = (x - self.x0) / (self.x1 - self.x0)
        fy = (y - self.y0) / (self.y1 - self.y0)
        if self.rot90:
            return ((self.px0 + fy * self.pw) * s, (self.py0 + fx * self.ph) * s)
        return ((self.px0 + fx * self.pw) * s, (self.py0 + (1 - fy) * self.ph) * s)

    def k(self, s=None):
        """pixels per mm (mm x direction)."""
        s = self.ss if s is None else s
        if self.rot90:
            return self.ph / (self.x1 - self.x0) * s
        return self.pw / (self.x1 - self.x0) * s

    def uv(self, x, y):
        col, row = self.pix(x, y, 1)
        return (col / self.aw, 1.0 - row / self.ah)

    def uv_fn(self):
        return lambda co, n: self.uv(co[0], co[1])

    def fill(self, d):
        s = self.ss
        d.rectangle([self.px0 * s, self.py0 * s, (self.px0 + self.pw) * s - 1,
                     (self.py0 + self.ph) * s - 1], fill=255)

    def rect(self, d, x0, y0, x1, y1, r=0.0, fill=255):
        a, b = self.pix(x0, y0), self.pix(x1, y1)
        box = [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]
        if r > 0:
            d.rounded_rectangle(box, radius=r * self.k(), fill=fill)
        else:
            d.rectangle(box, fill=fill)

    def circle(self, d, x, y, r, fill=255):
        cx, cy = self.pix(x, y)
        rr = r * self.k()
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=fill)

    def stadium(self, d, x, y, w, h, fill=255):
        """Slot outline centred on (x, y): w along mm x, h along mm y."""
        r = min(w, h) / 2
        self.rect(d, x - w / 2, y - h / 2, x + w / 2, y + h / 2, r=r, fill=fill)

    def line(self, d, pts, width, fill=255, round_caps=True):
        pp = [self.pix(x, y) for (x, y) in pts]
        wpx = max(1, int(round(width * self.k())))
        d.line(pp, fill=fill, width=wpx, joint='curve')
        if round_caps:
            for p in (pp[0], pp[-1]):
                rr = wpx / 2
                d.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=fill)

    def outline_rect(self, d, x0, y0, x1, y1, width, fill=255):
        self.line(d, [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], width, fill)

    def text(self, img, s, x, y, size_mm, font, rot=0.0, anchor='c', spacing_mm=0.0):
        """Text of em size `size_mm` at mm (x, y), rotated `rot` degrees CCW in the mm
        frame. anchor 'c' = centre, 'start' = the string begins at (x, y)."""
        tile = text_tile(s, size_mm * self.k(), font, spacing_mm * self.k())
        total = rot + (-90.0 if self.rot90 else 0.0)
        if anchor == 'start':
            # pad on the left so that the tile centre sits on the string start
            pad = Image.new('L', (tile.width * 2, tile.height), 0)
            pad.paste(tile, (tile.width, 0))
            tile = pad
        if total % 360:
            tile = tile.rotate(total, resample=Image.BICUBIC, expand=True)
        cx, cy = self.pix(x, y)
        img.paste(255, (int(round(cx - tile.width / 2)), int(round(cy - tile.height / 2))), tile)


def smooth_noise(shape, cells, seed, octaves=3):
    """Deterministic smooth value noise in about [-1, 1] (cells = (rows, cols))."""
    rng = np.random.RandomState(seed)
    h, w = shape
    out = np.zeros(shape)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        cy, cx = max(2, int(cells[0] * 2 ** o)), max(2, int(cells[1] * 2 ** o))
        g = rng.uniform(-1, 1, (cy + 1, cx + 1)).astype(np.float32)
        img = Image.fromarray(g).resize((w, h), Image.BICUBIC)
        out += amp * np.asarray(img, float)
        tot += amp
        amp *= 0.5
    return out / tot


def blur(a, r):
    if r <= 0:
        return a
    return np.asarray(Image.fromarray(a.astype(np.float32)).filter(ImageFilter.GaussianBlur(r)),
                      float)


# =======================================================================================
# Battery
# =======================================================================================

BAT = C.BATTERY
POUCH_LEN = BAT['l'] - 4.0                    # 26
POUCH_Z0 = -BAT['l'] / 2                      # web z -15 (far end)
POUCH_Z1 = POUCH_Z0 + POUCH_LEN               # web z 11 (head end)
BODY_W = 19.4                                 # + 2 x 0.3 folded side seals = 20
SEAL_T = 0.3
PCM_Z = BAT['l'] / 2 - 2.0                    # 13 (web)
PCM = dict(w=BAT['w'] - 2.0, d=3.2, t=0.6, y0=0.1)
KAPTON = dict(w=BAT['w'] + 0.4)              # length / thickness: see KAPTON_PROFILE
KAPTON_RE, KAPTON_SE = 0.2, 3                 # rounding of the folded tape edges (x ends)
KAPTON_EDGE_Y = -9.9                          # Blender y of the tape edge on the cell
# Two-pass (in and out) transmission of the amber tape, linear RGB: applied to the base
# colour of everything that always lies under it. Broad-band reflectors (foil, gold,
# nickel, white print) get KAPTON_FILTER. The green solder mask reflects a narrow band
# around 530 nm that the tape mostly blocks, and its adhesive scatters, so on the photo
# the board reads brown: green areas get their luminance times KAPTON_FILTER_GREEN.
# Alpha blending also scales what lies under the tape by (1 - alpha), which a real film
# does not do: KAPTON_GAIN makes up for part of that.
KAPTON_FILTER = np.array([0.92, 0.6, 0.06])
KAPTON_FILTER_GREEN = np.array([0.9, 0.32, 0.02])
KAPTON_GAIN = 1.4
LEAD_R = 0.55
TEX_PX = 1024

# Protection board layout: x positions (Blender = web x); rows are on the board centre line.
DW01_X = -3.6
FS8205_X = 0.9
LEAD_X = (3.2, 5.4)                           # P+ (red), P- (black): x of the TSX leads
PCM_PASSIVES = [(-6.3, False, 'cap'), (-1.25, True, 'res'), (6.9, True, 'cap')]

# Atlas (1024 x 1024): A = pouch top (label), swatch column, P = protection board top.
# The 'foil' swatch is a strip whose rows follow Blender y (FOIL_Y, see foil_uv()), so the
# pouch faces that reach under the tape carry the pre-tint exactly up to the tape edge.
# Swatches ending in '_t' and the P region always lie under the tape (pre-tinted).
A_COLS = 768
SW_COL0, SW_COLS = 768, 128
P_COL0, P_COLS = 896, 128
P_ROWS = 920
FOIL_Y = (-16.0, 16.0)
SWATCH = {'foil': (0, 512), 'foil_edge': (512, 576), 'foil_edge_t': (576, 640),
          'nickel_t': (640, 704), 'cap_t': (704, 768), 'res_t': (768, 832),
          'green_t': (832, 896), 'solder_t': (896, 960), 'ic_t': (960, 1024)}


def tex(name):
    return os.path.join(C.TEX, name)


def pad_in_battery(pad_x, pad_z):
    """TSX padInBattery(): a main-board pad seen from the battery group (web, mm)."""
    B = C.BOARD
    return (pad_x, B['y'] + B['t'] / 2 - BAT['y'] + 0.4, B['z'] + pad_z - BAT['z'])


def regions(ss=1):
    """Atlas regions; mm frames are Blender-local (x, y)."""
    top = Region(TEX_PX, TEX_PX, -BODY_W / 2, BODY_W / 2, -POUCH_Z1, -POUCH_Z0,
                 0, 0, A_COLS, TEX_PX, ss=ss)
    pcm = Region(TEX_PX, TEX_PX, -PCM['w'] / 2, PCM['w'] / 2, -(PCM_Z + PCM['d'] / 2),
                 -(PCM_Z - PCM['d'] / 2), P_COL0, 0, P_COLS, P_ROWS, rot90=True, ss=ss)
    return top, pcm


def swatch_uv(name):
    r0, r1 = SWATCH[name]
    return ((SW_COL0 + SW_COLS / 2) / TEX_PX, 1.0 - ((r0 + r1) / 2) / TEX_PX)


def foil_uv(y):
    """UV on the 'foil' strip for Blender-local y (its rows follow y)."""
    r0, r1 = SWATCH['foil']
    f = (y - FOIL_Y[0]) / (FOIL_Y[1] - FOIL_Y[0])
    return ((SW_COL0 + SW_COLS / 2) / TEX_PX, 1.0 - (r0 + f * (r1 - r0)) / TEX_PX)


def srgb_to_lin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.clip(np.asarray(c, float), 0.0, None)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def under_tape(y, soft=0.04):
    """1 where Blender-local y lies under the tape (head side of its edge on the cell), with
    a soft step that ends just inside the edge."""
    edge = KAPTON_EDGE_Y - 0.03
    return np.clip((edge - np.asarray(y, float)) / soft + 0.5, 0.0, 1.0)


def paint_atlas():
    a = Atlas(TEX_PX, TEX_PX, ss=3)
    ra, rp = regions(a.ss)
    h, w = a.h, a.w
    yy, xx = np.mgrid[0:h, 0:w]
    foil = hexc('#d0d5db')

    # --- aluminium laminate: faint lengthwise streaks, soft mottling
    streak = smooth_noise((h, w), (2, 110), seed=11, octaves=2)
    mott = smooth_noise((h, w), (6, 5), seed=12, octaves=3)
    a.col[:] = foil[None, None, :] * (1.0 + 0.02 * streak + 0.03 * mott)[..., None]
    a.rough[:] = 0.33 + 0.05 * mott + 0.025 * streak
    a.metal[:] = 0.8

    # --- top face relief: slight pillow + gentle waviness (normal map only)
    fx = (xx - A_COLS / 2) / (A_COLS / 2)
    fy = (yy - TEX_PX / 2) / (TEX_PX / 2)
    pillow = (1 - np.clip(np.abs(fx), 0, 1) ** 4) * (1 - np.clip(np.abs(fy), 0, 1) ** 6)
    wav = smooth_noise((h, w), (5, 4), seed=13, octaves=3)
    a.height = np.where(xx < A_COLS, 0.06 * pillow + 0.012 * wav * pillow, 0.0)

    # --- print: the photographed cell's three lines reading from the head end along the
    #     cell (letter tops to -x; the middle line starts one character in), then the CE
    #     mark and the crossed-out wheelie bin near the far end.
    img, d = a.new_mask()
    y_start = -POUCH_Z1 + 2.4
    em = 1.75
    adv = 0.602 * em                          # DejaVu Sans Mono advance width
    lines = [(-4.4, 0, '-JX 502030 3.7V'), (-1.6, 1, '200mAh 0.74Wh'), (1.2, 0, '+2026.08.15')]
    for x, indent, s in lines:
        ra.text(img, s, x, y_start + indent * adv, em, FONT_MONO, rot=90.0, anchor='start')
    ra.text(img, 'CE', -3.0, 10.4, 2.7, FONT_SANS, rot=90.0)
    _wheelie_bin(ra, d, cx=0.9, cy=10.4, s=2.7)
    a.paint(a.finish_mask(img), col='#18191c', rough=0.55, metal=0.0)

    # --- swatches for the other faces
    looks = {'foil': ('#d0d5db', 0.36, 0.8), 'foil_edge': ('#8d939b', 0.45, 0.55),
             'foil_edge_t': ('#8d939b', 0.45, 0.55), 'nickel_t': ('#bdbfc1', 0.3, 1.0),
             'cap_t': ('#b39a72', 0.55, 0.0), 'res_t': ('#141518', 0.45, 0.0),
             'green_t': ('#1d5b33', 0.38, 0.0), 'solder_t': ('#c9ced6', 0.22, 1.0),
             'ic_t': ('#17191e', 0.42, 0.0)}
    for name, (r0, r1) in SWATCH.items():
        img, d = a.new_mask()
        s = a.ss
        d.rectangle([SW_COL0 * s, r0 * s, (SW_COL0 + SW_COLS) * s - 1, r1 * s - 1], fill=255)
        col, rough, metal = looks[name]
        a.paint(a.finish_mask(img), col=col, rough=rough, metal=metal, height=0.0)

    # --- protection board top
    yc = -PCM_Z
    img, d = a.new_mask()
    rp.fill(d)
    a.paint(a.finish_mask(img), col='#1c6436', rough=0.3, metal=0.0, height=0.0)
    img, d = a.new_mask()                     # copper under the mask
    for (x0, x1, dy, wd) in ((-7.4, -4.6, 0.55, 0.35), (-2.6, 0.2, -0.62, 0.3),
                             (1.6, 7.4, -0.62, 0.3), (-8.2, -3.0, -0.9, 0.25)):
        rp.line(d, [(x0, yc + dy), (x1, yc + dy)], wd)
    a.paint(a.finish_mask(img), col='#2a7c45', height=0.025)
    img, d = a.new_mask()                     # ENIG pads
    rp.rect(d, -9.0, yc - 1.3, -7.35, yc + 1.3, r=0.15)        # B-
    rp.rect(d, 7.35, yc - 1.3, 9.0, yc + 1.3, r=0.15)          # B+
    for px_ in LEAD_X:
        rp.rect(d, px_ - 0.72, yc - 1.45, px_ + 0.72, yc + 0.45, r=0.2)
    for cx_ in (DW01_X, FS8205_X):
        for i in range(3):
            x = cx_ + (i - 1) * 0.95
            for s in (-1, 1):
                rp.rect(d, x - 0.28, yc + s * 1.12 - 0.3, x + 0.28, yc + s * 1.12 + 0.3, r=0.05)
    for (x, along, _k) in PCM_PASSIVES:
        for s in (-1, 1):
            if along:
                rp.rect(d, x - 0.3, yc + s * 0.5 - 0.24, x + 0.3, yc + s * 0.5 + 0.24)
            else:
                rp.rect(d, x + s * 0.5 - 0.24, yc - 0.3, x + s * 0.5 + 0.24, yc + 0.3)
    a.paint(a.finish_mask(img), col='#e0b24c', rough=0.22, metal=1.0, height=0.035)
    img, d = a.new_mask()                     # silkscreen
    rp.text(img, 'B-', -6.75, yc + 1.0, 0.6, FONT_SANS_B)
    rp.text(img, 'B+', 6.75, yc - 1.0, 0.6, FONT_SANS_B)
    rp.text(img, 'P+', LEAD_X[0], yc + 1.05, 0.5, FONT_SANS_B)
    rp.text(img, 'P-', LEAD_X[1], yc + 1.05, 0.5, FONT_SANS_B)
    a.paint(a.finish_mask(img), col='#e8ece6', rough=0.6, metal=0.0, height=0.02)

    # --- pre-tint (linear multiply by KAPTON_FILTER) everything that always lies under the
    #     tape: the head rows of the label region and of the foil strip, the '_t' swatches
    #     and the whole protection-board region.
    tint = np.zeros((h, w))
    rows = np.arange(h) + 0.5
    tint[:, :A_COLS] = under_tape(ra.y0 + (1.0 - rows / TEX_PX) * (ra.y1 - ra.y0))[:, None]
    r0, r1 = SWATCH['foil']
    ys = FOIL_Y[0] + (rows[r0:r1] - r0) / (r1 - r0) * (FOIL_Y[1] - FOIL_Y[0])
    tint[r0:r1, SW_COL0:SW_COL0 + SW_COLS] = under_tape(ys)[:, None]
    for name, (s0, s1) in SWATCH.items():
        if name.endswith('_t'):
            tint[s0:s1, SW_COL0:SW_COL0 + SW_COLS] = 1.0
    tint[0:P_ROWS, P_COL0:P_COL0 + P_COLS] = 1.0
    col = np.clip(a.col, 0, 1)
    lin = srgb_to_lin(col)
    green = np.clip((col[..., 1] - col[..., 0]) / 0.15, 0.0, 1.0)[..., None]   # solder mask
    lum = (lin @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
    under = lin * KAPTON_FILTER
    under = np.clip(KAPTON_GAIN * (under + green * (lum * KAPTON_FILTER_GREEN - under)), 0, 1)
    a.col = lin_to_srgb(lin + tint[..., None] * (under - lin))

    paths = (tex('battery_atlas_base.png'), tex('battery_atlas_orm.png'),
             tex('battery_atlas_nrm.png'))
    a.save(*paths, px_per_mm=A_COLS / BODY_W, nrm_strength=1.0)
    return paths


def _wheelie_bin(ra, d, cx, cy, s):
    """Crossed-out wheelie bin, drawn rotated like the text (its 'up' points to -x)."""
    k = s / 2.6
    lw = 0.15 * k
    body = [(cx - 0.72 * k, cy - 0.62 * k), (cx + 0.82 * k, cy - 0.5 * k),
            (cx + 0.82 * k, cy + 0.5 * k), (cx - 0.72 * k, cy + 0.62 * k)]
    ra.line(d, body + [body[0]], lw)
    ra.line(d, [(cx - 0.95 * k, cy - 0.78 * k), (cx - 0.95 * k, cy + 0.78 * k)], lw)
    ra.line(d, [(cx - 1.08 * k, cy - 0.2 * k), (cx - 1.08 * k, cy + 0.2 * k)], lw)
    ra.circle(d, cx + 1.0 * k, cy + 0.45 * k, 0.2 * k)
    ra.line(d, [(cx - 1.25 * k, cy - 1.0 * k), (cx + 1.25 * k, cy + 1.0 * k)], lw)
    ra.line(d, [(cx - 1.25 * k, cy + 1.0 * k), (cx + 1.25 * k, cy - 1.0 * k)], lw)


def make_materials(paths):
    M = {}
    M['atlas'] = C.textured_material('m_battery_atlas', paths[0], paths[1], paths[2],
                                     normal_strength=1.0)
    # A clear film has little diffuse colour of its own (its amber comes from filtering, see
    # KAPTON_FILTER): dark amber base, glossy coat for the reflections.
    M['kapton'] = C.material('m_battery_kapton', '#6a3c06', rough=0.12, metal=0.0, coat=1.0,
                             coat_rough=0.04, alpha=0.5)
    M['red'] = C.material('m_battery_wire_red', '#c4161c', rough=0.3, coat=0.4, coat_rough=0.18)
    M['black'] = C.material('m_battery_wire_black', '#111215', rough=0.32, coat=0.4,
                            coat_rough=0.18)
    M['solder'] = C.mat_solder()
    return M


def build_pouch(root, M):
    """Cell body, folded side seals and the flat top seal (one atlas material)."""
    mb = MB()
    ra, _ = regions()
    by0, by1 = -POUCH_Z1, -POUCH_Z0           # Blender y of the body: -11 (head) .. 15
    cy = (by0 + by1) / 2
    corner_r = 1.2
    faces, _, _ = rr_slab(mb, BODY_W, POUCH_LEN, -BAT['t'] / 2, BAT['t'] / 2, r=corner_r,
                          re_top=0.6, re_bot=0.6, seg=8, se=4, cy=cy)
    # top: label region; other faces: the foil strip (pre-tinted where under the tape)
    mb.uv_map(faces, lambda co, n: ra.uv(co.x, co.y) if n.z > 0.3 else foil_uv(co.y))

    # folded side seals: two laminate layers standing against the straight part of the
    # long sides, from tangent point to tangent point of the r 1.2 plan corners
    for s in (-1, 1):
        f, _, _ = rr_slab(mb, SEAL_T, POUCH_LEN - 2 * corner_r, -2.3, 1.3, r=SEAL_T / 2 - 0.01,
                          re_top=0.1, re_bot=0.1, seg=3, se=2,
                          cx=s * (BODY_W / 2 + SEAL_T / 2 - 0.02), cy=cy)
        mb.uv_map(f, lambda co, n: foil_uv(co.y) if abs(n.x) > 0.6 else swatch_uv('foil_edge'))
    # top seal ("head") between the body and the protection board (under the tape)
    f, _, _ = rr_slab(mb, BODY_W - 0.8, 3.3, -0.26, 0.04, r=0.6, re_top=0.05, re_bot=0.05,
                      seg=4, se=1, cy=by0 - 1.55)
    mb.uv_map(f, lambda co, n: foil_uv(co.y) if abs(n.z) > 0.5 else swatch_uv('foil_edge_t'))
    return mb.build('battery_pouch', [M['atlas']], root, smooth_angle=35.0)


def build_pcm(root, M):
    """Protection board, DW01 + FS8205A, passives, nickel tabs, tab joints. All of it lies
    under the tape, so it only uses pre-tinted atlas swatches (one material)."""
    mb = MB()
    _, rp = regions()
    yc = -PCM_Z
    z0, z1 = PCM['y0'], PCM['y0'] + PCM['t']
    solder = swatch_uv('solder_t')
    faces, _, _ = rr_slab(mb, PCM['w'], PCM['d'], z0, z1, r=0.25, re_top=0.06, re_bot=0.06,
                          seg=3, se=1, cy=yc)
    mb.uv_map(faces, lambda co, n: rp.uv(co.x, co.y) if n.z > 0.5 else swatch_uv('green_t'))
    for x in (DW01_X, FS8205_X):
        gullwing_ic(mb, 2.9, 1.6, 1.0, 3, 3, 0, 0, c=(x, yc), z0=z1,
                    uv_body=lambda co, n: swatch_uv('ic_t'), uv_lead=solder)
    for (x, along, kind) in PCM_PASSIVES:
        chip_passive(mb, 1.0, 0.5, 0.35, 0, 0, 0, along_y=along, c=(x, yc), z0=z1,
                     uv_body=lambda co, n, k=kind: swatch_uv(k + '_t'),
                     uv_term=lambda co, n: solder, uv_solder=solder)
    # nickel tabs from the cell's top seal, folded over the board ends onto B- / B+
    for s in (-1, 1):
        x = s * 8.15
        pts = [(x, -POUCH_Z1 + 0.1, 0.1), (x, -POUCH_Z1 - 0.15, 0.11),
               (x, -POUCH_Z1 - 0.2, 0.4), (x, -POUCH_Z1 - 0.22, z1 + 0.02),
               (x, yc + 1.5, z1 + 0.06), (x, yc - 0.95, z1 + 0.06)]
        f = sweep_rect(mb, pts, (1, 0, 0), 1.5, 0.1, mi=0)
        mb.uv_const(f, swatch_uv('nickel_t'))
        f = dome(mb, 0.72, 0.85, 0.2, nseg=10, nring=3, cx=x, cy=yc - 0.15, z0=z1 + 0.09, mi=0,
                 power=0.7, seed=3 + s, wobble=0.05)
        mb.uv_const(f, solder)
    return mb.build('battery_pcm', [M['atlas']], root, smooth_angle=50.0)


# Outer surface of the tape around the head, web (z, y): it starts 1.1 mm onto the cell's
# faces, steps down over the rounded head edge, lies on the protection board (components
# up to y 1.8) and the top seal, and wraps round the end (web z 9.9..15.45 = 5.5 mm incl.
# the overlap, 5.2 mm beyond the tape edge on the body).
KAPTON_PROFILE = [(9.9, 2.6), (10.6, 2.6), (11.15, 2.44), (11.9, 2.03), (12.5, 1.96),
                  (14.75, 1.96), (15.32, 1.78), (15.45, 1.2), (15.45, -0.2), (15.3, -0.68),
                  (14.6, -0.84), (12.7, -0.84), (11.95, -1.42), (11.15, -2.44),
                  (10.6, -2.6), (9.9, -2.6)]


def _chaikin_open(pts, iters=2):
    """Corner cutting with fixed end points (smooth tape bends, sharp cut edges)."""
    P = [Vector(p) for p in pts]
    for _ in range(iters):
        Q = [P[0]]
        for a, b in zip(P[:-1], P[1:]):
            Q += [a.lerp(b, 0.25), a.lerp(b, 0.75)]
        Q.append(P[-1])
        P = Q
    return P


def _seg_cross(p1, p2, p3, p4):
    """True if the 2D segments p1p2 and p3p4 properly cross."""
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return (orient(p3, p4, p1) * orient(p3, p4, p2) < 0 and
            orient(p1, p2, p3) * orient(p1, p2, p4) < 0)


def ring_crossings(ring):
    """(i, j) for every pair of crossing edges (i, i+1) / (j, j+1) of a closed 2D ring."""
    n = len(ring)
    out = []
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            if _seg_cross(a, b, ring[j], ring[(j + 1) % n]):
                out.append((i, j))
    return out


def kapton_outline_fn(insets):
    """outline(inset) for slab(): the tape profile in the (u, v) = (Blender y, Blender z)
    plane, CCW, offset inwards along the mitred vertex normals.

    Every ring slab() will ask for (`insets`) is checked to be a simple polygon whose edges
    keep their direction (no fold); the inset of vertices on an offending edge is clamped
    until that holds, so the end caps (the innermost ring) always triangulate cleanly."""
    prof = _chaikin_open([Vector((-z, y)) for (z, y) in KAPTON_PROFILE], 2)
    # Chaikin leaves collinear points crowding both ends of the open profile (the tape's cut
    # edges on the cell, where the closing edge through the cell meets the tape surface,
    # 0.04 mm apart): any larger inset folds the ring there, so drop them.
    e0, e1 = prof[0], prof[-1]
    prof = [e0] + [p for p in prof[1:-1]
                   if (p - e0).length > 0.3 and (p - e1).length > 0.3] + [e1]
    area = sum(a.x * b.y - b.x * a.y for a, b in zip(prof, prof[1:] + prof[:1]))
    if area < 0:
        prof.reverse()
    n = len(prof)
    normals = []
    for i in range(n):
        a, b, c = prof[i - 1], prof[i], prof[(i + 1) % n]
        e1, e2 = (b - a).normalized(), (c - b).normalized()
        nn = Vector((e1.y, -e1.x)) + Vector((e2.y, -e2.x))      # outward for CCW
        nn = nn.normalized() if nn.length > 1e-6 else Vector((e2.y, -e2.x))
        cosh = max(0.5, nn.dot(Vector((e2.y, -e2.x))))
        normals.append(nn / cosh)
    lim = [max(insets)] * n
    edges0 = [prof[(i + 1) % n] - prof[i] for i in range(n)]

    def outline(inset):
        return [(p.x - nn.x * min(inset, m), p.y - nn.y * min(inset, m))
                for p, nn, m in zip(prof, normals, lim)]

    for _ in range(60):
        bad = set()
        for d in insets:
            ring = outline(d)
            for (i, j) in ring_crossings(ring):
                bad |= {i, (i + 1) % n, j, (j + 1) % n}
            for i in range(n):
                a, b = ring[i], ring[(i + 1) % n]
                if (b[0] - a[0]) * edges0[i].x + (b[1] - a[1]) * edges0[i].y <= 0.0:
                    bad |= {i, (i + 1) % n}
        if not bad:
            return outline
        for k in bad:
            lim[k] *= 0.7
    raise RuntimeError('battery: the Kapton outline rings still fold')


def check_ngons(obj, label):
    """Every n-gon must triangulate without folded triangles (planar n-gons only)."""
    me = obj.data
    bad = 0
    tri_area = {}
    for lt in me.loop_triangles:
        poly = me.polygons[lt.polygon_index]
        if poly.loop_total <= 4:
            continue
        if lt.normal.dot(poly.normal) < 0.999:
            bad += 1
        tri_area[poly.index] = tri_area.get(poly.index, 0.0) + lt.area
    worst = max((abs(a - me.polygons[i].area) for i, a in tri_area.items()), default=0.0)
    if bad or worst > 1e-3:
        raise RuntimeError(f'{label}: {bad} folded triangles, |sum(tri areas) - polygon area| '
                           f'up to {worst:.4f} mm2')


def build_kapton(root, M):
    """Amber Kapton tape wrapped tightly round the head (protection board + top seal):
    closed volume following the tape profile, folded round the long sides (x ends, edges
    rounded by KAPTON_RE), with a gentle waviness."""
    mb = MB()
    kw = KAPTON['w']
    re, se = KAPTON_RE, KAPTON_SE
    insets = [re * (1 - math.cos(math.radians(90.0 * k / se))) for k in range(se + 1)]
    # Local frame: u = Blender y, v = Blender z, w = Blender x (extrusion).
    slab(mb, kapton_outline_fn(insets), -kw / 2, kw / 2, re_top=re, re_bot=re, se=se,
         mid_steps=18)
    rot = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    mb.v = [tuple(rot @ Vector(v)) for v in mb.v]
    obj = mb.build('battery_kapton', [M['kapton']], root, shading=False)
    # long, low tape waviness along the vertex normals (before the normals are baked),
    # faded out towards the folded ends and the cut edge on the cell
    me = obj.data
    new = []
    for v in me.vertices:
        x, y, z = v.co
        fade = min(1.0, max(0.0, (kw / 2 - 0.5 - abs(x)) / 1.5))
        fade *= min(1.0, max(0.0, (-y - 10.1) / 0.8))
        dd = (0.012 * math.sin(x * 0.9 + y * 1.4) * math.cos(y * 1.9 - x * 0.35 + z * 0.6)
              + 0.006 * math.sin(x * 2.3 - z * 1.7 + 1.0))
        new.append(v.co + v.normal * dd * fade)
    for v, co in zip(me.vertices, new):
        v.co = co
    me.update()
    # face-area weighted normals keep the large flat end caps flat next to the thin rounding
    finish_shading(obj, 50.0, weighted=True, all_smooth=False)
    check_ngons(obj, 'battery_kapton')
    return obj


# Leads, routed like bent wires (web, battery-local mm): the tinned tip lies on the P+ / P-
# pad (web x = LEAD_X), the wire rises over its solder joint, leaves the tape through its end
# face, turns down and back in a U of two 1.0 mm bends, and runs to the main-board pad
# padInBattery(); LEAD_BENDS rounds every corner with an exact arc. The TSX curves
# (CatmullRom through (x, 0.6, 15.2), (x + 1, 0.2, 17.4), (end.x - 0.4, -3.6, end.z + 4), end)
# turn the black lead's 123 degree hairpin in a 0.26 mm radius, so the 0.55 mm insulation
# folds into itself; here the U is wider and the black one turns further out, as suggested
# in review (corners at x 6.3..7.6, web z 17.85, instead of the TSX turn point x 6.4, z 17.4),
# its lower bend at x 8.1 instead of the TSX 6.4, so the centrelines stay >= 1.6 mm apart.
# Highest point: web z 17.85 + 0.55 = 18.4, 1.1 mm inside the case wall (web z 19.5 in this
# group). The end points are unchanged.
LEADS = (
    # colour, main-board pad (x, z) for padInBattery(), corners before the pad
    ('red', (6.8, 6.0), [(LEAD_X[0], 1.0, 12.5), (LEAD_X[0], 1.33, 14.2), (3.6, 0.95, 17.5),
                         (4.6, -1.25, 17.5), (6.4, -3.6, 13.5)]),
    ('black', (6.8, 3.6), [(LEAD_X[1], 1.0, 12.5), (LEAD_X[1], 1.33, 14.2), (6.3, 0.95, 17.85),
                           (7.6, -1.6, 17.85), (8.1, -3.5, 10.6)]),
)
LEAD_BENDS = (2.5, 1.0, 1.0, 3.0)   # arc radius per interior corner (centreline, mm)
LEAD_BEND_MIN = 0.8                 # asserted: the insulation (r 0.55) cannot fold
LEAD_GAP_MIN = 2 * LEAD_R + 0.3     # asserted: insulated centrelines (touch at 1.1)
LEAD_TIPS = (1.0, 1.05)             # bare tinned ends: on the PCM pad / in the main-board pad


def lead_paths():
    """(colour, Blender-local wire path, web corners) per lead. The path is sampled every
    <= 0.3 mm on straight runs and every <= 10 degrees on the bends (fillet_polyline), so its
    points are also the rings of the insulation."""
    out = []
    for color, (pad_x, pad_z), corners in LEADS:
        web = list(corners) + [pad_in_battery(pad_x, pad_z)]
        out.append((color, fillet_polyline([W(*p) for p in web], LEAD_BENDS, 0.3, 10.0), web))
    return out


def lead_clearance(step=0.05):
    """Smallest distance between the two leads' insulated centrelines (mm)."""
    lines = []
    for _color, path, _web in lead_paths():
        total = polyline_length(path)
        lines.append(np.array([tuple(p) for p in
                               sub_polyline(path, LEAD_TIPS[0], total - LEAD_TIPS[1], step)]))
    a, b = lines
    d = np.sqrt(((a[:, None, :] - b[None, :, :]) ** 2).sum(-1))
    return float(d.min())


def build_leads(root, M):
    objs = []
    solder_t = swatch_uv('solder_t')
    tip0, tip1 = LEAD_TIPS
    bends = []
    for color, path, _web in lead_paths():
        mb = MB()
        total = polyline_length(path)
        bends.append(min_bend_radius(path, tip0, tip1)[0])
        # insulation: one ring per path point (<= 10 degrees apart on the bends), slightly
        # thinner over the last 0.3 mm at both ends where it is stripped
        ins = cut_polyline(path, tip0, total - tip1)
        acc = [0.0]
        for a, b in zip(ins[:-1], ins[1:]):
            acc.append(acc[-1] + (b - a).length)
        rads = [LEAD_R * (0.84 + 0.16 * min(1.0, min(s, acc[-1] - s) / 0.3)) for s in acc]
        mb.uv_const(sweep_circle(mb, ins, rads, seg=12, mi=0), (0.5, 0.5))
        # tinned tips: the one on the protection board lies under the tape (pre-tinted
        # solder from the atlas), the one in the main-board pad is plain solder
        tp = sub_polyline(path, 0.0, tip0 + 0.2, 0.2)
        mb.uv_const(sweep_circle(mb, tp, 0.3, seg=8, mi=2), solder_t)
        tp = sub_polyline(path, total - tip1 - 0.2, total, 0.2)
        mb.uv_const(sweep_circle(mb, tp, 0.3, seg=8, mi=1), (0.5, 0.5))
        # solder joint of the tip on the protection-board pad (around the tip's middle)
        z_top = PCM['y0'] + PCM['t']
        f = dome(mb, 0.74, 1.0, 0.52, nseg=12, nring=4, cx=path[0].x, cy=path[0].y - 0.45,
                 z0=z_top - 0.01, mi=2, power=0.75, seed=21 if color == 'red' else 22,
                 wobble=0.05)
        mb.uv_const(f, solder_t)
        objs.append(mb.build(f'battery_lead_{color}', [M[color], M['solder'], M['atlas']], root,
                             smooth_angle=70.0, weighted=False, all_smooth=True))
    gap = lead_clearance()
    if min(bends) < LEAD_BEND_MIN:
        raise RuntimeError(f'battery leads: bend radius {min(bends):.3f} < {LEAD_BEND_MIN}')
    if gap < LEAD_GAP_MIN:
        raise RuntimeError(f'battery leads: centrelines {gap:.3f} mm apart < {LEAD_GAP_MIN}')
    return objs


def build():
    root = C.new_part('battery')
    paths = paint_atlas()
    M = make_materials(paths)
    build_pouch(root, M)
    build_pcm(root, M)
    build_kapton(root, M)
    build_leads(root, M)
    return root
