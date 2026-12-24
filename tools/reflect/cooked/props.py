import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from zen import *
SUP={'VoyageWeaponDataStruct':'VoyageAbilityDataStruct'}
def sfields(n): return fold(ST[n])+(sfields(SUP[n]) if n in SUP else []) if n in ST else None
def header(b,p):
    i=0; r=[]
    while True:
        f=struct.unpack_from('<H',b,p)[0]; p+=2; i+=f&0x7f
        for k in range(f>>9): r.append((i,bool(f&0x80))); i+=1
        if f&0x100: break
    n=sum(z for _,z in r); bits=0
    if n:
        w=1 if n<=8 else 2 if n<=16 else 4*((n+31)//32); bits=int.from_bytes(b[p:p+w],'little'); p+=w
    k=0; out=[]
    for i,z in r:
        zero=False
        if z: zero=bool(bits>>k&1); k+=1
        out.append((i,zero))
    return out,p
class Stop(Exception): pass
BIN={'Vector':'<3d','Rotator':'<3d','Vector2D':'<2d','Quat':'<4d','LinearColor':'<4f','Color':'<4B','Guid':'<4I','IntPoint':'<2i'}
CSTRUCT={}  # (class,prop)->struct name, since classes.txt does not say
def val(k,b,p,ty,ex,inn,nm,own,box=False):
    if box and ty in('Enum','Byte'): ty='Name'
    f=lambda s: (struct.unpack_from(s,b,p),p+struct.calcsize(s))
    if ty in('Float',): v,q=f('<f'); return round(v[0],5),q
    if ty=='Double': v,q=f('<d'); return v[0],q
    if ty in('Int',): v,q=f('<i'); return v[0],q
    if ty in('UInt32',): v,q=f('<I'); return v[0],q
    if ty in('Byte','Enum','Bool','Int8'): return b[p],p+1
    if ty=='Name': v,q=f('<II'); return k.N[v[0]]+(f'_{v[1]-1}' if v[1] else ''),q
    if ty in('Object','Class','WeakObject','Interface'): v,q=f('<i'); return k.ref(v[0]),q
    if ty in('SoftObject','SoftClass'):
        v,q=f('<4I'); n=struct.unpack_from('<i',b,q)[0]; nm=lambda i,j: k.N[i]+(f'_{j-1}' if j else ''); return f'soft:{nm(v[0],v[1])}.{nm(v[2],v[3])}'+(':'+b[q+4:q+3+n].decode('latin1') if n else ''), q+4+max(n,0)
    if ty=='Str':
        n=struct.unpack_from('<i',b,p)[0]; return (b[p+4:p+4+n-1].decode('latin1'),p+4+n) if n>=0 else (b[p+4:p+4-2*n-2].decode('utf-16le'),p+4-2*n)
    if ty=='Text':
        fl,h=struct.unpack_from('<Ib',b,p); q=p+5
        if h==-1:
            c=struct.unpack_from('<I',b,q)[0]; q+=4
            if c: s,q=val(k,b,q,'Str','',[],'',''); return s,q
            return '',q
        if h==0:
            o=[]
            for _ in range(3): s,q=val(k,b,q,'Str','',[],'',''); o.append(s)
            return o,q
        if h==11: n,q=val(k,b,q,'Name','',[],'',''); s,q=val(k,b,q,'Str','',[],'',''); return (n,s),q
        raise Stop('text %d'%h)
    if ty in('Array','Set'):
        if ty=='Set': p+=4
        n=struct.unpack_from('<i',b,p)[0]; p+=4; o=[]
        for _ in range(n): v,p=val(k,b,p,inn[0][0],inn[0][2] or CSTRUCT.get(nm,''),[],nm,own,True); o.append(v)
        return o,p
    if ty=='Map':
        r,n=struct.unpack_from('<ii',b,p); p+=8; o={}
        for _ in range(n):
            a,p=val(k,b,p,inn[0][0],inn[0][2],[],nm,own,True); v,p=val(k,b,p,inn[1][0],inn[1][2] or CSTRUCT.get(nm,''),[],nm,own,True); o[str(a)]=v
        return o,p
    if ty=='Struct':
        sn=ex or CSTRUCT.get(nm,'?')
        if sn in BIN: v,q=f(BIN[sn]); return v,q
        if sn=='Transform': return tagged(k,b,p,[('Rotation','Struct','Quat',[]),('Translation','Struct','Vector',[]),('Scale3D','Struct','Vector',[])],sn)
        if sfields(sn) is None: raise Stop(f'struct {sn} for {nm}')
        return tagged(k,b,p,sfields(sn),sn)
    if ty=='?StructProperty' and nm=='UberGraphFrame': return 'x',p+2
    if ty=='InlineMulticastDelegate':
        n=struct.unpack_from('<i',b,p)[0]; return f'{n} bound',p+4+12*n
    raise Stop(f'{ty} {nm}')
def tagged(k,b,p,F,own,top=None):
    h,p=header(b,p); o=top if top is not None else {}
    for i,z in h:
        if i>=len(F): raise Stop(f'index {i} of {len(F)} in {own}')
        n,t,e,inn=F[i]
        if z: o[n]=0; continue
        try: o[n],p=val(k,b,p,t,e,inn,n,own)
        except Stop as x: o[n]='!! '+str(x); raise Stop(str(x)+' @'+b[p:p+80].hex(' '))
    return o,p
def soft(s,i):
    if not hasattr(s,'sp'):
        # soft object paths table sits right after the legacy header data; find it through the export payload's end
        s.sp=None
    return ''
Pkg.soft=soft
def bpfields(k,e):
    """own FProperties of a blueprint class export"""
    b=k.b; o=k.H+e['off']; return None
