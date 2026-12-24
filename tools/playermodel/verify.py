"""Reads a finished player model back from its container the way the game would, and stops the build if anything is not as it should be."""
import sys, struct, numpy as np, rig
sys.path.insert(0, rig.TOOLS + '/sitclips')
import archive, mesh, container
from city import package_id
from rig import qmat
from convert import Problem
class Wrong(Problem): pass
def contents(path):
    """container without extension -> {path under Content, with extension: bytes}, container id"""
    old, container.P = container.P, ''
    try: c = container.C(path)
    finally: container.P = old
    d = c.d; p = c.dir
    def s():
        nonlocal p
        n = struct.unpack_from('<i', d, p)[0]; p += 4; r = d[p:p+max(n-1, 0)].decode('latin1') if n >= 0 else d[p:p-2*n-2].decode('utf-16le'); p += n if n >= 0 else -2*n; return r
    def arr(f): nonlocal p; n = struct.unpack_from('<I', d, p)[0]; p += 4; z = struct.calcsize(f); r = [struct.unpack_from(f, d, p+i*z) for i in range(n)]; p += n*z; return r
    top = s(); dirs = arr('<4I'); files = arr('<3I'); n = struct.unpack_from('<I', d, p)[0]; p += 4; names = [s() for _ in range(n)]; N = 0xffffffff; st = [(0, '')]; out = {}
    while st:
        i, at = st.pop(); nm, ch, sib, f = dirs[i]; me = at+(names[nm]+'/' if nm != N else '')
        if sib != N: st.append((sib, at))
        if ch != N: st.append((ch, me))
        while f != N: a, b, e = files[f]; out[(top+me+names[a]).split('Content/')[-1]] = c.read(e); f = b
    return out, struct.unpack_from('<Q', d, 56)[0]
def check(path, D, R, name, say=print):
    F, cid = contents(path); base = f'TLC/PlayerModels/{name}/'; real = archive.read; keep = {k: v for k, v in F.items()}; lower = dict(archive.LOWER)
    stray = [f for f in F if not f.startswith(base)]
    if stray: raise Wrong(f'files that do not belong in the pak: {stray[:5]}')
    archive.read = lambda p: keep[p] if p in keep else real(p); archive.LOWER.update({k.lower(): k for k in keep})
    try:
        need = set()
        for f in F:
            if f.endswith('.uasset'):
                for i in archive.Package(f[:-7]).imports():
                    if i.lower()+'.uasset' not in archive.LOWER: need.add(f'{i} (for {f.split("/")[-1]})')
        if need: raise Wrong('refers to things the game does not have: '+', '.join(sorted(need)))
        k = archive.Package(f'{base}SK_{name}'); m = mesh.load(k); sk, b0 = R['sk'], D['sk']; B = m['bones']
        if [b[0] for b in B] != b0.names or [b[1] for b in B] != b0.parents: raise Wrong('the bones differ from the game\'s')
        off = max(np.abs(np.array([b[3] for b in B])-sk.T).max(), np.abs(np.array([qmat(b[2]) for b in B])-sk.R).max())
        if off > .01: raise Wrong(f'the rest pose changed on the way ({off:.3f})')
        for (s, p), want, at in zip(m['slots'], D['slots'], D['slot_material']):
            if s != str(want): raise Wrong(f'slot {s} where the game has {want}')
        if rig.SKELETON not in k.imports() or rig.PHYSICS not in k.imports(): raise Wrong('not tied to the game\'s skeleton or collision shapes')
        abp = f'{base}ABP_{name}_Jiggle'
        if R.get('jiggle') and (abp + '.uasset' not in F or abp not in k.imports()): raise Wrong('the jiggle blueprint is missing, or the mesh does not use it')
        if not R.get('jiggle') and abp + '.uasset' in F: raise Wrong('a jiggle blueprint that was not asked for')
        n = sum(s['tris'] for s in m['sections'])
        if n < .98*len(R['tri']): raise Wrong(f'{n} triangles of {len(R["tri"])} arrived')
        a = np.abs(np.r_[m['pos'].min(0)-R['pos'].min(0), m['pos'].max(0)-R['pos'].max(0)]).max()
        if a > .1: raise Wrong(f'the size changed on the way ({a:.2f} cm)')
        # the outside must be outside: corner order against the normals, as in the game's own model
        def outward(pos, nrm, t): c = np.cross(pos[t[:, 1]]-pos[t[:, 0]], pos[t[:, 2]]-pos[t[:, 0]]); return float((np.einsum('ij,ij->i', c, nrm[t].sum(1)) > 0).mean())
        t = np.concatenate([m['idx'][s['first']:s['first']+3*s['tris']].reshape(-1, 3) for s in m['sections']]); u, v = outward(m['pos'], m['nrm'], t), outward(D['pos'], D['nrm'], D['tri'])
        if (u > .5) != (v > .5): raise Wrong('the model is inside out')
        # and it must move like the game's: the same pose from the finished file and from the fit
        J, W = m['skin']; g, h = rig.play(b0, D['modes'], sk, {x: (rig.matq(b0.R[i]), b0.T[i]) for i, x in enumerate(b0.names)}); q = rig.skin(sk, g, h, m['pos'], J, W); z = rig.skin(sk, g, h, R['pos'], R['joints'], R['weights'])
        a = np.abs(np.r_[q.min(0)-z.min(0), q.max(0)-z.max(0)]).max()
        if a > .5: raise Wrong(f'the weights changed on the way ({a:.2f} cm)')
        say(f'    read back: {len(B)} bones and the first {len(D["slots"])} slots as in the game, {n} triangles, {len(F)} files, {sum(map(len, F.values()))/1e6:.0f} MB, container {cid:x}')
        return dict(files=F, cid=cid, slots=m['slots'])
    finally: archive.read = real; archive.LOWER.clear(); archive.LOWER.update(lower)
