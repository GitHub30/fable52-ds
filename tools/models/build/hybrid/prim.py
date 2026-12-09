"""Small procedural mesh primitives (numpy) returning panels.Part objects."""
import numpy as np, math
import shapely, shapely.geometry as sg
from panels import Part, join


def _norm(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def grid_faces(nu, nv, wrap_u=False, wrap_v=False, flip=False):
    iu = np.arange(nu if wrap_u else nu - 1); iv = np.arange(nv if wrap_v else nv - 1)
    I, J = np.meshgrid(iu, iv, indexing='ij')
    I1 = (I + 1) % nu; J1 = (J + 1) % nv
    a = I * nv + J; b = I1 * nv + J; c = I1 * nv + J1; d = I * nv + J1
    F = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
    return F[:, ::-1] if flip else F


def smooth_normals(P, F, sharp=None):
    """Area-weighted vertex normals."""
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    N = np.zeros_like(P)
    for k in range(3): np.add.at(N, F[:, k], fn)
    return _norm(N)


def flat(P, F):
    """Split to flat-shaded triangles."""
    Pn = P[F].reshape(-1, 3); Fn = np.arange(len(Pn)).reshape(-1, 3)
    fn = _norm(np.cross(Pn[Fn[:, 1]] - Pn[Fn[:, 0]], Pn[Fn[:, 2]] - Pn[Fn[:, 0]]))
    return Pn, np.repeat(fn, 3, axis=0), Fn


def autosmooth(P, F, angle=35.0, uv=None):
    """Split vertices where adjacent face normals differ by more than angle (deg); returns P, N, F(, uv)."""
    fn = _norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]))
    fa = np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1)[:, None]
    cosang = math.cos(math.radians(angle))
    nv = len(P)
    vf = [[] for _ in range(nv)]
    for fi, f in enumerate(F):
        for k in range(3): vf[f[k]].append((fi, k))
    newP = []; newN = []; newUV = []; Fo = F.copy()
    for v in range(nv):
        fl = vf[v]
        if not fl: continue
        groups = []
        for fi, k in fl:
            placed = False
            for g in groups:
                if np.dot(fn[g[0][0]], fn[fi]) >= cosang:
                    g.append((fi, k)); placed = True; break
            if not placed: groups.append([(fi, k)])
        for g in groups:
            n = _norm(sum(fn[fi] * fa[fi] for fi, _ in g))
            idx = len(newP); newP.append(P[v]); newN.append(n)
            if uv is not None: newUV.append(uv[v])
            for fi, k in g: Fo[fi, k] = idx
    if uv is not None: return np.array(newP), np.array(newN), Fo, np.array(newUV)
    return np.array(newP), np.array(newN), Fo


def part(name, P, F, mat, group='Details', angle=35.0, uv=None):
    P = np.asarray(P, float); F = np.asarray(F, int)
    if uv is not None:
        Pn, Nn, Fn, uvn = autosmooth(P, F, angle, np.asarray(uv, float))
        return Part(name, Pn, Nn, Fn, uvn, mat, group)
    Pn, Nn, Fn = autosmooth(P, F, angle)
    return Part(name, Pn, Nn, Fn, None, mat, group)


def lathe(profile, nseg=48, axis='y', a0=0.0, a1=360.0, name='lathe', mat='alu', group='Details', angle=40.0, uvrect=None):
    """profile: (n,2) of (radius, axial).  Revolve about the axis.  Outward = right of travel direction of the profile."""
    pr = np.asarray(profile, float); n = len(pr)
    full = abs((a1 - a0) - 360.0) < 1e-6
    m = nseg if full else nseg + 1
    th = np.radians(np.linspace(a0, a1, nseg + 1))[:m]
    R = pr[:, 0][None, :]; A = pr[:, 1][None, :]
    c = np.cos(th)[:, None]; s = np.sin(th)[:, None]
    if axis == 'y': P = np.stack([R * c, A + 0 * c, R * s], -1)
    elif axis == 'x': P = np.stack([A + 0 * c, R * c, R * s], -1)
    else: P = np.stack([R * c, R * s, A + 0 * c], -1)
    F = grid_faces(m, n, wrap_u=full)
    P = P.reshape(-1, 3)
    uv = None
    if uvrect is not None:
        u0, v0, u1, v1 = uvrect
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))]); d /= max(d[-1], 1e-9)
        tt = np.linspace(0, 1, nseg + 1)[:m]
        uv = np.stack([np.broadcast_to(u0 + (u1 - u0) * tt[:, None], (m, n)), np.broadcast_to(v0 + (v1 - v0) * d[None, :], (m, n))], -1).reshape(-1, 2)
        # seam: duplicate first column for full revolutions so UVs do not wrap backwards
    p = part(name, P, F, mat, group, angle, uv)
    # make sure normals point away from the axis side given by profile orientation: check first face
    return p


def box(c, size, name='box', mat='black_plastic', group='Details', R=None, bevel=0.0):
    c = np.asarray(c, float); hx, hy, hz = np.asarray(size, float) / 2
    if bevel <= 0:
        V = np.array([[sx * hx, sy * hy, sz * hz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])
        F = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
    else:
        return rbox(c, size, bevel, name, mat, group, R)
    if R is not None: V = V @ np.asarray(R).T
    return part(name, V + c, F, mat, group, 30.0)


def rbox(c, size, r, name='rbox', mat='black_plastic', group='Details', R=None, n=3):
    """Box with rounded edges (superellipsoid-like sampling), smooth shaded."""
    c = np.asarray(c, float); h = np.asarray(size, float) / 2
    r = min(r, h.min() * 0.999)
    m = 4 * n + 4
    # sphere-ish grid mapped to rounded box: sample directions, clamp to inner box + r * dir
    lat = np.linspace(-math.pi / 2, math.pi / 2, 2 * n + 4)
    lon = np.linspace(0, 2 * math.pi, 4 * n + 8, endpoint=False)
    # distribute so that the corner arcs get n segments: use piecewise mapping
    def seq(nseg):
        a = []
        for q in range(4):
            a += list(q * math.pi / 2 + np.linspace(0, math.pi / 2, nseg + 1))
        return np.array(a)
    lon = seq(n)                                   # 4(n+1) values, duplicates at quadrant joints give the flats
    lat = np.concatenate([np.linspace(-math.pi / 2, 0, n + 1), np.linspace(0, math.pi / 2, n + 1)])
    P = []; 
    for la in lat:
        for lo in lon:
            d = np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])
            sgn = np.array([1 if math.cos(lo) > 1e-9 else (-1 if math.cos(lo) < -1e-9 else 0), 1 if math.sin(lo) > 1e-9 else (-1 if math.sin(lo) < -1e-9 else 0), 0.0])
            P.append(d)
    P = np.array(P).reshape(len(lat), len(lon), 3)
    # assign corner signs by index (robust against rounding)
    k = n + 1
    sx = np.concatenate([np.ones(k), -np.ones(k), -np.ones(k), np.ones(k)])
    sy = np.concatenate([np.ones(k), np.ones(k), -np.ones(k), -np.ones(k)])
    sz = np.concatenate([-np.ones(k), np.ones(k)])
    core_ = np.stack([np.broadcast_to(sx[None, :] * (h[0] - r), (len(lat), len(lon))),
                      np.broadcast_to(sy[None, :] * (h[1] - r), (len(lat), len(lon))),
                      np.broadcast_to(sz[:, None] * (h[2] - r), (len(lat), len(lon)))], -1)
    V = (core_ + r * P).reshape(-1, 3); Nn = P.reshape(-1, 3)
    F = grid_faces(len(lat), len(lon), wrap_v=True)
    # remove degenerate triangles
    a = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    F = F[a > 1e-12]
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    flip = (fn * Nn[F[:, 0]]).sum(1) < 0
    if flip.mean() > 0.5: F = F[:, ::-1]
    if R is not None: V = V @ np.asarray(R).T; Nn = Nn @ np.asarray(R).T
    return Part(name, V + c, Nn, F, None, mat, group)


def rot(axis, deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    if axis == 'x': return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if axis == 'y': return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def xform(p, R=None, t=(0, 0, 0), s=None):
    P = p.P.copy(); N = p.N.copy()
    if s is not None:
        s = np.asarray(s, float); P = P * s; N = _norm(N / s)
    if R is not None: P = P @ np.asarray(R).T; N = N @ np.asarray(R).T
    q = Part(p.name, P + np.asarray(t, float), N, p.F.copy(), p.uv.copy(), p.mat, p.group)
    if s is not None and np.prod(s) < 0: q.F = q.F[:, ::-1]
    return q


def tube(path, r, nseg=10, name='tube', mat='rubber', group='Details', caps=True, radii=None):
    """Tube along a polyline path (n,3)."""
    path = np.asarray(path, float); n = len(path)
    t = np.gradient(path, axis=0); t = _norm(t)
    ref = np.array([0, 0, 1.0])
    P = []; N = []
    b_prev = None
    for i in range(n):
        ti = t[i]
        a = np.cross(ti, ref)
        if np.linalg.norm(a) < 1e-6: a = np.cross(ti, [0, 1.0, 0])
        a = _norm(a); b = np.cross(ti, a)
        ri = r if radii is None else radii[i]
        th = np.linspace(0, 2 * math.pi, nseg, endpoint=False)
        ring = np.cos(th)[:, None] * a + np.sin(th)[:, None] * b
        P.append(path[i] + ri * ring); N.append(ring)
    P = np.array(P).reshape(-1, 3); N = np.array(N).reshape(-1, 3)
    F = grid_faces(n, nseg, wrap_v=True)
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    if ((fn * N[F[:, 0]]).sum(1) < 0).mean() > 0.5: F = F[:, ::-1]
    parts = [Part(name, P, N, F, None, mat, group)]
    if caps:
        for end, sgn in ((0, -1), (n - 1, 1)):
            c = path[end]; ring = P[end * nseg:(end + 1) * nseg]
            V = np.vstack([c[None], ring]); Fc = np.array([[0, 1 + k, 1 + (k + 1) % nseg] for k in range(nseg)])
            nn = t[end] * sgn
            fn = np.cross(V[Fc[:, 1]] - V[Fc[:, 0]], V[Fc[:, 2]] - V[Fc[:, 0]])
            if (fn @ nn).mean() < 0: Fc = Fc[:, ::-1]
            parts.append(Part(name, V, np.tile(nn, (len(V), 1)), Fc, None, mat, group))
    return join(parts, name)


def extrude_poly(poly, z0, z1, name='ext', mat='black_plastic', group='Details', frame=None, h=0.05, cap0=True, cap1=True, angle=35.0):
    """Extrude a shapely polygon (2D coords a,b) between heights z0..z1 along the local third axis.
    frame = (origin, ea, eb, en) maps (a, b, z) -> origin + a*ea + b*eb + z*en."""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    poly = sg.polygon.orient(poly, 1.0)
    rings = [np.asarray(poly.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in poly.interiors]
    pts = np.vstack(rings); edges = []; k = 0
    for r in rings:
        n = len(r); edges += [(k + i, k + (i + 1) % n) for i in range(n)]; k += n
    vo, eo, fo, ov, oe, of = delaunay_2d_cdt([Vector((float(p[0]), float(p[1]))) for p in pts], edges, [], 0, 1e-8)
    V2 = np.array([(v.x, v.y) for v in vo]); Fc = np.array([f for f in fo if len(f) == 3], int)
    cen = V2[Fc].mean(1); Fc = Fc[shapely.contains_xy(poly, cen[:, 0], cen[:, 1])]
    e1 = V2[Fc[:, 1]] - V2[Fc[:, 0]]; e2 = V2[Fc[:, 2]] - V2[Fc[:, 0]]
    ar = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    Fc[ar < 0] = Fc[ar < 0][:, ::-1]
    Ps = []; Fs = []; k = 0
    if cap1:
        Ps.append(np.column_stack([V2, np.full(len(V2), z1)])); Fs.append(Fc + k); k += len(V2)
    if cap0:
        Ps.append(np.column_stack([V2, np.full(len(V2), z0)])); Fs.append(Fc[:, ::-1] + k); k += len(V2)
    for r in rings:
        n = len(r)
        top = np.column_stack([r, np.full(n, z1)]); bot = np.column_stack([r, np.full(n, z0)])
        i0 = np.arange(n); i1 = (i0 + 1) % n
        Ps.append(np.vstack([top, bot]))
        Fs.append(np.vstack([np.stack([i0, n + i0, i1], -1), np.stack([i1, n + i0, n + i1], -1)]) + k); k += 2 * n
    P = np.vstack(Ps); F = np.vstack(Fs)
    if frame is not None:
        o, ea, eb, en = [np.asarray(v, float) for v in frame]
        P = o + P[:, :1] * ea + P[:, 1:2] * eb + P[:, 2:3] * en
        if np.dot(np.cross(ea, eb), en) < 0: F = F[:, ::-1]
    return part(name, P, F, mat, group, angle)


def loft(sections, name='loft', mat='black_plastic', group='Details', closed=True, caps=True, angle=40.0):
    """Loft through same-size section loops (list of (n,3))."""
    S = np.asarray(sections, float); m, n = S.shape[:2]
    P = S.reshape(-1, 3); F = grid_faces(m, n, wrap_v=closed)
    Fs = [F]
    Ps = [P]; k = len(P)
    if caps and closed:
        for e in (0, m - 1):
            c = S[e].mean(0); Ps.append(c[None]); ring = e * n + np.arange(n)
            f = np.stack([np.full(n, k), ring, np.roll(ring, -1)], -1)
            Fs.append(f if e == 0 else f[:, ::-1]); k += 1
    P = np.vstack(Ps); F = np.vstack(Fs)
    # orient outward: centroid test
    c = P.mean(0)
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    if ((fn * (P[F].mean(1) - c)).sum(1) < 0).mean() > 0.5: F = F[:, ::-1]
    return part(name, P, F, mat, group, angle)


def ellipse_loop(c, ea, eb, ra, rb, n=16, power=2.0):
    th = np.linspace(0, 2 * math.pi, n, endpoint=False)
    ca = np.cos(th); sa = np.sin(th)
    if power != 2.0:
        ca = np.sign(ca) * np.abs(ca) ** (2 / power); sa = np.sign(sa) * np.abs(sa) ** (2 / power)
    return np.asarray(c, float) + ra * ca[:, None] * np.asarray(ea, float) + rb * sa[:, None] * np.asarray(eb, float)
