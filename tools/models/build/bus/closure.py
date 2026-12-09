"""Cabin closure check on the exported GLB: from points inside the cabin, cast rays in many directions and
report rays that leave the model without hitting anything opaque (i.e. that only pass glass or nothing).
Rays that leave through glass are expected (windows); rays that hit nothing at all mean a hole."""
import sys, os, math
import bpy, numpy as np
from mathutils import Vector
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'out', 'bus.glb'))
dg = bpy.context.evaluated_depsgraph_get(); sc = bpy.context.scene
# glTF import: Blender Z up, glTF +Z (front) -> Blender -Y
pts = [(-0.70, -4.15, 1.93), (0.0, -3.0, 1.5), (0.0, 0.0, 1.5), (0.0, 2.5, 1.9), (0.6, 4.0, 1.6), (-0.6, -1.0, 1.0)]
rng = np.random.default_rng(1)
dirs = rng.normal(size=(4000, 3)); dirs /= np.linalg.norm(dirs, axis=1)[:, None]
tot = {'opaque': 0, 'glass': 0, 'nothing': 0}
leaks = []
for p in pts:
    for d in dirs:
        o = Vector(p); dv = Vector(d); res = 'nothing'
        for _ in range(12):
            ok, loc, n, idx, ob, M = sc.ray_cast(dg, o, dv)
            if not ok:
                break
            me = ob.data
            mname = me.materials[me.polygons[idx].material_index].name if me.materials else ''
            if 'glass' in mname or 'lens' in mname:
                res = 'glass'; o = loc + dv * 1e-4; continue
            res = 'opaque' if res == 'nothing' else res
            break
        # a ray counts as opaque only if its first non-glass hit is opaque
        tot[res] += 1
        if res == 'nothing':
            leaks.append((p, tuple(np.round(d, 2))))
print('[closure] rays', sum(tot.values()), tot)
for l in leaks[:20]:
    print('[closure] leak from', l[0], 'dir', l[1])
