"""Front end: bumper, round headlamp clusters, turn and fog lamps, LED smile bar, destination display, wipers,
bus mirrors on long stalks (main heads with white housings + round kerb/front-view mirrors), plate, side repeaters."""
import math, numpy as np
from lib import *
from shell import *
from parts import *
import body as B


def surf_pt(fn, u, z, d=0.0):
    return on_surf(fn, np.array([u]), np.array([z]), d)[0]


def front_frame(x, z, d=0.0):
    """Frame on the front wall at lateral x, height z: local z = outward normal, local y ~ up."""
    u = float(uf_x(x, z))
    return surf_frame(wall, u, z, d), u


# ----------------------------------------------------------------------------- bumper
BUMP = [(-0.030, 0.185), (0.006, 0.188), (0.026, 0.205), (0.036, 0.240), (0.040, 0.300), (0.038, 0.370), (0.030, 0.420),
        (0.014, 0.446), (0.000, 0.452), (-0.012, 0.455)]


def bumper_geo(front=True, u_end=None):
    """Bumper swept round the end of the bus: rows over the perimeter parameter, columns over the (d, z) profile."""
    if front:
        uu = np.concatenate([np.linspace(-US0 + 0.035, -UF, 9), np.linspace(-UF, UF, 25)[1:-1], np.linspace(UF, US0 - 0.035, 9)])
        fn = wall
    else:
        uu = np.concatenate([np.linspace(US1 + 0.035, US1 + UC, 9), np.linspace(US1 + UC, UTOT + UF, 25)[1:-1], np.linspace(UTOT + UF, TT - US1 - 0.035, 9)])
        fn = wall_t
    prof = BUMP if front else [(-0.030, 0.185), (0.010, 0.190), (0.030, 0.215), (0.036, 0.26), (0.036, 0.40), (0.026, 0.448), (0.0, 0.458), (-0.012, 0.460)]
    V = []
    n = len(uu); k = len(prof)
    for i, u in enumerate(uu):
        # taper the protrusion at the two ends (wraps into the side skirt)
        e = min(abs(u - uu[0]), abs(uu[-1] - u))
        tap = min(1.0, 0.10 + e / 0.22)
        for d, z in prof:
            p = surf_pt(fn, u, z, 0.0)
            nn = plan_out(np.array([t2u(u) if not front else u]), np.array([z]))[0]
            V.append(p + nn * (d * tap if d > 0 else d))
    F = []
    for i in range(n - 1):
        for j in range(k - 1):
            a = i * k + j; b = (i + 1) * k + j
            F.append((a, a + 1, b + 1, b))
    # end caps
    F.append(tuple(range(k))[::-1])
    F.append(tuple((n - 1) * k + j for j in range(k)))
    g = Geo(np.array(V), F, ['black_plastic'] * len(F))
    return g


def bumper_bits():
    det = []; gl = []
    # number plate (medium plate, offset to the right like the original)
    M, u = front_frame(-0.42, 0.315, 0.040)
    det.append(number_plate(np.array(M)))
    # fog lamps in the bumper (clear) + bezels
    for sx in (1, -1):
        Mf, _ = front_frame(sx * 0.80, 0.33, 0.040)
        det.append(lathe([(0.044, -0.03), (0.044, 0.004), (0.034, 0.006), (0.030, -0.012)], 20, 'z', m='chrome_dark').xf(Mf))
        det.append(lathe([(0.0, -0.012), (0.030, -0.012)], 20, 'z', m='reflector').xf(Mf))
        gl.append(lathe([(0.0, 0.003), (0.020, 0.002), (0.031, -0.002)], 20, 'z', m='M_lens_clear').xf(Mf))
        # tow-hook cover
    Mt, _ = front_frame(0.42, 0.30, 0.040)
    det.append(rbox(-0.04, 0.04, -0.025, 0.025, -0.004, 0.004, 0.01, 'black_satin', 2).xf(Mt))
    # lower lip / skid plate
    return det, gl


# ----------------------------------------------------------------------------- lamps
def headlamps():
    det = []; gl = []
    for sx in (1, -1):
        M, u = front_frame(sx * B.HL_X, B.HL_Z, 0.0)
        R = B.HL_R
        # deep round cavity with a dark chrome bezel ring standing proud of the face
        det.append(lathe([(R + 0.016, 0.000), (R + 0.016, 0.006), (R + 0.004, 0.012), (R, 0.004), (R, -0.075), (0.0, -0.075)], 32, 'z', m='chrome_dark').xf(M))
        det.append(lathe([(R - 0.004, -0.070), (0.0, -0.070)], 32, 'z', m='black_satin').xf(M))
        # seven LED projector cells: centre + six round
        cells = [(0.0, 0.0)] + [(0.062 * math.cos(math.radians(90 + 60 * k)), 0.062 * math.sin(math.radians(90 + 60 * k))) for k in range(6)]
        for cx, cy in cells:
            r = 0.026 if (cx, cy) == (0.0, 0.0) else 0.020
            det.append(lathe([(r + 0.006, -0.062), (r + 0.006, -0.030), (r + 0.002, -0.026), (0.0, -0.026)], 16, 'z', origin=(cx, cy, 0.0), m='chrome').xf(M))
            det.append(lathe([(0.0, -0.016), (r * 0.7, -0.018), (r, -0.025)], 16, 'z', origin=(cx, cy, 0.0), m='lamp_white').xf(M))
        # outer lens (clear dome) = the headlamp lens island
        gl.append(lathe([(0.0, 0.010), (R * 0.6, 0.008), (R * 0.95, 0.002), (R + 0.002, -0.004)], 32, 'z', m='M_lens_clear').xf(M))
        # amber turn signal: small round lamp inboard of the cluster
        Mt, _ = front_frame(sx * 0.565, 0.615, 0.0)
        det.append(lathe([(0.048, 0.0), (0.048, 0.010), (0.040, 0.014), (0.036, 0.006), (0.036, -0.03), (0.0, -0.03)], 24, 'z', m='chrome_dark').xf(Mt))
        det.append(lathe([(0.0, -0.022), (0.034, -0.026)], 24, 'z', m='reflector').xf(Mt))
        gl.append(lathe([(0.0, 0.012), (0.022, 0.010), (0.037, 0.004)], 24, 'z', m='M_lens_amber').xf(Mt))
        # small clear position lamp below the cluster
        Mp, _ = front_frame(sx * 0.875, 0.505, 0.0)
        det.append(lathe([(0.030, 0.0), (0.030, 0.008), (0.024, 0.010), (0.022, 0.004), (0.0, 0.004)], 18, 'z', m='chrome_dark').xf(Mp))
        gl.append(lathe([(0.0, 0.012), (0.022, 0.008)], 18, 'z', m='M_lens_clear').xf(Mp))
    return det, gl


def smile_bar():
    """White LED light bar curving up at both ends (the 'smile')."""
    det = []; gl = []
    xs = np.linspace(-0.64, 0.64, 41)
    zc = 0.885 + 0.055 * (xs / 0.64) ** 4
    h = 0.034
    rows = []; rows_l = []
    prof = [(-0.5, -0.004), (-0.5, 0.010), (-0.35, 0.016), (0.35, 0.016), (0.5, 0.010), (0.5, -0.004)]
    V = []; VL = []
    for x, z in zip(xs, zc):
        u = float(uf_x(x, z))
        for fy, d in prof:
            V.append(surf_pt(wall, u, z + fy * h, d))
        for fy in (-0.30, 0.30):
            VL.append(surf_pt(wall, u, z + fy * h, 0.0175))
    k = len(prof); n = len(xs)
    F = []
    for i in range(n - 1):
        for j in range(k - 1):
            a = i * k + j; b = (i + 1) * k + j
            F.append((a, b, b + 1, a + 1))
    F.append(tuple(range(k))); F.append(tuple((n - 1) * k + j for j in range(k))[::-1])
    det.append(Geo(np.array(V), F, ['smile_white'] * len(F)))
    FL = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n - 1)]
    gl.append(Geo(np.array(VL), FL, ['M_lens_clear'] * len(FL)))
    return det, gl


def dest_display():
    det = []; gl = []; dec = []
    outline = B.rect(-B.DB_U, B.DB_U, B.DB_Z0, B.DB_Z1, 0.04, 4)
    det.append(B.recess(wall, outline, 0.0, -0.06, 'black_satin', 'black_satin') if hasattr(B, 'recess') else recess(wall, outline, 0.0, -0.06, 'black_satin', 'black_satin'))
    # LED matrix panel: decal on a surface 4 cm inside
    m = image_mat('led_sign', led_sign_image('教習車', 128, 20, 'led_sign_front', 8), 0.0, 0.3)
    fn = offset_fn(wall, -0.040)
    uu = np.linspace(-B.DB_U + 0.03, B.DB_U - 0.03, 13); zz = np.linspace(B.DB_Z0 + 0.025, B.DB_Z1 - 0.025, 3)
    g = grid(fn, uu, zz, m=m, normals=True)
    U, Z = np.meshgrid(uu, zz, indexing='ij')
    g.duv = np.column_stack([(U.ravel() - uu[0]) / (uu[-1] - uu[0]), (Z.ravel() - zz[0]) / (zz[-1] - zz[0])])
    dec.append(g)
    # cover glass, flush
    gl.append(panel(offset_fn(wall, -0.004), B.rect(-B.DB_U + 0.004, B.DB_U - 0.004, B.DB_Z0 + 0.004, B.DB_Z1 - 0.004, 0.036, 4), [], None, None, m='M_glass_clear', flange=0.0))
    return det, gl, dec


def wipers():
    out = []
    for xp, length in ((-0.86, 0.78), (0.02, 0.78)):
        p = surf_pt(wall, float(uf_x(xp, 1.075)), 1.075, 0.025)
        cap = cyl(0.022, 0.030, 12, 'y', tuple(p + np.array([0, 0.030, 0])), m='black_satin')
        out.append(cap)
        # arm lies parked along the screen bottom towards +x (left)
        pts = []
        for k in range(9):
            x = xp + 0.03 + (length - 0.05) * k / 8
            z = 1.075 + 0.020 * math.sin(k / 8 * PI)
            pts.append(surf_pt(wall, float(uf_x(x, z)), z, 0.030))
        out.append(tube(pts, 0.0085, 6, 'black_satin'))
        bl = []
        for k in range(9):
            x = xp + 0.10 + (length - 0.08) * k / 8
            z = 1.098
            bl.append(surf_pt(wall, float(uf_x(x, z)), z, 0.016))
        out.append(sweep([(-0.006, -0.010), (0.006, -0.010), (0.004, 0.010), (-0.004, 0.010)], bl, 'rubber', up=(0, -1, 0)))
    return out


def mirror_arm_path(sx):
    """Stalk from the upper front corner of the side forward, outward, then down to the head pivot."""
    pts = [(sx * 1.120, Y(0.34), 2.47), (sx * 1.215, Y(0.30), 2.50), (sx * 1.300, Y(0.02), 2.53), (sx * 1.330, Y(-0.28), 2.50), (sx * 1.330, Y(-0.33), 2.36)]
    return fillet_path(pts, 0.09, 6)


def mirrors():
    det = []; faces = []
    for sx in (1, -1):
        det.append(tube(mirror_arm_path(sx), 0.0175, 10, 'black_satin'))
        # base plate on the body side
        M = np.array(Matrix.Translation((sx * 1.122, Y(0.34), 2.47)) @ Matrix.Rotation(sx * PI / 2, 4, 'Y'))
        det.append(rbox(-0.05, 0.05, -0.06, 0.06, -0.012, 0.012, 0.012, 'black_satin', 2).xf(np.array(Matrix(M) @ Matrix.Rotation(0, 4, 'X'))))
        # main head: rounded rectangle, white housing, hung under the stalk end
        pc = np.array([sx * 1.330, Y(-0.33), 2.165])
        n = mirror_normal(pc)
        Mh = orient_towards(pc, n)
        hous, face = mirror_head(0.190, 0.340, 0.060, 0.045, 'mirror_white', 0.014)
        det.append(hous.xf(Mh))
        faces.append(face.xf(Mh))
        det.append(tube([tuple(pc + np.array([0, 0, 0.175])), tuple(pc + np.array([0, 0, 0.205]))], 0.012, 8, 'black_satin'))
        # round front-view / kerb mirror on a short branch towards the windscreen
        pr = np.array([sx * 1.10, Y(-0.26), 2.30])
        det.append(tube(fillet_path([(sx * 1.315, Y(-0.20), 2.52), (sx * 1.18, Y(-0.24), 2.46), (sx * 1.10, Y(-0.26), 2.37)], 0.05, 4), 0.010, 8, 'black_satin'))
        nr = np.array([-sx * 0.25, -0.55, -0.80]); nr /= np.linalg.norm(nr)
        Mr = orient_towards(pr, nr) if abs(nr[2]) < 0.99 else np.eye(4)
        rr = 0.085 if sx > 0 else 0.070
        det.append(lathe([(0.0, -0.035), (rr * 0.6, -0.030), (rr + 0.006, -0.010), (rr + 0.006, 0.004), (rr, 0.006)], 24, 'z', m='mirror_white').xf(Mr))
        det.append(lathe([(0.0, 0.012), (rr * 0.6, 0.009), (rr - 0.002, 0.004)], 24, 'z', m='chrome').xf(Mr))
    return det, faces


def side_repeaters():
    det = []; gl = []
    for sx in (1, -1):
        for s, z in ((0.33, 0.78), (3.06 if sx > 0 else 3.20, 0.36)):
            if s < S_SF:
                # on the front corner arc
                th_u = US0 - (S_SF - s) * 0.95
                M = surf_frame(wall, float(sx * th_u), z, 0.0)
            else:
                M = surf_frame(wall, float(us(s, sx)), z, 0.0)
            M = np.array(M)
            det.append(rbox(-0.038, 0.038, -0.016, 0.016, -0.006, 0.003, 0.006, 'chrome_dark', 2).xf(M))
            det.append(rbox(-0.030, 0.030, -0.010, 0.010, -0.004, 0.0035, 0.006, 'reflector', 2).xf(M))
            gl.append(rbox(-0.032, 0.032, -0.012, 0.012, 0.0005, 0.0075, 0.006, 'M_lens_amber', 2).xf(M))
    return det, gl


def roof_cap_bits():
    """Small marker bumps and the front camera dome on the cap; rain gutter strip over the windscreen."""
    out = []
    for sx in (1, -1):
        p = roof_strip(np.array([sx * 0.66]), np.array([0.85]))[0]
        out.append(rbox(-0.030, 0.030, -0.012, 0.012, 0.0, 0.016, 0.008, 'black_satin', 2).xf(orient_towards(p, np.array([0, -0.5, 0.86]))))
    p = roof_strip(np.array([0.0]), np.array([0.55]))[0]
    out.append(lathe([(0.0, 0.026), (0.016, 0.022), (0.026, 0.008), (0.030, 0.0)], 16, 'z', m='black_gloss').xf(orient_towards(p, np.array([0, -0.6, 0.8]))))
    return out


def build():
    emit(bumper_geo(True), 'front_bumper', 'Details', td=0.8, sharp=40, recalc=True)
    d, g = bumper_bits()
    emit(join(d), 'front_bumper_bits', 'Details', td=1.5, sharp=40, recalc=True)
    emit(join(g), 'front_fog_lens', 'Glass', recalc=True)
    d, g = headlamps()
    emit(join(d), 'headlamps', 'Details', td=2.0, sharp=40, recalc=True)
    emit(join(g), 'headlamp_lens', 'Glass', recalc=True)
    d, g = smile_bar()
    emit(join(d), 'smile_bar', 'Details', td=1.2, sharp=40, recalc=True)
    emit(join(g), 'smile_lens', 'Glass', recalc=True)
    d, g, dec = dest_display()
    emit(join(d), 'dest_box', 'Details', td=0.8, recalc=True)
    for i, x in enumerate(dec):
        emit(x, f'dest_front_led', 'Details', td=2.5, recalc=False, sharp=None)
    emit(join(g), 'dest_glass', 'Glass', recalc=False)
    emit(join(wipers()), 'wipers', 'Details', td=1.2, sharp=40, recalc=True)
    d, faces = mirrors()
    emit(join(d), 'mirrors', 'Details', td=1.5, sharp=40, recalc=True)
    for i, f in enumerate(faces):
        emit(f, f'mirrorface_main_{i}', 'Details', td=0.3, recalc=False, sharp=None)
    d, g = side_repeaters()
    emit(join(d), 'repeaters', 'Details', td=2.0, sharp=40, recalc=True)
    emit(join(g), 'repeater_lens', 'Glass', recalc=True)
    emit(join(roof_cap_bits()), 'cap_bits', 'Details', td=1.5, sharp=40, recalc=True)
