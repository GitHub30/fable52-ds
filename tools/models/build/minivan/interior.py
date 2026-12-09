"""Interior: closed cabin shell (door cards, pillar trims, headlining, floor, firewall), dashboard with
instrument binnacle and centre screen, bridge console, three rows of seats (2 + 2 + 3), steering wheel
(right-hand drive), pedals, rear-view mirror, overhead console."""
import numpy as np
import shapely
from shapely.geometry import Polygon, box, Point
from shapely import affinity
import surf, layout as LY
from surf import SIDE_R, TOP, FRONT, REAR, OBL_R, XF, XR, sstep
from skin import Part, merge_parts, dense, biggest, round_corners, skin_part, offset_part, smooth_poly
from prims import (mk, xform, rot, grid, lathe, sweep, prism, rbox, disc, skin_sweep, ring_sweep, skin_curve, half_round, rounded_rect,
                   ellipse, tri_poly, unit, frame_from)
from layout import mirror_s, mirror_y, xf

Z_FLOOR = 0.400
D_TRIM = 0.060                   # depth of the inner trim below the outer skin
EYE = np.array([2.200, 0.370, 1.440])        # assumed driver's eye point (model frame)
SW_C = np.array([1.790, 0.370, 1.085])       # steering wheel hub centre
SW_TILT = 24.0                               # column axis above horizontal (degrees)
Y_SEAT = 0.385


def cushion(size, r, mat, name, n=4, squash=(1, 1, 1)):
    return rbox(size, mat, name=name, r=r, n=n)


def seat(x_h, y, mat='leather', mat2='leather2', w=0.52, recl=22.0, name='seat', arm=False, z_c=0.70, base_h=None, back_h=0.62):
    """a seat whose cushion top centre is at (x_h, y, z_c); the occupant faces -x"""
    P = []
    cl = 0.50                                             # cushion length
    Rc = rot('y', 6.0)
    # cushion: main pad + side bolsters
    P.append(xform(rbox((cl, w - 0.10, 0.13), mat2, name=name, r=0.045, n=3), R=Rc, t=(x_h - 0.06, y, z_c - 0.055)))
    for sg in (1, -1):
        P.append(xform(rbox((cl - 0.02, 0.085, 0.15), mat, name=name, r=0.040, n=3), R=Rc, t=(x_h - 0.06, y + sg * (w / 2 - 0.040), z_c - 0.045)))
    # base
    bh = (z_c - 0.12 - Z_FLOOR) if base_h is None else base_h
    P.append(rbox((cl - 0.06, w - 0.06, bh), 'int_plastic', name=name + '_base', r=0.02, n=2, origin=(x_h - 0.04, y, Z_FLOOR + bh / 2)))
    # backrest (reclined about the y axis; top leans rearwards = +x)
    Rb = rot('y', recl)
    piv = np.array([x_h + 0.215, y, z_c - 0.02])
    def bk(size, off, m, r):
        return xform(rbox(size, m, name=name, r=r, n=3), R=Rb, t=piv + Rb @ np.array(off))
    P.append(bk((0.115, w - 0.11, back_h), (0.0, 0, back_h / 2), mat2, 0.050))
    for sg in (1, -1):
        P.append(bk((0.135, 0.090, back_h - 0.04), (-0.012, sg * (w / 2 - 0.043), back_h / 2 - 0.01), mat, 0.042))
    P.append(bk((0.10, w - 0.14, 0.10), (-0.004, 0, back_h + 0.005), mat, 0.045))               # shoulder roll
    # headrest on two posts
    P.append(bk((0.105, 0.27, 0.185), (0.012, 0, back_h + 0.165), mat, 0.045))
    for sg in (1, -1):
        post = lathe([(0.006, 0.0), (0.006, 0.12)], 'satin', name=name + '_post', n=6)
        P.append(xform(post, R=Rb, t=piv + Rb @ np.array((0.012, sg * 0.07, back_h + 0.0))))
    if arm:
        for sg in (1, -1):
            P.append(rbox((0.40, 0.085, 0.075), mat, name=name + '_arm', r=0.030, n=3, origin=(x_h + 0.02, y + sg * (w / 2 + 0.035), z_c + 0.165)))
            P.append(rbox((0.10, 0.07, 0.17), 'int_plastic', name=name + '_armpost', r=0.02, n=2, origin=(x_h + 0.15, y + sg * (w / 2 + 0.035), z_c + 0.055)))
    return P


class Interior:
    def __init__(self, sk):
        self.sk = sk
        self.parts = []
        self.steering = []

    def add(self, p, mirror=False):
        if isinstance(p, (list, tuple)):
            for q in p: self.add(q, mirror)
            return
        self.parts.append(p)
        if mirror:
            self.parts.append(p.mirrored())

    # ------------------------------------------------------------------ cabin shell
    def shell(self):
        S, Re, Tp = self.sk.S, self.sk.Re, self.sk.Tp
        regs = self.sk.regions
        inner = lambda p, d=D_TRIM: offset_part(p, d)
        # --- side walls (right, mirrored): from the kick panel to the D pillar line
        dl = lambda x: LY.dlo_top(x) + 0.030
        wall = LY.poly_between(lambda x: np.full_like(x, Z_FLOOR - 0.03), dl, 1.02, 4.60)
        holes = []
        for k, fr in (('fq_glass', 0.016), ('fd_glass', 0.012), ('sd_glass', 0.022)):
            holes.append(biggest(regs[k][1].buffer(-fr + 0.003)))
        rq = biggest(regs['rq_glass_R'][1].buffer(-0.026 + 0.003))
        rq_side = xf(rq, REAR, SIDE_R)
        holes.append(rq_side)
        # the rear part of the wall (behind the D pillar line s = S_DP) belongs to the rear shell
        dp = xf(box(LY.S_DP - 0.02, 0.2, LY.S_DP + 0.9, 1.9), REAR, SIDE_R)
        w = wall
        for h_ in holes:
            w = w.difference(h_)
        w = biggest(w.intersection(box(0, 0, 4.545, 3)))
        # wheel-house bulges cut the lower wall
        w = biggest(w.difference(box(XR - 0.46, 0, XR + 0.47, 0.84)).difference(box(1.02, 0, XF + 0.50, 0.62)))
        up = skin_part(SIDE_R, biggest(w.intersection(box(0, 1.18, 6, 3))), 'pillar_trim', 'Details', 'trim_upper', None, h=0.12, ang=14, tol=0.002)
        lo = skin_part(SIDE_R, biggest(w.intersection(box(0, 0, 6, 1.18))), 'int_soft', 'Details', 'trim_lower', None, h=0.14, ang=14, tol=0.002)
        self.add(inner(up), True); self.add(inner(lo), True)
        # window reveals: from the frit to the trim surface
        for h_, ch in ((holes[0], SIDE_R), (holes[1], SIDE_R), (holes[2], SIDE_R), (rq, REAR)):
            ring = np.asarray(h_.simplify(0.002).exterior.coords)
            self.add(ring_sweep(ch, ring, np.array([(0.0, -0.0036), (0.0, -D_TRIM - 0.001)]), 'int_plastic', name='reveal', h=0.05), True)
        self.side_holes = holes
        # --- rear shell: D pillars, tailgate inner panel with the screen opening
        rg = biggest(regs['rear_glass'][1].buffer(-0.040 + 0.003))
        rear = box(-LY.S_DP - 0.11, Z_FLOOR + 0.02, LY.S_DP + 0.11, 1.80).difference(rg)
        rr = xf(box(0, 0, 4.545, 3).intersection(box(4.0, 0.0, 4.545, 2.0)), SIDE_R, REAR)
        s_cut = rr.bounds[0]            # s of the side wall's rear edge
        rear = box(-s_cut, Z_FLOOR + 0.02, s_cut, 1.80).difference(rg)
        rear = rear.difference(rq).difference(mirror_s(rq))
        self.add(inner(skin_part(REAR, biggest(rear.intersection(box(-3, 1.20, 3, 3))), 'pillar_trim', 'Details', 'trim_rear_up', None, h=0.12, ang=14, tol=0.002)))
        self.add(inner(skin_part(REAR, biggest(rear.intersection(box(-3, 0, 3, 1.20))), 'int_soft', 'Details', 'trim_rear_lo', None, h=0.14, ang=14, tol=0.002)))
        self.add(ring_sweep(REAR, np.asarray(rg.simplify(0.002).exterior.coords), np.array([(0.0, -0.0036), (0.0, -D_TRIM - 0.001)]), 'int_plastic', name='reveal', h=0.05))
        # --- roof rail / A pillar inner trim (oblique chart), headlining (top chart)
        rail = biggest(regs['rail'][1].buffer(0.035))
        sdf = regs['sd_frame'][1]
        rail = biggest(rail.union(sdf.buffer(0.02)))
        self.add(inner(skin_part(OBL_R, rail, 'pillar_trim', 'Details', 'trim_rail', None, h=0.10, ang=14, tol=0.002), 0.050), True)
        yd = Tp['_yd']
        xs = np.linspace(1.80, 4.66, 60)
        hl = Polygon(np.concatenate([np.stack([xs, yd(xs) + 0.03], -1), np.stack([xs[::-1], -yd(xs[::-1]) - 0.03], -1)]))
        ysr = np.linspace(-0.70, 0.70, 40)
        front_cut = Polygon(np.concatenate([np.stack([1.770 + 0.105 * (np.abs(ysr) / 0.65) ** 2 - 0.02, ysr], -1), [(4.9, 0.70), (4.9, -0.70)]]))
        self.add(inner(skin_part(TOP, biggest(hl.intersection(front_cut)), 'headliner', 'Details', 'headliner', None, h=0.16, ang=14, tol=0.002), 0.050))
        # windscreen reveal: header and A pillar sides (dashboard closes the bottom)
        wsg = biggest(regs['windscreen'][1].buffer(-0.028))
        self.add(ring_sweep(TOP, np.asarray(wsg.simplify(0.003).exterior.coords), np.array([(0.0, -0.0036), (0.0, -0.052)]), 'int_plastic', name='reveal_ws', h=0.06))
        # moonroof shades (closed) directly under the glass
        for k in ('moonroof',):
            g = regs[k][1]
            sh = skin_part(TOP, biggest(g.buffer(-0.03)), 'headliner', 'Details', 'moonroof_shade', None, h=0.2)
            self.add(offset_part(sh, 0.012), True)
        # --- floor, firewall, wheel houses, cargo floor
        xs = np.linspace(1.00, 4.86, 50)
        ys = SIDE_R.to3d(np.stack([np.minimum(xs, 4.5), np.full_like(xs, Z_FLOOR + 0.02)], -1))[:, 1] - 0.03
        ys = np.where(xs > 4.5, ys - 0.25 * ((xs - 4.5) / 0.36) ** 2, ys)
        fl = Polygon(np.concatenate([np.stack([xs, ys], -1), np.stack([xs[::-1], -ys[::-1]], -1)]))
        for xc in (XF, XR):                 # the wheel wells are outside the cabin
            fl = fl.difference(box(xc - 0.430, 0.578, xc + 0.430, 2)).difference(box(xc - 0.430, -2, xc + 0.430, -0.578))
        fl = biggest(fl)
        V2, T = tri_poly(fl, h=0.35)
        zf = Z_FLOOR + 0.0 * V2[:, 0]
        self.add(mk(np.stack([V2[:, 0], V2[:, 1], zf], -1), T, 'carpet', name='floor'))
        self.add(mk(np.stack([V2[:, 0], V2[:, 1], zf - 0.14], -1), T[:, ::-1], 'underbody', name='floor_under'))
        # firewall + toe board
        yl = 0.575
        fw = np.array([[(1.02, -yl, Z_FLOOR - 0.14), (1.02, yl, Z_FLOOR - 0.14)], [(1.02, -yl, Z_FLOOR + 0.02), (1.02, yl, Z_FLOOR + 0.02)],
                       [(0.925, -yl, 0.795), (0.925, yl, 0.795)], [(0.92, -0.90, 0.80), (0.92, 0.90, 0.80)], [(0.80, -0.90, 1.26), (0.80, 0.90, 1.26)]], float)
        self.add(grid(fw, 'carpet', name='firewall', flip=True))
        self.add(grid(fw - [0.01, 0, 0], 'underbody', name='firewall_out'))
        # wheel houses inside the cabin (rear) and kick-panel bulges (front)
        # sill covers (step) at the door openings
        self.add(rbox((2.36, 0.07, 0.05), 'int_plastic', name='sill', r=0.012, n=2, origin=(2.64, 0.825, Z_FLOOR + 0.012)), True)

    # ------------------------------------------------------------------ door cards and details
    def door_cards(self):
        def card(x0, x1, name, front):
            out = []
            ym = lambda x, z: float(SIDE_R.to3d(np.array([[x, z]]))[0, 1]) - D_TRIM
            xm = (x0 + x1) / 2
            y0 = ym(xm, 0.95)
            # armrest with pull cup and window switches
            out.append(rbox((x1 - x0 - 0.16, 0.085, 0.075), 'leather', name=name + '_arm', r=0.028, n=3, origin=(xm + 0.02, y0 - 0.035, 0.905)))
            out.append(rbox((0.20, 0.060, 0.012), 'piano', name=name + '_switch', r=0.004, n=1, origin=(xm - 0.12 if front else xm - 0.05, y0 - 0.040, 0.946)))
            for i in range(4 if front else 1):
                out.append(rbox((0.022, 0.030, 0.008), 'satin', name=name + '_sw', r=0.002, n=1, origin=((xm - 0.19 if front else xm - 0.05) + i * 0.045, y0 - 0.040, 0.954)))
            # upper pad and decorative strip (wood with a bronze line)
            xs = np.linspace(x0 + 0.05, x1 - 0.05, 12)
            for z, hgt, mat in ((1.085, 0.075, 'wood'), (1.128, 0.008, 'bronze')):
                pts = np.stack([xs, np.full_like(xs, z)], -1)
                P, N = skin_curve(SIDE_R, pts, 0.2)
                out.append(sweep(P - N * (D_TRIM - 0.004), rounded_rect(hgt, 0.010, 0.003, 2), mat, name=name + '_deco', normals=-N))
            # inner door handle
            hx = xm - 0.22 if front else xm - 0.10
            out.append(rbox((0.13, 0.022, 0.035), 'satin', name=name + '_handle', r=0.008, n=2, origin=(hx, ym(hx, 1.03) - 0.010, 1.030)))
            # map pocket
            out.append(rbox((x1 - x0 - 0.24, 0.050, 0.14), 'int_plastic', name=name + '_pocket', r=0.02, n=2, origin=(xm, ym(xm, 0.62) - 0.018, 0.60)))
            # speaker grille
            sx = x0 + 0.20 if front else x1 - 0.22
            c = np.array([sx, ym(sx, 0.72) - 0.002, 0.74])
            out.append(xform(lathe([(0.0, 0.006), (0.060, 0.005), (0.068, 0.0)], 'black_matte', name=name + '_spk', n=16), R=frame_from((0, -1, 0)), t=c))
            return out
        self.add(card(1.52, 2.47, 'door_f', True), True)
        self.add(card(2.56, 3.44, 'door_r', False), True)

    # ------------------------------------------------------------------ dashboard
    def dashboard(self):
        ys = np.linspace(-0.80, 0.80, 33)
        sec = []
        for y in ys:
            ay = abs(y)
            xw = LY.cowl_x(y, 0.078) + 0.03                     # under the windscreen base
            zw = float(TOP.to3d(np.array([[xw + 0.02, y]]))[0, 2]) - 0.035
            edge = 1.395 + 0.045 * (ay / 0.8) ** 2               # rear (occupant side) edge of the top pad
            drv = np.exp(-((y - SW_C[1]) / 0.20) ** 2)           # binnacle hood in front of the driver
            ctr = np.exp(-(y / 0.19) ** 2)
            ztop = 1.150 + 0.030 * drv
            prof = [(xw - 0.05, zw - 0.02), (xw, zw), (xw + 0.10, zw - 0.012), (0.5 * (xw + edge), 0.5 * (zw + ztop) + 0.004), (edge - 0.07, ztop + 0.004),
                    (edge, ztop - 0.008), (edge + 0.012, ztop - 0.035), (edge - 0.010, ztop - 0.075), (edge - 0.040, ztop - 0.110 + 0.02 * drv),
                    (edge - 0.030, ztop - 0.200), (edge + 0.020, ztop - 0.290), (edge + 0.030 - 0.02 * ctr, 0.800), (edge - 0.03, 0.700), (edge - 0.15, 0.640), (1.05, 0.640)]
            pr = smooth_poly(prof, n=2)
            if ay > 0.56:
                pr[:, 1] = np.maximum(pr[:, 1], 0.805)
            sec.append(np.stack([pr[:, 0], np.full(len(pr), y), pr[:, 1]], -1))
        P = np.array(sec)
        # split into top pad (soft, dark), mid band (leather look), lower (plastic)
        n_pts = P.shape[1]
        i1 = 2 * 6 + 1; i2 = 2 * 10 + 1
        self.add(grid(P[:, :i1 + 1], 'int_soft', name='dash_top', flip=True))
        self.add(grid(P[:, i1:i2 + 1], 'leather', name='dash_mid', flip=True))
        self.add(grid(P[:, i2:], 'int_plastic', name='dash_low', flip=True))
        for i, fl in ((0, True), (len(ys) - 1, False)):
            ring = P[i]; V = np.concatenate([ring, [[1.05, ring[0, 1], 1.0]]]); m = len(ring)
            T = np.stack([np.arange(m - 1), np.arange(1, m), np.full(m - 1, m)], -1)
            self.add(mk(V, T, 'int_plastic', name='dash_end', flip=fl))
        # decorative strip across the dash (wood + bronze line), below the pad edge
        for z0, hgt, mat in ((1.085, 0.036, 'wood'), (1.108, 0.006, 'bronze')):
            ysd = np.linspace(-0.78, 0.78, 28)
            ysd = ysd[(np.abs(ysd) > 0.20) & (np.abs(ysd - SW_C[1]) > 0.24) | (ysd < -0.20)]
            for seg in (ysd[ysd < -0.19], ysd[ysd > 0.60]):
                if len(seg) < 2: continue
                path = np.stack([1.398 + 0.045 * (np.abs(seg) / 0.8) ** 2, seg, np.full_like(seg, z0)], -1)
                self.add(sweep(path, rounded_rect(0.008, hgt, 0.002, 2), mat, name='dash_deco', up=(0, 0, 1)))
        # air vents
        for y in (-0.70, -0.22, 0.70):
            c = np.array([1.402 + 0.045 * (abs(y) / 0.8) ** 2, y, 1.040])
            self.add(rbox((0.020, 0.150, 0.050), 'black_matte', name='vent', r=0.006, n=1, origin=c))
            for k in range(3):
                self.add(rbox((0.024, 0.140, 0.004), 'int_plastic', name='vent_fin', r=0.001, n=1, origin=c + [0.004, 0, -0.014 + 0.014 * k]))
            self.add(rbox((0.010, 0.164, 0.064), 'satin', name='vent_frame', r=0.006, n=1, origin=c + [-0.006, 0, 0]))
        # instrument binnacle: recessed 12.3 inch display in front of the driver
        cl = np.array([1.378, SW_C[1], 1.118])
        Rc = rot('y', -14.0)
        self.add(xform(rbox((0.030, 0.330, 0.130), 'black_matte', name='cluster_box', r=0.010, n=2), R=Rc, t=cl + [-0.012, 0, 0]))
        scr = self.screen_quad(0.300, 0.108, 'screen_cluster', 'cluster')
        self.add(xform(scr, R=Rc, t=cl + Rc @ np.array([0.0045, 0, 0])))
        # centre touchscreen (14 inch landscape), standing proud of the dash, with a climate strip below
        cs = np.array([1.432, 0.0, 1.122])
        Rs = rot('y', -9.0)
        self.add(xform(rbox((0.022, 0.340, 0.212), 'piano', name='screen_body', r=0.008, n=2), R=Rs, t=cs))
        scr = self.screen_quad(0.318, 0.190, 'screen_centre', 'centre')
        self.add(xform(scr, R=Rs, t=cs + Rs @ np.array([0.0118, 0, 0])))
        self.add(xform(rbox((0.020, 0.330, 0.050), 'piano', name='climate', r=0.006, n=1), R=rot('y', -16.0), t=(1.452, 0.0, 0.975)))
        for y in (-0.125, 0.125):
            self.add(xform(lathe([(0.0, 0.012), (0.014, 0.012), (0.016, 0.0)], 'satin', name='knob', n=14), R=frame_from(rot('y', -16.0) @ np.array([1.0, 0, 0])), t=(1.462, y, 0.975)))
        for k in range(6):
            self.add(xform(rbox((0.006, 0.026, 0.012), 'satin', name='btn', r=0.002, n=1), R=rot('y', -16.0), t=(1.462, -0.075 + 0.030 * k, 0.972)))
        # glovebox line, hazard button
        self.add(rbox((0.006, 0.44, 0.004), 'black_matte', name='glovebox_gap', r=0.001, n=1, origin=(1.418, -0.47, 0.985)))
        self.add(rbox((0.006, 0.44, 0.004), 'black_matte', name='glovebox_gap', r=0.001, n=1, origin=(1.455, -0.47, 0.800)))
        self.add(rbox((0.010, 0.10, 0.020), 'satin', name='glovebox_handle', r=0.003, n=1, origin=(1.420, -0.47, 0.955)))
        # steering column, stalks, start button
        ax = np.array([np.cos(np.radians(SW_TILT)), 0, np.sin(np.radians(SW_TILT))])
        Rcol = frame_from(ax, (0, 1, 0))
        self.add(xform(lathe([(0.045, -0.40), (0.048, -0.10), (0.060, -0.030), (0.040, -0.012)], 'int_plastic', name='column', n=14), R=Rcol, t=SW_C))
        for sg, ln in ((1, 0.15), (-1, 0.15)):
            st = np.array([SW_C - ax * 0.075, SW_C - ax * 0.070 + np.array([0, sg * 0.10, 0.012]), SW_C - ax * 0.060 + np.array([0.0, sg * (0.06 + ln), 0.020])])
            self.add(sweep(st, rounded_rect(0.016, 0.012, 0.004, 2), 'int_plastic', name='stalk', up=(0, 0, 1)))
        self.add(xform(lathe([(0.0, 0.006), (0.014, 0.006), (0.016, 0.0)], 'satin', name='start_btn', n=12), R=frame_from((1, 0, 0.2)), t=(1.425, 0.62, 1.00)))
        # pedals and foot rest
        self.add(xform(rbox((0.012, 0.055, 0.11), 'steel', name='pedal_acc', r=0.004, n=1), R=rot('y', -28.0), t=(1.16, 0.50, Z_FLOOR + 0.13)))
        self.add(xform(rbox((0.012, 0.10, 0.065), 'steel', name='pedal_brake', r=0.004, n=1), R=rot('y', -22.0), t=(1.19, 0.31, Z_FLOOR + 0.17)))
        self.add(xform(rbox((0.02, 0.09, 0.26), 'int_plastic', name='footrest', r=0.006, n=1), R=rot('y', -32.0), t=(1.12, 0.18, Z_FLOOR + 0.10)))

    def screen_quad(self, w, h, name, tex):
        """flat display face in local YZ facing +X (towards the occupants); uv spans the picture"""
        V = np.array([(0, w / 2, -h / 2), (0, -w / 2, -h / 2), (0, -w / 2, h / 2), (0, w / 2, h / 2)], float)
        # seen from +x looking towards -x, the viewer's right is +y... u runs from the viewer's left (-y... see uv)
        p = mk(V, [(0, 2, 1), (0, 3, 2)], 'screen_' + tex, 'Details', name)
        # viewer looks along -x with z up: the viewer's right hand is -y
        p.uv = np.stack([0.5 - p.V[:, 1] / w, p.V[:, 2] / h + 0.5], -1)
        return p

    # ------------------------------------------------------------------ console
    def console(self):
        # bridge-type centre console from the dash to between the front seats
        xs = np.array([1.43, 1.50, 1.62, 1.80, 2.00, 2.20, 2.48, 2.56])
        zt = np.array([0.88, 0.915, 0.905, 0.860, 0.840, 0.870, 0.870, 0.80])
        hw = np.array([0.150, 0.150, 0.145, 0.140, 0.140, 0.145, 0.145, 0.135])
        sec = []
        for x, z, w in zip(xs, zt, hw):
            pr = [(-w - 0.01, Z_FLOOR), (-w - 0.005, z - 0.20), (-w, z - 0.03), (-w + 0.025, z), (w - 0.025, z), (w, z - 0.03), (w + 0.005, z - 0.20), (w + 0.01, Z_FLOOR)]
            sec.append([(x, a, b) for a, b in pr])
        P = np.array(sec, float)
        self.add(grid(P, 'int_soft', name='console', crease=35))
        ring = P[-1]; V = np.concatenate([ring, ring.mean(0)[None]]); m = len(ring)
        self.add(mk(V, np.stack([np.arange(m - 1), np.arange(1, m), np.full(m - 1, m)], -1), 'int_soft', name='console_end'))
        # gloss top panel with shifter, cup holders, armrest lid
        self.add(xform(rbox((0.30, 0.20, 0.008), 'piano', name='console_top', r=0.003, n=1), R=rot('y', 12.0), t=(1.75, 0, 0.878)))
        self.add(xform(lathe([(0.0, 0.085), (0.016, 0.082), (0.022, 0.060), (0.014, 0.030), (0.018, 0.0)], 'leather', name='shifter', n=12), R=rot('y', 12.0), t=(1.70, 0.0, 0.885)))
        for y in (-0.045, 0.045):
            self.add(lathe([(0.036, 0.004), (0.034, -0.05), (0.0, -0.05)], 'black_matte', name='cupholder', n=14, flip=True).copy(), False)
            self.parts[-1] = xform(self.parts[-1], t=(1.93, y, 0.842))
            self.add(xform(lathe([(0.040, 0.0), (0.040, 0.004), (0.036, 0.004), (0.036, 0.0)], 'satin', name='cup_ring', n=14), t=(1.93, y, 0.842)))
        self.add(rbox((0.40, 0.25, 0.06), 'leather', name='armrest_lid', r=0.025, n=3, origin=(2.30, 0.0, 0.895)))
        # dash-to-console bridge
        self.add(xform(rbox((0.16, 0.29, 0.30), 'int_soft', name='console_bridge', r=0.03, n=2), R=rot('y', -20.0), t=(1.47, 0.0, 0.80)))

    # ------------------------------------------------------------------ seats
    def seats(self):
        for sg in (1, -1):
            self.add(seat(2.19, sg * Y_SEAT, name='seat_f', recl=20.0, z_c=0.735))
            self.add(seat(3.20, sg * 0.40, name='seat_2', w=0.56, recl=24.0, arm=True, z_c=0.730, back_h=0.66))
        # third row: three-seat bench (50:50 split look), between the wheel houses
        for sg in (1, -1):
            self.add(xform(rbox((0.47, 0.555, 0.14), 'leather2', name='seat_3', r=0.045, n=3), R=rot('y', 5.0), t=(4.08, sg * 0.283, 0.665)))
            self.add(rbox((0.40, 0.54, 0.14), 'int_plastic', name='seat_3_base', r=0.02, n=2, origin=(4.10, sg * 0.283, Z_FLOOR + 0.13)))
        Rb = rot('y', 20.0)
        piv = np.array([4.305, 0.0, 0.70])
        for y, w in ((0.380, 0.37), (0.0, 0.37), (-0.380, 0.37)):
            self.add(xform(rbox((0.11, w, 0.58), 'leather2' if y == 0 else 'leather', name='seat_3_back', r=0.045, n=3), R=Rb, t=piv + Rb @ np.array((0, y, 0.29))))
            self.add(xform(rbox((0.095, 0.24, 0.15), 'leather', name='seat_3_head', r=0.04, n=3), R=Rb, t=piv + Rb @ np.array((0.012, y, 0.69))))

    # ------------------------------------------------------------------ roof items
    def roof_items(self):
        zr = lambda x, y: float(TOP.to3d(np.array([[x, y]]))[0, 2]) - 0.050
        # long overhead console down the centre of the roof
        xs = np.linspace(2.05, 4.25, 12)
        path = np.array([(x, 0.0, zr(x, 0.0) - 0.022) for x in xs])
        self.add(sweep(path, rounded_rect(0.30, 0.050, 0.018, 3), 'headliner', name='overhead', up=(0, 0, 1)))
        for sg in (1, -1):
            pth = np.array([(x, sg * 0.165, zr(x, 0.0) - 0.030) for x in xs[1:-1]])
            self.add(sweep(pth, rounded_rect(0.018, 0.010, 0.003, 2), 'satin', name='overhead_light', up=(0, 0, 1)))
        # front overhead module + sun visors
        self.add(rbox((0.22, 0.26, 0.040), 'headliner', name='map_lamp', r=0.012, n=2, origin=(1.93, 0.0, zr(1.93, 0.0) - 0.012)))
        for sg in (1, -1):
            self.add(xform(rbox((0.17, 0.42, 0.018), 'headliner', name='visor', r=0.008, n=2), R=rot('y', 14.0), t=(1.90, sg * 0.40, zr(1.90, 0.4) - 0.012)))
            # grab handles above the doors
            for x in (2.15, 3.05):
                self.add(rbox((0.16, 0.022, 0.022), 'pillar_trim', name='grab', r=0.008, n=2, origin=(x, sg * 0.585, zr(x, 0.6) - 0.045)))
        # interior rear-view mirror on the windscreen: housing + reflecting face towards the driver
        c = np.array([1.715, 0.0, 1.685])
        d = unit(EYE + np.array([0.5, 0, 0]) - c)            # aimed between the eye and the rear screen
        Rm = frame_from(np.array([1.0, 0.16, -0.10]), (0, 1, 0))
        self.add(xform(rbox((0.24, 0.070, 0.030), 'int_plastic', name='rvm_body', r=0.012, n=2), R=Rm @ rot('z', 0), t=c - Rm[:, 2] * 0.016))
        g = rounded_rect(0.225, 0.058, 0.014, 4)
        V = np.concatenate([np.stack([g[:, 0], g[:, 1], np.zeros(len(g))], -1), [[0, 0, 0]]]); m = len(g)
        T = np.stack([np.arange(m), (np.arange(m) + 1) % m, np.full(m, m)], -1)
        self.add(xform(mk(V, T, 'mirror', 'Details', 'mirror_glass_inner'), R=Rm, t=c + Rm[:, 2] * 0.0005))
        self.add(sweep(np.array([c - Rm[:, 2] * 0.02, c + np.array([-0.06, 0, 0.055]), c + np.array([-0.10, 0, 0.085])]), rounded_rect(0.03, 0.02, 0.006, 2), 'int_plastic', name='rvm_stem', up=(0, 1, 0)))
        self.rvm = (c, Rm[:, 2])

    # ------------------------------------------------------------------ steering wheel (own node)
    def steering_wheel(self):
        """built in the wheel's local frame: +Z along the column towards the driver, origin at the hub"""
        P = []
        R = 0.185
        a = np.linspace(0, 2 * np.pi, 36, endpoint=False)
        path = np.stack([R * np.cos(a), R * np.sin(a), np.zeros_like(a)], -1)
        nr = np.tile([0, 0, 1.0], (len(a), 1))
        P.append(sweep(path, ellipse(0.0155, 0.0175, 10), 'leather', 'Steering', 'sw_rim', normals=nr, closed_path=True))
        # hub pad
        pad = [(0.0, 0.016), (0.045, 0.015), (0.064, 0.010), (0.070, 0.000), (0.070, -0.040)]
        P.append(xform(lathe(pad, 'int_soft', 'Steering', 'sw_pad', n=20), R=np.diag([1.0, 0.82, 1.0])))
        # three spokes: left, right, bottom (local +Y is up for a centred wheel)
        for ang, w in ((0.0, 0.050), (180.0, 0.050), (270.0, 0.040)):
            d = np.array([np.cos(np.radians(ang)), np.sin(np.radians(ang)), 0.0])
            pth = np.array([d * 0.055 + [0, 0, 0.004], d * 0.12 + [0, 0, 0.000], d * (R - 0.008) + [0, 0, -0.004]])
            P.append(sweep(pth, rounded_rect(w, 0.016, 0.005, 2), 'int_plastic', 'Steering', 'sw_spoke', up=(0, 0, 1)))
        for sg in (1, -1):
            P.append(rbox((0.045, 0.034, 0.006), 'piano', 'Steering', 'sw_buttons', r=0.002, n=1, origin=(sg * 0.105, 0.002, 0.010)))
        self.steering = P
        return P

    def build(self):
        self.shell(); self.door_cards(); self.dashboard(); self.console(); self.seats(); self.roof_items(); self.steering_wheel()
        return self.parts
