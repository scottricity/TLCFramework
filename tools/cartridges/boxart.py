"""Box, icon and terminal picture of a music cartridge around one picture. Used by the make_art.py scripts in cartridges/.
draw(folder, picture, dict(title, composer, head, dark, ink, pale, accent, bands, lines, facts, small)) -> box.png, art.png and icon.png in folder"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
font = lambda n, s: ImageFont.truetype('C:/Windows/Fonts/' + n, s)
def fit(name, t, size, room):
    while font(name, size).getlength(t) > room: size -= 4
    return font(name, size)
def warp(im, quad, size):
    w, h = im.size; A = []; v = []
    for (X, Y), (u, t) in zip(quad, ((0, 0), (w, 0), (w, h), (0, h))): A += [[X, Y, 1, 0, 0, 0, -u*X, -u*Y], [0, 0, 0, X, Y, 1, -t*X, -t*Y]]; v += [u, t]
    return im.convert('RGBA').transform(size, Image.PERSPECTIVE, np.linalg.solve(np.array(A, float), np.array(v, float)), Image.BICUBIC)
def draw(folder, pic, o):
    dark, ink, pale, gold = o['dark'], o['ink'], o['pale'], o['accent']; line = tuple(min(255, int(c*1.25+10)) for c in dark); low = tuple(int(c*.4) for c in dark)
    def text(im, t, x, y, f, c, anchor='mm', shadow=5):
        g = ImageDraw.Draw(im)
        if shadow: g.text((x+shadow, y+shadow), t, font=f, fill=low, anchor=anchor)
        g.text((x, y), t, font=f, fill=c, anchor=anchor)
    def spaced(im, t, x, y, f, c, gap):
        x -= (sum(f.getlength(a) + gap for a in t) - gap)/2
        for a in t: text(im, a, x, y, f, c, 'lm'); x += f.getlength(a) + gap
    def bands(im, x0, x1, y, t):
        for i, c in enumerate(o['bands']): ImageDraw.Draw(im).rectangle([x0, y+i*t, x1, y+(i+1)*t-1], fill=c)
    def panel(w, h):
        p = Image.new('RGB', (w, h), dark); g = ImageDraw.Draw(p)
        for y in range(60, h, 64): g.line([(0, y), (w, y)], fill=line, width=4)
        return p
    def front(w, h):
        p = panel(w, h); spaced(p, o['head'], w//2, 118, font('georgiab.ttf', 112), gold, 22); bands(p, 0, w, 216, 36); text(p, o['title'], w//2, 480, fit('georgiai.ttf', o['title'], 216, w*.9), ink, shadow=8)
        a = int(w*.74); im = pic.resize((a, int(a*.92)), Image.LANCZOS); x = (w-a)//2; y = 656; ImageDraw.Draw(p).rectangle([x-16, y-16, x+a+15, y+im.height+15], fill=pale); p.paste(im, (x, y)); spaced(p, o['composer'].upper(), w//2, y+im.height+104, fit('georgia.ttf', o['composer'].upper(), 88, w*.62), ink, 16); return p
    def spine(w, h):
        s = Image.new('RGB', (h, w), dark); bands(s, 0, 150, 0, w//3+1); last = o['composer'].split()[-1].upper(); f2 = font('georgia.ttf', int(w*.30)); r = h - 110 - f2.getlength(last) - 60
        text(s, o['title'], (190+r)/2, w//2-6, fit('georgiai.ttf', o['title'], int(w*.56), r-210), ink); text(s, last, h-110, w//2, f2, gold, 'rm'); return s.rotate(90, expand=True)
    def back(w, h):
        p = panel(w, h); m = 110; bands(p, 0, w, 330, 14); text(p, o['title'], m, 190, fit('georgiai.ttf', o['title'], 150, w-2*m), ink, 'lm'); y = 470
        for l in o['lines']:
            f = font('georgia.ttf', 66); assert f.getlength(l) < w-2*m, l
            text(p, l, m, y, f, pale, 'lm', 0); y += 90
        y += 50; ImageDraw.Draw(p).line([(m, y), (w-m, y)], fill=gold, width=5); y += 80
        for a, b in o['facts']: text(p, a, m, y, font('georgiai.ttf', 62), gold, 'lm', 0); text(p, b, m+280, y, fit('georgia.ttf', b, 62, w-2*m-280), ink, 'lm', 0); y += 86
        text(p, o['small'], m, h-150, fit('georgia.ttf', o['small'], 42, w-2*m), pale, 'lm', 0); return p
    # every side where the game's box model expects it (framework/CARTRIDGES.md, times four)
    B = Image.new('RGB', (4096, 2048), dark); f = front(1652, 2048); s2 = spine(268, 2048)
    B.paste(back(1708, 2048), (252, 0)); B.paste(spine(220, 2048), (1960, 0)); B.paste(f, (2180, 0)); B.paste(s2, (3828, 0)); B.paste(spine(252, 2048), (0, 0)); B.save(folder + '/box.png')
    S = 1024; ic = Image.new('RGBA', (S, S), (0, 0, 0, 0)); ic.alpha_composite(warp(Image.eval(s2, lambda v: int(v*.55)), [(770, 118), (836, 176), (742, 962), (672, 930)], (S, S))); ic.alpha_composite(warp(f, [(215, 52), (770, 118), (672, 930), (92, 838)], (S, S)))
    ic = ic.resize((256, 256), Image.LANCZOS); ic.save(folder + '/icon.png'); ic.save(folder + '/art.png'); return B, ic
