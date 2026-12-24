"""Draws the painted boat, character, guns and Felis without the game, on the game's own models. A guide for colours and placement: wear, dirt, gloss and
the game's light are not imitated."""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from PIL import Image, ImageDraw, ImageFont
from layout import PARTS
BOAT = 'AssetSets/LargeBoat/Meshes/MErged/'; GUN = 'AssetSets/Weapons/Weapon_Bolt_01/Weapon_bolt_rifle/'
# model -> {part of a slot's name: painted part}
MODELS = {
 'hull': ('AssetSets/Channel37/Large_Boat_Carpe/Large_Boat/Boat_Textures/Hull_Hull_Geo', {'Hull': 'Boat/Hull'}),
 'deck': (BOAT + 'SM_Deck', {'M_Deck': 'Boat/Deck'}),
 'tower': (BOAT + 'SM_Merge_MiddleSection', {'Tower': 'Boat/Tower'}),
 'cockpit': (BOAT + 'SM_Merge_Cockpit', {}),
 'you': ('Characters/Mechanical_Light_01_A/SKM_PlayerCharacter', {x: 'Character/' + y for x, y in dict(Head='Head', Torso='Torso', Arms='Arms', Legs='Legs', Scarf='Scarf').items()}),
 'rifle': (GUN + 'SK_Boltgun_762_Merged', {'receiver762': 'Weapon_Bolt/Receiver'}),
 'sniper': (GUN + 'SK_50cal_boltrifle_MergedMaterial', {'receiver762': 'Weapon_Bolt_50cal/Receiver'}),
 'pistol': (GUN + 'SK_Boltgun_Pistol', {'receiver762': 'Weapon_BoltPistol/Receiver'}),
 'felis': ('Character/Ball_Robot_Baby/SK_RollerBaby_Paint', {'Felis': 'Felis/Felis'}),
 'bucket': ('AssetSets/Channel37/Large_Boat_Carpe/Large_Boat/BoatCustomization/PaintBucket/SM_PaintBucket', {'': 'Bucket'}),
}
def model(name):
    """positions, normals, paint coordinates, [(part or None, triangles)]; kept in cache/ after the first time"""
    f = f'{HERE}/cache/{name}.npz'
    if not os.path.exists(f):
        import material, mesh
        path, slots = MODELS[name]; m = mesh.load(material.Package(path), 0); os.makedirs(HERE + '/cache', exist_ok=True); d = dict(pos=m['pos'].astype('f4'), nrm=np.asarray(m['nrm'])[:, :3].astype('f4'), uv=m['uv'][:, min(2, m['uv'].shape[1]-1)].astype('f4')); names = []
        for i, s in enumerate(m['sections']):
            slot = str(m['slots'][s['material']][0]); d[f't{i}'] = np.asarray(m['idx']).reshape(-1)[s['first']:s['first']+3*s['tris']].reshape(-1, 3).astype('i4'); names.append(next((p for k, p in slots.items() if k in slot), ''))
        np.savez_compressed(f, names=np.array(names), **d)
    z = np.load(f); return z['pos'], z['nrm'], z['uv'], [(str(n) or None, z[f't{i}']) for i, n in enumerate(z['names'])]
_grid = {}
def grid(n, m):
    """points spread over a triangle: n along its longest side, m across -> weights of the three corners"""
    if (n, m) not in _grid: a, t = np.meshgrid((np.arange(n)+.5)/n, (np.arange(m)+.5)/m); a, t = a.ravel(), t.ravel(); _grid[n, m] = np.stack([(1-t)*(1-a), (1-t)*a, t], 1).astype('f4')
    return _grid[n, m]
def render(names, look, up, W, H, tex, base, box=None, back=(58, 62, 68), clear=False):
    """look: the way the camera points; tex: {part: RGBA}, base: {part: colour}"""
    look = np.array(look, float)/np.linalg.norm(look); right = np.cross(up, look); right /= np.linalg.norm(right); upv = np.cross(look, right); S = 2; W *= S; H *= S; M = [model(n) for n in names]
    P = [np.stack([m[0] @ right, -(m[0] @ upv), m[0] @ look], 1) for m in M]; used = np.concatenate([p[np.unique(np.concatenate([t for _, t in m[3]]))] for p, m in zip(P, M)])
    lo, hi = used.min(0), used.max(0); s = min((W-24)/(hi[0]-lo[0]), (H-24)/(hi[1]-lo[1])); off = np.array([W/2-s*(lo[0]+hi[0])/2, H/2-s*(lo[1]+hi[1])/2]); light = -look*.75 + upv*.55 - right*.35; light /= np.linalg.norm(light)
    zb = np.full(W*H, 1e18, 'f8'); img = np.tile(np.array(back, 'f4'), (W*H, 1)); hit = np.zeros(W*H, bool)
    for (pos, nrm, uv, secs), p in zip(M, P):
        q = np.concatenate([p[:, :2]*s+off, p[:, 2:]], 1).astype('f4'); shade = nrm @ light; shade2 = nrm @ look
        for part, T in secs:
            T = T[shade2[T].min(1) < .35]                                     # not what faces away from the camera
            a = q[T][:, :, :2]; e = np.stack([np.linalg.norm(a[:, i]-a[:, j], axis=1) for i, j in ((0, 1), (1, 2), (2, 0))], 1); big = e.argmax(1)
            T = T[np.arange(len(T))[:, None], (big[:, None]+np.arange(3)) % 3]; a = q[T][:, :, :2]; e = e.max(1)                  # longest side first
            u1, u2 = a[:, 1]-a[:, 0], a[:, 2]-a[:, 0]; high = np.abs(u1[:, 0]*u2[:, 1]-u1[:, 1]*u2[:, 0])/np.maximum(e, 1e-6)
            size = lambda v: np.minimum(np.ceil(np.log2(np.maximum(v*1.25, 1))), 12).astype(int); lv = size(e)*16+size(high)
            t = tex.get(part); c0 = np.array(base.get(part, (92, 94, 96)), 'f4')
            if t is not None: t = np.asarray(t); th, tw = t.shape[:2]
            for l in np.unique(lv):
                g = grid(2**(l//16), 2**(l % 16)); idx = np.nonzero(lv == l)[0]; step = max(1, 1_000_000//len(g))
                for o in range(0, len(idx), step):
                    k = T[idx[o:o+step]]; xyz = np.einsum('gc,tcx->tgx', g, q[k]).reshape(-1, 3); x = xyz[:, 0].astype('i4'); y = xyz[:, 1].astype('i4'); ok = (x >= 0) & (x < W) & (y >= 0) & (y < H); at = y*W+x
                    ok[ok] = xyz[ok, 2] < zb[at[ok]]; ok = np.nonzero(ok)[0]
                    if not len(ok): continue
                    ok = ok[np.argsort(-xyz[ok, 2])]; at = at[ok]; sh = np.abs(np.einsum('gc,tc->tg', g, shade[k]).reshape(-1)[ok]); c = np.broadcast_to(c0, (len(ok), 3)).copy()
                    if t is not None:
                        u = np.einsum('gc,tcx->tgx', g, uv[k]).reshape(-1, 2)[ok]
                        if part == 'Boat/Deck' and not tex.get('deck repeats'): u = u - [.55, 0]; see = (u[:, 0] >= 0) & (u[:, 0] < 1)      # this shader shows the picture once, on the foredeck
                        else: see = np.ones(len(u), bool)
                        s4 = t[(u[:, 1] % 1*th).astype(int) % th, (u[:, 0] % 1*tw).astype(int) % tw].astype('f4'); al = s4[:, 3:]/255*see[:, None]; c = c*(1-al)+s4[:, :3]*al
                    zb[at] = xyz[ok, 2]; img[at] = c*(.38+.72*sh)[:, None]; hit[at] = True
    a = np.clip(img, 0, 255).astype('u1').reshape(H, W, 3)
    if clear: a = np.dstack([a, hit.reshape(H, W).astype('u1')*255]); return Image.fromarray(a, 'RGBA').resize((W//S, H//S), Image.BOX)
    return Image.fromarray(a).resize((W//S, H//S), Image.BOX)
def light(tex):
    """smaller copies are plenty for a preview, and do not flicker"""
    return {k: v if not isinstance(v, Image.Image) else v.resize((max(1, v.width//(4 if v.width > 4096 else 2)), max(1, v.height//(4 if v.width > 4096 else 2))), Image.BOX) for k, v in tex.items()}
def icon(tex, base):
    im = render(['bucket'], (-.95, .27, -.38), (0, 0, 1), 236, 236, tex, base, clear=True); o = Image.new('RGBA', (256, 256), (0, 0, 0, 0)); o.alpha_composite(im, (10, 10)); return o
def sheet(tex, base, file, title=''):
    from concurrent.futures import ThreadPoolExecutor
    tex = light(tex); up = (0, 0, 1); ship = ['hull', 'deck', 'tower', 'cockpit']
    V = [('Boat, port side', ship, (0, 1, -.12), up, 0, 26, 940, 330), ('Boat, starboard side', ship, (0, -1, -.12), up, 0, 382, 940, 330), ('Boat, from above (bow to the right)', ship, (0.0001, 0, -1), (0, -1, 0), 0, 738, 940, 340), ('Boat, from the front', ship, (-1, .55, -.35), up, 950, 26, 460, 330),
         ('Boat, from behind', ship, (1, -.45, -.4), up, 950, 382, 460, 330), ('You, front', ['you'], (0, -1, 0), up, 1420, 26, 360, 526), ('You, back', ['you'], (0, 1, 0), up, 1420, 578, 360, 500),
         ('Rifle', ['rifle'], (0, 1, 0), up, 950, 738, 460, 110), ('.50 rifle', ['sniper'], (0, 1, 0), up, 950, 874, 460, 90), ('Pistol', ['pistol'], (0, 1, 0), up, 950, 990, 150, 88), ('Felis', ['felis'], (-.3, -1, -.35), up, 1110, 990, 150, 88), ('Bucket', ['bucket'], (-.95, .27, -.38), up, 1270, 990, 140, 88)]
    out = Image.new('RGB', (1790, 1366), (32, 34, 38)); d = ImageDraw.Draw(out)
    try: F = ImageFont.truetype('segoeui.ttf', 15)
    except OSError: F = None
    with ThreadPoolExecutor(4) as ex: R = list(ex.map(lambda v: render(v[1], v[2], v[3], v[6], v[7], tex, base), V))
    for v, im in zip(V, R): out.paste(im, (v[4]+4, v[5])); d.text((v[4]+6, v[5]-21), v[0], fill=(225, 225, 225), font=F)
    x = 4; y = 1106; d.text((6, y-21), 'Textures' + (': ' + title if title else ''), fill=(225, 225, 225), font=F)
    for p in PARTS:
        t = tex.get(p)
        if t is None or PARTS[p].get('same'): continue
        h = 104 if t.width > 2*t.height else 122; w = round(h*t.width/t.height)
        if x+w > 1786: x = 4; y += 128
        im = Image.new('RGBA', t.size, tuple(int(c) for c in base[p])+(255,)); im.alpha_composite(t); out.paste(im.convert('RGB').resize((w, h), Image.BOX), (x, y)); d.text((x+4, y+2), p, fill=(255, 255, 255), font=F, stroke_width=2, stroke_fill=(0, 0, 0)); x += w+6
    out.save(file); return out
