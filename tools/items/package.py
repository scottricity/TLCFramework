"""Copies one of the game's cooked items under a new name, with some of its values changed. Works on the stored package itself, so a copy
keeps everything the original does, whatever its class. Only reads the game. Used by build.py."""
import os, sys, struct, io, contextlib
T = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\', '/') + '/'
sys.path[:0] = [T + 'export', T + 'sitclips']
import archive
from archive import Package, LOWER, read
with contextlib.redirect_stdout(io.StringIO()):
    a, sys.argv = sys.argv, sys.argv[:1]; import da; sys.argv = a           # da.py knows which struct some fields hold
import props, zen
from city import package_id, name_hash
from zen import cls, batch

class Problem(Exception): pass
def load_schema():
    """schema.txt (make_schema.py) replaces the hand-made tables of the reader"""
    cur = None
    for l in open(T + 'items/schema.txt', encoding='utf-8'):
        w = l.split()
        if l[0] != ' ':
            cur = []; sup = w[3] if len(w) > 3 else ''
            if w[0] == 'class': zen.C[w[1]] = (sup, cur)
            else:
                zen.ST[w[1]] = cur; props.SUP.pop(w[1], None)
                if sup: props.SUP[w[1]] = sup
        else: cur.append(w)
load_schema()
def split(n):
    """engine names keep a trailing _<number> apart -> (text, number + 1 or 0)"""
    a, _, d = n.rpartition('_')
    return (a, int(d)+1) if a and d.isdigit() and (d == '0' or d[0] != '0') and len(d) < 10 else (n, 0)
def name_batch(names):
    if not names: return struct.pack('<I', 0)
    raw = [(n.encode('latin1'), 0) if all(ord(c) < 128 for c in n) else (n.encode('utf-16le'), 1) for n in names]
    lows = [n.lower().encode('latin1' if not w else 'utf-16le') for n, (r, w) in zip(names, raw)]
    from city import city64
    out = struct.pack('<IIQ', len(names), sum(len(r) for r, _ in raw), 0xC1640000) + b''.join(struct.pack('<Q', city64(l)) for l in lows)
    out += b''.join(struct.pack('>H', (len(r)//2 | 0x8000) if w else len(r)) for r, w in raw); return out + b''.join(r for r, _ in raw)

def game_path(name):
    """full path of a game asset from its name or path"""
    if '/' in name: return name.removeprefix('/Game/').split('.')[0]
    hit = [k[:-7] for k in archive.FILES if k.endswith('/' + name + '.uasset')] or [v[:-7] for l, v in LOWER.items() if l.endswith('/' + name.lower() + '.uasset')]
    if len(hit) != 1: raise Problem(f'"{name}" ' + ('is not in the game' if not hit else 'exists several times: ' + ', '.join(hit)))
    return hit[0]

class Item:
    """the item stored in a game package, taken apart"""
    def __init__(s, path):
        k = s.k = Package(path); b = k.b; s.old = k.path.rsplit('/', 1)[-1]
        s.e = next((e for e in k.E if e['name'] == s.old), None)
        s.cls = (k.oi(s.e['cls']) or '') if s.e else ''
        if not s.cls.startswith('/Script/'): raise Problem(path + ' is not a data asset')
        s.cls = s.cls.split('/')[-1]; s.F = cls(s.cls)
        if not s.F: raise Problem('unknown class ' + s.cls)
        o = k.H + s.e['off']; end = o + s.e['size']; h, p = props.header(b, o); s.V = {}
        for i, zero in h:
            if i >= len(s.F): raise Problem(f'field {i} of {len(s.F)} in {s.cls}')
            n, t, x, inner = s.F[i]; q = p
            if not zero:
                try: _, q = props.val(k, b, p, t, x, inner, n, s.cls)
                except props.Stop as err: raise Problem(f'{s.cls}.{n}: {err}'.split(' @')[0][:160])
                except (struct.error, IndexError, UnicodeDecodeError): raise Problem(f'{s.cls}.{n} could not be read')
                if q > end: raise Problem(f'{s.cls}.{n} runs past the end')
            s.V[i] = (zero, b[p:q]); p = q
        s.tail = b[p:end]; s.names = list(k.N); s.imports = list(k.I); s.pk = list(k.pk)
        s.hashes = [struct.unpack_from('<Q', b, k.hash + 8*i)[0] for i in range((k.imp - k.hash)//8)]; s.new_imports = []
        s.dep = [list(struct.unpack_from('<i4I', b, k.dh + 20*i)) for i in range((k.de - k.dh)//20)]
        s.ent = list(struct.unpack_from(f'<{(k.pn - k.de)//4}i', b, k.de))
    def field(s, name):
        for i, f in enumerate(s.F):
            if f[0].lower() == name.lower(): return i, f
        raise Problem(f'{s.cls} has no field "{name}"')
    def value(s, name):
        i, f = s.field(name)
        if i not in s.V: return None
        return 0 if s.V[i][0] else props.val(s.k, s.V[i][1], 0, f[1], f[2], f[3], f[0], s.cls)[0]
    def name(s, text):
        t, n = split(text)
        if t not in s.names: s.names.append(t)
        return struct.pack('<II', s.names.index(t), n)
    def ref(s, path):
        """a reference to another asset, /Game/... -> its number in this package"""
        if path is None: return struct.pack('<i', 0)
        path = '/Game/' + path.removeprefix('/Game/').split('.')[0]; h = package_id(path.rsplit('/', 1)[-1])
        if path not in s.pk: s.pk.append(path)
        if h not in s.hashes: s.hashes.append(h)
        x = 2 << 62 | s.pk.index(path) << 32 | s.hashes.index(h)
        if x not in s.imports: s.imports.append(x); s.new_imports.append(len(s.imports)-1)
        return struct.pack('<i', -s.imports.index(x)-1)
    def text(s, t):
        if any(ord(c) > 255 for c in t): r = t.encode('utf-16le') + b'\0\0'; r = struct.pack('<i', -len(r)//2) + r
        elif all(ord(c) < 128 for c in t): r = struct.pack('<i', len(t)+1) + t.encode() + b'\0'
        else: r = t.encode('utf-16le') + b'\0\0'; r = struct.pack('<i', -(len(r)//2)) + r
        return r
    def soft(s, path):
        pkg, _, obj = path.partition('.'); pkg = pkg if pkg.startswith('/') else '/Game/' + pkg
        return s.name(pkg) + s.name(obj or pkg.rsplit('/', 1)[-1]) + struct.pack('<i', 0)
    def put(s, name, v):
        """changes one field; v is a plain JSON value"""
        i, (n, t, x, inner) = s.field(name)
        if t in ('Float',): r = struct.pack('<f', v)
        elif t == 'Double': r = struct.pack('<d', v)
        elif t in ('Int', 'UInt32'): r = struct.pack('<i', int(v))
        elif t in ('Bool', 'Byte', 'Enum', 'Int8'): r = struct.pack('<B', int(v) & 255)
        elif t == 'Name': r = s.name(v)
        elif t in ('Object', 'Class'): r = s.ref(v and (v if '/' in v else game_path(v)))
        elif t in ('SoftObject', 'SoftClass'): r = s.soft(v)
        elif t == 'Str': r = s.text(v)
        elif t == 'Text': r = struct.pack('<IbI', 0, -1, 1) + s.text(v)
        elif n == 'Components': r = struct.pack('<ii', 0, len(v)) + b''.join(s.ref(a if '/' in a else game_path(a)) + struct.pack('<i', int(c)) for a, c in v.items())
        elif n == 'DropVariations': r = struct.pack('<i', len(v)) + b''.join(struct.pack('<H', 0x300) + s.soft(m) for m in v)
        else: raise Problem(f'{n} is a {t}; only single values, Components and DropVariations can be changed')
        s.V[i] = (False, r)
    def drop(s, name): s.V.pop(s.field(name)[0], None)               # back to the game's default
    def properties(s):
        idx = sorted(s.V); runs = []
        for i in idx:
            if runs and runs[-1][-1] == i-1 and len(runs[-1]) < 127: runs[-1].append(i)
            else: runs.append([i])
        out = b''; bits = 0; n = 0; at = 0; fr = []
        for r in runs:
            skip = r[0] - at
            while skip > 127: fr.append((127, 0, False)); skip -= 127
            z = any(s.V[i][0] for i in r); fr.append((skip, len(r), z)); at = r[-1]+1
            if z:
                for i in r: bits |= int(s.V[i][0]) << n; n += 1
        fr = fr or [(0, 0, False)]
        for j, (skip, c, z) in enumerate(fr): out += struct.pack('<H', skip | z << 7 | (j == len(fr)-1) << 8 | c << 9)
        if n: out += bits.to_bytes(1 if n <= 8 else 2 if n <= 16 else 4*((n+31)//32), 'little')
        return out + b''.join(v for i in idx for v in (s.V[i][1],))
    def write(s, package=None):
        """-> (bytes of the new package, ids of the packages it needs)"""
        k = s.k; b = k.b; names = list(s.names); old = '/Game/' + k.path; me = k.E.index(s.e)
        new = package or old; short = new.rsplit('/', 1)[-1]; own, num = split(short); pkg, pnum = split(new)
        oi, oni = struct.unpack_from('<II', b, 8)
        o = k.exp + 72*me; ni, nn = struct.unpack_from('<II', b, o+16)
        if package:
            for i, t in ((oi & 0x3fffffff, pkg), (ni & 0x3fffffff, own)): names[i] = t
            oni, nn = pnum, num
        body = []
        for i, e in enumerate(k.E): body.append(s.properties() + s.tail if i == me else b[k.H+e['off']:k.H+e['off']+e['size']])
        for x in s.new_imports:                                        # must exist before our item is read
            s.ent.insert(s.dep[me][0] + sum(s.dep[me][1:4]), -x-1); s.dep[me][3] += 1
            for d in s.dep:
                if d is not s.dep[me] and d[0] > s.dep[me][0]: d[0] += 1
        s.new_imports = []
        B = next(q for q in (52, 60) if struct.unpack_from('<Q', b, q+8)[0] == 0xC1640000)   # 60: two offsets for script cells in between
        head = name_batch(names); _, p = batch(b, B); pad = -(B + len(head) + 8) % 8
        bulk = b[p + 8 + struct.unpack_from('<Q', b, p)[0]:k.hash]
        h = head + struct.pack('<Q', pad) + b'\0'*pad + bulk; off = [B + len(h)]
        def add(x): nonlocal h; h += x; off.append(B + len(h))
        add(b''.join(struct.pack('<Q', x) for x in s.hashes)); add(b''.join(struct.pack('<Q', x) for x in s.imports))
        ex = bytearray(b[k.exp:k.eb]); at = 0
        for i in range(len(k.E)):
            struct.pack_into('<QQ', ex, 72*i, at, len(body[i])); at += len(body[i])
        if package: struct.pack_into('<I', ex, 72*me+20, nn); struct.pack_into('<Q', ex, 72*me+56, package_id(short))
        add(bytes(ex)); add(b[k.eb:k.dh]); add(b''.join(struct.pack('<i4I', *x) for x in s.dep)); add(struct.pack(f'<{len(s.ent)}i', *s.ent))
        sp = [split(x) for x in s.pk]; tail = name_batch([x for x, _ in sp])
        h += tail + b''.join(struct.pack('<i', n) for _, n in sp) if sp else b[k.pn:k.H]
        H = B + len(h); sm = struct.pack('<IIIIII7i', *struct.unpack_from('<I', b, 0), H, oi, oni, *struct.unpack_from('<II', b, 16), *off[:7])
        if B == 60: assert struct.unpack_from('<2i', b, 52) == (k.eb, k.eb), 'script cells are not supported'; sm += struct.pack('<2i', off[3], off[3])
        return sm + h + b''.join(body) + b[k.H + sum(e['size'] for e in k.E):], [package_id(x) for x in s.pk]
