"""Turns one picture into the textures of all painted parts."""
import re, numpy as np
from PIL import Image
from scipy import ndimage
from layout import PARTS
Image.MAX_IMAGE_PIXELS = None
MODES = ('auto', 'cover', 'tile', 'emblem')

def color(t):
    """'#rrggbb' -> (r, g, b) 0..255"""
    m = re.fullmatch(r'#?([0-9a-fA-F]{6})', str(t))
    if not m: raise ValueError(f'"{t}" is not a colour like #c83020')
    return tuple(bytes.fromhex(m[1]))
def hexed(c): return '#%02x%02x%02x' % tuple(int(round(float(x))) for x in c)
def lum(c): return (.2126*c[0] + .7152*c[1] + .0722*c[2])/255
def load(path):
    im = Image.open(path); im.seek(0) if getattr(im, 'n_frames', 1) > 1 else None
    from PIL import ImageOps
    im = ImageOps.exif_transpose(im).convert('RGBA'); im.thumbnail((4096, 4096), Image.LANCZOS); return im
def palette(im, n=6):
    """[(share, colour)] of the visible pixels, most common first"""
    s = im.copy(); s.thumbnail((160, 160)); a = np.asarray(s).reshape(-1, 4); a = a[a[:, 3] > 127][:, :3]
    if not len(a): return [(1, (128, 128, 128))]
    q = Image.fromarray(a[None].copy()).quantize(n, Image.MEDIANCUT); p = np.array(q.getpalette()[:3*n]).reshape(-1, 3); c = np.bincount(np.asarray(q).reshape(-1), minlength=len(p))
    return sorted(((int(k)/len(a), tuple(int(v) for v in x)) for k, x in zip(c, p) if k), key=lambda x: -x[0])
def cut(im):
    """takes a plain background away if the picture has one -> (picture, its colour) or None"""
    a = np.asarray(im).copy()
    if (a[:, :, 3] < 128).mean() > .02: return None
    rgb = a[:, :, :3].astype(int); rim = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]]); bg = np.median(rim, 0); d = np.abs(rgb-bg).max(2)
    if (np.abs(rim-bg).max(1) < 18).mean() < .97: return None
    lab, _ = ndimage.label(d < 24); ids = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])); out = np.isin(lab, ids[ids > 0]); share = out.mean()
    if share > .97 or share < .15: return None
    edge = ndimage.binary_dilation(out, iterations=2) & ~out                # soften: pixels next to the background that are mixed with it
    al = np.where(out, 0, 255).astype(float); al[edge] = np.clip(d[edge]*3, 0, 255); a[:, :, 3] = al; return Image.fromarray(a), tuple(int(v) for v in bg)
def seamless(im):
    """do opposite edges meet? A pattern may have a few hard steps of its own (rows of bricks), so a square picture's edge is measured against the third largest"""
    a = np.asarray(im.convert('RGB').resize((256, 256), Image.BOX)).astype(float)
    def meets(b): step = np.abs(np.diff(b, axis=0)).mean((1, 2)); return np.abs(b[0]-b[-1]).mean() < (1.1*np.sort(step)[-3] + 1 if im.width == im.height else 1.6*step.mean() + 1)
    return meets(a) and meets(a.transpose(1, 0, 2))
def trim(im):
    b = im.getchannel('A').point(lambda v: 255 if v > 8 else 0).getbbox(); return im.crop(b) if b else im
def prepare(im, mode, base):
    """settles what "auto" means -> (picture, mode, base colour)"""
    see = (np.asarray(im)[:, :, 3] < 128).mean() > .02; bg = None
    if mode in ('auto', 'emblem') and not see:
        c = cut(im)
        if c: im, bg = c; see = True
    if mode == 'auto': mode = 'emblem' if see else 'tile' if seamless(im) else 'cover'
    if mode == 'emblem': im = trim(im)
    if base is None:
        if bg: base = bg
        elif mode == 'emblem' or see:                                       # something the picture stands out from
            p = palette(im); m = np.average([c for _, c in p], axis=0, weights=[s for s, _ in p]); base = tuple(m*.16) if lum(m) > .38 else tuple(255-(255-m)*.18)
        else: base = palette(im)[0][1]
    return im, mode, tuple(int(round(v)) for v in base)
def turned(im, flip, turn):
    if turn % 4: im = im.rotate(-90*(turn % 4), expand=True)
    return im.transpose(Image.FLIP_LEFT_RIGHT) if flip else im
def fit(im, w, h, focus):
    """fills w x h, cutting off what is too much; focus: which point stays in view"""
    s = max(w/im.width, h/im.height); cw, ch = w/s, h/s; x = min(max(im.width*focus[0]-cw/2, 0), im.width-cw); y = min(max(im.height*focus[1]-ch/2, 0), im.height-ch)
    return im.resize((w, h), Image.LANCZOS, box=(x, y, x+cw, y+ch), reducing_gap=3)
def scaled(im, w):
    return im.resize((max(1, int(round(w))), max(1, int(round(w*im.height/im.width)))), Image.LANCZOS, reducing_gap=3)
def draw(part, im, mode, scale=1, focus=(.5, .5), turn=0):
    """-> RGBA texture of a part; see-through where the base colour shows"""
    P = PARTS[part]; W, H = P['size']; out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    def put(t, x, y): out.alpha_composite(t.crop((max(0, -x), max(0, -y), min(t.width, W-x), min(t.height, H-y))), (max(0, x), max(0, y))) if x < W and y < H and x+t.width > 0 and y+t.height > 0 else None
    if mode == 'cover':
        for x0, y0, x1, y1, flip, tn in P['areas']:
            x, y, w, h = round(x0*W), round(y0*H), round((x1-x0)*W), round((y1-y0)*H); put(turned(fit(im if not (tn+turn) % 4 else im, *((h, w) if (tn+turn) % 2 else (w, h)), focus), flip, tn+turn), x, y)
    elif mode == 'tile' or P.get('repeat'):
        n = max(1, round(P['cm']/(P['tile']*scale))); t = scaled(turned(im, 0, turn), W/n)                # a whole number of repeats, so the texture's ends meet
        if t.height < H and part in ('Boat/Deck', 'Character/Scarf'): k = max(1, round(H/t.height)); t = t.resize((t.width, round(H/k)), Image.LANCZOS)
        gap = P.get('repeat') and mode == 'emblem'
        if gap: s = scaled(t, t.width*.7); t = Image.new('RGBA', (t.width, t.height)); t.alpha_composite(s, ((t.width-s.width)//2, (t.height-s.height)//2))
        a = np.asarray(t); full = np.tile(a, (H//a.shape[0]+1, W//a.shape[1]+1, 1))[:H, :W].copy()
        for x0, y0, x1, y1, flip, _ in P['areas']:
            if flip: s = np.s_[round(y0*H):round(y1*H), round(x0*W):round(x1*W)]; full[s] = full[s][:, ::-1]
        out = Image.fromarray(full)
    else:
        for x, y, w, flip, tn in P['spots']:
            w = w*W*scale; r = im.width/im.height; w = w*r if r < 1 else w                                 # width is the longer side
            t = turned(scaled(im, w), flip, tn+turn); put(t, round(x*W-t.width/2), round(y*H-t.height/2))
    return out
def recipe(im, base, share):
    """pigments that roughly mix to the paint's colours. share: how much of the paint is picture"""
    P = 'DA_Pigment_'; n = dict(white=P+'Titanium_Dioxide_White', black=P+'Carbon_Black', red=P+'Iron_Oxide_Red', green=P+'Chromium_Oxide_Green', blue=P+'Cobalt_Aluminate_Blue'); t = dict.fromkeys(n, 0)
    for s, c in [(s*share, c) for s, c in palette(im, 8)] + [(1-share, base)]:
        c = np.array(c)/255; t['white'] += s*c.min(); t['black'] += s*(1-c.max())
        for k, v in zip(('red', 'green', 'blue'), c-c.min()): t[k] += s*v
    q = {n[k]: round(8*v) for k, v in t.items()}; q = {k: v for k, v in q.items() if v}; return q or {n['white']: 4}
