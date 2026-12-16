"""Autorouting of the logic section (left) with the A* grid router of router.py."""
import math
import time
import pcbnew
from router import Router, TOP, BOT
from pcbkit import F, B, MM, TOMM, poly_points
import design as D

WIN = (0.0, 0.0, 44.6, D.BOARD_H)
RES = 0.1
CLR = 0.25          # clearance of the router (DRC rule 0.2, the rest a margin for the grid)
W = 0.3


def _pad_polys(p, layer):
    sps = pcbnew.SHAPE_POLY_SET()
    p.TransformShapeToPolygon(sps, layer, 0, MM(0.005), pcbnew.ERROR_INSIDE)
    return [pts for pts, _ in poly_points(sps)]


def _in_poly(px, py, pts):
    ins = False
    n = len(pts)
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % n]
        if (ay > py) != (by > py):
            if px < ax + (py - ay) * (bx - ax) / (by - ay):
                ins = not ins
    return ins


def _edge_dist(px, py, pts):
    best = 1e9
    n = len(pts)
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % n]
        ex, ey = bx - ax, by - ay
        ll = ex * ex + ey * ey
        t = 0.0 if ll == 0 else max(0.0, min(1.0, ((px - ax) * ex + (py - ay) * ey) / ll))
        qx, qy = ax + t * ex - px, ay + t * ey - py
        best = min(best, math.hypot(qx, qy))
    return best


class AutoRouter:
    def __init__(self, kit):
        self.kit = kit
        x0, y0, x1, y1 = WIN
        self.R = Router(x0, y0, x1, y1, res=RES, clearance=CLR, width=W, via_d=0.6, via_cost=250, turn_cost=3)
        self.ids = {}
        self.names = {}
        self.pads = {}      # (ref, num) -> list of (layers, polygon)
        self._paint_all()

    def nid(self, name):
        if name not in self.ids:
            self.ids[name] = len(self.ids) + 1
            self.names[self.ids[name]] = name
        return self.ids[name]

    def _inwin(self, xa, ya, xb, yb, m=1.5):
        x0, y0, x1, y1 = WIN
        return not (xb < x0 - m or xa > x1 + m or yb < y0 - m or ya > y1 + m)

    def _paint_all(self):
        R = self.R
        kit = self.kit
        halo = R.halo
        # board edge
        e = 0.3 + W / 2 + 0.02
        x0, y0, x1, y1 = WIN
        R.block_rect([TOP, BOT], x0 - 1, y0 - 1, x0 + e, y1 + 1)
        R.block_rect([TOP, BOT], x0 - 1, y0 - 1, x1 + 1, y0 + e)
        R.block_rect([TOP, BOT], x0 - 1, y1 - e, x1 + 1, y1 + 1)
        R.block_rect([TOP, BOT], x1 - 0.3, y0 - 1, x1 + 1, y1 + 1)
        # Pads
        for fp in kit.board.GetFootprints():
            for p in fp.Pads():
                q = p.GetPosition()
                px, py = TOMM(q.x), TOMM(q.y)
                if not self._inwin(px - 4, py - 4, px + 4, py + 4):
                    continue
                net = p.GetNetname()
                nid = self.nid(net) if net else -1
                layers = []
                if p.IsOnLayer(F):
                    layers.append(TOP)
                if p.IsOnLayer(B):
                    layers.append(BOT)
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    r = TOMM(p.GetDrillSize().x) / 2 + 0.3
                    R.paint_seg([TOP, BOT], px, py, px, py, r + halo, -1)
                    continue
                polys = _pad_polys(p, F if TOP in layers else B)
                for pts in polys:
                    R.paint_poly(layers, pts, halo, nid)
                    if fp.GetReference().startswith('JP'):        # no via within 0.4 mm of a solder jumper's pad
                        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
                        R.block_vias(min(xs) - 0.4, min(ys) - 0.4, max(xs) + 0.4, max(ys) + 0.4)
                if net:
                    self.pads.setdefault((fp.GetReference(), p.GetNumber()), []).append((layers, polys, nid))
        # tracks, vias
        for t in kit.board.GetTracks():
            nid = self.nid(t.GetNetname())
            if t.Type() == pcbnew.PCB_VIA_T:
                q = t.GetPosition()
                x, y = TOMM(q.x), TOMM(q.y)
                if self._inwin(x, y, x, y):
                    R.add_via(x, y, nid, d=TOMM(t.GetWidth(F)))
                continue
            a, b = t.GetStart(), t.GetEnd()
            xa, ya, xb, yb = TOMM(a.x), TOMM(a.y), TOMM(b.x), TOMM(b.y)
            if not self._inwin(min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb)):
                continue
            L = TOP if t.GetLayer() == F else BOT
            R.add_track(L, xa, ya, xb, yb, TOMM(t.GetWidth()), nid)
        # keep-out circles of the mounting holes
        for c in D.COMPONENTS:
            if c['ref'].startswith('H'):
                fp = kit.fps[c['ref']]
                q = fp.GetPosition()
                x, y = TOMM(q.x), TOMM(q.y)
                if self._inwin(x, y, x, y):
                    R.paint_seg([TOP, BOT], x, y, x, y, 3.6 + W / 2, -1)

    # ------------------------------------------------------------------ Terminals
    def term_cells(self, ref, num):
        R = self.R
        out = []
        for layers, polys, nid in self.pads[(ref, str(num))]:
            for pts in polys:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                i0, i1, j0, j1 = R._bbox_cells(min(xs), min(ys), max(xs), max(ys))
                for j in range(j0, j1 + 1):
                    for i in range(i0, i1 + 1):
                        x, y = R.pos(i, j)
                        if _in_poly(x, y, pts) and _edge_dist(x, y, pts) >= 0.04:
                            for L in layers:
                                o = R.occ[L][j * R.nx + i]
                                if o == nid:
                                    out.append((L, i, j))
        if not out:
            raise RuntimeError(f'no terminal cells for {ref}.{num}')
        return out

    # ------------------------------------------------------------------ routing
    def commit(self, path, net, w=W):
        segs, vias = self.R.path_geometry(path)
        nid = self.ids[net]
        for L, xa, ya, xb, yb in segs:
            self.kit.track(F if L == TOP else B, [(xa, ya), (xb, yb)], w, net)
            self.R.add_track(L, xa, ya, xb, yb, w, nid)
        for x, y in vias:
            self.kit.via(x, y, net)
            self.R.add_via(x, y, nid)
        return len(segs), len(vias)

    def route_net(self, net, terms, w=W):
        R = self.R
        nid = self.nid(net)
        tcells = [self.term_cells(r, n) for r, n in terms]
        tree = set(tcells[0])
        rem = list(range(1, len(tcells)))
        ok = True
        while rem:
            def dist(ti):
                cx = sum(c[1] for c in tcells[ti]) / len(tcells[ti])
                cy = sum(c[2] for c in tcells[ti]) / len(tcells[ti])
                return min(abs(c[1] - cx) + abs(c[2] - cy) for c in tree)
            ti = min(rem, key=dist)
            rem.remove(ti)
            t0 = time.time()
            path = R.route(nid, tree, set(tcells[ti]))
            if path is None:
                print(f'  !! {net}: no connection to {terms[ti]}')
                ok = False
                continue
            ns, nv = self.commit(path, net, w)
            N = R.N
            for s in path:
                L = s // N
                idx = s - L * N
                iy, ix = divmod(idx, R.nx)
                tree.add((L, ix, iy))
            tree |= set(tcells[ti])
            print(f'  {net}: -> {terms[ti]}  {ns} segments, {nv} vias, {time.time() - t0:.1f}s')
        return ok

    def gnd_via(self, ref, num, net='GND'):
        """A short stub from the SMD pad to a via into the ground plane on the bottom."""
        R = self.R
        nid = self.nid(net)
        src = set(c for c in self.term_cells(ref, num) if c[0] == TOP)
        # target in the plane: the bottom free within 0.7 mm
        path = R.route(nid, src, set(), target_plane=True, layers=(TOP, BOT), max_expand=60000)
        if path is None:
            print(f'  !! no GND via possible for {ref}.{num}')
            return False
        self.commit(path, net)
        return True

    def prepare_plane(self, net='GND', r=0.7):
        import numpy as np
        R = self.R
        nid = self.nid(net)
        occ = np.frombuffer(R.occ[BOT], dtype=np.int32).reshape(R.ny, R.nx)
        bad = ((occ != 0) & (occ != nid)).astype(np.int32)
        k = int(round(r / R.res))
        # square dilation by sums
        c = np.pad(bad, k).cumsum(0).cumsum(1)
        c = np.pad(c, ((1, 0), (1, 0)))
        n = 2 * k + 1
        s = c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]
        ok = (s == 0).astype(np.int8)
        R.plane = __import__('array').array('b', ok.tobytes())


def run(kit, order=None):
    t0 = time.time()
    ar = AutoRouter(kit)
    print(f'grid {ar.R.nx}x{ar.R.ny}, painted in {time.time() - t0:.1f}s')
    nets = [
        ('/RST', [('U4', 4), ('U4', 5)]),
        ('/BAT', [('BT1', 1), ('R24', 1)]),
        ('/BATR', [('R24', 2), ('D23', 2)]),
        ('/Q0', [('U2', 14), ('U3', 1)]),
        ('/Q1', [('U2', 13), ('U3', 2)]),
        ('/Q2', [('U2', 12), ('U3', 3)]),
        ('/A1n', [('U1', 7), ('U2', 4)]),
        ('/A2n', [('U1', 6), ('U2', 5)]),
        ('/A0n', [('U1', 9), ('U2', 3)]),
        ('/CLRn', [('JP2', 2), ('U2', 1)]),
        ('/CLKG', [('R25', 2), ('U2', 2), ('D24', 1)]),
        ('/CLK', [('U4', 2), ('R25', 1)]),
        ('/RSTn', [('U4', 6), ('D24', 3), ('R26', 1), ('U3', 6), ('JP2', 3)]),
        ('/VC', [('U4', 1), ('R20', 2), ('C20', 1), ('R21', 1), ('R22', 1)]),
        ('/VR', [('U4', 3), ('R23', 2), ('C21', 1), ('D22', 2)]),
        ('/DGS', [('R21', 2), ('D21', 2)]),
        ('/GSn', [('U1', 14), ('U2', 9), ('D21', 1)]),
        ('/NXT', [('R22', 2), ('SW9', 1)]),
        ('/VBK', [('D23', 3), ('U2', 16), ('C2', 1), ('JP2', 1), ('U3', 16), ('C3', 1)]),
        ('+5V', [('C12', 1), ('D23', 1), ('C4', 1), ('U4', 14), ('R20', 1), ('R23', 1), ('D22', 1), ('U2', 7),
                 ('U2', 10), ('C1', 1), ('U1', 16), ('RP5', 2)]),
    ]
    if order:
        nets = order
    fails = []
    for net, terms in nets:
        if not ar.route_net(net, terms):
            fails.append(net)
    ar.prepare_plane()
    gnd = [('U1', 5), ('U1', 8), ('U2', 6), ('U2', 8), ('U3', 4), ('U3', 5), ('U3', 8), ('U4', 7), ('U4', 9),
           ('U4', 11), ('U4', 13), ('C1', 2), ('C2', 2), ('C3', 2), ('C4', 2), ('C20', 2), ('C21', 2), ('C10', 2),
           ('C11', 2), ('C12', 2), ('U10', 2), ('JP1', 1), ('R26', 2)]
    for ref, num in gnd:
        if not ar.gnd_via(ref, num):
            fails.append(f'GND {ref}.{num}')
    print(f'autorouting done in {time.time() - t0:.1f}s, failures: {fails}')
    return fails
