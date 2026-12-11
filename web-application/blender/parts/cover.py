"""Cover of the new SuGuard case: rounded-square shell with the printed low-poly lid.

Pivot `part_cover` sits at the case origin (web 0, 0, 0). Web y -> Blender z:
walls from the base plate (z -5.4) to the roof top (z 8.1), roof 6.6..8.1, 2 mm walls,
42 x 42 outline with r 3 vertical corners. The web +z face (Blender -Y) carries one
opening: a long slot x -12..12 from the bottom edge up to z 0.4 with a taller centre
notch x -4.4..4.4 up to z 2.6.

Looks (from the photos): the lid top is flat; its low-poly look comes from FDM print lines
running in a different direction in every triangle (a seeded triangulation), most triangles
matte black, some glossier and lighter (silver-blue highlights). All of that lives in
textures (base colour, packed ORM, OpenGL normal map) generated here with numpy/PIL.
The walls are matte printed black with horizontal 0.2 mm layer lines (tiling textures).

This module also provides the texture generators used by parts/base.py.
"""

import json
import math
import os
import random

import bpy  # noqa: F401  (must be imported before bmesh)
import bmesh
import numpy as np
from PIL import Image, ImageDraw

import common as C

TEX_VERSION = 'v9'

# Case dimensions (mm), Blender z = web y.
HALF = C.CASE['size'] / 2.0          # 21
R_OUT = C.CASE['radius']             # 3
WALL = C.CASE['wall']                # 2
R_IN = max(0.6, R_OUT - WALL)        # 1 (same as the TSX wallBand)
Z_BOT = C.CASE['baseTop']            # -5.4  (cover sits on the base plate)
Z_ROOF_BOT = C.CASE['roofBottom']    # 6.6
Z_TOP = C.CASE['roofTop']            # 8.1
Z_SLOT = C.CASE['slotTop']           # 0.4
Z_NOTCH = C.CASE['notchTop']         # 2.6
SLOT = C.PORT_SLOT                   # (-12, 12)
NOTCH = C.USB_NOTCH                  # (-4.4, 4.4)

SEG = 12                             # segments per 90 deg corner
ROUND_TOP = 0.7                      # round-over on the lid edge
ROUND_BOT_OUT = 0.25                 # bottom outer edge (seam with the base plate)
ROUND_BOT_IN = 0.2
ROUND_CUT = 0.25                     # edges of the port opening
FILLET_IN = 0.6                      # roof underside to inner wall
GROOVE = True                        # thin parting line below the lid edge (photos)
GROOVE_Z = 6.9
GROOVE_DEPTH = 0.1
GROOVE_HALF = 0.13

# Tiling layer-line texture: one tile covers TILE_MM x TILE_MM on the walls.
TILE_MM = 6.4
LID_RES = int(os.environ.get('SUGUARD_LID_RES', '2048'))
LAYER_PITCH = 0.2


# --------------------------------------------------------------------------------------
# Small numeric helpers
# --------------------------------------------------------------------------------------

def _srgb_to_lin(c):
    c = np.asarray(c, dtype=np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _lin_to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def _hex(h):
    h = h.lstrip('#')
    return [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]


def _stamp_ok(path, params, files):
    if not all(os.path.exists(f) for f in files):
        return False
    try:
        with open(path) as fh:
            return json.load(fh) == params
    except (OSError, ValueError):
        return False


def _write_stamp(path, params):
    with open(path, 'w') as fh:
        json.dump(params, fh)


def _save_rgb(arr01, path):
    img = Image.fromarray(np.clip(np.round(arr01 * 255.0), 0, 255).astype(np.uint8), 'RGB')
    img.save(path, optimize=True)


def _downsample(a, ss):
    if ss == 1:
        return a
    h, w = a.shape[:2]
    return a.reshape(h // ss, ss, w // ss, ss, *a.shape[2:]).mean(axis=(1, 3))


# --------------------------------------------------------------------------------------
# Low-poly print pattern: seeded triangulation + per-triangle print lines
# --------------------------------------------------------------------------------------

def _delaunay(pts):
    """Bowyer-Watson triangulation of a list of (x, y). Returns CCW index triples."""
    n = len(pts)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    d = max(max(xs) - min(xs), max(ys) - min(ys)) * 10 + 10
    allp = list(pts) + [(cx - d, cy - d), (cx + d, cy - d), (cx, cy + d)]

    def circ(t):
        (ax, ay), (bx, by), (qx, qy) = allp[t[0]], allp[t[1]], allp[t[2]]
        dd = 2 * (ax * (by - qy) + bx * (qy - ay) + qx * (ay - by))
        ux = ((ax * ax + ay * ay) * (by - qy) + (bx * bx + by * by) * (qy - ay)
              + (qx * qx + qy * qy) * (ay - by)) / dd
        uy = ((ax * ax + ay * ay) * (qx - bx) + (bx * bx + by * by) * (ax - qx)
              + (qx * qx + qy * qy) * (bx - ax)) / dd
        return ux, uy, (ax - ux) ** 2 + (ay - uy) ** 2

    tris = {(n, n + 1, n + 2): circ((n, n + 1, n + 2))}
    for i in range(n):
        px, py = allp[i]
        bad = [t for t, (ux, uy, r2) in tris.items() if (px - ux) ** 2 + (py - uy) ** 2 < r2 - 1e-9]
        count = {}
        for t in bad:
            for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                k = (min(e), max(e))
                count[k] = count.get(k, 0) + 1
        boundary = [e for t in bad for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))
                    if count[(min(e), max(e))] == 1]
        for t in bad:
            del tris[t]
        for a, b in boundary:
            t = (a, b, i)
            tris[t] = circ(t)
    out = []
    for t in tris:
        if max(t) >= n:
            continue
        (ax, ay), (bx, by), (qx, qy) = (pts[k] for k in t)
        cr = (bx - ax) * (qy - ay) - (by - ay) * (qx - ax)
        out.append(t if cr > 0 else (t[0], t[2], t[1]))
    return out


def _min_angle(p, t):
    ang = []
    for k in range(3):
        a, b, c = (p[t[k]], p[t[(k + 1) % 3]], p[t[(k + 2) % 3]])
        v1 = (b[0] - a[0], b[1] - a[1])
        v2 = (c[0] - a[0], c[1] - a[1])
        l1 = math.hypot(*v1)
        l2 = math.hypot(*v2)
        if l1 < 1e-9 or l2 < 1e-9:
            return 0.0
        cs = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)))
        ang.append(math.degrees(math.acos(cs)))
    return min(ang)


def _random_flips(pts, tris, rng, frac=0.35, min_angle=9.0):
    """Flips a share of the interior edges (when the result stays valid) so the facets
    look like a hand-made low-poly mesh rather than a regular Delaunay one."""
    tris = [tuple(t) for t in tris]
    for _ in range(2):
        edge_map = {}
        for ti, t in enumerate(tris):
            for k in range(3):
                a, b = t[k], t[(k + 1) % 3]
                edge_map.setdefault((min(a, b), max(a, b)), []).append(ti)
        keys = sorted(edge_map)
        rng.shuffle(keys)
        used = set()
        for key in keys:
            tl = edge_map[key]
            if len(tl) != 2 or tl[0] in used or tl[1] in used or rng.random() > frac:
                continue
            t1, t2 = tris[tl[0]], tris[tl[1]]
            a, b = key
            c = [v for v in t1 if v not in key][0]
            d = [v for v in t2 if v not in key][0]
            n1, n2 = (c, d, a), (d, c, b)

            def ccw(t):
                (ax, ay), (bx, by), (qx, qy) = (pts[k] for k in t)
                return (bx - ax) * (qy - ay) - (by - ay) * (qx - ax)
            if ccw(n1) == 0 or ccw(n2) == 0:
                continue
            n1 = n1 if ccw(n1) > 0 else (n1[0], n1[2], n1[1])
            n2 = n2 if ccw(n2) > 0 else (n2[0], n2[2], n2[1])
            # valid only if the quad is convex: the new diagonal c-d must separate a and b
            def side(p, q, r):
                return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
            s1 = side(pts[c], pts[d], pts[a])
            s2 = side(pts[c], pts[d], pts[b])
            s3 = side(pts[a], pts[b], pts[c])
            s4 = side(pts[a], pts[b], pts[d])
            if s1 * s2 >= 0 or s3 * s4 >= 0:
                continue
            if min(_min_angle(pts, n1), _min_angle(pts, n2)) < min_angle:
                continue
            tris[tl[0]], tris[tl[1]] = n1, n2
            used.update(tl)
    return tris


def pattern_layout(seed, extent=42.0, n_inner=46, glossy_share=0.3):
    """Seeded low-poly layout over [0, extent]^2 (texture space, mm; b grows upwards).
    Points also sit outside the square so the triangles run off its edges like on the
    real print. Returns (points, triangles, per-triangle attribute dicts)."""
    rng = random.Random(seed)
    lo, hi = -3.2, extent + 3.2
    pts = [(lo, lo), (hi, lo), (hi, hi), (lo, hi)]
    for side in range(4):
        t = lo + rng.uniform(3.0, 7.0)
        while t < hi - 3.0:
            jitter = rng.uniform(-1.4, 1.4)
            if side == 0:
                pts.append((t, lo + jitter))
            elif side == 1:
                pts.append((hi + jitter, t))
            elif side == 2:
                pts.append((t, hi + jitter))
            else:
                pts.append((lo + jitter, t))
            t += rng.uniform(4.0, 9.0)
    # interior: variable-radius dart throwing (clusters of small facets next to big ones)
    inner = []
    tries = 0
    while len(inner) < n_inner and tries < 20000:
        tries += 1
        x = rng.uniform(-0.8, extent + 0.8)
        y = rng.uniform(-0.8, extent + 0.8)
        rmin = rng.uniform(2.3, 5.2)
        if all((x - p[0]) ** 2 + (y - p[1]) ** 2 > rmin * rmin for p in inner + pts[4:]):
            inner.append((x, y))
    pts = pts + inner
    tris = _delaunay(pts)
    tris = _random_flips(pts, tris, rng)

    # Virtual relief (only used for the normal-map facet tilt): random heights per vertex.
    heights = [rng.uniform(0.0, 1.0) for _ in pts]
    attrs = []
    for t in tris:
        (ax, ay), (bx, by), (cx, cy) = (pts[k] for k in t)
        ha, hb, hc = (heights[k] for k in t)
        det = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        gx = ((hb - ha) * (cy - ay) - (hc - ha) * (by - ay)) / det
        gy = ((hc - ha) * (bx - ax) - (hb - ha) * (cx - ax)) / det
        attrs.append(dict(gx=gx, gy=gy))
    # Edge adjacency for keeping neighbour line directions apart.
    edge_map = {}
    for ti, t in enumerate(tris):
        for k in range(3):
            a, b = t[k], t[(k + 1) % 3]
            edge_map.setdefault((min(a, b), max(a, b)), []).append(ti)
    neigh = [set() for _ in tris]
    for tl in edge_map.values():
        if len(tl) == 2:
            neigh[tl[0]].add(tl[1])
            neigh[tl[1]].add(tl[0])
    for ti, a in enumerate(attrs):
        g = math.hypot(a['gx'], a['gy'])
        # print lines follow the contour of the (virtual) facet slope
        theta = math.atan2(a['gy'], a['gx']) + math.pi / 2 if g > 0.01 else rng.uniform(0, math.pi)
        theta += rng.uniform(-0.15, 0.15)
        for _ in range(6):
            clash = False
            for nb in neigh[ti]:
                if nb < ti:
                    d = abs((theta - attrs[nb]['theta'] + math.pi / 2) % math.pi - math.pi / 2)
                    if d < math.radians(22):
                        clash = True
            if not clash:
                break
            theta += rng.choice((-1, 1)) * rng.uniform(math.radians(30), math.radians(70))
        a['theta'] = theta % math.pi
        a['phase'] = rng.random()
        a['glossy'] = rng.random() < glossy_share
        a['shade'] = rng.uniform(-1.0, 1.0)
    return pts, tris, attrs


LID_STYLE = dict(
    tilt=1.0,                          # scale of the virtual facet relief in the normal map
    matte=dict(col='#1b1e24', rough=(0.42, 0.56), metal=(0.0, 0.03), ridge=(0.042, 0.06),
               pitch=(0.36, 0.5), top_gloss=0.22, valley_dark=0.30),
    glossy=dict(col='#56616f', rough=(0.14, 0.22), metal=(0.32, 0.42), ridge=(0.008, 0.014),
                pitch=(0.26, 0.34), top_gloss=0.06, valley_dark=0.10),
    glossy_share=0.3,
)
if os.environ.get('SUGUARD_LID_STYLE'):        # tuning hook: JSON overrides of LID_STYLE
    for _k, _v in json.loads(os.environ['SUGUARD_LID_STYLE']).items():
        if isinstance(_v, dict):
            LID_STYLE[_k] = dict(LID_STYLE[_k], **_v)
        else:
            LID_STYLE[_k] = _v


def make_print_pattern(prefix, seed, res, ss=2, extent=42.0, n_inner=46, style=None,
                       orm_half=True):
    """Writes tex/<prefix>_{color,orm,normal}.png (res x res) covering extent x extent mm.

    Texture space: a = u * extent (right), b = v * extent (up). The normal map is
    tangent space, OpenGL style (+G = +v): it carries the per-triangle facet tilt (a
    virtual low relief) plus the raised print ridges of every triangle."""
    style = style or LID_STYLE
    paths = {k: os.path.join(C.TEX, f'{prefix}_{k}.png') for k in ('color', 'orm', 'normal')}
    stamp = os.path.join(C.TEX, f'{prefix}_stamp.json')
    params = dict(v=TEX_VERSION, seed=seed, res=res, ss=ss, extent=extent, n=n_inner, style=style,
                  orm_half=orm_half)
    if _stamp_ok(stamp, json.loads(json.dumps(params)), paths.values()):
        return paths
    rng = random.Random(seed * 7919 + 13)
    pts, tris, attrs = pattern_layout(seed, extent, n_inner, style['glossy_share'])
    R = res * ss
    # triangle id raster (row 0 = top = b = extent)
    idimg = Image.new('L', (R, R), 0)
    dr = ImageDraw.Draw(idimg)
    for ti, t in enumerate(tris):
        poly = [((pts[k][0]) / extent * R - 0.5, (extent - pts[k][1]) / extent * R - 0.5) for k in t]
        dr.polygon(poly, fill=ti + 1)
    ids = np.asarray(idimg, dtype=np.int32) - 1
    ids[ids < 0] = 0

    n = len(tris)
    keys = ('dx', 'dy', 'pitch', 'phase', 'amp', 'gx', 'gy', 'rough', 'metal', 'r', 'g', 'b',
            'tg', 'vd', 'wob', 'wl', 'wp')
    T = {k: np.zeros(n, np.float32) for k in keys}
    for i, a in enumerate(attrs):
        st = style['glossy'] if a['glossy'] else style['matte']
        th = a['theta']
        T['dx'][i] = -math.sin(th)             # unit vector across the lines
        T['dy'][i] = math.cos(th)
        T['pitch'][i] = rng.uniform(*st['pitch'])
        T['phase'][i] = a['phase']
        T['gx'][i] = a['gx'] * style['tilt']
        T['gy'][i] = a['gy'] * style['tilt']
        k = (a['shade'] + 1) / 2
        T['amp'][i] = rng.uniform(*st['ridge'])
        T['rough'][i] = st['rough'][0] + (st['rough'][1] - st['rough'][0]) * k
        T['metal'][i] = rng.uniform(*st['metal'])
        T['r'][i], T['g'][i], T['b'][i] = _srgb_to_lin(_hex(st['col'])) * rng.uniform(0.85, 1.15)
        T['tg'][i] = st['top_gloss']
        T['vd'][i] = st['valley_dark']
        T['wob'][i] = rng.uniform(0.012, 0.03)      # lateral wobble of the lines (pitches)
        T['wl'][i] = rng.uniform(4.0, 9.0)          # wobble wavelength along the line (mm)
        T['wp'][i] = rng.uniform(0, 2 * math.pi)

    out_n = np.zeros((res, res, 3), np.float32)
    out_c = np.zeros((res, res, 3), np.float32)
    out_o = np.zeros((res, res, 3), np.float32)
    band = 256 * ss
    px = (np.arange(R, dtype=np.float32) + 0.5) / R * extent
    for r0 in range(0, R, band):
        r1 = min(R, r0 + band)
        idb = ids[r0:r1]
        a_mm = np.broadcast_to(px[None, :], idb.shape)
        b_mm = (extent - (np.arange(r0, r1, dtype=np.float32) + 0.5) / R * extent)[:, None]
        b_mm = np.broadcast_to(b_mm, idb.shape)
        dx, dy = T['dx'][idb], T['dy'][idb]
        pitch, amp = T['pitch'][idb], T['amp'][idb]
        along = a_mm * dy - b_mm * dx
        wk = 2 * np.pi / T['wl'][idb]
        wob = T['wob'][idb]
        s = (a_mm * dx + b_mm * dy) / pitch + T['phase'][idb] + wob * np.sin(wk * along + T['wp'][idb])
        ds_dx = dx / pitch + wob * wk * np.cos(wk * along + T['wp'][idb]) * dy
        ds_dy = dy / pitch - wob * wk * np.cos(wk * along + T['wp'][idb]) * dx
        line = np.floor(s)
        t = s - line
        # per line variation (bead height), hashed from the line index and the triangle
        hsh = np.sin(line * 12.9898 + idb * 78.233) * 43758.5453
        hsh = hsh - np.floor(hsh)
        amp = amp * (0.7 + 0.6 * hsh)
        uu = 2.0 * t - 1.0
        h01 = 1.0 - uu * uu                      # parabolic bead: 0 in the valleys, 1 on top
        dh_ds = amp * (-4.0 * uu)
        gx = T['gx'][idb] + dh_ds * ds_dx
        gy = T['gy'][idb] + dh_ds * ds_dy
        nrm = np.stack([-gx, -gy, np.ones_like(gx)], axis=-1)
        nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
        vd = T['vd'][idb]
        shade = 1.0 - vd * (1.0 - h01)
        col = np.stack([T['r'][idb], T['g'][idb], T['b'][idb]], axis=-1) * shade[..., None]
        rough = T['rough'][idb] + (0.5 - h01) * 2.0 * T['tg'][idb]
        metal = T['metal'][idb]
        orm = np.stack([np.ones_like(rough), rough, metal], axis=-1)
        o0, o1 = r0 // ss, r1 // ss
        out_n[o0:o1] = _downsample(nrm, ss)
        out_c[o0:o1] = _downsample(col, ss)
        out_o[o0:o1] = _downsample(orm, ss)
    out_n /= np.linalg.norm(out_n, axis=-1, keepdims=True)
    _save_rgb(out_n * 0.5 + 0.5, paths['normal'])
    _save_rgb(_lin_to_srgb(out_c), paths['color'])
    orm = np.clip(out_o, 0, 1)
    if orm_half and res >= 2048:
        # per-triangle values + ridge gloss: half resolution is plenty (lighter download)
        orm = _downsample(orm, 2)
    _save_rgb(orm, paths['orm'])
    _write_stamp(stamp, params)
    return paths


def make_layer_tile(prefix, res=512, tile_mm=TILE_MM, pitch=LAYER_PITCH, seed=5, ss=2,
                    amp=0.016, col_hex='#16181d', rough=(0.56, 0.76)):
    """Tiling FDM wall texture: horizontal layer lines (along u), `pitch` mm apart in v.
    Writes tex/<prefix>_{color,orm,normal}.png; one tile = tile_mm x tile_mm."""
    paths = {k: os.path.join(C.TEX, f'{prefix}_{k}.png') for k in ('color', 'orm', 'normal')}
    stamp = os.path.join(C.TEX, f'{prefix}_stamp.json')
    params = dict(v=TEX_VERSION, res=res, tile=tile_mm, pitch=pitch, seed=seed, ss=ss, amp=amp,
                  col=col_hex, rough=rough)
    if _stamp_ok(stamp, params, paths.values()):
        return paths
    rng = np.random.default_rng(seed)
    R = res * ss
    nl = int(round(tile_mm / pitch))
    a = (np.arange(R, dtype=np.float32) + 0.5) / R * tile_mm
    b = tile_mm - (np.arange(R, dtype=np.float32) + 0.5) / R * tile_mm
    A, B = np.meshgrid(a, b)
    # periodic waviness of the layers along u (extrusion wobble)
    w = np.zeros_like(A)
    dw = np.zeros_like(A)
    for k, am in ((1, 0.010), (2, 0.006), (3, 0.004), (7, 0.0025), (13, 0.0015)):
        ph = rng.uniform(0, 2 * np.pi)
        w += am * np.sin(2 * np.pi * k * A / tile_mm + ph)
        dw += am * 2 * np.pi * k / tile_mm * np.cos(2 * np.pi * k * A / tile_mm + ph)
    bb = B + w
    layer = np.floor(bb / pitch).astype(np.int64) % nl
    lamp = (0.75 + 0.5 * rng.random(nl)).astype(np.float32)[layer]
    t = bb / pitch - np.floor(bb / pitch)
    uu = 2 * t - 1
    p = 2.6
    h01 = 1 - np.abs(uu) ** p
    dh_dt = -p * np.abs(uu) ** (p - 1) * np.sign(uu) * 2
    dh_db = amp * lamp * dh_dt / pitch
    dh_da = dh_db * dw
    nrm = np.stack([-dh_da, -dh_db, np.ones_like(A)], axis=-1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    base = _srgb_to_lin(_hex(col_hex))
    col = base[None, None, :] * (0.74 + 0.26 * h01)[..., None]
    rg = rough[1] - (rough[1] - rough[0]) * h01
    orm = np.stack([np.ones_like(rg), rg, np.zeros_like(rg)], axis=-1)
    nrm = _downsample(nrm, ss)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    _save_rgb(nrm * 0.5 + 0.5, paths['normal'])
    _save_rgb(_lin_to_srgb(_downsample(col, ss)), paths['color'])
    _save_rgb(np.clip(_downsample(orm, ss), 0, 1), paths['orm'])
    _write_stamp(stamp, params)
    return paths


def textured(name, paths, normal_strength=1.0, wrap=True):
    """Textured Principled material; single sided (the shells are closed) and without the
    clearcoat extension (coat roughness 0 keeps the exporter from writing it)."""
    mat = C.textured_material(name, paths['color'], paths['orm'], paths['normal'],
                              normal_strength=normal_strength, coat=0.0, coat_rough=0.0)
    mat.use_backface_culling = True
    if not wrap:
        for nd in mat.node_tree.nodes:
            if nd.type == 'TEX_IMAGE':
                nd.extension = 'EXTEND'
    return mat


# --------------------------------------------------------------------------------------
# UV helpers
# --------------------------------------------------------------------------------------

def perim_param(x, y, h=20.0, rc=2.0):
    """Arc length (mm) along the rounded-square centre line of the wall, CCW, starting at
    the middle of the back face (Blender +Y), so the u seam hides at the back."""
    q = h - rc
    side = 2 * q
    arc = rc * math.pi / 2
    total = 4 * side + 4 * arc
    ax, ay = abs(x), abs(y)
    if ax <= q and ay <= q:
        if ax >= ay:
            region = 'R' if x >= 0 else 'L'
        else:
            region = 'T' if y >= 0 else 'B'
    elif ax > q and ay <= q:
        region = 'R' if x > 0 else 'L'
    elif ay > q and ax <= q:
        region = 'T' if y > 0 else 'B'
    else:
        region = ('T' if y > 0 else 'B') + ('R' if x > 0 else 'L')
    if region == 'R':
        s = y + q
    elif region == 'TR':
        s = side + rc * math.atan2(y - q, x - q)
    elif region == 'T':
        s = side + arc + (q - x)
    elif region == 'TL':
        s = 2 * side + arc + rc * (math.atan2(y - q, x + q) - math.pi / 2)
    elif region == 'L':
        s = 2 * side + 2 * arc + (q - y)
    elif region == 'BL':
        ang = math.atan2(y + q, x + q) % (2 * math.pi)
        s = 3 * side + 2 * arc + rc * (ang - math.pi)
    elif region == 'B':
        s = 3 * side + 3 * arc + (x + q)
    else:  # BR
        ang = math.atan2(y + q, x - q) % (2 * math.pi)
        s = 4 * side + 3 * arc + rc * (ang - 1.5 * math.pi)
    s0 = side + arc + q
    return (s - s0) % total


PERIM_TOTAL = 4 * 36.0 + 4 * math.pi       # perim_param() total length for h=20, rc=2


def shell_uvs(obj, lid_mat_index, lid_extent=42.0, tile=TILE_MM, mirror_lid=False,
              lid_center=(0.0, 0.0), horiz_rot_deg=0.0, ceiling_z=None, ceiling_rot_deg=45.0,
              horiz_scale=2.0):
    """Lid faces: planar over the extent square. Other faces: walls and rounds get
    (perimeter, z) so layer lines are horizontal; flat horizontal faces get planar XY
    (lines `horiz_scale` x wider apart, rotated)."""
    me = obj.data
    if 'UVMap' not in me.uv_layers:
        me.uv_layers.new(name='UVMap')
    uv = me.uv_layers['UVMap'].data
    verts = me.vertices
    for poly in me.polygons:
        nz = poly.normal.z
        if poly.material_index == lid_mat_index:
            for li in poly.loop_indices:
                co = verts[me.loops[li].vertex_index].co
                u = (co.x - lid_center[0]) / lid_extent + 0.5
                if mirror_lid:
                    u = 1.0 - u
                v = (co.y - lid_center[1]) / lid_extent + 0.5
                uv[li].uv = (u, v)
        elif abs(nz) > 0.995:
            rot = horiz_rot_deg
            if ceiling_z is not None and abs(poly.center.z - ceiling_z) < 1e-3:
                rot = ceiling_rot_deg
            cs, sn = math.cos(math.radians(rot)), math.sin(math.radians(rot))
            for li in poly.loop_indices:
                co = verts[me.loops[li].vertex_index].co
                xr = co.x * cs - co.y * sn
                yr = co.x * sn + co.y * cs
                uv[li].uv = (xr / (tile * horiz_scale), yr / (tile * horiz_scale))
        else:
            # one u per face corner, continuous around the walls (seam at the back)
            s_vals = []
            for li in poly.loop_indices:
                co = verts[me.loops[li].vertex_index].co
                s_vals.append(perim_param(co.x, co.y))
            # keep a face on one side of the seam
            if max(s_vals) - min(s_vals) > PERIM_TOTAL / 2:
                s_vals = [s if s > PERIM_TOTAL / 2 else s + PERIM_TOTAL for s in s_vals]
            for li, s in zip(poly.loop_indices, s_vals):
                co = verts[me.loops[li].vertex_index].co
                uv[li].uv = (s / tile, co.z / tile)


# --------------------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------------------

def _ring(bm, pts, z):
    return [bm.verts.new((x, y, z)) for (x, y) in pts]


def _bridge(bm, ra, rb):
    n = len(ra)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ra[i], ra[j], rb[j], rb[i]))


def _sdf_rrect(x, y, half, r):
    qx = abs(x) - (half - r)
    qy = abs(y) - (half - r)
    ox, oy = max(qx, 0.0), max(qy, 0.0)
    return math.hypot(ox, oy) + min(max(qx, qy), 0.0) - r


def _opening_cutter(name):
    """Prism through the front wall (Blender y -23..-17.5) with the stepped port outline."""
    prof = [(SLOT[0], Z_BOT - 2.0), (SLOT[1], Z_BOT - 2.0), (SLOT[1], Z_SLOT), (NOTCH[1], Z_SLOT),
            (NOTCH[1], Z_NOTCH), (NOTCH[0], Z_NOTCH), (NOTCH[0], Z_SLOT), (SLOT[0], Z_SLOT)]
    bm = bmesh.new()
    y0, y1 = -HALF - 2.0, -HALF + WALL + 1.5
    front = [bm.verts.new((x, y0, z)) for x, z in prof]
    back = [bm.verts.new((x, y1, z)) for x, z in prof]
    n = len(prof)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[i], front[j], back[j], back[i]))
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_shell(parent):
    p_out = C.rounded_rect_points(2 * HALF, 2 * HALF, R_OUT, SEG)
    p_in = C.rounded_rect_points(2 * (HALF - WALL), 2 * (HALF - WALL), R_IN, SEG)
    bm = bmesh.new()
    levels = [(Z_BOT, p_out)]
    if GROOVE:
        p_g = C.rounded_rect_points(2 * (HALF - GROOVE_DEPTH), 2 * (HALF - GROOVE_DEPTH),
                                    R_OUT - GROOVE_DEPTH, SEG)
        levels += [(GROOVE_Z - GROOVE_HALF, p_out), (GROOVE_Z, p_g), (GROOVE_Z + GROOVE_HALF, p_out)]
    levels.append((Z_TOP, p_out))
    rings = [_ring(bm, p, z) for z, p in levels]
    for ra, rb in zip(rings, rings[1:]):
        _bridge(bm, ra, rb)
    bm.faces.new(rings[-1])                               # lid top
    in_bot = _ring(bm, p_in, Z_BOT)
    in_top = _ring(bm, p_in, Z_ROOF_BOT)
    _bridge(bm, in_bot, in_top)
    bm.faces.new(list(reversed(in_top)))                  # roof underside
    _bridge(bm, rings[0], in_bot)                         # bottom rim
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('cover_shell')
    bm.to_mesh(me)
    bm.free()
    obj = C.mesh_object('cover_shell', me, parent)

    # Port opening.
    C.boolean(obj, _opening_cutter('cover_cutter'))

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.3), use_dissolve_boundaries=False,
                             verts=list(bm.verts), edges=list(bm.edges))
    bm.normal_update()
    lay = bm.edges.layers.float.get('bevel_weight_edge') or bm.edges.layers.float.new('bevel_weight_edge')
    for e in bm.edges:
        e[lay] = 0.0
        if len(e.link_faces) != 2:
            continue
        f1, f2 = e.link_faces
        if f1.normal.angle(f2.normal, 0.0) < math.radians(30):
            continue
        mid = (e.verts[0].co + e.verts[1].co) / 2
        d_out = abs(_sdf_rrect(mid.x, mid.y, HALF, R_OUT))
        d_in = abs(_sdf_rrect(mid.x, mid.y, HALF - WALL, R_IN))
        if GROOVE and GROOVE_Z - 0.3 < mid.z < GROOVE_Z + 0.3 and d_out < 0.3:
            continue                                      # keep the parting line crisp
        if mid.z > Z_TOP - 0.01:
            w = ROUND_TOP
        elif abs(mid.z - Z_ROOF_BOT) < 0.01 and d_in < 0.01:
            w = FILLET_IN
        elif abs(mid.z - Z_BOT) < 0.01:
            w = ROUND_BOT_OUT if d_out < 0.01 else ROUND_BOT_IN
        else:
            w = ROUND_CUT
        e[lay] = w
    bm.to_mesh(obj.data)
    bm.free()

    mod = obj.modifiers.new('bevel', 'BEVEL')
    mod.limit_method = 'WEIGHT'
    mod.width = 1.0
    mod.segments = 4
    mod.profile = 0.5
    mod.miter_outer = 'MITER_ARC'
    mod.use_clamp_overlap = True
    C.apply_modifiers(obj)
    return obj


def build():
    root = C.new_part('cover')
    lid_tex = make_print_pattern('cover_lid', seed=2027, res=LID_RES)
    wall_tex = make_layer_tile('cover_shell')
    m_lid = textured('m_cover_lid', lid_tex, normal_strength=1.0, wrap=False)
    m_shell = textured('m_cover_shell', wall_tex, normal_strength=1.0)

    obj = build_shell(root)
    me = obj.data
    me.materials.clear()
    me.materials.append(m_lid)
    me.materials.append(m_shell)
    for p in me.polygons:
        is_lid = p.normal.z > 0.9999 and p.center.z > Z_TOP - 1e-3
        p.material_index = 0 if is_lid else 1
    shell_uvs(obj, 0, ceiling_z=Z_ROOF_BOT)
    C.smooth_by_angle(obj, 35.0)
    return root
