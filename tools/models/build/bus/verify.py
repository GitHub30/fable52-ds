"""Checks on the exported GLB itself (pure parsing) and preview renders of the GLB re-imported into an empty scene.

  venv/bin/python build/verify.py [--norender] [--views a,b,c] [--out renders] [--samples 40] [--glb path]
"""
import json, struct, sys, os, io, math
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GLB = os.path.join(ROOT, 'out', 'bus.glb')
WHEELS = ['Wheel_FL', 'Wheel_FR', 'Wheel_RL_inner', 'Wheel_RL_outer', 'Wheel_RR_inner', 'Wheel_RR_outer']
BUDGET = 170000
LEN, HGT, WID = 10.50, 3.05, 2.49
RAD, TW = 0.48, 0.27
EXPECT_CHILDREN = ['Body', 'Details', 'Glass', 'Steering'] + WHEELS
GLASS_OK = {'M_glass_window', 'M_glass_clear', 'M_lens_red', 'M_lens_amber', 'M_lens_clear'}
FINAL_VIEWS = ['front34', 'rear34', 'side', 'top', 'wheel', 'lamps_front', 'lamps_rear', 'interior']
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def opt(name, default=None):
    if name in sys.argv:
        i = sys.argv.index(name)
        return sys.argv[i + 1] if i + 1 < len(sys.argv) and not sys.argv[i + 1].startswith('--') else True
    return default


class G:
    def __init__(self, path):
        d = open(path, 'rb').read()
        self.size = len(d)
        magic, ver, total = struct.unpack('<4sII', d[:12])
        assert magic == b'glTF' and ver == 2, 'not a glTF 2.0 binary'
        jl = struct.unpack('<I', d[12:16])[0]
        self.j = json.loads(d[20:20 + jl])
        self.bin = d[28 + jl:]

    def acc(self, i):
        a = self.j['accessors'][i]
        bv = self.j['bufferViews'][a['bufferView']]
        dt = np.dtype(CT[a['componentType']]); n = NC[a['type']]
        off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        stride = bv.get('byteStride', 0)
        if stride and stride != dt.itemsize * n:
            raw = np.frombuffer(self.bin, dtype=np.uint8, count=stride * a['count'], offset=off).reshape(a['count'], stride)
            arr = raw[:, :dt.itemsize * n].copy().view(dt).reshape(a['count'], n)
        else:
            arr = np.frombuffer(self.bin, dtype=dt, count=a['count'] * n, offset=off).reshape(a['count'], n)
        return arr

    def image(self, i):
        from PIL import Image
        im = self.j['images'][i]
        bv = self.j['bufferViews'][im['bufferView']]
        b = self.bin[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']]
        return Image.open(io.BytesIO(b)), len(b)


def node_matrix(n):
    if 'matrix' in n:
        return np.array(n['matrix'], dtype=float).reshape(4, 4).T
    M = np.eye(4)
    if 'rotation' in n:
        x, y, z, w = n['rotation']
        M[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    if 'scale' in n:
        M[:3, :3] = M[:3, :3] * np.array(n['scale'])[None, :]
    if 'translation' in n:
        M[:3, 3] = n['translation']
    return M


def islands(pos, idx):
    """Connected components of a triangle list after welding by position. Returns list of vertex-index arrays."""
    key = np.round(pos * 2000).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    t = inv[idx.reshape(-1, 3)]
    parent = np.arange(inv.max() + 1)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a, b, c in t:
        ra, rb, rc = find(a), find(b), find(c)
        m = min(ra, rb, rc)
        parent[ra] = m; parent[rb] = m; parent[rc] = m
    roots = np.array([find(i) for i in range(len(parent))])
    out = []
    for r in np.unique(roots[t[:, 0]]):
        sel = roots[t[:, 0]] == r
        out.append(np.unique(idx.reshape(-1, 3)[sel]))
    return out


def check(path, out):
    fails = []

    def P(*a):
        s = ' '.join(str(x) for x in a)
        print(s, flush=True); out.append(s)

    def ok(cond, msg):
        P(('  PASS ' if cond else '  FAIL ') + msg)
        if not cond:
            fails.append(msg)
    g = G(path); j = g.j
    P(f'== {path}  {g.size / 1e6:.2f} MB  generator: {j["asset"].get("generator")}  version {j["asset"]["version"]}')
    ok(j['asset']['version'] == '2.0', 'glTF 2.0 binary container')
    for k in ('skins', 'animations', 'cameras'):
        ok(k not in j or not j[k], f'no {k}')
    ok(not j.get('extensionsUsed'), f'no extensions used ({j.get("extensionsUsed")})')
    sc = j['scenes'][j.get('scene', 0)]
    ok(len(sc['nodes']) == 1, f'one root node ({[j["nodes"][i].get("name") for i in sc["nodes"]]})')
    root = j['nodes'][sc['nodes'][0]]
    Mroot = node_matrix(root)
    ok(np.allclose(Mroot, np.eye(4)), 'root transform is identity (metres, +Y up)')
    kids = [j['nodes'][i] for i in root.get('children', [])]
    names = [k.get('name') for k in kids]
    ok(sorted(names) == sorted(EXPECT_CHILDREN), f'root children are exactly Body, Details, Glass, Steering + 6 wheel nodes ({len(names)} children)')
    ok(all('children' not in k or not k['children'] for k in kids), 'no node has children below the first level (nothing parented to wheels)')
    mats = j['materials']
    world = {}
    tris = {}
    total_lo = np.full(3, 1e9); total_hi = np.full(3, -1e9)
    uvmin = 1e9; uvmax = -1e9
    info = {}
    for k in kids:
        nm = k['name']
        M = Mroot @ node_matrix(k)
        mesh = j['meshes'][k['mesh']]
        nt = 0; allp = []
        prim_info = []
        for p in mesh['primitives']:
            at = p['attributes']
            okattr = all(a in at for a in ('POSITION', 'NORMAL', 'TEXCOORD_0')) and 'indices' in p and p.get('mode', 4) == 4
            if not okattr:
                fails.append(f'{nm}: primitive lacks POSITION/NORMAL/TEXCOORD_0/indices'); P('  FAIL', fails[-1])
            pos = g.acc(at['POSITION']).astype(np.float64)
            nor = g.acc(at['NORMAL']).astype(np.float64)
            uv = g.acc(at['TEXCOORD_0']).astype(np.float64)
            idx = g.acc(p['indices']).astype(np.int64).ravel()
            if not (np.isfinite(pos).all() and np.isfinite(nor).all() and np.isfinite(uv).all()):
                fails.append(f'{nm}: non-finite vertex data'); P('  FAIL', fails[-1])
            nl = np.linalg.norm(nor, axis=1)
            if (np.abs(nl - 1) > 0.02).any():
                fails.append(f'{nm}: {(np.abs(nl - 1) > 0.02).sum()} non-unit normals'); P('  FAIL', fails[-1])
            uvmin = min(uvmin, uv.min()); uvmax = max(uvmax, uv.max())
            wp = pos @ M[:3, :3].T + M[:3, 3]
            wn = nor @ M[:3, :3].T
            nt += len(idx) // 3
            allp.append(wp)
            prim_info.append(dict(mat=mats[p['material']]['name'], pos=pos, wpos=wp, wnor=wn, idx=idx, uv=uv, attrs=sorted(at.keys())))
        wp = np.vstack(allp)
        world[nm] = wp; tris[nm] = nt
        info[nm] = dict(M=M, prims=prim_info, mesh=mesh.get('name'), meshidx=k['mesh'])
        total_lo = np.minimum(total_lo, wp.min(axis=0)); total_hi = np.maximum(total_hi, wp.max(axis=0))
    P('-- nodes')
    for nm in EXPECT_CHILDREN:
        if nm not in info:
            continue
        i = info[nm]
        P(f'  {nm:16s} mesh={i["mesh"]:12s} tris={tris[nm]:6d} mats={[p["mat"] for p in i["prims"]]} attrs={i["prims"][0]["attrs"]}'
          f' world min={np.round(world[nm].min(axis=0), 3).tolist()} max={np.round(world[nm].max(axis=0), 3).tolist()}')
    main_t = sum(tris.get(n, 0) for n in ('Body', 'Details', 'Glass', 'Steering'))
    ok(main_t <= BUDGET, f'Body+Details+Glass+Steering = {main_t} triangles (budget {BUDGET})')
    wmesh = {info[n]['mesh']: tris[n] for n in WHEELS if n in info}
    ok(len({info[n]['meshidx'] for n in WHEELS if n in info}) <= 2 and all(v <= 12000 for v in wmesh.values()), f'wheel meshes {wmesh} (max 2 meshes, 12000 tris each)')
    ok(-1e-4 <= uvmin and uvmax <= 1 + 1e-4, f'all TEXCOORD_0 in [0,1] (min {uvmin:.4f}, max {uvmax:.4f})')
    # materials per node
    def mset(n):
        return {p['mat'] for p in info[n]['prims']} if n in info else set()
    ok(mset('Body') == {'M_Paint'}, f'Body uses only M_Paint ({sorted(mset("Body"))})')
    ok(mset('Details') <= {'M_Details', 'M_Details2', 'M_mirror'} and 'M_Details' in mset('Details'), f'Details materials {sorted(mset("Details"))}')
    ok(mset('Glass') <= GLASS_OK, f'Glass materials {sorted(mset("Glass"))}')
    ok(mset('Steering') == {'M_Details'}, f'Steering uses M_Details ({sorted(mset("Steering"))})')
    ok(all(mset(n) == {'M_Wheels'} for n in WHEELS), 'all wheel nodes use M_Wheels')
    P('-- materials')
    for m in mats:
        pbr = m.get('pbrMetallicRoughness', {})
        s = f'  {m["name"]:16s} alpha={m.get("alphaMode", "OPAQUE"):6s} double={m.get("doubleSided", False)} base={[round(x, 3) for x in pbr.get("baseColorFactor", [1, 1, 1, 1])]} metal={pbr.get("metallicFactor", 1.0)} rough={pbr.get("roughnessFactor", 1.0)}'
        tx = []
        for key, src in (('baseColorTexture', pbr), ('metallicRoughnessTexture', pbr), ('normalTexture', m), ('occlusionTexture', m), ('emissiveTexture', m)):
            if key in src:
                im = j['textures'][src[key]['index']]['source']
                tx.append(f'{key}->{j["images"][im].get("name")}')
        P(s + ' ' + ' '.join(tx))
        if m['name'] in GLASS_OK:
            ok(m.get('alphaMode') == 'BLEND', f'{m["name"]} alphaMode BLEND')
        if m['name'] in ('M_Paint', 'M_Details', 'M_Details2', 'M_Wheels'):
            has = all(k in pbr for k in ('baseColorTexture', 'metallicRoughnessTexture')) and 'normalTexture' in m and 'occlusionTexture' in m
            ok(has, f'{m["name"]} has BaseColor, ORM and Normal textures')
            if has:
                ok(m['occlusionTexture']['index'] == pbr['metallicRoughnessTexture']['index'], f'{m["name"]} occlusion and metallicRoughness share one ORM texture')
        if m['name'] == 'M_mirror':
            b = pbr.get('baseColorFactor', [1, 1, 1, 1])
            ok(abs(b[0] - 0.9) < 0.01 and pbr.get('metallicFactor', 1.0) == 1.0 and abs(pbr.get('roughnessFactor', 1.0) - 0.05) < 0.005 and 'baseColorTexture' not in pbr, 'M_mirror: base 0.9, metallic 1, roughness 0.05, no textures')
    P('-- images')
    for i, im in enumerate(j.get('images', [])):
        pil, nb = g.image(i)
        a = np.asarray(pil.convert('RGB'), dtype=np.float32) / 255.0
        P(f'  {im.get("name"):20s} {im.get("mimeType")} {pil.size} {nb / 1e3:.0f} KB  mean RGB {np.round(a.reshape(-1, 3).mean(axis=0), 3).tolist()}')
        ok(max(pil.size) <= 2048, f'{im.get("name")} <= 2048 px')
        if im.get('name') == 'Body_BaseColor':
            lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
            # look only at texels used by Body
            uv = info['Body']['prims'][0]['uv']
            px = np.clip((uv[:, 0] * (pil.size[0] - 1)).astype(int), 0, pil.size[0] - 1)
            py = np.clip((uv[:, 1] * (pil.size[1] - 1)).astype(int), 0, pil.size[1] - 1)   # glTF uv origin is top-left
            smp = lin[py, px]
            P(f'     M_Paint base colour sampled at Body vertices (linear): mean {smp.mean():.3f}, 5th pct {np.percentile(smp, 5):.3f}, min {smp.min():.3f}, max channel spread {np.abs(smp - smp.mean(axis=1, keepdims=True)).max():.3f}')
            ok(smp.mean() >= 0.85 or np.percentile(smp, 50) >= 0.85, f'M_Paint base colour is neutral white >= 0.85 (median {np.percentile(smp, 50):.3f})')
        if im.get('name') == 'Body_ORM':
            uv = info['Body']['prims'][0]['uv']
            px = np.clip((uv[:, 0] * (pil.size[0] - 1)).astype(int), 0, pil.size[0] - 1)
            py = np.clip((uv[:, 1] * (pil.size[1] - 1)).astype(int), 0, pil.size[1] - 1)
            smp = a[py, px]
            P(f'     M_Paint ORM at Body vertices: AO mean {smp[:, 0].mean():.3f}, roughness mean {smp[:, 1].mean():.3f}, metallic mean {smp[:, 2].mean():.3f}')
            ok(abs(smp[:, 1].mean() - 0.35) < 0.06 and smp[:, 2].mean() < 0.03, 'M_Paint roughness ~0.35, metallic 0')
    # ---------------------------------------------------------------- dimensions
    P('-- dimensions (glTF: +Y up, +Z front, +X left)')
    P(f'  overall min {np.round(total_lo, 4).tolist()} max {np.round(total_hi, 4).tolist()}')
    allp = np.vstack([w for n, w in world.items()])
    low = allp[allp[:, 1] < 1.6]
    L = low[:, 2].max() - allp[:, 2].min(); H = total_hi[1]
    P(f'  length with mirrors {total_hi[2] - total_lo[2]:.4f} (left mirror head ahead of the front face)')
    ok(abs(L - LEN) < 0.01, f'length without mirrors {L:.4f} m (target {LEN})')
    ok(abs(H - HGT) < 0.01, f'height {H:.4f} m (target {HGT})')
    det = world['Details']
    # width without mirrors: everything except vertices in the mirror zone (above 1.7 m, front 0.9 m, outside the body sides)
    mz = (det[:, 1] > 1.7) & (det[:, 2] > LEN / 2 - 0.9) & (np.abs(det[:, 0]) > 1.0)
    w_nomir = max(np.abs(det[~mz, 0]).max(), np.abs(world['Body'][:, 0]).max(), max(np.abs(world[n][:, 0]).max() for n in WHEELS)) * 2
    P(f'  widest points: Body {2 * np.abs(world["Body"][:, 0]).max():.4f}, Details without mirror zone {2 * np.abs(det[~mz, 0]).max():.4f}, wheels {2 * max(np.abs(world[n][:, 0]).max() for n in WHEELS):.4f}, with mirrors {total_hi[0] - total_lo[0]:.4f}')
    ok(abs(w_nomir - WID) < 0.012, f'width without mirrors {w_nomir:.4f} m (target {WID})')
    ok(abs(low[:, 2].max() + allp[:, 2].min()) < 0.02 and abs(total_hi[0] + total_lo[0]) < 0.06, f'origin under the middle (z centre {0.5 * (total_hi[2] + total_lo[2]):.4f}, x centre {0.5 * (total_hi[0] + total_lo[0]):.4f})')
    lowest = min(w[:, 1].min() for w in world.values())
    ok(abs(lowest) < 0.004, f'lowest point of the model y = {lowest:.4f} (on the ground)')
    front = LEN / 2   # design front face (stations are measured from it); the measured one is printed
    P(f'  front face (no mirrors) measured at z = {low[:, 2].max():.4f}, rear at z = {allp[:, 2].min():.4f}, design front z = {front:.3f}; Body spans z {world["Body"][:, 2].min():.3f}..{world["Body"][:, 2].max():.3f}')
    # ---------------------------------------------------------------- wheels
    P('-- wheels (centre x, y, z | station behind bumper face | radius | width | outward axis | lowest y)')
    exp = {'Wheel_FL': (1.03, 2.30), 'Wheel_FR': (-1.03, 2.30),
           'Wheel_RL_inner': (0.77, 7.60), 'Wheel_RL_outer': (1.07, 7.60), 'Wheel_RR_inner': (-0.77, 7.60), 'Wheel_RR_outer': (-1.07, 7.60)}
    for n in WHEELS:
        if n not in info:
            continue
        M = info[n]['M']
        c = M[:3, 3]
        lp = np.vstack([p['pos'] for p in info[n]['prims']])
        rad = np.sqrt(lp[:, 0] ** 2 + lp[:, 2] ** 2).max()
        # tyre width = extent along the axle of the outermost 20 % of the radius
        tsel = np.sqrt(lp[:, 0] ** 2 + lp[:, 2] ** 2) > 0.385
        wid = lp[tsel, 1].max() - lp[tsel, 1].min()
        axis = M[:3, :3] @ np.array([0, 1, 0.0])
        st = front - c[2]
        low = world[n][:, 1].min()
        P(f'  {n:16s} ({c[0]:+.4f}, {c[1]:.4f}, {c[2]:+.4f}) | s={st:.4f} | r={rad:.4f} | w={wid:.4f} | +Y -> {np.round(axis, 3).tolist()} | {low:+.4f}')
        ex, es = exp[n]
        good = abs(c[0] - ex) < 0.002 and abs(st - es) < 0.006 and abs(c[1] - RAD) < 0.002 and abs(rad - RAD) < 0.003 and abs(wid - TW) < 0.006 \
            and axis[0] * np.sign(ex) > 0.999 and abs(low) < 0.004
        ok(good, f'{n}: position / radius {RAD} / width {TW} / +Y outwards / touches ground')
    if all(n in info for n in WHEELS):
        P(f'  front track {info["Wheel_FL"]["M"][0, 3] - info["Wheel_FR"]["M"][0, 3]:.3f} (2.06), rear track to twin centre '
          f'{(info["Wheel_RL_inner"]["M"][0, 3] + info["Wheel_RL_outer"]["M"][0, 3]) / 2 - (info["Wheel_RR_inner"]["M"][0, 3] + info["Wheel_RR_outer"]["M"][0, 3]) / 2:.3f} (1.84), '
          f'twin spacing {info["Wheel_RL_outer"]["M"][0, 3] - info["Wheel_RL_inner"]["M"][0, 3]:.3f} (0.30), '
          f'wheelbase {info["Wheel_FL"]["M"][2, 3] - info["Wheel_RL_outer"]["M"][2, 3]:.3f} (5.30)')
    # ---------------------------------------------------------------- steering
    if 'Steering' in info:
        M = info['Steering']['M']
        lp = info['Steering']['prims'][0]['pos']
        ax = M[:3, :3] @ np.array([0, 1, 0.0])
        P(f'-- Steering: origin {np.round(M[:3, 3], 4).tolist()}, local +Y -> {np.round(ax, 3).tolist()} (column {90 - math.degrees(math.atan2(-ax[2], ax[1])):.1f} deg from horizontal, rising towards the rear),'
          f' rim radius {np.sqrt(lp[:, 0] ** 2 + lp[:, 2] ** 2).max():.3f}, local y range {lp[:, 1].min():.3f}..{lp[:, 1].max():.3f}')
        ok(M[0, 3] < 0 and ax[2] < 0 and ax[1] > 0, 'Steering on the right (x<0), +Y along the column up and back towards the driver')
    # ---------------------------------------------------------------- lenses and mirrors
    P('-- Glass islands by material (centroid x, y, z; size)')
    for p in info['Glass']['prims'] if 'Glass' in info else []:
        isl = islands(p['wpos'], p['idx'])
        P(f'  {p["mat"]}: {len(p["idx"]) // 3} tris, {len(isl)} islands')
        rows = []
        for vi in isl:
            q = p['wpos'][vi]
            rows.append((q.mean(axis=0), q.max(axis=0) - q.min(axis=0)))
        rows.sort(key=lambda r: (-round(r[0][2], 1), -r[0][0], r[0][1]))
        for c, s in rows:
            P(f'     ({c[0]:+.3f}, {c[1]:.3f}, {c[2]:+.3f})  size ({s[0]:.3f}, {s[1]:.3f}, {s[2]:.3f})')
        if p['mat'] == 'M_lens_red':
            ok(all(c[2] < 0 for c, s in rows), 'M_lens_red only at the rear')
        if p['mat'] == 'M_lens_amber':
            ok(all(abs(c[0]) > 0.3 for c, s in rows), 'M_lens_amber islands are separate left / right pieces')
    for p in info['Details']['prims'] if 'Details' in info else []:
        if p['mat'] == 'M_mirror':
            isl = islands(p['wpos'], p['idx'])
            P(f'-- M_mirror: {len(p["idx"]) // 3} tris, {len(isl)} faces')
            for vi in isl:
                q = p['wpos'][vi]; nn = p['wnor'][vi].mean(axis=0)
                P(f'     centre ({q.mean(axis=0)[0]:+.3f}, {q.mean(axis=0)[1]:.3f}, {q.mean(axis=0)[2]:+.3f}) size {np.round(q.max(axis=0) - q.min(axis=0), 3).tolist()} normal {np.round(nn / np.linalg.norm(nn), 2).tolist()}')
    P(f'== {len(fails)} failed checks' + (': ' + '; '.join(fails) if fails else ''))
    return fails


def render(path, views, outdir, samples, prefix=''):
    import bpy
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import render as R
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    n = len([o for o in bpy.data.objects if o.type == 'MESH'])
    print(f'[verify] re-imported {n} mesh objects from {path}', flush=True)
    R.render_views(views, outdir, prefix, samples=samples)


if __name__ == '__main__':
    path = opt('--glb', GLB)
    lines = []
    fails = check(path, lines)
    os.makedirs(os.path.join(ROOT, 'tmp'), exist_ok=True)
    open(os.path.join(ROOT, 'tmp', 'verify.txt'), 'w').write('\n'.join(lines) + '\n')
    if not opt('--norender'):
        v = opt('--views')
        views = v.split(',') if isinstance(v, str) else FINAL_VIEWS
        render(path, views, os.path.join(ROOT, opt('--out', 'renders')), int(opt('--samples', 40)), opt('--prefix', '') or '')
