"""Primitive generators (numpy): every function returns a skin.Part with per-vertex normals."""
import numpy as np
import bpy  # noqa
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
import shapely
from shapely.geometry import Polygon
from skin import Part, merge_parts, cdt, boundary_loops
import surf


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def auto_normals(V, T, crease=38.0):
    """split vertices along creases; returns V, N, T with per-vertex normals"""
    V = np.asarray(V, float); T = np.asarray(T, np.int64)
    if len(T) == 0:
        return V, np.zeros_like(V), T
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    fu = unit(fn)
    cosc = np.cos(np.radians(crease))
    corners_v = T.ravel(); corners_f = np.repeat(np.arange(len(T)), 3)
    order = np.argsort(corners_v, kind='stable')
    cv = corners_v[order]; cf = corners_f[order]
    starts = np.flatnonzero(np.r_[True, cv[1:] != cv[:-1]]); ends = np.r_[starts[1:], len(cv)]
    cn = np.zeros((len(corners_v), 3))
    for s, e in zip(starts, ends):
        f = cf[s:e]
        if e - s == 1:
            cn[order[s]] = fu[f[0]]; continue
        d = fu[f] @ fu[f].T
        acc = (d > cosc).astype(float) @ fn[f]
        cn[order[s:e]] = acc
    cn = unit(cn)
    key = np.concatenate([corners_v[:, None].astype(float), np.round(cn, 3)], 1)
    u, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    Vn = V[u[:, 0].astype(np.int64)]
    Nn = np.zeros((len(u), 3)); np.add.at(Nn, inv, cn)
    return Vn, unit(Nn), inv.reshape(-1, 3)


def mk(V, T, mat, node='Details', name='', crease=38.0, flip=False):
    T = np.asarray(T, np.int64).reshape(-1, 3)
    if flip:
        T = T[:, ::-1]
    V2, N2, T2 = auto_normals(V, T, crease)
    return Part(V2, N2, T2, mat, node, name)


def xform(part, M=None, t=None, R=None, s=None):
    """apply scale s, rotation R (3x3) and translation t (in that order), or a 4x4 matrix M"""
    p = part.copy()
    if M is not None:
        M = np.asarray(M, float)
        p.V = p.V @ M[:3, :3].T + M[:3, 3]
        NM = np.linalg.inv(M[:3, :3]).T
        p.N = unit(p.N @ NM.T)
        if np.linalg.det(M[:3, :3]) < 0:
            p.T = p.T[:, ::-1]
        return p
    if s is not None:
        s = np.asarray(s, float) * np.ones(3)
        p.V = p.V * s; p.N = unit(p.N / s)
        if np.prod(s) < 0:
            p.T = p.T[:, ::-1]
    if R is not None:
        R = np.asarray(R, float); p.V = p.V @ R.T
        p.N = unit(p.N @ np.linalg.inv(R))
        if np.linalg.det(R) < 0:
            p.T = p.T[:, ::-1]
    if t is not None:
        p.V = p.V + np.asarray(t, float)
    return p


def rot(axis, deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    if axis == 'x': return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if axis == 'y': return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def frame_from(z_axis, x_hint=(1, 0, 0)):
    """3x3 rotation whose columns are x, y, z with z along z_axis"""
    z = unit(z_axis); x = np.asarray(x_hint, float)
    if abs(unit(x) @ z) > 0.97:
        x = np.array([0.0, 1.0, 0.0]) if abs(z[1]) < 0.9 else np.array([0.0, 0.0, 1.0])
    x = unit(x - z * (x @ z)); y = np.cross(z, x)
    return np.stack([x, y, z], 1)


def grid(P, mat, node='Details', name='', closed_u=False, closed_v=False, flip=False, crease=180.0):
    """quad grid P[nu, nv, 3] -> triangles, smooth normals (crease=180 keeps everything smooth)"""
    P = np.asarray(P, float); nu, nv = P.shape[:2]
    idx = np.arange(nu * nv).reshape(nu, nv)
    iu = np.arange(nu if closed_u else nu - 1); iv = np.arange(nv if closed_v else nv - 1)
    a = idx[np.ix_(iu, iv)]; b = idx[np.ix_((iu + 1) % nu, iv)]
    c = idx[np.ix_((iu + 1) % nu, (iv + 1) % nv)]; d = idx[np.ix_(iu, (iv + 1) % nv)]
    T = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
    V = P.reshape(-1, 3)
    # drop degenerate triangles
    ar = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1)
    T = T[ar > 1e-12]
    if flip:
        T = T[:, ::-1]
    # weld coincident vertices so that normals are smooth across closed seams and poles
    key = np.round(V / 1e-6).astype(np.int64)
    u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    V = V[first]; T = inv[T]
    ok = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])
    return mk(V, T[ok], mat, node, name, crease)


def lathe(profile, mat, node='Details', name='', n=32, axis='z', closed=False, crease=40.0, flip=False, arc=(0.0, 360.0)):
    """profile: (m,2) of (radius, height) revolved about the axis"""
    pr = np.asarray(profile, float)
    q = np.concatenate([pr, [(0.0, pr[-1, 1]), (0.0, pr[0, 1])]])
    area = 0.5 * np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])
    if area < 0:          # traverse counter-clockwise in the (r, z) half plane -> outward normals
        pr = pr[::-1]
    full = abs(arc[1] - arc[0]) >= 359.999
    a = np.radians(np.linspace(arc[0], arc[1], n, endpoint=not full))
    P = np.zeros((len(a), len(pr), 3))
    P[..., 0] = pr[None, :, 0] * np.cos(a)[:, None]
    P[..., 1] = pr[None, :, 0] * np.sin(a)[:, None]
    P[..., 2] = pr[None, :, 1]
    p = grid(P, mat, node, name, closed_u=full, closed_v=closed, crease=crease, flip=flip)
    if axis == 'x':
        p = xform(p, R=np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]]))
    elif axis == 'y':
        p = xform(p, R=np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]]))
    return p


def sweep(path, profile, mat, node='Details', name='', up=None, normals=None, closed_path=False, closed_profile=True,
          caps=True, crease=40.0, scale=None, flip=False):
    """sweep a 2D profile (m,2: u across, v along `normal`) along a 3D path.
    normals: per-point normal vectors (the profile's v axis); otherwise derived from `up`."""
    path = np.asarray(path, float); n = len(path)
    if closed_path:
        tan = unit(np.roll(path, -1, 0) - np.roll(path, 1, 0))
    else:
        tan = np.gradient(path, axis=0); tan = unit(tan)
    if normals is None:
        upv = np.asarray(up if up is not None else (0, 0, 1), float)
        nrm = unit(upv - tan * (tan @ upv)[:, None])
    else:
        nrm = np.asarray(normals, float)
        nrm = unit(nrm - tan * (tan * nrm).sum(1, keepdims=True))
    bin_ = np.cross(tan, nrm)
    pr = np.asarray(profile, float)
    if closed_profile:
        ar = 0.5 * np.sum(pr[:, 0] * np.roll(pr[:, 1], -1) - np.roll(pr[:, 0], -1) * pr[:, 1])
        if ar < 0:
            pr = pr[::-1]
    sc = np.ones(n) if scale is None else np.asarray(scale, float)
    P = path[:, None, :] + (bin_[:, None, :] * pr[None, :, 0:1] + nrm[:, None, :] * pr[None, :, 1:2]) * sc[:, None, None]
    parts = [grid(P, mat, node, name, closed_u=closed_path, closed_v=closed_profile, crease=crease, flip=flip)]
    if caps and not closed_path and closed_profile:
        for i, f in ((0, True), (n - 1, False)):
            if sc[i] < 1e-6: continue
            ring = P[i]
            c = ring.mean(0)
            V = np.concatenate([ring, c[None]]); m = len(ring)
            T = np.stack([np.arange(m), (np.arange(m) + 1) % m, np.full(m, m)], -1)
            fnm = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]).sum(0)
            want = -tan[i] if f else tan[i]
            if flip: want = -want
            parts.append(mk(V, T, mat, node, name, crease, flip=bool(fnm @ want < 0)))
    return merge_parts(parts, mat, node, name)


def rounded_rect(w, h, r, n=5):
    """closed 2D outline of a rounded rectangle centred on the origin (counter-clockwise)"""
    r = min(r, w / 2 - 1e-6, h / 2 - 1e-6)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for a in np.radians(np.linspace(a0, a0 + 90, n)):
            pts.append((cx + r * np.cos(a), cy + r * np.sin(a)))
    return np.array(pts)


def ellipse(a, b, n=16):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([a * np.cos(t), b * np.sin(t)], -1)


def tri_poly(poly, h=None):
    """triangulate a shapely polygon -> (V2, T)"""
    rings = [np.asarray(poly.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in poly.interiors]
    pts = np.concatenate(rings); edges = []; off = 0
    for r in rings:
        m = len(r); edges += [(off + i, off + (i + 1) % m) for i in range(m)]; off += m
    if h:
        from skin import hex_points
        ip = hex_points(poly, h, 0.4 * h)
        pts = np.concatenate([pts, ip])
    V2, T = cdt(pts, edges)
    c = V2[T].mean(1)
    T = T[shapely.contains_xy(poly, c[:, 0], c[:, 1])]
    # counter-clockwise
    a = V2[T]
    cr = (a[:, 1, 0] - a[:, 0, 0]) * (a[:, 2, 1] - a[:, 0, 1]) - (a[:, 1, 1] - a[:, 0, 1]) * (a[:, 2, 0] - a[:, 0, 0])
    T[cr < 0] = T[cr < 0][:, ::-1]
    return V2, T


def prism(poly, depth, mat, node='Details', name='', bevel=0.0, back=True, origin=(0, 0, 0), R=None, crease=40.0, h=None):
    """extrude a shapely polygon (local XY) by `depth` along local -Z (front face at z=0 facing +Z).
    bevel: chamfer of the front edge. R: 3x3 placing local axes into the model frame."""
    from skin import biggest
    poly = shapely.geometry.polygon.orient(biggest(poly), 1.0)
    parts = []
    front = poly.buffer(-bevel, join_style='mitre') if bevel > 0 else poly
    if front.geom_type != 'Polygon' or front.is_empty:
        front = poly; bevel = 0.0
    V2, T = tri_poly(front, h)
    Vf = np.concatenate([V2, np.zeros((len(V2), 1))], 1)
    parts.append(mk(Vf, T, mat, node, name, crease))
    def wall(ring_a, za, ring_b, zb):
        m = min(len(ring_a), len(ring_b))
        A = np.concatenate([ring_a[:m], np.full((m, 1), za)], 1); B = np.concatenate([ring_b[:m], np.full((m, 1), zb)], 1)
        V = np.concatenate([A, B]); i = np.arange(m); j = (i + 1) % m
        Tw = np.concatenate([np.stack([i, i + m, j], -1), np.stack([j, i + m, j + m], -1)])
        return mk(V, Tw, mat, node, name, crease)
    rings_o = [np.asarray(poly.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in poly.interiors]
    if bevel > 0:
        front = shapely.geometry.polygon.orient(front, 1.0)
        rings_f = [np.asarray(front.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in front.interiors]
        for rf, ro in zip(rings_f, rings_o):
            if len(rf) == len(ro):
                parts.append(wall(rf, 0.0, ro, -bevel))
            else:
                # resample both rings to the same count by arc length
                def rs(r, k):
                    rr = np.concatenate([r, r[:1]]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(rr, axis=0), axis=1))]
                    t = np.linspace(0, d[-1], k, endpoint=False)
                    return np.stack([np.interp(t, d, rr[:, 0]), np.interp(t, d, rr[:, 1])], -1)
                k = max(len(rf), len(ro))
                a = rs(rf, k); b = rs(ro, k)
                sh = np.argmin(np.linalg.norm(b - a[0], axis=1)); b = np.roll(b, -sh, 0)
                parts.append(wall(a, 0.0, b, -bevel))
        for ro in rings_o:
            parts.append(wall(ro, -bevel, ro, -depth))
    else:
        for ro in rings_o:
            parts.append(wall(ro, 0.0, ro, -depth))
    if back:
        V2b, Tb = tri_poly(poly)
        parts.append(mk(np.concatenate([V2b, np.full((len(V2b), 1), -depth)], 1), Tb[:, ::-1], mat, node, name, crease))
    p = merge_parts(parts, mat, node, name)
    return xform(p, R=R, t=origin)


def rbox(size, mat, node='Details', name='', r=0.01, n=3, origin=(0, 0, 0), R=None):
    """box with rounded vertical... all edges rounded (superellipsoid-like sampling of a rounded box)"""
    sx, sy, sz = np.asarray(size, float) / 2
    r = min(r, sx, sy, sz)
    # build from a sphere grid whose points are pushed to the rounded-box surface
    nu = 4 * (n + 1); nv = 2 * (n + 1)
    us = []
    for q in range(4):
        us += list(np.linspace(q * 90, (q + 1) * 90, n + 1, endpoint=True))
    vs = list(np.linspace(-90, 0, n + 1)) + list(np.linspace(0, 90, n + 1))
    U, Vv = np.meshgrid(np.radians(us), np.radians(vs), indexing='ij')
    d = np.stack([np.cos(Vv) * np.cos(U), np.cos(Vv) * np.sin(U), np.sin(Vv)], -1)
    # corner sign per sample (which octant's rounded corner it belongs to)
    qi = np.repeat(np.arange(4), n + 1); sxs = np.array([1, -1, -1, 1])[qi]; sys_ = np.array([1, 1, -1, -1])[qi]
    szs = np.r_[np.full(n + 1, -1), np.full(n + 1, 1)]
    C = np.stack([np.broadcast_to((sxs * (sx - r))[:, None], U.shape), np.broadcast_to((sys_ * (sy - r))[:, None], U.shape),
                  np.broadcast_to((szs * (sz - r))[None, :], U.shape)], -1)
    P = C + r * d
    p = grid(P, mat, node, name, closed_u=True, crease=50.0)
    return xform(p, R=R, t=origin)


def disc(r, mat, node='Details', name='', n=24, origin=(0, 0, 0), R=None, r_in=0.0):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring = np.stack([r * np.cos(a), r * np.sin(a), np.zeros(n)], -1)
    if r_in > 0:
        ring2 = np.stack([r_in * np.cos(a), r_in * np.sin(a), np.zeros(n)], -1)
        V = np.concatenate([ring, ring2]); i = np.arange(n); j = (i + 1) % n
        T = np.concatenate([np.stack([i, j, i + n], -1), np.stack([j, j + n, i + n], -1)])
    else:
        V = np.concatenate([ring, [[0, 0, 0]]]); i = np.arange(n)
        T = np.stack([i, (i + 1) % n, np.full(n, n)], -1)
    return xform(mk(V, T, mat, node, name), R=R, t=origin)


def skin_curve(chart, pts2, h=0.012, offset=0.0):
    """3D points and normals of a curve given in chart coordinates on the body skin"""
    from skin import dense
    q = dense(np.asarray(pts2, float), h)
    P = chart.to3d(q); N = surf.normal(P)
    return P + N * offset, N


def skin_sweep(chart, pts2, profile, mat, node='Details', name='', h=0.012, offset=0.0, closed_path=False, **kw):
    P, N = skin_curve(chart, pts2, h, offset)
    if closed_path and np.linalg.norm(P[0] - P[-1]) < 1e-6:
        P = P[:-1]; N = N[:-1]
    return sweep(P, profile, mat, node, name, normals=N, closed_path=closed_path, **kw)


def half_round(w, hgt, n=6, base=0.0):
    """open-bottomed D profile: width w, height hgt above v=base (closed polygon incl. flat base)"""
    a = np.linspace(0, np.pi, n)
    return np.stack([w / 2 * np.cos(a), base + hgt * np.sin(a)], -1)


def ring_sweep(chart, ring2, profile, mat, node='Details', name='', h=0.015, offset=0.0, crease=40.0):
    """sweep an open profile round a closed curve on the skin. profile (u, v): +u points towards the inside of
    the ring, +v along the outward skin normal; the surface faces outwards / towards the ring centre."""
    from skin import dense
    ring2 = np.asarray(ring2, float)
    if np.linalg.norm(ring2[0] - ring2[-1]) > 1e-9:
        ring2 = np.concatenate([ring2, ring2[:1]])
    q = dense(ring2, h)[:-1]
    P = chart.to3d(q); N = surf.normal(P); P = P + N * offset
    tan = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0))
    B = np.cross(tan, N)
    c = P.mean(0)
    inward = ((c - P) * B).sum(1).mean() > 0
    pr = np.asarray(profile, float).copy()
    if not inward:
        pr[:, 0] *= -1
    return sweep(P, pr, mat, node, name, normals=N, closed_path=True, closed_profile=False, caps=False, crease=crease, flip=inward)
