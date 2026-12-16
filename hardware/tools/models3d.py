"""Simple 3D models (VRML 2.0) of the three parts that have none in the KiCad library, after their datasheets.

    python gen_libs.py          # writes them together with the footprints

- Relay_DPDT_Panasonic_HB2E.wrl: the relay K1-K8, Panasonic (NAIS) HB2E, white body 20.0 x 11.0 mm, 15.7 mm high
  over the board, on four stand-offs, its pins 3.3 mm below the body (HB relays datasheet, page "Dimensions").
- RCA_SameSky_RCJ-047_Horizontal.wrl: the RCA jack J1-J9, Same Sky RCJ-047 (series RCJ-04, datasheet of 09/12/2024):
  orange body
  10.0 x 10.0 mm, 13.0 mm high with a 4.0 mm groove along its top, standing on two front feet 1.5 mm high; nickel
  sleeve of 8.3 mm, 9.5 mm long, its axis 8.0 mm over the board; centre contact in a 3.3 mm hole.
- BarrelJack_Wuerth_6941xx301002.wrl: the barrel jack J10, Würth WR-DC 694106301002 (datasheet revision 002.000 of
  2025-12-19), for KiCad's footprint of that name, which has no model in KiCad's library: black body 9.0 mm wide,
  10.7 mm high and 14.5 mm long, a square front block 3.5 mm deep with the opening of 6.4 mm, its axis 6.4 mm over
  the board, a round back; centre pin 2.0 mm; pins 3.9 mm below the board.

The frame is that of the footprints: x to the right, VRML y up the footprint (footprint -y), z up from the board.
Units of KiCad's VRML: 0.1 inch (UNIT).
"""
import math

import design as D

UNIT = 2.54                 # mm per VRML unit
HB2E = 'Relay_DPDT_Panasonic_HB2E.wrl'
RCA = 'RCA_SameSky_RCJ-047_Horizontal.wrl'
WRDC = 'BarrelJack_Wuerth_6941xx301002.wrl'

WHITE = (0.90, 0.89, 0.85)
BLACK = (0.10, 0.10, 0.11)
ORANGE = (0.93, 0.40, 0.04)  # RCJ-047: orange, the colour of digital audio on coax
HOLE = (0.03, 0.03, 0.03)
NICKEL = (0.55, 0.56, 0.58)
TIN = (0.80, 0.80, 0.78)


def box(x0, x1, y0, y1, z0, z1):
    """Cuboid [mm]: vertices and outward quads."""
    v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return v, faces


def cbox(x0, x1, y0, y1, z0, z1, c):
    """Cuboid with its top edges chamfered by c."""
    v = [(x, y, z) for z in (z0, z1 - c) for y in (y0, y1) for x in (x0, x1)]
    v += [(x, y, z1) for y in (y0 + c, y1 - c) for x in (x0 + c, x1 - c)]
    faces = [(0, 2, 3, 1),                                          # bottom
             (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5),  # sides
             (4, 5, 9, 8), (6, 10, 11, 7), (4, 8, 10, 6), (5, 7, 11, 9),  # chamfers
             (8, 9, 11, 10)]                                        # top
    return v, faces


def revolve(prof, zc, n=48):
    """Surface of revolution about an axis along y at the height zc, of the closed profile prof [(radius, y)]."""
    m = len(prof)
    v = [(r * math.cos(2 * math.pi * j / n), a, zc + r * math.sin(2 * math.pi * j / n)) for r, a in prof
         for j in range(n)]
    faces = [(i * n + j, (i + 1) % m * n + j, (i + 1) % m * n + (j + 1) % n, i * n + (j + 1) % n)
             for i in range(m) for j in range(n)]
    return v, faces


def merge(parts):
    v, f = [], []
    for pv, pf in parts:
        f += [tuple(i + len(v) for i in face) for face in pf]
        v += pv
    return v, f


def shape(v, faces, colour, spec=0.2, shine=0.3):
    pts = ','.join(f'{x / UNIT:.4f} {y / UNIT:.4f} {z / UNIT:.4f}' for x, y, z in v)
    idx = ','.join(' '.join(str(i) for i in f) + ' -1' for f in faces)
    r, g, b = colour
    return ('Shape {\n appearance Appearance { material Material { diffuseColor %.3f %.3f %.3f '
            'specularColor %.2f %.2f %.2f shininess %.2f } }\n geometry IndexedFaceSet { creaseAngle 0.9\n'
            '  coord Coordinate { point [%s] }\n  coordIndex [%s] }\n}\n'
            % (r, g, b, spec, spec, spec, shine, pts, idx))


def relay():
    """Origin at the centre of the body; the pins as in the footprint, pin 1 at footprint (-3.81, -8.89)."""
    stand, top, below = 0.4, 15.7, 3.3
    body = cbox(-5.5, 5.5, -10.0, 10.0, stand, top, 0.3)
    feet = merge([box(x0, x0 + 1.5, y0, y0 + 1.5, 0.0, stand) for x0 in (-5.4, 3.9) for y0 in (-9.9, 8.4)])
    pins = merge([box(x - 0.3, x + 0.3, -y - 0.2, -y + 0.2, stand - below, stand)
                  for x in (-3.81, 3.81) for y in (-8.89, -6.35, -3.81, 8.89)])
    return ['#VRML V2.0 utf8\n', '# Panasonic HB2E relay (hardware/tools/models3d.py)\n',
            shape(*body, WHITE, spec=0.15, shine=0.25), shape(*pins, TIN, spec=0.5, shine=0.5),
            shape(*feet, WHITE, spec=0.1, shine=0.2)]


def rca():
    """Origin on the axis at the front face of the body, which lies on the board edge; the sleeve points to
    footprint -y (VRML +y), over the edge. Pad 1 (centre) 4.0 mm and pad 2 (sleeve) 8.5 mm behind the face."""
    zc, foot, top, groove = 8.0, 1.5, 13.0, 0.8
    body = merge([box(-5.0, 5.0, -10.0, 0.0, foot, top - groove),
                  box(-5.0, -2.0, -10.0, 0.0, top - groove, top), box(2.0, 5.0, -10.0, 0.0, top - groove, top)])
    feet = merge([box(sx * 5.15 - 0.9, sx * 5.15 + 0.9, -1.7, 0.0, 0.0, foot) for sx in (-1, 1)])
    sleeve = revolve([(3.4, 0.0), (4.15, 0.0), (4.15, 9.2), (3.95, 9.5), (3.4, 9.5)], zc)
    insert = revolve([(1.65, 0.0), (3.4, 0.0), (3.4, 9.0), (1.65, 9.0)], zc)
    hole = revolve([(0.0, 0.0), (1.65, 0.0), (1.65, 0.05), (0.0, 0.05)], zc, 24)
    contact = revolve([(0.0, 0.05), (0.75, 0.05), (0.75, 8.0), (0.0, 8.0)], zc, 24)
    pins = merge([box(-1.0, 1.0, -4.25, -3.75, -2.5, foot + 0.5), box(-0.25, 0.25, -9.5, -7.5, -2.0, foot + 0.5)])
    return ['#VRML V2.0 utf8\n', '# Same Sky RCJ-047 RCA jack, orange (hardware/tools/models3d.py)\n',
            shape(*body, ORANGE, spec=0.1, shine=0.2), shape(*feet, ORANGE, spec=0.1, shine=0.2),
            shape(*sleeve, NICKEL, spec=0.6, shine=0.6), shape(*insert, ORANGE, spec=0.1, shine=0.1),
            shape(*hole, HOLE, spec=0.0, shine=0.0), shape(*contact, NICKEL, spec=0.6, shine=0.6),
            shape(*pins, TIN, spec=0.5, shine=0.5)]


def wrdc():
    """Origin at pin 1 (centre contact, at the back) as in the footprint; the opening points to footprint +y (VRML
    -y), its front face 13.5 mm in front of pin 1. Pin 2 (sleeve) 7.7 mm and pin 3 (switch, on the side at x = 4.8)
    10.55 mm behind the front face."""
    zc, front = 6.4, -13.5
    block = cbox(-4.5, 4.5, front, front + 3.5, 0.0, 10.7, 0.4)               # square front block
    body = merge([box(-4.5, 4.5, front + 3.5, -1.7, 0.0, 6.2),                 # back part: flat sides, round top
                  revolve([(0.0, front + 3.5), (4.5, front + 3.5), (4.5, -1.7), (0.0, -1.7)], 6.2)])
    back = merge([box(-3.85, 3.85, -1.7, -0.3, 0.0, 10.3), box(-3.85, 3.85, -0.3, 1.0, 0.0, 3.4)])
    hole = revolve([(0.0, front - 0.02), (3.2, front - 0.02), (3.2, front), (0.0, front)], zc)
    pin = revolve([(0.0, front - 0.04), (1.0, front - 0.04), (1.0, front - 0.02), (0.0, front - 0.02)], zc, 24)
    pins = merge([box(-1.5, 1.5, -0.25, 0.25, -3.9, 0.5), box(-1.3, 1.3, -5.8 - 0.25, -5.8 + 0.25, -3.9, 0.5),
                  box(4.6, 5.0, -2.95 - 1.3, -2.95 + 1.3, -3.9, 4.2)])
    return ['#VRML V2.0 utf8\n', '# Wuerth WR-DC 694106301002 barrel jack (hardware/tools/models3d.py)\n',
            shape(*block, BLACK, spec=0.15, shine=0.3), shape(*body, BLACK, spec=0.15, shine=0.3),
            shape(*back, BLACK, spec=0.15, shine=0.3), shape(*hole, HOLE, spec=0.0, shine=0.0),
            shape(*pin, NICKEL, spec=0.6, shine=0.6), shape(*pins, TIN, spec=0.5, shine=0.5)]


def write():
    D.SHAPES.mkdir(parents=True, exist_ok=True)
    for name, parts in ((HB2E, relay()), (RCA, rca()), (WRDC, wrdc())):
        (D.SHAPES / name).write_text(''.join(parts), encoding='utf-8', newline='\n')
        print('3D model', name)


def model_path(name):
    """The path of one of these models, relative to the KiCad project as the library tables."""
    return f'${{KIPRJMOD}}/../lib/{D.SHAPES.name}/{name}'


def model_entry(name):
    """The (model ...) of a footprint."""
    return (f'\t(model "{model_path(name)}"\n'
            '\t\t(offset (xyz 0 0 0))\n\t\t(scale (xyz 1 1 1))\n\t\t(rotate (xyz 0 0 0))\n\t)\n')


if __name__ == '__main__':
    write()
