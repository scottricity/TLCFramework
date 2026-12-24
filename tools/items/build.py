"""Makes items for The Last Caretaker. See framework/ITEMS.md.

  python build.py <folder with item.json> [--out FOLDER]     build the mod's items (into framework, or into FOLDER)
  python build.py show <game item>            what an item stores: every field that can be changed with "set"
  python build.py like <text>...              find game items to start from"""
import sys, os, json, re, shutil, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)).replace('\\', '/'); sys.path.insert(0, HERE)
from package import Item, Problem, game_path, LOWER
import package, writer
sys.path.insert(0, ROOT + '/tools'); import tlcpaths; PROJ = ROOT + '/ue/ItemProject'; WORK = ROOT + '/ue/work/items'
KEYS = {'name', 'like', 'title', 'description', 'model', 'icon', 'recipe', 'set', 'unlock'}

def check(doc, folder):
    mod = doc.get('mod', '')
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]{1,30}', mod): raise Problem('"mod" must be a short name of letters and digits')
    if not doc.get('items'): raise Problem('"items" is empty')
    seen = set()
    for i in doc['items']:
        n = i.get('name', '?')
        if set(i) - KEYS: raise Problem(f'{n}: unknown {", ".join(sorted(set(i)-KEYS))}; possible are {", ".join(sorted(KEYS))}')
        if not re.fullmatch(r'DA_\w{2,60}', n): raise Problem(f'{n}: "name" must start with DA_ and have only letters, digits and _')
        if n.lower() in seen or any(l.endswith('/' + n.lower() + '.uasset') for l in LOWER): raise Problem(f'{n}: this name is taken. Put your mod\'s name in it.')
        seen.add(n.lower())
        if not i.get('like'): raise Problem(f'{n}: "like" must name the game item to start from')
        for k in ('model', 'icon'):
            v = i.get(k)
            if v and v.startswith('/Game/'): game_path(v) if v[6:].lower()+'.uasset' in LOWER else (_ for _ in ()).throw(Problem(f'{n}: {v} is not in the game'))
            elif v and not os.path.exists(f'{folder}/{v}'): raise Problem(f'{n}: {k} {v} not found')
    return mod
def run(what, args, log):
    print(f'  {what} ...', flush=True)
    with open(log, 'w', encoding='utf-8', errors='replace') as f: r = subprocess.run(args, stdout=f, stderr=subprocess.STDOUT).returncode
    t = open(log, encoding='utf-8', errors='replace').read()
    return r, t
def project():
    if os.path.exists(PROJ + '/Voyage.uproject'): return
    M = ROOT + '/ue/ModProject'; os.makedirs(PROJ + '/Config'); shutil.copytree(M + '/Content/AssetSets/Common/StandIns', PROJ + '/Content/AssetSets/Common/StandIns'); shutil.copy(M + '/Content/AssetSets/Common/M_Master_Orm.uasset', PROJ + '/Content/AssetSets/Common/')
    json.dump(dict(FileVersion=3, EngineAssociation='5.8', Description='Models and icons of modded items. Filled and cooked by tools/items/build.py.', Plugins=[dict(Name=n, Enabled=e) for n, e in (('PythonScriptPlugin', True), ('EditorScriptingUtilities', True), ('ModelingToolsEditorMode', False))]), open(PROJ + '/Voyage.uproject', 'w'), indent=1)
    e = open(M + '/Config/DefaultEngine.ini').read(); open(PROJ + '/Config/DefaultEngine.ini', 'w').write(re.sub(r'\[/Script/AndroidFileServerEditor[^\[]*', '', e))
    open(PROJ + '/Config/DefaultGame.ini', 'w').write(open(M + '/Config/DefaultGame.ini').read().replace('Path="/Game/TLC"', 'Path="/Game/TLCMods"'))
def assets(mod, folder, items, out):
    """models and icons that are files -> cooked by Unreal. Fills in their game paths; returns whether there were any"""
    D = f'/Game/TLCMods/{mod}'; job = dict(folder=D, models=[], icons=[]); shutil.rmtree(WORK, ignore_errors=True); os.makedirs(WORK, exist_ok=True)
    for i in items:
        own = i['name'][3:]; m, ic = i.get('model'), i.get('icon')
        if m and not m.startswith('/Game/'):
            d = f'{WORK}/{own}'; r, t = run(f'{own}: reading {m}', [tlcpaths.BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '--python', HERE + '/make_model.py', '--', f'{folder}/{m}', d, 'SM_' + own, ic or ''], WORK + f'/{own}.log')
            if not os.path.exists(d + '/model.json'): raise Problem(f'{i["name"]}: the model could not be read:\n' + t[-900:])
            for l in t.splitlines():
                if l.startswith(('!', 'model', 'material')): print('   ', l)
            job['models'].append(dict(mesh='SM_' + own, dir=d)); i['model'] = f'{D}/SM_{own}'
            if not ic: ic = d + '/icon.png'; job['icons'].append(dict(name='T_Icon_' + own, file=ic)); i['icon'] = f'{D}/T_Icon_{own}'
        if i.get('icon') and not i['icon'].startswith('/Game/'): job['icons'].append(dict(name='T_Icon_' + own, file=f'{folder}/{i["icon"]}')); i['icon'] = f'{D}/T_Icon_{own}'
    if not job['models'] and not job['icons']: return False
    return cook(mod, job, out)
def cook(mod, job, out):
    """what job lists (see ue/scripts/import_items.py) -> out/paks/TLCMod_<mod>_P"""
    os.makedirs(WORK, exist_ok=True); [os.remove(f) for f in (WORK + '/import.txt',) if os.path.exists(f)]
    json.dump(job, open(WORK + '/job.json', 'w')); project(); shutil.rmtree(PROJ + '/Content/TLCMods', ignore_errors=True)
    r, t = run('importing into Unreal', [tlcpaths.UE + '/Engine/Binaries/Win64/UnrealEditor-Cmd.exe', PROJ + '/Voyage.uproject', '-run=pythonscript', f'-script={ROOT}/ue/scripts/import_items.py', '-unattended', '-nullrhi', '-stdout'], WORK + '/import.log')
    said = open(WORK + '/import.txt').read().splitlines() if os.path.exists(WORK + '/import.txt') else []
    if 'done' not in said: raise Problem('the import failed:\n' + '\n'.join([l for l in t.splitlines() if 'Error: ' in l and 'Summary' not in l][:6]) + f'\n{said}\nsee {WORK}/import.log')
    for l in said[:-1]: print('   ', l)
    shutil.rmtree(PROJ + '/Saved/StagedBuilds', ignore_errors=True)
    r, t = run('cooking (some minutes)', [tlcpaths.UE + '/Engine/Build/BatchFiles/RunUAT.bat', 'BuildCookRun', '-WaitForUATMutex', f'-project={PROJ}/Voyage.uproject', '-noP4', '-platform=Win64', '-clientconfig=Shipping', '-cook', '-stage', '-pak', '-iostore', '-compressed', '-skipbuild', '-nocompile', '-nocompileeditor', '-installed', '-unattended'], WORK + '/cook.log')
    if r: raise Problem('the cook failed:\n' + '\n'.join([l for l in t.splitlines() if 'Error' in l][-12:]) + f'\nsee {WORK}/cook.log')
    for e in ('pak', 'utoc', 'ucas'): shutil.copy(f'{PROJ}/Saved/StagedBuilds/Windows/Voyage/Content/Paks/pakchunk4400-Windows.{e}', f'{out}/paks/TLCMod_{mod}_P.{e}')
    return True
def build(folder, out=None):
    out = os.path.abspath(out).replace('\\', '/') if out else ROOT + '/framework'; mods = out + ('/mods' if out != ROOT + '/framework' else '/TLCFramework/mods'); os.makedirs(out + '/paks', exist_ok=True)
    folder = os.path.abspath(folder).replace('\\', '/'); doc = json.load(open(folder + '/item.json', encoding='utf-8')); mod = check(doc, folder); items = doc['items']; made = []
    for i in items: i['_item'] = Item(game_path(i['like']))             # find problems before the slow part
    cooked = assets(mod, folder, items, out); pk = {}
    if not cooked: [os.remove(f) for e in ('pak', 'utoc', 'ucas') if os.path.exists(f := f'{out}/paks/TLCMod_{mod}_P.{e}')]   # left from an earlier build
    for i in items:
        it = i['_item']; set_ = dict(i.get('set') or {})
        for k, f in (('title', 'Name'), ('description', 'Description'), ('icon', 'Icon'), ('recipe', 'Components')):
            if k in i: it.put(f, i[k])
        if i.get('model'):
            m = i['model']; it.put('DropVariations', [m])
            if it.cls == 'VoyageItemMeleeWeapon': it.put('WeaponMesh', m)
            elif 'Equipment' in it.cls: print(f'  ! {i["name"]}: in the hands it still looks like {i["like"]}; the model is used for the loose item')
        for k, v in set_.items(): it.put(k, v)
        path = f'/Game/TLCMods/{mod}/{i["name"]}'; pk[path] = it.write(path); e = dict(asset=path); e['class'] = it.cls
        t = it.value('Type'); e['type'] = t['Name'] if isinstance(t, dict) and t.get('Name') else {'VoyageItemPart': 'Item', 'VoyageItemMaterial': 'Item'}.get(it.cls)
        if not e['type']: del e['type']                                # the class's usual list
        if i.get('unlock'): e['unlock'] = True
        made.append(e); print(f'  {i["name"]}: a {it.cls} like {i["like"]}')
    writer.write(f'{out}/paks/TLCItem_{mod}_P', pk); d = f'{mods}/{mod}'; os.makedirs(d, exist_ok=True)
    json.dump(dict(items=made), open(d + '/items.json', 'w', newline='\n'), indent=2)
    if not os.path.exists(d + '/mod.lua'): open(d + '/mod.lua', 'w', newline='\n').write(f'-- {mod}: its items work without any script. Add behaviour here, see framework/ITEMS.md.\nreturn function(Menu, dir)\n    local Items = Menu.items\nend\n')
    print(f'Done: {out}/paks/TLC*_{mod}_P.* and {d}. Close the game, run framework/install.ps1, start it.')
def show(q):
    it = Item(game_path(q)); print(f'{it.k.path}  ({it.cls})')
    for j, f in enumerate(it.F):
        if j in it.V: print(f'  {f[0]} = {json.dumps(it.value(f[0]), default=str, ensure_ascii=False)}')
    print('  not stored, so the game\'s default: ' + ', '.join(f[0] for j, f in enumerate(it.F) if j not in it.V and f[1] in ('Bool', 'Float', 'Int', 'Enum', 'Byte', 'Name', 'Object', 'Class', 'SoftObject', 'SoftClass', 'Text', 'Str')))
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); a = sys.argv[1:]
    try:
        if not a: print(__doc__)
        elif a[0] == 'show': show(a[1])
        elif a[0] == 'like': [print(v[:-7]) for l, v in sorted(LOWER.items()) if l.startswith('data/assets/') and '/da_' in l and l.endswith('.uasset') and all(w.lower() in l for w in a[1:])]
        else: build(a[0], a[a.index('--out')+1] if '--out' in a else None)
    except Problem as x: sys.exit('Cannot do this: ' + str(x))
