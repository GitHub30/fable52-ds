"""Aluminium wing-body box van: floor, gates, wing panels, frames, rear doors, hardware, rear lamps."""
import math, os, numpy as np
from lib import *

PI = math.pi
G2 = 'Details2'
S0, S1 = 2.20, 11.89
HWB = 1.245
Z_RAILB, Z_FLOOR, Z_GATE, Z_TOP = 1.06, 1.20, 1.98, 3.75
S_POST = 7.05
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(HERE), 'tmp', 'tex')


def plate_image():
    """Japanese number plate texture (fictitious registration)."""
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(TEX, exist_ok=True)
    path = os.path.join(TEX, 'plate.png')
    W, H = 880, 440
    img = Image.new('RGB', (W, H), (236, 238, 234))
    d = ImageDraw.Draw(img)
    green = (18, 78, 46)
    fp = '/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf'
    if not os.path.exists(fp):
        import glob
        c = glob.glob('/usr/share/fonts/**/ipag*.ttf', recursive=True) + glob.glob('/usr/share/fonts/**/*Gothic*.tt*', recursive=True)
        fp = c[0] if c else '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    f_top = ImageFont.truetype(fp, 104); f_kana = ImageFont.truetype(fp, 96); f_num = ImageFont.truetype(fp, 232)
    d.rounded_rectangle([6, 6, W - 6, H - 6], 26, outline=green, width=7)
    d.text((W // 2 - 300, 22), 'わかば', font=f_top, fill=green)
    d.text((W // 2 + 60, 22), '500', font=f_top, fill=green)
    d.text((44, 220), 'あ', font=f_kana, fill=green)
    # bold digits: draw with stroke
    d.text((170, 150), '20', font=f_num, fill=green, stroke_width=5, stroke_fill=green)
    d.rectangle([452, 262, 498, 284], fill=green)
    d.text((520, 150), '26', font=f_num, fill=green, stroke_width=5, stroke_fill=green)
    for x in (120, W - 120):
        d.ellipse([x - 20, 50, x + 20, 90], fill=(170, 172, 168), outline=(90, 92, 90), width=3)
    img.save(path)
    return path


def number_plate(cx, y, zc, facing=1):
    """Plate 440 x 220 mm in the XZ plane at y, facing -Y (front) if facing=-1 or +Y (rear) if +1."""
    w, h = 0.44, 0.22
    m = image_mat('plate', plate_image(), 0.0, 0.35)
    yp = y + facing * 0.0015       # the printed face sits just proud of its backing plate
    v = [(cx - w / 2, yp, zc - h / 2), (cx + w / 2, yp, zc - h / 2), (cx + w / 2, yp, zc + h / 2), (cx - w / 2, yp, zc + h / 2)]
    if facing < 0:
        f = [(0, 1, 2, 3)]; duv = [(0, 0), (1, 0), (1, 1), (0, 1)]
    else:
        f = [(1, 0, 3, 2)]; duv = [(1, 0), (0, 0), (0, 1), (1, 1)]
    g = Geo(v, f, [m], duv=duv)
    back = box(cx - w / 2 - 0.004, cx + w / 2 + 0.004, y, y - facing * 0.004 if False else y - facing * 0.006, zc - h / 2 - 0.004, zc + h / 2 + 0.004, 'steel_dark')
    return g, back


def gate(s0, s1):
    """Aluminium drop-side gate between stations s0..s1 (left side)."""
    out = []
    z0, z1 = Z_FLOOR + 0.006, Z_GATE - 0.006
    n = 5
    ph = (z1 - z0) / n
    xo = 1.238
    prof = [(1.198, z0)]
    for i in range(n):
        a = z0 + i * ph; b = a + ph
        prof += [(xo, a + 0.004), (xo + 0.0025, a + 0.012), (xo + 0.0025, b - 0.012), (xo, b - 0.004)]
        if i < n - 1:
            prof += [(xo - 0.004, b)]
    prof += [(1.198, z1)]
    # prism along y of the (x,z) profile
    g = prism(prof, Y(s0) + 0.05, Y(s1) - 0.05, 'alu', plane='xz')
    out.append(g)
    # end channels
    for s in (s0, s1 - 0.05):
        out.append(box(1.196, xo + 0.006, Y(s), Y(s) + 0.05, z0, z1, 'alu'))
    # top cap rail
    out.append(box(1.194, xo + 0.005, Y(s0), Y(s1), z1 - 0.03, z1, 'alu'))
    return join(out)


def hinge():
    """Gate hinge on the lower rail, origin at the hinge pin centre (pin along Y)."""
    out = []
    out.append(cyl(0.011, 0.085, 8, 'y', (0, -0.0425, 0), m='zinc'))
    out.append(box(-0.004, 0.006, -0.038, 0.038, 0.0, 0.07, 'zinc'))       # upper leaf on the gate
    out.append(box(-0.004, 0.006, -0.038, 0.038, -0.075, 0.0, 'zinc'))     # lower leaf on the rail
    for z in (0.045, -0.05):
        for y in (-0.02, 0.02):
            out.append(cyl(0.007, 0.004, 6, 'x', (0.006, y, z), m='stainless'))
    return join(out)


def latch():
    """Gate latch lever on a post, origin at the top pivot."""
    out = []
    out.append(box(-0.003, 0.006, -0.03, 0.03, -0.10, 0.03, 'zinc'))       # base plate
    out.append(box(0.006, 0.020, -0.012, 0.012, -0.24, 0.0, 'stainless'))  # lever
    out.append(cyl(0.012, 0.03, 8, 'x', (-0.003, 0, 0.0), m='zinc'))
    out.append(box(0.006, 0.024, -0.016, 0.016, -0.28, -0.24, 'stainless'))
    return join(out)


def wing_panel(s0, s1):
    """Corrugated wing side panel (left). Returns (geo, uv preset)"""
    z0, z1 = 2.078, 3.650
    pitch = 0.0375
    n = int(round((z1 - z0) / pitch))
    pitch = (z1 - z0) / n
    xv, xt = 1.2355, 1.2415
    prof = []
    for i in range(n):
        a = z0 + i * pitch
        prof += [(xv, a), (xv, a + 0.010), (xt, a + 0.015), (xt, a + 0.0325)]
    prof.append((xv, z1))
    prof = np.array(prof)
    y0, y1 = Y(s0), Y(s1)
    k = len(prof)
    v = np.vstack([np.column_stack([prof[:, 0], np.full(k, y0), prof[:, 1]]), np.column_stack([prof[:, 0], np.full(k, y1), prof[:, 1]])])
    f = [(i, i + k, i + k + 1, i + 1) for i in range(k - 1)]
    g = Geo(v, f, ['alu_rib'] * len(f))
    # atlas uv preset (pseudo metres): compress the long direction
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
    uv = np.vstack([np.column_stack([np.zeros(k), arc]), np.column_stack([np.full(k, 0.55), arc])])
    return g, uv


def lock_rod(x):
    """Rear door lock rod with guides, cams, keepers and handle; x = rod centre."""
    out = []
    ys = Y(S1) + 0.022
    out.append(cyl(0.0135, 3.66 - 1.165, 10, 'z', (x, ys, 1.165), m='stainless'))
    for z in (1.34, 2.06, 2.80, 3.48):
        out.append(box(x - 0.035, x + 0.035, Y(S1) - 0.002, ys + 0.018, z - 0.02, z + 0.02, 'zinc'))
    for z, sg in ((1.165, -1), (3.66, 1)):
        out.append(box(x - 0.03, x + 0.03, ys - 0.016, ys + 0.022, z - 0.015, z + 0.015, 'zinc'))            # cam
        out.append(box(x - 0.045, x + 0.045, Y(S1) - 0.002, ys + 0.026, z + sg * 0.012, z + sg * 0.045, 'zinc'))  # keeper on frame
    return join(out)


def rod_handle(x, dirn):
    out = []
    ys = Y(S1) + 0.022
    z = 1.60
    out.append(box(min(x, x + dirn * 0.30), max(x, x + dirn * 0.30), ys + 0.012, ys + 0.024, z - 0.014, z + 0.014, 'stainless'))
    out.append(box(x - 0.025, x + 0.025, ys - 0.016, ys + 0.026, z - 0.03, z + 0.03, 'zinc'))
    xc = x + dirn * 0.22
    out.append(box(xc - 0.035, xc + 0.035, Y(S1) - 0.002, ys + 0.030, z - 0.075, z + 0.03, 'zinc'))               # catch
    out.append(box(xc - 0.018, xc + 0.018, ys + 0.030, ys + 0.038, z - 0.06, z + 0.02, 'stainless'))
    return join(out)


def door_hinge(z):
    """Rear door hinge on the left post (blade on the door, knuckle on the post)."""
    out = []
    ys = Y(S1)
    out.append(box(0.90, 1.165, ys, ys + 0.008, z - 0.022, z + 0.022, 'stainless'))
    out.append(box(1.165, 1.235, ys, ys + 0.008, z - 0.045, z + 0.045, 'stainless'))
    out.append(cyl(0.013, 0.10, 8, 'z', (1.17, ys + 0.012, z - 0.05), m='stainless'))
    for x in (0.94, 1.03, 1.12):
        out.append(cyl(0.008, 0.005, 6, 'y', (x, ys + 0.008, z), m='zinc'))
    for dz in (-0.03, 0.03):
        out.append(cyl(0.008, 0.005, 6, 'y', (1.21, ys + 0.008, z + dz), m='zinc'))
    return join(out)


def tail_lamp():
    """Three-section rear combination lamp (left side): housing in Details, lenses returned separately."""
    ys = Y(S1 - 0.005)
    x0, w, zc, h = 0.735, 0.130, 0.905, 0.118
    out = []
    lenses = []
    out.append(box(x0 - 0.012, x0 + 3 * w + 0.012, ys - 0.03, ys + 0.022, zc - h / 2 - 0.012, zc + h / 2 + 0.012, 'black_plastic'))
    cols = ['M_lens_clear', 'M_lens_red', 'M_lens_amber']
    refl = ['lamp_white', 'red_plastic', 'amber_plastic']
    for i in range(3):
        xa = x0 + i * w + 0.004; xb = x0 + (i + 1) * w - 0.004
        # chrome reflector bowl
        out.append(box(xa, xb, ys + 0.0225, ys + 0.024, zc - h / 2 + 0.004, zc + h / 2 - 0.004, 'reflector'))
        out.append(cyl(0.016, 0.012, 8, 'y', ((xa + xb) / 2, ys + 0.024, zc), m='white_plastic'))
        lens = box(xa, xb, ys + 0.024, ys + 0.042, zc - h / 2 + 0.004, zc + h / 2 - 0.004, cols[i])
        # drop the back face of the lens box (keep it as a shell)
        lenses.append(lens)
    return join(out), join(lenses)


def build():
    out = []
    # ---- floor structure
    rail_prof = [(1.185, Z_RAILB), (1.245, Z_RAILB), (1.245, Z_FLOOR - 0.012), (1.238, Z_FLOOR - 0.004), (1.238, Z_FLOOR), (1.185, Z_FLOOR)]
    rail = prism(rail_prof, Y(S0), Y(S1 - 0.12), 'alu', plane='xz')
    emit_lr(rail, 'box_rail', G2, td=0.8)
    floor = [box(-1.185, 1.185, Y(S0), Y(S1 - 0.12), Z_FLOOR - 0.03, Z_FLOOR, 'chassis')]
    for s in np.arange(S0 + 0.2, S1 - 0.15, 0.405):
        floor.append(box(-1.185, 1.185, Y(s) - 0.03, Y(s) + 0.03, 1.085, Z_FLOOR - 0.03, 'steel_dark'))
    for sx in (-1, 1):
        floor.append(box(sx * 0.33, sx * 0.43, Y(S0 + 0.05), Y(11.74), 1.02, 1.085, 'steel_dark'))
    emit(join(floor), 'box_floor', G2, td=0.35)
    # ---- front bulkhead
    fb = [box(-1.215, 1.215, Y(S0) + 0.012, Y(S0) + 0.06, Z_RAILB, Z_TOP - 0.02, 'alu')]
    for x in (-0.62, 0.0, 0.62):
        fb.append(prism([(x - 0.045, Y(S0) + 0.012), (x - 0.03, Y(S0) - 0.012), (x + 0.03, Y(S0) - 0.012), (x + 0.045, Y(S0) + 0.012)], Z_RAILB + 0.05, Z_TOP - 0.1, 'alu', plane='xy'))
    fb.append(box(-1.215, 1.215, Y(S0) - 0.006, Y(S0) + 0.012, Z_TOP - 0.13, Z_TOP - 0.02, 'alu'))
    fb.append(box(-1.215, 1.215, Y(S0) - 0.006, Y(S0) + 0.012, Z_RAILB, Z_RAILB + 0.12, 'alu'))
    emit(join(fb), 'box_front', G2, td=0.5)
    # corner posts (front and rear), rounded outer edge
    def post(sa, sb, front):
        r = 0.03
        if front:
            poly = [(1.245 - r, Y(sa))] + arc2((1.245 - r, Y(sa) + r), r, -90, 0, 4)[1:] + [(1.245, Y(sb)), (1.17, Y(sb)), (1.17, Y(sa))]
        else:
            poly = [(1.245, Y(sa))] + arc2((1.245 - r, Y(sb) - r), r, 0, 90, 4) + [(1.13, Y(sb)), (1.13, Y(sa))]
        return prism(poly, Z_RAILB, Z_TOP - 0.04, 'alu', plane='xy')
    emit_lr(post(S0, S0 + 0.13, True), 'post_front', G2, td=0.8, sharp=50)
    emit_lr(post(S1 - 0.12, S1, False), 'post_rear', G2, td=0.8, sharp=50)
    # centre post between the gates
    cp = [box(1.19, 1.241, Y(S_POST - 0.075), Y(S_POST + 0.075), Z_FLOOR, Z_GATE + 0.005, 'alu')]
    cp.append(box(1.241, 1.245, Y(S_POST - 0.055), Y(S_POST + 0.055), Z_FLOOR - 0.10, Z_FLOOR + 0.16, 'alu_cast'))
    emit_lr(join(cp), 'post_centre', G2, td=0.8, bevel=0.004)
    # ---- gates
    emit_lr(gate(S0 + 0.135, S_POST - 0.08), 'gate_front', G2, td=1.0, sharp=10)
    emit_lr(gate(S_POST + 0.08, S1 - 0.125), 'gate_rear', G2, td=1.0, sharp=10)
    # hinges
    h = emit(hinge().move(1.247, 0, Z_FLOOR + 0.004), 'hinge', G2, td=1.2)
    h.hide_render = True; h['proto'] = True
    stations = []
    for (a, b) in ((S0 + 0.135, S_POST - 0.08), (S_POST + 0.08, S1 - 0.125)):
        stations += [a + 0.14, a + 0.28, b - 0.14, b - 0.28]
        nmid = 6
        for i in range(nmid):
            stations.append(a + 0.28 + (b - a - 0.56) * (i + 1) / (nmid + 1))
    for s in stations:
        dup(h, T(0, Y(s), 0))
        dup(h, Matrix.Diagonal((-1, 1, 1, 1)) @ T(0, Y(s), 0))
    # latches at the posts
    lt = emit(latch().move(1.247, 0, 0), 'latch', G2, td=1.2)
    lt.hide_render = True; lt['proto'] = True
    for s in (S0 + 0.10, S_POST - 0.045, S_POST + 0.045, S1 - 0.09):
        dup(lt, T(0, Y(s), Z_GATE - 0.03))
        dup(lt, Matrix.Diagonal((-1, 1, 1, 1)) @ T(0, Y(s), Z_GATE - 0.03))
    # ---- wing: lower frame rail, corrugated panel, end frames, top corner, roof
    wing = []
    wing.append(prism([(1.205, Z_GATE + 0.004), (1.243, Z_GATE + 0.004), (1.245, Z_GATE + 0.02), (1.245, 2.06), (1.241, 2.078), (1.205, 2.078)], Y(S0 + 0.13), Y(S1 - 0.12), 'alu', plane='xz'))
    wing.append(box(1.21, 1.24, Y(S0 + 0.13), Y(S1 - 0.12), Z_GATE - 0.006, Z_GATE + 0.004, 'rubber'))
    for (a, b) in ((S0 + 0.13, S0 + 0.19), (S1 - 0.18, S1 - 0.12)):
        wing.append(box(1.205, 1.244, Y(a), Y(b), 2.078, 3.652, 'alu'))
    # top corner extrusion (rounded)
    r = 0.045
    corner = [(1.205, 3.652), (1.245, 3.652)] + arc2((1.245 - r, Z_TOP - 0.008 - r), r, 0, 90, 5) + [(1.15, Z_TOP - 0.008), (1.15, Z_TOP - 0.03), (1.205, Z_TOP - 0.03)]
    wing.append(prism(corner, Y(S0 + 0.13), Y(S1 - 0.12), 'alu', plane='xz'))
    # roof panel half
    wing.append(prism([(0.085, Z_TOP - 0.004), (1.15, Z_TOP - 0.012), (1.15, Z_TOP - 0.03), (0.085, Z_TOP - 0.022)], Y(S0 + 0.13), Y(S1 - 0.12), 'alu', plane='xz'))
    emit_lr(join(wing), 'wing_frame', G2, td=0.6, sharp=30)
    g, uv = wing_panel(S0 + 0.19, S1 - 0.18)
    o = emit(g, 'wing_panel_L', G2, td=1.0, sharp=50, merge=0)
    o['uv_preset'] = uv.ravel().tolist()
    dup(o, Matrix.Diagonal((-1, 1, 1, 1)), 'wing_panel_R')
    # vertical seams on the wing sides and across the roof
    seams = []
    nseg = 8
    for i in range(1, nseg):
        s = S0 + 0.19 + (S1 - 0.18 - S0 - 0.19) * i / nseg
        seams.append(box(1.236, 1.2435, Y(s) - 0.016, Y(s) + 0.016, 2.078, 3.652, 'alu'))
        seams.append(box(0.085, 1.15, Y(s) - 0.014, Y(s) + 0.014, Z_TOP - 0.012, Z_TOP - 0.002, 'alu'))
    emit_lr(join(seams), 'wing_seams', G2, td=0.5)
    # centre roof beam with hinge covers
    cb = [prism([(-0.09, Z_TOP - 0.03), (0.09, Z_TOP - 0.03), (0.09, Z_TOP - 0.008), (0.07, Z_TOP - 0.004), (-0.07, Z_TOP - 0.004), (-0.09, Z_TOP - 0.008)], Y(S0), Y(S1), 'alu', plane='xz')]
    for i in range(9):
        s = S0 + 0.6 + i * 1.06
        for sx in (-1, 1):
            cb.append(box(sx * 0.07, sx * 0.17, Y(s) - 0.05, Y(s) + 0.05, Z_TOP - 0.010, Z_TOP, 'zinc'))
    emit(join(cb), 'roof_beam', G2, td=0.5)
    # ---- rear frame: header, sill, doors
    rf = [box(-1.13, 1.13, Y(S1 - 0.12), Y(S1), 3.61, Z_TOP - 0.04, 'alu')]
    rf.append(box(-1.245, 1.245, Y(S1 - 0.12), Y(S1) + 0.004, Z_TOP - 0.05, Z_TOP - 0.006, 'alu'))
    rf.append(box(-1.245, 1.245, Y(S1 - 0.14), Y(S1) + 0.006, Z_RAILB, Z_FLOOR + 0.012, 'alu'))
    # lamp apron below the sill
    rf.append(box(-1.245, 1.245, Y(S1 - 0.04), Y(S1) - 0.006, 0.80, Z_RAILB, 'alu'))
    # rubber dock buffers
    for x in (-1.19, -0.40, 0.40, 1.19):
        rf.append(box(x - 0.035, x + 0.035, Y(S1) - 0.006, Y(S1) + 0.045, 0.88, 1.03, 'rubber'))
    emit(join(rf), 'rear_frame', G2, td=0.8, bevel=0.004)
    doors = []
    for sx in (-1, 1):
        xa, xb = sorted((sx * 0.006, sx * 1.127))
        doors.append(box(xa, xb, Y(S1) - 0.03, Y(S1) - 0.004, Z_FLOOR + 0.014, 3.607, 'alu'))
        # perimeter frame, slightly proud
        t = 0.045
        doors.append(box(xa, xb, Y(S1) - 0.004, Y(S1), 3.607 - t, 3.607, 'alu'))
        doors.append(box(xa, xb, Y(S1) - 0.004, Y(S1), Z_FLOOR + 0.014, Z_FLOOR + 0.014 + t, 'alu'))
        doors.append(box(xa, xa + t, Y(S1) - 0.004, Y(S1), Z_FLOOR + 0.014 + t, 3.607 - t, 'alu'))
        doors.append(box(xb - t, xb, Y(S1) - 0.004, Y(S1), Z_FLOOR + 0.014 + t, 3.607 - t, 'alu'))
    doors.append(box(-0.006, 0.006, Y(S1) - 0.02, Y(S1) - 0.002, Z_FLOOR + 0.014, 3.607, 'rubber'))
    emit(join(doors), 'rear_doors', G2, td=0.8)
    hw = []
    for x in (0.30, 0.82):
        hw.append(lock_rod(x))
    hw.append(rod_handle(0.30, 1)); hw.append(rod_handle(0.82, -1))
    for z in (1.52, 2.14, 2.80, 3.40):
        hw.append(door_hinge(z))
    emit_lr(join(hw), 'door_hardware', G2, td=1.0)
    # ---- rear lamps, reflectors, plate, markers
    hous, lens = tail_lamp()
    emit_lr(hous, 'tail_lamp', 'Details', td=1.3, bevel=0.003)
    for i, part in enumerate(('clear', 'red', 'amber')):
        pass
    emit_lr(lens, 'tail_lens', 'Glass')
    misc = []
    for sx in (-1, 1):
        misc.append(box(sx * 0.57 - 0.045, sx * 0.57 + 0.045, Y(S1) - 0.006, Y(S1) + 0.006, 0.87, 0.94, 'red_plastic'))     # reflectors
        misc.append(box(sx * 1.10 - 0.05, sx * 1.10 + 0.05, Y(S1) + 0.004, Y(S1) + 0.02, 3.695, 3.725, 'red_plastic'))     # rear top markers
        misc.append(box(sx * 1.10 - 0.05, sx * 1.10 + 0.05, Y(S0) - 0.022, Y(S0) - 0.006, 3.655, 3.685, 'amber_plastic'))  # front top markers
    emit(join(misc), 'box_markers', 'Details', td=1.0, bevel=0.002)
    plate, back = number_plate(0.82, Y(S1) + 0.012, 0.64, facing=1)
    emit(plate, 'plate_rear', 'Details', td=1.6, recalc=False, sharp=None)
    pb = [back, box(0.62, 1.02, Y(S1) - 0.02, Y(S1) + 0.008, 0.75, 0.80, 'steel_dark'), box(0.72, 0.92, Y(S1) + 0.006, Y(S1) + 0.04, 0.765, 0.79, 'black_plastic')]
    emit(join(pb), 'plate_rear_bracket', 'Details', td=0.6)
    # side turn signal lamps under the box (round amber), left and right
    for s in (5.05, 10.95):
        base = cyl(0.05, 0.03, 12, 'x', (1.186, Y(s), 0.985), m='black_plastic') + box(1.15, 1.21, Y(s) - 0.02, Y(s) + 0.02, 1.02, 1.06, 'chassis')
        emit_lr(base, 'side_turn_base', 'Details', td=0.8)
        lens = lathe([(0.044, 0.0), (0.044, 0.012), (0.030, 0.024), (0.0, 0.028)], 12, 'x', (1.215, Y(s), 0.985), m='M_lens_amber')
        emit_lr(lens, 'side_turn_lens', 'Glass')
