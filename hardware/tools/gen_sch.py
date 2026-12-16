"""The schematic spdif-8x1-rca.kicad_sch (one A2 sheet), drawn from design.py.

    python gen_sch.py           # with KiCad's Python, see hardware/README.md

Which pin is on which net comes from design.py alone; this script only sets where the symbols go, the wires,
labels, frames and texts. A pin that is not wired here gets a stub with a label or a power symbol (or a no-connect
flag). At the end kicad-cli exports a netlist, which is checked against design.py.
"""
import os
import sys
import copy
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sexpr import parse, dump, find, find_all, QStr as Q  # noqa: E402
import design as D  # noqa: E402

OUT = str(D.SCH_FILE)
ROOT = D.uid('root-sheet')
POWER = ('GND', '+5V', '+24V')
STUB = 2.54
COMP = {c['ref']: c for c in D.COMPONENTS}


def r4(v):
    v = round(v + 0.0, 4)
    return 0.0 if v == 0 else v


# ------------------------------------------------------------------ symbol libraries
_libs = {}


def _lib(nick):
    if nick not in _libs:
        if nick == D.PROJECT:
            path = str(D.SYMLIB)
        else:
            path = os.path.join(D.kicad_symbols(), nick + '.kicad_sym')
        with open(path, encoding='utf8') as fh:
            _libs[nick] = parse(fh.read())[0]
    return _libs[nick]


def _raw(nick, name):
    for s in find_all(_lib(nick), 'symbol'):
        if s[1] == name:
            return s
    raise KeyError(f'{nick}:{name}')


def flat_symbol(nick, name):
    """The symbol with its 'extends' resolved (embedded symbols must not be derived)."""
    s = copy.deepcopy(_raw(nick, name))
    ext = find(s, 'extends')
    if not ext:
        return s
    pname = str(ext[1])
    parent = flat_symbol(nick, pname)
    cprops = {p[1]: p for p in find_all(s, 'property')}
    cother = {x[0]: x for x in s[2:] if isinstance(x, list) and x and x[0] not in ('property', 'symbol', 'extends')}
    out = ['symbol', Q(name)]
    used = set()
    for x in parent[2:]:
        if not isinstance(x, list) or not x:
            out.append(x)
            continue
        k = x[0]
        if k == 'property':
            if x[1] in cprops:
                out.append(cprops[x[1]])
                used.add(x[1])
            else:
                out.append(x)
        elif k == 'symbol':
            sub = copy.deepcopy(x)
            sub[1] = Q(name + str(x[1])[len(pname):])
            out.append(sub)
        elif k in cother:
            out.append(cother.pop(k))
        else:
            out.append(x)
    extra = [p for n, p in cprops.items() if n not in used]
    if extra:
        idx = max(i for i, x in enumerate(out) if isinstance(x, list) and x and x[0] == 'property') + 1
        out[idx:idx] = extra
    for x in cother.values():
        out.insert(2, x)
    return out


def tf(rot, lx, ly):
    """Library coordinates (y up) -> offset on the sheet (y down)."""
    return {0: (lx, -ly), 90: (-ly, -lx), 180: (-lx, ly), 270: (ly, lx)}[rot % 360]


# direction away from the connection point in library coordinates, by pin angle
OUTDIR = {0: (-1, 0), 90: (0, -1), 180: (1, 0), 270: (0, 1)}
DIRS = {'right': (1, 0), 'left': (-1, 0), 'up': (0, -1), 'down': (0, 1)}


def sym_pins(sym):
    """{unit: {number: (x, y, angle)}} of body style 0/1."""
    name = str(sym[1]).split(':')[-1]
    pins = {}
    for sub in find_all(sym, 'symbol'):
        unit, style = (int(v) for v in str(sub[1])[len(name) + 1:].split('_'))
        if style not in (0, 1):
            continue
        for p in find_all(sub, 'pin'):
            at = find(p, 'at')
            num = str(find(p, 'number')[1])
            pins.setdefault(unit, {})[num] = (float(at[1]), float(at[2]), int(float(at[3])) % 360)
    return pins


def flag(sym, key, default):
    x = find(sym, key)
    return x[1] if x else default


# ------------------------------------------------------------------ schematic
class Sch:
    def __init__(self):
        self.items = []
        self.libsyms = {}
        self.pins = {}        # (ref, number) -> (x, y, (dx, dy))
        self.done = set()     # pins wired already
        self.placed = {}      # ref -> set(units)
        self.wires = []       # [(x1, y1, x2, y2)]
        self.labels = []      # (name, x, y)
        self.pinpts = []      # connection points of all pins, power symbols included
        self.npwr = 0
        self.nflg = 0

    def lsym(self, lib_id):
        if lib_id not in self.libsyms:
            nick, name = lib_id.split(':', 1)
            s = flat_symbol(nick, name)
            s[1] = Q(lib_id)
            self.libsyms[lib_id] = s
        return self.libsyms[lib_id]

    # ---------------------------------------------------------------- symbols
    def _symbol(self, lib_id, ref, value, x, y, rot, unit, uuid, footprint='', extra=None, fields=None,
                props=None):
        """fields: {field name: 'hide' | (dx, dy)}, the offset on the sheet from the origin of the symbol."""
        sym = self.lsym(lib_id)
        fields = fields or {}
        x, y = r4(D.g(x)), r4(D.g(y))
        node = ['symbol', ['lib_id', Q(lib_id)], ['at', x, y, rot], ['unit', unit], ['body_style', 1],
                ['exclude_from_sim', flag(sym, 'exclude_from_sim', 'no')], ['in_bom', flag(sym, 'in_bom', 'yes')],
                ['on_board', flag(sym, 'on_board', 'yes')], ['in_pos_files', flag(sym, 'in_pos_files', 'yes')],
                ['dnp', 'no'], ['uuid', Q(uuid)]]
        values = {'Reference': ref, 'Value': value}
        if footprint:
            values['Footprint'] = footprint
        values.update(props or {})
        for p in find_all(sym, 'property'):
            pname = str(p[1])
            if pname.startswith('ki_'):
                continue
            at = find(p, 'at')
            dx, dy = tf(rot, float(at[1]), float(at[2]))
            ov = fields.get(pname)
            if isinstance(ov, tuple):
                dx, dy = ov
            prop = ['property', Q(pname), Q(values.get(pname, str(p[2]))), ['at', r4(x + dx), r4(y + dy), at[3]]]
            rest = [copy.deepcopy(e) for e in p[3:] if isinstance(e, list) and e[0] != 'at']
            if ov == 'hide':
                rest = [e for e in rest if e[0] != 'hide']
                rest.insert(0, ['hide', 'yes'])
            node.append(prop + rest)
        for k, v in (extra or {}).items():
            node.append(['property', Q(k), Q(v), ['at', x, y, 0], ['hide', 'yes'],
                         ['effects', ['font', ['size', 1.27, 1.27]]]])
        allpins = sym_pins(sym)
        mypins = dict(allpins.get(0, {}))
        mypins.update(allpins.get(unit, {}))
        for num in sorted(mypins, key=lambda n: (len(n), n)):
            node.append(['pin', Q(num), ['uuid', Q(D.uid(f'pin-{uuid}-{num}'))]])
        node.append(['instances', ['project', Q(D.PROJECT),
                                   ['path', Q('/' + ROOT), ['reference', Q(ref)], ['unit', unit]]]])
        self.items.append(node)
        res = {}
        for num, (lx, ly, ang) in mypins.items():
            dx, dy = tf(rot, lx, ly)
            ox, oy = tf(rot, *OUTDIR[ang])
            res[num] = (r4(x + dx), r4(y + dy), (int(ox), int(oy)))
            self.pinpts.append((r4(x + dx), r4(y + dy)))
        return res

    def place(self, ref, x, y, rot=0, unit=1, fields=None):
        c = COMP[ref]
        uuid = c['uuid'] if unit == 1 else D.uid(f'sym-{ref}-u{unit}')
        extra = {}
        if c.get('mpn'):
            extra['MPN'] = c['mpn']
        if c.get('lcsc'):
            extra['LCSC'] = c['lcsc']
        props = {}
        if c.get('desc'):
            props['Description'] = c['desc']
        if c.get('datasheet'):
            props['Datasheet'] = c['datasheet']
        pins = self._symbol(c['symbol'], ref, c['value'], x, y, rot, unit, uuid, c['footprint'], extra, fields,
                            props)
        for num, v in pins.items():
            self.pins[(ref, num)] = v
        self.placed.setdefault(ref, set()).add(unit)

    def P(self, ref, num):
        """Connection point of a pin, which counts as wired from now on."""
        key = (ref, str(num))
        self.done.add(key)
        x, y, _ = self.pins[key]
        return (x, y)

    def power(self, net, x, y, body='up'):
        lib_id = 'power:' + net
        sym = self.lsym(lib_id)
        (lx, ly, ang), = sym_pins(sym)[1].values() if 1 in sym_pins(sym) else sym_pins(sym)[0].values()
        bx, by = -OUTDIR[ang][0], -OUTDIR[ang][1]
        want = DIRS[body]
        rot = next(r for r in (0, 90, 180, 270) if tf(r, bx, by) == want)
        self.npwr += 1
        ref = f'#PWR{self.npwr:03d}'
        self._symbol(lib_id, ref, net, x, y, rot, 1, D.uid(f'pwr-{ref}'))

    def pwr_flag(self, x, y, body='up'):
        lib_id = 'power:PWR_FLAG'
        sym = self.lsym(lib_id)
        allp = sym_pins(sym)
        (lx, ly, ang), = (allp.get(1) or allp.get(0)).values()
        bx, by = -OUTDIR[ang][0], -OUTDIR[ang][1]
        rot = next(r for r in (0, 90, 180, 270) if tf(r, bx, by) == DIRS[body])
        self.nflg += 1
        ref = f'#FLG{self.nflg:02d}'
        self._symbol(lib_id, ref, 'PWR_FLAG', x, y, rot, 1, D.uid(f'flg-{ref}'))

    # ---------------------------------------------------------------- drawing and connections
    def wire(self, *pts):
        for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
            self.wires.append((r4(x1), r4(y1), r4(x2), r4(y2)))

    def label(self, name, x, y, angle=0):
        just = 'left bottom' if angle in (0, 90) else 'right bottom'
        self.items.append(['label', Q(name), ['at', r4(x), r4(y), angle],
                           ['effects', ['font', ['size', 1.27, 1.27]], ['justify'] + just.split()],
                           ['uuid', Q(D.uid(f'lbl-{name}-{x:.3f}-{y:.3f}'))]])
        self.labels.append((name, r4(x), r4(y)))

    def noconn(self, x, y):
        self.items.append(['no_connect', ['at', r4(x), r4(y)], ['uuid', Q(D.uid(f'nc-{x:.3f}-{y:.3f}'))]])

    def text(self, txt, x, y, size=1.27, bold=False, just='left top'):
        font = ['font', ['size', size, size]]
        if bold:
            font += [['thickness', round(size * 0.2, 3)], ['bold', 'yes']]
        self.items.append(['text', Q(txt), ['exclude_from_sim', 'no'], ['at', r4(x), r4(y), 0],
                           ['effects', font, ['justify'] + just.split()],
                           ['uuid', Q(D.uid(f'txt-{txt[:30]}-{x:.2f}-{y:.2f}'))]])

    def frame(self, x1, y1, x2, y2, title):
        self.items.append(['rectangle', ['start', r4(x1), r4(y1)], ['end', r4(x2), r4(y2)],
                           ['stroke', ['width', 0.254], ['type', 'dash']], ['fill', ['type', 'none']],
                           ['uuid', Q(D.uid(f'frame-{title}'))]])
        self.text(title, x1 + 2.54, y1 + 1.905, size=2.0, bold=True)

    def stub_power(self, net, x, y, d, bend=False):
        """Stub from the pin with a power symbol; from a horizontal pin optionally bent."""
        ex, ey = x + STUB * d[0], y + STUB * d[1]
        up = net != 'GND'
        if bend and d[1] == 0:
            fy = ey + (-STUB if up else STUB)
            self.wire((x, y), (ex, ey), (ex, fy))
            self.power(net, ex, fy, 'up' if up else 'down')
            return
        self.wire((x, y), (ex, ey))
        body = {(1, 0): 'right', (-1, 0): 'left', (0, -1): 'up', (0, 1): 'down'}[d]
        self.power(net, ex, ey, body)

    def stub_label(self, net, x, y, d):
        ex, ey = x + STUB * d[0], y + STUB * d[1]
        self.wire((x, y), (ex, ey))
        ang = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[d]
        self.label(net.lstrip('/'), ex, ey, ang)

    def pin_power(self, ref, num, bend=False):
        x, y, d = self.pins[(ref, str(num))]
        self.done.add((ref, str(num)))
        self.stub_power(COMP[ref]['pins'][str(num)], x, y, d, bend)

    # ---------------------------------------------------------------- finishing
    def autoconnect(self):
        for c in D.COMPONENTS:
            if c['ref'] not in self.placed:
                raise RuntimeError(f"{c['ref']} not placed")
            for num, net in c['pins'].items():
                key = (c['ref'], num)
                if key in self.done:
                    continue
                if key not in self.pins:
                    raise RuntimeError(f'pin {key} not in the symbol')
                x, y, d = self.pins[key]
                if net is None:
                    self.noconn(x, y)
                elif net in POWER:
                    self.stub_power(net, x, y, d)
                else:
                    self.stub_label(net, x, y, d)
                self.done.add(key)
        missing = [k for k in self.pins if k not in self.done]
        if missing:
            raise RuntimeError(f'pins without a net in design.py: {missing}')

    def _split_wires(self):
        pts = set(self.pinpts) | {(x, y) for _, x, y in self.labels}
        for x1, y1, x2, y2 in self.wires:
            pts.add((x1, y1))
            pts.add((x2, y2))
        out = []
        for x1, y1, x2, y2 in self.wires:
            inner = []
            for (px, py) in pts:
                if (px, py) in ((x1, y1), (x2, y2)):
                    continue
                if x1 == x2 == px and min(y1, y2) < py < max(y1, y2):
                    inner.append((px, py))
                elif y1 == y2 == py and min(x1, x2) < px < max(x1, x2):
                    inner.append((px, py))
            seq = [(x1, y1)] + sorted(inner, key=lambda p: abs(p[0] - x1) + abs(p[1] - y1)) + [(x2, y2)]
            for a, b in zip(seq[:-1], seq[1:]):
                out.append((a[0], a[1], b[0], b[1]))
        self.wires = out

    def finish(self):
        self.autoconnect()
        self._split_wires()
        count = {}
        for x1, y1, x2, y2 in self.wires:
            for p in ((x1, y1), (x2, y2)):
                count[p] = count.get(p, 0) + 1
        for p in self.pinpts:
            if p in count:
                count[p] += 1
        for (x, y), n in sorted(count.items()):
            if n >= 3:
                self.items.append(['junction', ['at', x, y], ['diameter', 0], ['color', 0, 0, 0, 0],
                                   ['uuid', Q(D.uid(f'jct-{x:.3f}-{y:.3f}'))]])
        for x1, y1, x2, y2 in self.wires:
            self.items.append(['wire', ['pts', ['xy', x1, y1], ['xy', x2, y2]],
                               ['stroke', ['width', 0], ['type', 'default']],
                               ['uuid', Q(D.uid(f'w-{x1:.3f}-{y1:.3f}-{x2:.3f}-{y2:.3f}'))]])

    def write(self, path):
        doc = ['kicad_sch', ['version', '20260306'], ['generator', Q('eeschema')], ['generator_version', Q('10.0')],
               ['uuid', Q(ROOT)], ['paper', Q('A2')],
               ['title_block', ['title', Q(D.TITLE)], ['date', Q(D.DATE)],
                ['rev', Q(D.REVISION)], ['company', Q('')],
                ['comment', 1, Q('8 inputs + 1 output RCA, relays HB2E-DC24V, logic 74HC148/161/238/14')],
                ['comment', 2, Q('Inactive inputs terminated with 75 Ohm; inputs galvanically isolated')]],
               ['lib_symbols'] + [self.libsyms[k] for k in sorted(self.libsyms)]]
        doc += self.items
        doc += [['sheet_instances', ['path', Q('/'), ['page', Q('1')]]], ['embedded_fonts', 'no']]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf8', newline='\n') as fh:
            fh.write(dump(doc) + '\n')


# ------------------------------------------------------------------ sections
def power_section(s):
    s.frame(20.32, 22.86, 134.62, 58.42, 'Supply 24 V DC / 5 V')
    s.place('J10', 27.94, 40.64)
    s.place('D20', 50.8, 38.1, 180)
    s.place('C10', 71.12, 41.91)
    s.place('C11', 83.82, 41.91)
    s.place('U10', 101.6, 38.1)
    s.place('C12', 116.84, 41.91)
    s.wire(s.P('J10', 1), s.P('D20', 2))
    s.label('VIN', 39.37, 38.1)
    s.wire(s.P('J10', 2), (35.56, 45.72), (35.56, 48.26))          # pin 3 (switch) stays open
    s.power('GND', 35.56, 48.26, 'down')
    s.wire((35.56, 45.72), (43.18, 45.72))
    s.pwr_flag(43.18, 45.72, 'down')
    s.wire(s.P('D20', 1), (60.96, 38.1), s.P('C10', 1), (77.47, 38.1), s.P('C11', 1), s.P('U10', 3))
    s.wire((60.96, 38.1), (60.96, 33.02))
    s.power('+24V', 60.96, 33.02, 'up')
    s.wire((77.47, 38.1), (77.47, 33.02))
    s.pwr_flag(77.47, 33.02, 'up')
    s.wire(s.P('U10', 1), s.P('C12', 1), (124.46, 38.1), (124.46, 33.02))
    s.power('+5V', 124.46, 33.02, 'up')


GATE = {'Reference': (0, -5.08), 'Value': 'hide'}   # gates: the reference above the symbol


def clock_section(s):
    s.frame(20.32, 62.23, 162.56, 134.62, 'Clock, debounce, power-on reset (U4 74HC14)')
    # power-on reset
    s.place('R23', 55.88, 77.47)
    s.place('C21', 55.88, 85.09)
    s.place('D22', 45.72, 77.47, 270)
    s.place('U4', 73.66, 81.28, unit=2, fields=GATE)
    s.place('U4', 96.52, 81.28, unit=3, fields=GATE)
    s.wire(s.P('D22', 2), s.P('R23', 2), s.P('U4', 3))
    s.P('C21', 1)
    s.label('VR', 59.69, 81.28)
    s.wire(s.P('U4', 4), s.P('U4', 5))
    s.label('RST', 82.55, 81.28)
    # clock
    s.place('D21', 45.72, 101.6)
    s.place('R21', 58.42, 101.6, 270)
    s.place('R20', 68.58, 97.79)
    s.place('C20', 68.58, 105.41)
    s.place('R22', 78.74, 105.41)
    s.place('SW9', 78.74, 118.11, 270)
    s.place('U4', 96.52, 101.6, unit=1, fields=GATE)
    s.wire(s.P('D21', 2), s.P('R21', 2))
    s.label('DGS', 50.8, 101.6)
    s.wire(s.P('R21', 1), s.P('R20', 2), s.P('R22', 1), s.P('U4', 1))
    s.P('C20', 1)
    s.label('VC', 83.82, 101.6)
    s.wire(s.P('R22', 2), s.P('SW9', 1))
    s.label('NXT', 78.74, 111.76)
    # unused gates, supply
    for unit, y in ((4, 71.12), (5, 83.82), (6, 96.52)):
        s.place('U4', 127.0, y, unit=unit, fields=GATE)
    for num in (9, 11, 13):
        s.pin_power('U4', num, bend=True)
    s.place('U4', 149.86, 83.82, unit=7)


def logic_section(s):
    s.frame(170.18, 48.26, 368.3, 111.76, 'Button encoder, counter, one-of-eight decoder')
    s.place('U1', 203.2, 78.74)
    s.place('U2', 271.78, 81.28)
    s.place('U3', 340.36, 78.74)
    for a, b, name in ((9, 3, 'A0n'), (7, 4, 'A1n'), (6, 5, 'A2n'), (14, 9, 'GSn')):
        p = s.P('U1', a)
        s.wire(p, s.P('U2', b))
        s.label(name, p[0] + 5.08, p[1])
    for a, b, name in ((14, 1, 'Q0'), (13, 2, 'Q1'), (12, 3, 'Q2')):
        p = s.P('U2', a)
        s.wire(p, s.P('U3', b))
        s.label(name, p[0] + 5.08, p[1])
    s.pin_power('U1', 5, bend=True)
    # CEP and CET together to +5V
    x7, y7 = s.P('U2', 7)
    x10, y10 = s.P('U2', 10)
    s.wire((x7, y7), (x7 - 2.54, y7), (x10 - 2.54, y10), (x10, y10))
    s.wire((x7 - 2.54, y7), (x7 - 5.08, y7))
    s.power('+5V', x7 - 5.08, y7, 'left')
    # /E1 and /E2 together to GND
    x4, y4 = s.P('U3', 4)
    x5, y5 = s.P('U3', 5)
    s.wire((x4, y4), (x4 - 2.54, y4), (x5 - 2.54, y5), (x5, y5))
    s.wire((x4 - 2.54, y4), (x4 - 5.08, y4))
    s.power('GND', x4 - 5.08, y4, 'left')
    # decoupling capacitors
    s.frame(170.18, 116.84, 236.22, 144.78, 'Decoupling 100 nF')
    for n, ref in enumerate(['C1', 'C2', 'C3', 'C4']):
        s.place(ref, 182.88 + 12.7 * n, 132.08)


def backup_section(s):
    s.frame(241.3, 116.84, 368.3, 177.8, 'Keeping the input while the power is off (coin cell)')
    # supply of U2/U3: +5V or the cell
    s.place('D23', 287.02, 133.35)
    s.place('R24', 303.53, 133.35, 270)
    s.place('BT1', 314.96, 140.97)
    s.pin_power('D23', 1, bend=True)
    s.wire(s.P('D23', 2), s.P('R24', 2))
    s.label('BATR', 295.91, 133.35)
    s.wire(s.P('R24', 1), (314.96, 133.35), s.P('BT1', 1))
    s.label('BAT', 308.61, 133.35)
    s.wire(s.P('D23', 3), (287.02, 143.51))
    s.label('VBK', 287.02, 143.51, 270)
    s.wire((287.02, 140.97), (292.1, 140.97))
    s.pwr_flag(292.1, 140.97, 'down')
    # clock of U2, held low during the reset
    s.place('R25', 264.16, 154.94, 90)
    s.place('D24', 281.94, 154.94)
    s.place('R26', 294.64, 166.37)
    s.wire(s.P('R25', 2), s.P('D24', 1))
    s.label('CLKG', 269.24, 154.94)
    s.wire(s.P('D24', 3), (281.94, 162.56), s.P('R26', 1))
    s.label('RSTn', 284.48, 162.56)
    # JP2: /CLR of U2 to VBK (bridged by copper) or to the reset
    s.place('JP2', 347.98, 130.81, fields={'Reference': (0, -6.35), 'Value': (0, -3.81)})
    s.wire(s.P('JP2', 1), (340.36, 130.81))
    s.label('VBK', 340.36, 130.81, 180)
    s.wire(s.P('JP2', 3), (355.6, 130.81))
    s.label('RSTn', 355.6, 130.81)
    s.wire(s.P('JP2', 2), (347.98, 137.16), (353.06, 137.16))
    s.label('CLRn', 353.06, 137.16)
    s.text('JP2, 1-2 joined (KEEP): U2\n'
           'keeps the input. Without the\n'
           'cell, cut 1-2 and bridge 2-3\n'
           '(IN1): input 1 at power-on.', 332.74, 140.97)
    s.text('U2 and U3 run from VBK: from +5 V through D23, or from\n'
           'the coin cell BT1 through R24, so U2 keeps the selected\n'
           'input while the power is off. During the power-on reset\n'
           'D24 holds the clock of U2 low, and U3 stays off.', 304.8, 153.67)


def output_section(s):
    s.frame(375.92, 22.86, 441.96, 76.2, 'Output, ground option')
    s.place('J9', 400.05, 40.64)
    s.place('JP1', 400.05, 63.5)
    s.pin_power('JP1', 1, bend=True)
    s.frame(449.58, 22.86, 515.62, 50.8, 'Mounting holes (no copper)')
    for n in range(4):
        s.place(f'H{n + 1}', 459.74 + 15.24 * n, 38.1)


def channel(s, k, bx, by):
    s.frame(bx - 5.08, by, bx + 113.03, by + 83.82, f'Channel {k}')
    s.place(f'J{k}', bx + 10.16, by + 20.32)
    s.place(f'K{k}', bx + 45.72, by + 20.32)
    s.place(f'RT{k}', bx + 78.74, by + 20.32)
    s.place(f'Q{k}', bx + 33.02, by + 55.88)
    s.place(f'D{k}', bx + 40.64, by + 38.1, 270)
    s.place(f'RB{k}', bx + 20.32, by + 55.88, 90)
    s.place(f'RBE{k}', bx + 25.4, by + 59.69)
    s.place(f'RL{k}', bx + 12.7, by + 59.69)
    s.place(f'LED{k}', bx + 12.7, by + 69.85, 90, fields={'Value': (5.08, 0)})
    s.place(f'RP{k}', bx + 88.9, by + 20.32, 180)
    s.place(f'SW{k}', bx + 99.06, by + 30.48)
    # coil -> collector, flyback diode
    c14 = s.P(f'K{k}', 14)
    s.wire(c14, (c14[0], by + 44.45), s.P(f'Q{k}', 3))
    s.wire(s.P(f'D{k}', 2), (bx + 40.64, by + 44.45), (c14[0], by + 44.45))
    s.label(f'COL{k}', c14[0], by + 36.83, 180)
    s.pin_power(f'D{k}', 1)
    # base
    s.wire(s.P(f'RB{k}', 2), s.P(f'RBE{k}', 1), s.P(f'Q{k}', 1))
    s.label(f'B{k}', bx + 26.67, by + 55.88, 90)
    # decoder output -> base resistor and LED
    s.wire(s.P(f'RB{k}', 1), s.P(f'RL{k}', 1), (bx + 7.62, by + 55.88))
    s.label(f'Y{k}', bx + 7.62, by + 55.88, 180)
    s.wire(s.P(f'RL{k}', 2), s.P(f'LED{k}', 2))
    s.label(f'LA{k}', bx + 12.7, by + 64.77)
    # button with pull-up
    rp = s.P(f'RP{k}', 1)
    node = (rp[0], by + 30.48)
    s.wire(rp, node, s.P(f'SW{k}', 1))
    s.wire(node, (rp[0], by + 35.56))
    s.label(f'I{k}', rp[0], by + 35.56, 270)
    sw2 = s.P(f'SW{k}', 2)
    s.wire(sw2, (sw2[0] + 2.54, sw2[1]), (sw2[0] + 2.54, sw2[1] + 2.54))
    s.power('GND', sw2[0] + 2.54, sw2[1] + 2.54, 'down')


NOTES = """HOW IT WORKS
- Direct select SW1..SW8 and/or NEXT (SW9): either or both can be fitted.
- U1 (74HC148) encodes the button pressed: channel k -> code k-1.
- Every press discharges C20 (through R21/D21 or R22). U4A turns that into
  a debounced clock (rising edge about 1 ms after the press).
  Direct select: /GS = L -> U2 (74HC161) loads the code.
  NEXT: U2 counts on, 1-2-...-8-1 (Q3 stays unused).
- U3 (74HC238) switches exactly one of Y1..Y8 high -> transistor Qk turns
  relay Kk on, LEDk lights.
- U2 and U3 run from VBK, +5 V or the coin cell BT1: U2 keeps the selected
  input while the power is off. Without a cell it starts at a random one,
  or at input 1 with JP2 bridged 2-3 instead of 1-2.
- Power-on reset (R23/C21, U4B/U4C), about 0.3 s: U3 is disabled, no relay
  is on, and D24 holds the clock of U2 low until C20 has charged.

SIGNAL PATH (75 OHM)
- Relay Kk, pole B: INk -> OUT.  Pole A: shield SHk -> GND_OUT.
- Released (NC): INk is terminated with RTk (75 Ohm) to SHk.
- Only the selected input reaches the output, signal and shield; the others
  are isolated from it, from each other and from the logic.
  JP1 (open) ties the logic GND to GND_OUT if needed.
- Lines IN/OUT: CPWG, width 1.2 mm, gap 1.5 mm, 1.6 mm FR4 = 75 Ohm.
- Relay coils 24 V / 1 kOhm (24 mA), only one relay on at a time."""


def build():
    s = Sch()
    power_section(s)
    clock_section(s)
    logic_section(s)
    output_section(s)
    backup_section(s)
    s.text(NOTES, 378.46, 86.36, size=1.5)
    for i in range(D.N_CH):
        channel(s, i + 1, 30.48 + 139.7 * (i % 4), 180.34 + 91.44 * (i // 4))
    s.finish()
    s.write(OUT)
    return s


# ------------------------------------------------------------------ check
def check_netlist():
    out = os.path.join(tempfile.gettempdir(), D.PROJECT + '-check.net')
    r = subprocess.run([D.kicad_cli(), 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', out, OUT],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return [f'kicad-cli failed: {r.stdout} {r.stderr}']
    with open(out, encoding='utf8') as fh:
        net = parse(fh.read())[0]
    got = {}
    for n in find_all(find(net, 'nets'), 'net'):
        name = str(find(n, 'name')[1])
        for node in find_all(n, 'node'):
            got[(str(find(node, 'ref')[1]), str(find(node, 'pin')[1]))] = name
    errors = []
    for c in D.COMPONENTS:
        for pin, want in c['pins'].items():
            have = got.get((c['ref'], pin))
            if want is None:
                if have and not have.startswith('unconnected-'):
                    errors.append(f"{c['ref']}.{pin}: should be open, is on {have}")
            elif have != want:
                errors.append(f"{c['ref']}.{pin}: should be on {want}, is on {have}")
    return errors


if __name__ == '__main__':
    build()
    print('written:', os.path.relpath(OUT, D.REPO))
    errs = check_netlist()
    print('netlist check:', 'OK' if not errs else f'{len(errs)} differences')
    for e in errs[:40]:
        print('  ', e)
