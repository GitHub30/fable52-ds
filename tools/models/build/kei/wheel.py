"""14-inch pressed steel wheel (silver) with 155/65R14 tyre.  Wheel coordinates: axle along +Y (outer face at +Y)."""
import numpy as np, math
import shapely, shapely.geometry as sg, shapely.ops as so, shapely.affinity as sa
from panels import Part, join
import prim

R_T = 0.277           # tyre outer radius (155/65R14)
W_T = 0.155
R_LIP = 0.192         # rim flange radius (14 inch)
# atlas regions (u0, v0, u1, v1)
REG_A = (0.0, 0.5, 0.5, 1.0)      # outer face, planar
REG_B = (0.5, 0.5, 1.0, 1.0)      # inner face, planar
REG_C = (0.0, 0.30, 1.0, 0.48)    # tread (4 repeats)
REG_D = (0.0, 0.11, 1.0, 0.28)    # barrel, cylindrical
REG_E = (0.0, 0.0, 1.0, 0.09)     # walls
SC_A = 0.5 * 0.97 / (2 * 0.282)
TREAD_Q = 2 * math.pi * R_T / 4   # tread length per UV repeat
TREAD_W = 0.140                   # developed tread width in REG_C
SIDEWALL = (0.196, 0.272)         # sidewall radii for the painted relief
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


def tyre(nseg=64):
    half = np.array([(0.1850, 0.0560), (0.1895, 0.0640), (0.1960, 0.0700), (0.2030, 0.0745), (0.2130, 0.0770), (0.2250, 0.0775),
                     (0.2370, 0.0765), (0.2490, 0.0735), (0.2590, 0.0685), (0.2665, 0.0620), (0.2715, 0.0540),
                     (0.2750, 0.0450), (0.2765, 0.0300), (0.2770, 0.0000)])
    full = np.vstack([half, (half * [1, -1])[::-1][1:]])
    nr = prof_normals(full)
    if nr[len(half) - 1, 0] < 0: nr = -nr
    i_sh = 9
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
    """outer face height of the pressed steel disc as a function of radius"""
    r = np.asarray(r, float)
    s = lambda a, b: np.clip((r - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((r - a) / (b - a), 0, 1))
    return 0.046 - 0.016 * s(0.068, 0.098) + 0.018 * s(0.112, 0.150) - 0.010 * s(0.152, 0.170)


def layer(poly, y_top_fun, depth, name, mat_top, mat_wall, h=0.035, hb=0.018, bevel=0.002, circles=(), cseg=0.012):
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
        for rc in circles:                       # concentric constraint rings so the triangles follow the pressed profile
            ci = sg.Point(0, 0).buffer(rc, max(4, int(2 * math.pi * rc / cseg / 4))).exterior.intersection(inner if not inner.is_empty else pg)
            for g in getattr(ci, 'geoms', [ci]):
                if g.geom_type == 'LineString' and g.length > 0.004:
                    cons.append(np.asarray(g.segmentize(cseg).coords))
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
        # analytic normals of the dish surface away from the chamfered edges (no faceting on the curved pressing)
        e = 1e-4; dy = (y_top_fun(rr + e) - y_top_fun(rr - e)) / (2 * e)
        ux = V[:, 0] / np.maximum(rr, 1e-9); uz = V[:, 1] / np.maximum(rr, 1e-9)
        Na = np.stack([-dy * ux, np.ones_like(dy), -dy * uz], -1); Na /= np.linalg.norm(Na, axis=1, keepdims=True)
        N = np.where(isb[:, None], N, Na)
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


def face_pattern():
    holes = []
    for k in range(16):
        a = math.radians(360 / 16 * k + 11.25)
        holes.append(sg.Point(0.123 * math.cos(a), 0.123 * math.sin(a)).buffer(0.0125, 10))
    ann = sg.Point(0, 0).buffer(0.1705, 72).difference(sg.Point(0, 0).buffer(0.034, 32))
    face = ann.difference(so.unary_union(holes))
    return face


def build():
    parts = []
    parts += tyre(64)
    parts += layer(face_pattern(), yf, 0.006, 'disc_face', 'silver', 'steel', h=0.03, hb=0.008, bevel=0.0015, cseg=0.014,
                   circles=(0.071, 0.080, 0.089, 0.097, 0.115, 0.1435, 0.151, 0.157, 0.164))
    # flange lip and rim well (outer), barrel (inner)
    lip = np.array([(0.1690, 0.0300), (0.1740, 0.0380), (0.1785, 0.0470), (0.1825, 0.0540), (0.1880, 0.0590), (0.1920, 0.0600),
                    (0.1935, 0.0570), (0.1905, 0.0540)])
    nl = prof_normals(lip)
    if nl[4, 1] < 0: nl = -nl
    parts.append(lathe_n(lip, nl, 0, 360, 64, 'rim_lip', 'silver', lambda tt, kk, P: uv_planar(P, REG_A)))
    barrel = np.array([(0.1690, 0.0300), (0.1700, 0.0150), (0.1690, -0.0300), (0.1730, -0.0500), (0.1800, -0.0580), (0.1900, -0.0620)])
    nb = prof_normals(barrel)
    if nb[2, 0] > 0: nb = -nb
    dB = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(barrel, axis=0), axis=1))]); dB /= dB[-1]
    parts.append(lathe_n(barrel, nb, 0, 360, 40, 'barrel', 'steel',
                         lambda tt, kk, P: np.stack([REG_D[0] + (REG_D[2] - REG_D[0]) * tt, REG_D[1] + (REG_D[3] - REG_D[1]) * dB[kk]], -1)))
    # dark back plate behind the vent holes (disc dish seen through the holes)
    back = np.array([(0.168, 0.026), (0.140, 0.030), (0.100, 0.022), (0.060, 0.030)])
    nbk = prof_normals(back)
    if nbk[1, 1] < 0: nbk = -nbk
    parts.append(lathe_n(back, nbk, 0, 360, 40, 'disc_back', 'alu_dark', lambda tt, kk, P: uv_planar(P, REG_B)))
    # brake disc (spins with the wheel)
    disc = np.array([(0.045, 0.012), (0.060, 0.012), (0.063, 0.008), (0.064, 0.000), (0.068, -0.004), (0.112, -0.004), (0.114, -0.006),
                     (0.114, -0.020), (0.112, -0.022), (0.068, -0.022), (0.060, -0.026)])
    nd = prof_normals(disc)
    if nd[5, 1] < 0: nd = -nd
    parts.append(lathe_n(disc, nd, 0, 360, 36, 'disc', 'disc', lambda tt, kk, P: uv_planar(P * [0.55, 1, 0.55], REG_B)))
    # four lug nuts (PCD 100) and a small centre cap
    yh = float(yf(np.array([0.05]))[0])
    for k in range(4):
        a = math.radians(45 + 90 * k); c = np.array([0.050 * math.cos(a), 0, 0.050 * math.sin(a)])
        hexp = sg.Polygon([(0.0095 * math.cos(math.radians(60 * j)), 0.0095 * math.sin(math.radians(60 * j))) for j in range(6)])
        nut = prim.extrude_poly(hexp, 0.0, 0.013, 'lug', 'chrome', 'Wheel', frame=(c + [0, yh - 0.001, 0], (1, 0, 0), (0, 0, 1), (0, 1, 0)), cap0=False)
        nut.uv = uv_planar(nut.P, REG_A); parts.append(nut)
        tip = prim.lathe(np.array([(0.0, 0.007), (0.005, 0.006), (0.0075, 0.0)]), 12, 'y', name='lug', mat='chrome', group='Wheel')
        tip.P += c + [0, yh + 0.012, 0]; tip.uv = uv_planar(tip.P, REG_A); parts.append(tip)
    cap = np.array([(0.0, yh + 0.018), (0.012, yh + 0.0175), (0.022, yh + 0.015), (0.030, yh + 0.010), (0.0335, yh + 0.004), (0.0345, yh - 0.004)])
    nc = prof_normals(cap)
    if nc[1, 1] < 0: nc = -nc
    parts.append(lathe_n(cap, nc, 0, 360, 32, 'cap', 'silver', lambda tt, kk, P: uv_planar(P, REG_A)))
    return parts


if __name__ == '__main__':
    ps = build()
    print('wheel tris', sum(len(p.F) for p in ps), {p.name: len(p.F) for p in ps})
