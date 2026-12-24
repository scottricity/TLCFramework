"""Usage: sigs.py <exe> <class regex> [function regex] -> functions of the matching native classes with the class, struct or enum
behind every object, class, struct and enum parameter (classes.py only says "Object"). UE4SS does not check these types and the game
crashes on a wrong one, so look here before calling a game function from Lua."""
import sys
exe,crx=sys.argv[1:3]; frx=sys.argv[3] if len(sys.argv)>3 else '.*'
src=open(__file__.replace('sigs.py','classes.py')).read().split("print('named'")[0]
sys.argv=['x',exe,'NUL']; exec(src)
def follow(w,depth=0):
    """Names reachable from a Z_Construct / NoRegister function: registration structs, wide class names, or one jump further."""
    o=off(w); out=[]
    if o is None: return out
    for t in leas(w,200):
        if off(t) is None: continue
        for s in (cs(Q(t,3)) if isc(Q(t) or 0) else None, cs(Q(t,2)) if isc(Q(t) or 0) else None, ws(t)):
            if s and s not in out: out.append(s)
    if w in seen and seen[w] not in out: out.insert(0,seen[w])
    if not out and depth<2:
        for i in range(0,60):
            if d[o+i] in(0xe8,0xe9):
                tgt=w+i+5+struct.unpack_from('<i',d,o+i+1)[0]
                if isc(tgt): out+=follow(tgt,depth+1)
                if out: break
    return out
def kind(p):
    q=prop(p)
    if not q: return None
    o=off(p); extra=''
    if q[1] in('Struct','Enum','Byte','Object','SoftObject','Class','SoftClass','WeakObject','Interface'):
        for w in struct.unpack_from('<6Q',d,o+48):
            if isc(w):
                n=follow(w)
                if n: extra=n[0]; break
    return q,extra
def sig(fn):
    for t in leas(fn):
        if off(t) is None: continue
        nm=cs(Q(t,2))
        if nm and isc(Q(t)) and not cs(t):
            o=off(t); np=struct.unpack_from('<H',d,o+32)[0]
            if not(np<64 and Q(t,3)): return []
            return [kind(Q(Q(t,3),i)) for i in range(np)]
    return []
for x,(t,a,pk) in sorted(res.items(),key=lambda k:seen.get(k[0],'~')):
    nm=seen.get(x)
    if not nm or not re.fullmatch(crx,nm): continue
    nf=(pk>>4)&0x7ff
    print('class',nm,':',seen.get(Q(a[3])) or hex(Q(a[3])))
    if nf and a[4] and off(a[4]):
        for i in range(nf):
            c,s=Q(a[4],i*2),cs(Q(a[4],i*2+1))
            if not isc(c): break
            if not re.fullmatch(frx,s or ''): continue
            ps=[k for k in sig(c) if k]
            print('  fn %s(%s)'%(s,', '.join(('out ' if q[2]&0x100 else '')+('ret ' if q[2]&0x400 else '')+q[1]+(':'+e if e else '')+' '+q[0] for q,e in ps)))
