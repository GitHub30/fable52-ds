"""Turn chart faces into meshes: painted panels with bevelled edges and flanges, offset sheets, mirroring."""
import numpy as np
import shapely, shapely.geometry as sg, shapely.ops as so
import core

GAP = 0.0018      # half panel gap
BEVEL = 0.003
FL_DEPTH = 0.010


def polys_of(g, amin=2e-5):
    if g.is_empty: return []
    if g.geom_type == 'Polygon': return [g] if g.area > amin else []
    return [p for p in getattr(g, 'geoms', []) if p.geom_type == 'Polygon' and p.area > amin]


class Part:
    """A mesh piece in car coordinates."""
    def __init__(self, name, P, N, F, uv=None, mat='paint', group='Body', seam=None):
        self.name = name; self.P = np.asarray(P, float); self.N = np.asarray(N, float); self.F = np.asarray(F, int)
        self.uv = np.zeros((len(self.P), 2)) if uv is None else np.asarray(uv, float)
        self.mat = mat; self.group = group
        self.seam = np.zeros(len(self.P), bool) if seam is None else seam

    def mirrored(self, name=None, weld=True, uv_shift=(0.0, 0.0)):
        """Return this part plus its mirror image (y -> -y); seam vertices are shared when weld."""
        n = len(self.P)
        if weld:
            idx = np.where(self.seam, np.arange(n), -1)
            new = np.where(~self.seam)[0]
            idx[new] = n + np.arange(len(new))
            P2 = self.P[new] * [1, -1, 1]; N2 = self.N[new] * [1, -1, 1]; uv2 = self.uv[new] + uv_shift
            F2 = idx[self.F][:, ::-1]
            return Part(name or self.name, np.vstack([self.P, P2]), np.vstack([self.N, N2]), np.vstack([self.F, F2]),
                        np.vstack([self.uv, uv2]), self.mat, self.group, np.concatenate([self.seam, np.zeros(len(new), bool)]))
        P2 = self.P * [1, -1, 1]; N2 = self.N * [1, -1, 1]
        return Part(name or self.name, np.vstack([self.P, P2]), np.vstack([self.N, N2]), np.vstack([self.F, self.F[:, ::-1] + n]),
                    np.vstack([self.uv, self.uv + uv_shift]), self.mat, self.group)

    def mirror_only(self, name=None, uv_shift=(0.0, 0.0)):
        return Part(name or self.name, self.P * [1, -1, 1], self.N * [1, -1, 1], self.F[:, ::-1], self.uv + uv_shift, self.mat, self.group, self.seam.copy())


def join(parts, name=None, mat=None, group=None):
    P = []; N = []; F = []; uv = []; k = 0; seam = []
    for p in parts:
        P.append(p.P); N.append(p.N); F.append(p.F + k); uv.append(p.uv); seam.append(p.seam); k += len(p.P)
    return Part(name or parts[0].name, np.vstack(P), np.vstack(N), np.vstack(F), np.vstack(uv), mat or parts[0].mat, group or parts[0].group, np.concatenate(seam))


def chart_box(sk): return sg.box(0, 0, sk.A1, sk.V1)


def on_seam(sk, av, eps=1e-6):
    return (av[:, 0] <= eps) | (av[:, 0] >= sk.A1 - eps) | (av[:, 1] >= sk.V1 - eps)


def out3d(sk, av, o, P, N, eps=0.002):
    q = av + o * eps
    q[:, 0] = np.clip(q[:, 0], 0, sk.A1); q[:, 1] = np.clip(q[:, 1], 0, sk.V1)
    d = sk.P(sk.unchart(q)) - P
    d -= (d * N).sum(1, keepdims=True) * N
    ln = np.linalg.norm(d, axis=1, keepdims=True)
    return d / np.maximum(ln, 1e-12)


def ring_out(av_ring):
    """Chart-space unit normal to the right of travel for a closed ring."""
    t = np.roll(av_ring, -1, 0) - np.roll(av_ring, 1, 0)
    o = np.stack([t[:, 1], -t[:, 0]], -1)
    return o / np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-12)


def sheet(sk, poly, name, depth=0.0, h=0.045, hb=0.02, mat='black', group='Details', refine=2, uvfun=None, ang=9.0):
    """Plain mesh of a chart polygon, offset inward by depth (m, scalar or callable(P, av))."""
    poly = poly.intersection(chart_box(sk))
    parts = []
    for pg in polys_of(poly):
        m = core.mesh_region(sk, pg, h=h, hb=hb, refine=refine, ang=ang)
        if len(m['F']) == 0: continue
        d = depth(m['P'], m['av']) if callable(depth) else depth
        P = m['P'] - m['N'] * (np.asarray(d)[:, None] if np.ndim(d) else d)
        seam = on_seam(sk, m['av'])
        P[seam, 1] = 0.0
        N = m['N'].copy(); N[seam, 1] = 0; N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
        parts.append(Part(name, P, N, m['F'], m['av'].copy(), mat, group, seam))
    return join(parts, name) if parts else None


def panel(sk, face_ext, name, gap=GAP, bevel=BEVEL, depth=FL_DEPTH, h=0.045, hb=0.022, mat='paint', group='Body',
          flange=True, ang=9.0, raise_=0.0):
    """Painted panel: inset by the half gap, bevel ring, return flange.  Returns (panel Part, flange Part)."""
    box = chart_box(sk)
    p1 = face_ext.buffer(-gap, join_style=1)
    out = []; fl = []
    for pg_ext in polys_of(p1):
        pg = pg_ext.intersection(box)
        for pc in polys_of(pg):
            inner = pg_ext.buffer(-bevel, join_style=1)
            cons = []
            if not inner.is_empty:
                bl = inner.boundary.intersection(box.buffer(-1e-7))
                for g in (getattr(bl, 'geoms', [bl])):
                    if g.geom_type == 'LineString' and g.length > 0.01:
                        cons.append(np.asarray(g.simplify(0.0004).segmentize(hb).coords))
            m = mesh_region2(sk, pc, cons, h=h, hb=hb, ang=ang)
            if len(m['F']) == 0: continue
            P, N, av, F = m['P'], m['N'], m['av'], m['F']
            if raise_: P = P + N * raise_
            seam = on_seam(sk, av)
            Nn = N.copy()
            fP = []; fN = []; fF = []; fT = []; k = 0
            for ring in m['rings']:
                o = ring_out(av[ring])
                o3 = out3d(sk, av[ring].copy(), o, P[ring], N[ring])
                sm = seam[ring]
                tilt = np.where(sm[:, None], 0.0, 1.0)
                Nn[ring] = N[ring] + tilt * o3
                if not flange: continue
                n = len(ring)
                top = P[ring]; bot = P[ring] - N[ring] * depth + o3 * (0.45 * gap)
                fn = o3 * 0.9 + N[ring] * 0.1
                fP += [top, bot]; fN += [fn, fn]; fT += [np.zeros(n), np.ones(n)]
                i0 = np.arange(n); i1 = (i0 + 1) % n
                keep = ~(sm[i0] & sm[i1])
                a = k + i0[keep]; b = k + i1[keep]; c = k + n + i1[keep]; d = k + n + i0[keep]
                fF += [np.stack([a, d, b], -1), np.stack([b, d, c], -1)]
                k += 2 * n
            Nn /= np.maximum(np.linalg.norm(Nn, axis=1, keepdims=True), 1e-12)
            P[seam, 1] = 0; Nn[seam, 1] = 0
            Nn /= np.maximum(np.linalg.norm(Nn, axis=1, keepdims=True), 1e-12)
            out.append(Part(name, P, Nn, F, av.copy(), mat, group, seam))
            if flange and fP:
                fPa = np.vstack(fP); fNa = np.vstack(fN); fFa = np.vstack(fF)
                fNa /= np.maximum(np.linalg.norm(fNa, axis=1, keepdims=True), 1e-12)
                # orient flange triangles to their stored normals
                tn = np.cross(fPa[fFa[:, 1]] - fPa[fFa[:, 0]], fPa[fFa[:, 2]] - fPa[fFa[:, 0]])
                flip = (tn * fNa[fFa[:, 0]]).sum(1) < 0
                fFa[flip] = fFa[flip][:, ::-1]
                fuv = np.stack([np.full(len(fPa), -1.0), np.concatenate(fT)], -1)
                fl.append(Part(name + '_fl', fPa, fNa, fFa, fuv, mat, group, np.abs(fPa[:, 1]) < 1e-9))
    return (join(out, name) if out else None), (join(fl, name + '_fl') if fl else None)


def mesh_region2(sk, poly, cons, h=0.045, hb=0.02, refine=2, ang=9.0, hmin=0.012):
    """mesh_region with extra constrained polylines (bevel rings)."""
    import core as c
    poly = sg.polygon.orient(poly, 1.0)
    rings_xy = [c.ring_resample(np.asarray(poly.exterior.coords), hb)]
    rings_xy += [c.ring_resample(np.asarray(r.coords), hb) for r in poly.interiors]
    inner = poly.buffer(-max(0.5 * h, 0.012))
    g = c.hexgrid(poly.bounds, h)
    g = g[shapely.contains_xy(inner, g[:, 0], g[:, 1])] if (len(g) and not inner.is_empty) else np.zeros((0, 2))
    extra = np.zeros((0, 2))
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    for it in range(refine + 1):
        pts = list(rings_xy); edges = []; k = 0
        for r in rings_xy:
            n = len(r); edges += [(k + i, k + (i + 1) % n) for i in range(n)]; k += n
        nb = k
        for cl in cons:
            n = len(cl); pts.append(cl); edges += [(k + i, k + i + 1) for i in range(n - 1)]; k += n
        pts += [g, extra]
        pts = np.vstack(pts)
        vo, eo, fo, ov, oe, of = delaunay_2d_cdt([Vector((float(p[0]), float(p[1]))) for p in pts], edges, [], 0, 1e-7)
        V = np.array([(v.x, v.y) for v in vo]); F = np.array([f for f in fo if len(f) == 3], dtype=int)
        if len(F) == 0: return dict(F=np.zeros((0, 3), int))
        cen = V[F].mean(1)
        F = F[shapely.contains_xy(poly, cen[:, 0], cen[:, 1])]
        V[:, 0] = np.clip(V[:, 0], 0, sk.A1); V[:, 1] = np.clip(V[:, 1], 0, sk.V1)
        us = sk.unchart(V)
        if it == refine: break
        Nn = sk.N(us); Pp = sk.P(us)
        E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); E.sort(1); E = np.unique(E, axis=0)
        dev = np.degrees(np.arccos(np.clip((Nn[E[:, 0]] * Nn[E[:, 1]]).sum(1), -1, 1)))
        ln = np.linalg.norm(Pp[E[:, 0]] - Pp[E[:, 1]], axis=1)
        isb = np.zeros(len(V), bool)
        for ni, orig in enumerate(ov):
            if any(o < k for o in orig): isb[ni] = True
        sel = (dev > ang) & (ln > hmin) & ~(isb[E[:, 0]] & isb[E[:, 1]])
        if not sel.any(): continue
        mid = (V[E[sel, 0]] + V[E[sel, 1]]) / 2
        safe = poly.buffer(-0.006)
        if safe.is_empty: continue
        mid = mid[shapely.contains_xy(safe, mid[:, 0], mid[:, 1])]
        extra = np.vstack([extra, mid])
    used = np.unique(F)
    remap = -np.ones(len(V), int); remap[used] = np.arange(len(used))
    o2n = {}
    for ni, orig in enumerate(ov):
        for o in orig: o2n[o] = ni
    ring_idx = []; kk = 0
    for r in rings_xy:
        ri = np.array([remap[o2n[kk + i]] for i in range(len(r))]); kk += len(r)
        ring_idx.append(ri[ri >= 0])
    us = us[used]; F = remap[F]
    P = sk.P(us); N = sk.N(us)
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    flip = (fn * N[F[:, 0]]).sum(1) < 0
    F[flip] = F[flip][:, ::-1]
    return dict(us=us, av=V[used], P=P, N=N, F=F, rings=ring_idx)
