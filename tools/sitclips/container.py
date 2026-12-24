"""Reads chunks from the game's own containers (read only)."""
import struct,ctypes,sys,json,os; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import tlcpaths
P=tlcpaths.PAKS
DLL=tlcpaths.OODLE; oo=ctypes.WinDLL(DLL).OodleLZ_Decompress; oo.restype=ctypes.c_ssize_t
oo.argtypes=[ctypes.c_char_p,ctypes.c_ssize_t,ctypes.c_void_p,ctypes.c_ssize_t]+[ctypes.c_int]*3+[ctypes.c_void_p,ctypes.c_ssize_t]+[ctypes.c_void_p]*3+[ctypes.c_ssize_t,ctypes.c_int]
class C:
    def __init__(s,n):
        s.d=d=open(P+n+'.utoc','rb').read(); s.u=open(P+n+'.ucas','rb')
        s.hs,s.ec,s.cb,s.cbs,s.mc,s.mnl,s.bs,s.ds,s.parts=struct.unpack_from('<9I',d,20)
        s.ph=struct.unpack_from('<I',d,84)[0]; s.nph=struct.unpack_from('<I',d,96)[0]
        s.ol=s.hs+s.ec*12; s.cbo=s.ol+s.ec*10+s.ph*4+s.nph*4; s.dir=s.cbo+s.cb*12+s.mc*s.mnl; s.meta=s.dir+s.ds
        s.ids=[d[s.hs+12*i:s.hs+12*i+12] for i in range(s.ec)]
    def read(s,e):
        x=s.d[s.ol+e*10:s.ol+e*10+10]; o=int.from_bytes(x[:5],'big'); l=int.from_bytes(x[5:],'big'); r=b''
        for b in range(o//s.bs,(o+l-1)//s.bs+1):
            y=s.d[s.cbo+b*12:s.cbo+b*12+12]; bo=int.from_bytes(y[:5],'little'); c=int.from_bytes(y[5:8],'little'); us=int.from_bytes(y[8:11],'little')
            s.u.seek(bo); raw=s.u.read(c)
            if y[11]:
                buf=ctypes.create_string_buffer(us+64); assert oo(raw,c,buf,us,1,0,0,None,0,None,None,None,0,3)==us; raw=buf.raw[:us]
            r+=raw
        return r[:l]
