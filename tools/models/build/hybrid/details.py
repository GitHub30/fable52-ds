"""Exterior details: wheel houses, underbody, calipers, mirrors, handles, wipers, antenna, plates, grilles, exhaust."""
import numpy as np, math
import shapely, shapely.geometry as sg, shapely.ops as so
import core, panels, prim, surf
from panels import Part, join, sheet, panel, polys_of
from body import S, T, F, R
from core import rrect

XF, XRA, RW = surf.X_FA, surf.X_RA, surf.R_WHEEL
R_TUB, R_HUMP, Y_TUB, Y_HUMP = 0.400, 0.425, 0.52, 0.505
WY = {XF: 0.780, XRA: 0.785}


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
def _arch_y(sk, cx, th, r=0.382):
    ys = []
    for t in th:
        x = cx + r * math.cos(t); z = RW + r * math.sin(t)
        us = sk.lift('S', [(x, z)])
        ys.append(np.nan if np.isnan(us[0, 0]) else sk.P(us)[0, 1])
    ys = np.array(ys); ok = ~np.isnan(ys)
    return np.interp(np.arange(len(ys)), np.where(ok)[0], ys[ok])


def wheel_house(sk, cx, hump=False):
    """Left wheel-house tub (facing the wheel) and optionally the cabin-side hump."""
    th = np.radians(np.linspace(-23, 203, 44))
    ys = _arch_y(sk, cx, th)
    c, s = np.cos(th), np.sin(th)
    def ring(r, y): return np.stack([cx + r * c, np.broadcast_to(y, c.shape), RW + r * s], -1)
    secs = [ring(0.3725, ys - 0.008), ring(R_TUB, ys - 0.013), ring(R_TUB, ys - 0.06), ring(R_TUB, Y_TUB + 0.03), ring(R_TUB - 0.03, Y_TUB), ring(0.03, Y_TUB)]
    Sx = np.stack(secs, 1)                                 # (ntheta, nprofile, 3)
    tub = prim.loft(Sx, 'wh_tub', 'underbody', 'Details', closed=False, caps=False, angle=50)
    orient(tub, toward=(cx, 0.72, RW))
    parts = [tub]
    if hump:
        secs = [ring(R_HUMP, np.full_like(c, 0.84)), ring(R_HUMP, Y_HUMP + 0.04), ring(R_HUMP - 0.04, Y_HUMP), ring(0.03, Y_HUMP)]
        hp = prim.loft(np.stack(secs, 1), 'wh_hump', 'int_carpet', 'Details', closed=False, caps=False, angle=50)
        orient(hp, away=(cx, 0.72, RW)); parts.append(hp)
    # hub carrier, drive shaft / lower arm, caliper
    wy = WY[cx]
    stub = prim.lathe(np.array([(0.058, Y_TUB), (0.058, wy - 0.012), (0.075, wy - 0.010), (0.075, wy + 0.002)]), 20, 'y', name='hub', mat='underbody', angle=40)
    stub.P += [cx, 0, RW]; orient(stub, away=(cx, 0.65, RW)); parts.append(stub)
    arm = prim.tube(np.array([(cx - 0.02, Y_TUB, 0.235), (cx - 0.01, 0.64, 0.245), (cx, wy - 0.05, 0.27)]), 0.022, 8, 'arm', 'underbody')
    parts.append(arm)
    strut = prim.tube(np.array([(cx - 0.015, wy - 0.07, 0.36), (cx - 0.03, wy - 0.10, 0.55), (cx - 0.04, wy - 0.13, 0.72)]), 0.028, 10, 'strut', 'underbody')
    parts.append(strut)
    a0 = 12 if cx > 0 else 122
    an = np.radians(np.linspace(a0, a0 + 56, 9))
    rect = np.array([(0.110, -0.014), (0.168, -0.014), (0.172, 0.006), (0.168, 0.036), (0.110, 0.036), (0.104, 0.010)])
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
        hc = math.sqrt(R_TUB ** 2 - (0.195 - RW) ** 2)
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


# ------------------------------------------------------------------------------------------ door mirror
def mirror(sk):
    """Left door mirror: housing, foot, flat mirror glass (M_mirror), side repeater."""
    parts = []
    a = math.radians(14)
    en = np.array([-math.cos(a), -math.sin(a), 0.0])           # glass normal: rearward and towards the car
    ew = np.array([-math.sin(a), math.cos(a), 0.0])            # outboard, in the glass plane
    eu = np.array([0, 0, 1.0])
    O = np.array([0.470, 0.928, 1.040])
    def loop(d, hw, hh, n=28, pw=3.0, dz=0.0, dw=0.0):
        return prim.ellipse_loop(O - en * d + ew * dw + eu * dz, ew, eu, hw, hh, n, pw)
    shell = [loop(0.0, 0.088, 0.060), loop(0.010, 0.090, 0.062), loop(0.045, 0.085, 0.058, dz=-0.002), loop(0.080, 0.068, 0.047, dz=-0.004, dw=-0.006),
             loop(0.105, 0.046, 0.030, dz=-0.006, dw=-0.014), loop(0.118, 0.014, 0.010, dz=-0.007, dw=-0.02)]
    sh = prim.loft(shell, 'mirror_shell', 'paint_x', 'Body', closed=True, caps=False, angle=60)
    orient(sh, away=O - en * 0.05); parts.append(sh)
    tip = polyplate(np.stack([np.cos(np.linspace(0, 2 * np.pi, 12, endpoint=False)) * 0.014, np.sin(np.linspace(0, 2 * np.pi, 12, endpoint=False)) * 0.010], -1),
                    (O - en * 0.118 + eu * -0.007 + ew * -0.02, ew, -eu), 'mirror_shell', 'paint_x', 'Body')
    orient(tip, d=-en); parts.append(tip)
    rim = prim.loft([loop(0.0, 0.088, 0.060), loop(0.0, 0.081, 0.053), loop(0.009, 0.079, 0.051)], 'mirror_rim', 'black_plastic', 'Details', closed=True, caps=False, angle=50)
    orient(rim, d=en); parts.append(rim)
    gl = loop(0.008, 0.0785, 0.0505, n=28)
    g2 = np.stack([(gl - O) @ ew, (gl - O) @ eu], -1)
    glass = polyplate(g2, (O - en * 0.008, ew, eu), 'mirror_glass', 'mirror', 'Details')
    orient(glass, d=en); parts.append(glass)
    # foot on the door below the glass
    Pf, Nf, _ = sk.pt('S', 0.585, 0.975)
    foot = [prim.ellipse_loop(Pf - Nf * 0.01 + [0, 0, 0.0], [1, 0, 0], [0, 0, 1], 0.075, 0.020, 16, 3.0),
            prim.ellipse_loop(Pf + Nf * 0.012 + [-0.012, 0, 0.012], [1, 0, 0], [0, 0, 1], 0.060, 0.017, 16, 3.0),
            prim.ellipse_loop(O - en * 0.055 - ew * 0.075 + [0, 0, -0.04], [1, 0, 0], [0, 0, 1], 0.045, 0.014, 16, 3.0),
            prim.ellipse_loop(O - en * 0.055 - ew * 0.05 + [0, 0, -0.035], [1, 0, 0], [0, 0, 1], 0.040, 0.013, 16, 3.0)]
    ft = prim.loft(foot, 'mirror_foot', 'black_gloss', 'Details', closed=True, caps=False, angle=60)
    orient(ft, away=(Pf + O) / 2 + [0, 0, -0.03]); parts.append(ft)
    # side repeater: thin amber strip on the outboard front of the shell
    rp = [O - en * (0.062 + 0.030 * t) + ew * (0.083 - 0.030 * t) + eu * 0.012 for t in np.linspace(0, 1, 6)]
    rp = np.array(rp)
    nrm = _n(-en * 0.75 + ew * 0.66)
    V = np.vstack([rp + eu * 0.004 + nrm * 0.0035, rp - eu * 0.004 + nrm * 0.0035])
    Fc = prim.grid_faces(2, 6)
    rep = Part('repeater', V, np.tile(nrm, (len(V), 1)), Fc, None, 'lens_amber', 'Glass')
    orient(rep, d=nrm); parts.append(rep)
    return parts


# ------------------------------------------------------------------------------------------ handles
def handles(sk, faces):
    parts = []
    # front door pull handle: body-coloured bar over a dark pocket
    pocket = sk.region('S', rrect(-0.085, 0.855, 0.27, 0.062, 0.024, 6))
    parts += recess(sk, pocket, 'fh_pocket', 0.014, 'black_matte', 'black_matte', hb=0.015)
    P0, N0, _ = sk.pt('S', -0.085, 0.858)
    ex = _n(np.array([1.0, 0, 0]) - N0 * N0[0]); ez = np.cross(N0, ex)
    secs = []
    for t, hw in ((-0.125, 0.004), (-0.118, 0.018), (-0.06, 0.021), (0.06, 0.021), (0.118, 0.018), (0.125, 0.004)):
        Pt, Nt, _ = sk.pt('S', -0.085 + t, 0.858)
        secs.append(prim.ellipse_loop(Pt + Nt * 0.001, ez, Nt, hw, 0.0085 if abs(t) < 0.12 else 0.003, 12, 3.0))
    bar = prim.loft(secs, 'fh_bar', 'paint_x', 'Body', closed=True, caps=True, angle=60)
    parts.append(bar)
    # hidden rear handle in the C-pillar trim: recessed pocket with a grip lip
    pk = sk.region('S', rrect(-1.232, 1.150, 0.075, 0.105, 0.02, 6, skew=-0.25)).intersection(faces['cp_door'].buffer(-0.006))
    parts += recess(sk, pk, 'rh_pocket', 0.012, 'black_matte', 'black_plastic', hb=0.012, top=-0.0006)
    return parts


# ------------------------------------------------------------------------------------------ wipers, antenna
def _strip(path, nrm, w, t, name, mat):
    """Rectangular bar following a path (n,3) with given normals: width w across, thickness t along the normal."""
    path = np.asarray(path, float); nrm = _n(np.asarray(nrm, float))
    tg = _n(np.gradient(path, axis=0)); b = _n(np.cross(nrm, tg))
    secs = [np.array([p + bb * w / 2, p + bb * w / 2 + n_ * t, p - bb * w / 2 + n_ * t, p - bb * w / 2]) for p, bb, n_ in zip(path, b, nrm)]
    return prim.loft(secs, name, mat, 'Details', closed=True, caps=True, angle=40)


def wipers(sk):
    parts = []
    for (px, py), (bx0, by0), (bx1, by1) in (((1.335, -0.46), (1.262, -0.56), (1.292, 0.06)), ((1.352, 0.10), (1.286, -0.02), (1.250, 0.60))):
        n = 12
        pts = []; nr = []
        for t in np.linspace(0, 1, n):
            P, N = skin_at(sk, 'T', bx0 + (bx1 - bx0) * t - 0.012 * math.sin(math.pi * t), by0 + (by1 - by0) * t)
            pts.append(P); nr.append(N)
        pts = np.array(pts); nr = np.array(nr)
        parts.append(_strip(pts + nr * 0.002, nr, 0.007, 0.011, 'wiper_blade', 'rubber'))
        parts.append(_strip(pts + nr * 0.013, nr, 0.012, 0.005, 'wiper_spine', 'black_plastic'))
        Pp, Np = skin_at(sk, 'T', px, py)
        mid = pts[n // 2] + nr[n // 2] * 0.020
        arm = np.array([Pp + Np * 0.022, (Pp + Np * 0.03) * 0.45 + mid * 0.55 + [0, 0, 0.004], mid])
        an = np.array([Np, (Np + nr[n // 2]) / 2, nr[n // 2]])
        parts.append(_strip(arm, an, 0.016, 0.006, 'wiper_arm', 'black_plastic'))
        cap = prim.lathe(np.array([(0.0, 0.026), (0.012, 0.025), (0.017, 0.018), (0.018, 0.0)]), 12, 'z', name='wiper_pivot', mat='black_plastic')
        cap.P += Pp; orient(cap, away=Pp); parts.append(cap)
    return parts


def antenna(sk):
    xs = np.array([-1.035, -1.06, -1.10, -1.14, -1.18, -1.205, -1.216])
    hs = np.array([0.002, 0.014, 0.027, 0.037, 0.043, 0.040, 0.004])
    ws = np.array([0.006, 0.020, 0.028, 0.030, 0.027, 0.020, 0.006])
    secs = []
    for x, h, w in zip(xs, hs, ws):
        P, N = skin_at(sk, 'T', x, 0.0)
        t = np.linspace(0, math.pi, 9)
        y = w * np.cos(t); z = h * np.sin(t) ** 0.8
        lean = -0.35 * z
        secs.append(np.stack([x + lean, y, P[2] - 0.002 + z], -1))
    p = prim.loft(secs, 'antenna', 'paint_x', 'Body', closed=False, caps=False, angle=70)
    orient(p, away=(-1.13, 0, 1.36))
    return [p]


# ------------------------------------------------------------------------------------------ plates
def plates(sk):
    parts = []
    for tag, view, zc in (('f', 'F', 0.492), ('r', 'R', 0.400)):
        P, N = skin_at(sk, view, 0.0, zc)
        n = _n(np.array([N[0], 0, N[2]]))
        ev = _n(np.array([0, 0, 1.0]) - n * n[2]); eu = np.cross(ev, n)
        Pe, _ = skin_at(sk, view, 0.165, zc)
        off = abs((Pe - P) @ n) + 0.001
        c = P + n * off
        parts.append(quad(c + n * 0.0031, eu, ev, 0.330, 0.165, 'plate_' + tag, 'plate_tex', 'Details'))
        parts.append(prim.xform(prim.rbox((0, 0, 0), (0.336, 0.171, 0.006), 0.0025, 'plate_back', 'black_plastic'), R=np.stack([eu, ev, n], 1), t=c))
        parts.append(prim.xform(prim.rbox((0, 0, 0), (0.30, 0.13, off + 0.01), 0.003, 'plate_mount', 'black_plastic'), R=np.stack([eu, ev, n], 1), t=c - n * (off / 2 + 0.002)))
    return parts


# ------------------------------------------------------------------------------------------ grilles
def grilles(sk, faces):
    from lamps import ribbon
    parts = []
    # upper slit: recessed slot with a thin horizontal blade
    parts += recess(sk, faces['slit'].buffer(-0.0012), 'slit', 0.030, 'black_matte', 'black_plastic', hb=0.02)
    parts.append(ribbon(sk, F((0.0, 0.650), (0.2, 0.652), (0.33, 0.656)), 0.012, 'slit_bar', 'black_plastic', depth=0.016))
    # lower grille: deep pocket, horizontal slats, silver lower surround
    g = faces['lgrille'].buffer(-0.0012)
    parts += recess(sk, g, 'lgrille', 0.045, 'grille_mesh', 'black_plastic', hb=0.025, h=0.05)
    for z in (0.285, 0.320, 0.355):
        try:
            parts.append(ribbon(sk, F((0.0, z), (0.25, z), (0.45, z - 0.004)), 0.014, 'lgrille_slat', 'black_plastic', depth=0.022, raised=0.004))
        except ValueError: pass
    parts.append(ribbon(sk, F((0.0, 0.2545), (0.30, 0.2545), (0.50, 0.2605)), 0.010, 'lgrille_trim', 'silver', depth=-0.0015, raised=0.002))
    # rear lower black insert: diffuser fins
    for y in (0.12, 0.24):
        parts.append(ribbon(sk, R((y, 0.335), (y, 0.365), (y, 0.395)), 0.012, 'diff_fin', 'black_plastic', depth=-0.004, raised=0.004))
    return parts


def exhaust():
    path = np.array([(-1.55, -0.42, 0.215), (-1.85, -0.43, 0.215), (-2.00, -0.44, 0.222), (-2.05, -0.44, 0.226)])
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
    W += exhaust()
    return L, W
