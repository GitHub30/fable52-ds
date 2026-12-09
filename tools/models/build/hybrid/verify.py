"""Check the exported GLB (parsed directly and re-imported into an empty scene) and render previews from the import.
Usage: python verify.py [render]"""
import sys, os, json, struct, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); ROOT = os.path.dirname(HERE)
GLB = os.path.join(ROOT, 'out', 'hybrid.glb')
d = open(GLB, 'rb').read()
jl = struct.unpack('<I', d[12:16])[0]; J = json.loads(d[20:20 + jl]); BIN = d[20 + jl + 8:]
print('size MB', round(len(d) / 1e6, 2), '| extensionsUsed', J.get('extensionsUsed'), '| animations', len(J.get('animations', [])), 'skins', len(J.get('skins', [])), 'cameras', len(J.get('cameras', [])))
nodes = J['nodes']; root = J['scenes'][0]['nodes']
print('scene roots', [nodes[i]['name'] for i in root])
CT = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}; NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
def acc(i):
    a = J['accessors'][i]; bv = J['bufferViews'][a['bufferView']]
    o = bv.get('byteOffset', 0) + a.get('byteOffset', 0); n = a['count'] * NC[a['type']]
    return np.frombuffer(BIN, CT[a['componentType']], n, o).reshape(a['count'], -1)
def quat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
tot = {}; lo = np.full(3, 9.0); hi = -lo; lens = {}
r = nodes[root[0]]
print('root', r['name'], 'TRS', r.get('translation'), r.get('rotation'), r.get('scale'))
for ci in r['children']:
    n = nodes[ci]; R = quat(n.get('rotation', [0, 0, 0, 1])); t = np.array(n.get('translation', [0, 0, 0]))
    m = J['meshes'][n['mesh']]; tris = 0; info = []
    for pr in m['primitives']:
        P = acc(pr['attributes']['POSITION']) @ R.T + t; I = acc(pr['indices']).ravel()
        tris += len(I) // 3; lo = np.minimum(lo, P.min(0)); hi = np.maximum(hi, P.max(0))
        mn = J['materials'][pr['material']]['name']; info.append((mn, len(I) // 3, sorted(pr['attributes'])))
        uv = acc(pr['attributes']['TEXCOORD_0']) if 'TEXCOORD_0' in pr['attributes'] else None
        if uv is not None and 'baseColorTexture' in J['materials'][pr['material']].get('pbrMetallicRoughness', {}):
            assert uv.min() >= -1e-4 and uv.max() <= 1 + 1e-4, ('UV out of range', n['name'], mn, uv.min(), uv.max())
        if mn.startswith('M_lens') or mn == 'M_mirror':
            T = P[I].reshape(-1, 3, 3); c = T.mean(1)
            for sgn, tag in ((1, 'L'), (-1, 'R')):
                s = c[:, 0] * sgn > 0
                if s.any(): lens[(mn, n['name'], tag)] = (c[s].min(0).round(3), c[s].max(0).round(3), int(s.sum()))
    tot[n['name']] = tris
    extra = ''
    if n['name'].startswith('Wheel') or n['name'] == 'Steering':
        extra = f" origin {np.round(t, 4)} localY->world {np.round(R[:, 1], 3)} localX->world {np.round(R[:, 0], 3)} mesh {n['mesh']}"
        if n['name'].startswith('Wheel'):
            Pl = acc(m['primitives'][0]['attributes']['POSITION']); extra += f" r={np.hypot(Pl[:, 0], Pl[:, 2]).max():.4f} y[{Pl[:, 1].min():.3f},{Pl[:, 1].max():.3f}]"
    print(f"{n['name']:10s} tris {tris:7d} {info}{extra}")
main = sum(tot[k] for k in ('Body', 'Details', 'Glass', 'Steering'))
print('Body+Details+Glass+Steering tris', main, '(<=150000)', main <= 150000, '| wheel mesh', tot['Wheel_FL'], '(<=12000)', tot['Wheel_FL'] <= 12000)
print('bbox min', lo.round(4), 'max', hi.round(4), '-> length(Z) %.4f width(X) %.4f height(Y) %.4f' % (hi[2] - lo[2], hi[0] - lo[0], hi[1] - lo[1]))
b = nodes[[c for c in r['children'] if nodes[c]['name'] == 'Body'][0]]; Pb = np.vstack([acc(p['attributes']['POSITION']) for p in J['meshes'][b['mesh']]['primitives']])
sk_=Pb[Pb[:,1]<0.9]; print('Body below 0.9 m (no mirrors): width %.4f' % (2*np.abs(sk_[:,0]).max()))
print('Body only: X [%.4f, %.4f] Z [%.4f, %.4f] Ymax %.4f' % (Pb[:, 0].min(), Pb[:, 0].max(), Pb[:, 2].min(), Pb[:, 2].max(), Pb[:, 1].max()))
for m in J['materials']:
    p = m.get('pbrMetallicRoughness', {})
    print('mat', m['name'], 'alpha', m.get('alphaMode', 'OPAQUE'), 'bcf', np.round(p.get('baseColorFactor', [1, 1, 1, 1]), 3).tolist(), 'M', p.get('metallicFactor', 1), 'R', p.get('roughnessFactor', 1),
          'tex', {k: J['images'][J['textures'][v['index']]['source']].get('name') for k, v in list(p.items()) + list(m.items()) if isinstance(v, dict) and 'index' in v}, 'ext', list(m.get('extensions', {})))
import io
from PIL import Image
for im in J.get('images', []):
    bv = J['bufferViews'][im['bufferView']]; pi = Image.open(io.BytesIO(BIN[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']]))
    print('image', im.get('name'), im.get('mimeType'), pi.size, round(bv['byteLength'] / 1e6, 2), 'MB')
for k, v in sorted(lens.items()): print('lens', k, 'min', v[0], 'max', v[1], 'tris', v[2])
if 'render' in sys.argv:
    import bpy, bl
    bl.reset(); bpy.ops.import_scene.gltf(filepath=GLB)
    obs = {o.name: o for o in bpy.data.objects}
    print('imported objects', sorted(obs))
    zmin = min((o.matrix_world @ v.co).z for o in obs.values() if o.type == 'MESH' for v in o.data.vertices)
    print('lowest point after import (Blender Z = glTF Y): %.5f' % zmin)
    sys.argv = [sys.argv[0], GLB, os.path.join(ROOT, 'renders'), ''] + [a for a in sys.argv[2:]]
    exec(open(os.path.join(HERE, 'render.py')).read().replace("bl.reset(); bpy.ops.import_scene.gltf(filepath=src)", "pass"))
