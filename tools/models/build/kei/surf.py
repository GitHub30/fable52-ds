"""Analytic body surface of the kei super-height wagon.

Car coordinates: x forward, y left, z up, origin on the ground under the middle of the car.
The outer skin (left half, y >= 0) is one sheet  S(u, s):
  u in [0,1] runs rear -> front (stations of constant *unwarped* x, power-law spacing at both ends),
  s in [0,1] runs from the lower body edge up the side and over the top to the centreline.
Each station is a uniform cubic B-spline of a control polygon
  P0 bottom edge, L lower flank, M max width, H shoulder, B belt, R roof rail, C crown, T centre top
whose vertices are smooth functions of x (the car's character lines).  Space warps then add the
lean of the nose and tail faces and the body-side sculpting.
"""
import numpy as np

XT, XR = 1.6975, -1.6975      # nose tip / tail tip  (length 3.395)
L_END, P_END = 0.32, 3.0
A_END = P_END * L_END / ((XT - XR - 2 * L_END) + 2 * P_END * L_END)
SL_MID = P_END * L_END / A_END
NU = 6001
UG = np.linspace(0.0, 1.0, NU)

X_FA, X_RA = 1.2575, -1.2625  # axles (wheelbase 2.52, front overhang 0.44)
R_WHEEL = 0.277


def x_of_u(u):
    u = np.asarray(u, dtype=np.float64)
    x = XR + L_END + (u - A_END) * SL_MID
    lo = u < A_END
    hi = u > 1 - A_END
    x = np.where(lo, XR + L_END * (np.clip(u, 0, None) / A_END) ** P_END, x)
    x = np.where(hi, XT - L_END * (np.clip(1 - u, 0, None) / A_END) ** P_END, x)
    return x


def u_of_x(x):
    x = np.asarray(x, dtype=np.float64)
    u = A_END + (x - XR - L_END) / SL_MID
    lo = x < XR + L_END
    hi = x > XT - L_END
    u = np.where(lo, A_END * (np.clip(x - XR, 0, None) / L_END) ** (1 / P_END), u)
    u = np.where(hi, 1 - A_END * (np.clip(XT - x, 0, None) / L_END) ** (1 / P_END), u)
    return u


XG = x_of_u(UG)


# ----------------------------------------------------------------------------- 1D helpers
def pchip(xk, yk, x):
    """Monotone cubic Hermite interpolation (Fritsch-Carlson), constant extrapolation."""
    xk = np.asarray(xk, float); yk = np.asarray(yk, float)
    h = np.diff(xk); d = np.diff(yk) / h
    m = np.zeros_like(yk)
    for i in range(1, len(xk) - 1):
        if d[i - 1] * d[i] > 0:
            w1 = 2 * h[i] + h[i - 1]; w2 = h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    m[0] = d[0]; m[-1] = d[-1]
    x = np.asarray(x, float)
    xc = np.clip(x, xk[0], xk[-1])
    i = np.clip(np.searchsorted(xk, xc) - 1, 0, len(xk) - 2)
    t = (xc - xk[i]) / h[i]
    h00 = 2 * t**3 - 3 * t**2 + 1; h10 = t**3 - 2 * t**2 + t
    h01 = -2 * t**3 + 3 * t**2; h11 = t**3 - t**2
    return h00 * yk[i] + h10 * h[i] * m[i] + h01 * yk[i + 1] + h11 * h[i] * m[i + 1]


def keys(pts, x=None):
    """PCHIP through (x, v) key points evaluated on the station grid (or on x)."""
    p = np.asarray(sorted(pts), float)
    return pchip(p[:, 0], p[:, 1], XG if x is None else x)


def smooth(t, sig, parity=+1):
    """Gaussian smoothing along the station table; parity -1 = odd reflection about the tips."""
    n = int(4 * sig)
    k = np.exp(-0.5 * (np.arange(-n, n + 1) / sig) ** 2); k /= k.sum()
    lo = parity * t[n:0:-1] + (0 if parity > 0 else 2 * t[0] * 0)
    hi = parity * t[-2:-n - 2:-1]
    if parity < 0:
        lo = 2 * t[0] - t[n:0:-1]; hi = 2 * t[-1] - t[-2:-n - 2:-1]
    return np.convolve(np.concatenate([lo, t, hi]), k, mode='valid')


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bump(x, c, w):
    return np.exp(-0.5 * ((np.asarray(x, float) - c) / w) ** 2)


# ----------------------------------------------------------------------------- design
def _se(t, n):
    t = np.clip(t, 0, 1)
    return (1 - (1 - t) ** n) ** (1 / n)


def _plan_keys(W, L, n, m=48):
    """Superellipse plan corner sampled densely: (y, dn) pairs."""
    dn = L * (np.linspace(0, 1, m) ** 2)
    return [(float(W * _se(d / L, n)), float(d)) for d in dn]


def _top_keys(z0, a, L, n, b, Lb, dmax, m=60):
    """Rolled top edge: superellipse roll of height a over L plus an exponential rise b over Lb."""
    dn = dmax * (np.linspace(0, 1, m) ** 2)
    return [(float(z0 + a * _se(d / L, n) + b * (1 - np.exp(-d / Lb))), float(d)) for d in dn]


class Design:
    """All numbers that define the shape of the kei super-height wagon.  Edit here."""

    # --- plan outline (max half width).  Ends are given as (y, distance behind the tip).
    nose_plan = _plan_keys(0.7375, 0.24, 2.6)
    tail_plan = _plan_keys(0.7375, 0.20, 2.8)
    w_mid = [(-1.45, 0.7375), (0.0, 0.7375), (1.45, 0.7375)]

    # --- centreline top profile.  Ends as (z, distance behind the tip) for the rolled edges.
    nose_top = _top_keys(0.955, 0.085, 0.085, 2.2, 0.11, 0.25, 0.40)
    tail_top = _top_keys(1.660, 0.085, 0.060, 2.2, 0.02, 0.10, 0.14)
    zt_mid = [(-1.56, 1.757), (-1.45, 1.762), (-1.3, 1.768), (-1.0, 1.776), (-0.6, 1.780), (-0.2, 1.780),
              (0.1, 1.777), (0.3, 1.771), (0.45, 1.762), (0.56, 1.750), (0.64, 1.735), (0.70, 1.712),
              (0.76, 1.675), (0.82, 1.610), (0.90, 1.505), (1.00, 1.365), (1.08, 1.245), (1.14, 1.165),
              (1.18, 1.135), (1.22, 1.130), (1.30, 1.128), (1.40, 1.115)]

    zb = [(-1.6975, 0.250), (-1.60, 0.235), (-1.50, 0.215), (-1.35, 0.190), (-1.0, 0.178), (1.0, 0.178),
          (1.40, 0.195), (1.55, 0.215), (1.6975, 0.240)]
    fb = [(-1.7, 0.93), (1.7, 0.93)]
    dl = [(-1.7, 0.075), (1.7, 0.075)]
    fl = [(-1.7, 0.985), (1.7, 0.985)]
    zm = [(-1.7, 0.55), (1.7, 0.55)]
    fh = [(-1.7, 0.999), (1.7, 0.999)]
    zh = [(-1.7, 1.03), (-1.0, 1.06), (0.95, 1.06), (1.10, 1.02), (1.22, 0.93), (1.7, 0.92)]
    zB = [(-1.7, 1.14), (-1.0, 1.138), (0.0, 1.135), (1.0, 1.133), (1.07, 1.118), (1.13, 1.07),
          (1.19, 1.012), (1.25, 0.995), (1.7, 0.985)]
    fB = [(-1.7, 0.975), (-1.0, 0.973), (0.95, 0.973), (1.10, 0.982), (1.22, 0.990), (1.7, 0.990)]
    fR = [(-1.7, 0.84), (-1.45, 0.83), (0.5, 0.825), (0.72, 0.84), (0.95, 0.905), (1.10, 0.93), (1.18, 0.955),
          (1.30, 0.957), (1.7, 0.957)]
    dR = [(-1.7, 0.035), (-1.45, 0.035), (0.5, 0.035), (0.75, 0.030), (0.95, 0.030), (1.12, 0.028),
          (1.20, 0.040), (1.7, 0.045)]
    # corner radii (m) of the section polygon
    rL = [(-1.7, 0.045), (1.7, 0.045)]
    rM = [(-1.7, 0.25), (1.7, 0.25)]
    rH = [(-1.7, 0.018), (0.95, 0.018), (1.15, 0.05), (1.7, 0.05)]
    rB = [(-1.7, 0.020), (1.0, 0.020), (1.20, 0.030), (1.7, 0.030)]
    rR = [(-1.7, 0.050), (0.6, 0.050), (0.8, 0.035), (1.1, 0.03), (1.25, 0.045), (1.7, 0.045)]
    rC = [(-1.7, 0.30), (1.7, 0.30)]

    # --- warps: lean of the nose / tail faces as x-shift by height
    nose_lean = [(0.15, -0.080), (0.20, -0.050), (0.24, -0.020), (0.28, -0.006), (0.33, 0.0), (1.6, 0.0)]
    nose_fade = 0.30
    tail_lean = [(0.15, 0.10), (0.22, 0.045), (0.27, 0.015), (0.32, 0.003), (0.40, 0.0), (0.60, 0.0), (0.80, 0.004), (1.80, 0.040)]
    tail_fade = 0.25
    # body-side sculpting (side view) - not used on the kei
    scallop = [(-1.05, 0.56), (-0.6, 0.485), (-0.2, 0.42), (0.3, 0.345), (0.9, 0.275)]
    scallop_k = 0.0
    sill_top = 0.262
    arch_flare = 0.0
    smooth_sig = 10.0


def _inv(pairs, dn):
    """pairs (v, dn) monotone in both -> v(dn) by dense inverse interpolation of a PCHIP dn(v)."""
    p = np.asarray(pairs, float)
    v = np.linspace(p[0, 0], p[-1, 0], 4000)
    d = pchip(p[:, 0], p[:, 1], v)
    # make the start of dn(v) flat (even function / vertical tangent of v(dn)) – enforce monotone
    d = np.maximum.accumulate(d)
    return np.interp(dn, d, v)


class Surface:
    S_L, S_M, S_H, S_B, S_R, S_C = (j / 7.0 for j in range(1, 7))

    def __init__(self, D=Design):
        self.D = D
        sg = D.smooth_sig
        dn_n = XT - XG; dn_t = XG - XR
        # plan
        w_mid = keys(D.w_mid)
        jn = D.nose_plan[-1][1]; jt = D.tail_plan[-1][1]
        w = np.where(dn_n < jn, _inv(D.nose_plan, dn_n), w_mid)
        w = np.where(dn_t < jt, _inv(D.tail_plan, dn_t), w)
        self.w = smooth(w, sg, -1)
        self.w[0] = 0.0; self.w[-1] = 0.0
        self.w = np.maximum(self.w, 0)
        # top
        zt = keys(D.zt_mid)
        jn = D.nose_top[-1][1]; jt = D.tail_top[-1][1]
        zt = np.where(dn_n < jn, _inv(D.nose_top, dn_n), zt)
        zt = np.where(dn_t < jt, _inv(D.tail_top, dn_t), zt)
        self.zt = smooth(zt, sg)
        T = lambda name, par=+1: smooth(keys(getattr(D, name)), sg, par)
        self.zb = T('zb')
        zl = self.zb + T('dl'); zm = T('zm'); zh = T('zh'); zB = T('zB')
        zR = self.zt - T('dR')
        w_ = self.w
        yb = w_ * T('fb'); yl = w_ * T('fl'); yh = w_ * T('fh'); yB = w_ * T('fB'); yR = w_ * T('fR')
        # keep the ladder ordered in z
        smin = lambda a, b, k=0.012: -k * np.logaddexp(-a / k, -b / k)
        zB = smin(zB, zR - 0.035); zh = smin(zh, zB - 0.03); zm = smin(zm, zh - 0.05)
        zc = self.zt - 0.10 * (self.zt - zR)
        V = np.stack([np.stack([yb, self.zb], -1), np.stack([yl, zl], -1), np.stack([w_, zm], -1),
                      np.stack([yh, zh], -1), np.stack([yB, zB], -1), np.stack([yR, zR], -1),
                      np.stack([0.5 * yR, zc], -1), np.stack([0 * w_, self.zt], -1)], 1)   # (NU, 8, 2)
        self.V = V
        rad = [T('rL'), T('rM'), T('rH'), T('rB'), T('rR'), T('rC')]
        cps = [V[:, 0], V[:, 0], V[:, 0]]
        for j in range(1, 7):
            a = V[:, j] - V[:, j - 1]; b = V[:, j + 1] - V[:, j]
            la = np.linalg.norm(a, axis=1) + 1e-12; lb = np.linalg.norm(b, axis=1) + 1e-12
            ra = np.minimum(rad[j - 1], 0.48 * la); rb = np.minimum(rad[j - 1], 0.48 * lb)
            cps += [V[:, j] - a * (ra / la)[:, None], V[:, j], V[:, j] + b * (rb / lb)[:, None]]
        a = V[:, 7] - V[:, 6]; la = np.linalg.norm(a, axis=1) + 1e-12
        ra = np.minimum(0.30, 0.48 * la)
        tm = V[:, 7] - a * (ra / la)[:, None]
        cps += [tm, V[:, 7], tm * np.array([-1.0, 1.0])]
        self.CP = np.stack(cps, 1)                       # (NU, K, 2)
        self.K = self.CP.shape[1]; self.nseg = self.K - 3
        # normalise: max width == w, top == zt
        ss = np.linspace(0, 1, 421)
        ymax = np.zeros(NU); ztop = np.zeros(NU)
        for i0 in range(0, NU, 500):
            sl = slice(i0, min(i0 + 500, NU))
            yz = self._sec(self.CP[sl][:, None, :, :], ss[None, :])
            ymax[sl] = yz[..., 0].max(1); ztop[sl] = yz[:, -1, 1]
        ky = np.where(ymax > 1e-6, self.w / np.maximum(ymax, 1e-9), 1.0)
        ky = smooth(ky, sg)
        self.CP[..., 0] *= ky[:, None]
        self.CP[..., 1] += (self.zt - ztop)[:, None] * np.linspace(0, 1, self.K)[None, :] ** 4
        lean_n = np.asarray(D.nose_lean, float); lean_t = np.asarray(D.tail_lean, float)
        self._ln = lean_n; self._lt = lean_t
        self.extra_warps = []

    # --- section spline
    def _sec(self, cp, s):
        """cp (..., K, 2) broadcast against s (...) -> (..., 2)"""
        shp = np.broadcast_shapes(cp.shape[:-2], np.shape(s))
        f = np.broadcast_to(np.clip(s, 0, 1) * self.nseg, shp)
        i = np.clip(np.floor(f).astype(int), 0, self.nseg - 1)
        t = (f - i)[..., None]
        b0 = (1 - t) ** 3 / 6; b1 = (3 * t**3 - 6 * t**2 + 4) / 6
        b2 = (-3 * t**3 + 3 * t**2 + 3 * t + 1) / 6; b3 = t**3 / 6
        cpb = np.broadcast_to(cp, shp + cp.shape[-2:])
        g = lambda k: np.take_along_axis(cpb, (i + k)[..., None, None].repeat(2, -1), axis=-2)[..., 0, :]
        return b0 * g(0) + b1 * g(1) + b2 * g(2) + b3 * g(3)

    def _cp(self, u):
        f = np.clip(u, 0, 1) * (NU - 1)
        i = np.clip(np.floor(f).astype(int), 1, NU - 3)
        t = (f - i)[:, None, None]
        p0 = self.CP[i - 1]; p1 = self.CP[i]; p2 = self.CP[i + 1]; p3 = self.CP[i + 2]
        return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t**2
                      + (-p0 + 3 * p1 - 3 * p2 + p3) * t**3)

    def base(self, u, s):
        u = np.asarray(u, float).ravel(); s = np.asarray(s, float).ravel()
        yz = self._sec(self._cp(u), s)
        return np.stack([x_of_u(u), yz[:, 0], yz[:, 1]], -1)

    def warp(self, P):
        D = self.D
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        fn = 1 - smoothstep(0.0, D.nose_fade, XT - x)
        ft = 1 - smoothstep(0.0, D.tail_fade, x - XR)
        dx = fn * pchip(self._ln[:, 0], self._ln[:, 1], z) + ft * pchip(self._lt[:, 0], self._lt[:, 1], z)
        Q = P.copy(); Q[:, 0] = x + dx
        # lower-door scallop: below the crease the door tucks in; the sill below stands out again
        sc = np.asarray(D.scallop, float)
        zc = pchip(sc[:, 0], sc[:, 1], x)
        win = smoothstep(sc[0, 0] - 0.05, sc[0, 0] + 0.25, x) * (1 - smoothstep(sc[-1, 0] - 0.25, sc[-1, 0] + 0.02, x))
        t = (zc - z) / 0.03
        soft = 0.03 * np.where(t > 30, t, np.log1p(np.exp(np.minimum(t, 30))))      # softplus
        ledge = smoothstep(D.sill_top - 0.022, D.sill_top + 0.004, z)
        side = smoothstep(0.3, 0.6, y)
        Q[:, 1] = y - D.scallop_k * soft * win * ledge * side
        # wheel-arch flares
        for cx in (X_FA, X_RA):
            r = np.hypot(x - cx, z - R_WHEEL)
            Q[:, 1] += D.arch_flare * np.exp(-0.5 * ((r - 0.365) / 0.035) ** 2) * side * smoothstep(0.16, 0.26, z)
        for wf in self.extra_warps:
            Q = wf(Q, P)
        return Q

    def __call__(self, u, s):
        return self.warp(self.base(u, s))

    def normal(self, u, s, h=3e-4):
        u = np.asarray(u, float).ravel(); s = np.asarray(s, float).ravel()
        u0 = np.clip(u - h, 0, 1); u1 = np.clip(u + h, 0, 1)
        s0 = np.clip(s - h, 0, 1); s1 = np.clip(s + h, 0, 1)
        du = self(u1, s) - self(u0, s)
        ds = self(u, s1) - self(u, s0)
        n = np.cross(ds, du)          # outward
        ln = np.linalg.norm(n, axis=1, keepdims=True)
        n = n / np.maximum(ln, 1e-20)
        return n

    def grid(self, nu=400, ns=160):
        u = np.linspace(0, 1, nu); s = np.linspace(0, 1, ns)
        U, Sg = np.meshgrid(u, s, indexing='ij')
        return self(U.ravel(), Sg.ravel()).reshape(nu, ns, 3), U, Sg
