"""Exterior details: wheel houses, underbody, calipers, mirrors, handles, wipers, antenna, plates, grilles, exhaust."""
import numpy as np, math
import shapely, shapely.geometry as sg, shapely.ops as so
import core, panels, prim, surf
from panels import Part, join, sheet, panel, polys_of
from body import S, T, F, R
from core import rrect

XF, XRA, RW = surf.X_FA, surf.X_RA, surf.R_WHEEL
R_TUB, R_HUMP, Y_TUB, Y_HUMP = 0.362, 0.385, 0.50, 0.49
WY = {XF: 0.650, XRA: 0.650}


def _n(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def flip(p):
    p.N = -p.N; p.F = p.F[:, ::-1].copy(); return p


def orient(p, d=None, toward=None, away=None):
    """Flip the whole part so that its face normals agree with direction d / point toward / away from a point."""
    fn = np.cross(p.P[p.F[:, 1]] - p.P[p.F[:, 0]], p.P[p.F[:, 2]] - p.P[p.F[:, 0]])
    c = p.P[p.F].mean(1)
    if d is not None: s = (fn @ np.asarray(d, float)).sum()
    elif toward is not None: s = (fn * (np.asarray(toward, float) - c)).sum()
    else: s = (fn * (c - np.asarray(away, float))).sum()
    if s < 0: flip(p)
    # make the stored normals agree with the winding
    vn = prim.smooth_normals(p.P, p.F)
    bad = (vn * p.N).sum(1) < 0
    p.N[bad] = -p.N[bad]
    return p


def skin_at(sk, view, a, b):
    """Skin point / normal under a view position; negative y is served by mirroring."""
    neg = (view == 'T' and b < 0) or (view in 'FR' and a < 0)
    P, N, us = sk.pt(view, a, b)
    if neg: P = P * [1, -1, 1]; N = N * [1, -1, 1]
    return P, N


def quad(c, eu, ev, w, h, name, mat, group='Details', nu=1, nv=1):
    """Flat rectangle centred at c, w along eu, h along ev, facing eu x ev, UV 0..1."""
    c = np.asarray(c, float); eu = _n(np.asarray(eu, float)); ev = _n(np.asarray(ev, float))
    us = np.linspace(-0.5, 0.5, nu + 1); vs = np.linspace(-0.5, 0.5, nv + 1)
    U, V = np.meshgrid(us, vs, indexing='ij')
    P = c + U.reshape(-1, 1) * w * eu + V.reshape(-1, 1) * h * ev
    Fc = prim.grid_faces(nu + 1, nv + 1)
    n = np.cross(eu, ev)
    fn = np.cross(P[Fc[:, 1]] - P[Fc[:, 0]], P[Fc[:, 2]] - P[Fc[:, 0]])
    if (fn @ n).sum() < 0: Fc = Fc[:, ::-1]
    uv = np.stack([U.ravel() + 0.5, V.ravel() + 0.5], -1)
    return Part(name, P, np.tile(n, (len(P), 1)), Fc, uv, mat, group)


def polyplate(pts2, frame, name, mat, group='Details'):
    """Flat polygon (n,2) in a frame (o, ea, eb): fan mesh facing ea x eb."""
    o, ea, eb = [np.asarray(v, float) for v in frame]
    pts2 = np.asarray(pts2, float)
    P = o + pts2[:, :1] * ea + pts2[:, 1:2] * eb
    c = P.mean(0)
    n = len(P)
    V = np.vstack([c[None], P]); Fc = np.array([[0, 1 + k, 1 + (k + 1) % n] for k in range(n)])
    nn = _n(np.cross(ea, eb))
    fn = np.cross(V[Fc[:, 1]] - V[Fc[:, 0]], V[Fc[:, 2]] - V[Fc[:, 0]])
    if (fn @ nn).sum() < 0: Fc = Fc[:, ::-1]
    mn = pts2.min(0); sz = np.maximum(pts2.max(0) - mn, 1e-9)
    uv = np.vstack([[(pts2.mean(0) - mn) / sz], (pts2 - mn) / sz])
    return Part(name, V, np.tile(nn, (len(V), 1)), Fc, uv, mat, group)


def wall(sk, poly, d0, d1, name, mat, group='Details', inward=True, hb=0.02):
    """Strip along the boundary of a chart polygon between depths d0 and d1; faces the polygon's inside if inward."""
    out = []
    for pg in polys_of(poly.intersection(panels.chart_box(sk))):
        pg = sg.polygon.orient(pg, 1.0)
        for k, ringc in enumerate([pg.exterior] + list(pg.interiors)):
            av = core.ring_resample(np.asarray(ringc.coords), hb)
            n = len(av)
            if n < 3: continue
            o = panels.ring_out(av)
            if k > 0: pass
            us = sk.unchart(av); P = sk.P(us); N = sk.N(us)
            o3 = panels.out3d(sk, av.copy(), o, P, N)
            seam = panels.on_seam(sk, av)
            top = P - N * d0; bot = P - N * d1
            nn = -o3 if inward else o3
            V = np.vstack([top, bot]); Nn = np.vstack([nn, nn])
            i0 = np.arange(n); i1 = (i0 + 1) % n
            keep = ~(seam[i0] & seam[i1])
            Fc = np.vstack([np.stack([i0, n + i0, i1], -1)[keep], np.stack([i1, n + i0, n + i1], -1)[keep]])
            fn = np.cross(V[Fc[:, 1]] - V[Fc[:, 0]], V[Fc[:, 2]] - V[Fc[:, 0]])
            fl = (fn * Nn[Fc[:, 0]]).sum(1) < 0
            Fc[fl] = Fc[fl][:, ::-1]
            V[np.concatenate([seam, seam]), 1] = np.maximum(V[np.concatenate([seam, seam]), 1], 0) * 0
            d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
            uv = np.vstack([np.stack([d, np.zeros(n)], -1), np.stack([d, np.full(n, abs(d1 - d0))], -1)])
            out.append(Part(name, V, Nn, Fc, uv, mat, group, np.concatenate([seam, seam])))
    return join(out, name) if out else None


def recess(sk, face, name, depth, mat_floor, mat_wall, h=0.04, hb=0.025, top=0.0, group='Details', refine=0):
    """Pocket below the skin: walls from depth `top` to `depth` and a floor."""
    out = []
    w = wall(sk, face, top, depth, name + '_wall', mat_wall, group, inward=True, hb=hb)
    if w is not None: out.append(w)
    s = sheet(sk, face.buffer(0.0005), name + '_floor', depth=depth, h=h, hb=hb, mat=mat_floor, group=group, refine=refine)
    if s is not None: out.append(s)
    return out


# ------------------------------------------------------------------------------------------ wheel houses
def _arch_y(sk, cx, th, r=0.352):
    ys = []
    for t in th:
        x = cx + r * math.cos(t); z = RW + r * math.sin(t)
        us = sk.lift('S', [(x, z)])
        ys.append(np.nan if np.isnan(us[0, 0]) else sk.P(us)[0, 1])
    ys = np.array(ys); ok = ~np.isnan(ys)
    return np.interp(np.arange(len(ys)), np.where(ok)[0], ys[ok])


def wheel_house(sk, cx, hump=False):
    """Left wheel-house tub (facing the wheel) and optionally the cabin-side hump."""
    th = np.radians(np.linspace(-9, 189, 40))
    ys = _arch_y(sk, cx, th)
    c, s = np.cos(th), np.sin(th)
    def ring(r, y): return np.stack([cx + r * c, np.broadcast_to(y, c.shape), RW + r * s], -1)
    secs = [ring(0.342, ys - 0.006), ring(R_TUB, ys - 0.012), ring(R_TUB, ys - 0.05), ring(R_TUB, Y_TUB + 0.03), ring(R_TUB - 0.03, Y_TUB), ring(0.03, Y_TUB)]
    Sx = np.stack(secs, 1)                                 # (ntheta, nprofile, 3)
    tub = prim.loft(Sx, 'wh_tub', 'underbody', 'Details', closed=False, caps=False, angle=50)
    orient(tub, toward=(cx, 0.72, RW))
    parts = [tub]
    if hump:
        th2 = np.radians(np.linspace(20, 160, 30)); c2, s2 = np.cos(th2), np.sin(th2)
        def ring2(r, y): return np.stack([cx + r * c2, np.broadcast_to(y, c2.shape), RW + r * s2], -1)
        secs = [ring2(R_HUMP, np.full_like(c2, 0.66)), ring2(R_HUMP, Y_HUMP + 0.04), ring2(R_HUMP - 0.04, Y_HUMP), ring2(0.03, Y_HUMP)]
        hp = prim.loft(np.stack(secs, 1), 'wh_hump', 'int_beige', 'Details', closed=False, caps=False, angle=50)
        orient(hp, away=(cx, 0.72, RW)); parts.append(hp)
    # hub carrier, drive shaft / lower arm, caliper
    wy = WY[cx]
    stub = prim.lathe(np.array([(0.045, Y_TUB), (0.045, wy - 0.045), (0.060, wy - 0.043), (0.060, wy - 0.032)]), 20, 'y', name='hub', mat='underbody', angle=40)
    stub.P += [cx, 0, RW]; orient(stub, away=(cx, 0.65, RW)); parts.append(stub)
    arm = prim.tube(np.array([(cx - 0.02, Y_TUB - 0.10, 0.215), (cx - 0.01, 0.52, 0.225), (cx, wy - 0.05, 0.25)]), 0.018, 8, 'arm', 'underbody')
    parts.append(arm)
    strut = prim.tube(np.array([(cx - 0.015, wy - 0.07, 0.33), (cx - 0.025, wy - 0.09, 0.48), (cx - 0.03, wy - 0.11, 0.60)]), 0.024, 10, 'strut', 'underbody')
    parts.append(strut)
    a0 = 15 if cx > 0 else 125
    an = np.radians(np.linspace(a0, a0 + 50, 9))
    rect = np.array([(0.080, -0.036), (0.124, -0.036), (0.128, -0.016), (0.124, 0.004), (0.080, 0.004), (0.074, -0.016)])
    secs = [np.stack([cx + rect[:, 0] * math.cos(a), wy + rect[:, 1], RW + rect[:, 0] * math.sin(a)], -1) for a in an]
    cal = prim.loft(secs, 'caliper', 'caliper', 'Details', closed=True, caps=True, angle=40)
    parts.append(cal)
    return parts


def underbody(sk):
    """Closed floor pan under the car (both sides) with wheel-house cut-outs."""
    u = np.linspace(0, 1, 500)
    P = sk.P(np.stack([u, np.zeros_like(u)], -1))
    edge = P[:, :2].copy(); edge[:, 1] = np.maximum(edge[:, 1], 0)
    poly = sg.Polygon(np.vstack([edge, (edge * [1, -1])[::-1]])).buffer(0)
    for cx in (XF, XRA):
        hc = math.sqrt(R_TUB ** 2 - (0.18 - RW) ** 2)
        for sgn in (1, -1):
            poly = poly.difference(sg.box(cx - hc, min(sgn * Y_TUB, sgn * 1.2), cx + hc, max(sgn * Y_TUB, sgn * 1.2)))
    poly = max(polys_of(poly), key=lambda g: g.area).simplify(0.002)
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    ring = np.asarray(poly.exterior.segmentize(0.12).coords)[:-1]
    g = core.hexgrid(poly.bounds, 0.22); ins = poly.buffer(-0.08)
    g = g[shapely.contains_xy(ins, g[:, 0], g[:, 1])]
    pts = np.vstack([ring, g]); n = len(ring)
    vo, eo, fo, ov, oe, of = delaunay_2d_cdt([Vector((float(p[0]), float(p[1]))) for p in pts], [(i, (i + 1) % n) for i in range(n)], [], 0, 1e-7)
    V = np.array([(v.x, v.y) for v in vo]); Fc = np.array([f for f in fo if len(f) == 3], int)
    cen = V[Fc].mean(1); Fc = Fc[shapely.contains_xy(poly, cen[:, 0], cen[:, 1])]
    o = np.argsort(P[:, 0]); z = np.interp(V[:, 0], P[o, 0], P[o, 2])
    V3 = np.column_stack([V, z + 0.001])
    p = Part('underbody', V3, np.tile([0, 0, -1.0], (len(V3), 1)), Fc, V.copy(), 'underbody', 'Details')
    orient(p, d=(0, 0, -1)); p.N = prim.smooth_normals(p.P, p.F)
    return p


# ------------------------------------------------------------------------------------------ helpers
def ribbon(sk, spec, width, name, mat, group='Details', depth=0.0, step=0.01, taper=None, raised=0.0):
    """Ribbon of given width following a path on the skin, offset inward by depth; slightly crowned if raised.
    The key points are densified in view space first: the chart is far from isometric on the nose and tail faces."""
    if all(v == spec[0][0] for v, _, _ in spec) and len(spec) >= 2:
        import core as _c
        pts = np.array([(a, b) for _, a, b in spec], float)
        L = np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()
        dense = _c.catmull(pts, False, 0.004) if len(pts) > 2 else np.linspace(pts[0], pts[1], max(2, int(L / 0.004) + 1))
        spec = [(spec[0][0], float(a), float(b)) for a, b in dense]
    P, N, av = sk.path(spec, step)
    t = _n(np.gradient(P, axis=0)); b = _n(np.cross(N, t))
    n = len(P)
    w = np.full(n, width) if taper is None else width * np.interp(np.linspace(0, 1, n), [0, 0.12, 0.88, 1], [taper, 1, 1, taper])
    c = P - N * depth
    rows = [c + b * (w / 2)[:, None], c + N * raised, c - b * (w / 2)[:, None]] if raised else [c + b * (w / 2)[:, None], c - b * (w / 2)[:, None]]
    m = len(rows)
    V = np.stack(rows, 1).reshape(-1, 3)
    Fc = prim.grid_faces(n, m)
    Nn = np.repeat(N, m, axis=0)
    fn = np.cross(V[Fc[:, 1]] - V[Fc[:, 0]], V[Fc[:, 2]] - V[Fc[:, 0]])
    if ((fn * Nn[Fc[:, 0]]).sum(1) < 0).mean() > 0.5: Fc = Fc[:, ::-1]
    if raised: Nn = prim.smooth_normals(V, Fc)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    uv = np.stack([np.repeat(d, m), np.tile(np.linspace(0, width, m), n)], -1)
    return Part(name, V, Nn, Fc, uv, mat, group)


def bar_on_skin(sk, view, pts, hw, hh, name, mat, group, lift=0.0, ends=0.6):
    """Solid rounded bar lying on the skin along view points (a,b); cross-section half sizes hw (across, in surface) x hh (normal)."""
    secs = []; n = len(pts)
    for k, (a, b) in enumerate(pts):
        P, N = skin_at(sk, view, a, b)
        Pn, _ = skin_at(sk, view, *pts[min(k + 1, n - 1)]); Pp, _ = skin_at(sk, view, *pts[max(k - 1, 0)])
        t = _n(Pn - Pp); e = _n(np.cross(N, t))
        f = 1.0 if 0 < k < n - 1 else ends
        secs.append(prim.ellipse_loop(P + N * (lift + hh * f * 0.6), e, N, hw * f, hh * f, 14, 3.0))
    return prim.loft(secs, name, mat, group, closed=True, caps=True, angle=55)


def disc(sk, view, a, b, r, name, mat, h=0.002, group='Details'):
    P, N = skin_at(sk, view, a, b)
    e1 = _n(np.cross(N, [0, 0, 1.0]) if abs(N[2]) < 0.9 else np.cross(N, [1.0, 0, 0])); e2 = np.cross(N, e1)
    rows = [prim.ellipse_loop(P - N * 0.002, e1, e2, r, r, 16), prim.ellipse_loop(P + N * h, e1, e2, r, r, 16),
            prim.ellipse_loop(P + N * (h + 0.0008), e1, e2, r * 0.8, r * 0.8, 16)]
    p = prim.loft(rows, name, mat, group, closed=True, caps=False, angle=50)
    top = prim.ellipse_loop(P + N * (h + 0.0008), e1, e2, r * 0.8, r * 0.8, 16)
    t2 = np.stack([(top - P) @ e1, (top - P) @ e2], -1)
    cap = polyplate(t2, (P + N * (h + 0.0008), e1, e2), name, mat, group); orient(cap, d=N)
    orient(p, away=P - N * 0.01)
    return join([p, cap], name)


# ------------------------------------------------------------------------------------------ pockets cut into body faces
HOLES = {}
HANDLES = {'fh': (0.105, 1.018, 0.19), 'sh': (-0.335, 1.018, 0.20)}


def cut_holes(sk, faces):
    """Compute the pockets once and cut them out of the faces they sit in (so panels and trims get real openings)."""
    HOLES.clear()
    HOLES['ug'] = ('f_grille', sk.region('F', rrect(0.226, 0.858, 0.262, 0.094, 0.012, 4)).intersection(faces['f_grille'].buffer(-0.004)))
    HOLES['lg'] = ('f_lower', sk.region('F', [(0.0, 0.306), (0.338, 0.306), (0.346, 0.309), (0.35, 0.318), (0.35, 0.444), (0.346, 0.453), (0.338, 0.456), (0.0, 0.456)]).intersection(faces['f_lower'].buffer(-0.004)))
    for k, (xc, zc, L) in HANDLES.items():
        HOLES[k] = ('front_door' if k == 'fh' else 'slide_door', sk.region('S', rrect(xc, zc - 0.004, L + 0.03, 0.058, 0.024, 6)))
    for k, (fn, pg) in HOLES.items():
        faces[fn] = faces[fn].difference(pg.buffer(0.0005))


# ------------------------------------------------------------------------------------------ door mirror
def mirror(sk):
    """Left door mirror: body-colour cap, black lower housing and foot, flat mirror glass (M_mirror), side repeater."""
    parts = []
    a = math.radians(12)
    en = np.array([-math.cos(a), -math.sin(a), 0.0])           # glass normal: rearward and slightly toward the car
    ew = np.array([-math.sin(a), math.cos(a), 0.0])            # outboard, in the glass plane
    eu = np.array([0, 0, 1.0])
    O = np.array([0.585, 0.785, 1.232])
    HW, HH = 0.092, 0.070
    def loop(d, hw, hh, n=32, pw=3.2, dz=0.0, dw=0.0):
        return prim.ellipse_loop(O - en * d + ew * dw + eu * dz, ew, eu, hw, hh, n, pw)
    prof = [(0.0, 1.0, 1.0, 0, 0), (0.010, 1.02, 1.03, 0, 0), (0.045, 0.985, 0.98, -0.003, 0), (0.080, 0.82, 0.78, -0.006, -0.008),
            (0.104, 0.56, 0.52, -0.009, -0.018), (0.117, 0.20, 0.18, -0.010, -0.026)]
    shell = [loop(d, HW * fw, HH * fh, dz=dz, dw=dw) for d, fw, fh, dz, dw in prof]
    # split the shell rings: upper part body colour, lower part black (as on the reference)
    sh = prim.loft(shell, 'mirror_shell', 'paint_x', 'Body', closed=True, caps=False, angle=60)
    orient(sh, away=O - en * 0.05)
    cz = sh.P[sh.F].mean(1)[:, 2]
    low = cz < O[2] - 0.012
    import copy
    lo = copy.deepcopy(sh); lo.F = sh.F[low]; lo.name = 'mirror_low'; lo.mat = 'black_gloss'; lo.group = 'Details'
    sh.F = sh.F[~low]
    parts += [sh, lo]
    tipr = prim.ellipse_loop(np.zeros(3), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), HW * 0.20, HH * 0.18, 32, 3.2)[:, :2]
    tip = polyplate(tipr, (O - en * 0.117 + eu * -0.010 + ew * -0.026, ew, eu), 'mirror_tip', 'black_gloss', 'Details')
    orient(tip, d=-en); parts.append(tip)
    rim = prim.loft([loop(0.0, HW, HH), loop(0.0, HW - 0.007, HH - 0.007), loop(0.009, HW - 0.009, HH - 0.009)], 'mirror_rim', 'black_plastic', 'Details', closed=True, caps=False, angle=50)
    orient(rim, d=en); parts.append(rim)
    gl = loop(0.008, HW - 0.0095, HH - 0.0095, n=32)
    g2 = np.stack([(gl - O) @ ew, (gl - O) @ eu], -1)
    glass = polyplate(g2, (O - en * 0.008, ew, eu), 'mirror_glass', 'mirror', 'Details')
    orient(glass, d=en); parts.append(glass)
    # foot: from the door skin below the front quarter window up into the inboard end of the head
    Pf, Nf, _ = sk.pt('S', 0.665, 1.118)
    ex = np.array([1.0, 0, 0])
    foot = [prim.ellipse_loop(Pf - Nf * 0.012, ex, eu, 0.070, 0.024, 16, 3.0),
            prim.ellipse_loop(Pf + Nf * 0.006, ex, eu, 0.064, 0.021, 16, 3.0),
            prim.ellipse_loop(O - en * 0.060 - ew * 0.072 + eu * -0.052, ex, eu, 0.048, 0.017, 16, 3.0),
            prim.ellipse_loop(O - en * 0.060 - ew * 0.050 + eu * -0.046, ex, eu, 0.044, 0.016, 16, 3.0)]
    ft = prim.loft(foot, 'mirror_foot', 'black_gloss', 'Details', closed=True, caps=False, angle=60)
    orient(ft, away=(Pf + O) / 2 + [0, 0, -0.03]); parts.append(ft)
    # side repeater: thin amber strip on the outboard front of the black lower shell
    rp = np.array([O - en * (0.060 + 0.034 * t) + ew * (0.085 - 0.034 * t) + eu * -0.022 for t in np.linspace(0, 1, 6)])
    nrm = _n(-en * 0.75 + ew * 0.66)
    V = np.vstack([rp + eu * 0.0045 + nrm * 0.004, rp - eu * 0.0045 + nrm * 0.004])
    rep = Part('repeater', V, np.tile(nrm, (len(V), 1)), prim.grid_faces(2, 6), None, 'lens_amber', 'Glass')
    orient(rep, d=nrm); parts.append(rep)
    return parts


# ------------------------------------------------------------------------------------------ handles
def _pull(sk, name, xc, zc, L=0.19):
    parts = []
    pocket = HOLES[name][1]
    parts += recess(sk, pocket, name + '_pocket', 0.013, 'black_matte', 'black_matte', hb=0.012)
    P0, N0, _ = sk.pt('S', xc, zc)
    ex = _n(np.array([1.0, 0, 0]) - N0 * N0[0]); ez = np.cross(N0, ex)
    secs = []
    for t, hw, hh in ((-0.5, 0.004, 0.003), (-0.47, 0.016, 0.007), (-0.40, 0.019, 0.0085), (0.40, 0.019, 0.0085), (0.47, 0.016, 0.007), (0.5, 0.004, 0.003)):
        Pt, Nt, _ = sk.pt('S', xc + t * L, zc)
        secs.append(prim.ellipse_loop(Pt + Nt * 0.002, ez, Nt, hw, hh, 12, 3.0))
    parts.append(prim.loft(secs, name + '_bar', 'paint_x', 'Body', closed=True, caps=True, angle=60))
    return parts


def handles(sk, faces):
    return [p for k, (xc, zc, L) in HANDLES.items() for p in _pull(sk, k, xc, zc, L)]


# ------------------------------------------------------------------------------------------ wipers, antenna
def _strip(path, nrm, w, t, name, mat):
    """Rectangular bar following a path (n,3) with given normals: width w across, thickness t along the normal."""
    path = np.asarray(path, float); nrm = _n(np.asarray(nrm, float))
    tg = _n(np.gradient(path, axis=0)); b = _n(np.cross(nrm, tg))
    secs = [np.array([p + bb * w / 2, p + bb * w / 2 + n_ * t, p - bb * w / 2 + n_ * t, p - bb * w / 2]) for p, bb, n_ in zip(path, b, nrm)]
    return prim.loft(secs, name, mat, 'Details', closed=True, caps=True, angle=40)


def _wiper(sk, view, piv, b0, b1, sag=0.0, sag_dir=0):
    parts = []; n = 12
    pts = []; nr = []
    for t in np.linspace(0, 1, n):
        a = b0[0] + (b1[0] - b0[0]) * t; b = b0[1] + (b1[1] - b0[1]) * t
        if sag_dir == 0: a -= sag * math.sin(math.pi * t)
        else: b -= sag * math.sin(math.pi * t)
        P, N = skin_at(sk, view, a, b); pts.append(P); nr.append(N)
    pts = np.array(pts); nr = np.array(nr)
    parts.append(_strip(pts + nr * 0.002, nr, 0.007, 0.011, 'wiper_blade', 'rubber'))
    parts.append(_strip(pts + nr * 0.013, nr, 0.012, 0.005, 'wiper_spine', 'black_plastic'))
    Pp, Np = skin_at(sk, view, *piv)
    mid = pts[n // 2] + nr[n // 2] * 0.020
    arm = np.array([Pp + Np * 0.022, (Pp + Np * 0.03) * 0.45 + mid * 0.55 + Np * 0.004, mid])
    an = np.array([Np, _n(Np + nr[n // 2]), nr[n // 2]])
    parts.append(_strip(arm, an, 0.016, 0.006, 'wiper_arm', 'black_plastic'))
    cap = prim.lathe(np.array([(0.0, 0.026), (0.012, 0.025), (0.017, 0.018), (0.018, -0.004)]), 12, 'z', name='wiper_pivot', mat='black_plastic')
    R = np.stack([_n(np.cross([0, 1.0, 0], Np)), _n(np.cross(Np, np.cross([0, 1.0, 0], Np))), Np], 1)
    cap = prim.xform(cap, R=R, t=Pp); orient(cap, away=Pp - Np * 0.01); parts.append(cap)
    return parts


def wipers(sk):
    parts = []
    # tandem windscreen wipers, parked along the bottom of the screen (RHD: driver blade on the right, -y)
    parts += _wiper(sk, 'T', (1.176, -0.08), (1.140, -0.57), (1.128, -0.04), sag=0.008)
    parts += _wiper(sk, 'T', (1.176, 0.40), (1.128, 0.0), (1.140, 0.50), sag=0.008)
    # rear wiper: pivot under the glass centre, blade parked along the lower edge of the glass toward +y
    parts += _wiper(sk, 'R', (0.0, 1.195), (0.035, 1.222), (0.43, 1.218), sag=-0.004, sag_dir=1)
    return parts


def antenna(sk):
    xs = np.array([-1.30, -1.32, -1.35, -1.38, -1.41, -1.43, -1.44])
    hs = np.array([0.002, 0.014, 0.027, 0.037, 0.043, 0.040, 0.004])
    ws = np.array([0.006, 0.020, 0.028, 0.030, 0.027, 0.020, 0.006])
    secs = []
    for x, h, w in zip(xs, hs, ws):
        P, N = skin_at(sk, 'T', x, 0.0)
        t = np.linspace(0, math.pi, 9)
        y = w * np.cos(t); z = h * np.sin(t) ** 0.8
        secs.append(np.stack([x - 0.35 * z, y, P[2] - 0.002 + z], -1))
    p = prim.loft(secs, 'antenna', 'black_gloss', 'Details', closed=False, caps=False, angle=70)
    orient(p, away=(-1.37, 0, 1.70))
    return [p]


# ------------------------------------------------------------------------------------------ plates
def plates(sk):
    parts = []
    for tag, view, yc, zc in (('f', 'F', -0.193, 0.372), ('r', 'R', 0.0, 0.792)):
        P, N = skin_at(sk, view, yc, zc)
        n = _n(np.array([N[0], 0, N[2]]))
        ev = _n(np.array([0, 0, 1.0]) - n * n[2]); eu = np.cross(ev, n)
        off = 0.001
        for dy in (-0.165, 0.165):
            for dz in (-0.08, 0.08):
                Pe, _ = skin_at(sk, view, yc + dy, zc + dz)
                off = max(off, (Pe - P) @ n + 0.001)
        c = P + n * off
        parts.append(quad(c + n * 0.0031, eu, ev, 0.330, 0.165, 'plate_' + tag, 'plate_tex', 'Details'))
        parts.append(prim.xform(prim.rbox((0, 0, 0), (0.336, 0.171, 0.006), 0.0025, 'plate_back', 'black_plastic'), R=np.stack([eu, ev, n], 1), t=c))
        parts.append(prim.xform(prim.rbox((0, 0, 0), (0.30, 0.13, off + 0.012), 0.003, 'plate_mount', 'black_plastic'), R=np.stack([eu, ev, n], 1), t=c - n * (off / 2 + 0.004)))
    return parts


# ------------------------------------------------------------------------------------------ grilles and front / rear trim
SLAT_Z = np.linspace(0.822, 0.894, 6)


def grilles(sk, faces):
    """Left halves (mirrored by the caller)."""
    parts = []
    # upper grille: two slatted pockets in the body-colour grille panel, body-colour slats across the middle
    pk = HOLES['ug'][1]
    parts += recess(sk, pk, 'ug_pocket', 0.022, 'black_matte', 'black_plastic', hb=0.012, refine=0)
    for z in SLAT_Z:
        parts.append(ribbon(sk, F((0.097, z), (0.226, z), (0.355, z)), 0.0075, 'ug_slat', 'paint_x', 'Body', depth=0.010, raised=0.004))
        parts.append(ribbon(sk, F((0.0, z), (0.05, z), (0.096, z)), 0.0075, 'ug_slat_c', 'paint_x', 'Body', depth=-0.0004, raised=0.0035))
    # slot under the grille panel: black pocket with mesh floor
    parts += recess(sk, faces['f_slot'].buffer(-0.001), 'f_slot', 0.030, 'grille_mesh', 'black_plastic', hb=0.015)
    # lower black panel: mesh grille opening (left half; the plate sits over the right one) and a groove line
    g = HOLES['lg'][1]
    parts += recess(sk, g, 'lg_pocket', 0.040, 'grille_mesh', 'black_plastic', hb=0.015)
    parts.append(ribbon(sk, F((0.0, 0.381), (0.17, 0.381), (0.35, 0.381)), 0.012, 'lg_bar', 'black_plastic', depth=0.006, raised=0.004))
    parts.append(ribbon(sk, F((0.175, 0.31), (0.175, 0.381), (0.175, 0.452)), 0.012, 'lg_bar', 'black_plastic', depth=0.006, raised=0.004))
    parts.append(ribbon(sk, F((0.38, 0.40), (0.48, 0.40), (0.55, 0.402)), 0.006, 'lg_groove', 'black_matte', depth=0.003))
    # parking sensors front / rear
    parts.append(disc(sk, 'F', 0.567, 0.696, 0.012, 'sensor', 'paint_x', group='Body'))
    for a, b in ((0.66, 0.61), (0.31, 0.37)):
        parts.append(disc(sk, 'R', a, b, 0.012, 'sensor', 'paint_x', group='Body'))
    return parts


def rear_trim(sk):
    """Body-colour tailgate handle garnish (whole width), complete."""
    ys = np.linspace(-0.27, 0.27, 19)
    return [bar_on_skin(sk, 'R', [(float(y), 0.932) for y in ys], 0.036, 0.010, 'tg_garnish', 'paint_x', 'Body', lift=-0.002, ends=0.55)]


def exhaust():
    path = np.array([(-1.20, -0.30, 0.215), (-1.50, -0.30, 0.215), (-1.60, -0.29, 0.212), (-1.63, -0.29, 0.200)])
    return [prim.tube(path, 0.024, 12, 'exhaust', 'steel', caps=True)]


def build(sk, faces):
    """Returns (list of left parts to mirror, list of parts that are complete)."""
    L = []; W = []
    for cx in (XF, XRA):
        L += wheel_house(sk, cx, hump=(cx < 0))
    L += mirror(sk)
    L += handles(sk, faces)
    L += grilles(sk, faces)
    W.append(underbody(sk))
    W += wipers(sk)
    W += antenna(sk)
    W += plates(sk)
    W += rear_trim(sk)
    W += exhaust()
    return L, W
