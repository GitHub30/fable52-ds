"""Checks on the exported GLB (pure parsing) and preview renders of the GLB re-imported into a clean scene.
Run:  venv/bin/python build/verify.py [check] [render [view ...]]"""
import sys, os, json, struct, math
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import numpy as np
GLB = os.path.join(ROOT, 'out', 'minivan.glb')
LEN = 4.995


def load():
    d = open(GLB, 'rb').read(); jl = struct.unpack('<I', d[12:16])[0]
    return json.loads(d[20:20 + jl]), d[28 + jl:]


def acc(g, b, i):
    a = g['accessors'][i]; bv = g['bufferViews'][a['bufferView']]
    n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
    dt = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a['componentType']]
    o = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    return np.frombuffer(b, dt, a['count'] * n, o).reshape(a['count'], n)


def qmat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def check():
    g, b = load(); N = g['nodes']
    root = g['scenes'][0]['nodes']; assert len(root) == 1
    R0 = qmat(N[root[0]].get('rotation', [0, 0, 0, 1])); t0 = np.array(N[root[0]].get('translation', [0, 0, 0]))
    print('root', N[root[0]]['name'], 'children', [N[c]['name'] for c in N[root[0]]['children']])
    tot = {}; lo = np.full(3, 1e9); hi = -lo; wl = {}
    used = set(g.get('extensionsUsed', []))
    print('extensionsUsed', used, 'skins', len(g.get('skins', [])), 'animations', len(g.get('animations', [])), 'cameras', len(g.get('cameras', [])))
    for c in N[root[0]]['children']:
        n = N[c]; R = R0 @ qmat(n.get('rotation', [0, 0, 0, 1])); t = R0 @ np.array(n.get('translation', [0, 0, 0])) + t0
        m = g['meshes'][n['mesh']]; tris = 0; l2 = np.full(3, 1e9); h2 = -l2; uvr = [9, -9]; mats = {}
        for p in m['primitives']:
            P = acc(g, b, p['attributes']['POSITION']).astype(float) @ R.T + t
            I = acc(g, b, p['indices']); tris += len(I) // 3
            assert p.get('mode', 4) == 4 and 'NORMAL' in p['attributes'] and 'TEXCOORD_0' in p['attributes']
            uv = acc(g, b, p['attributes']['TEXCOORD_0']); uvr = [min(uvr[0], uv.min()), max(uvr[1], uv.max())]
            nn = np.linalg.norm(acc(g, b, p['attributes']['NORMAL']), axis=1); assert abs(nn - 1).max() < 1e-2
            l2 = np.minimum(l2, P.min(0)); h2 = np.maximum(h2, P.max(0))
            mn = g['materials'][p['material']]['name']; mats[mn] = mats.get(mn, 0) + len(I) // 3
            if mn.startswith('M_lens') or mn == 'M_mirror':
                # connected pieces -> centres
                Pi = P[I.reshape(-1, 3)]
                key = {}
                par = list(range(len(P)))
                def f(i):
                    while par[i] != i: par[i] = par[par[i]]; i = par[i]
                    return i
                q = np.round(P / 2e-4).astype(np.int64); _, inv = np.unique(q, axis=0, return_inverse=True); inv = inv.ravel()
                par = list(range(inv.max() + 1))
                for tr in inv[I.reshape(-1, 3)]:
                    a_, b_, c_ = f(tr[0]), f(tr[1]), f(tr[2]); par[b_] = a_; par[c_] = a_
                comp = np.array([f(i) for i in inv])
                for cid in np.unique(comp[np.unique(I)]):
                    pts = P[comp == cid]
                    wl.setdefault(mn, []).append((np.round(pts.mean(0), 3).tolist(), np.round(pts.max(0) - pts.min(0), 3).tolist()))
        tot[n['name']] = tris
        if not n['name'].startswith('Wheel') : lo = np.minimum(lo, l2); hi = np.maximum(hi, h2)
        lo_all = l2; print(f"  {n['name']:9s} tris={tris:6d} mesh={m['name']:8s} uv=[{uvr[0]:.3f},{uvr[1]:.3f}] world min={np.round(l2,3)} max={np.round(h2,3)} mats={mats}")
        if n['name'].startswith('Wheel'):
            print('     centre', np.round(t, 4), 'local +Y ->', np.round(R[:, 1], 3), 'lowest y', round(l2[1], 4), 'radius', round((h2[1] - l2[1]) / 2, 4))
        if n['name'] == 'Steering':
            print('     hub', np.round(t, 4), 'local +Y ->', np.round(R[:, 1], 3), 'local +X ->', np.round(R[:, 0], 3))
    print('non-wheel bounds  min', np.round(lo, 4), 'max', np.round(hi, 4), ' size x/y/z', np.round(hi - lo, 4))
    car = sum(v for k, v in tot.items() if not k.startswith('Wheel'))
    print('triangles Body+Details+Glass+Steering =', car, '(limit 160000);  wheel mesh =', tot['Wheel_FL'], '(limit 12000)')
    print('wheel mesh shared:', len({N[c]['mesh'] for c in N[root[0]]['children'] if N[c]['name'].startswith('Wheel')}) == 1)
    for mn, v in sorted(wl.items()):
        print(mn, len(v), 'pieces')
        for c, s in sorted(v, key=lambda e: (-e[0][2], e[0][0])): print('    centre', c, 'size', s)
    for m in g['materials']:
        p = m.get('pbrMetallicRoughness', {})
        same = ('occlusionTexture' in m and p.get('metallicRoughnessTexture', {}).get('index') == m['occlusionTexture']['index'])
        print('  mat', m['name'], 'alpha', m.get('alphaMode', 'OPAQUE'), 'baseTex', 'baseColorTexture' in p, 'ORM shared', same, 'normal', 'normalTexture' in m)


VIEWS = {  # model frame (x from nose, +y right, z up): camera, target, lens
    'front34': ((-3.6, -3.4, 1.6), (2.2, 0, 0.85), 50), 'rear34': ((8.6, -3.6, 1.7), (2.8, 0, 0.85), 50), 'side': ((2.5, -14, 1.0), (2.5, 0, 0.95), 85),
    'top': ((2.5, 0.001, 14), (2.5, 0, 0), 85), 'wheel': ((0.35, -2.5, 0.62), (0.95, -0.9, 0.37), 70), 'lamps_front': ((-1.7, -1.5, 1.15), (0.25, -0.55, 0.80), 55),
    'lamps_rear': ((6.7, -1.5, 1.45), (4.9, -0.5, 1.12), 55), 'interior': ((2.20, 0.37, 1.44), (1.2, 0.12, 1.16), 15),
    'x_cabin': ((4.25, 0.0, 1.40), (1.5, 0.0, 1.0), 16), 'x_rear_seats': ((2.45, 0.0, 1.45), (4.3, 0.0, 0.9), 16), 'x_front': ((-8, 0, 1.0), (0, 0, 0.95), 85),
    'x_rear': ((13, 0, 1.0), (5, 0, 0.95), 85), 'x_under': ((-2.5, -3.0, 0.25), (2.5, 0, 0.5), 40), 'x_front34r': ((-3.6, 3.4, 1.6), (2.2, 0, 0.85), 50),
    'x_grille': ((-1.6, -0.5, 0.85), (0.1, -0.25, 0.75), 55), 'x_mirror': ((2.20, 0.37, 1.44), (1.66, 1.03, 1.32), 60), 'x_rvm': ((2.20, 0.37, 1.44), (1.715, 0.0, 1.685), 60)}


def render(views):
    import bpy, bl
    sc = bl.reset()
    bpy.ops.import_scene.gltf(filepath=GLB)
    cam = bl.studio(sc, samples=int(os.environ.get('SPP', '48')))
    T = lambda p: (-p[1], p[0] - LEN / 2, p[2])
    for v in views:
        loc, tgt, lens = VIEWS[v]
        d = 'renders' if not v.startswith('x_') else 'work'
        if v == 'top':
            cam.location = T(loc); cam.rotation_euler = (0, 0, math.radians(90)); cam.data.type = 'PERSP'; cam.data.lens = lens
            sc.render.filepath = os.path.join(ROOT, d, 'top.jpg'); bpy.ops.render.render(write_still=True)
        else:
            bl.render(sc, cam, T(loc), T(tgt), os.path.join(ROOT, d, v.replace('x_', 'g_') + '.jpg'), lens=lens)
        print('rendered', v, flush=True)


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a or 'check' in a: check()
    if 'render' in a:
        v = a[a.index('render') + 1:]
        render(v or [k for k in VIEWS if not k.startswith('x_')])
