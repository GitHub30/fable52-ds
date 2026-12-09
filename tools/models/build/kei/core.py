"""Chart, view lifts (ray casting on the analytic skin), region subdivision and meshing."""
import bpy
import numpy as np, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
import shapely, shapely.geometry as sg, shapely.ops as so
import surf

VIEWS = {            # name: (e1, e2, direction of travel of the ray)
    'S': (np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), np.array([0, -1.0, 0])),      # side  (x, z), from the left
    'T': (np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, -1.0])),      # top   (x, y)
    'F': (np.array([0, 1.0, 0]), np.array([0, 0, 1.0]), np.array([-1.0, 0, 0])),      # front (y, z)
    'R': (np.array([0, 1.0, 0]), np.array([0, 0, 1.0]), np.array([1.0, 0, 0])),       # rear  (y, z)
}


class Skin:
    def __init__(self, S=None, nu=1100, ns=460):
        self.S = S or surf.Surface()
        S = self.S
        # --- near-isometric chart (a(u), v(s))
        uu = np.linspace(0, 1, 801); ss = np.linspace(0, 1, 401)
        U, Sg = np.meshgrid(uu, ss, indexing='ij')
        G = S(U.ravel(), Sg.ravel()).reshape(801, 401, 3)
        du = np.linalg.norm(np.diff(G, axis=0), axis=2)            # (800, 401)
        ds = np.linalg.norm(np.diff(G, axis=1), axis=2)            # (801, 400)
        self.tu = uu; self.ta = np.concatenate([[0], np.cumsum(np.percentile(du, 75, axis=1))])
        mid = slice(250, 550)
        self.ts = ss; self.tv = np.concatenate([[0], np.cumsum(ds[mid].mean(0))])
        self.A1 = self.ta[-1]; self.V1 = self.tv[-1]
        # --- BVH of the skin, both halves
        self.nu, self.ns = nu, ns
        gu = np.linspace(0, 1, nu); gs = np.linspace(0, 1, ns)
        U, Sg = np.meshgrid(gu, gs, indexing='ij')
        P = S(U.ravel(), Sg.ravel())
        self.gu, self.gs = gu, gs
        idx = np.arange(nu * ns).reshape(nu, ns)
        quads = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4)
        Pm = P * np.array([1, -1, 1.0])
        verts = [tuple(p) for p in P] + [tuple(p) for p in Pm]
        polys = [tuple(int(i) for i in q) for q in quads] + [tuple(int(i) + nu * ns for i in q) for q in quads]
        self.nq = len(quads)
        self.bvh = BVHTree.FromPolygons(verts, polys, all_triangles=False, epsilon=0.0)

    # chart <-> param
    def a_of_u(self, u): return np.interp(u, self.tu, self.ta)
    def u_of_a(self, a): return np.interp(a, self.ta, self.tu)
    def v_of_s(self, s): return np.interp(s, self.ts, self.tv)
    def s_of_v(self, v): return np.interp(v, self.tv, self.ts)
    def chart(self, us): return np.stack([self.a_of_u(us[:, 0]), self.v_of_s(us[:, 1])], -1)
    def unchart(self, av): return np.stack([self.u_of_a(av[:, 0]), self.s_of_v(av[:, 1])], -1)

    def P(self, us): return self.S(us[:, 0], us[:, 1])
    def N(self, us): return self.S.normal(us[:, 0], us[:, 1])

    def lift(self, view, pts, iters=6):
        """pts (n,2) in view-plane coordinates -> (u,s) (n,2); NaN rows where the ray misses."""
        if isinstance(view, str): e1, e2, d = VIEWS[view]
        else: e1, e2, d = view
        pts = np.asarray(pts, float).reshape(-1, 2)
        out = np.full((len(pts), 2), np.nan)
        dv = Vector(d)
        for k, (a, b) in enumerate(pts):
            o = a * e1 + b * e2 - d * 10.0
            loc, nrm, fi, dist = self.bvh.ray_cast(Vector(o), dv)
            if loc is None: continue
            fi = fi % self.nq
            i, j = divmod(fi, self.ns - 1)
            out[k] = (self.gu[i] + self.gu[i + 1]) / 2, (self.gs[j] + self.gs[j + 1]) / 2
        ok = ~np.isnan(out[:, 0])
        us = out[ok]; tgt = np.abs(pts[ok]) if False else pts[ok].copy()
        E = np.stack([e1, e2], 0)
        sym = abs(e1[1]) + abs(e2[1]) > 0.5      # the view plane contains y: fold the target onto y >= 0
        if sym:
            ycol = 0 if abs(e1[1]) > 0.5 else 1
            tgt[:, ycol] = np.abs(tgt[:, ycol])
        h = 1e-4
        for it in range(iters):
            p = self.P(us) @ E.T
            pu = (self.P(us + [h, 0]) @ E.T - p) / h
            ps = (self.P(us + [0, h]) @ E.T - p) / h
            r = tgt - p
            det = pu[:, 0] * ps[:, 1] - pu[:, 1] * ps[:, 0]
            det = np.where(np.abs(det) < 1e-9, 1e-9, det)
            du = (r[:, 0] * ps[:, 1] - r[:, 1] * ps[:, 0]) / det
            dsv = (pu[:, 0] * r[:, 1] - pu[:, 1] * r[:, 0]) / det
            st = np.minimum(1.0, 0.02 / np.maximum(np.hypot(du, dsv), 1e-12))
            us = np.clip(us + np.stack([du * st, dsv * st], -1), 0, 1)
        out[ok] = us
        return out

    # ------------------------------------------------------------------ curves
    def curve(self, spec, closed=False, n=None, step=0.012, smooth=True):
        """spec: list of (view, a, b) key points (or ('C', a, v) chart coordinates).  Returns chart polyline."""
        pts = []
        for item in spec:
            vw, a, b = item[0], item[1], item[2]
            if vw == 'C': pts.append((a, b)); continue
            us = self.lift(vw, [(a, b)])
            if np.isnan(us[0, 0]): raise ValueError(f'lift miss {item}')
            pts.append(tuple(self.chart(us)[0]))
        pts = np.array(pts)
        if not smooth:
            return np.vstack([pts, pts[:1]]) if closed else pts
        return catmull(pts, closed, step)

    def view_poly(self, view, pts2d, step=0.01, closed=True):
        """Dense polyline in a view -> chart polyline (each sample lifted)."""
        p = np.asarray(pts2d, float)
        if closed: p = np.vstack([p, p[:1]])
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        t = np.linspace(0, d[-1], max(2, int(d[-1] / step) + 1))
        q = np.stack([np.interp(t, d, p[:, 0]), np.interp(t, d, p[:, 1])], -1)
        us = self.lift(view, q)
        us = us[~np.isnan(us[:, 0])]
        return self.chart(us)


def catmull(pts, closed=False, step=0.012, alpha=0.5):
    """Centripetal Catmull-Rom through pts (n,2), resampled at ~step."""
    pts = np.asarray(pts, float)
    n = len(pts)
    if n < 3: return pts
    if closed: P = np.vstack([pts[-1], pts, pts[0], pts[1]])
    else: P = np.vstack([2 * pts[0] - pts[1], pts, 2 * pts[-1] - pts[-2]])
    out = []
    nseg = n if closed else n - 1
    for i in range(nseg):
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        t0 = 0.0; t1 = t0 + max(np.linalg.norm(p1 - p0), 1e-9) ** alpha
        t2 = t1 + max(np.linalg.norm(p2 - p1), 1e-9) ** alpha; t3 = t2 + max(np.linalg.norm(p3 - p2), 1e-9) ** alpha
        m = max(2, int(np.linalg.norm(p2 - p1) / step) + 1)
        t = np.linspace(t1, t2, m, endpoint=False)[:, None]
        A1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
        A2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
        A3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
        B1 = (t2 - t) / (t2 - t0) * A1 + (t - t0) / (t2 - t0) * A2
        B2 = (t3 - t) / (t3 - t1) * A2 + (t - t1) / (t3 - t1) * A3
        out.append((t2 - t) / (t2 - t1) * B1 + (t - t1) / (t2 - t1) * B2)
    out = np.vstack(out + [pts[:1] if closed else pts[-1:]])
    return out


def arc(cx, cz, r, a0, a1, n=64):
    t = np.radians(np.linspace(a0, a1, n))
    return np.stack([cx + r * np.cos(t), cz + r * np.sin(t)], -1)


def rrect(cx, cz, w, h, r, n=8, skew=0.0):
    """Rounded rectangle polyline (closed, ccw)."""
    pts = []
    for (sx, sz, a0) in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        c = (cx + sx * (w / 2 - r), cz + sz * (h / 2 - r))
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((c[0] + r * math.cos(a) + skew * (c[1] + r * math.sin(a) - cz), c[1] + r * math.sin(a)))
    return np.array(pts)


# ---------------------------------------------------------------------- regions
def subdivide(outer, lines, snap=1e-6):
    """Planar subdivision of polygon `outer` by polylines -> list of shapely polygons."""
    geoms = [outer.exterior] + [sg.LineString(l) for l in lines if len(l) >= 2]
    u = so.unary_union(geoms)
    faces = list(so.polygonize(u))
    return [f for f in faces if f.representative_point().within(outer.buffer(1e-9))]


def face_at(faces, pt):
    p = sg.Point(pt)
    for i, f in enumerate(faces):
        if f.contains(p): return i
    raise ValueError(f'no face at {pt}')


# ---------------------------------------------------------------------- meshing
def hexgrid(bounds, h):
    x0, y0, x1, y1 = bounds
    ny = int((y1 - y0) / (h * 0.866)) + 2; nx = int((x1 - x0) / h) + 2
    pts = []
    for j in range(ny):
        off = 0.5 * h if j % 2 else 0.0
        for i in range(nx):
            pts.append((x0 + i * h + off, y0 + j * h * 0.866))
    return np.array(pts)


def ring_resample(ring, hb, sk=None):
    """Resample a closed chart ring: keep shape (simplify tol 0.4 mm) and limit segment length to hb."""
    ls = sg.LineString(ring).simplify(0.0004, preserve_topology=False)
    ls = ls.segmentize(hb)
    c = np.asarray(ls.coords)
    return c[:-1] if np.allclose(c[0], c[-1]) else c


def cdt(points, rings):
    """points (n,2); rings = list of index arrays (closed loops).  Returns triangles (m,3) into a new vertex list."""
    verts = [Vector((float(p[0]), float(p[1]))) for p in points]
    edges = []
    for r in rings:
        r = list(r)
        edges += [(r[i], r[(i + 1) % len(r)]) for i in range(len(r))]
    vo, eo, fo, ov, oe, of = delaunay_2d_cdt(verts, edges, [], 0, 1e-7)
    V = np.array([(v.x, v.y) for v in vo]); F = np.array([f for f in fo if len(f) == 3], dtype=int)
    return V, F, ov


def mesh_region(sk, poly, h=0.045, hb=0.02, refine=2, ang=9.0, hmin=0.012, keep_rings=False):
    """Triangulate a chart polygon (with holes).  Returns dict(us, P, N, F, rings=[index arrays])."""
    poly = sg.polygon.orient(poly, 1.0)
    rings_xy = [ring_resample(np.asarray(poly.exterior.coords), hb)]
    rings_xy += [ring_resample(np.asarray(r.coords), hb) for r in poly.interiors]
    inner = poly.buffer(-0.5 * h)
    g = hexgrid(poly.bounds, h)
    if len(g) and not inner.is_empty:
        g = g[shapely.contains_xy(inner, g[:, 0], g[:, 1])]
    else:
        g = np.zeros((0, 2))
    extra = np.zeros((0, 2))
    for it in range(refine + 1):
        pts = np.vstack(rings_xy + [g, extra])
        rings = []; k = 0
        for r in rings_xy:
            rings.append(np.arange(k, k + len(r))); k += len(r)
        V, F, ov = cdt(pts, rings)
        cen = V[F].mean(1)
        F = F[shapely.contains_xy(poly, cen[:, 0], cen[:, 1])]
        us = sk.unchart(V)
        if it == refine: break
        Nn = sk.N(us); Pp = sk.P(us)
        E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); E.sort(1); E = np.unique(E, axis=0)
        dev = np.degrees(np.arccos(np.clip((Nn[E[:, 0]] * Nn[E[:, 1]]).sum(1), -1, 1)))
        ln = np.linalg.norm(Pp[E[:, 0]] - Pp[E[:, 1]], axis=1)
        # only refine interior edges (not both on the boundary rings)
        nb = sum(len(r) for r in rings_xy)
        isb = np.zeros(len(V), bool)
        for orig_list_i, orig in enumerate(ov):
            if any(o < nb for o in orig): isb[orig_list_i] = True
        sel = (dev > ang) & (ln > hmin) & ~(isb[E[:, 0]] & isb[E[:, 1]])
        if not sel.any(): 
            continue
        mid = (V[E[sel, 0]] + V[E[sel, 1]]) / 2
        mid = mid[shapely.contains_xy(poly.buffer(-0.004), mid[:, 0], mid[:, 1])]
        extra = np.vstack([extra, mid])
    used = np.unique(F)
    remap = -np.ones(len(V), int); remap[used] = np.arange(len(used))
    # boundary rings in new indexing (via orig map)
    o2n = {}
    for ni, orig in enumerate(ov):
        for o in orig: o2n[o] = ni
    ring_idx = []
    k = 0
    for r in rings_xy:
        ri = [remap[o2n[k + i]] for i in range(len(r))]; k += len(r)
        ring_idx.append(np.array(ri))
    us = us[used]; F = remap[F]
    P = sk.P(us); N = sk.N(us)
    # orient triangles to agree with the surface normal
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    flip = (fn * N[F[:, 0]]).sum(1) < 0
    F[flip] = F[flip][:, ::-1]
    return dict(us=us, av=V[used], P=P, N=N, F=F, rings=ring_idx)


def _skin_pt(self, view, a, b):
    """Skin point and outward normal under a view position."""
    us = self.lift(view, [(a, b)])
    if np.isnan(us[0, 0]): raise ValueError(f'lift miss {view} {a} {b}')
    return self.P(us)[0], self.N(us)[0], us[0]


def _skin_region(self, view, pts2d, step=0.01):
    """Closed polygon drawn in a view -> shapely polygon in chart space."""
    c = self.view_poly(view, pts2d, step=step, closed=True)
    pg = sg.Polygon(c)
    if not pg.is_valid: pg = pg.buffer(0)
    return pg


def _skin_path(self, spec, step=0.01):
    """Mixed-view key points -> dense 3D path on the skin with normals: (P, N, av)."""
    pts = []
    for vw, a, b in spec:
        us = self.lift(vw, [(a, b)])
        if np.isnan(us[0, 0]): raise ValueError(f'lift miss {vw} {a} {b}')
        pts.append(self.chart(us)[0])
    av = catmull(np.array(pts), False, step) if len(pts) > 2 else np.linspace(pts[0], pts[1], max(2, int(np.linalg.norm(np.array(pts[1]) - np.array(pts[0])) / step) + 1))
    av[:, 0] = np.clip(av[:, 0], 0, self.A1); av[:, 1] = np.clip(av[:, 1], 0, self.V1)
    us = self.unchart(av)
    return self.P(us), self.N(us), av


Skin.pt = _skin_pt
Skin.region = _skin_region
Skin.path = _skin_path
