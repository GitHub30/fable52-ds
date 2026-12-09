"""Panel / glass / trim layout of the body skin: every region is a shapely polygon in the coordinates of
the chart it is meshed in.  Right-hand side regions (y > 0) are mirrored for the left side."""
import numpy as np
import shapely
from shapely.geometry import Polygon as _Polygon, box, Point
from shapely.ops import unary_union
from shapely import affinity
import surf
from surf import Spline, SIDE_R, TOP, FRONT, REAR, FO_, RO_, OBL_R, FRONT_UP, XF, XR, ARCH_R, WHEEL_R
from skin import dense, smooth_poly, biggest, round_corners, GAP



def Polygon(pts):
    """valid polygon from a point ring (self-touching rings are repaired, the largest piece is kept)"""
    g = _Polygon(np.asarray(pts, float))
    if not g.is_valid:
        g = shapely.make_valid(g)
    return biggest(g)


ZB = 0.212                     # bottom edge of doors / sills


def lerp_x(z, a, b):
    """x on the straight line through a=(x,z) and b=(x,z)"""
    return a[0] + (b[0] - a[0]) * (np.asarray(z, float) - a[1]) / (b[1] - a[1])


def xf(geom, A, B, h=0.008):
    """transfer a polygon from chart A to chart B through the skin"""
    geom = biggest(geom)
    ring = dense(np.asarray(geom.exterior.coords), h)
    q = B.to2d(A.to3d(ring))
    return biggest(Polygon(q).buffer(0))


def xl(pts, A, B, h=0.008):
    return B.to2d(A.to3d(dense(np.asarray(pts, float), h)))


def poly_between(f_lo, f_hi, x0, x1, n=120):
    xs = np.linspace(x0, x1, n)
    lo = np.stack([xs, f_lo(xs)], -1); hi = np.stack([xs[::-1], f_hi(xs[::-1])], -1)
    return Polygon(np.concatenate([lo, hi])).buffer(0)


def poly_between_z(g_lo, g_hi, z0, z1, n=120):
    zs = np.linspace(z0, z1, n)
    a = np.stack([g_lo(zs), zs], -1); b = np.stack([g_hi(zs[::-1]), zs[::-1]], -1)
    return Polygon(np.concatenate([a, b])).buffer(0)


def mirror_s(g):
    return affinity.scale(g, xfact=-1, yfact=1, origin=(0, 0))


def mirror_y(g):
    return affinity.scale(g, xfact=1, yfact=-1, origin=(0, 0))


def sym_s(half):
    return biggest(unary_union([half, mirror_s(half)]).buffer(1e-5).buffer(-1e-5))


def sym_y(half):
    return biggest(unary_union([half, mirror_y(half)]).buffer(1e-5).buffer(-1e-5))


def circle(c, r, n=96):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return Polygon(np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], -1))


# =============================================================================== side-view curves
belt_f = lambda x: 1.205 + (np.asarray(x, float) - 0.93) * (1.250 - 1.205) / (2.40 - 0.93)
dlo_top = Spline([(0.80, 1.115), (0.93, 1.205), (1.10, 1.325), (1.29, 1.445), (1.54, 1.560), (1.78, 1.660),
                  (1.93, 1.705), (2.12, 1.742), (2.42, 1.760), (3.0, 1.763), (3.6, 1.762), (4.1, 1.755),
                  (4.62, 1.742), (5.0, 1.735)])
belt_r = Spline([(2.30, 1.350), (2.45, 1.345), (2.61, 1.335), (3.0, 1.317), (3.3, 1.305), (3.8, 1.295),
                 (4.40, 1.295), (4.47, 1.320), (4.52, 1.335), (5.0, 1.335)])
x_fd = Spline([(0.10, 1.535), (0.212, 1.520), (0.30, 1.500), (0.60, 1.462), (1.00, 1.455), (1.215, 1.470), (1.4, 1.49)])
x_sd = Spline([(0.10, 3.455), (0.212, 3.480), (0.36, 3.515), (0.52, 3.580), (0.67, 3.680), (0.83, 3.775),
               (1.00, 3.822), (1.15, 3.826), (1.297, 3.800), (1.45, 3.726), (1.762, 3.575), (1.9, 3.51)])
X_BF = 2.500                                # front door / sliding door shut line
xb = lambda z: lerp_x(z, (2.385, 1.25), (2.42, 1.76))        # rear edge of the front door glass
xc_f = lambda z: lerp_x(z, (3.762, 1.297), (3.540, 1.762))   # front edge of the C pillar
xc_r = lambda z: lerp_x(z, (3.835, 1.297), (3.610, 1.762))   # rear edge of the C pillar
xdiv_f = lambda z: lerp_x(z, (1.575, 1.225), (1.865, 1.70))  # divider bar in the front door window
xdiv_r = lambda z: lerp_x(z, (1.640, 1.225), (1.918, 1.70))
BELT_CH = 0.022                 # height of the chrome belt moulding under the front side glass
TOP_CH = 0.014                  # chrome moulding above the side glass

HANDLES = ((2.335, 1.100), (2.672, 1.100))        # door handle centres (side view)


def handle_holes():
    return [affinity.scale(Point(c).buffer(1.0, 24), 0.088, 0.046) for c in HANDLES]


ARCH_F = circle((XF, WHEEL_R), ARCH_R)
ARCH_R_ = circle((XR, WHEEL_R), ARCH_R)

# bumper / fender shut line (side view) from the front arch up to the headlamp
A_J = np.radians(130.0)
P_ARCHJ = (XF + ARCH_R * np.cos(A_J), WHEEL_R + ARCH_R * np.sin(A_J))
FENDER_LINE = [P_ARCHJ, (0.585, 0.775), (0.505, 0.865), (0.468, 0.930), (0.455, 0.985)]


# =============================================================================== front (cyl chart)
def s_of(y, z):
    """FRONT chart s of the skin point seen at (y, z) in the front elevation"""
    return float(FRONT.to2d(FO_.to3d(np.array([[y, z]])))[0, 0])


def fpts(pts):
    """front-elevation points (y, z) -> FRONT chart"""
    return FRONT.to2d(FO_.to3d(np.asarray(pts, float)))


def spts(pts):
    """side-elevation points (x, z) -> FRONT chart"""
    return FRONT.to2d(SIDE_R.to3d(np.asarray(pts, float)))


LAMP_TIP = (0.635, 1.022)        # side view: rear tip of the upper lamp


def front_layout():
    R = {}
    # --- the big front opening: grille + lower lamp zone (half, right side), front elevation
    g_half = [(0.0, 1.003), (0.47, 1.003), (0.585, 0.940), (0.873, 0.962), (0.873, 0.905), (0.675, 0.772), (0.637, 0.695),
              (0.58, 0.53), (0.52, 0.338), (0.483, 0.262), (0.44, 0.250), (0.0, 0.250)]
    gh = Polygon(fpts(dense(g_half, 0.01)))
    R['front_opening'] = round_corners(sym_s(gh), 0.006, 0.006)
    # --- upper lamp wedge (wraps round the corner to its tip on the side)
    tip = spts([LAMP_TIP])[0]
    up_top = np.concatenate([fpts(dense([(0.47, 1.003), (0.60, 1.014), (0.80, 1.031)], 0.01)),
                             spts(dense([(0.30, 1.036), (0.45, 1.037), (0.58, 1.034)], 0.01)), [tip + [0.004, 0.004]]])
    up_bot = np.concatenate([[tip + [0.004, -0.004]], spts(dense([(0.58, 1.010), (0.45, 0.992), (0.34, 0.974)], 0.01)),
                             fpts(dense([(0.873, 0.962), (0.75, 0.953), (0.585, 0.940)], 0.01))])
    lamp_up = Polygon(np.concatenate([up_top, up_bot])).buffer(0)
    lamp_up = round_corners(biggest(lamp_up), 0.004, 0.0)
    R['lamp_up_R'] = lamp_up
    # lower lamp zone (inside the big opening)
    lz = [(0.585, 0.940), (0.873, 0.962), (0.873, 0.905), (0.675, 0.772), (0.56, 0.800), (0.50, 0.90)]
    R['lamp_low_R'] = Polygon(fpts(dense(lz + [lz[0]], 0.01))).buffer(0)
    # --- corner intake ("fang"), front elevation
    fang = smooth_poly([(0.735, 0.655, 'c'), (0.795, 0.600), (0.868, 0.490), (0.893, 0.380), (0.888, 0.262, 'c'),
                        (0.835, 0.290), (0.782, 0.430), (0.742, 0.580)], closed=True, n=10)
    R['fang_R'] = round_corners(biggest(Polygon(fpts(dense(np.concatenate([fang, fang[:1]]), 0.008))).buffer(0)), 0.004, 0.004)
    # --- bonnet line (leading edge of the bonnet), in the tilted front chart
    return R


# bonnet outline in TOP chart coordinates (x, y), right half
def bonnet_edge_half():
    front = smooth_poly([(0.050, 0.0), (0.053, 0.25), (0.066, 0.45), (0.098, 0.60), (0.150, 0.70), (0.235, 0.765),
                         (0.36, 0.795), (0.60, 0.806), (0.845, 0.812)], n=14)
    return front


def cowl_x(y, off=0.0):
    return 0.585 + off + surf.ws_plan(y)


def top_layout():
    R = {}
    be = bonnet_edge_half()
    ys = np.linspace(0.812, 0.0, 60)
    rear = np.stack([cowl_x(ys) , ys], -1)
    rear[0, 0] = be[-1, 0]
    half = Polygon(np.concatenate([be, rear])).buffer(0)
    R['bonnet'] = round_corners(sym_y(half), 0.012, 0.0)
    # cowl (black plastic, wipers sit here)
    ys = np.linspace(0.0, 0.80, 60)
    a = np.stack([cowl_x(ys), ys], -1); b = np.stack([cowl_x(ys[::-1], 0.078), ys[::-1]], -1)
    R['cowl'] = sym_y(Polygon(np.concatenate([a, b])).buffer(0))
    # windscreen glass
    ys = np.linspace(0.0, 0.80, 60)
    ws_side = lambda x: 0.800 - (x - 0.90) * (0.800 - 0.650) / (1.87 - 0.90)        # y of the glass edge along the A pillar
    bot = np.stack([cowl_x(ys, 0.078), ys], -1)
    top_x = lambda y: 1.770 + 0.105 * (np.abs(y) / 0.65) ** 2
    ys2 = np.linspace(0.66, 0.0, 50)
    topl = np.stack([top_x(ys2), ys2], -1)
    xs = np.linspace(0.86, 1.88, 40)
    sidel = np.stack([xs, ws_side(xs)], -1)
    band = Polygon(np.concatenate([bot, [(0.95, 0.83), (1.95, 0.83)], topl])).buffer(0)
    clip = Polygon(np.concatenate([[(0.3, 0.0)], [(0.3, ws_side(0.3))], sidel, [(2.2, ws_side(2.2)), (2.2, 0.0)]]))
    R['windscreen'] = round_corners(sym_y(biggest(band.intersection(clip))), 0.030, 0.0)
    R['_ws_side'] = ws_side
    # roof
    yd = lambda x: 0.632 - 0.030 * surf.sstep(x, 3.2, 4.7)
    xs = np.linspace(1.70, 4.70, 80)
    roof_band = Polygon(np.concatenate([np.stack([xs, yd(xs)], -1), [(4.70, 0.0), (1.70, 0.0)]]))
    ysr = np.linspace(0.0, 0.70, 40)
    front_cut = Polygon(np.concatenate([np.stack([top_x(ysr) + 0.022, ysr], -1), [(4.9, 0.70), (4.9, 0.0)]]))
    rear_cut = box(0, -1, 4.600, 1)
    R['roof'] = round_corners(sym_y(biggest(roof_band.intersection(front_cut).intersection(rear_cut))), 0.02, 0.0)
    R['_yd'] = yd
    # moonroof glass panels (left and right)
    mr = round_corners(box(2.95, 0.105, 3.74, 0.475), 0.045, 0.0)
    R['moonroof_R'] = mr
    R['moonroof_L'] = mirror_y(mr)
    return R


def side_layout():
    """regions meshed in the right-hand side chart (x, z)"""
    R = {}
    big = box(0.0, 0.0, 5.2, 2.2)
    door_band_f = poly_between(lambda x: np.full_like(x, ZB), lambda x: belt_f(x) - BELT_CH, 1.30, 2.60)
    left_of = lambda g, z0=0.0, z1=2.0: poly_between_z(lambda z: np.full_like(z, -1.0), g, z0, z1)
    right_of = lambda g, z0=0.0, z1=2.0: poly_between_z(g, lambda z: np.full_like(z, 6.0), z0, z1)
    fd = door_band_f.intersection(right_of(x_fd)).intersection(box(0, 0, X_BF, 2))
    hh = handle_holes()
    R['front_door'] = round_corners(biggest(fd), 0.012, 0.0).difference(hh[0])
    sd_top = lambda x: np.where(x < 2.56, 1.300 + (x - 2.50) / 0.06 * (belt_r(2.56) - 0.010 - 1.300), belt_r(x) - 0.010)
    sd = poly_between(lambda x: np.full_like(x, ZB), sd_top, 2.40, 4.0).intersection(left_of(x_sd)).intersection(box(X_BF, 0, 5, 2))
    R['slide_door'] = round_corners(biggest(sd), 0.012, 0.0).difference(hh[1])
    # glazing band
    gf = poly_between(belt_f, lambda x: dlo_top(x) - 0.004, 0.955, 2.45)
    R['fq_glass'] = round_corners(biggest(gf.intersection(left_of(xdiv_f, 1.0, 1.9))), 0.006, 0.0)
    R['divider'] = biggest(gf.intersection(right_of(xdiv_f, 1.0, 1.9)).intersection(left_of(xdiv_r, 1.0, 1.9)))
    R['fd_glass'] = round_corners(biggest(gf.intersection(right_of(xdiv_r, 1.0, 1.9)).intersection(left_of(xb, 1.0, 1.9))), 0.006, 0.0)
    bp = poly_between(lambda x: np.where(x < 2.50, belt_f(x), 1.300 + 0 * x), lambda x: dlo_top(x) - 0.004, 2.30, 2.70)
    R['b_pillar_f'] = biggest(bp.intersection(right_of(xb, 1.0, 1.9)).intersection(box(0, 0, X_BF, 2)))
    R['b_pillar_r'] = biggest(bp.intersection(box(X_BF, 0, 2.605, 2)))
    gr = poly_between(belt_r, lambda x: dlo_top(x) - 0.004, 2.40, 4.70)
    R['sd_glass'] = round_corners(biggest(gr.intersection(box(2.605, 0, 5, 2)).intersection(left_of(xc_f, 1.0, 1.9))), 0.008, 0.0)
    cp = gr.intersection(right_of(xc_f, 1.0, 1.9)).intersection(left_of(xc_r, 1.0, 1.9))
    R['c_pillar_f'] = biggest(cp.intersection(left_of(x_sd, 1.0, 1.95)))
    R['c_pillar_r'] = biggest(cp.intersection(right_of(x_sd, 1.0, 1.95)))
    R['_gr'] = gr
    R['_right_of'] = right_of; R['_left_of'] = left_of
    return R


# =============================================================================== rear (cyl chart)
def rpts(pts):
    """rear-elevation points (y, z) -> REAR chart"""
    return REAR.to2d(RO_.to3d(np.asarray(pts, float)))


def rspts(pts):
    """side-elevation points (x, z) -> REAR chart (right side)"""
    return REAR.to2d(SIDE_R.to3d(np.asarray(pts, float)))


S_GLASS = 0.497          # |s| of the rear screen edge
S_DP = 0.660             # |s| where the D pillar garnish ends and the quarter glass starts
Y_TG = 0.735             # half width of the tailgate
TAIL_TIP = (4.430, 1.288)


def rear_layout(S):
    R = {}
    # rear screen
    R['rear_glass'] = round_corners(box(-S_GLASS, 1.362, S_GLASS, 1.768), 0.03, 0.0)
    # quarter glass (right): side band transferred, clipped by the D pillar line
    gr = S['_gr'].intersection(S['_right_of'](xc_r, 1.0, 1.9)).intersection(box(0, 0, 4.60, 2))
    grr = xf(gr, SIDE_R, REAR)
    R['rq_glass_R'] = round_corners(biggest(grr.intersection(box(S_DP + 0.003, 0, 3, 3))), 0.010, 0.0)
    R['d_pillar_R'] = box(S_GLASS + 0.0035, 1.340, S_DP - 0.0005, 1.760)
    R['rear_top_band'] = box(-S_DP, 1.768 + 0.003, S_DP, 1.805)
    R['rear_bot_band'] = box(-S_GLASS - 0.003, 1.340, S_GLASS + 0.003, 1.362 - 0.003)
    # ---- tail lamps (right side), rear elevation + side elevation
    s_tg = float(rpts([(Y_TG, 1.2)])[0, 0])
    tip = rspts([TAIL_TIP])[0]
    # outer cluster on the body corner (defined directly in chart coordinates: it wraps round the corner)
    st = s_tg + 0.004
    lamp_bot = [(tip[0], tip[1] - 0.012), (0.690, 1.255), (0.640, 1.212), (0.580, 1.150), (0.530, 1.098), (st, 1.068)]
    o_top = [(st, 1.318), (0.56, 1.324), (0.64, 1.322), (0.69, 1.308), (tip[0], tip[1])]
    R['_lamp_bot'] = lamp_bot
    R['lamp_outer_R'] = round_corners(Polygon(np.concatenate([dense(o_top, 0.01), dense(lamp_bot, 0.01)])), 0.005, 0.0)
    # tailgate cluster: wing shape, pointed towards the centre
    wing = [(Y_TG + 0.03, 1.318), (0.60, 1.312), (0.47, 1.298), (0.415, 1.285), (0.330, 1.110), (0.50, 1.098), (0.62, 1.085),
            (Y_TG + 0.03, 1.068)]
    R['lamp_wing_R'] = round_corners(biggest(Polygon(rpts(dense(wing + [wing[0]], 0.01))).intersection(box(0, 0, s_tg - 0.004, 3))), 0.005, 0.0)
    # ---- painted tailgate
    YT = Y_TG + 0.03
    tg_top = [(0.0, 0.915), (0.275, 0.918), (0.305, 0.935), (0.40, 0.975), (0.55, 1.020), (0.70, 1.040), (YT, 1.047)]
    tg = tg_top + [(YT, 0.515), (0.0, 0.515)]
    tgh = Polygon(rpts(dense(tg + [tg[0]], 0.01))).intersection(box(-1, 0, s_tg, 3))
    tgh = round_corners(biggest(tgh.union(mirror_s(tgh)).buffer(1e-5)), 0.0, 0.0)
    # big radius on the lower corners
    lowc = box(-s_tg, 0.515, s_tg, 0.80)
    tgh = biggest(tgh.difference(lowc).union(round_corners(tgh.intersection(box(-1, 0.4, 1, 0.9)), 0.075, 0.0)).buffer(1e-5).buffer(-1e-5))
    tgh = tgh.intersection(box(0, 0, 1, 3))
    R['tailgate'] = round_corners(sym_s(biggest(tgh)), 0.010, 0.0)
    # garnish between lamps: black area from the tailgate paint up to the rear screen band
    gar = [(0.0, 1.340), (YT, 1.340)] + tg_top[::-1]
    garh = Polygon(rpts(dense(gar + [gar[0]], 0.01))).intersection(box(-1, 0, s_tg, 3))
    R['garnish'] = sym_s(biggest(garh))
    # ---- quarter panel (right)
    arch = xf(ARCH_R_, SIDE_R, REAR)
    R['_arch_R'] = arch
    door_line = rspts(np.stack([x_sd(np.linspace(ZB, 1.297, 60)), np.linspace(ZB, 1.297, 60)], -1))
    belt = rspts(np.stack([np.linspace(3.80, 4.425, 30), belt_r(np.linspace(3.80, 4.425, 30)) - 0.010], -1))
    lamp_low = dense([(tip[0] + 0.012, tip[1] - 0.012)] + lamp_bot[1:-1] + [(s_tg, 1.068)], 0.01)
    tg_side = np.stack([np.full(40, s_tg), np.linspace(1.068, 0.660, 40)], -1)
    s_a = float(rspts([(4.30, 0.68)])[0, 0])
    bump_top = dense([(s_tg, 0.660), (0.55, 0.664), (0.65, 0.673), (0.75, 0.680), (s_a, 0.680), (s_a + 0.12, 0.680)], 0.01)
    R['_bump_top_R'] = bump_top
    qp = Polygon(np.concatenate([door_line, belt, lamp_low, tg_side, bump_top, [(s_a + 0.12, ZB)]])).buffer(0)
    qp = biggest(biggest(qp).difference(arch))
    R['quarter_R'] = round_corners(qp, 0.008, 0.0)
    # fuel flap (left side only; mirrored coordinates are used when it is built)
    ff = round_corners(box(4.035, 1.005, 4.265, 1.160), 0.028, 0.0)
    R['fuel_flap'] = xf(ff, SIDE_R, REAR)
    # ---- rear bumper
    s_arch = float(rspts([(XR, 0.5)])[0, 0])
    zb = lambda s: 0.262 - 0.045 * surf.sstep(np.abs(s), 0.35, 0.85)
    ss = np.linspace(0.0, s_arch, 80)
    top = np.concatenate([bump_top[::-1], [(s_tg, 0.40), (0.0, 0.40)]])
    bh = Polygon(np.concatenate([top, np.stack([ss, zb(ss)], -1), [(s_arch, 0.9)]])).buffer(0)
    bh = biggest(biggest(bh).union(box(0, 0.40, s_tg, 0.660)).difference(R['tailgate']).difference(arch))
    R['rear_bumper'] = round_corners(sym_s(bh), 0.008, 0.0)
    # reflectors in the bumper corners (rear elevation)
    refl = smooth_poly([(0.812, 0.520, 'c'), (0.836, 0.510), (0.846, 0.430), (0.840, 0.345, 'c'), (0.820, 0.352), (0.812, 0.440)],
                       closed=True, n=8)
    R['reflector_R'] = round_corners(biggest(Polygon(rpts(dense(np.concatenate([refl, refl[:1]]), 0.006))).buffer(0)), 0.004, 0.0)
    return R


def front_bumper_layout(Fr):
    R = {}
    arch = xf(ARCH_F, SIDE_R, FRONT)
    R['_arch_F'] = arch
    s_arch = float(spts([(XF, 0.5)])[0, 0])
    fl = spts(dense(FENDER_LINE, 0.01))
    lamp_low = np.concatenate([spts(dense([(0.455, 0.985), (0.34, 0.974)], 0.01)), fpts(dense([(0.873, 0.962), (0.873, 0.905), (0.675, 0.772), (0.637, 0.695),
              (0.58, 0.53), (0.52, 0.338), (0.483, 0.262), (0.44, 0.250), (0.0, 0.250)], 0.01))])
    zb = lambda s: 0.218 - 0.012 * surf.sstep(np.abs(s), 0.3, 0.8)
    ss = np.linspace(0.0, s_arch, 80)
    bh = Polygon(np.concatenate([[(s_arch, 0.9)], fl, lamp_low, np.stack([ss, zb(ss)], -1)])).buffer(0)
    bh = biggest(biggest(bh).difference(arch))
    full = sym_s(bh)
    full = full.difference(Fr['front_opening'].buffer(0.0))
    full = biggest(full).difference(Fr['fang_R']).difference(mirror_s(Fr['fang_R']))
    R['front_bumper'] = round_corners(biggest(full), 0.008, 0.006)
    return R


def nose_band_layout(Fr, Tp):
    """painted band between the bonnet leading edge and the lamps/grille, meshed in the tilted front chart"""
    R = {}
    be = bonnet_edge_half()
    be = be[be[:, 0] <= 0.392]
    top = FRONT_UP.to2d(TOP.to3d(dense(be, 0.008)))                       # centre -> split, along the bonnet edge
    split = FRONT_UP.to2d(SIDE_R.to3d(dense([(0.392, 1.120), (0.392, 1.037)], 0.006)))
    split[0] = top[-1]
    lamp_top = np.concatenate([spts(dense([(0.392, 1.037), (0.30, 1.036)], 0.01)), fpts(dense([(0.80, 1.031), (0.60, 1.014), (0.47, 1.003), (0.0, 1.003)], 0.01))])
    lamp_top = FRONT_UP.to2d(FRONT.to3d(lamp_top))
    half = Polygon(np.concatenate([top, split, lamp_top])).buffer(0)
    R['nose_band'] = round_corners(sym_s(biggest(half)), 0.004, 0.0)
    return R


def obl_layout(S, Tp):
    """fender and roof-rail panel (right), meshed in the lateral oblique chart"""
    R = {}
    T2O = lambda pts: OBL_R.to2d(TOP.to3d(dense(np.asarray(pts, float), 0.008)))
    S2O = lambda pts: OBL_R.to2d(SIDE_R.to3d(dense(np.asarray(pts, float), 0.008)))
    be = bonnet_edge_half()
    be = be[be[:, 0] >= 0.392]
    be = np.concatenate([[(0.392, np.interp(0.392, bonnet_edge_half()[:, 0], bonnet_edge_half()[:, 1]))], be])
    bon_side = T2O(be)                                           # split -> bonnet rear corner
    cowl_side = T2O([(0.845, 0.812), (cowl_x(0.812, 0.078), 0.812)])
    ws_side = Tp['_ws_side']
    # A pillar base to the quarter-glass tip
    tip = S2O([(0.955, belt_f(0.955) - BELT_CH)])
    xs = np.linspace(0.955, 1.50, 30)
    beltl = S2O(np.stack([xs, belt_f(xs) - BELT_CH], -1))
    zs = np.linspace(1.215 - BELT_CH, 0.16, 50)
    doorl = S2O(np.stack([x_fd(zs), zs], -1))
    arch = xf(ARCH_F, SIDE_R, OBL_R)
    fl = S2O(FENDER_LINE)
    lamp = S2O([(0.455, 0.985), (0.58, 1.010), (LAMP_TIP[0] + 0.004, LAMP_TIP[1]), (0.58, 1.034), (0.45, 1.037), (0.392, 1.037), (0.392, 1.120)])
    lamp[-1] = bon_side[0]
    fen = Polygon(np.concatenate([bon_side, cowl_side, tip, beltl, doorl, [doorl[-1] + [-0.25, 0.0]], fl, lamp])).buffer(0)
    fen = biggest(biggest(fen).difference(arch))
    R['fender_R'] = round_corners(fen, 0.006, 0.0)
    R['_arch_F_obl'] = arch
    # ---- roof rail / A pillar panel
    xs = np.linspace(0.955, 4.585, 160)
    low = S2O(np.stack([xs, dlo_top(xs) + TOP_CH], -1))
    xs2 = np.linspace(1.88, 0.90, 40)
    ap = T2O(np.stack([xs2, ws_side(xs2) + 0.004], -1))          # along the windscreen edge, top -> bottom
    yd = Tp['_yd']
    xs3 = np.linspace(4.640, 1.93, 110)
    ditch = T2O(np.stack([xs3, yd(xs3) + 0.016], -1))
    hdr = T2O([(1.93, yd(1.93) + 0.016), (1.905, 0.66), (1.88, ws_side(1.88) + 0.004)])
    rail = Polygon(np.concatenate([low, ditch, hdr, ap])).buffer(0)
    rail = biggest(rail)
    # sliding door upper frame (painted, part of the door)
    xs = np.linspace(X_BF, 3.60, 60)
    fr = Polygon(np.concatenate([np.stack([xs, dlo_top(xs) + TOP_CH], -1), [(3.565, 1.806), (X_BF + 0.03, 1.806), (X_BF, 1.795)]]))
    fro = xf(round_corners(fr.buffer(0), 0.008, 0.0), SIDE_R, OBL_R)
    R['sd_frame_R'] = fro.intersection(rail)
    R['rail_R'] = biggest(rail.difference(fro.buffer(0.0)))
    R['rail_R'] = round_corners(R['rail_R'], 0.004, 0.0)
    return R
