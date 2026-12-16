"""Helpers to build the board with KiCad's Python API (pcbnew), and a PNG preview."""
import math
import os
import pcbnew

import design as D

MM = pcbnew.FromMM
TOMM = pcbnew.ToMM
F, B = pcbnew.F_Cu, pcbnew.B_Cu


def V(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


class Kit:
    def __init__(self, prj_dir, prj_lib_nick, prj_lib_path):
        self.board = pcbnew.BOARD()
        self.prj_dir = prj_dir
        self.libs = {prj_lib_nick: prj_lib_path}
        self.nets = {}
        self.fps = {}
        self.tracks = []          # (layer, x1, y1, x2, y2, w, net)
        self.vias = []            # (x, y, d, drill, net)

    # ------------------------------------------------------------------ nets
    def net(self, name):
        if not name:
            return None
        if name not in self.nets:
            ni = pcbnew.NETINFO_ITEM(self.board, name)
            self.board.Add(ni)
            self.nets[name] = ni
        return self.nets[name]

    # ------------------------------------------------------------------ Footprints
    def load_fp(self, fpid):
        nick, name = fpid.split(':')
        path = self.libs.get(nick) or os.path.join(D.kicad_footprints(), nick + '.pretty')
        fp = pcbnew.FootprintLoad(path, name)
        if fp is None:
            raise RuntimeError('footprint not found: ' + fpid)
        fp.SetFPID(pcbnew.LIB_ID(nick, name))
        return fp

    def place(self, c, x, y, rot, sheet_file):
        fp = self.load_fp(c['footprint'])
        fp.SetReference(c['ref'])
        fp.SetValue(c['value'])
        fp.SetPosition(V(x, y))
        fp.SetOrientationDegrees(rot)
        fp.SetPath(pcbnew.KIID_PATH('/' + c['uuid']))
        fp.SetSheetname('Root')
        fp.SetSheetfile(sheet_file)
        for p in fp.Pads():
            n = c['pins'].get(p.GetNumber())
            if n:
                p.SetNet(self.net(n))
        if c['ref'].startswith('H'):
            fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        self.board.Add(fp)
        self.fps[c['ref']] = fp
        return fp

    def pad(self, ref, num):
        """Centre (mm) of the first pad with this number."""
        for p in self.fps[ref].Pads():
            if p.GetNumber() == str(num):
                q = p.GetPosition()
                return (TOMM(q.x), TOMM(q.y))
        raise KeyError((ref, num))

    def pads_of(self, ref, num):
        out = []
        for p in self.fps[ref].Pads():
            if p.GetNumber() == str(num):
                q = p.GetPosition()
                out.append((TOMM(q.x), TOMM(q.y)))
        return out

    # ------------------------------------------------------------------ copper
    def track(self, layer, pts, w, net):
        ni = self.net(net)
        for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
            if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
                continue
            t = pcbnew.PCB_TRACK(self.board)
            t.SetStart(V(x1, y1))
            t.SetEnd(V(x2, y2))
            t.SetWidth(MM(w))
            t.SetLayer(layer)
            t.SetNet(ni)
            self.board.Add(t)
            self.tracks.append((0 if layer == F else 1, x1, y1, x2, y2, w, net))

    def via(self, x, y, net, d=0.6, drill=0.3):
        v = pcbnew.PCB_VIA(self.board)
        v.SetPosition(V(x, y))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(F, B)
        v.SetWidth(MM(d))
        v.SetDrill(MM(drill))
        v.SetNet(self.net(net))
        self.board.Add(v)
        self.vias.append((x, y, d, drill, net))

    def zone(self, layer, pts, net, clearance=0.3, min_w=0.25, priority=0, full=True,
             thermal_gap=0.3, spoke=0.4, name=None):
        z = pcbnew.ZONE(self.board)
        z.SetLayer(layer)
        z.SetNet(self.net(net))
        ol = z.Outline()
        ol.NewOutline()
        for x, y in pts:
            ol.Append(MM(x), MM(y))
        z.SetLocalClearance(MM(clearance))
        z.SetMinThickness(MM(min_w))
        z.SetAssignedPriority(priority)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if full else pcbnew.ZONE_CONNECTION_THT_THERMAL)
        z.SetThermalReliefGap(MM(thermal_gap))
        z.SetThermalReliefSpokeWidth(MM(spoke))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        if name:
            z.SetZoneName(name)
        self.board.Add(z)
        return z

    def keepout_circle(self, x, y, r, n=24):
        z = pcbnew.ZONE(self.board)
        z.SetIsRuleArea(True)
        ls = pcbnew.LSET()
        ls.AddLayer(F)
        ls.AddLayer(B)
        z.SetLayerSet(ls)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        ol = z.Outline()
        ol.NewOutline()
        for i in range(n):
            a = 2 * math.pi * i / n
            ol.Append(MM(x + r * math.cos(a)), MM(y + r * math.sin(a)))
        self.board.Add(z)
        return z

    # ------------------------------------------------------------------ graphics
    def rect_edge(self, x0, y0, x1, y1):
        for (a, b) in [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]:
            s = pcbnew.PCB_SHAPE(self.board)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(V(*a))
            s.SetEnd(V(*b))
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(MM(0.1))
            self.board.Add(s)

    def text(self, txt, x, y, size=1.0, layer=pcbnew.F_SilkS, thick=0.15, rot=0, just=0, width=None, bold=False):
        """A text of the height size; width narrower than the height for condensed letters."""
        t = pcbnew.PCB_TEXT(self.board)
        t.SetText(txt)
        t.SetPosition(V(x, y))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(MM(width or size), MM(size)))
        t.SetBold(bold)                     # before the thickness: SetBold sets a stroke of its own
        t.SetTextThickness(MM(thick))
        t.SetTextAngleDegrees(rot)
        if just < 0:
            t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        elif just > 0:
            t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT)
        if layer == pcbnew.B_SilkS:
            t.SetMirrored(True)
        self.board.Add(t)
        return t

    def line(self, pts, layer=pcbnew.F_SilkS, w=0.15):
        for a, b in zip(pts[:-1], pts[1:]):
            s = pcbnew.PCB_SHAPE(self.board)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(V(*a))
            s.SetEnd(V(*b))
            s.SetLayer(layer)
            s.SetWidth(MM(w))
            self.board.Add(s)

    def circle(self, x, y, r, layer=pcbnew.F_SilkS, w=0.15, filled=False):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_CIRCLE)
        s.SetCenter(V(x, y))
        s.SetRadius(MM(r))
        s.SetLayer(layer)
        s.SetWidth(MM(w))
        s.SetFilled(filled)
        self.board.Add(s)

    def arc(self, x, y, r, a0, a1, layer=pcbnew.F_SilkS, w=0.15):
        """An arc around (x, y) from the angle a0 to a1 in degrees, anticlockwise as seen on the board
        (0 points to +x, 90 to -y)."""
        def p(a):
            return V(x + r * math.cos(math.radians(a)), y - r * math.sin(math.radians(a)))
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(p(a0), p((a0 + a1) / 2), p(a1))
        s.SetLayer(layer)
        s.SetWidth(MM(w))
        self.board.Add(s)

    # ------------------------------------------------------------------ filling, saving
    def fill(self):
        filler = pcbnew.ZONE_FILLER(self.board)
        filler.Fill(self.board.Zones())

    def save(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.board.SetFileName(path)
        pcbnew.SaveBoard(path, self.board)


# ---------------------------------------------------------------------- preview
def poly_points(sps):
    """SHAPE_POLY_SET -> list of (outline, [holes]) in mm."""
    out = []
    for i in range(sps.OutlineCount()):
        ol = sps.COutline(i)
        pts = [(TOMM(ol.CPoint(j).x), TOMM(ol.CPoint(j).y)) for j in range(ol.PointCount())]
        holes = []
        for h in range(sps.HoleCount(i)):
            hl = sps.CHole(i, h)
            holes.append([(TOMM(hl.CPoint(j).x), TOMM(hl.CPoint(j).y)) for j in range(hl.PointCount())])
        out.append((pts, holes))
    return out


def render(board, path, scale=10.0, window=None, layers=('B', 'F'), zones=True, show_crt=True):
    from PIL import Image, ImageDraw
    bb = board.GetBoardEdgesBoundingBox()
    x0, y0 = TOMM(bb.GetLeft()) - 2, TOMM(bb.GetTop()) - 2
    x1, y1 = TOMM(bb.GetRight()) + 2, TOMM(bb.GetBottom()) + 2
    if window:
        x0, y0, x1, y1 = window
    W, H = int((x1 - x0) * scale), int((y1 - y0) * scale)
    img = Image.new('RGBA', (W, H), (18, 22, 18, 255))

    def P(x, y):
        return ((x - x0) * scale, (y - y0) * scale)

    col = {'F': (200, 52, 52), 'B': (60, 110, 230)}
    zcol = {'F': (120, 40, 40), 'B': (40, 60, 130)}
    for L in layers:
        lid = F if L == 'F' else B
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        if zones:
            for z in board.Zones():
                if z.GetIsRuleArea() or not z.IsOnLayer(lid):
                    continue
                for pts, holes in poly_points(z.GetFilledPolysList(lid)):
                    d.polygon([P(*p) for p in pts], fill=zcol[L] + (255,))
                    for h in holes:
                        d.polygon([P(*p) for p in h], fill=(0, 0, 0, 0))
        for t in board.GetTracks():
            if t.GetLayer() != lid or t.Type() == pcbnew.PCB_VIA_T:
                continue
            a, b2 = t.GetStart(), t.GetEnd()
            w = max(1, int(TOMM(t.GetWidth()) * scale))
            d.line([P(TOMM(a.x), TOMM(a.y)), P(TOMM(b2.x), TOMM(b2.y))], fill=col[L] + (255,), width=w)
            r = TOMM(t.GetWidth()) / 2 * scale
            for q in (a, b2):
                cx, cy = P(TOMM(q.x), TOMM(q.y))
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col[L] + (255,))
        alpha = 200 if L == 'B' else 210
        lay.putalpha(lay.getchannel('A').point(lambda v: min(v, alpha)))
        img = Image.alpha_composite(img, lay)
    d = ImageDraw.Draw(img)
    # Pads
    for fp in board.GetFootprints():
        for p in fp.Pads():
            sps = pcbnew.SHAPE_POLY_SET()
            p.TransformShapeToPolygon(sps, F if p.IsOnLayer(F) else B, 0, MM(0.01), pcbnew.ERROR_INSIDE)
            smd = not p.HasHole()
            c = (230, 170, 40) if smd else (210, 210, 80)
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                c = (90, 90, 90)
            for pts, holes in poly_points(sps):
                d.polygon([P(*q) for q in pts], fill=c)
            if p.HasHole():
                ds = p.GetDrillSize()
                q = p.GetPosition()
                rx, ry = TOMM(ds.x) / 2 * scale, TOMM(ds.y) / 2 * scale
                cx, cy = P(TOMM(q.x), TOMM(q.y))
                d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(20, 20, 20))
        if show_crt:
            for g in fp.GraphicalItems():
                if g.GetLayer() == pcbnew.F_CrtYd:
                    bb2 = g.GetBoundingBox()
                    if g.GetShape() == pcbnew.SHAPE_T_SEGMENT:
                        a, b2 = g.GetStart(), g.GetEnd()
                        d.line([P(TOMM(a.x), TOMM(a.y)), P(TOMM(b2.x), TOMM(b2.y))], fill=(200, 200, 200), width=1)
                    else:
                        d.rectangle([P(TOMM(bb2.GetLeft()), TOMM(bb2.GetTop())),
                                     P(TOMM(bb2.GetRight()), TOMM(bb2.GetBottom()))], outline=(200, 200, 200))
        ref = fp.GetReference()
        q = fp.GetPosition()
        d.text(P(TOMM(q.x) - 1, TOMM(q.y) - 0.6), ref, fill=(255, 255, 255))
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            q = t.GetPosition()
            r = TOMM(t.GetWidth(F)) / 2 * scale
            cx, cy = P(TOMM(q.x), TOMM(q.y))
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(150, 220, 150))
            r2 = TOMM(t.GetDrillValue()) / 2 * scale
            d.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], fill=(20, 20, 20))
    for g in board.GetDrawings():
        if g.GetLayer() == pcbnew.Edge_Cuts:
            a, b2 = g.GetStart(), g.GetEnd()
            d.line([P(TOMM(a.x), TOMM(a.y)), P(TOMM(b2.x), TOMM(b2.y))], fill=(240, 240, 0), width=2)
    img.convert('RGB').save(path)
