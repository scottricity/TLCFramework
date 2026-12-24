"""Usage: classes.py exe outfile  -> dumps every native UCLASS with super, functions(params), properties."""
import struct,sys,re
exe,out=sys.argv[1:3]; d=open(exe,'rb').read()
pe=struct.unpack_from('<I',d,0x3c)[0]; ns=struct.unpack_from('<H',d,pe+6)[0]; os_=struct.unpack_from('<H',d,pe+20)[0]
base=struct.unpack_from('<Q',d,pe+48)[0]; secs=[]
for i in range(ns):
    o=pe+24+os_+i*40; secs.append((d[o:o+8].rstrip(b'\0').decode(),)+struct.unpack_from('<4I',d,o+8))
secs=[(n,va,vs,ro,rs) for n,vs,va,rs,ro in secs]
def off(v):
    r=v-base
    for n,va,vs,ro,rs in secs:
        if va<=r<va+rs: return r-va+ro
tx=[(base+va,base+va+vs) for n,va,vs,ro,rs in secs if n=='.text']
isc=lambda v: any(a<=v<b for a,b in tx)
def cs(v):
    o=off(v) if v else None
    if o is None: return None
    e=d.find(b'\0',o,o+200); s=d[o:e]
    return s.decode() if s and re.fullmatch(rb'[\x21-\x7e][\x20-\x7e]*',s) else None
WR=re.compile(rb'(?:[\x21-\x7e]\0){2,200}\0\0')
def ws(v):
    o=off(v) if v else None
    m=WR.match(d,o) if o else None
    return m.group()[:-2].decode('utf-16le') if m else None
def Q(v,i=0):
    o=off(v)
    return struct.unpack_from('<Q',d,o+i*8)[0] if o else 0
def leas(f,n=400):
    o=off(f); r=[]
    for i in range(n):
        if d[o+i] in(0x48,0x4c) and d[o+i+1]==0x8d and d[o+i+2]&0xc7==5: r.append(f+i+7+struct.unpack_from('<i',d,o+i+3)[0])
        if i>20 and d[o+i:o+i+4]==b'\xcc'*4: break
    return r
TY=['Byte','Int8','Int16','Int','Int64','UInt16','UInt32','UInt64','UnsizedInt','UnsizedUInt','Float','Double','Bool','SoftClass','WeakObject','LazyObject','SoftObject','Class','Object','Interface','Name','Str','Array','Map','Set','Struct','Delegate','InlineMulticastDelegate','SparseMulticastDelegate','Text','Enum','FieldPath','LWCReal','Optional','VerseValue','Utf8Str','AnsiStr','VCell']
def prop(p):
    n=cs(Q(p)); 
    if not n: return None
    o=off(p); fl,gen=struct.unpack_from('<QI',d,o+16); rest=struct.unpack_from('<HH',d,o+48)
    t=TY[gen&0x3f] if (gen&0x3f)<len(TY) else hex(gen)
    return n,t,fl,rest[1]
def plist(arr,n):
    r=[]
    for i in range(n):
        p=prop(Q(arr,i)); r.append(p or ('?','?',0,0))
    return r
def func(fn):
    for t in leas(fn):
        if off(t) is None: continue
        nm=cs(Q(t,2))
        if nm and isc(Q(t)) and not cs(t):
            o=off(t); np=struct.unpack_from('<H',d,o+32)[0]; ps=plist(Q(t,3),np) if np<64 and Q(t,3) else []
            return nm,[x for x in ps if x[0]!='?']
    return None
seen={}; res={}
for n,va,vs,ro,rs in secs:
    if n not in('.rdata','.data'): continue
    cnt=min(rs,vs)//8; a=struct.unpack_from('<%dQ'%cnt,d,ro)
    for i in range(cnt-12):
        x=a[i]
        if not(tx[0][0]<=x<tx[0][1]) : continue
        w=ws(a[i+1])  # UE5.8 registration info: {Z_Construct, L"UName", info, hash}
        if w and re.fullmatch(r'[UAI][A-Z]\w+',w): seen[x]=w
        pk=a[i+7]&0xffffffff
        if off(a[i+3]) and isc(Q(a[i+3])) and (pk&15) in(1,2,3) and (a[i+2]) : res.setdefault(x,(base+va+i*8,a[i:i+8],pk))
print('named',len(seen),'params',len(res))
f=open(out,'w',encoding='utf-8')
def inner(x): return res.get(x)
for x,(t,a,pk) in sorted(res.items(),key=lambda k:seen.get(k[0],'~')):
    nf,np=(pk>>4)&0x7ff,(pk>>15)&0x7ff
    sup=Q(a[3]); sup=seen.get(sup) or hex(sup)
    nm=seen.get(x) or hex(x)
    if nm.startswith('0x') and not(nf or np): continue
    f.write(f'\nclass {nm} : {sup}  [{cs(a[1]) or ""}]\n')
    if nf and a[4] and off(a[4]):
        for i in range(nf):
            c,s=Q(a[4],i*2),cs(Q(a[4],i*2+1))
            if not isc(c): break
            fn=func(c); ps=fn[1] if fn else []
            f.write('  fn %s(%s)\n'%(s,', '.join(('out ' if p[2]&0x100 else '')+('ret ' if p[2]&0x400 else '')+p[1]+' '+p[0] for p in ps)))
    if np and a[5] and off(a[5]):
        for p in plist(a[5],np): f.write('  %s %s%s\n'%(p[1],p[0],'' if not p[3] else ' @0x%x'%p[3]))
