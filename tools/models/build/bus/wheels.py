"""Wheels 275/70R22.5 on 22.5x7.50 steel discs (10 studs). Two meshes:
  Front: single front wheel, disc outboard with a domed hub cap (also used for the inner rear twins, disc outboard
         so that the two discs of a twin pair meet at the hub face).
  Rear : outer rear twin, deep dish (disc inboard) with the axle shaft flange.
Mesh axle = local Z, outer face at +Z (becomes local +Y in glTF).
Every part is exactly 10-fold rotationally symmetric with no face crossing a 36 degree sector boundary, so the
exporter can unwrap one sector and share its UVs with the other nine (dense texel use)."""
import math, os, numpy as np
from lib import *
import shell as S
import bpy

PI = math.pi
R_TYRE, W_TYRE = 0.480, 0.270
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(HERE), 'tmp', 'tex')
NSEC = 10
KR = 0.96            # radial scale from the 0.50 m truck wheel design
KZ = 0.270 / 0.280 * (0.270 / 0.2652)   # axial scale (measured tyre width 0.270)

FRONT_X = 1.030
REAR_IN_X, REAR_OUT_X = 0.770, 1.070


def tyre_profile():
    """(z, r) from inner bead over the tread to the outer bead (design units of a 0.50 m tyre)."""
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
    """Height map for one 36 degree sector of the tyre: u = sector angle, v = arclength across the section."""
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    os.makedirs(TEX, exist_ok=True)
    path = os.path.join(TEX, 'tyre_height.png')
    prof = np.array(tyre_profile())
    seg = np.linalg.norm(np.diff(prof, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)]); total = cum[-1]
    if os.path.exists(path):
        return path, cum / total
    W, H = 1024, 512
    v_sh0 = cum[9] / total; v_sh1 = cum[len(prof) - 10] / total
    img = Image.new('L', (W, H), 128)
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 30)
        small = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 17)
    except Exception:
        font = small = ImageFont.load_default()
    for (v0, v1, flipv) in ((0.0, v_sh0, False), (v_sh1, 1.0, True)):
        y0 = int(v0 * H); y1 = int(v1 * H)
        hgt = y1 - y0
        for k in (0.10, 0.16, 0.84, 0.90):
            yy = y0 + int(k * hgt) if not flipv else y1 - int(k * hgt)
            d.line([(0, yy), (W, yy)], fill=168, width=2)
        yb = y0 + int(0.72 * hgt) if not flipv else y1 - int(0.72 * hgt)
        d.rectangle([0, yb - 3, W, yb + 3], fill=150)
        txt = Image.new('L', (W, 54), 0)
        dt = ImageDraw.Draw(txt)
        if flipv:
            dt.text((60, 6), '275/70R22.5  148/145J', font=font, fill=255)
            dt.text((560, 16), 'TUBELESS  RADIAL', font=small, fill=255)
        else:
            for k in range(8):
                dt.rectangle([80 + k * 110, 14, 80 + k * 110 + 40, 40], fill=255)
        if flipv:
            txt = txt.rotate(180)
        yy = y0 + int(0.38 * hgt) if not flipv else y1 - int(0.38 * hgt) - 54
        base = img.crop((0, yy, W, yy + 54))
        base = Image.composite(Image.new('L', (W, 54), 200), base, txt)
        img.paste(base, (0, yy))
    yt0 = int(v_sh0 * H); yt1 = int(v_sh1 * H)
    ht = yt1 - yt0
    n_blocks = 8
    for i in range(n_blocks):
        x = int((i + 0.5) * W / n_blocks)
        d.rectangle([x - 9, yt0 - 14, x + 9, yt0 + int(0.10 * ht)], fill=40)
        d.rectangle([x - 9 + W // (2 * n_blocks), yt1 - int(0.10 * ht), x + 9 + W // (2 * n_blocks), yt1 + 14], fill=40)
        for rib in range(5):
            yc = yt0 + int((0.12 + rib * 0.19) * ht)
            xo = x + (rib % 2) * (W // (2 * n_blocks))
            d.line([(xo - 18, yc - 10), (xo, yc + 6), (xo + 18, yc - 4), (xo + 30, yc + 10)], fill=70, width=3)
    img = img.filter(ImageFilter.GaussianBlur(1.0))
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


def tyre(segs=70):
    prof = tyre_profile()
    _, vfrac = tyre_height_image()
    g = lathe([(r, z) for z, r in prof], segs, 'z', m='tyre', arc=359.9999)
    n = segs + 1
    duv = np.zeros((len(g.v), 2))
    for i in range(len(prof)):
        for j in range(n):
            duv[i * n + j] = (NSEC * j / segs, 1.0 - vfrac[i])
    g.duv = duv
    g.m = [tyre_mat()] * len(g.f)
    g.flip()
    g.vn = None
    return g


def rim(segs=40, m='wheel_silver'):
    p = [(0.103, 0.296), (0.110, 0.3025), (0.1135, 0.3005), (0.112, 0.292), (0.100, 0.284), (0.085, 0.278), (0.030, 0.270),
         (0.000, 0.258), (-0.060, 0.264), (-0.085, 0.278), (-0.100, 0.284), (-0.112, 0.292), (-0.1135, 0.3005), (-0.110, 0.3025), (-0.103, 0.296)]
    return lathe([(r, z) for z, r in p], segs, 'z', m=m)


def hexnut(r=0.0185, h=0.022, m='zinc'):
    return lathe([(0.0, 0.0), (0.026, 0.0), (0.026, 0.004), (r * 1.155, 0.007), (r * 1.155, h - 0.003), (r * 1.0, h), (0.0115, h),
                  (0.0115, h + 0.013), (0.0095, h + 0.016), (0.0, h + 0.016)], 6, 'z', m=m)


def disc_sector(zprof, r0, r1, hole_r, hole_dr, hole_dth, m='wheel_silver', flip=False):
    def fn(th, r):
        th = np.asarray(th, dtype=np.float64); r = np.asarray(r, dtype=np.float64)
        th, r = np.broadcast_arrays(th, r)
        return np.stack([r * np.cos(th), r * np.sin(th), zprof(r)], axis=-1)
    th1 = 2 * PI / NSEC
    outer = [(0, r0), (th1, r0), (th1, r1), (0, r1)]
    k = 14
    hole = [(th1 / 2 + hole_dth * math.cos(2 * PI * i / k), hole_r + hole_dr * math.sin(2 * PI * i / k)) for i in range(k)]
    gu = np.linspace(0, th1, 5)
    gv = np.linspace(r0, r1, 9)
    g = panel(fn, np.array(outer), [np.array(hole)], gu, gv, m=m, flip=flip, flange=0.0, snap_u=list(gu), snap_v=list(gv))
    return g, fn


def hole_lips(fn, hole_r, hole_dr, hole_dth, depth, m='wheel_silver', flip=False):
    th1 = 2 * PI / NSEC
    k = 14
    ring = np.array([(th1 / 2 + hole_dth * math.cos(2 * PI * i / k), hole_r + hole_dr * math.sin(2 * PI * i / k)) for i in range(k)])
    p = fn(ring[:, 0], ring[:, 1])
    n = surf_normals(fn, ring[:, 0], ring[:, 1], flip=flip)
    q = p - n * depth
    v = np.vstack([p, q])
    f = [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)]
    return Geo(v, f, [m] * len(f))


def front_wheel():
    parts = [tyre(), rim()]
    zm = 0.150

    def zprof(r):
        r = np.asarray(r, dtype=np.float64)
        t = np.clip((r - 0.190) / (0.262 - 0.190), 0, 1)
        return np.where(r <= 0.190, zm, zm - (zm - 0.022) * (t ** 1.55))
    secs = []
    g, fn = disc_sector(zprof, 0.118, 0.2625, 0.2315, 0.0165, 0.105, flip=True)
    lip = hole_lips(fn, 0.2315, 0.0165, 0.105, 0.010, flip=True)
    for i in range(NSEC):
        a = 36.0 * i
        secs.append(g.copy().rot('Z', a))
        parts.append(lip.copy().rot('Z', a))
        parts.append(hexnut().rot('Z', 18.0).move(0.1675 * math.cos(math.radians(18)), 0.1675 * math.sin(math.radians(18)), zm).rot('Z', a))
    disc = join(secs)
    hub = lathe([(0.118, zm - 0.002), (0.128, zm - 0.002), (0.128, zm + 0.008), (0.112, zm + 0.014), (0.104, zm + 0.034), (0.090, zm + 0.040), (0.084, zm + 0.041),
                 (0.080, zm + 0.052), (0.062, zm + 0.060), (0.040, zm + 0.063), (0.0, zm + 0.063)], 20, 'z', m='black_satin')
    parts.append(hub)
    for i in range(NSEC):
        parts.append(cyl(0.007, 0.008, 6, 'z', (0.097 * math.cos(math.radians(18)), 0.097 * math.sin(math.radians(18)), zm + 0.036), m='steel_dark').rot('Z', 36 * i))
    drum = lathe([(0.0, -0.118), (0.215, -0.118), (0.236, -0.108), (0.236, -0.02), (0.246, -0.012), (0.246, 0.012), (0.200, 0.016), (0.200, 0.10), (0.12, 0.10), (0.12, zm - 0.004)], 20, 'z', m='steel_dark')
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
    for i in range(NSEC):
        a = 36.0 * i
        secs.append(g.copy().rot('Z', a))
        parts.append(lip.copy().rot('Z', a))
        parts.append(hexnut().rot('Z', 18.0).move(0.1675 * math.cos(math.radians(18)), 0.1675 * math.sin(math.radians(18)), zm).rot('Z', a))
    disc = join(secs)
    hub = lathe([(0.118, zm - 0.002), (0.132, zm - 0.002), (0.132, zm + 0.014), (0.116, zm + 0.026), (0.108, zm + 0.095), (0.124, zm + 0.103), (0.124, zm + 0.118),
                 (0.070, zm + 0.118), (0.064, zm + 0.132), (0.040, zm + 0.138), (0.0, zm + 0.138)], 20, 'z', m='black_satin')
    parts.append(hub)
    for i in range(NSEC):
        parts.append(cyl(0.009, 0.009, 6, 'z', (0.098 * math.cos(math.radians(18)), 0.098 * math.sin(math.radians(18)), zm + 0.118), m='steel_dark').rot('Z', 36 * i))
    back = lathe([(0.0, zm - 0.006), (0.262, zm - 0.006), (0.262, zm + 0.02)], 20, 'z', m='steel_dark')
    parts.append(back)
    return disc, join(parts)


def scale_wheel(g):
    g.xf(np.diag([KR, KR, KZ, 1.0]))
    return g


def build():
    fd, fo = front_wheel()
    rd, ro = rear_wheel()
    protos = []
    for g, nm, grp, kw in ((fd, 'WheelF_disc', 'WheelF', dict(recalc=False)), (fo, 'WheelF_rest', 'WheelF', dict(sharp=38)),
                           (rd, 'WheelR_disc', 'WheelR', dict(recalc=False)), (ro, 'WheelR_rest', 'WheelR', dict(sharp=38))):
        o = emit(scale_wheel(g), nm, grp, td=1.0, **kw)
        o['sector'] = NSEC
        protos.append(o)
    f_disc, f_rest, r_disc, r_rest = protos
    ML = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    MR = Matrix(((0, 0, -1, 0), (1, 0, 0, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
    places = [('Wheel_FL', FRONT_X, S.S_FA, 'F'), ('Wheel_FR', -FRONT_X, S.S_FA, 'F'),
              ('Wheel_RL_inner', REAR_IN_X, S.S_RA, 'F'), ('Wheel_RL_outer', REAR_OUT_X, S.S_RA, 'R'),
              ('Wheel_RR_inner', -REAR_IN_X, S.S_RA, 'F'), ('Wheel_RR_outer', -REAR_OUT_X, S.S_RA, 'R')]
    for name, x, s, kind in places:
        M = Matrix.Translation((x, Y(s), R_TYRE)) @ (ML if x > 0 else MR)
        for src in ((f_disc, f_rest) if kind == 'F' else (r_disc, r_rest)):
            o = dup(src, M, name + '__' + src.name)
            o['grp'] = 'Wheel'
            o['wheel'] = name
            o['wheel_mesh'] = 'Front' if kind == 'F' else 'Rear'
    for o in protos:
        o.hide_render = True
        o['proto'] = True
