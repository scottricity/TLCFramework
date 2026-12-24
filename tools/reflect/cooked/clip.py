import os,struct,subprocess,sys,numpy as np
S=os.path.dirname(os.path.abspath(__file__)).replace('\\','/')+'/'
sys.path[:0]=[S+'../../sitclips',S]
import dec; from make_clips import Rig,qmat
rig=Rig(*dec.skel(S+'x/Characters/Mannequins/Meshes/SK_Mannequin.uasset'))
def load(f):
    """-> length, [ {bone: (quat, trans)} per frame ]"""
    p=S+'x/Animations/'+f+'.uasset'; b=open(p,'rb').read(); H=struct.unpack_from('<I',b,4)[0]
    g=b.find(bytes.fromhex('3627ce83b13fd246b65c66991ec1255d'),H)+16; n=struct.unpack_from('<I',b,g+10)[0]; m=struct.unpack_from(f'<{n}i',b,g+14)
    i=b.find(b'\x11\xac\x11\xac')
    if i>0:
        r=subprocess.run([S+'acl/dec.exe',p,str(i-8),S+'acl/out.bin'],capture_output=True,text=True); assert r.returncode==0,r
        o=open(S+'acl/out.bin','rb').read(); N,F,d=struct.unpack_from('<iif',o); A=np.frombuffer(o,'<f4',offset=12).reshape(F,N,10); assert N==n,(N,n)
        return d,[{rig.n[m[k]]:(A[s,k,:4].astype(float),A[s,k,4:7].astype(float)) for k in range(n)} for s in range(F)]
    L=struct.unpack_from('<f',b,H+30)[0]
    for tab in range(g+14+4*n,len(b)-16*n):   # [offset,keys]*2 per track
        t=struct.unpack_from('<4i',b,tab)
        if t[0]==0 and t[1]>=1 and t[2]==12*t[1] and t[3]>=1:
            T=np.frombuffer(b,'<i4',n*4,tab).reshape(n,4)
            if T.max()<len(b) and (T[:,1]>=1).all() and (T[:,3]>=1).all() and (np.diff(T[:,0])>0).all(): break
    else: raise SystemExit('no table '+f)
    B=tab+16*n+(8*n if T[1,0]-T[0,0]>=12*T[0,1]+12*T[0,3]+12 else 0); F=int(T[:,[1,3]].max()); out=[]
    def key(o,c,s): 
        x=(s*(c-1)/(F-1)) if F>1 else 0; i=int(x); j=min(i+1,c-1); a=np.frombuffer(b,'<f4',3,B+o+12*i); z=np.frombuffer(b,'<f4',3,B+o+12*j); return a+(z-a)*(x-i)
    for s in range(F):
        fr={}
        for k in range(n):
            q=key(T[k,2],T[k,3],s); fr[rig.n[m[k]]]=(np.r_[q,np.sqrt(max(0,1-q@q))],key(T[k,0],T[k,1],s))
        out.append(fr)
    return L,out
def fk(fr):
    R,T={},{}
    for k,nm in enumerate(rig.n):
        q,t=fr.get(nm,(None,None)) if nm not in('root','pelvis') else (None,None); r=qmat(q) if q is not None and abs(q[:3]).max()>0 else rig.lr[k]; t=t if t is not None and abs(t).max()>0 else rig.lt[k]; p=rig.p[k]
        if p<0: R[nm],T[nm]=r,t
        else: pn=rig.n[p]; R[nm]=R[pn]@r; T[nm]=T[pn]+R[pn]@t
    return R,T
if __name__=='__main__':
    for f in sys.argv[1:]:
        L,F=load(f); R,T=fk(F[0]); print(f,'len %.2f frames %d'%(L,len(F)),'hand_r',T['hand_r'].round(1),'x',R['hand_r'][:,0].round(2),'y',R['hand_r'][:,1].round(2),'z',R['hand_r'][:,2].round(2),'head',T['head'].round(1))
