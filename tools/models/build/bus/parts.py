"""Shared part builders: local surface frames, lamp modules, recesses, mirror heads, decal images."""
import math, os, numpy as np
from lib import *
import shell as S

PI = math.pi
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(HERE), 'tmp', 'tex')
FONT = '/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf'
EYE = np.array([-0.70, Y(1.10), 1.93])        # assumed driver's eye point (Blender frame)


def surf_frame(fn, u, v, d=0.0):
    """4x4 frame on a parametric surface: x = d/du, y = up-ish (d/dv), z = normal; origin pushed by d."""
    e = 1e-4
    p = fn(np.array([u]), np.array([v]))[0]
    pu = (fn(np.array([u + e]), np.array([v]))[0] - fn(np.array([u - e]), np.array([v]))[0])
    pv = (fn(np.array([u]), np.array([v + e]))[0] - fn(np.array([u]), np.array([v - e]))[0])
    x = pu / np.linalg.norm(pu)
    n = np.cross(pu, pv); n /= np.linalg.norm(n)
    y = np.cross(n, x)
    M = np.eye(4); M[:3, 0] = x; M[:3, 1] = y; M[:3, 2] = n; M[:3, 3] = p + n * d
    return M


def tray(w, h, depth, r, m_wall, m_back=None, n=3, cx=0.0, cy=0.0):
    """Open box (cavity) in local coords: rim at z = 0, back at z = -depth; faces point inwards (towards +z / the centre)."""
    o = rpoly([(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)], r, n)
    k = len(o)
    v = [(x, y, 0.0) for x, y in o] + [(x, y, -depth) for x, y in o]
    f = []
    for i in range(k):
        j = (i + 1) % k
        f.append((i, i + k, j + k, j))
    ms = [m_wall] * len(f)
    pv, tris = cdt(o, [])
    base = len(v)
    v += [(x, y, -depth) for x, y in pv]
    for t in tris:
        f.append(tuple(int(i) + base for i in t)); ms.append(m_back or m_wall)
    return Geo(np.array(v), f, ms)


def rrect_plate(w, h, r, z, m, n=3, cx=0.0, cy=0.0, flipn=False):
    """Flat rounded rectangle in the local XY plane at height z, facing +z."""
    o = rpoly([(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)], r, n)
    pv, tris = cdt(o, [])
    v = np.column_stack([pv, np.full(len(pv), z)])
    f = [tuple(int(i) for i in (t[::-1] if flipn else t)) for t in tris]
    return Geo(v, f, [m] * len(f))


def ring_plate(w, h, r, bw, z0, z1, m, n=3):
    """Rounded-rectangle frame (bezel) of border width bw, thickness z0..z1."""
    o = rpoly([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], r, n)
    i = rpoly([(-w / 2 + bw, -h / 2 + bw), (w / 2 - bw, -h / 2 + bw), (w / 2 - bw, h / 2 - bw), (-w / 2 + bw, h / 2 - bw)], max(r - bw, 0.002), n)
    return prism(o, z0, z1, m, holes=[i])


def lamp_cell(w, h, depth, lens_m, inner='reflector', r=0.012, kind='flat'):
    """A lamp cell in local coords (front at z=0): cavity with reflector, lens (Glass) as a separate Geo.
    kind: 'flat' plain lens, 'proj' projector lens dome, 'led' LED dots."""
    det = [tray(w, h, depth, r, 'chrome_dark', inner)]
    gl = []
    if kind == 'proj':
        rr = min(w, h) * 0.33
        det.append(lathe([(rr * 1.25, -depth * 0.55), (rr * 1.25, -depth * 0.2), (rr * 1.02, -depth * 0.18)], 20, 'z', m='chrome'))
        gl.append(lathe([(rr, -depth * 0.2), (rr * 0.8, -depth * 0.05), (rr * 0.45, 0.0 - depth * 0.0), (0.0, 0.004 - depth * 0.0)], 20, 'z', m=lens_m))
        gl.append(rrect_plate(w - 0.004, h - 0.004, max(r - 0.002, 0.004), 0.006, 'M_glass_clear'))
    elif kind == 'led':
        gl.append(rrect_plate(w - 0.004, h - 0.004, max(r - 0.002, 0.004), -0.002, lens_m))
        for i in range(3):
            for j in range(2):
                det.append(lathe([(0.0, -depth + 0.004), (0.010, -depth + 0.004), (0.008, -depth + 0.012), (0.0, -depth + 0.014)], 10, 'z',
                                 origin=((i - 1) * w * 0.28, (j - 0.5) * h * 0.4, 0.0), m='lamp_white'))
    else:
        gl.append(rrect_plate(w - 0.004, h - 0.004, max(r - 0.002, 0.004), -0.002, lens_m))
    return join(det), join(gl)


def recess(fn, outline, d0, d1, m_wall, m_back=None, flip=False, grid=None):
    """Recessed box behind an opening: side walls from offset d0 to d1 (< d0) along the outline, plus a back panel at d1."""
    o = np.asarray(outline, dtype=np.float64)
    if poly_area(o) < 0:
        o = o[::-1]
    a = on_surf(fn, o[:, 0], o[:, 1], d0, flip)
    b = on_surf(fn, o[:, 0], o[:, 1], d1, flip)
    k = len(o)
    v = np.vstack([a, b])
    f = []
    for i in range(k):
        j = (i + 1) % k
        f.append((i, i + k, j + k, j))
    g = Geo(v, f, [m_wall] * len(f))
    # orientation: the walls must face the inside of the outline
    cen = fn(np.array([o[:, 0].mean()]), np.array([o[:, 1].mean()]))[0]
    q = v[[f[0][0], f[0][1], f[0][2]]]
    nn = np.cross(q[1] - q[0], q[2] - q[0])
    if nn @ (cen - q[0]) < 0:
        g.flip()
    back = panel(offset_fn(fn, d1, flip), o, [], grid[0] if grid else None, grid[1] if grid else None, m=m_back or m_wall, flip=flip, flange=0.0)
    return join([g, back])


def mirror_head(w, h, d, r=0.03, m='black_plastic', face_inset=0.012):
    """Mirror head in local coords: face (towards +z) is the mirror glass, housing bulges to -z.
    Returns (housing Geo, face Geo)."""
    o = rpoly([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], r, 4)
    hous = []
    # domed back: stack of shrinking outlines
    layers = [(0.0, 1.0), (-0.25 * d, 1.0), (-0.65 * d, 0.95), (-0.9 * d, 0.84), (-d, 0.66)]
    rings = []
    for z, sc in layers:
        rings.append(np.column_stack([o * sc, np.full(len(o), z)]))
    k = len(o)
    v = np.vstack(rings)
    f = []
    for i in range(len(layers) - 1):
        for j in range(k):
            j2 = (j + 1) % k
            f.append((i * k + j, i * k + j2, (i + 1) * k + j2, (i + 1) * k + j))
    pv, tris = cdt(o * layers[-1][1], [])
    base = len(v)
    v = np.vstack([v, np.column_stack([pv, np.full(len(pv), -d)])])
    f += [tuple(int(i) + base for i in t[::-1]) for t in tris]
    # front rim (lip) around the glass
    oi = offset_poly(o, -face_inset)
    rim = prism(o, -0.004, 0.006, m, holes=[oi])
    hous = Geo(v, f, [m] * len(f))
    hous.flip()
    back_of_glass = rrect_plate(w - 2 * face_inset + 0.004, h - 2 * face_inset + 0.004, max(r - face_inset, 0.004), -0.003, 'black_satin')
    face = rrect_plate(w - 2 * face_inset, h - 2 * face_inset, max(r - face_inset, 0.004), 0.0015, 'mirror')
    return join([hous, rim, back_of_glass]), face


def orient_towards(p, n):
    """Frame at p with local +z along n and local +y as close to world up as possible."""
    n = np.asarray(n, dtype=np.float64); n /= np.linalg.norm(n)
    up = np.array([0.0, 0.0, 1.0])
    x = np.cross(up, n); x /= np.linalg.norm(x)
    y = np.cross(n, x)
    M = np.eye(4); M[:3, 0] = x; M[:3, 1] = y; M[:3, 2] = n; M[:3, 3] = p
    return M


def mirror_normal(p, eye=EYE):
    """Mirror face normal that reflects the rear view to the driver: bisector of (to eye) and (to the rear)."""
    a = eye - p; a /= np.linalg.norm(a)
    b = np.array([0.0, 1.0, 0.0])
    n = a + b
    return n / np.linalg.norm(n)


def decal_quad(p00, p10, p11, p01, m):
    return Geo([p00, p10, p11, p01], [(0, 1, 2, 3)], [m], duv=[(0, 0), (1, 0), (1, 1), (0, 1)])


def decal_rect(w, h, z, m, cx=0.0, cy=0.0):
    return decal_quad((cx - w / 2, cy - h / 2, z), (cx + w / 2, cy - h / 2, z), (cx + w / 2, cy + h / 2, z), (cx - w / 2, cy + h / 2, z), m)


# ----------------------------------------------------------------------------- images
def _font(size):
    from PIL import ImageFont
    fp = FONT if os.path.exists(FONT) else '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    return ImageFont.truetype(fp, size)


def led_sign_image(text='教習車', cols=128, rows=24, name='led_sign', px=8):
    """Dot-matrix destination sign (amber LEDs on black)."""
    from PIL import Image, ImageDraw
    os.makedirs(TEX, exist_ok=True)
    path = os.path.join(TEX, name + '.png')
    if os.path.exists(path):
        return path
    mask = Image.new('L', (cols * 4, rows * 4), 0)
    d = ImageDraw.Draw(mask)
    f = _font(rows * 4 - 10)
    tw = d.textlength(text, font=f)
    gap = (cols * 4 - tw) / (len(text) + 1) * 0.55
    x = (cols * 4 - tw - gap * (len(text) - 1)) / 2
    for ch in text:
        d.text((x, 2), ch, font=f, fill=255)
        x += d.textlength(ch, font=f) + gap
    small = mask.resize((cols, rows), Image.BILINEAR)
    a = np.asarray(small, dtype=np.float32) / 255.0
    W, H = cols * px, rows * px
    img = Image.new('RGB', (W, H), (8, 8, 9))
    dd = ImageDraw.Draw(img)
    for j in range(rows):
        for i in range(cols):
            on = a[j, i] > 0.35
            c = (255, 128, 16) if on else (26, 22, 18)
            r = px * 0.36
            cx, cy = i * px + px / 2, j * px + px / 2
            dd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c)
    img.save(path)
    return path


def plate_image():
    """Japanese large number plate (white, green characters), fictitious registration."""
    from PIL import Image, ImageDraw
    os.makedirs(TEX, exist_ok=True)
    path = os.path.join(TEX, 'plate.png')
    W, H = 880, 440
    img = Image.new('RGB', (W, H), (236, 238, 234))
    d = ImageDraw.Draw(img)
    green = (18, 78, 46)
    f_top = _font(104); f_kana = _font(96); f_num = _font(232)
    d.rounded_rectangle([6, 6, W - 6, H - 6], 26, outline=green, width=7)
    d.text((W // 2 - 300, 22), 'わかば', font=f_top, fill=green)
    d.text((W // 2 + 60, 22), '200', font=f_top, fill=green)
    d.text((44, 220), 'あ', font=f_kana, fill=green)
    d.text((170, 150), '20', font=f_num, fill=green, stroke_width=5, stroke_fill=green)
    d.rectangle([452, 262, 498, 284], fill=green)
    d.text((520, 150), '26', font=f_num, fill=green, stroke_width=5, stroke_fill=green)
    for x in (120, W - 120):
        d.ellipse([x - 20, 50, x + 20, 90], fill=(170, 172, 168), outline=(90, 92, 90), width=3)
    img.save(path)
    return path


def number_plate(M):
    """Plate 440 x 220 in local coords (face towards +z), placed with matrix M. Returns Geo (decal face + backing)."""
    w, h = 0.44, 0.22
    m = image_mat('plate', plate_image(), 0.0, 0.35)
    face = decal_rect(w, h, 0.0035, m)
    back = rbox(-w / 2 - 0.008, w / 2 + 0.008, -h / 2 - 0.008, h / 2 + 0.008, -0.004, 0.003, 0.012, 'black_plastic', 2)
    rim = ring_plate(w, h, 0.012, 0.006, 0.0, 0.004, 'white_plastic', 2)
    bolts = [cyl(0.009, 0.004, 8, 'z', (sx * 0.32, 0.075, 0.0035), m='chrome') for sx in (-1, 1)]
    return join([face.xf(M), back.xf(M), rim.xf(M)] + [b.xf(M) for b in bolts])
