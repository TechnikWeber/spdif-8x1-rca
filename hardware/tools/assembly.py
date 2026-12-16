"""The assembly drawing (PDF, 4 pages, 300 dpi), drawn straight from the board.

All views are from the top; a part on the bottom side (the coin cell holder BT1) is drawn dashed.

  page 1  overview: through-hole parts and ICs
  page 2  detail A: supply, clock and reset, logic, pull-ups RP1-RP8
  page 3  detail B: channel 1 (channels 2-8 are the same)
  page 4  bill of materials

Run by export.py, or alone with KiCad's Python: python assembly.py [DIR], which also saves the pages as PNG in DIR.
"""
import os
import sys
import math
import collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcbnew  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
import design as D  # noqa: E402
from pcbkit import poly_points, TOMM, MM  # noqa: E402

DPI = 300
A4L, A4P = (3508, 2480), (2480, 3508)
MARGIN = 110
FONTS = (('arial.ttf', 'arialbd.ttf'), ('DejaVuSans.ttf', 'DejaVuSans-Bold.ttf'),
         ('LiberationSans-Regular.ttf', 'LiberationSans-Bold.ttf'))     # Windows, Linux
COMP = {c['ref']: c for c in D.COMPONENTS}
INK = (20, 20, 20)
BLUE = (25, 70, 170)
CYAN = (0, 150, 200)
RED = (210, 35, 35)
GREY = (120, 120, 120)
BOTTOM_INK = (40, 40, 40)
POLARIZED = ('U', 'D', 'LED', 'Q', 'K', 'BT')    # pad 1 marked red
BODY_FILL = {'R': (212, 228, 250), 'RT': (212, 228, 250), 'RB': (212, 228, 250), 'RBE': (212, 228, 250),
             'RL': (212, 228, 250), 'RP': (212, 228, 250), 'C': (250, 230, 200), 'D': (232, 218, 246),
             'LED': (210, 245, 200), 'Q': (215, 240, 215), 'U': (226, 226, 226), 'K': (248, 246, 214),
             'J': (238, 238, 238), 'SW': (238, 238, 238), 'JP': (255, 236, 160)}


def font(px, bold=False):
    """The first of FONTS that is installed."""
    for regular, heavy in FONTS:
        try:
            return ImageFont.truetype(heavy if bold else regular, int(px))
        except OSError:
            continue
    raise SystemExit('no font of FONTS found')


def split_ref(ref):
    head = ref.rstrip('0123456789')
    return head, int(ref[len(head):] or 0)


def compress_refs(refs):
    """['RT1',...,'RT8','D21'] -> 'RT1–RT8, D21'"""
    groups = collections.OrderedDict()
    for r in refs:
        h, n = split_ref(r)
        groups.setdefault(h, []).append(n)
    out = []
    for h, ns in groups.items():
        ns = sorted(ns)
        runs = [[ns[0]]]
        for n in ns[1:]:
            if n == runs[-1][-1] + 1:
                runs[-1].append(n)
            else:
                runs.append([n])
        for run in runs:
            if len(run) >= 3:
                out.append(f'{h}{run[0]}–{h}{run[-1]}')
            else:
                out.extend(f'{h}{n}' for n in run)
    return ', '.join(out)


def union(a, b):
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def bbox_mm(item):
    bb = item.GetBoundingBox()
    return (TOMM(bb.GetLeft()), TOMM(bb.GetTop()), TOMM(bb.GetRight()), TOMM(bb.GetBottom()))


def vmm(v):
    return (TOMM(v.x), TOMM(v.y))


def prefix(ref):
    return split_ref(ref)[0]


# ------------------------------------------------------------------ reading the board
class Part:
    def __init__(self, fp):
        self.fp = fp
        self.ref = fp.GetReference()
        self.pads = list(fp.Pads())
        self.bottom = fp.IsFlipped()            # on the bottom side: drawn dashed
        fab = pcbnew.B_Fab if self.bottom else pcbnew.F_Fab
        self.fab = [g for g in fp.GraphicalItems() if g.Type() == pcbnew.PCB_SHAPE_T and g.GetLayer() == fab]
        pr = None
        for p in self.pads:
            pr = bbox_mm(p) if pr is None else union(pr, bbox_mm(p))
        body = None
        for g in self.fab:
            body = bbox_mm(g) if body is None else union(body, bbox_mm(g))
        self.padbox = pr
        self.body = body or pr
        self.center = ((self.body[0] + self.body[2]) / 2, (self.body[1] + self.body[3]) / 2)
        c = COMP.get(self.ref, {})
        self.value = c.get('value', fp.GetValue())


def load(pcb_path):
    board = pcbnew.LoadBoard(pcb_path)
    parts = {fp.GetReference(): Part(fp) for fp in board.GetFootprints()}
    return board, parts


# ------------------------------------------------------------------ drawing
class View:
    """Board (mm) -> page (px), for a window win = (x0, y0, x1, y1)."""

    def __init__(self, win, s, ox, oy):
        self.win, self.s, self.ox, self.oy = win, s, ox, oy

    def P(self, x, y):
        return (self.ox + (x - self.win[0]) * self.s, self.oy + (y - self.win[1]) * self.s)

    def R(self, r):
        a, b = self.P(r[0], r[1]), self.P(r[2], r[3])
        return (a[0], a[1], b[0], b[1])

    @property
    def px(self):
        return (int(round((self.win[2] - self.win[0]) * self.s)), int(round((self.win[3] - self.win[1]) * self.s)))

    def rect(self):
        w, h = self.px
        return (self.ox, self.oy, self.ox + w, self.oy + h)


def arc_points(g):
    c, s, e, m = vmm(g.GetCenter()), vmm(g.GetStart()), vmm(g.GetEnd()), vmm(g.GetArcMid())
    r = math.hypot(s[0] - c[0], s[1] - c[1])
    ang = [math.atan2(p[1] - c[1], p[0] - c[0]) for p in (s, e, m)]
    sweep = (ang[1] - ang[0]) % (2 * math.pi)
    if (ang[2] - ang[0]) % (2 * math.pi) > sweep:      # the other way round
        sweep -= 2 * math.pi
    n = max(8, int(abs(sweep) * 12))
    return [(c[0] + r * math.cos(ang[0] + sweep * i / n), c[1] + r * math.sin(ang[0] + sweep * i / n))
            for i in range(n + 1)]


def shape_points(g):
    """A line or an arc of an outline as points (mm)."""
    st = g.GetShape()
    if st == pcbnew.SHAPE_T_SEGMENT:
        return [vmm(g.GetStart()), vmm(g.GetEnd())]
    if st == pcbnew.SHAPE_T_ARC:
        return arc_points(g)
    return []


def dashed(d, pts, color, width, dash=22, gap=14):
    """A dashed polyline (px)."""
    on, left = True, dash
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        seg = math.hypot(x1 - x0, y1 - y0)
        t = 0.0
        while t < seg:
            step = min(left, seg - t)
            if on:
                a, b = t / seg, (t + step) / seg
                d.line([(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a), (x0 + (x1 - x0) * b, y0 + (y1 - y0) * b)],
                       fill=color, width=width)
            t += step
            left -= step
            if left <= 1e-9:
                on = not on
                left = dash if on else gap


def draw_shape(d, V, g, color, width):
    st = g.GetShape()
    if st == pcbnew.SHAPE_T_SEGMENT:
        d.line([V.P(*vmm(g.GetStart())), V.P(*vmm(g.GetEnd()))], fill=color, width=width)
    elif st == pcbnew.SHAPE_T_RECT:
        (x0, y0), (x1, y1) = vmm(g.GetStart()), vmm(g.GetEnd())
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
        d.line([V.P(*p) for p in pts], fill=color, width=width, joint='curve')
    elif st == pcbnew.SHAPE_T_CIRCLE:
        (cx, cy), r = vmm(g.GetCenter()), TOMM(g.GetRadius())
        a, b = V.P(cx - r, cy - r), V.P(cx + r, cy + r)
        d.ellipse([a[0], a[1], b[0], b[1]], outline=color, width=width)
    elif st == pcbnew.SHAPE_T_ARC:
        d.line([V.P(*p) for p in arc_points(g)], fill=color, width=width, joint='curve')
    elif st == pcbnew.SHAPE_T_POLY:
        for pts, _ in poly_points(g.GetPolyShape()):
            d.line([V.P(*p) for p in pts + pts[:1]], fill=color, width=width, joint='curve')


def draw_board(img, board, parts, V, pin1=True):
    """The board in the window V on img, cut to the window."""
    w, h = V.px
    sub = Image.new('RGB', (w, h), 'white')
    d = ImageDraw.Draw(sub)
    L = View(V.win, V.s, 0, 0)
    # board
    edges = [g for g in board.GetDrawings() if g.GetLayer() == pcbnew.Edge_Cuts and g.Type() == pcbnew.PCB_SHAPE_T]
    eb = None
    for g in edges:
        eb = bbox_mm(g) if eb is None else union(eb, bbox_mm(g))
    d.rectangle(L.R(eb), fill=(243, 247, 241))
    lw = max(2, int(V.s * 0.06))
    # bodies (outlines on F.Fab) filled
    for p in parts.values():
        col = BODY_FILL.get(prefix(p.ref))
        if col and p.fab and not p.bottom:
            d.rectangle(L.R(p.body), fill=col)
    # Pads
    for p in parts.values():
        for pad in p.pads:
            npth = pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
            sps = pcbnew.SHAPE_POLY_SET()
            pad.TransformShapeToPolygon(sps, pcbnew.F_Cu, 0, MM(0.005), pcbnew.ERROR_INSIDE)
            red = pin1 and pad.GetNumber() == '1' and (prefix(p.ref) in POLARIZED or p.ref == 'C10')
            fill = RED if red else ((200, 200, 200) if npth else (150, 150, 150))
            for pts, _ in poly_points(sps):
                if len(pts) > 2:
                    d.polygon([L.P(*q) for q in pts], fill=None if npth else fill, outline=(70, 70, 70))
            if pad.HasHole():
                try:
                    hs = pad.GetEffectiveHoleShape()
                    seg, hw = hs.GetSeg(), TOMM(hs.GetWidth())
                    a, b = vmm(seg.A), vmm(seg.B)
                except Exception:
                    ds = pad.GetDrillSize()
                    a = b = vmm(pad.GetPosition())
                    hw = TOMM(min(ds.x, ds.y))
                r = hw / 2 * V.s
                for q in (a, b):
                    cx, cy = L.P(*q)
                    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill='white', outline=(70, 70, 70) if npth else None)
                if a != b:
                    d.line([L.P(*a), L.P(*b)], fill='white', width=int(2 * r))
    # outlines on F.Fab; those of the parts on the bottom side (B.Fab) dashed, over the parts on the top
    for p in parts.values():
        for g in p.fab:
            if not p.bottom:
                draw_shape(d, L, g, (60, 60, 60), lw)
    for p in parts.values():
        for g in p.fab:
            if p.bottom:
                dashed(d, [L.P(*q) for q in shape_points(g)], BOTTOM_INK, lw)
    # board outline
    for g in edges:
        draw_shape(d, L, g, INK, max(3, lw + 1))
    # texts of the footprints (SIG and GND at the wire pads of the RCA jacks, for example)
    for p in parts.values():
        for g in p.fp.GraphicalItems():
            if g.Type() == pcbnew.PCB_TEXT_T and g.GetLayer() == pcbnew.F_SilkS and '${' not in g.GetText():
                f = font(max(16, TOMM(g.GetTextHeight()) * V.s * 1.15), True)
                d.text(L.P(*vmm(g.GetPosition())), g.GetText(), font=f, fill=(90, 90, 90), anchor='mm')
    img.paste(sub, (int(V.ox), int(V.oy)))
    ImageDraw.Draw(img).rectangle(V.rect(), outline=(170, 170, 170), width=2)


# ------------------------------------------------------------------ labels
def overlaps(a, b, m=0):
    return a[0] - m < b[2] and b[0] < a[2] + m and a[1] - m < b[3] and b[1] < a[3] + m


class Labeler:
    def __init__(self, img, V, parts, bounds, fr, fv=None):
        self.img, self.V, self.parts, self.bounds = img, V, parts, bounds
        self.fr, self.fv = fr, fv
        self.d = ImageDraw.Draw(img)
        self.obst = []            # (rect, owner)
        win = V.win
        for p in parts.values():
            for pad in p.pads:
                r = bbox_mm(pad)
                if overlaps(r, win):
                    self.obst.append((V.R(r), p.ref))
            b = p.body
            if (b[2] - b[0]) * (b[3] - b[1]) < 40 and overlaps(b, win):
                self.obst.append((V.R(b), p.ref))
        self.placed = []          # (ref, rect, lines, leader)

    def text_size(self, txt, f):
        x0, y0, x1, y1 = self.d.textbbox((0, 0), txt, font=f)
        return x1 - x0, y1 - y0

    def lines(self, ref, show_value):
        out = [(ref + (' (bottom)' if self.parts[ref].bottom else ''), self.fr)]
        if show_value and self.fv:
            out.append((self.parts[ref].value, self.fv))
        return out

    def free(self, r, m=4):
        b = self.bounds
        if r[0] < b[0] or r[1] < b[1] or r[2] > b[2] or r[3] > b[3]:
            return False
        return not any(overlaps(r, o, m) for o, _ in self.obst)

    def block(self, r):
        self.obst.append((r, '#block'))

    def place(self, ref, show_value=True, inside=True, dirs=None):
        p = self.parts[ref]
        lines = self.lines(ref, show_value)
        pad = 7
        sizes = [self.text_size(t, f) for t, f in lines]
        w = max(s[0] for s in sizes) + 2 * pad
        h = sum(sum(f.getmetrics()) for _, f in lines) + 2 * (len(lines) - 1) + 2 * pad
        body = self.V.R(p.body)
        cx, cy = self.V.P(*p.center)
        if inside and not p.bottom and body[2] - body[0] > w + 10 and body[3] - body[1] > h + 10:
            r = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
            # a label may cover the body of its own part, not its pads
            if self.free_except_body(r, ref):
                self._commit(ref, r, lines, None)
                return
        dirs = dirs or [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)]
        for dist in list(range(4, 240, 8)) + list(range(240, 1400, 20)):
            for dx, dy in dirs:
                x0 = body[2] + dist if dx > 0 else (body[0] - dist - w if dx < 0 else cx - w / 2)
                y0 = body[3] + dist if dy > 0 else (body[1] - dist - h if dy < 0 else cy - h / 2)
                r = (x0, y0, x0 + w, y0 + h)
                if self.free(r):
                    self._commit(ref, r, lines, self.anchor(p, r, (cx, cy)))   # always a leader: no doubt which part
                    return
        raise RuntimeError(f'no room for the label of {ref}')

    def anchor(self, p, r, centre):
        """Where the leader ends: the centre of the part, or for a part on the bottom side the point of its outline
        nearest to the label."""
        if not p.bottom:
            return centre
        mx, my = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        pts = [self.V.P(*q) for g in p.fab for q in shape_points(g)]
        return min(pts, key=lambda q: math.hypot(q[0] - mx, q[1] - my)) if pts else centre

    def free_except_body(self, r, ref):
        b = self.bounds
        if r[0] < b[0] or r[1] < b[1] or r[2] > b[2] or r[3] > b[3]:
            return False
        body = self.V.R(self.parts[ref].body)
        for o, owner in self.obst:
            if owner == ref and o == body:
                continue
            if overlaps(r, o, 4):
                return False
        return True

    def _commit(self, ref, r, lines, leader):
        self.obst.append((r, '#label'))
        self.placed.append((ref, r, lines, leader))

    def draw(self):
        d = self.d
        for ref, r, lines, leader in self.placed:
            if leader:
                ax, ay = leader
                qx, qy = min(max(ax, r[0]), r[2]), min(max(ay, r[1]), r[3])
                d.line([(qx, qy), (ax, ay)], fill=BLUE, width=3)
                d.ellipse([ax - 6, ay - 6, ax + 6, ay + 6], fill=BLUE)
        for ref, r, lines, leader in self.placed:
            d.rectangle(r, fill='white', outline=BLUE, width=2)
            y = r[1] + 7
            for t, f in lines:
                tw, _ = self.text_size(t, f)
                d.text(((r[0] + r[2]) / 2 - tw / 2, y), t, font=f, fill=INK if f is self.fr else (60, 60, 60),
                       anchor='la')
                y += sum(f.getmetrics()) + 2


def crowd_order(parts, refs, radius=6.0):
    """The most crowded parts first; the parts on the bottom side last, their labels go where room is left."""
    def n(ref):
        c = parts[ref].center
        return sum(1 for q in parts.values() if q.ref != ref and math.hypot(q.center[0] - c[0], q.center[1] - c[1]) < radius)
    return sorted(refs, key=lambda r: (parts[r].bottom, -n(r)))


# ------------------------------------------------------------------ page frame
def page(size, title, subtitle, no, total):
    img = Image.new('RGB', size, 'white')
    d = ImageDraw.Draw(img)
    d.text((MARGIN, 70), 'S/PDIF switch 8x1 – assembly drawing', font=font(54, True), fill=INK)
    d.text((MARGIN, 145), f'{title}', font=font(36, True), fill=BLUE)
    if subtitle:
        d.text((MARGIN + d.textlength(title + '   ', font=font(36, True)), 147), subtitle, font=font(32), fill=GREY)
    info = f'Rev {REV}  ·  {D.DATE}  ·  page {no}/{total}'
    f = font(30)
    d.text((size[0] - MARGIN - d.textlength(info, font=f), 82), info, font=f, fill=GREY)
    d.line([(MARGIN, 205), (size[0] - MARGIN, 205)], fill=(160, 160, 160), width=3)
    return img


def notes(img, lines, y, size=30, x=MARGIN, width=None):
    d = ImageDraw.Draw(img)
    width = width or img.size[0] - 2 * MARGIN
    lh = int(size * 1.32)
    for ln in lines:
        fnt = font(size, ln.startswith('!'))
        ln = ln.lstrip('!')
        indent = d.textlength('• ', font=fnt) if ln.startswith('• ') else 0
        cur, xoff = '', 0
        for w in ln.split(' '):
            t = (cur + ' ' + w) if cur else w
            if cur and d.textlength(t, font=fnt) > width - xoff:
                d.text((x + xoff, y), cur, font=fnt, fill=INK)
                y += lh
                cur, xoff = w, indent
            else:
                cur = t
        d.text((x + xoff, y), cur, font=fnt, fill=INK)
        y += lh
    return y


def legend(img, x, y, size=28):
    d = ImageDraw.Draw(img)
    f = font(size)
    x0 = x
    items = [((150, 150, 150), 'Pad'), (RED, 'Pin 1 / cathode / plus'), ((212, 228, 250), 'Resistor'),
             ((250, 230, 200), 'Capacitor'), ((232, 218, 246), 'Diode'), ((215, 240, 215), 'Transistor'),
             ((226, 226, 226), 'IC'), ((210, 245, 200), 'LED'), ((248, 246, 214), 'Relay')]
    items.append((None, 'Bottom side (dashed)'))
    for col, txt in items:
        wi = size + 12 + d.textlength(txt, font=f) + 46
        if x + wi > img.size[0] - MARGIN:
            x, y = x0, y + size + 16
        if col is None:
            x1, y1 = x + size, y + 4 + size - 6
            dashed(d, [(x, y + 4), (x1, y + 4), (x1, y1), (x, y1), (x, y + 4)], BOTTOM_INK, 3, dash=8, gap=6)
        else:
            d.rectangle([x, y + 4, x + size, y + 4 + size - 6], fill=col, outline=(70, 70, 70))
        d.text((x + size + 12, y), txt, font=f, fill=INK)
        x += wi
    return y + size + 14


# ------------------------------------------------------------------ pages
REV = D.REVISION


def page_overview(board, parts, total):
    img = page(A4L, 'Overview', 'Top view · top = back panel (jacks), bottom = front (LEDs, buttons)', 1, total)
    win = (-1.0, -11.0, 181.0, 67.0)
    s = 17.0
    V = View(win, s, (A4L[0] - (win[2] - win[0]) * s) / 2, 300)
    draw_board(img, board, parts, V)
    d = ImageDraw.Draw(img)
    bounds = (MARGIN, 215, A4L[0] - MARGIN, V.rect()[3] + 130)
    lab = Labeler(img, V, parts, bounds, font(34, True))
    # frames of the details A and B, their tag in the top left corner
    tags = []
    for tag, r in (('A', WIN_A), ('B', WIN_B)):
        pr = V.R(r)
        d.rectangle(pr, outline=CYAN, width=5)
        t = (pr[0] + 4, pr[1] + 4, pr[0] + 58, pr[1] + 58)
        lab.block(t)
        tags.append((tag, t))
    refs = [r for r in parts if prefix(r) in ('J', 'K', 'SW', 'LED', 'U', 'JP', 'BT') or r in ('C10', 'D20')]
    below = [(0, 1), (1, 0), (-1, 0), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)]
    for r in crowd_order(parts, refs):
        lab.place(r, show_value=False, dirs=below if prefix(r) in ('SW', 'LED') else None)
    lab.draw()
    for tag, t in tags:
        d.rectangle(t, fill=CYAN)
        d.text(((t[0] + t[2]) / 2, (t[1] + t[3]) / 2), tag, font=font(42, True), fill='white', anchor='mm')
    y = legend(img, MARGIN, bounds[3] + 40)
    notes(img, [
        '!Assembly notes',
        '• Frames A and B are enlarged on page 2 (supply and logic) and page 3 (channel 1).',
        '• All parts sit on the top side, except the coin cell holder BT1 (dashed): it sits on the bottom side, and '
        'its pins are soldered on the top side. Solder the SMD parts (0805, SOD-123, SOT-23, SOIC) first – by hand '
        'or by JLCPCB (hardware/fab, the files *-jlcpcb-bom.csv and *-jlcpcb-cpl.csv) –, then J10, the relays K1–K8, '
        'the buttons, the LEDs, BT1 and last the RCA jacks or the wires.',
        '• J1–J9: either the board jack RCJ-047 OR a 75 Ohm coax cable to a panel jack (mounted insulated) on the '
        'solder points SIG/GND – not both.',
        '• Controls: direct select buttons SW1–SW8 and/or NEXT (SW9); either or both can be fitted.',
        '• Red pads: pin 1 (IC, transistor, relay, BAT54C), cathode (diode, LED – square pad), plus (electrolytic '
        'C10, coin cell holder BT1). Fit the relays with their mark (pin 1) at the red pad.',
        '• JP1 (solder jumper) normally stays open, so that the logic stays isolated from the output. Closing it '
        'ties the logic GND to the ground of the output J9.',
        '• JP2 (solder jumper next to U2): its pads 1–2 are joined by a copper trace (KEEP: the coin cell keeps the '
        'input). Without the cell: cut that trace and bridge 2–3 with solder (IN1: the switch starts at input 1).',
    ], y + 20, size=31)
    return img


WIN_A = (-1.0, -1.0, 46.5, 65.5)
WIN_B = (42.5, -10.5, 60.5, 66.5)


def detail_page(board, parts, total, no, title, subtitle, win, refs, note_lines, fr=30, fv=26):
    img = page(A4P, title, '', no, total)
    d = ImageDraw.Draw(img)
    d.text((MARGIN, 225), subtitle, font=font(30), fill=GREY)
    top, bottom = 300, A4P[1] - MARGIN - 430
    avail_w, avail_h = A4P[0] - 2 * MARGIN, bottom - top
    s = min(avail_w / (win[2] - win[0]), avail_h / (win[3] - win[1]))
    V = View(win, s, (A4P[0] - (win[2] - win[0]) * s) / 2, top)
    draw_board(img, board, parts, V)
    bounds = (MARGIN // 2, 270, A4P[0] - MARGIN // 2, V.rect()[3] + 70)
    lab = Labeler(img, V, parts, bounds, font(fr, True), font(fv))
    for r in crowd_order(parts, refs):
        lab.place(r)
    lab.draw()
    y = legend(img, MARGIN, V.rect()[3] + 90, size=26)
    notes(img, note_lines, y + 10, size=29)
    return img


def bom_rows(parts):
    groups = collections.OrderedDict()
    for ref in sorted(parts, key=split_ref):
        p = parts[ref]
        if p.fp.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_BOM:
            continue
        c = COMP.get(ref, {})
        smd = bool(p.fp.GetAttributes() & pcbnew.FP_SMD)
        key = (c.get('value', ''), str(p.fp.GetFPID().GetLibItemName()), c.get('mpn', ''), c.get('lcsc', ''), smd)
        groups.setdefault(key, []).append(ref)
    rows = [(compress_refs(refs), len(refs)) + key for key, refs in groups.items()]
    rows.sort(key=lambda r: (not r[6], split_ref(r[0].split(',')[0].split('–')[0])))   # SMD first
    return rows


def page_bom(parts, total):
    img = page(A4L, 'Bill of materials', '', total, total)
    d = ImageDraw.Draw(img)
    rows = bom_rows(parts)
    cols = [('Item', 80), ('Qty', 110), ('References', 560), ('Value', 330), ('Part / maker no.', 900),
            ('Footprint (KiCad)', 760), ('LCSC', 190), ('Mounting', 140)]
    f, fb = font(28), font(28, True)
    x0, y = MARGIN, 250
    rh = 44

    def fit(t, w, fnt):
        if d.textlength(t, font=fnt) <= w - 14:
            return t
        while t and d.textlength(t + '…', font=fnt) > w - 14:
            t = t[:-1]
        return t + '…'

    x = x0
    d.rectangle([x0, y, x0 + sum(w for _, w in cols), y + rh], fill=(225, 232, 245))
    for name, w in cols:
        d.text((x + 8, y + 8), name, font=fb, fill=INK)
        x += w
    y += rh
    for i, (refs, n, val, fpn, mpn, lcsc, smd) in enumerate(rows):
        if i % 2:
            d.rectangle([x0, y, x0 + sum(w for _, w in cols), y + rh], fill=(246, 246, 246))
        cells = [str(i + 1), str(n), refs, val, mpn, fpn, lcsc, 'SMD' if smd else 'THT']
        x = x0
        for (name, w), t in zip(cols, cells):
            d.text((x + 8, y + 8), fit(t, w, f), font=f, fill=INK)
            x += w
        y += rh
    d.line([(x0, y), (x0 + sum(w for _, w in cols), y)], fill=(160, 160, 160), width=2)
    notes(img, [
        '!Sourcing',
        '• The LCSC numbers are for the assembly at JLCPCB (SMD only, top side): hardware/fab, the files '
        '*-jlcpcb-bom.csv and *-jlcpcb-cpl.csv. Check stock and the basic/extended status before ordering, and the '
        'rotations in JLC\'s placement preview.',
        '• Through-hole parts (relays HB2E-DC24V, RCA jacks, buttons, LEDs, barrel jack, coin cell holder with a '
        'CR2032): buy them and solder them in yourself.',
    ], y + 40, size=30)
    return img


def build(pcb_path, out_pdf):
    board, parts = load(pcb_path)
    total = 4
    p1 = page_overview(board, parts, total)
    refs_a = [r for r in ('J10', 'D20', 'C10', 'U10', 'C11', 'C12', 'U1', 'U2', 'U3', 'U4', 'C1', 'C2', 'C3', 'C4',
                          'R20', 'C20', 'R21', 'D21', 'R22', 'R23', 'C21', 'D22', 'SW9', 'JP1',
                          'BT1', 'R24', 'D23', 'R25', 'D24', 'R26', 'JP2')]
    refs_a += [f'RP{k}' for k in range(1, D.N_CH + 1)]
    p2 = detail_page(board, parts, total, 2, 'Detail A – supply and logic',
                     'Regulator, clock and reset, U1–U4, coin cell BT1, pull-ups RP1–RP8 of the buttons', WIN_A,
                     refs_a, [
                         '• RP1–RP8 belong to the buttons SW1–SW8 (RPk to SWk).',
                         '• BT1 (dashed): the holder sits on the bottom side, its pins are soldered on the top side. '
                         'The CR2032 goes in with its + side away from the board.',
                         '• JP2: KEEP (1–2, joined by copper) with the coin cell. Without it, cut 1–2 and bridge '
                         '2–3 (IN1): the switch starts at input 1.',
                         '• U1–U4: pin 1 (red) at the notch or dot of the IC. D20 (SS14): cathode band to the red pad.',
                         '• C10 (electrolytic 47 µF/35 V): plus to the red pad.',
                     ])
    refs_b = ['J1', 'K1', 'RT1', 'D1', 'Q1', 'RBE1', 'RB1', 'RL1', 'LED1', 'SW1', 'JP1']
    p3 = detail_page(board, parts, total, 3, 'Detail B – channel 1',
                     'Channels 2–8 are the same (15 mm pitch); their references carry the channel number.',
                     WIN_B, refs_b, [
                         '• Channel k: Jk, Kk, RTk, Dk, Qk, RBEk, RBk, RLk, LEDk, SWk (k = 1…8); RPk sits in the '
                         'logic section.',
                         '• Dk (1N4148W): cathode band to the red pad. LEDk: cathode = red (square) pad, mounted '
                         'lying, its lens towards the front.',
                         '• Jk: RCJ-047 on the large pads OR the cable on SIG/GND. RTk (75 Ω) terminates the input '
                         'while channel k is not selected.',
                     ], fr=32, fv=27)
    p4 = page_bom(parts, total)
    pages = [p1, p2, p3, p4]
    pages[0].save(out_pdf, 'PDF', resolution=DPI, save_all=True, append_images=pages[1:])
    return pages


if __name__ == '__main__':
    out = str(D.BOARD_DIR / f'{D.PROJECT}-assembly.pdf')
    pages = build(str(D.PCB_FILE), out)
    dbg = sys.argv[1] if len(sys.argv) > 1 else None
    if dbg:
        for i, p in enumerate(pages, 1):
            p.save(os.path.join(dbg, f'assy_p{i}.png'))
    print('written:', os.path.relpath(out, D.REPO))
