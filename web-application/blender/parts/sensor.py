"""MAX30102 pulse-oximetry breakout (part_sensor), built optics up.

Pivot `part_sensor` = web (0, -5.0, 0). Like the TSX sensorGroup the board is centred on the
pivot (Blender local z -0.4..0.4) with the optics on +Z; the page flips the group
(rotation.x = pi) so they look through the base-plate window. Web (x, y, z) inside the group
-> Blender local (x, -z, y).

* black glossy board 18 x 16 x 0.8 (r 0.8, rounded 0.1 edges), FR4 core on the routed edge;
* real plated holes: 7 + 5 through-holes (gold ring 0.62 / drill 0.38) and two elongated slots
  1.0 x 9.6 at x +-7.3, each a closed gold ring + barrel through the board;
* MAX30102 (OESIP 5.6 x 3.3 x 1.55): moulded body with two real window cavities, red and IR
  LED dies (emissive), the larger photodiode die, clear glass in the windows. As on the
  photographed module its long side runs along the slots (web z); the LED window points to
  web +z;
* two SOT-23-5 regulators at x +-4.9 (turned 90 degrees like the TSX), 8 x 0603 passives at the
  TSX spots, solder fillets;
* 7-hole row in the usual MAX30102 breakout order VIN SDA SCL INT IRD RD GND; 5 gold header
  pins on the back (VIN, SDA, SCL, INT, GND: the main board routes MAX_INT to IO10) soldered
  through it, the solder fillets meeting the square pins flush (square_loop);
* one 1024 px texture atlas (tex/sensor_atlas_*.png): white silkscreen (pin names, outlines,
  "MAX30102"; clipped off the solder pads like on a real board), tinned pads, faint traces
  and tented vias under the black mask, the back side, part markings and the photodiode die.

The page's red glow (sensorGlow) belongs over the red LED die: sensor-local web
(-0.36, SENSOR_HALF_T + 3.0, +1.7), see LED_RED_WEB.

Generic helpers (mesh builder, atlas painter, SMD parts) come from parts/battery.py.
"""
import math
import os

import bpy  # noqa: F401  (bpy before bmesh / mathutils)
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon
from PIL import Image, ImageFilter

import common as C
from parts.battery import (FONT_SANS, FONT_SANS_B, MB, Atlas, Region, chip_passive, dome,
                           gullwing_ic, hexc, rounded_box, rr_points, slab, smooth_noise)

SEN = C.SENSOR
BW, BD, BT = SEN['w'], SEN['d'], SEN['t']       # 18 (x) x 16 (web z) x 0.8
Z0, Z1 = -BT / 2, BT / 2
T_CU = 0.03                                     # ENIG copper standing above the mask

RING_R, DRILL_R = 0.62, 0.38
HOLES_A = [(-5.4 + 1.8 * i, 6.1) for i in range(7)]   # Blender (x, y) = TSX row at web z -6.1
HOLES_B = [(-3.6 + 1.8 * i, -6.1) for i in range(5)]  # TSX row at web z +6.1
LABELS_A = ['VIN', 'SDA', 'SCL', 'INT', 'IRD', 'RD', 'GND']
PIN_X = (-5.4, -3.6, -1.8, 0.0, 5.4)                  # header pins: VIN, SDA, SCL, INT, GND
SLOT_X = 7.3
SLOT_OUT = (1.0, 9.6)                                 # gold outline (x, y)
SLOT_DRILL = (0.62, 9.22)

# MAX30102, Blender-local: long side along y, LED window towards -y (web +z).
PKG = dict(w=3.3, l=5.6, h=1.55, floor=0.86, r=0.14)
WIN_LED = dict(w=1.6, l=1.5, cy=-1.6)
WIN_PD = dict(w=2.3, l=2.6, cy=1.05)
PD_DIE = 1.5
LED_DIE_Y = WIN_LED['cy'] - 0.1                       # Blender-local y of both LED dies
LED_RED_X, LED_IR_X = -0.36, 0.36
# Sensor-local web (x, z) of the red LED die: where the page's sensorGlow belongs,
# position (u(-0.36), u(SENSOR_HALF_T + 3.0), u(1.7)) inside sensorGroup.
LED_RED_WEB = (LED_RED_X, -LED_DIE_Y)

REG_X = (-4.9, 4.9)
REG_Y = -0.4                                          # web z 0.4
# TSX sensorParts: (web x, web z, isCap, alongZ)
PASSIVES = [(-4.6, -3.3, True, False), (-2.4, -3.5, False, True), (2.4, -3.5, True, True),
            (4.6, -3.3, False, False), (-4.6, 3.6, False, False), (-2.2, 3.7, True, True),
            (2.2, 3.7, False, True), (4.6, 3.6, True, False)]
RES_CODES = ['472', '103', '4R7', '102']

# ---------------------------------------------------------------------------------------
# Atlas layout (1024 x 1024): board top 50 px/mm, back side 12 px/mm, small regions + swatches
# in the right-hand strip.
# ---------------------------------------------------------------------------------------
TEX_PX = 1024
PPM = 50.0
SW_COL0, SW_COLS = 908, 116
SWATCH = {'edge': 440, 'cap': 480, 'resbody': 520, 'icbody': 560, 'cavity': 600,
          'floor': 640, 'die': 680, 'mask': 720, 'pkgside': 760}
SWATCH_H = 38


def tex(name):
    return os.path.join(C.TEX, name)


def blur(arr, sigma):
    """Separable Gaussian blur of a float array (numpy; PIL cannot blur float images)."""
    if sigma <= 0:
        return arr
    r = max(1, int(math.ceil(3 * sigma)))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    out = np.asarray(arr, float)
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r, r)
        p = np.pad(out, pad, mode='edge')
        acc = np.zeros_like(out)
        for i, kv in enumerate(k):
            sl = [slice(None), slice(None)]
            sl[axis] = slice(i, i + out.shape[axis])
            acc += kv * p[tuple(sl)]
        out = acc
    return out


class RegionM(Region):
    """Region whose mm x axis may run right-to-left (mirrored back side)."""

    def k(self, s=None):
        return abs(super().k(s))


def regions(ss=1):
    A = TEX_PX
    R = {}
    R['top'] = Region(A, A, -BW / 2, BW / 2, -BD / 2, BD / 2, 0, 0, 900, 800, ss=ss)
    # The back is read with the port side (Blender -y) away from the viewer, as on the page
    # once the module is flipped: rows grow with +y.
    R['bot'] = RegionM(A, A, -BW / 2, BW / 2, BD / 2, -BD / 2, 0, 808, 216, 192, ss=ss)
    R['pd'] = Region(A, A, -PD_DIE / 2, PD_DIE / 2, -PD_DIE / 2, PD_DIE / 2, 912, 4, 108, 108,
                     ss=ss)
    # SOT-23 tops in the IC's own frame (2.9 along x, 1.6 along y), stored turned by 90 deg.
    R['sot0'] = Region(A, A, -1.45, 1.45, -0.8, 0.8, 908, 116, 58, 104, rot90=True, ss=ss)
    R['sot1'] = Region(A, A, -1.45, 1.45, -0.8, 0.8, 966, 116, 58, 104, rot90=True, ss=ss)
    for i in range(4):   # 0603 resistor tops (body 1.0 x 0.78 between the end caps)
        R[f'res{i}'] = Region(A, A, -0.5, 0.5, -0.39, 0.39, 908 + 58 * (i % 2),
                              224 + 44 * (i // 2), 56, 42, ss=ss)
    R['pkg'] = Region(A, A, -PKG['w'] / 2, PKG['w'] / 2, -PKG['l'] / 2, PKG['l'] / 2,
                      930, 316, 66, 112, ss=ss)
    return R


def swatch_uv(name):
    r0 = SWATCH[name]
    return ((SW_COL0 + SW_COLS / 2) / TEX_PX, 1.0 - (r0 + SWATCH_H / 2) / TEX_PX)


# ---------------------------------------------------------------------------------------
# Small geometry helpers
# ---------------------------------------------------------------------------------------

def circle(r, seg, cx=0.0, cy=0.0):
    return [(cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg))
            for i in range(seg)]


def stadium(w, h, cx=0.0, cy=0.0, nsemi=8, nside=8):
    """CCW slot outline, long along y (h), round ends of radius w/2, no duplicate points."""
    r = w / 2
    s = h / 2 - r
    pts = []
    for i in range(nsemi):                         # top end: angle 0 .. 180 (exclusive)
        a = math.pi * i / nsemi
        pts.append((cx + r * math.cos(a), cy + s + r * math.sin(a)))
    for i in range(nside):                         # left side going down
        pts.append((cx - r, cy + s - 2 * s * i / nside))
    for i in range(nsemi):                         # bottom end: 180 .. 360
        a = math.pi + math.pi * i / nsemi
        pts.append((cx + r * math.cos(a), cy - s + r * math.sin(a)))
    for i in range(nside):                         # right side going up
        pts.append((cx + r, cy - s + 2 * s * i / nside))
    return pts


def rsq_radius(h, rc, th):
    """Distance from the centre of a rounded square (half-size h, corner radius rc) to its
    outline along the ray at angle th."""
    c, s = abs(math.cos(th)), abs(math.sin(th))
    c, s = max(c, s), min(c, s)                   # fold into 0..45 degrees
    if rc <= 0.0 or h * s <= (h - rc) * c:        # the ray meets a flat side
        return h / c
    b = (h - rc) * (c + s)                        # else the corner arc centred (h-rc, h-rc)
    return b + math.sqrt(max(b * b - 2 * (h - rc) ** 2 + rc * rc, 0.0))


def square_loop(x, y, h, rc, n=16, R=0.0, w=0.0):
    """n CCW points at uniform polar angles around (x, y) on a rounded square, blended by w
    towards a circle of radius R. Two loops sampled at the same angles nest whenever each of
    their radii does, so a solder ring built this way always encloses the pin."""
    out = []
    for k in range(n):
        th = 2 * math.pi * k / n
        r = (1.0 - w) * rsq_radius(h, rc, th) + w * R
        out.append((x + r * math.cos(th), y + r * math.sin(th)))
    return out


def band(mb, ring_a, ring_b, mi=0):
    """Quads between two vertex rings (same count); normal = tangent x (b - a)."""
    n = len(ring_a)
    out = []
    for i in range(n):
        j = (i + 1) % n
        out.append(mb.face((ring_a[i], ring_a[j], ring_b[j], ring_b[i]), mi))
    return out


def revolve(mb, loop_fn, prof, mi=0):
    """Surface through the rings loop_fn(d) at heights z for prof = [(d, z), ...]. For CCW
    loops the normal is the profile direction turned clockwise in the (d, z) plane."""
    rings = [[mb.vert((x, y, z)) for (x, y) in loop_fn(d)] for (d, z) in prof]
    faces = []
    for a, b in zip(rings[:-1], rings[1:]):
        faces += band(mb, a, b, mi)
    return faces, rings


def cap_with_holes(mb, outer_ids, hole_loops, z, up, mi=0):
    """Planar cap at z: outer boundary = existing vertex ring, holes = 2D loops (new verts)."""
    ids = list(outer_ids)
    loops2d = [[Vector((mb.v[i][0], mb.v[i][1], 0.0)) for i in outer_ids]]
    for lp in hole_loops:
        loops2d.append([Vector((x, y, 0.0)) for (x, y) in lp])
        ids += [mb.vert((x, y, z)) for (x, y) in lp]
    flat = [p for lp in loops2d for p in lp]
    faces = []
    for (i, j, k) in tessellate_polygon(loops2d):
        cz = (flat[j] - flat[i]).cross(flat[k] - flat[i]).z
        if abs(cz) < 1e-12:
            continue
        if (cz > 0) != up:
            j, k = k, j
        faces.append(mb.face((ids[i], ids[j], ids[k]), mi))
    return faces


# ---------------------------------------------------------------------------------------
# Texture atlas
# ---------------------------------------------------------------------------------------

def passive_pads(x, y, along_y):
    """0603 land pattern: two 0.7 x 0.9 pads at +-0.8 along the part."""
    out = []
    for s in (-1, 1):
        if along_y:
            out.append((x - 0.45, y + s * 0.8 - 0.35, x + 0.45, y + s * 0.8 + 0.35))
        else:
            out.append((x + s * 0.8 - 0.35, y - 0.45, x + s * 0.8 + 0.35, y + 0.45))
    return out


def reg_pads(cx, cy):
    """SOT-23-5 pads; the IC is turned +90 deg, so its 3-pin side faces +x."""
    out = []
    rot = Matrix.Rotation(math.pi / 2, 2)
    for (px, py) in ((-0.95, -1.15), (0.0, -1.15), (0.95, -1.15), (-0.95, 1.15), (0.95, 1.15)):
        q = rot @ Vector((px, py))
        hw, hh = (0.5, 0.3)          # after the turn: long side of the pad along x
        out.append((cx + q.x - hw, cy + q.y - hh, cx + q.x + hw, cy + q.y + hh))
    return out


TRACES = [
    # (points (Blender x, y), width) - copper under the black mask, only the sheen shows
    ([(-5.4, 5.45), (-5.4, 4.4), (-6.3, 3.5), (-6.3, 1.0)], 0.25),          # VIN -> U2
    ([(-3.6, 5.45), (-3.6, 4.7), (-3.0, 4.1), (-1.0, 4.1), (-0.6, 3.6)], 0.18),  # SDA
    ([(-1.8, 5.45), (-1.8, 4.9), (-1.0, 4.4), (0.6, 4.4), (0.9, 3.5)], 0.18),   # SCL
    ([(5.4, 5.45), (5.4, 4.6), (3.4, 4.6), (2.4, 3.9)], 0.3),               # GND
    ([(0.0, 5.45), (0.0, 4.95)], 0.18),                                      # INT -> via
    ([(1.8, 5.45), (1.8, 5.0), (3.0, 5.0)], 0.18),
    ([(3.6, 5.45), (3.6, 5.1)], 0.18),
    ([(-4.0, -0.4), (-2.6, -0.4), (-2.0, 0.2)], 0.22),                        # U2 -> U1
    ([(4.0, -0.4), (2.6, -0.4), (2.0, -1.0)], 0.22),                          # U3 -> U1
    ([(-4.9, -1.9), (-4.9, -2.7)], 0.22),
    ([(4.9, -1.9), (4.9, -2.7)], 0.22),
    ([(-3.6, -5.45), (-3.6, -4.6), (-2.6, -4.6)], 0.2),
    ([(3.6, -5.45), (3.6, -4.6), (2.6, -4.6)], 0.2),
    ([(0.0, -5.45), (0.0, -3.3)], 0.3),
    ([(-1.8, -5.45), (-1.8, -5.0), (-0.9, -4.2), (-0.9, -3.3)], 0.18),
    ([(1.8, -5.45), (1.8, -5.0), (0.9, -4.2), (0.9, -3.3)], 0.18),
    ([(-5.5, 2.9), (-6.4, 2.0)], 0.18),
    ([(5.5, 2.9), (6.3, 2.1), (6.3, -2.4), (5.5, -2.9)], 0.18),
]
VIAS = [(-6.4, 6.9), (6.4, -6.9), (-6.3, 1.0), (6.2, -2.4), (-1.0, 5.0), (2.9, 5.0), (0.0, 4.95),
        (-6.4, -6.0), (6.4, 6.0), (0.0, -4.85), (-2.6, -4.6), (2.6, -4.6)]
OPEN_VIAS = [(-7.3, 6.75), (7.3, -6.75)]


def paint_atlas():
    a = Atlas(TEX_PX, TEX_PX, ss=3)
    R = regions(a.ss)
    top, bot = R['top'], R['bot']
    h, w = a.h, a.w

    # --- black solder mask everywhere: faint mottling + orange-peel relief
    mott = smooth_noise((h, w), (10, 10), seed=31, octaves=3)
    a.col[:] = hexc('#0d0e11')[None, None, :] * (1.0 + 0.10 * mott)[..., None]
    a.rough[:] = 0.27 + 0.04 * mott
    a.metal[:] = 0.0
    a.height = 0.0025 * smooth_noise((h, w), (70, 70), seed=32, octaves=2)

    # --- traces and tented vias (copper under the mask: a touch lighter, raised, glossier)
    img, d = a.new_mask()
    for pts, wd in TRACES:
        top.line(d, pts, wd)
    for (x, y) in VIAS:
        top.circle(d, x, y, 0.3)
    for (x, y) in VIAS[:4]:
        bot.circle(d, x, y, 0.3)
    m = a.finish_mask(img)
    a.paint(m, col='#121418', rough=0.21)
    a.height += 0.011 * blur(m, 1.2)
    img, d = a.new_mask()                     # via drill dimples
    for (x, y) in VIAS:
        top.circle(d, x, y, 0.13)
    m = a.finish_mask(img)
    a.paint(m, col='#050506')
    a.height -= 0.02 * blur(m, 0.8)

    # --- tinned pads (solder-coated copper) and open gold vias
    img, d = a.new_mask()
    for (x, z, _cap, along_z) in PASSIVES:
        for (x0, y0, x1, y1) in passive_pads(x, -z, along_z):
            top.rect(d, x0, y0, x1, y1, r=0.06)
    for cx in REG_X:
        for (x0, y0, x1, y1) in reg_pads(cx, REG_Y):
            top.rect(d, x0, y0, x1, y1, r=0.05)
    m = a.finish_mask(img)
    pads = m                                  # silkscreen is clipped off these (see below)
    sheen = smooth_noise((h, w), (40, 40), seed=33, octaves=2)
    a.paint(m, col=np.stack([0.80 + 0.04 * sheen, 0.82 + 0.04 * sheen, 0.85 + 0.04 * sheen], -1),
            rough=0.22, metal=1.0)
    a.height += 0.03 * blur(m, 0.8)
    img, d = a.new_mask()
    for (x, y) in OPEN_VIAS:
        top.circle(d, x, y, 0.32)
    m = a.finish_mask(img)
    pads = np.maximum(pads, m)
    a.paint(m, col='#e2b85c', rough=0.22, metal=1.0)
    a.height += 0.025 * m
    img, d = a.new_mask()
    for (x, y) in OPEN_VIAS:
        top.circle(d, x, y, 0.14)
    m = a.finish_mask(img)
    a.paint(m, col='#030303', rough=0.9, metal=0.0)

    # --- silkscreen, top
    img, d = a.new_mask()
    for (x, y), s in zip(HOLES_A, LABELS_A):
        top.text(img, s, x, 7.38, 0.62, FONT_SANS_B)
    top.text(img, 'MAX30102', 0.0, -7.4, 0.66, FONT_SANS_B, spacing_mm=0.03)
    # U1 outline: short corner brackets just outside the body, plus the pin-1 dot. At the LED
    # end (-y) the 0603 pads come within 0.1 mm of the body (|x| >= 1.75), so those corners
    # keep only an end leg that stops short of them (the pad clip below is the safety net).
    ox, oy = PKG['w'] / 2 + 0.15, PKG['l'] / 2 + 0.15
    leg, lw = 0.5, 0.12
    x_led = 1.6
    for sx in (-1, 1):
        top.line(d, [(sx * (ox - leg), oy), (sx * ox, oy), (sx * ox, oy - leg)], lw)
        top.line(d, [(sx * (x_led - leg), -oy), (sx * x_led, -oy)], lw)
    top.circle(d, -1.2, -oy - 0.33, 0.15)
    top.text(img, 'U1', -ox - 0.6, 0.9, 0.55, FONT_SANS_B, rot=90.0)
    # SOT-23-5 ends and refdes
    for i, cx in enumerate(REG_X):
        for sy in (-1, 1):
            top.line(d, [(cx - 0.55, REG_Y + sy * 1.72), (cx + 0.55, REG_Y + sy * 1.72)], lw)
        top.circle(d, cx + 1.25, REG_Y - 1.75, 0.12)
        top.text(img, f'U{2 + i}', cx, REG_Y + 2.25, 0.5, FONT_SANS_B)
    m = a.finish_mask(img)
    # like a real board: no ink on the pads (and their solder fillets), 0.06 mm clearance
    keep_out = Image.fromarray((np.clip(pads, 0, 1) * 255).astype(np.uint8))
    keep_out = np.asarray(keep_out.filter(ImageFilter.MaxFilter(2 * int(round(0.06 * PPM)) + 1)),
                          float) / 255.0
    m = m * (1.0 - keep_out)
    a.paint(m, col='#e9ece7', rough=0.62, metal=0.0)
    a.height += 0.016 * blur(m, 0.6)

    # --- back side: pin names (mirrored region reads correctly from below) + a module name
    img, d = a.new_mask()
    for (x, y), s in zip(HOLES_A, LABELS_A):
        bot.text(img, s, x, 7.4, 0.62, FONT_SANS_B)
    bot.text(img, 'MAX30102', 0.0, 0.7, 1.4, FONT_SANS_B)
    bot.text(img, 'HR / SpO2', 0.0, -1.4, 0.9, FONT_SANS)
    bot.outline_rect(d, -2.6, -3.9, 2.6, -2.7, 0.12)
    m = a.finish_mask(img)
    a.paint(m, col='#e2e5e0', rough=0.62, metal=0.0)

    # --- SOT-23-5 tops (laser marking), resistor codes, package top
    for key, code in (('sot0', '65Z5'), ('sot1', '662K')):
        img, d = a.new_mask()
        R[key].fill(d)
        a.paint(a.finish_mask(img), col='#16171a', rough=0.55, metal=0.0, height=0.0)
        img, d = a.new_mask()
        R[key].text(img, code, 0.0, 0.0, 0.62, FONT_SANS)
        R[key].circle(d, -1.05, -0.42, 0.12)
        a.paint(a.finish_mask(img), col='#8d9196', rough=0.7)
    for i, code in enumerate(RES_CODES):
        r = R[f'res{i}']
        img, d = a.new_mask()
        r.fill(d)
        a.paint(a.finish_mask(img), col='#101113', rough=0.45, metal=0.0, height=0.0)
        img, d = a.new_mask()
        r.text(img, code, 0.0, 0.0, 0.46, FONT_SANS)
        a.paint(a.finish_mask(img), col='#d7d9d6', rough=0.6)
    img, d = a.new_mask()
    R['pkg'].fill(d)
    a.paint(a.finish_mask(img), col='#1b1d21', rough=0.5, metal=0.0, height=0.0)
    img, d = a.new_mask()
    R['pkg'].circle(d, -1.3, -2.45, 0.12)
    for wd in (WIN_LED, WIN_PD):         # light rim of the clear windows (as on the photo)
        R['pkg'].rect(d, -wd['w'] / 2 - 0.1, wd['cy'] - wd['l'] / 2 - 0.1,
                      wd['w'] / 2 + 0.1, wd['cy'] + wd['l'] / 2 + 0.1, r=0.22)
    m = a.finish_mask(img)
    a.paint(m, col='#7d8288', rough=0.35)

    # --- photodiode die: dark silicon, reddish-brown active area, metal ring, bond pads
    pd = R['pd']
    img, d = a.new_mask()
    pd.fill(d)
    a.paint(a.finish_mask(img), col='#2a1d16', rough=0.3, metal=0.15, height=0.0)
    img, d = a.new_mask()
    pd.rect(d, -0.6, -0.6, 0.6, 0.6, r=0.05)
    m = a.finish_mask(img)
    a.paint(m, col='#5e2e1c', rough=0.16, metal=0.35)
    img, d = a.new_mask()                     # anti-reflection sheen towards the centre
    pd.rect(d, -0.42, -0.42, 0.42, 0.42, r=0.2)
    a.paint(blur(a.finish_mask(img), 6.0) * 0.6, col='#764029')
    img, d = a.new_mask()
    pd.outline_rect(d, -0.62, -0.62, 0.62, 0.62, 0.035)
    for k in range(1, 4):
        y = -0.6 + 1.2 * k / 4
        pd.line(d, [(-0.6, y), (0.6, y)], 0.02)
    pd.rect(d, -0.7, 0.52, -0.52, 0.7)
    pd.rect(d, 0.52, -0.7, 0.7, -0.52)
    a.paint(a.finish_mask(img), col='#c9a76a', rough=0.25, metal=1.0)

    # --- swatches
    looks = {'edge': ('#3d3a31', 0.62, 0.0), 'cap': ('#b49d78', 0.5, 0.0),
             'resbody': ('#1a1b1d', 0.45, 0.0), 'icbody': ('#18191c', 0.5, 0.0),
             'cavity': ('#9da2a8', 0.35, 0.0), 'floor': ('#101114', 0.6, 0.0),
             'die': ('#2a1c14', 0.35, 0.1), 'mask': ('#0d0e11', 0.27, 0.0),
             'pkgside': ('#1b1d21', 0.5, 0.0)}
    for name, r0 in SWATCH.items():
        img, d = a.new_mask()
        s = a.ss
        d.rectangle([SW_COL0 * s, r0 * s, (SW_COL0 + SW_COLS) * s - 1, (r0 + SWATCH_H) * s - 1],
                    fill=255)
        col, rough, metal = looks[name]
        a.paint(a.finish_mask(img), col=col, rough=rough, metal=metal, height=0.0)

    paths = (tex('sensor_atlas_base.png'), tex('sensor_atlas_orm.png'),
             tex('sensor_atlas_nrm.png'))
    a.save(*paths, px_per_mm=PPM, nrm_strength=1.0)
    return paths


def make_materials(paths):
    M = {}
    M['atlas'] = C.textured_material('m_sensor_atlas', paths[0], paths[1], paths[2],
                                     normal_strength=1.0, coat=0.3, coat_rough=0.12)
    M['gold'] = C.mat_gold()
    M['solder'] = C.mat_solder()
    # Clear glass: almost no diffuse (a dark tint), the look comes from its reflections.
    M['glass'] = C.material('m_sensor_glass', '#151a1f', rough=0.03, metal=0.0, coat=1.0,
                            coat_rough=0.02, alpha=0.3)
    # LED dies: black and fully rough, so the look is their own emission and scene light does
    # not wash it out; the 880 nm IR die only shows a faint dark-red glint.
    M['red'] = C.material('m_sensor_led_red', '#000000', rough=1.0,
                          emission='#ff1a2e', emission_strength=1.1)
    M['ir'] = C.material('m_sensor_led_ir', '#000000', rough=1.0,
                         emission=(0.02, 0.004, 0.006, 1.0), emission_strength=1.0)
    return M


# ---------------------------------------------------------------------------------------
# Board with real plated holes
# ---------------------------------------------------------------------------------------

def hole_fn(x, y):
    return lambda dd: circle(DRILL_R + dd, 16, x, y)


def slot_fn(x):
    return lambda dd: stadium(SLOT_DRILL[0] + 2 * dd, SLOT_DRILL[1] + 2 * dd, x, 0.0, 8, 10)


def plated(mb, loop_fn, d_ring, mi, lip=0.035):
    """Gold ring on both faces + barrel, one closed copper surface (profile in (d, z))."""
    prof = [(d_ring, Z1 - 0.012), (d_ring, Z1 + T_CU), (lip, Z1 + T_CU), (0.0, Z1 + T_CU - lip),
            (0.0, Z0 - T_CU + lip), (lip, Z0 - T_CU), (d_ring, Z0 - T_CU), (d_ring, Z0 + 0.012)]
    faces, _ = revolve(mb, loop_fn, prof, mi)
    return faces


def build_board(root, M):
    mb = MB()
    R = regions()
    top, bot = R['top'], R['bot']
    re, se = 0.1, 2

    def outline(inset):
        return rr_points(BW - 2 * inset, BD - 2 * inset, 0.8 - inset, seg=6)

    prof = []
    for k in range(se + 1):                          # bottom rounding
        t = math.radians(-90 + 90.0 * k / se)
        prof.append((re * (1 - math.cos(t)), Z0 + re * (1 + math.sin(t))))
    for k in range(se + 1):                          # top rounding
        t = math.radians(90.0 * k / se)
        prof.append((re * (1 - math.cos(t)), Z1 - re + re * math.sin(t)))
    walls, rings = revolve(mb, outline, prof, 0)

    def wall_uv(co, n):
        if n.z > 0.5:
            return top.uv(co.x, co.y)
        if n.z < -0.5:
            return bot.uv(co.x, co.y)
        return swatch_uv('edge')
    mb.uv_map(walls, wall_uv)

    holes = [hole_fn(x, y)(0.02) for (x, y) in HOLES_A + HOLES_B]
    holes += [slot_fn(sx * SLOT_X)(0.02) for sx in (-1, 1)]
    f = cap_with_holes(mb, rings[-1], holes, Z1, True, 0)
    mb.uv_map(f, lambda co, n: top.uv(co.x, co.y))
    f = cap_with_holes(mb, rings[0], holes, Z0, False, 0)
    mb.uv_map(f, lambda co, n: bot.uv(co.x, co.y))

    gold = []
    for (x, y) in HOLES_A + HOLES_B:
        gold += plated(mb, hole_fn(x, y), RING_R - DRILL_R, 1)
    for sx in (-1, 1):
        gold += plated(mb, slot_fn(sx * SLOT_X), (SLOT_OUT[0] - SLOT_DRILL[0]) / 2, 1)
    mb.uv_const(gold, (0.5, 0.5))
    return mb.build('sensor_board', [M['atlas'], M['gold']], root, smooth_angle=35.0)


# ---------------------------------------------------------------------------------------
# Components
# ---------------------------------------------------------------------------------------

def build_parts(root, M):
    """Passives, regulators, header pins and solder (atlas, solder, gold)."""
    mb = MB()
    R = regions()
    ri = 0
    for (x, z, is_cap, along_z) in PASSIVES:
        if is_cap:
            uvb = (lambda co, n: swatch_uv('cap'))
            H = 0.6
        else:
            reg = R[f'res{ri % 4}']
            ri += 1
            uvb = (lambda co, n, reg=reg: reg.uv(co.x, co.y) if n.z > 0.7 else swatch_uv('resbody'))
            H = 0.48
        chip_passive(mb, 1.6, 0.8, H, 0, 1, 1, along_y=along_z, c=(x, -z), z0=Z1 - 0.004,
                     uv_body=uvb, uv_term=lambda co, n: (0.5, 0.5),
                     uv_solder=(0.5, 0.5))
    for i, cx in enumerate(REG_X):
        reg = R[f'sot{i}']
        gullwing_ic(mb, 2.9, 1.6, 1.0, 3, 2, 0, 1, c=(cx, REG_Y), z0=Z1 + 0.02, rot=math.pi / 2,
                    pitch=0.95, lead_w=0.4, lead_t=0.12, standoff=0.06, reach=0.6, foot=0.42,
                    uv_body=lambda co, n, reg=reg: reg.uv(co.x, co.y) if n.z > 0.7 else swatch_uv('icbody'),
                    uv_lead=(0.5, 0.5), r_body=0.09)
        # solder on the lead feet
        rot = Matrix.Rotation(math.pi / 2, 2)
        for (px, py) in ((-0.95, -1.17), (0.0, -1.17), (0.95, -1.17), (-0.95, 1.17), (0.95, 1.17)):
            q = rot @ Vector((px, py))
            f = dome(mb, 0.34, 0.27, 0.1, nseg=10, nring=3, cx=cx + q.x, cy=REG_Y + q.y,
                     z0=Z1 + 0.025, mi=1, power=0.8, seed=int(40 + 10 * px + 3 * py + 7 * i),
                     wobble=0.04)
            mb.uv_const(f, (0.5, 0.5))

    # header pins through the 7-hole row: solder dome on top, fillet + pin on the back. The
    # pin section and every fillet ring are sampled at the same 16 polar angles
    # (square_loop), so the fillet wets the square pin flush: it starts 0.004 mm outside the
    # pin's rounded-square section, grows with it (offsets d) and blends (w) into the round
    # 0.56 mm meniscus at the gold ring; all its radii exceed the pin's, so no pin corner
    # can show through the solder.
    ph, prc = 0.32, 0.05                              # 0.64 mm square pin, corner radius
    fillet = [(Z0 - 0.66, 0.004, 0.0, 0.0), (Z0 - 0.5, 0.02, 0.0, 0.0),
              (Z0 - 0.32, 0.05, 0.45, 0.4), (Z0 - 0.16, 0.09, 0.5, 0.8),
              (Z0 - T_CU + 0.004, 0.0, 0.56, 1.0)]    # (z, offset d, circle R, blend w)
    for x in PIN_X:
        y = HOLES_A[0][1]
        f = dome(mb, 0.56, 0.56, 0.24, nseg=16, nring=4, cx=x, cy=y, z0=Z1 + T_CU - 0.006,
                 mi=1, power=0.75, seed=int(60 + x * 10), wobble=0.03)
        mb.uv_const(f, (0.5, 0.5))
        rings = [[mb.vert((px, py, z)) for (px, py) in square_loop(x, y, ph + d, prc + d, 16, R, w)]
                 for (z, d, R, w) in fillet]
        f = [fi for a, b in zip(rings[:-1], rings[1:]) for fi in band(mb, a, b, 1)]
        mb.uv_const(f, (0.5, 0.5))
        f, _, _ = slab(mb, lambda dd, x=x, y=y: square_loop(x, y, ph - dd, max(prc - dd, 0.0)),
                       Z0 - 1.6, Z0 - 0.045, re_bot=0.17, se=2, mi=2, cap_top=False)
        mb.uv_const(f, (0.5, 0.5))
    return mb.build('sensor_parts', [M['atlas'], M['solder'], M['gold']], root, smooth_angle=45.0)


def build_package(root, M):
    """MAX30102: moulded body with LED and photodiode windows, dies, glass."""
    mb = MB()
    R = regions()
    zb, ztop, zfl = Z1 - 0.02, Z1 + PKG['h'], Z1 + PKG['floor']
    ch = 0.05

    def outer(dd):
        return rr_points(PKG['w'] - 2 * dd, PKG['l'] - 2 * dd, PKG['r'], seg=3)

    walls, rings = revolve(mb, outer, [(0.0, zb), (0.0, ztop - ch), (ch, ztop)], 0)
    mb.uv_map(walls, lambda co, n: R['pkg'].uv(co.x, co.y) if n.z > 0.5 else swatch_uv('pkgside'))
    wins = [rr_points(wd['w'], wd['l'], 0.14, seg=3, cy=wd['cy']) for wd in (WIN_LED, WIN_PD)]
    f = cap_with_holes(mb, rings[-1], wins, ztop, True, 0)
    mb.uv_map(f, lambda co, n: R['pkg'].uv(co.x, co.y))
    cav = []
    for lp in wins:
        a = [mb.vert((x, y, zfl)) for (x, y) in lp]
        b = [mb.vert((x, y, ztop)) for (x, y) in lp]
        cav += band(mb, b, a, 0)                      # reversed: walls face the opening
        mb.uv_const([mb.face(a, 0)], swatch_uv('floor'))
    mb.uv_const(cav, swatch_uv('cavity'))

    # photodiode die (textured top) and the two LED dies
    f = rounded_box(mb, PD_DIE, PD_DIE, 0.14, 0.03, 2, c=(0.0, WIN_PD['cy'] + 0.1, zfl + 0.07),
                    mi=0)
    mb.uv_map(f, lambda co, n: R['pd'].uv(co.x, co.y - WIN_PD['cy'] - 0.1) if n.z > 0.7
              else swatch_uv('die'))
    for dx, mi in ((LED_RED_X, 2), (LED_IR_X, 3)):
        f = rounded_box(mb, 0.36, 0.36, 0.16, 0.03, 2, c=(dx, LED_DIE_Y, zfl + 0.08), mi=mi)
        mb.uv_const(f, (0.5, 0.5))
        # die attach pad under the LED (silver), a little larger than the die
        f = rounded_box(mb, 0.56, 0.56, 0.03, 0.01, 1, c=(dx, LED_DIE_Y, zfl + 0.015), mi=0)
        mb.uv_const(f, swatch_uv('cavity'))
    # clear glass in the windows, just below the frame top
    for wd in (WIN_LED, WIN_PD):
        pts = rr_points(wd['w'], wd['l'], 0.14, seg=3, cy=wd['cy'])
        mb.uv_const([mb.face([mb.vert((x, y, ztop - 0.03)) for (x, y) in pts], 1)], (0.5, 0.5))
    return mb.build('sensor_max30102', [M['atlas'], M['glass'], M['red'], M['ir']], root,
                    smooth_angle=40.0)


def build():
    root = C.new_part('sensor')
    paths = paint_atlas()
    M = make_materials(paths)
    build_board(root, M)
    build_parts(root, M)
    build_package(root, M)
    return root
