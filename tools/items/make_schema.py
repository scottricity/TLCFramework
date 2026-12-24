"""Writes schema.txt: the fields of every item class of the game and of all structs inside them, read from the executable.
make_schema.py [exe]   Run again after a game update, then check with selftest.py."""
import sys, os
T = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, T); import tlcpaths; R = T + '/reflect/'; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schema.txt')
exe = sys.argv[1] if len(sys.argv) > 1 else tlcpaths.EXE
sys.argv = ['x', exe, 'NUL']; exec(open(R + 'classes.py').read().split("f=open(out,'w'")[0])
# all structs: where their description is, and the function that returns them
SP = {}; addr = {}
for n, va, vs, ro, rs in secs:
    if n not in ('.rdata', '.data'): continue
    cnt = min(rs, vs)//8; a = struct.unpack_from('<%dQ' % cnt, d, ro)
    for i in range(cnt-6):
        if not (isc(a[i]) and off(a[i+3] or 0) and not isc(a[i+3])): continue
        if a[i+1] and not isc(a[i+1]): continue
        c, sz = a[i+5] & 0xffff, a[i+5] >> 16 & 0xffff; nm = cs(a[i+3])
        if not nm or not re.fullmatch(r'\w+', nm) or c > 300 or (c and not (off(a[i+4]) and prop(Q(a[i+4])))) or (not c and a[i+4]): continue
        if a[i+2] and not isc(a[i+2]): continue
        addr[base+va+8*i] = nm; SP.setdefault(nm, (a[i+1], a[i+4], c))
def owner(fn):
    for t in leas(fn, 200) if isc(fn or 0) else []:
        if t in addr: return addr[t]
def extra(p):
    o = off(p); q = prop(p)
    if q[1] == 'Struct':
        for w in struct.unpack_from('<5Q', d, o+48):
            if isc(w):
                s = owner(w)
                if s: return s
    return ''
todo, done, text = [], set(), []
def fields(arr, n):
    r = []
    for i in range(n):
        p = Q(arr, i); q = prop(p); x = extra(p) if q else ''; r.append(f'    {q[1]} {q[0]} {q[3]:#x} {x}'.rstrip() if q else '    ? ? 0x0')
        if x and x not in done: done.add(x); todo.append(x)
    return r
name = {seen.get(x): x for x in res if seen.get(x)}
def parent(x): return seen.get(Q(res[x][1][3]))
def item(n):
    while n in name:
        if n == 'UVoyageBaseDataAsset': return True
        n = parent(name[n])
want = sorted(n for n in name if n and item(n))
for n in want:
    t, a, pk = res[name[n]]; np = pk >> 15 & 0x7ff; text.append(f'class {n[1:]} : {(parent(name[n]) or "U")[1:]}'); text += fields(a[5], np) if np and off(a[5] or 0) else []
while todo:
    n = todo.pop()
    if n not in SP: text.append(f'missing {n}'); continue
    sup, arr, c = SP[n]; s = owner(sup) if sup else None
    if s and s not in done: done.add(s); todo.append(s)
    text.append(f'struct {n} : {s or ""}'.rstrip()); text += fields(arr, c) if c else []
open(OUT, 'w', encoding='utf-8', newline='\n').write('\n'.join(text) + '\n'); print(len(want), 'classes', len(done), 'structs', [t for t in text if t.startswith('missing')])
