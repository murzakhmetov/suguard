"""Silicone strap of the new SuGuard bracelet: two moulded bands and a steel stud closure.

Pivot `part_strap` = the base plate pivot (web y -6.15). As in the TSX (createStrapRibbon and
the "base plate + strap" block) the band centrelines are THREE.SplineCurve curves (uniform
Catmull-Rom) through the TSX control points. Those are given in scene units relative to
strapY = -(plate/2 + strap/2 + 0.004 u) = -2.0 mm below the pivot, in the web XY plane
(Blender XZ), with the 22 mm width along web z (Blender Y). The seven adjustment holes sit
at getPointAt(0.6 + k * 0.058) of the left band; the steel stud goes through the hole
nearest x = 0.55 u (6.9 mm), as in the TSX.

How it is built: each band is first modelled straight in a flat (s, w, n) domain (s = arc
length along the centreline, w = across the width, n = along the outward normal, away from
the wrist): a closed sweep of a rounded-rectangle section with ~1 mm fillets whose profile
turns around the plan-view corners at both ends (near-semicircular tail tip, rounded root),
plus a thicker moulded root pressed under the base plate. Holes and screw counterbores are
cut by exact booleans of lathed cutters with rounded rims. The flat mesh is then bent onto
the centreline vertex by vertex, and its normals are carried through the bend's Jacobian
(custom split normals), so the shading is as clean as the flat model.

Material: matte black silicone (Principled, roughness 0.58) with a fine moulded grain from
a small tileable normal map (tex/strap_silicone_normal.png, 256 px per 3 mm, generated here
with numpy). Its UVs are taken in the flat domain before the bend, so the grain keeps its
scale along the whole band. Studs and screws use the shared m_chrome.
"""

import math
import os

import bpy  # noqa: F401  (must be imported before bmesh / mathutils)
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image

import common as C

MM = 0.08                                           # scene units per mm in the TSX
T = C.STRAP['thickness']                            # 2.4
HW = C.STRAP['width'] / 2.0                         # 11
PLATE_T = C.CASE['baseTop'] - C.CASE['baseBottom']  # 1.5
STRAP_Y = -(PLATE_T / 2 + T / 2 + 0.004 / MM)       # -2.0 mm below the pivot (TSX strapY)

# TSX profiles in scene units, relative to strapY.
RIGHT_PROFILE = [(1.25, 0), (1.75, -0.02), (2.2, -0.17), (2.52, -0.56), (2.66, -1.09),
                 (2.6, -1.69), (2.3, -2.24), (1.8, -2.62), (1.1, -2.84), (0.3, -2.92)]
LEFT_PROFILE = [(-1.25, 0), (-1.75, -0.02), (-2.2, -0.17), (-2.52, -0.56), (-2.66, -1.09),
                (-2.6, -1.69), (-2.3, -2.24), (-1.8, -2.62), (-1.1, -2.86), (-0.3, -3.03),
                (0.5, -3.12), (1.3, -3.08)]
HOLE_U = [0.6 + k * 0.058 for k in range(7)]
PIN_X = 0.55 / MM                                   # 6.875 mm

# Section (mm)
R_OUT = 0.95             # fillet on the outer face edges
R_IN = 0.9               # fillet on the skin side
FSEG = 6                 # fillet segments
# Moulded root under the base plate
ROOT_EXTRA = 0.75        # extra thickness towards the wrist
ROOT_FLAT = 5.4          # full extra thickness from the root end (plate edge at s ~ 5.4)
ROOT_TAPER = 4.2         # then it blends into the band
RC_ROOT = 2.4            # plan-view corner radius of the root end
CAP_ROOT = 8             # angular steps per root corner
# Ends
RC_TIP = {'left': HW - 0.35, 'right': 5.0}   # tail: near-semicircular tip; stud band: rounded
CAP_TIP = {'left': 18, 'right': 10}
# Holes and closure
HOLE_R = 0.95            # TSX hole disc radius (1.9 mm through-hole)
HOLE_RIM = 0.3           # rounded rim
HOLE_SEG = 20
PIN_SHAFT_R = 0.7        # TSX
PIN_HEAD_R = 1.5         # TSX
PIN_HEAD_T = 0.55
# Root screws (counterbored into the silicone, holding the root to the base plate)
SCREW_S = 3.0
SCREW_W = 5.6
SCREW_HEAD_R = 1.25
CBORE_R = 1.5
CBORE_DEPTH = 0.62
# Sampling along the band
DS_MAX = 1.05
ANG_MAX = math.radians(3.6)
DS_DETAIL = 0.7          # near holes, the root taper and the overlap
CLEAR_GAP = 0.06         # air between the overlapping bands
# Silicone surface: matte black with a fine moulded grain (tileable normal map)
SIL_COLOR = '#131418'
SIL_ROUGH = 0.58
GRAIN_PX = 256           # texture size
GRAIN_TILE = 3.0         # mm of band per texture tile
GRAIN_STRENGTH = 0.6
GRAIN_PNG = os.path.join(C.TEX, 'strap_silicone_normal.png')


def _smoothstep(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3.0 - 2.0 * x)


# --------------------------------------------------------------------------------------
# THREE.SplineCurve in mm
# --------------------------------------------------------------------------------------

class Band:
    """Centreline of one band (uniform Catmull-Rom like THREE.SplineCurve) plus its frame."""

    def __init__(self, name, profile_units, outward_sign, n_table=6000):
        self.name = name
        self.p = [np.array((x / MM, STRAP_Y + y / MM), float) for x, y in profile_units]
        self.sign = outward_sign      # outward normal = sign * left normal
        ts = np.linspace(0.0, 1.0, n_table + 1)
        xy = np.array([self.point(t) for t in ts])
        self.ts = ts
        self.ss = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))])
        self.L = float(self.ss[-1])
        self.lift = lambda s: 0.0      # inward offset of the centreline (overlap fix)

    def _iw(self, t):
        n = len(self.p)
        x = (n - 1) * min(max(t, 0.0), 1.0)
        i = int(math.floor(x))
        w = x - i
        if i >= n - 1:
            i, w = n - 2, 1.0
        return i, w

    def _coef(self, i):
        n = len(self.p)
        p0 = self.p[i if i == 0 else i - 1]
        p1 = self.p[i]
        p2 = self.p[n - 1 if i > n - 2 else i + 1]
        p3 = self.p[n - 1 if i > n - 3 else i + 2]
        v0 = (p2 - p0) * 0.5
        v1 = (p3 - p1) * 0.5
        a = 2 * p1 - 2 * p2 + v0 + v1
        b = -3 * p1 + 3 * p2 - 2 * v0 - v1
        return a, b, v0, p1

    def point(self, t):
        i, w = self._iw(t)
        a, b, v0, p1 = self._coef(i)
        return ((a * w + b) * w + v0) * w + p1

    def deriv(self, t):
        i, w = self._iw(t)
        a, b, v0, _ = self._coef(i)
        return (3 * a * w * w + 2 * b * w + v0) * (len(self.p) - 1)

    # THREE's arc-length mapping (Curve.getUtoTmapping with 200 divisions)
    def point_at_three(self, u, div=200):
        ts = np.linspace(0.0, 1.0, div + 1)
        pts = np.array([self.point(t) for t in ts])
        lens = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
        t = float(np.interp(u * lens[-1], lens, ts))
        return self.point(t), float(np.interp(t, self.ts, self.ss))

    def frame(self, s):
        """Centre P, unit tangent Tg, outward unit normal N (2D, web XY) at arc length s
        (linear extension past the ends)."""
        sc = min(max(s, 0.0), self.L)
        t = float(np.interp(sc, self.ss, self.ts))
        P = self.point(t)
        d = self.deriv(t)
        Tg = d / np.linalg.norm(d)
        N = self.sign * np.array((-Tg[1], Tg[0]))
        P = P + (s - sc) * Tg
        return P, Tg, N

    def curvature(self, s, h=0.25):
        _, t0, _ = self.frame(s - h)
        _, t1, _ = self.frame(s + h)
        return abs(t0[0] * t1[1] - t0[1] * t1[0]) / (2 * h)

    def stretch(self, s, h=0.05):
        """c(s) with dN/ds = c * Tg (outer fibres are longer by 1 + n c)."""
        _, _, n0 = self.frame(s - h)
        P, tg, _ = self.frame(s)
        _, _, n1 = self.frame(s + h)
        return float(np.dot((n1 - n0) / (2 * h), tg))

    def to_local(self, s, w, n):
        """Flat (s, w, n) -> Blender local (x, y, z) relative to the pivot. w maps to
        sign * Blender Y so that the bend never mirrors the mesh."""
        P, _, N = self.frame(s)
        n2 = n - self.lift(s)
        return Vector((P[0] + n2 * N[0], self.sign * w, P[1] + n2 * N[1]))

    def rigid_frame(self, s, w=0.0, n=0.0):
        """4x4 local matrix at (s, w, n): X = tangent, Z = outward, Y = Z x X."""
        P, Tg, N = self.frame(s)
        n2 = n - self.lift(s)
        o = Vector((P[0] + n2 * N[0], self.sign * w, P[1] + n2 * N[1]))
        x = Vector((Tg[0], 0.0, Tg[1]))
        z = Vector((N[0], 0.0, N[1]))
        y = z.cross(x)
        m = Matrix((x, y, z)).transposed().to_4x4()
        m.translation = o
        return m


def _root_extra(s):
    if s <= ROOT_FLAT:
        return ROOT_EXTRA
    return ROOT_EXTRA * (1.0 - _smoothstep((s - ROOT_FLAT) / ROOT_TAPER))


# --------------------------------------------------------------------------------------
# Flat band mesh
# --------------------------------------------------------------------------------------

def _half_profile(nt, nb, rt=R_OUT, rb=R_IN, fseg=FSEG):
    """(d, n) from the top inner point to the bottom inner point; d = inward distance from
    the plan outline."""
    pts = [(rt, nt)]
    for i in range(1, fseg):
        a = 0.5 * math.pi * i / fseg
        pts.append((rt - rt * math.sin(a), nt - rt + rt * math.cos(a)))
    pts.append((0.0, nt - rt))
    pts.append((0.0, (nt - rt + nb + rb) / 2))   # mid loop (the root's side wall is tall)
    pts.append((0.0, nb + rb))
    for i in range(1, fseg):
        b = 0.5 * math.pi * i / fseg
        pts.append((rb - rb * math.cos(b), nb + rb - rb * math.sin(b)))
    pts.append((rb, nb))
    return pts


def _stations(band, s0, s1, dense):
    """Adaptive stations between s0 and s1 (both included): finer where the band bends
    and inside the `dense` intervals."""
    xs = np.arange(s0, s1 + 1e-9, 0.05)
    if xs[-1] < s1:
        xs = np.append(xs, s1)
    rho = []
    for s in xs:
        ds = min(DS_MAX, ANG_MAX / max(band.curvature(s), 1e-6))
        for a, b, d in dense:
            if a <= s <= b:
                ds = min(ds, d)
        rho.append(1.0 / ds)
    rho = np.array(rho)
    cum = np.concatenate([[0.0], np.cumsum(0.5 * (rho[1:] + rho[:-1]) * np.diff(xs))])
    n = max(1, int(math.ceil(cum[-1])))
    return list(np.interp(np.linspace(0.0, cum[-1], n + 1), cum, xs))


def _ring(band, kind, val):
    """Closed ring of flat points (s, w, n): right half top->bottom, left half bottom->top."""
    rc_tip = RC_TIP[band.name]
    if kind == 'mid':
        s = val
        prof = _half_profile(T / 2, -T / 2 - _root_extra(s))
        right = [(s, HW - d, n) for d, n in prof]
        left = [(s, -(HW - d), n) for d, n in prof]
    else:
        if kind == 'tip':
            rc, cs, phi = rc_tip, band.L - rc_tip, val
            ms = math.sin(phi)
        else:  # root
            rc, cs, phi = RC_ROOT, RC_ROOT, val
            ms = -math.sin(phi)
        prof = _half_profile(T / 2, -T / 2 - _root_extra(cs))
        mc = math.cos(phi)
        right = [(cs + (rc - d) * ms, (HW - rc) + (rc - d) * mc, n) for d, n in prof]
        left = [(cs + (rc - d) * ms, -((HW - rc) + (rc - d) * mc), n) for d, n in prof]
    return right + left[::-1], len(prof)


def build_flat_band(band, dense):
    rc_tip = RC_TIP[band.name]
    st = [('root', 0.5 * math.pi * (1.0 - k / CAP_ROOT)) for k in range(CAP_ROOT)]
    st += [('mid', s) for s in _stations(band, RC_ROOT, band.L - rc_tip, dense)]
    nt = CAP_TIP[band.name]
    st += [('tip', 0.5 * math.pi * k / nt) for k in range(1, nt + 1)]

    bm = bmesh.new()
    rings = []
    m = None
    for kind, val in st:
        pts, m = _ring(band, kind, val)
        rings.append([bm.verts.new(p) for p in pts])
    nr = len(rings[0])
    for a, b in zip(rings[:-1], rings[1:]):
        for j in range(nr):
            k = (j + 1) % nr
            bm.faces.new((a[j], a[k], b[k], b[j]))
    # Close both ends: bridge the right half profile to the left one.
    for ring in (rings[0], rings[-1]):
        for i in range(m - 1):
            bm.faces.new((ring[i], ring[i + 1], ring[nr - 2 - i], ring[nr - 1 - i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f'strap_{band.name}_flat')
    bm.to_mesh(me)
    bm.free()
    return me


def _lathe(name, profile, seg, matrix=None, cap_top=True, cap_bottom=True):
    """Closed solid of revolution around local Z. profile: (radius, z) from top to bottom;
    radius 0 at an end makes a pole, otherwise that end gets an n-gon cap."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-6:
            rings.append([bm.verts.new((0.0, 0.0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / seg),
                                        r * math.sin(2 * math.pi * i / seg), z))
                          for i in range(seg)])
    for a, b in zip(rings[:-1], rings[1:]):
        if len(a) == 1:
            for i in range(seg):
                bm.faces.new((a[0], b[(i + 1) % seg], b[i]))
        elif len(b) == 1:
            for i in range(seg):
                bm.faces.new((a[i], a[(i + 1) % seg], b[0]))
        else:
            for i in range(seg):
                j = (i + 1) % seg
                bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap_top and len(rings[0]) > 1:
        bm.faces.new(rings[0])
    if cap_bottom and len(rings[-1]) > 1:
        bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if matrix is not None:
        bmesh.ops.transform(bm, matrix=matrix, verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def _rim_arc(r_hole, f, n_surf, direction, a0_deg=25.0, steps=4, flare=0.45):
    """Profile (radius, n) of a hole cutter near a surface at n_surf: the rounded rim
    (radius f) starts a little under the surface and a 25-degree flare carries the cutter
    through the surface, so the boolean never meets the surface tangentially. direction
    = +1 when the material lies below n_surf (top face), -1 when it lies above (skin face).
    Ordered from outside the material towards the hole wall."""
    a0 = math.radians(a0_deg)
    pts = []
    for i in range(steps + 1):
        a = a0 + (0.5 * math.pi - a0) * i / steps
        pts.append((r_hole + f - f * math.sin(a), n_surf - direction * (f - f * math.cos(a))))
    rho0, n0 = pts[0]
    dn = abs(n_surf - n0) + flare
    out = (rho0 + dn / math.tan(a0), n_surf + direction * flare)
    return [out] + pts


def hole_cutter(s, w=0.0):
    top = _rim_arc(HOLE_R, HOLE_RIM, T / 2, +1)
    bot = _rim_arc(HOLE_R, HOLE_RIM, -T / 2, -1)
    prof = top + bot[::-1]
    return _lathe('cut', prof, HOLE_SEG, Matrix.Translation((s, w, 0.0)))


def cbore_cutter(s, w, n_bot):
    """Counterbore from the skin side (n_bot) up to the screw seat."""
    floor = n_bot + CBORE_DEPTH
    bot = _rim_arc(CBORE_R, 0.22, n_bot, -1, steps=3)
    prof = [(CBORE_R - 0.12, floor), (CBORE_R - 0.035, floor - 0.035),
            (CBORE_R, floor - 0.12)] + bot[::-1]
    return _lathe('cut', prof, 24, Matrix.Translation((s, w, 0.0)))


def _grain_texture(path=GRAIN_PNG, size=GRAIN_PX, tile=GRAIN_TILE, seed=2026):
    """Fine grain of moulded silicone (bead-blasted mould finish) as a tileable OpenGL normal
    map: band-limited random-phase noise built in the Fourier domain, so it wraps seamlessly.
    Bumps of ~0.06-0.12 mm; RMS slope ~0.2 before the material's strength."""
    rng = np.random.default_rng(seed)
    k = np.fft.fftfreq(size) * size / tile              # cycles per mm
    f = np.hypot(k[:, None], k[None, :])
    lf = np.log2(np.maximum(f, 1e-6))
    amp = (np.exp(-0.5 * ((lf - math.log2(4.5)) / 0.5) ** 2)
           + 0.5 * np.exp(-0.5 * ((lf - math.log2(10.0)) / 0.4) ** 2))
    amp[0, 0] = 0.0
    h = np.real(np.fft.ifft2(amp * np.exp(2j * np.pi * rng.random((size, size)))))
    px = tile / size                                    # mm per pixel
    du = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px)
    dv = -(np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * px)   # image rows run against v
    s = 0.2 / math.sqrt(float(np.mean(du ** 2 + dv ** 2)))
    n = np.dstack([-du * s, -dv * s, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    img = np.clip(np.round((n * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(img, 'RGB').save(path, optimize=True)
    return path


def _flat_uv(obj):
    """UVs (mm / GRAIN_TILE) taken in the flat (s, w, n) domain before the bend, projected
    along each face's main axis: outer and skin faces (s, w), sides (s, n), ends and hole
    walls (w, n). The grain is isotropic noise, so the projection seams do not show."""
    me = obj.data
    uvl = me.uv_layers.get('UVMap') or me.uv_layers.new(name='UVMap')
    nv, nl, npoly = len(me.vertices), len(me.loops), len(me.polygons)
    co = np.zeros(nv * 3)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    lv = np.zeros(nl, dtype=np.int64)
    me.loops.foreach_get('vertex_index', lv)
    fn = np.zeros(npoly * 3)
    me.polygons.foreach_get('normal', fn)
    axis = np.argmax(np.abs(fn.reshape(-1, 3)), axis=1)
    ls = np.zeros(npoly, dtype=np.int64)
    lt = np.zeros(npoly, dtype=np.int64)
    me.polygons.foreach_get('loop_start', ls)
    me.polygons.foreach_get('loop_total', lt)
    order = np.argsort(ls)
    a = axis[np.repeat(order, lt[order])]               # face axis per loop
    c = co[lv]
    u = np.where(a == 0, c[:, 1], c[:, 0])
    v = np.where(a == 2, c[:, 1], c[:, 2])
    uvl.data.foreach_set('uv', (np.stack([u, v], 1) / GRAIN_TILE).ravel())
    uvl.active = True
    uvl.active_render = True


def _join_meshes(meshes, name):
    bm = bmesh.new()
    for me in meshes:
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def _bend(obj, band):
    """Bends a flat-domain mesh onto the band and carries its normals along."""
    me = obj.data
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(32.0))
    mod = obj.modifiers.new('wn', 'WEIGHTED_NORMAL')
    mod.mode = 'FACE_AREA'
    mod.weight = 50
    mod.keep_sharp = True
    C.apply_modifiers(obj)
    me = obj.data
    nl = len(me.loops)
    cn = np.zeros(nl * 3)
    me.corner_normals.foreach_get('vector', cn)
    cn = cn.reshape(-1, 3)
    lv = np.zeros(nl, dtype=np.int64)
    me.loops.foreach_get('vertex_index', lv)
    flat = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get('co', flat)
    flat = flat.reshape(-1, 3)
    # Frames per vertex (on a grid of s to keep it quick).
    s_grid = np.linspace(-1.0, band.L + 1.0, int((band.L + 2.0) / 0.02) + 1)
    fr = [band.frame(s) for s in s_grid]
    Pg = np.array([f[0] for f in fr])
    Tg = np.array([f[1] for f in fr])
    Ng = np.array([f[2] for f in fr])
    cg = np.array([band.stretch(s) for s in s_grid[::10]])
    cg = np.interp(s_grid, s_grid[::10], cg)
    lift = np.array([band.lift(s) for s in s_grid])

    def interp(arr, s):
        return np.stack([np.interp(s, s_grid, arr[:, k]) for k in range(arr.shape[1])], 1)

    s, w, n = flat[:, 0], flat[:, 1], flat[:, 2]
    P = interp(Pg, s)
    Tv = interp(Tg, s)
    Tv /= np.linalg.norm(Tv, axis=1)[:, None]
    Nv = interp(Ng, s)
    Nv /= np.linalg.norm(Nv, axis=1)[:, None]
    n2 = n - np.interp(s, s_grid, lift)
    out = np.zeros_like(flat)
    out[:, 0] = P[:, 0] + n2 * Nv[:, 0]
    out[:, 1] = band.sign * w        # keeps the bend orientation-preserving (det = +1)
    out[:, 2] = P[:, 1] + n2 * Nv[:, 1]
    me.vertices.foreach_set('co', out.ravel())
    # Normals: n_world = a_s / (1 + n c) * T + a_w * (-Y) + a_n * N
    cv = np.interp(s, s_grid, cg)[lv]
    sc = 1.0 / np.maximum(1.0 + n[lv] * cv, 0.2)
    Tl, Nl = Tv[lv], Nv[lv]
    a_s, a_w, a_n = cn[:, 0] * sc, cn[:, 1], cn[:, 2]
    nw = np.zeros_like(cn)
    nw[:, 0] = a_s * Tl[:, 0] + a_n * Nl[:, 0]
    nw[:, 1] = band.sign * a_w
    nw[:, 2] = a_s * Tl[:, 1] + a_n * Nl[:, 1]
    nw /= np.linalg.norm(nw, axis=1)[:, None]
    me.update()
    me.normals_split_custom_set([tuple(v) for v in nw])
    return obj


# --------------------------------------------------------------------------------------
# Closure and fixings
# --------------------------------------------------------------------------------------

def pin_mesh(shaft_len):
    """Steel stud: domed head outside the tail, shaft through the hole into the other band.
    Local Z = outward normal of the tail; z = 0 on the tail's centreline."""
    z0 = T / 2 + 0.02                     # head underside on the tail's outer face
    hr, ht = PIN_HEAD_R, PIN_HEAD_T
    prof = [(0.0, z0 + ht)]
    for i in range(1, 6):                 # elliptic dome
        th = 0.5 * math.pi * (1.0 - i / 6.0)
        prof.append((hr * math.cos(th) if i < 6 else hr, z0 + 0.24 + (ht - 0.24) * math.sin(th)))
    prof.append((hr, z0 + 0.24))
    prof.append((hr, z0 + 0.12))
    for i in range(1, 4):                 # rounded lower rim
        a = 0.5 * math.pi * i / 3
        prof.append((hr - 0.12 + 0.12 * math.cos(a), z0 + 0.12 - 0.12 * math.sin(a)))
    prof.append((PIN_SHAFT_R + 0.08, z0))
    prof.append((PIN_SHAFT_R, z0 - 0.08))
    prof.append((PIN_SHAFT_R, z0 - shaft_len + 0.12))
    prof.append((PIN_SHAFT_R - 0.12, z0 - shaft_len))
    prof.append((0.0, z0 - shaft_len))
    return _lathe('strap_pin', prof, 24)


def screw_mesh():
    """Low oval-head screw with a cross recess. Local Z points out of the counterbore
    (towards the wrist); z = 0 on the seat."""
    hr = SCREW_HEAD_R
    prof = [(0.0, 0.5)]
    for i in range(1, 5):
        th = 0.5 * math.pi * (1.0 - i / 5.0)
        prof.append((hr * math.cos(th), 0.2 + 0.3 * math.sin(th)))
    prof += [(hr, 0.2), (hr, 0.06), (hr - 0.06, 0.0), (0.0, 0.0)]
    me = _lathe('strap_screw', prof, 20)
    obj = C.mesh_object('strap_screw_tmp', me)
    # Cross recess: one plus-shaped prism (a single closed, non self-intersecting cutter)
    a, c = 0.7, 0.17
    plus = [(a, -c), (a, c), (c, c), (c, a), (-c, a), (-c, c), (-a, c), (-a, -c),
            (-c, -c), (-c, -a), (c, -a), (c, -c)]
    bm = bmesh.new()
    lo = [bm.verts.new((x, y, 0.3)) for x, y in plus]
    hi = [bm.verts.new((x, y, 0.8)) for x, y in plus]
    for i in range(len(plus)):
        j = (i + 1) % len(plus)
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.faces.new(hi)
    bm.faces.new(lo[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cme = bpy.data.meshes.new('cut')
    bm.to_mesh(cme)
    bm.free()
    cutter = C.mesh_object('cut', cme)
    C.boolean(obj, cutter)
    me = obj.data
    me.materials.clear()
    bpy.data.objects.remove(obj)
    return me


# --------------------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------------------

def _clearance_lift(right, left):
    """Smallest smooth lift (inwards) of the right band's end so that its outer face clears
    the tail's inner face by CLEAR_GAP (the TSX profiles overlap there by ~0.2 mm)."""
    sl = np.linspace(left.L * 0.75, left.L, 400)
    lp = np.array([left.frame(s)[0] for s in sl])
    s_r = np.linspace(right.L - 14.0, right.L, 200)

    def worst(lift_fn):
        need = 0.0
        for s in s_r:
            P, _, N = right.frame(s)
            # outer skin of the right band: points on its outer face around the end
            for dn in (T / 2,):
                q = P + (dn - lift_fn(s)) * N
                d = np.min(np.linalg.norm(lp - q, axis=1))
                need = max(need, T / 2 + CLEAR_GAP - d)
        return need

    lift_max = 0.0
    for _ in range(40):
        fn = (lambda lm: (lambda s: lm * _smoothstep((s - (right.L - 12.0)) / 10.0)))(lift_max)
        if worst(fn) <= 1e-3:
            return fn, lift_max
        lift_max += 0.02
    return fn, lift_max


def build():
    root = C.new_part('strap')
    # coat_rough at Blender's default keeps the exporter from writing an empty clearcoat block
    m_sil = C.textured_material('m_strap_silicone', normal_png=_grain_texture(),
                                normal_strength=GRAIN_STRENGTH, color=SIL_COLOR,
                                rough=SIL_ROUGH, coat_rough=0.03)
    m_steel = C.mat_chrome()

    right = Band('right', RIGHT_PROFILE, +1)
    left = Band('left', LEFT_PROFILE, -1)
    right.lift, lift_max = _clearance_lift(right, left)

    # Holes on the tail (TSX positions) and the stud hole.
    holes = []
    for u in HOLE_U:
        p, s = left.point_at_three(u)
        holes.append((s, p))
    pin_s, pin_p = min(holes, key=lambda h: abs(h[1][0] - PIN_X))

    root_dense = (RC_ROOT, ROOT_FLAT + ROOT_TAPER + 0.5, 0.55)
    objs = []
    for band in (right, left):
        dense = [root_dense]
        if band is left:
            dense += [(s - 1.8, s + 1.8, DS_DETAIL) for s, _ in holes]
        else:
            dense += [(band.L - 14.0, band.L, DS_DETAIL)]
        me = build_flat_band(band, dense)
        obj = C.mesh_object(f'strap_band_{band.name}', me, root)
        cutters = []
        if band is left:
            cutters += [hole_cutter(s) for s, _ in holes]
        for w in (-SCREW_W, SCREW_W):
            cutters.append(cbore_cutter(SCREW_S, w, -T / 2 - ROOT_EXTRA))
        # same parent as the band: the boolean works in world space
        cut_obj = C.mesh_object('cutters', _join_meshes(cutters, 'cutters'), root)
        C.boolean(obj, cut_obj)
        _flat_uv(obj)
        _bend(obj, band)
        obj.data.materials.clear()
        obj.data.materials.append(m_sil)
        for p in obj.data.polygons:
            p.material_index = 0
        objs.append(obj)

        # Screws in the counterbores.
        for w in (-SCREW_W, SCREW_W):
            fr = band.rigid_frame(SCREW_S, w, -T / 2 - ROOT_EXTRA + CBORE_DEPTH)
            flip = Matrix.Rotation(math.pi, 4, 'X')      # local +Z towards the wrist
            sm = screw_mesh()
            so = C.mesh_object(f'strap_screw_{band.name}_{"a" if w < 0 else "b"}', sm, root)
            so.matrix_basis = fr @ flip
            C.assign(so, m_steel)
            C.smooth_by_angle(so, 40.0, weighted=False)

    # Stud: from the tail's hole into the end of the right band.
    P, _, N = left.frame(pin_s)
    # distance along the stud axis to the right band's centreline
    q = None
    best = 1e9
    for s in np.linspace(right.L - 14, right.L, 600):
        Pr, _, Nr = right.frame(s)
        c = Pr - right.lift(s) * Nr
        rel = c - P
        along = -float(np.dot(rel, N))              # inwards distance
        off = float(np.linalg.norm(rel + along * N))
        if off < best:
            best, q = off, along
    shaft_len = (T / 2 + 0.02) + q + 0.35           # head underside -> 0.35 past the band centre
    pm = pin_mesh(shaft_len)
    po = C.mesh_object('strap_pin', pm, root)
    po.matrix_basis = left.rigid_frame(pin_s)
    C.assign(po, m_steel)
    C.smooth_by_angle(po, 40.0, weighted=False)

    for o in root.children_recursive:
        if o.type == 'MESH':
            o.data.name = o.name
    return root
