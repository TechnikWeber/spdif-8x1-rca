"""A small two-layer grid router (A*) for the logic section.

Occupancy grid per layer: 0 = free, > 0 = net ID (copper or the clearance zone of that net),
-1 = blocked (clearance zones of different nets overlap, or a keep-out).
A cell is open to net n if occ is in (0, n).
Copper "cores" (pads) are also kept in core[] and never overwritten.
"""
import heapq
import math
from array import array

TOP, BOT = 0, 1
DIRS = [(1, 0, 10), (-1, 0, 10), (0, 1, 10), (0, -1, 10),
        (1, 1, 14), (1, -1, 14), (-1, 1, 14), (-1, -1, 14)]


class Router:
    def __init__(self, x0, y0, x1, y1, res=0.1, clearance=0.25, width=0.3,
                 via_d=0.6, via_cost=300, turn_cost=4, layer_cost=(1, 2)):
        self.res = res
        self.x0, self.y0 = x0, y0
        self.nx = int(math.ceil((x1 - x0) / res)) + 1
        self.ny = int(math.ceil((y1 - y0) / res)) + 1
        self.N = self.nx * self.ny
        self.occ = [array('i', bytes(4 * self.N)) for _ in range(2)]
        self.core = [array('i', bytes(4 * self.N)) for _ in range(2)]
        self.plane = array('b', bytes(self.N))           # ground plane allowed here on the bottom?
        self.novia = array('b', bytes(self.N))           # no via may touch these cells (pads of solder jumpers)
        self.clr = clearance
        self.w = width
        self.halo = clearance + width / 2.0               # margin around every copper object
        self.via_d = via_d
        self.via_cost = via_cost
        self.turn_cost = turn_cost
        self.layer_cost = layer_cost
        # radius checked around a via, in cells: via rim + clearance - halo
        rv = via_d / 2.0 + clearance - self.halo + 0.02
        rc = max(0, int(math.ceil(rv / res)))
        self.via_off = [(dx, dy) for dx in range(-rc, rc + 1) for dy in range(-rc, rc + 1)
                        if (dx * dx + dy * dy) * res * res <= rv * rv + 1e-9]

    # ------------------------------------------------------------ coordinates
    def cell(self, x, y):
        return (int(round((x - self.x0) / self.res)), int(round((y - self.y0) / self.res)))

    def pos(self, ix, iy):
        return (self.x0 + ix * self.res, self.y0 + iy * self.res)

    def inside(self, ix, iy):
        return 0 <= ix < self.nx and 0 <= iy < self.ny

    # ------------------------------------------------------------ painting
    def _mark(self, L, idx, net):
        if net < 0:
            if self.core[L][idx] == 0:
                self.occ[L][idx] = -1
            return
        c = self.core[L][idx]
        if c and c != net:
            return
        o = self.occ[L][idx]
        if o == 0:
            self.occ[L][idx] = net
        elif o != net:
            self.occ[L][idx] = -1

    def _bbox_cells(self, xa, ya, xb, yb):
        i0 = max(0, int(math.floor((xa - self.x0) / self.res)))
        i1 = min(self.nx - 1, int(math.ceil((xb - self.x0) / self.res)))
        j0 = max(0, int(math.floor((ya - self.y0) / self.res)))
        j1 = min(self.ny - 1, int(math.ceil((yb - self.y0) / self.res)))
        return i0, i1, j0, j1

    def paint_seg(self, layers, x1, y1, x2, y2, r, net, core=False):
        """All cells within r of the segment."""
        i0, i1, j0, j1 = self._bbox_cells(min(x1, x2) - r, min(y1, y2) - r, max(x1, x2) + r, max(y1, y2) + r)
        dx, dy = x2 - x1, y2 - y1
        ll = dx * dx + dy * dy
        r2 = r * r
        for j in range(j0, j1 + 1):
            py = self.y0 + j * self.res
            base = j * self.nx
            for i in range(i0, i1 + 1):
                px = self.x0 + i * self.res
                if ll > 0:
                    t = ((px - x1) * dx + (py - y1) * dy) / ll
                    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
                    qx, qy = x1 + t * dx - px, y1 + t * dy - py
                else:
                    qx, qy = x1 - px, y1 - py
                if qx * qx + qy * qy <= r2:
                    for L in layers:
                        if core:
                            self.core[L][base + i] = net
                            self.occ[L][base + i] = net
                        else:
                            self._mark(L, base + i, net)

    def paint_poly(self, layers, pts, r, net, core=False):
        """Polygon (list of (x, y)), grown by r."""
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        i0, i1, j0, j1 = self._bbox_cells(min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r)
        n = len(pts)
        edges = [(pts[a], pts[(a + 1) % n]) for a in range(n)]
        r2 = r * r
        for j in range(j0, j1 + 1):
            py = self.y0 + j * self.res
            base = j * self.nx
            for i in range(i0, i1 + 1):
                px = self.x0 + i * self.res
                ins = False
                for (ax, ay), (bx, by) in edges:
                    if (ay > py) != (by > py):
                        xc = ax + (py - ay) * (bx - ax) / (by - ay)
                        if xc > px:
                            ins = not ins
                hit = ins
                if not hit and r > 0:
                    for (ax, ay), (bx, by) in edges:
                        ex, ey = bx - ax, by - ay
                        ll = ex * ex + ey * ey
                        t = 0.0 if ll == 0 else max(0.0, min(1.0, ((px - ax) * ex + (py - ay) * ey) / ll))
                        qx, qy = ax + t * ex - px, ay + t * ey - py
                        if qx * qx + qy * qy <= r2:
                            hit = True
                            break
                if hit:
                    for L in layers:
                        if core:
                            self.core[L][base + i] = net
                            self.occ[L][base + i] = net
                        else:
                            self._mark(L, base + i, net)

    def block_rect(self, layers, xa, ya, xb, yb):
        i0, i1, j0, j1 = self._bbox_cells(xa, ya, xb, yb)
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                for L in layers:
                    self._mark(L, j * self.nx + i, -1)

    def set_plane_rect(self, xa, ya, xb, yb, val=1):
        i0, i1, j0, j1 = self._bbox_cells(xa, ya, xb, yb)
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                self.plane[j * self.nx + i] = val

    # ------------------------------------------------------------ objects
    def add_track(self, layer, x1, y1, x2, y2, w, net):
        self.paint_seg([layer], x1, y1, x2, y2, w / 2.0 + self.halo, net)

    def add_via(self, x, y, net, d=None):
        d = d or self.via_d
        self.paint_seg([TOP, BOT], x, y, x, y, d / 2.0 + self.halo, net)

    def block_vias(self, xa, ya, xb, yb):
        """No via in the rectangle: on the pad of a solder jumper the solder would run into its hole."""
        i0, i1, j0, j1 = self._bbox_cells(xa, ya, xb, yb)
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                if self.inside(i, j):
                    self.novia[j * self.nx + i] = 1

    # ------------------------------------------------------------ search
    def _via_ok(self, ix, iy, net):
        nx = self.nx
        for dx, dy in self.via_off:
            i, j = ix + dx, iy + dy
            if not (0 <= i < nx and 0 <= j < self.ny):
                return False
            idx = j * nx + i
            if self.novia[idx]:
                return False
            for L in (TOP, BOT):
                o = self.occ[L][idx]
                if o != 0 and o != net:
                    return False
        return True

    def route(self, net, sources, targets, target_plane=False, layers=(TOP, BOT),
              bbox=None, max_expand=600000):
        """sources, targets: sets of (L, ix, iy). Returns the list of states, or None."""
        nx, N = self.nx, self.N
        occ = self.occ
        tset = set(L * N + iy * nx + ix for (L, ix, iy) in targets)
        if targets:
            txs = [t[1] for t in targets]
            tys = [t[2] for t in targets]
            tx0, tx1, ty0, ty1 = min(txs), max(txs), min(tys), max(tys)
        else:
            tx0 = tx1 = ty0 = ty1 = None
        if bbox:
            bx0, by0, bx1, by1 = bbox
        else:
            bx0, by0, bx1, by1 = 0, 0, self.nx - 1, self.ny - 1

        def h(ix, iy):
            if tx0 is None:
                return 0
            dx = tx0 - ix if ix < tx0 else (ix - tx1 if ix > tx1 else 0)
            dy = ty0 - iy if iy < ty0 else (iy - ty1 if iy > ty1 else 0)
            m, M = (dx, dy) if dx < dy else (dy, dx)
            return 14 * m + 10 * (M - m)

        gs = {}
        par = {}
        dirof = {}
        heap = []
        for (L, ix, iy) in sources:
            s = L * N + iy * nx + ix
            gs[s] = 0
            par[s] = -1
            dirof[s] = -1
            heapq.heappush(heap, (h(ix, iy), 0, s))
        closed = set()
        allow_via = len(layers) == 2
        exp = 0
        while heap:
            f, g, s = heapq.heappop(heap)
            if s in closed:
                continue
            closed.add(s)
            L = s // N
            idx = s - L * N
            iy, ix = divmod(idx, nx)
            if s in tset or (target_plane and L == BOT and self.plane[idx] and par.get(s, -1) != -1
                             and (par[s] // N) != L):
                path = [s]
                while par[path[-1]] != -1:
                    path.append(par[path[-1]])
                return path[::-1]
            exp += 1
            if exp > max_expand:
                return None
            d0 = dirof[s]
            occL = occ[L]
            lcm = self.layer_cost[L]
            for di, (dx, dy, c) in enumerate(DIRS):
                i2, j2 = ix + dx, iy + dy
                if i2 < bx0 or i2 > bx1 or j2 < by0 or j2 > by1:
                    continue
                idx2 = j2 * nx + i2
                o = occL[idx2]
                if o != 0 and o != net:
                    continue
                if dx and dy:   # do not cut corners
                    o1 = occL[iy * nx + i2]
                    o2 = occL[j2 * nx + ix]
                    if (o1 != 0 and o1 != net) or (o2 != 0 and o2 != net):
                        continue
                s2 = L * N + idx2
                if s2 in closed:
                    continue
                g2 = g + c * lcm + (self.turn_cost if (d0 != -1 and d0 != di and d0 < 8) else 0)
                if g2 < gs.get(s2, 1 << 60):
                    gs[s2] = g2
                    par[s2] = s
                    dirof[s2] = di
                    heapq.heappush(heap, (g2 + h(i2, j2), g2, s2))
            if allow_via:
                L2 = 1 - L
                s2 = L2 * N + idx
                o = occ[L2][idx]
                if s2 not in closed and (o == 0 or o == net) and self._via_ok(ix, iy, net):
                    g2 = g + self.via_cost
                    if g2 < gs.get(s2, 1 << 60):
                        gs[s2] = g2
                        par[s2] = s
                        dirof[s2] = 8
                        heapq.heappush(heap, (g2 + h(ix, iy), g2, s2))
        return None

    # ------------------------------------------------------------ path -> geometry
    def path_geometry(self, path):
        """Returns (segments [(L, x1, y1, x2, y2)], vias [(x, y)])."""
        N, nx = self.N, self.nx
        pts = []
        for s in path:
            L = s // N
            idx = s - L * N
            iy, ix = divmod(idx, nx)
            pts.append((L, ix, iy))
        segs, vias = [], []
        if not pts:
            return segs, vias
        start = pts[0]
        prev = pts[0]
        dirc = None
        for p in pts[1:]:
            if p[0] != prev[0]:
                if (prev[1], prev[2]) != (start[1], start[2]):
                    segs.append((start[0], start, prev))
                vias.append(self.pos(p[1], p[2]))
                start = p
                dirc = None
            else:
                d = (p[1] - prev[1], p[2] - prev[2])
                if dirc is not None and d != dirc:
                    segs.append((start[0], start, prev))
                    start = prev
                dirc = d
            prev = p
        if (prev[1], prev[2]) != (start[1], start[2]):
            segs.append((start[0], start, prev))
        out = []
        for L, a, b in segs:
            xa, ya = self.pos(a[1], a[2])
            xb, yb = self.pos(b[1], b[2])
            out.append((L, xa, ya, xb, yb))
        return out, vias
