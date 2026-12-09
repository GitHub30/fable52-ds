"""Cab interior (right-hand drive): floor, dashboard, binnacle, centre stack, steering, seats, bunk, door cards, trim."""
import math, os, numpy as np
from lib import *
import cab as C
from cabtrim import slab, on_surf

PI = math.pi
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(HERE), 'tmp', 'tex')
DX = -0.52                 # driver seat centre line
PX = 0.56                  # passenger seat centre line
HUB = (DX, 0.905, 1.975)   # steering wheel hub centre (x, station, z)
COL_TILT = 27.0            # column axis from vertical (deg), leaning towards the driver
EYE = (DX, 1.30, 2.46)     # assumed driver's eye point (x, station, z)
ZT = C.Z_TOP


def cluster_image():
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(TEX, exist_ok=True)
    path = os.path.join(TEX, 'cluster.png')
    W, H = 1024, 300
    img = Image.new('RGB', (W, H), (8, 8, 10))
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 20)
        fs = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 14)
    except Exception:
        f = fs = ImageFont.load_default()
    for cx, lab, mx, redfrom in ((215, [str(i * 20) for i in range(8)], 7, 99), (809, [str(i * 5) for i in range(7)], 6, 4.6)):
        cy, r = 150, 128
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(14, 14, 16), outline=(60, 62, 66), width=4)
        for i in range(mx * 5 + 1):
            a = math.radians(225 - 270 * i / (mx * 5))
            r0 = r - (22 if i % 5 == 0 else 12)
            col = (230, 230, 230) if i / 5 < redfrom else (220, 40, 30)
            d.line([cx + r0 * math.cos(a), cy - r0 * math.sin(a), cx + (r - 5) * math.cos(a), cy - (r - 5) * math.sin(a)], fill=col, width=3 if i % 5 == 0 else 1)
        for i, t in enumerate(lab):
            a = math.radians(225 - 270 * i / mx)
            d.text((cx + (r - 42) * math.cos(a) - 10, cy - (r - 42) * math.sin(a) - 10), t, font=f, fill=(235, 235, 235))
        a = math.radians(225 - 270 * 0.22)
        d.line([cx, cy, cx + (r - 26) * math.cos(a), cy - (r - 26) * math.sin(a)], fill=(240, 60, 30), width=5)
        d.ellipse([cx - 16, cy - 16, cx + 16, cy + 16], fill=(30, 30, 32))
    d.text((180, 205), 'km/h', font=fs, fill=(200, 200, 200)); d.text((762, 205), 'x100 r/min', font=fs, fill=(200, 200, 200))
    # centre multi-information display
    d.rounded_rectangle([400, 40, 624, 250], 10, fill=(10, 18, 30), outline=(50, 52, 58), width=3)
    d.rectangle([416, 60, 608, 96], fill=(18, 40, 70)); d.text((426, 66), 'ECO  D  5', font=f, fill=(140, 220, 255))
    for i in range(8):
        d.rectangle([420 + i * 23, 120 + (7 - i) * 6, 438 + i * 23, 176], fill=(40, 190, 90) if i < 6 else (60, 70, 80))
    d.text((420, 188), '123456 km', font=fs, fill=(210, 210, 210)); d.text((420, 212), 'AIR 8.2   FUEL 3/4', font=fs, fill=(170, 200, 170))
    # small gauges and tell-tales
    for cx in (350, 674):
        d.arc([cx - 40, 190, cx + 40, 270], 200, 340, fill=(220, 220, 220), width=3)
        d.line([cx, 230, cx + 14, 202], fill=(240, 60, 30), width=3)
    for i, col in enumerate(((40, 200, 80), (240, 180, 30), (40, 120, 240), (220, 40, 30))):
        d.ellipse([452 + i * 34, 262, 470 + i * 34, 280], fill=tuple(c // 3 for c in col))
    img.save(path)
    return path


def stack_image():
    from PIL import Image, ImageDraw, ImageFont
    path = os.path.join(TEX, 'stack.png')
    W, H = 640, 520
    img = Image.new('RGB', (W, H), (16, 16, 18))
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 18)
    except Exception:
        f = ImageFont.load_default()
    # two DIN units on top
    for x0 in (22, 330):
        d.rounded_rectangle([x0, 18, x0 + 288, 118], 6, fill=(8, 8, 9), outline=(52, 54, 58), width=3)
    d.rectangle([44, 36, 220, 78], fill=(16, 44, 40)); d.text((54, 46), 'FM  82.5', font=f, fill=(120, 230, 200))
    d.ellipse([240, 34, 292, 86], fill=(30, 30, 33), outline=(80, 82, 86), width=3)
    for i in range(6):
        d.rounded_rectangle([44 + i * 30, 90, 68 + i * 30, 108], 3, fill=(40, 41, 44))
    d.rectangle([350, 36, 600, 100], fill=(10, 12, 14)); d.text((364, 58), 'ETC  /  DIGITAL TACHOGRAPH', font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 13) if True else f, fill=(150, 150, 150))
    # heater control with three dials
    d.rounded_rectangle([22, 136, 618, 262], 8, fill=(22, 22, 24), outline=(52, 54, 58), width=3)
    for i, cx in enumerate((110, 320, 530)):
        d.ellipse([cx - 46, 153, cx + 46, 245], fill=(34, 34, 37), outline=(90, 92, 96), width=3)
        d.ellipse([cx - 28, 171, cx + 28, 227], fill=(18, 18, 20))
        a = math.radians((70, 100, 130)[i])
        d.line([cx, 199, cx + 40 * math.cos(a), 199 - 40 * math.sin(a)], fill=(235, 235, 235), width=4)
        if i == 0:
            d.arc([cx - 56, 143, cx + 56, 255], 180, 270, fill=(60, 110, 230), width=4); d.arc([cx - 56, 143, cx + 56, 255], 270, 360, fill=(230, 60, 40), width=4)
    # rocker switch rows
    for row in range(2):
        for i in range(8):
            x0 = 30 + i * 74; y0 = 284 + row * 82
            d.rounded_rectangle([x0, y0, x0 + 62, y0 + 66], 5, fill=(30, 30, 33), outline=(64, 66, 70), width=2)
            col = [(240, 180, 30), (60, 200, 90), (230, 230, 230), (230, 60, 40)][(i + row) % 4]
            d.rectangle([x0 + 22, y0 + 10, x0 + 40, y0 + 16], fill=tuple(c // 2 for c in col))
            d.line([x0 + 18, y0 + 42, x0 + 44, y0 + 42], fill=(170, 170, 170), width=2)
            d.line([x0 + 31, y0 + 30, x0 + 31, y0 + 54], fill=(170, 170, 170), width=2) if i % 2 else None
    # hazard switch
    d.rounded_rectangle([548, 448, 618, 508], 5, fill=(120, 16, 12)); d.polygon([(583, 458), (603, 496), (563, 496)], outline=(240, 240, 240))
    img.save(path)
    return path


def decal_quad(p00, p10, p11, p01, m):
    """Quad with decal UVs; corner order: bottom-left, bottom-right, top-right, top-left as seen by the viewer."""
    return Geo([p00, p10, p11, p01], [(0, 1, 2, 3)], [m], duv=[(0, 0), (1, 0), (1, 1), (0, 1)])


def P(x, s, z):
    return (x, Y(s), z)


def shell():
    """Floor, firewall, back wall, headliner and inner skins that close the cabin."""
    out = []
    out.append(box(-1.165, 1.165, Y(0.14), Y(1.975), 1.16, 1.22, 'carpet'))
    out.append(box(-1.165, 1.165, Y(0.13), Y(0.17), 1.16, 2.035, 'dark_grey'))
    out.append(box(-1.16, 1.16, Y(1.955), Y(1.975), 1.22, ZT - 0.04, 'light_grey'))
    # engine hump between the seats
    out.append(prism(rpoly([(-0.30, 1.22), (0.30, 1.22), (0.30, 1.44), (0.24, 1.50), (-0.24, 1.50), (-0.30, 1.44)], 0.02, 2), Y(0.60), Y(1.97), 'dark_grey', plane='xz'))
    # headliner (follows the narrowing roof)
    hl = [(-1.085, Y(0.44)), (1.085, Y(0.44)), (1.085, Y(1.975)), (-1.085, Y(1.975))]
    out.append(prism(hl, ZT - 0.045, ZT - 0.03, 'headliner', plane='xy'))
    return join(out)


def inner_skins():
    """Inner faces of the cab walls (grey trim), built on the same surfaces as the outer skin."""
    out = []
    # A-pillars and header: inner copy of the windscreen surround
    def a_edge(z):
        return C.a_up_side(C.s_doorfront(z) + 0.012, z)
    zz = np.linspace(C.Z_GH0 - 0.02, ZT - 0.03, 12)
    right = [(float(a_edge(z)), float(z)) for z in zz]
    left = [(-a, z) for a, z in right[::-1]]
    ws_poly = rpoly([(-1.066, 2.072), (1.066, 2.072), (1.066, ZT - 0.05), (-1.066, ZT - 0.05)], 0.075, 5)
    gu = np.concatenate([np.arange(-1.0, 1.01, 0.25), C.A1U + np.linspace(0, C.ARC_U, 4), -(C.A1U + np.linspace(0, C.ARC_U, 4))])
    g = panel(C.S_up, np.array(right + left), [offset_poly(ws_poly, -0.012)], gu, np.arange(2.1, ZT, 0.2), m='light_grey', maxseg=0.09, flange=0.0, offset=0.045, flip=True)
    out.append(('pillar_inner', g))
    return out


def side_trim():
    """Door card + upper frame + rear quarter trim for the left side (mirrored for the right)."""
    out = []
    S = C.S_side
    d_in = -0.065
    # door card below the belt line
    card = [(0.27, 1.235), (1.415, 1.235), (1.415, 2.19), (float(C.s_doorfront(2.03)) + 0.03, 2.02), (0.27, 2.0)]
    cardp = rpoly(card, 0.02, 2)
    g = panel(S, cardp, [], np.arange(0.4, 1.4, 0.2), np.arange(1.3, 2.1, 0.2), m='mid_grey', maxseg=0.1, flange=0.05, offset=-d_in, flip=True)
    g.vn = None
    out.append(g)
    # window frame ring (inside)
    wm = C.window_main()
    ring_o = offset_poly(wm, 0.05)
    g = panel(S, ring_o, [offset_poly(wm, -0.028)], None, None, m='dark_grey', maxseg=0.09, flange=0.05, offset=-d_in - 0.01, flip=True)
    g.vn = None
    out.append(g)
    # armrest with pull grip, switch panel, pocket, speaker
    arm = rpoly([(0.62, 1.80), (1.36, 1.86), (1.36, 1.93), (0.62, 1.87)], 0.02, 2)
    out.append(slab(S, arm, -0.155, d_in, 'dark_grey'))
    out.append(slab(S, rpoly([(0.66, 1.862), (0.98, 1.888), (0.98, 1.90), (0.66, 1.874)], 0.004, 1), -0.150, -0.10, 'black_satin'))
    for i in range(4):
        s0 = 0.70 + i * 0.065
        out.append(slab(S, [(s0, 1.868 + i * 0.005), (s0 + 0.045, 1.871 + i * 0.005), (s0 + 0.045, 1.888 + i * 0.005), (s0, 1.885 + i * 0.005)], -0.158, -0.148, 'light_grey'))
    grip = fillet_path([tuple(on_surf(S, 0.36, 1.50, d_in)[0]), tuple(on_surf(S, 0.36, 1.50, d_in - 0.06)[0]), tuple(on_surf(S, 0.44, 1.95, d_in - 0.06)[0]), tuple(on_surf(S, 0.44, 1.95, d_in)[0])], 0.03, 3)
    out.append(tube(grip, 0.014, 6, 'black_satin'))
    out.append(slab(S, rpoly([(0.50, 1.30), (1.32, 1.30), (1.32, 1.52), (0.50, 1.50)], 0.03, 2), d_in - 0.04, d_in, 'dark_grey'))
    spk = on_surf(S, 0.50, 1.68, d_in - 0.006)[0]
    out.append(cyl(0.085, 0.012, 16, 'x', tuple(spk - np.array([0.006, 0, 0])), m='black_plastic'))
    # inner door release
    out.append(slab(S, rpoly([(1.20, 1.955), (1.33, 1.965), (1.33, 1.995), (1.20, 1.985)], 0.008, 1), d_in - 0.02, d_in, 'chrome'))
    # rear quarter trim (B pillar to back wall) and seat belt
    q = [(1.445, 1.235), (1.965, 1.235), (1.965, ZT - 0.03), (1.445, ZT - 0.03)]
    g = panel(S, np.array(q), [], np.arange(1.5, 1.95, 0.2), np.arange(1.4, ZT, 0.25), m='light_grey', maxseg=0.15, flange=0.05, offset=-d_in - 0.015, flip=True)
    g.vn = None
    out.append(g)
    return join(out)


def dashboard():
    out = []
    dec = []
    # main beam across the cab
    prof = [(0.165, 2.040), (0.40, 2.035), (0.565, 2.005), (0.60, 1.975), (0.605, 1.90), (0.575, 1.76), (0.50, 1.70), (0.30, 1.66), (0.165, 1.66)]
    beam = prism([(Y(s), z) for s, z in rpoly(prof, [0, 0, 0.02, 0.02, 0.02, 0.02, 0.02, 0, 0], 3)], -1.145, 1.145, 'dark_grey', plane='yz')
    out.append(beam)
    # top pad (slightly lighter, soft)
    out.append(prism([(Y(s), z) for s, z in ((0.20, 2.040), (0.40, 2.036), (0.55, 2.010), (0.55, 2.016), (0.40, 2.044), (0.20, 2.048))], -1.12, 1.12, 'black_plastic', plane='yz'))
    # defroster slots and corner vents
    out.append(box(-0.95, 0.95, Y(0.215), Y(0.245), 2.045, 2.050, 'black_satin'))
    for x in (-1.06, 1.06, 0.56):
        out.append(prism([(Y(0.583), 1.905), (Y(0.612), 1.905), (Y(0.608), 1.985), (Y(0.579), 1.985)], x - 0.075, x + 0.075, 'black_satin', plane='yz'))
        for k in range(4):
            z = 1.918 + k * 0.018
            out.append(box(x - 0.068, x + 0.068, Y(0.600), Y(0.616), z, z + 0.006, 'mid_grey'))
    # passenger glove box door and tray
    out.append(prism([(Y(0.586), 1.74), (Y(0.612), 1.76), (Y(0.616), 1.885), (Y(0.598), 1.885)], 0.50, 1.02, 'mid_grey', plane='yz'))
    out.append(box(0.72, 0.80, Y(0.612), Y(0.622), 1.86, 1.875, 'black_satin'))
    out.append(box(0.50, 1.04, Y(0.30), Y(0.52), 2.040, 2.046, 'black_satin'))
    # instrument binnacle (driver side): see binnacle(); here only the switch panels either side of the column
    for sx, wdt in ((-1, 0.20), (1, 0.10)):
        x0 = DX + sx * 0.305; x1 = x0 + sx * wdt
        out.append(prism([(Y(0.600), 1.90), (Y(0.640), 1.895), (Y(0.655), 1.99), (Y(0.61), 2.012), (Y(0.56), 2.012)], min(x0, x1), max(x0, x1), 'dark_grey', plane='yz'))
        for k in range(3 if sx < 0 else 1):
            xc = x0 + sx * (0.04 + k * 0.058)
            for r in range(2):
                out.append(prism([(Y(0.641), 1.905 + r * 0.044), (Y(0.648), 1.905 + r * 0.044), (Y(0.654), 1.939 + r * 0.044), (Y(0.647), 1.939 + r * 0.044)], xc - 0.022, xc + 0.022, 'black_satin', plane='yz'))
    # centre stack angled towards the driver, with a stepped brow and an open tray on top
    a = np.array([DX + 0.36, 0.585]); b = np.array([0.42, 0.760])          # face line in plan (x, s): from driver side to passenger side
    nrm = np.array([-(b[1] - a[1]), (b[0] - a[0])]); nrm = nrm / np.linalg.norm(nrm)      # in (x, s): pointing back towards the seats
    if nrm[1] < 0:
        nrm = -nrm
    plan = [(a[0], Y(a[1])), (b[0], Y(b[1])), (b[0] + 0.04, Y(0.30)), (a[0] - 0.02, Y(0.30))]
    out.append(prism(plan, 1.50, 1.975, 'dark_grey', plane='xy'))
    a3 = a - nrm * 0.030; b3 = b - nrm * 0.030
    out.append(prism([(a3[0], Y(a3[1])), (b3[0], Y(b3[1])), (b[0] + 0.04, Y(0.30)), (a[0] - 0.02, Y(0.30))], 1.975, 2.030, 'dark_grey', plane='xy'))
    a4 = a - nrm * 0.055 + (b - a) * 0.08; b4 = b - nrm * 0.055 - (b - a) * 0.08
    a5 = a - nrm * 0.20 + (b - a) * 0.10; b5 = b - nrm * 0.24 - (b - a) * 0.10
    out.append(prism([(a4[0], Y(a4[1])), (b4[0], Y(b4[1])), (b5[0], Y(b5[1])), (a5[0], Y(a5[1]))], 2.030, 2.034, 'black_satin', plane='xy'))
    for (p, q) in ((a4, b4), (b4, b5), (b5, a5), (a5, a4)):
        out.append(tube([(p[0], Y(p[1]), 2.040), (q[0], Y(q[1]), 2.040)], 0.008, 6, 'dark_grey'))
    sm = image_mat('stack', stack_image(), 0.0, 0.3)
    off = nrm * 0.004
    a2 = a + (b - a) * 0.05 + off; b2 = a + (b - a) * 0.95 + off
    dec.append(decal_quad(P(b2[0], b2[1], 1.575), P(a2[0], a2[1], 1.575), P(a2[0], a2[1], 1.965), P(b2[0], b2[1], 1.965), sm))
    # lower console with gear selector, parking brake valve and cup holders
    cons = [(a[0] + 0.02, Y(a[1] + 0.01)), (b[0] - 0.03, Y(b[1])), (0.34, Y(1.02)), (-0.14, Y(1.02))]
    out.append(prism(cons, 1.22, 1.56, 'dark_grey', plane='xy'))
    out.append(box(-0.10, 0.02, Y(0.74), Y(0.92), 1.56, 1.575, 'black_satin'))
    out.append(tube([(-0.04, Y(0.83), 1.57), (-0.04, Y(0.85), 1.70)], 0.012, 8, 'chrome'))
    out.append(lathe([(0.0, 0.0), (0.022, 0.004), (0.030, 0.03), (0.026, 0.06), (0.0, 0.07)], 10, (0, 0.15, 1), (-0.04, Y(0.85), 1.69), m='black_gloss'))
    for cx in (0.14, 0.26):
        out.append(lathe([(0.042, 0.0), (0.042, -0.05), (0.0, -0.05)], 12, 'z', (cx, Y(0.90), 1.562), m='black_satin'))
        out.append(lathe([(0.048, 0.0), (0.042, 0.0)], 12, 'z', (cx, Y(0.90), 1.5625), m='mid_grey'))
    out.append(box(0.10, 0.20, Y(0.66), Y(0.76), 1.56, 1.60, 'black_satin'))
    out.append(tube([(0.15, Y(0.71), 1.60), (0.15, Y(0.74), 1.69)], 0.009, 6, 'black_gloss'))
    # steering column shroud and stalks
    ca = math.radians(COL_TILT)
    ax = np.array([0.0, math.sin(ca), math.cos(ca)])
    hub = np.array(P(*HUB))
    out.append(tube([tuple(hub - ax * 0.03), tuple(hub - ax * 0.22)], 0.062, 12, 'black_plastic'))
    out.append(tube([tuple(hub - ax * 0.20), tuple(hub - ax * 0.62)], 0.045, 10, 'black_plastic'))
    for sx, up in ((-1, 0.02), (1, -0.01)):
        p0 = hub - ax * 0.085
        p1 = p0 + np.array([sx * 0.20, 0.0, 0.012 + up])
        out.append(tube([tuple(p0), tuple(p1)], 0.010, 6, 'black_satin'))
        out.append(tube([tuple(p1), tuple(p1 + np.array([sx * 0.045, 0, 0.003]))], 0.014, 6, 'black_plastic'))
    # pedals
    out.append(prism([(Y(0.33), 1.24), (Y(0.47), 1.225), (Y(0.48), 1.24), (Y(0.34), 1.42)], DX - 0.19, DX - 0.11, 'black_satin', plane='yz'))   # accelerator (right)
    out.append(box(DX - 0.02, DX + 0.08, Y(0.40), Y(0.42), 1.36, 1.44, 'black_satin'))
    out.append(tube([P(DX + 0.03, 0.40, 1.42), P(DX + 0.03, 0.22, 1.66)], 0.012, 6, 'black_satin'))
    # foot rest (left of the driver's feet)
    out.append(prism([(Y(0.30), 1.22), (Y(0.50), 1.22), (Y(0.32), 1.40)], DX + 0.16, DX + 0.26, 'black_satin', plane='yz'))
    return join([o for o in out if o is not None]), join(dec)


def binnacle():
    """Arched instrument cowl with a recessed, tilted gauge face. Returns (shell geo, decal geo)."""
    W = 0.300; n_e = 3.0; t_w = 0.022
    zb = 1.90
    stations = [0.30, 0.36, 0.42, 0.48, 0.54, 0.60, 0.66]
    phis = np.linspace(0.0, PI, 25)

    def ztop(s):
        t = min(max((s - 0.30) / 0.30, 0.0), 1.0)
        return 2.046 + (2.120 - 2.046) * t * t * (3 - 2 * t)

    def arch(phi, w, h):
        c = math.cos(phi); sn = math.sin(phi)
        return (w * math.copysign(abs(c) ** (2 / n_e), c), h * abs(sn) ** (2 / n_e))

    def s_lip(phi):
        return 0.700 + 0.048 * math.sin(phi) ** 2

    def s_face(z):
        return 0.716 - 0.45 * (z - 1.93)
    V = []; F = []; Mx = []
    rings = []
    for s in stations:
        ring = []
        for ph in phis:
            x, z = arch(ph, W, ztop(s) - zb)
            ring.append(len(V)); V.append((DX + x, Y(s), zb + z))
        rings.append(ring)
    lipo = []; lipi = []; face = []
    hl = ztop(0.70) - 0.004 - zb
    for ph in phis:
        x, z = arch(ph, W, hl)
        lipo.append(len(V)); V.append((DX + x, Y(s_lip(ph)), zb + z))
    for ph in phis:
        x, z = arch(ph, W - t_w, hl - t_w)
        lipi.append(len(V)); V.append((DX + x, Y(s_lip(ph) - 0.002), zb + z))
    for ph in phis:
        x, z = arch(ph, W - t_w, hl - t_w)
        face.append(len(V)); V.append((DX + x, Y(min(s_face(zb + z), s_lip(ph) - 0.004)), zb + z))
    rings.append(lipo)
    nphi = len(phis)
    for j in range(len(rings) - 1):
        for i in range(nphi - 1):
            F.append((rings[j][i], rings[j + 1][i], rings[j + 1][i + 1], rings[j][i + 1])); Mx.append('dark_grey')
    for i in range(nphi - 1):
        F.append((lipo[i], lipo[i + 1], lipi[i + 1], lipi[i])); Mx.append('dark_grey')
        F.append((lipi[i], face[i], face[i + 1], lipi[i + 1])); Mx.append('black_satin')
    F.append(tuple(face[::-1])); Mx.append('black_satin')
    # front cap (towards the windscreen) and the two lower side edges are buried in the dashboard
    F.append(tuple(rings[0])); Mx.append('dark_grey')
    g = Geo(V, F, Mx)
    # gauge decal on the face plane
    cm = image_mat('cluster', cluster_image(), 0.0, 0.25)
    z0, z1 = 1.936, 2.056; hwid = 0.205; e = 0.004
    dq = decal_quad(P(DX + hwid, s_face(z0) + e, z0), P(DX - hwid, s_face(z0) + e, z0), P(DX - hwid, s_face(z1) + e, z1), P(DX + hwid, s_face(z1) + e, z1), cm)
    # thin chrome-look rings around the two main gauges (raised from the face)
    extra = []
    for cx in (DX + hwid - 0.41 * 215 / 1024.0, DX + hwid - 0.41 * 809 / 1024.0):
        zc = (z0 + z1) / 2
        ring = [(cx + 0.053 * math.cos(t), Y(s_face(zc + 0.053 * math.sin(t)) + 0.006), zc + 0.053 * math.sin(t)) for t in np.linspace(0, 2 * PI, 21)[:-1]]
        extra.append(tube(ring, 0.003, 4, 'chrome_dark', closed=True))
    return g, dq, join(extra)


def steering_wheel():
    """Steering wheel in its own frame: wheel plane = local XY, column axis = local +Z (towards the driver),
    local +Y = bottom of the wheel (6 o'clock)."""
    out = []
    R, r = 0.228, 0.0165
    n = 40
    rim = tube([(R * math.cos(2 * PI * i / n), R * math.sin(2 * PI * i / n), 0.0) for i in range(n)], r, 10, 'black_plastic', closed=True)
    out.append(rim)
    # hub pad
    pad = rpoly([(-0.095, -0.055), (0.095, -0.055), (0.075, 0.075), (-0.075, 0.075)], 0.03, 3)
    g = prism(pad, -0.050, 0.004, 'black_plastic', plane='xy')
    out.append(g)
    out.append(prism(offset_poly(pad, -0.012), 0.004, 0.010, 'dark_grey', plane='xy'))
    out.append(lathe([(0.055, -0.095), (0.062, -0.05)], 12, 'z', m='black_plastic'))
    # four spokes: 3 and 9 o'clock, and two lower ones
    for ang, w in ((0, 0.058), (180, 0.058), (58, 0.042), (122, 0.042)):
        a = math.radians(ang)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        p0 = d * 0.07 + np.array([0, 0, -0.018]); p1 = d * (R - 0.005) + np.array([0, 0, -0.002])
        mid = (p0 + p1) / 2 + np.array([0, 0, -0.010])
        out.append(sweep([(-w / 2, -0.007), (w / 2, -0.007), (w / 2 * 0.8, 0.008), (-w / 2 * 0.8, 0.008)], [tuple(p0), tuple(mid), tuple(p1)], 'black_plastic', up=(0, 0, 1)))
    # switch pads on the horizontal spokes
    for sx in (-1, 1):
        out.append(cbox(sx * 0.125, 0.0, 0.006, 0.05, 0.036, 0.008, 'dark_grey'))
    return join(out)


def seat(cx, suspension=True):
    out = []
    hard = []
    w = 0.50
    # cushion (side profile in station/height), backrest with integrated headrest
    cush = rpoly([(1.00, 1.60), (1.50, 1.575), (1.50, 1.685), (1.02, 1.725)], [0.04, 0.02, 0.03, 0.05], 3)
    out.append(prism([(Y(s), z) for s, z in cush], cx - w / 2, cx + w / 2, 'fabric', plane='yz'))
    back = rpoly([(1.43, 1.66), (1.53, 1.64), (1.665, 2.36), (1.69, 2.60), (1.60, 2.615), (1.565, 2.38)], [0.03, 0.03, 0.03, 0.04, 0.04, 0.03], 3)
    out.append(prism([(Y(s), z) for s, z in back], cx - w / 2, cx + w / 2, 'fabric', plane='yz'))
    # side bolsters (slightly lighter fabric)
    for sx in (-1, 1):
        bol = rpoly([(1.02, 1.62), (1.48, 1.60), (1.48, 1.715), (1.04, 1.75)], 0.04, 2)
        out.append(prism([(Y(s), z) for s, z in bol], cx + sx * (w / 2 - 0.015) - 0.04, cx + sx * (w / 2 - 0.015) + 0.04, 'fabric_light', plane='yz'))
        bb = rpoly([(1.44, 1.70), (1.52, 1.69), (1.64, 2.28), (1.565, 2.30)], 0.03, 2)
        out.append(prism([(Y(s), z) for s, z in bb], cx + sx * (w / 2 - 0.01) - 0.04, cx + sx * (w / 2 - 0.01) + 0.04, 'fabric_light', plane='yz'))
    # base: suspension bellows for the driver, plain plinth otherwise
    if suspension:
        hard.append(box(cx - 0.23, cx + 0.23, Y(1.04), Y(1.48), 1.22, 1.27, 'black_satin'))
        hard.append(box(cx - 0.22, cx + 0.22, Y(1.05), Y(1.47), 1.52, 1.585, 'black_satin'))
        for k in range(5):
            z = 1.27 + k * 0.05
            hard.append(prism(rrect(0.42, 0.40, 0.04, 3, cx=cx, cy=Y(1.26)), z, z + 0.05, 'rubber', plane='xy'))
            hard.append(prism(rrect(0.45, 0.43, 0.05, 3, cx=cx, cy=Y(1.26)), z + 0.02, z + 0.03, 'rubber', plane='xy'))
        # height lever, recline lever
        hard.append(tube([(cx - 0.24, Y(1.10), 1.55), (cx - 0.28, Y(1.04), 1.57)], 0.009, 6, 'black_satin'))
    else:
        hard.append(box(cx - 0.22, cx + 0.22, Y(1.06), Y(1.47), 1.22, 1.585, 'dark_grey'))
    # inboard armrest
    sgn = 1 if cx < 0 else -1
    arm = rpoly([(1.16, 1.90), (1.52, 1.90), (1.54, 1.955), (1.16, 1.955)], 0.02, 2)
    hard.append(prism([(Y(s), z) for s, z in arm], cx + sgn * (w / 2 + 0.01), cx + sgn * (w / 2 + 0.07), 'dark_grey', plane='yz'))
    # belt buckle
    hard.append(box(cx + sgn * (w / 2 + 0.005), cx + sgn * (w / 2 + 0.03), Y(1.40), Y(1.44), 1.56, 1.70, 'black_satin'))
    hard.append(box(cx + sgn * (w / 2 + 0.002), cx + sgn * (w / 2 + 0.033), Y(1.395), Y(1.445), 1.70, 1.73, 'red_plastic'))
    return join(out), join(hard)


def rear_area():
    out = []; soft = []
    # bunk base and mattress
    out.append(box(-1.15, 1.15, Y(1.63), Y(1.955), 1.22, 1.62, 'mid_grey'))
    soft.append(prism(rrect(2.26, 0.30, 0.03, 2, cx=0.0, cy=Y(1.795)), 1.62, 1.72, 'fabric_light', plane='xy'))
    soft.append(prism(rrect(0.50, 0.26, 0.05, 3, cx=0.80, cy=Y(1.80)), 1.72, 1.80, 'white_plastic', plane='xy'))    # pillow
    # centre console tray between the seats
    out.append(prism(rpoly([(-0.20, Y(1.04)), (0.24, Y(1.04)), (0.24, Y(1.60)), (-0.20, Y(1.60))], 0.03, 2), 1.50, 1.68, 'mid_grey', plane='xy'))
    out.append(prism(rpoly([(-0.16, Y(1.10)), (0.20, Y(1.10)), (0.20, Y(1.42)), (-0.16, Y(1.42))], 0.02, 2), 1.68, 1.684, 'black_satin', plane='xy'))
    out.append(prism(rpoly([(-0.16, Y(1.45)), (0.20, Y(1.45)), (0.20, Y(1.57)), (-0.16, Y(1.57))], 0.02, 2), 1.68, 1.70, 'dark_grey', plane='xy'))
    # seat belts from the B pillars
    for sx in (-1, 1):
        x = sx * 1.085
        out.append(box(x - 0.012, x + 0.012, Y(1.50), Y(1.55), 1.30, 2.50, 'seatbelt') if False else box(min(x, x - sx * 0.006), max(x, x - sx * 0.006), Y(1.505), Y(1.55), 1.32, 2.52, 'seatbelt'))
        out.append(cbox(x - sx * 0.01, Y(1.527), 2.54, 0.03, 0.06, 0.08, 'black_plastic'))
        out.append(cbox(x - sx * 0.02, Y(1.527), 1.30, 0.05, 0.08, 0.10, 'black_plastic'))
    # curtain rail
    out.append(tube([(-1.05, Y(1.60), ZT - 0.07), (1.05, Y(1.60), ZT - 0.07)], 0.008, 6, 'light_grey'))
    return join(out), join(soft)


def overhead():
    out = []
    # overhead console above the windscreen with three compartments and lamp
    prof = [(0.50, ZT - 0.035), (0.92, ZT - 0.035), (0.92, ZT - 0.17), (0.86, ZT - 0.215), (0.56, ZT - 0.19)]
    out.append(prism([(Y(s), z) for s, z in rpoly(prof, [0, 0, 0.02, 0.03, 0.03], 2)], -1.02, 1.02, 'light_grey', plane='yz'))
    for (x0, x1) in ((-0.95, -0.36), (-0.28, 0.28), (0.36, 0.95)):
        out.append(prism([(Y(0.905), ZT - 0.165), (Y(0.925), ZT - 0.165), (Y(0.925), ZT - 0.06), (Y(0.905), ZT - 0.06)], x0, x1, 'dark_grey', plane='yz'))
        out.append(box(x0 + 0.02, x1 - 0.02, Y(0.924), Y(0.932), ZT - 0.125, ZT - 0.105, 'black_satin'))
    out.append(box(-0.10, 0.10, Y(0.64), Y(0.76), ZT - 0.212, ZT - 0.202, 'lamp_white'))
    # sun visors
    for (x0, x1) in ((DX - 0.36, DX + 0.36), (PX - 0.36, PX + 0.36)):
        out.append(prism([(Y(0.47), ZT - 0.06), (Y(0.49), ZT - 0.055), (Y(0.54), ZT - 0.185), (Y(0.525), ZT - 0.19)], x0, x1, 'light_grey', plane='yz'))
    # A-pillar grab handles
    for sx in (-1, 1):
        z0, z1 = 2.20, 2.58
        s0 = float(C.s_doorfront(z0)) - 0.02; s1 = float(C.s_doorfront(z1)) - 0.02
        x0 = float(C.hw(z0)) - 0.09; x1 = float(C.hw(z1)) - 0.09
        pts = [(sx * x0, Y(s0), z0), (sx * (x0 - 0.05), Y(s0 + 0.03), z0 + 0.02), (sx * (x1 - 0.05), Y(s1 + 0.03), z1 - 0.02), (sx * x1, Y(s1), z1)]
        out.append(tube(fillet_path(pts, 0.025, 3), 0.012, 6, 'dark_grey'))
    return join(out)


def interior_mirror():
    hous = prism(rrect(0.25, 0.07, 0.02, 3), -0.03, 0.0, 'black_plastic', plane='xz')
    face = Geo([(-0.115, 0.001, -0.027), (0.115, 0.001, -0.027), (0.115, 0.001, 0.027), (-0.115, 0.001, 0.027)], [(1, 0, 3, 2)], ['mirror'])
    stalk = tube([(0.0, -0.02, 0.03), (0.0, -0.06, 0.10)], 0.01, 6, 'black_plastic')
    M = Matrix.Translation(P(0.0, 0.60, ZT - 0.26)) @ Matrix.Rotation(math.radians(18.0), 4, 'Z') @ Matrix.Rotation(math.radians(4.0), 4, 'X')
    return hous + stalk, face, M


def build():
    emit(shell(), 'int_shell', 'Details', td=0.5)
    for name, g in inner_skins():
        emit(g, name, 'Details', td=0.5)
    emit_lr(side_trim(), 'side_trim', 'Details', td=0.8, sharp=35)
    dash, dec = dashboard()
    emit(dash, 'dashboard', 'Details', td=1.2, sharp=35, bevel=0.004)
    emit(dec, 'dash_decals', 'Details', td=2.5, recalc=False, sharp=None)
    bg, bdec, bex = binnacle()
    emit(bg, 'binnacle', 'Details', td=1.2, sharp=40, recalc=False)
    emit(bdec, 'binnacle_decal', 'Details', td=3.0, recalc=False, sharp=None)
    emit(bex, 'binnacle_rings', 'Details', td=0.6)
    sw = emit(steering_wheel(), 'steering_wheel', 'Steering', td=1.5, sharp=45)
    sw.matrix_world = Matrix.Translation(P(*HUB)) @ Matrix.Rotation(math.radians(-COL_TILT), 4, 'X')
    for cx, susp, nm in ((DX, True, 'seat_driver'), (PX, False, 'seat_pass')):
        soft, hard = seat(cx, susp)
        emit(soft, nm + '_soft', 'Details', td=1.0, sharp=50, bevel=0.018, bevel_seg=2)
        emit(hard, nm + '_base', 'Details', td=0.6, sharp=40)
    hard, soft = rear_area()
    emit(hard, 'rear_area', 'Details', td=0.5, sharp=40)
    emit(soft, 'bunk_soft', 'Details', td=0.6, sharp=50, bevel=0.02, bevel_seg=2)
    emit(overhead(), 'overhead', 'Details', td=0.8, sharp=35, bevel=0.004)
    hous, face, M = interior_mirror()
    o = emit(hous, 'int_mirror', 'Details', td=0.8, bevel=0.003)
    o.matrix_world = M
    o2 = emit(face, 'mirrorface_interior', 'Details', td=0.3, recalc=False, sharp=None)
    o2.matrix_world = M
