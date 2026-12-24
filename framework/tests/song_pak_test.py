"""Reads a built music cartridge back out of its pak: every link, and the song itself.   python song_pak_test.py <folder with cartridge.json> <folder with paks> <folder with mods>"""
import sys, struct, os, json, io
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).replace('\\', '/') + '/tools/'; sys.path.insert(0, R); sys.path[:0] = [R + 'items', R + 'export', R + 'sitclips', R + 'cartridges']
import package, archive, zen, container, module
from city import package_id
folder, paks, mods = sys.argv[1:4]; doc = json.load(open(folder + '/cartridge.json', encoding='utf-8')); mod = doc['mod']; container.P = os.path.abspath(paks).replace('\\', '/') + '/'; D = f'/Game/TLCMods/{mod}'
def chunks(n):
    c = container.C(n); return {struct.unpack_from('<Q', i)[0]: c.read(k) for k, i in enumerate(c.ids) if i[11] == 1}
own = chunks(f'TLCItem_{mod}_P'); art = chunks(f'TLCMod_{mod}_P') if os.path.exists(f'{paks}/TLCMod_{mod}_P.utoc') else {}
songs = [(c.get('was') or f'{mod}_{c["name"]}', c) for c in doc['cartridges']] if doc.get('cartridges') else [(mod, doc)]
home = {id: f'/Game/TLCMods/{id}' if c.get('was') else D for id, c in songs}
names = {package_id(f'{home[id]}/{n}'): (home[id], n) for id, _ in songs for n in (f'DA_{id}_Cartridge', f'DA_{id}_Song', f'MI_Box_{id}')}; game = {package_id('/Game/' + p[:-7]) for p in archive.FILES if p.endswith('.uasset')}; real = zen.open
def load(at):
    h, n = at; data = own[package_id(f'{h}/{n}')]; zen.open = lambda *a: io.BytesIO(data)
    try: return zen.Pkg(n)
    finally: zen.open = real
for h in own:
    k = load(names[h])
    for p in k.pk: assert package_id(p) in own or package_id(p) in art or package_id(p) in game, f'{names[h]} needs {p}, which is nowhere'
val = package.props.val; package.props.val = lambda k, b, p, t, x, inner, n, o, *more: (b[p+4:p+4+struct.unpack_from('<i', b, p)[0]], p + 4 + struct.unpack_from('<i', b, p)[0]) if n == 'RawBytes' else val(k, b, p, t, x, inner, n, o, *more)
def item(h, n):
    k = load((h, n)); keep = package.Package; package.Package = lambda p: k; k.path = f'{h[6:]}/{n}'
    try: return package.Item(k.path)
    finally: package.Package = keep
for id, doc in songs:
    it, tune = item(home[id], f'DA_{id}_Cartridge'), item(home[id], f'DA_{id}_Song')
    assert it.cls == 'VoyageCartridgeItem' and it.value('DataAsset') == f'{home[id]}/DA_{id}_Song' and it.value('Name') == doc['title']
    assert abs(it.value('Weight') - doc.get('weight', .3)) < 1e-4, it.value('Weight')
    assert tune.cls == 'ModTrackerAsset' and tune.tail == b'\0'*4, tune.tail; raw = package.props.val(tune.k, tune.V[tune.field('RawBytes')[0]][1], 0, 'Array', '', [], 'RawBytes', '')[0]; s = module.Song(raw)
    want = open(f'{folder}/{doc["song"]}', 'rb').read() if doc['song'].endswith('.xm') else module.from_recording(f'{folder}/{doc["song"]}', doc['title'], doc.get('louder', 0))[0]; assert raw == want, 'the song is not the one that went in'
    for k, v in s.info().items(): assert abs(tune.value(k) - v) < .01, (k, tune.value(k), v)
    print(tune.value('SongName'), '-', tune.value('SongAuthor'), f'{tune.value("DurationSeconds"):.1f} s, {len(raw)} bytes, identical to the module that was made')
    if art:
        assert it.value('DropVariations')[0]['MaterialOverridesBySlotIndex'] == {'0': f'soft:{home[id]}/MI_Box_{id}.MI_Box_{id}'}; assert it.value('Icon') == f'{D}/T_Icon_{id}' and it.value('BoxArt') == f'soft:{D}/T_Art_{id}.T_Art_{id}'
        for n in ('Icon', 'Art', 'Box'): assert package_id(f'{D}/T_{n}_{id}') in art, f'T_{n}_{id} was not cooked'
        b = art[package_id(f'{D}/T_Box_{id}')]; assert b'VirtualTextureBuiltData' in b or b'PF_DXT1' in b
assert [x['asset'] for x in json.load(open(f'{mods}/{mod}/items.json'))['items']] == [f'{home[id]}/DA_{id}_Cartridge' for id, _ in songs]; print('all links are good')
