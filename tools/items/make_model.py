"""Blender: any model file -> a mesh, textures and an icon the game can use. Called by build.py.
blender -b --factory-startup --python make_model.py -- <model> <output folder> <mesh name> <icon file or "">
Writes <mesh>.fbx with a simple collision hull, T_<mesh>_<n>_{C,N,ORM}.png per material, icon, model.json. Real size, origin as in the file."""
import bpy, bmesh, sys, os, json, math, numpy as np
from mathutils import Vector
SRC, OUT, NAME, ICON = sys.argv[sys.argv.index('--')+1:][:4]; os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); ext = SRC.lower().rsplit('.', 1)[-1]
if ext == 'blend': bpy.ops.wm.open_mainfile(filepath=SRC)
elif ext in ('glb', 'gltf'): bpy.ops.import_scene.gltf(filepath=SRC)
elif ext == 'fbx': bpy.ops.import_scene.fbx(filepath=SRC)
elif ext == 'obj': bpy.ops.wm.obj_import(filepath=SRC)
else: raise SystemExit('model must be .glb, .gltf, .fbx, .obj or .blend')
S = bpy.context.scene; D = bpy.context.evaluated_depsgraph_get(); unit = S.unit_settings.scale_length if ext == 'blend' else 1.0
obs = [o for o in S.objects if o.type == 'MESH' and len(o.data.polygons) and not (o.name.startswith('Icosphere') and not o.visible_get())]
obs = [o for o in obs if not any(m.type == 'ARMATURE' and o in {b.custom_shape for b in (m.object.pose.bones if m.object else [])} for x in obs for m in x.modifiers)]
if not obs: raise SystemExit('no mesh in ' + SRC)
new = []
for o in obs:                                                       # as seen: modifiers and the pose applied
    m = bpy.data.meshes.new_from_object(o.evaluated_get(D), preserve_all_data_layers=True, depsgraph=D); m.transform(o.matrix_world)
    if o.matrix_world.determinant() < 0: m.flip_normals()
    n = bpy.data.objects.new('part', m); new.append(n)
for o in list(bpy.data.objects):
    if o not in new: bpy.data.objects.remove(o)
for n in new: bpy.context.scene.collection.objects.link(n); n.select_set(True)
bpy.context.view_layer.objects.active = new[0]
if len(new) > 1: bpy.ops.object.join()
ob = bpy.context.view_layer.objects.active; ob.name = NAME; me = ob.data; me.name = NAME
from mathutils import Matrix
me.transform(Matrix.Scale(100*unit, 4)); S.unit_settings.system = 'METRIC'; S.unit_settings.scale_length = 0.01          # centimetres
if not me.uv_layers: raise SystemExit('the model has no UV map')
used = sorted({p.material_index for p in me.polygons}); mats = [me.materials[i] if i < len(me.materials) else None for i in used]
for p in me.polygons: p.material_index = used.index(p.material_index)
def pixels(i): w, h = i.size; a = np.empty(w*h*4, 'f4'); i.pixels.foreach_get(a); return a.reshape(h, w, 4)
def save(name, a):
    h, w = a.shape[:2]; b = np.ones((h, w, 4), 'f4'); b[..., :3] = np.clip(a[..., :3], 0, 1); i = bpy.data.images.new(name, w, h); i.colorspace_settings.name = 'Non-Color'
    i.pixels.foreach_set(b.ravel()); i.filepath_raw = f'{OUT}/{name}.png'; i.file_format = 'PNG'; i.save(); return name
def source(sock, depth=0):
    """the image behind an input, and which channel of it"""
    if not sock or not sock.is_linked or depth > 6: return None, None
    l = sock.links[0]; n = l.from_node
    if n.type == 'TEX_IMAGE' and n.image and n.image.size[0]: return n.image, None
    if n.type in ('SEPARATE_COLOR', 'SEPRGB'): i, _ = source(n.inputs[0], depth+1); return i, list(n.outputs).index(l.from_socket)
    for s in n.inputs:
        i, c = source(s, depth+1)
        if i: return i, c
    return None, None
def power2(n): return max(128, min(4096, 2**round(math.log2(n))))
def fit(a, w, h): return a[(np.arange(h)*a.shape[0]//h)][:, (np.arange(w)*a.shape[1]//w)]
srgb = lambda c: [x*12.92 if x <= .0031308 else 1.055*x**(1/2.4)-.055 for x in c]
out = []
for k, m in enumerate(mats):
    t = f'T_{NAME[3:]}_{k}'; bs = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m and m.node_tree else None; g = (lambda n: bs.inputs[n]) if bs else (lambda n: None)
    val = lambda n, d: (g(n).default_value if bs else d); ci, _ = source(g('Base Color')); ni, _ = source(g('Normal')); ri, rc = source(g('Roughness')); mi, mc = source(g('Metallic'))
    big = [i for i in (ci, ni, ri, mi) if i]; W, H = (power2(max(i.size[0] for i in big)), power2(max(i.size[1] for i in big))) if big else (128, 128)
    flat = lambda *c: np.ones((H, W, 4), 'f4') * np.array([*c, 1], 'f4')
    save(t+'_C', fit(pixels(ci), W, H) if ci else flat(*srgb(list(val('Base Color', (.5, .5, .5, 1)))[:3])))
    if ni: a = fit(pixels(ni), W, H).copy(); a[..., 1] = 1-a[..., 1]          # Blender's green up -> Unreal's green down
    save(t+'_N', a if ni else flat(.5, .5, 1))
    o = flat(1, val('Roughness', .6), val('Metallic', 0))
    if ri: o[..., 1] = fit(pixels(ri), W, H)[..., rc if rc is not None else 1]
    if mi: o[..., 2] = fit(pixels(mi), W, H)[..., mc if mc is not None else 2]
    if ri and ri == mi and rc is not None: ao = fit(pixels(ri), W, H)[..., 0]; o[..., 0] = ao if np.ptp(ao) > .02 and ao.mean() > .3 else 1
    save(t+'_ORM', o); out.append(dict(name=m.name if m else 'none', textures=t, size=[W, H]))
    print('material', k, m.name if m else None, (W, H), 'colour', bool(ci), 'normal', bool(ni), 'roughness', bool(ri))
which = np.empty(len(me.polygons), 'i4'); me.polygons.foreach_get('material_index', which); me.materials.clear()          # clearing also forgets who uses what
for k in range(len(used)): me.materials.append(bpy.data.materials.new(f'Slot{k}'))
me.polygons.foreach_set('material_index', which); me.update()
# collision: one hull around everything, simplified to what physics likes
b = bmesh.new(); b.from_mesh(me); r = bmesh.ops.convex_hull(b, input=b.verts); bmesh.ops.delete(b, geom=[x for x in {*r['geom_interior'], *r['geom_unused']} if isinstance(x, bmesh.types.BMVert)], context='VERTS')
hm = bpy.data.meshes.new('UCX_'+NAME+'_00'); b.to_mesh(hm); b.free(); v = np.array([x.co for x in hm.vertices]); dirs = []
for i in range(48): z = 1-2*(i+.5)/48; q = math.pi*(3-math.sqrt(5))*i; s = math.sqrt(1-z*z); dirs.append((s*math.cos(q), s*math.sin(q), z))
pick = sorted({int((v @ np.array(d)).argmax()) for d in dirs + [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]}); b = bmesh.new(); [b.verts.new(v[i]) for i in pick]; b.verts.ensure_lookup_table()
bmesh.ops.convex_hull(b, input=b.verts); hm = bpy.data.meshes.new('UCX_'+NAME+'_00'); b.to_mesh(hm); b.free(); hull = bpy.data.objects.new('UCX_'+NAME+'_00', hm); S.collection.objects.link(hull)
size = [round(x, 2) for x in np.ptp(np.array([x.co for x in me.vertices]), 0).tolist()]; me.calc_loop_triangles(); tris = len(me.loop_triangles)
if max(size) < .5 or max(size) > 5000: print(f'! the model is {max(size)} cm across; check its scale')
for o in (ob, hull): o.select_set(True)
bpy.ops.export_scene.fbx(filepath=f'{OUT}/{NAME}.fbx', use_selection=True, object_types={'MESH'}, apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS', bake_space_transform=True, global_scale=1.0, mesh_smooth_type='FACE', use_tspace=True, bake_anim=False)
json.dump(dict(materials=out, size_cm=size, triangles=tris, hull=len(hm.vertices)), open(f'{OUT}/model.json', 'w')); print('model', size, 'cm', tris, 'triangles')
if ICON: raise SystemExit
# icon: a picture of the model, three quarter view, transparent background
hull.hide_render = True
for k, x in enumerate(out):
    m = me.materials[k]; m.use_nodes = True; nt = m.node_tree; p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    def tex(s, nc): n = nt.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(f'{OUT}/{x["textures"]}_{s}.png'); n.image.colorspace_settings.name = nc; return n
    nt.links.new(tex('C', 'sRGB').outputs[0], p.inputs['Base Color']); sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(tex('ORM', 'Non-Color').outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], p.inputs['Roughness']); nt.links.new(sp.outputs[2], p.inputs['Metallic'])
P = np.array([x.co for x in me.vertices]); c = Vector(((P.min(0)+P.max(0))/2).tolist()); R = float(np.linalg.norm(P-np.array(c), axis=1).max()); w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.6, .63, .68, 1)
for d, e in (((-.5, -1, .9), 3.5), ((1, -.4, .3), 1.5)):
    l = bpy.data.lights.new('l', 'SUN'); l.energy = e; q = bpy.data.objects.new('l', l); q.rotation_euler = (-Vector(d)).to_track_quat('-Z', 'Y').to_euler(); S.collection.objects.link(q)
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = R*2.05; cam.clip_end = R*20+100; co = bpy.data.objects.new('c', cam); S.collection.objects.link(co); S.camera = co; look = Vector((-.55, -1, .5)).normalized()
co.location = c+look*(R*5+10); co.rotation_euler = look.to_track_quat('Z', 'Y').to_euler(); S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'; S.cycles.samples = 32; S.render.film_transparent = True; S.view_settings.view_transform = 'Standard'
S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGBA'; S.render.resolution_x = S.render.resolution_y = 256; S.render.filepath = f'{OUT}/icon.png'; bpy.ops.render.render(write_still=True)
