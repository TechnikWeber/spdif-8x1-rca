"""The board spdif-8x1-rca.kicad_pcb, the project file with its rules, and the library tables.

    python gen_pcb.py [--no-route] [--preview DIR]      # with KiCad's Python, see hardware/README.md

--preview DIR writes two PNG previews of the copper (pcbkit.render) for a quick look.
"""
import os
import sys
import json
import math

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcbnew  # noqa: E402
from pcbkit import Kit, F, B, V, render, MM, TOMM  # noqa: E402
import design as D  # noqa: E402
import models3d  # noqa: E402

PRJ = str(D.BOARD_DIR)
PCBFILE = str(D.PCB_FILE)
SCH_FILE = D.SCH_FILE.name

# ------------------------------------------------------------------ placement of the logic and the supply
# (x, y, rotation) in mm, y down, back edge at y = 0
U1P = (27.5, 46.0, 180)          # 74HC148
U2P = (27.5, 30.5, 0)            # 74HC161
U3P = (37.5, 39.0, 270)          # 74HC238
U4P = (17.0, 22.0, 0)            # 74HC14
Y_IVIA = 57.3                    # row of vias of the lines I (the change of layer untangles them)
X_IVIA = {1: 37.5, 2: 35.5, 3: 33.5, 4: 31.5, 5: 22.5, 6: 20.5, 7: 18.5, 8: 16.5}
Y_RP = 59.2
X_Y8 = 32.3                      # vertical run of the line Y8 (bottom side)
Y_Y8VIA = 34.6
X_24V = 43.9                     # +24 V feed (bottom side)
Y_24V_TOP = 12.25

LOGIC = {
    'J10': (15.0, 13.5, 180), 'D20': (24.5, 13.5, 180), 'C10': (32.0, 7.0, 90),
    'U10': (30.5, 16.8, 180), 'C11': (35.2, 15.3, 0), 'C12': (35.2, 18.3, 0),
    'U1': U1P, 'U2': U2P, 'U3': U3P, 'U4': U4P,
    'C1': (27.5, 52.8, 0), 'C2': (32.5, 26.0, 270), 'C3': (43.3, 45.5, 270), 'C4': (22.5, 18.5, 270),
    'R20': (10.0, 18.0, 0), 'C20': (10.0, 20.0, 0), 'R21': (10.0, 22.0, 0), 'D21': (10.0, 24.4, 0),
    'R22': (10.0, 26.8, 0), 'R23': (10.0, 29.0, 0), 'C21': (10.0, 31.0, 0), 'D22': (10.0, 33.4, 0),
    'SW9': (11.5, D.Y_SW, 180), 'JP1': (44.0, 27.0, 0),
    # keeping the input over power-off: the coin cell holder on the bottom under the supply, its pin 1 (+) by U2
    'BT1': (25.5, 23.0, 50), 'R24': (25.5, 19.6, 90), 'D23': (29.0, 22.2, 270),
    'R25': (21.9, 28.4, 90), 'D24': (18.4, 28.9, 0), 'R26': (18.4, 32.0, 0),
    'JP2': (34.2, 31.8, 270),       # right of U2: pad 1 (KEEP, VBK) at the top, pad 3 (IN1, RSTn) at the bottom
}
BOTTOM = ('BT1',)                # parts on the bottom side: (x, y) is pin 1, the rotation that of the flipped part
for _k in range(1, 9):
    LOGIC[f'RP{_k}'] = (X_IVIA[_k], Y_RP, 270)
# J10 lies with its front face on the back edge, 13.5 mm in front of its pin 1. KiCad's footprint of the Würth jack
# has no 3D model in KiCad's library: it gets Würth's, with the offset (mm, y up the footprint) and rotation that
# OpenShortWave uses (its origin lies on the axis of the jack).
OWN3D = {'Connector_BarrelJack:BarrelJack_Wuerth_6941xx301002': (models3d.WRDC, (0, -9.9, 5.35), (0, 0, 0))}


def pos_of(c):
    if c['pcb'] is not None:
        return c['pcb']
    return LOGIC[c['ref']]


# ------------------------------------------------------------------ helpers
def soic_pin(center, rot, pin, n=16):
    """Centre of a pad of a SOIC-n (pitch 1.27, rows 4.95 apart)."""
    half = n // 2
    p = int(pin)
    if p <= half:
        lx, ly = -2.475, -1.27 * (half - 1) / 2 + 1.27 * (p - 1)
    else:
        lx, ly = 2.475, 1.27 * (half - 1) / 2 - 1.27 * (p - half - 1)
    return rot_pt(center, rot, lx, ly)


def rot_pt(center, rot, lx, ly):
    cx, cy = center
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    return (cx + lx * c + ly * s, cy - lx * s + ly * c)


# ------------------------------------------------------------------ columns
def route_columns(kit):
    for k in range(1, D.N_CH + 1):
        X = D.XCH[k - 1]
        # input: centre contact of the jack -> wire pad -> relay COM (pole B, pin 9)
        kit.track(F, [(X, 4.0), (X - 3.81, 7.81), (X - 3.81, D.Y_COM)], D.W_RF, f'/IN{k}')
        # NO (pin 15) -> output bus
        kit.track(F, [(X - 3.81, D.Y_NO), (X - 2.3, D.Y_NO), (X - 0.6, D.Y_NO - 1.7), (X - 0.6, D.Y_BUS)],
                  D.W_RF, '/OUT')
        # NC (16) -> RT -> NC (1): the 75 Ohm termination while released
        kit.track(F, [(X - 3.81, D.Y_NC), (X - 0.912, D.Y_NC + 2.898), (X - 0.912, 40.0)], 0.6, f'/T{k}')
        kit.track(F, [(X + 3.81, D.Y_NC), (X + 0.912, D.Y_NC + 2.898), (X + 0.912, 40.0)], 0.6, f'/TS{k}')
        # coil: pin 14 -> collector, pin 3 -> +24V
        kit.track(F, [(X - 3.81, D.Y_COIL), (X - 6.3, D.Y_COIL), (X - 6.3, 43.9), (X - 5.4, 44.8),
                      (X - 4.938, 44.8)], 0.5, f'/COL{k}')
        kit.track(F, [(X + 3.81, D.Y_COIL), (X + 6.3, D.Y_COIL), (X + 6.3, D.Y_24V)], 0.5, '+24V')
        kit.via(X + 6.3, D.Y_24V, '+24V')
        kit.track(F, [(X - 2.7, D.Y_24V), (X - 2.7, 41.7)], 0.5, '+24V')
        kit.via(X - 2.7, D.Y_24V, '+24V')
        # base
        kit.track(F, [(X - 3.062, 45.75), (X - 1.0, 45.712), (X + 1.0, 45.688)], 0.3, f'/B{k}')
        # Emitter / RBE -> GND
        kit.track(F, [(X - 3.062, 43.85), (X - 1.0, 43.888)], 0.4, 'GND')
        kit.via(X - 2.0, 43.87, 'GND')
        # Y_k: RB, Via, RL
        kit.track(F, [(X + 1.0, 47.512), (X + 2.15, 47.55), (X + 3.288, 47.6)], 0.3, f'/Y{k}')
        kit.via(X + 2.15, 47.55, f'/Y{k}')
        # LED anode
        kit.track(F, [(X + 5.112, 47.6), (X + 5.112, D.Y_LED)], 0.3, f'/LA{k}')


def route_rf(kit):
    # output bus below the relays, a 45 degree corner, up to the output jack
    xe = D.X_OUT - 3.81
    kit.track(F, [(D.XCH[0] - 0.6, D.Y_BUS), (xe - 1.5, D.Y_BUS), (xe, D.Y_BUS - 1.5), (xe, 7.81),
                  (D.X_OUT, 4.0)], D.W_RF, '/OUT')


# ------------------------------------------------------------------ logic channel (bottom side)
U3_BOTTOM_Y = None


def route_channel(kit):
    global U3_BOTTOM_Y
    # Y1..Y7: a via below the pad of U3 (stairs), then south, then east to the column
    ypin = {1: 15, 2: 14, 3: 13, 4: 12, 5: 11, 6: 10, 7: 9}
    for k in range(1, 8):
        px, py = soic_pin(U3P[:2], U3P[2], ypin[k])
        vy = py + 1.525
        U3_BOTTOM_Y = vy
        X = D.XCH[k - 1]
        kit.track(F, [(px, py), (px, vy)], 0.3, f'/Y{k}')
        kit.via(px, vy, f'/Y{k}')
        kit.track(B, [(px, vy), (px, D.ych_y(k)), (X + 2.15, D.ych_y(k)), (X + 2.15, 47.55)], 0.3, f'/Y{k}')
    # Y8: around U3 to the top side (pin 7)
    px, py = soic_pin(U3P[:2], U3P[2], 7)
    X = D.XCH[7]
    kit.track(B, [(X + 2.15, 47.55), (X + 2.15, D.ych_y(8)), (X_Y8, D.ych_y(8)), (X_Y8, Y_Y8VIA)], 0.3, '/Y8')
    kit.via(X_Y8, Y_Y8VIA, '/Y8')
    kit.track(F, [(X_Y8, Y_Y8VIA), (px, Y_Y8VIA), (px, py)], 0.3, '/Y8')
    # I1..I8: button -> channel -> row of vias (stairs to the south) -> top side -> pull-up and U1
    u1pin = {1: 4, 2: 3, 3: 2, 4: 1, 5: 13, 6: 12, 7: 11, 8: 10}
    for k in range(1, 9):
        X = D.XCH[k - 1]
        xv = X_IVIA[k]
        kit.track(B, [(X - 1.6, D.Y_SW), (X - 1.6, D.ych_i(k)), (xv, D.ych_i(k)), (xv, Y_IVIA)], 0.3, f'/I{k}')
        kit.via(xv, Y_IVIA, f'/I{k}')
        # pull-up right south of the via
        kit.track(F, [(xv, Y_IVIA), (xv, Y_RP - 0.912)], 0.3, f'/I{k}')
        # L-shaped run to the pin of the encoder
        px, py = soic_pin(U1P[:2], U1P[2], u1pin[k])
        kit.track(F, [(xv, Y_IVIA), (xv, py), (px, py)], 0.3, f'/I{k}')
    # +5V rail of the pull-ups
    xs = sorted(X_IVIA.values())
    for x in xs:
        kit.track(F, [(x, Y_RP + 0.912), (x, 61.3)], 0.4, '+5V')
    kit.track(F, [(xs[0], 61.3), (xs[-1], 61.3)], 0.4, '+5V')


# ------------------------------------------------------------------ supply
def route_power(kit):
    W24 = 0.8
    # VIN: barrel jack -> anode of SS14
    kit.track(F, [kit.pad('J10', 1), kit.pad('D20', 2)], 1.0, '/VIN')
    k20 = kit.pad('D20', 1)
    c10p = kit.pad('C10', 1)
    u10in = kit.pad('U10', 3)
    c11p = kit.pad('C11', 1)
    node = (c10p[0], Y_24V_TOP)
    kit.track(F, [k20, (k20[0] + 2.5, k20[1]), (k20[0] + 2.5 + (k20[1] - Y_24V_TOP), Y_24V_TOP), node, c10p], W24, '+24V')
    kit.track(F, [node, (u10in[0], node[1] + abs(u10in[0] - node[0])), u10in, c11p], W24, '+24V')
    kit.track(F, [node, (X_24V, Y_24V_TOP)], W24, '+24V')
    kit.via(X_24V, Y_24V_TOP, '+24V', d=0.8, drill=0.4)
    kit.track(B, [(X_24V, Y_24V_TOP), (X_24V, D.Y_24V - 0.8), (X_24V + 0.8, D.Y_24V),
                  (D.XCH[-1] + 6.3, D.Y_24V)], W24, '+24V')
    # 5V
    kit.track(F, [kit.pad('U10', 1), kit.pad('C12', 1)], 0.5, '+5V')


# ------------------------------------------------------------------ zones
def make_zones(kit):
    W, H = D.BOARD_W, D.BOARD_H
    e = 0.3
    for k in range(1, D.N_CH + 1):
        X = D.XCH[k - 1]
        r = [(X - 6.5, e), (X + 6.5, e), (X + 6.5, 20.3), (X - 6.5, 20.3)]
        kit.zone(F, r, f'/SH{k}', clearance=1.5, priority=2, name=f'SH{k}_F')
        kit.zone(B, r, f'/SH{k}', clearance=0.5, priority=2, name=f'SH{k}_B')
    xj = D.X_OUT - 7.0
    kit.zone(F, [(45.0, 21.3), (xj, 21.3), (xj, e), (W - e, e), (W - e, 30.0), (45.0, 30.0)],
             '/GND_OUT', clearance=1.5, priority=2, name='GNDOUT_F')
    kit.zone(B, [(45.0, 21.3), (xj, 21.3), (xj, e), (W - e, e), (W - e, 35.4), (45.0, 35.4)],
             '/GND_OUT', clearance=0.5, priority=2, name='GNDOUT_B')
    gnd = [(e, e), (44.6, e), (44.6, 41.0), (W - e, 41.0), (W - e, H - e), (e, H - e)]
    kit.zone(F, gnd, 'GND', clearance=0.3, priority=1, full=False, name='GND_F')
    kit.zone(B, gnd, 'GND', clearance=0.3, priority=1, full=False, name='GND_B')
    for c in D.COMPONENTS:
        if c['ref'].startswith('H'):
            x, y, _ = pos_of(c)
            kit.keepout_circle(x, y, 3.6)


def stitch_rf(kit):
    # GND_OUT along the bus
    for k in range(1, D.N_CH + 1):
        X = D.XCH[k - 1]
        for du in (-4.5, 4.5):
            kit.via(X + du, 23.0, '/GND_OUT')
        for du in (2.4, 6.9):
            kit.via(X + du, 29.3, '/GND_OUT')
        kit.via(X - 5.0, 29.3, '/GND_OUT')
        # SH_k: top and bottom side connected
        for (du, y) in ((-5.6, 2.0), (5.6, 2.0), (-6.0, 17.3), (5.6, 17.0), (5.6, 9.0), (-6.0, 11.0)):
            kit.via(X + du, y, f'/SH{k}')
    # solder jumper JP1: pad 2 through a via to the GND_OUT zone
    jx, jy = kit.pad('JP1', 2)
    kit.track(F, [(jx, jy), (46.0, jy)], 0.4, '/GND_OUT')
    kit.via(46.0, jy, '/GND_OUT')
    xo = D.X_OUT
    for (x, y) in ((xo - 6.0, 18.0), (xo - 6.0, 12.0), (xo - 6.0, 22.5), (xo + 1.5, 24.5), (xo + 5.5, 24.5),
                   (xo + 5.5, 17.5), (xo + 5.5, 9.0), (xo + 5.5, 2.0), (xo - 6.0, 2.0), (xo + 2.0, 19.0),
                   (xo - 1.8, 28.8), (xo + 3.5, 28.8)):
        kit.via(x, y, '/GND_OUT')


# ------------------------------------------------------------------ silkscreen
HIDE_REF = ('RT', 'D', 'Q', 'RBE', 'RB', 'RL', 'LED', 'RP', 'H')   # references only in the assembly drawing
LEFT_COLUMN = ('R20', 'C20', 'R21', 'D21', 'R22', 'R23', 'C21', 'D22')
# The title block in the style of OpenShortWave's (bold, narrow letters 2.2 mm high), as two pairs of lines in the
# free strip between the transistors (y < 48.6) and the buttons (y > 55.7): one pair from its left end, one to its
# right end. Only the LED lines LA1-LA8 cross the strip.
TITLE_BLOCK = ((45.0, -1, (f'S/PDIF switch 8x1 · Rev {D.REVISION}', '8 coaxial inputs, 1 output · 75 Ω')),
               (163.5, 1, ('Relays · 74HC logic · no microcontroller', 'TechnikWeber · DL4PW · 2026')))


def polarity(kit, x, y):
    """The sign of a barrel jack with its centre positive, (-)--(o--(+), centred on (x, y)."""
    kit.circle(x - 3.0, y, 0.75)                        # minus
    kit.line([(x - 3.4, y), (x - 2.6, y)])
    kit.line([(x - 2.25, y), (x - 1.0, y)])             # to the sleeve
    kit.arc(x, y, 1.0, 45, 315)                         # sleeve, open to the right
    kit.circle(x, y, 0.2, filled=True)                  # centre pin
    kit.line([(x + 0.35, y), (x + 2.25, y)])            # to the plus
    kit.circle(x + 3.0, y, 0.75)                        # plus
    kit.line([(x + 2.6, y), (x + 3.4, y)])
    kit.line([(x + 3.0, y - 0.4), (x + 3.0, y + 0.4)])


def silk(kit):
    for k in range(1, D.N_CH + 1):
        X = D.XCH[k - 1]
        kit.text(f'IN{k}', X, 16.9, 1.1, thick=0.22, bold=True)
        kit.text(f'{k}', X + 3.85, 56.6, 1.0, thick=0.2, bold=True)
    kit.text('OUT', D.X_OUT, 16.9, 1.1, thick=0.22, bold=True)
    kit.text('75Ω', D.X_OUT + 1.0, 21.5, 1.5, thick=0.3, bold=True)     # between the GND vias right of the line
    kit.text('NEXT', 11.5, 56.4, 1.0, thick=0.2, bold=True)
    # supply: between H1 and the barrel jack J10
    kit.text('24V DC', 4.4, 10.0, 1.5, width=1.2, thick=0.3, bold=True)
    polarity(kit, 4.45, 13.75)
    kit.text('GND link', 45.45, 29.4, 1.0, just=1)                  # below the solder jumper JP1
    for x, just, lines in TITLE_BLOCK:
        for i, line in enumerate(lines):
            kit.text(line, x, 50.4 + 3.5 * i, 2.2, width=1.2, thick=0.3, bold=True, just=just)
    kit.text('S/PDIF switch 8x1, coax', 75.0, 26.2, 1.5, layer=pcbnew.B_SilkS, thick=0.22)
    kit.text('75 Ω CPWG: W=1.2 G=1.5 mm, 1.6 mm FR4', 135.0, 26.2, 1.0, layer=pcbnew.B_SilkS, thick=0.15)
    # revision, repository and licence, in the free strip between the GND vias (y = 43.9) and the control lines
    kit.text(f"Rev {D.REVISION} · {D.REPO_URL.split('://', 1)[1]} · {D.LICENSE}", 100.0, 45.6, 1.2,
             layer=pcbnew.B_SilkS, thick=0.18)
    # arrange the references
    for c in D.COMPONENTS:
        ref = c['ref']
        num = ref.lstrip('ABCDEFGHIJKLMNOPQRSTUVWXYZ')
        prefix = ref[:len(ref) - len(num)]
        r = kit.fps[ref].Reference()
        if prefix in HIDE_REF and int(num) <= D.N_CH:
            r.SetVisible(False)
        elif prefix == 'K':
            r.SetPosition(V(D.XCH[int(num) - 1], D.Y_REL))
            r.SetTextSize(pcbnew.VECTOR2I(MM(1.5), MM(1.5)))
            r.SetTextThickness(MM(0.22))
            r.SetTextAngleDegrees(0)
    for ref in LEFT_COLUMN:
        x, y, _ = LOGIC[ref]
        r = kit.fps[ref].Reference()
        r.SetTextAngleDegrees(0)
        r.SetPosition(V(x - 3.0, y))
        r.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT)
    r = kit.fps['J10'].Reference()                  # left of the jack: in front of it the reference would touch U4's
    r.SetPosition(V(9.25, 5.3))
    r.SetTextAngleDegrees(270)
    kit.fps['U1'].Reference().SetPosition(V(27.5, 39.7))
    kit.fps['C1'].Reference().SetPosition(V(30.6, 52.8))
    # around the parts of the coin cell: clear of the pads, of each other and of the bodies of the ICs
    for ref, x, y, angle in (('C4', 22.5, 21.1, 0), ('R24', 27.3, 18.3, 90), ('D23', 30.0, 19.55, 0),
                             ('U10', 30.5, 13.4, 0), ('D24', 14.9, 28.9, 0), ('R25', 21.9, 31.0, 0),
                             ('R26', 18.4, 33.8, 0)):
        r = kit.fps[ref].Reference()
        r.SetPosition(V(x, y))
        r.SetTextAngleDegrees(angle)
    # JP2 right of U2: its reference above it, its two settings beside its end pads
    r = kit.fps['JP2'].Reference()
    r.SetPosition(V(34.2, 28.9))
    r.SetTextAngleDegrees(0)
    kit.text('KEEP', 35.5, 30.8, 1.0, just=-1)
    kit.text('IN1', 35.5, 33.1, 1.0, just=-1)
    # the coin cell holder on the bottom: below its body "BT1 CR2032", as read from below (mirrored: BT1 to the right)
    r = kit.fps['BT1'].Reference()
    r.SetPosition(V(41.4, 25.2))
    r.SetTextAngleDegrees(0)
    kit.text('CR2032', 36.4, 25.2, 1.0, layer=pcbnew.B_SilkS)


# ------------------------------------------------------------------ project file
def write_project():
    pro = {
        'board': {
            'design_settings': {
                'defaults': {'board_outline_line_width': 0.1, 'copper_line_width': 0.2,
                             'silk_line_width': 0.15, 'silk_text_size_h': 1.0, 'silk_text_size_v': 1.0,
                             'silk_text_thickness': 0.15, 'zones': {'min_clearance': 0.3}},
                'rules': {'min_clearance': 0.2, 'min_connection': 0.0, 'min_copper_edge_clearance': 0.3,
                          'min_hole_clearance': 0.25, 'min_hole_to_hole': 0.25, 'min_silk_clearance': 0.0,
                          'min_text_height': 0.8, 'min_text_thickness': 0.1, 'min_through_hole_diameter': 0.3,
                          'min_track_width': 0.2, 'min_via_annular_width': 0.13, 'min_via_diameter': 0.5,
                          'max_error': 0.005, 'solder_mask_to_copper_clearance': 0.0,
                          'use_height_for_length_calcs': True},
                'rule_severities': {'silk_edge_clearance': 'ignore', 'silk_over_copper': 'ignore',
                                    'silk_overlap': 'ignore', 'lib_footprint_mismatch': 'ignore',
                                    'lib_footprint_issues': 'ignore', 'text_height': 'ignore',
                                    'text_thickness': 'ignore'},
                'track_widths': [0.0, 0.3, 0.5, 0.8, 1.2], 'via_dimensions': [{'diameter': 0.0, 'drill': 0.0},
                                                                             {'diameter': 0.6, 'drill': 0.3}],
                'meta': {'version': 2}},
        },
        'boards': [],
        'libraries': {'pinned_footprint_libs': [], 'pinned_symbol_libs': []},
        'meta': {'filename': D.PROJECT + '.kicad_pro', 'version': 3},
        'net_settings': {
            'classes': [
                {'name': 'Default', 'clearance': 0.2, 'track_width': 0.3, 'via_diameter': 0.6, 'via_drill': 0.3,
                 'microvia_diameter': 0.3, 'microvia_drill': 0.1, 'diff_pair_gap': 0.25, 'diff_pair_width': 0.2,
                 'diff_pair_via_gap': 0.25, 'bus_width': 12, 'wire_width': 6, 'line_style': 0,
                 'pcb_color': 'rgba(0, 0, 0, 0.000)', 'schematic_color': 'rgba(0, 0, 0, 0.000)',
                 'priority': 2147483647, 'tuning_profile': ''},
                {'name': 'RF75', 'clearance': 0.3, 'track_width': 1.2, 'via_diameter': 0.8, 'via_drill': 0.4,
                 'microvia_diameter': 0.3, 'microvia_drill': 0.1, 'diff_pair_gap': 0.25, 'diff_pair_width': 0.2,
                 'diff_pair_via_gap': 0.25, 'bus_width': 12, 'wire_width': 6, 'line_style': 0,
                 'pcb_color': 'rgb(255, 128, 0)', 'schematic_color': 'rgba(0, 0, 0, 0.000)', 'priority': 0,
                 'tuning_profile': ''},
                {'name': 'Power', 'clearance': 0.25, 'track_width': 0.5, 'via_diameter': 0.8, 'via_drill': 0.4,
                 'microvia_diameter': 0.3, 'microvia_drill': 0.1, 'diff_pair_gap': 0.25, 'diff_pair_width': 0.2,
                 'diff_pair_via_gap': 0.25, 'bus_width': 12, 'wire_width': 6, 'line_style': 0,
                 'pcb_color': 'rgb(255, 0, 0)', 'schematic_color': 'rgba(0, 0, 0, 0.000)', 'priority': 1,
                 'tuning_profile': ''},
            ],
            'meta': {'version': 5},
            'netclass_assignments': None,
            'netclass_patterns': [
                {'netclass': 'RF75', 'pattern': '/IN*'}, {'netclass': 'RF75', 'pattern': '/OUT'},
                {'netclass': 'Power', 'pattern': '+24V'}, {'netclass': 'Power', 'pattern': '/VIN'},
                {'netclass': 'Power', 'pattern': '/COL*'},
            ],
        },
        'pcbnew': {'page_layout_descr_file': ''},
        'schematic': {'legacy_lib_dir': '', 'legacy_lib_list': []},
        'sheets': [],
        'text_variables': {},
    }
    with open(os.path.join(PRJ, D.PROJECT + '.kicad_pro'), 'w', encoding='utf8', newline='\n') as fh:
        json.dump(pro, fh, indent=2)
    # library tables
    with open(os.path.join(PRJ, 'fp-lib-table'), 'w', encoding='utf8', newline='\n') as fh:
        fh.write(f'(fp_lib_table\n\t(version 7)\n\t(lib (name "{D.LIB}")(type "KiCad")'
                 f'(uri "${{KIPRJMOD}}/../lib/{D.PRETTY.name}")(options "")(descr "Project footprints"))\n)\n')
    with open(os.path.join(PRJ, 'sym-lib-table'), 'w', encoding='utf8', newline='\n') as fh:
        fh.write(f'(sym_lib_table\n\t(version 7)\n\t(lib (name "{D.LIB}")(type "KiCad")'
                 f'(uri "${{KIPRJMOD}}/../lib/{D.SYMLIB.name}")(options "")(descr "Project symbols"))\n)\n')


# ------------------------------------------------------------------ fields from the symbols
def _flat(c):
    import gen_sch
    nick, name = c['symbol'].split(':', 1)
    return gen_sch.flat_symbol(nick, name)


def symbol_fields(c):
    """The extra fields of the symbol (Sim.* for example) and MPN/LCSC from design.py."""
    from sexpr import find_all
    out = {}
    for p in find_all(_flat(c), 'property'):
        n = str(p[1])
        if n in ('Reference', 'Value', 'Footprint') or n.startswith('ki_'):
            continue
        out[n] = str(p[2])
    if c.get('desc'):
        out['Description'] = c['desc']
    if c.get('datasheet'):
        out['Datasheet'] = c['datasheet']
    if c.get('mpn'):
        out['MPN'] = c['mpn']
    if c.get('lcsc'):
        out['LCSC'] = c['lcsc']
    return out


def nc_netname(c, num):
    """The net name KiCad gives a pin that is not connected: unconnected-(REF-PINNAME-PadN)."""
    from sexpr import find, find_all
    pname = ''
    for sub in find_all(_flat(c), 'symbol'):
        for p in find_all(sub, 'pin'):
            if str(find(p, 'number')[1]) == num:
                pname = str(find(p, 'name')[1])
    mid = f"{c['ref']}-{pname}-Pad{num}" if pname else f"{c['ref']}-Pad{num}"
    return f'unconnected-({mid})'


# ------------------------------------------------------------------ main
def build(do_route=True, do_fill=True):
    # KiCad gives every new item a random UUID and sorts the items of the file by it; the zone fills, too, come out
    # a little different with other UUIDs. With a fixed seed every run writes the same file, as long as the board
    # stays the same.
    pcbnew.KIID.SeedGenerator(1)
    kit = Kit(PRJ, D.LIB, str(D.PRETTY))
    tb = kit.board.GetTitleBlock()
    tb.SetTitle(D.TITLE)
    tb.SetDate(D.DATE)
    tb.SetRevision(D.REVISION)
    tb.SetComment(0, '8 inputs + 1 output RCA, relays HB2E-DC24V, logic 74HC148/161/238/14')
    tb.SetComment(1, 'JLCPCB: 2 layers, 1.6 mm FR4, 1 oz, any solder mask colour')
    kit.board.SetTitleBlock(tb)
    kit.rect_edge(0, 0, D.BOARD_W, D.BOARD_H)
    for c in D.COMPONENTS:
        x, y, r = pos_of(c)
        fp = kit.place(c, x, y, r, SCH_FILE)
        if c['footprint'] in OWN3D:
            name, off, rot = OWN3D[c['footprint']]
            m = fp.Models()[0]
            m.m_Filename = models3d.model_path(name)
            m.m_Offset, m.m_Rotation = pcbnew.VECTOR3D(*off), pcbnew.VECTOR3D(*rot)
        # as "Update PCB from Schematic": the fields of the symbols and the nets of unconnected pins
        for name, val in symbol_fields(c).items():
            fp.SetField(name, val)
            f = fp.GetField(name)
            f.SetVisible(False)
            f.SetLayer(pcbnew.F_Fab)
        for p in fp.Pads():
            num = p.GetNumber()
            if num in c['pins'] and c['pins'][num] is None:
                p.SetNet(kit.net(nc_netname(c, num)))
        if c['ref'] in BOTTOM:                      # with its fields to B.Fab
            fp.SetOrientationDegrees(0)
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            fp.SetOrientationDegrees(r)
    route_columns(kit)
    route_rf(kit)
    route_channel(kit)
    route_power(kit)
    stitch_rf(kit)
    if do_route:
        import autoroute
        autoroute.run(kit, LOGIC_ROUTE_ORDER)
    make_zones(kit)
    silk(kit)
    if do_fill:
        kit.fill()
    return kit


LOGIC_ROUTE_ORDER = []

if __name__ == '__main__':
    route = '--no-route' not in sys.argv
    kit = build(do_route=route)
    kit.save(PCBFILE)
    write_project()
    if '--preview' in sys.argv:
        out = sys.argv[sys.argv.index('--preview') + 1]
        os.makedirs(out, exist_ok=True)
        render(kit.board, os.path.join(out, 'preview_pcb.png'), scale=8)
        render(kit.board, os.path.join(out, 'preview_left.png'), scale=20, window=(0, 0, 60, 63.5))
    print('saved', os.path.relpath(PCBFILE, D.REPO))
