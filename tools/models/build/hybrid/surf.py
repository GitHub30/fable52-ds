"""Analytic body surface of the hybrid liftback.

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

XT, XR = 2.30, -2.30          # nose tip / tail tip
L_END, P_END = 0.45, 3.0
A_END = P_END * L_END / ((XT - XR - 2 * L_END) + 2 * P_END * L_END)
SL_MID = P_END * L_END / A_END
NU = 6001
UG = np.linspace(0.0, 1.0, NU)

X_FA, X_RA = 1.32, -1.43      # axles
R_WHEEL = 0.339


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
class Design:
    """All numbers that define the shape.  Edit here."""

    # --- plan outline (max half width).  Ends are given as (y, distance behind the tip).
    nose_plan = [(0, 0), (0.15, 0.004), (0.30, 0.020), (0.45, 0.066), (0.56, 0.124), (0.70, 0.235),
                 (0.79, 0.345), (0.84, 0.45), (0.868, 0.56), (0.882, 0.68)]
    tail_plan = [(0, 0), (0.20, 0.003), (0.40, 0.016), (0.55, 0.050), (0.65, 0.100), (0.74, 0.185),
                 (0.80, 0.275), (0.845, 0.40), (0.870, 0.55), (0.882, 0.72)]
    w_mid = [(-1.58, 0.882), (-1.2, 0.888), (-0.5, 0.886), (0.5, 0.884), (1.2, 0.888), (1.62, 0.882)]

    # --- centreline top profile.  Ends as (z, distance behind the tip) for the rolled edges.
    nose_top = [(0.700, 0.0), (0.712, 0.004), (0.724, 0.014), (0.736, 0.030), (0.747, 0.05),
                (0.776, 0.10), (0.800, 0.15), (0.821, 0.20), (0.857, 0.30), (0.890, 0.40)]
    tail_top = [(1.089, 0.0), (1.095, 0.05), (1.101, 0.10), (1.113, 0.15), (1.126, 0.20),
                (1.139, 0.25), (1.153, 0.30), (1.181, 0.40)]
    zt_mid = [(-1.9, 1.181), (-1.8, 1.210), (-1.7, 1.239), (-1.6, 1.267), (-1.5, 1.292),
              (-1.4, 1.318), (-1.3, 1.341), (-1.2, 1.363), (-1.1, 1.382), (-1.0, 1.397), (-0.9, 1.409),
              (-0.8, 1.419), (-0.7, 1.425), (-0.6, 1.429), (-0.5, 1.430), (-0.4, 1.429), (-0.3, 1.426),
              (-0.2, 1.420), (-0.1, 1.411), (0.0, 1.400), (0.1, 1.385), (0.2, 1.366), (0.3, 1.340),
              (0.4, 1.309), (0.5, 1.277), (0.6, 1.243), (0.7, 1.206), (0.8, 1.168), (0.9, 1.127),
              (1.0, 1.086), (1.1, 1.046), (1.2, 1.012), (1.27, 0.998), (1.34, 0.989), (1.5, 0.970),
              (1.6, 0.957), (1.7, 0.938), (1.8, 0.915), (1.9, 0.890)]

    zb = [(-2.30, 0.31), (-2.2, 0.30), (-2.0, 0.275), (-1.85, 0.25), (-1.6, 0.205), (-1.2, 0.185),
          (1.0, 0.185), (1.7, 0.195), (2.0, 0.205), (2.2, 0.222), (2.3, 0.235)]
    fb = [(-2.3, 0.93), (-1.9, 0.94), (-1.0, 0.955), (1.0, 0.955), (1.9, 0.95), (2.3, 0.95)]
    dl = [(-2.3, 0.10), (0, 0.10), (2.3, 0.08)]
    fl = [(-2.3, 0.975), (-1.0, 0.985), (2.3, 0.985)]
    zm = [(-2.3, 0.62), (-2.0, 0.64), (-1.43, 0.66), (0, 0.62), (1.32, 0.60), (2.0, 0.52), (2.3, 0.49)]
    fh = [(-2.3, 0.97), (-1.6, 0.975), (0, 0.985), (2.3, 0.985)]
    zh = [(-2.3, 0.90), (-2.1, 0.93), (-1.6, 0.97), (-1.0, 0.93), (0, 0.88), (1.0, 0.85), (1.5, 0.82),
          (2.0, 0.71), (2.2, 0.62), (2.3, 0.60)]
    zB = [(-2.3, 1.045), (-2.2, 1.06), (-2.0, 1.10), (-1.49, 1.145), (-1.0, 1.115), (-0.5, 1.085),
          (0, 1.055), (0.5, 1.02), (1.02, 1.00), (1.32, 0.955), (1.7, 0.88), (2.0, 0.80), (2.2, 0.715),
          (2.3, 0.675)]
    fB = [(-2.3, 0.94), (-2.1, 0.92), (-1.8, 0.86), (-1.49, 0.80), (-1.0, 0.82), (-0.5, 0.845),
          (0, 0.86), (0.5, 0.875), (1.02, 0.89), (1.32, 0.90), (1.7, 0.92), (2.0, 0.93), (2.3, 0.94)]
    fR = [(-2.3, 0.90), (-2.2, 0.86), (-2.0, 0.72), (-1.8, 0.66), (-1.3, 0.655), (-1.0, 0.675),
          (-0.5, 0.695), (0, 0.71), (0.26, 0.725), (0.7, 0.775), (1.25, 0.835), (1.7, 0.86), (2.0, 0.86),
          (2.3, 0.86)]
    dR = [(-2.3, 0.012), (-2.2, 0.018), (-2.0, 0.03), (-1.3, 0.036), (-0.5, 0.038), (0.26, 0.04),
          (0.7, 0.042), (1.25, 0.04), (1.7, 0.03), (2.0, 0.025), (2.3, 0.012)]
    # corner radii (m) of the section polygon
    rL = [(-2.3, 0.05), (2.3, 0.05)]
    rM = [(-2.3, 0.25), (2.3, 0.25)]
    rH = [(-2.3, 0.07), (2.3, 0.07)]
    rB = [(-2.3, 0.06), (2.3, 0.06)]
    rR = [(-2.3, 0.012), (-2.1, 0.02), (-1.3, 0.045), (0.26, 0.05), (1.25, 0.05), (1.7, 0.05), (2.3, 0.04)]
    rC = [(-2.3, 0.30), (2.3, 0.30)]

    # --- warps: lean of the nose / tail faces as x-shift by height
    nose_lean = [(0.15, -0.085), (0.20, -0.07), (0.25, -0.045), (0.33, -0.020), (0.42, -0.004), (0.49, 0.0),
                 (0.56, -0.004), (0.62, -0.018), (0.66, -0.030), (0.70, -0.045), (0.72, -0.05), (1.6, -0.05)]
    nose_fade = 0.55
    tail_lean = [(0.20, 0.16), (0.27, 0.10), (0.30, 0.05), (0.345, 0.016), (0.50, 0.012), (0.57, 0.008),
                 (0.618, 0.0), (0.666, 0.002), (0.69, 0.030), (0.715, 0.048), (0.80, 0.055), (0.897, 0.060),
                 (0.94, 0.052), (0.984, 0.050), (1.02, 0.055), (1.055, 0.057), (1.089, 0.048), (1.6, 0.048)]
    tail_fade = 0.40
    # body-side sculpting (side view)
    scallop = [(-1.05, 0.56), (-0.6, 0.485), (-0.2, 0.42), (0.3, 0.345), (0.9, 0.275)]   # crease line z(x)
    scallop_k = 0.32
    sill_top = 0.262
    arch_flare = 0.003
    smooth_sig = 14.0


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
        zB = np.minimum(zB, zR - 0.004); zh = np.minimum(zh, zB - 0.004); zm = np.minimum(zm, zh - 0.02)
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
            Q[:, 1] += D.arch_flare * np.exp(-0.5 * ((r - 0.405) / 0.045) ** 2) * side * smoothstep(0.16, 0.26, z)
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
