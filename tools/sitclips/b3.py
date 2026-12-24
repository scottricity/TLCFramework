"""BLAKE3 (default mode), only for the checksums in the container."""
import struct
IV=(0x6A09E667,0xBB67AE85,0x3C6EF372,0xA54FF53A,0x510E527F,0x9B05688C,0x1F83D9AB,0x5BE0CD19); PM=(2,6,3,10,7,0,4,13,1,11,12,5,9,14,15,8); M=0xffffffff
def comp(cv,w,ctr,ln,fl):
    s=[*cv,*IV[:4],ctr&M,ctr>>32,ln,fl]; w=list(w)
    for r in range(7):
        for i,(a,b,c,d) in enumerate(((0,4,8,12),(1,5,9,13),(2,6,10,14),(3,7,11,15),(0,5,10,15),(1,6,11,12),(2,7,8,13),(3,4,9,14))):
            for m,p,q in ((w[2*i],16,12),(w[2*i+1],8,7)):
                s[a]=(s[a]+s[b]+m)&M; x=s[d]^s[a]; s[d]=(x>>p|x<<(32-p))&M; s[c]=(s[c]+s[d])&M; x=s[b]^s[c]; s[b]=(x>>q|x<<(32-q))&M
        w=[w[k] for k in PM]
    return [s[i]^s[i+8] for i in range(8)]
def node(c,ctr): # (cv, block, ctr, len, flags) of the chunk's last block
    cv=IV; bl=[c[i:i+64] for i in range(0,len(c),64)] or [b'']
    for i,b in enumerate(bl):
        w=struct.unpack('<16I',b.ljust(64,b'\0')); f=(1 if i==0 else 0)|(2 if i==len(bl)-1 else 0)
        if i<len(bl)-1: cv=comp(cv,w,ctr,64,f)
    return cv,w,ctr,len(b),f
def tree(d,ctr):
    if len(d)<=1024: return node(d,ctr)
    n=1024
    while n*2<len(d): n*=2
    return IV,(*comp(*tree(d[:n],ctr)),*comp(*tree(d[n:],ctr+n//1024))),0,64,4
def blake3(d): a=list(tree(d,0)); a[4]|=8; return struct.pack('<8I',*comp(*a))
if __name__=='__main__': print(blake3(b'').hex()[:16]=='af1349b9f5f9a1a6')
