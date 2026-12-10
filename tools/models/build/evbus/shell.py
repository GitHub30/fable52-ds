"""EV bus shell geometry: wall surface wrapped round the plan perimeter, roof edge, openings.

Coordinates: station s = metres behind the front face (front bumper at s = 0), Blender Y = s + FRONT.
Perimeter parameter u: u = 0 at the front centre, increasing along the LEFT side (+X), UTOT at the rear centre;
negative u is the mirror image on the right side.  The parameter is close to metric (front half width UF and
corner arc UC are chosen to match their real lengths), so the livery image is painted directly in (t, z) with
t = u mod 2 UTOT (one strip unrolled round the whole bus, seen non-mirrored from outside everywhere).
"""
import math, numpy as np
from lib import *

PI = math.pi
L = LENGTH
W0 = 1.150          # half width of the body sides (2.30 m)
Z_TH = 1.30         # tumblehome starts above this height
ZB = 0.200          # bottom of the wall (skirt bottom)
ZSH = 2.700         # roof shoulder (top of the vertical wall)
RR = 0.200          # roof edge radius
ZT = ZSH + RR       # roof top 2.90 (pod on top to 3.10)
Z_POD = 3.082
S_FA, S_RA = 0.86, 5.62     # axles (wheelbase 4.76)
R_WHEEL = 0.373
ARCH_R = 0.470              # wheel arch opening radius
ARCH_ZC = 0.405             # arch centre height
TRACK_F, TRACK_R = 1.90, 1.75

# front face centre station vs height (bumper zone, lower face, near-vertical windscreen, header curving into the cap)
_SFK = np.array([(0.20, 0.050), (0.30, 0.040), (0.50, 0.034), (0.80, 0.032), (1.00, 0.034), (1.60, 0.050), (2.40, 0.078),
                 (2.55, 0.092), (2.65, 0.118), (2.70, 0.140)])
_SFD = spline(_SFK, 8)
C_F = 0.060         # plan crown of the front face
S_SF = 0.400        # station where the straight side begins (end of the front corner radius)
_SRK = np.array([(0.20, 6.940), (0.40, 6.952), (0.80, 6.956), (1.60, 6.955), (2.30, 6.948), (2.55, 6.935), (2.70, 6.905)])
_SRD = spline(_SRK, 8)
C_R = 0.040
S_SR = 6.620
UF, UC = 0.89, 0.43
US0 = UF + UC
US1 = US0 + (S_SR - S_SF)
UTOT = US1 + UC + UF
TT = 2 * UTOT


def Wz(z):
    z = np.asarray(z, dtype=np.float64)
    t = np.clip((z - Z_TH) / (ZSH - Z_TH), 0.0, None)
    return W0 - 0.022 * t ** 1.4


def sF(z):
    return np.interp(z, _SFD[:, 0], _SFD[:, 1])


def sR(z):
    return np.interp(z, _SRD[:, 0], _SRD[:, 1])


def _corner(z, sface, crown, s_side):
    w = Wz(z)
    A1 = w - 0.2
    for _ in range(6):
        th0 = np.arctan(2 * crown / A1)
        rc = (s_side - sface - crown) / np.cos(th0)
        A1 = w - rc * (1 - np.sin(th0))
    th0 = np.arctan(2 * crown / A1)
    return A1, rc, th0


def _end_xs(uu, z, sface, crown, s_side):
    """x and distance-from-end-face for an end (uu in [0, UF+UC])."""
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
    u = np.asarray(u, dtype=np.float64); z = np.asarray(z, dtype=np.float64)
    u, z = np.broadcast_arrays(u, z)
    sg = np.where(u < 0, -1.0, 1.0)
    a = np.abs(u)
    xf, sf_ = _end_xs(np.minimum(a, US0), z, sF(z), C_F, S_SF)
    ar = np.clip(UTOT - a, 0.0, US0)
    xr, dr = _end_xs(ar, z, L - sR(z), C_R, L - S_SR)
    sr_ = L - dr
    xs = Wz(z)
    ss = S_SF + (a - US0)
    x = np.where(a <= US0, xf, np.where(a >= US1, xr, xs))
    s = np.where(a <= US0, sf_, np.where(a >= US1, sr_, ss))
    return sg * x, s


def wall(u, z):
    x, s = wall_xs(u, z)
    z = np.broadcast_to(np.asarray(z, dtype=np.float64), np.shape(x))
    return np.stack([x, Y(s), z], axis=-1)


def t2u(t):
    t = np.asarray(t, dtype=np.float64)
    return np.where(t <= UTOT, t, t - 2 * UTOT)


def wall_t(t, z):
    return wall(t2u(t), z)


def plan_out(u, z):
    e = 1e-4
    p1 = wall(np.asarray(u) + e, z); p0 = wall(np.asarray(u) - e, z)
    t = p1 - p0
    n = np.stack([t[..., 1], -t[..., 0], np.zeros_like(t[..., 0])], axis=-1)
    return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)


def us(s, side=1):
    """Perimeter parameter of a side station (side=+1 left, -1 right)."""
    return side * (US0 + (np.asarray(s, dtype=np.float64) - S_SF))


def tL(s):
    return US0 + (np.asarray(s, dtype=np.float64) - S_SF)


def tR(s):
    return TT - tL(s)


def uf_x(x, z):
    """Front parameter for lateral position x (|x| <= A1: face; beyond: corner arc)."""
    x = np.asarray(x, dtype=np.float64)
    A1, rc, th0 = _corner(z, sF(z), C_F, S_SF)
    ax = np.abs(x)
    face = ax / A1 * UF
    sth = np.clip((ax - A1) / rc + np.sin(th0), -1, 1)
    th = np.arcsin(sth)
    corner = UF + (th - th0) / (PI / 2 - th0) * UC
    return np.sign(x) * np.where(ax <= A1, face, corner)


def ur_x(x, z):
    """Rear parameter distance from the rear centre for lateral |x|."""
    x = np.asarray(x, dtype=np.float64)
    A1, rc, th0 = _corner(z, L - sR(z), C_R, L - S_SR)
    ax = np.abs(x)
    face = ax / A1 * UF
    sth = np.clip((ax - A1) / rc + np.sin(th0), -1, 1)
    th = np.arcsin(sth)
    corner = UF + (th - th0) / (PI / 2 - th0) * UC
    return np.where(ax <= A1, face, corner)


def rear_t(xl, z):
    """t on the rear for lateral position xl (+ = left)."""
    xl = np.asarray(xl, dtype=np.float64)
    return UTOT - np.sign(xl) * ur_x(np.abs(xl), z)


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
    pts = [(s_c - r, z_bot)]
    for i in range(n + 1):
        a = PI - PI * i / n
        pts.append((s_c + r * math.cos(a), zc + r * math.sin(a)))
    pts.append((s_c + r, z_bot))
    return np.array(pts)


# ----------------------------------------------------------------------------- layout
Z_BAND0, Z_BAND1 = 0.45, 1.22       # white livery band (skirt below, black window band above)
Z_WIN0, Z_WIN1 = 1.30, 2.60         # usual window bottom / top
Z_FWIN0 = 1.08                      # the two front side windows go lower

# doors (left side), stations and heights
FD_S0, FD_S1 = 1.385, 2.385       # front door opening
MD_S0, MD_S1 = 3.735, 4.775       # rear (entrance) door opening
D_Z0 = 0.300                      # door sill
D_Z1 = 2.520                      # door head
D_RAIL = 1.13                     # top of the opaque lower door panel
ED_S0, ED_S1 = 3.700, 4.560       # emergency door (right side)
ED_Z0, ED_Z1 = 0.46, 2.52

# glazed openings (s0, s1, z0, z1)
WIN_L = [(0.41, 1.30, Z_FWIN0, Z_WIN1), (2.53, 3.59, 2.02, 2.56), (4.86, 5.66, Z_WIN0, Z_WIN1), (5.74, 6.52, 1.84, Z_WIN1)]
WIN_R = [(0.41, 1.30, Z_FWIN0, Z_WIN1), (1.39, 2.49, Z_WIN0, Z_WIN1), (2.57, 3.61, 2.02, 2.56),
         (4.66, 5.66, Z_WIN0, Z_WIN1), (5.74, 6.52, 1.84, Z_WIN1)]

Z_SEAM = np.linspace(ZB, ZSH, 26)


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
