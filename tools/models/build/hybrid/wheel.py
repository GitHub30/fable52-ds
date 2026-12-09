"""19-inch two-tone alloy wheel with 195/50R19 tyre.  Wheel coordinates: axle along +Y (outer face at +Y)."""
import numpy as np, math
import shapely, shapely.geometry as sg, shapely.ops as so, shapely.affinity as sa
from panels import Part, join
import prim

R_T = 0.339           # tyre outer radius
W_T = 0.195
R_LIP = 0.259         # rim outer flange radius
Y_LIP = 0.0825
# atlas regions (u0, v0, u1, v1)
REG_A = (0.0, 0.5, 0.5, 1.0)      # outer face, planar
REG_B = (0.5, 0.5, 1.0, 1.0)      # inner face, planar
REG_C = (0.0, 0.30, 1.0, 0.48)    # tread (4 repeats)
REG_D = (0.0, 0.11, 1.0, 0.28)    # barrel, cylindrical
REG_E = (0.0, 0.0, 1.0, 0.09)     # walls
SC_A = 0.5 * 0.97 / (2 * 0.345)


def uv_planar(P, reg, mirror=False):
    cu = (reg[0] + reg[2]) / 2; cv = (reg[1] + reg[3]) / 2
    x = -P[:, 0] if mirror else P[:, 0]
    return np.stack([cu + x * SC_A, cv + P[:, 2] * SC_A], -1)


def lathe_n(prof, nrm, a0, a1, nseg, name, mat, uvfun):
    """prof (n,2) = (r, y), nrm (n,2) outward normals in (r, y).  uvfun(theta_frac[0..1], k index, P) -> uv."""
    n = len(prof); m = nseg + 1
    th = np.radians(np.linspace(a0, a1, m))
    c = np.cos(th)[:, None]; s = np.sin(th)[:, None]
    P = np.stack([prof[:, 0][None] * c, np.broadcast_to(prof[:, 1][None], (m, n)), prof[:, 0][None] * s], -1).reshape(-1, 3)
    N = np.stack([nrm[:, 0][None] * c, np.broadcast_to(nrm[:, 1][None], (m, n)), nrm[:, 0][None] * s], -1).reshape(-1, 3)
    F = prim.grid_faces(m, n)
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    if ((fn * N[F[:, 0]]).sum(1) < 0).mean() > 0.5: F = F[:, ::-1]
    tt = np.repeat(np.linspace(0, 1, m), n); kk = np.tile(np.arange(n), m)
    uv = uvfun(tt, kk, P)
    return Part(name, P, N, F, uv, mat, 'Wheel')


def prof_normals(pr):
    t = np.gradient(pr, axis=0)
    n = np.stack([t[:, 1], -t[:, 0]], -1)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def tyre(nseg=72):
    # half profile outer side: bead -> sidewall -> shoulder -> tread centre ; (r, y)
    half = np.array([(0.2470, 0.0700), (0.2530, 0.0800), (0.2600, 0.0865), (0.2660, 0.0915), (0.2750, 0.0950), (0.2880, 0.0975),
                     (0.3020, 0.0965), (0.3150, 0.0925), (0.3250, 0.0860), (0.3315, 0.0790), (0.3355, 0.0710),
                     (0.3378, 0.0600), (0.3388, 0.0400), (0.3390, 0.0000)])
    full = np.vstack([half, (half * [1, -1])[::-1][1:]])
    nr = prof_normals(full)
    # outward check: at the tread centre normal must point +r
    if nr[len(half) - 1, 0] < 0: nr = -nr
    i_sh = 10                         # index where the tread strip starts (shoulder)
    parts = []
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(full, axis=0), axis=1))])
    tread_idx = np.arange(i_sh, len(full) - i_sh)
    dv = (d[tread_idx] - d[tread_idx[0]]) / (d[tread_idx[-1]] - d[tread_idx[0]])
    def uv_tread(tt, kk, P):
        return np.stack([REG_C[0] + (REG_C[2] - REG_C[0]) * tt, REG_C[1] + (REG_C[3] - REG_C[1]) * dv[kk]], -1)
    q = nseg // 4
    for s in range(4):
        parts.append(lathe_n(full[tread_idx], nr[tread_idx], 90 * s, 90 * (s + 1), q, 'tyre', 'tyre', uv_tread))
    parts.append(lathe_n(full[:i_sh + 1], nr[:i_sh + 1], 0, 360, nseg, 'tyre', 'tyre', lambda tt, kk, P: uv_planar(P, REG_A)))
    parts.append(lathe_n(full[len(full) - i_sh - 1:], nr[len(full) - i_sh - 1:], 0, 360, nseg, 'tyre', 'tyre', lambda tt, kk, P: uv_planar(P, REG_B, True)))
    return parts


def yf(r):
    """front face height of the spokes as a function of radius"""
    return 0.058 + 0.016 * np.clip((r - 0.06) / 0.18, 0, 1) ** 1.3


def blade(th0, th1, r0, r1, w0, w1, n=10):
    """Curved tapered blade polygon from (r0, th0) to (r1, th1) (deg)."""
    t = np.linspace(0, 1, n)
    r = r0 + (r1 - r0) * t; th = np.radians(th0 + (th1 - th0) * t ** 1.25)
    c = np.stack([r * np.cos(th), r * np.sin(th)], -1)
    tg = np.gradient(c, axis=0); tg /= np.linalg.norm(tg, axis=1, keepdims=True)
    nn = np.stack([-tg[:, 1], tg[:, 0]], -1)
    w = (w0 + (w1 - w0) * t ** 1.5)[:, None] / 2
    return sg.Polygon(np.vstack([c + nn * w, (c - nn * w)[::-1]]))


def layer(poly, y_top_fun, depth, name, mat_top, mat_wall, h=0.035, hb=0.018, bevel=0.002):
    """Extruded 2D pattern: top face following y_top_fun(r) with a small chamfer, walls going back by depth."""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    parts = []
    polys = [poly] if poly.geom_type == 'Polygon' else list(poly.geoms)
    for pg in polys:
        pg = sg.polygon.orient(pg.simplify(0.0004), 1.0)
        inner = pg.buffer(-bevel, join_style=2)
        rings = [np.asarray(pg.exterior.segmentize(hb).coords)[:-1]] + [np.asarray(r.segmentize(hb).coords)[:-1] for r in pg.interiors]
        cons = []
        for g in ([inner] if inner.geom_type == 'Polygon' else list(getattr(inner, 'geoms', []))):
            if g.is_empty: continue
            cons.append(np.asarray(g.exterior.segmentize(hb).coords))
            cons += [np.asarray(r.segmentize(hb).coords) for r in g.interiors]
        import core
        gp = core.hexgrid(pg.bounds, h); ins = pg.buffer(-0.6 * hb)
        gp = gp[shapely.contains_xy(ins, gp[:, 0], gp[:, 1])] if (len(gp) and not ins.is_empty) else np.zeros((0, 2))
        pts = list(rings); edges = []; k = 0
        for r in rings:
            n = len(r); edges += [(k + i, k + (i + 1) % n) for i in range(n)]; k += n
        nb = k
        for cl in cons:
            n = len(cl); pts.append(cl); edges += [(k + i, k + i + 1) for i in range(n - 1)]; k += n
        pts.append(gp); pts = np.vstack(pts)
        vo, eo, fo, ov, oe, of = delaunay_2d_cdt([Vector((float(p[0]), float(p[1]))) for p in pts], edges, [], 0, 1e-8)
        V = np.array([(v.x, v.y) for v in vo]); F = np.array([f for f in fo if len(f) == 3], int)
        cen = V[F].mean(1); F = F[shapely.contains_xy(pg, cen[:, 0], cen[:, 1])]
        isb = np.zeros(len(V), bool)
        for ni, orig in enumerate(ov):
            if any(o < nb for o in orig): isb[ni] = True
        rr = np.hypot(V[:, 0], V[:, 1])
        y = y_top_fun(rr) - np.where(isb, bevel * 0.8, 0.0)
        P = np.stack([V[:, 0], y, V[:, 1]], -1)
        ar = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])[:, 1]
        F[ar < 0] = F[ar < 0][:, ::-1]
        N = prim.smooth_normals(P, F)
        used = np.unique(F); remap = -np.ones(len(V), int); remap[used] = np.arange(len(used))
        parts.append(Part(name, P[used], N[used], remap[F], uv_planar(P[used], REG_A), mat_top, 'Wheel'))
        # walls
        o2n = {}
        for ni, orig in enumerate(ov):
            for o in orig: o2n[o] = ni
        k = 0
        for r in rings:
            n = len(r); idx = np.array([o2n[k + i] for i in range(n)]); k += n
            top = P[idx]; bot = top - [0, depth, 0]
            t = np.roll(r, -1, 0) - np.roll(r, 1, 0); o = np.stack([t[:, 1], -t[:, 0]], -1); o /= np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-12)
            Nw = np.stack([o[:, 0], np.zeros(n), o[:, 1]], -1)
            i0 = np.arange(n); i1 = (i0 + 1) % n
            Fw = np.vstack([np.stack([i0, n + i0, i1], -1), np.stack([i1, n + i0, n + i1], -1)])
            Pw = np.vstack([top, bot]); Nw2 = np.vstack([Nw, Nw])
            fn = np.cross(Pw[Fw[:, 1]] - Pw[Fw[:, 0]], Pw[Fw[:, 2]] - Pw[Fw[:, 0]])
            if ((fn * Nw2[Fw[:, 0]]).sum(1) < 0).mean() > 0.5: Fw = Fw[:, ::-1]
            ang = (np.arctan2(Pw[:, 2], Pw[:, 0]) / (2 * math.pi)) % 1.0
            uvw = np.stack([REG_E[0] + 0.02 + 0.96 * ang, REG_E[1] + 0.01 + 0.07 * np.concatenate([np.ones(n), np.zeros(n)])], -1)
            parts.append(Part(name + '_w', Pw, Nw2, Fw, uvw, mat_wall, 'Wheel'))
    return parts


def rim_pattern():
    blades = []; webs = []
    for k in range(5):
        th = 90 + 72 * k
        b1 = blade(th - 11, th - 21, 0.070, 0.236, 0.021, 0.034)
        b2 = blade(th + 11, th + 14, 0.070, 0.236, 0.021, 0.034)
        blades += [b1, b2]
        # dark web inside the V
        t = np.radians([th - 11, th + 11, th + 12, th - 16])
        rr = [0.075, 0.075, 0.175, 0.175]
        webs.append(sg.Polygon([(r * math.cos(a), r * math.sin(a)) for r, a in zip(rr, t)]))
    ring = sg.Point(0, 0).buffer(0.2405, 64).difference(sg.Point(0, 0).buffer(0.2275, 64))
    ann = sg.Point(0, 0).buffer(0.2400, 64).difference(sg.Point(0, 0).buffer(0.090, 48))
    bright = so.unary_union(blades).intersection(ann).union(ring)
    hub = sg.Point(0, 0).buffer(0.096, 48)
    dark = so.unary_union(webs + [hub]).intersection(sg.Point(0, 0).buffer(0.230, 64))
    return bright, dark


def build():
    parts = []
    parts += tyre(72)
    bright, dark = rim_pattern()
    parts += layer(bright, yf, 0.020, 'spoke', 'alu', 'alu_dark')
    parts += layer(dark, lambda r: yf(r) - 0.010, 0.012, 'web', 'alu_dark', 'alu_dark', bevel=0.0015)
    # rim: outer lip (bright), barrel (dark), inner lip
    lip = np.array([(0.2400, 0.0700), (0.2430, 0.0765), (0.2480, 0.0800), (0.2535, 0.0825), (0.2585, 0.0830), (0.2600, 0.0800), (0.2590, 0.0760)])
    nl = prof_normals(lip)
    if nl[3, 1] < 0: nl = -nl
    parts.append(lathe_n(lip, nl, 0, 360, 64, 'rim_lip', 'alu', lambda tt, kk, P: uv_planar(P, REG_A)))
    barrel = np.array([(0.2400, 0.0700), (0.2360, 0.0550), (0.2280, 0.0350), (0.2260, -0.0300), (0.2330, -0.0600), (0.2420, -0.0760), (0.2590, -0.0830)])
    nb = prof_normals(barrel)
    if nb[2, 0] > 0: nb = -nb            # faces the axle
    dB = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(barrel, axis=0), axis=1))]); dB /= dB[-1]
    parts.append(lathe_n(barrel, nb, 0, 360, 48, 'barrel', 'alu_dark',
                         lambda tt, kk, P: np.stack([REG_D[0] + (REG_D[2] - REG_D[0]) * tt, REG_D[1] + (REG_D[3] - REG_D[1]) * dB[kk]], -1)))
    # brake disc with hat (spins with the wheel)
    disc = np.array([(0.060, 0.050), (0.078, 0.050), (0.082, 0.046), (0.084, 0.030), (0.090, 0.026), (0.150, 0.026), (0.152, 0.024),
                     (0.152, 0.006), (0.150, 0.004), (0.090, 0.004), (0.070, -0.004)])
    nd = prof_normals(disc)
    if nd[5, 1] < 0: nd = -nd
    def uv_disc(tt, kk, P):
        uv = uv_planar(P, REG_B)
        return uv
    parts.append(lathe_n(disc[:8], nd[:8], 0, 360, 40, 'disc', 'disc', lambda tt, kk, P: uv_planar(P * [0.55, 1, 0.55] , REG_B)))
    parts.append(lathe_n(disc[7:], nd[7:], 0, 360, 40, 'disc', 'disc', lambda tt, kk, P: uv_planar(P * [0.55, 1, 0.55], REG_B, True)))
    # lug nuts and blank centre cap
    yh = float(yf(np.array([0.057]))[0]) - 0.012
    for k in range(5):
        a = math.radians(90 + 36 + 72 * k); c = np.array([0.057 * math.cos(a), 0, 0.057 * math.sin(a)])
        hexp = sg.Polygon([(0.0105 * math.cos(math.radians(60 * j)), 0.0105 * math.sin(math.radians(60 * j))) for j in range(6)])
        nut = prim.extrude_poly(hexp, 0.0, 0.016, 'lug', 'black_gloss', 'Wheel', frame=(c + [0, yh, 0], (1, 0, 0), (0, 0, 1), (0, 1, 0)), cap0=False)
        nut.uv = uv_planar(nut.P, REG_A); parts.append(nut)
    cap = np.array([(0.0, yh + 0.022), (0.012, yh + 0.0215), (0.024, yh + 0.020), (0.030, yh + 0.017), (0.033, yh + 0.010), (0.034, yh)])
    nc = prof_normals(cap)
    if nc[1, 1] < 0: nc = -nc
    parts.append(lathe_n(cap, nc, 0, 360, 28, 'cap', 'black_gloss', lambda tt, kk, P: uv_planar(P, REG_A)))
    return parts


if __name__ == '__main__':
    ps = build()
    print('wheel tris', sum(len(p.F) for p in ps), {p.name: len(p.F) for p in ps})
