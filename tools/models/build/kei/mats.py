"""Material registry.  Every part names one of these; preview materials are plain Principled BSDFs,
the game materials are baked from them."""
import bpy, os
TEXDIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'tex')

# name: (base colour, roughness, metallic, alpha, extras)
MATS = {
    'paint':        ((0.90, 0.90, 0.90), 0.35, 0.0, 1.0, dict(coat=1.0)),
    'paint_x':      ((0.90, 0.90, 0.90), 0.35, 0.0, 1.0, dict(coat=1.0)),
    'gapdark':      ((0.06, 0.06, 0.06), 0.80, 0.0, 1.0, {}),
    'black_gloss':  ((0.012, 0.012, 0.014), 0.10, 0.0, 1.0, dict(coat=0.5)),
    'black_plastic': ((0.035, 0.035, 0.037), 0.55, 0.0, 1.0, {}),
    'black_matte':  ((0.02, 0.02, 0.02), 0.85, 0.0, 1.0, {}),
    'rubber':       ((0.018, 0.018, 0.018), 0.9, 0.0, 1.0, {}),
    'frit':         ((0.006, 0.006, 0.006), 0.5, 0.0, 1.0, {}),
    'silver':       ((0.55, 0.56, 0.57), 0.32, 1.0, 1.0, {}),
    'chrome':       ((0.85, 0.85, 0.86), 0.08, 1.0, 1.0, {}),
    'alu':          ((0.72, 0.73, 0.74), 0.30, 1.0, 1.0, {}),
    'alu_dark':     ((0.10, 0.10, 0.11), 0.38, 0.6, 1.0, {}),
    'steel':        ((0.42, 0.42, 0.43), 0.45, 1.0, 1.0, {}),
    'disc':         ((0.50, 0.50, 0.51), 0.35, 1.0, 1.0, {}),
    'caliper':      ((0.20, 0.20, 0.21), 0.5, 0.6, 1.0, {}),
    'tyre':         ((0.022, 0.022, 0.023), 0.82, 0.0, 1.0, {}),
    'underbody':    ((0.03, 0.03, 0.032), 0.8, 0.0, 1.0, {}),
    'lamp_housing': ((0.02, 0.02, 0.022), 0.35, 0.0, 1.0, {}),
    'reflector':    ((0.80, 0.80, 0.82), 0.12, 1.0, 1.0, {}),
    'reflector_dim': ((0.35, 0.35, 0.36), 0.25, 1.0, 1.0, {}),
    'reflector_red': ((0.30, 0.02, 0.02), 0.25, 0.6, 1.0, {}),
    'reflex_red':   ((0.45, 0.01, 0.01), 0.18, 0.0, 1.0, {}),
    'lens_white':   ((0.92, 0.93, 0.95), 0.20, 0.0, 1.0, {}),
    'led_dark':     ((0.10, 0.10, 0.11), 0.25, 0.3, 1.0, {}),
    'int_dark':     ((0.075, 0.075, 0.08), 0.70, 0.0, 1.0, {}),
    'int_mid':      ((0.15, 0.15, 0.155), 0.75, 0.0, 1.0, {}),
    'int_fabric':   ((0.40, 0.355, 0.29), 0.95, 0.0, 1.0, dict(bump=('noise', 420.0, 0.25))),
    'int_fabric2':  ((0.25, 0.245, 0.235), 0.95, 0.0, 1.0, dict(bump=('noise', 420.0, 0.25))),
    'int_light':    ((0.60, 0.57, 0.51), 0.85, 0.0, 1.0, {}),
    'int_beige':    ((0.50, 0.46, 0.39), 0.70, 0.0, 1.0, {}),
    'int_carpet':   ((0.05, 0.05, 0.054), 0.95, 0.0, 1.0, {}),
    'int_piano':    ((0.012, 0.012, 0.013), 0.12, 0.0, 1.0, {}),
    'screen':       ((0.01, 0.01, 0.012), 0.08, 0.0, 1.0, {}),
    'plate':        ((0.88, 0.88, 0.86), 0.45, 0.0, 1.0, {}),
    'plate_tex':    ((0.88, 0.88, 0.86), 0.45, 0.0, 1.0, dict(image='plate.png')),
    'grille_mesh':  ((0.02, 0.02, 0.02), 0.6, 0.0, 1.0, dict(bump=('grid', 90.0, 0.6))),
    'screen_meter': ((0.01, 0.01, 0.012), 0.08, 0.0, 1.0, dict(image='meter.png')),
    'screen_center': ((0.01, 0.01, 0.012), 0.08, 0.0, 1.0, dict(image='screen.png')),
    'mirror':       ((0.9, 0.9, 0.9), 0.05, 1.0, 1.0, {}),
    # glass group
    'glass_window': ((0.015, 0.022, 0.020), 0.02, 0.0, 0.62, {}),
    'glass_clear':  ((0.25, 0.27, 0.28), 0.02, 0.0, 0.10, {}),
    'lens_red':     ((0.55, 0.008, 0.006), 0.06, 0.0, 0.50, {}),
    'lens_amber':   ((0.95, 0.35, 0.02), 0.08, 0.0, 0.60, {}),
    'lens_clear':   ((0.90, 0.92, 0.95), 0.05, 0.0, 0.35, {}),
}
GAME_NAME = {'glass_window': 'M_glass_window', 'glass_clear': 'M_glass_clear', 'lens_red': 'M_lens_red',
             'lens_amber': 'M_lens_amber', 'lens_clear': 'M_lens_clear', 'mirror': 'M_mirror'}


def get(name):
    nm = GAME_NAME.get(name, 'src_' + name)
    m = bpy.data.materials.get(nm)
    if m: return m
    col, rough, metal, alpha, ex = MATS[name]
    m = bpy.data.materials.new(nm); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if ex.get('image'):
        nt = m.node_tree
        tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = bpy.data.images.load(os.path.join(TEXDIR, ex['image']), check_existing=True)
        uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'src'
        nt.links.new(uvn.outputs[0], tn.inputs[0]); nt.links.new(tn.outputs[0], b.inputs['Base Color'])
        tn.name = 'srcimg'
    if ex.get('coat'):
        b.inputs['Coat Weight'].default_value = ex['coat']; b.inputs['Coat Roughness'].default_value = 0.03
    if alpha < 1:
        b.inputs['Alpha'].default_value = alpha
        try: m.surface_render_method = 'BLENDED'
        except Exception: pass
        m.use_backface_culling = False
    m['src'] = name
    return m
