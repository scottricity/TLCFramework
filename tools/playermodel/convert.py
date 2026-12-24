"""A model on its own rig -> the same model on the game's skeleton, with bones as long as the model's own. See framework/PLAYERMODELS.md, "How it works".

The clips set every bone's rotation, and keep the direction of its offset from the parent but take the length from the model. So every joint has to lie in
the same direction, seen from its parent, as in the game's rig. fit() turns and stretches the game's rest pose until it runs through the model's joints."""
import json, re, numpy as np
import rig, bones as B
from rig import between, unit, matq
class Problem(Exception): pass

def fit(base, H, dz=0.0):
    """base: the game's skeleton. H: {game bone: joint of the model}, centimetres, model standing on z = 0 and looking along +Y -> skeleton, how far the model has to move"""
    G, GR = {n: base.GT[i] for n, i in base.at.items()}, base.GR; H = {k: np.array(v, 'f8')+[0, 0, dz] for k, v in H.items()}; n = len(base.names); L = np.linalg.norm
    D, pos, size = {}, {}, {}                                         # turn from the game's rest pose, joint, scale of what hangs on the bone
    # hips: the pivot sits between the thighs as in the game's rig, so that both thighs lie in the right direction
    mid = lambda X: (X['thigh_l']+X['thigh_r'])/2; r = L(H['thigh_l']-H['thigh_r'])/L(G['thigh_l']-G['thigh_r']); pelvis = mid(H)-r*(mid(G)-G['pelvis'])
    move = np.array([-pelvis[0], G['pelvis'][1]*pelvis[2]/G['pelvis'][2]-pelvis[1], 0]); H = {k: v+move for k, v in H.items()}; pelvis = pelvis+move
    tall = pelvis[2]/G['pelvis'][2]; I = np.eye(3); D['root'], pos['root'], size['root'] = I, np.zeros(3), tall; D['pelvis'], pos['pelvis'], size['pelvis'] = I, pelvis, r
    # spine: the game's own curve, turned and stretched between the hips and the neck
    neck = H.get('neck_01'); neck = neck if neck is not None else pelvis+(H['head']-pelvis)*(L(G['neck_01']-G['pelvis'])/L(G['head']-G['pelvis']))
    rs = L(neck-pelvis)/L(G['neck_01']-G['pelvis']); s1 = pelvis+rs*(G['spine_01']-G['pelvis']); a, b = G['neck_01']-G['spine_01'], neck-s1; Ds, rl = between(a, b), L(b)/L(a)
    for x in B.SPINE: D[x], size[x], pos[x] = Ds, rl, s1+rl*Ds@(G[x]-G['spine_01'])
    a, b = G['head']-G['neck_01'], H['head']-neck; Dn, rn = between(a, b), L(b)/L(a)
    for x in ('neck_01', 'neck_02'): D[x], size[x], pos[x] = Dn, rn, neck+rn*Dn@(G[x]-G['neck_01'])
    D['head'], size['head'], pos['head'] = I, rn, H['head']
    def aim(x, start, child, target):
        """turn bone x, from where its parent has turned it, until its child lies in the direction of the target"""
        v, w = start@(G[child]-G[x]), target-pos[x]; D[x] = between(v, w)@start; size[x] = L(w)/L(v)
    def flat(a): return unit(np.array([a[0], a[1], 0]))
    for s in 'lr':
        k = lambda x: f'{x}_{s}'; c = k('clavicle'); pos[c] = pos['spine_05']+rl*Ds@(G[c]-G['spine_05'])
        aim(c, Ds, k('upperarm'), H[k('upperarm')]); pos[k('upperarm')] = H[k('upperarm')]; aim(k('upperarm'), D[c], k('lowerarm'), H[k('lowerarm')]); pos[k('lowerarm')] = H[k('lowerarm')]
        aim(k('lowerarm'), D[k('upperarm')], k('hand'), H[k('hand')]); h = k('hand'); pos[h] = H[h]; D[h] = D[k('lowerarm')]; size[h] = size[k('lowerarm')]
        m, i, p = k('middle_01'), k('index_01'), k('pinky_01') if k('pinky_01') in H else k('ring_01')
        if m in H and i in H and p in H:                               # the palm: along the middle finger, across the knuckles
            def frame(X): x = unit(X[m]-X[h]); z = unit(np.cross(x, X[i]-X[p])); return np.stack([x, np.cross(z, x), z], 1)
            D[h] = frame(H)@frame(G).T; size[h] = L(H[m]-H[h])/L(G[m]-G[h])
        elif m in H: D[h] = between(D[h]@(G[m]-G[h]), H[m]-H[h])@D[h]; size[h] = L(H[m]-H[h])/L(G[m]-G[h])
        for f in B.FINGERS:
            chain = [k(f'{f}_metacarpal')]*(f != 'thumb')+[k(f'{f}_0{j}') for j in (1, 2, 3)]; q = chain[0]; pos[q] = pos[h]+size[h]*D[h]@(G[q]-G[h]); D[q] = D[h]; size[q] = size[h]
            for x, y in zip(chain, chain[1:]):
                up = D[h] if x == q else D[base.names[base.parents[base.at[x]]]]
                if y in H and L(H[y]-pos[x]) > .2: aim(x, up, y, H[y]); pos[y] = H[y]
                else: D[x], size[x] = up, size.get(x, size[h]); pos[y] = pos[x]+size[x]*D[x]@(G[y]-G[x])
                D[y], size[y] = D[x], size[x]
        t = k('thigh'); pos[t] = pelvis+r*(G[t]-G['pelvis']); aim(t, I, k('calf'), H[k('calf')]); pos[k('calf')] = H[k('calf')]; aim(k('calf'), D[t], k('foot'), H[k('foot')]); f, o = k('foot'), k('ball'); pos[f] = H[f]
        if o in H: D[f] = between(flat(G[o]-G[f]), flat(H[o]-H[f])); pos[o] = H[o]; size[f] = L(H[o]-H[f])/L(G[o]-G[f])      # feet stay level, so heels and thick soles do too
        else: D[f], size[f] = I, tall; pos[o] = pos[f]+tall*(G[o]-G[f])
        D[o], size[o] = D[f], size[f]
    R, T = np.empty((n, 3, 3)), np.empty((n, 3)); g, t = np.empty((n, 3, 3)), np.empty((n, 3))
    for i, x in enumerate(base.names):                                # everything else hangs on its parent as in the game's rig
        p = base.parents[i]
        if x not in D: q = base.names[p]; D[x], size[x] = D[q], size[q]; pos[x] = pos[q]+size[q]*D[q]@(G[x]-G[q])
        g[i], t[i] = D[x]@GR[i], pos[x]; R[i], T[i] = (g[i], t[i]) if p < 0 else (g[p].T@g[i], g[p].T@(t[i]-t[p]))
    sk = rig.Skeleton(base.names, base.parents, [rig.qmat(matq(x)) for x in R], T); return sk, move+[0, 0, dz]
def straight(base, sk, mode):
    """largest angle between a joint's direction and the one the clips will put it in (degrees), and where"""
    w = (0, '')
    for i, x in enumerate(base.names):
        a, b = base.T[i], sk.T[i]
        if rig.MODES[mode[i]] == 'AnimationScaled' and np.linalg.norm(a) > .3 and np.linalg.norm(b) > .1: w = max(w, (float(np.degrees(np.arccos(np.clip(unit(a)@unit(b), -1, 1)))), x))
    return w

def convert(M, info, cfg, D, say=print):
    """M: model.npz from extract.py, cfg: model.json, D: rig.default() -> dict for the preview and for Unreal"""
    base = D['sk']; names = M['bones'].tolist(); parent = M['parent']; J, W = M['joints'], M['weights'].astype('f8'); nb = len(names); idx = {n: i for i, n in enumerate(names)}
    load = np.bincount(J.ravel(), W.ravel(), nb)
    for i in sorted(range(nb), key=lambda i: -depth(parent, i)):
        if parent[i] >= 0: load[parent[i]] += load[i]                   # skin on the bone and everything below it
    same = B.is_game_rig(names); m = B.guess(names, parent.tolist(), load); spine = m.pop('spine', []); own = cfg.get('bones') or {}
    for g, s in own.items():
        if g not in base.at: raise Problem(f'"bones": {g} is not a bone of the game')
        if s and s not in idx: raise Problem(f'"bones": the model has no bone called {s}. It has: '+', '.join(names[:80]))
        if s in spine: spine.remove(s)
        m = {k: v for k, v in m.items() if v != s}; m.pop(g, None)
        if s: m[g] = s
    if any(g in B.SPINE for g in own): spine = []                       # a spine named in "bones" replaces the guessed one
    given = [g for g in B.SPINE if g in m]
    miss = [b for b in B.NEEDED if b not in m]
    if not spine and not given: miss.append('spine (any of spine_01 to spine_05)')
    if miss: raise Problem('no counterpart found for: '+', '.join(miss)+'\nName them in model.json, as "bones": {"game bone": "bone of the model"}. The model has: '+', '.join(names))
    # turn to the game's axes: the model's left is +X; Blender's right-handed space becomes Unreal's by mirroring Y
    head = M['head'].astype('f8'); left = head[idx[m['thigh_l']]]-head[idx[m['thigh_r']]]; up = head[idx[m['head']]]-head[idx[m['pelvis']]]
    if up[2] < .7*np.linalg.norm(up): raise Problem('the model does not stand upright in its rest pose (Z must be up)')
    a = -np.arctan2(left[1], left[0]); c, s = np.cos(a), np.sin(a); Z = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]); F = np.diag([1, -1, 1])@Z
    if abs(np.degrees(a)) > 3: say(f'  turned by {np.degrees(a):.0f} degrees, so that it looks forward')
    pos = M['pos'].astype('f8')@F.T; head = head@F.T; nrm = M['corner_normal'].astype('f8')@F.T; foot = np.array([0, 0, pos[:, 2].min()]); pos -= foot; head -= foot
    toe = [head[idx[m[f'ball_{s}']]][1]-head[idx[m[f'foot_{s}']]][1] for s in 'lr' if f'ball_{s}' in m]
    if toe and max(toe) < 0: raise Problem('the toes point backwards: left and right are probably swapped in "bones", or the bone names are mirrored')
    want = cfg.get('height', 'game'); tall = np.ptp(pos[:, 2]); hz = head[idx[m['head']]][2]; G = base.GT[base.at['head']][2]
    k = {'game': G/hz, 'own': 1.0}.get(want) if isinstance(want, str) else float(want)/tall
    if k is None: raise Problem('"height" must be "game", "own" or a number of centimetres')
    pos *= k; head *= k; say(f'  {tall:.1f} cm tall as made, {tall*k:.1f} cm in the game (default player: {np.ptp(D["pos"][:, 2]):.1f})')
    if not 120 < tall*k < 230: say('  ! very small or very tall: the view, doors, ladders and seats are made for about 183 cm')
    H = {g: head[idx[s]] for g, s in m.items()}
    # spine bones of the model -> the nearest ones of the game, in order; the top one carries the shoulders
    if spine:
        sk0, _ = fit(base, H); zs = [sk0.GT[sk0.at[x]][2] for x in B.SPINE]; n = len(spine)
        if n == 1: pick = [2]
        else:
            pick = [0]+[int(np.argmin([abs(z-head[idx[x]][2]) for z in zs])) for x in spine[1:-1]]+[4]
            for i in range(1, n): pick[i] = max(pick[i], pick[i-1])
        for x, i in zip(spine, pick): m.setdefault('+'+x, B.SPINE[i])
    to = {}
    for g, s in m.items():
        if g[0] == '+': to[idx[g[1:]]] = g
    to = {i: m[g] for i, g in to.items()}; to.update({idx[s]: g for g, s in m.items() if g[0] != '+'})
    if same: to.update({i: n for i, n in enumerate(names) if n in base.at})
    target = np.zeros(nb, 'i4'); mapped = sorted(to)
    for i in range(nb):
        j = i
        while j >= 0 and j not in to: j = parent[j]
        if j < 0:                                                      # no mapped bone above it: hips for what is above them, else the nearest one
            j = idx[m['pelvis']] if load[i] >= load[idx[m['pelvis']]] else min(mapped, key=lambda q: np.linalg.norm(head[q]-head[i]))
        target[i] = base.at[to[j]]
    own_skin = np.bincount(J.ravel(), W.ravel(), nb); follow = {names[i]: base.names[target[i]] for i in range(nb) if i not in to and own_skin[i] > 0}
    J2 = target[J]; W2 = W.copy(); none = W2.sum(1) < 1e-6
    if none.any():
        good = np.nonzero(~none)[0]; bad = np.nonzero(none)[0]
        for x in range(0, len(bad), 256): b = bad[x:x+256]; q = good[((pos[b][:, None]-pos[good[::max(1, len(good)//20000)]][None])**2).sum(2).argmin(1)*max(1, len(good)//20000)]; J2[b], W2[b] = J2[q], W2[q]
    jig = jiggle(cfg, idx, J, W, say)
    for j in jig:                                                      # each part rests on the game bone most of its skin is on, and takes its share only from that bone,
        want = j.pop('share'); a = int(np.argmax(np.bincount(J2.ravel(), (W2*want[:, None]).ravel(), len(base.names))))   # so that without the springs nothing moves otherwise
        on = J2 == a; have = np.where(on, W2, 0).sum(1); w = np.minimum(want, have); W2 = np.where(on, W2*(1-w/np.maximum(have, 1e-9))[:, None], W2)
        J2 = np.c_[J2, np.full(len(J2), base.at[j['bone']])]; W2 = np.c_[W2, w]; j['anchor'] = base.names[a]
        say(f'  jiggle: {j["part"]} on {j["bone"]}, resting on {j["anchor"]}, {int((w > .01).sum())} points, {int((w > .5).sum())} of them mostly; {j["bounce"]:g} Hz, damping {j["ratio"]:g}, up to {j["reach"]:g} cm')
        if not (w > .01).any(): raise Problem(f'"jiggle": {j["part"]}: none of its skin is on {j["anchor"]}')
    for c in range(1, J2.shape[1]):                                    # one entry per bone and point
        for d in range(c): e = (J2[:, c] == J2[:, d]) & (W2[:, c] > 0); W2[e, d] += W2[e, c]; W2[e, c] = 0
    o = np.argsort(-W2, 1)[:, :8]; J2 = np.take_along_axis(J2, o, 1); W2 = np.take_along_axis(W2, o, 1); W2 /= W2.sum(1, keepdims=True); J2[W2 == 0] = 0
    # stand on the ground: the soles as high as the default player's when the legs are in the game's standing pose
    legs = {x: (matq(base.R[i]), base.T[i]) for i, x in enumerate(base.names)}; low = lambda s, q: rig.skin(s, *rig.play(base, D['modes'], s, legs), q, J2, W2)[:, 2].min(); dz = 0
    for _ in range(4): sk, mv = fit(base, H, dz); sk = carry(sk, jig); dz -= low(sk, pos+mv)-D['pos'][:, 2].min()
    sk, mv = fit(base, H, dz); pos = pos+mv; w = straight(base, sk, D['modes']); sk = carry(sk, jig)
    if w[0] > .5: raise Problem(f'the fit failed at {w[1]} ({w[0]:.1f} degrees off); please check the bones')
    # eyes: where the view sits, on the head bone
    hi = sk.at['head']; hp = sk.GT[hi]; on = (np.where(J2 == hi, W2, 0).sum(1) > .5); P = pos[on]-hp; e = cfg.get('eyes', 'auto')
    if e == 'auto':
        eb = [head[i] for i, n in enumerate(names) if re.search(r'eye', n, re.I) and not re.search(r'brow|lid|lash|end|target|ik|ctrl', n, re.I) and B.split(n)[0]] if not same else []
        top = P[:, 2].max() if len(P) else 20; high = float(np.mean([x[2] for x in eb])+mv[2]-hp[2]) if eb else 13.1 if same else float(np.clip(.55*top, 6, 16))
        near = P[(np.abs(P[:, 0]) < 6) & (np.abs(P[:, 2]-high) < 7)] if len(P) else P; front = float(near[:, 1].max()) if len(near) else 12; e = [round(high, 1), round(float(np.clip(max(front+1.5, 14 if same else 8), 8, 24)), 1)]
        if front > 22.5: say(f'  ! something on the head reaches {front:.0f} cm forward at eye height and may be seen from inside; set "eyes" yourself')
    socks = dict(headSocket=dict(bone='head', location=[e[0], e[1], 0], rotation=[0, 0, 0]))
    for n, s in (cfg.get('sockets') or {}).items():
        if s.get('bone') not in base.at: raise Problem(f'"sockets": {n} needs a "bone" of the game')
        socks[n] = dict(bone=s['bone'], location=s.get('location', [0, 0, 0]), rotation=s.get('rotation', [0, 0, 0]))
    show = {g: s for g, s in m.items() if g[0] != '+'}; show.update({'spine': [f'{x} -> {m["+"+x]}' for x in spine]} if spine else {})
    return dict(sk=sk, pos=pos, tri=M['tri'], corner_normal=nrm/np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9), corner_uv=M['corner_uv'], mat=M['mat'], joints=J2, weights=W2, sockets=socks, eyes=e, map=show, follow=follow, height=float(tall*k), scale=float(k), missing=[b for b in B.WANTED if b not in m], same=same, jiggle=jig)
def jiggle(cfg, idx, J, W, say):
    """ "jiggle" in model.json -> [dict(part, bone, stiffness, damping, reach, share = how much of each point should bounce)]; convert() finds the anchor"""
    out = []; spec = cfg.get('jiggle') or {}
    if not spec:
        own = np.bincount(J.ravel(), W.ravel(), len(idx)); soft = [n for n, i in idx.items() if B.SOFT.search(n) and own[i] > 0]
        if soft: say(f'  the model has bones for soft parts ({", ".join(soft[:6])}{" ..." if len(soft) > 6 else ""}); "jiggle" in model.json makes them bounce')
        return out
    for part, s in spec.items():
        if part not in B.JIGGLE: raise Problem(f'"jiggle": {part} is none of ' + ', '.join(B.JIGGLE))
        bone, hz, ratio, reach = B.JIGGLE[part]; hz, ratio, reach = float(s.get('bounce', hz)), float(s.get('damping', ratio)), float(s.get('reach', reach)); share = np.zeros(len(idx))
        if not (.3 <= hz <= 10 and 0 <= ratio <= 2 and 0 < reach <= 30): raise Problem(f'"jiggle": {part} needs "bounce" 0.3 to 10 (Hz), "damping" 0 to 2 and "reach" up to 30 (cm)')
        for n, f in (s.get('skin') or {}).items():
            if n not in idx: raise Problem(f'"jiggle": {part}: the model has no bone called {n}')
            share[idx[n]] = float(f)
        w = np.clip((W*share[J]).sum(1), 0, 1)
        if not (w > .01).any(): raise Problem(f'"jiggle": {part} has no skin; name the model\'s bones under "skin", with how much of their weight bounces')
        om = 2*np.pi*hz; out.append(dict(part=part, bone=bone, stiffness=om*om, damping=2*ratio*om, reach=reach, bounce=hz, ratio=ratio, share=w))
    return out
def carry(sk, jig):
    """rest pose: each jiggle carrier exactly on its anchor, as the post-process blueprint puts it (rig.settle)"""
    if not jig: return sk
    R, T = sk.R.copy(), sk.T.copy()
    for j in jig: b, a = sk.at[j['bone']], sk.at[j['anchor']]; p = sk.parents[b]; R[b] = sk.GR[p].T@sk.GR[a]; T[b] = sk.GR[p].T@(sk.GT[a]-sk.GT[p])
    s = rig.Skeleton(sk.names, sk.parents, R, T); s.post = [(sk.at[j['bone']], sk.at[j['anchor']]) for j in jig]; return s
def depth(parent, i):
    d = 0
    while parent[i] >= 0 and d < 999: i = parent[i]; d += 1
    return d
