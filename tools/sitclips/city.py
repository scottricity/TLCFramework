"""CityHash64 as Unreal uses it for package ids and names."""
M=(1<<64)-1; k0,k1,k2=0xc3a5c85c97cb3127,0xb492b66fbe98f273,0x9ae16a3b2f90404f
f64=lambda b,i:int.from_bytes(b[i:i+8],'little'); f32=lambda b,i:int.from_bytes(b[i:i+4],'little')
rot=lambda v,s:v if s==0 else ((v>>s)|(v<<(64-s)))&M
sm=lambda v:v^(v>>47)
def h16(u,v,m=0x9ddfea08eb382d69):
    a=((u^v)*m)&M; a^=a>>47; b=((v^a)*m)&M; b^=b>>47; return (b*m)&M
def weak(b,i,x,y):
    w,X,Y,z=(f64(b,i+8*j) for j in range(4)); x=(x+w)&M; y=rot((y+x+z)&M,21); c=x; x=(x+X+Y)&M; y=(y+rot(x,44))&M; return (x+z)&M,(y+c)&M
def city64(s):
    n=len(s)
    if n<=16:
        if n>=8:
            m=(k2+n*2)&M; a=(f64(s,0)+k2)&M; b=f64(s,n-8); c=(rot(b,37)*m+a)&M; d=((rot(a,25)+b)*m)&M; return h16(c,d,m)
        if n>=4: m=(k2+n*2)&M; a=f32(s,0); return h16((n+(a<<3))&M,f32(s,n-4),m)
        if n>0: y=s[0]+(s[n>>1]<<8); z=n+(s[n-1]<<2); return (sm((y*k2&M)^(z*k0&M))*k2)&M
        return k2
    if n<=32:
        m=(k2+n*2)&M; a=f64(s,0)*k1&M; b=f64(s,8); c=f64(s,n-8)*m&M; d=f64(s,n-16)*k2&M
        return h16((rot((a+b)&M,43)+rot(c,30)+d)&M,(a+rot((b+k2)&M,18)+c)&M,m)
    if n<=64:
        m=(k2+n*2)&M; a=f64(s,0)*k2&M; b=f64(s,8); c=f64(s,n-24); d=f64(s,n-32); e=f64(s,16)*k2&M; f=f64(s,24)*9&M; g=f64(s,n-8); h=f64(s,n-16)*m&M
        bs=lambda x:int.from_bytes(x.to_bytes(8,'little'),'big')
        u=(rot((a+g)&M,43)+((rot(b,30)+c)&M)*9)&M; v=(((a+g)&M^d)+f+1)&M; w=(bs((u+v)*m&M)+h)&M; x=(rot((e+f)&M,42)+c)&M
        y=((bs((v+w)*m&M)+g)*m)&M; z=(e+f+c)&M; a=(bs(((x+z)*m+y)&M)+b)&M; b=(sm(((z+a)*m+d+h)&M)*m)&M; return (b+x)&M
    x=f64(s,n-40); y=(f64(s,n-16)+f64(s,n-56))&M; z=h16((f64(s,n-48)+n)&M,f64(s,n-24)); v=weak(s,n-64,n,z); w=weak(s,n-32,(y+k1)&M,x); x=(x*k1+f64(s,0))&M; i=0; l=(n-1)&~63
    while l:
        x=rot((x+y+v[0]+f64(s,i+8))&M,37)*k1&M; y=rot((y+v[1]+f64(s,i+48))&M,42)*k1&M; x^=w[1]; y=(y+v[0]+f64(s,i+40))&M; z=rot((z+w[0])&M,33)*k1&M
        v=weak(s,i,v[1]*k1&M,(x+w[0])&M); w=weak(s,i+32,(z+w[1])&M,(y+f64(s,i+16))&M); z,x=x,z; i+=64; l-=64
    return h16((h16(v[0],w[0])+sm(y)*k1+z)&M,(h16(v[1],w[1])+x)&M)
package_id=lambda p:city64(p.lower().encode('utf-16le')); name_hash=lambda p:city64(p.lower().encode('latin1'))
