"""Makes paints for The Last Caretaker from pictures. See framework/PAINTS.md.

  python paint.py new <Name> <picture> [options]    makes paints/<Name> with paint.json and draws preview.png
      --title "..."  --description "..."  --mode auto|cover|tile|emblem  --base #rrggbb  --scale 1.0  --focus 0.5,0.5
  python paint.py preview <Name>                    draws preview.png again after paint.json was changed
  python paint.py build <Name>                      makes the paint (into framework, for install.ps1); "all" for every paint in paints/
  python paint.py template [folder]                 blank sheets with the outlines of every part, to paint on by hand
  python paint.py list                              the paints made so far"""
import sys, os, json, re, shutil, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)).replace('\\', '/'); sys.path[:0] = [HERE, ROOT + '/tools/items', ROOT + '/tools/export']
import numpy as np
from PIL import Image
import art, paint_preview
from layout import PARTS
HOME = os.environ.get('TLC_PAINTS', ROOT + '/paints')
KEYS = {'name', 'title', 'description', 'image', 'mode', 'base', 'scale', 'focus', 'turn', 'recipe', 'unlock', 'parts'}; PART_KEYS = {'image', 'texture', 'mode', 'base', 'scale', 'focus', 'turn'}
GROUPS = {'Boat': 'Boat/', 'Character': 'Character/', 'Weapons': 'Weapon_', 'Felis': 'Felis/'}
class Bad(Exception): pass

def where(name):
    d = name if os.path.isdir(name) and os.path.exists(name + '/paint.json') else f'{HOME}/{name}'
    if not os.path.exists(d + '/paint.json'): raise Bad(f'there is no {d}/paint.json; start with: python paint.py new <Name> <picture>')
    return os.path.abspath(d).replace('\\', '/')
def read(folder):
    try: d = json.load(open(folder + '/paint.json', encoding='utf-8-sig'))
    except json.JSONDecodeError as e: raise Bad(f'paint.json is not valid JSON: {e}')
    if set(d) - KEYS: raise Bad(f'paint.json: unknown {", ".join(sorted(set(d)-KEYS))}; possible are {", ".join(sorted(KEYS))}')
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]{1,30}', d.get('name', '')): raise Bad('"name" must be 2 to 31 letters and digits, starting with a letter')
    parts = d.get('parts') or {}
    for p, o in parts.items():
        if p not in PARTS and p not in GROUPS: raise Bad(f'parts: "{p}" is unknown; possible are {", ".join(list(GROUPS)+list(PARTS))}')
        if set(o) - PART_KEYS: raise Bad(f'parts, {p}: unknown {", ".join(sorted(set(o)-PART_KEYS))}; possible are {", ".join(sorted(PART_KEYS))}')
    for w, o in [('paint.json', d)] + [('parts, ' + p, o) for p, o in parts.items()]:
        if o.get('mode', 'auto') not in art.MODES: raise Bad(f'{w}: mode is one of {", ".join(art.MODES)}')
        if not .05 <= float(o.get('scale', 1)) <= 20: raise Bad(f'{w}: scale must be between 0.05 and 20')
        if o.get('base'): art.color(o['base'])
        for k in ('image', 'texture'):
            if o.get(k) and not os.path.exists(os.path.join(folder, o[k])): raise Bad(f'{w}: {o[k]} not found in {folder}')
    if not d.get('image'): raise Bad('paint.json needs an "image"')
    return d
def textures(folder, d):
    """-> ({part: RGBA}, {part: base colour}, notes)"""
    done, tex, base, notes = {}, {}, {}, {}
    def ready(file, mode, col):
        k = (file, mode, col)
        if k not in done: done[k] = art.prepare(art.load(os.path.join(folder, file)), mode, art.color(col) if col else None)
        return done[k]
    for p, P in PARTS.items():
        o = {k: v for k, v in d.items() if k in PART_KEYS}
        for g, start in GROUPS.items():
            if p.startswith(start): o.update((d.get('parts') or {}).get(g, {}))
        own = (d.get('parts') or {}).get(p, {}); o.update(own)
        if P.get('same') and not own: tex[p], base[p], notes[p] = tex[P['same']], base[P['same']], notes[P['same']]; continue     # one texture for both
        im, mode, b = ready(o['image'], o.get('mode', 'auto'), o.get('base')); Q = PARTS[P['same']] if P.get('same') else P
        if o.get('texture'): t = art.load(os.path.join(folder, o['texture'])).resize(P['size'], Image.LANCZOS); mode = 'texture'
        else: t = art.draw(P.get('same') or p, im, mode, float(o.get('scale', 1)), o.get('focus', (.5, .5)), int(o.get('turn', 0)))
        if 'opaque' in Q and 'clear' not in Q: b2 = Image.new('RGBA', t.size, b+(255,)); b2.alpha_composite(t); t = b2    # flag and bucket have no base colour of their own
        tex[p], base[p], notes[p] = t, b, mode
        if p == 'Boat/Deck': tex['deck repeats'] = mode == 'tile'
    return tex, base, notes
def preview(folder, d, t=None):
    tex, base, notes = t or textures(folder, d); f = folder + '/preview.png'; paint_preview.sheet(tex, base, f, d.get('title') or d['name'])
    print(f'  {f}'); print('  ' + ', '.join(f'{p}: {m} on {art.hexed(base[p])}' for p, m in notes.items() if p in ('Boat/Hull', 'Character/Torso', 'Weapon_Bolt/Receiver'))); return tex, base, notes
def new(a):
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]{1,30}', a.name): raise Bad('the name must be 2 to 31 letters and digits, starting with a letter')
    if not os.path.exists(a.picture): raise Bad(f'{a.picture} not found')
    d = f'{HOME}/{a.name}'
    if os.path.exists(d): raise Bad(f'{d} exists already; change its paint.json, or choose another name')
    free(a.name); im = art.load(a.picture); im2, mode, base = art.prepare(im, a.mode, art.color(a.base) if a.base else None)
    os.makedirs(d); file = 'art' + os.path.splitext(a.picture)[1].lower(); shutil.copy(a.picture, f'{d}/{file}')
    doc = dict(name=a.name, title=a.title or re.sub(r'(?<=[a-z])(?=[A-Z0-9])', ' ', a.name), description=a.description or 'A paint made from a picture.', image=file, mode=mode, base=art.hexed(base), scale=a.scale)
    if a.focus: doc['focus'] = [float(x) for x in a.focus.split(',')]
    doc['unlock'] = True; json.dump(doc, open(d + '/paint.json', 'w', encoding='utf-8', newline='\n'), indent=2, ensure_ascii=False); print(f'{d}/paint.json: {mode}, base {doc["base"]}'); preview(d, read(d))
def free(name):
    from package import LOWER
    if any(l.endswith(f'/da_paint_{name.lower()}.uasset') for l in LOWER): raise Bad(f'the game has a paint called {name}; choose another name')

def build(folder, d, out=None):
    from material import Material, parts, Problem
    from cooked_texture import Texture, linear
    from package import Item, game_path
    import writer
    name = d['name']; free(name); mod = 'Paint' + name; G = f'/Game/TLCMods/{mod}'; out = os.path.abspath(out).replace('\\', '/') if out else ROOT + '/framework'; mods = out + ('/TLCFramework/mods' if out == ROOT + '/framework' else '/mods')
    items = mods + f'/{mod}/items.json'; tex, base, notes = preview(folder, d, textures(folder, d)); pk = {}; donors = {}; made = {}; names = {}; want = {}
    def add(path, thing):
        b, need, more = thing.write(path); pk[path] = (b, need, more)
    def texture(short, im, like, col):
        key = id(im)
        if key not in made:
            t = Texture(game_path(like)); a = np.asarray(im.convert('RGBA')).copy(); a[a[:, :, 3] == 0, :3] = col         # see-through places in the base colour, so edges get no dark rim
            t.paint(a); made[key] = f'{G}/T_{name}_{short}'; add(made[key], t)
        return made[key]
    print('  textures and materials ...', flush=True)
    for p, P in PARTS.items():
        short = p.replace('/Receiver', '').replace('Weapon_', '').replace('/', '') .replace('FelisFelis', 'Felis'); Q = PARTS[P['same']] if P.get('same') else P
        im = tex[p]; solid = np.asarray(im)[:, :, 3].min() > 250; like = Q['opaque'] if 'opaque' in Q and (solid or 'clear' not in Q) else Q['clear']; t = texture(short, im, like, base[p])
        paint, part = P['material']; new = P['set']
        if p == 'Boat/Deck' and tex.get('deck repeats'): (paint, part), new = P['tiled'], P['tiled_set']
        if paint not in donors: donors[paint] = parts(paint)
        m = Material(donors[paint][part]); have = m.params(); old = next(v for k, v in have.items() if k in ('PaintTexture', 'Paint', 'ColoredPatternT', 'PaintBucketPaint'))
        m.swap(old, t); [m.set(k, float(v)) for k, v in new.items()]
        col = tuple(float(x) for x in linear(np.array(base[p])/255))
        if 'BaseColor' in have: m.set('BaseColor', col); new = dict(new, BaseColor=col)
        names[p] = f'{G}/MI_{name}_{short}'; add(names[p], m); want[names[p]] = dict(have, **new, **{k: t for k, v in have.items() if v == old})
    ic = Texture(game_path('T_Icon_Paint_France')); ic.paint(np.asarray(paint_preview.icon(paint_preview.light(tex), base))); add(f'{G}/T_Icon_{name}', ic)
    it = Item(game_path('DA_Paint_France')); here = parts(it); assert set(here) == set(PARTS), 'the game\'s paints have other parts now'
    for p, old in here.items():                                             # the item names its materials in its list of names: write ours there instead
        for o, n in (('/Game/' + old, names[p]), (old.rsplit('/', 1)[-1], names[p].rsplit('/', 1)[-1])):
            if it.names.count(o) != 1: raise Bad(f'{o} is not where it is expected in DA_Paint_France')
            it.names[it.names.index(o)] = n
    hull = np.asarray(tex['Boat/Hull'])[:, :, 3].mean()/255; pic = art.prepare(art.load(os.path.join(folder, d['image'])), d.get('mode', 'auto'), None)[0]
    it.put('Name', d.get('title') or name); it.put('Description', d.get('description') or ''); it.put('Icon', f'{G}/T_Icon_{name}'); it.put('Components', d.get('recipe') or art.recipe(pic, base['Boat/Hull'], max(hull, .35)))
    item = f'{G}/DA_Paint_{name}'; b, need = it.write(item); pk[item] = (b, need, {}); check(pk, item, names, want)
    os.makedirs(out + '/paks', exist_ok=True); os.makedirs(os.path.dirname(items), exist_ok=True); writer.write(f'{out}/paks/TLCPaint_{name}_P', pk, compress=True)
    json.dump(dict(items=[dict(asset=item, unlock=d.get('unlock', True), **{'class': 'VoyagePaintItem'})]), open(items, 'w', newline='\n'), indent=2); lua = os.path.dirname(items) + '/mod.lua'
    if not os.path.exists(lua): open(lua, 'w', newline='\n').write(f'-- {name}: a paint made by tools/paints/paint.py from paints/{name}. It needs no script.\nreturn function(Menu, dir) end\n')
    size = os.path.getsize(f'{out}/paks/TLCPaint_{name}_P.ucas')/1e6; print(f'Done: {out}/paks/TLCPaint_{name}_P.* ({size:.0f} MB) and {os.path.dirname(items)}.\nClose the game, run framework/install.ps1, start it.'); return pk
def check(pk, item, names, want):
    """reads the finished packages back: everything of ours that is mentioned must exist, and nothing may still point at the paint it was copied from"""
    import archive, zen, io, props
    from material import Material, parts
    class Back(archive.Package):
        def __init__(s, path): s.path = path; zen.Pkg.__init__(s, path)
    keep = zen.open; zen.open = lambda f, m='r': io.BytesIO(pk['/Game/' + f][0])
    try:
        for p, (b, need, more) in pk.items():
            k = Back(p[6:])
            if k.name != p or k.E[0]['name'] != p.rsplit('/', 1)[-1]: raise Bad(f'{p}: reads back as {k.name}')
            for x in k.pk:
                if x.startswith('/Game/TLCMods/') and x not in pk: raise Bad(f'{p} needs {x}, which was not made')
                if x.startswith('/Game/') and not x.startswith('/Game/TLCMods/') and x[6:].lower() + '.uasset' not in archive.LOWER: raise Bad(f'{p} needs {x}, which is not in the game')
            for s in more.get('shaders', []):
                if s not in b: raise Bad(f'{p}: lost its shaders')
            if p in want:
                v, _ = props.tagged(k, k.b, k.H + k.E[0]['off'], zen.cls('MaterialInstanceConstant'), 'MaterialInstanceConstant'); got = {x['ParameterInfo']['Name']: x.get('ParameterValue') or 0 for f in Material.LISTS for x in v.get(f) or []}
                for n, x in want[p].items():
                    if (got.get(n) != (x or 0)) if x is None or isinstance(x, str) else not np.allclose(np.atleast_1d(got.get(n, 1e9))[:3], np.atleast_1d(x)[:3], atol=2e-5): raise Bad(f'{p}: {n} is {got.get(n)}, not {x}')
        k = Back(item[6:]); v, _ = props.tagged(k, k.b, k.H + k.E[0]['off'], zen.cls('VoyagePaintItem'), 'VoyagePaintItem'); got = {f'{a}/{b}': y['Material'][5:].split('.') for a, x in v['PaintSet'].items() if a != 'Default' for b, y in x['Parts'].items()}
        got['Bucket'] = v['DropVariations'][0]['MaterialOverridesBySlotIndex']['0'][5:].split('.')
        for p, n in names.items():
            if got[p] != [n, n.rsplit('/', 1)[-1]]: raise Bad(f'{item}: {p} is {got[p]}')
    finally: zen.open = keep
def template(folder):
    """the outlines of every part, on a clear ground"""
    from PIL import ImageDraw
    os.makedirs(folder, exist_ok=True); seen = {}
    for model, (_, slots) in paint_preview.MODELS.items():
        pos, nrm, uv, secs = paint_preview.model(model)
        for part, T in secs:
            if part is None: continue
            W, H = PARTS[part]['size']; im = seen.setdefault(part, Image.new('RGBA', (W, H), (0, 0, 0, 0))); d = ImageDraw.Draw(im); q = uv - [.55, 0] if part == 'Boat/Deck' else uv
            e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1); _, w = np.unique(uv.round(4), axis=0, return_inverse=True); w = w.reshape(-1); k = np.sort(w[e], 1); u, i, n = np.unique(k, axis=0, return_index=True, return_counts=True)
            for a, b in e[i] if part.startswith('Weapon') else e[i[n == 1]] if part != 'Character/Scarf' else []: d.line([tuple(q[a]*(W, H)), tuple(q[b]*(W, H))], fill=(255, 0, 160, 255), width=max(2, W//1024))
    for part, im in seen.items(): im.save(f'{folder}/{part.replace("/", "_")}.png')
    for part in ('Boat/Flag', 'Character/Scarf'): Image.new('RGBA', PARTS[part]['size'], (0, 0, 0, 0)).save(f'{folder}/{part.replace("/", "_")}.png')
    print(f'{len(seen)+1} sheets in {folder}')
def main():
    sys.stdout.reconfigure(encoding='utf-8'); ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = ap.add_subparsers(dest='do', required=True)
    n = s.add_parser('new'); n.add_argument('name'); n.add_argument('picture'); n.add_argument('--title'); n.add_argument('--description'); n.add_argument('--mode', default='auto', choices=art.MODES); n.add_argument('--base'); n.add_argument('--scale', type=float, default=1); n.add_argument('--focus')
    for x in ('preview', 'build'): q = s.add_parser(x); q.add_argument('name'); x == 'build' and q.add_argument('--out')
    t = s.add_parser('template'); t.add_argument('folder', nargs='?', default=HOME + '/_template'); s.add_parser('list'); a = ap.parse_args()
    try:
        if a.do == 'new': new(a)
        elif a.do == 'template': template(a.folder)
        elif a.do == 'list': [print(f'  {x}: {read(HOME + "/" + x).get("title")}') for x in sorted(os.listdir(HOME) if os.path.isdir(HOME) else []) if os.path.exists(f'{HOME}/{x}/paint.json')]
        else:
            for n in ([x for x in sorted(os.listdir(HOME)) if os.path.exists(f'{HOME}/{x}/paint.json')] if a.name == 'all' and a.do == 'build' else [a.name]): f = where(n); d = read(f); print(d['name']); preview(f, d) if a.do == 'preview' else build(f, d, a.out)
    except (Bad, ValueError) as e: sys.exit('Cannot do this: ' + str(e))
    except Exception as e:
        if type(e).__name__ == 'Problem': sys.exit('Cannot do this: ' + str(e))
        raise
if __name__ == '__main__': main()
