"""Render previews of a .blend or .glb:  python render.py <file> <outdir> <prefix> cam1 cam2 ...  [--paint r,g,b]"""
import sys, os, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, bl
src, outdir, prefix = sys.argv[1:4]
cams = [a for a in sys.argv[4:] if not a.startswith('--')]
opts = [a for a in sys.argv[4:] if a.startswith('--')]
if src.endswith('.blend'):
    bpy.ops.wm.open_mainfile(filepath=src)
else:
    bl.reset(); bpy.ops.import_scene.gltf(filepath=src)
sc = bpy.context.scene
samples = 40
for o in opts:
    if o.startswith('--samples='): samples = int(o.split('=')[1])
bl.setup_render(sc, samples=samples)
# studio lighting: soft sky + sun, mid-grey floor
w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
nt = w.node_tree; nt.nodes.clear()
out = nt.nodes.new('ShaderNodeOutputWorld'); bg = nt.nodes.new('ShaderNodeBackground')
tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); ramp = nt.nodes.new('ShaderNodeValToRGB')
mr = nt.nodes.new('ShaderNodeMapRange')
nt.links.new(tc.outputs['Generated'], sep.inputs[0]); nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
mr.inputs['From Min'].default_value = -1; mr.inputs['From Max'].default_value = 1
nt.links.new(mr.outputs[0], ramp.inputs[0])
e = ramp.color_ramp.elements
e[0].position = 0.0; e[0].color = (0.10, 0.10, 0.11, 1)
e[1].position = 1.0; e[1].color = (0.16, 0.20, 0.27, 1)
for pos, col in ((0.47, (0.10, 0.10, 0.11, 1)), (0.505, (1.1, 1.1, 1.1, 1)), (0.55, (0.75, 0.77, 0.80, 1)), (0.66, (0.28, 0.32, 0.40, 1))):
    el = ramp.color_ramp.elements.new(pos); el.color = col
nt.links.new(ramp.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 1.0
nt.links.new(bg.outputs[0], out.inputs[0])
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 3.2; sun.angle = 0.06
so_ = bpy.data.objects.new('sun', sun); sc.collection.objects.link(so_)
so_.rotation_euler = (0.95, 0.0, 2.2)
me = bpy.data.meshes.new('ground'); s = 60
me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
g = bpy.data.objects.new('ground', me); sc.collection.objects.link(g)
me.materials.append(bl.simple_mat('ground_mat', (0.13, 0.13, 0.14), 0.6))
for o in opts:
    if o.startswith('--paint='):
        col = [float(v) for v in o.split('=')[1].split(',')]
        for m in bpy.data.materials:
            if m.name in ('src_paint', 'M_Paint') and m.node_tree:
                b = m.node_tree.nodes.get('Principled BSDF')
                if b and not b.inputs['Base Color'].is_linked: b.inputs['Base Color'].default_value = (*col, 1)
CAMS = dict(bl.CAMS)
CAMS.update({
    'front34': ((5.6, 3.6, 1.45), (0.0, 0, 0.62), 50, None),
    'rear34': ((-5.6, 3.6, 1.5), (0.0, 0, 0.62), 50, None),
    'rear34r': ((-5.6, -3.6, 1.5), (0.0, 0, 0.62), 50, None),
    'front_p': ((7.5, 0.0, 0.9), (0, 0, 0.68), 60, None),
    'rear_p': ((-7.5, 0.0, 0.95), (0, 0, 0.7), 60, None),
    'interior': ((0.02, -0.37, 1.15), (1.6, -0.22, 0.95), 14, None),
    'interior_l': ((0.02, -0.37, 1.15), (1.0, 1.2, 0.85), 16, None),
    'interior_r': ((0.02, -0.37, 1.15), (0.6, -1.5, 0.95), 16, None),
    'interior_b': ((0.02, -0.37, 1.15), (-1.5, 0.6, 0.95), 16, None),
    'cabin_top': ((-0.1, 0.0, 4.2), (-0.1, 0, 0.6), 30, None),
    'under': ((2.5, 2.0, -2.2), (0, 0, 0.3), 35, None),
    'cabin_side': ((0.2, 3.2, 1.25), (0.2, 0, 0.9), 45, None),
})
os.makedirs(outdir, exist_ok=True)
for nm in cams:
    e_, t_, lens, ortho = CAMS[nm]
    cam = bl.car_cam(sc, 'cam_' + nm, e_, t_, lens or 50, ortho)
    t0 = time.time(); bl.render(sc, cam, os.path.join(outdir, f'{prefix}{nm}.jpg')); print('rendered', nm, round(time.time() - t0, 1), flush=True)
