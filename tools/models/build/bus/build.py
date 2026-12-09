"""Build the whole bus from nothing.  usage: python build.py [--only cab,box,...] [--render view1,view2] [--save]"""
import sys, os, time, importlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
ROOT = os.path.dirname(HERE)


def main():
    args = sys.argv[1:]
    def opt(name, default=None):
        if name in args:
            i = args.index(name)
            return args[i + 1] if i + 1 < len(args) and not args[i + 1].startswith('--') else True
        return default
    only = opt('--only')
    views = opt('--render')
    prefix = opt('--prefix', 'wip_')
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import lib
    mods = ['body', 'front', 'rear', 'side', 'roof', 'under', 'interior', 'wheels']
    if only:
        mods = [m for m in mods if m in only.split(',')]
    for m in mods:
        if not os.path.exists(os.path.join(HERE, m + '.py')):
            continue
        t = time.time()
        mod = importlib.import_module(m)
        mod.build()
        print(f'[build] {m}: {time.time() - t:.1f}s  tris so far {lib.tri_count()}', flush=True)
    print('[build] total', lib.tri_count(), f'{time.time() - t0:.1f}s', flush=True)
    if opt('--save') or not views:
        os.makedirs(os.path.join(ROOT, 'tmp'), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, 'tmp', 'bus_src.blend'))
    if opt('--export'):
        import export
        export.run(size=int(opt('--size', 2048)), ao_samples=int(opt('--ao', 24)), quick=bool(opt('--quick')))
        return
    if views:
        import render
        render.render_views(views.split(','), os.path.join(ROOT, 'tmp', 'wip'), prefix, samples=int(opt('--samples', 32)))


if __name__ == '__main__':
    main()
