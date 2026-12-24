"""The poses in the preview: real clips of the game, and a stride made by hand (the walking clips are packed in a way this tool cannot read)."""
import numpy as np, rig
CLIPS = [('Tool', 'Animations/Tools/AS_Tool_Base_Pose', 0), ('Rifle', 'Animations/Rifle/AS_Rifle_Aim', 0), ('Binoculars', 'Animations/Scopes/AS_Binoculars_LookInto_Pose', 0), ('Melee', 'Animations/Unarmed/AS_Crowbar_Melee2', 14), ('Seated', 'Characters/Mannequins/Animations/Manny/MM_Jetski_Idle', 0)]
UPPER = ('Melee',)                                                     # clips made for the upper body only; the game plays them over the legs of another
def clean(base, frame, upper):
    out = {}
    for b, (q, t) in frame.items():
        if b not in base.at or np.abs(q[:3]).max() < 1e-6: continue    # an empty track
        i = base.at[b]
        while upper and i >= 0 and base.names[i] != 'spine_01': i = base.parents[i]
        if i >= 0: out[b] = (q, t if np.abs(t).max() > 1e-6 else base.T[base.at[b]])
    return out
def all_poses(D):
    """-> [(label, frame)]: a frame gives local rotations and translations made for the default player"""
    base = D['sk']; rest = {b: (rig.matq(base.R[i]), base.T[i]) for i, b in enumerate(base.names)}; out = [('Rest pose of the game', rest)]
    def turned(turns, drop=0):
        """turns: {bone: degrees about the player's side axis}, on top of the rest pose, in the model's space"""
        f = dict(rest); GR = {}
        for i, b in enumerate(base.names):
            p = base.parents[i]; P = GR[base.names[p]] if p >= 0 else np.eye(3); a = np.radians(turns.get(b, 0)); c, s = np.cos(a), np.sin(a); X = np.array([[1, 0, 0], [0, c, -s], [0, s, c]]); GR[b] = P@base.R[i]
            if b in turns: GR[b] = X@GR[b]; f[b] = (rig.matq(P.T@GR[b]), base.T[i])
        if drop: f['pelvis'] = (f['pelvis'][0], f['pelvis'][1]-[0, 0, drop])
        return f
    out.append(('Stride', turned(dict(thigh_l=35, calf_l=-25, thigh_r=-18, calf_r=-35, foot_r=10, upperarm_l=-30, upperarm_r=30, lowerarm_r=25, spine_02=-4), 5)))
    for label, c, n in CLIPS: F = rig.clip(c)[1]; out.append((label, {**rest, **clean(base, F[min(n, len(F)-1)], label in UPPER)}))
    return out
def posed(D, sk, pos, J, W, frame):
    GR, GT = rig.play(D['sk'], D['modes'], sk, frame); return rig.skin(sk, GR, GT, pos, J, W), GR, GT
