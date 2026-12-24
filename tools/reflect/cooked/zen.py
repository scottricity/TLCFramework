import struct,sys,os,ctypes,re
S=os.path.dirname(os.path.abspath(__file__)).replace('\\','/')+'/'; sys.path.insert(0,os.path.dirname(os.path.dirname(S[:-1]))); import tlcpaths
P=tlcpaths.PAKS
oo=ctypes.WinDLL(tlcpaths.OODLE).OodleLZ_Decompress; oo.restype=ctypes.c_ssize_t
oo.argtypes=[ctypes.c_char_p,ctypes.c_ssize_t,ctypes.c_void_p,ctypes.c_ssize_t]+[ctypes.c_int]*3+[ctypes.c_void_p,ctypes.c_ssize_t]+[ctypes.c_void_p]*3+[ctypes.c_ssize_t,ctypes.c_int]
def toc_chunks(name):
    d=open(P+name+'.utoc','rb').read(); hs,ec,cb,cbs,mc,mnl,bs,dirsz,parts=struct.unpack_from('<9I',d,20)
    ph=struct.unpack_from('<I',d,84)[0]; nph=struct.unpack_from('<I',d,96)[0]; ol=hs+ec*12; cbo=ol+ec*10+ph*4+nph*4; u=open(P+name+'.ucas','rb')
    for e in range(ec):
        x=d[ol+e*10:ol+e*10+10]; o=int.from_bytes(x[:5],'big'); l=int.from_bytes(x[5:],'big'); r=b''
        for b in range(o//bs,(o+l-1)//bs+1):
            y=d[cbo+b*12:cbo+b*12+12]; bo=int.from_bytes(y[:5],'little'); c=int.from_bytes(y[5:8],'little'); us=int.from_bytes(y[8:11],'little'); u.seek(bo); raw=u.read(c)
            if y[11]:
                buf=ctypes.create_string_buffer(us+64); assert oo(raw,c,buf,us,1,0,0,None,0,None,None,None,0,3)==us; raw=buf.raw[:us]
            r+=raw
        yield d[hs+e*12:hs+e*12+12],r[:l]
def batch(b,p):
    n,nb=struct.unpack_from('<II',b,p); p+=8
    if not n: return [],p
    p+=8+8*n; H=[struct.unpack_from('>H',b,p+2*i)[0] for i in range(n)]; p+=2*n; out=[]
    for h in H:
        l=h&0x7fff
        if h&0x8000: p+=p&1; out.append(b[p:p+2*l].decode('utf-16le')); p+=2*l
        else: out.append(b[p:p+l].decode('latin1')); p+=l
    return out,p
def script():
    c=S+'script.txt'
    if not os.path.exists(c):
        for cid,r in toc_chunks('global'):
            if cid[11]==5 or len(r)>1000000:
                N,p=batch(r,0); n=struct.unpack_from('<i',r,p)[0]; p+=4; E={}
                for i in range(n):
                    a,num,g,o,cdo=struct.unpack_from('<IIQQQ',r,p+32*i); E[g]=(N[a&0x3fffffff]+(f'_{num-1}' if num else ''),o)
                def path(g):
                    q=[]
                    while g in E: q.append(E[g][0]); g=E[g][1]
                    return '/'.join(reversed(q))
                open(c,'w',encoding='utf-8').write('\n'.join(f'{g:x}\t{path(g)}' for g in E)); break
    return {int(l.split('\t')[0],16):l.rstrip('\n').split('\t')[1] for l in open(c,encoding='utf-8')}
SC=script()
def schema_files():
    T=open(tlcpaths.classes(),encoding='utf-8').read(); C={}
    for m in re.finditer(r'\nclass (\w+) : (\S+).*\n((?:  .*\n)*)',T): C[m.group(1)[1:]]=(m.group(2)[1:],[l.split() for l in m.group(3).splitlines() if not l.startswith('  fn ')])
    ST={}; cur=None
    for l in open(S+'structs.txt',encoding='utf-8'):
        if l.startswith('struct '): cur=[]; ST[l.split()[1]]=cur
        elif l.startswith('enum '): cur=None
        elif cur is not None: cur.append(l.split())
    return C,ST
C,ST=schema_files()
def fold(L):
    """raw field lines -> [(name,type,[inner types])] ; inner/key entries precede their container"""
    out=[]; i=0
    isI=lambda x:len(x)<3 or x[2] in('0x1','0x0') and False
    pend=[]
    for x in L:
        ty,nm=x[0],x[1]; ex=x[3] if len(x)>3 else ''
        if ty in('Array','Set'): k=[pend.pop()] if pend and pend[-1][1]==nm else []; k=k and k; 
        if ty in('Array','Set'):
            while pend and (pend[-1][1]==nm or pend[-1][1]=='UnderlyingType'): pend.pop()
            out+=[(n,t,e,k2) for t,n,e,k2 in pend if n!='UnderlyingType']; pend=[]; out.append((nm,ty,ex,k)); continue
        if ty=='Map':
            v=[q for q in pend if q[1]==nm][-1:]; ky=[q for q in pend if q[1]==nm+'_Key'][-1:]
            pend=[q for q in pend if q[1] not in(nm,nm+'_Key')]
            out+=[(n,t,e,k2) for t,n,e,k2 in pend if n!='UnderlyingType']; pend=[]; out.append((nm,ty,ex,ky+v)); continue
        pend.append((ty,nm,ex,[]))
    out+=[(n,t,e,k2) for t,n,e,k2 in pend if n!='UnderlyingType']
    return out
def cls(n):
    if n not in C: return []
    sup,L=C[n]; return fold(L)+cls(sup)
class Pkg:
    def __init__(s,f):
        b=s.b=open(f,'rb').read(); s.f=f
        v,s.H,nm,nn,fl,chs,s.hash,s.imp,s.exp,s.eb,s.dh,s.de,s.pn=struct.unpack_from('<IIIIII7i',b,0)
        p=52
        for q in(52,60,56,64):
            try:
                n,nb=struct.unpack_from('<II',b,q)
                if 0<n<20000 and struct.unpack_from('<Q',b,q+8)[0]==0xC1640000: p=q; break
            except Exception: pass
        s.N,_=batch(b,p); s.name=s.N[nm&0x3fffffff]
        s.I=[struct.unpack_from('<Q',b,s.imp+8*i)[0] for i in range((s.exp-s.imp)//8)]
        s.pk=[]
        if s.pn>0 and s.pn<s.H:
            s.pk,p=batch(b,s.pn); nums=[struct.unpack_from('<i',b,p+4*i)[0] for i in range(len(s.pk))]; s.pk=[a+(f'_{n-1}' if n else '') for a,n in zip(s.pk,nums)]
        s.E=[]
        for o in range(s.exp,s.eb-71,72):
            so,sz,n1,n2,ou,cl,su,te,h,of,ff=struct.unpack_from('<QQIIQQQQQIB',b,o); s.E.append(dict(off=so-chs if so>=chs else so,size=sz,name=s.N[n1&0x3fffffff]+(f'_{n2-1}' if n2 else ''),outer=ou,cls=cl,sup=su,tmpl=te))
        s.chs=chs
    def oi(s,x):
        if x==0xffffffffffffffff: return None
        t=x>>62
        if t==0: return s.E[x]['name'] if x<len(s.E) else f'?e{x}'
        if t==1: return SC.get(x,hex(x))
        i=(x&0x3fffffffffffffff)>>32; return s.pk[i] if i<len(s.pk) else f'pkg{i}'
    def ref(s,i): return None if i==0 else (f'@{s.E[i-1]["name"]}' if i>0 and i<=len(s.E) else s.oi(s.I[-i-1]) if i<0 and -i<=len(s.I) else f'??{i}')
