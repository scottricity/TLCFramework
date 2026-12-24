"""Exports models and textures of The Last Caretaker for editing.

  python export.py find <text>...              list matching models, textures and materials
  python export.py <name or path>... [--lod N] [--out FOLDER] [--no-textures]

A model becomes <out>/<name>/<name>.glb (textures inside, bones and weights for skeletal meshes), textures/*.png as the game has them,
and info.json (slots, materials, bones, sockets). A texture becomes a PNG; a material exports its textures. Only reads the game's files."""
import sys, os, re, json, struct, io, argparse, numpy as np
from PIL import Image
import archive, mesh, texture
from archive import Package, FILES

KIND = dict(SkeletalMesh='model (bones)', StaticMesh='model', Texture2D='texture', Material='material', MaterialInstanceConstant='material')
def kind(path):
    try: return Package(path).main(*KIND)[1]
    except Exception: return None
def resolve(q):
    q = q.replace('\\', '/').removeprefix('/Game/').removesuffix('.uasset').split('.')[0].strip('/')
    if q.lower() + '.uasset' in archive.LOWER: return archive.LOWER[q.lower() + '.uasset'][:-7]
    hit = [f[:-7] for f in FILES if f.endswith('.uasset') and f[:-7].rsplit('/', 1)[-1].lower() == q.lower()]
    if len(hit) == 1: return hit[0]
    if hit: raise SystemExit(f'"{q}" exists several times, give the path:\n  ' + '\n  '.join(hit))
    raise SystemExit(f'"{q}" is not in the game. Search with: python export.py find {q}')

def role(name, fmt):
    n = name.lower()
    if fmt == 'PF_BC5' or n.endswith(('_n', '_normal')): return 'normal'
    if n.endswith(('_orm', 'occlusionroughnessmetallic', '_rma')): return 'orm' if not n.endswith('_rma') else 'other'
    if n.endswith(('_e', '_emissive', '_emission')): return 'emissive'
    if n.endswith(('_d', '_bc', '_a', '_c', 'basecolor', '_albedo', '_diffuse', '_color')): return 'color'
    return 'other'
def material_textures(path, depth=0):
    """textures a material uses, nearest first: an instance's own ones hide its parent's of the same role"""
    try: k = Package(path)
    except KeyError: return []
    own, parents = [], []
    for x in k.imports():
        c = kind(x)
        if c == 'Texture2D': own.append(x)
        elif c in ('Material', 'MaterialInstanceConstant') and depth < 6: parents.append(x)
    for x in parents: own += [t for t in material_textures(x, depth+1) if t not in own]
    return own
def words(s): return set(re.findall(r'[A-Z]?[a-z]+|[A-Z]+(?![a-z])', s.rsplit('/', 1)[-1])) - {'T', 'M', 'MI', 'SM', 'SK', 'D', 'N', 'E', 'ORM', 'Inst', 'Material'}
DONE = {}
def save_texture(path, folder):
    """-> (file, role); normal maps get their blue channel back, the green one stays the Unreal way round"""
    if (path, folder) in DONE: return DONE[path, folder]
    t = texture.load(Package(path)); a = t['rgba']; name = path.rsplit('/', 1)[-1]; r = role(name, t['fmt'])
    if t['fmt'] == 'PF_BC5':
        a = a.copy(); x = a[:, :, 0].astype('f4')/127.5 - 1; y = a[:, :, 1].astype('f4')/127.5 - 1
        a[:, :, 2] = (np.sqrt(np.clip(1 - x*x - y*y, 0, 1))*127.5 + 127.5 + .5).clip(0, 255).astype('u1')
    os.makedirs(folder, exist_ok=True); f = f'{folder}/{name}.png'; im = Image.fromarray(a)
    if a[:, :, 3].min() == 255: im = im.convert('RGB')
    im.save(f, compress_level=4); print(f'  texture {name}: {a.shape[1]}x{a.shape[0]} {t["fmt"]}, {r}'); DONE[path, folder] = f, r; return f, r

class Glb:
    def __init__(s): s.j = dict(asset=dict(version='2.0', generator='TLC asset exporter'), bufferViews=[], accessors=[], images=[], textures=[], materials=[], samplers=[{}]); s.b = bytearray()
    def view(s, raw, target=None):
        while len(s.b) % 4: s.b.append(0)
        v = dict(buffer=0, byteOffset=len(s.b), byteLength=len(raw)); target and v.update(target=target); s.b += raw; s.j['bufferViews'].append(v); return len(s.j['bufferViews'])-1
    def acc(s, a, typ, target=None, norm=False, box=False):
        a = np.ascontiguousarray(a); ct = {'f': 5126, 'H': 5123, 'B': 5121, 'I': 5125, 'L': 5125}[a.dtype.char]
        o = dict(bufferView=s.view(a.tobytes(), target), componentType=ct, count=len(a), type=typ); norm and o.update(normalized=True)
        if box: o.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        s.j['accessors'].append(o); return len(s.j['accessors'])-1
    def image(s, raw, name, mime):
        s.j['images'].append(dict(name=name, mimeType=mime, bufferView=s.view(raw))); s.j['textures'].append(dict(source=len(s.j['images'])-1, sampler=0)); return dict(index=len(s.j['textures'])-1)
    def save(s, f):
        while len(s.b) % 4: s.b.append(0)
        s.j['buffers'] = [dict(byteLength=len(s.b))]; j = json.dumps({k: v for k, v in s.j.items() if v}).encode(); j += b' '*(-len(j) % 4)
        with open(f, 'wb') as o: o.write(struct.pack('<4sII', b'glTF', 2, 28+len(j)+len(s.b)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(s.b), b'BIN\0')); o.write(s.b)

# Unreal: centimetres, Z up, left-handed. glTF: metres, Y up, right-handed. Swapping Y and Z does both.
vec = lambda a, s=1.0: np.asarray(a, 'f4')[..., [0, 2, 1]] * np.float32(s)
quat = lambda q: [-q[0], -q[2], -q[1], q[3]]
def matrix(q, t, s):
    x, y, z, w = q; R = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]]); M = np.eye(4); M[:3, :3] = R*np.array(s); M[:3, 3] = t; return M

def sockets(k):
    """attachment points: from the mesh's skeleton and the mesh itself"""
    try:
        import props
        for n in ('RelativeLocation', 'RelativeScale'): props.CSTRUCT[n] = 'Vector'
        props.CSTRUCT['RelativeRotation'] = 'Rotator'
    except Exception: return []
    out = []
    for p in [k] + [Package(x) for x in k.imports() if kind_of_skeleton(x)]:
        for e in p.E:
            if (p.oi(e['cls']) or '').endswith('/SkeletalMeshSocket'):
                o = {}
                try: props.tagged(p, p.b, p.H+e['off'], props.cls('SkeletalMeshSocket'), 'SkeletalMeshSocket', o)
                except Exception as x: o['unread'] = str(x)[:80]
                out.append({a: (list(v) if isinstance(v, tuple) else v) for a, v in o.items()})
    return out
def kind_of_skeleton(x):
    try: return Package(x).main('Skeleton')[1]
    except Exception: return None

def export_model(path, out, lod, textures):
    k = Package(path); m = mesh.load(k, lod); name = path.rsplit('/', 1)[-1]; folder = f'{out}/{name}'; os.makedirs(folder, exist_ok=True)
    tris = sum(s['tris'] for s in m['sections']); print(f'{name}: {m["kind"]}, detail level {m["lod"]}, {len(m["pos"])} vertices, {tris} triangles')
    if m['lod'] != lod: print(f'  ! detail level {lod} does not exist, exported {m["lod"]}')
    simple = m['lod'] == 0 and m['nanite'] and m['nanite'] > tris*1.05
    if simple: print(f'  ! SIMPLIFIED: the full model has {m["nanite"]} triangles, stored only as Nanite data, which this tool cannot read. Look for a version with bones (SK_...).')
    g = Glb(); pos = vec(m['pos'], .01); nrm = vec(m['nrm']); idx = m['idx'].reshape(-1)
    t = idx[:len(idx)//3*3].reshape(-1, 3); face = np.cross(pos[t[:, 1]]-pos[t[:, 0]], pos[t[:, 2]]-pos[t[:, 0]]); agree = (np.einsum('ij,ij->i', face, nrm[t].sum(1)) > 0).mean(); flip = agree < .5
    if .1 < agree < .9: print(f'  ! only {max(agree, 1-agree):.0%} of the faces agree with their normals')
    attr = dict(POSITION=g.acc(pos, 'VEC3', 34962, box=True), NORMAL=g.acc(nrm, 'VEC3', 34962))
    for i in range(m['uv'].shape[1]): attr[f'TEXCOORD_{i}'] = g.acc(m['uv'][:, i], 'VEC2', 34962)
    if m['col'] is not None: attr['COLOR_0'] = g.acc(m['col'], 'VEC4', 34962, norm=True)
    if m['skin']:
        J, W = m['skin']; o = np.argsort(-W, 1)[:, :4]; J = np.take_along_axis(J, o, 1); W = np.take_along_axis(W, o, 1)
        if J.shape[1] < 4: q = 4-J.shape[1]; J = np.pad(J, ((0, 0), (0, q))); W = np.pad(W, ((0, 0), (0, q)))
        W = W / np.maximum(W.sum(1, keepdims=True), 1e-6); attr.update(JOINTS_0=g.acc(np.where(W > 0, J, 0).astype('<u2'), 'VEC4', 34962), WEIGHTS_0=g.acc(W.astype('<f4'), 'VEC4', 34962))
    used = sorted({s['material'] for s in m['sections']}); mats = {}; info = []
    for i in used:
        slot, mp = m['slots'][i] if i < len(m['slots']) else (f'slot_{i}', None); mat = dict(name=mp.rsplit('/', 1)[-1] if mp else slot, pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=.6)); have = {}; allt = []
        if textures and mp and mp.startswith('/Game/'):
            near = words(mp) | words(path); tl = material_textures(mp[6:])
            for x in sorted(tl, key=lambda x: -len(near & words(x))):        # layers such as snow and dirt come after the model's own textures
                try: f, r = save_texture(x, folder + '/textures')
                except SystemExit as err: print(f'  ! {x}: {err}'); continue
                allt.append(x); have.setdefault(r, f)
        pbr = mat['pbrMetallicRoughness']
        def put(f, fix=None):
            im = Image.open(f); im = fix(im) if fix else im; b = io.BytesIO(); im.save(b, 'PNG', compress_level=4); return g.image(b.getvalue(), os.path.basename(f)[:-4], 'image/png')
        def green(im): r, gr, b = im.convert('RGB').split(); return Image.merge('RGB', (r, gr.point(lambda v: 255-v), b))
        if 'color' in have: pbr['baseColorTexture'] = put(have['color'])
        if 'orm' in have: tx = put(have['orm']); pbr.update(metallicRoughnessTexture=tx, metallicFactor=1, roughnessFactor=1); mat['occlusionTexture'] = dict(tx)
        if 'normal' in have: mat['normalTexture'] = put(have['normal'], green)   # glTF wants the green channel the other way round
        if 'emissive' in have: mat.update(emissiveTexture=put(have['emissive']), emissiveFactor=[1, 1, 1])
        g.j['materials'].append(mat); mats[i] = len(g.j['materials'])-1; info.append(dict(index=i, slot=slot, material=mp, textures=['/Game/' + x for x in allt]))
    prims = []
    for s in m['sections']:
        a = idx[s['first']:s['first']+3*s['tris']].reshape(-1, 3); a = a[:, [0, 2, 1]] if flip else a
        prims.append(dict(attributes=attr, indices=g.acc(a.reshape(-1).astype('<u4'), 'SCALAR', 34963), material=mats[s['material']]))
    g.j['meshes'] = [dict(name=name, primitives=prims)]; nodes = [dict(name=name, mesh=0)]; roots = [0]
    if m['bones']:
        W = []
        for i, (n, a, q, t, s) in enumerate(m['bones']):
            nodes.append(dict(name=n, translation=vec(t, .01).tolist(), rotation=quat(q), scale=vec(s).tolist())); M = matrix(quat(q), np.float64(t)[[0, 2, 1]]*.01, np.float64(s)[[0, 2, 1]]); W.append(W[a] @ M if a >= 0 else M)
            if a >= 0: nodes[a+1].setdefault('children', []).append(i+1)
            else: roots.append(i+1)
        ib = np.array([np.linalg.inv(x).T for x in W], '<f4').reshape(-1, 16); nodes[0]['skin'] = 0
        g.j['skins'] = [dict(inverseBindMatrices=g.acc(ib, 'MAT4'), joints=list(range(1, len(W)+1)), skeleton=1)]
    g.j.update(nodes=nodes, scenes=[dict(nodes=roots)], scene=0); g.save(f'{folder}/{name}.glb')
    json.dump(dict(source='/Game/' + path, kind=m['kind'], detail_level=m['lod'], vertices=len(m['pos']), triangles=tris, simplified_from=m['nanite'] if simple else None, size_cm=np.round(np.ptp(m['pos'], 0), 2).tolist(),
        slots=info, bones=[dict(name=b[0], parent=m['bones'][b[1]][0] if b[1] >= 0 else None, position=b[3], rotation=b[2]) for b in m['bones'] or []], sockets=sockets(k)), open(f'{folder}/info.json', 'w'), indent=1, default=str)
    print(f'  -> {folder}/{name}.glb')

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('what', nargs='+'); ap.add_argument('--lod', type=int, default=0); ap.add_argument('--out', default=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).replace('\\', '/') + '/exports'); ap.add_argument('--no-textures', action='store_true')
    a = ap.parse_args()
    if a.what[0] == 'find':
        w = [x.lower() for x in a.what[1:]]; n = 0
        for f in sorted(FILES):
            if f.endswith('.uasset') and all(x in f.lower() for x in w):
                c = kind(f[:-7])
                if c: n += 1; print(f'{KIND[c]:14} {f[:-7]}')
                if n >= 200: print('... more; narrow the search'); break
        return n or print('nothing found')
    for q in a.what:
        p = resolve(q); c = kind(p)
        if c in ('SkeletalMesh', 'StaticMesh'): export_model(p, a.out, a.lod, not a.no_textures)
        elif c == 'Texture2D': print(p); print('  -> ' + save_texture(p, a.out + '/textures')[0])
        elif c: print(p); [save_texture(t, f'{a.out}/{p.rsplit("/", 1)[-1]}/textures') for t in material_textures(p)]
        else: raise SystemExit(f'{p} is neither a model, a texture nor a material')
if __name__ == '__main__': main()
