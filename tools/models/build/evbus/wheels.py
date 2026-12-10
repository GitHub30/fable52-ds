"""Wheels 215/70R17.5 on 17.5x6.00 silver steel discs (6 studs, domed hub cap). One mesh shared by all four wheels.
Mesh axle = local Z, outer face at +Z (becomes local +Y in glTF).  Every part is 6-fold rotationally symmetric with
no face crossing a 60 degree sector boundary, so the exporter unwraps one sector and shares its UVs."""
import math, os, numpy as np
from lib import *
import shell as S
import bpy

PI = math.pi
R_TYRE, W_TYRE = 0.373, 0.215
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(HERE), 'tmp', 'tex')
NSEC = 6
R_RIM = 0.2225          # 17.5 in bead seat diameter / 2


def tyre_profile():
    """(z, r) from the inner bead over the tread to the outer bead."""
    half = [(0.080, 0.226), (0.090, 0.232), (0.099, 0.247), (0.1065, 0.270), (0.1085, 0.292), (0.1070, 0.315), (0.1015, 0.336),
            (0.0950, 0.352), (0.0880, 0.362), (0.0800, 0.3685)]
    tread = []
    for zg in (-0.050, -0.017, 0.017, 0.050):
        tread += [(zg - 0.0052, None), (zg - 0.0036, -0.0105), (zg + 0.0036, -0.0105), (zg + 0.0052, None)]
    pts = [(-z, r) for z, r in half]
    for z, d in tread:
        rr = R_TYRE - 0.0028 * (z / 0.080) ** 2
        pts.append((z, rr if d is None else rr + d))
    pts += [(z, r) for z, r in half[::-1]]
    return pts


def tyre_height_image():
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
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 30)
    small = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 17)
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
            dt.text((90, 6), '215/70R17.5  123/121J', font=font, fill=255)
            dt.text((600, 16), 'TUBELESS  RADIAL', font=small, fill=255)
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
    n_blocks = 9
    for i in range(n_blocks):
        x = int((i + 0.5) * W / n_blocks)
        d.rectangle([x - 9, yt0 - 14, x + 9, yt0 + int(0.10 * ht)], fill=40)
        d.rectangle([x - 9 + W // (2 * n_blocks), yt1 - int(0.10 * ht), x + 9 + W // (2 * n_blocks), yt1 + 14], fill=40)
        for rib in range(5):
            yc = yt0 + int((0.12 + rib * 0.19) * ht)
            xo = x + (rib % 2) * (W // (2 * n_blocks))
            d.line([(xo - 16, yc - 9), (xo, yc + 6), (xo + 16, yc - 4), (xo + 26, yc + 9)], fill=70, width=3)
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
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 1.0; bump.inputs['Distance'].default_value = 0.003
    nt.links.new(uv.outputs['UV'], tn.inputs['Vector'])
    nt.links.new(tn.outputs['Color'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    m['src_rgb'] = (0.02, 0.02, 0.021); m['src_metal'] = 0.0; m['src_rough'] = 0.82
    MATS[key] = m
    return m


def tyre(segs=72):
    prof = tyre_profile()
    _, vfrac = tyre_height_image()
    g = lathe([(r, z) for z, r in prof], segs, 'z', m='tyre', arc=359.9999)
    n = segs + 1
    duv = np.zeros((len(g.v), 2))
    for i in range(len(prof)):
        for j in range(n):
            duv[i * n + j] = (NSEC * 1.5 * j / segs, 1.0 - vfrac[i])
    g.duv = duv
    g.m = [tyre_mat()] * len(g.f)
    g.flip()
    g.vn = None
    return g


def rim(segs=48, m='wheel_silver'):
    p = [(0.080, 0.2255), (0.0855, 0.2335), (0.0885, 0.2315), (0.0875, 0.2235), (0.078, 0.2175), (0.060, 0.2135), (0.020, 0.2075),
         (0.000, 0.1985), (-0.045, 0.2030), (-0.062, 0.2135), (-0.078, 0.2175), (-0.0875, 0.2235), (-0.0885, 0.2315), (-0.0855, 0.2335), (-0.080, 0.2255)]
    return lathe([(r, z) for z, r in p], segs, 'z', m=m)


def hexnut(r=0.0135, h=0.017, m='zinc'):
    return lathe([(0.0, 0.0), (0.0195, 0.0), (0.0195, 0.003), (r * 1.155, 0.005), (r * 1.155, h - 0.002), (r * 1.0, h), (0.0085, h),
                  (0.0085, h + 0.010), (0.007, h + 0.012), (0.0, h + 0.012)], 6, 'z', m=m)


def disc_sector(zprof, r0, r1, hole_r, hole_dr, hole_dth, m='wheel_silver', flip=False):
    def fn(th, r):
        th = np.asarray(th, dtype=np.float64); r = np.asarray(r, dtype=np.float64)
        th, r = np.broadcast_arrays(th, r)
        return np.stack([r * np.cos(th), r * np.sin(th), zprof(r)], axis=-1)
    th1 = 2 * PI / NSEC
    outer = [(0, r0), (th1, r0), (th1, r1), (0, r1)]
    k = 16
    hole = [(th1 / 2 + hole_dth * math.cos(2 * PI * i / k), hole_r + hole_dr * math.sin(2 * PI * i / k)) for i in range(k)]
    gu = np.linspace(0, th1, 6)
    gv = np.linspace(r0, r1, 9)
    g = panel(fn, np.array(outer), [np.array(hole)], gu, gv, m=m, flip=flip, flange=0.0, snap_u=list(gu), snap_v=list(gv))
    return g, fn


def hole_lips(fn, hole_r, hole_dr, hole_dth, depth, m='wheel_silver', flip=False):
    th1 = 2 * PI / NSEC
    k = 16
    ring = np.array([(th1 / 2 + hole_dth * math.cos(2 * PI * i / k), hole_r + hole_dr * math.sin(2 * PI * i / k)) for i in range(k)])
    p = fn(ring[:, 0], ring[:, 1])
    n = surf_normals(fn, ring[:, 0], ring[:, 1], flip=flip)
    q = p - n * depth
    v = np.vstack([p, q])
    f = [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)]
    return Geo(v, f, [m] * len(f))


def wheel():
    parts = [tyre(), rim()]
    zm = 0.112          # mounting face (disc outboard: deep-set look comes from the body, the disc is fairly flat)

    def zprof(r):
        r = np.asarray(r, dtype=np.float64)
        t = np.clip((r - 0.140) / (0.198 - 0.140), 0, 1)
        return np.where(r <= 0.140, zm, zm - (zm - 0.030) * (t ** 1.5))
    secs = []
    g, fn = disc_sector(zprof, 0.088, 0.1985, 0.168, 0.0185, 0.17, flip=True)
    lip = hole_lips(fn, 0.168, 0.0185, 0.17, 0.008, flip=True)
    for i in range(NSEC):
        a = 60.0 * i
        secs.append(g.copy().rot('Z', a))
        parts.append(lip.copy().rot('Z', a))
        parts.append(hexnut().move(0.111 * math.cos(math.radians(30)), 0.111 * math.sin(math.radians(30)), zm).rot('Z', a))
        # embossed rib between the hand holes
    disc = join(secs)
    # domed centre hub cap (chrome-silver) with a small centre boss
    hub = lathe([(0.088, zm - 0.002), (0.094, zm - 0.002), (0.094, zm + 0.006), (0.080, zm + 0.010), (0.074, zm + 0.024), (0.068, zm + 0.040),
                 (0.056, zm + 0.056), (0.040, zm + 0.066), (0.022, zm + 0.071), (0.012, zm + 0.072), (0.012, zm + 0.078), (0.0, zm + 0.079)], 24, 'z', m='chrome')
    parts.append(hub)
    # brake drum / disc behind the wheel (spins with it)
    drum = lathe([(0.0, -0.090), (0.170, -0.090), (0.186, -0.080), (0.186, -0.010), (0.192, -0.004), (0.192, 0.010), (0.150, 0.014),
                  (0.150, 0.070), (0.090, 0.070), (0.090, zm - 0.004)], 24, 'z', m='steel_dark')
    parts.append(drum)
    return disc, join(parts)


def build():
    disc, rest = wheel()
    protos = []
    for g, nm, kw in ((disc, 'Wheel_disc', dict(recalc=False)), (rest, 'Wheel_rest', dict(sharp=38))):
        o = emit(g, nm, 'WheelF', td=1.0, **kw)
        o['sector'] = NSEC
        protos.append(o)
    ML = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    MR = Matrix(((0, 0, -1, 0), (1, 0, 0, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
    places = [('Wheel_FL', S.TRACK_F / 2, S.S_FA), ('Wheel_FR', -S.TRACK_F / 2, S.S_FA),
              ('Wheel_RL', S.TRACK_R / 2, S.S_RA), ('Wheel_RR', -S.TRACK_R / 2, S.S_RA)]
    for name, x, s in places:
        M = Matrix.Translation((x, Y(s), R_TYRE)) @ (ML if x > 0 else MR)
        for src in protos:
            o = dup(src, M, name + '__' + src.name)
            o['grp'] = 'Wheel'
            o['wheel'] = name
            o['wheel_mesh'] = 'Front'
    for o in protos:
        o.hide_render = True
        o['proto'] = True
