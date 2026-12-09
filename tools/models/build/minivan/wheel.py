"""Shared wheel mesh: 225/60R18 tyre, two-tone multi-spoke alloy rim, lug nuts, brake disc.
Built in Blender-local coordinates with the axle along local Z and the outer face at +Z
(the glTF exporter turns Blender Z into glTF Y, which is what the importer expects)."""
import numpy as np
from skin import Part, merge_parts
from prims import mk, xform, rot, grid, lathe, sweep, rbox, disc, rounded_rect, unit, frame_from
import surf

R_T = surf.WHEEL_R          # 0.364
W_T = surf.TYRE_W           # 0.225
R_RIM = 0.2286              # 18 inch bead seat


def tyre():
    hw = W_T / 2
    side = [(R_RIM + 0.004, -hw + 0.022), (R_RIM + 0.010, -hw + 0.008), (R_RIM + 0.030, -hw + 0.001), (R_RIM + 0.070, -hw - 0.004), (R_T - 0.040, -hw - 0.001),
            (R_T - 0.018, -hw + 0.006), (R_T - 0.006, -hw + 0.018), (R_T - 0.0012, -hw + 0.034)]
    tread = []
    for zc in (-0.060, -0.021, 0.021, 0.060):          # four circumferential grooves
        tread += [(R_T, zc - 0.0050), (R_T - 0.0065, zc - 0.0035), (R_T - 0.0065, zc + 0.0035), (R_T, zc + 0.0050)]
    prof = side + tread + [(r, -z) for r, z in side[::-1]]
    return lathe(prof, 'tyre', 'Wheel', 'tyre', n=72, crease=50)


def rim():
    parts = []
    # barrel with outer lip (the inner side is closed by a simple dark disc to stay light)
    barrel = [(R_RIM + 0.012, 0.106), (R_RIM + 0.013, 0.100), (R_RIM + 0.004, 0.094), (R_RIM - 0.004, 0.090), (R_RIM - 0.016, 0.070), (R_RIM - 0.030, 0.030),
              (R_RIM - 0.034, -0.060), (R_RIM - 0.012, -0.092), (R_RIM + 0.010, -0.100)]
    parts.append(lathe(barrel, 'rim_dark', 'Wheel', 'barrel', n=48, crease=50, flip=True))
    # outer lip ring (machined)
    lip = [(R_RIM - 0.004, 0.0895), (R_RIM + 0.004, 0.0945), (R_RIM + 0.013, 0.1005), (R_RIM + 0.012, 0.1065), (R_RIM + 0.004, 0.1085), (R_RIM - 0.010, 0.102), (R_RIM - 0.016, 0.092)]
    parts.append(lathe(lip, 'rim_face', 'Wheel', 'lip', n=48, crease=50))
    # hub
    hub = [(0.0, 0.066), (0.030, 0.066), (0.034, 0.062), (0.036, 0.052), (0.066, 0.050), (0.074, 0.044), (0.078, 0.020), (0.078, -0.03)]
    parts.append(lathe(hub, 'rim_dark', 'Wheel', 'hub', n=30, crease=40))
    cap = [(0.0, 0.0700), (0.024, 0.0695), (0.029, 0.0670), (0.031, 0.0630)]
    parts.append(lathe(cap, 'rim_dark', 'Wheel', 'cap', n=20, crease=50))
    # lug nuts
    for k in range(5):
        a = np.radians(90 + 72 * k)
        c = (0.0572 * np.cos(a), 0.0572 * np.sin(a), 0.050)
        nut = lathe([(0.0, 0.020), (0.0075, 0.020), (0.0105, 0.016), (0.0105, 0.0)], 'rim_face', 'Wheel', 'nut', n=6, crease=30)
        parts.append(xform(nut, R=rot('z', 30 + 72 * k), t=c))
    # spokes: five V pairs (machined faces) and five slim dark spokes between them
    def spoke(a0, a1, w0, w1, mat_face, z_hub=0.047, z_rim=0.086, thick=0.030):
        """straight-ish spoke from hub angle a0 to rim angle a1 (degrees)"""
        n = 7
        t = np.linspace(0, 1, n)
        r = 0.070 + (R_RIM - 0.010 - 0.070) * t
        ang = np.radians(a0 + (a1 - a0) * t ** 1.2)
        z = z_hub + (z_rim - z_hub) * (t ** 1.6) - 0.010 * np.sin(np.pi * t)
        path = np.stack([r * np.cos(ang), r * np.sin(ang), z], -1)
        w = w0 + (w1 - w0) * t
        nrm = np.tile([0, 0, 1.0], (n, 1))
        out = []
        prof = np.array([(-0.5, 0.0), (0.5, 0.0), (0.36, -1.0), (-0.36, -1.0)])
        P = []
        tan = unit(np.gradient(path, axis=0)); binr = np.cross(tan, nrm)
        for i in range(n):
            P.append(path[i] + binr[i] * prof[:, 0:1] * w[i] + nrm[i] * prof[:, 1:2] * thick * (1.0 - 0.25 * t[i]))
        P = np.array(P)
        # sides + back (dark), front face (machined) as separate strips
        side = np.stack([P[:, 1], P[:, 2], P[:, 3], P[:, 0]], 1)
        out.append(grid(side, 'rim_dark', 'Wheel', 'spoke', crease=30, flip=True))
        face = np.stack([P[:, 0], P[:, 1]], 1)
        out.append(grid(face, mat_face, 'Wheel', 'spoke_face', crease=30, flip=True))
        return out
    for k in range(5):
        base = 90 + 72 * k
        parts += spoke(base - 9, base - 17, 0.026, 0.036, 'rim_face')
        parts += spoke(base + 9, base + 17, 0.026, 0.036, 'rim_face')
        parts += spoke(base + 36, base + 36, 0.012, 0.016, 'rim_dark', z_hub=0.040, z_rim=0.078, thick=0.024)
    return parts


def brake():
    parts = []
    discp = [(0.070, 0.004), (0.070, 0.030), (0.078, 0.036), (0.090, 0.036), (0.096, 0.030), (0.096, 0.012), (0.158, 0.012), (0.158, -0.016), (0.096, -0.016), (0.070, -0.016)]
    parts.append(lathe(discp, 'disc', 'Wheel', 'disc', n=36, crease=40))
    # dark inner closing disc so that nothing is visible through the wheel from outside
    parts.append(disc(R_RIM - 0.030, 'rim_dark', 'Wheel', 'inner', n=24, origin=(0, 0, -0.058)))
    parts.append(disc(R_RIM - 0.030, 'rim_dark', 'Wheel', 'inner_b', n=24, origin=(0, 0, -0.060), R=rot('x', 180)))
    return parts


def build():
    parts = [tyre()] + rim() + brake()
    for p in parts:
        p.node = 'Wheel'
    return parts
