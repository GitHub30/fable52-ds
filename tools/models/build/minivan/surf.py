"""Implicit outer skin of the minivan body (numpy only).

Model frame M (metres): x from the nose (0) to the tail (L), y lateral with +y = vehicle RIGHT
(driver side, RHD) and -y = vehicle left, z up from the ground.

The skin is the zero set of F(p): a rounded intersection of four height fields
  top   z <= Zt(x,y)      side |y| <= Ys(x,z)      front x >= Xf(y,z)      rear x <= Xr(y,z)
Charts map 2D view coordinates onto that skin by root finding along rays.
"""
import numpy as np

L = 4.995
W = 1.850
HW = W / 2
WB = 3.000
FO = 0.950
XF = FO            # front axle x
XR = FO + WB       # rear axle x
TRACK_F = 1.600
TRACK_R = 1.610
WHEEL_R = 0.364
TYRE_W = 0.225
ARCH_R = 0.415
Z_ROCKER = 0.205


class Spline:
    """C2 natural cubic spline with linear extrapolation."""

    def __init__(self, pts):
        pts = np.asarray(pts, float)
        self.x = pts[:, 0]; self.y = pts[:, 1]
        n = len(self.x); h = np.diff(self.x)
        A = np.zeros((n, n)); b = np.zeros(n)
        A[0, 0] = 1; A[-1, -1] = 1
        for i in range(1, n - 1):
            A[i, i - 1] = h[i - 1]; A[i, i] = 2 * (h[i - 1] + h[i]); A[i, i + 1] = h[i]
            b[i] = 6 * ((self.y[i + 1] - self.y[i]) / h[i] - (self.y[i] - self.y[i - 1]) / h[i - 1])
        self.m = np.linalg.solve(A, b); self.h = h
        self.s0 = (self.y[1] - self.y[0]) / h[0] - h[0] * (2 * self.m[0] + self.m[1]) / 6
        self.s1 = (self.y[-1] - self.y[-2]) / h[-1] + h[-1] * (self.m[-2] + 2 * self.m[-1]) / 6

    def __call__(self, t):
        t = np.asarray(t, float)
        i = np.clip(np.searchsorted(self.x, t) - 1, 0, len(self.x) - 2)
        h = self.h[i]; a = (self.x[i + 1] - t) / h; b = (t - self.x[i]) / h
        v = a * self.y[i] + b * self.y[i + 1] + ((a ** 3 - a) * self.m[i] + (b ** 3 - b) * self.m[i + 1]) * h * h / 6
        v = np.where(t < self.x[0], self.y[0] + self.s0 * (t - self.x[0]), v)
        v = np.where(t > self.x[-1], self.y[-1] + self.s1 * (t - self.x[-1]), v)
        return v


def sstep(t, a, b):
    """C2 smoothstep from 0 at a to 1 at b."""
    u = np.clip((np.asarray(t, float) - a) / (b - a), 0, 1)
    return u * u * u * (u * (6 * u - 15) + 10)


def smin(a, b, k):
    m = np.minimum(a, b)
    return m - k * np.log(np.exp(-(a - m) / k) + np.exp(-(b - m) / k))


def smax(a, b, k):
    return -smin(-a, -b, k)


def bump(t, c, w):
    return np.exp(-((np.asarray(t, float) - c) / w) ** 2)


def superell(u, n):
    u = np.clip(np.abs(u), 0, 0.99995)
    return 1 - (1 - u ** n) ** (1 / n)


# ----------------------------------------------------------------------------- top
_bonnet = Spline([(-0.2, 0.965), (0.0, 1.040), (0.06, 1.066), (0.2, 1.118), (0.4, 1.182), (0.62, 1.240),
                  (0.9, 1.290), (1.5, 1.340)])
_wscreen = Spline([(0.45, 1.085), (0.60, 1.200), (0.67, 1.250), (0.9, 1.395), (1.2, 1.560), (1.5, 1.700),
                   (1.77, 1.812), (2.0, 1.895), (2.4, 2.020)])
_roof = Spline([(1.2, 1.846), (1.7, 1.866), (2.3, 1.880), (2.9, 1.886), (3.5, 1.881), (4.1, 1.867),
                (4.6, 1.848), (5.0, 1.828), (5.3, 1.812)])


def ws_plan(y):
    """rearward plan offset of the windscreen away from the centreline"""
    return 0.205 * (np.abs(y) / 0.75) ** 2.3


def top_z(x, y):
    ay = np.abs(y)
    zb = _bonnet(x) - 0.046 * (ay / 0.8) ** 2.6 + 0.006 * bump(ay, 0.50, 0.10) * sstep(x, 0.02, 0.25)
    zw = _wscreen(x - ws_plan(y)) - 0.012 * (ay / 0.75) ** 2
    zr = _roof(x) - 0.042 * (ay / 0.70) ** 2.4
    zg = smin(zw, zr, 0.022)
    return np.maximum(zb, zg)


# ----------------------------------------------------------------------------- side
_sect = Spline([(0.00, 0.872), (0.20, 0.892), (0.35, 0.906), (0.60, 0.919), (0.85, 0.925), (1.05, 0.921),
                (1.20, 0.908), (1.27, 0.896), (1.40, 0.856), (1.60, 0.787), (1.76, 0.730), (1.95, 0.660)])


def side_y(x, z):
    y = _sect(z)
    # plan taper of the lower body, front and rear
    y = y - 0.030 * sstep(1.25 - x, 0.0, 1.25) ** 1.3
    y = y - 0.070 * sstep(x, 3.75, 5.05) ** 1.25
    # glasshouse narrows towards the front and the tail
    up = sstep(z, 1.18, 1.55)
    y = y - up * (0.060 * sstep(2.6 - x, 0.0, 1.9) + 0.045 * sstep(x, 3.4, 4.9))
    # wheel arch flares
    for xc in (XF, XR):
        r = np.sqrt((x - xc) ** 2 + (z - WHEEL_R) ** 2)
        y = y + 0.011 * bump(r, 0.455, 0.075) * (1 - sstep(z, 0.80, 1.02))
    # front shoulder crease from the headlamp tip into the front door
    zl = 1.045 + 0.012 * sstep(x, 0.5, 1.9)
    y = y - 0.016 * sstep(z, zl - 0.004, zl + 0.045) * (1 - sstep(z, zl + 0.05, zl + 0.20)) * (1 - sstep(x, 1.0, 2.3))
    # rear shoulder (hip) line from the tail lamp tip forward
    zr = 1.255 - 0.035 * sstep(4.45 - x, 0.0, 1.2)
    y = y + 0.010 * (1 - sstep(z, zr - 0.035, zr + 0.004)) * sstep(z, zr - 0.30, zr - 0.05) * sstep(x, 3.2, 4.1)
    # door scallop: shallow concavity sweeping down from the front door to the sill
    zd = 0.98 - 0.42 * sstep(x, 1.35, 2.75) + 0.10 * sstep(x, 2.9, 3.9)
    y = y - 0.013 * bump(z, zd - 0.12, 0.16) * sstep(x, 1.2, 1.9) * (1 - sstep(x, 3.2, 3.75))
    # rocker step
    y = y + 0.008 * (1 - sstep(z, 0.30, 0.36)) * sstep(x, 1.45, 1.7) * (1 - sstep(x, 3.3, 3.5))
    return y - 0.0105        # overall width 1.850 is reached at the wheel-arch flares


# ----------------------------------------------------------------------------- front
_fx = Spline([(0.10, 0.100), (0.18, 0.050), (0.25, 0.022), (0.33, 0.006), (0.45, 0.000), (0.80, 0.000),
              (0.95, 0.008), (1.04, 0.028), (1.12, 0.062), (1.30, 0.160)])


def front_x(y, z):
    ay = np.abs(y)
    n = 3.1
    plan = 0.62 * superell(ay / 0.945, n)
    # the corners above the lamps are swept back more than the bumper
    plan = plan * (1.0 + 0.18 * sstep(z, 0.85, 1.05))
    return _fx(z) + plan


# ----------------------------------------------------------------------------- rear
_rx = Spline([(0.10, 4.880), (0.20, 4.945), (0.28, 4.978), (0.40, 4.995), (0.60, 4.995), (0.69, 4.990),
              (0.75, 4.972), (0.82, 4.964), (1.00, 4.957), (1.20, 4.943), (1.30, 4.931), (1.36, 4.916),
              (1.42, 4.888), (1.60, 4.795), (1.78, 4.700), (2.00, 4.585)])


def rear_x(y, z):
    ay = np.abs(y)
    up = sstep(z, 1.28, 1.42)
    plan = (0.42 + 0.22 * up) * superell(ay / 0.955, 3.9 - 0.6 * up) + 0.030 * (ay / 0.7) ** 2
    return _rx(z) - plan


# ----------------------------------------------------------------------------- blend
def fillet_r(x, y, z):
    ay = np.abs(y)
    r = 0.045 + 0.060 * sstep(z, 1.45, 1.75)                       # roof rail
    r = r + 0.022 * (1 - sstep(z, 0.98, 1.10)) * sstep(ay, 0.55, 0.80) * (1 - sstep(x, 0.6, 1.0))   # front corners
    r = r + 0.045 * (1 - sstep(z, 1.25, 1.40)) * sstep(ay, 0.60, 0.80) * sstep(x, 4.3, 4.7)         # rear corners
    r = r - 0.012 * (1 - sstep(ay, 0.45, 0.70)) * (1 - sstep(x, 0.2, 0.5))                          # crisp bonnet lip
    return r


def F(p):
    """implicit function, negative inside the body"""
    p = np.asarray(p, float)
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    r = fillet_r(x, y, z)
    gt = z - top_z(x, y)
    gs = np.abs(y) - side_y(x, z)
    gf = front_x(y, z) - x
    gr = x - rear_x(y, z)
    a = np.maximum(gt + r, 0); b = np.maximum(gs + r, 0); c = np.maximum(gf + r, 0); d = np.maximum(gr + r, 0)
    out = np.sqrt(a * a + b * b + c * c + d * d) - r
    inside = np.maximum(np.maximum(gt, gs), np.maximum(gf, gr))
    return np.where(out > -r + 1e-9, out, inside)


def normal(p, h=4e-4):
    p = np.asarray(p, float)
    g = np.empty_like(p)
    for i in range(3):
        d = np.zeros(3); d[i] = h
        g[..., i] = F(p + d) - F(p - d)
    n = np.linalg.norm(g, axis=-1, keepdims=True)
    return g / np.maximum(n, 1e-12)


def raycast(o, d, t0, t1, iters=46):
    """first... the single root of F along o + t d between t0 (inside) and t1 (outside)"""
    o = np.asarray(o, float); d = np.asarray(d, float)
    lo = np.full(o.shape[:-1], t0, float); hi = np.full(o.shape[:-1], t1, float)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        f = F(o + mid[..., None] * d)
        ins = f < 0
        lo = np.where(ins, mid, lo); hi = np.where(ins, hi, mid)
    t = 0.5 * (lo + hi)
    return o + t[..., None] * d


def project(p, iters=6):
    """pull points that are near the skin onto it along the gradient"""
    p = np.array(p, float)
    for _ in range(iters):
        f = F(p); n = normal(p)
        p = p - f[..., None] * n
    return p


# ----------------------------------------------------------------------------- charts
class SideChart:
    """(x, z) -> skin, orthographic along y; sign=+1 right side, -1 left side"""
    name = 'side'

    def __init__(self, sign=1.0):
        self.sign = sign

    def to3d(self, uv):
        uv = np.asarray(uv, float)
        o = np.stack([uv[..., 0], np.zeros_like(uv[..., 0]), uv[..., 1]], -1)
        d = np.zeros_like(o); d[..., 1] = self.sign
        return raycast(o, d, 0.0, 1.3)

    def to2d(self, p):
        p = np.asarray(p, float)
        return np.stack([p[..., 0], p[..., 2]], -1)


class TopChart:
    """(x, y) -> skin, orthographic along z"""
    name = 'top'

    def to3d(self, uv):
        uv = np.asarray(uv, float)
        o = np.stack([uv[..., 0], uv[..., 1], np.full_like(uv[..., 0], 0.6)], -1)
        d = np.zeros_like(o); d[..., 2] = 1.0
        return raycast(o, d, 0.0, 1.8)

    def to2d(self, p):
        p = np.asarray(p, float)
        return np.stack([p[..., 0], p[..., 1]], -1)


class CylChart:
    """(s, z) -> skin along horizontal rays from the vertical axis (xa, 0); s = Rref * phi.
    front=True looks towards the nose, else towards the tail. s > 0 is +y (right side)."""

    def __init__(self, xa, front, rref=1.0, tilt=0.0):
        self.xa = xa; self.front = front; self.rref = rref; self.el = np.radians(tilt)
        self.name = 'front' if front else 'rear'

    def dirs(self, s):
        phi = np.asarray(s, float) / self.rref
        sx = -1.0 if self.front else 1.0
        ce, se = np.cos(self.el), np.sin(self.el)
        return np.stack([sx * np.cos(phi) * ce, np.sin(phi) * ce, np.full_like(phi, se)], -1)

    def to3d(self, uv):
        uv = np.asarray(uv, float)
        o = np.stack([np.full_like(uv[..., 0], self.xa), np.zeros_like(uv[..., 0]), uv[..., 1] / np.cos(self.el)], -1)
        return raycast(o, self.dirs(uv[..., 0]), 0.0, 3.5)

    def to2d(self, p):
        p = np.asarray(p, float)
        dx = (self.xa - p[..., 0]) if self.front else (p[..., 0] - self.xa)
        rho = np.hypot(dx, p[..., 1])
        zc = p[..., 2] - rho * np.tan(self.el)
        return np.stack([self.rref * np.arctan2(p[..., 1], dx), zc * np.cos(self.el)], -1)


class FrontOrtho:
    """(y, z) -> skin, orthographic along x from the front (front=True) or the rear"""

    def __init__(self, front=True):
        self.front = front; self.name = 'fo' if front else 'ro'

    def to3d(self, uv):
        uv = np.asarray(uv, float)
        o = np.stack([np.full_like(uv[..., 0], 2.5), uv[..., 0], uv[..., 1]], -1)
        d = np.zeros_like(o); d[..., 0] = -1.0 if self.front else 1.0
        return raycast(o, d, 0.0, 2.8)

    def to2d(self, p):
        p = np.asarray(p, float)
        return np.stack([p[..., 1], p[..., 2]], -1)


SIDE_R = SideChart(1.0)
SIDE_L = SideChart(-1.0)
TOP = TopChart()
FRONT = CylChart(1.60, True)
REAR = CylChart(3.45, False)
FRONT_UP = CylChart(1.60, True, tilt=35.0)
REAR_UP = CylChart(3.45, False, tilt=40.0)
FO_ = FrontOrtho(True)
RO_ = FrontOrtho(False)


class ObliqueChart:
    """(x, w) -> skin along rays tilted `ang` degrees above horizontal, for the roof-rail and fender-top
    fillets. Rays start on the plane |y| = 0.3 at height zc = w / cos(ang)."""

    def __init__(self, ang=40.0, sign=1.0, y0=0.3):
        self.a = np.radians(ang); self.sign = sign; self.y0 = y0; self.name = 'obl'

    def to3d(self, uv):
        uv = np.asarray(uv, float)
        zc = uv[..., 1] / np.cos(self.a)
        o = np.stack([uv[..., 0], np.full_like(zc, self.sign * self.y0), zc], -1)
        d = np.zeros_like(o); d[..., 1] = self.sign * np.cos(self.a); d[..., 2] = np.sin(self.a)
        return raycast(o, d, 0.0, 1.6)

    def to2d(self, p):
        p = np.asarray(p, float)
        zc = p[..., 2] - (np.abs(p[..., 1]) - self.y0) * np.tan(self.a)
        return np.stack([p[..., 0], zc * np.cos(self.a)], -1)


OBL_R = ObliqueChart(40.0, 1.0)
OBL_L = ObliqueChart(40.0, -1.0)
