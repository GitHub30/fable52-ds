"""Meshing of regions of the implicit skin: shapely polygon in chart coordinates ->
constrained Delaunay triangulation with curvature-adaptive refinement -> 3D with analytic normals,
plus rounded return flanges along the region boundary (real panel gaps)."""
import numpy as np
import shapely
from shapely.geometry import Polygon, MultiPolygon, LineString
import bpy  # noqa: makes mathutils importable
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
import surf


class Part:
    """A piece of geometry with per-vertex normals and one source material."""

    def __init__(self, V, N, T, mat, node, name='', uv=None):
        self.V = np.asarray(V, float).reshape(-1, 3)
        self.N = np.asarray(N, float).reshape(-1, 3)
        self.T = np.asarray(T, np.int64).reshape(-1, 3)
        self.mat = mat; self.node = node; self.name = name
        self.uv = None if uv is None else np.asarray(uv, float).reshape(-1, 2)

    def mirrored(self, name=None):
        V = self.V.copy(); V[:, 1] *= -1
        N = self.N.copy(); N[:, 1] *= -1
        return Part(V, N, self.T[:, ::-1].copy(), self.mat, self.node, name or (self.name + '_L'),
                    None if self.uv is None else self.uv.copy())

    def copy(self, mat=None, node=None, name=None):
        return Part(self.V.copy(), self.N.copy(), self.T.copy(), mat or self.mat, node or self.node,
                    name or self.name, None if self.uv is None else self.uv.copy())


def merge_parts(parts, mat=None, node=None, name=''):
    Vs, Ns, Ts = [], [], []; off = 0
    for p in parts:
        Vs.append(p.V); Ns.append(p.N); Ts.append(p.T + off); off += len(p.V)
    return Part(np.concatenate(Vs), np.concatenate(Ns), np.concatenate(Ts), mat or parts[0].mat,
                node or parts[0].node, name or parts[0].name)


# ------------------------------------------------------------------ 2D helpers
def resample_ring(c, hmax):
    """closed ring (n,2) without repeated last point -> subdivided so that no segment exceeds hmax"""
    out = []
    n = len(c)
    for i in range(n):
        a = c[i]; b = c[(i + 1) % n]
        d = np.linalg.norm(b - a)
        k = max(1, int(np.ceil(d / hmax)))
        for j in range(k):
            out.append(a + (b - a) * j / k)
    return np.array(out)


def poly_rings(poly, hmax, simp=0.0003):
    poly = poly.simplify(simp)
    rings = []
    for r in [poly.exterior] + list(poly.interiors):
        c = np.asarray(r.coords)[:-1]
        rings.append(resample_ring(c, hmax))
    return poly, rings


def hex_points(poly, h, margin):
    inner = poly.buffer(-margin)
    if inner.is_empty:
        return np.zeros((0, 2))
    x0, y0, x1, y1 = inner.bounds
    ys = np.arange(y0, y1 + h, h * 0.866)
    pts = []
    for j, y in enumerate(ys):
        xs = np.arange(x0 + (0.5 * h if j % 2 else 0), x1 + h, h)
        pts.append(np.stack([xs, np.full_like(xs, y)], -1))
    pts = np.concatenate(pts)
    m = shapely.contains_xy(inner, pts[:, 0], pts[:, 1])
    return pts[m]


def cdt(pts, edges):
    r = delaunay_2d_cdt([Vector(p) for p in pts], [tuple(e) for e in edges], [], 0, 1e-7, True)
    V = np.array([tuple(v) for v in r[0]]); T = np.array([tuple(f) for f in r[2]], np.int64).reshape(-1, 3)
    return V, T


def unique_edges(T):
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    es = np.sort(e, axis=1)
    u, inv, cnt = np.unique(es, axis=0, return_inverse=True, return_counts=True)
    return u, cnt, e, inv


def boundary_loops(T):
    """ordered boundary loops (vertex index lists) oriented like the triangles"""
    u, cnt, e, inv = unique_edges(T)
    be = e[cnt[inv] == 1]
    nxt = {}
    for a, b in be:
        nxt.setdefault(int(a), []).append(int(b))
    loops = []
    used = set()
    for a0 in list(nxt.keys()):
        while nxt.get(a0):
            loop = [a0]; cur = nxt[a0].pop()
            while cur != a0 and len(loop) < 200000:
                loop.append(cur)
                if not nxt.get(cur):
                    break
                cur = nxt[cur].pop()
            if len(loop) >= 3:
                loops.append(loop)
    return loops


# ------------------------------------------------------------------ region mesher
def mesh_region(chart, poly, h=0.09, hb=0.06, ang=11.0, tol=0.0008, hmin=0.008, passes=5, extra_lines=()):
    """triangulate a shapely polygon given in chart coordinates on the skin.
    extra_lines: list of (n,2) polylines forced into the triangulation as constrained edges.
    returns uv (n,2), V (n,3), N (n,3), T (m,3)"""
    poly, rings = poly_rings(poly, hb)
    cosang = np.cos(np.radians(ang))
    # refine the boundary rings by chord error / normal change
    for _ in range(passes):
        changed = False
        for ri, ring in enumerate(rings):
            P = chart.to3d(ring); Nn = surf.normal(P)
            nxt = np.roll(np.arange(len(ring)), -1)
            mid2 = 0.5 * (ring + ring[nxt]); Pm = chart.to3d(mid2)
            dev = np.linalg.norm(Pm - 0.5 * (P + P[nxt]), axis=1)
            ln = np.linalg.norm(P[nxt] - P, axis=1)
            flag = ((dev > tol) | ((Nn * Nn[nxt]).sum(1) < cosang)) & (ln > hmin)
            if flag.any():
                changed = True
                out = []
                for i in range(len(ring)):
                    out.append(ring[i])
                    if flag[i]: out.append(mid2[i])
                rings[ri] = np.array(out)
        if not changed:
            break
    bpts = np.concatenate(rings)
    bedges = []; off = 0
    for ring in rings:
        n = len(ring)
        bedges += [(off + i, off + (i + 1) % n) for i in range(n)]
        off += n
    lpts = []
    for ln_ in extra_lines:
        ln_ = np.asarray(ln_, float)
        n = len(ln_)
        bedges += [(off + i, off + i + 1) for i in range(n - 1)]
        lpts.append(ln_); off += n
    ipts = hex_points(poly, h, max(0.35 * h, 0.012))
    pts = np.concatenate([bpts] + lpts + [ipts])
    bset_n = len(bpts) + sum(len(l) for l in lpts)
    for it in range(passes + 1):
        V2, T = cdt(pts, bedges)
        c = V2[T].mean(1)
        T = T[shapely.contains_xy(poly, c[:, 0], c[:, 1])]
        P = chart.to3d(V2); Nn = surf.normal(P)
        if it == passes:
            break
        u, cnt, e, inv = unique_edges(T)
        u = u[cnt == 2]
        a, b = u[:, 0], u[:, 1]
        ln = np.linalg.norm(P[a] - P[b], axis=1)
        mid2 = 0.5 * (V2[a] + V2[b]); Pm = chart.to3d(mid2)
        dev = np.linalg.norm(Pm - 0.5 * (P[a] + P[b]), axis=1)
        flag = ((dev > tol * 1.5) | ((Nn[a] * Nn[b]).sum(1) < cosang)) & (ln > hmin * 1.6)
        if not flag.any():
            break
        newp = mid2[flag]
        # keep new points off the boundary
        d = shapely.distance(poly.boundary, shapely.points(newp))
        newp = newp[d > 0.004]
        if len(newp) == 0:
            break
        pts = np.concatenate([V2, newp])
    # orient triangles outwards
    fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    flip = (fn * Nn[T[:, 0]]).sum(1) < 0
    T[flip] = T[flip][:, ::-1]
    # drop unused vertices
    used = np.unique(T)
    remap = -np.ones(len(V2), np.int64); remap[used] = np.arange(len(used))
    return V2[used], P[used], Nn[used], remap[T]


def flange(V, N, T, rings_spec, depth_fn=None, mitre_max=2.0):
    """extrude the boundary of a skin mesh.
    rings_spec: list of (du, dn, angle_deg, split) : offset along the outward in-surface direction, depth
    below the surface, shading angle (0 = surface normal, 90 = outward direction), split=True starts a
    new hard-edged ring at the same position as the previous ring.
    depth_fn(P) -> per-vertex multiplier for dn of rings marked with dn < 0 (uses |dn| * mult).
    returns extra V, N, T (indices continue after the given V)"""
    loops = boundary_loops(T)
    Vn, Nn, Tn = [], [], []
    base = len(V)
    for loop in loops:
        idx = np.array(loop)
        p = V[idx]; n = N[idx]
        nx = np.roll(p, -1, 0); pv = np.roll(p, 1, 0)
        t1 = nx - p; t0 = p - pv
        t1 /= np.maximum(np.linalg.norm(t1, axis=1, keepdims=True), 1e-12)
        t0 /= np.maximum(np.linalg.norm(t0, axis=1, keepdims=True), 1e-12)
        o1 = np.cross(t1, n); o0 = np.cross(t0, n)
        o = o0 + o1
        o -= (o * n).sum(1, keepdims=True) * n
        ol = np.linalg.norm(o, axis=1, keepdims=True)
        o = o / np.maximum(ol, 1e-12)
        o1n = o1 / np.maximum(np.linalg.norm(o1, axis=1, keepdims=True), 1e-12)
        c = np.clip((o * o1n).sum(1, keepdims=True), 1.0 / mitre_max, 1.0)
        mit = 1.0 / c
        mult = np.ones(len(idx)) if depth_fn is None else depth_fn(p)
        prev = idx.copy(); m = len(idx)
        for (du, dn, a, split) in rings_spec:
            dnn = np.abs(dn) * (mult if dn < 0 else 1.0)
            q = p + o * (du * mit) - n * np.reshape(dnn, (-1, 1))
            ca, sa = np.cos(np.radians(a)), np.sin(np.radians(a))
            qn = ca * n + sa * o
            cur = base + np.arange(m)
            Vn.append(q); Nn.append(qn); base += m
            if not split:
                j = np.arange(m); k = (j + 1) % m
                Tn.append(np.stack([prev[j], cur[j], prev[k]], -1))
                Tn.append(np.stack([prev[k], cur[j], cur[k]], -1))
            prev = cur
    if not Vn:
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3), np.int64)
    return np.concatenate(Vn), np.concatenate(Nn), np.concatenate(Tn)


GAP = 0.0045
PANEL_FLANGE = lambda gap=GAP, depth=0.010: [(0.0011, 0.0011, 45, False), (0.0017, depth, 90, False),
                                              (0.0017, depth, 0, True), (gap * 0.5 + 0.0004, depth, 0, False)]
OPEN_FLANGE = lambda depth=0.018: [(0.0011, 0.0011, 45, False), (0.0017, depth, 90, False)]


def skin_part(chart, poly, mat, node, name, flange_spec=None, depth_fn=None, **kw):
    uv, V, N, T = mesh_region(chart, poly, **kw)
    if flange_spec:
        V2, N2, T2 = flange(V, N, T, flange_spec, depth_fn)
        # the flange winding: make sure it faces outwards (same sense as wall normal)
        V = np.concatenate([V, V2]); N = np.concatenate([N, N2]); T = np.concatenate([T, T2])
    return Part(V, N, T, mat, node, name)


def offset_part(part, d, mat=None, node=None, name=None):
    """copy of a skin part pushed d metres inwards along its normals"""
    q = part.copy(mat, node, name)
    q.V = q.V - q.N * d
    return q


# ------------------------------------------------------------------ outline helpers
def smooth_poly(pts, closed=False, n=12):
    """Catmull-Rom through 2D points; a point given as (x, y, 'c') is a sharp corner."""
    P = [np.array(p[:2], float) for p in pts]
    corner = [len(p) > 2 for p in pts]
    m = len(P); out = []
    rng = range(m) if closed else range(m - 1)
    for i in rng:
        p1 = P[i]; p2 = P[(i + 1) % m]
        p0 = P[(i - 1) % m] if (closed or i > 0) else p1
        p3 = P[(i + 2) % m] if (closed or i + 2 < m) else p2
        if corner[i]: p0 = p1
        if corner[(i + 1) % m]: p3 = p2
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        m1 = 0.5 * (p2 - p0) if not corner[i] else (p2 - p1)
        m2 = 0.5 * (p3 - p1) if not corner[(i + 1) % m] else (p2 - p1)
        h00 = 2 * t ** 3 - 3 * t ** 2 + 1; h10 = t ** 3 - 2 * t ** 2 + t; h01 = -2 * t ** 3 + 3 * t ** 2; h11 = t ** 3 - t ** 2
        out.append(h00 * p1 + h10 * m1 + h01 * p2 + h11 * m2)
    out = np.concatenate(out)
    if not closed:
        out = np.concatenate([out, P[-1][None]])
    return out


def dense(pts, h=0.01):
    """subdivide a polyline so that no segment exceeds h"""
    pts = np.asarray(pts, float); out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        k = max(1, int(np.ceil(np.linalg.norm(b - a) / h)))
        for j in range(1, k + 1):
            out.append(a + (b - a) * j / k)
    return np.array(out)


def via(chart_from, pts2, chart_to, h=0.01):
    """polyline given in one chart, expressed in another chart (through the 3D skin)"""
    return chart_to.to2d(chart_from.to3d(dense(pts2, h)))


def round_corners(poly, r_convex=0.0, r_concave=0.0):
    if r_convex > 0:
        poly = poly.buffer(-r_convex, join_style='round').buffer(r_convex, join_style='round', quad_segs=6)
    if r_concave > 0:
        poly = poly.buffer(r_concave, join_style='round', quad_segs=6).buffer(-r_concave, join_style='round')
    return poly


def biggest(g):
    if getattr(g, 'geom_type', '') in ('MultiPolygon', 'GeometryCollection'):
        gs = []
        for x in g.geoms:
            if x.geom_type == 'Polygon': gs.append(x)
            elif x.geom_type in ('MultiPolygon', 'GeometryCollection'): gs.append(biggest(x))
        gs = [x for x in gs if getattr(x, 'geom_type', '') == 'Polygon']
        if not gs:
            return Polygon()
        return max(gs, key=lambda x: x.area)
    return g
