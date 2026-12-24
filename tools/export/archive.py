"""Reads the game's packages straight from its archive into memory (read-only; nothing is unpacked to disk)."""
import os, sys, struct, ctypes, io, re
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/reflect/cooked'; sys.path.insert(0, R)
import zen
from zen import batch
P = zen.P + 'pakchunk0-Windows'
d = open(P + '.utoc', 'rb').read(); u = open(P + '.ucas', 'rb')
hs, ec, cb, cbs, mc, mnl, bs, dirsz, parts = struct.unpack_from('<9I', d, 20)
ph = struct.unpack_from('<I', d, 84)[0]; nph = struct.unpack_from('<I', d, 96)[0]
ol = hs + ec*12; cbo = ol + ec*10 + ph*4 + nph*4

def _index():
    p = cbo + cb*12 + mc*mnl
    def s():
        nonlocal p
        n = struct.unpack_from('<i', d, p)[0]; p += 4
        if n >= 0: r = d[p:p+max(n-1, 0)].decode('latin1'); p += n
        else: r = d[p:p-2*n-2].decode('utf-16le'); p -= 2*n
        return r
    def arr(f):
        nonlocal p
        n = struct.unpack_from('<I', d, p)[0]; p += 4; z = struct.calcsize(f); r = [struct.unpack_from(f, d, p+i*z) for i in range(n)]; p += n*z; return r
    s(); dirs = arr('<4I'); files = arr('<3I'); n = struct.unpack_from('<I', d, p)[0]; p += 4; names = [s() for _ in range(n)]
    N = 0xffffffff; st = [(0, '')]; out = {}
    while st:
        i, path = st.pop(); nm, ch, sib, f = dirs[i]; me = path + (names[nm] + '/' if nm != N else '')
        if sib != N: st.append((sib, path))
        if ch != N: st.append((ch, me))
        while f != N: a, b, c = files[f]; out[me + names[a]] = c; f = b
    return out
FILES = {k.split('Content/', 1)[1]: v for k, v in _index().items() if 'Voyage/Content/' in k}
LOWER = {k.lower(): k for k in FILES}

def read(path):
    """-> bytes of a file under Content, or None"""
    path = LOWER.get(path.lower())
    if path is None: return None
    e = FILES[path]; x = d[ol+e*10:ol+e*10+10]; o = int.from_bytes(x[:5], 'big'); l = int.from_bytes(x[5:], 'big'); r = []
    if not l: return b''
    for b in range(o//bs, (o+l-1)//bs + 1):
        y = d[cbo+b*12:cbo+b*12+12]; bo = int.from_bytes(y[:5], 'little'); c = int.from_bytes(y[5:8], 'little'); us = int.from_bytes(y[8:11], 'little')
        u.seek(bo); raw = u.read(c)
        if y[11]:
            buf = ctypes.create_string_buffer(us + 64)
            if zen.oo(raw, c, buf, us, 1, 0, 0, None, 0, None, None, None, 0, 3) != us: raise SystemExit('cannot decompress ' + path)
            raw = buf.raw[:us]
        r.append(raw)
    return b''.join(r)[:l]

zen.open = lambda f, m='r': io.BytesIO(read(f + '.uasset'))     # Pkg() opens its file by name: hand it the archive's copy

class Package(zen.Pkg):
    """a package by its path under Content, with its bulk data"""
    def __init__(s, path):
        if path.lower() + '.uasset' not in LOWER: raise KeyError('not in the game: ' + path)
        s.path = LOWER[path.lower() + '.uasset'][:-7]; super().__init__(s.path)
        b = s.b; p = next(q for q in (52, 60, 56, 64) if struct.unpack_from('<Q', b, q+8)[0] == 0xC1640000); _, p = batch(b, p)
        p += 8 + struct.unpack_from('<Q', b, p)[0]; n = struct.unpack_from('<Q', b, p)[0]; p += 8
        for e, o in zip(s.E, range(s.exp, s.eb-71, 72)): e['off'] = struct.unpack_from('<Q', b, o)[0]     # zen.py shifts exports that start beyond the old header size
        s.bulk = [struct.unpack_from('<qqqIB', b, p + 32*i) for i in range(n//32)]; s._sep = {}
    def main(s, *classes):
        for e in s.E:
            c = (s.oi(e['cls']) or '').split('/')[-1]
            if c in classes: return e, c
        return None, None
    def data(s, e): return s.b[s.H+e['off']:s.H+e['off']+e['size']]
    def payload(s, i, e):
        """bytes of bulk data entry i of export e"""
        off, _, size, fl, _ = s.bulk[i]
        if fl & 0x100 or fl & 0x400:
            ext = '.uptnl' if fl & 0x800 else '.m.ubulk' if fl & 0x1000 else '.ubulk'
            if ext not in s._sep: s._sep[ext] = read(s.path + ext)
            return s._sep[ext][off:off+size]
        return s.data(e)[off:off+size]
    def fname(s, p):
        a, n = struct.unpack_from('<II', s.b, p); return s.N[a] + (f'_{n-1}' if n else '') if a < len(s.N) and n < 100000 else None
    def imports(s):
        return [x[6:] for x in s.pk if x.startswith('/Game/')]
