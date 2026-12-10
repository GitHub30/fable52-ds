"""EV bus interior: low flat floor with a raised rear section, linings, ceiling with light strips and grab rails,
wheelhouse covers and seat podiums, blue seats (longitudinal at the front, forward-facing at the rear), orange
stanchions and handrails, red stop buttons, driver's station (dash, digital cluster, flat tilted bus wheel),
fare box, partition, interior mirror."""
import math, os, numpy as np
from lib import *
from shell import *
from parts import *
from parts import _font

WI = W0 - 0.045             # inner lining plane (|x|)
FL = 0.320                  # low floor
FM = 0.470                  # intermediate step
FR = 0.620                  # raised rear floor
S_STEP0, S_STEP1 = 4.90, 5.10
Z_CEIL = 2.560
S_IN0, S_IN1 = 0.12, 6.88
DRV_X = -0.56
HUB = np.array([DRV_X, Y(0.70), 1.255])
COL_ANG = 62.0              # steering column angle from horizontal (wheel plane tilted 28 deg from horizontal)
COL_AX = np.array([0.0, math.cos(math.radians(COL_ANG)), math.sin(math.radians(COL_ANG))])
PODIUM = 0.90               # seat podium height over the rear wheelhouses


def floor_z(s):
    return FL if s < S_STEP0 else (FR if s >= S_STEP1 else FM)


# ----------------------------------------------------------------------------- images
def cluster_image():
    """Digital instrument panel (TFT) for an electric bus."""
    from PIL import Image, ImageDraw
    path = os.path.join(TEX, 'cluster_ev.png')
    if os.path.exists(path):
        return path
    os.makedirs(TEX, exist_ok=True)
    W, H = 1024, 384
    img = Image.new('RGB', (W, H), (6, 8, 12))
    d = ImageDraw.Draw(img)
    f = _font(30); fs = _font(20); fb = _font(110)
    # speed (centre)
    d.ellipse([352, 22, 672, 342], outline=(40, 120, 200), width=6)
    for i in range(13):
        a = math.radians(225 - 270 * i / 12)
        r0, r1 = 135, 152
        d.line([(512 + r0 * math.cos(a), 182 - r0 * math.sin(a)), (512 + r1 * math.cos(a), 182 - r1 * math.sin(a))], fill=(220, 225, 230), width=3)
    d.text((512, 170), '0', font=fb, fill=(240, 244, 248), anchor='mm')
    d.text((512, 255), 'km/h', font=f, fill=(170, 180, 190), anchor='mm')
    # power / regen bar (left), battery state of charge (right)
    d.text((60, 40), 'POWER', font=fs, fill=(150, 160, 170))
    for i in range(10):
        c = (60, 200, 120) if i < 3 else (40, 44, 50)
        d.rounded_rectangle([60 + i * 26, 80, 80 + i * 26, 220], 4, fill=c)
    d.text((60, 240), 'CHARGE', font=fs, fill=(150, 160, 170))
    d.text((W - 300, 40), 'BATTERY', font=fs, fill=(150, 160, 170))
    d.rounded_rectangle([W - 300, 80, W - 60, 140], 8, outline=(200, 205, 210), width=3)
    d.rectangle([W - 294, 86, W - 120, 134], fill=(60, 200, 120))
    d.text((W - 300, 160), '72 %   118 km', font=f, fill=(230, 235, 240))
    d.text((W - 300, 220), 'READY', font=f, fill=(60, 200, 120))
    for i in range(9):
        c = [(255, 170, 0), (0, 200, 60), (230, 40, 30), (60, 120, 255)][i % 4]
        d.rounded_rectangle([90 + i * 96, 330, 126 + i * 96, 360], 6, fill=tuple(int(v * 0.4) for v in c))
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
    img = Image.new('RGB', (W, H), (150, 154, 158))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([30, 30, 482, 250], 20, fill=(60, 64, 70))
    d.rounded_rectangle([60, 60, 300, 220], 14, fill=(150, 175, 190), outline=(40, 40, 40), width=4)
    d.ellipse([330, 70, 450, 190], fill=(30, 110, 200))
    d.ellipse([350, 90, 430, 170], outline=(255, 255, 255), width=6)
    d.rectangle([60, 290, 450, 330], fill=(30, 30, 32))
    d.rectangle([60, 360, 250, 470], fill=(40, 42, 46))
    d.rectangle([290, 360, 450, 470], fill=(200, 200, 205))
    d.text((300, 380), 'IC', font=_font(60), fill=(30, 110, 200))
    img.save(path)
    return path


def info_screen_image():
    from PIL import Image, ImageDraw
    path = os.path.join(TEX, 'info_screen.png')
    if os.path.exists(path):
        return path
    W, H = 512, 288
    img = Image.new('RGB', (W, H), (240, 242, 244))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 60], fill=(30, 90, 200))
    d.text((20, 12), '次は  わかば中央', font=_font(34), fill=(255, 255, 255))
    for i in range(5):
        y = 100 + i * 36
        d.ellipse([30, y, 52, y + 22], fill=(30, 90, 200) if i else (220, 40, 40))
        d.text((70, y - 4), ['わかば中央', '教習所前', '市民公園', '駅東口', '港町'][i], font=_font(26), fill=(30, 30, 34))
    img.save(path)
    return path


# ----------------------------------------------------------------------------- floors, linings, ceiling
WELL_R = ARCH_R + 0.035
WELLS = ((S_FA, 0.68, FL), (S_RA, 0.70, FR))


def floors():
    det = []; yel = []
    s_a, s_b = S_IN0 + 0.02, S_IN1 - 0.02
    zr = [(s_a, S_STEP0, FL), (S_STEP0, S_STEP1, FM), (S_STEP1, s_b, FR)]
    for s0, s1, z in zr:
        # centre strip and the outer strips split round the wheel wells
        det.append(box(-0.68, 0.68, Y(s0), Y(s1), z - 0.03, z, 'floor_vinyl'))
        for sx in (1, -1):
            xin = 0.68
            for p0, p1 in ((s0, s1),):
                cuts = [(sc - WELL_R, sc + WELL_R) for sc, _, _ in WELLS]
                pieces = [(p0, p1)]
                for a, b in cuts:
                    nxt = []
                    for q0, q1 in pieces:
                        if b <= q0 or a >= q1:
                            nxt.append((q0, q1))
                        else:
                            if a > q0:
                                nxt.append((q0, a))
                            if b < q1:
                                nxt.append((b, q1))
                    pieces = nxt
                for q0, q1 in pieces:
                    a_, b_ = sorted((sx * xin, sx * WI))
                    det.append(box(a_, b_, Y(q0), Y(q1), z - 0.03, z, 'floor_vinyl'))
    # risers
    det.append(box(-WI, WI, Y(S_STEP0) - 0.005, Y(S_STEP0) + 0.005, FL - 0.03, FM, 'lining_dark'))
    det.append(box(-WI, WI, Y(S_STEP1) - 0.005, Y(S_STEP1) + 0.005, FM - 0.03, FR, 'lining_dark'))
    for s, z in ((S_STEP0, FM), (S_STEP1, FR)):
        yel.append(box(-WI, WI, Y(s) - 0.002, Y(s) + 0.045, z, z + 0.002, 'floor_yellow'))
    for s0, s1 in ((FD_S0, FD_S1), (MD_S0, MD_S1)):
        yel.append(box(WI - 0.07, WI + 0.04, Y(s0), Y(s1), FL, FL + 0.002, 'floor_yellow'))
    # wheelchair space marking (blue) opposite the entrance door
    yel.append(box(-WI + 0.05, -0.15, Y(2.98), Y(3.66), FL, FL + 0.0015, 'blue_sign'))
    return det, yel


def side_in(s, z):
    fn = offset_fn(wall, -0.030)
    uu = np.linspace(0.0, UTOT, 1400)
    p = fn(uu, np.full_like(uu, z))
    xs = p[:, 0]; ss = p[:, 1] - FRONT
    sel = ss < L / 2 if s < L / 2 else ss >= L / 2
    o = np.argsort(ss[sel])
    return float(np.interp(s, ss[sel][o], xs[sel][o]))


def front_in(x, z):
    fn = offset_fn(wall, -0.030)
    uu = np.linspace(0.0, UF + UC + 0.25, 400)
    p = fn(uu, np.full_like(uu, z))
    xs = p[:, 0]; ss = p[:, 1] - FRONT
    o = np.argsort(xs)
    return float(np.interp(abs(x), xs[o], ss[o]))


def openings(side):
    """Station ranges on a side where the lining must leave room (doors, emergency door)."""
    if side > 0:
        return [(FD_S0 - 0.02, FD_S1 + 0.02), (MD_S0 - 0.02, MD_S1 + 0.02)]
    return [(ED_S0 - 0.015, ED_S1 + 0.015)]


def split_wells(p0, p1):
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


def win_bottom(side, s):
    for s0, s1, z0, z1 in (WIN_L if side > 0 else WIN_R):
        if s0 - 0.03 <= s <= s1 + 0.03:
            return z0
    return None


def side_linings():
    out = []
    for side in (1, -1):
        x0 = side * WI
        s = S_SF + 0.02
        pieces = []
        for a, b in openings(side):
            pieces.append((s, a)); s = b
        pieces.append((s, S_SR - 0.02))
        # window bays define the lining top; between windows the lining goes up to the ceiling
        for a, b in pieces:
            if b - a < 0.02:
                continue
            cuts = sorted(set([a, b] + [v for s0, s1, z0, z1 in (WIN_L if side > 0 else WIN_R) for v in (s0 - 0.02, s1 + 0.02) if a < v < b]
                              + [v for v in (S_STEP0, S_STEP1) if a < v < b]))
            for p0, p1 in zip(cuts[:-1], cuts[1:]):
                if p1 - p0 < 0.01:
                    continue
                sm = 0.5 * (p0 + p1)
                zf = floor_z(sm)
                wb = win_bottom(side, sm)
                ztop = Z_CEIL - 0.08 if wb is None else wb - 0.005
                xa, xb = sorted((x0, x0 - side * 0.030))
                for q0, q1, low in split_wells(p0, p1):
                    zl = (ARCH_ZC + WELL_R) if not low else zf
                    out.append(box(xa, xb, Y(q0), Y(q1), zl, ztop, 'lining'))
                    if low:
                        xc, xd = sorted((x0 - side * 0.030, x0 - side * 0.09))
                        out.append(rbox(xc, xd, Y(q0), Y(q1), zf, zf + 0.12, 0.02, 'lining_dark', 2, axis='y'))
                if wb is not None:
                    xa2, xb2 = sorted((x0 + side * 0.01, x0 - side * 0.065))
                    out.append(rbox(xa2, xb2, Y(p0), Y(p1), ztop - 0.03, ztop, 0.010, 'lining_dark', 2, axis='y'))
                    # upper lining above the window (to the ceiling cove)
                    out.append(box(xa, xb, Y(p0), Y(p1), Z_WIN1 + 0.015, Z_CEIL - 0.06, 'lining'))
        # posts between the window openings (inside the frit band)
    return out


def ceiling():
    out = []
    prof = [(WI + 0.012, Z_WIN1 + 0.01), (WI - 0.03, Z_WIN1 + 0.06), (WI - 0.10, Z_CEIL - 0.035), (0.80, Z_CEIL - 0.035), (0.78, Z_CEIL - 0.004),
            (0.56, Z_CEIL), (0.0, Z_CEIL)]
    full = [(x, z) for x, z in prof] + [(-x, z) for x, z in prof[::-1][1:]]
    st = np.concatenate([np.linspace(S_IN0 + 0.04, S_SF + 0.02, 7), np.linspace(S_SR - 0.02, S_IN1 - 0.03, 7)])
    v = []; f = []
    k = len(full)
    for si in st:
        for x, z in full:
            xl = side_in(si, z) - 0.012
            v.append((float(np.clip(x, -xl, xl)), Y(si), z))
    for r in range(len(st) - 1):
        for j in range(k - 1):
            a = r * k + j
            f.append((a, a + 1, a + k + 1, a + k))
    out.append(Geo(np.array(v), f, ['ceiling'] * len(f)))
    for sx in (1, -1):
        out.append(rbox(sx * 0.62 - 0.06, sx * 0.62 + 0.06, Y(0.55), Y(6.55), Z_CEIL - 0.042, Z_CEIL - 0.03, 0.01, 'light_strip', 2, axis='y'))
        for s in np.arange(1.0, 6.5, 0.70):
            out.append(box(sx * (WI - 0.07) - 0.025, sx * (WI - 0.07) + 0.025, Y(s), Y(s + 0.26), Z_CEIL - 0.037, Z_CEIL - 0.033, 'black_satin'))
    # front header (behind the destination display) and rear header above the rear window
    xh = side_in(0.25, 2.40) - 0.01
    out.append(box(-xh, xh, Y(0.20), Y(0.30), 2.40, Z_CEIL, 'ceiling'))
    xh = side_in(6.80, 2.50) - 0.01
    out.append(box(-xh, xh, Y(6.80), Y(6.88), 2.50, Z_CEIL, 'ceiling'))
    # door mechanism covers above the doors
    for s0, s1 in ((FD_S0, FD_S1), (MD_S0, MD_S1)):
        out.append(rbox(WI - 0.20, WI - 0.01, Y(s0) - 0.05, Y(s1) + 0.05, 2.34, 2.50, 0.03, 'lining', 2, axis='y'))
    # passenger information screen hung from the ceiling behind the driver
    return out


def door_skins():
    """Inner trim panels of the two plug doors and of the emergency door (hide the painted outer skins)."""
    out = []
    for s0, s1 in ((FD_S0, FD_S1), (MD_S0, MD_S1)):
        out.append(rbox(W0 - 0.040, W0 - 0.031, Y(s0 + 0.03), Y(s1 - 0.03), D_Z0 + 0.03, D_RAIL - 0.005, 0.01, 'lining', 2, axis='y'))
        out.append(box(W0 - 0.046, W0 - 0.040, Y(s0 + 0.10), Y(s1 - 0.10), 0.85, 0.88, 'steel_dark'))
    xs = sorted((-(W0 - 0.040), -(W0 - 0.031)))
    out.append(rbox(xs[0], xs[1], Y(ED_S0 + 0.02), Y(ED_S1 - 0.02), ED_Z0 + 0.02, 1.30, 0.01, 'lining', 2, axis='y'))
    out.append(rbox(xs[0], xs[1], Y(ED_S0 + 0.02), Y(ED_S1 - 0.02), 2.45, ED_Z1 - 0.01, 0.01, 'lining', 2, axis='y'))
    for zz in (1.38, 1.42):
        pass
    out.append(rbox(-(W0 - 0.031) + 0.0, -(W0 - 0.031) + 0.05, Y(ED_S1 - 0.16), Y(ED_S1 - 0.06), 1.05, 1.10, 0.01, 'red_button', 2, axis='y'))
    return out


def end_linings():
    out = []
    fn_in = offset_fn(wall, -0.030)
    zz = np.linspace(FL, 1.02, 4)
    out.append(grid(fn_in, np.linspace(-(UF + UC + 0.02), UF + UC + 0.02, 29), zz, m='lining_dark', normals=True, flip=True))
    # rear wall: below the rear window, and the rear corners up to the window top
    fn_t = offset_fn(wall_t, -0.030)
    out.append(grid(fn_t, np.linspace(US1 + 0.02, TT - US1 - 0.02, 31), np.linspace(FR, 1.74, 4), m='lining', normals=True, flip=False))
    tw0 = float(rear_t(0.78, 2.0)); tw1 = float(rear_t(-0.78, 2.0))
    for ta, tb in ((US1 + 0.02, tw0), (tw1, TT - US1 - 0.02)):
        out.append(grid(fn_t, np.linspace(ta, tb, 8), np.linspace(1.74, Z_CEIL, 4), m='lining', normals=True, flip=False))
    return out


def wheelhouse_boxes():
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
            if sc == S_RA:
                continue       # the rear wells are covered by the seat podiums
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
            out.append(tube([(x0, Y(ss), z) for ss, z in path], 0.012, 6, 'lining_dark', cap=True))
    # podiums over the rear wells (rear seats stand on them)
    for sx in (1, -1):
        a, b = sorted((sx * 0.22, sx * WI))
        out.append(rbox(a, b, Y(S_STEP1 + 0.03), Y(6.14), FR - 0.01, PODIUM, 0.02, 'lining_dark', 2, axis='x'))
        out.append(box(a, b, Y(S_STEP1 + 0.03) - 0.003, Y(S_STEP1 + 0.03) + 0.04, PODIUM - 0.002, PODIUM + 0.002, 'floor_yellow'))
    # rear bench plinth (plan outline follows the rounded rear corners)
    ss = np.linspace(6.14, S_IN1 - 0.01, 12)
    xs = [min(WI, side_in(s_, 0.75) - 0.012) for s_ in ss]
    poly = [(x, Y(s_)) for x, s_ in zip(xs, ss)] + [(-x, Y(s_)) for x, s_ in zip(xs[::-1], ss[::-1])]
    out.append(prism(np.array(poly), FR - 0.01, PODIUM, 'lining_dark'))
    return out


def pillar_trims():
    out = []
    fn = offset_fn(wall, -0.028)
    for side in (1, -1):
        u0, u1 = WS_U_IN, float(us(0.40, 1))
        uu = np.linspace(u0, u1, 10) * side
        zz = np.linspace(1.00, 2.42, 8)
        out.append(grid(fn, uu, zz, m='dash', normals=True, flip=(side > 0)))
    return out


WS_U_IN = UF + 0.225


# ----------------------------------------------------------------------------- seats
def seat_unit(n=2, leg=True, long=False):
    """Seat for n persons in local coords: origin at the floor, centre of the unit, rear of the backrest at y=0;
    the seat faces -y. Returns (soft, hard)."""
    moq = 'moquette'
    w1 = 0.43
    W = n * w1
    soft = []; hard = []
    for i in range(n):
        cx = -W / 2 + w1 * (i + 0.5)
        prof = rpoly([(-0.45, 0.39), (-0.07, 0.39), (-0.07, 0.465), (-0.25, 0.485), (-0.45, 0.48)], [0.03, 0.03, 0.03, 0.05, 0.035], 3)
        soft.append(prism(prof, cx - w1 / 2 + 0.012, cx + w1 / 2 - 0.012, moq, plane='yz'))
        prof = rpoly([(-0.075, 0.47), (-0.005, 0.47), (0.065, 1.02), (0.035, 1.07), (-0.012, 1.05)], [0.02, 0.02, 0.03, 0.03, 0.03], 3)
        soft.append(prism(prof, cx - w1 / 2 + 0.015, cx + w1 / 2 - 0.015, moq, plane='yz'))
        prof = rpoly([(-0.005, 0.44), (0.015, 0.44), (0.088, 1.02), (0.068, 1.065)], 0.01, 2)
        hard.append(prism(prof, cx - w1 / 2 + 0.008, cx + w1 / 2 - 0.008, 'lining_dark', plane='yz'))
    hy = 0.075
    hard.append(tube(fillet_path([(-W / 2 + 0.02, hy - 0.02, 1.00), (-W / 2 + 0.02, hy, 1.12), (W / 2 - 0.02, hy, 1.12), (W / 2 - 0.02, hy - 0.02, 1.00)], 0.04, 4),
                     0.012, 8, 'orange_pole'))
    hard.append(box(-W / 2 + 0.01, W / 2 - 0.01, -0.43, -0.06, 0.35, 0.39, 'steel_dark'))
    if leg:
        hard.append(tube([(-W / 2 + 0.06, -0.30, 0.35), (-W / 2 + 0.06, -0.26, 0.02), (-W / 2 + 0.06, -0.26, 0.0)], 0.018, 8, 'steel_dark'))
        hard.append(cyl(0.035, 0.01, 10, 'z', (-W / 2 + 0.06, -0.26, 0.0), m='steel_dark'))
    hard.append(box(W / 2 - 0.02, W / 2 + 0.03, -0.40, -0.10, 0.30, 0.39, 'steel_dark'))
    return join(soft), join(hard)


def long_bench(n):
    """Longitudinal bench against the wall: local frame as seat_unit (faces -y), no aisle leg, plinth base."""
    so, ha = seat_unit(n, leg=False)
    ha = join([ha, box(-n * 0.215 + 0.01, n * 0.215 - 0.01, -0.42, -0.02, 0.0, 0.35, 'lining_dark')])
    return so, ha


def folding_seat():
    """Flip-up seat (folded) against the wall: local frame faces -y."""
    soft = [rbox(-0.20, 0.20, -0.09, -0.02, 0.55, 1.00, 0.03, 'moquette', 2),
            rbox(-0.20, 0.20, -0.08, -0.02, 1.05, 1.45, 0.03, 'moquette', 2)]
    hard = [box(-0.21, 0.21, -0.02, 0.0, 0.52, 1.48, 'lining_dark'), box(-0.03, 0.03, -0.06, -0.01, 0.0, 0.55, 'steel_dark')]
    return join(soft), join(hard)


def seat_places():
    """(proto, matrix) list. Local -y is the facing direction."""
    P = []
    def fwd(x, s_back, z):
        return np.array(Matrix.Translation((x, Y(s_back), z)))
    def facing_in(side, s_c, z, depth=0.0):
        # back against the wall on `side`, facing the aisle (towards -side*x)
        x = side * (WI - 0.01 - depth)
        M = Matrix.Translation((x, Y(s_c), z)) @ Matrix.Rotation(-side * PI / 2, 4, 'Z')
        return np.array(M)
    # right side behind the driver: 3-seat longitudinal bench
    P.append(('bench3', facing_in(-1, 2.33, FL, 0.10)))
    # left side between the doors: 2-seat longitudinal bench
    P.append(('bench2', facing_in(1, 3.06, FL, 0.10)))
    # right side wheelchair bay: two folded flip-up seats
    P.append(('fold', facing_in(-1, 3.12, FL)))
    P.append(('fold', facing_in(-1, 3.52, FL)))
    # raised rear: forward-facing doubles on the podiums, rear bench of four
    for sx in (1, -1):
        M = fwd(sx * (WI - 0.02 - 0.43), 6.06, PODIUM)
        if sx < 0:
            M = M @ np.diag([-1.0, 1.0, 1.0, 1.0])
        P.append(('double', M))
    P.append(('rear4', fwd(0.0, 6.84, PODIUM)))
    return P


def emit_seats():
    protos = {}
    defs = {'double': seat_unit(2, False), 'rear4': seat_unit(4, False),
            'bench3': long_bench(3), 'bench2': long_bench(2), 'fold': folding_seat()}
    for key, (so, ha) in defs.items():
        a = emit(so, f'seat_{key}_soft', 'Details', td=1.0, sharp=45, recalc=True, bevel=0.010, bevel_seg=2)
        b = emit(ha, f'seat_{key}_hard', 'Details', td=0.7, sharp=40, recalc=True)
        for o in (a, b):
            o.hide_render = True; o['proto'] = True
        protos[key] = (a, b)
    n = 0
    for i, (key, M) in enumerate(seat_places()):
        for o in protos[key]:
            d = dup(o, Matrix(M.tolist()), f'{o.name}_{i}')
            d.hide_render = False
            d['proto'] = False
        n += {'single': 1, 'double': 2, 'rear4': 4, 'bench3': 3, 'bench2': 2, 'fold': 1}[key]
    return n


# ----------------------------------------------------------------------------- poles, rails, buttons
def pole(x, s, z0, z1, r=0.0175):
    out = [cyl(r, z1 - z0, 10, 'z', (x, Y(s), z0), m='orange_pole', cap=False)]
    out.append(cyl(0.032, 0.012, 10, 'z', (x, Y(s), z0), m='steel'))
    out.append(cyl(0.032, 0.012, 10, 'z', (x, Y(s), z1 - 0.012), m='steel'))
    return out


def stop_button(M):
    g = [rbox(-0.030, 0.030, -0.042, 0.042, -0.01, 0.022, 0.012, 'yellow_plastic', 2),
         lathe([(0.0, 0.029), (0.015, 0.029), (0.017, 0.022)], 12, 'z', origin=(0, 0.008, 0), m='red_button'),
         rbox(-0.016, 0.016, -0.033, -0.020, 0.021, 0.024, 0.004, 'white_plastic', 1)]
    return [x.xf(M) for x in g]


STANCHIONS = [
    (0.95, FD_S0 - 0.06, FL), (0.95, FD_S1 + 0.07, FL), (-0.30, 1.72, FL), (0.32, 2.20, FL),
    (-0.32, 2.95, FL), (0.95, MD_S0 - 0.06, FL), (0.95, MD_S1 + 0.10, FL), (-0.35, 4.40, FL),
    (0.30, S_STEP0 - 0.04, FL), (-0.30, S_STEP0 - 0.04, FL), (0.36, 5.95, PODIUM), (-0.36, 5.95, PODIUM),
]


def poles_rails():
    out = []; buttons = []
    for x, s, z0 in STANCHIONS:
        out += pole(x, s, z0, Z_CEIL - 0.03)
        n = np.array([-np.sign(x), 0.0, 0.0]) if abs(x) < 0.9 else np.array([0.0, 1.0, 0.0])
        M = orient_towards(np.array([x, Y(s), 1.40]) + n * 0.02, n)
        buttons += stop_button(M)
    rails = [(0.56, 1.75, 6.40, 1.92), (-0.56, 1.75, 6.40, 1.92)]
    straps = []
    for x, s0, s1, z in rails:
        out.append(cyl(0.016, Y(s1) - Y(s0), 10, 'y', (x, Y(s0), z), m='orange_pole'))
        for s in np.linspace(s0 + 0.1, s1 - 0.1, max(2, int((s1 - s0) / 1.1) + 1)):
            out.append(tube([(x, Y(s), z), (x + np.sign(x) * 0.10, Y(s), z + 0.25), (x + np.sign(x) * 0.30, Y(s), Z_CEIL - 0.038)], 0.009, 6, 'stainless'))
        for s in np.arange(s0 + 0.2, s1 - 0.1, 0.30):
            straps.append(strap(x, Y(s), z))
    # door grab rails
    for s0, s1 in ((FD_S0, FD_S1), (MD_S0, MD_S1)):
        for ss in (s0 - 0.03, s1 + 0.03):
            out.append(tube(fillet_path([(WI - 0.02, Y(ss), 0.80), (WI - 0.07, Y(ss), 0.85), (WI - 0.07, Y(ss), 1.55), (WI - 0.02, Y(ss), 1.60)], 0.04, 3), 0.016, 8, 'orange_pole'))
    # handrails above the longitudinal benches
    out.append(tube(fillet_path([(-WI + 0.02, Y(1.75), 1.55), (-WI + 0.09, Y(1.78), 1.55), (-WI + 0.09, Y(2.88), 1.55), (-WI + 0.02, Y(2.91), 1.55)], 0.04, 3), 0.015, 8, 'orange_pole'))
    out.append(tube(fillet_path([(WI - 0.02, Y(2.50), 1.62), (WI - 0.09, Y(2.53), 1.62), (WI - 0.09, Y(3.62), 1.62), (WI - 0.02, Y(3.65), 1.62)], 0.04, 3), 0.015, 8, 'orange_pole'))
    # step rail at the raised rear floor
    out.append(tube(fillet_path([(0.30, Y(S_STEP0 - 0.04), 1.00), (0.30, Y(5.95), 1.00 + 0.0)], 0.04, 3), 0.015, 8, 'orange_pole'))
    out.append(tube(fillet_path([(-0.30, Y(S_STEP0 - 0.04), 1.00), (-0.30, Y(5.95), 1.00)], 0.04, 3), 0.015, 8, 'orange_pole'))
    # stop buttons on the walls
    for side, ss in ((1, (2.48, 3.66, 5.70)), (-1, (1.36, 2.53, 4.62, 5.70))):
        for s in ss:
            p = np.array([side * (WI - 0.03), Y(s), 1.38])
            buttons += stop_button(orient_towards(p, np.array([-side, 0.0, 0.0])))
    return out, straps, buttons


def strap(x, y, z):
    out = [box(x - 0.004, x + 0.004, y - 0.013, y + 0.013, z - 0.20, z + 0.02, 'orange_pole')]
    a = 0.070
    pts = [(x, y - a, z - 0.34), (x, y + a, z - 0.34), (x, y, z - 0.21)]
    out.append(tube(fillet_path(pts + [pts[0]], 0.02, 2), 0.009, 6, 'white_plastic', cap=False))
    return join(out)


# ----------------------------------------------------------------------------- driver's station
BIG = []


def driver_station():
    det = []; dec = []; gl = []
    PLAT = 0.64
    # raised driver's platform: inboard of the right front wheelhouse, and behind it (the arched well cover stands up between)
    BIG.append(rbox(-0.68, -0.30, Y(0.40), Y(1.62), FL - 0.01, PLAT, 0.02, 'lining_dark', 2, axis='x'))
    BIG.append(rbox(-WI, -0.68, Y(S_FA + WELL_R), Y(1.62), FL - 0.01, PLAT, 0.01, 'lining_dark', 1, axis='x'))
    det.append(box(-0.68, -0.30, Y(0.40), Y(1.62), PLAT, PLAT + 0.004, 'floor_vinyl'))
    det.append(box(-WI, -0.30, Y(1.62) - 0.04, Y(1.62), PLAT + 0.004, PLAT + 0.006, 'floor_yellow'))
    # left front: cabinet over the left wheelhouse (inner wall inboard of the well, top plate above it)
    BIG.append(rbox(0.56, 0.68, Y(0.42), Y(FD_S0 - 0.04), FL - 0.01, 0.93, 0.02, 'cabinet', 2, axis='x'))
    BIG.append(rbox(0.56, WI, Y(0.42), Y(FD_S0 - 0.04), 0.93, 0.96, 0.012, 'cabinet', 2, axis='x'))
    # dashboard: profiles (s, z) extruded across x in slices that follow the rounded corners
    prof0 = [(0.10, PLAT), (0.10, 1.04), (0.24, 1.10), (0.40, 1.13), (0.47, 1.10), (0.46, 0.92), (0.52, 0.80), (0.52, PLAT)]
    rr0 = [0, 0.02, 0.05, 0.04, 0.02, 0.05, 0.03, 0]
    prof1 = [(0.10, FL), (0.10, 1.02), (0.24, 1.06), (0.36, 1.05), (0.38, 0.96), (0.38, FL)]
    rr1 = [0, 0.02, 0.04, 0.03, 0.03, 0]

    def dash_slices(prof, rr, xa, xb, m):
        xs = [xa] + [x for x in (-1.06, -1.00, -0.94, 0.94, 1.00, 1.06) if xa < x < xb] + [xb]
        for x0, x1 in zip(xs[:-1], xs[1:]):
            xo = max(abs(x0), abs(x1))
            p2 = [(max(s_, front_in(xo, z) + 0.012) if s_ < 0.3 else s_, z) for s_, z in prof]
            q = rpoly([(Y(s_), z) for s_, z in p2], rr, 3)
            det.append(prism(q, x0, x1, m, plane='yz'))
    dash_slices(prof0, rr0, -WI, -0.28, 'dash')
    dash_slices(prof1, rr1, -0.28, WI - 0.02, 'cabinet')
    # black dash top over the passenger-side cabinets
    det.append(rbox(-0.28, WI - 0.05, Y(0.14), Y(0.37), 1.02, 1.065, 0.015, 'dash', 2, axis='x'))
    # cabinet doors (panel lines) on the passenger side
    for x0, x1 in ((-0.20, 0.22), (0.26, 0.68)):
        det.append(rbox(x0, x1, Y(0.381), Y(0.384), 0.50, 0.94, 0.01, 'lining', 1, axis='y'))
        det.append(box(x1 - 0.06, x1 - 0.02, Y(0.386), Y(0.392), 0.86, 0.875, 'steel_dark'))
    # centre console with switches and the radio / ticket controls (left of the wheel)
    prof = rpoly([(Y(0.30), PLAT), (Y(0.30), 1.12), (Y(0.50), 1.12), (Y(0.60), PLAT)], [0, 0.02, 0.02, 0], 2)
    det.append(prism(prof, -0.30, -0.18, 'dash_grey', plane='yz'))
    # binnacle hood over the digital cluster
    hood = [(0.30, 1.12), (0.34, 1.245), (0.46, 1.26), (0.50, 1.22), (0.44, 1.19), (0.43, 1.12)]
    hood = rpoly([(Y(s), z) for s, z in hood], [0, 0.03, 0.03, 0.015, 0.02, 0], 3)
    det.append(prism(hood, DRV_X - 0.24, DRV_X + 0.24, 'dash', plane='yz'))
    cm = image_mat('cluster_ev', cluster_image(), 0.0, 0.20)
    c0 = np.array([DRV_X, Y(0.438), 1.160])
    M = orient_towards(c0, np.array([0.0, 0.90, 0.44]))
    dec.append(decal_rect(0.40, 0.15, 0.001, cm).xf(M))
    det.append(rbox(-0.215, 0.215, -0.085, 0.085, -0.03, 0.0, 0.02, 'black_satin', 3).xf(M))
    # switch panels and a small monitor on the console
    sm = image_mat('switches', switch_image('switches', 6, 3, 1), 0.0, 0.35)
    sm2 = image_mat('switches2', switch_image('switches2', 4, 4, 7), 0.0, 0.35)
    M = orient_towards(np.array([-0.94, Y(0.47) + 0.012, 1.00]), np.array([0.0, 0.99, 0.12]))
    dec.append(decal_rect(0.20, 0.12, 0.002, sm).xf(M))
    det.append(rbox(-0.105, 0.105, -0.065, 0.065, -0.02, 0.001, 0.01, 'black_satin', 2).xf(M))
    M2 = orient_towards(np.array([-0.24, Y(0.555), 0.92]), np.array([0.0, 0.99, 0.13]))
    dec.append(decal_rect(0.10, 0.30, 0.0035, sm2).xf(M2))
    Mm = orient_towards(np.array([-0.24, Y(0.33), 1.20]), np.array([0.0, 0.97, 0.25]))
    det.append(rbox(-0.09, 0.09, -0.06, 0.06, -0.025, 0.0, 0.01, 'black_satin', 2).xf(Mm))
    det.append(rbox(-0.08, 0.08, -0.05, 0.05, 0.0, 0.003, 0.006, 'screen', 1).xf(Mm))
    # defroster outlets
    for x in (-0.95, -0.62, -0.20, 0.30, 0.75):
        det.append(rbox(x - 0.12, x + 0.12, Y(0.15), Y(0.20), 1.04 + (0.06 if x < -0.3 else 0.0), 1.05 + (0.06 if x < -0.3 else 0.0) + 0.012, 0.01, 'black_satin', 2))
    # steering column
    p_hub = HUB
    det.append(tube([tuple(p_hub - COL_AX * 0.06), tuple(p_hub - COL_AX * 0.28)], 0.040, 12, 'dash_grey'))
    shroud_c = p_hub - COL_AX * 0.15
    Ms = frame_xf(shroud_c, [1, 0, 0], COL_AX)
    det.append(rbox(-0.07, 0.07, -0.12, 0.09, -0.055, 0.065, 0.028, 'dash', 3).xf(Ms))
    det.append(tube([tuple(p_hub - COL_AX * 0.28), tuple(p_hub - COL_AX * 0.62)], 0.032, 10, 'steel_dark'))
    for sx in (-1, 1):
        a = shroud_c + np.array([sx * 0.065, 0, 0])
        det.append(tube([tuple(a), tuple(a + np.array([sx * 0.14, -0.02, 0.02]))], 0.007, 6, 'black_satin'))
    # pedals
    for x, w in ((DRV_X + 0.16, 0.07), (DRV_X - 0.02, 0.11)):
        M = frame_xf(np.array([x, Y(0.36), PLAT + 0.10]), [1, 0, 0], [0, 0.5, 1])
        det.append(rbox(-w / 2, w / 2, -0.09, 0.09, -0.01, 0.01, 0.01, 'rubber', 2).xf(M))
        det.append(tube([(x, Y(0.36) - 0.02, PLAT + 0.16), (x, Y(0.26), PLAT + 0.30)], 0.009, 6, 'steel_dark'))
    det += driver_seat(PLAT)
    # partition behind the driver (lower panel + clear upper screen + rails)
    BIG.append(rbox(-WI, -0.34, Y(1.64), Y(1.68), PLAT, 1.50, 0.015, 'lining', 2, axis='x'))
    det.append(tube(fillet_path([(-WI + 0.01, Y(1.66), 1.53), (-0.34, Y(1.66), 1.53), (-0.34, Y(1.66), PLAT)], 0.06, 4), 0.017, 10, 'orange_pole'))
    gl.append(box(-WI + 0.02, -0.36, Y(1.655), Y(1.665), 1.55, 1.98, 'M_glass_clear'))
    det.append(tube([(-WI + 0.01, Y(1.66), 2.00), (-0.34, Y(1.66), 2.00), (-0.34, Y(1.66), Z_CEIL - 0.03)], 0.014, 8, 'orange_pole'))
    det += fare_box()
    hous, face, M = interior_mirror()
    det.append(hous.xf(M))
    # sun blind roller under the header
    det.append(rbox(-WI + 0.05, 0.6, Y(0.17), Y(0.23), 2.36, 2.40, 0.02, 'dash_grey', 2, axis='x'))
    # passenger information screen hung from the ceiling behind the front door
    Mi = orient_towards(np.array([0.30, Y(1.30), 2.32]), np.array([0.0, 1.0, -0.08]))
    det.append(rbox(-0.23, 0.23, -0.14, 0.14, -0.04, 0.0, 0.015, 'black_satin', 2).xf(Mi))
    dec.append(decal_rect(0.42, 0.236, 0.001, image_mat('info_screen', info_screen_image(), 0.0, 0.2)).xf(Mi))
    det.append(tube([(0.30, Y(1.32), 2.44), (0.30, Y(1.32), Z_CEIL - 0.01)], 0.012, 8, 'steel_dark'))
    return det, dec, gl, (face, M)


def driver_seat(plat):
    out = []
    x, sb = DRV_X, 1.38
    y = Y(sb)
    z0 = plat
    out.append(rbox(x - 0.10, x + 0.20, y - 0.44, y - 0.10, z0, z0 + 0.16, 0.03, 'black_plastic', 2))
    out.append(lathe([(0.0, 0.0), (0.11, 0.0), (0.11, 0.04), (0.08, 0.06), (0.08, 0.16), (0.0, 0.16)], 14, 'z', origin=(x, y - 0.28, z0), m='black_satin'))
    prof = rpoly([(y - 0.52, z0 + 0.22), (y - 0.08, z0 + 0.22), (y - 0.08, z0 + 0.32), (y - 0.30, z0 + 0.34), (y - 0.52, z0 + 0.33)], [0.04, 0.03, 0.04, 0.06, 0.04], 3)
    out.append(prism(prof, x - 0.25, x + 0.25, 'fabric', plane='yz'))
    prof = rpoly([(y - 0.10, z0 + 0.30), (y - 0.01, z0 + 0.30), (y + 0.08, z0 + 0.92), (y + 0.00, z0 + 0.94)], [0.03, 0.03, 0.04, 0.04], 3)
    out.append(prism(prof, x - 0.25, x + 0.25, 'fabric', plane='yz'))
    for sx in (-1, 1):
        prof = rpoly([(y - 0.10, z0 + 0.40), (y - 0.04, z0 + 0.70), (y + 0.06, z0 + 0.72), (y + 0.0, z0 + 0.38)], 0.02, 2)
        out.append(prism(prof, x + sx * 0.25 - 0.04, x + sx * 0.25 + 0.04, 'fabric', plane='yz'))
    prof = rpoly([(y + 0.04, z0 + 0.96), (y + 0.11, z0 + 0.96), (y + 0.14, z0 + 1.16), (y + 0.06, z0 + 1.16)], 0.03, 3)
    out.append(prism(prof, x - 0.13, x + 0.13, 'fabric', plane='yz'))
    for sx in (-1, 1):
        out.append(tube([(x + sx * 0.06, y + 0.06, z0 + 0.90), (x + sx * 0.06, y + 0.08, z0 + 0.98)], 0.006, 6, 'chrome'))
    out.append(rbox(x + 0.26, x + 0.32, y - 0.38, y - 0.02, z0 + 0.48, z0 + 0.54, 0.02, 'black_plastic', 2))
    return out


def fare_box():
    out = []
    x0, x1 = -0.32, -0.06
    y0, y1 = Y(1.02), Y(1.36)
    out.append(rbox(x0, x1, y0, y1, FL, 0.88, 0.03, 'fare_white', 2))
    prof = rpoly([(y0 - 0.02, 0.88), (y1 + 0.01, 0.88), (y1 + 0.01, 1.06), (y0 + 0.08, 1.15), (y0 - 0.02, 1.13)], 0.02, 2)
    out.append(prism(prof, x0 - 0.01, x1 + 0.01, 'fare_grey', plane='yz'))
    fm = image_mat('farebox', farebox_image(), 0.0, 0.35)
    p00 = np.array([x0 + 0.01, y1, 1.062]); p10 = np.array([x1 - 0.01, y1, 1.062])
    p01 = np.array([x0 + 0.01, y0 + 0.09, 1.152]); p11 = np.array([x1 - 0.01, y0 + 0.09, 1.152])
    out.append(decal_quad(tuple(p10 + [0, 0, 0.002]), tuple(p00 + [0, 0, 0.002]), tuple(p01 + [0, 0, 0.002]), tuple(p11 + [0, 0, 0.002]), fm))
    M = orient_towards(np.array([-0.19, Y(1.05), 1.34]), np.array([0.75, 0.0, 0.66]))
    out.append(tube([(-0.19, Y(1.05), 1.15), (-0.19, Y(1.05), 1.30)], 0.014, 8, 'fare_grey'))
    out.append(rbox(-0.08, 0.08, -0.065, 0.065, -0.03, 0.0, 0.012, 'fare_grey', 2).xf(M))
    out.append(rbox(-0.068, 0.068, -0.05, 0.05, 0.0, 0.002, 0.006, 'screen', 1).xf(M))
    return out


def interior_mirror():
    p = np.array([-0.10, Y(0.30), 2.25])
    a = EYE - p; a /= np.linalg.norm(a)
    n = a + np.array([0.0, 1.0, -0.12]); n /= np.linalg.norm(n)
    M = orient_towards(p, n)
    hous, face = mirror_head(0.30, 0.11, 0.032, 0.02, 'black_plastic', 0.008)
    stalk = tube([(0, 0.0, -0.02), (0, 0.10, -0.05)], 0.009, 6, 'black_satin')
    return join([hous, stalk]), face, M


def steering_wheel():
    """Bus steering wheel (diameter 0.46 m); wheel plane = local XY, column axis = local +Z (towards the driver)."""
    out = []
    R, r = 0.230, 0.0170
    n = 48
    out.append(tube([(R * math.cos(2 * PI * i / n), R * math.sin(2 * PI * i / n), 0.0) for i in range(n)], r, 10, 'black_plastic', closed=True))
    out.append(lathe([(0.0, 0.035), (0.06, 0.033), (0.085, 0.02), (0.09, -0.01), (0.07, -0.06), (0.05, -0.08)], 20, 'z', m='black_plastic'))
    out.append(lathe([(0.0, 0.037), (0.035, 0.036), (0.04, 0.034)], 16, 'z', m='dark_grey'))
    for ang, w in ((0, 0.055), (180, 0.055), (90, 0.070)):
        a = math.radians(ang)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        p0 = d * 0.07 + np.array([0, 0, -0.01]); p1 = d * (R - 0.005)
        mid = (p0 + p1) / 2 + np.array([0, 0, -0.012])
        out.append(sweep([(-w / 2, -0.008), (w / 2, -0.008), (w / 2 * 0.8, 0.008), (-w / 2 * 0.8, 0.008)], [tuple(p0), tuple(mid), tuple(p1)], 'black_plastic', up=(0, 0, 1)))
    return join(out)


def build():
    d, y = floors()
    emit(join(d), 'int_floors', 'Details2', td=0.35, sharp=40, recalc=True)
    emit(join(y), 'int_floor_lines', 'Details2', td=0.35, sharp=40, recalc=True)
    emit(join(side_linings()), 'int_linings', 'Details2', td=0.35, sharp=40, recalc=True)
    emit(join(ceiling()), 'int_ceiling', 'Details2', td=0.30, sharp=40, recalc=False)
    emit(join(door_skins()), 'int_door_skins', 'Details2', td=0.4, sharp=40, recalc=True)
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
    sw.matrix_world = Matrix(frame_xf(HUB, [1, 0, 0], np.cross(COL_AX, [1, 0, 0])).tolist())
