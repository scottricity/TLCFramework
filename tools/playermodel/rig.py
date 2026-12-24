"""The default player's rig, read from the game's archive, and the animation maths the game applies to it.
Unreal space throughout: centimetres, Z up, the player looks along +Y, their left is +X. Quaternions are x, y, z, w."""
import sys, os, struct, subprocess, tempfile, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); TOOLS = os.path.dirname(HERE)
sys.path.insert(0, TOOLS + '/export')
import archive, mesh
from archive import Package
PLAYER = 'Characters/Mechanical_Light_01_A/SKM_PlayerCharacter'; SKELETON = 'Characters/Mannequins/Meshes/SK_Mannequin'; PHYSICS = 'Characters/Mechanical_Light_01_A/SKM_PlayerCharacter_PhysicsAsset'
CACHE = HERE + '/cache'; DEC = TOOLS + '/reflect/cooked/acl/dec.exe'; MODES = ('Animation', 'Skeleton', 'AnimationScaled', 'AnimationRelative', 'OrientAndScale')

unit = lambda a: a / max(np.linalg.norm(a), 1e-12)
def qmat(q):
    x, y, z, w = np.asarray(q, 'f8') / np.linalg.norm(q)
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
def matq(m):
    w = np.array([1+m[0, 0]-m[1, 1]-m[2, 2], 1-m[0, 0]+m[1, 1]-m[2, 2], 1-m[0, 0]-m[1, 1]+m[2, 2], 1+m[0, 0]+m[1, 1]+m[2, 2]]); i = int(w.argmax()); s = np.sqrt(w[i])*2
    q = ([s*s/4, m[0, 1]+m[1, 0], m[0, 2]+m[2, 0], m[2, 1]-m[1, 2]], [m[0, 1]+m[1, 0], s*s/4, m[1, 2]+m[2, 1], m[0, 2]-m[2, 0]], [m[0, 2]+m[2, 0], m[1, 2]+m[2, 1], s*s/4, m[1, 0]-m[0, 1]], [m[2, 1]-m[1, 2], m[0, 2]-m[2, 0], m[1, 0]-m[0, 1], s*s/4])[i]
    return unit(np.array(q) / s)
def between(a, b):
    """smallest rotation that turns direction a into direction b"""
    a, b = unit(np.asarray(a, 'f8')), unit(np.asarray(b, 'f8')); c = float(a @ b)
    if c < -.99999: n = unit(np.cross(a, [1, 0, 0] if abs(a[0]) < .9 else [0, 1, 0])); return 2*np.outer(n, n)-np.eye(3)
    v = np.cross(a, b); K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3)+K+K@K/(1+c)

class Skeleton:
    """names, parents, rest pose (local rotation matrices R, translations T); every bone's scale is 1"""
    def __init__(s, names, parents, R, T): s.names = list(names); s.parents = [int(p) for p in parents]; s.R = np.array(R, 'f8'); s.T = np.array(T, 'f8'); s.at = {n: i for i, n in enumerate(s.names)}; s.GR, s.GT = s.fk(s.R, s.T)
    def fk(s, R, T):
        GR, GT = np.empty_like(R), np.empty_like(T)
        for i, p in enumerate(s.parents):
            if p < 0: GR[i], GT[i] = R[i], T[i]
            else: GR[i] = GR[p]@R[i]; GT[i] = GT[p]+GR[p]@T[i]
        return GR, GT
    def below(s, i, b):
        """does bone i hang (anywhere) under bone b"""
        i = s.parents[i]
        while i >= 0:
            if i == b: return True
            i = s.parents[i]
        return False

def default():
    """the unmodded player model -> dict(sk, modes, pos, nrm, uv, tri, mat, joints, weights, slots); kept in cache/ until the game's archive changes"""
    f = CACHE + '/default.npz'; stamp = str(os.path.getmtime(archive.P + '.utoc'))
    if os.path.exists(f):
        D = dict(np.load(f, allow_pickle=False))
        if str(D['stamp']) == stamp: return unpack(D)
    k = Package(PLAYER); m = mesh.load(k); B = m['bones']; J, W = m['skin']; tri, mat = [], []
    for s in m['sections']:
        t = m['idx'][s['first']:s['first']+3*s['tris']].reshape(-1, 3); tri.append(t); mat += [s['material']]*len(t)
    q = Package(SKELETON); e, _ = q.main('Skeleton'); b = q.data(e); q._base = q.H+e['off']; SB, _ = mesh.bones(q, b); mode = dict(zip([x[0] for x in SB], modes(b, len(SB))))
    os.makedirs(CACHE, exist_ok=True)
    np.savez(f, stamp=stamp, pos=m['pos'], nrm=m['nrm'], uv=m['uv'], tri=np.concatenate(tri), mat=np.array(mat), joints=J, weights=W, names=[x[0] for x in B], parents=[x[1] for x in B], rot=np.array([x[2] for x in B]), loc=np.array([x[3] for x in B]),
             modes=[mode[x[0]] for x in B], slots=[a for a, _ in m['slots']], slot_material=[c for _, c in m['slots']])
    return unpack(dict(np.load(f)))
def unpack(D): D['sk'] = Skeleton(D['names'].tolist(), D['parents'], [qmat(x) for x in D['rot']], D['loc']); return D
def modes(b, n):
    """USkeleton.BoneTree: per bone how the length of its offset is found when a clip plays"""
    p = next(i for i in range(4, 40) if struct.unpack_from('<I', b, i)[0] == n)+4; out = []
    for _ in range(n):
        h = struct.unpack_from('<H', b, p)[0]; p += 2; v = 0
        if h == 0x0380: z = b[p] & 1; p += 1; v = 0 if z else b[p]; p += 0 if z else 1
        elif h == 0x0300: v = b[p]; p += 1
        elif h not in (0x0100, 0x0180): raise SystemExit(f'the game\'s skeleton is stored differently now ({h:#x}); see modes() in rig.py')
        out.append(v)
    return out

def clip(path):
    """an animation clip of the game -> (seconds, [{bone: (quaternion, translation)} per frame])"""
    b = archive.read(path + '.uasset'); k = Package(SKELETON); e, _ = k.main('Skeleton'); k._base = k.H+e['off']; names = [x[0] for x in mesh.bones(k, k.data(e))[0]]
    H = struct.unpack_from('<I', b, 4)[0]; g = b.find(bytes.fromhex('3627ce83b13fd246b65c66991ec1255d'), H)+16; n = struct.unpack_from('<I', b, g+10)[0]; m = struct.unpack_from(f'<{n}i', b, g+14); i = b.find(b'\x11\xac\x11\xac')
    if i > 0:                                                            # ACL compressed
        with tempfile.TemporaryDirectory() as d:
            open(d + '/clip', 'wb').write(b); r = subprocess.run([DEC, d + '/clip', str(i-8), d + '/out'], capture_output=True, text=True)
            if r.returncode: raise SystemExit(f'{path}: {r.stdout}{r.stderr}')
            o = open(d + '/out', 'rb').read()
        N, F, sec = struct.unpack_from('<iif', o); A = np.frombuffer(o, '<f4', offset=12).reshape(F, N, 10); return sec, [{names[m[j]]: (A[s, j, :4].astype('f8'), A[s, j, 4:7].astype('f8')) for j in range(n)} for s in range(F)]
    sec = struct.unpack_from('<f', b, H+30)[0]
    for tab in range(g+14+4*n, len(b)-16*n):                             # plain keys: [offset, keys] twice per track
        t = struct.unpack_from('<4i', b, tab)
        if t[0] == 0 and t[1] >= 1 and t[2] == 12*t[1] and t[3] >= 1:
            T = np.frombuffer(b, '<i4', n*4, tab).reshape(n, 4)
            if T.max() < len(b) and (T[:, 1] >= 1).all() and (T[:, 3] >= 1).all() and (np.diff(T[:, 0]) > 0).all(): break
    else: raise SystemExit('cannot read ' + path)
    B = tab+16*n+(8*n if T[1, 0]-T[0, 0] >= 12*T[0, 1]+12*T[0, 3]+12 else 0); F = int(T[:, [1, 3]].max()); out = []
    def key(o, c, s): x = s*(c-1)/(F-1) if F > 1 else 0; i = int(x); j = min(i+1, c-1); a = np.frombuffer(b, '<f4', 3, B+o+12*i).astype('f8'); z = np.frombuffer(b, '<f4', 3, B+o+12*j); return a+(z-a)*(x-i)
    for s in range(F):
        fr = {}
        for j in range(n): q = key(T[j, 2], T[j, 3], s); fr[names[m[j]]] = (np.r_[q, np.sqrt(max(0, 1-q@q))], key(T[j, 0], T[j, 1], s))
        out.append(fr)
    return sec, out

def play(base, mode, sk, frame):
    """FAnimationRuntime::RetargetBoneTransform for this skeleton: a clip's frame on a model with other bone lengths -> global R, T.
    base: the game's own rest pose, which the clips were made for"""
    R, T = sk.R.copy(), sk.T.copy()
    for i, n in enumerate(sk.names):
        if n not in frame or n == 'root': continue                       # the root is locked while a clip plays
        q, t = frame[n]; R[i] = qmat(q); m = MODES[mode[i]]; j = base.at[n]
        if m == 'Animation': T[i] = t
        elif m == 'AnimationScaled': l = np.linalg.norm(base.T[j]); T[i] = t*(np.linalg.norm(sk.T[i])/l if l > 1e-4 else 1)
    return settle(sk, *sk.fk(R, T))
def settle(sk, GR, GT):
    """what the mesh's post-process blueprint does (jiggle): each carrier, with what hangs on it, is put on its anchor; the springs add nothing at rest.
    sk.post: [(carrier, anchor)] as bone numbers, set by convert.carry()"""
    for b, a in getattr(sk, 'post', ()):
        D = GR[a]@GR[b].T; o = GT[b].copy(); sub = [i for i in range(len(sk.names)) if i == b or sk.below(i, b)]
        for i in sub: GT[i] = GT[a]+D@(GT[i]-o); GR[i] = D@GR[i]
    return GR, GT
def skin(sk, GR, GT, pos, joints, weights):
    """points of a model in its rest pose -> in the pose GR, GT"""
    out = np.zeros((len(pos), 3)); P = np.asarray(pos, 'f8')
    M = np.einsum('nij,nkj->nik', GR, sk.GR); O = GT-np.einsum('nij,nj->ni', M, sk.GT)
    for c in range(joints.shape[1]):
        w = weights[:, c]; v = np.nonzero(w > 0)[0]; j = joints[v, c]; out[v] += (np.einsum('nij,nj->ni', M[j], P[v])+O[j])*w[v, None]
    return out
