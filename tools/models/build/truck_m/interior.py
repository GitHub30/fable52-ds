"""Cab interior (right-hand drive, three seats) for the first-person view: floor, engine hump, inner skins, door cards,
headlining, back wall with window, sculpted dashboard with binnacle and centre stack, steering wheel and column,
pedals (incl. the instructor's auxiliary brake), gear and parking-brake levers, seats with belts, overhead shelf, mirrors."""
import math, os, numpy as np
from lib import *
import cab as C
from cabtrim import slab, on_surf, ring_wall

PI = math.pi
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(HERE), 'tmp', 'tex')
DX = -0.545                 # driver seat centre line (right-hand drive: right = -x)
MX = 0.0                    # middle seat
PX = 0.555                  # passenger seat
HUB = (DX, 0.80, 1.785)     # steering wheel hub centre (x, station, z)
COL_ANGLE = 60.0            # steering column angle from horizontal
EYE = (DX, 1.30, 2.24)      # assumed driver's eye point (x, station, z)
Z_FLOOR = 1.055
Z_HL = 2.470                # headlining
S_RW = 1.690                # inner face of the back wall trim
X_IN = 1.045                # inner face of the side trim (below the belt)


def P(x, s, z):
    return (x, Y(s), z)


# ----------------------------------------------------------------------------- printed faces
def cluster_image():
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    os.makedirs(TEX, exist_ok=True)
    path = os.path.join(TEX, 'cluster.png')
    W, H = 1024, 384
    img = Image.new('RGB', (W, H), (10, 10, 12))
    d = ImageDraw.Draw(img)
    fb = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'; fr = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    f = ImageFont.truetype(fb, 22); fs = ImageFont.truetype(fr, 15); ft = ImageFont.truetype(fb, 13)
    for cx, lab, mx, redfrom, unit in ((300, [str(i * 20) for i in range(8)], 7, 99, 'km/h'), (724, [str(i) for i in range(0, 5)], 4, 3.2, 'x1000r/min')):
        cy, r = 186, 150
        d.ellipse([cx - r - 10, cy - r - 10, cx + r + 10, cy + r + 10], fill=(36, 37, 40))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(12, 12, 14), outline=(150, 152, 158), width=3)
        nt = mx * 5
        for i in range(nt + 1):
            a = math.radians(225 - 270 * i / nt)
            r0 = r - (26 if i % 5 == 0 else 13)
            col = (238, 238, 238) if i / 5 < redfrom else (225, 40, 30)
            d.line([cx + r0 * math.cos(a), cy - r0 * math.sin(a), cx + (r - 6) * math.cos(a), cy - (r - 6) * math.sin(a)], fill=col, width=4 if i % 5 == 0 else 2)
        for i, t in enumerate(lab):
            a = math.radians(225 - 270 * i / mx)
            tw = d.textlength(t, font=f)
            d.text((cx + (r - 50) * math.cos(a) - tw / 2, cy - (r - 50) * math.sin(a) - 12), t, font=f, fill=(240, 240, 240))
        tw = d.textlength(unit, font=fs)
        d.text((cx - tw / 2, cy + 46), unit, font=fs, fill=(200, 200, 200))
        a = math.radians(225 - 270 * 0.03)
        d.line([cx, cy, cx + (r - 22) * math.cos(a), cy - (r - 22) * math.sin(a)], fill=(255, 70, 30), width=6)
        d.ellipse([cx - 20, cy - 20, cx + 20, cy + 20], fill=(40, 40, 44), outline=(90, 90, 96), width=2)
    d.rounded_rectangle([462, 90, 562, 290], 8, fill=(8, 14, 22), outline=(70, 72, 78), width=2)
    d.text((474, 104), 'ODO', font=ft, fill=(150, 200, 230)); d.text((474, 124), '012345', font=fs, fill=(190, 230, 250))
    d.text((474, 156), 'TRIP', font=ft, fill=(150, 200, 230)); d.text((474, 176), '  86.4', font=fs, fill=(190, 230, 250))
    for i in range(6):
        d.rectangle([474 + i * 13, 250 - i * 6, 484 + i * 13, 270], fill=(60, 200, 110) if i < 4 else (55, 60, 66))
    d.text((474, 218), 'FUEL', font=ft, fill=(150, 200, 230))
    for i, col in enumerate(((60, 200, 90), (240, 170, 30), (40, 120, 240), (220, 40, 30), (240, 170, 30), (60, 200, 90))):
        x = 60 + i * 40 if i < 3 else W - 60 - (i - 3) * 40
        d.ellipse([x - 9, 340, x + 9, 358], fill=tuple(c // 3 for c in col))
    for cx in (70, W - 70):
        d.arc([cx - 46, 120, cx + 46, 212], 200, 340, fill=(225, 225, 225), width=3)
        d.line([cx, 166, cx + 22, 136], fill=(255, 70, 30), width=3)
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    img.save(path)
    return path


def stack_image():
    from PIL import Image, ImageDraw, ImageFont
    path = os.path.join(TEX, 'stack.png')
    W, H = 512, 640
    img = Image.new('RGB', (W, H), (52, 53, 56))
    d = ImageDraw.Draw(img)
    fr = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    fs = ImageFont.truetype(fr, 14)
    d.rounded_rectangle([40, 30, 472, 150], 8, fill=(16, 16, 18), outline=(90, 92, 96), width=3)
    d.rectangle([150, 52, 362, 96], fill=(20, 48, 44)); d.text((166, 62), 'AM 1242   FM 82.5', font=fs, fill=(130, 240, 210))
    for cx in (92, 420):
        d.ellipse([cx - 30, 60, cx + 30, 120], fill=(34, 34, 37), outline=(120, 122, 128), width=3)
    for i in range(6):
        d.rounded_rectangle([150 + i * 36, 108, 178 + i * 36, 132], 3, fill=(52, 53, 57))
    d.rounded_rectangle([40, 172, 472, 250], 6, fill=(22, 22, 24), outline=(84, 86, 90), width=2)
    d.rectangle([70, 196, 300, 226], fill=(10, 12, 14)); d.text((316, 200), 'TACHO', font=fs, fill=(170, 170, 170))
    d.rounded_rectangle([40, 272, 472, 420], 8, fill=(30, 30, 33), outline=(84, 86, 90), width=2)
    for i, cx in enumerate((112, 256, 400)):
        d.ellipse([cx - 52, 294, cx + 52, 398], fill=(44, 44, 48), outline=(120, 122, 128), width=3)
        d.ellipse([cx - 32, 314, cx + 32, 378], fill=(22, 22, 24))
        a = math.radians((70, 100, 130)[i])
        d.line([cx, 346, cx + 44 * math.cos(a), 346 - 44 * math.sin(a)], fill=(240, 240, 240), width=5)
        if i == 0:
            d.arc([cx - 62, 284, cx + 62, 408], 180, 270, fill=(60, 110, 230), width=5); d.arc([cx - 62, 284, cx + 62, 408], 270, 360, fill=(230, 60, 40), width=5)
    for row in range(2):
        for i in range(5):
            x0 = 48 + i * 86; y0 = 442 + row * 90
            d.rounded_rectangle([x0, y0, x0 + 72, y0 + 74], 6, fill=(36, 36, 39), outline=(90, 92, 96), width=2)
            col = [(240, 170, 30), (60, 200, 90), (230, 230, 230), (230, 60, 40), (40, 120, 240)][(i + row) % 5]
            d.rectangle([x0 + 26, y0 + 12, x0 + 46, y0 + 18], fill=tuple(c // 2 for c in col))
            d.line([x0 + 20, y0 + 48, x0 + 52, y0 + 48], fill=(180, 180, 180), width=2)
    d.rounded_rectangle([206, 400, 306, 436], 5, fill=(150, 18, 14)); d.polygon([(256, 405), (276, 431), (236, 431)], outline=(250, 250, 250))
    img.save(path)
    return path


def decal_quad(p00, p10, p11, p01, m):
    """Quad with decal UVs; corner order: bottom-left, bottom-right, top-right, top-left as seen by the viewer."""
    return Geo([p00, p10, p11, p01], [(0, 1, 2, 3)], [m], duv=[(0, 0), (1, 0), (1, 1), (0, 1)])


# ----------------------------------------------------------------------------- shell
def S_side_in(s, z):
    p = np.array(C.S_side(s, z))
    p[..., 0] = p[..., 0] - 0.070
    return p


def shell():
    out = []
    out.append(box(-1.06, 1.06, Y(0.20), Y(S_RW + 0.02), Z_FLOOR - 0.012, Z_FLOOR, 'rubber_mat'))
    out.append(box(-1.06, 1.06, Y(0.17), Y(0.21), Z_FLOOR - 0.012, 1.69, 'dark_grey'))
    hump = rpoly([(-0.33, Z_FLOOR), (0.33, Z_FLOOR), (0.33, 1.25), (0.27, 1.31), (-0.27, 1.31), (-0.33, 1.25)], [0, 0, 0.05, 0.06, 0.06, 0.05], 4)
    out.append(prism(hump, Y(0.60), Y(S_RW), 'grey_trim', plane='xz'))
    out.append(prism([(Y(0.45), Z_FLOOR), (Y(0.60), Z_FLOOR), (Y(0.60), 1.31), (Y(0.56), 1.31)], -0.33, 0.33, 'grey_trim', plane='yz'))
    for cx in (DX, PX):
        out.append(prism(rrect(0.56, 0.62, 0.04, 3, cx=cx, cy=Y(0.68)), Z_FLOOR, Z_FLOOR + 0.008, 'rubber_mat', plane='xy'))
    return join(out)


def back_wall():
    wr = C.window_rear()
    poly = rpoly([(-1.05, Z_FLOOR), (1.05, Z_FLOOR), (1.05, Z_HL), (-1.05, Z_HL)], 0.04, 3)
    g = prism(poly, Y(S_RW), Y(S_RW) + 0.025, 'grey_trim_lt', holes=[offset_poly(wr, 0.02)], plane='xz')
    lip = prism(offset_poly(wr, 0.045), Y(S_RW) - 0.006, Y(S_RW), 'grey_trim', holes=[offset_poly(wr, 0.02)], plane='xz')
    return join([g, lip])


def headlining():
    def fn(x, s):
        x = np.asarray(x, dtype=np.float64); s = np.asarray(s, dtype=np.float64); x, s = np.broadcast_arrays(x, s)
        z = Z_HL + 0.025 * (1 - (x / 1.1) ** 2) - 0.01 * ((s - 1.05) / 0.7) ** 2
        return np.stack([x, Y(s), z], axis=-1)
    return grid(fn, np.linspace(-1.04, 1.04, 22), np.linspace(0.47, S_RW, 12), m='headliner', flip=True)


def inner_side():
    """Inner skin of the cab sides: door card zone with window holes, quarter trim behind the door."""
    S = S_side_in
    wm = C.window_main()
    zt = Z_HL - 0.005
    s_front = lambda z: float(C.s_df(z)) + 0.035
    card = [(s_front(Z_FLOOR + 0.02), Z_FLOOR + 0.02), (1.29, Z_FLOOR + 0.02), (1.29, zt - 0.05), (s_front(zt - 0.05), zt - 0.05)]
    card = rpoly(resample_closed(np.array(card), 0.08), 0.02, 2)
    gL = panel(S, card, [offset_poly(wm, 0.012), offset_poly(C.window_safe(), 0.012)], np.arange(0.4, 1.3, 0.12), np.arange(1.1, 2.45, 0.12),
               m='grey_trim', maxseg=0.06, flange=0.03, flip=True)
    gR = panel(S, card, [offset_poly(wm, 0.012)], np.arange(0.4, 1.3, 0.12), np.arange(1.1, 2.45, 0.12), m='grey_trim', maxseg=0.06, flange=0.03, flip=True)
    q = [(1.305, Z_FLOOR + 0.02), (S_RW - 0.01, Z_FLOOR + 0.02), (S_RW - 0.01, zt), (1.305, zt)]
    gq = panel(S, np.array(q), [], np.arange(1.35, 1.7, 0.1), np.arange(1.1, 2.45, 0.15), m='grey_trim_lt', maxseg=0.1, flange=0.03, flip=True)
    return gL, gR, gq


def window_reveal(poly):
    """Tunnel from the inner trim to the outer skin around a side window (keeps the cabin closed)."""
    p = resample_closed(offset_poly(poly, 0.012), 0.04)
    a = C.S_side(p[:, 0], p[:, 1]) - np.array([0.012, 0, 0])
    b = S_side_in(p[:, 0], p[:, 1])
    k = len(p)
    f = [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)]
    return Geo(np.vstack([a, b]), f, ['dark_grey'] * k)


def door_card_details():
    """Armrest with pull pocket, inner handle, window switch, speaker, map pocket, belt moulding (left door)."""
    S = S_side_in
    out = []
    prof = [(0.0, 0.0), (-0.075, 0.0), (-0.085, -0.012), (-0.085, -0.050), (-0.060, -0.075), (0.0, -0.090)]
    out.append(sweep(prof, [(X_IN, Y(s), 1.585) for s in np.linspace(0.62, 1.24, 8)], 'grey_trim', up=(0, 0, 1)))
    out.append(box(X_IN - 0.088, X_IN - 0.05, Y(0.98), Y(1.16), 1.586, 1.592, 'black_satin'))
    out.append(box(X_IN - 0.083, X_IN - 0.035, Y(0.70), Y(0.86), 1.586, 1.600, 'dark_grey'))
    for i in range(2):
        out.append(box(X_IN - 0.074, X_IN - 0.054, Y(0.73 + i * 0.06), Y(0.775 + i * 0.06), 1.600, 1.610, 'black_gloss'))
    out.append(slab(S, rpoly([(0.66, 1.74), (0.86, 1.74), (0.86, 1.80), (0.66, 1.80)], 0.02, 3), -0.012, 0.0, 'dark_grey'))
    out.append(slab(S, rpoly([(0.69, 1.758), (0.80, 1.758), (0.80, 1.782), (0.69, 1.782)], 0.01, 2), 0.0, 0.014, 'chrome_dark'))
    out.append(slab(S, rpoly([(0.50, 1.12), (1.20, 1.12), (1.20, 1.34), (0.50, 1.30)], 0.03, 3), 0.0, 0.040, 'grey_trim'))
    out.append(slab(S, rpoly([(0.52, 1.30), (1.18, 1.32), (1.18, 1.335), (0.52, 1.315)], 0.006, 2), 0.040, 0.046, 'grey_trim'))
    c = on_surf(S, 0.42, 1.42, 0.004)[0]
    out.append(lathe([(0.0, 0.0), (0.072, 0.0), (0.078, -0.004)], 18, (-1, 0, 0), tuple(c), m='black_plastic'))
    out.append(lathe([(0.084, -0.004), (0.084, 0.006), (0.076, 0.010)], 18, (-1, 0, 0), tuple(c), m='grey_trim'))
    out.append(sweep([(0.0, 0.0), (-0.030, 0.0), (-0.034, -0.016), (0.0, -0.030)], [(X_IN - 0.002, Y(s), C.Z_BELT + 0.005) for s in np.linspace(0.40, 1.27, 6)], 'grey_trim', up=(0, 0, 1)))
    return join(out)


def pillar_inner():
    """Inner copy of the windscreen surround (A pillars and header) with a reveal to the glass."""
    S = C.S_cab
    zz = np.linspace(1.67, Z_HL, 14)
    right = [(float(C.a_side(C.s_df(z) + 0.05, z)), float(z)) for z in zz]
    left = [(-a, z) for a, z in right[::-1]]
    wsp = C.ws_poly()
    gu = np.concatenate([np.arange(-0.9, 0.91, 0.15), C.A1 + np.linspace(0, C.ARC, 5), -(C.A1 + np.linspace(0, C.ARC, 5))])
    g = panel(S, np.array(right + left), [offset_poly(wsp, -0.040)], gu, np.arange(1.72, Z_HL, 0.1), m='grey_trim_lt', maxseg=0.06, flange=0.0, offset=0.055, flip=True)
    g.vn = None
    p = resample_closed(offset_poly(wsp, -0.040), 0.05)
    a = on_surf(S, p[:, 0], p[:, 1], -0.055); b = on_surf(S, p[:, 0], p[:, 1], -0.012)
    k = len(p)
    rev = Geo(np.vstack([a, b]), [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)], ['grey_trim'] * k)
    return join([g, rev])


# ----------------------------------------------------------------------------- dashboard
_DP = np.array([(0.16, 1.705), (0.30, 1.700), (0.44, 1.688), (0.53, 1.670), (0.575, 1.635), (0.592, 1.570), (0.596, 1.470), (0.585, 1.390),
                (0.555, 1.330), (0.47, 1.300)])
_DPS = spline(_DP, 6)
_DSEG = np.linalg.norm(np.diff(_DPS, axis=0), axis=1)
_DCUM = np.concatenate([[0], np.cumsum(_DSEG)]) / _DSEG.sum()


def dash_profile(t, x):
    """Section of the dash at parameter t (0 = windscreen base, 1 = lower edge); the stack bulges back near the centre."""
    s = np.interp(t, _DCUM, _DPS[:, 0]); z = np.interp(t, _DCUM, _DPS[:, 1])
    bx = np.clip(1 - np.abs((x - 0.09) / 0.23) ** 4, 0, 1)
    bz = np.clip((t - 0.30) / 0.25, 0, 1)
    s = s + 0.060 * bx * bz - 0.025 * bx * bz * (x - 0.09) / 0.23
    e = np.clip((np.abs(x) - 0.92) / 0.10, 0, 1)
    s = s - 0.05 * e * e * np.clip(t * 3, 0, 1)
    return s, z


def dash_fn(x, t):
    x = np.asarray(x, dtype=np.float64); t = np.asarray(t, dtype=np.float64); x, t = np.broadcast_arrays(x, t)
    s, z = dash_profile(t, x)
    return np.stack([x, Y(s), z], axis=-1)


def dashboard():
    out = []
    xs = np.concatenate([np.linspace(-1.035, -0.92, 4), np.linspace(-0.88, 0.88, 33), np.linspace(0.92, 1.035, 4)])
    ts = np.linspace(0, 1, 26)
    g = grid(dash_fn, xs, ts, m='grey_trim', flip=False)
    nt = len(ts) - 1
    g.m = ['dark_grey' if (i % nt) < 7 else 'grey_trim' for i in range(len(g.f))]
    out.append(g)
    for xe in (-1.035, 1.035):
        pts = [dash_fn(np.array([xe]), np.array([t]))[0] for t in ts]
        poly = [(p[1], p[2]) for p in pts] + [(Y(0.16), 1.30)]
        out.append(prism(poly, xe - 0.003, xe + 0.003, 'grey_trim', plane='yz'))
    out.append(prism([(Y(0.47), 1.30), (Y(0.58), 1.33), (Y(0.50), 1.12), (Y(0.40), 1.10)], -1.03, 1.03, 'grey_trim', plane='yz'))
    return join(out)


def dash_details():
    fn = dash_fn
    out = []; dec = []
    out.append(box(-0.85, 0.85, Y(0.200), Y(0.235), 1.704, 1.709, 'black_satin'))

    def vent(xc, w, h, t):
        p = fn(np.array([xc]), np.array([t]))[0]
        o = [box(xc - w / 2, xc + w / 2, p[1] - 0.004, p[1] + 0.006, p[2] - h / 2, p[2] + h / 2, 'black_satin')]
        for k in range(4):
            z = p[2] - h / 2 + 0.012 + k * (h - 0.024) / 3
            o.append(box(xc - w / 2 + 0.006, xc + w / 2 - 0.006, p[1] + 0.004, p[1] + 0.010, z - 0.003, z + 0.003, 'dark_grey'))
        return join(o)
    for xc in (-0.95, 0.95, -0.17, 0.33):
        out.append(vent(xc, 0.075 if abs(xc) > 0.5 else 0.07, 0.09, 0.42))
    p0 = fn(np.array([0.70]), np.array([0.58]))[0]
    out.append(box(0.42, 0.98, p0[1] - 0.004, p0[1] + 0.008, 1.40, 1.53, 'grey_trim_lt'))
    out.append(box(0.66, 0.74, p0[1] + 0.008, p0[1] + 0.016, 1.505, 1.520, 'black_satin'))
    pt = fn(np.array([0.70]), np.array([0.12]))[0]
    out.append(box(0.40, 0.98, pt[1] - 0.18, pt[1] + 0.02, pt[2] - 0.012, pt[2] + 0.004, 'black_satin'))
    sm = image_mat('stack', stack_image(), 0.0, 0.35)
    xa, xb = -0.08, 0.26
    za, zb = 1.36, 1.615

    def face(x, z):
        tt = float(np.interp(z, [1.30, 1.70], [0.95, 0.30]))
        return fn(np.array([x]), np.array([tt]))[0]
    pa = face(xa, za); pb = face(xb, za); pc = face(xb, zb); pd = face(xa, zb)
    e = np.array([0, 0.004, 0])
    dec.append(decal_quad(tuple(pb + e), tuple(pa + e), tuple(pd + e), tuple(pc + e), sm))
    zk = za + (zb - za) * (1 - 346 / 640)
    for xk in (0.225, 0.09, -0.045):
        pk = face(xk, zk)
        out.append(lathe([(0.0, 0.0), (0.024, 0.0), (0.022, 0.018), (0.0, 0.020)], 12, (0, 1, 0), tuple(pk + np.array([0, 0.004, 0])), m='black_satin'))
    return join(out), join(dec)


def binnacle():
    """Instrument cowl in front of the driver with the gauge face. Returns (cowl geo, gauge decal, rings)."""
    W = 0.250; n_e = 3.2
    zb = 1.60
    stations = np.linspace(0.36, 0.60, 7)
    phis = np.linspace(0.0, PI, 27)

    def ztop(s):
        t = min(max((s - 0.36) / 0.20, 0.0), 1.0)
        return 1.700 + (1.805 - 1.700) * t * t * (3 - 2 * t)

    def arch(phi, w, h):
        c = math.cos(phi); sn = math.sin(phi)
        return (w * math.copysign(abs(c) ** (2 / n_e), c), h * abs(sn) ** (2 / n_e))

    def s_lip(phi):
        return 0.635 + 0.035 * math.sin(phi) ** 2

    def s_face(z):
        return 0.600 - 0.30 * (z - 1.62)
    V = []; F = []; Mx = []
    rings = []
    for s in stations:
        ring = []
        for ph in phis:
            x, z = arch(ph, W + 0.02 * (s - 0.36), ztop(s) - zb)
            ring.append(len(V)); V.append((DX + x, Y(s), zb + z))
        rings.append(ring)
    hl = ztop(0.60) - zb
    lipo = []; lipi = []; face = []
    for ph in phis:
        x, z = arch(ph, W + 0.005, hl - 0.002)
        lipo.append(len(V)); V.append((DX + x, Y(s_lip(ph)), zb + z))
    for ph in phis:
        x, z = arch(ph, W - 0.018, hl - 0.020)
        lipi.append(len(V)); V.append((DX + x, Y(s_lip(ph) - 0.004), zb + z))
    for ph in phis:
        x, z = arch(ph, W - 0.018, hl - 0.020)
        face.append(len(V)); V.append((DX + x, Y(min(s_face(zb + z), s_lip(ph) - 0.008)), zb + z))
    rings.append(lipo)
    nphi = len(phis)
    for j in range(len(rings) - 1):
        for i in range(nphi - 1):
            F.append((rings[j][i], rings[j + 1][i], rings[j + 1][i + 1], rings[j][i + 1])); Mx.append('dark_grey')
    for i in range(nphi - 1):
        F.append((lipo[i], lipo[i + 1], lipi[i + 1], lipi[i])); Mx.append('dark_grey')
        F.append((lipi[i], face[i], face[i + 1], lipi[i + 1])); Mx.append('black_satin')
    F.append(tuple(face[::-1])); Mx.append('black_satin')
    F.append(tuple(rings[0])); Mx.append('dark_grey')
    g = Geo(V, F, Mx)
    cm = image_mat('cluster', cluster_image(), 0.0, 0.22)
    z0, z1 = 1.612, 1.765; hwid = 0.205; e = 0.004
    dq = decal_quad(P(DX + hwid, s_face(z0) + e, z0), P(DX - hwid, s_face(z0) + e, z0), P(DX - hwid, s_face(z1) + e, z1), P(DX + hwid, s_face(z1) + e, z1), cm)
    extra = []
    zc = z0 + (z1 - z0) * (1 - 186 / 384)
    for u in (300 / 1024, 724 / 1024):
        cx = DX + hwid - 2 * hwid * u
        rr = 2 * hwid * 160 / 1024
        ring = [(cx + rr * math.cos(t), Y(s_face(zc + rr * math.sin(t)) + 0.007), zc + rr * math.sin(t)) for t in np.linspace(0, 2 * PI, 25)[:-1]]
        extra.append(tube(ring, 0.0035, 5, 'chrome_dark', closed=True))
    return g, dq, join(extra)


def steering_wheel():
    """Steering wheel in its own frame: wheel plane = local XY, column axis = local +Z (towards the driver),
    local +Y = 6 o'clock (towards the driver's lap)."""
    out = []
    R, r = 0.225, 0.0175
    n = 48
    out.append(tube([(R * math.cos(2 * PI * i / n), R * math.sin(2 * PI * i / n), 0.0) for i in range(n)], r, 12, 'leather', closed=True))
    out.append(sellipsoid((0.0, 0.020, -0.030), (0.115, 0.095, 0.034), (0.45, 0.30), 28, 12, 'black_plastic'))
    out.append(lathe([(0.0, -0.10), (0.060, -0.10), (0.072, -0.06), (0.060, -0.035)], 16, 'z', m='black_plastic'))
    for ang, w in ((0, 0.062), (180, 0.062), (90, 0.075)):
        a = math.radians(ang)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        p0 = d * 0.085 + np.array([0, 0, -0.030]); p1 = d * (R - 0.004) + np.array([0, 0, -0.002])
        mid = (p0 + p1) / 2 + np.array([0, 0, -0.012])
        out.append(sweep([(-w / 2, -0.008), (w / 2, -0.008), (w / 2 * 0.8, 0.008), (-w / 2 * 0.8, 0.008)], [tuple(p0), tuple(mid), tuple(p1)], 'black_plastic', up=(0, 0, 1)))
    for sx in (-1, 1):
        out.append(cbox(sx * 0.140, 0.0, -0.008, 0.045, 0.030, 0.010, 'dark_grey'))
    return join(out)


def column_and_controls():
    out = []
    ca = math.radians(COL_ANGLE)
    ax = np.array([0.0, math.cos(ca), math.sin(ca)])
    hub = np.array(HUB)

    def p(t):
        q = hub - ax * t
        return (q[0], Y(q[1]), q[2])
    out.append(tube([p(0.10), p(0.30)], 0.058, 14, 'black_plastic'))
    out.append(tube([p(0.30), p(0.70)], 0.040, 10, 'black_plastic'))
    for sx, up in ((-1, 0.02), (1, -0.005)):
        q0 = np.array(p(0.14))
        q1 = q0 + np.array([sx * 0.19, -0.03, 0.02 + up])
        out.append(tube([tuple(q0), tuple(q1)], 0.009, 6, 'black_satin'))
        out.append(tube([tuple(q1), tuple(q1 + np.array([sx * 0.05, -0.008, 0.004]))], 0.013, 8, 'black_plastic'))
    for x, w, kind in ((DX + 0.17, 0.08, 'clutch'), (DX + 0.02, 0.09, 'brake'), (DX - 0.17, 0.065, 'acc')):
        if kind == 'acc':
            out.append(prism([(Y(0.30), Z_FLOOR + 0.01), (Y(0.46), Z_FLOOR + 0.01), (Y(0.47), Z_FLOOR + 0.03), (Y(0.31), Z_FLOOR + 0.22)], x - w / 2, x + w / 2, 'black_satin', plane='yz'))
        else:
            out.append(box(x - w / 2, x + w / 2, Y(0.42), Y(0.44), 1.22, 1.30, 'rubber'))
            out.append(tube([(x, Y(0.43), 1.29), (x, Y(0.30), 1.50)], 0.010, 6, 'black_satin'))
    # instructor's auxiliary brake pedal (passenger footwell) and its linkage
    out.append(box(PX - 0.07, PX + 0.03, Y(0.44), Y(0.46), 1.20, 1.28, 'rubber'))
    out.append(tube([(PX - 0.02, Y(0.45), 1.27), (PX - 0.02, Y(0.33), 1.46)], 0.010, 6, 'black_satin'))
    out.append(box(PX - 0.10, PX + 0.06, Y(0.30), Y(0.34), 1.44, 1.52, 'black_satin'))
    out.append(tube([(PX + 0.06, Y(0.36), 1.48), (DX, Y(0.36), 1.48)], 0.012, 6, 'chassis'))
    # manual gear lever on the hump beside the driver, with gaiter; parking brake lever at the stack foot
    gb = (DX + 0.33, 0.98, 1.31)
    out.append(lathe([(0.075, 0.0), (0.060, 0.03), (0.035, 0.08), (0.018, 0.12)], 12, (0, -0.15, 1), P(*gb), m='rubber'))
    out.append(tube([P(*gb), P(DX + 0.33, 0.90, 1.66)], 0.010, 8, 'chrome_dark'))
    out.append(sellipsoid(P(DX + 0.33, 0.895, 1.69), (0.028, 0.030, 0.034), (0.8, 0.8), 14, 8, 'black_gloss'))
    out.append(box(DX + 0.28, DX + 0.38, Y(0.90), Y(1.06), 1.305, 1.315, 'black_satin'))
    out.append(tube([P(0.30, 0.62, 1.40), P(0.30, 0.74, 1.40)], 0.012, 8, 'black_satin'))
    out.append(box(0.27, 0.33, Y(0.74), Y(0.80), 1.385, 1.415, 'red_plastic'))
    return join(out)


def seat(cx, w, kind):
    """Fabric seat built from rounded superellipsoid pads. kind: 'driver' | 'middle' | 'pass'."""
    soft = []; hard = []
    zc0 = 1.31 if kind != 'middle' else 1.33
    cu = sellipsoid((0.0, 0.0, 0.0), (w / 2, 0.24, 0.075), (0.32, 0.30), 28, 12, 'fabric_seat')
    v = cu.v
    v[:, 2] += -0.03 * (v[:, 1] / 0.24) - 0.012 * (1 - (v[:, 0] / (w / 2)) ** 2) * (v[:, 2] > 0)
    cu.v = v
    cu.move(cx, Y(1.24), zc0 + 0.135)
    soft.append(cu)
    bh = 0.58 if kind != 'middle' else 0.40
    br = sellipsoid((0.0, 0.0, 0.0), (w / 2, 0.065, bh / 2), (0.30, 0.30), 28, 14, 'fabric_seat')
    v = br.v
    front = v[:, 1] < 0
    v[:, 1] -= 0.025 * np.cos((v[:, 2] / (bh / 2)) * PI / 2) * front
    v[:, 1] += 0.020 * ((v[:, 0] / (w / 2)) ** 2) * front * 0
    br.v = v
    zb = zc0 + 0.20 + bh / 2
    br.rot('X', -14.0).move(cx, Y(1.53), zb)
    soft.append(br)
    if kind != 'middle':
        for sx in (-1, 1):
            bo = sellipsoid((0, 0, 0), (0.045, 0.07, bh / 2 - 0.08), (0.5, 0.5), 12, 10, 'fabric_seat2')
            bo.rot('X', -14.0).move(cx + sx * (w / 2 - 0.03), Y(1.505), zb - 0.02)
            soft.append(bo)
        hr = sellipsoid((0, 0, 0), (0.135, 0.055, 0.095), (0.4, 0.4), 20, 10, 'fabric_seat')
        top = np.array([0.0, math.sin(math.radians(14)) * (bh / 2), math.cos(math.radians(14)) * (bh / 2)])
        hc = np.array([cx, Y(1.53) + top[1] + 0.03, zb + top[2] + 0.13])
        hr.move(*hc)
        soft.append(hr)
        for dx in (-0.07, 0.07):
            hard.append(tube([(cx + dx, hc[1] - 0.01, hc[2] - 0.08), (cx + dx, hc[1] - 0.025, hc[2] - 0.16)], 0.007, 6, 'chrome_dark'))
        hard.append(box(cx - w / 2 + 0.03, cx + w / 2 - 0.03, Y(1.04), Y(1.48), Z_FLOOR, zc0 + 0.07, 'grey_trim'))
        for dx in (-0.16, 0.16):
            hard.append(box(cx + dx - 0.02, cx + dx + 0.02, Y(0.98), Y(1.50), zc0 + 0.06, zc0 + 0.075, 'black_satin'))
        sgn = -1 if cx < 0 else 1
        side_x = cx - sgn * (w / 2 + 0.005)
        hard.append(box(side_x - 0.012, side_x + 0.012, Y(1.30), Y(1.52), zc0 + 0.03, zc0 + 0.17, 'grey_trim'))
        hard.append(tube([(side_x - sgn * 0.01, Y(1.44), zc0 + 0.11), (side_x - sgn * 0.015, Y(1.33), zc0 + 0.13)], 0.009, 6, 'black_satin'))
        hard.append(tube([(cx - 0.12, Y(1.00), zc0 + 0.07), (cx + 0.12, Y(1.00), zc0 + 0.07)], 0.008, 6, 'black_satin'))
    else:
        hard.append(box(cx - w / 2 + 0.02, cx + w / 2 - 0.02, Y(1.05), Y(1.46), 1.30, zc0 + 0.07, 'grey_trim'))
    return join(soft), join(hard)


def seat_belts():
    out = []
    for cx, sx in ((DX, -1), (PX, 1)):
        xo = sx * (X_IN - 0.005)
        top = (xo, Y(1.50), 2.33)
        out.append(cbox(xo - sx * 0.015, Y(1.50), 2.33, 0.03, 0.06, 0.09, 'black_plastic'))
        sh = (cx + sx * 0.10, Y(1.56), 2.10)
        hip_in = (cx - sx * 0.27, Y(1.36), 1.53)
        hip_out = (cx + sx * 0.27, Y(1.40), 1.48)
        for a, b, up in ((top, sh, (1, 0, 0)), (sh, hip_in, (0, 1, 0)), (hip_out, hip_in, (0, 0, 1))):
            out.append(sweep([(-0.024, -0.0015), (0.024, -0.0015), (0.024, 0.0015), (-0.024, 0.0015)], [a, b], 'seatbelt', up=up))
        out.append(cbox(cx - sx * 0.27, Y(1.36), 1.50, 0.03, 0.04, 0.09, 'black_satin'))
        out.append(cbox(cx - sx * 0.27, Y(1.36), 1.56, 0.03, 0.04, 0.05, 'red_plastic'))
        x0, x1 = sorted((sx * (X_IN - 0.02), sx * (X_IN - 0.002)))
        out.append(box(x0, x1, Y(1.45), Y(1.55), Z_FLOOR + 0.25, 2.30, 'seatbelt'))
    return join(out)


def overhead():
    out = []
    zt = Z_HL
    prof = [(0.36, zt), (0.80, zt), (0.80, zt - 0.115), (0.76, zt - 0.150), (0.50, zt - 0.135), (0.38, zt - 0.06)]
    out.append(prism([(Y(s), z) for s, z in rpoly(prof, [0, 0, 0.02, 0.03, 0.03, 0.02], 2)], -1.00, 1.00, 'grey_trim_lt', plane='yz'))
    out.append(box(-0.96, 0.96, Y(0.79), Y(0.81), zt - 0.11, zt - 0.03, 'grey_trim'))
    out.append(box(-0.10, 0.10, Y(0.62), Y(0.72), zt - 0.151, zt - 0.140, 'lamp_white'))
    for x0, x1 in ((DX - 0.33, DX + 0.33), (PX - 0.33, PX + 0.33)):
        out.append(prism([(Y(0.33), zt - 0.07), (Y(0.35), zt - 0.065), (Y(0.37), zt - 0.235), (Y(0.35), zt - 0.24)], x0, x1, 'grey_trim_lt', plane='yz'))
    for sx in (-1, 1):
        z0, z1 = 1.90, 2.30
        pts = []
        for z, d in ((z0, 0.0), (z0 + 0.03, 0.05), (z1 - 0.03, 0.05), (z1, 0.0)):
            s = float(C.s_df(z)) + 0.02
            x = float(C.hw(z)) - 0.085 - d
            pts.append((sx * x, Y(s + d * 0.4), z))
        out.append(tube(fillet_path(pts, 0.02, 3), 0.013, 8, 'dark_grey'))
    out.append(tube(fillet_path([(0.98, Y(0.70), zt - 0.01), (0.94, Y(0.72), zt - 0.07), (0.94, Y(1.08), zt - 0.07), (0.98, Y(1.10), zt - 0.01)], 0.02, 3), 0.011, 6, 'dark_grey'))
    return join(out)


def interior_mirror():
    hous = prism(rrect(0.27, 0.075, 0.022, 3), -0.032, 0.0, 'black_plastic', plane='xz')
    face = Geo([(-0.125, 0.001, -0.029), (0.125, 0.001, -0.029), (0.125, 0.001, 0.029), (-0.125, 0.001, 0.029)], [(1, 0, 3, 2)], ['mirror'])
    stalk = tube([(0.0, -0.02, 0.03), (0.0, -0.05, 0.11)], 0.010, 6, 'black_plastic')
    M = Matrix.Translation(P(0.0, 0.42, Z_HL - 0.235)) @ Matrix.Rotation(math.radians(20.0), 4, 'Z') @ Matrix.Rotation(math.radians(5.0), 4, 'X')
    return hous + stalk, face, M


def instructor_mirror():
    """Second (instructor's) mirror on the passenger side of the header: chrome-faced, opaque Details."""
    g = prism(rrect(0.20, 0.065, 0.02, 3), -0.028, 0.0, 'black_plastic', plane='xz')
    g = g + prism(rrect(0.185, 0.052, 0.016, 3), 0.0, 0.002, 'chrome', plane='xz')
    g = g + tube([(0.0, -0.02, 0.025), (0.0, -0.03, 0.09)], 0.008, 6, 'black_plastic')
    M = Matrix.Translation(P(0.48, 0.43, Z_HL - 0.21)) @ Matrix.Rotation(math.radians(-30.0), 4, 'Z') @ Matrix.Rotation(math.radians(5.0), 4, 'X')
    return g, M


def build():
    emit(shell(), 'int_shell', 'Details', td=0.5, bevel=0.004)
    emit(back_wall(), 'int_backwall', 'Details', td=0.6)
    emit(headlining(), 'int_headlining', 'Details', td=0.5)
    gL, gR, gq = inner_side()
    emit(gL, 'int_side_L', 'Details', td=0.7)
    o = emit(gR, 'int_side_R', 'Details', td=0.7)
    o.matrix_world = Matrix.Diagonal((-1, 1, 1, 1))
    emit_lr(gq, 'int_quarter', 'Details', td=0.5)
    emit(window_reveal(C.window_main()) + window_reveal(C.window_safe()), 'int_reveal_L', 'Details', td=0.5, recalc=False)
    o = emit(window_reveal(C.window_main()), 'int_reveal_R', 'Details', td=0.5, recalc=False)
    o.matrix_world = Matrix.Diagonal((-1, 1, 1, 1))
    emit_lr(door_card_details(), 'door_card', 'Details', td=1.0, sharp=40)
    emit(pillar_inner(), 'int_pillars', 'Details', td=0.6)
    emit(dashboard(), 'dashboard', 'Details', td=1.0, recalc=False)
    dd, dec = dash_details()
    emit(dd, 'dash_details', 'Details', td=1.2, bevel=0.002)
    emit(dec, 'dash_decals', 'Details', td=3.0, recalc=False, sharp=None)
    bg, bdec, bex = binnacle()
    emit(bg, 'binnacle', 'Details', td=1.4, sharp=40, recalc=False)
    emit(bdec, 'binnacle_decal', 'Details', td=4.0, recalc=False, sharp=None)
    emit(bex, 'binnacle_rings', 'Details', td=0.8)
    sw = emit(steering_wheel(), 'steering_wheel', 'Steering', td=1.6, sharp=50)
    ca = math.radians(COL_ANGLE)
    zax = Vector((0.0, math.cos(ca), math.sin(ca)))
    yax = Vector((0.0, math.sin(ca), -math.cos(ca)))
    xax = yax.cross(zax)
    Mr = Matrix(((xax.x, yax.x, zax.x, 0), (xax.y, yax.y, zax.y, 0), (xax.z, yax.z, zax.z, 0), (0, 0, 0, 1)))
    sw.matrix_world = Matrix.Translation(P(*HUB)) @ Mr
    emit(column_and_controls(), 'column_controls', 'Details', td=1.0, sharp=40)
    for cx, w, kind in ((DX, 0.50, 'driver'), (MX, 0.40, 'middle'), (PX, 0.50, 'pass')):
        soft, hard = seat(cx, w, kind)
        emit(soft, 'seat_' + kind, 'Details', td=0.9, sharp=70)
        emit(hard, 'seat_base_' + kind, 'Details', td=0.6, sharp=40)
    emit(seat_belts(), 'seat_belts', 'Details', td=0.8)
    emit(overhead(), 'overhead', 'Details', td=0.8, sharp=35, bevel=0.004)
    hous, face, M = interior_mirror()
    o = emit(hous, 'int_mirror', 'Details', td=0.8, bevel=0.003)
    o.matrix_world = M
    o2 = emit(face, 'mirrorface_interior', 'Details', td=0.3, recalc=False, sharp=None)
    o2.matrix_world = M
    g, M = instructor_mirror()
    o = emit(g, 'instructor_mirror', 'Details', td=0.8)
    o.matrix_world = M
