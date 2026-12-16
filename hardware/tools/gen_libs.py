"""The project libraries in hardware/lib:

- spdif-8x1-rca.pretty/Relay_DPDT_Panasonic_HB2E.kicad_mod
- spdif-8x1-rca.pretty/RCA_RCJ-04x_or_Wire.kicad_mod
- spdif-8x1-rca.pretty/BatteryHolder_Wuerth_79528211_1x2032.kicad_mod
- spdif-8x1-rca.kicad_sym: the symbol HB2E, made from the Omron G5V-2 symbol of the KiCad library
- spdif-8x1-rca.3dshapes: the 3D models of the relay and the RCA jack (models3d.py), and Würth's models of the coin
  cell holder and of the barrel jack J10

    python gen_libs.py          # with KiCad's Python, see hardware/README.md
"""
import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design as D  # noqa: E402
import models3d  # noqa: E402
from sexpr import parse, dump, find, find_all, QStr  # noqa: E402


_item = {'footprint': '', 'n': 0}     # header() starts the count for each footprint


def u():
    """A fixed UUID for the next item of the footprint: from its name and the item's place in it, so that the
    files change only when the footprint does."""
    _item['n'] += 1
    return D.uid(f"fp-{_item['footprint']}-{_item['n']}")


def f(v):
    s = ('%.4f' % v).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


def line(x1, y1, x2, y2, layer, w):
    return (f'\t(fp_line (start {f(x1)} {f(y1)}) (end {f(x2)} {f(y2)}) '
            f'(stroke (width {f(w)}) (type solid)) (layer "{layer}") (uuid "{u()}"))\n')


def rect(x1, y1, x2, y2, layer, w):
    return (f'\t(fp_rect (start {f(x1)} {f(y1)}) (end {f(x2)} {f(y2)}) '
            f'(stroke (width {f(w)}) (type solid)) (fill no) (layer "{layer}") (uuid "{u()}"))\n')


def poly(pts, layer, w):
    p = ' '.join(f'(xy {f(x)} {f(y)})' for x, y in pts)
    return (f'\t(fp_poly (pts {p}) (stroke (width {f(w)}) (type solid)) (fill no) '
            f'(layer "{layer}") (uuid "{u()}"))\n')


def arc(start, mid, end, layer, w):
    (x1, y1), (xm, ym), (x2, y2) = start, mid, end
    return (f'\t(fp_arc (start {f(x1)} {f(y1)}) (mid {f(xm)} {f(ym)}) (end {f(x2)} {f(y2)}) '
            f'(stroke (width {f(w)}) (type solid)) (layer "{layer}") (uuid "{u()}"))\n')


def text(kind, txt, x, y, layer, size=1.0, thick=0.15, hide=False):
    h = ' (hide yes)' if hide else ''
    if kind in ('Reference', 'Value'):
        return (f'\t(property "{kind}" "{txt}" (at {f(x)} {f(y)} 0) (layer "{layer}"){h} (uuid "{u()}")\n'
                f'\t\t(effects (font (size {f(size)} {f(size)}) (thickness {f(thick)}))))\n')
    return (f'\t(fp_text user "{txt}" (at {f(x)} {f(y)} 0) (layer "{layer}") (uuid "{u()}")\n'
            f'\t\t(effects (font (size {f(size)} {f(size)}) (thickness {f(thick)}))))\n')


def pad_tht(num, shape, x, y, sx, sy, drill, layers='"*.Cu" "*.Mask"'):
    if isinstance(drill, tuple):
        d = f'(drill oval {f(drill[0])} {f(drill[1])})'
    else:
        d = f'(drill {f(drill)})'
    return (f'\t(pad "{num}" thru_hole {shape} (at {f(x)} {f(y)}) (size {f(sx)} {f(sy)}) {d} '
            f'(layers {layers}) (remove_unused_layers no) (uuid "{u()}"))\n')


def pad_npth(x, y, d):
    return (f'\t(pad "" np_thru_hole circle (at {f(x)} {f(y)}) (size {f(d)} {f(d)}) (drill {f(d)}) '
            f'(layers "*.Cu" "*.Mask") (uuid "{u()}"))\n')


def header(name, descr, tags):
    _item.update(footprint=name, n=0)
    return (f'(footprint "{name}"\n\t(version 20260206)\n\t(generator "{D.PROJECT}-gen")\n'
            f'\t(layer "F.Cu")\n\t(descr "{descr}")\n\t(tags "{tags}")\n')


def footer(model=None, offset=(0, 0, 0), rotate=(0, 0, 0)):
    s = '\t(attr through_hole)\n\t(duplicate_pad_numbers_are_jumpers no)\n'
    if model:
        s += models3d.model_entry(model, offset, rotate)
    return s + '\t(embedded_fonts no)\n)\n'


# ---------------------------------------------------------------------------
# Panasonic (NAIS) HB2E, 2 Form C, on the grid of a DIP-16 (8 pins used)
# Datasheet: 20.0 x 11.0 x 15.7 mm, 8 holes of 1.0 mm, grid 2.54 / 7.62 mm
# Pins (top view, counted as a DIP):
#   coil 3-14 | pole A: COM 8, NC 1, NO 2 | pole B: COM 9, NC 16, NO 15
# Origin at the centre of the body, pin 1 top left.
# ---------------------------------------------------------------------------
def hb2e():
    name = 'Relay_DPDT_Panasonic_HB2E'
    s = header(name, 'Panasonic/NAIS HB2E relay, 2 Form C, DIP-16 grid (8 pins), 20.0x11.0x15.7mm, '
               'https://www.komponenten.es.aau.dk/fileadmin/komponenten/Data_Sheet/Generelle/RELAY2.pdf',
               'relay DPDT HB2E HB2 Panasonic NAIS')
    s += text('Reference', 'REF**', 0, -11.2, 'F.SilkS')
    s += text('Value', name, 0, 11.2, 'F.Fab')
    s += text('user', '${REFERENCE}', 0, 0, 'F.Fab')
    # outline on F.Fab, chamfered at pin 1
    s += poly([(-4.5, -10), (5.5, -10), (5.5, 10), (-5.5, 10), (-5.5, -9)], 'F.Fab', 0.1)
    s += rect(-5.62, -10.12, 5.62, 10.12, 'F.SilkS', 0.12)
    s += line(-6.3, -8.89, -6.3, -7.6, 'F.SilkS', 0.12)   # pin 1 mark
    s += rect(-5.75, -10.25, 5.75, 10.25, 'F.CrtYd', 0.05)
    pads = [('1', -3.81, -8.89), ('2', -3.81, -6.35), ('3', -3.81, -3.81), ('8', -3.81, 8.89),
            ('16', 3.81, -8.89), ('15', 3.81, -6.35), ('14', 3.81, -3.81), ('9', 3.81, 8.89)]
    for num, x, y in pads:
        shape = 'rect' if num == '1' else 'circle'
        s += pad_tht(num, shape, x, y, 1.8, 1.8, 1.0)
    s += footer(models3d.HB2E)
    return name, s


# ---------------------------------------------------------------------------
# RCA jack of the Same Sky (CUI) series RCJ-04, here the orange RCJ-047 (LCSC C4992210), OR the wires to a panel jack
# Origin on the axis of the jack at the front of its body, which lies on the board edge.
# The jack points to -y, out of the board. After the datasheet (09/12/2024):
#   pad 1 (centre contact): slot 1.3 x 2.5 across the axis, 4.0 mm behind the front
#   pad 2 (sleeve):         slot 1.0 x 2.5 along the axis,  8.5 mm behind the front
# Solder pads for the wires (coax or twisted pair) to a panel jack instead:
#   pad 1 (signal) at (-3.81, 13.0), right on the 75 Ohm line (no stub)
#   pad 2 (shield) at (+2.0, 13.0)
# ---------------------------------------------------------------------------
def rca():
    name = 'RCA_RCJ-04x_or_Wire'
    s = header(name, 'RCA jack Same Sky series RCJ-04, e.g. RCJ-047 (horizontal, THT), or wire pads for a panel mount RCA jack; '
               'front face at board edge, https://www.sameskydevices.com/product/resource/rcj-04.pdf',
               'RCA cinch phono jack coax SPDIF RCJ-041 RCJ-047 wire')
    s += text('Reference', 'REF**', 6.6, 6.0, 'F.Fab')
    s += text('Value', name, 0, 16.0, 'F.Fab')
    s += text('user', 'SIG', -3.81, 15.3, 'F.SilkS', 0.8, 0.12)
    s += text('user', 'GND', 2.0, 15.6, 'F.SilkS', 0.8, 0.12)
    # F.Fab: body 10 x 10, sleeve 8.3 mm, 9.5 mm long
    s += rect(-5.0, 0.0, 5.0, 10.0, 'F.Fab', 0.1)
    s += rect(-4.15, -9.5, 4.15, 0.0, 'F.Fab', 0.1)
    s += text('user', '${REFERENCE}', 0, 6.3, 'F.Fab', 0.8, 0.12)
    # silkscreen: sides and back of the body; its front is the board edge
    s += line(-5.12, 0.3, -5.12, 10.12, 'F.SilkS', 0.12)
    s += line(5.12, 0.3, 5.12, 10.12, 'F.SilkS', 0.12)
    s += line(-5.12, 10.12, -1.2, 10.12, 'F.SilkS', 0.12)
    s += line(1.2, 10.12, 5.12, 10.12, 'F.SilkS', 0.12)
    # courtyard with the sleeve over the edge and the wire pads
    s += rect(-5.35, -9.75, 5.35, 14.6, 'F.CrtYd', 0.05)
    s += pad_tht('1', 'oval', 0.0, 4.0, 3.3, 2.1, (2.5, 1.3))
    s += pad_tht('2', 'oval', 0.0, 8.5, 1.8, 3.3, (1.0, 2.5))
    s += pad_tht('1', 'circle', -3.81, 13.0, 2.0, 2.0, 1.0)
    s += pad_tht('2', 'circle', 2.0, 13.0, 2.6, 2.6, 1.3)
    s += footer(models3d.RCA)
    return name, s


# ---------------------------------------------------------------------------
# Coin cell holder Würth WA-BCPH 79528211 (CR2032 or CR2025), THT, after its datasheet (revision 002.001 of
# 2023-09-26, "Recommended Land Pattern"). Origin at pin 1 (+, the contact in the tab); the centre of the cell 13.8 mm
# to the right, pin 2 (-) 6.3 mm further. Three plastic pegs in holes of 1.8 mm: 8.1 mm left and right of the centre
# and 4.6 mm above it, and one 9.4 mm below it. Body: 22.8 mm round with the tab of pin 1, 27.8 mm long. Würth's model
# stands on 2.0 mm feet at the contacts, its pegs 0.3 mm in their holes, and is 8.4 mm high.
# 3D model: Würth's STEP (y up, origin at the centre of the cell under the body, the tab to +x): turned upright and
# by 180 degrees, lifted by its feet; its pins lie 0.05 mm left of the datasheet's, so it sits at x = 13.75.
# ---------------------------------------------------------------------------
def holder():
    name = 'BatteryHolder_Wuerth_79528211_1x2032'
    cx, r = 13.8, 11.4
    s = header(name, 'Wuerth WA-BCPH coin cell holder 79528211 for CR2032 or CR2025, horizontal, THT, '
               'https://www.we-online.com/components/products/datasheet/79528211.pdf',
               'battery holder coin cell CR2032 CR2025 Wuerth WA-BCPH 79528211')
    s += text('Reference', 'REF**', cx, -13.2, 'F.SilkS')
    s += text('Value', name, cx, 13.2, 'F.Fab')
    s += text('user', '${REFERENCE}', cx, 0, 'F.Fab')

    def outline(rr, half, left, layer, w):
        xm = cx - (rr * rr - half * half) ** 0.5            # where the edges of the tab meet the circle
        return (arc((xm, -half), (cx + rr, 0), (xm, half), layer, w) + line(xm, half, left, half, layer, w)
                + line(left, half, left, -half, layer, w) + line(left, -half, xm, -half, layer, w))
    s += outline(r, 3.3, -2.6, 'F.Fab', 0.1)
    s += outline(r + 0.11, 3.41, -2.71, 'F.SilkS', 0.12)     # no + at pin 1: turned with the part it reads as x
    s += outline(r + 0.5, 3.8, -3.1, 'F.CrtYd', 0.05)
    s += pad_tht('1', 'rect', 0, 0, 2.0, 2.0, 1.0)
    s += pad_tht('2', 'circle', cx + 6.3, 0, 2.0, 2.0, 1.0)
    for x, y in ((cx - 8.1, -4.6), (cx + 8.1, -4.6), (cx, 9.4)):
        s += pad_npth(x, y, 1.8)
    s += footer(models3d.HOLDER, (13.75, 0, 2.0), (-90, 0, 180))
    return name, s


def write_fps():
    D.PRETTY.mkdir(parents=True, exist_ok=True)
    for fn in (hb2e, rca, holder):
        name, s = fn()
        (D.PRETTY / (name + '.kicad_mod')).write_text(s, encoding='utf8', newline='\n')
        print('footprint', name)


# ---------------------------------------------------------------------------
# Symbol HB2E (drawing of the Omron G5V-2, pins renumbered)
#   G5V-2:  coil 1/16, pole 1 COM 4 NC 6 NO 8, pole 2 COM 13 NC 11 NO 9
#   HB2E:   coil 3/14, pole A COM 8 NC 1 NO 2, pole B COM 9 NC 16 NO 15
# ---------------------------------------------------------------------------
PINMAP = {'1': '3', '16': '14', '4': '8', '6': '1', '8': '2', '13': '9', '11': '16', '9': '15'}


def write_symlib():
    path = os.path.join(D.kicad_symbols(), 'Relay.kicad_sym')
    root = parse(open(path, encoding='utf8').read())[0]
    src = None
    for s in find_all(root, 'symbol'):
        if s[1] == 'G5V-2':
            src = s
    sym = copy.deepcopy(src)
    sym[1] = QStr('HB2E')
    for p in find_all(sym, 'property'):
        if p[1] == 'Value':
            p[2] = QStr('HB2E-DC24V')
        elif p[1] == 'Footprint':
            p[2] = QStr(D.LIB + ':Relay_DPDT_Panasonic_HB2E')
        elif p[1] == 'Datasheet':
            p[2] = QStr('https://www.komponenten.es.aau.dk/fileadmin/komponenten/Data_Sheet/Generelle/RELAY2.pdf')
        elif p[1] == 'Description':
            p[2] = QStr('Panasonic/NAIS HB2E relay, 2 Form C (DPDT), amber sealed, coil 3-14')
        elif p[1] == 'ki_keywords':
            p[2] = QStr('relay DPDT HB2E Panasonic NAIS')
        elif p[1] == 'ki_fp_filters':
            p[2] = QStr('Relay*HB2E*')
    for unit in find_all(sym, 'symbol'):
        unit[1] = QStr(unit[1].replace('G5V-2', 'HB2E'))
        for pin in find_all(unit, 'pin'):
            num = find(pin, 'number')
            num[1] = QStr(PINMAP[num[1]])
    lib = ['kicad_symbol_lib', ['version', '20251024'], ['generator', QStr('kicad_symbol_editor')],
           ['generator_version', QStr('10.0')], sym]
    D.SYMLIB.write_text(dump(lib) + '\n', encoding='utf8', newline='\n')
    print('symbol lib', D.SYMLIB.name)


if __name__ == '__main__':
    write_fps()
    write_symlib()
    models3d.write()
