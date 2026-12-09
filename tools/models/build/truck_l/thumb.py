import sys
from PIL import Image
src, dst = sys.argv[1], sys.argv[2]
mx = int(sys.argv[3]) if len(sys.argv) > 3 else 1200
im = Image.open(src).convert('RGB')
if len(sys.argv) > 7:
    x0, y0, x1, y1 = [float(v) for v in sys.argv[4:8]]
    w, h = im.size
    im = im.crop((int(x0*w), int(y0*h), int(x1*w), int(y1*h)))
print(im.size)
im.thumbnail((mx, mx))
im.save(dst, quality=88)
