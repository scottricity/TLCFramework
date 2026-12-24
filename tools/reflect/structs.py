"""Usage: structs.py <exe> <name regex> -> native USTRUCT fields and UENUM values whose name matches (classes.py only covers classes)."""
import sys; exe,rx=sys.argv[1:3]
src=open(__file__.replace('structs.py','classes.py')).read().split("seen={}; res={}")[0]
sys.argv=['x',exe,'NUL']; exec(src)
def va_of(i):
    for n,va,vs,ro,rs in secs:
        if ro<=i<ro+rs: return base+i-ro+va
want={}
for m in re.finditer(rb'\0([A-Za-z_]\w{2,80})(?=\0)',d):
    s=m.group(1).decode()
    if re.fullmatch(rx,s): want[va_of(m.start(1))]=s
want.pop(None,None); done=set()
def inner(p):  # struct / enum / class a property points at
    for t in leas(Q(p)) if isc(Q(p) or 0) else []: pass
for n,va,vs,ro,rs in secs:
    if n not in('.rdata','.data'): continue
    cnt=min(rs,vs)//8; a=struct.unpack_from('<%dQ'%cnt,d,ro)
    for i,x in enumerate(a):
        if x not in want or i<3 or i+4>=cnt: continue
        nm=want[x]
        # enum: name, cpp type, enumerators, flags/count
        if cs(a[i+1])==nm or (cs(a[i+1]) or '').split('::')[-1]==nm:
            c=(a[i+3]>>32)&0xffff; e=a[i+2]
            if 0<c<200 and off(e) and cs(Q(e)) and ('E',nm) not in done:
                done.add(('E',nm)); print('enum',nm); [print('   ',struct.unpack('<q',struct.pack('<Q',Q(e,k*2+1)))[0],cs(Q(e,k*2))) for k in range(c)]
        # struct: outer, super, ops, name, props, count/size
        c=a[i+2]&0xffff; sz=(a[i+2]>>16)&0xffff
        if isc(a[i-3]) and 0<c<200 and off(a[i+1]) and prop(Q(a[i+1])) and ('S',nm) not in done:
            done.add(('S',nm)); print('struct',nm,'size',hex(sz))
            for k in range(c):
                p=Q(a[i+1],k); q=prop(p); o=off(p); extra=''
                if q and q[1] in('Struct','Enum','Byte','Object','SoftObject','Class','SoftClass') :
                    for w in struct.unpack_from('<6Q',d,o+48):
                        if isc(w):
                            for t in leas(w,200):
                                for s in (cs(Q(t,3)) if off(t) and isc(Q(t)or 0) else None, cs(Q(t,2)) if off(t) and isc(Q(t) or 0) else None, ws(t)):
                                    if s and not extra: extra=s
                print('   ',q and q[1],q and q[0],q and hex(q[3]),extra)
