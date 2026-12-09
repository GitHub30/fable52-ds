"""Flat dropside cargo bed (hirabody): sub-frame, wooden deck, steel side/tail gates, posts, front guard frame (torii),
rope hooks, rear lamp stay with combination lamps, rear plate, under-run guards, mud flaps, side markers."""
import math, os, numpy as np
from lib import *

PI = math.pi
G2 = 'Details2'
S0, S1 = 1.885, 8.185          # bed front (behind the guard frame) / rear face of the tail gate
HWB = 1.145                    # outer face of the gates
Z_FRAME = 0.905                # chassis frame top
Z_SILL = 0.985                 # top of the longitudinal sills
Z_DECK = 1.078                 # top of the deck planks
Z_GATE = 1.478                 # top of the gates
Z_TORII = 3.150
POSTS = (3.985, 6.085)         # side posts between the three gates
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(HERE), 'tmp', 'tex')


# ----------------------------------------------------------------------------- number plate
def plate_image():
    """Japanese large number plate (white, green text, fictitious registration)."""
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(TEX, exist_ok=True)
    path = os.path.join(TEX, 'plate.png')
    W, H = 1024, 512
    img = Image.new('RGB', (W, H), (238, 240, 236))
    d = ImageDraw.Draw(img)
    green = (16, 84, 50)
    fp = '/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf'
    if not os.path.exists(fp):
        import glob
        c = glob.glob('/usr/share/fonts/**/ipag*.ttf', recursive=True)
        fp = c[0]
    f_top = ImageFont.truetype(fp, 118); f_kana = ImageFont.truetype(fp, 112); f_num = ImageFont.truetype(fp, 270)
    d.rounded_rectangle([8, 8, W - 8, H - 8], 30, outline=green, width=8)
    d.text((W // 2 - 330, 26), 'わかば', font=f_top, fill=green)
    d.text((W // 2 + 80, 26), '100', font=f_top, fill=green)
    d.text((52, 262), 'あ', font=f_kana, fill=green)
    d.text((196, 170), '20', font=f_num, fill=green, stroke_width=6, stroke_fill=green)
    d.rectangle([526, 306, 580, 330], fill=green)
    d.text((604, 170), '26', font=f_num, fill=green, stroke_width=6, stroke_fill=green)
    for x in (140, W - 140):
        d.ellipse([x - 22, 58, x + 22, 102], fill=(176, 178, 174), outline=(92, 94, 92), width=3)
    img.save(path)
    return path


def number_plate(cx, y, zc, facing=1):
    """Plate 440 x 220 mm in the XZ plane at y, facing -Y (front) if facing=-1 or +Y (rear) if +1."""
    w, h = 0.44, 0.22
    m = image_mat('plate', plate_image(), 0.0, 0.35)
    yp = y + facing * 0.0015
    v = [(cx - w / 2, yp, zc - h / 2), (cx + w / 2, yp, zc - h / 2), (cx + w / 2, yp, zc + h / 2), (cx - w / 2, yp, zc + h / 2)]
    if facing < 0:
        f = [(0, 1, 2, 3)]; duv = [(0, 0), (1, 0), (1, 1), (0, 1)]
    else:
        f = [(1, 0, 3, 2)]; duv = [(1, 0), (0, 0), (0, 1), (1, 1)]
    g = Geo(v, f, [m], duv=duv)
    back = box(cx - w / 2 - 0.005, cx + w / 2 + 0.005, y, y - facing * 0.006, zc - h / 2 - 0.005, zc + h / 2 + 0.005, 'steel_dark')
    return g, back


# ----------------------------------------------------------------------------- deck and sub-frame
def subframe():
    out = []
    for sx in (-1, 1):
        out.append(box(sx * 0.335, sx * 0.435, Y(S0 + 0.02), Y(S1 - 0.03), Z_FRAME, Z_SILL, 'chassis'))
        # U-bolt clamps to the chassis frame
        for s in (2.4, 3.6, 4.9, 6.6, 7.6):
            out.append(box(sx * 0.325, sx * 0.445, Y(s) - 0.035, Y(s) + 0.035, Z_FRAME - 0.012, Z_SILL + 0.008, 'steel_dark'))
            for dx in (-0.06, 0.06):
                out.append(cyl(0.008, Z_SILL - 0.69, 6, 'z', (sx * (0.385 + dx), Y(s), 0.69), m='zinc'))
    # cross bearers (channel section) every ~0.42 m reaching the side rails
    for s in np.arange(S0 + 0.10, S1 - 0.05, 0.42):
        y = Y(s)
        prof = [(-1.085, Z_SILL), (1.085, Z_SILL), (1.085, Z_DECK - 0.025), (-1.085, Z_DECK - 0.025)]
        out.append(box(-1.085, 1.085, y - 0.035, y + 0.035, Z_DECK - 0.026, Z_DECK - 0.022, 'chassis'))
        out.append(box(-1.085, 1.085, y - 0.004, y + 0.004, Z_SILL, Z_DECK - 0.026, 'chassis'))
        out.append(box(-1.085, 1.085, y - 0.035, y + 0.035, Z_SILL, Z_SILL + 0.005, 'chassis'))
    return join(out)


def deck():
    """Wooden deck planks (three slightly different tones) with a steel front and rear edge."""
    out = []
    n = 14
    w = 2.17 / n
    for i in range(n):
        x0 = -1.085 + i * w
        m = ('wood_a', 'wood_b', 'wood_c')[(i * 7) % 3]
        out.append(box(x0 + 0.003, x0 + w - 0.003, Y(S0 + 0.06), Y(S1 - 0.045), Z_DECK - 0.026, Z_DECK - 0.002, m))
    out.append(box(-1.085, 1.085, Y(S0 + 0.06), Y(S1 - 0.045), Z_DECK - 0.030, Z_DECK - 0.026, 'chassis'))
    return join(out)


def side_rail():
    """Side rail (channel) along the deck edge with rope hooks underneath (left)."""
    out = []
    prof = [(1.085, Z_DECK - 0.002), (1.140, Z_DECK - 0.002), (1.140, Z_DECK - 0.105), (1.130, Z_DECK - 0.112), (1.085, Z_DECK - 0.112),
            (1.085, Z_DECK - 0.102), (1.128, Z_DECK - 0.102), (1.128, Z_DECK - 0.012), (1.085, Z_DECK - 0.012)]
    out.append(prism(prof, Y(S0), Y(S1 - 0.04), 'bed_paint', plane='xz'))
    return join(out)


def rope_hook():
    """Folded steel rope hook under the side rail; origin at its mount."""
    p = [(0.0, 0.0, 0.0), (0.0, 0.0, -0.030), (0.018, 0.0, -0.050), (0.030, 0.0, -0.040), (0.026, 0.0, -0.022)]
    g = tube(fillet_path(p, 0.012, 3), 0.0065, 6, 'zinc')
    g = g + box(-0.004, 0.006, -0.03, 0.03, -0.012, 0.0, 'zinc')
    return g


def gate(s0, s1, rear=False):
    """Pressed steel dropside gate: profile with two beads and a rolled top (left side, outer face x = HWB)."""
    z0, z1 = Z_DECK + 0.004, Z_GATE
    xo = HWB; xi = HWB - 0.032
    prof = [(xi, z0), (xo, z0), (xo, z0 + 0.105), (xo + 0.0, z0 + 0.112), (xo - 0.010, z0 + 0.120), (xo - 0.010, z0 + 0.150), (xo, z0 + 0.158),
            (xo, z0 + 0.235), (xo - 0.010, z0 + 0.243), (xo - 0.010, z0 + 0.273), (xo, z0 + 0.281), (xo, z1 - 0.030), (xo - 0.004, z1 - 0.012),
            (xo - 0.016, z1), (xi + 0.004, z1), (xi, z1 - 0.012)]
    g = prism(prof, Y(s0) + 0.0, Y(s1) - 0.0, 'bed_paint', plane='xz')
    out = [g]
    # end caps (pressed ribs)
    for s in (s0, s1 - 0.022):
        out.append(box(xi - 0.002, xo + 0.003, Y(s), Y(s) + 0.022, z0, z1 - 0.004, 'bed_paint'))
    return join(out)


def gate_hinge():
    """Bottom hinge of a gate on the side rail; origin at the pin (pin along Y)."""
    out = [cyl(0.010, 0.07, 8, 'y', (0, -0.035, 0), m='zinc')]
    out.append(box(-0.012, 0.004, -0.030, 0.030, 0.006, 0.060, 'zinc'))
    out.append(box(-0.012, 0.004, -0.030, 0.030, -0.075, -0.006, 'zinc'))
    for z in (0.035, -0.045):
        out.append(cyl(0.006, 0.004, 6, 'x', (0.004, 0, z), m='stainless'))
    return join(out)


def gate_latch():
    """Over-centre gate latch on a post (lever folded down); origin at the pivot on the post face."""
    out = []
    out.append(box(-0.004, 0.006, -0.025, 0.025, -0.11, 0.025, 'zinc'))
    out.append(cyl(0.010, 0.024, 8, 'x', (0.0, 0.0, 0.0), m='zinc'))
    out.append(box(0.010, 0.022, -0.011, 0.011, -0.20, 0.004, 'stainless'))
    out.append(box(0.010, 0.026, -0.016, 0.016, -0.235, -0.20, 'black_plastic'))
    out.append(tube([(0.016, 0.0, -0.01), (0.016, 0.06, 0.02)], 0.006, 6, 'zinc'))
    return join(out)


def side_post(s, w=0.075):
    """Removable middle post (stanchion) between two gates (left)."""
    out = [box(HWB - 0.045, HWB + 0.004, Y(s) - w / 2, Y(s) + w / 2, Z_DECK - 0.10, Z_GATE + 0.012, 'bed_paint')]
    out.append(box(HWB - 0.050, HWB + 0.006, Y(s) - w / 2 - 0.004, Y(s) + w / 2 + 0.004, Z_DECK - 0.11, Z_DECK - 0.06, 'steel_dark'))
    out.append(box(HWB - 0.045, HWB + 0.006, Y(s) - w / 2, Y(s) + w / 2, Z_GATE + 0.004, Z_GATE + 0.014, 'black_plastic'))
    return join(out)


def rear_post():
    s = S1 - 0.040
    out = [box(1.065, HWB + 0.004, Y(s) - 0.04, Y(s) + 0.04, Z_DECK - 0.11, Z_GATE + 0.012, 'bed_paint')]
    out.append(box(1.060, HWB + 0.006, Y(s) - 0.042, Y(s) + 0.042, Z_GATE + 0.004, Z_GATE + 0.016, 'black_plastic'))
    return join(out)


def tail_gate():
    z0, z1 = Z_DECK + 0.004, Z_GATE
    yo = Y(S1); yi = yo - 0.032
    prof = [(yi, z0), (yo, z0), (yo, z0 + 0.105), (yo - 0.010, z0 + 0.120), (yo - 0.010, z0 + 0.150), (yo, z0 + 0.158),
            (yo, z0 + 0.235), (yo - 0.010, z0 + 0.243), (yo - 0.010, z0 + 0.273), (yo, z0 + 0.281), (yo, z1 - 0.030), (yo - 0.004, z1 - 0.012),
            (yo - 0.016, z1), (yi + 0.004, z1), (yi, z1 - 0.012)]
    g = prism([(y, z) for y, z in prof], -1.058, 1.058, 'bed_paint', plane='yz')
    out = [g]
    for x in (-1.058, 1.036):
        out.append(box(x, x + 0.022, yi - 0.002, yo + 0.003, z0, z1 - 0.004, 'bed_paint'))
    # rear sill under the tail gate
    out.append(box(-HWB, HWB, Y(S1 - 0.05), Y(S1), Z_DECK - 0.112, Z_DECK - 0.002, 'bed_paint'))
    return join(out)


def torii():
    """Front guard frame behind the cab: two posts, rounded top beam, lower plate, vertical bars, mid rail."""
    out = []
    s = S0 - 0.040
    y = Y(s)
    hw_ = HWB - 0.040
    zt = Z_TORII
    # posts and top beam as one bent square tube (rounded corners)
    path = fillet_path([(hw_, y, Z_DECK - 0.11), (hw_, y, zt - 0.04), (-hw_, y, zt - 0.04), (-hw_, y, Z_DECK - 0.11)], 0.14, 6)
    sq = rrect(0.08, 0.08, 0.012, 2)
    out.append(sweep(sq, path, 'bed_paint', up=(0, 1, 0)))
    # lower closed panel (front gate) with beads, and the mid rails
    out.append(box(-hw_, hw_, y - 0.014, y + 0.014, Z_DECK - 0.002, Z_GATE, 'bed_paint'))
    for zc in (Z_DECK + 0.13, Z_DECK + 0.27):
        out.append(box(-hw_ + 0.04, hw_ - 0.04, y + 0.014, y + 0.022, zc - 0.012, zc + 0.012, 'bed_paint'))
    for zc in (Z_GATE + 0.02, 2.33):
        out.append(sweep(rrect(0.06, 0.05, 0.01, 2), [(hw_, y, zc), (-hw_, y, zc)], 'bed_paint', up=(0, 1, 0)))
    # vertical round bars
    for x in np.linspace(-hw_ + 0.17, hw_ - 0.17, 11):
        out.append(cyl(0.014, zt - 0.08 - Z_GATE, 10, 'z', (float(x), y, Z_GATE), m='bed_paint', cap=False))
    # gussets at the post feet and a ladder step on the left post
    for sx in (-1, 1):
        out.append(prism([(y - 0.04, Z_DECK - 0.002), (y + 0.30, Z_DECK - 0.002), (y + 0.04, Z_DECK + 0.30)], sx * hw_ - 0.004, sx * hw_ + 0.004, 'bed_paint', plane='yz'))
    return join(out)


def lamp_stay():
    """Rear lamp stay under the bed end with the two combination lamps, reflectors, plate bracket and plate lamp."""
    det = []; red = []; amber = []; clear = []
    ys = Y(S1 - 0.105)
    # horizontal stay bar across the frame end
    det.append(box(-1.10, 1.10, ys - 0.05, ys, 0.745, 0.785, 'chassis'))
    for sx in (-1, 1):
        det.append(box(sx * 0.335, sx * 0.43, ys - 0.30, ys, 0.745, Z_FRAME, 'chassis'))
    for sx in (-1, 1):
        x0 = 0.62; x1 = 1.075
        xa, xb = sorted((sx * x0, sx * x1))
        det.append(box(xa, xb, ys - 0.02, ys + 0.045, 0.785, 0.915, 'black_plastic'))
        # three cells: outboard amber, red, inboard clear
        cells = [(1.075, 0.925, 'amber'), (0.925, 0.775, 'red'), (0.775, 0.62, 'clear')]
        for xo_, xi_, kind in cells:
            xa2, xb2 = sorted((sx * (xo_ - 0.008), sx * (xi_ + 0.008)))
            det.append(box(xa2, xb2, ys + 0.045, ys + 0.047, 0.795, 0.905, 'reflector'))
            det.append(cyl(0.020, 0.012, 10, 'y', ((xa2 + xb2) / 2, ys + 0.047, 0.85), m={'amber': 'amber_plastic', 'red': 'red_plastic', 'clear': 'lamp_white'}[kind]))
            lens = box(xa2, xb2, ys + 0.047, ys + 0.066, 0.795, 0.905, {'amber': 'M_lens_amber', 'red': 'M_lens_red', 'clear': 'M_lens_clear'}[kind])
            {'amber': amber, 'red': red, 'clear': clear}[kind].append(lens)
        # red reflector below the lamp
        det.append(box(sx * 0.80 - 0.05, sx * 0.80 + 0.05, ys - 0.004, ys + 0.012, 0.700, 0.742, 'red_plastic'))
    # plate bracket, plate lamp
    det.append(box(-0.25, 0.25, ys - 0.004, ys + 0.006, 0.80, 0.83, 'steel_dark'))
    det.append(box(-0.06, 0.06, ys - 0.004, ys + 0.040, 0.915, 0.945, 'black_plastic'))
    det.append(box(-0.04, 0.04, ys + 0.02, ys + 0.038, 0.910, 0.916, 'lamp_white'))
    return join(det), join(red), join(amber), join(clear)


def under_run_rear():
    out = []
    ys = Y(S1 - 0.14)
    out.append(prism(rrect(0.10, 0.11, 0.012, 2, cx=ys, cy=0.47), -1.02, 1.02, 'chassis', plane='yz'))
    for sx in (-1, 1):
        out.append(box(sx * 1.02, sx * 1.032, ys - 0.05, ys + 0.05, 0.415, 0.525, 'black_plastic'))
        bx = sx * 0.47
        pl = [(Y(S1 - 0.70), Z_FRAME - 0.20), (Y(S1 - 0.40), Z_FRAME - 0.20), (ys + 0.05, 0.52), (ys + 0.05, 0.42), (ys - 0.10, 0.42)]
        out.append(prism(pl, bx - 0.010, bx + 0.010, 'chassis', plane='yz'))
    return join(out)


def side_guard():
    """Side under-run guard: two rectangular rails with three brackets (left)."""
    out = []
    s0, s1 = 2.02, 4.82
    for zc in (0.425, 0.640):
        out.append(prism(rrect(0.030, 0.075, 0.008, 2, cx=1.085, cy=zc), Y(s0), Y(s1), 'chassis', plane='xz'))
        for s in (s0, s1):
            out.append(box(1.07, 1.10, Y(s) - 0.003 if s == s0 else Y(s), Y(s) if s == s0 else Y(s) + 0.003, zc - 0.0375, zc + 0.0375, 'black_plastic'))
    for s in (2.20, 3.45, 4.65):
        out.append(box(1.040, 1.070, Y(s) - 0.03, Y(s) + 0.03, 0.38, 0.69, 'chassis'))
        out.append(box(0.44, 1.07, Y(s) - 0.025, Y(s) + 0.025, 0.66, 0.70, 'chassis') if s != 3.45 else Geo())
    # amber reflector on the front of the upper rail
    out.append(box(1.098, 1.104, Y(2.30), Y(2.40), 0.62, 0.66, 'amber_plastic'))
    out.append(box(1.098, 1.104, Y(4.52), Y(4.62), 0.62, 0.66, 'amber_plastic'))
    return join(out)


def side_marker():
    """Side marker lamp (opaque amber, steady position light) on a bracket under the side rail; origin at the lamp face."""
    out = [box(-0.040, 0.0, -0.045, 0.045, -0.025, 0.025, 'black_plastic')]
    out.append(box(0.0, 0.010, -0.038, 0.038, -0.018, 0.018, 'amber_plastic'))
    out.append(box(-0.040, -0.030, -0.01, 0.01, 0.025, 0.07, 'steel_dark'))
    return join(out)


def mud_flap(s, x0, x1, z0, z1):
    out = [box(x0, x1, Y(s) - 0.005, Y(s) + 0.005, z0, z1, 'rubber_flap')]
    out.append(box(x0, x1, Y(s) - 0.012, Y(s) + 0.012, z1 - 0.035, z1 + 0.005, 'chassis'))
    for x in np.linspace(x0 + 0.05, x1 - 0.05, 4):
        out.append(cyl(0.008, 0.006, 6, 'y', (float(x), Y(s) + 0.012, z1 - 0.017), m='zinc'))
    return join(out)


def build():
    emit(subframe(), 'bed_subframe', G2, td=0.45)
    emit(deck(), 'bed_deck', G2, td=0.55, sharp=30)
    emit_lr(side_rail(), 'bed_side_rail', G2, td=0.6, sharp=30)
    rh = emit(rope_hook(), 'rope_hook', G2, td=1.0)
    rh.hide_render = True; rh['proto'] = True
    hooks = list(np.arange(2.25, 8.0, 0.62))
    for s in hooks:
        dup(rh, T(1.120, Y(s), Z_DECK - 0.112))
        dup(rh, Matrix.Diagonal((-1, 1, 1, 1)) @ T(1.120, Y(s), Z_DECK - 0.112))
    spans = [(S0 + 0.005, POSTS[0] - 0.040), (POSTS[0] + 0.040, POSTS[1] - 0.040), (POSTS[1] + 0.040, S1 - 0.082)]
    for i, (a, b) in enumerate(spans):
        emit_lr(gate(a, b), f'gate_{i}', G2, td=0.7, sharp=40)
    for s in POSTS:
        emit_lr(side_post(s), f'side_post_{s:.0f}', G2, td=0.8, bevel=0.004)
    emit_lr(rear_post(), 'rear_post', G2, td=0.8, bevel=0.004)
    emit(tail_gate(), 'tail_gate', G2, td=0.7, sharp=40)
    h = emit(gate_hinge(), 'gate_hinge', G2, td=1.2)
    h.hide_render = True; h['proto'] = True
    for (a, b) in spans:
        for s in np.linspace(a + 0.20, b - 0.20, 4):
            dup(h, T(HWB + 0.010, Y(s), Z_DECK - 0.004))
            dup(h, Matrix.Diagonal((-1, 1, 1, 1)) @ T(HWB + 0.010, Y(s), Z_DECK - 0.004))
    for x in np.linspace(-0.85, 0.85, 4):
        dup(h, T(float(x), Y(S1) + 0.010, Z_DECK - 0.004) @ R('Z', 90))
    lt = emit(gate_latch(), 'gate_latch', G2, td=1.2)
    lt.hide_render = True; lt['proto'] = True
    for s in (POSTS[0], POSTS[1]):
        for sx in (1, -1):
            for ds in (-0.0, ):
                dup(lt, Matrix.Diagonal((sx, 1, 1, 1)) @ T(HWB + 0.006, Y(s), Z_GATE - 0.06))
    for sx in (1, -1):
        dup(lt, Matrix.Diagonal((sx, 1, 1, 1)) @ T(HWB + 0.006, Y(S1 - 0.04), Z_GATE - 0.06))
        dup(lt, Matrix.Diagonal((sx, 1, 1, 1)) @ T(1.00, Y(S1) + 0.006, Z_GATE - 0.06) @ R('Z', 90))
        dup(lt, Matrix.Diagonal((sx, 1, 1, 1)) @ T(HWB + 0.006, Y(S0 + 0.005), Z_GATE - 0.06))
    emit(torii(), 'torii', G2, td=0.7, sharp=40)
    det, red, amber, clear = lamp_stay()
    emit(det, 'rear_lamps', 'Details', td=1.4, bevel=0.003)
    emit(red, 'rear_lens_red', 'Glass')
    emit(amber, 'rear_lens_amber', 'Glass')
    emit(clear, 'rear_lens_clear', 'Glass')
    plate, back = number_plate(0.0, Y(S1 - 0.105) + 0.030, 0.635, facing=1)
    for sx in (-1, 1):   # straps from the lamp-bar bracket down to the lowered plate
        back = back + box(sx * 0.17 - 0.015, sx * 0.17 + 0.015, Y(S1 - 0.105) - 0.004, Y(S1 - 0.105) + 0.024, 0.70, 0.83, 'steel_dark')
    emit(plate, 'plate_rear', 'Details', td=5.0, recalc=False, sharp=None)
    emit(back, 'plate_rear_back', 'Details', td=0.4)
    emit(under_run_rear(), 'under_run_rear', G2, td=0.6, bevel=0.004)
    emit_lr(side_guard(), 'side_guard', G2, td=0.7)
    sm = emit(side_marker(), 'side_marker', 'Details', td=1.2)
    sm.hide_render = True; sm['proto'] = True
    for s in (2.60, 4.55, 6.75, 7.85):
        dup(sm, T(HWB - 0.020, Y(s), Z_DECK - 0.17))
        dup(sm, Matrix.Diagonal((-1, 1, 1, 1)) @ T(HWB - 0.020, Y(s), Z_DECK - 0.17))
    emit_lr(mud_flap(6.10, 0.58, 1.10, 0.20, Z_DECK - 0.112), 'mud_flap_rear', G2, td=0.6)
    emit_lr(mud_flap(1.80, 0.70, 1.08, 0.24, 0.90), 'mud_flap_front', G2, td=0.6)
