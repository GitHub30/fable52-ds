"""Wheels: two meshes (front: disc convex outwards with protruding hub; rear outer: deep dish).
Mesh axle = local Z, outer face at +Z (becomes local +Y in glTF)."""
import math, os, numpy as np
from lib import *
import bpy

PI = math.pi
R_TYRE, W_TYRE = 0.500, 0.280
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(HERE), 'tmp', 'tex')

FRONT_S, R1_S, R2_S = 1.40, 7.94, 9.26
FRONT_X = 1.025
REAR_IN_X, REAR_OUT_X = 0.775, 1.085


def tyre_profile():
    """(z, r) from inner bead over the tread to the outer bead."""
    half = [(0.103, 0.297), (0.118, 0.304), (0.131, 0.325), (0.1385, 0.356), (0.140, 0.392), (0.1375, 0.428), (0.130, 0.458),
            (0.121, 0.478), (0.112, 0.490), (0.102, 0.4965)]
    tread = []
    for zg in (-0.066, -0.022, 0.022, 0.066):
        tread += [(zg - 0.0065, None), (zg - 0.0045, -0.013), (zg + 0.0045, -0.013), (zg + 0.0065, None)]
    pts = [(-z, r) for z, r in half]
    for z, d in tread:
        rr = 0.500 - 0.0035 * (z / 0.102) ** 2
        pts.append((z, rr if d is None else rr + d))
    pts += [(z, r) for z, r in half[::-1]]
    return pts


def tyre_height_image():
    """Height map for the tyre: u = quarter of the circumference, v = arclength across the section (bead to bead)."""
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    os.makedirs(TEX, exist_ok=True)
    path = os.path.join(TEX, 'tyre_height.png')
    W, H = 2048, 512
    prof = np.array(tyre_profile())
    seg = np.linalg.norm(np.diff(prof, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)]); total = cum[-1]
    # v ranges of tread (between the shoulder points index 9 and len-10)
    v_sh0 = cum[9] / total; v_sh1 = cum[len(prof) - 10] / total
    img = Image.new('L', (W, H), 128)
    d = ImageDraw.Draw(img)
    # sidewalls: concentric ribs and a raised band with size lettering
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 34)
        small = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 18)
    except Exception:
        font = small = ImageFont.load_default()
    for (v0, v1, flipv) in ((0.0, v_sh0, False), (v_sh1, 1.0, True)):
        y0 = int(v0 * H); y1 = int(v1 * H)
        hgt = y1 - y0
        for k in (0.10, 0.16, 0.84, 0.90):
            yy = y0 + int(k * hgt) if not flipv else y1 - int(k * hgt)
            d.line([(0, yy), (W, yy)], fill=168, width=2)
        # scuff rib band
        yb = y0 + int(0.72 * hgt) if not flipv else y1 - int(0.72 * hgt)
        d.rectangle([0, yb - 3, W, yb + 3], fill=150)
        txt = Image.new('L', (W, 60), 0)
        dt = ImageDraw.Draw(txt)
        dt.text((90, 6), '275/80R22.5  151/148J', font=font, fill=255)
        dt.text((860, 18), 'TUBELESS   REGROOVABLE   RADIAL', font=small, fill=255)
        dt.text((1400, 6), 'M+S', font=font, fill=255)
        for k in range(12):
            dt.rectangle([1600 + k * 30, 16, 1600 + k * 30 + 12, 44], fill=255)
        if flipv:
            txt = txt.rotate(180)
        yy = y0 + int(0.38 * hgt) if not flipv else y1 - int(0.38 * hgt) - 60
        base = img.crop((0, yy, W, yy + 60))
        base = Image.composite(Image.new('L', (W, 60), 200), base, txt)
        img.paste(base, (0, yy))
    # tread: sipes and shoulder lugs
    yt0 = int(v_sh0 * H); yt1 = int(v_sh1 * H)
    ht = yt1 - yt0
    n_blocks = 20                       # per quarter turn
    for i in range(n_blocks):
        x = int((i + 0.5) * W / n_blocks)
        # shoulder notches
        d.rectangle([x - 9, yt0 - 14, x + 9, yt0 + int(0.10 * ht)], fill=40)
        d.rectangle([x - 9 + W // (2 * n_blocks), yt1 - int(0.10 * ht), x + 9 + W // (2 * n_blocks), yt1 + 14], fill=40)
        # zig-zag sipes on the ribs
        for rib in range(5):
            yc = yt0 + int((0.12 + rib * 0.19) * ht)
            xo = x + (rib % 2) * (W // (2 * n_blocks))
            d.line([(xo - 18, yc - 10), (xo, yc + 6), (xo + 18, yc - 4), (xo + 30, yc + 10)], fill=70, width=3)
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    img.save(path)
    return path, cum / total


def tyre_mat():
    key = 'tyre_bump'
    if key in MATS:
        return MATS[key]
    path, _ = tyre_height_image()
    m = bpy.data.materials.new('src_tyre')
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.020, 0.020, 0.021, 1)
    b.inputs['Roughness'].default_value = 0.82
    img = bpy.data.images.load(path); img.colorspace_settings.name = 'Non-Color'
    tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img
    uv = nt.nodes.new('ShaderNodeUVMap'); uv.uv_map = 'decal'
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 1.0; bump.inputs['Distance'].default_value = 0.004
    nt.links.new(uv.outputs['UV'], tn.inputs['Vector'])
    nt.links.new(tn.outputs['Color'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    m['src_rgb'] = (0.02, 0.02, 0.021); m['src_metal'] = 0.0; m['src_rough'] = 0.82
    MATS[key] = m
    return m


def tyre(segs=60, m=None):
    prof = tyre_profile()
    _, vfrac = tyre_height_image()
    g = lathe([(r, z) for z, r in prof], segs, 'z', m='tyre', arc=359.9999)
    # decal uv: u = 4 * angle fraction, v = arclength fraction
    n = segs + 1
    duv = np.zeros((len(g.v), 2))
    for i in range(len(prof)):
        for j in range(n):
            duv[i * n + j] = (4.0 * j / segs, 1.0 - vfrac[i])
    g.duv = duv
    g.m = [tyre_mat()] * len(g.f)
    g.flip()
    g.vn = None
    return g


def rim(segs=48, m='wheel_silver'):
    p = [(0.103, 0.296), (0.110, 0.3025), (0.1135, 0.3005), (0.112, 0.292), (0.100, 0.284), (0.085, 0.278), (0.030, 0.270),
         (0.000, 0.258), (-0.060, 0.264), (-0.085, 0.278), (-0.100, 0.284), (-0.112, 0.292), (-0.1135, 0.3005), (-0.110, 0.3025), (-0.103, 0.296)]
    g = lathe([(r, z) for z, r in p], segs, 'z', m=m)
    return g


def hexnut(r=0.0185, h=0.022, m='zinc'):
    """Flanged wheel nut on its stud, base at z=0."""
    g = lathe([(0.0, 0.0), (0.026, 0.0), (0.026, 0.004), (r * 1.155, 0.007), (r * 1.155, h - 0.003), (r * 1.0, h), (0.0115, h),
               (0.0115, h + 0.013), (0.0095, h + 0.016), (0.0, h + 0.016)], 6, 'z', m=m)
    return g


def disc_sector(zprof, r0, r1, hole_r, hole_dr, hole_dth, m='wheel_silver', flip=False):
    """One 36 degree sector of the wheel disc with a hand hole in the middle."""
    def fn(th, r):
        th = np.asarray(th, dtype=np.float64); r = np.asarray(r, dtype=np.float64)
        th, r = np.broadcast_arrays(th, r)
        return np.stack([r * np.cos(th), r * np.sin(th), zprof(r)], axis=-1)
    th1 = 2 * PI / 10
    outer = [(0, r0), (th1, r0), (th1, r1), (0, r1)]
    k = 14
    hole = [(th1 / 2 + hole_dth * math.cos(2 * PI * i / k), hole_r + hole_dr * math.sin(2 * PI * i / k)) for i in range(k)]
    gu = np.linspace(0, th1, 5)
    gv = np.linspace(r0, r1, 9)
    g = panel(fn, np.array(outer), [np.array(hole)], gu, gv, m=m, flip=flip, flange=0.0, snap_u=list(gu), snap_v=list(gv))
    # hole rim thickness
    return g, fn


def hole_lips(fn, hole_r, hole_dr, hole_dth, depth, m='wheel_silver', flip=False):
    th1 = 2 * PI / 10
    k = 14
    ring = np.array([(th1 / 2 + hole_dth * math.cos(2 * PI * i / k), hole_r + hole_dr * math.sin(2 * PI * i / k)) for i in range(k)])
    p = fn(ring[:, 0], ring[:, 1])
    n = surf_normals(fn, ring[:, 0], ring[:, 1], flip=flip)
    q = p - n * depth
    v = np.vstack([p, q])
    f = []
    for i in range(k):
        j = (i + 1) % k
        f.append((i, j, j + k, i + k))
    return Geo(v, f, [m] * len(f))


def front_wheel():
    parts = [tyre(), rim()]
    zm = 0.150   # mounting face

    def zprof(r):
        r = np.asarray(r, dtype=np.float64)
        t = np.clip((r - 0.190) / (0.262 - 0.190), 0, 1)
        return np.where(r <= 0.190, zm, zm - (zm - 0.022) * (t ** 1.55))
    secs = []
    g, fn = disc_sector(zprof, 0.118, 0.2625, 0.2315, 0.0165, 0.105, flip=True)
    lip = hole_lips(fn, 0.2315, 0.0165, 0.105, 0.010, flip=True)
    for i in range(10):
        a = 36.0 * i
        secs.append(g.copy().rot('Z', a))
        parts.append(lip.copy().rot('Z', a))
        nut = hexnut().move(0.1675 * math.cos(math.radians(a + 18)), 0.1675 * math.sin(math.radians(a + 18)), zm)
        parts.append(nut)
    disc = join(secs)
    # hub (black) with cap and bolts
    hub = lathe([(0.118, zm - 0.002), (0.128, zm - 0.002), (0.128, zm + 0.008), (0.112, zm + 0.014), (0.104, zm + 0.036), (0.090, zm + 0.043), (0.084, zm + 0.044),
                 (0.080, zm + 0.056), (0.062, zm + 0.065), (0.040, zm + 0.068), (0.0, zm + 0.068)], 20, 'z', m='black_satin')
    parts.append(hub)
    for i in range(8):
        a = math.radians(45 * i + 22.5)
        parts.append(cyl(0.008, 0.008, 6, 'z', (0.097 * math.cos(a), 0.097 * math.sin(a), zm + 0.038), m='steel_dark'))
    # brake drum and back plate (inboard)
    drum = lathe([(0.0, -0.118), (0.215, -0.118), (0.236, -0.108), (0.236, -0.02), (0.246, -0.012), (0.246, 0.012), (0.200, 0.016), (0.200, 0.10), (0.12, 0.10), (0.12, zm - 0.004)], 24, 'z', m='steel_dark')
    parts.append(drum)
    return disc, join(parts)


def rear_wheel():
    parts = [tyre(), rim()]
    zm = -0.148

    def zprof(r):
        r = np.asarray(r, dtype=np.float64)
        t = np.clip((r - 0.190) / (0.262 - 0.190), 0, 1)
        return np.where(r <= 0.190, zm, zm + (-0.020 - zm) * (t ** 1.55))
    secs = []
    g, fn = disc_sector(zprof, 0.118, 0.2625, 0.2315, 0.0165, 0.105, flip=True)
    lip = hole_lips(fn, 0.2315, 0.0165, 0.105, 0.010, flip=True)
    for i in range(10):
        a = 36.0 * i
        secs.append(g.copy().rot('Z', a))
        parts.append(lip.copy().rot('Z', a))
        parts.append(hexnut().move(0.1675 * math.cos(math.radians(a + 18)), 0.1675 * math.sin(math.radians(a + 18)), zm))
    disc = join(secs)
    # rear axle hub with shaft flange
    hub = lathe([(0.118, zm - 0.002), (0.132, zm - 0.002), (0.132, zm + 0.014), (0.116, zm + 0.026), (0.108, zm + 0.095), (0.124, zm + 0.103), (0.124, zm + 0.118),
                 (0.070, zm + 0.118), (0.064, zm + 0.132), (0.040, zm + 0.138), (0.0, zm + 0.138)], 20, 'z', m='black_satin')
    parts.append(hub)
    for i in range(10):
        a = math.radians(36 * i)
        parts.append(cyl(0.009, 0.009, 6, 'z', (0.098 * math.cos(a), 0.098 * math.sin(a), zm + 0.118), m='steel_dark'))
    back = lathe([(0.0, zm - 0.006), (0.262, zm - 0.006), (0.262, zm + 0.02)], 24, 'z', m='steel_dark')
    parts.append(back)
    return disc, join(parts)


def spare_wheel():
    """Low-detail wheel used for the spare under the frame (goes into Details2)."""
    t = tyre(36)
    r = rim(28)
    cap = lathe([(0.0, 0.03), (0.19, 0.03), (0.262, -0.03)], 28, 'z', m='wheel_silver')
    cap2 = lathe([(0.262, -0.035), (0.19, 0.024), (0.0, 0.024)], 28, 'z', m='wheel_silver')
    return join([t, r]), cap + cap2


def build():
    fd, fo = front_wheel()
    rd, ro = rear_wheel()
    f_disc = emit(fd, 'WheelF_disc', 'WheelF', recalc=False)
    f_rest = emit(fo, 'WheelF_rest', 'WheelF', sharp=38)
    r_disc = emit(rd, 'WheelR_disc', 'WheelR', recalc=False)
    r_rest = emit(ro, 'WheelR_rest', 'WheelR', sharp=38)
    # orientation matrices (columns = images of local x, y, z)
    ML = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    MR = Matrix(((0, 0, -1, 0), (1, 0, 0, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
    places = [('Wheel_FL', FRONT_X, FRONT_S, 'F'), ('Wheel_FR', -FRONT_X, FRONT_S, 'F'),
              ('Wheel_RL_inner', REAR_IN_X, R1_S, 'F'), ('Wheel_RL_outer', REAR_OUT_X, R1_S, 'R'),
              ('Wheel_RR_inner', -REAR_IN_X, R1_S, 'F'), ('Wheel_RR_outer', -REAR_OUT_X, R1_S, 'R'),
              ('Wheel_R2L_inner', REAR_IN_X, R2_S, 'F'), ('Wheel_R2L_outer', REAR_OUT_X, R2_S, 'R'),
              ('Wheel_R2R_inner', -REAR_IN_X, R2_S, 'F'), ('Wheel_R2R_outer', -REAR_OUT_X, R2_S, 'R')]
    for name, x, s, kind in places:
        M = Matrix.Translation((x, Y(s), R_TYRE)) @ (ML if x > 0 else MR)
        for src in ((f_disc, f_rest) if kind == 'F' else (r_disc, r_rest)):
            o = dup(src, M, name + '__' + src.name)
            o['grp'] = 'Wheel'
            o['wheel'] = name
            o['wheel_mesh'] = 'Front' if kind == 'F' else 'Rear'
    # the prototypes stay at the origin, hidden from renders
    for o in (f_disc, f_rest, r_disc, r_rest):
        o.hide_render = True
        o['proto'] = True
