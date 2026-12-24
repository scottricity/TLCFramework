"""Cooked textures (ordinary and virtual) -> numpy RGBA. Follows TextureDerivedData.cpp and VirtualTextureBuiltData.cpp of UE 5.8."""
import struct, io, re, numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
# pixel format -> (DXGI format or None, bytes per 4x4 block or per pixel)
BC = dict(PF_DXT1=(71, 8), PF_DXT3=(74, 16), PF_DXT5=(77, 16), PF_BC4=(80, 8), PF_BC5=(83, 16), PF_BC6H=(95, 16), PF_BC7=(98, 16))
RAW = dict(PF_B8G8R8A8=4, PF_R8G8B8A8=4, PF_G8=1, PF_FloatRGBA=8, PF_G16=2)

def decode(fmt, w, h, data):
    """-> (h, w, 4) array"""
    if fmt in BC:
        dx, z = BC[fmt]; bw, bh = (w+3)//4*4, (h+3)//4*4; n = bw*bh//16*z
        if len(data) < n: raise SystemExit(f'{fmt}: {len(data)} bytes, needs {n}')
        head = struct.pack('<4s7I44x', b'DDS ', 124, 0x81007, bh, bw, n, 0, 1) + struct.pack('<2I4s5I', 32, 4, b'DX10', 0, 0, 0, 0, 0) + struct.pack('<5I', 0x1000, 0, 0, 0, 0) + struct.pack('<5I', dx, 3, 0, 1, 0)
        im = Image.open(io.BytesIO(head + data[:n])); im.load()
        a = np.asarray(im.convert('RGBA') if im.mode != 'L' else Image.merge('RGBA', (im, im, im, Image.new('L', im.size, 255))))
        return a[:h, :w]
    if fmt not in RAW: raise SystemExit('pixel format not supported: ' + fmt)
    z = RAW[fmt]
    if fmt == 'PF_FloatRGBA': return (np.clip(np.nan_to_num(np.frombuffer(data, '<f2', w*h*4).reshape(h, w, 4).astype('f4')), 0, 1)*255+.5).astype('u1')
    if fmt == 'PF_G16': a = (np.frombuffer(data, '<u2', w*h).reshape(h, w, 1) >> 8).astype('u1')
    else: a = np.frombuffer(data, 'u1', w*h*z).reshape(h, w, z)
    if z < 4: return np.concatenate([a, a, a, np.full_like(a, 255)], 2)
    return a[:, :, [2, 1, 0, 3]] if fmt == 'PF_B8G8R8A8' else a

def morton(n):
    n &= 0x55555555
    for s, m in ((1, 0x33333333), (2, 0x0f0f0f0f), (4, 0x00ff00ff), (8, 0x0000ffff)): n = (n | n >> s) & m
    return n

def load(k):
    """-> dict(fmt, rgba, size, virtual) or None if the package holds no texture"""
    e, c = k.main('Texture2D')
    if not e: return None
    b = k.data(e)
    for m in re.finditer(rb'PF_\w+\0', b):                                  # the platform data: size, flags, pixel format as text
        p = m.start() - 16
        if p < 0: continue
        w, h, packed, n = struct.unpack_from('<iiIi', b, p)
        if n == len(m.group()) and 0 < w <= 32768 and 0 < h <= 32768: break
    else: raise SystemExit('no image data found in ' + k.path)
    fmt = m.group()[:-1].decode(); p = m.end()
    if packed >> 30 & 1: p += 8
    if packed >> 29 & 1: raise SystemExit('textures with a processor copy are not supported')
    _, nm = struct.unpack_from('<ii', b, p); p += 8
    mips = []
    for _ in range(nm):
        i = struct.unpack_from('<i', b, p)[0]; p += 4
        if k.bulk[i][3] & 0x500 == 0: p += k.bulk[i][2]                     # the pixels sit right here
        mips.append((i, *struct.unpack_from('<3i', b, p))); p += 12
    virt = struct.unpack_from('<I', b, p)[0]; p += 4
    if not virt:
        for i, mw, mh, _ in mips:
            d = k.payload(i, e)
            if d: return dict(fmt=fmt, rgba=decode(fmt, mw, mh, d), virtual=False)
        raise SystemExit('no pixels stored for ' + k.path)
    def u(f='I'):
        nonlocal p
        v = struct.unpack_from('<'+f, b, p); p += struct.calcsize('<'+f); return v if len(v) > 1 else v[0]
    def arr(): return [u() for _ in range(u())]
    cooked, layers, bx, by, ts, border = u('6I'); per = arr(); nmip, w, h = u('3I'); cmip = arr(); base = arr(); tod = []
    for _ in range(u()): tw, th, mx = u('3I'); tod.append((tw, th, arr(), arr()))
    for _ in range(3): old = arr()
    if old: raise SystemExit('compressed virtual texture tiles are not supported')
    fm = []
    for _ in range(layers): n = u('i'); fm.append(b[p:p+n-1].decode()); p += n
    p += 16*layers; chunks = []
    for _ in range(u('i')):
        p += 20; size, _ = u('II'); codec = [u('BI')[0] for _ in range(layers)]; chunks.append((u('i'), codec))
    i, codec = chunks[cmip[0]]
    if codec[0] != 4: raise SystemExit(f'virtual texture codec {codec[0]} is not supported')
    data = k.payload(i, e); tw, th, adr, off = tod[0]; full = ts + 2*border; z = per[0]; out = np.zeros((th*ts, tw*ts, 4), 'u1'); where = []; tiles = []
    for a, (A, o) in enumerate(zip(adr, off)):
        end = adr[a+1] if a+1 < len(adr) else max(tw, th)**2*4
        if o == 0xffffffff: continue
        for t in range(A, end):
            x, y = morton(t), morton(t >> 1)
            if x < tw and y < th: q = base[0] + (o+t-A)*per[-1]; tiles.append(data[q:q+z]); where.append((x, y))
            elif t >= 1 << 2*max(tw, th).bit_length(): break
    for s in range(0, len(tiles), 100):                                      # decode tiles stacked into tall strips
        strip = decode(fm[0], full, full*len(tiles[s:s+100]), b''.join(tiles[s:s+100]))
        for j, (x, y) in enumerate(where[s:s+100]): out[y*ts:y*ts+ts, x*ts:x*ts+ts] = strip[j*full+border:j*full+border+ts, border:border+ts]
    return dict(fmt=fm[0], rgba=out[:h, :w], virtual=True)
