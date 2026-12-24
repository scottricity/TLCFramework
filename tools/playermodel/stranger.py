"""A test model with a foreign rig, made from the default player: other bone names (Mixamo's), T-pose, three spine bones, no helper bones, other proportions, turned
sideways. Used by selftest.py, because the converter has to bring exactly such a thing back to the game's skeleton."""
import numpy as np, rig
from rig import between
FING = {'thumb': 'Thumb', 'index': 'Index', 'middle': 'Middle', 'ring': 'Ring', 'pinky': 'Pinky'}
NAMES = {'pelvis': 'Hips', 'spine_01': 'Spine', 'spine_03': 'Spine1', 'spine_05': 'Spine2', 'neck_01': 'Neck', 'head': 'Head'}
for s, S in (('l', 'Left'), ('r', 'Right')):
    NAMES.update({f'clavicle_{s}': S+'Shoulder', f'upperarm_{s}': S+'Arm', f'lowerarm_{s}': S+'ForeArm', f'hand_{s}': S+'Hand', f'thigh_{s}': S+'UpLeg', f'calf_{s}': S+'Leg', f'foot_{s}': S+'Foot', f'ball_{s}': S+'ToeBase'})
    NAMES.update({f'{f}_0{i}_{s}': f'{S}Hand{F}{i}' for f, F in FING.items() for i in (1, 2, 3)})
def make(D, legs=1.12, arms=.92, hips=1.15, turn=90, tpose=True):
    """-> (what extract.py would write, scale-free joints in the game's axes)"""
    sk = D['sk']; T = sk.T.copy(); R = sk.R.copy(); at = sk.at
    for n, i in at.items():
        p = sk.names[sk.parents[i]] if sk.parents[i] >= 0 else ''
        if p[:-2] in ('thigh', 'calf'): T[i] = T[i]*legs
        if p[:-2] in ('upperarm', 'lowerarm'): T[i] = T[i]*arms
        if n[:-2] == 'thigh': T[i] = T[i]*hips
    GR, GT = sk.fk(R, T)
    if tpose:
        for s, d in (('l', 1), ('r', -1)):                             # upper arm straight out, elbow straight
            for b, c in (('upperarm', 'lowerarm'), ('lowerarm', 'hand')):
                i, j = at[f'{b}_{s}'], at[f'{c}_{s}']; P = GR[sk.parents[i]]; R[i] = P.T@between(GT[j]-GT[i], [d, 0, 0])@GR[i]; GR, GT = sk.fk(R, T)
    pos = rig.skin(sk, GR, GT, D['pos'], D['joints'], D['weights'])
    M = np.einsum('nij,nkj->nik', GR, sk.GR); main = D['joints'][np.arange(len(pos)), D['weights'].argmax(1)]; nrm = np.einsum('nij,nj->ni', M[main], D['nrm'])
    names = ['Armature_Root']+list(NAMES.values()); src = [None]+[at[k] for k in NAMES]; back = {k: i+1 for i, k in enumerate(NAMES)}; par = [-1]; near = np.zeros(len(sk.names), 'i4')
    def up(i):
        while i >= 0 and sk.names[i] not in back: i = sk.parents[i]
        return back[sk.names[i]] if i >= 0 else 1
    for i in range(len(sk.names)): near[i] = up(i)
    par += [up(sk.parents[i]) if n != 'pelvis' else 0 for n, i in ((n, at[n]) for n in NAMES)]
    head = np.array([[0, 0, 0]]+[GT[i] for i in src[1:]]); a = np.radians(turn); c, s = np.cos(a), np.sin(a); F = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])@np.diag([1, -1, 1])
    J, W = near[D['joints']], D['weights'].copy()
    names = ['mixamorig:'+n if n != 'Armature_Root' else n for n in names]; q = np.zeros((len(D['tri']), 1))
    return dict(pos=(pos@F.T).astype('f4')*1.3, tri=D['tri'], corner_normal=(nrm@F.T)[D['tri']].reshape(-1, 3), corner_uv=D['uv'][D['tri'], 0].reshape(-1, 2)*[1, -1]+[0, 1], mat=D['mat'], joints=J, weights=W, bones=np.array(names), parent=np.array(par), head=head@F.T*1.3, tail=head@F.T*1.3), GT
