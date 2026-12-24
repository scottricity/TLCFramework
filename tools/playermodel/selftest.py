"""Checks the player model tool without Unreal and Blender, in a few seconds: python selftest.py. Run it after a game update and after changes here."""
import sys, numpy as np, rig, convert, bones as B, poses, stranger
done = 0
def ok(c, what):
    global done
    if not c: sys.exit('FAILED: ' + what)
    done += 1; print('ok  ' + what)
D = rig.default(); base = D['sk']; quiet = lambda *a: None
ok(len(base.names) == 343 and all(b in base.at for b in B.CORE), 'the game\'s rig has 343 bones, among them every one the tool works with')
ok(len(D['slots']) == 8 and str(D['slots'][7]) == 'MI_Player_Character_Scarf', 'and eight material slots')
scaled = [n for n, m in zip(base.names, D['modes']) if rig.MODES[m] == 'AnimationScaled']; ok(all(b in scaled for b in B.CORE if not b.startswith('ball')), 'the game still takes bone lengths from the model')
P = poses.all_poses(D); ok(len(P) == 7, 'the clips for the preview can be read')
# the default player on its own rig comes out as it went in
def as_model(d): F = np.diag([1, -1, 1]); return dict(pos=d['pos']@F, tri=d['tri'], corner_normal=(d['nrm']@F)[d['tri']].reshape(-1, 3), corner_uv=d['uv'][d['tri'], 0].reshape(-1, 2), mat=d['mat'], joints=d['joints'], weights=d['weights'], bones=np.array(base.names), parent=np.array(base.parents), head=base.GT@F, tail=base.GT@F)
R = convert.convert(as_model(D), None, {}, D, quiet); ok(np.abs(R['sk'].GT-base.GT).max() < .05 and np.abs(R['pos']-D['pos']).max() < .05, 'the default player comes out as it went in (0.05 cm)')
# a foreign rig
for t in (dict(), dict(legs=.8, arms=1.2, hips=.8, turn=0, tpose=False), dict(legs=1, arms=1, hips=1.4, turn=180)):
    M, GT = stranger.make(D, **t); R = convert.convert(M, None, {}, D, quiet); sk = R['sk']; k = R['scale']*1.3; off = [np.linalg.norm((sk.GT[sk.at[a]]-sk.GT[sk.at[b]])-(GT[sk.at[a]]-GT[sk.at[b]])*k) for a, b in (('calf_l', 'foot_l'), ('upperarm_r', 'hand_r'), ('thigh_r', 'calf_r'), ('neck_01', 'head'), ('upperarm_l', 'thigh_l'), ('index_02_l', 'hand_l'))]
    ok(max(off) < .3 and convert.straight(base, sk, D['modes'])[0] < .01, f'foreign rig {t or "in T-pose"}: joints where the model has them ({max(off):.2f} cm), all in the directions the clips expect')
    a, GR, G = poses.posed(D, sk, R['pos'], R['joints'], R['weights'], P[0][1]); ok(abs(a[:, 2].min()-D['pos'][:, 2].min()) < .1, '  it stands on the ground')
    for label, fr in P[2:]:
        _, g1, _ = poses.posed(D, sk, R['pos'][:1], R['joints'][:1], R['weights'][:1], fr); _, g2, _ = poses.posed(D, base, D['pos'][:1], D['joints'][:1], D['weights'][:1], fr)
        if np.abs(g1-g2).max() > 1e-6: sys.exit('FAILED: turned differently in ' + label)
    ok(True, '  every bone is turned as the default player\'s in all clips')
ok('hand_l' in R['map'] and R['map']['spine'][0].endswith('spine_01'), 'and the bones are named in the report')
# names used by other programs. (bones, parents by name)
def rigged(*lines):
    n, p = [], []
    for l in lines:
        up = None
        for x in l.split(' > '):
            if x not in n: n.append(x); p.append(n.index(up) if up else -1)
            up = x
    return n, p
def limbs(f, arm, leg): return [f(s, x) for s in 'lr' for x in (arm, leg)]
def expect(what, n, p, want):
    m = B.guess(n, p, np.ones(len(n))); bad = {k: (m.get(k), v) for k, v in want.items() if m.get(k) != v}; ok(not bad and not [b for b in B.NEEDED if b not in m] and len(m['spine']) > 0, f'{what} {bad or ""}')
def names(style, pelvis, spine, arm, hand, thumb, leg):
    out = []
    for s in 'lr': c = [style(s, x) for x in arm]; out += [' > '.join([pelvis]+spine[:-2]+c+[style(s, x) for x in f]) for f in (hand, thumb)]+[' > '.join([pelvis]+[style(s, x) for x in leg])]
    return [' > '.join([pelvis]+spine)]+out
full = ('upperarm_l', 'lowerarm_r', 'hand_l', 'thigh_l', 'calf_r', 'foot_l', 'index_01_l', 'index_03_r', 'thumb_02_l')
def case(what, style, pelvis, spine, arm, hand, thumb, leg):
    n, p = rigged(*names(style, pelvis, spine, arm, hand, thumb, leg)); f = lambda s, x: style(s, x)
    want = dict(pelvis=pelvis, neck_01=spine[-2], head=spine[-1], clavicle_l=f('l', arm[0]), upperarm_l=f('l', arm[1]), upperarm_r=f('r', arm[1]), lowerarm_r=f('r', arm[2]), hand_l=f('l', arm[3]), thigh_l=f('l', leg[0]), calf_r=f('r', leg[1]), foot_l=f('l', leg[2]), ball_r=f('r', leg[3]), index_01_l=f('l', hand[-3]), index_03_r=f('r', hand[-1]), thumb_02_l=f('l', thumb[1])); expect(what, n, p, want)
case('Mixamo names', lambda s, x: 'mixamorig:'+dict(l='Left', r='Right')[s]+x, 'mixamorig:Hips', ['mixamorig:Spine', 'mixamorig:Spine1', 'mixamorig:Spine2', 'mixamorig:Neck', 'mixamorig:Head'], ['Shoulder', 'Arm', 'ForeArm', 'Hand'], ['HandIndex1', 'HandIndex2', 'HandIndex3'], ['HandThumb1', 'HandThumb2', 'HandThumb3'], ['UpLeg', 'Leg', 'Foot', 'ToeBase'])
case('VRM names', lambda s, x: f'J_Bip_{s.upper()}_{x}', 'J_Bip_C_Hips', ['J_Bip_C_Spine', 'J_Bip_C_Chest', 'J_Bip_C_UpperChest', 'J_Bip_C_Neck', 'J_Bip_C_Head'], ['Shoulder', 'UpperArm', 'LowerArm', 'Hand'], ['Index1', 'Index2', 'Index3'], ['Thumb1', 'Thumb2', 'Thumb3'], ['UpperLeg', 'LowerLeg', 'Foot', 'ToeBase'])
case('Rigify names', lambda s, x: f'{x}.{s.upper()}', 'pelvis', ['spine', 'spine.001', 'chest', 'neck', 'head'], ['shoulder', 'upper_arm', 'forearm', 'hand'], ['f_index.01', 'f_index.02', 'f_index.03'], ['thumb.01', 'thumb.02', 'thumb.03'], ['thigh', 'shin', 'foot', 'toe'])
case('Unreal mannequin names', lambda s, x: f'{x}_{s}', 'pelvis', ['spine_01', 'spine_02', 'spine_03', 'neck_01', 'head'], ['clavicle', 'upperarm', 'lowerarm', 'hand'], ['index_metacarpal', 'index_01', 'index_02', 'index_03'], ['thumb_01', 'thumb_02', 'thumb_03'], ['thigh', 'calf', 'foot', 'ball'])
case('Biped names', lambda s, x: f'Bip001 {s.upper()} {x}', 'Bip001 Pelvis', ['Bip001 Spine', 'Bip001 Spine1', 'Bip001 Neck', 'Bip001 Head'], ['Clavicle', 'UpperArm', 'Forearm', 'Hand'], ['Finger1', 'Finger11', 'Finger12'], ['Finger0', 'Finger01', 'Finger02'], ['Thigh', 'Calf', 'Foot', 'Toe0'])
case('Daz names', lambda s, x: s+x, 'pelvis', ['abdomenLower', 'abdomenUpper', 'chestLower', 'neckLower', 'head'], ['Collar', 'ShldrBend', 'ForearmBend', 'Hand'], ['Index1', 'Index2', 'Index3'], ['Thumb1', 'Thumb2', 'Thumb3'], ['ThighBend', 'Shin', 'Foot', 'Toe'])
case('Character Creator names', lambda s, x: f'CC_Base_{s.upper()}_{x}', 'CC_Base_Hip', ['CC_Base_Waist', 'CC_Base_Spine01', 'CC_Base_Spine02', 'CC_Base_NeckTwist01', 'CC_Base_Head'], ['Clavicle', 'Upperarm', 'Forearm', 'Hand'], ['Index1', 'Index2', 'Index3'], ['Thumb1', 'Thumb2', 'Thumb3'], ['Thigh', 'Calf', 'Foot', 'ToeBase'])
case('MMD names', lambda s, x: dict(l='左', r='右')[s]+x, '下半身', ['上半身', '上半身2', '首', '頭'], ['肩', '腕', 'ひじ', '手首'], ['人指１', '人指２', '人指３'], ['親指０', '親指１', '親指２'], ['足', 'ひざ', '足首', 'つま先'])
n, p = rigged('センター > 下半身', *[f'センター > 上半身 > 上半身2 > {x}' for x in ('首 > 頭', '左肩 > 左腕 > 左ひじ > 左手首', '右肩 > 右腕 > 右ひじ > 右手首')], *[f'センター > 下半身 > {s}足 > {s}ひざ > {s}足首' for s in '左右'])
m = B.guess(n, p, np.ones(len(n))); ok(m['pelvis'] == '下半身' and m['spine'] == ['上半身', '上半身2'] and m['upperarm_l'] == '左腕' and m['thigh_r'] == '右足', 'a rig whose spine does not hang on the hips')
# mistakes are told, not built
def refused(what, text, **c):
    M, _ = stranger.make(D); drop = c.pop('drop', None)
    if drop: M['bones'] = np.array([f'bone{i}' if n.endswith(drop) else n for i, n in enumerate(M['bones'].tolist())])
    try: convert.convert(M, None, c, D, quiet)
    except convert.Problem as x: ok(text in str(x), what); return
    sys.exit('FAILED: ' + what)
refused('a missing forearm is refused and named', 'lowerarm_l', drop='LeftForeArm'); refused('a wrong bone name in model.json too', 'no bone called', bones=dict(head='Kopf')); refused('and a bone the game does not have', 'not a bone of the game', bones=dict(tail='mixamorig:Hips'))
M, _ = stranger.make(D); M['bones'] = np.array([n.replace('LeftForeArm', 'odd') for n in M['bones'].tolist()]); R = convert.convert(M, None, dict(bones=dict(lowerarm_l='mixamorig:odd')), D, quiet); ok(R['map']['lowerarm_l'] == 'mixamorig:odd', 'named in model.json it works')
R = convert.convert(M, None, dict(bones=dict(lowerarm_l='mixamorig:odd'), height=170), D, quiet); ok(abs(R['height']-170) < .1, 'a height in centimetres is kept')
# jiggle: the carriers take skin, and without the springs' motion everything moves exactly as before (the preview imitates the post-process blueprint)
M, _ = stranger.make(D); R0 = convert.convert(M, None, {}, D, quiet); R1 = convert.convert(M, None, dict(jiggle=dict(breast_l=dict(skin={'mixamorig:Spine2': .5}), butt_r=dict(skin={'mixamorig:Hips': 3}))), D, quiet)
on = [base.at[j['bone']] for j in R1['jiggle']]; ok(len(on) == 2 and all((R1['weights'][R1['joints'] == b] > 0).any() for b in on) and np.allclose(R1['weights'].sum(1), 1) and R1['joints'].shape[1] == 8, 'jiggle: the carriers take skin, still eight bones per point')
pose = lambda R, f: rig.skin(R['sk'], *rig.play(base, D['modes'], R['sk'], f), R['pos'], R['joints'], R['weights'])
ok(max(np.abs(pose(R1, f)-pose(R0, f)).max() for _, f in P) < .01, 'and in every pose of the preview it moves as without jiggle')
ok(all(np.allclose(R1['sk'].GT[base.at[j['bone']]], R1['sk'].GT[base.at[j['anchor']]]) for j in R1['jiggle']), 'each carrier rests on its anchor')
refused('an unknown jiggle part is refused', 'none of', jiggle=dict(nose={})); refused('a jiggle part without skin too', 'no skin', jiggle=dict(breast_l={}))
print(done, 'checks passed')
