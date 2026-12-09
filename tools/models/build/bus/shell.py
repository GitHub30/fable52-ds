"""Bus shell geometry definitions: the wall surface wrapped around the plan perimeter, roof, openings.

Coordinates: station s = metres behind the front face (front bumper at s = 0), Blender Y = s + FRONT.
Perimeter parameter u: u = 0 at the front centre, increasing along the LEFT side (+X), UTOT at the rear centre;
negative u is the mirror image on the right side.
"""
import math, numpy as np
from lib import *

PI = math.pi
L = LENGTH
W0 = 1.237          # half width of the painted body sides (skirt protector reaches 1.245)
Z_TH = 1.25         # tumblehome starts above this height
ZB = 0.255          # bottom of the wall (skirt bottom)
Z_SK = 0.50         # top of the contrasting skirt band
ZSH = 2.70          # roof shoulder (top of the vertical wall)
RR = 0.165          # roof edge radius
ZT = ZSH + RR       # roof top 2.865
S_FA, S_RA = 2.30, 7.60     # axles
R_WHEEL = 0.48
ARCH_R = 0.575              # wheel arch opening radius
ARCH_ZC = 0.50              # arch centre height
Z_WIN0, Z_WIN1 = 1.275, 2.445   # window band (black) bottom / top

# front face centre station vs height (windscreen raked back a little)
_SFK = np.array([(0.20, 0.060), (0.40, 0.056), (0.62, 0.046), (0.90, 0.040), (1.08, 0.044), (1.40, 0.070), (2.33, 0.140),
                 (2.50, 0.150), (2.72, 0.163), (3.00, 0.165)])
_SFD = spline(_SFK, 8)
C_F = 0.050         # plan crown of the front face
S_SF = 0.340        # station where the straight side begins (end of the front corner radius)
_SRK = np.array([(0.20, 10.452), (0.60, 10.455), (1.20, 10.458), (1.70, 10.455), (2.45, 10.44), (2.72, 10.425), (3.0, 10.42)])
_SRD = spline(_SRK, 8)
C_R = 0.035
S_SR = 10.18
UF, UC = 1.0, 0.30
US0 = UF + UC
US1 = US0 + (S_SR - S_SF)
UTOT = US1 + UC + UF


def Wz(z):
    z = np.asarray(z, dtype=np.float64)
    t = np.clip((z - Z_TH) / (ZSH - Z_TH), 0.0, None)
    return W0 - 0.040 * t ** 1.3


def sF(z):
    return np.interp(z, _SFD[:, 0], _SFD[:, 1])


def sR(z):
    return np.interp(z, _SRD[:, 0], _SRD[:, 1])


def _corner(z, sface, crown, s_side):
    w = Wz(z)
    A1 = w - 0.2
    for _ in range(5):
        th0 = np.arctan(2 * crown / A1)
        rc = (s_side - sface - crown) / np.cos(th0)
        A1 = w - rc * (1 - np.sin(th0))
    th0 = np.arctan(2 * crown / A1)
    return A1, rc, th0


def _end_xs(uu, z, sface, crown, s_side):
    """x and distance-from-end-face for the front type end (uu in [0, UF+UC])."""
    A1, rc, th0 = _corner(z, sface, crown, s_side)
    t = np.clip(uu / UF, 0.0, 1.0)
    x_f = t * A1
    d_f = sface + crown * t * t
    th = th0 + np.clip((uu - UF) / UC, 0.0, 1.0) * (PI / 2 - th0)
    x_c = A1 + rc * (np.sin(th) - np.sin(th0))
    d_c = sface + crown + rc * (np.cos(th0) - np.cos(th))
    inf = uu <= UF
    return np.where(inf, x_f, x_c), np.where(inf, d_f, d_c)


def wall_xs(u, z):
    """(x, s) of the wall at perimeter parameter u and height z."""
    u = np.asarray(u, dtype=np.float64); z = np.asarray(z, dtype=np.float64)
    u, z = np.broadcast_arrays(u, z)
    sg = np.where(u < 0, -1.0, 1.0)
    a = np.abs(u)
    # front end
    xf, sf_ = _end_xs(np.minimum(a, US0), z, sF(z), C_F, S_SF)
    # rear end (mirror in s about L)
    ar = np.clip(UTOT - a, 0.0, US0)
    xr, dr = _end_xs(ar, z, L - sR(z), C_R, L - S_SR)
    sr_ = L - dr
    # side
    xs = Wz(z)
    ss = S_SF + (a - US0)
    x = np.where(a <= US0, xf, np.where(a >= US1, xr, xs))
    s = np.where(a <= US0, sf_, np.where(a >= US1, sr_, ss))
    return sg * x, s


def wall(u, z):
    x, s = wall_xs(u, z)
    z = np.broadcast_to(np.asarray(z, dtype=np.float64), np.shape(x))
    return np.stack([x, Y(s), z], axis=-1)


def wall_rear(r, z):
    """Rear end parameterisation: r = 0 at the rear centre, r > 0 towards the LEFT side."""
    r = np.asarray(r, dtype=np.float64)
    u = np.where(r >= 0, UTOT - r, -(UTOT + r))
    return wall(u, z)


def plan_out(u, z):
    """Outward horizontal unit normal of the wall."""
    e = 1e-4
    p1 = wall(np.asarray(u) + e, z); p0 = wall(np.asarray(u) - e, z)
    t = p1 - p0
    n = np.stack([t[..., 1], -t[..., 0], np.zeros_like(t[..., 0])], axis=-1)
    return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)


def us(s, side=1):
    """Perimeter parameter of a side station (side=+1 left, -1 right)."""
    return side * (US0 + (np.asarray(s, dtype=np.float64) - S_SF))


def uf_x(x, z):
    """Front-face parameter for a lateral position x (front region only)."""
    A1, rc, th0 = _corner(z, sF(z), C_F, S_SF)
    return np.asarray(x) / A1 * UF


def roof_strip(u, ph):
    """Roof edge: from the wall shoulder (ph = 0) over radius RR to the flat roof (ph = pi/2)."""
    u = np.asarray(u, dtype=np.float64); ph = np.asarray(ph, dtype=np.float64)
    u, ph = np.broadcast_arrays(u, ph)
    p = wall(u, ZSH)
    n = plan_out(u, ZSH)
    q = p - n * (RR * (1 - np.cos(ph)))[..., None]
    q[..., 2] = ZSH + RR * np.sin(ph)
    return q


def arch_poly(s_c, z_bot, n=28, r=ARCH_R, zc=ARCH_ZC):
    """Arch opening outline in (s, z): vertical sides from z_bot up to the centre, semicircle on top. Open at the bottom."""
    pts = [(s_c - r, z_bot)]
    for i in range(n + 1):
        a = PI - PI * i / n
        pts.append((s_c + r * math.cos(a), zc + r * math.sin(a)))
    pts.append((s_c + r, z_bot))
    return np.array(pts)


# door openings (left side), stations and heights
FD_S0, FD_S1 = 0.375, 1.355       # front door
MD_S0, MD_S1 = 4.93, 6.03         # middle door
D_Z0 = 0.315                      # door sill (non-step entrance)
D_Z1 = Z_WIN1                     # door head

# window bays (s ranges where the black window band runs)
BAYS_L = [(1.445, 4.86), (6.10, 10.06)]
BAYS_R = [(0.42, 10.06)]
# window posts: (s0, s1) of the glazed panes between posts
PANES_L = [(1.50, 2.62), (2.70, 3.78), (3.86, 4.80), (6.16, 7.24), (7.32, 8.40), (8.48, 9.30), (9.38, 10.00)]
PANES_R = [(0.47, 1.52), (1.60, 2.62), (2.70, 3.78), (3.86, 4.94), (5.02, 6.10), (6.18, 7.24), (7.32, 8.40), (8.48, 9.30), (9.38, 10.00)]
Z_SPLIT = 2.02     # horizontal split of the side windows (lower fixed / upper sliding)


def t2u(t):
    """Continuous parameter round the rear: t in [0, 2 UTOT]; t <= UTOT left side, t > UTOT right side (u negative)."""
    t = np.asarray(t, dtype=np.float64)
    return np.where(t <= UTOT, t, t - 2 * UTOT)


def wall_t(t, z):
    return wall(t2u(t), z)


def ur_x(x, z):
    """Rear-face parameter (distance from the rear centre in parameter units) for lateral |x|."""
    A1, rc, th0 = _corner(z, L - sR(z), C_R, L - S_SR)
    return np.asarray(x) / A1 * UF


def rear_t(xl, z):
    """t parameter on the rear face for lateral position xl (+ = left)."""
    xl = np.asarray(xl, dtype=np.float64)
    return UTOT - np.sign(xl) * ur_x(np.abs(xl), z)


def ring_left():
    a = list(np.linspace(0.0, UF, 11))
    a += list(np.linspace(UF, US0, 11))[1:]
    n = int(math.ceil((US1 - US0) / 0.1))
    a += list(np.linspace(US0, US1, n + 1))[1:]
    a += list(np.linspace(US1, US1 + UC, 11))[1:]
    a += list(np.linspace(US1 + UC, UTOT, 11))[1:]
    return np.array(a)


RING_L = ring_left()
RING = np.concatenate([-RING_L[::-1][:-1], RING_L[:-1]])      # -UTOT .. UTOT (open, wraps)
Z_SEAM = np.linspace(Z_SK, ZSH, 23)
