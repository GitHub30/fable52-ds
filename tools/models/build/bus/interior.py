"""Passenger and driver interior: floor levels, linings, ceiling with light strips, wheelhouse boxes, seats,
stanchions, grab rails with straps, stop buttons, driver's station (dashboard, binnacle, steering), fare box, partition."""
import math, os, numpy as np
from lib import *
from shell import *
from parts import *

WI = W0 - 0.040             # inner lining plane (|x|)
FL = 0.360                  # low floor
FR = 0.800                  # raised rear floor
S_STEP0, S_STEP1 = 6.30, 6.55
Z_CEIL = 2.625
S_IN0, S_IN1 = 0.16, 10.34  # inner front / rear wall stations (approx.)
DRV_X = -0.70
HUB = np.array([DRV_X, Y(0.70), 1.36])
COL_ANG = 65.0              # steering column angle from horizontal
COL_AX = np.array([0.0, math.cos(math.radians(COL_ANG)), math.sin(math.radians(COL_ANG))])   # towards the driver (up and back)


def floor_z(s):
    return FL if s < S_STEP0 else (FR if s >= S_STEP1 else 0.58)


# ----------------------------------------------------------------------------- images
def cluster_image():
    from PIL import Image, ImageDraw
    path = os.path.join(TEX, 'cluster.png')
    if os.path.exists(path):
        return path
    os.makedirs(TEX, exist_ok=True)
    W, H = 1024, 400
    img = Image.new('RGB', (W, H), (14, 15, 17))
    d = ImageDraw.Draw(img)
    f = None
    try:
        f = _font(26); fs = _font(18)
    except Exception:
        pass
    def gauge(cx, cy, r, n, lab, maxv):
        d.ellipse([cx - r - 8, cy - r - 8, cx + r + 8, cy + r + 8], fill=(40, 42, 46))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(8, 9, 10), outline=(150, 150, 150), width=3)
        for i in range(n + 1):
            a = math.radians(225 - 270 * i / n)
            r0 = r * (0.80 if i % 2 == 0 else 0.88)
            d.line([(cx + r0 * math.cos(a), cy - r0 * math.sin(a)), (cx + r * 0.95 * math.cos(a), cy - r * 0.95 * math.sin(a))], fill=(235, 235, 230), width=4 if i % 2 == 0 else 2)
            if i % 2 == 0 and f is not None and r > 80:
                t = str(int(maxv * i / n))
                d.text((cx + r * 0.62 * math.cos(a) - 12, cy - r * 0.62 * math.sin(a) - 12), t, font=fs, fill=(230, 230, 225))
        a = math.radians(225 - 270 * 0.04)
        d.line([(cx, cy), (cx + r * 0.78 * math.cos(a), cy - r * 0.78 * math.sin(a))], fill=(255, 90, 20), width=6)
        d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=(60, 60, 60))
        if f is not None:
            d.text((cx - 30, cy + r * 0.35), lab, font=fs, fill=(200, 200, 200))
    gauge(260, 200, 150, 12, 'x1000', 3)
    gauge(764, 200, 150, 12, 'km/h', 120)
    for i, cx in enumerate((470, 555)):
        for j, cy in enumerate((110, 290)):
            gauge(cx, cy, 52, 6, '', 1)
    d.rectangle([440, 170, 586, 232], fill=(20, 40, 30))
    if f is not None:
        d.text((452, 182), '0123.4', font=f, fill=(120, 255, 160))
    for i in range(10):
        c = [(255, 170, 0), (0, 200, 60), (230, 40, 30), (60, 120, 255)][i % 4]
        d.rounded_rectangle([60 + i * 92, 360, 100 + i * 92, 384], 5, fill=tuple(int(v * 0.35) for v in c))
    img.save(path)
    return path


def switch_image(name='switches', cols=6, rows=3, seed=1):
    from PIL import Image, ImageDraw
    path = os.path.join(TEX, name + '.png')
    if os.path.exists(path):
        return path
    os.makedirs(TEX, exist_ok=True)
    rng = np.random.default_rng(seed)
    W, H = 512, 256
    img = Image.new('RGB', (W, H), (30, 31, 34))
    d = ImageDraw.Draw(img)
    cw, ch = W / cols, H / rows
    for j in range(rows):
        for i in range(cols):
            x0, y0 = i * cw + 8, j * ch + 10
            d.rounded_rectangle([x0, y0, x0 + cw - 16, y0 + ch - 20], 8, fill=(12, 12, 14), outline=(70, 72, 76), width=2)
            k = rng.integers(0, 4)
            col = [(255, 160, 0), (60, 220, 90), (230, 230, 230), (90, 150, 255)][k]
            d.rectangle([x0 + (cw - 16) / 2 - 10, y0 + 10, x0 + (cw - 16) / 2 + 10, y0 + 16], fill=col)
            d.ellipse([x0 + (cw - 16) / 2 - 12, y0 + 30, x0 + (cw - 16) / 2 + 12, y0 + 54], outline=(200, 200, 200), width=2)
    img.save(path)
    return path


def farebox_image():
    from PIL import Image, ImageDraw
    path = os.path.join(TEX, 'farebox.png')
    if os.path.exists(path):
        return path
    W, H = 512, 512
    img = Image.new('RGB', (W, H), (120, 124, 128))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([30, 30, 482, 250], 20, fill=(60, 64, 70))
    d.rounded_rectangle([60, 60, 300, 220], 14, fill=(150, 175, 190), outline=(40, 40, 40), width=4)
    d.ellipse([330, 70, 450, 190], fill=(30, 110, 200))
    d.ellipse([350, 90, 430, 170], outline=(255, 255, 255), width=6)
    d.rectangle([60, 290, 450, 330], fill=(30, 30, 32))
    d.rectangle([60, 360, 250, 470], fill=(40, 42, 46))
    d.rectangle([290, 360, 450, 470], fill=(200, 200, 205))
    try:
        d.text((300, 380), 'IC', font=_font(60), fill=(30, 110, 200))
    except Exception:
        pass
    img.save(path)
    return path


# ----------------------------------------------------------------------------- shell linings
WELL_R = ARCH_R + 0.01 + 0.022      # outer radius of the wheelhouse cover
WELLS = ((S_FA, 0.78, FL), (S_RA, 0.525, FR))


def floor_rects():
    out = []
    for (s0, s1, z), (sc, xin, _) in (((0.20, S_STEP0, FL), WELLS[0]), ((S_STEP1, S_IN1, FR), WELLS[1])):
        out.append((-xin, xin, s0, s1, z))
        for sx in (1, -1):
            a, b = sorted((sx * xin, sx * WI))
            out.append((a, b, s0, sc - WELL_R, z))
            out.append((a, b, sc + WELL_R, s1, z))
    return out


def floors():
    det = []; yel = []
    # low floor (front to the step) and raised rear floor, with gaps at the wheelhouses filled by the boxes
    for x0, x1, s0, s1, z in floor_rects():
        det.append(box(x0, x1, Y(s0), Y(s1), z - 0.03, z, 'floor_vinyl'))
    det.append(box(-WI, WI, Y(S_STEP0), Y(S_STEP1), 0.58 - 0.03, 0.58, 'floor_vinyl'))
    # risers
    det.append(box(-WI, WI, Y(S_STEP0) - 0.005, Y(S_STEP0) + 0.005, FL, 0.58, 'lining_dark'))
    det.append(box(-WI, WI, Y(S_STEP1) - 0.005, Y(S_STEP1) + 0.005, 0.58, FR, 'lining_dark'))
    # yellow nosings at step edges and door thresholds, aisle guide lines
    for s, z in ((S_STEP0, 0.58), (S_STEP1, FR)):
        yel.append(box(-WI, WI, Y(s) - 0.002, Y(s) + 0.045, z, z + 0.002, 'floor_yellow'))
    for s0, s1 in ((FD_S0, FD_S1), (MD_S0, MD_S1)):
        yel.append(box(WI - 0.08, WI + 0.03, Y(s0), Y(s1), FL, FL + 0.002, 'floor_yellow'))
        yel.append(box(WI - 0.95, WI - 0.92, Y(s0), Y(s1), FL, FL + 0.002, 'floor_yellow'))
    for x in (-0.40, 0.40):
        yel.append(box(x - 0.012, x + 0.012, Y(1.70), Y(6.25), FL, FL + 0.002, 'floor_yellow'))
    return det, yel


def split_wells(p0, p1):
    """Split a station range at the wheel wells: [(s0, s1, low)] where low=False means 'above the wheelhouse only'."""
    cuts = sorted([(sc - WELL_R, sc + WELL_R) for sc, _, _ in WELLS])
    out = []
    s = p0
    for a, b in cuts:
        if b <= s or a >= p1:
            continue
        if a > s:
            out.append((s, a, True))
        out.append((max(a, s), min(b, p1), False))
        s = min(b, p1)
    if s < p1:
        out.append((s, p1, True))
    return [o for o in out if o[1] - o[0] > 0.01]


def side_linings():
    out = []
    for side in (1, -1):
        x0 = side * WI
        segs = []
        if side > 0:
            cuts = [(FD_S0 - 0.02, FD_S1 + 0.02), (MD_S0 - 0.02, MD_S1 + 0.02)]
        else:
            cuts = []
        s = S_IN0 + 0.10
        pieces = []
        for a, b in cuts:
            pieces.append((s, a)); s = b
        pieces.append((s, S_IN1 - 0.06))
        for a, b in pieces:
            if b - a < 0.02:
                continue
            # split at the step so each piece sits on its floor
            for p0, p1 in ((a, min(b, S_STEP1)), (max(a, S_STEP1), b)):
                if p1 - p0 < 0.02:
                    continue
                zf = floor_z(p0 + 1e-3) if p1 <= S_STEP1 + 1e-6 else FR
                if p1 <= S_STEP1 + 1e-6:
                    zf = FL
                xa, xb = sorted((x0, x0 - side * 0.035))
                xc, xd = sorted((x0 - side * 0.035, x0 - side * 0.11))
                for q0, q1, low in split_wells(p0, p1):
                    zl = (ARCH_ZC + WELL_R) if not low else zf
                    out.append(box(xa, xb, Y(q0), Y(q1), zl, Z_WIN0 - 0.01, 'lining'))
                    if low:     # skirting / heater duct
                        out.append(rbox(xc, xd, Y(q0), Y(q1), zf, zf + 0.14, 0.02, 'lining_dark', 2, axis='y'))
                # window sill ledge
                xa, xb = sorted((x0 + side * 0.01, x0 - side * 0.075))
                out.append(rbox(xa, xb, Y(p0), Y(p1), Z_WIN0 - 0.035, Z_WIN0 - 0.005, 0.012, 'lining_dark', 2, axis='y'))
    return out


def ceiling():
    out = []
    # cross-section profile (x, z) of the left half, from the window top to the centre
    prof = [(WI + 0.012, Z_WIN1 - 0.02), (WI + 0.008, Z_WIN1 + 0.05), (WI - 0.06, Z_WIN1 + 0.12), (WI - 0.12, 2.585), (0.92, 2.585), (0.90, Z_CEIL - 0.005),
            (0.64, Z_CEIL), (0.0, Z_CEIL)]
    full = [(x, z) for x, z in prof] + [(-x, z) for x, z in prof[::-1][1:]]
    path = [(0.0, Y(S_IN0 + 0.05), 0.0), (0.0, Y(S_IN1 - 0.03), 0.0)]
    pts = []
    for x, z in full:
        pts.append(x)
    # sweep along y; profile in local (side=x, up=z)
    v = []; f = []
    # stations: dense near the rounded corners, where every profile point is pulled inside the skin
    st = np.concatenate([np.linspace(S_IN0 + 0.04, S_SF + 0.02, 7), np.linspace(S_SR - 0.02, S_IN1 - 0.03, 7)])
    k = len(full)
    for si in st:
        for x, z in full:
            xl = side_in(si, z) - 0.012
            v.append((float(np.clip(x, -xl, xl)), Y(si), z))
    for r in range(len(st) - 1):
        for j in range(k - 1):
            a = r * k + j
            f.append((a, a + 1, a + k + 1, a + k))
    g = Geo(np.array(v), f, ['ceiling'] * len(f))
    out.append(g)
    # light strips and AC outlet grilles
    for sx in (1, -1):
        out.append(rbox(sx * 0.56 - 0.07, sx * 0.56 + 0.07, Y(0.70), Y(10.15), Z_CEIL - 0.022, Z_CEIL, 0.01, 'light_strip', 2, axis='y'))
        out.append(box(sx * 0.56 - 0.08, sx * 0.56 + 0.08, Y(0.70), Y(10.15), Z_CEIL - 0.006, Z_CEIL - 0.001, 'lining_dark'))
        for s in np.arange(1.4, 10.0, 0.75):
            out.append(box(sx * (WI - 0.10) - 0.03, sx * (WI - 0.10) + 0.03, Y(s), Y(s + 0.30), 2.583, 2.587, 'black_satin'))
    # front header above the windscreen and the rear header above the rear window
    xh = side_in(0.25, 2.40) - 0.01
    out.append(box(-xh, xh, Y(0.25), Y(0.32), 2.35, Z_CEIL, 'ceiling'))
    xh = side_in(10.40, 2.50) - 0.01
    out.append(box(-xh, xh, Y(10.30), Y(10.40), 2.47, Z_CEIL, 'ceiling'))
    # door mechanism covers above the doors
    for s0, s1 in ((FD_S0, FD_S1), (MD_S0, MD_S1)):
        out.append(rbox(WI - 0.22, WI - 0.02, Y(s0) - 0.05, Y(s1) + 0.05, 2.30, 2.47, 0.03, 'lining', 2, axis='y'))
    return out


def end_linings():
    out = []
    # front lower wall (behind the front panel), from the floor to under the dashboard
    # (a skin 3 cm inside the outer wall, so it follows the rounded front corners and never pokes through)
    fn_in = offset_fn(wall, -0.030)
    zz = np.linspace(FL, 1.10, 4)
    out.append(grid(fn_in, np.linspace(-(UF + UC + 0.02), UF + UC + 0.02, 29), zz, m='lining_dark', normals=True, flip=True))
    # rear wall below the rear window
    # and the rear corners up to the window top: skins 3 cm inside the outer wall
    u0 = float(us(10.05)); uw = float(UTOT - ur_x(0.92, 1.9))
    for sx in (1, -1):
        for ua, ub, za, zb in ((u0, UTOT, FR, RW_Z0_IN), (u0, uw, RW_Z0_IN, Z_WIN1)):
            n = max(3, int((ub - ua) / 0.05) + 1)
            uu = np.linspace(ua, ub, n) * sx
            if sx < 0:
                uu = uu[::-1]
            out.append(grid(fn_in, uu, np.linspace(za, zb, 4), m='lining', normals=True, flip=True))
    return out


RW_Z0_IN = 1.745


def wheelhouse_boxes():
    """Cabin-side covers over the wheel wells: arched shells following the liners, with an inner side wall."""
    out = []
    for sc, xin, zf in WELLS:
        rr = WELL_R
        if zf <= ARCH_ZC:
            path = arch_poly(sc, zf, 30, rr)
        else:
            a0 = math.asin((zf - ARCH_ZC) / rr)
            angs = np.linspace(PI - a0, a0, 28)
            path = np.column_stack([sc + rr * np.cos(angs), ARCH_ZC + rr * np.sin(angs)])
        for sx in (1, -1):
            x0, x1 = sx * xin, sx * WI
            v = []; f = []
            for ss, z in path:
                v.append((x0, Y(ss), z)); v.append((x1, Y(ss), z))
            n = len(path)
            for i in range(n - 1):
                a, b, c, d = 2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2
                f.append((a, b, c, d) if sx > 0 else (a, d, c, b))
            out.append(Geo(np.array(v), f, ['lining'] * len(f)))
            pv, tris = cdt(path, [])
            out.append(Geo(np.column_stack([np.full(len(pv), x0), Y(pv[:, 0]), pv[:, 1]]),
                           [tuple(int(i) for i in (t[::-1] if sx > 0 else t)) for t in tris], ['lining'] * len(tris)))
            # rubber edge trim along the inner top edge
            pts = [(x0, Y(ss), z) for ss, z in path]
            out.append(tube(pts, 0.012, 6, 'lining_dark', cap=True))
    return out


def pillar_trims():
    """Dark trims on the inside of the front corners (A-pillars)."""
    out = []
    fn = offset_fn(wall, -0.028)
    for side, s_end in ((1, FD_S0 - 0.005), (-1, BAYS_R[0][0] + 0.02)):
        u0, u1 = 1.205, float(us(s_end, 1))
        uu = np.linspace(u0, u1, 10) * side
        zz = np.linspace(1.00, Z_WIN1 + 0.10, 8)
        g = grid(fn, uu, zz, m='dash', normals=True, flip=(side > 0))
        out.append(g)
    return out


# ----------------------------------------------------------------------------- seats
def seat_unit(n=2, prio=False, leg=True):
    """Forward-facing seat for n persons in local coords: origin at the floor, centre of the unit, rear of the backrest at y=0;
    the seat faces -y (towards the front of the bus). Returns (soft, hard)."""
    moq = 'moquette_prio' if prio else 'moquette'
    w1 = 0.43
    W = n * w1
    soft = []; hard = []
    for i in range(n):
        cx = -W / 2 + w1 * (i + 0.5)
        # cushion: profile in (y, z), extruded along x
        prof = rpoly([(-0.47, 0.34), (-0.07, 0.34), (-0.07, 0.425), (-0.25, 0.445), (-0.47, 0.44)], [0.03, 0.03, 0.03, 0.05, 0.035], 3)
        c = prism(prof, cx - w1 / 2 + 0.012, cx + w1 / 2 - 0.012, moq, plane='yz')
        soft.append(c)
        # backrest: inclined slab
        prof = rpoly([(-0.075, 0.43), (-0.005, 0.43), (0.075, 1.00), (0.045, 1.05), (-0.005, 1.03)], [0.02, 0.02, 0.03, 0.03, 0.03], 3)
        soft.append(prism(prof, cx - w1 / 2 + 0.015, cx + w1 / 2 - 0.015, moq, plane='yz'))
        # back shell (plastic) behind the backrest
        prof = rpoly([(-0.005, 0.40), (0.015, 0.40), (0.098, 1.00), (0.078, 1.045)], 0.01, 2)
        hard.append(prism(prof, cx - w1 / 2 + 0.008, cx + w1 / 2 - 0.008, 'lining_dark', plane='yz'))
    # grab handle across the top of the backrest
    hy = 0.085
    hard.append(tube(fillet_path([(-W / 2 + 0.02, hy - 0.02, 0.98), (-W / 2 + 0.02, hy, 1.10), (W / 2 - 0.02, hy, 1.10), (W / 2 - 0.02, hy - 0.02, 0.98)], 0.04, 4),
                     0.012, 8, 'light_grey'))
    # frame: cushion pan, aisle leg, wall bracket
    hard.append(box(-W / 2 + 0.01, W / 2 - 0.01, -0.45, -0.06, 0.31, 0.34, 'steel_dark'))
    if leg:     # aisle side is -x, wall side +x
        hard.append(tube([(-W / 2 + 0.06, -0.30, 0.31), (-W / 2 + 0.06, -0.26, 0.02), (-W / 2 + 0.06, -0.26, 0.0)], 0.018, 8, 'steel_dark'))
        hard.append(cyl(0.035, 0.01, 10, 'z', (-W / 2 + 0.06, -0.26, 0.0), m='steel_dark'))
    hard.append(box(W / 2 - 0.02, W / 2 + 0.03, -0.40, -0.10, 0.26, 0.34, 'steel_dark'))
    return join(soft), join(hard)


SEATS = [
    # (side, s_back, persons, priority, floor) - side +1 = left (door side)
    (1, 3.58, 2, True, FL), (1, 4.40, 2, False, FL),
    (-1, 3.58, 2, True, FL), (-1, 4.38, 2, True, FL), (-1, 5.18, 2, False, FL), (-1, 5.98, 2, False, FL),
    (1, 7.40, 2, False, FR), (1, 8.20, 2, False, FR), (1, 9.00, 2, False, FR),
    (-1, 7.40, 2, False, FR), (-1, 8.20, 2, False, FR), (-1, 9.00, 2, False, FR),
]
REAR_BENCH_S = 10.26
REAR_PLINTH = 1.02


def seats():
    """Seat placements: (proto key, matrix).  Seats are instanced (linked duplicates share one UV island set)."""
    place = []
    n_seats = 0
    for side, sb, n, prio, fz in SEATS:
        W = n * 0.43
        xc = side * (WI - 0.05 - W / 2)
        M = np.array(Matrix.Translation((xc, Y(sb), fz)))
        if side < 0:
            M = M @ np.diag([-1.0, 1.0, 1.0, 1.0])
        place.append(('prio' if prio else 'std', M))
        n_seats += n
    place.append(('bench', np.array(Matrix.Translation((0.0, Y(REAR_BENCH_S), REAR_PLINTH - 0.27)))))
    n_seats += 5
    plinth = [rbox(-WI, WI, Y(REAR_BENCH_S - 0.75), Y(S_IN1), FR, REAR_PLINTH, 0.03, 'lining_dark', 2, axis='x'),
              box(-WI, WI, Y(REAR_BENCH_S - 0.755), Y(REAR_BENCH_S - 0.70), REAR_PLINTH - 0.003, REAR_PLINTH + 0.002, 'floor_yellow')]
    return place, plinth, n_seats


def emit_seats():
    place, plinth, n = seats()
    protos = {}
    for key, args in (('std', (2, False, True)), ('prio', (2, True, True)), ('bench', (5, False, False))):
        so, ha = seat_unit(*args)
        a = emit(so, f'seat_{key}_soft', 'Details', td=1.0, sharp=45, recalc=True, bevel=0.012, bevel_seg=2)
        b = emit(ha, f'seat_{key}_hard', 'Details', td=0.7, sharp=40, recalc=True)
        for o in (a, b):
            o.hide_render = True; o['proto'] = True
        protos[key] = (a, b)
    for i, (key, M) in enumerate(place):
        for o in protos[key]:
            d = dup(o, Matrix(M.tolist()), f'{o.name}_{i}')
            d.hide_render = False
            d['proto'] = False
    emit(join(plinth), 'int_rear_plinth', 'Details2', td=0.35, sharp=40, recalc=True)
    return n


# ----------------------------------------------------------------------------- poles, rails, straps, buttons
def pole(x, s, z0, z1, grip=(1.0, 1.55), r=0.0175):
    out = [cyl(r, z1 - z0, 10, 'z', (x, Y(s), z0), m='orange_pole', cap=False)]
    out.append(cyl(r + 0.0025, grip[1] - grip[0], 10, 'z', (x, Y(s), grip[0]), m='yellow_grip'))
    out.append(cyl(0.035, 0.012, 10, 'z', (x, Y(s), z0), m='steel'))
    out.append(cyl(0.035, 0.012, 10, 'z', (x, Y(s), z1 - 0.012), m='steel'))
    return out


def stop_button(M):
    g = [rbox(-0.032, 0.032, -0.045, 0.045, -0.01, 0.025, 0.012, 'yellow_plastic', 2),
         lathe([(0.0, 0.031), (0.016, 0.031), (0.018, 0.025)], 12, 'z', origin=(0, 0.008, 0), m='stop_purple'),
         rbox(-0.018, 0.018, -0.035, -0.022, 0.024, 0.027, 0.004, 'white_plastic', 1)]
    return [x.xf(M) for x in g]


STANCHIONS = [
    # (x, s, z0)
    (0.98, FD_S0 - 0.05, FL), (0.98, FD_S1 + 0.08, FL), (-0.40, 1.66, FL),
    (0.31, 3.03, FL), (-0.31, 3.03, FL), (0.31, 4.95, FL), (-0.31, 4.62, FL), (-0.31, 6.15, FL),
    (1.00, MD_S0 - 0.06, FL), (1.00, MD_S1 + 0.06, FL),
    (0.31, 6.42, 0.58), (-0.31, 6.42, 0.58), (0.31, 7.75, FR), (-0.31, 7.75, FR), (0.31, 9.40, FR), (-0.31, 9.40, FR),
]


def poles_rails():
    out = []; buttons = []
    for x, s, z0 in STANCHIONS:
        out += pole(x, s, z0, Z_CEIL)
        # stop button on the pole, facing the aisle
        n = np.array([-np.sign(x), 0.0, 0.0]) if abs(x) < 0.9 else np.array([0.0, 1.0, 0.0])
        M = orient_towards(np.array([x, Y(s), 1.45]) + n * 0.02, n)
        buttons += stop_button(M)
    # horizontal rails under the ceiling with hangers
    rails = [(0.50, 1.75, 6.25, 1.90), (-0.50, 1.70, 6.25, 1.90), (0.50, 6.55, 9.80, 2.10), (-0.50, 6.55, 9.80, 2.10)]
    straps = []
    for x, s0, s1, z in rails:
        out.append(cyl(0.016, Y(s1) - Y(s0), 10, 'y', (x, Y(s0), z), m='stainless'))
        for s in np.linspace(s0 + 0.1, s1 - 0.1, max(2, int((s1 - s0) / 1.2) + 1)):
            out.append(tube([(x, Y(s), z), (x + np.sign(x) * 0.10, Y(s), z + 0.25), (x + np.sign(x) * 0.36, Y(s), 2.586)], 0.009, 6, 'stainless'))
        for s in np.arange(s0 + 0.18, s1 - 0.1, 0.27):
            straps.append(strap(x, Y(s), z))
    # wall grab rails at the doors
    for s0, s1 in ((FD_S0, FD_S1), (MD_S0, MD_S1)):
        out.append(tube(fillet_path([(WI - 0.02, Y(s0) - 0.02, 0.85), (WI - 0.07, Y(s0) - 0.02, 0.90), (WI - 0.07, Y(s0) - 0.02, 1.55), (WI - 0.02, Y(s0) - 0.02, 1.60)], 0.04, 3), 0.016, 8, 'yellow_grip'))
    # stop buttons on the window posts
    for side in (1, -1):
        for s in ((3.82, 7.28, 8.44) if side > 0 else (2.66, 3.82, 4.98, 6.14, 7.28, 8.44)):
            p = np.array([side * (WI + 0.012), Y(s), 1.38])
            buttons += stop_button(orient_towards(p, np.array([-side, 0.0, 0.0])))
    return out, straps, buttons


def strap(x, y, z):
    out = [box(x - 0.004, x + 0.004, y - 0.013, y + 0.013, z - 0.21, z + 0.02, 'orange_pole')]
    # triangular handle
    a = 0.075
    pts = [(x, y - a, z - 0.36), (x, y + a, z - 0.36), (x, y, z - 0.22)]
    out.append(tube(fillet_path(pts + [pts[0]], 0.02, 2), 0.009, 6, 'white_plastic', cap=False, closed=False))
    return join(out)


# ----------------------------------------------------------------------------- driver's station
def side_in(s, z):
    """Lateral half-width of the inner skin (3 cm inside the outer wall) at station s and height z."""
    fn = offset_fn(wall, -0.030)
    uu = np.linspace(0.0, UTOT, 1600)
    p = fn(uu, np.full_like(uu, z))
    xs = p[:, 0]; ss = p[:, 1] - FRONT
    if s < L / 2:
        sel = ss < L / 2
    else:
        sel = ss >= L / 2
    o = np.argsort(ss[sel])
    return float(np.interp(s, ss[sel][o], xs[sel][o]))


def front_in(x, z):
    """Station of the inner skin (3 cm inside the outer wall) at lateral |x| and height z, front end."""
    fn = offset_fn(wall, -0.030)
    uu = np.linspace(0.0, UF + UC + 0.25, 400)
    p = fn(uu, np.full_like(uu, z))
    xs = p[:, 0]; ss = p[:, 1] - FRONT
    o = np.argsort(xs)
    return float(np.interp(abs(x), xs[o], ss[o]))


BIG = []


def driver_station():
    det = []; dec = []
    # raised platform (large plain parts go to the Details2 atlas via BIG)
    BIG.append(rbox(-WI, -0.42, Y(0.30), Y(1.64), FL, 0.66, 0.02, 'lining_dark', 2, axis='x'))
    BIG.append(box(-1.05, -0.42, Y(0.16), Y(0.31), FL, 0.66, 'lining_dark'))
    det.append(box(-WI, -0.42, Y(1.64) - 0.04, Y(1.64), 0.66, 0.662, 'floor_yellow'))
    det.append(box(-WI, -0.42, Y(0.30), Y(1.64) - 0.04, 0.66, 0.665, 'floor_vinyl'))
    # dashboard: side profile (s, z) extruded across the driver side
    # (built in slices across x; in each slice the front edge is pushed back behind the rounded front corner)
    prof0 = [(0.10, 0.66), (0.10, 1.12), (0.30, 1.30), (0.44, 1.335), (0.505, 1.30), (0.50, 1.10), (0.56, 0.90), (0.56, 0.66)]
    rr0 = [0, 0.02, 0.05, 0.04, 0.02, 0.05, 0.03, 0]
    prof1 = [(0.10, FL), (0.10, 1.10), (0.24, 1.17), (0.34, 1.16), (0.36, 1.08), (0.34, FL)]
    rr1 = [0, 0.02, 0.04, 0.03, 0.03, 0]
    def dash_slices(prof, rr, xa, xb):
        xs = [xa] + [x for x in (-1.12, -1.05, -0.98, 0.98, 1.05, 1.12) if xa < x < xb] + [xb]
        for x0, x1 in zip(xs[:-1], xs[1:]):
            xo = max(abs(x0), abs(x1))
            p2 = [(max(s_, front_in(xo, z) + 0.012) if s_ < 0.3 else s_, z) for s_, z in prof]
            q = rpoly([(Y(s_), z) for s_, z in p2], rr, 3)
            det.append(prism(q, x0, x1, 'dash', plane='yz'))
    dash_slices(prof0, rr0, -WI, -0.30)
    # passenger-side dash (lower) across to the door
    dash_slices(prof1, rr1, -0.30, WI - 0.08)
    # centre stack (switch panel / radio) on the left of the wheel
    prof = rpoly([(Y(0.30), 0.70), (Y(0.30), 1.30), (Y(0.52), 1.30), (Y(0.60), 0.70)], [0, 0.02, 0.02, 0], 2)
    det.append(prism(prof, -0.40, -0.22, 'dash_grey', plane='yz'))
    # binnacle hood
    hood = [(0.32, 1.30), (0.38, 1.455), (0.50, 1.47), (0.545, 1.43), (0.47, 1.40), (0.46, 1.31)]
    hood = rpoly([(Y(s), z) for s, z in hood], [0, 0.03, 0.03, 0.015, 0.02, 0], 3)
    det.append(prism(hood, DRV_X - 0.29, DRV_X + 0.29, 'dash', plane='yz'))
    # cluster face (decal), tilted
    cm = image_mat('cluster', cluster_image(), 0.0, 0.25)
    c0 = np.array([DRV_X, Y(0.470), 1.335])
    M = orient_towards(c0, np.array([0.0, 0.94, 0.34]))
    dec.append(decal_rect(0.52, 0.20, 0.001, cm).xf(M))
    det.append(rbox(-0.275, 0.275, -0.11, 0.11, -0.03, 0.0, 0.02, 'black_satin', 3).xf(M))
    # switch panels: right of the wheel (on the dash face) and on the centre stack
    sm = image_mat('switches', switch_image('switches', 6, 3, 1), 0.0, 0.35)
    sm2 = image_mat('switches2', switch_image('switches2', 4, 4, 7), 0.0, 0.35)
    M = orient_towards(np.array([-1.06, Y(0.505) + 0.012, 1.20]), np.array([0.0, 0.99, 0.12]))
    dec.append(decal_rect(0.22, 0.14, 0.002, sm).xf(M))
    det.append(rbox(-0.115, 0.115, -0.075, 0.075, -0.02, 0.001, 0.01, 'black_satin', 2).xf(M))
    M2 = orient_towards(np.array([-0.31, Y(0.555), 1.05]), np.array([0.0, 0.99, 0.13]))
    dec.append(decal_rect(0.16, 0.30, 0.0035, sm2).xf(M2))
    # navigation / fare monitor on a stalk
    Mm = orient_towards(np.array([-0.30, Y(0.34), 1.42]), np.array([0.0, 0.98, 0.20]))
    det.append(rbox(-0.11, 0.11, -0.07, 0.07, -0.025, 0.0, 0.01, 'black_satin', 2).xf(Mm))
    det.append(rbox(-0.10, 0.10, -0.06, 0.06, 0.0, 0.003, 0.006, 'screen', 1).xf(Mm))
    det.append(tube([(-0.30, Y(0.34) + 0.03, 1.36), (-0.30, Y(0.30), 1.24)], 0.012, 6, 'black_satin'))
    # defroster outlets on the dash top
    for x in (-1.0, -0.62, -0.05, 0.45, 0.85):
        det.append(rbox(x - 0.13, x + 0.13, Y(0.17), Y(0.22), 1.10 + (0.08 if x < -0.3 else 0.0), 1.17 + (0.08 if x < -0.3 else 0.0) + 0.012, 0.01, 'black_satin', 2))
    # steering column (shroud + column) along COL_AX from the hub down to the floor
    p_hub = HUB
    det.append(tube([tuple(p_hub - COL_AX * 0.06), tuple(p_hub - COL_AX * 0.30)], 0.045, 12, 'dash_grey'))
    shroud_c = p_hub - COL_AX * 0.16
    Ms = orient_towards(shroud_c, COL_AX) if False else frame_xf(shroud_c, [1, 0, 0], COL_AX)
    det.append(rbox(-0.075, 0.075, -0.13, 0.10, -0.06, 0.07, 0.03, 'dash', 3).xf(Ms))
    det.append(tube([tuple(p_hub - COL_AX * 0.30), tuple(p_hub - COL_AX * 0.75)], 0.035, 10, 'steel_dark'))
    det.append(rbox(-0.12, 0.12, -0.25, -0.12, -0.08, 0.06, 0.03, 'dash', 2).xf(frame_xf(p_hub - COL_AX * 0.50, [1, 0, 0], COL_AX)))
    # stalks
    for sx in (-1, 1):
        a = shroud_c + np.array([sx * 0.07, 0, 0])
        det.append(tube([tuple(a), tuple(a + np.array([sx * 0.15, -0.02, 0.02]))], 0.008, 6, 'black_satin'))
    # pedals
    for x, w in ((DRV_X + 0.17, 0.07), (DRV_X - 0.02, 0.12)):
        M = frame_xf(np.array([x, Y(0.40), 0.75]), [1, 0, 0], [0, 0.5, 1])
        det.append(rbox(-w / 2, w / 2, -0.10, 0.10, -0.01, 0.01, 0.01, 'rubber', 2).xf(M))
        det.append(tube([(x, Y(0.40) - 0.02, 0.82), (x, Y(0.30), 0.98)], 0.01, 6, 'steel_dark'))
    # driver's seat (suspension pedestal, armrests, headrest)
    det += driver_seat()
    # partition behind the driver: lower panel + clear upper screen + pipe rail
    BIG.append(rbox(-WI, -0.44, Y(1.66), Y(1.70), 0.66, 1.55, 0.015, 'lining', 2, axis='x'))
    det.append(tube(fillet_path([(-WI + 0.01, Y(1.68), 1.58), (-0.44, Y(1.68), 1.58), (-0.44, Y(1.68), 0.66)], 0.06, 4), 0.019, 10, 'stainless'))
    det.append(tube(fillet_path([(-0.44, Y(1.68), 1.20), (-0.44, Y(0.95), 1.20), (-0.44, Y(0.95), 0.66)], 0.06, 4), 0.017, 10, 'stainless'))
    det.append(rbox(-0.452, -0.43, Y(1.66), Y(1.10), 0.68, 1.18, 0.01, 'lining', 2, axis='x'))
    gl = [box(-WI + 0.02, -0.46, Y(1.675), Y(1.685), 1.60, 2.05, 'M_glass_clear')]
    det.append(tube([(-WI + 0.01, Y(1.68), 2.07), (-0.44, Y(1.68), 2.07), (-0.44, Y(1.68), Z_CEIL)], 0.015, 8, 'stainless'))
    # fare box next to the driver, facing the boarding passengers
    det += fare_box()
    # interior rear-view mirror at the top of the windscreen + convex cabin mirror; sun blind
    hous, face, M = interior_mirror()
    det.append(hous.xf(M))
    det.append(rbox(-WI + 0.05, 0.6, Y(0.18), Y(0.24), 2.30, 2.35, 0.02, 'dash_grey', 2, axis='x'))
    return det, dec, gl, (face, M)


def driver_seat():
    out = []
    x, sb = DRV_X, 1.50
    y = Y(sb)
    out.append(rbox(x - 0.20, x + 0.20, y - 0.45, y - 0.10, 0.665, 0.85, 0.03, 'black_plastic', 2))
    out.append(lathe([(0.0, 0.0), (0.12, 0.0), (0.12, 0.04), (0.09, 0.06), (0.09, 0.18), (0.0, 0.18)], 14, 'z', origin=(x, y - 0.28, 0.665), m='black_satin'))
    prof = rpoly([(y - 0.53, 0.90), (y - 0.08, 0.90), (y - 0.08, 1.00), (y - 0.30, 1.02), (y - 0.53, 1.01)], [0.04, 0.03, 0.04, 0.06, 0.04], 3)
    out.append(prism(prof, x - 0.25, x + 0.25, 'fabric', plane='yz'))
    prof = rpoly([(y - 0.10, 0.98), (y - 0.01, 0.98), (y + 0.09, 1.62), (y + 0.01, 1.64)], [0.03, 0.03, 0.04, 0.04], 3)
    out.append(prism(prof, x - 0.25, x + 0.25, 'fabric', plane='yz'))
    for sx in (-1, 1):
        prof = rpoly([(y - 0.10, 1.08), (y - 0.04, 1.40), (y + 0.06, 1.42), (y + 0.0, 1.06)], 0.02, 2)
        out.append(prism(prof, x + sx * 0.25 - 0.04, x + sx * 0.25 + 0.04, 'fabric', plane='yz'))
    prof = rpoly([(y + 0.05, 1.66), (y + 0.12, 1.66), (y + 0.15, 1.88), (y + 0.07, 1.88)], 0.03, 3)
    out.append(prism(prof, x - 0.14, x + 0.14, 'fabric', plane='yz'))
    for sx in (-1, 1):
        out.append(tube([(x + sx * 0.06, y + 0.07, 1.60), (x + sx * 0.06, y + 0.09, 1.70)], 0.006, 6, 'chrome'))
    # armrest (aisle side)
    out.append(rbox(x + 0.26, x + 0.32, y - 0.40, y - 0.02, 1.16, 1.22, 0.02, 'black_plastic', 2))
    return out


def fare_box():
    out = []
    x0, x1 = -0.40, -0.10
    y0, y1 = Y(0.98), Y(1.40)
    out.append(rbox(x0, x1, y0, y1, FL, 0.92, 0.03, 'fare_white', 2))
    prof = rpoly([(y0 - 0.02, 0.92), (y1 + 0.01, 0.92), (y1 + 0.01, 1.12), (y0 + 0.08, 1.22), (y0 - 0.02, 1.20)], 0.02, 2)
    out.append(prism(prof, x0 - 0.01, x1 + 0.01, 'fare_grey', plane='yz'))
    fm = image_mat('farebox', farebox_image(), 0.0, 0.35)
    # sloped top decal (display, IC reader, coin tray)
    p00 = np.array([x0 + 0.01, y1 + 0.0, 1.122]); p10 = np.array([x1 - 0.01, y1 + 0.0, 1.122])
    p01 = np.array([x0 + 0.01, y0 + 0.09, 1.222]); p11 = np.array([x1 - 0.01, y0 + 0.09, 1.222])
    out.append(decal_quad(tuple(p10 + [0, 0, 0.002]), tuple(p00 + [0, 0, 0.002]), tuple(p01 + [0, 0, 0.002]), tuple(p11 + [0, 0, 0.002]), fm))
    # card reader display on a stalk
    M = orient_towards(np.array([-0.25, Y(1.02), 1.40]), np.array([0.75, 0.0, 0.66]))
    out.append(tube([(-0.25, Y(1.02), 1.22), (-0.25, Y(1.02), 1.36)], 0.015, 8, 'fare_grey'))
    out.append(rbox(-0.09, 0.09, -0.07, 0.07, -0.03, 0.0, 0.012, 'fare_grey', 2).xf(M))
    out.append(rbox(-0.075, 0.075, -0.055, 0.055, 0.0, 0.002, 0.006, 'screen', 1).xf(M))
    return out


def interior_mirror():
    p = np.array([-0.08, Y(0.30), 2.22])
    n = mirror_normal(p) * np.array([1, 1, 1])
    # the cabin mirror looks down the aisle: blend with the direction to the eye
    a = EYE - p; a /= np.linalg.norm(a)
    n = a + np.array([0.0, 1.0, -0.15]); n /= np.linalg.norm(n)
    M = orient_towards(p, n)
    hous, face = mirror_head(0.34, 0.12, 0.035, 0.02, 'black_plastic', 0.008)
    stalk = tube([(0, 0.0, -0.02), (0, 0.10, -0.05)], 0.01, 6, 'black_satin')
    return join([hous, stalk]), face, M


def build():
    d, y = floors()
    emit(join(d), 'int_floors', 'Details2', td=0.35, sharp=40, recalc=True)
    emit(join(y), 'int_floor_lines', 'Details2', td=0.35, sharp=40, recalc=True)
    emit(join(side_linings()), 'int_linings', 'Details2', td=0.35, sharp=40, recalc=True)
    emit(join(ceiling()), 'int_ceiling', 'Details2', td=0.30, sharp=40, recalc=False)
    emit(join(end_linings()), 'int_end_linings', 'Details2', td=0.35, sharp=40, recalc=True)
    emit(join(wheelhouse_boxes()), 'int_wheelhouses', 'Details2', td=0.5, sharp=50, recalc=False)
    emit(join(pillar_trims()), 'int_pillars', 'Details', td=0.6, recalc=False)
    n = emit_seats()
    print('[interior] passenger seats:', n, flush=True)
    out, straps, buttons = poles_rails()
    emit(join(out), 'int_poles', 'Details', td=0.6, sharp=40, recalc=True)
    emit(join(straps), 'int_straps', 'Details', td=0.6, sharp=40, recalc=True)
    emit(join(buttons), 'int_buttons', 'Details', td=1.5, sharp=40, recalc=True)
    det, dec, gl, (face, M) = driver_station()
    emit(join(det), 'int_driver', 'Details', td=1.0, sharp=38, recalc=True)
    emit(join(BIG), 'int_driver_big', 'Details2', td=0.4, sharp=38, recalc=True)
    for i, g in enumerate(dec):
        emit(g, f'int_decal_{i}', 'Details', td=3.0, recalc=False, sharp=None)
    emit(join(gl), 'int_partition_glass', 'Glass', recalc=True)
    o = emit(face, 'mirrorface_interior', 'Details', td=0.3, recalc=False, sharp=None)
    o.matrix_world = Matrix(M.tolist())
    sw = emit(steering_wheel(), 'steering_wheel', 'Steering', td=1.6, sharp=45, recalc=True)
    # local +Z of the wheel object = column axis towards the driver (becomes glTF local +Y)
    sw.matrix_world = Matrix(frame_xf(HUB, [1, 0, 0], np.cross(COL_AX, [1, 0, 0])).tolist())


def steering_wheel():
    """Large bus steering wheel; wheel plane = local XY, column axis = local +Z (towards the driver)."""
    out = []
    R, r = 0.250, 0.0175
    n = 48
    rim = tube([(R * math.cos(2 * PI * i / n), R * math.sin(2 * PI * i / n), 0.0) for i in range(n)], r, 10, 'black_plastic', closed=True)
    out.append(rim)
    # hub pad and cover
    out.append(lathe([(0.0, 0.035), (0.06, 0.033), (0.085, 0.02), (0.09, -0.01), (0.07, -0.06), (0.05, -0.08)], 20, 'z', m='black_plastic'))
    out.append(lathe([(0.0, 0.037), (0.035, 0.036), (0.04, 0.034)], 16, 'z', m='dark_grey'))
    # three spokes: 3, 9 and 6 o'clock (6 o'clock = local +y, the side nearest to the driver)
    for ang, w in ((0, 0.060), (180, 0.060), (90, 0.075)):
        a = math.radians(ang)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        p0 = d * 0.07 + np.array([0, 0, -0.01]); p1 = d * (R - 0.005)
        mid = (p0 + p1) / 2 + np.array([0, 0, -0.012])
        out.append(sweep([(-w / 2, -0.008), (w / 2, -0.008), (w / 2 * 0.8, 0.008), (-w / 2 * 0.8, 0.008)], [tuple(p0), tuple(mid), tuple(p1)], 'black_plastic', up=(0, 0, 1)))
    return join(out)
