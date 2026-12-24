"""Blender: a rigged character in any format -> plain numbers and textures for convert.py. Called by playermodel.py.
blender -b --factory-startup --disable-autoexec --python extract.py -- <model> <output folder> <largest texture>
Writes model.npz (centimetres, Z up, the axes as in the file) and one set of textures per material. Changes nothing in the model's own file."""
import bpy, sys, os, json, math, numpy as np
SRC, OUT, MOST = sys.argv[sys.argv.index('--')+1:][:3]; MOST = int(MOST); os.makedirs(OUT, exist_ok=True)
ext = SRC.lower().rsplit('.', 1)[-1]
if ext == 'blend': bpy.ops.wm.open_mainfile(filepath=SRC, load_ui=False)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if ext in ('glb', 'gltf'): bpy.ops.import_scene.gltf(filepath=SRC)
    elif ext == 'vrm':                                                 # a glb with another name
        import shutil; f = OUT + '/source.glb'; shutil.copy(SRC, f); bpy.ops.import_scene.gltf(filepath=f)
    elif ext == 'fbx': bpy.ops.import_scene.fbx(filepath=SRC)
    else: raise SystemExit('! the model must be .fbx, .glb, .gltf, .vrm or .blend')
S = bpy.context.scene; unit = 100*(S.unit_settings.scale_length if ext == 'blend' and S.unit_settings.system != 'NONE' else 1.0)
def rig_of(o):
    for m in o.modifiers:
        if m.type == 'ARMATURE' and m.object: return m.object
    return o.parent if o.parent and o.parent.type == 'ARMATURE' else None
arms = {}
for o in S.objects:
    if o.type == 'MESH' and len(o.data.polygons) and rig_of(o) and not o.hide_render: arms.setdefault(rig_of(o).name, []).append(o)
if not arms: raise SystemExit('! no visible mesh with an armature in this file. The model has to be rigged: every part needs an Armature modifier (or an armature as parent) and vertex groups named like the bones.')
name = max(arms, key=lambda a: sum(len(o.data.vertices) for o in arms[a])); arm = bpy.data.objects[name]; obs = sorted(arms[name], key=lambda o: o.name)
for a in arms:
    if a != name: print(f'! left out, because they belong to another armature ({a}):', ', '.join(o.name for o in arms[a]))
loose = [o.name for o in S.objects if o.type == 'MESH' and len(o.data.polygons) and not rig_of(o) and not o.hide_render and not o.name.startswith(('Icosphere', 'WGT', 'cs_'))]
if loose: print('! left out, because they have no armature:', ', '.join(loose))
arm.data.pose_position = 'REST'; bpy.context.view_layer.update(); D = bpy.context.evaluated_depsgraph_get()
bones = arm.data.bones; names = [b.name for b in bones]; at = {n: i for i, n in enumerate(names)}; M = np.array(arm.matrix_world)
W = lambda v: (M[:3, :3]@np.array(v)+M[:3, 3])*unit
P, N, UV, T, TM, J, WT, mats, off = [], [], [], [], [], [], [], [], 0; other = {}; unweighted = 0
for o in obs:
    for m in o.modifiers:                                             # the model as seen, but in its rest pose
        if m.type in ('SUBSURF', 'MULTIRES'): m.show_viewport = m.show_render
        if m.type == 'SUBSURF': m.levels = min(m.levels, 1)
    e = o.evaluated_get(D); me = bpy.data.meshes.new_from_object(e, preserve_all_data_layers=True, depsgraph=D); me.transform(o.matrix_world)
    if o.matrix_world.determinant() < 0: me.flip_normals()
    me.calc_loop_triangles(); n = len(me.vertices); nl = len(me.loops)
    if not me.uv_layers: print(f'! {o.name} has no UV map: its texture will be one flat colour')
    co = np.empty(3*n, 'f4'); me.vertices.foreach_get('co', co); lv = np.empty(nl, 'i4'); me.loops.foreach_get('vertex_index', lv)
    cn = np.array([x.vector for x in me.corner_normals], 'f4'); uv = np.zeros(2*nl, 'f4')
    if me.uv_layers: (next((u for u in me.uv_layers if u.active_render), me.uv_layers[0])).uv.foreach_get('vector', uv)
    tl = np.array([t.loops for t in me.loop_triangles], 'i4').reshape(-1, 3); tm = np.array([t.material_index for t in me.loop_triangles], 'i4')
    slots = [s.material for s in o.material_slots] or [None]; look = []
    for s in slots:
        if s not in mats: mats.append(s)
        look.append(mats.index(s))
    P.append(co.reshape(-1, 3)*unit); N.append(cn[tl].reshape(-1, 3)); UV.append(uv.reshape(-1, 2)[tl].reshape(-1, 2)); T.append(lv[tl]+off); TM.append(np.array(look)[np.minimum(tm, len(look)-1)])
    gn = [g.name for g in o.vertex_groups]; j = np.zeros((n, 8), 'i4'); w = np.zeros((n, 8), 'f4')
    for v in me.vertices:
        g = []
        for x in v.groups:
            if x.weight <= 1e-4 or x.group >= len(gn): continue
            b = at.get(gn[x.group])
            if b is None: other[gn[x.group]] = other.get(gn[x.group], 0)+1
            elif bones[b].use_deform or ext != 'blend': g.append((x.weight, b))
        g = sorted(g, reverse=True)[:8]
        if not g:
            unweighted += 1
            if o.parent_type == 'BONE' and o.parent_bone in at: g = [(1, at[o.parent_bone])]; unweighted -= 1
        for k, (x, b) in enumerate(g): j[v.index, k] = b; w[v.index, k] = x
    J.append(j); WT.append(w); off += n
if unweighted: print(f'! {unweighted} points have no bone weights; they will follow the nearest weighted point')
if other: print('! vertex groups that are no bones, ignored:', ', '.join(sorted(other)[:12]))
# materials: colour, normal and roughness/metallic pictures, whatever way they are wired
def pixels(i): w, h = i.size; a = np.empty(w*h*4, 'f4'); i.pixels.foreach_get(a); return a.reshape(h, w, 4)
def save(f, a):
    h, w = a.shape[:2]; b = np.ones((h, w, 4), 'f4'); b[..., :3] = np.clip(a[..., :3], 0, 1); i = bpy.data.images.new(f, w, h); i.colorspace_settings.name = 'Non-Color'
    i.pixels.foreach_set(b.ravel()); i.filepath_raw = f'{OUT}/{f}.png'; i.file_format = 'PNG'; i.save()
def source(sock, depth=0):
    if not sock or not sock.is_linked or depth > 8: return None, None
    l = sock.links[0]; n = l.from_node
    if n.type == 'TEX_IMAGE' and n.image and n.image.size[0]: return n.image, None
    if n.type in ('SEPARATE_COLOR', 'SEPRGB'): i, _ = source(n.inputs[0], depth+1); return i, list(n.outputs).index(l.from_socket)
    for s in n.inputs:
        i, c = source(s, depth+1)
        if i: return i, c
    return None, None
def fit(a, w, h): return a[(np.arange(h)*a.shape[0]//h)][:, (np.arange(w)*a.shape[1]//w)]
power2 = lambda n: max(128, min(MOST, 2**round(math.log2(n)))); srgb = lambda c: [x*12.92 if x <= .0031308 else 1.055*max(x, 0)**(1/2.4)-.055 for x in c]; info = []
for k, m in enumerate(mats):
    nodes = m.node_tree.nodes if m and m.node_tree else []; bs = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None); g = lambda n: bs.inputs[n] if bs else None
    val = lambda n, d: g(n).default_value if bs else d; ci, _ = source(g('Base Color')); ni, _ = source(g('Normal')); ri, rc = source(g('Roughness')); mi, mc = source(g('Metallic')); ai, _ = source(g('Alpha')); note = ''
    if not bs and nodes:                                              # toon and unlit shaders: take the first picture as the colour
        ci = next((n.image for n in nodes if n.type == 'TEX_IMAGE' and n.image and n.image.size[0]), None); note = 'no Principled shader, first picture used as colour'
    big = [i for i in (ci, ni, ri, mi) if i]; w, h = (power2(max(i.size[0] for i in big)), power2(max(i.size[1] for i in big))) if big else (128, 128); flat = lambda *c, h=128, w=128: np.ones((h, w, 4), 'f4')*np.array([*c, 1], 'f4')
    col = fit(pixels(ci), w, h) if ci else flat(*srgb(list(val('Base Color', (.5, .5, .5, 1)))[:3])); save(f'{k}_C', col)
    a = fit(pixels(ni), w, h).copy() if ni else flat(.5, .5, 1)
    if ni: a[..., 1] = 1-a[..., 1]                                    # Blender's green up -> Unreal's green down
    save(f'{k}_N', a); o = flat(1, val('Roughness', .6), val('Metallic', 0), **(dict(h=h, w=w) if ri or mi else {}))
    if ri: o[..., 1] = fit(pixels(ri), w, h)[..., rc if rc is not None else 1]
    if mi: o[..., 2] = fit(pixels(mi), w, h)[..., mc if mc is not None else 2]
    save(f'{k}_ORM', o); clear = bool(ci and ai and col[..., 3].min() < .5) or val('Alpha', 1) < .99
    info.append(dict(name=m.name if m else 'none', size=[w, h], color=bool(ci), normal=bool(ni), roughness=bool(ri), metallic=bool(mi), see_through=clear, note=note)); print('material', k, info[-1])
np.savez(OUT + '/model.npz', pos=np.concatenate(P), tri=np.concatenate(T), corner_normal=np.concatenate(N), corner_uv=np.concatenate(UV), mat=np.concatenate(TM), joints=np.concatenate(J), weights=np.concatenate(WT), bones=np.array(names),
         parent=np.array([at[b.parent.name] if b.parent else -1 for b in bones]), head=np.array([W(b.head_local) for b in bones]), tail=np.array([W(b.tail_local) for b in bones]))
json.dump(dict(materials=info, armature=name, meshes=[o.name for o in obs]), open(OUT + '/model.json', 'w'), indent=1); print('read', len(obs), 'meshes', off, 'points', sum(map(len, T)), 'triangles', len(names), 'bones')
