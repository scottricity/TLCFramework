"""BLAKE3 for large data: the same result as tools/sitclips/b3.py, with all 1024-byte chunks worked on at once (numpy)."""
import struct, numpy as np
from b3 import blake3 as small
IV = np.array([0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A, 0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19], 'u4'); PERM = [2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8]
def compress(cv, m, lo, hi, size, flags):
    """cv: 8 arrays, m: 16 arrays"""
    n = len(m[0]); full = lambda x: np.broadcast_to(np.asarray(x, 'u4'), (n,)).copy(); v = [*(c.copy() for c in cv), *(full(IV[i]) for i in range(4)), full(lo), full(hi), full(size), full(flags)]
    def rot(x, k): return (x >> np.uint32(k)) | (x << np.uint32(32-k))
    def g(a, b, c, d, x, y):
        v[a] = v[a]+v[b]+x; v[d] = rot(v[d] ^ v[a], 16); v[c] = v[c]+v[d]; v[b] = rot(v[b] ^ v[c], 12); v[a] = v[a]+v[b]+y; v[d] = rot(v[d] ^ v[a], 8); v[c] = v[c]+v[d]; v[b] = rot(v[b] ^ v[c], 7)
    for r in range(7):
        g(0, 4, 8, 12, m[0], m[1]); g(1, 5, 9, 13, m[2], m[3]); g(2, 6, 10, 14, m[4], m[5]); g(3, 7, 11, 15, m[6], m[7]); g(0, 5, 10, 15, m[8], m[9]); g(1, 6, 11, 12, m[10], m[11]); g(2, 7, 8, 13, m[12], m[13]); g(3, 4, 9, 14, m[14], m[15])
        m = [m[i] for i in PERM]
    return [v[i] ^ v[i+8] for i in range(8)]
def blake3(d):
    if len(d) <= 8192: return small(d)
    n = (len(d)+1023)//1024; last = len(d)-(n-1)*1024; a = np.zeros(n*256, '<u4'); a.view('u1')[:len(d)] = np.frombuffer(d, 'u1'); a = a.reshape(n, 16, 16); idx = np.arange(n, dtype='u8'); lo = (idx & 0xffffffff).astype('u4'); hi = (idx >> np.uint64(32)).astype('u4')
    cv = [np.full(n, x, 'u4') for x in IV]; ends = np.full(n, 15); ends[-1] = (last-1)//64
    for b in range(16):
        on = b <= ends; fl = np.where(ends == b, 2, 0)+(1 if b == 0 else 0); size = np.full(n, 64); size[-1] = min(64, max(0, last-64*b)); new = compress(cv, [a[:, b, i] for i in range(16)], lo, hi, size, fl); cv = [np.where(on, x, y) for x, y in zip(new, cv)]
    while len(cv[0]) > 1:                                                       # pairs, level by level; an odd one moves up
        k = len(cv[0]); h = k//2; up = compress([np.full(h, x, 'u4') for x in IV], [c[0:2*h:2] for c in cv]+[c[1:2*h:2] for c in cv], 0, 0, 64, 4 | (8 if k == 2 else 0)); cv = [np.concatenate([u, c[2*h:]]) for u, c in zip(up, cv)]
    return b''.join(struct.pack('<I', int(c[0])) for c in cv)
