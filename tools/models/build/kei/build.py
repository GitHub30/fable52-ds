"""Build the kei super-height wagon from nothing.  Usage: python build.py [stage]   (see README in REPORT.md)"""
import sys, os, time, pickle, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE); WORK = os.path.join(ROOT, 'work'); os.makedirs(WORK, exist_ok=True)
import bpy
import surf, core, body, panels, bl, mats, prim, wheel, lamps, details, interior, tex
from panels import Part, join, sheet, panel, polys_of
import shapely, shapely.geometry as sg, shapely.ops as so

T0 = time.time()
def log(*a): print(f'[{time.time() - T0:6.1f}s]', *a, flush=True)


PAINT_C = ['hood', 'f_grille', 'f_panel', 'f_bumper', 'tailgate', 'tg_spoiler', 'r_bumper']
PAINT_S = ['front_door', 'slide_door', 'fender']
PAINT_NAMES = PAINT_C + PAINT_S + ['roof', 'fuel_lid']


def exterior(sk, faces):
    """Body panels.  Returns list of Parts."""
    parts = []
    def add_panel(name, face, mirror=True, left=True, right=True, **kw):
        p, f = panel(sk, face, name, **kw)
        if p is None: print('empty panel', name); return
        for q in (p, f):
            if q is None: continue
            if mirror and left and right: parts.append(q.mirrored(uv_shift=(0, 1e3)))
            elif left: parts.append(q)
            elif right: parts.append(q.mirror_only(uv_shift=(0, 1e3)))
    FINE = ('hood', 'f_grille', 'f_panel')
    for n in PAINT_C + PAINT_S:
        if n in FINE: add_panel(n, faces[n], h=0.035, hb=0.008)
        else: add_panel(n, faces[n])
    add_panel('sill', faces['sill'], mat='black_plastic', group='Details')
    add_panel('roof', faces['roof'], left=True, right=False, mirror=False)
    add_panel('fuel_lid', faces['fuel_lid'], left=True, right=False, mirror=False)
    add_panel('roof', so.unary_union([faces['roof'], faces['fuel_lid']]).buffer(0), left=False, right=True, mirror=False)
    log('paint panels', sum(len(p.F) for p in parts))
    # ---- gap backing: dark strips under every cut line
    edges = so.unary_union([faces[n].boundary for n in PAINT_NAMES + ['sill']])
    strip = edges.buffer(0.014).intersection(panels.chart_box(sk))
    b = sheet(sk, strip, 'gap_backing', depth=panels.FL_DEPTH + 0.0008, h=0.06, hb=0.035, mat='gapdark', refine=0)
    parts.append(b.mirrored())
    log('backing', len(b.F) * 2)
    return parts


def glazing(sk, faces):
    parts = []
    FW = 0.018
    # side glass (flush) + black frames
    for n in ('fq_glass', 'fd_glass', 'rd_glass', 'rq_glass'):
        f = faces[n]
        vis = f.buffer(-FW, join_style=1)
        g = sheet(sk, vis.buffer(0.004), 'glass_' + n, depth=0.004, h=0.06, hb=0.03, mat='glass_window', group='Glass', refine=1)
        parts.append(g.mirrored())
        fr = sheet(sk, f.buffer(-0.0012).difference(vis), 'frame_' + n, depth=-0.0005, h=0.03, hb=0.025, mat='black_gloss', refine=0)
        parts.append(fr.mirrored())
    for n in ('apillar', 'sash', 'bpillar', 'cpillar'):
        fr = sheet(sk, faces[n].buffer(-0.0012), 'frame_' + n, depth=-0.0005, h=0.045, hb=0.025, mat='black_gloss', refine=1)
        parts.append(fr.mirrored())
    # windscreen and rear glass with frit
    for n, mat, fw in (('ws', 'glass_clear', 0.040), ('rglass', 'glass_window', 0.030)):
        f = faces[n]
        g = sheet(sk, f.buffer(-0.002), 'glass_' + n, depth=0.0015, h=0.06, hb=0.03, mat=mat, group='Glass', refine=2)
        parts.append(g.mirrored(weld=True))
        inner = f.buffer(-fw, join_style=1)
        frit = sheet(sk, f.buffer(-0.001).difference(inner), 'frit_' + n, depth=0.0045, h=0.03, hb=0.03, mat='frit', refine=0)
        parts.append(frit.mirrored())
    log('glazing')
    return parts


def trims(sk, faces):
    parts = []
    for n, mat, d in (('cowl', 'black_plastic', 0.006), ('tg_black', 'black_gloss', 0.0), ('f_lower', 'black_plastic', 0.0)):
        s = sheet(sk, faces[n].buffer(-0.0012), 'trim_' + n, depth=d, h=0.04, hb=0.025, mat=mat, refine=1)
        parts.append(s.mirrored())
    # sliding-door rail garnish: shallow black recess
    parts += [p.mirrored() for p in details.recess(sk, faces['rail'].buffer(-0.001), 'rail', 0.008, 'black_plastic', 'black_plastic', hb=0.01)]
    log('trims')
    return parts


WHEELS = {'Wheel_FL': (surf.X_FA, 0.650), 'Wheel_FR': (surf.X_FA, -0.650), 'Wheel_RL': (surf.X_RA, 0.650), 'Wheel_RR': (surf.X_RA, -0.650)}
STEER = dict(hub=(0.0, 0.0, 0.0), axis=(0.0, 0.0, 1.0))      # filled by interior.py


def cyc(P):
    """local (a, b, c) -> car-like triple (c, a, b) so that bl.to_bl gives Blender local (a, -c, b)."""
    P = np.asarray(P, float)
    return np.stack([P[:, 2], P[:, 0], P[:, 1]], -1)


def wheel_matrix(name):
    from mathutils import Matrix
    x, y = WHEELS[name]
    left = y > 0
    cols = ((0, 1, 0), (0, 0, 1), (1, 0, 0)) if left else ((0, 1, 0), (0, 0, -1), (-1, 0, 0))
    M = Matrix.Identity(4)
    for c in range(3):
        for r in range(3): M[r][c] = cols[c][r]
    loc = bl.to_bl(np.array([x, y, surf.R_WHEEL]))
    M[0][3], M[1][3], M[2][3] = loc
    return M


def steer_matrix():
    """Blender object matrix: local Z = column axis towards the driver, local X = car left, local -Y = up in the wheel plane."""
    from mathutils import Matrix
    ax = bl.to_bl(np.array(STEER['axis'], float)); ax = ax / np.linalg.norm(ax)
    bx = np.array([1.0, 0, 0])
    by = np.cross(ax, bx)
    M = Matrix.Identity(4)
    for c, v in enumerate((bx, by, ax)):
        for r in range(3): M[r][c] = v[r]
    loc = bl.to_bl(np.array(STEER['hub'], float))
    M[0][3], M[1][3], M[2][3] = loc
    return M


def add_group_objects(sc, parts, by_mat=True):
    """Preview scene: one object per group/material (wheel: one shared mesh, four objects)."""
    groups = {}
    for p in parts: groups.setdefault(p.group, []).append(p)
    obs = {}
    for g, ps in groups.items():
        coll = bpy.data.collections.new(g); sc.collection.children.link(coll)
        bymat = {}
        for p in ps: bymat.setdefault(p.mat, []).append(p)
        for mname, pl in bymat.items():
            j = join(pl, f'{g}_{mname}')
            if g in ('Wheel', 'Steering'):
                sv = bl.to_bl; P = cyc(j.P); N = cyc(j.N)
            else: P, N = j.P, j.N
            ob = bl.make_mesh(f'{g}_{mname}', P, j.F, N, mats.get(mname), coll=coll)
            uvl = ob.data.uv_layers.new(name='src')
            uvl.data.foreach_set('uv', j.uv[j.F.ravel()].astype(np.float32).ravel())
            if g == 'Wheel':
                ob.matrix_world = wheel_matrix('Wheel_FL'); ob.name = f'Wheel_FL_{mname}'
                for wn in ('Wheel_FR', 'Wheel_RL', 'Wheel_RR'):
                    o2 = bpy.data.objects.new(f'{wn}_{mname}', ob.data); coll.objects.link(o2); o2.matrix_world = wheel_matrix(wn)
            elif g == 'Steering':
                ob.matrix_world = steer_matrix()
            obs[(g, mname)] = ob
    return obs


def assemble(parts, sk):
    sc = bl.reset()
    add_group_objects(sc, parts)
    return sc


def stats(parts):
    t = {}
    for p in parts: t[p.group] = t.get(p.group, 0) + len(p.F)
    return t


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else 'all'
    tex.make_all(os.path.join(WORK, 'tex'))
    sk = core.Skin(); log('skin')
    C, faces, rest = body.build_faces(sk); log('faces', len(faces))
    details.cut_holes(sk, faces)
    parts = []
    parts += exterior(sk, faces)
    parts += glazing(sk, faces)
    parts += trims(sk, faces)
    lp = lamps.front_lamp(sk, faces) + lamps.rear_lamps(sk, faces)
    parts += [p.mirrored(weld=bool(p.seam.any())) for p in lp]
    log('lamps', sum(len(p.F) for p in lp) * 2)
    parts += wheel.build()
    dl, dw = details.build(sk, faces)
    parts += [p.mirrored(weld=bool(p.seam.any())) for p in dl] + dw
    log('details')
    il, iw, st, sd = interior.build(sk, faces)
    ip = [p.mirrored(weld=bool(p.seam.any())) for p in il] + iw
    for p in ip: p.atlas = 2
    parts += ip + st
    STEER.update(sd)
    log('interior')
    log('tris', stats(parts))
    pickle.dump(parts, open(os.path.join(WORK, 'parts_ext.pkl'), 'wb'))
    if stage in ('all', 'geo'):
        sc = assemble(parts, sk)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'kei_src.blend'))
        log('saved')
    if stage in ('all', 'fin'):
        import finish
        os.makedirs(os.path.join(ROOT, 'out'), exist_ok=True)
        finish.run(parts, sk, faces, PAINT_NAMES, wheel_matrix, steer_matrix(), list(WHEELS), os.path.join(ROOT, 'out', 'kei.glb'), os.path.join(WORK, 'tex'))
        log('finished')


if __name__ == '__main__':
    main()
