"""Reads a built cartridge back out of its pak and checks every link.   python cartridge_pak_test.py <mod> <folder with paks> <folder with mods>"""
import sys, struct, os, json, io, contextlib
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).replace('\\', '/') + '/tools/'; sys.path.insert(0, R); sys.path[:0] = [R + 'items', R + 'export', R + 'sitclips']
import package, archive, zen, container
from city import package_id
mod, paks, mods = sys.argv[1:4]; container.P = os.path.abspath(paks).replace('\\', '/') + '/'; D = f'/Game/TLCMods/{mod}'
def chunks(n):
    c = container.C(n); return {struct.unpack_from('<Q', i)[0]: c.read(k) for k, i in enumerate(c.ids) if i[11] == 1}
own = chunks(f'TLCItem_{mod}_P'); art = chunks(f'TLCMod_{mod}_P') if os.path.exists(f'{paks}/TLCMod_{mod}_P.utoc') else {}
names = {package_id(f'{D}/{n}'): n for n in (f'DA_{mod}_Cartridge', f'DA_{mod}_Page', f'DA_{mod}_Inputs', f'MI_Box_{mod}', f'T_Icon_{mod}', f'T_Art_{mod}', f'T_Box_{mod}')}
game = {package_id('/Game/' + p[:-7]) for p in archive.FILES if p.endswith('.uasset')}
real = zen.open
def load(n):                                                             # the reader opens its file by name: hand it ours
    data = own[package_id(f'{D}/{n}')]; zen.open = lambda *a: io.BytesIO(data)
    try: return zen.Pkg(n)
    finally: zen.open = real
for h, data in own.items():
    n = names[h]; k = load(n); print(n, '->', k.pk)
    for p in k.pk: assert package_id(p) in own or package_id(p) in art or package_id(p) in game, f'{n} needs {p}, which is nowhere'
def item(n, cls=None):
    k = load(n); keep = package.Package; package.Package = lambda p: k; k.path = f'TLCMods/{mod}/{n}'
    try: return package.Item(k.path)
    finally: package.Package = keep
it, web, meta = (item(f'DA_{mod}_{n}') for n in ('Cartridge', 'Page', 'Inputs'))
for i, fs in ((it, ('Name', 'Description', 'DataAsset', 'Icon', 'BoxArt', 'CategoryAsset', 'DropVariations')), (web, ('Path', 'PersistentKeyPrefix', 'MetaData')), (meta, ('bHandleInputs', 'PersistentKeys'))):
    print(i.cls, {f: i.value(f) for f in fs})
assert it.value('DataAsset') == f'{D}/DA_{mod}_Page' and web.value('MetaData') == f'{D}/DA_{mod}_Inputs' and meta.value('PersistentKeys') == ['cartSave'] and meta.value('bHandleInputs') == 1
path = web.value('Path'); assert path == f'../Binaries/Win64/ue4ss/Mods/TLCFramework/mods/{mod}/cartridge.html'
page = open(f'{mods}/{mod}/cartridge.html', 'rb').read(); assert page.isascii() and b'Cart.run(' in page and b'src=' not in page
assert json.load(open(f'{mods}/{mod}/items.json'))['items'][0]['asset'] == f'{D}/DA_{mod}_Cartridge'
if art:
    v = it.value('DropVariations')[0]['MaterialOverridesBySlotIndex']; assert v == {'0': f'soft:{D}/MI_Box_{mod}.MI_Box_{mod}'}, v
    assert it.value('Icon') == f'{D}/T_Icon_{mod}' and it.value('BoxArt') == f'soft:{D}/T_Art_{mod}.T_Art_{mod}'
    for n in ('Icon', 'Art', 'Box'): assert package_id(f'{D}/T_{n}_{mod}') in art, f'T_{n}_{mod} was not cooked'
    b = art[package_id(f'{D}/T_Box_{mod}')]; assert b'VirtualTextureBuiltData' in b or b'PF_DXT1' in b; print('box texture', len(b), 'bytes')
print('all links are good')
