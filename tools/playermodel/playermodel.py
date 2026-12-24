"""Puts another character in the player's place in The Last Caretaker. Guide: framework/PLAYERMODELS.md

  python playermodel.py reference                    the default player as a model to work from, and its bones: exports/PlayerReference
  python playermodel.py new <Name> <model file>      start a player model (.fbx .glb .vrm .blend), any humanoid rig
  python playermodel.py preview <Name>               fit it again after changing model.json, and draw preview.png
  python playermodel.py build <Name>                 make the pak and the menu entry (needs Unreal, some minutes)
  python playermodel.py bones <Name>                 the model's bones and where each one's skin goes
<Name> may also be a folder with a model.json. Nothing here touches the game's folder; framework/install.ps1 does."""
import sys, os, json, re, shutil, subprocess, zlib, struct, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
import rig, convert, bones as B
from convert import Problem
sys.path.insert(0, ROOT + '/tools'); import tlcpaths; PROJ = ROOT + '/ue/PlayerProject'; WORK = ROOT + '/ue/work/player'; MODELS = ROOT + '/playermodels'; FOLDER = '/Game/TLC/PlayerModels'
PAINT = {'Head': 'MI_Player_Character_Head', 'Torso': 'MI_Player_Character_Torso', 'Arms': 'MI_Player_Character_Arms', 'Legs': 'MI_Player_Character_Legs', 'Scarf': 'MI_Player_Character_Scarf'}
KEYS = {'name', 'title', 'author', 'description', 'model', 'height', 'bones', 'eyes', 'sockets', 'materials', 'textures', 'jiggle'}; MKEYS = {'color', 'normal', 'orm', 'tint', 'game', 'paint', 'hide'}
LOW = 0x4000 if os.name == 'nt' else 0                                 # below normal priority, so that a running game is not disturbed

def folder_of(q):
    f = q if os.path.exists(q + '/model.json') else f'{MODELS}/{q}'
    if not os.path.exists(f + '/model.json'): raise Problem(f'no player model called {q}; start one with: python playermodel.py new {q} <model file>')
    return os.path.abspath(f).replace('\\', '/')
def config(f):
    c = json.load(open(f + '/model.json', encoding='utf-8')); n = c.get('name', '')
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]{1,30}', n): raise Problem('"name" must be a short name of letters and digits')
    if set(c)-KEYS: raise Problem(f'unknown in model.json: {", ".join(sorted(set(c)-KEYS))}. Possible: {", ".join(sorted(KEYS))}')
    if not os.path.exists(f'{f}/{c.get("model")}'): raise Problem(f'"model": {c.get("model")} is not in {f}')
    for k, m in (c.get('materials') or {}).items():
        if set(m)-MKEYS: raise Problem(f'material {k}: unknown {", ".join(sorted(set(m)-MKEYS))}. Possible: {", ".join(sorted(MKEYS))}')
        for t in ('color', 'normal', 'orm'):
            if m.get(t) and not os.path.exists(f'{f}/{m[t]}'): raise Problem(f'material {k}: {m[t]} is not in {f}')
        if m.get('tint') and not re.fullmatch(r'#[0-9a-fA-F]{6}', m['tint']): raise Problem(f'material {k}: "tint" must look like #8899aa')
        if m.get('paint') and m['paint'] not in PAINT: raise Problem(f'material {k}: "paint" must be one of {", ".join(PAINT)}')
        if m.get('game') and m['game'].removeprefix('/Game/').lower()+'.uasset' not in rig.archive.LOWER: raise Problem(f'material {k}: {m["game"]} is not in the game')
    p = [m['paint'] for m in (c.get('materials') or {}).values() if m.get('paint')]
    if len(set(p)) < len(p): raise Problem('two materials have the same "paint"; each part of the paint fits one material')
    return c
def run(what, args, log):
    print(f'  {what} ...', flush=True)
    with open(log, 'w', encoding='utf-8', errors='replace') as f: r = subprocess.run(args, stdout=f, stderr=subprocess.STDOUT, creationflags=LOW).returncode
    return r, open(log, encoding='utf-8', errors='replace').read()
def read(f, c):
    """the model through Blender; done again only when the file has changed"""
    w = f'{WORK}/{c["name"]}'; src = f'{f}/{c["model"]}'; most = int(c.get('textures', 2048)); code = zlib.crc32(open(HERE + '/extract.py', 'rb').read()); stamp = f'{src} {os.path.getmtime(src)} {os.path.getsize(src)} {most} {code}'; os.makedirs(w, exist_ok=True)
    if most not in (512, 1024, 2048, 4096): raise Problem('"textures" must be 512, 1024, 2048 or 4096')
    if not (os.path.exists(w + '/stamp.txt') and open(w + '/stamp.txt').read() == stamp):
        for x in ('model.npz', 'stamp.txt'): os.path.exists(f'{w}/{x}') and os.remove(f'{w}/{x}')
        r, t = run(f'reading {c["model"]} with Blender', [tlcpaths.BLENDER, '-b', '--factory-startup', '--disable-autoexec', '--python-exit-code', '1', '--python', HERE + '/extract.py', '--', src, w, str(most)], w + '/read.log')
        said = [l for l in t.splitlines() if l.startswith('!')]
        if r or not os.path.exists(w + '/model.npz'): raise Problem('the model could not be read:\n' + ('\n'.join(l[2:] for l in said) or t[-900:]))
        open(w + '/said.txt', 'w', encoding='utf-8').write('\n'.join(said)); open(w + '/stamp.txt', 'w').write(stamp)
    [print('  ' + l) for l in open(w + '/said.txt', encoding='utf-8').read().splitlines() if l]
    return w, dict(np.load(w + '/model.npz')), json.load(open(w + '/model.json'))
def fitted(f, c):
    w, M, info = read(f, c); D = rig.default(); R = convert.convert(M, info, c, D); mats = c.get('materials') or {}; names = [m['name'] for m in info['materials']]
    for k in mats:
        if k not in names: raise Problem(f'"materials": the model has no material called {k}. It has: {", ".join(names)}')
    for k, m in enumerate(info['materials']):
        o = mats.get(m['name'], {})
        m['files'] = {t: f'{f}/{o[t]}' if o.get(t) else f'{w}/{k}_{s}.png' for t, s in (('color', 'C'), ('normal', 'N'), ('orm', 'ORM'))}; m['own'] = o
        if m['see_through'] and not o.get('hide'): print(f'  ! {m["name"]}: see-through parts become solid in the game. Use "hide": true to leave the material out')
    hide = [k for k, m in enumerate(info['materials']) if m['own'].get('hide')]; keep = ~np.isin(R['mat'], hide)
    if not keep.any(): raise Problem('every material is hidden')
    R['tri'], R['mat'] = R['tri'][keep], R['mat'][keep]; k3 = np.repeat(keep, 3); R['corner_normal'], R['corner_uv'] = R['corner_normal'][k3], R['corner_uv'][k3]
    used = np.unique(R['tri']); new = np.zeros(len(R['pos']), 'i4'); new[used] = np.arange(len(used)); R['tri'] = new[R['tri']]; [R.__setitem__(x, R[x][used]) for x in ('pos', 'joints', 'weights')]
    return w, D, R, info
def report(R, info):
    m = R['map']; line = lambda *x: any(b in m for b in x) and print('  ' + ', '.join(f'{b} <- {m[b]}' for b in x if b in m))
    print(f'  {len(R["pos"])} points, {len(R["tri"])} triangles, {len(info["materials"])} materials' + ('; it already uses the game\'s rig' if R['same'] else ''))
    if not R['same']:
        line('pelvis', 'neck_01', 'head'); 'spine' in m and print('  spine: ' + ', '.join(m['spine'])); line(*B.SPINE)
        for s in 'lr': line(*[f'{x}_{s}' for x in ('clavicle', 'upperarm', 'lowerarm', 'hand', 'thigh', 'calf', 'foot', 'ball')])
        print(f'  fingers: {sum(1 for b in m if re.match("(thumb|index|middle|ring|pinky)_0", b))} of 30 joints')
        if R['follow']: print('  other bones follow: ' + ', '.join(f'{a} -> {b}' for a, b in list(R['follow'].items())[:14]) + (f' and {len(R["follow"])-14} more (python playermodel.py bones)' if len(R['follow']) > 14 else ''))
    if R['missing']: print('  not in the model, so stiffer: ' + ', '.join(R['missing'][:10]) + (' ...' if len(R['missing']) > 10 else ''))
    if len(R['tri']) > 250000: print('  ! more than 250,000 triangles; the default player has 164,760. Reduce it in Blender')
    print(f'  view: {R["eyes"][0]} cm above and {R["eyes"][1]} cm in front of the head joint')
def preview(f, c, menu=True):
    from PIL import Image, ImageDraw, ImageFont
    import poses
    w, D, R, info = fitted(f, c); report(R, info); sk = R['sk']; P = poses.all_poses(D); out = {}; low = []
    for i, (label, fr) in enumerate(P):
        d, *_ = poses.posed(D, D['sk'], D['pos'], D['joints'], D['weights'], fr); v, GR, GT = poses.posed(D, sk, R['pos'], R['joints'], R['weights'], fr); out[f'default_{i}'], out[f'model_{i}'] = d.astype('f4'), v.astype('f4')
        if i == 1: s = R['sockets']['headSocket']; h = sk.at['head']; out['eye'] = GT[h]+GR[h]@np.array(s['location'])
    # the model as the view sees it: the rest pose without a tilted head
    out['model_view'] = out['model_0']; h = sk.at['head']; GR, GT = rig.play(D['sk'], D['modes'], sk, P[0][1]); out['eye'] = GT[h]+GR[h]@np.array(R['sockets']['headSocket']['location'])
    ref = ROOT + '/exports/SKM_PlayerCharacter/textures/T_MI_Player_'; dm = [(f'{ref}{n}_D.png', (.4, .4, .42)) for n in ('Eyes', 'LCD', 'Head', 'Torso', 'Arms', 'Hands', 'Legs')]+[(ref.replace('T_MI_Player_', 'NewScarf_00_DefaultMaterial_BaseColor.png'), (.5, .15, .02))]
    job = dict(poses=len(P), materials=dict(default=dm, model=[(m['files']['color'], (.6, .6, .6)) for m in info['materials']]))
    np.savez(w + '/preview.npz', job=json.dumps(job), default_tri=D['tri'], default_mat=D['mat'], default_uv=D['uv'][D['tri'], 0].reshape(-1, 2)*[1, -1]+[0, 1], model_tri=R['tri'], model_mat=R['mat'], model_uv=R['corner_uv'], **out)
    for x in ('row0', 'row1', 'row2', 'eye_ahead', 'eye_down', 'menu'): os.path.exists(f'{w}/{x}.png') and os.remove(f'{w}/{x}.png')
    r, t = run('drawing the preview', [tlcpaths.BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '--python', HERE + '/render.py', '--', w + '/preview.npz', w], w + '/draw.log')
    if r or not os.path.exists(w + '/menu.png'): raise Problem('the preview could not be drawn:\n' + t[-900:])
    im = [Image.open(f'{w}/{x}.png').convert('RGBA') for x in ('row0', 'row1', 'row2')]; W, H = im[0].size; head = 26; eh = 270; sheet = Image.new('RGB', (W, 3*(H+head)+eh+head+8), (38, 42, 48)); g = ImageDraw.Draw(sheet)
    try: font = ImageFont.truetype('arial.ttf', 17)
    except OSError: font = ImageFont.load_default()
    for r_, (x, name) in enumerate(zip(im, ('Default player', c.get('title') or c['name'], 'the same from behind'))):
        y = r_*(H+head); g.rectangle((0, y, W, y+head), fill=(24, 27, 31)); g.text((8, y+3), name, font=font, fill=(240, 170, 60)); sheet.paste(x, (0, y+head), x)
        if r_ == 0: [g.text((int(W*(i+.5)/len(P))+(20 if i == 0 else -40), y+3), l if i else 'Rest', font=font, fill=(200, 205, 210)) for i, (l, _) in enumerate(P)]
    y = 3*(H+head); g.rectangle((0, y, W, y+head), fill=(24, 27, 31)); g.text((8, y+3), 'What you see of yourself: straight ahead (should be empty), and looking down. In the rest pose, without the game\'s own head movement', font=font, fill=(240, 170, 60))
    for i, x in enumerate(('eye_ahead', 'eye_down')): e = Image.open(f'{w}/{x}.png').convert('RGBA'); a = np.asarray(e)[..., 3]; sheet.paste(e, (10+i*500, y+head+4), e); g.rectangle((10+i*500, y+head+4, 10+i*500+479, y+head+4+eh-1), outline=(90, 95, 100)); i == 0 and (a > 0).mean() > .02 and print(f'  ! the model covers {(a > 0).mean():.0%} of the view when looking straight ahead; raise the second number of "eyes"')
    sheet.save(f + '/preview.png'); m = Image.open(w + '/menu.png').convert('RGBA'); b = Image.new('RGBA', m.size, (30, 34, 39, 255)); b.alpha_composite(m); b.convert('RGB').save(f + '/picture.png'); print(f'  -> {f}/preview.png')
    return w, D, R, info
def new(name, src):
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]{1,30}', name): raise Problem('the name must be short, letters and digits only')
    f = f'{MODELS}/{name}'; ext = src.lower().rsplit('.', 1)[-1]
    if os.path.exists(f + '/model.json'): raise Problem(f'{f} exists already; use: python playermodel.py preview {name}')
    if ext not in ('fbx', 'glb', 'gltf', 'vrm', 'blend') or not os.path.exists(src): raise Problem(f'{src}: not found, or not .fbx, .glb, .vrm or .blend')
    if ext == 'gltf': raise Problem('a .gltf keeps its textures in other files; save it as .glb first')
    os.makedirs(f, exist_ok=True); shutil.copy(src, f'{f}/model.{ext}')
    c = dict(name=name, title=re.sub(r'(?<=[a-z])(?=[A-Z0-9])', ' ', name), author='', description='', model=f'model.{ext}', height='game', eyes='auto', bones={}, materials={}); json.dump(c, open(f + '/model.json', 'w', encoding='utf-8'), indent=2, ensure_ascii=False)
    print(f'Started {f}'); preview(f, config(f))
def reference():
    """the unmodded player as a model to look at, copy or pose, with the bone list"""
    import csv
    out = ROOT + '/exports/PlayerReference'; os.makedirs(out, exist_ok=True); r = subprocess.run([sys.executable, ROOT + '/tools/export/export.py', rig.PLAYER], cwd=ROOT + '/tools/export')
    if r.returncode: raise Problem('the default player could not be exported')
    shutil.copy(ROOT + '/exports/SKM_PlayerCharacter/SKM_PlayerCharacter.glb', out + '/DefaultPlayer.glb'); D = rig.default(); sk = D['sk']; skin = np.bincount(D['joints'].ravel(), (D['weights'].ravel() > 0), len(sk.names)).astype(int)
    with open(out + '/bones.csv', 'w', newline='', encoding='utf-8') as x:
        q = csv.writer(x); q.writerow(['number', 'bone', 'parent', 'group', 'points of the default player on it', 'length comes from', 'x (left)', 'y (forward)', 'z (up)', 'local x', 'local y', 'local z', 'rotation x', 'rotation y', 'rotation z', 'rotation w'])
        for i, n in enumerate(sk.names): q.writerow([i, n, sk.names[sk.parents[i]] if sk.parents[i] >= 0 else '', group(n), skin[i], {'Animation': 'the clip', 'Skeleton': 'the model', 'AnimationScaled': 'the model'}[rig.MODES[D['modes'][i]]], *np.round(sk.GT[i], 2), *np.round(sk.T[i], 3), *np.round(D['rot'][i], 5)])
    print(f'-> {out}/DefaultPlayer.glb and bones.csv')
def group(n):
    return 'needed' if n in B.NEEDED else 'spine' if n in B.SPINE else 'wanted' if n in B.WANTED else 'filled in' if n in B.CORE else 'end marker' if '_end' in n else 'cloth' if n.startswith('scarf') else 'ik and markers' if n.startswith(('ik_', 'root', 'interaction', 'center')) else 'helper'
def show_bones(f, c):
    w, M, info = read(f, c); D = rig.default(); R = convert.convert(M, info, c, D); n = M['bones'].tolist(); own = np.bincount(M['joints'].ravel(), M['weights'].ravel(), len(n)); back = {v: k for k, v in R['map'].items() if isinstance(v, str)}; back.update(x.split(' -> ') for x in R['map'].get('spine', []))
    for i, x in enumerate(n): print(f'{"  "*convert.depth(M["parent"], i)}{x}' + (f'  = {back[x]}' if x in back else f'  -> {R["follow"][x]}' if x in R['follow'] else ''), '' if own[i] > 0 else '(no skin)')
def project():
    if os.path.exists(PROJ + '/Voyage.uproject'): return
    M = ROOT + '/ue/ModProject'; C = '/Content/Characters/PlayerCharacter/PlayerPaints'; os.makedirs(PROJ + '/Config', exist_ok=True)
    e = open(M + '/Config/DefaultEngine.ini').read(); open(PROJ + '/Config/DefaultEngine.ini', 'w').write(re.sub(r'\[/Script/AndroidFileServerEditor[^\[]*', '', e)); shutil.copy(M + '/Config/DefaultGame.ini', PROJ + '/Config/DefaultGame.ini')
    shutil.copytree(M + C + '/StandIns', PROJ + C + '/StandIns', dirs_exist_ok=True); shutil.copy(M + C + '/M_CustomPaintCharacter.uasset', PROJ + C + '/')
    json.dump(dict(FileVersion=3, EngineAssociation='5.8', Description='Player models. Filled and cooked by tools/playermodel/playermodel.py; stand-ins for the game\'s assets go to chunk 0, which is thrown away.', Plugins=[dict(Name=n, Enabled=e) for n, e in (('PythonScriptPlugin', True), ('EditorScriptingUtilities', True), ('ModelingToolsEditorMode', False), ('PlayerTools', True))]), open(PROJ + '/Voyage.uproject', 'w'), indent=1)
def plugin():
    src = ROOT + '/ue/PlayerTools'; to = PROJ + '/Plugins/PlayerTools'; code = ''.join(open(f'{src}/Source/PlayerTools/{x}').read() for x in ('PlayerTools.cpp', 'PlayerTools.h', 'PlayerTools.Build.cs')); mark = to + '/built.txt'
    if os.path.exists(mark) and open(mark).read() == str(zlib.crc32(code.encode())): return
    shutil.rmtree(WORK + '/plugin', ignore_errors=True); r, t = run('compiling the Unreal tool (only the first time)', [tlcpaths.UE + '/Engine/Build/BatchFiles/RunUAT.bat', 'BuildPlugin', '-WaitForUATMutex', f'-Plugin={src}/PlayerTools.uplugin', f'-Package={WORK}/plugin', '-TargetPlatforms=Win64', '-Rocket'], WORK + '/plugin.log')
    if r: raise Problem('the Unreal tool did not compile:\n' + '\n'.join([l for l in t.splitlines() if 'error' in l.lower()][:10]) + f'\nsee {WORK}/plugin.log')
    shutil.rmtree(to, ignore_errors=True); shutil.copytree(WORK + '/plugin', to, ignore=shutil.ignore_patterns('HostProject')); open(mark, 'w').write(str(zlib.crc32(code.encode())))
def write_mesh(w, D, R, info, c):
    """player.json and player.bin for ue/PlayerTools; the first eight material slots are the game's own, so that paints and other mods find what they look for"""
    sk = R['sk']; own = [str(s) for s in D['slots']]; mats = []; slot = {}
    for k, m in enumerate(info['materials']):
        o = m['own']
        if o.get('hide') or not (R['mat'] == k).any(): continue
        if o.get('paint'): slot[k] = own.index(PAINT[o['paint']]); mats.append(dict(slot=slot[k], name=own[slot[k]]))
        else: slot[k] = len(own); own.append('TLC_%d_%s' % (k, re.sub(r'\W', '_', m['name'], flags=re.A)[:40])); mats.append(dict(slot=slot[k], name=own[-1]))
        mats[-1].update(dict(game=o['game']) if o.get('game') else dict(files=m['files'], tint=[((int(o['tint'][i:i+2], 16)/255+.055)/1.055)**2.4 if int(o['tint'][i:i+2], 16) > 10 else int(o['tint'][i:i+2], 16)/3294.6 for i in (1, 3, 5)] if o.get('tint') else None))
    game = [dict(slot=i, name=str(s), path=str(p)) for i, (s, p) in enumerate(zip(D['slots'], D['slot_material']))]
    j = dict(name=c['name'], bones=[dict(name=n, parent=sk.parents[i], rot=rig.matq(sk.R[i]).tolist(), loc=sk.T[i].tolist()) for i, n in enumerate(sk.names)], slots=own, points=len(R['pos']), triangles=len(R['tri']), sockets=[dict(name=k, **v) for k, v in R['sockets'].items()], jiggle=[{k: v for k, v in x.items() if k != 'share'} for x in R['jiggle']])
    json.dump(j, open(w + '/player.json', 'w'))
    with open(w + '/player.bin', 'wb') as f:
        for a, t in ((R['pos'], '<f4'), (R['joints'], '<i4'), (R['weights'], '<f4'), (R['tri'], '<i4'), (R['corner_normal'], '<f4'), (R['corner_uv']*[1, -1]+[0, 1], '<f4'), (np.array([slot[k] for k in R['mat']]), '<i4')): f.write(np.ascontiguousarray(a, t).tobytes())
    B0 = D['sk']; json.dump(dict(bones=[dict(name=n, parent=B0.parents[i], rot=rig.matq(B0.R[i]).tolist(), loc=B0.T[i].tolist()) for i, n in enumerate(B0.names)]), open(w + '/skeleton.json', 'w')); return mats, game
def build(f, out=None):
    c = config(f); n = c['name']; w, D, R, info = preview(f, c); mats, game = write_mesh(w, D, R, info, c); fw = out or ROOT + '/framework'; mods = (fw + '/mods' if out else fw + '/TLCFramework/mods') + '/PlayerModels/models'; os.makedirs(mods, exist_ok=True); os.makedirs(fw + '/paks', exist_ok=True)
    chunk = 5000+zlib.crc32(n.lower().encode()) % 4000                    # also names the container, so it has to differ between models
    for x in os.listdir(mods):
        t = open(f'{mods}/{x}', encoding='utf-8').read() if x.endswith('.lua') else ''
        if f'chunk {chunk}\n' in t and x != n + '.lua': raise Problem(f'{x[:-4]} has the same container number by chance; choose another "name"')
    project(); plugin(); json.dump(dict(folder=f'{FOLDER}/{n}', name=n, dir=w, chunk=chunk, materials=mats, game=game, skeleton='/Game/' + rig.SKELETON, physics='/Game/' + rig.PHYSICS, jiggle=len(R['jiggle'])), open(WORK + '/job.json', 'w'), indent=1)
    shutil.rmtree(PROJ + '/Content/TLC', ignore_errors=True); os.path.exists(WORK + '/import.txt') and os.remove(WORK + '/import.txt')
    r, t = run('importing into Unreal', [tlcpaths.UE + '/Engine/Binaries/Win64/UnrealEditor-Cmd.exe', PROJ + '/Voyage.uproject', '-run=pythonscript', f'-script={ROOT}/ue/scripts/import_player.py', '-unattended', '-nullrhi', '-stdout'], WORK + '/import.log'); said = open(WORK + '/import.txt').read().splitlines() if os.path.exists(WORK + '/import.txt') else []
    if 'done' not in said: raise Problem('the import failed:\n' + '\n'.join([l for l in t.splitlines() if 'Error: ' in l and 'Summary' not in l][:8]) + f'\n{said}\nsee {WORK}/import.log')
    [print('   ', l) for l in said[:-1]]; shutil.rmtree(PROJ + '/Saved/StagedBuilds', ignore_errors=True)
    r, t = run('cooking (some minutes)', [tlcpaths.UE + '/Engine/Build/BatchFiles/RunUAT.bat', 'BuildCookRun', '-WaitForUATMutex', f'-project={PROJ}/Voyage.uproject', '-noP4', '-platform=Win64', '-clientconfig=Shipping', '-cook', '-stage', '-pak', '-iostore', '-compressed', '-skipbuild', '-nocompile', '-nocompileeditor', '-installed', '-unattended'], WORK + '/cook.log')
    staged = f'{PROJ}/Saved/StagedBuilds/Windows/Voyage/Content/Paks/pakchunk{chunk}-Windows'
    if r or not os.path.exists(staged + '.utoc'): raise Problem('the cook failed:\n' + '\n'.join([l for l in t.splitlines() if 'Error' in l][-12:]) + f'\nsee {WORK}/cook.log')
    finish(f, c, staged, D, R, chunk, fw, mods)
def finish(f, c, staged, D, R, chunk, fw, mods):
    """check what Unreal made, and put it where install.ps1 finds it"""
    import verify; n = c['name']; verify.check(staged, D, R, n)
    for e in ('pak', 'utoc', 'ucas'): shutil.copy(f'{staged}.{e}', f'{fw}/paks/TLCPlayer_{n}_P.{e}')
    q = lambda s: json.dumps(str(s or ''), ensure_ascii=False); shutil.copy(f + '/picture.png', f'{mods}/{n}.png')
    open(f'{mods}/{n}.lua', 'w', encoding='utf-8', newline='\n').write(f'-- Written by tools/playermodel/playermodel.py; chunk {chunk}\nreturn {{\n    id = {q(n)},                    -- never change this: the settings remember it\n    name = {q(c.get("title") or n)},\n    author = {q(c.get("author"))},\n    text = {q(c.get("description"))},\n    mesh = "{FOLDER}/{n}/SK_{n}",\n    picture = "{n}.png",\n}}\n')
    print(f'Done: {fw}/paks/TLCPlayer_{n}_P.* and {mods}/{n}.lua\nClose the game, run framework/install.ps1, start it, and choose the model under Mods > Player Model.')
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); a = sys.argv[1:]
    try:
        if not a: print(__doc__)
        elif a[0] == 'reference': reference()
        elif a[0] == 'new' and len(a) == 3: new(a[1], a[2])
        elif a[0] in ('preview', 'build', 'bones') and len(a) >= 2:
            f = folder_of(a[1])
            if a[0] == 'build': build(f, a[a.index('--out')+1] if '--out' in a else None)
            elif a[0] == 'bones': show_bones(f, config(f))
            else: preview(f, config(f))
        else: print(__doc__)
    except Problem as x: sys.exit('Cannot do this: ' + str(x))
