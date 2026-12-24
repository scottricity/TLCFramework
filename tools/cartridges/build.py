"""Makes cartridges for the PECO terminals of The Last Caretaker. See framework/CARTRIDGES.md.

  python build.py <folder with cartridge.json> [--out FOLDER]    everything: page, item, artwork (into framework, or into FOLDER)
  python build.py page <folder> [--out FOLDER]                   only the page: seconds, and the running game shows it the next time the
                                                                 cartridge is started. Enough after changing scripts.
  python build.py items <folder> [--out FOLDER]                  the same without the artwork, which must have been built before: for changed
                                                                 texts, songs and weights. A minute or two, no Unreal
  python build.py try <folder>                                   writes try.html into the folder, to open in a browser

With "song" instead of scripts it is a music cartridge, for the Data Recovery Deck and the terminals. "cartridges" holds a list of them,
each with a "name" of its own, that become one mod."""
import sys, os, json, re, struct
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT + '/tools/items')
KEYS = {'mod', 'title', 'description', 'scripts', 'icon', 'art', 'box', 'sounds', 'recipe', 'unlock', 'song', 'author', 'louder', 'weight', 'cartridges'}
MODS = '../Binaries/Win64/ue4ss/Mods/TLCFramework/mods'                  # from the game's Content folder, where its page loader starts
class Bad(Exception): pass

def read(folder):
    try: doc = json.load(open(folder + '/cartridge.json', encoding='utf-8'))
    except FileNotFoundError: raise Bad(f'no cartridge.json in {folder}')
    except ValueError as x: raise Bad(f'cartridge.json: {x}')
    if set(doc) - KEYS: raise Bad(f'cartridge.json: unknown {", ".join(sorted(set(doc) - KEYS))}; possible are {", ".join(sorted(KEYS))}')
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]{1,30}', doc.get('mod', '')): raise Bad('"mod" must be a short name of letters and digits')
    if doc.get('cartridges'):
        if set(doc) - {'mod', 'cartridges'}: raise Bad('a collection has only "mod" and "cartridges"; the rest goes into each cartridge')
        seen = set()
        for c in doc['cartridges']:
            n = c.get('name', '')
            if set(c) - KEYS - {'name', 'was'} or c.get('cartridges') or c.get('mod'): raise Bad(f'{n}: only {", ".join(sorted(KEYS - {"mod", "cartridges"}))} and "name" are possible')
            if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]{0,30}', n) or n.lower() in seen: raise Bad(f'"{n}": every cartridge needs a "name" of its own, of letters and digits')
            if not c.get('song'): raise Bad(f'{n}: only music cartridges can be in a collection')
            if 'was' in c and not re.fullmatch(r'[A-Za-z][A-Za-z0-9]{1,30}', c['was']): raise Bad(f'{n}: "was" is the "mod" the cartridge had of its own')
            seen.add(n.lower()); check(folder, c)
        return doc
    check(folder, doc); return doc
def check(folder, doc):
    if 'weight' in doc and not (isinstance(doc['weight'], (int, float)) and doc['weight'] >= .001): raise Bad('"weight" is a number from 0.001; no item of the game weighs nothing, so that may not work')
    if not doc.get('title'): raise Bad('"title" is missing')
    if doc.get('song'):
        if not isinstance(doc.get('louder', 0), (int, float)) or not 0 <= doc.get('louder', 0) <= 12 or doc.get('louder') and doc['song'].lower().endswith('.xm'): raise Bad('"louder" is a number of decibels from 0 to 12, for recordings only')
        if doc.get('scripts') or doc.get('sounds'): raise Bad('a cartridge is a game ("scripts") or music ("song"), not both')
        doc['scripts'] = []
        if not os.path.exists(f'{folder}/{doc["song"]}'): raise Bad(f'{doc["song"]} not found in {folder}')
    doc.setdefault('scripts', ['game.js'])
    for f in doc['scripts'] + [doc[k] for k in ('icon', 'art', 'box') if doc.get(k)]:
        if not os.path.exists(f'{folder}/{f}'): raise Bad(f'{f} not found in {folder}')
def page(folder, doc):
    """one self-contained page; plain ASCII, so it does not matter how the game reads the file"""
    def script(f):
        t = open(f, encoding='utf-8').read()
        if re.search(r'</script', t, re.I): raise Bad(f'{f}: "</script" would end the page early; write "<\\/script"')
        return '<script>\n' + ''.join(c if ord(c) < 128 else ''.join('\\u%04x' % u for u in struct.unpack('<%dH' % (len(c.encode('utf-16le'))//2), c.encode('utf-16le'))) for c in t) + '\n</script>\n'
    title = ''.join(c if ord(c) < 128 and c not in '<&' else f'&#{ord(c)};' for c in doc['title'])
    return ('<!DOCTYPE html>\n<html><head><meta charset="utf-8"><title>' + title + '</title>\n<style>html,body{margin:0;height:100%;background:#000;overflow:hidden}body{display:flex;align-items:center;justify-content:center}'
        'canvas{display:block;image-rendering:pixelated}</style></head>\n<body><canvas id="screen"></canvas>\n' + script(HERE + '/cart.js') + ''.join(script(f'{folder}/{f}') for f in doc['scripts']) + '</body></html>\n')
def places(out):
    out = os.path.abspath(out).replace('\\', '/') if out else ROOT + '/framework'
    return out + '/paks', out + ('/TLCFramework/mods' if out == ROOT + '/framework' else '/mods')
def write_page(folder, doc, out):
    d = f'{places(out)[1]}/{doc["mod"]}'; os.makedirs(d, exist_ok=True); t = page(folder, doc); open(f'{d}/cartridge.html', 'w', encoding='ascii', newline='\n').write(t)
    print(f'  page: {d}/cartridge.html, {len(t)//1024} KB'); return d

def song(folder, doc):
    """the module that goes on the cartridge: an .xm as it is, any other sound file cut up into one"""
    import module
    f = f'{folder}/{doc["song"]}'
    try:
        data = open(f, 'rb').read() if f.lower().endswith('.xm') else module.from_recording(f, doc['title'], doc.get('louder', 0))[0]; s = module.Song(data)
    except (ValueError, struct.error) as x: raise Bad(f'{doc["song"]}: {x}')
    print(f'  song: {s.info()["DurationSeconds"]:.0f} s, {s.channels} channels, {len(data)/1e6:.1f} MB'); return data, s.info()
MOD_LUA = '''-- %(mod)s: cartridges for the PECO terminals and the Data Recovery Deck, made by tools/cartridges/build.py.%(what)s
return function(Menu, dir)
    local tab = Menu.tab("Cartridges", "Homemade cartridges: games for the PECO terminals and music for the Data Recovery Deck.")
    for _, c in ipairs({
%(rows)s    }) do
        local item = Menu.items.get(c[1])
        tab:button{ text = "Take a copy: " .. c[2], desc = c[3],
            onClick = function(row)
                local have = item:count()                                  -- bag, belt and hands; not chests or decks
                if have > 0 then row:setText(c[2] .. ": you already have " .. (have == 1 and "one" or have))
                else row:setText(c[2] .. (item:give(1) > 0 and ": it is in your bag" or ": no room, or no save loaded")) end
            end }
    end
end
'''
def build(folder, doc, out, artwork=True):
    import package, writer, importlib.util as iu
    spec = iu.spec_from_file_location('item_build', ROOT + '/tools/items/build.py'); items = iu.module_from_spec(spec); spec.loader.exec_module(items)      # by path: several tools have a build.py
    from package import Item, Problem
    class Copy(Item):
        """any other single-object package, copied as it is; only what it refers to can change"""
        def __init__(s, path):
            k = s.k = package.Package(path); b = k.b; s.old = k.path.rsplit('/', 1)[-1]; s.e = next(e for e in k.E if e['name'] == s.old)
            s.body = b[k.H + s.e['off']:k.H + s.e['off'] + s.e['size']]; s.tail = b''; s.V = {}; s.names = list(k.N); s.imports = list(k.I); s.pk = list(k.pk); s.new_imports = []
            s.hashes = [struct.unpack_from('<Q', b, k.hash + 8*i)[0] for i in range((k.imp - k.hash)//8)]
            s.dep = [list(struct.unpack_from('<i4I', b, k.dh + 20*i)) for i in range((k.de - k.dh)//20)]; s.ent = list(struct.unpack_from(f'<{(k.pn - k.de)//4}i', b, k.de))
        def properties(s): return s.body
    def rename(p, old, new):                                             # in the package's names and in what it needs
        o, n = old.rsplit('/', 1)[-1], new.rsplit('/', 1)[-1]; hit = 0
        for l in (p.names, p.pk):
            for i, x in enumerate(l):
                if x in (old, o, f'{old}.{o}'): l[i] = new if x == old else n if x == o else f'{new}.{n}'; hit += 1
        h = package.package_id(o)
        if h in p.hashes: p.hashes[p.hashes.index(h)] = package.package_id(n)
        if not hit: raise Bad(f'{p.k.path} does not mention {old}; did a game update change it?')
    mod = doc['mod']; D = f'/Game/TLCMods/{mod}'; paks, mods = places(out); os.makedirs(paks, exist_ok=True); d = f'{mods}/{mod}'; os.makedirs(d, exist_ok=True); P = {}
    all_ = [(c.get('was') or f'{mod}_{c["name"]}', c) for c in doc['cartridges']] if doc.get('cartridges') else [(mod, doc)]           # the name its assets carry, and what it is
    home = lambda id, c: f'/Game/TLCMods/{id}' if c.get('was') else D                    # a cartridge that had a mod of its own keeps its place too, for the saves it is in
    for id, _ in all_:
        if any(l.endswith(f'/da_{id.lower()}_cartridge.uasset') for l in package.LOWER): raise Bad(f'DA_{id}_Cartridge: this name is taken')
    if not all_[0][1].get('song'): write_page(folder, doc, out)
    # artwork: icon and art are shown on screens, box is printed on the box
    job = dict(folder=D, models=[], icons=[dict(name=f'T_{n}_{id}', file=os.path.normpath(f'{folder}/{c[k]}')) for id, c in all_ for k, n in (('icon', 'Icon'), ('art', 'Art')) if c.get(k)], textures=[dict(name=f'T_Box_{id}', file=os.path.normpath(f'{folder}/{c["box"]}')) for id, c in all_ if c.get('box')])
    pics = [f'{paks}/TLCMod_{mod}_P.{e}' for e in ('pak', 'utoc', 'ucas')]
    if not artwork and (job['icons'] or job['textures']):
        try: have = open(pics[1], 'rb').read()
        except FileNotFoundError: raise Bad('the artwork was never built; run build.py without "items" first')
        for x in job['icons'] + job['textures']:
            if x['name'].encode() not in have: raise Bad(f'{x["name"]} is not in the artwork built before; run build.py without "items"')
    elif job['icons'] or job['textures']: items.cook(mod, job, os.path.dirname(paks))
    else: [os.remove(f) for f in pics if os.path.exists(f)]
    for id, c in all_: P.update(cartridge(folder, c, mod, id, home(id, c), D, package, Item, Copy, rename))
    writer.write(f'{paks}/TLCItem_{mod}_P', P)
    json.dump(dict(items=[{'asset': f'{home(id, c)}/DA_{id}_Cartridge', 'class': 'VoyageCartridgeItem', 'unlock': bool(c.get('unlock', True))} for id, c in all_]), open(d + '/items.json', 'w', newline='\n'), indent=2)
    if os.path.exists(folder + '/CREDITS.md'): import shutil; shutil.copy(folder + '/CREDITS.md', d)
    q = lambda t: '"' + ''.join('\\' + c if c in '"\\' else '\\n' if c == '\n' else c for c in t) + '"'
    if not os.path.exists(d + '/mod.lua'):
        import unicodedata; q8 = q; q = lambda t: q8(unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode())       # plain letters in the menu's script
        rows = ''.join('        { "DA_%s_Cartridge", %s, %s },\n' % (id, q(c['title']), q(c.get('description', '') + '\nPuts the boxed cartridge in your bag.' + (' Play it in a Data Recovery Deck.' if c.get('song') else ''))) for id, c in all_)
        open(d + '/mod.lua', 'w', encoding='utf-8', newline='\n').write(MOD_LUA % dict(mod=mod, rows=rows, what='' if all_[0][1].get('song') else ' The game itself is cartridge.html next to this file.'))
    print(f'Done: {paks}/TLC*_{mod}_P.* and {d}. Close the game, run framework/install.ps1, start it.')
def cartridge(folder, doc, mod, id, D, art, package, Item, Copy, rename):
    """one cartridge -> its packages"""
    P = {}
    if doc.get('song'):
        data, info = song(folder, doc); real = package.props.val; package.props.val = lambda k, b, p, t, x, inner, n, own, *more: (None, p + 4 + struct.unpack_from('<i', b, p)[0]) if n == 'RawBytes' else real(k, b, p, t, x, inner, n, own, *more)   # plain bytes: the module itself
        try: tune = Item('Audio/Music/Mod/Songs/touchin_thechip')
        finally: package.props.val = real
        for k, v in dict(info, SongName=doc['title'], SongAuthor=doc.get('author', ''), SourceFilePath=os.path.basename(doc['song'])).items(): tune.put(k, v)
        tune.V[tune.field('RawBytes')[0]] = (False, struct.pack('<i', len(data)) + data); P[f'{D}/DA_{id}_Song'] = tune.write(f'{D}/DA_{id}_Song')
        it = Item('Data/Assets/Cartridges/DA_Cartridge_Mod_Roz_roz_Lonelies'); it.put('DataAsset', f'{D}/DA_{id}_Song'); box = 'Music/MI_GameBox_Roz', 'Music/PECOMUSIC_Angerkoski'
    else:
        # which button presses the page gets, and the one value it can save
        meta = Item('Data/WebPages/Metadata/DA_WebPage_Meta_Last_Bastions'); meta.V[meta.field('PersistentKeys')[0]] = (False, struct.pack('<i', 1) + meta.name('cartSave')); P[f'{D}/DA_{id}_Inputs'] = meta.write(f'{D}/DA_{id}_Inputs')
        web = Item('Data/WebPages/Applications/DA_Application_Amiga_Boing_Ball'); web.put('Path', f'{MODS}/{mod}/cartridge.html'); web.put('PersistentKeyPrefix', mod + '_'); web.put('MetaData', f'{D}/DA_{id}_Inputs')
        if doc.get('sounds'):                                                # event name -> a sound of the game, played on Cart.notify(name)
            r = struct.pack('<ii', 0, len(doc['sounds']))
            for e, s in doc['sounds'].items(): r += web.text(e) + web.soft('/Game/' + package.game_path(s))
            web.V[web.field('GameEventSounds')[0]] = (False, r)
        P[f'{D}/DA_{id}_Page'] = web.write(f'{D}/DA_{id}_Page')
        it = Item('Data/Assets/Cartridges/DA_Cartridge_Amiga_Boing_Ball'); it.put('DataAsset', f'{D}/DA_{id}_Page'); box = 'MI_GameBox_TripleJump', 'T_GameBox_TripleJump'
    it.put('Name', doc['title']); it.put('Description', doc.get('description', ''))
    if doc.get('icon'): it.put('Icon', f'{art}/T_Icon_{id}')
    if doc.get('art'): it.put('BoxArt', f'{art}/T_Art_{id}')
    if doc.get('recipe'): it.put('Components', doc['recipe'])
    if 'weight' in doc: it.put('Weight', doc['weight'])
    if doc.get('box'):
        G = '/Game/AssetSets/Items/GameBox/'; mi = Copy(G[6:] + box[0]); rename(mi, G + box[1], f'{art}/T_Box_{id}'); P[f'{D}/MI_Box_{id}'] = mi.write(f'{D}/MI_Box_{id}')
        rename(it, G + box[0], f'{D}/MI_Box_{id}')
    P[f'{D}/DA_{id}_Cartridge'] = it.write(f'{D}/DA_{id}_Cartridge'); return P
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); a = sys.argv[1:]; out = None
    if '--out' in a: i = a.index('--out'); out = a[i+1]; del a[i:i+2]
    if not a: sys.exit(__doc__)
    folder = os.path.abspath(a[-1]).replace('\\', '/')
    try:
        doc = read(folder)
        if a[0] == 'page': write_page(folder, doc, out)
        elif a[0] == 'try': open(folder + '/try.html', 'w', encoding='ascii', newline='\n').write(page(folder, doc)); print(folder + '/try.html')
        else: build(folder, doc, out, a[0] != 'items')
    except Exception as x:
        if type(x).__name__ in ('Bad', 'Problem'): sys.exit('Cannot do this: ' + str(x))
        raise
