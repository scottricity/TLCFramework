"""Usage: unpack.py <oo2core dll> <utoc> <outdir> <regex> -> extracts matching raw (zen) packages. Read-only on the game."""
import struct,sys,re,os,ctypes
dll,utoc,out,rx=sys.argv[1:5]
oo=ctypes.WinDLL(dll).OodleLZ_Decompress; oo.restype=ctypes.c_ssize_t
oo.argtypes=[ctypes.c_char_p,ctypes.c_ssize_t,ctypes.c_void_p,ctypes.c_ssize_t]+[ctypes.c_int]*3+[ctypes.c_void_p,ctypes.c_ssize_t]+[ctypes.c_void_p]*3+[ctypes.c_ssize_t,ctypes.c_int]
d=open(utoc,'rb').read()
hs,ec,cb,cbs,mc,mnl,bs,dirsz,parts=struct.unpack_from('<9I',d,20)
ph=struct.unpack_from('<I',d,84)[0]; nph=struct.unpack_from('<I',d,96)[0]
ol=hs+ec*12; cbo=ol+ec*10+ph*4+nph*4; p=cbo+cb*12+mc*mnl
def s():
    global p
    n=struct.unpack_from('<i',d,p)[0]; p+=4
    if n>=0: r=d[p:p+max(n-1,0)].decode('latin1'); p+=n
    else: r=d[p:p-2*n-2].decode('utf-16le'); p+=-2*n
    return r
def arr(f):
    global p
    n=struct.unpack_from('<I',d,p)[0]; p+=4; z=struct.calcsize(f); r=[struct.unpack_from(f,d,p+i*z) for i in range(n)]; p+=n*z; return r
s(); dirs=arr('<4I'); files=arr('<3I'); n=struct.unpack_from('<I',d,p)[0]; p+=4; names=[s() for _ in range(n)]
N=0xffffffff; st=[(0,'')]; hit=[]
while st:
    i,path=st.pop(); nm,ch,sib,f=dirs[i]; me=path+(names[nm]+'/' if nm!=N else '')
    if sib!=N: st.append((sib,path))
    if ch!=N: st.append((ch,me))
    while f!=N:
        a,b,c=files[f]
        if re.search(rx,me+names[a]): hit.append((me+names[a],c))
        f=b
u=open(utoc[:-4]+'ucas','rb')
for path,e in hit:
    x=d[ol+e*10:ol+e*10+10]; o=int.from_bytes(x[:5],'big'); l=int.from_bytes(x[5:],'big'); r=b''
    for b in range(o//bs,(o+l-1)//bs+1):
        y=d[cbo+b*12:cbo+b*12+12]; bo=int.from_bytes(y[:5],'little'); c=int.from_bytes(y[5:8],'little'); us=int.from_bytes(y[8:11],'little')
        u.seek(bo); raw=u.read(c)
        if y[11]:
            buf=ctypes.create_string_buffer(us+64)
            if oo(raw,c,buf,us,1,0,0,None,0,None,None,None,0,3)!=us: raise SystemExit('decompress failed '+path)
            raw=buf.raw[:us]
        r+=raw
    t=os.path.join(out,path.split('Content/')[-1]); os.makedirs(os.path.dirname(t),exist_ok=True); open(t,'wb').write(r[:l]); print(l,path.split('Content/')[-1])
