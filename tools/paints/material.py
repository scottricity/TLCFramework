"""Copies the game's cooked material instances under a new name, with another picture, colours and numbers. A copy keeps the compiled shaders of the
original (they stay in the game's archive and are found by id), so nothing has to be compiled. Only reads the game. Used by paint.py.

  python material.py <material>...     what a material instance sets"""
import os, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.dirname(HERE); sys.path[:0] = [os.path.join(TOOLS, x) for x in ('items', 'sitclips')]
import package, zen, props
from package import Problem, Item, game_path, package_id
from archive import Package
from container import C

STRUCT = dict(ScalarParameterValues='ScalarParameterValue', VectorParameterValues='VectorParameterValue', DoubleVectorParameterValues='DoubleVectorParameterValue', TextureParameterValues='TextureParameterValue',
    RuntimeVirtualTextureParameterValues='RuntimeVirtualTextureParameterValue', FontParameterValues='FontParameterValue', BasePropertyOverrides='MaterialInstanceBasePropertyOverrides',
    StaticParametersRuntime='StaticParameterSetRuntimeData', NaniteOverrideMaterial='MaterialOverrideNanite', TextureStreamingData='MaterialTextureInfo', LightmassSettings='LightmassMaterialInterfaceSettings', UserSceneTextureOverrides='UserSceneTextureOverride')
def _schema():
    """teaches the reader the engine's material classes: material-structs.txt is the output of reflect/structs.py"""
    cur = None
    for l in open(HERE + '/material-structs.txt', encoding='utf-8'):
        w = l.split()
        if l.startswith('struct '): cur = zen.ST[w[1]] = []
        elif l.startswith('enum '): cur = None
        elif cur is not None and w: cur.append(w)
    props.SUP['StaticSwitchParameter'] = 'StaticParameterBase'
    for c in ('MaterialInstance', 'MaterialInterface'):
        sup, L = zen.C[c]; out = []
        for w in L:
            if w[0] == 'Struct' and len(w) < 4 and w[1] in STRUCT: w = ['Struct', w[1], '0x0', STRUCT[w[1]]]
            out += [w]*8 if w[1] == 'PhysicalMaterialMap' else [w]        # PhysicalMaterialMap[8]: a fixed array takes 8 places
        zen.C[c] = (sup, out)
_schema()

_head = []
def shaders(path):
    """ids of the shader maps a package of the game uses, as its archive lists them"""
    if not _head:
        c = C('pakchunk0-Windows'); h = c.read(next(i for i, x in enumerate(c.ids) if x[11] == 6)); n = struct.unpack_from('<I', h, 16)[0]
        _head.extend((h, 20 + 8*n + 4, {x: j for j, x in enumerate(struct.unpack_from(f'<{n}Q', h, 20))}))
    h, p, idx = _head; at = p + 16*idx[package_id('/Game/' + path)] + 8; n, o = struct.unpack_from('<2I', h, at)
    return [h[at+o+8*i:at+o+8*i+8] for i in range(n)]

class Material(Item):
    LISTS = dict(ScalarParameterValues=('Float', '<f'), VectorParameterValues=('LinearColor', '<4f'), TextureParameterValues=('Object', '<i'))
    def __init__(s, path):
        super().__init__(game_path(path))
        if s.cls != 'MaterialInstanceConstant': raise Problem(path + ' is not a material instance')
        s.k.N = s.names                                                     # one list, so names added by set() can be read back
        s.shaders = shaders(s.k.path)
        for x in s.shaders:
            if x not in s.k.b: raise Problem(f'{path}: its shader ids are not where they are expected. A game update may have changed the format.')
    def params(s):
        r = {}
        for f in s.LISTS:
            for x in s.value(f) or []: r[(x.get('ParameterInfo') or {}).get('Name')] = x.get('ParameterValue', 0) or (0 if f[0] == 'S' else None)
        return r
    def switches(s): return {x['ParameterInfo']['Name']: bool(x.get('Value')) for x in (s.value('StaticParametersRuntime') or {}).get('StaticSwitchParameters') or []}
    def set(s, name, v):
        """a number or a linear colour (r, g, b); the material's base must know the name, or the game ignores it"""
        kind = 'VectorParameterValues' if isinstance(v, (tuple, list)) else 'ScalarParameterValues'; i, (n, t, x, inner) = s.field(kind); rows = []
        if i in s.V and not s.V[i][0]:
            b = s.V[i][1]; c = struct.unpack_from('<i', b)[0]; p = 4
            for _ in range(c):
                d, q = props.val(s.k, b, p, inner[0][0], inner[0][2], [], n, s.cls, True); rows.append((d['ParameterInfo']['Name'], b[p:q], d)); p = q
        value = struct.pack('<4f', *v[:3], v[3] if len(v) > 3 else 1) if isinstance(v, (tuple, list)) else struct.pack('<f', v)
        old = next((r for r in rows if r[0] == name), None); guid = struct.pack('<4I', *(old[2].get('ExpressionGUID') or (0,)*4)) if old else b'\0'*16
        row = (name, b'\0\7' + b'\0\7' + s.name(name) + struct.pack('<Bi', 2, -1) + value + guid)          # three values each, none left out; 2 = an ordinary parameter
        rows = [row if r is old else r for r in rows] if old else rows + [row]
        s.V[i] = (False, struct.pack('<i', len(rows)) + b''.join(r[1] for r in rows))
    def swap(s, old, new):
        """uses another texture wherever this one is used"""
        if old not in s.pk: raise Problem(f'{s.old} does not use {old}')
        i = s.pk.index(old); h = package_id(old.rsplit('/', 1)[-1]); j = s.hashes.index(h)
        use = [n for n, x in enumerate(s.imports) if x >> 62 == 2 and (x & (1 << 62)-1) >> 32 == i]
        if len(use) != 1 or s.imports[use[0]] & 0xffffffff != j or sum(x >> 62 == 2 and x & 0xffffffff == j for x in s.imports) != 1: raise Problem(f'{s.old}: {old} cannot be replaced')
        s.pk[i] = new; s.hashes[j] = package_id(new.rsplit('/', 1)[-1])
    def write(s, package=None):
        b, need = super().write(package); return b, need, dict(shaders=s.shaders)

def LOWER_PAINTS():
    """paths of the game's own paints"""
    return [v[:-7] for l, v in sorted(package.LOWER.items()) if l.startswith('data/assets/items/paints/da_paint_') and l.endswith('.uasset')]
def parts(paint):
    """{'Boat/Hull': material path, ..., 'Bucket': ...} of a paint of the game"""
    it = paint if isinstance(paint, Item) else Item(game_path(paint)); clean = lambda x: x.removeprefix('soft:').split('.')[0].removeprefix('/Game/')
    r = {f'{a}/{b}': clean(y['Material']) for a, x in it.value('PaintSet').items() if a != 'Default' for b, y in x['Parts'].items()}
    for y in it.value('DropVariations')[0]['MaterialOverridesBySlotIndex'].values(): r['Bucket'] = clean(y)
    return r

if __name__ == '__main__':
    for p in sys.argv[1:]:
        m = Material(p); print('==', m.k.path); print('  parent =', m.value('Parent'))
        for n, x in list(m.params().items()) + [('switch ' + n, x) for n, x in m.switches().items()]: print(f'  {n} = {x}')
