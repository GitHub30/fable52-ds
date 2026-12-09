"""Small painted source textures (PIL): number plate, instrument display, centre screen.  No logos or brand lettering."""
import os
from PIL import Image, ImageDraw, ImageFont
FONT = '/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf'


def plate(path):
    """Japanese kei plate: yellow ground, black characters, わかば 580 / あ 20-26."""
    W, H = 1024, 512
    im = Image.new('RGB', (W, H), (238, 196, 28)); d = ImageDraw.Draw(im)
    ink = (12, 12, 12)
    d.rounded_rectangle([6, 6, W - 7, H - 7], radius=34, outline=(150, 120, 20), width=5)
    f1 = ImageFont.truetype(FONT, 150); f2 = ImageFont.truetype(FONT, 268); f3 = ImageFont.truetype(FONT, 112)
    d.text((200, 26), 'わかば', font=f1, fill=ink)
    d.text((200 + 3 * 150 + 30, 34), '580', font=ImageFont.truetype(FONT, 142), fill=ink)
    d.text((56, 262), 'あ', font=f3, fill=ink)
    d.text((214, 196), '20-26', font=f2, fill=ink)
    for x in (70, W - 70):
        d.ellipse([x - 22, 70, x + 22, 114], fill=(176, 176, 170), outline=(120, 120, 116), width=3)
    im.save(path)


def meter(path):
    W, H = 768, 240
    im = Image.new('RGB', (W, H), (3, 4, 6)); d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 120); fs = ImageFont.truetype(FONT, 34)
    d.text((300, 40), '0', font=f, fill=(225, 232, 240)); d.text((410, 118), 'km/h', font=fs, fill=(150, 160, 172))
    d.arc([40, 40, 230, 230], 150, 390, fill=(40, 120, 200), width=10); d.arc([40, 40, 230, 230], 150, 240, fill=(90, 200, 250), width=10)
    d.arc([W - 230, 40, W - 40, 230], 150, 390, fill=(40, 90, 60), width=10); d.arc([W - 230, 40, W - 40, 230], 150, 300, fill=(90, 210, 120), width=10)
    d.text((96, 110), 'ECO', font=fs, fill=(150, 200, 230)); d.text((W - 180, 110), 'E    F', font=fs, fill=(170, 200, 170))
    d.text((300, 180), 'P  R  N  D', font=fs, fill=(120, 126, 134)); d.rectangle([296, 176, 326, 220], outline=(230, 230, 230), width=3)
    im.save(path)


def screen(path):
    W, H = 1024, 416
    im = Image.new('RGB', (W, H), (5, 7, 10)); d = ImageDraw.Draw(im)
    fs = ImageFont.truetype(FONT, 30)
    d.rectangle([0, 0, 110, H], fill=(14, 16, 20))
    for k in range(5):
        d.rounded_rectangle([28, 30 + k * 76, 82, 84 + k * 76], radius=10, outline=(110, 118, 128), width=3)
    d.rectangle([130, 20, 700, H - 20], fill=(20, 30, 36))
    for x0, y0, x1, y1 in ((130, 150, 700, 162), (360, 20, 372, 396), (130, 300, 520, 310), (520, 162, 530, 396), (200, 20, 208, 150)):
        d.rectangle([x0, y0, x1, y1], fill=(58, 70, 78))
    d.polygon([(366, 230), (350, 266), (366, 256), (382, 266)], fill=(80, 170, 250))
    d.rounded_rectangle([720, 20, W - 20, 200], radius=14, fill=(16, 20, 26)); d.text((744, 40), '12:00', font=ImageFont.truetype(FONT, 64), fill=(220, 226, 232))
    d.text((744, 130), '24.0 ℃', font=fs, fill=(150, 160, 170))
    d.rounded_rectangle([720, 216, W - 20, H - 20], radius=14, fill=(16, 20, 26))
    for k in range(4):
        d.rectangle([744 + k * 62, 330 - 22 * (k + 1), 786 + k * 62, 372], fill=(60, 150, 110))
    im.save(path)


def make_all(folder):
    os.makedirs(folder, exist_ok=True)
    plate(os.path.join(folder, 'plate.png')); meter(os.path.join(folder, 'meter.png')); screen(os.path.join(folder, 'screen.png'))
