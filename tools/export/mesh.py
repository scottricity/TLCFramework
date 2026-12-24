"""Cooked static and skeletal meshes -> numpy arrays. Follows the UE 5.8 source (StaticMesh.cpp, SkeletalMeshLODRenderData.cpp). The parts in front of
the render data differ per asset, so each block is found by its shape: every field has to make sense, or the place is skipped."""
import struct, numpy as np
class Bad(Exception): pass
class Cur:
    def __init__(s, b, p=0): s.b = b; s.p = p
    def u(s, f):
        n = struct.calcsize('<'+f)
        if s.p + n > len(s.b): raise Bad('end')
        v = struct.unpack_from('<'+f, s.b, s.p); s.p += n; return v if len(v) > 1 else v[0]
    def flag(s):
        v = s.u('I')
        if v > 1: raise Bad('bool')
        return v
    def count(s, size, top=1 << 24):
        n = s.u('i')
        if not 0 <= n <= top or s.p + n*size > len(s.b): raise Bad('count')
        return n
    def array(s, dt, top=1 << 24):
        n = s.count(np.dtype(dt).itemsize, top); a = np.frombuffer(s.b, dt, n, s.p); s.p += a.nbytes; return a
    def bulk(s, size=None):
        """TResourceArray::BulkSerialize: element size, count, bytes"""
        z = s.u('i')
        if z <= 0 or z > 256 or (size and z != size): raise Bad(f'element size {z}, expected {size}')
        n = s.count(z); r = s.b[s.p:s.p+n*z]; s.p += n*z; return r, n

def positions(c):
    stride, n = c.u('II')
    if stride != 12: raise Bad('position stride')
    r, m = c.bulk(12)
    if m != n: raise Bad('position count')
    return np.frombuffer(r, '<f4').reshape(-1, 3)
def vertices(c, n):
    c.u('BB'); nuv, m = c.u('II'); full, high = c.flag(), c.flag()
    if m != n or nuv > 8: raise Bad('vertex count')
    r, _ = c.bulk(16 if high else 8); t = np.frombuffer(r, '<i2' if high else 'i1').reshape(n, 2, 4).astype('f4') / (32767 if high else 127)
    r, _ = c.bulk(8 if full else 4); uv = np.frombuffer(r, '<f4' if full else '<f2').reshape(n, nuv, 2).astype('f4')
    nrm = t[:, 1, :3]; return nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-6), uv
def colors(c):
    c.u('BB'); stride, n = c.u('II')
    if not n: return None
    r, m = c.bulk(4); return np.frombuffer(r, 'u1').reshape(-1, 4)[:, [2, 1, 0, 3]]

def tiled(secs):
    """sections may be listed in any order, but together they cover the index buffer without gaps -> its used length"""
    end = 0
    for x in sorted(secs, key=lambda x: (x['first'], x['tris'])):
        if x['first'] != end: raise Bad('section')
        end += 3*x['tris']
    if not end: raise Bad('section')
    return end
def static_buffers(c):
    c.u('BB'); pos = positions(c); nrm, uv = vertices(c, len(pos)); col = colors(c)
    wide = c.flag(); r, _ = c.bulk(1); idx = np.frombuffer(r, '<u4' if wide else '<u2').astype('u4')
    return dict(pos=pos, nrm=nrm, uv=uv, col=col, idx=idx)
def static_lod(k, e, b, p):
    c = Cur(b, p); g, cl = c.u('BB')
    if g > 7: raise Bad('strip flags')
    secs = []; n = c.count(40, 64); nxt = 0
    if not n: raise Bad('no sections')
    for _ in range(n):
        m, first, tris, lo, hi = c.u('5i'); [c.flag() for _ in range(5)]
        if not 0 <= m < 64 or first < 0 or first % 3 or tris < 0: raise Bad('section')
        secs.append(dict(material=m, first=first, tris=tris))
    nxt = tiled(secs)
    if not all(np.isfinite(x) and abs(x) < 1e7 for x in c.u('7d')): raise Bad('bounds')
    c.u('f'); out, inl = c.flag(), c.flag()
    if out: raise Bad('left out by the game')
    c.flag()
    if inl: r = static_buffers(c)
    else:
        i = c.u('i')
        if not 0 <= i < len(k.bulk): raise Bad('bulk index')
        r = static_buffers(Cur(k.payload(i, e)))
    if len(r['idx']) < nxt or (nxt and r['idx'][:nxt].max() >= len(r['pos'])): raise Bad('indices')
    return dict(r, sections=secs, skin=None)

def skin_weights(c, n):
    g, _ = c.u('BB'); var, top, num, m = c.flag(), *c.u('III'); w16i, w16w = c.flag(), c.flag(); r, _ = c.bulk(1)
    c.u('BB'); ln = c.u('I'); lr, _ = c.bulk(4)
    if m != n: raise Bad('weights count')
    ni = 2 if w16i else 1; nw = 2 if w16w else 1; J = np.zeros((n, top), 'i4'); W = np.zeros((n, top), 'f4')
    if not var:
        a = np.frombuffer(r, 'u1')[:n*top*(ni+nw)].reshape(n, top*(ni+nw))
        J[:] = a[:, :top*ni].copy().view('<u2' if w16i else 'u1'); W[:] = a[:, top*ni:].copy().view('<u2' if w16w else 'u1')
    else:
        look = np.frombuffer(lr, '<u4')
        for v in range(n):
            o, q = int(look[v]) >> 8, int(look[v]) & 255
            J[v, :q] = np.frombuffer(r, '<u2' if w16i else 'u1', q, o); W[v, :q] = np.frombuffer(r, '<u2' if w16w else 'u1', q, o+q*ni)
    return J, W / np.maximum(W.sum(1, keepdims=True), 1e-6)
def skeletal_buffers(c):
    c.u('BB'); size = c.u('B')
    if size not in (2, 4): raise Bad('index size')
    r, _ = c.bulk(size); idx = np.frombuffer(r, '<u4' if size == 4 else '<u2').astype('u4')
    pos = positions(c); nrm, uv = vertices(c, len(pos)); return dict(pos=pos, nrm=nrm, uv=uv, col=None, idx=idx, skin=skin_weights(c, len(pos)))
def skeletal_lod(k, e, b, p, nbones):
    c = Cur(b, p); g, cl = c.u('BB')
    if g > 7: raise Bad('strip flags')
    out, inl = c.flag(), c.flag(); req = c.array('<u2', 4096)
    if not len(req) or req.max() >= nbones: raise Bad('bones')
    if out: raise Bad('left out by the game')
    secs = []; n = c.count(40, 64); nxt = 0
    if not n: raise Bad('no sections')
    for _ in range(n):
        g, cl = c.u('BB'); m, first, tris = c.u('HII'); c.flag(); c.u('B'); c.flag(); c.flag(); base = c.u('I')
        if m >= 64 or first % 3: raise Bad('section')
        for _ in range(c.count(4, 16)): c.p += 64*c.count(64)           # cloth mapping: FMeshToMeshVertData
        bones = c.array('<u2', 4096); nv = c.u('i'); c.u('I'); c.u('h'); c.p += 20
        if not cl & 1: c.p += 4*c.count(4); c.p += 8*c.count(8)         # duplicated vertices
        c.flag()
        if len(bones) and bones.max() >= nbones: raise Bad('bone map')
        secs.append(dict(material=m, first=first, tris=tris, base=base, verts=nv, bones=bones))
    nxt = tiled(secs); c.array('<u2', 4096); c.u('I'); i = c.u('i')
    if not 0 <= i < len(k.bulk): raise Bad('bulk index')
    r = skeletal_buffers(Cur(k.payload(i, e)))
    if len(r['idx']) < nxt or (nxt and r['idx'][:nxt].max() >= len(r['pos'])): raise Bad('indices')
    J, W = r['skin']; J = J.copy()
    for s in secs:                                                        # section bone numbers -> skeleton bone numbers
        v = slice(s['base'], s['base']+s['verts']); bm = s['bones'].astype('i4'); J[v] = np.where(W[v] > 0, bm[np.minimum(J[v], len(bm)-1)], 0)
    return dict(r, skin=(J, W), sections=secs)

def bones(k, b, start=0):
    """reference skeleton: [(name, parent, quaternion, position, scale)]"""
    for p in range(start, len(b)-100):
        n = struct.unpack_from('<i', b, p)[0]
        if not 0 < n < 2000 or b[p+12:p+16] != b'\xff\xff\xff\xff': continue
        q = p + 4 + 12*n
        if q + 4 + 80*n > len(b) or struct.unpack_from('<i', b, q)[0] != n: continue
        I = [(k.fname(p+4+12*i+k._base), struct.unpack_from('<i', b, p+12+12*i)[0]) for i in range(n)]
        if any(x is None or not (-1 <= a < i) for i, (x, a) in enumerate(I)): continue
        T = [struct.unpack_from('<10d', b, q+4+80*i) for i in range(n)]
        if any(abs(sum(x*x for x in t[:4])-1) > .01 for t in T): continue
        return [(x, a, t[:4], t[4:7], t[7:]) for (x, a), t in zip(I, T)], q + 4 + 80*n
    return None, start
def slots(k, b, skeletal):
    """material slots: [(slot name, material package)]"""
    best = []
    for p in range(len(b)-40):
        n = struct.unpack_from('<i', b, p)[0]
        if not 0 < n < 64: continue
        q = p + 4; r = []
        try:
            for _ in range(n):
                m = struct.unpack_from('<i', b, q)[0]; nm = k.fname(q+4+k._base); q += 12
                if not (m < 0 and -m <= len(k.I)) or nm is None: raise Bad
                t = k.oi(k.I[-m-1]) or ''
                if not t.startswith(('/Game/', '/Engine/')): raise Bad
                if skeletal:
                    f = struct.unpack_from('<I', b, q)[0]; q += 4 + 8*f
                    if f > 1: raise Bad
                x, y = struct.unpack_from('<II', b, q); dens = struct.unpack_from('<4f', b, q+8); q += 24; o = struct.unpack_from('<i', b, q)[0]; q += 4
                if x > 1 or y > 1 or not all(0 <= z < 1e6 for z in dens) or o > 0 or -o > len(k.I): raise Bad
                r.append((nm, t))
        except (Bad, struct.error): continue
        if len(r) > len(best): best = r
    return best

def nanite(b, tris):
    """triangle count of the Nanite version, or None (end of FResources: root pages, position and normal precision, input triangles, vertices, clusters)"""
    for p in range(0, len(b)-32):
        if b[p+1:p+4] != b'\0\0\0': continue
        n, pp, np_, t, v, c, a = struct.unpack_from('<iiiIIII', b, p)
        if 0 < n < 5000 and -20 <= pp <= 40 and 4 <= np_ <= 16 and tris <= t < 1 << 26 and t//6 < v <= 3*t and t/128 <= c*1.01 and c <= t and a == 0: return t
def load(k, want=0):
    """-> dict(kind, lods found, chosen lod's arrays, slots, bones)"""
    e, c = k.main('SkeletalMesh', 'StaticMesh')
    if not e: return None
    b = k.data(e); k._base = k.H + e['off']; sk = c == 'SkeletalMesh'; B, p = bones(k, b) if sk else (None, 0)
    if sk and not B: raise SystemExit('skeleton not found in ' + k.path)
    lods = []; why = {}
    while p < len(b)-60:
        # cheap test first: strip flags, then a small count (static) or two booleans (skeletal)
        if b[p] <= 7 and (b[p+3:p+6] == b'\0\0\0'):
            try:
                l = skeletal_lod(k, e, b, p, len(B)) if sk else static_lod(k, e, b, p); lods.append(l)
                p += 60
                if len(lods) > want: break
            except (Bad, struct.error, ValueError) as x: why[str(x)] = p
        p += 1
    if not lods: raise SystemExit(f'no mesh data found in {k.path}; last reasons: {why}')
    i = min(want, len(lods)-1)
    return dict(lods[i], kind=c, lod=i, slots=slots(k, b, sk), bones=B, nanite=nanite(b, sum(s['tris'] for s in lods[0]['sections'])))
