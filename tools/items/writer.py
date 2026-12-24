"""Writes packages into a .utoc/.ucas/.pak trio the game mounts next to its own. Checksums and header as in tools/sitclips/build.py."""
import struct, os, sys, ctypes
T = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [T + '/sitclips', T + '/export']
import container
from container import C             # the game's containers, read only (tools/sitclips/container.py)
from city import package_id
from b3fast import blake3
BS = 0x40000; X = 0xffffffff
def text(s): return struct.pack('<i', len(s)+1) + s.encode() + b'\0'
def folder_list(paths):
    """directory index: so tools can show what is inside"""
    names, D, F = [], [[X, X, X, X]], []; nm = lambda t: names.index(t) if t in names else names.append(t) or len(names)-1
    for i, p in paths:
        at = 0; *folders, file = p.split('/')
        for f in folders:
            c, last = D[at][1], None
            while c != X and names[D[c][0]] != f: last, c = c, D[c][2]
            if c == X:
                c = len(D); D.append([nm(f), X, X, X])
                if last is None: D[at][1] = c
                else: D[last][2] = c
            at = c
        F.append((nm(file), D[at][3], i)); D[at][3] = len(F)-1
    return text('../../../') + struct.pack('<I', len(D)) + b''.join(struct.pack('<4I', *x) for x in D) + struct.pack('<I', len(F)) + b''.join(struct.pack('<3I', *x) for x in F) + struct.pack('<I', len(names)) + b''.join(text(n) for n in names)
def squeeze(b):
    """one block the way the game's own archive has it (Oodle, Kraken), or None if that does not make it smaller"""
    f = ctypes.WinDLL(container.DLL).OodleLZ_Compress; f.restype = ctypes.c_ssize_t; f.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_ssize_t, ctypes.c_void_p, ctypes.c_int] + [ctypes.c_void_p]*4 + [ctypes.c_ssize_t]
    buf = ctypes.create_string_buffer(len(b) + 1024); n = f(8, b, len(b), buf, 4, None, None, None, None, 0)
    if not 0 < n < len(b)*.95: return None
    back = ctypes.create_string_buffer(len(b) + 64)
    if container.oo(buf.raw[:n], n, back, len(b), 1, 0, 0, None, 0, None, None, None, 0, 3) != len(b) or back.raw[:len(b)] != b: raise RuntimeError('Oodle did not give back what was compressed')
    return buf.raw[:n]
def write(out, packages, compress=False):
    """out: path without extension; packages: {'/Game/...': (bytes, ids of the packages it needs[, dict(shaders=[8-byte ids], bulk=bytes of its .ubulk)])}"""
    order = sorted(packages, key=package_id); cid = package_id(os.path.basename(out)); st = imp = b''; more = {p: packages[p][2] if len(packages[p]) > 2 else {} for p in order}
    for k, p in enumerate(order):
        # both lists: how many, and how far from the place where this is noted (the second pair stands 8 bytes later)
        need = packages[p][1]; sh = more[p].get('shaders') or []; at = 16*(len(order)-k) + len(imp); st += struct.pack('<4I', len(need), at if need else 0, len(sh), at + 8*len(need) - 8 if sh else 0)
        imp += struct.pack(f'<{len(need)}Q', *need) + b''.join(sh)
    st += imp
    head = struct.pack('<4sIQI', b'nCoI', 5, cid, len(order)) + b''.join(struct.pack('<Q', package_id(p)) for p in order) + struct.pack('<I', len(st)) + st + b'\0'*20
    head += struct.pack('<qq', len(head)+16, 4) + b'\0'*4
    opt = C('pakchunk0optional-Windows'); oh = opt.read(next(i for i, c in enumerate(opt.ids) if c[11] == 6))      # its header chunk, wherever it stands: a game update may put files before it
    assert oh == struct.pack('<4sI', b'nCoI', 5) + oh[8:16] + b'\0'*28 + struct.pack('<qq', 60, 4) + b'\0'*4, 'the game\'s container header changed'
    chunks = [(struct.pack('<Q', package_id(p)) + b'\0\0\0\1', packages[p][0]) for p in order] + [(struct.pack('<Q', package_id(p)) + b'\0\0\0\2', more[p]['bulk']) for p in order if more[p].get('bulk')] + [(struct.pack('<Q', cid) + b'\0\0\0\6', head)]
    cas = bytearray(); blocks = ol = meta = b''; nb = 0
    for _, d in chunks:
        ol += (nb*BS).to_bytes(5, 'big') + len(d).to_bytes(5, 'big')
        for o in range(0, len(d), BS):
            b = d[o:o+BS]; z = squeeze(b) if compress else None; cas += b'\0'*(-len(cas) % 16)
            blocks += len(cas).to_bytes(5, 'little') + len(z or b).to_bytes(3, 'little') + len(b).to_bytes(3, 'little') + (b'\1' if z else b'\0'); cas += z or b; nb += 1
        meta += blake3(d)[:20] + b'\0'*4
    dr = folder_list([(i, 'Voyage/Content/' + p[6:] + e) for i, (p, e) in enumerate([(p, '.uasset') for p in order] + [(p, '.ubulk') for p in order if more[p].get('bulk')])])
    toc = bytearray(opt.d[:144]); struct.pack_into('<9I', toc, 20, 144, len(chunks), nb, 12, int(compress), 32, BS, len(dr), 1); struct.pack_into('<Q', toc, 56, cid); toc[64:80] = b'\0'*16; toc[80] = 9 if compress else 8
    struct.pack_into('<I', toc, 84, 0); struct.pack_into('<I', toc, 96, 0)
    open(out + '.utoc', 'wb').write(bytes(toc) + b''.join(c for c, _ in chunks) + ol + blocks + (b'Oodle'.ljust(32, b'\0') if compress else b'') + dr + meta); open(out + '.ucas', 'wb').write(cas)
    open(out + '.pak', 'wb').write(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'empty.pak'), 'rb').read())      # Unreal only looks for a .utoc next to a .pak
