"""Usage: native.py <exe> <UFunction name>... -> addresses of the native exec thunks, with owning-table neighbours."""
import sys; exe=sys.argv[1]; want=sys.argv[2:]
src=open(__file__.replace('native.py','classes.py')).read().split("seen={}; res={}")[0]
sys.argv=['x',exe,'NUL']; exec(src)
def va_of(i):
    for n,va,vs,ro,rs in secs:
        if ro<=i<ro+rs: return base+i-ro+va
for fn in want:
    i=-1
    while True:
        i=d.find(b'\0'+fn.encode()+b'\0',i+1)
        if i<0: break
        k=va_of(i+1).to_bytes(8,'little'); j=-1
        while True:
            j=d.find(k,j+1)
            if j<0: break
            if j%8: continue
            f=struct.unpack_from('<Q',d,j+8)[0]; p=struct.unpack_from('<Q',d,j-16)[0]; q=struct.unpack_from('<Q',d,j+16)[0]
            if isc(f) and (cs(p) or cs(q)): print(fn,hex(f),'near',cs(p),cs(q))
