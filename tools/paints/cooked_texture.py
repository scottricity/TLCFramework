"""Copies one of the game's cooked textures under a new name, with other pixels. Same size, same format, same tiles: only the pixels, their checksums
and the average colour differ, so nothing has to be cooked in Unreal. Only reads the game. Used by paint.py."""
import os, sys, struct, re, io, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.dirname(HERE); sys.path[:0] = [os.path.join(TOOLS, x) for x in ('items', 'export')]
import numpy as np
from PIL import Image
from package import Item, Problem, game_path, package_id
from archive import Package
from texture import morton, decode
Image.MAX_IMAGE_PIXELS = None

def linear(c):
    c = np.asarray(c, 'f4'); return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)
def encode(fmt, a):
    """(h, w, 4) bytes, sides multiples of 4 -> DXT1 or DXT5 blocks"""
    f = io.BytesIO(); im = Image.fromarray(a)
    if fmt == 'PF_DXT1': im.convert('RGB').save(f, 'DDS', pixel_format='DXT1')
    elif fmt == 'PF_DXT5': im.save(f, 'DDS', pixel_format='DXT5')
    else: raise Problem('cannot write ' + fmt)
    b = f.getvalue()[128:]; h, w = a.shape[:2]; assert len(b) == w*h//(2 if fmt == 'PF_DXT1' else 1); return b
def smaller(a, w, h):
    """scales down with see-through pixels not bleeding into the colours"""
    if a.shape[:2] == (h, w): return a
    f = a.astype('f4'); al = f[:, :, 3:]
    def rs(x): return np.stack([np.asarray(Image.fromarray(x[:, :, i]).resize((w, h), Image.BOX)) for i in range(x.shape[2])], 2)
    na = rs(al); plain = rs(f[:, :, :3]); pm = rs(f[:, :, :3]*al/255); c = np.where(na > .5, pm*255/np.maximum(na, .5), plain)
    return np.clip(np.concatenate([c, na], 2)+.5, 0, 255).astype('u1')

class Texture(Item):
    def __init__(s, path):
        k = s.k = Package(game_path(path)); b = k.b; s.old = k.path.rsplit('/', 1)[-1]; s.e, _ = k.main('Texture2D')
        if not s.e or s.e['name'] != s.old or len(k.E) != 1: raise Problem(path + ' is not a texture that can be copied')
        s.body = bytearray(k.data(s.e)); s.cls = 'Texture2D'; s.V = {}; s.F = []
        s.names = list(k.N); s.imports = list(k.I); s.pk = list(k.pk); s.hashes = [struct.unpack_from('<Q', b, k.hash + 8*i)[0] for i in range((k.imp - k.hash)//8)]; s.new_imports = []
        s.dep = [list(struct.unpack_from('<i4I', b, k.dh + 20*i)) for i in range((k.de - k.dh)//20)]; s.ent = list(struct.unpack_from(f'<{(k.pn - k.de)//4}i', b, k.de))
        s.bulk = bytearray(package.read(k.path + '.ubulk') or b''); s._parse()
    def _parse(s):
        """platform data, see tools/export/texture.py; notes where everything stands"""
        b = s.body
        for m in re.finditer(rb'PF_\w+\0', b):
            p = m.start()-16
            if p < 0: continue
            w, h, packed, n = struct.unpack_from('<iiIi', b, p)
            if n == len(m.group()) and 0 < w <= 32768 and 0 < h <= 32768: break
        else: raise Problem(s.old + ': no image data found')
        s.fmt = m.group()[:-1].decode(); s.w, s.h = w, h; p = m.end()
        if packed >> 29 or packed & 0xffff != 1: raise Problem(s.old + ': unusual texture')
        nm = struct.unpack_from('<i', b, p+4)[0]; p += 8; s.plain = []
        for _ in range(nm):
            i = struct.unpack_from('<i', b, p)[0]; p += 4; here = s.k.bulk[i][3] & 0x500 == 0; s.plain.append((i, p if here else None))
            if here: p += s.k.bulk[i][2]
            mw, mh, _ = struct.unpack_from('<3i', b, p); s.plain[-1] += (mw, mh); p += 12
        s.virtual = struct.unpack_from('<I', b, p)[0]; p += 4
        if not s.virtual: return
        def u(f='I'):
            nonlocal p
            v = struct.unpack_from('<'+f, b, p); p += struct.calcsize('<'+f); return v if len(v) > 1 else v[0]
        def arr(): return [u() for _ in range(u())]
        cooked, layers, bx, by, s.ts, s.border = u('6I'); s.per = arr(); s.nmip, w2, h2 = u('3I'); s.cmip = arr(); s.base = arr(); s.tod = []
        for _ in range(u()): tw, th, mx = u('3I'); s.tod.append((tw, th, arr(), arr()))
        if any([arr(), arr(), arr()]) or layers != 1 or (w2, h2) != (s.w, s.h): raise Problem(s.old + ': unusual virtual texture')
        n = u('i'); s.fmt = b[p:p+n-1].decode(); p += n; s.avg = p; p += 16; s.chunks = []
        for _ in range(u('i')):
            sha = p; p += 20; size, _ = u('II'); codec, _ = u('BI'); i = u('i'); s.chunks.append((sha, size, i))
            off, _, bs, fl, _ = s.k.bulk[i]
            if codec != 4 or not fl & 0x100 or fl & 0x1800 or bs != size: raise Problem(s.old + ': its tiles are stored in a way this tool does not know')
    def tiles(s):
        """-> (mip, x, y, place in .ubulk) of every stored tile"""
        for m in range(s.nmip):
            if s.base[m] == 0xffffffff: continue
            tw, th, adr, off = s.tod[m]; start = s.k.bulk[s.chunks[s.cmip[m]][2]][0]; z = s.per[0]
            for a, (A, o) in enumerate(zip(adr, off)):
                if o == 0xffffffff: continue
                for t in range(A, adr[a+1] if a+1 < len(adr) else max(tw, th)**2):
                    x, y = morton(t), morton(t >> 1)
                    if x < tw and y < th: yield m, x, y, start + s.base[m] + (o+t-A)*z
    def paint(s, a):
        """a: (h, w, 4) bytes of the texture's own size"""
        if a.shape != (s.h, s.w, 4): raise Problem(f'{s.old} is {s.w}x{s.h}, not {a.shape[1]}x{a.shape[0]}')
        if not s.virtual:
            for i, at, mw, mh in s.plain:
                raw = encode(s.fmt, smaller(a, mw, mh))
                if at is None or len(raw) != s.k.bulk[i][2]: raise Problem(s.old + ': unusual texture')
                s.body[at:at+len(raw)] = raw
            return
        full = s.ts + 2*s.border; z = s.per[0]; by = {}
        for m, x, y, at in s.tiles(): by.setdefault(m, []).append((x, y, at))
        cur = a
        for m in sorted(by):
            w, h = max(1, s.w >> m), max(1, s.h >> m); cur = smaller(cur, w, h); L = by[m]
            r = np.arange(-s.border, s.ts + s.border)                       # neighbours, going round at the picture's edges as the game's do
            for q in range(0, len(L), 256):
                strip = np.concatenate([cur[((y*s.ts + r) % h)[:, None], (x*s.ts + r) % w] for x, y, _ in L[q:q+256]]); raw = encode(s.fmt, strip)
                for j, (_, _, at) in enumerate(L[q:q+256]): s.bulk[at:at+z] = raw[j*z:j*z+z]
        for sha, size, i in s.chunks: o = s.k.bulk[i][0]; s.body[sha:sha+20] = hashlib.sha1(bytes(s.bulk[o:o+size])).digest()
        t = smaller(a, max(1, s.w//16), max(1, s.h//16)).astype('f4')/255; c = linear(t[:, :, :3]).mean((0, 1)); struct.pack_into('<4f', s.body, s.avg, *c.tolist(), float(t[:, :, 3].mean()))
    def pixels(s, mip=0):
        """decodes what is stored now (for tests)"""
        w, h = max(1, s.w >> mip), max(1, s.h >> mip); full = s.ts + 2*s.border; z = s.per[0]; out = np.zeros((h, w, 4), 'u1'); L = [(x, y, at) for m, x, y, at in s.tiles() if m == mip]
        strip = decode(s.fmt, full, full*len(L), b''.join(s.bulk[at:at+z] for _, _, at in L)); b = s.border
        for j, (x, y, _) in enumerate(L):
            t = strip[j*full+b:j*full+b+s.ts, b:b+s.ts]; q = out[y*s.ts:y*s.ts+s.ts, x*s.ts:x*s.ts+s.ts]; q[:] = t[:q.shape[0], :q.shape[1]]
        return out
    def properties(s): return b''
    @property
    def tail(s): return bytes(s.body)
    def write(s, package=None):
        b, need = super().write(package); return b, need, dict(bulk=bytes(s.bulk)) if s.bulk else {}
import package
