"""SuGuard main board (part_pcb).

26.5 x 32 x 1.0 mm board centred on the pivot `part_pcb` (web (0, -2.5, 3.0)); Blender local
z spans -0.5..0.5 and every component sits on z = +0.5 at the position of the TSX pcbGroup
(web (x, y, z) in the group -> Blender (x, -z, y)).

Parts: ESP32-C3-WROOM-02 (castellated module, PCB antenna overhanging the -z edge, shield can
with its laser marking), USB-C receptacle, S1/S2 tact switches, slide switch, TP4056
(ESOP-8), AP2112K (SOT-23-5), USBLC6 (SOT-23-6), STDBY/CHRG LEDs, 17 passives, battery pads.

Textures are painted with PIL/numpy into tex/pcb_*.png on every build (deterministic, a few
seconds; masks are supersampled and box-filtered, so pad and ring edges are anti-aliased).
The contact-shadow AO of the board top is baked once with Cycles against this board alone
(every other object in the scene is excluded) and cached in tex/pcb_top_ao.png, keyed by a
hash of the layout and the bake settings (tex/pcb_top_ao.key); every build multiplies the
cached 8-bit AO into the base colour. PCB_REBAKE=1 ignores the cache, PCB_NO_BAKE=1 skips a
missing bake (no contact shadows).

The board is built from its 2D profile: the 0.12 mm edge round of the outline and of the
plated holes is part of the extrusion, the caps are a constrained Delaunay triangulation
with interior vertices (no slivers), the tin rings are quad strips, and every vertex gets an
exact analytic normal (caps exactly +-Z).

Positions that deliberately differ from the old TSX layout, so that every pad keeps >= 0.15
mm of mask to the pads of other parts, to the tin rings of the mounting holes and to the vias
(pad_clearance_report()); web x, z in mm on the board:
  C3  (-2.6, 8.2)  -> (-3.7, 8.2)       C6  (-3.4, -0.2) -> (-3.3, -0.6)
  C17 (3.9, -0.2)  -> (4.25, -0.42)     R2  (-8.0, -0.4) -> (-8.0, -0.6)
  R5  (-5.6, 9.4)  -> (-5.85, 9.4)      R6  (5.6, 9.4)   -> (5.85, 9.4)
  U2 / USBLC6 (0.0, 6.6) -> (0.0, 6.45)
  S1 / S2 (-+8.0, 13.8) -> (-+7.7, 13.8)  (TSX-sized 0.6 x 0.6 legs at x +-1.7: the outer pads
                                           keep 0.29 mm of mask to the lower hole rings)
Everything else (ESP32 module, USB-C, slide switch and lever, TP4056, AP2112K, LEDs, battery
pads, holes) is at its TSX position. S1/S2 have the TSX heights (body 1.4, knob top 2.1).
"""
import hashlib
import json
import math
import os
import random

import bpy  # noqa: F401  (bpy before bmesh / mathutils)
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils import geometry as mgeo
from PIL import Image, ImageDraw, ImageFont

import common as C

W, D, T = C.BOARD['w'], C.BOARD['d'], C.BOARD['t']
TOP = T / 2.0
GEOM_VERSION = 5          # bump when component geometry changes (invalidates the AO cache)
AO_VERSION = 2            # bump when the bake changes (2: baked against this board only)
AO_SAMPLES, AO_DISTANCE = 64, 1.4

TOP_PX = (1696, 2048)     # 64 px/mm
BOT_PX = (640, 768)       # board bottom; + EDGE_PX strip for the board edges
EDGE_PX = 64
ESP_PX = (720, 800)       # 18 x 20 mm module top, 40 px/mm
SHIELD_PX = (1024, 832)   # 16.5 x 13.5 mm can, ~62 px/mm
ATLAS = 1024

CLEAR = 0.22              # copper pour clearance
SS_TOP, SS_BOT, SS_SMALL = 2, 4, 2   # supersampling of the painted masks (anti-aliasing)
SINK = 0.012              # solder fillet rims dip this far into the board (no coplanar faces)


FONT_SILK = C.font('LiberationSans-Bold.ttf')
FONT_BAR = C.font('LiberationSans-Regular.ttf')
FONT_MARK = C.font('LiberationSans-Regular.ttf')
# Inter is subset to printable ASCII, the CJK font to the 16 characters of the ESP marking
# (fonts/README.md): a character outside them renders as a box.
FONT_INTER = C.font('Inter-Regular-subset.otf')
FONT_INTER_MED = C.font('Inter-Medium-subset.otf')
FONT_INTER_SEMI = C.font('Inter-SemiBold-subset.otf')
FONT_INTER_BOLD = C.font('Inter-Bold-subset.otf')
FONT_CJK = C.font('WenQuanYiZenHei-subset.ttf')


def tex(name):
    return os.path.join(C.TEX, name)


# =======================================================================================
# Layout: web (x, z) mm on the board, y = height above the board top. Same as the TSX.
# =======================================================================================

HOLES = [(-11.3, -13.9), (11.3, -13.9), (-11.3, 13.9), (11.3, 13.9)]
HOLE_R, RING_R = 1.1, 1.6
BOARD_R = 1.2                 # corner radius of the outline
EDGE_R, EDGE_SEG = 0.12, 2    # round of the outline and of the hole barrels (part of the profile)
HOLE_SEG = 28
OUTLINE_STEP = 1.2            # max vertex spacing along the outline's straight edges (mm)
CAP_STEP = 2.2                # spacing of the interior vertices of the cap triangulation (mm)

ESP_Z = -11.2                                 # module centre (web z)
ESP_W, ESP_D, ESP_T = 18.0, 20.0, 0.8
SHIELD_W, SHIELD_D, SHIELD_H, SHIELD_DZ = 16.5, 13.5, 2.4, 3.0
CAST_Z = [9.0 - 1.5 * i for i in range(9)]    # castellations, module-local web z
NOTCH_R = 0.36

USB_Z = D / 2 + 0.3 - 7.35 / 2                # receptacle centre (front sticks out 0.3 mm)
USB_L = 7.35
USB_LEGS = [(-1, -2.4), (1, -2.4), (-1, 1.6), (1, 1.6)]   # side, local z of the THT legs
USB_LEADS_X = [-2.75 + 0.5 * i for i in range(12)]

TACTS = [(-7.7, 13.8), (7.7, 13.8)]   # TSX +-8.0: 0.3 mm inboard, clear of the hole rings
TACT_LEGS = [(-1, -1), (1, -1), (-1, 1), (1, 1)]           # (x side, z side)

SLIDE = dict(x=11.75, z=-5.8, w=3.0, h=1.5, d=8.5)
LEVER = dict(x=14.05, z=-5.2, w=1.7, h=1.1, d=1.5)
SLIDE_LEGS_DZ = [-1.65, -0.15, 1.35]   # between the castellations

# Gull-wing ICs: body w (x) x d (z) x h, `front` leads on +z, `back` leads on -z.
ICS = [
    dict(key='tp4056', x=-5.8, z=2.8, w=4.9, d=3.9, h=1.5, front=4, back=4, pitch=1.27,
         reach=0.65, foot=0.36, lw=0.42, lt=0.2, ym=0.6, gnd=(0, 2)),
    dict(key='sot5', x=1.6, z=1.4, w=2.9, d=1.6, h=1.1, front=2, back=3, pitch=0.95,
         reach=0.55, foot=0.3, lw=0.38, lt=0.14, ym=0.5, gnd=(3,)),
    dict(key='sot6', x=0.0, z=6.45, w=2.9, d=1.6, h=1.1, front=3, back=3, pitch=0.95,
         reach=0.55, foot=0.3, lw=0.38, lt=0.14, ym=0.5, gnd=(4,)),
]

LEDS = [(-11.7, 0.6, 'g'), (-11.7, 4.7, 'r')]   # 0603 along z

# name, x, z, length, width, height, kind, along z, resistor code, gnd pads (-end, +end)
PASSIVES = [
    ('C1', -11.2, -7.8, 2.0, 1.25, 0.9, 'cap', True, None, (False, True)),
    ('R16', -11.4, -11.0, 1.6, 0.8, 0.5, 'res', True, '103', (False, False)),
    ('C11', -1.9, 3.4, 2.0, 1.25, 0.9, 'cap', False, None, (False, True)),
    ('C17', 4.25, -0.42, 2.0, 1.25, 0.9, 'cap', False, None, (False, True)),  # TSX 3.9, -0.2
    ('C6', -3.3, -0.6, 1.6, 0.8, 0.8, 'cap', False, None, (False, True)),    # TSX -3.4, -0.2
    ('C4', -6.0, 6.4, 1.6, 0.8, 0.8, 'cap', False, None, (True, False)),
    ('C5', 4.6, 6.4, 1.6, 0.8, 0.8, 'cap', False, None, (True, False)),
    ('R1', -9.4, 5.8, 1.6, 0.8, 0.5, 'res', True, '122', (False, True)),
    ('R13', -9.4, 1.8, 1.6, 0.8, 0.5, 'res', True, '102', (False, False)),
    ('R8', 4.6, 1.4, 1.6, 0.8, 0.5, 'res', True, '103', (False, False)),
    ('R9', 6.0, 1.4, 1.6, 0.8, 0.5, 'res', True, '103', (False, False)),
    ('R5', -5.85, 9.4, 1.6, 0.8, 0.5, 'res', True, '512', (False, False)),   # TSX x -5.6
    ('R6', 5.85, 9.4, 1.6, 0.8, 0.5, 'res', True, '512', (False, False)),    # TSX x 5.6
    ('R2', -8.0, -0.6, 1.6, 0.8, 0.5, 'res', False, '102', (False, False)),  # TSX z -0.4
    ('R7', 8.4, 0.4, 1.6, 0.8, 0.5, 'res', True, '103', (False, False)),
    ('C10', 3.6, 3.6, 1.6, 0.8, 0.8, 'cap', False, None, (False, True)),
    ('C3', -3.7, 8.2, 1.0, 0.5, 0.5, 'cap', True, None, (True, False)),     # TSX x -2.6
]
RES_CODES = ['103', '122', '102', '512']

BATT_PADS = [(6.8, 3.6, 'GND'), (6.8, 6.0, 'VDD')]
TEST_POINTS = [(-12.15, -2.6), (-12.15, -4.2)]

# Copper traces: (net kind, width, points). 'gnd' traces join the pour, others get clearance.
TRACES = [
    ('sig', 0.40, [(-2.25, 8.35), (-2.25, 7.35), (-3.0, 6.6), (-5.3, 6.6)]),      # VBUS
    ('sig', 0.30, [(-3.9, 6.6), (-3.9, 5.3)]),                                    # -> VCC
    ('sig', 0.30, [(2.25, 8.35), (2.25, 7.7)]),                                   # VBUS 2
    ('sig', 0.20, [(-0.75, 8.3), (-0.75, 8.05), (-0.95, 7.85)]),                  # D- in
    ('sig', 0.20, [(0.75, 8.3), (0.75, 8.05), (0.95, 7.85)]),                     # D+ in
    ('sig', 0.20, [(-0.95, 5.3), (-0.95, 4.9), (-0.3, 4.25), (-0.3, -1.7)]),      # D-
    ('sig', 0.20, [(0.95, 5.3), (0.95, 5.0), (0.15, 4.2), (0.15, -1.7)]),         # D+
    ('sig', 0.30, [(2.55, 2.8), (2.9, 3.25)]),                                    # VOUT
    ('sig', 0.30, [(2.9, 3.95), (2.9, 4.5), (2.2, 5.2)]),                         # 3V3
    ('sig', 0.30, [(0.65, 0.0), (0.65, -0.5), (1.3, -1.15), (1.3, -1.7)]),        # VIN
    ('sig', 0.20, [(2.55, 0.0), (2.55, -0.45), (2.15, -0.85), (2.15, -1.7)]),     # EN
    ('sig', 0.30, [(-3.9, 0.3), (-3.95, -0.3)]),                                  # BAT
    ('sig', 0.30, [(-3.9, 0.45), (-3.4, 0.45), (-3.0, 0.85), (-3.0, 2.85)]),      # BAT
    ('sig', 0.30, [(-2.75, 4.05), (-2.75, 4.6), (-2.4, 5.0)]),                    # BAT
    ('sig', 0.40, [(5.55, 6.4), (6.8, 6.0)]),                                     # VDD
    ('sig', 0.40, [(6.8, 6.0), (6.8, 7.2), (6.4, 7.6)]),                          # VDD
    ('sig', 0.20, [(-6.435, 5.5), (-6.435, 5.72), (-7.2, 5.72), (-7.35, 5.87),
                   (-8.4, 5.87), (-9.1, 5.17)]),                                 # PROG
    ('sig', 0.25, [(-6.435, 0.2), (-6.85, -0.25), (-7.1, -0.6)]),                 # CHRG
    ('sig', 0.25, [(-8.9, -0.6), (-9.35, -0.6), (-9.6, -0.4)]),                   # CHRG
    ('sig', 0.25, [(-10.4, 3.4), (-10.95, 3.95), (-11.5, 3.95)]),                 # CHRG
    ('sig', 0.25, [(-5.165, 0.6), (-5.165, 1.6), (-5.8, 2.25), (-8.6, 2.25),
                   (-8.95, 2.45)]),                                              # STDBY
    ('sig', 0.25, [(-9.85, 1.13), (-10.5, 1.13), (-10.9, 1.28), (-11.45, 1.28)]),  # STDBY
    ('sig', 0.20, [(-6.0, 12.25), (-6.0, 10.2)]),                                 # RST
    ('sig', 0.20, [(-5.6, 8.45), (-6.1, 8.45), (-6.8, 9.15)]),                    # RST
    ('sig', 0.20, [(6.0, 12.25), (6.0, 10.2)]),                                   # BOOT
    ('sig', 0.20, [(5.6, 8.45), (6.1, 8.45), (6.8, 9.15)]),                       # BOOT
    ('sig', 0.30, [(7.6, 3.1), (8.05, 2.65)]),                                    # BAT-
    ('sig', 0.20, [(9.8, -5.95), (8.6, -5.95)]),                                  # SW
    ('sig', 0.20, [(-9.6, -3.7), (-10.5, -3.7), (-11.6, -2.6), (-11.9, -2.6)]),  # TX
    ('sig', 0.20, [(-9.6, -5.2), (-10.7, -5.2), (-11.7, -4.2), (-11.9, -4.2)]),  # RX
    ('gnd', 0.40, [(-11.2, -6.9), (-11.2, -6.0)]),
]
# Vias: x, z, kind ('gnd' stitching or 'sig')
VIAS = [
    (2.25, 7.7, 'sig'), (2.2, 5.2, 'sig'), (-2.4, 5.0, 'sig'), (6.4, 7.6, 'sig'),
    (-9.6, -0.4, 'sig'), (-10.4, 3.4, 'sig'), (-6.8, 9.15, 'sig'), (6.8, 9.15, 'sig'),
    (8.05, 2.65, 'sig'),
    (-7.6, 6.9, 'gnd'), (9.3, 4.7, 'gnd'), (-10.45, -4.5, 'gnd'), (10.4, 1.9, 'gnd'),
    (-4.8, -0.6, 'gnd'), (4.8, 4.8, 'gnd'), (-12.0, 8.6, 'gnd'), (-12.3, -6.2, 'gnd'),
    (12.4, 0.8, 'gnd'), (7.4, 10.2, 'gnd'), (-12.3, 11.0, 'gnd'),
    (8.0, 8.1, 'gnd'), (10.4, 8.1, 'gnd'), (-8.5, 8.6, 'gnd'), (7.55, 1.75, 'gnd'),
    (-12.3, -9.6, 'gnd'), (9.8, -0.6, 'gnd'), (-3.6, 4.4, 'gnd'), (-7.4, 10.2, 'gnd'),
    (3.1, 7.4, 'gnd'),
]

# Silkscreen labels: text, x, z, em size (mm), rotation (deg, CCW in the top view)
LABELS = [
    ('R16', -10.3, -11.0, 0.66, 90), ('C1', -10.08, -7.8, 0.62, 90),
    ('STDBY', -12.75, 0.6, 0.62, 90), ('CHRG', -12.75, 4.7, 0.62, 90),
    ('R13', -10.5, 2.2, 0.6, 90), ('R1', -9.4, 7.35, 0.6, 0),
    ('C11', -1.9, 2.15, 0.62, 0), ('C17', 5.85, -0.42, 0.6, 90),
    ('U9', 1.6, 3.45, 0.62, 0), ('U2', 2.75, 6.45, 0.62, 0),
    ('GND', 8.55, 3.6, 0.62, 90), ('VDD', 8.55, 6.0, 0.62, 90),
    ('S1', -10.3, 11.3, 0.7, 90), ('S2', 10.3, 11.3, 0.7, 90),
    ('C4', -6.0, 7.45, 0.58, 0), ('C5', 4.6, 7.45, 0.58, 0),
    ('R8', 4.6, 2.78, 0.52, 0), ('R9', 6.82, 1.4, 0.52, 90),
    ('C6', -1.75, -0.6, 0.52, 0), ('R5', -6.75, 10.35, 0.52, 90), ('R6', 6.75, 10.35, 0.52, 90),
    ('R7', 9.3, 0.4, 0.52, 90), ('C10', 3.6, 4.45, 0.52, 0), ('C3', -4.75, 8.2, 0.52, 90),
    ('TX', -12.2, -1.75, 0.48, 0), ('RX', -12.2, -5.05, 0.48, 0),
]
# Photo: the bar starts level with the GND pad and ends just above the S2-side hole's ring.
BAR = dict(x=12.0, z=7.975, w=1.42, len=8.25, text='SuGuard.Health')


def layout_key():
    """Cache key of the baked AO: the layout and the bake settings."""
    data = [GEOM_VERSION, AO_VERSION, AO_SAMPLES, AO_DISTANCE, TOP_PX, HOLES, ESP_Z, CAST_Z,
            USB_Z, TACTS, SLIDE, LEVER, ICS, LEDS, PASSIVES, BATT_PADS]
    return hashlib.sha1(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------------------
# Pads (shared by the texture and the 3D parts)
# ---------------------------------------------------------------------------------------

# Pad sizes and the solder fillets on them: every fillet toe stays >= 0.05 mm inside its
# painted pad and the fillet sides stay within the pad width (the sunk rim vertices of all
# fillets were checked against the painted pad mask: none lies outside a pad).
CHIP_PAD_EXT, CHIP_FILLET_OUT = 0.20, 0.15     # pad end / fillet toe beyond a chip termination
IC_PAD_EXT, IC_FILLET_OUT = 0.18, 0.12         # ... beyond a gull-wing lead's toe
CAST_PAD = dict(x=9.075, w=0.95, d=0.90)       # main-board pads under the castellations
CAST_FILLET = dict(out=0.48, width=0.82, height=0.74)
TACT_PAD = dict(dx=1.7, w=0.6, d=0.6)           # TSX legs: 0.6 x 0.6 at x +-1.7, z +-1.4
TACT_FOOT = 1.80                                # J-leg foot tip, switch-local |x|
TACT_FILLET_OUT = 0.12
TACT_H = dict(body=1.26, frame=1.40, knob=2.10) # tops above the board (TSX body 1.4, knob 2.1)
USB_LEG_PAD = dict(w=1.15, d=1.45, r=0.5)
SLIDE_FOOT = 0.38                               # slide-switch legs reach this far past the body
SLIDE_FILLET_OUT = 0.12


def chip_term(L):
    return L * 0.22


def chip_pads(x, z, L, Wd, along_z, gnd=(False, False), tl=None, own=None):
    tl = chip_term(L) if tl is None else tl
    a, b = L / 2 - tl - 0.05, L / 2 + CHIP_PAD_EXT     # pad span, measured from the centre
    pl, off = b - a, (a + b) / 2
    pw = Wd + 0.06
    out = []
    for k, s in enumerate((-1, 1)):
        if along_z:
            out.append(dict(shape='rect', x=x, z=z + s * off, w=pw, d=pl, gnd=gnd[k], own=own))
        else:
            out.append(dict(shape='rect', x=x + s * off, z=z, w=pl, d=pw, gnd=gnd[k], own=own))
    return out


def ic_leads(ic):
    """(x, side) per lead, side +1 = web +z. Order: front left->right, back left->right."""
    res = []
    for side, n in ((1, ic['front']), (-1, ic['back'])):
        for i in range(n):
            off = (-1 + 2 * i) * ic['pitch'] if n == 2 else (i - (n - 1) / 2.0) * ic['pitch']
            res.append((ic['x'] + off, side))
    return res


def all_pads():
    """Every copper pad of the top layer; `own` names the part a pad belongs to."""
    pads = []
    for (name, x, z, L, Wd, _h, _k, az, _c, gnd) in PASSIVES:
        pads += chip_pads(x, z, L, Wd, az, gnd, own=name)
    for (x, z, c) in LEDS:
        pads += chip_pads(x, z, 1.6, 0.8, True, (False, True), tl=0.3, own='led_' + c)
    for ic in ICS:
        for i, (lx, side) in enumerate(ic_leads(ic)):
            d0 = ic['d'] / 2 + ic['reach'] - ic['foot'] - 0.08
            d1 = ic['d'] / 2 + ic['reach'] + IC_PAD_EXT
            pads.append(dict(shape='rect', x=lx, z=ic['z'] + side * (d0 + d1) / 2,
                             w=ic['lw'] + 0.14, d=d1 - d0, gnd=i in ic['gnd'], own=ic['key']))
    for side in (-1, 1):
        for i, zc in enumerate(CAST_Z):
            pads.append(dict(shape='rect', x=side * CAST_PAD['x'], z=ESP_Z + zc, w=CAST_PAD['w'],
                             d=CAST_PAD['d'], gnd=i in (0, 8) or (side > 0 and i == 4), own='esp'))
    for i, lx in enumerate(USB_LEADS_X):
        pads.append(dict(shape='rect', x=lx, z=USB_Z - USB_L / 2 - 0.35, w=0.28, d=0.85,
                         gnd=i in (0, 11), own='usb'))
    for (s, lz) in USB_LEGS:
        pads.append(dict(shape='rrect', x=s * 4.68, z=USB_Z + lz, gnd=True, own='usb',
                         **USB_LEG_PAD))
    for k, (tx, tz) in enumerate(TACTS):
        for (sx, sz) in TACT_LEGS:
            pads.append(dict(shape='rect', x=tx + sx * TACT_PAD['dx'], z=tz + sz * 1.4,
                             w=TACT_PAD['w'], d=TACT_PAD['d'], gnd=sz > 0, own=f'S{k + 1}'))
    x0 = SLIDE['x'] - SLIDE['w'] / 2
    for dz in SLIDE_LEGS_DZ:
        a, b = x0 - SLIDE_FOOT - SLIDE_FILLET_OUT - 0.05, x0 + 0.1
        pads.append(dict(shape='rect', x=(a + b) / 2, z=SLIDE['z'] + dz, w=b - a, d=0.5,
                         gnd=False, own='slide'))
    for s in (-1, 1):
        pads.append(dict(shape='rect', x=SLIDE['x'], z=SLIDE['z'] + s * (SLIDE['d'] / 2 + 0.25),
                         w=1.45, d=0.8, gnd=True, own='slide'))
    for (x, z, n) in BATT_PADS:
        pads.append(dict(shape='circle', x=x, z=z, r=0.95, gnd=False, own='batt_' + n))
    for k, (x, z) in enumerate(TEST_POINTS):
        pads.append(dict(shape='circle', x=x, z=z, r=0.42, gnd=False, own=f'tp{k}'))
    return pads


def pad_gap(p, q):
    """Copper-to-copper distance of two pads (rects/circles, axis aligned), < 0 = overlap."""
    def box(a):
        if a['shape'] == 'circle':
            return a['x'], a['z'], 0.0, 0.0, a['r']
        r = a.get('r', 0.0) if a['shape'] == 'rrect' else 0.0
        return a['x'], a['z'], a['w'] / 2 - r, a['d'] / 2 - r, r
    # every pad = a rectangle core grown by a radius; distance between two such shapes
    x1, z1, hw1, hd1, r1 = box(p)
    x2, z2, hw2, hd2, r2 = box(q)
    dx = max(0.0, abs(x1 - x2) - hw1 - hw2)
    dz = max(0.0, abs(z1 - z2) - hd1 - hd2)
    if dx == 0.0 and dz == 0.0:
        return -min(hw1 + hw2 + r1 + r2 - abs(x1 - x2), hd1 + hd2 + r1 + r2 - abs(z1 - z2))
    return math.hypot(dx, dz) - r1 - r2


VIA_R, VIA_DRILL = 0.3, 0.16      # via copper / tented drill radius (texture)


def ring_shapes():
    """Tin rings of the plated mounting holes (isolated from the pour)."""
    return [dict(shape='circle', x=x, z=z, r=RING_R, gnd=False, own=f'hole{i}')
            for i, (x, z) in enumerate(HOLES)]


def via_shapes():
    return [dict(shape='circle', x=x, z=z, r=VIA_R, gnd=(k == 'gnd'), own=f'via{i}')
            for i, (x, z, k) in enumerate(VIAS)]


def shape_sdf(px, pz, s):
    """Signed distance from web (px, pz) to a pad / ring / via copper shape (< 0 inside)."""
    if s['shape'] == 'circle':
        return math.hypot(px - s['x'], pz - s['z']) - s['r']
    r = s.get('r', 0.0) if s['shape'] == 'rrect' else 0.0
    return rrect_sdf(px - s['x'], pz - s['z'], s['w'] / 2, s['d'] / 2, r)


def polyline_samples(pts, step=0.02):
    out = []
    for (ax, az), (bx, bz) in zip(pts[:-1], pts[1:]):
        n = max(1, int(math.ceil(math.hypot(bx - ax, bz - az) / step)))
        out += [(ax + (bx - ax) * i / n, az + (bz - az) * i / n) for i in range(n + 1)]
    return out


def poly_dist(px, pz, pts):
    """Distance from a point to a polyline's centre line."""
    best = float('inf')
    for (ax, az), (bx, bz) in zip(pts[:-1], pts[1:]):
        dx, dz = bx - ax, bz - az
        l2 = dx * dx + dz * dz
        t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / l2))
        best = min(best, math.hypot(px - ax - t * dx, pz - az - t * dz))
    return best


def copper_nets(pads, vias):
    """Union-find over pads, vias and traces: a trace joins every pad / via that contains one
    of its points and every trace it touches; GND pads, vias and traces join 'GND' (the
    pour). Returns find(item) for items ('pad' | 'via' | 'trace', index)."""
    parent = {'GND': 'GND'}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for i, p in enumerate(pads):
        if p['gnd']:
            union(('pad', i), 'GND')
    for i, v in enumerate(vias):
        if v['gnd']:
            union(('via', i), 'GND')
    for t, (kind, w, pts) in enumerate(TRACES):
        if kind == 'gnd':
            union(('trace', t), 'GND')
        for k, (x, z) in enumerate(pts):
            # a trace end connects when its round cap reaches the copper, a bend only inside it
            reach = w / 2 + 1e-6 if k in (0, len(pts) - 1) else 1e-6
            for i, p in enumerate(pads):
                if shape_sdf(x, z, p) <= reach:
                    union(('trace', t), ('pad', i))
            for i, v in enumerate(vias):
                if shape_sdf(x, z, v) <= reach:
                    union(('trace', t), ('via', i))
            for u, (_k, w2, pts2) in enumerate(TRACES):
                if u != t and poly_dist(x, z, pts2) <= w2 / 2 + 1e-6:
                    union(('trace', t), ('trace', u))
    return find


def pad_clearance_report(min_other=0.15, min_same=0.1, min_trace=0.12):
    """Every pair of top-layer copper features closer than the mask / copper web between
    them, as (gap mm, a, b) sorted by gap (< 0 = overlap):
      pads vs pads (min_other between parts, min_same within a part), pads vs hole rings and
      vias (min_other: no via in or against a pad), vias vs vias and rings (min_other), and
      signal traces vs pads, vias, rings and traces of other nets (min_trace)."""
    pads, vias, rings = all_pads(), via_shapes(), ring_shapes()
    net = copper_nets(pads, vias)
    bad = []

    def tag(s):
        return (s['own'], round(s['x'], 3), round(s['z'], 3))

    for i, p in enumerate(pads):
        for q in pads[i + 1:]:
            g = pad_gap(p, q)
            if g < (min_same if p['own'] == q['own'] else min_other):
                bad.append((round(g, 3), tag(p), tag(q)))
        for s in rings + vias:
            g = pad_gap(p, s)
            if g < min_other:
                bad.append((round(g, 3), tag(p), tag(s)))
    for i, v in enumerate(vias):
        for s in vias[i + 1:] + rings:
            g = pad_gap(v, s)
            if g < min_other:
                bad.append((round(g, 3), tag(v), tag(s)))
    for t, (kind, w, pts) in enumerate(TRACES):
        me = net(('trace', t))
        smp = polyline_samples(pts)
        name = (f'trace{t}', pts[0][0], pts[0][1])
        others = [(net(('pad', i)), p) for i, p in enumerate(pads)]
        others += [(net(('via', i)), v) for i, v in enumerate(vias)]
        others += [(None, r) for r in rings]
        for n_o, s in others:
            if n_o == me:
                continue
            g = min(shape_sdf(x, z, s) for (x, z) in smp) - w / 2
            if g < min_trace:
                bad.append((round(g, 3), name, tag(s)))
        for u in range(t + 1, len(TRACES)):
            if net(('trace', u)) == me:
                continue
            _k, w2, pts2 = TRACES[u]
            g = min(poly_dist(x, z, pts2) for (x, z) in smp) - w / 2 - w2 / 2
            if g < min_trace:
                bad.append((round(g, 3), name, (f'trace{u}', pts2[0][0], pts2[0][1])))
    return sorted(bad)


# =======================================================================================
# 2D painting helpers (PIL layers + numpy compositing)
# =======================================================================================

class Painter:
    """Greyscale PIL layers over a rectangle in web (x, z) mm; row 0 = smallest z.

    The layers are drawn `ss` times larger than the output and box-filtered down in a(), so
    every mask edge (pads, rings, traces, text) is anti-aliased with exact area coverage.
    P()/sx/sz/pw/ph describe the OUTPUT image; drawing uses H()/hx/hz internally.
    """

    def __init__(self, w_mm, d_mm, px, x0=None, z0=None, ss=1):
        self.w_mm, self.d_mm = w_mm, d_mm
        self.pw, self.ph = px
        self.ss = int(ss)
        self.sx, self.sz = self.pw / w_mm, self.ph / d_mm
        self.hx, self.hz = self.sx * self.ss, self.sz * self.ss
        self.x0 = -w_mm / 2 if x0 is None else x0
        self.z0 = -d_mm / 2 if z0 is None else z0
        self.L = {}
        self.cache = {}

    def lay(self, name):
        """The (supersampled) PIL layer to draw into."""
        im = self.L.get(name)
        if im is None:
            im = self.L[name] = Image.new('L', (self.pw * self.ss, self.ph * self.ss), 0)
        self.cache.pop(name, None)
        return im

    def P(self, x, z):
        """Output-image pixel coordinates of web (x, z)."""
        return ((x - self.x0) * self.sx, (z - self.z0) * self.sz)

    def H(self, x, z):
        """Drawing (supersampled) pixel coordinates of web (x, z)."""
        return ((x - self.x0) * self.hx, (z - self.z0) * self.hz)

    def draw(self, name):
        return ImageDraw.Draw(self.lay(name))

    def rect(self, name, x, z, w, d, val=255, r=0.0):
        ax, ay = self.H(x - w / 2, z - d / 2)
        bx, by = self.H(x + w / 2, z + d / 2)
        dr = self.draw(name)
        box = [ax, ay, bx - 1, by - 1]
        if r > 0:
            dr.rounded_rectangle(box, radius=max(1, r * self.hx), fill=val)
        else:
            dr.rectangle(box, fill=val)

    def circle(self, name, x, z, r, val=255):
        cx, cy = self.H(x, z)
        self.draw(name).ellipse([cx - r * self.hx, cy - r * self.hz, cx + r * self.hx,
                                 cy + r * self.hz], fill=val)

    def ring(self, name, x, z, r, width, val=255):
        cx, cy = self.H(x, z)
        self.draw(name).ellipse([cx - r * self.hx, cy - r * self.hz, cx + r * self.hx,
                                 cy + r * self.hz], outline=val, width=max(1, int(round(width * self.hx))))

    def poly(self, name, pts, width, val=255, caps=True):
        P = [self.H(x, z) for (x, z) in pts]
        wpx = width * self.hx
        dr = self.draw(name)
        dr.line(P, fill=val, width=max(1, int(round(wpx))), joint='curve')
        if caps:
            for (cx, cy) in (P[0], P[-1]):
                dr.ellipse([cx - wpx / 2, cy - wpx / 2, cx + wpx / 2, cy + wpx / 2], fill=val)

    def polygon(self, name, pts, val=255):
        self.draw(name).polygon([self.H(x, z) for (x, z) in pts], fill=val)

    def text(self, name, s, x, z, size, rot=0, font=FONT_SILK, val=255, fit=None, anchor='mm',
             stretch=1.0):
        """Text centred on (x, z); size = em in mm; fit = max length in mm (shrinks the font)."""
        px = max(4, int(round(size * self.hx)))
        f = ImageFont.truetype(font, px)
        if fit is not None:
            l, t, r, b = f.getbbox(s)
            if (r - l) * stretch > fit * self.hx:
                px = max(4, int(px * fit * self.hx / ((r - l) * stretch)))
                f = ImageFont.truetype(font, px)
        l, t, r, b = f.getbbox(s, anchor='mm')
        pad = 6 * self.ss
        tw, th = int(r - l + 2 * pad), int(b - t + 2 * pad)
        tmp = Image.new('L', (tw, th), 0)
        ImageDraw.Draw(tmp).text((tw / 2, th / 2), s, font=f, fill=255, anchor='mm')
        if stretch != 1.0:
            tmp = tmp.resize((max(1, int(tw * stretch)), th), Image.LANCZOS)
        if rot:
            tmp = tmp.rotate(rot, resample=Image.BICUBIC, expand=True)
        cx, cy = self.H(x, z)
        if anchor == 'lm':   # left-middle (before rotation only)
            cx += tmp.width / 2 - pad
        self.lay(name).paste(val, (int(round(cx - tmp.width / 2)), int(round(cy - tmp.height / 2))), tmp)

    def a(self, name):
        """Layer as float32 [0, 1] at the output size (area-averaged when supersampled)."""
        if name in self.cache:
            return self.cache[name]
        im = self.L.get(name)
        if im is None:
            im = self.lay(name)
        if self.ss > 1:
            im = im.resize((self.pw, self.ph), Image.BOX)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        self.cache[name] = arr
        return arr


def box_blur(a, r, axes=(0, 1)):
    if r <= 0:
        return a
    out = a.astype(np.float32)
    for axis in axes:
        pad = [(0, 0)] * out.ndim
        pad[axis] = (r + 1, r)
        xp = np.pad(out, pad, mode='edge')
        c = np.cumsum(xp, axis=axis, dtype=np.float64)
        n = out.shape[axis]
        hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
        lo = np.take(c, np.arange(0, n), axis=axis)
        out = ((hi - lo) / (2 * r + 1)).astype(np.float32)
    return out


def gauss(a, sigma):
    """Gaussian approximation by three box blurs."""
    if sigma <= 0:
        return a
    r = max(1, int(round((math.sqrt(4 * sigma * sigma + 1) - 1) / 2)))
    for _ in range(3):
        a = box_blur(a, r)
    return a


def value_noise(shape, cells, seed, octaves=3):
    """Smooth deterministic noise in [-1, 1] (bicubic-upscaled random grids)."""
    rng = np.random.RandomState(seed)
    h, w = shape
    acc = np.zeros(shape, np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        cw, ch = max(2, int(cells[0] * 2 ** o)), max(2, int(cells[1] * 2 ** o))
        g = (rng.rand(ch, cw).astype(np.float32) * 255).astype(np.uint8)
        im = Image.fromarray(g, 'L').resize((w, h), Image.BICUBIC)
        acc += amp * (np.asarray(im, np.float32) / 127.5 - 1.0)
        tot += amp
        amp *= 0.5
    return acc / tot


def srgb_to_lin(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def col(hexs):
    h = hexs.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


def mix(base, c, m):
    """base (h, w, 3) <- c (3,) or (h, w, 3) with mask m (h, w)."""
    m = m[..., None]
    return base * (1 - m) + np.asarray(c, np.float32) * m


def height_to_normal(h, px_mm, strength=1.0):
    gx = np.zeros_like(h)
    gy = np.zeros_like(h)
    gx[:, 1:-1] = (h[:, 2:] - h[:, :-2]) / (2 * px_mm)
    gy[1:-1, :] = (h[2:, :] - h[:-2, :]) / (2 * px_mm)
    nx = -gx * strength
    ny = gy * strength          # image rows grow downwards, v grows upwards
    nz = np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    n = np.stack([nx / ln, ny / ln, nz / ln], -1)
    return (n * 0.5 + 0.5)


def save_rgb(arr, path):
    Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGB').save(path, compress_level=7)


def orm_image(rough, metal, occ=None):
    occ = np.ones_like(rough) if occ is None else occ
    return np.stack([occ, rough, metal], -1)


def draw_pad(P, name, p, grow=0.0, val=255):
    if p['shape'] == 'circle':
        P.circle(name, p['x'], p['z'], p['r'] + grow, val)
    elif p['shape'] == 'rrect':
        P.rect(name, p['x'], p['z'], p['w'] + 2 * grow, p['d'] + 2 * grow, val, r=p['r'] + grow)
    else:
        P.rect(name, p['x'], p['z'], p['w'] + 2 * grow, p['d'] + 2 * grow, val,
               r=min(0.08, p['w'] / 3, p['d'] / 3) + (grow if grow > 0 else 0))


# =======================================================================================
# Board top texture
# =======================================================================================

MASK_FR4 = col('#085a39')
MASK_CU = col('#0e7a4c')
TIN = col('#c9ccd0')
SILK = col('#eef1ec')
FLUX = col('#a77a2e')


def paint_top_layers(pads):
    P = Painter(W, D, TOP_PX, ss=SS_TOP)
    P.rect('pour', 0, 0, W - 0.9, D - 0.9, r=0.8)
    for (x, z) in HOLES:
        P.circle('pour', x, z, RING_R + 0.32, 0)
    for p in pads:
        draw_pad(P, 'cu', p)
        draw_pad(P, 'open', p)
        draw_pad(P, 'silkclip', p, grow=0.1)
        if not p['gnd']:
            draw_pad(P, 'clear', p, grow=CLEAR)
    for (x, z) in HOLES:
        P.circle('cu', x, z, RING_R)
        P.circle('open', x, z, RING_R)
        P.circle('silkclip', x, z, RING_R + 0.12)
        P.circle('hole', x, z, HOLE_R)
    for (kind, w, pts) in TRACES:
        P.poly('cu', pts, w)
        if kind != 'gnd':
            P.poly('clear', pts, w + 2 * CLEAR)
    for (x, z, kind) in VIAS:
        P.circle('cu', x, z, 0.3)
        P.circle('via', x, z, 0.16)
        if kind != 'gnd':
            P.circle('clear', x, z, 0.3 + CLEAR)
    # Thermal-relief style cross on a couple of GND pads is skipped; pads join the pour.

    # ---- silkscreen ----
    s = 'silk'
    lw = 0.15
    # TP4056 (short sides + pin-1 dot), SOT-23s
    for ic in ICS:
        hx = ic['w'] / 2 + 0.25
        hz = ic['d'] / 2 - 0.1
        for sx in (-1, 1):
            P.poly(s, [(ic['x'] + sx * hx, ic['z'] - hz), (ic['x'] + sx * hx, ic['z'] + hz)], lw)
    P.circle(s, -8.55, 4.55, 0.17)
    # LEDs: outline with a cathode bar
    for (x, z, c) in LEDS:
        P.poly(s, [(x - 0.62, z - 1.12), (x + 0.62, z - 1.12), (x + 0.62, z + 1.12),
                   (x - 0.62, z + 1.12), (x - 0.62, z - 1.12)], 0.12, caps=False)
        P.poly(s, [(x - 0.62, z + 1.32), (x + 0.62, z + 1.32)], 0.14)
    # USB-C side lines down to the edge
    for sx in (-1, 1):
        P.poly(s, [(sx * 5.42, USB_Z - 3.4), (sx * 5.42, D / 2 - 0.25)], lw)
    # S1 / S2: back line only (a side line would sit inside the hole ring's clip on the outer
    # side and run into the USB-C's side line on the inner side)
    for (tx, tz) in TACTS:
        P.poly(s, [(tx - 1.35, tz - 2.25), (tx + 1.35, tz - 2.25)], lw)
    # slide switch box
    sx0, sx1 = 9.9, 13.0
    P.poly(s, [(sx0, -10.4), (sx1, -10.4)], lw)
    P.poly(s, [(sx0, -1.2), (sx1, -1.2)], lw)
    P.poly(s, [(sx0, -10.4), (sx0, -1.2)], lw)
    # ESP32 module footprint corners near the board edge
    for sx in (-1, 1):
        P.poly(s, [(sx * 9.75, -1.6), (sx * 9.75, -0.95), (sx * 8.6, -0.95)], 0.13)
    P.circle(s, -10.15, -2.2, 0.16)           # pin-1 mark
    # battery pad rings
    for (x, z, _n) in BATT_PADS:
        P.ring(s, x, z, 1.17, 0.12)
    # labels
    for (txt, x, z, size, rot) in LABELS:
        P.text(s, txt, x, z, size, rot)
    # SuGuard.Health bar (knocked-out text)
    b = BAR
    P.rect(s, b['x'], b['z'], b['w'], b['len'], r=0.18)
    P.text(s, b['text'], b['x'] + 0.02, b['z'], b['w'] * 0.95, rot=90, font=FONT_BAR, val=0,
           fit=b['len'] - 0.7)
    # a few test-point rings
    return P


def compose_top(P, ao=None):
    """Returns (base_srgb, orm, normal) float arrays for the board top."""
    h, w = P.ph, P.pw
    clear = P.a('clear')
    pour = P.a('pour') * (1 - clear)
    cu = np.maximum(P.a('cu'), pour)
    op = P.a('open')
    silk = P.a('silk') * (1 - P.a('silkclip'))
    via = P.a('via')
    hole = P.a('hole')
    tin = np.clip(op * cu, 0, 1)

    n_lo = value_noise((h, w), (7, 8), 11)
    n_hi = value_noise((h, w), (60, 72), 12, octaves=2)

    # soft copper edge under the mask (the mask rounds over the copper)
    cu_soft = gauss(cu, 1.6)
    base = np.zeros((h, w, 3), np.float32) + MASK_FR4
    base = mix(base, MASK_CU, cu_soft * (1 - op))
    base *= (1.0 + 0.035 * n_lo[..., None] + 0.015 * n_hi[..., None])
    # tented via dimples: darker, a touch of the drill showing through the mask
    base = mix(base, col('#06301c'), np.clip(via * 0.85, 0, 1))
    # tinned pads
    tin_col = TIN[None, None, :] * (1.0 + 0.03 * n_hi[..., None])
    base = base * (1 - tin[..., None]) + tin_col * tin[..., None]
    base = mix(base, col('#0b0d0c'), hole)
    base = mix(base, SILK, silk)

    # flux residue around the right castellations and the USB comb (photo)
    flux = np.zeros((h, w), np.float32)
    fl = Image.new('L', (w, h), 0)
    dr = ImageDraw.Draw(fl)
    rng = random.Random(5)
    for i in range(60):
        if i < 38:
            x = 9.4 + rng.uniform(-0.5, 0.9)
            z = ESP_Z + rng.uniform(-3.2, 9.3)
        else:
            x = rng.uniform(-3.2, 3.2)
            z = USB_Z - USB_L / 2 - rng.uniform(0.0, 0.9)
        r = rng.uniform(0.08, 0.35)
        cx, cy = P.P(x, z)
        dr.ellipse([cx - r * P.sx, cy - r * P.sz * rng.uniform(0.6, 1.4), cx + r * P.sx,
                    cy + r * P.sz * rng.uniform(0.6, 1.4)], fill=int(rng.uniform(70, 160)))
    flux = gauss(np.asarray(fl, np.float32) / 255.0, 3.0) * (1 - tin * 0.7)
    base = mix(base, FLUX, np.clip(flux * 0.45, 0, 1))

    if ao is not None:
        base = lin_to_srgb(srgb_to_lin(base) * ao[..., None])

    rough = 0.30 - 0.03 * cu_soft + 0.02 * n_hi
    rough = rough * (1 - tin) + (0.24 + 0.06 * n_hi) * tin
    rough = rough * (1 - silk) + 0.62 * silk
    rough = rough * (1 - hole) + 0.85 * hole
    rough = rough * (1 - flux * 0.5) + 0.18 * flux * 0.5
    metal = tin * (1 - hole)
    orm = orm_image(np.clip(rough, 0.05, 1), np.clip(metal, 0, 1),
                    occ=ao if ao is not None else None)

    # height (mm): copper 35 um under a conformal mask, mask 20 um, HASL domes, silk 12 um
    dome = gauss(tin, 5.0)
    hgt = 0.035 * gauss(cu, 1.0)
    hgt += 0.018 * (1 - op)
    hgt += 0.03 * dome * tin
    hgt += 0.012 * gauss(silk, 0.8)
    hgt -= 0.025 * gauss(via, 1.5)
    hgt += 0.0015 * n_hi
    hgt = gauss(hgt, 1.0)
    nrm = height_to_normal(hgt, 1.0 / P.sx, strength=1.0)
    return base, orm, nrm


# =======================================================================================
# Board bottom + edge strip
# =======================================================================================

def paint_bottom():
    P = Painter(W, D, BOT_PX, ss=SS_BOT)
    P.rect('pour', 0, 0, W - 0.9, D - 0.9, r=0.8)
    for (x, z) in HOLES:
        P.circle('pour', x, z, RING_R + 0.32, 0)
        P.circle('cu', x, z, RING_R)
        P.circle('open', x, z, RING_R)
        P.circle('hole', x, z, HOLE_R)
    bottom_traces = [
        [(-9.6, -0.4), (-9.6, 2.6), (-10.4, 3.4)],
        [(2.2, 5.2), (2.2, 2.0), (3.2, 1.0), (3.2, -3.0)],
        [(-2.4, 5.0), (-1.2, 6.2), (4.5, 6.2), (5.9, 7.6), (6.4, 7.6)],
        [(2.25, 7.7), (1.5, 8.45), (-1.5, 8.45)],
        [(-6.8, 9.15), (-8.2, 7.75), (-8.2, -2.5)],
        [(6.8, 9.15), (8.8, 7.15), (8.8, -2.5)],
        [(8.05, 2.65), (9.4, 1.3), (10.6, 1.3), (11.2, 0.7), (11.2, -3.0)],
        [(10.2, -9.6), (10.2, -12.0)],
    ]
    for pts in bottom_traces:
        P.poly('cu', pts, 0.3)
        P.poly('clear', pts, 0.3 + 2 * CLEAR)
    for (x, z, kind) in VIAS:
        P.circle('cu', x, z, 0.3)
        P.circle('via', x, z, 0.16)
        if kind != 'gnd':
            P.circle('clear', x, z, 0.3 + CLEAR)
    for (s, lz) in USB_LEGS:
        p = dict(shape='rrect', x=s * 4.68, z=USB_Z + lz, **USB_LEG_PAD)
        draw_pad(P, 'cu', p)
        draw_pad(P, 'open', p)
        # soldered shell leg: solder-filled slot with the clipped leg tip in the middle
        P.rect('leg', s * 4.68, USB_Z + lz, 0.42, 0.8, r=0.12)
    # no bottom silkscreen: the real bottom side is plain mask (brief + photos)

    h, w = P.ph, P.pw
    pour = P.a('pour') * (1 - P.a('clear'))
    cu = np.maximum(P.a('cu'), pour)
    op = P.a('open')
    tin = op * cu
    n = value_noise((h, w), (6, 7), 21)
    base = np.zeros((h, w, 3), np.float32) + MASK_FR4
    base = mix(base, MASK_CU, gauss(cu, 1.0) * (1 - op))
    base *= (1.0 + 0.04 * n[..., None])
    base = mix(base, col('#06301c'), P.a('via') * 0.85)
    base = mix(base, TIN, tin)
    base = mix(base, col('#0b0d0c'), P.a('hole'))
    leg = gauss(P.a('leg'), 1.0)
    base = mix(base, col('#7c8186'), leg * 0.85)
    rough = 0.32 * (1 - tin) + 0.26 * tin
    rough = rough * (1 - leg) + 0.42 * leg
    metal = tin * (1 - P.a('hole'))

    # edge strip: mask lips at the faces, glass-epoxy core in the middle (v grows upwards)
    eh = h
    ev = 1.0 - (np.arange(eh, dtype=np.float32) + 0.5) / eh      # v of each row
    ez = (ev - 0.5) / 0.9                                        # board-local z, -0.5..0.5
    core = np.clip((0.43 - np.abs(ez)) / 0.04, 0, 1)
    ecol = np.zeros((eh, EDGE_PX, 3), np.float32) + MASK_FR4 * 1.15
    rngs = np.random.RandomState(3)
    weave = (rngs.rand(eh) * 0.06 - 0.03)[:, None, None]
    fr4 = col('#83966a') * (1.0 + weave)
    ecol = ecol * (1 - core[:, None, None]) + fr4 * core[:, None, None]
    erough = np.zeros((eh, EDGE_PX), np.float32) + (0.55 * core + 0.32 * (1 - core))[:, None]
    base = np.concatenate([base, ecol], 1)
    orm = np.concatenate([orm_image(rough, metal), orm_image(erough, np.zeros_like(erough))], 1)
    return base, orm


# =======================================================================================
# ESP32 module top (black mask, antenna meander, castellation pads)
# =======================================================================================

def paint_esp():
    P = Painter(ESP_W, ESP_D, ESP_PX, ss=SS_SMALL)   # module-local web x -9..9, z -10..10
    # ground copper under the shield, the antenna region is free of it
    P.rect('cu', 0, 3.0, 18.0, 14.0)
    # meandered inverted-F antenna
    top, bot = -9.25, -5.35
    P.poly('cu', [(-6.9, -4.0), (-6.9, top), (-5.28, top), (-5.28, bot), (-3.66, bot),
                  (-3.66, top), (-2.04, top), (-2.04, bot), (-0.42, bot), (-0.42, top),
                  (1.2, top), (1.2, bot), (2.82, bot), (2.82, top), (4.44, top), (4.44, bot),
                  (6.06, bot), (6.06, top), (7.9, top)], 0.48, caps=False)
    P.poly('cu', [(-8.1, -4.0), (-8.1, -7.4), (-6.9, -7.4)], 0.48, caps=False)   # short stub
    P.rect('cu', -6.9, -4.3, 0.9, 0.7)
    for side in (-1, 1):
        for zc in CAST_Z:
            P.rect('pad', side * 8.55, zc, 0.95, 0.9, r=0.06)
    # a few vias in the ground fill next to the antenna
    for xv in (-4.5, -1.5, 1.5, 4.5, 7.5):
        P.circle('via', xv, -3.95, 0.13)
    h, w = P.ph, P.pw
    cu = gauss(P.a('cu'), 1.2)
    pad = P.a('pad')
    n = value_noise((h, w), (6, 6), 31)
    base = np.zeros((h, w, 3), np.float32) + col('#141618')
    base = mix(base, col('#23272a'), cu * 0.9)
    base *= (1 + 0.05 * n[..., None])
    base = mix(base, col('#0a0b0c'), P.a('via'))
    base = mix(base, TIN, pad)
    rough = (0.36 - 0.06 * cu) * (1 - pad) + 0.25 * pad
    metal = pad
    hgt = gauss(0.035 * P.a('cu') + 0.02 * pad, 1.2)
    nrm = height_to_normal(hgt, 1.0 / P.sx, 1.0)
    return base, orm_image(rough, metal), nrm


# =======================================================================================
# Shield can marking (laser etched: light, matte, less metallic)
# =======================================================================================

def espressif_logo(P, name, x, z, r):
    """Filled disc with three swept arcs cut out (the Espressif mark), etched = 255."""
    P.circle(name, x, z, r)
    cx, cy = P.H(x, z)
    dr = P.draw(name)
    rp = r * P.hx
    # three concentric arcs centred left-below of the disc centre, cut out of the disc
    ox, oy = cx - rp * 0.55, cy + rp * 0.55
    for k, rr in enumerate((0.45, 0.82, 1.2)):
        R = rr * rp
        dr.arc([ox - R, oy - R, ox + R, oy + R], start=-90, end=0, fill=0,
               width=max(2, int(rp * 0.16)))
    dr.ellipse([ox - rp * 0.16, oy - rp * 0.16, ox + rp * 0.16, oy + rp * 0.16], fill=0)


def data_matrix(P, name, x0, z0, size, n=18, seed=7):
    rng = random.Random(seed)
    cell = size / n
    for r in range(n):
        for c in range(n):
            on = False
            if c == 0 or r == n - 1:
                on = True
            elif r == 0:
                on = c % 2 == 0
            elif c == n - 1:
                on = r % 2 == 1
            else:
                on = rng.random() < 0.5
            if on:
                P.rect(name, x0 + (c + 0.5) * cell, z0 + (r + 0.5) * cell, cell * 1.02, cell * 1.02)


def paint_shield():
    P = Painter(SHIELD_W, SHIELD_D, SHIELD_PX, ss=SS_SMALL)   # can-local x -8.25..8.25, z -6.75..6.75
    X = lambda mx: mx - SHIELD_W / 2            # noqa: E731  (mm from the left edge)
    Z = lambda mz: mz - SHIELD_D / 2            # noqa: E731  (mm from the antenna edge)
    e = 'etch'
    espressif_logo(P, e, X(4.95), Z(1.95), 0.78)
    P.text(e, 'ESPRESSIF', X(6.0), Z(1.98), 1.55, font=FONT_INTER_BOLD, anchor='lm', fit=7.3)
    P.text(e, 'ESP32-C3-WROOM-02', X(8.55), Z(3.62), 1.2, font=FONT_INTER_MED, fit=11.4)
    # CE
    P.text(e, 'CE', X(2.55), Z(4.95), 1.25, font=FONT_INTER_SEMI)
    # Japanese giteki mark (R in a circle) + number
    P.ring(e, X(4.45), Z(4.95), 0.42, 0.09)
    P.text(e, 'R', X(4.45), Z(4.97), 0.55, font=FONT_INTER_SEMI)
    P.text(e, '201-220511', X(5.05), Z(4.98), 0.36, font=FONT_INTER, anchor='lm')
    # KC mark + certificate number
    P.ring(e, X(9.0), Z(4.95), 0.3, 0.08)
    P.text(e, 'R-C-esp-ESP32C3WROOM02', X(9.45), Z(4.98), 0.34, font=FONT_INTER, anchor='lm',
           fit=5.2)
    P.text(e, 'FCC ID : 2AC7Z-ESPC3WROOM', X(1.6), Z(5.95), 0.42, font=FONT_INTER_MED,
           anchor='lm', fit=7.0)
    P.text(e, 'IC : 21098-ESPC3WROOM', X(1.6), Z(6.6), 0.42, font=FONT_INTER_MED, anchor='lm',
           fit=6.0)
    P.text(e, 'CMIIT ID : 2021DP3225', X(1.6), Z(7.25), 0.42, font=FONT_INTER_MED, anchor='lm',
           fit=6.0)
    P.text(e, '乐鑫信息科技（上海）', X(1.6), Z(8.05), 0.62, font=FONT_CJK, anchor='lm', fit=6.0)
    P.text(e, '股份有限公司', X(1.6), Z(8.85), 0.62, font=FONT_CJK, anchor='lm', fit=4.0)
    P.text(e, 'M4H4', X(3.1), Z(10.35), 0.72, font=FONT_INTER_MED, anchor='lm')
    data_matrix(P, e, X(9.05), Z(7.15), 4.4)
    P.circle('dimple', X(1.75), Z(9.95), 0.16)

    h, w = P.ph, P.pw
    etch = P.a('etch')
    dimple = P.a('dimple')
    n = value_noise((h, w), (5, 4), 41)
    # fine horizontal brushing / stamping streaks
    rng = np.random.RandomState(42)
    streak = Image.fromarray((rng.rand(h, 24) * 255).astype(np.uint8), 'L').resize((w, h), Image.BICUBIC)
    streak = np.asarray(streak, np.float32) / 127.5 - 1.0
    base = np.zeros((h, w, 3), np.float32) + col('#c3c8ce')
    base *= (1 + 0.025 * n[..., None] + 0.015 * streak[..., None])
    base = mix(base, col('#dcdfe2'), etch)
    base = mix(base, col('#55595e'), dimple)
    rough = 0.30 + 0.04 * n + 0.03 * streak
    rough = rough * (1 - etch) + 0.72 * etch
    metal = 1.0 - 0.8 * etch
    return base, orm_image(np.clip(rough, 0.05, 1), metal)


# =======================================================================================
# Parts atlas (IC markings, resistor codes, ceramic, plastic, USB-C tongue)
# =======================================================================================

REG = {
    'epoxy': (8, 8, 56, 56),
    'plastic': (72, 8, 120, 56),
    'cap': (136, 8, 248, 120),
    'resside': (264, 8, 312, 56),
    'tp4056': (8, 136, 498, 526),        # 4.9 x 3.9 mm @ 100 px/mm
    'sot5': (520, 136, 810, 296),        # 2.9 x 1.6
    'sot6': (520, 312, 810, 472),
    'tongue': (8, 560, 430, 854),        # 6.6 x 4.6 mm @ 64 px/mm
    'tongue_side': (448, 560, 496, 608),
}
for _i, _c in enumerate(RES_CODES):
    REG['res_' + _c] = (520 + 110 * _i, 488, 610 + 110 * _i, 568)    # 0.9 x 0.8 mm body top


def reg_uv(key):
    """UV rect (u0, v0, u1, v1) of an atlas region, v0 = bottom."""
    x0, y0, x1, y1 = REG[key]
    return (x0 / ATLAS, 1 - y1 / ATLAS, x1 / ATLAS, 1 - y0 / ATLAS)


def reg_center(key):
    u0, v0, u1, v1 = reg_uv(key)
    return ((u0 + u1) / 2, (v0 + v1) / 2)


def paint_atlas():
    base = Image.new('RGB', (ATLAS, ATLAS), '#16171a')
    rough = Image.new('L', (ATLAS, ATLAS), int(0.55 * 255))
    metal = Image.new('L', (ATLAS, ATLAS), 0)
    db, dr_, dm = ImageDraw.Draw(base), ImageDraw.Draw(rough), ImageDraw.Draw(metal)

    def fill(key, c, r, m=0.0):
        x0, y0, x1, y1 = REG[key]
        db.rectangle([x0, y0, x1 - 1, y1 - 1], fill=c)
        dr_.rectangle([x0, y0, x1 - 1, y1 - 1], fill=int(r * 255))
        dm.rectangle([x0, y0, x1 - 1, y1 - 1], fill=int(m * 255))

    fill('epoxy', '#16171a', 0.55)
    fill('plastic', '#121315', 0.42)
    fill('resside', '#d9d6cf', 0.6)
    fill('tongue_side', '#1a1c20', 0.35)
    # ceramic capacitor body: mottled tan
    x0, y0, x1, y1 = REG['cap']
    rng = np.random.RandomState(9)
    cap = np.zeros((y1 - y0, x1 - x0, 3), np.float32) + col('#a8875a')
    cap *= (1 + 0.06 * (rng.rand(y1 - y0, x1 - x0, 1) - 0.5))
    base.paste(Image.fromarray((np.clip(cap, 0, 1) * 255).astype(np.uint8), 'RGB'), (x0, y0))
    dr_.rectangle([x0, y0, x1 - 1, y1 - 1], fill=int(0.5 * 255))

    def marking(key, lines, mm_w, mm_h, dot=None):
        x0, y0, x1, y1 = REG[key]
        fill(key, '#17181b', 0.58)
        sx = (x1 - x0) / mm_w
        for (txt, cx, cy, size, font) in lines:
            f = ImageFont.truetype(font, max(6, int(size * sx)))
            db.text((x0 + cx * sx, y0 + cy * sx), txt, font=f, fill='#505357', anchor='mm')
            dr_.text((x0 + cx * sx, y0 + cy * sx), txt, font=f, fill=int(0.75 * 255), anchor='mm')
        if dot is not None:
            dx, dy, rr = dot
            db.ellipse([x0 + (dx - rr) * sx, y0 + (dy - rr) * sx, x0 + (dx + rr) * sx,
                        y0 + (dy + rr) * sx], fill='#0f1012')
            dr_.ellipse([x0 + (dx - rr) * sx, y0 + (dy - rr) * sx, x0 + (dx + rr) * sx,
                         y0 + (dy + rr) * sx], fill=int(0.3 * 255))

    # Text rows are in mm from the region's top-left (= body's -x, -z corner).
    marking('tp4056', [('4056', 2.45, 1.55, 0.95, FONT_MARK), ('2318B', 2.45, 2.5, 0.66, FONT_MARK)],
            4.9, 3.9, dot=(0.75, 3.15, 0.32))
    marking('sot5', [('G3W', 1.45, 0.82, 0.62, FONT_MARK)], 2.9, 1.6)
    marking('sot6', [('UL26', 1.45, 0.82, 0.6, FONT_MARK)], 2.9, 1.6, dot=(0.38, 1.22, 0.13))
    for c in RES_CODES:
        key = 'res_' + c
        x0, y0, x1, y1 = REG[key]
        fill(key, '#121214', 0.5)
        f = ImageFont.truetype(FONT_MARK, 44)
        db.text(((x0 + x1) / 2, (y0 + y1) / 2), c, font=f, fill='#e4e4e0', anchor='mm')
        dr_.text(((x0 + x1) / 2, (y0 + y1) / 2), c, font=f, fill=int(0.7 * 255), anchor='mm')
    # USB-C tongue: dark insulator with 12 gold contacts (pitch 0.5 mm)
    x0, y0, x1, y1 = REG['tongue']
    fill('tongue', '#1b1d22', 0.35)
    sx = (x1 - x0) / 6.6
    for i in range(12):
        cx = 3.3 + (-2.75 + 0.5 * i)
        a, b = x0 + (cx - 0.125) * sx, x0 + (cx + 0.125) * sx
        # contacts start 0.25 mm behind the tongue tip (region top = tip, +z web)
        db.rectangle([a, y0 + 0.25 * sx, b, y0 + 3.85 * sx], fill='#e1b34f')
        dr_.rectangle([a, y0 + 0.25 * sx, b, y0 + 3.85 * sx], fill=int(0.22 * 255))
        dm.rectangle([a, y0 + 0.25 * sx, b, y0 + 3.85 * sx], fill=255)
    b = np.asarray(base, np.float32) / 255.0
    orm = orm_image(np.asarray(rough, np.float32) / 255.0, np.asarray(metal, np.float32) / 255.0)
    return b, orm


# =======================================================================================
# bmesh building blocks (Blender pcb-local coordinates, Z up)
# =======================================================================================

def bm_new():
    bm = bmesh.new()
    bm.loops.layers.uv.new('UVMap')
    return bm


def uv_planar(bm, faces, x0, x1, y0, y1, rect=(0.0, 0.0, 1.0, 1.0)):
    uv = bm.loops.layers.uv['UVMap']
    u0, v0, u1, v1 = rect
    for f in faces:
        for lp in f.loops:
            co = lp.vert.co
            lp[uv].uv = (u0 + (co.x - x0) / (x1 - x0) * (u1 - u0),
                         v0 + (co.y - y0) / (y1 - y0) * (v1 - v0))


def uv_const(bm, faces, uvc):
    uv = bm.loops.layers.uv['UVMap']
    for f in faces:
        for lp in f.loops:
            lp[uv].uv = uvc


def bm_box(bm, sx, sy, sz, c=(0.0, 0.0, 0.0), bevel=0.0, seg=1, mi=0):
    before = set(bm.faces)
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    for v in verts:
        v.co = Vector((v.co.x * sx + c[0], v.co.y * sy + c[1], v.co.z * sz + c[2]))
    if bevel > 0:
        edges = list(dict.fromkeys(e for v in verts for e in v.link_edges))  # ordered, not a set
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, offset_type='OFFSET', segments=seg,
                        profile=0.5, affect='EDGES', clamp_overlap=True, miter_outer='ARC')
    faces = [f for f in bm.faces if f not in before]
    for f in faces:
        f.material_index = mi
    return faces


def bm_prism(bm, outline, z0, z1, holes=(), mi_cap=0, mi_wall=0, bevel=0.0, seg=1,
             bevel_top=True, bevel_bottom=True, mi_bevel=None, cap_bottom=True):
    """Prism z0..z1 from a CCW outline (+ hole loops). cap_bottom=False leaves a single-loop
    prism open at the bottom (for a piece standing on another, its bottom is never seen)."""
    loops = [list(outline)] + [list(hh) for hh in holes]
    rb = [[bm.verts.new((x, y, z0)) for (x, y) in lp] for lp in loops]
    rt = [[bm.verts.new((x, y, z1)) for (x, y) in lp] for lp in loops]
    walls, caps = [], []
    for (b, t) in zip(rb, rt):
        n = len(b)
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((b[i], b[j], t[j], t[i]))
            f.material_index = mi_wall
            walls.append(f)
    if len(loops) > 1:
        for rings in (rt, rb):
            edges = []
            for ring in rings:
                n = len(ring)
                edges += [bm.edges.get((ring[i], ring[(i + 1) % n])) for i in range(n)]
            res = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges)
            for g in res['geom']:
                if isinstance(g, bmesh.types.BMFace):
                    g.material_index = mi_cap
                    caps.append(g)
    else:
        caps.append(bm.faces.new(rt[0]))
        if cap_bottom:
            caps.append(bm.faces.new(list(reversed(rb[0]))))
        for f in caps:
            f.material_index = mi_cap
    bmesh.ops.recalc_face_normals(bm, faces=walls + caps)
    caps[0].normal_update()
    if caps[0].normal.z < 0 and not cap_bottom:     # an open shell may come out inside-out
        for f in walls + caps:
            f.normal_flip()
    if bevel > 0:
        wallset = set(walls)
        edges = {}                     # ordered (a dict, not a set): the bevel follows its input
        zm = (z0 + z1) / 2
        for f in caps:
            for e in f.edges:
                if any(lf in wallset for lf in e.link_faces):
                    top = e.verts[0].co.z > zm
                    if (top and bevel_top) or ((not top) and bevel_bottom):
                        edges[e] = None
        res = bmesh.ops.bevel(bm, geom=list(edges), offset=bevel, offset_type='OFFSET',
                              segments=seg, profile=0.5, affect='EDGES', clamp_overlap=True,
                              miter_outer='ARC')
        for f in res['faces']:
            f.material_index = mi_wall if mi_bevel is None else mi_bevel
    # a cap triangle folded over by the bevel would face into the solid
    for f in bm.faces:
        zs = [v.co.z for v in f.verts]
        for zc, sgn in ((z1, 1.0), (z0, -1.0)):
            if all(abs(z - zc) < 1e-6 for z in zs):
                f.normal_update()
                assert f.normal.z * sgn > 0.99, f'bm_prism: folded cap face at z={zc:.3f}'
    return bm


def bm_cylinder(bm, r, z0, z1, seg=16, cx=0.0, cy=0.0, bevel_top=0.0, bseg=2, mi=0):
    ring_b = [bm.verts.new((cx + r * math.cos(2 * math.pi * i / seg),
                            cy + r * math.sin(2 * math.pi * i / seg), z0)) for i in range(seg)]
    ring_t = [bm.verts.new((v.co.x, v.co.y, z1)) for v in ring_b]
    faces = []
    for i in range(seg):
        j = (i + 1) % seg
        faces.append(bm.faces.new((ring_b[i], ring_b[j], ring_t[j], ring_t[i])))
    top = bm.faces.new(ring_t)
    bot = bm.faces.new(list(reversed(ring_b)))
    faces += [top, bot]
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = mi
    if bevel_top > 0:
        edges = [e for e in top.edges]
        res = bmesh.ops.bevel(bm, geom=edges, offset=bevel_top, offset_type='OFFSET', segments=bseg,
                              profile=0.5, affect='EDGES', clamp_overlap=True)
        for f in res['faces']:
            f.material_index = mi
    return bm


def bm_sweep(bm, pts, side, width, thick, mi=0):
    """Rectangular section (width along `side`, thickness across) swept along 3D points."""
    side = Vector(side).normalized()
    rings = []
    n = len(pts)
    for i, p in enumerate(pts):
        if i == 0:
            t = pts[1] - p
        elif i == n - 1:
            t = p - pts[i - 1]
        else:
            t = (pts[i + 1] - p).normalized() + (p - pts[i - 1]).normalized()
        t.normalize()
        nv = side.cross(t).normalized()
        ring = []
        for (a, b) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            ring.append(bm.verts.new(p + side * (a * width / 2) + nv * (b * thick / 2)))
        rings.append(ring)
    faces = []
    for ra, rb_ in zip(rings[:-1], rings[1:]):
        for k in range(4):
            k2 = (k + 1) % 4
            faces.append(bm.faces.new((ra[k], ra[k2], rb_[k2], rb_[k])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = mi
    return faces


def bm_fillet(bm, out, width, height, inner=0.0, nu=5, nv=5, mi=0, notch_r=None, p_out=1.6,
              matrix=None, sink=SINK):
    """Solder meniscus in front of a vertical face at y = 0 facing +Y (local frame), standing
    on z = 0: full height for y <= 0 (inside a termination / castellation), concave drop to
    the pad at y = out. Open surface. Its rim (the toe row and both side columns) dips `sink`
    below z = 0, so the surface pierces the board along the contact line: no face of it lies
    in (and z-fights with) the board-top plane."""
    m = matrix if matrix is not None else Matrix.Identity(4)
    grid = []
    for i in range(nu):
        y = -inner + (out + inner) * i / (nu - 1)
        if y <= 0:
            prof = 1.0
            hw = math.sqrt(max(0.0, notch_r ** 2 - y * y)) if notch_r else width / 2
            p = 6.0
        else:
            prof = max(0.0, 1.0 - y / out) ** p_out
            hw = width / 2
            p = 6.0 - 3.0 * min(1.0, y / (out * 0.4))
        row = []
        for j in range(nv):
            t = -1.0 + 2.0 * j / (nv - 1)
            z = height * prof * max(0.0, 1.0 - abs(t) ** p) ** 0.5
            if i == nu - 1 or j in (0, nv - 1) or z < 1e-6:
                z = -sink
            row.append(bm.verts.new(m @ Vector((t * hw, y, z))))
        grid.append(row)
    faces = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            a, b, c, d = grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]
            if len({a, b, c, d}) < 4:
                continue
            try:
                f = bm.faces.new((a, b, c, d))
            except ValueError:
                continue
            f.material_index = mi
            faces.append(f)
    # make sure they face up
    for f in faces:
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    return faces


def bm_dome(bm, rx, ry, h, nseg=12, nring=4, cx=0.0, cy=0.0, z0=0.0, mi=0, seed=0, wobble=0.06):
    rng = random.Random(seed)
    rings = []
    for k in range(nring):
        a = (math.pi / 2) * k / nring
        rr = math.cos(a)
        zz = z0 + h * math.sin(a)
        ring = []
        for i in range(nseg):
            phi = 2 * math.pi * i / nseg
            wob = 1.0 + wobble * rng.uniform(-1, 1)
            ring.append(bm.verts.new((cx + rx * rr * wob * math.cos(phi),
                                      cy + ry * rr * wob * math.sin(phi), zz)))
        rings.append(ring)
    top = bm.verts.new((cx, cy, z0 + h))
    faces = []
    for ra, rb_ in zip(rings[:-1], rings[1:]):
        for i in range(nseg):
            j = (i + 1) % nseg
            faces.append(bm.faces.new((ra[i], ra[j], rb_[j], rb_[i])))
    for i in range(nseg):
        j = (i + 1) % nseg
        faces.append(bm.faces.new((rings[-1][i], rings[-1][j], top)))
    for f in faces:
        f.material_index = mi
        f.normal_update()
        if f.normal.z < -0.01:
            f.normal_flip()
    return faces


class Group:
    """Accumulates bmesh pieces (with their own material lists) into one object."""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new('UVMap')
        self.mats = []

    def add(self, src, mats, matrix=None):
        m = matrix if matrix is not None else Matrix.Identity(4)
        idx = []
        for mat in mats:
            if mat not in self.mats:
                self.mats.append(mat)
            idx.append(self.mats.index(mat))
        suv = src.loops.layers.uv.get('UVMap')

        def key(f):
            co = [tuple(round(x, 5) for x in v.co) for v in f.verts]
            uv = ([tuple(round(x, 5) for x in lp[suv].uv) for lp in f.loops]
                  if suv is not None else [])
            return (f.material_index, *(round(x, 5) for x in f.calc_center_median()), len(co),
                    sorted(co), co, uv)

        # BMesh refills the slots freed by a bevel in an address-dependent order, so src.faces
        # and src.verts are not in the same order on every run. Copy the faces in a canonical
        # order and create each vertex when it is first used: the output is byte-stable.
        vmap = {}
        for f in sorted(src.faces, key=key):
            vs = []
            for v in f.verts:
                if v not in vmap:
                    vmap[v] = self.bm.verts.new(m @ v.co)
                vs.append(vmap[v])
            try:
                nf = self.bm.faces.new(vs)
            except ValueError:
                continue
            nf.material_index = idx[min(f.material_index, len(idx) - 1)]
            if suv is not None:
                for a, b in zip(nf.loops, f.loops):
                    a[self.uv].uv = b[suv].uv
        src.free()

    def finish(self, parent, angle=40.0):
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for mat in self.mats:
            me.materials.append(mat)
        obj = C.mesh_object(self.name, me, parent)
        C.smooth_by_angle(obj, angle)
        return obj


def place(x, z, y=0.0, rot_deg=0.0):
    """Matrix for a component at web (x, z) on the board top, rotated about the vertical."""
    return Matrix.Translation((x, -z, TOP + y)) @ Matrix.Rotation(math.radians(rot_deg), 4, 'Z')


# =======================================================================================
# Components
# =======================================================================================

def board_outline():
    """CCW board outline (Blender XY) as [(point, outward unit normal)]: corner arcs of
    radius BOARD_R in 8 segments, straight edges split every <= OUTLINE_STEP mm."""
    hw, hd, r = W / 2, D / 2, BOARD_R
    corners = [(hw - r, hd - r, 0.0), (-hw + r, hd - r, 90.0), (-hw + r, -hd + r, 180.0),
               (hw - r, -hd + r, 270.0)]
    out = []
    for k, (cx, cy, a0) in enumerate(corners):
        for i in range(9):
            a = math.radians(a0 + 90.0 * i / 8)
            out.append(((cx + r * math.cos(a), cy + r * math.sin(a)), (math.cos(a), math.sin(a))))
        a1 = math.radians(a0 + 90.0)
        n = (math.cos(a1), math.sin(a1))
        p0 = out[-1][0]
        nx_, ny_, b0 = corners[(k + 1) % 4]
        p1 = (nx_ + r * math.cos(math.radians(b0)), ny_ + r * math.sin(math.radians(b0)))
        m = max(1, int(math.ceil(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / OUTLINE_STEP - 1e-9)))
        for j in range(1, m):
            t = j / m
            out.append(((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t), n))
    return out


def hole_loop(x, z, r):
    """Points of a hole edge (Blender XY) with the normal pointing out of the material (into
    the hole)."""
    cx, cy = x, -z
    out = []
    for i in range(HOLE_SEG):
        a = 2 * math.pi * i / HOLE_SEG
        out.append(((cx + r * math.cos(a), cy + r * math.sin(a)), (-math.cos(a), -math.sin(a))))
    return out


def rrect_sdf(x, y, hw, hd, r):
    """Signed distance to a rounded rectangle centred on the origin (< 0 inside)."""
    qx, qy = abs(x) - (hw - r), abs(y) - (hd - r)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r


def cap_triangulation(outer_xy, ring_loops):
    """Constrained Delaunay triangulation of the board cap: inside `outer_xy`, outside the
    `ring_loops` circles, with a triangular lattice of interior vertices so that no triangle
    is a long sliver. Returns (points, triangles as index triples, CCW); points start with
    outer_xy, then the ring loops in order, then the interior vertices."""
    pts = [Vector((x, y)) for (x, y) in outer_xy]
    edges = [(i, (i + 1) % len(outer_xy)) for i in range(len(outer_xy))]
    for lp in ring_loops:
        s = len(pts)
        pts += [Vector((x, y)) for (x, y) in lp]
        edges += [(s + i, s + (i + 1) % len(lp)) for i in range(len(lp))]
    n_fixed = len(pts)
    hw, hd = W / 2 - EDGE_R, D / 2 - EDGE_R
    margin = 0.62 * CAP_STEP
    dy = CAP_STEP * math.sqrt(3) / 2
    ny = int(D / dy) + 2
    nx = int(W / CAP_STEP) + 2
    for j in range(-ny, ny + 1):
        y = j * dy
        for i in range(-nx, nx + 1):
            x = i * CAP_STEP + (CAP_STEP / 2 if j % 2 else 0.0)
            if rrect_sdf(x, y, hw, hd, BOARD_R - EDGE_R) > -margin:
                continue
            if any(math.hypot(x - hx, y + hz) < RING_R + margin for (hx, hz) in HOLES):
                continue
            pts.append(Vector((x, y)))
    vco, _e, faces, orig_v, _oe, _of = mgeo.delaunay_2d_cdt(pts, edges, [], 0, 1e-7)
    assert len(vco) == len(pts), 'the CDT merged or added vertices'
    remap = [None] * len(vco)
    for k, orig in enumerate(orig_v):
        remap[k] = orig[0]
    r_in = RING_R * math.cos(math.pi / HOLE_SEG)
    tris = []
    for f in faces:
        ids = [remap[k] for k in f]
        a, b, c = (pts[k] for k in ids)
        cx, cy = (a.x + b.x + c.x) / 3, (a.y + b.y + c.y) / 3
        if any(math.hypot(cx - hx, cy + hz) < r_in for (hx, hz) in HOLES):
            continue
        if (b - a).cross(c - a) < 0:
            ids = [ids[0], ids[2], ids[1]]
        tris.append(ids)
    return pts, tris, n_fixed


def build_board(root, M):
    """Board 26.5 x 32 x 1.0 from its profile: 0.12 mm round on the outline and the hole
    barrels, flat caps (constrained Delaunay with interior vertices), tin rings as quad
    strips, exact analytic normals on every vertex (caps exactly +-Z)."""
    bm = bm_new()
    uv = bm.loops.layers.uv['UVMap']
    vnorm = {}

    def vert(co, n):
        v = bm.verts.new(co)
        vnorm[v] = Vector(n).normalized()
        return v

    # profile rings, bottom cap edge -> top cap edge; phi = 90 deg at a cap, 0 at the wall
    phis = [90.0 - 90.0 * k / EDGE_SEG for k in range(EDGE_SEG + 1)]
    prof = [(-1.0, ph) for ph in phis] + [(1.0, ph) for ph in reversed(phis)]

    def loop_rings(loop):
        rings = []
        for (side, ph) in prof:
            f = math.radians(ph)
            s = EDGE_R * (1.0 - math.cos(f))
            z = side * (TOP - EDGE_R * (1.0 - math.sin(f)))
            rings.append([vert((p[0] - s * n[0], p[1] - s * n[1], z),
                               (n[0] * math.cos(f), n[1] * math.cos(f), side * math.sin(f)))
                          for (p, n) in loop])
        return rings

    def quad(a, b, c, d, want, mi):
        f = bm.faces.new((a, b, c, d))
        f.normal_update()
        if f.normal.dot(want) < 0:
            f.normal_flip()
        f.material_index = mi
        return f

    walls = []      # (face, kind) kind: 'top' | 'bottom' | 'edge' | 'hole'
    # --- outline: rounded edge + wall ---
    outline = board_outline()
    o_rings = loop_rings(outline)
    nb = len(prof) - 1
    for k in range(nb):
        kind = 'bottom' if k < EDGE_SEG else ('edge' if k == EDGE_SEG else 'top')
        ra, rb_ = o_rings[k], o_rings[k + 1]
        for i in range(len(outline)):
            j = (i + 1) % len(outline)
            want = vnorm[ra[i]] + vnorm[rb_[j]]
            walls.append((quad(ra[i], ra[j], rb_[j], rb_[i], want, 0), kind))
    # --- plated holes: barrel with rounded edges, tin ring strips to RING_R on both caps ---
    rings_top, rings_bot = [], []
    for (hx, hz) in HOLES:
        loop = hole_loop(hx, hz, HOLE_R)
        h_rings = loop_rings(loop)
        for k in range(nb):
            ra, rb_ = h_rings[k], h_rings[k + 1]
            for i in range(HOLE_SEG):
                j = (i + 1) % HOLE_SEG
                want = vnorm[ra[i]] + vnorm[rb_[j]]
                walls.append((quad(ra[i], ra[j], rb_[j], rb_[i], want, 2), 'hole'))
        for side, edge_ring, store in ((1.0, h_rings[-1], rings_top), (-1.0, h_rings[0], rings_bot)):
            outer = [vert((p[0] - (RING_R - HOLE_R) * n[0], p[1] - (RING_R - HOLE_R) * n[1],
                           side * TOP), (0, 0, side)) for (p, n) in loop]
            for i in range(HOLE_SEG):
                j = (i + 1) % HOLE_SEG
                walls.append((quad(edge_ring[i], edge_ring[j], outer[j], outer[i],
                                   Vector((0, 0, side)), 0), 'top' if side > 0 else 'bottom'))
            store.append(outer)
    # --- caps: one 2D triangulation, used for both faces ---
    outer_top, outer_bot = o_rings[-1], o_rings[0]
    pts, tris, n_fixed = cap_triangulation([v.co.xy for v in outer_top],
                                           [[v.co.xy for v in r] for r in rings_top])
    for side, outer, rings in ((1.0, outer_top, rings_top), (-1.0, outer_bot, rings_bot)):
        vlist = list(outer) + [v for r in rings for v in r]
        assert len(vlist) == n_fixed
        vlist += [vert((p.x, p.y, side * TOP), (0, 0, side)) for p in pts[n_fixed:]]
        for (a, b, c) in tris:
            tri = (vlist[a], vlist[b], vlist[c]) if side > 0 else (vlist[a], vlist[c], vlist[b])
            f = bm.faces.new(tri)
            f.material_index = 0
            walls.append((f, 'top' if side > 0 else 'bottom'))
    # --- materials + UVs: top texture / bottom texture / edge strip / plated barrel ---
    bfrac = BOT_PX[0] / (BOT_PX[0] + EDGE_PX)
    edge_u = (BOT_PX[0] + EDGE_PX / 2) / (BOT_PX[0] + EDGE_PX)
    for f, kind in walls:
        f.material_index = {'top': 0, 'bottom': 1, 'edge': 1, 'hole': 2}[kind]
        for lp in f.loops:
            co = lp.vert.co
            u, v = (co.x + W / 2) / W, (co.y + D / 2) / D
            if kind == 'top':
                lp[uv].uv = (u, v)
            elif kind == 'bottom':
                lp[uv].uv = (u * bfrac, v)
            elif kind == 'edge':
                lp[uv].uv = (edge_u, 0.5 + co.z * 0.9)
            else:
                lp[uv].uv = (0.0, 0.0)
    # sanity: caps face out, no slivers
    for f, kind in walls:
        zs = [v.co.z for v in f.verts]
        if all(abs(z - TOP) < 1e-6 for z in zs):
            f.normal_update()
            assert f.normal.z > 0.999, 'top cap face points down'
        elif all(abs(z + TOP) < 1e-6 for z in zs):
            f.normal_update()
            assert f.normal.z < -0.999, 'bottom cap face points up'
    min_e = min(e.calc_length() for e in bm.edges)
    assert min_e > 0.05, f'board edge shorter than 0.05 mm ({min_e:.4f})'

    bm.verts.index_update()
    normals = [None] * len(bm.verts)
    for v in bm.verts:
        normals[v.index] = vnorm[v]
    me = bpy.data.meshes.new('pcb_board')
    bm.to_mesh(me)
    bm.free()
    for mat in (M['top'], M['bottom'], M['solder']):
        me.materials.append(mat)
    me.shade_smooth()
    me.normals_split_custom_set_from_vertices([tuple(n) for n in normals])
    return C.mesh_object('pcb_board', me, root)


def esp_outline():
    """Module PCB outline (module-local Blender XY, y = -web z) with castellated notches."""
    hw, hd = ESP_W / 2, ESP_D / 2
    ys = sorted(-zc for zc in CAST_Z)
    nseg = 8
    pts = [(-hw, -hd), (hw, -hd)]
    for y in ys:                                   # right edge, upwards
        for k in range(nseg + 1):
            a = math.pi * k / nseg
            pts.append((hw - NOTCH_R * math.sin(a), y - NOTCH_R * math.cos(a)))
    pts += [(hw, hd), (-hw, hd)]
    for y in reversed(ys):                         # left edge, downwards
        for k in range(nseg + 1):
            a = math.pi * k / nseg
            pts.append((-hw + NOTCH_R * math.sin(a), y + NOTCH_R * math.cos(a)))
    return pts


def build_esp(root, M):
    oy = -ESP_Z                                     # module centre, Blender y
    g = Group('pcb_esp32')
    # --- module PCB (black FR4, castellations plated) ---
    bm = bm_new()
    pts = [(x, y + oy) for (x, y) in esp_outline()]
    bm_prism(bm, pts, TOP, TOP + ESP_T, mi_cap=0, mi_wall=0, bevel=0.035, seg=1)
    notch_c = [(s * ESP_W / 2, oy - zc) for s in (-1, 1) for zc in CAST_Z]
    for f in bm.faces:
        f.normal_update()
        c = f.calc_center_median()
        if abs(f.normal.z) < 0.8 and min((c.x - x) ** 2 + (c.y - y) ** 2 for (x, y) in notch_c) < (NOTCH_R + 0.03) ** 2:
            f.material_index = 1
    uv_planar(bm, bm.faces, -ESP_W / 2, ESP_W / 2, oy - ESP_D / 2, oy + ESP_D / 2)
    # underside (seen below the antenna overhang): plain black mask, no top-layer artwork
    under = []
    for f in bm.faces:
        f.normal_update()
        if f.normal.z < -0.8:
            f.material_index = 2
            under.append(f)
    uv_const(bm, under, reg_center('plastic'))
    g.add(bm, [M['esp'], M['solder'], M['parts']])
    # --- shield can ---
    bm = bm_new()
    cy = oy - SHIELD_DZ
    sh = C.rounded_rect_points(SHIELD_W, SHIELD_D, 0.55, seg=4, cx=0.0, cy=cy)
    bm_prism(bm, sh, TOP + ESP_T, TOP + ESP_T + SHIELD_H, bevel=0.32, seg=3, bevel_bottom=False)
    uv_planar(bm, bm.faces, -SHIELD_W / 2, SHIELD_W / 2, cy - SHIELD_D / 2, cy + SHIELD_D / 2)
    g.add(bm, [M['shield']])
    # --- solder fillets in the castellations ---
    bm = bm_new()
    for s in (-1, 1):
        for zc in CAST_Z:
            mtx = (Matrix.Translation((s * ESP_W / 2, oy - zc, TOP))
                   @ Matrix.Rotation(math.radians(-90 * s), 4, 'Z'))
            bm_fillet(bm, out=CAST_FILLET['out'], width=CAST_FILLET['width'],
                      height=CAST_FILLET['height'], inner=NOTCH_R, nu=7, nv=5,
                      notch_r=NOTCH_R, matrix=mtx, p_out=1.7)
    g.add(bm, [M['solder']])
    return g.finish(root, 40.0)


def build_usb(root, M):
    g = Group('pcb_usbc')
    # Profiles in the (x, height) plane, extruded along web z; then rotated so that the
    # extrusion axis becomes Blender -Y (front opening towards web +z).
    zb, zf = USB_Z - USB_L / 2, USB_Z + USB_L / 2
    to_board = Matrix.Translation((0, 0, TOP)) @ Matrix.Rotation(math.radians(90), 4, 'X')
    # --- shell: stadium tube with rounded rims ---
    outer = C.rounded_rect_points(8.94, 3.26, 1.5, seg=6, cx=0.0, cy=1.63)
    inner = C.rounded_rect_points(8.34, 2.66, 1.2, seg=6, cx=0.0, cy=1.63)
    bm = bm_new()
    ob = [bm.verts.new((x, y, zb)) for (x, y) in outer]
    of = [bm.verts.new((x, y, zf)) for (x, y) in outer]
    ib = [bm.verts.new((x, y, zb)) for (x, y) in inner]
    if_ = [bm.verts.new((x, y, zf)) for (x, y) in inner]
    n = len(outer)
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((ob[i], ob[j], of[j], of[i])))
        faces.append(bm.faces.new((ib[j], ib[i], if_[i], if_[j])))
        faces.append(bm.faces.new((of[i], of[j], if_[j], if_[i])))
        faces.append(bm.faces.new((ob[j], ob[i], ib[i], ib[j])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    rings = [set(of), set(if_), set(ob), set(ib)]
    edges = [e for e in bm.edges if any(e.verts[0] in s and e.verts[1] in s for s in rings)]
    bmesh.ops.bevel(bm, geom=edges, offset=0.08, offset_type='OFFSET', segments=3, profile=0.5,
                    affect='EDGES', clamp_overlap=True)
    for f in bm.faces:
        f.material_index = 0
    bm.transform(to_board)
    g.add(bm, [M['chrome']])
    # --- plastic insert at the back, tongue with contacts ---
    bm = bm_new()
    ins = C.rounded_rect_points(8.32, 2.64, 1.19, seg=6, cx=0.0, cy=1.63)
    bm_prism(bm, ins, zb + 0.02, USB_Z - 1.7, mi_cap=0, mi_wall=0)
    uv_const(bm, bm.faces, reg_center('plastic'))
    tf = bm_box(bm, 6.6, 0.7, 4.6, c=(0.0, 1.63, USB_Z + 0.6), bevel=0.12, seg=2)
    # tongue UVs: top/bottom faces map to the contact region (x across, z along)
    uv = bm.loops.layers.uv['UVMap']
    u0, v0, u1, v1 = reg_uv('tongue')
    for f in tf:
        f.normal_update()
        if abs(f.normal.y) > 0.7:
            for lp in f.loops:
                co = lp.vert.co
                fx = (co.x + 3.3) / 6.6
                fz = (co.z - (USB_Z + 0.6 - 2.3)) / 4.6     # 0 at the back, 1 at the tip
                lp[uv].uv = (u0 + fx * (u1 - u0), v0 + fz * (v1 - v0))
        else:
            for lp in f.loops:
                lp[uv].uv = reg_center('tongue_side')
    bm.transform(to_board)
    g.add(bm, [M['parts']])
    # --- 12 SMT leads behind the shell, 4 THT legs with solder ---
    bm = bm_new()
    for lx in USB_LEADS_X:
        y_back = -(zb)
        pts = [Vector((lx, y_back - 0.25, TOP + 0.32)), Vector((lx, y_back + 0.12, TOP + 0.32)),
               Vector((lx, y_back + 0.26, TOP + 0.18)), Vector((lx, y_back + 0.36, TOP + 0.06)),
               Vector((lx, y_back + 0.72, TOP + 0.06))]
        bm_sweep(bm, pts, (1, 0, 0), 0.24, 0.12, mi=0)
    for (s, lz) in USB_LEGS:
        x = s * (4.47 + 0.11)
        bm_box(bm, 0.2, 0.75, 1.5, c=(x, -(USB_Z + lz), TOP + 0.45), bevel=0.05, seg=1, mi=1)
        bm_dome(bm, 0.5, 0.62, 0.42, nseg=10, nring=3, cx=s * 4.68, cy=-(USB_Z + lz), z0=TOP,
                mi=0, seed=int(10 + s * 3 + lz * 7))
    g.add(bm, [M['solder'], M['chrome']])
    return g.finish(root, 40.0)


def build_switches(root, M):
    g = Group('pcb_switches')
    pl = reg_center('plastic')
    for (tx, tz) in TACTS:
        mtx = place(tx, tz)
        bm = bm_new()
        hb, hf, hk = TACT_H['body'], TACT_H['frame'], TACT_H['knob']
        f_base = bm_box(bm, 2.9, 3.9, hb, c=(0, 0, hb / 2), bevel=0.08, seg=1, mi=0)
        uv_const(bm, f_base, pl)
        # stamped steel cover with a round opening, two side flaps
        frame = C.rounded_rect_points(3.0, 4.0, 0.25, seg=3)
        hole = list(reversed(C.circle_points(0.84, 20)))
        sub = bm_new()
        bm_prism(sub, frame, hb, hf, holes=[hole], mi_cap=1, mi_wall=1, bevel=0.035, seg=1,
                 bevel_bottom=False)
        for f in sub.faces:
            f.material_index = 1
        for sx in (-1, 1):
            bm_box(sub, 0.1, 2.2, hf - 0.3, c=(sx * 1.505, 0, (hf + 0.3) / 2), mi=1)
        # black actuator, top TACT_H['knob'] above the board (TSX knob top 2.1)
        bm_cylinder(sub, 0.72, hb - 0.16, hk, seg=18, bevel_top=0.2, bseg=2, mi=0)
        # J-legs out of the long sides onto the TSX-sized pads (switch-local |x| 1.4..2.0):
        # foot 1.62..TACT_FOOT, fillet toe TACT_FOOT + TACT_FILLET_OUT = 1.92, i.e. 0.08 inside
        # the pad edge, 0.5 wide on a 0.6 pad
        for sx, sz in TACT_LEGS:
            y = -sz * 1.4
            pts = [Vector((sx * 1.3, y, 0.38)), Vector((sx * 1.47, y, 0.38)),
                   Vector((sx * 1.55, y, 0.25)), Vector((sx * 1.62, y, 0.06)),
                   Vector((sx * TACT_FOOT, y, 0.06))]
            bm_sweep(sub, pts, (0, 1, 0), 0.5, 0.12, mi=2)
            bm_fillet(sub, out=TACT_FILLET_OUT, width=0.5, height=0.14, inner=0.05, nu=4, nv=4,
                      mi=3,
                      matrix=Matrix.Translation((sx * TACT_FOOT, y, 0.0))
                      @ Matrix.Rotation(math.radians(-90 * sx), 4, 'Z'))
        uv_const(sub, sub.faces, pl)
        g.add(sub, [M['parts'], M['chrome'], M['solder'], M['solder']], mtx)
        g.add(bm, [M['parts']], mtx)
    # slide switch: steel box, black lever past the board edge, 3 legs + 2 end tabs
    bm = bm_new()
    sx_, sz_ = SLIDE['x'], SLIDE['z']
    bm_box(bm, SLIDE['w'], SLIDE['d'], SLIDE['h'], c=(sx_, -sz_, TOP + SLIDE['h'] / 2), bevel=0.1,
           seg=2, mi=0)
    for s in (-1, 1):
        yend = -sz_ - s * (SLIDE['d'] / 2 + 0.05)
        bm_box(bm, 1.1, 0.1, 1.2, c=(sx_, yend, TOP + 0.6), bevel=0.03, seg=1, mi=0)
        bm_box(bm, 1.1, 0.42, 0.1, c=(sx_, yend - s * 0.16, TOP + 0.05), bevel=0.03, seg=1, mi=0)
        bm_dome(bm, 0.62, 0.3, 0.16, nseg=10, nring=3, cx=sx_, cy=yend - s * 0.22, z0=TOP, mi=2,
                seed=int(40 + s))
    for dz in SLIDE_LEGS_DZ:
        y = -(sz_ + dz)
        x0 = sx_ - SLIDE['w'] / 2
        pts = [Vector((x0 + 0.15, y, TOP + 0.45)), Vector((x0 - 0.04, y, TOP + 0.45)),
               Vector((x0 - 0.12, y, TOP + 0.28)), Vector((x0 - 0.18, y, TOP + 0.06)),
               Vector((x0 - SLIDE_FOOT, y, TOP + 0.06))]
        bm_sweep(bm, pts, (0, 1, 0), 0.32, 0.12, mi=2)
        bm_fillet(bm, out=SLIDE_FILLET_OUT, width=0.36, height=0.13, inner=0.04, nu=4, nv=4,
                  mi=2, matrix=Matrix.Translation((x0 - SLIDE_FOOT, y, TOP))
                  @ Matrix.Rotation(math.radians(90), 4, 'Z'))
    bm_box(bm, LEVER['w'], LEVER['d'], LEVER['h'],
           c=(LEVER['x'], -LEVER['z'], TOP + SLIDE['h'] / 2), bevel=0.14, seg=2, mi=1)
    uv_const(bm, bm.faces, pl)
    g.add(bm, [M['steel'], M['parts'], M['solder']])
    return g.finish(root, 40.0)


def ic_body(bm, w, d, h, key, standoff=0.1, ins_b=0.06, ins_t=0.12):
    uv = bm.loops.layers.uv['UVMap']
    z0, z1 = standoff, standoff + h
    zm = z0 + 0.42 * h

    def ring(z, ins):
        return [bm.verts.new((sx * (w / 2 - ins), sy * (d / 2 - ins), z))
                for (sx, sy) in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    rb, rm, rt = ring(z0, ins_b), ring(zm, 0.0), ring(z1, ins_t)
    faces = [bm.faces.new(list(reversed(rb))), bm.faces.new(rt)]
    for ra, rc in ((rb, rm), (rm, rt)):
        for i in range(4):
            j = (i + 1) % 4
            faces.append(bm.faces.new((ra[i], ra[j], rc[j], rc[i])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    top = faces[1]
    bmesh.ops.bevel(bm, geom=list(top.edges), offset=0.05, offset_type='OFFSET', segments=1,
                    profile=0.5, affect='EDGES', clamp_overlap=True)
    allf = list(bm.faces)
    tw, td = w / 2 - ins_t, d / 2 - ins_t
    u0, v0, u1, v1 = reg_uv(key)
    ce = reg_center('epoxy')
    for f in allf:
        f.normal_update()
        is_top = f.normal.z > 0.95
        for lp in f.loops:
            co = lp.vert.co
            if is_top:
                fx = (co.x + tw) / (2 * tw)
                fy = (co.y + td) / (2 * td)
                lp[uv].uv = (u0 + fx * (u1 - u0), v0 + fy * (v1 - v0))
            else:
                lp[uv].uv = ce
        f.material_index = 0
    return allf


def build_ics(root, M):
    g = Group('pcb_ics')
    for ic in ICS:
        bm = bm_new()
        ic_body(bm, ic['w'], ic['d'], ic['h'], ic['key'])
        g.add(bm, [M['parts']], place(ic['x'], ic['z']))
        bm = bm_new()
        lt, lw = ic['lt'], ic['lw']
        ym = ic['ym']
        reach = ic['reach']
        for (lx, side) in ic_leads(ic):
            x = lx - ic['x']
            dh = ic['d'] / 2
            b = reach - ic['foot']
            prof = [(-0.12, ym), (0.2 * b, ym), (0.45 * b, ym * 0.86), (0.7 * b, ym * 0.5),
                    (0.88 * b, lt / 2 + 0.04), (b, lt / 2), (reach, lt / 2)]
            # web +z (side +1) is Blender -Y
            pts = [Vector((x, -side * (dh + dd), zz)) for (dd, zz) in prof]
            bm_sweep(bm, pts, (1, 0, 0), lw, lt, mi=0)
            mtx = (Matrix.Translation((x, -side * (dh + reach), 0.0))
                   @ Matrix.Rotation(math.radians(0 if side < 0 else 180), 4, 'Z'))
            bm_fillet(bm, out=IC_FILLET_OUT, width=lw + 0.04, height=lt * 0.9, inner=0.06,
                      nu=4, nv=4, mi=0, matrix=mtx)
        g.add(bm, [M['solder']], place(ic['x'], ic['z']))
    return g.finish(root, 40.0)


def chip_part(bm, L, Wd, H, tl, body_uv=None, top_rect=None, mi_body=0, mi_term=1,
              fillet=True, mi_fillet=1, term_bevel=True):
    """Chip component along +X on z = 0: ceramic body + two chamfered tinned end caps
    (term_bevel=False: plain boxes, 12 instead of 44 triangles each)."""
    uv = bm.loops.layers.uv['UVMap']
    lb = L - 2 * tl + 0.02
    bw, bh = Wd * 0.94, H * 0.95
    fb = bm_box(bm, lb, bw, bh, c=(0, 0, bh / 2), mi=mi_body)
    for f in fb:
        f.normal_update()
        is_top = f.normal.z > 0.9
        for lp in f.loops:
            co = lp.vert.co
            if is_top and top_rect is not None:
                u0, v0, u1, v1 = top_rect
                lp[uv].uv = (u0 + (co.x + lb / 2) / lb * (u1 - u0),
                             v0 + (co.y + bw / 2) / bw * (v1 - v0))
            else:
                lp[uv].uv = body_uv if body_uv is not None else (0, 0)
    ch = min(0.06, tl * 0.3, H * 0.2) if term_bevel else 0.0
    for s in (-1, 1):
        bm_box(bm, tl, Wd, H, c=(s * (L / 2 - tl / 2), 0, H / 2), bevel=ch, seg=1, mi=mi_term)
    if fillet:
        for s in (-1, 1):
            mtx = Matrix.Translation((s * L / 2, 0, 0)) @ Matrix.Rotation(math.radians(-90 * s), 4, 'Z')
            bm_fillet(bm, out=CHIP_FILLET_OUT, width=Wd * 0.98, height=H * 0.5, inner=0.05,
                      nu=4, nv=4, mi=mi_fillet, matrix=mtx, p_out=1.5)


def build_passives(root, M):
    g = Group('pcb_passives')
    cap_uv = reg_center('cap')
    side_uv = reg_center('epoxy')
    for (_n, x, z, L, Wd, H, kind, az, code, _g) in PASSIVES:
        bm = bm_new()
        tl = chip_term(L)
        if kind == 'cap':
            chip_part(bm, L, Wd, H, tl, body_uv=cap_uv)
        else:
            chip_part(bm, L, Wd, H, tl, body_uv=side_uv, top_rect=reg_uv('res_' + code))
        g.add(bm, [M['parts'], M['solder']], place(x, z, rot_deg=90 if az else 0))
    # LEDs: white substrate, diffused coloured lens (<= ~130 triangles each: plain end caps,
    # which the fillets cover, and an 8-point lens outline open at its hidden bottom)
    for (x, z, c) in LEDS:
        bm = bm_new()
        chip_part(bm, 1.6, 0.8, 0.28, 0.3, body_uv=reg_center('resside'), mi_body=0,
                  term_bevel=False)
        lens = C.rounded_rect_points(1.0, 0.78, 0.12, seg=1)
        bm_prism(bm, lens, 0.26, 0.62, mi_cap=2, mi_wall=2, bevel=0.08, seg=2, bevel_bottom=False,
                 cap_bottom=False)
        g.add(bm, [M['parts'], M['solder'], M['led_' + c]], place(x, z, rot_deg=90))
    # battery pads: solder blobs (the wires belong to the battery part)
    bm = bm_new()
    for i, (x, z, _n) in enumerate(BATT_PADS):
        bm_dome(bm, 0.86, 0.8, 0.5, nseg=14, nring=4, cx=x, cy=-z, z0=TOP, mi=0, seed=70 + i,
                wobble=0.05)
    for (x, z) in TEST_POINTS:
        bm_dome(bm, 0.36, 0.36, 0.08, nseg=10, nring=2, cx=x, cy=-z, z0=TOP, mi=0, seed=80)
    g.add(bm, [M['solder']])
    return g.finish(root, 50.0)


# =======================================================================================
# Textures + materials + AO bake
# =======================================================================================

def make_materials():
    M = {}
    M['top'] = C.textured_material('m_pcb_top', tex('pcb_top_base.png'), tex('pcb_top_orm.png'),
                                   tex('pcb_top_nrm.png'), normal_strength=1.0)
    M['bottom'] = C.textured_material('m_pcb_bottom', tex('pcb_bottom_base.png'),
                                      tex('pcb_bottom_orm.png'))
    M['esp'] = C.textured_material('m_pcb_esp_board', tex('pcb_esp_base.png'),
                                   tex('pcb_esp_orm.png'), tex('pcb_esp_nrm.png'),
                                   normal_strength=1.0)
    M['shield'] = C.textured_material('m_pcb_esp_shield', tex('pcb_shield_base.png'),
                                      tex('pcb_shield_orm.png'))
    M['parts'] = C.textured_material('m_pcb_parts', tex('pcb_parts_base.png'),
                                     tex('pcb_parts_orm.png'))
    M['solder'] = C.mat_solder()
    M['chrome'] = C.mat_chrome()
    # stamped steel shell of the slide switch (photo: grey, a little darker than the can)
    M['steel'] = C.material('m_pcb_steel', '#aeb4bc', rough=0.38, metal=0.9)
    M['led_g'] = C.material('m_pcb_led_green', '#2fae55', rough=0.25, emission='#2dff64',
                            emission_strength=0.55)
    M['led_r'] = C.material('m_pcb_led_red', '#c8322c', rough=0.25, emission='#ff2636',
                            emission_strength=0.55)
    # No material here has a coat. A Coat Roughness other than Blender's default (0.03) on its
    # own still makes the glTF exporter write a KHR_materials_clearcoat with no coat (three.js
    # then builds a MeshPhysicalMaterial for nothing), so put it back to the default; with
    # Coat Weight 0 it renders the same.
    for m in M.values():
        b = m.node_tree.nodes.get('Principled BSDF')
        if b is None:
            continue
        cw = b.inputs['Coat Weight']
        if not cw.is_linked and cw.default_value == 0.0:
            b.inputs['Coat Roughness'].default_value = 0.03
    return M


def write_textures(top_layers, ao):
    base, orm, nrm = compose_top(top_layers, ao)
    save_rgb(base, tex('pcb_top_base.png'))
    save_rgb(orm, tex('pcb_top_orm.png'))
    save_rgb(nrm, tex('pcb_top_nrm.png'))


def bake_top_ao(root, w_px, h_px, samples=AO_SAMPLES, distance=AO_DISTANCE):
    """Cycles AO of the board top (a plane just above it) against this board alone: every
    object outside `root` is excluded from rendering while baking, so the result does not
    depend on what else is in the scene (assemble.py builds the battery and the case first)."""
    sc = bpy.context.scene
    prev = sc.render.engine
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    C.render_threads(sc)
    if sc.world is None:
        sc.world = bpy.data.worlds.new('_pcb_bake_world')
    sc.world.light_settings.distance = distance
    img = bpy.data.images.new('_pcb_ao_bake', w_px, h_px, alpha=False, float_buffer=True)
    me = bpy.data.meshes.new('_pcb_ao_plane')
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    vs = [bm.verts.new((x, y, TOP + 0.002)) for (x, y) in
          ((-W / 2, -D / 2), (W / 2, -D / 2), (W / 2, D / 2), (-W / 2, D / 2))]
    f = bm.faces.new(vs)
    for lp in f.loops:
        lp[uvl].uv = ((lp.vert.co.x + W / 2) / W, (lp.vert.co.y + D / 2) / D)
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.new('_pcb_ao_mat')
    mat.use_nodes = True
    node = mat.node_tree.nodes.new('ShaderNodeTexImage')
    node.image = img
    mat.node_tree.nodes.active = node
    me.materials.append(mat)
    obj = bpy.data.objects.new('_pcb_ao_plane', me)
    C.link(obj, root)
    # hidden while baking: everything outside this board, and the board slab under the plane
    own = {root, obj, *root.children_recursive}
    hidden = [o for o in sc.objects
              if (o not in own or o.name == 'pcb_board') and not o.hide_render]
    try:
        for o in hidden:
            o.hide_render = True
        for o in sc.objects:
            o.select_set(False)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.bake(type='AO', margin=4, use_clear=True)
        px = np.array(img.pixels[:], dtype=np.float32).reshape(h_px, w_px, 4)[::-1, :, 0].copy()
    finally:
        for o in hidden:
            o.hide_render = False
        bpy.data.objects.remove(obj)
        bpy.data.meshes.remove(me)
        bpy.data.materials.remove(mat)
        bpy.data.images.remove(img)
        sc.render.engine = prev
    return px


def load_ao(path):
    """The cached 8-bit AO as floats (every build reads it back from the PNG)."""
    return np.asarray(Image.open(path).convert('L'), np.float32) / 255.0


def ao_to_full(ao_small, strength=0.85, gamma=1.0):
    im = Image.fromarray((np.clip(ao_small, 0, 1) * 255).astype(np.uint8), 'L')
    im = im.resize(TOP_PX, Image.BICUBIC)
    a = np.asarray(im, np.float32) / 255.0
    a = gauss(a, 1.5) ** gamma
    return 1.0 - strength * (1.0 - a)


def build():
    root = C.new_part('pcb')
    pads = all_pads()

    # ---- textures (always repainted; deterministic) ----
    top_layers = paint_top_layers(pads)
    key = layout_key()
    ao_path, key_path = tex('pcb_top_ao.png'), tex('pcb_top_ao.key')
    ao_small = None
    if os.path.exists(ao_path) and os.path.exists(key_path) and not C.env_flag('PCB_REBAKE'):
        with open(key_path) as fh:
            if fh.read().strip() == key:
                ao_small = load_ao(ao_path)
    write_textures(top_layers, ao_to_full(ao_small) if ao_small is not None else None)
    b, o = paint_bottom()
    save_rgb(b, tex('pcb_bottom_base.png'))
    save_rgb(o, tex('pcb_bottom_orm.png'))
    b, o, n = paint_esp()
    save_rgb(b, tex('pcb_esp_base.png'))
    save_rgb(o, tex('pcb_esp_orm.png'))
    save_rgb(n, tex('pcb_esp_nrm.png'))
    b, o = paint_shield()
    save_rgb(b, tex('pcb_shield_base.png'))
    save_rgb(o, tex('pcb_shield_orm.png'))
    b, o = paint_atlas()
    save_rgb(b, tex('pcb_parts_base.png'))
    save_rgb(o, tex('pcb_parts_orm.png'))

    # ---- geometry ----
    M = make_materials()
    build_board(root, M)
    build_esp(root, M)
    build_usb(root, M)
    build_switches(root, M)
    build_ics(root, M)
    build_passives(root, M)

    # ---- contact shadows: bake once, cache, multiply into the base colour ----
    if ao_small is None and not C.env_flag('PCB_NO_BAKE'):
        ao = bake_top_ao(root, TOP_PX[0] // 2, TOP_PX[1] // 2)
        Image.fromarray((np.clip(ao, 0, 1) * 255 + 0.5).astype(np.uint8), 'L').save(ao_path)
        with open(key_path, 'w') as fh:
            fh.write(key)
        # read the 8-bit PNG back, so the first build writes what every cached build writes
        write_textures(top_layers, ao_to_full(load_ao(ao_path)))
        for img in bpy.data.images:
            if img.filepath and os.path.basename(img.filepath).startswith('pcb_top_'):
                img.reload()
    # Same rule as assemble.py: every mesh here is closed or lies on a surface, so the
    # part's own GLB is exported single-sided like the assembled model.
    for m in M.values():
        m.use_backface_culling = not bool(m.get('double_sided', False))
    return root
