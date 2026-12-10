"""Roof pod (battery / air-conditioning housings) running almost the full length: silver flanks, dark top,
rounded edges and sloped ends; AC grilles and service lids on top."""
import math, numpy as np
from lib import *
from shell import *

S_POD0, S_POD1 = 0.62, 6.62
POD_W0 = 0.98            # half width at the base
POD_W1 = 0.86            # half width of the flat top
R_TOP = 0.09


def pod_section(s):
    """Half-width / height scale of the pod at station s (ends slope down)."""
    e0 = np.clip((s - S_POD0) / 0.55, 0, 1); e1 = np.clip((S_POD1 - s) / 0.35, 0, 1)
    k = np.minimum(np.sin(e0 * PI / 2) ** 0.8, np.sin(e1 * PI / 2) ** 0.8)
    return k


def pod():
    """Lofted pod surface: rows over stations, columns over a rounded section profile from base(left) over top to base(right)."""
    ss = np.concatenate([np.linspace(S_POD0, S_POD0 + 0.6, 10), np.linspace(S_POD0 + 0.65, S_POD1 - 0.40, 20), np.linspace(S_POD1 - 0.35, S_POD1, 8)])
    # section: (x, z) from +x base over the top to -x base
    sec = []
    n_arc = 6
    sec.append((POD_W0, 0.0))
    sec.append((POD_W0 - 0.035, 0.06))
    for i in range(n_arc + 1):
        a = i / n_arc * PI / 2
        sec.append((POD_W1 + R_TOP * math.cos(a) - 0.0, (Z_POD - ZT - R_TOP) + R_TOP * math.sin(a)))
    sec_full = sec + [(-x, z) for x, z in sec[::-1][1:]]
    V = []; M = []
    nk = len(sec_full)
    for s in ss:
        k = pod_section(s)
        for x, z in sec_full:
            xx = x * (0.82 + 0.18 * k)
            zz = ZT - 0.01 + max(z * k, 0.0)
            V.append((xx, Y(s), zz))
    F = []; mats = []
    for i in range(len(ss) - 1):
        for j in range(nk - 1):
            a = i * nk + j; b = (i + 1) * nk + j
            F.append((a, b, b + 1, a + 1))
            zmid = sec_full[j][1] + sec_full[j + 1][1]
            mats.append('pod_dark' if zmid > 2 * (Z_POD - ZT - R_TOP) - 0.02 else 'pod_grey')
    return Geo(np.array(V), F, mats)


def top_bits():
    out = []
    zt = Z_POD - 0.004
    # two AC condenser grilles and a battery-cover lid seam pattern
    for s0, s1 in ((1.30, 2.30), (4.20, 5.20)):
        out.append(rbox(-0.55, 0.55, Y(s0), Y(s1), zt - 0.004, zt + 0.012, 0.03, 'black_plastic', 2))
        for k in range(14):
            y = Y(s0) + 0.06 + k * ((s1 - s0 - 0.12) / 13)
            out.append(box(-0.50, 0.50, y - 0.008, y + 0.008, zt + 0.012, zt + 0.016, 'dark_grey'))
    for s in (3.25,):
        out.append(rbox(-0.45, 0.45, Y(s - 0.40), Y(s + 0.40), zt - 0.003, zt + 0.006, 0.05, 'pod_grey', 2))
    # GPS / radio antenna
    out.append(lathe([(0.0, 0.0), (0.035, 0.0), (0.030, 0.025), (0.010, 0.045), (0.0, 0.047)], 12, 'z', origin=(0.30, Y(0.95), ZT + 0.01), m='black_satin'))
    return out


def build():
    emit(pod(), 'roof_pod', 'Details', td=0.45, sharp=50, recalc=True)
    emit(join(top_bits()), 'roof_bits', 'Details', td=0.9, sharp=40, recalc=True)
